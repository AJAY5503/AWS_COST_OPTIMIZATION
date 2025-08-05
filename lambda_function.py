import boto3

def lambda_handler(event, context):
   
    ec2 = boto3.client('ec2')
    s3 = boto3.client('s3')
    iam = boto3.client('iam')
    lb = boto3.client('elbv2')
    efs = boto3.client('efs')
    rds = boto3.client('rds')

    stopped_instances = []
    deleted_instances = []
    active_volumes =[]
    unused_volumes = []
    unused_snapshots = []
    unused_eips = []
    buckets = []
    # Deleting stopped instances
    response = ec2.describe_instances(
        Filters=[{'Name': 'instance-state-name', 'Values': ['stopped']}]
    )

    for reservation in response['Reservations']:
        for instance in reservation['Instances']:
            stopped_instances.append(instance['InstanceId'])

    print("deleting the stopped instances")
    for i in stopped_instances:
        ec2.terminate_instances(InstanceIds=[i])
        deleted_instances.append(i)
    


    # Deleting unused volumes
    response = ec2.describe_volumes(
        Filters=[{'Name': 'status', 'Values': ['available']}]
    )

    for i in response['Volumes']:
        unused_volumes.append(i['VolumeId'])
        ec2.delete_volume(VolumeId=i['VolumeId'])


    # getting all active volumes
    response = ec2.describe_volumes(filters=[{'Name': 'status', 'Values': ['in-use']}])

    for i in response['Volumes']:
        active_volumes.append(i['VolumeId'])

    # Deleting unused snapshots
    response = ec2.describe_snapshots(
        Filters=[{'Name': 'status', 'Values': ['completed']}])
    
    for i in response['Snapshots']:
        volume_id = i['VolumeId']
        if volume_id not in active_volumes:
            unused_snapshots.append(i['SnapshotId'])
            ec2.delete_snapshot(SnapshotId=i['SnapshotId'])
    




    # Deleting unused EIPs
    response = ec2.describe_addresses

    for i in response['Addresses']:
        if 'InstanceId' not in i and 'NetworkInterfaceId' not in i:
            allocation_id = i.get('AllocationId')
            if allocation_id:
                ec2.release_address(AllocationId=allocation_id)
            else:
                public_ip = i['PublicIp']
                ec2.release_address(PublicIp=public_ip) 
            



    # Deleting unused S3 buckets

    response = s3.list_buckets()

    for i in response['Buckets']:
        buckets.append(i['Name'])
        objects = s3.list_objects_v2(Bucket=i['Name'])
        if 'Contents' not in objects:
            s3.delete_bucket(Bucket=i['Name'])
    

    # Deleting NAT gateways
    response = ec2.describe_nat_gateways()

    for i in response['NatGateways']:
        natgw_id = i['NatGatewayId']
        state= i['State']

        if state == 'deleted' or state == 'failed':
            ec2.delete_nat_gateway(NatGatewayId=natgw_id)


    
    # Deleting IAM roles 

    response = iam.list_roles()

    for i in response['Roles']:
        response =iam.list_attached_role_policies(RoleName=i['RoleName'])
        if not response['AttachedPolicies']:
            no_attached_policies = True
        else:
            no_attached_policies = False
        
        response = iam.list_role_policies(RoleName=i['RoleName'])
        if not response['PolicyNames']:
            no_inline_policies = True
        else:
            no_inline_policies = False

        response =iam.list_instance_profiles_for_role(RoleName=i['RoleName'])
        if not response['InstanceProfiles']:
            no_instance_profiles = True
        else:
            no_instance_profiles = False

        if no_attached_policies and no_inline_policies and no_instance_profiles:
            iam.delete_role(RoleName=i['RoleName'])


    # Deleting unused load balancers

    response = lb.describe_load_balancers()

    for i in response['LoadBalancersDescriptions']:
        lb_name = i['LoadBalancerName']

        instances = i.get('Instances', [])

        listeners = i.get('ListenerDescriptions', [])

        if len(instances) == 0 and len(listeners) == 0:
            lb.delete_load_balancer(LoadBalancerName=lb_name)
    
    # Deleting unused EFS file systems

    response = efs.describe_file_systems()

    for i in response['FileSystems']:
        fs_id = i['FileSystemId']

        mount_targets = i['NumberOfMountTargets']

        if mount_targets == 0:
            efs.delete_file_system(FileSystemId=fs_id)


    # Deleting unused RDS instances

    response = rds.describe_db_instances()

    for i in response['DBInstances']:
        db_instance_id = i['DBInstanceIdentifier']
        db_instance_status = i['DBInstanceStatus']
        if db_instance_status == 'stopped'and i.get('DeletionProtection') is False:
            rds.delete_db_instance(
                DBInstanceIdentifier=db_instance_id,
                SkipFinalSnapshot=True
            )
            