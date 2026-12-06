# Modeling Servers, Disks, Instance Groups, and Storage Resources

## 1. From Application Needs to Compute and Storage Resources

A workload typically requires multiple infrastructure components at the same time: servers to run processes, disks to store the operating system and data, instance groups to scale or replace instances, along with shared file storage or object storage services. Terraform models these components as resources, data sources, and modules with clear dependency relationships.

Good design starts from operational requirements:

- How much CPU, RAM, and what machine architecture does the workload need?
- Is the server standalone and fixed, or part of a group capable of auto-scaling?
- Does the data reside on a root disk, block volume, file system, or object storage?
- Does the data need to persist when an instance is replaced?
- What levels of capacity, performance, encryption, backup, and retention must be met?
- During scaling or deploying a new version, which resources are created, retained, or deleted?

In this lesson, examples use the AWS provider to illustrate common resources. Similar concepts exist in Azure and Google Cloud, though resource names, size limits, lifecycle semantics, and resource attachment mechanisms depend on the provider.

## 2. Distinguishing Compute and Storage Types

| Category | Purpose | Example AWS Terraform Resources |
| --- | --- | --- |
| Virtual machine | Run workloads on a virtual machine | `aws_instance` |
| Launch template | Machine configuration template used by instance groups | `aws_launch_template` |
| Auto Scaling Group | Maintain and adjust the number of machines | `aws_autoscaling_group` |
| Block storage | Block disk attached to a machine or workload | `aws_ebs_volume`, `aws_volume_attachment` |
| Object storage | Store objects by bucket/key | `aws_s3_bucket` and bucket configuration resources |
| Shared file storage | File system shared over the network | `aws_efs_file_system`, `aws_efs_mount_target` |
| Snapshot/backup | Protect and recover data | EBS snapshot or AWS Backup resources |

Storage should not be chosen based solely on service name. Block storage fits file systems and databases that require a block device; object storage fits objects/APIs and scalability; shared file storage fits multiple compute nodes needing access to the same directory tree. Each type has different consistency semantics, latency, throughput, durability, and cost.

## 3. Relationship Model Between Compute and Storage

An application architecture may consist of servers in private subnets, separate root volumes, independently managed data volumes, stateless instance groups, and object storage for static files:

```mermaid
flowchart TD
  A[Terraform root module] --> B[Launch template]
  B --> C[Auto Scaling Group]
  C --> D[Compute instances]
  D --> E[Root block device]
  D --> F[Application data volume]
  A --> G[Object storage bucket]
  A --> H[Shared file system]
  H --> I[Mount targets]
  C --> J[Private subnets]
  G --> K[Versioning and encryption]
  F --> L[Snapshot / backup policy]
```

The diagram only illustrates logical relationships. In real deployments, the root volume usually follows the instance lifecycle, whereas a data volume may need to be preserved across replacements. Object buckets and shared file systems typically have lifecycles independent of compute.

## 4. Declaring Provider and Compute Inputs

The root module should declare provider version constraints and accept region, instance type, and image ID as inputs rather than hardcoding them throughout:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  description = "Region for deploying compute and storage"
  type        = string
}

variable "ami_id" {
  description = "Approved AMI for the workload"
  type        = string
}

variable "instance_type" {
  description = "EC2 instance type"
  type        = string
  default     = "t3.small"
}
```

The version constraint in the example illustrates a project using the AWS provider 5.x. Choose constraints compatible with the project's modules and lock file; do not upgrade a provider simply by changing a number without reviewing schema changes.

## 5. Modeling a Single Server

`aws_instance` creates an EC2 instance. The resource typically references a subnet, security group, AMI, and instance type:

```hcl
resource "aws_instance" "app" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.private_subnet_id
  vpc_security_group_ids = [var.application_security_group_id]

  metadata_options {
    http_endpoint = "enabled"
    http_tokens   = "required"
  }

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 30
    encrypted             = true
    delete_on_termination = true
  }

  tags = {
    Name        = "application-node"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
```

The example enforces IMDSv2 via `http_tokens = "required"` and an encrypted root EBS volume. Actual values should follow the workload's security, performance, and cost standards.

A single server suits small workloads, administrative tools, or components that do not need autoscaling. For services requiring high availability, do not just scale up a single machine; consider multiple instances across different deployment zones behind a load balancer or in an instance group.

## 6. Choosing Images and Instance Types in a Controlled Manner

Image ID and instance type affect compatibility, performance, and cost. Use vetted images with a patching process and selected per region.

Data sources can be used to look up AMIs by owner/name filters, but production requires controlling result stability. If every plan automatically picks the latest AMI, an image change can trigger instance replacement.

Key principles:

- Prefer images built and tested by the organization.
- Pin AMI IDs or use a reviewed image update process.
- Choose instance families based on CPU, memory, network, and storage profiles.
- Verify whether the CPU architecture such as x86_64 or arm64 is compatible with the image/application.
- Evaluate region/AZ quotas and capacity.
- Do not hardcode secrets into user data or instance metadata.

## 7. Managing Root Disk and Block Device Mapping

The root disk typically holds the operating system and has a lifecycle tied to the instance. In `aws_instance`, `root_block_device` lets you declare volume type, size, encryption, and behavior when the instance is terminated.

```hcl
resource "aws_instance" "worker" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.private_subnet_id

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 40
    encrypted             = true
    delete_on_termination = true
  }
}
```

`delete_on_termination = true` is usually appropriate for a root disk that can be rebuilt from an image/configuration. If the root volume holds data that must be retained, design dedicated backup and retention; do not rely on the root disk as the sole backup copy.

Block device mappings in a launch template can also define the root disk for an instance group. Choose a single authoritative configuration source to avoid having the same disk managed simultaneously by multiple Terraform mechanisms.

## 8. Creating an Independent EBS Data Volume

An EBS volume is block storage located in a specific Availability Zone. The volume must be attached to an instance in the same AZ. A volume can be managed separately to preserve data across the instance lifecycle:

```hcl
resource "aws_ebs_volume" "app_data" {
  availability_zone = aws_instance.app.availability_zone
  size              = 100
  type              = "gp3"
  encrypted         = true

  tags = {
    Name        = "application-data"
    Environment = var.environment
  }
}

resource "aws_volume_attachment" "app_data" {
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.app_data.id
  instance_id = aws_instance.app.id
}
```

The example creates the volume in the same AZ as the instance using a reference. The device name visible inside the guest OS may differ from the declared name depending on instance type/driver; the application and OS configuration must verify the actual device mapping.

An EBS volume cannot be arbitrarily attached simultaneously to instances across multiple AZs. If data needs to move between AZs, snapshot/restore or an appropriate replication mechanism is typically required.

## 9. Managing Volume Lifecycle When an Instance Is Replaced

If a data volume must survive instance replacement, design explicitly:

- Manage the volume as a separate resource instead of relying entirely on an instance nested block.
- Choose `prevent_destroy` if volume deletion requires separate approval or manual action.
- Take a snapshot/backup before changes that risk data loss.
- Define the procedure to detach from the old machine and attach to the new machine.
- Ensure the filesystem is unmounted/flushed before detaching to prevent data corruption.
- Check AZ and attachment limits of the instance type.

Example guardrail:

```hcl
resource "aws_ebs_volume" "critical_data" {
  availability_zone = var.data_availability_zone
  size              = 200
  type              = "gp3"
  encrypted         = true

  lifecycle {
    prevent_destroy = true
  }
}
```

`prevent_destroy` blocks Terraform from planning a resource destruction while the block remains in the configuration. It does not replace backups and does not protect when someone has direct cloud delete permissions or when the resource block is removed from the configuration in a way that removes the guardrail. Separate backups and IAM policies are required.

Do not blindly apply `create_before_destroy` to an EBS volume; two volumes can coexist, but attachment, mounting, and data require a controlled transition procedure.

## 10. Distinguishing EBS, Instance Store, and Snapshots

| Type | Characteristics | When to Use |
| --- | --- | --- |
| EBS | Durable block volume within an AZ; can be detached/attached within service limits | Root disk or data disk that needs to exist independently of the instance |
| Instance store | Physical storage attached to the host; data may be lost on instance stop/terminate or host failure | Cache, scratch, temporary data that can be regenerated |
| EBS snapshot | Point-in-time copy of an EBS volume stored in the snapshot service | Backup, volume cloning, and recovery |

Do not place sole copies of data on an instance store if the workload requires durability. A snapshot does not replace a complete backup policy: schedule, retention, encryption, access permissions, and restore testing must be defined.

## 11. Modeling Instance Groups with a Launch Template

When multiple machines with the same configuration are needed, `aws_launch_template` describes how instances are launched. An Auto Scaling Group uses that template to maintain the number of machines:

```hcl
resource "aws_launch_template" "app" {
  name_prefix   = "application-"
  image_id      = var.ami_id
  instance_type = var.instance_type

  vpc_security_group_ids = [var.application_security_group_id]

  metadata_options {
    http_endpoint = "enabled"
    http_tokens   = "required"
  }

  block_device_mappings {
    device_name = "/dev/xvda"

    ebs {
      volume_type           = "gp3"
      volume_size           = 30
      encrypted             = true
      delete_on_termination = true
    }
  }

  tag_specifications {
    resource_type = "instance"

    tags = {
      Name        = "application-node"
      ManagedBy   = "Terraform"
      Environment = var.environment
    }
  }
}
```

A launch template separates instance configuration from machine count. When updating the image or instance type, the instance group may require an instance refresh or rollout to replace running instances. Updating a launch template does not always immediately replace all existing instances.

## 12. Creating an Auto Scaling Group

An Auto Scaling Group (ASG) maintains the number of instances within min/desired/max bounds and can distribute across multiple subnets:

```hcl
resource "aws_autoscaling_group" "app" {
  name                = "application-asg"
  min_size            = 2
  desired_capacity    = 2
  max_size            = 6
  vpc_zone_identifier = var.private_subnet_ids

  launch_template {
    id      = aws_launch_template.app.id
    version = "$Latest"
  }

  health_check_type         = "EC2"
  health_check_grace_period = 180

  tag {
    key                 = "Environment"
    value               = var.environment
    propagate_at_launch = true
  }
}
```

In production systems, consider using a specific launch template version instead of `$Latest`, or having an approved version promotion workflow. Understand how Terraform and the ASG interact when autoscaling policies modify desired capacity outside Terraform to avoid drift or overwriting runtime changes.

If the ASG serves a load balancer, declare appropriate target group attachments and health checks. Distribute subnets across at least two AZs for workloads requiring fault tolerance, while checking quotas and capacity per AZ.

## 13. Scaling Policies and Desired Capacity

An instance group can scale on a schedule, metrics, or target tracking policies. Terraform manages the policies and alarms, while the ASG adjusts the instance count at runtime.

When the autoscaler adjusts the machine count automatically, `desired_capacity` in HCL may no longer match the current runtime value. If Terraform continuously resets desired capacity to a fixed value, it can conflict with the autoscaling controller. Consider `ignore_changes` for `desired_capacity` when the ASG is driven by an autoscaler, and clearly document who owns this attribute.

Example policy illustration:

```hcl
resource "aws_autoscaling_policy" "cpu_target" {
  name                   = "application-cpu-target"
  autoscaling_group_name = aws_autoscaling_group.app.name
  policy_type            = "TargetTrackingScaling"

  target_tracking_configuration {
    predefined_metric_specification {
      predefined_metric_type = "ASGAverageCPUUtilization"
    }

    target_value = 55
  }
}
```

Enable CPU-based scaling only if the metric accurately reflects workload demand. Some applications need to scale on request count, queue depth, latency, or business metrics. Set min/max and cooldowns based on load testing to avoid scaling oscillation or exceeding budgets.

## 14. Object Storage with S3 Buckets

Object storage stores data by bucket and object key, suited for static files, artifacts, logs, backups, and data exchange. A bucket is a separate resource with its own security and lifecycle configurations.

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = var.artifact_bucket_name

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

resource "aws_s3_bucket_public_access_block" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
```

Public access blocks and encryption are basic guardrails. Bucket policies, IAM policies, access points, and KMS key policies still need to be designed per requirements. Do not treat a hard-to-guess bucket name as a security measure.

## 15. Versioning and Lifecycle for Object Storage

Versioning preserves object versions when overwritten or deleted under S3 semantics. Lifecycle policies transition storage classes or expire old versions according to retention rules.

```hcl
resource "aws_s3_bucket_versioning" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  rule {
    id     = "expire-old-noncurrent-versions"
    status = "Enabled"

    noncurrent_version_expiration {
      noncurrent_days = 90
    }
  }
}
```

90-day retention is just an example. Choose retention according to legal policy, recovery needs, cost, and storage requirements. Versioning does not automatically provide an independent backup if an actor has permissions to delete versions or delete the bucket; permissions must be protected and appropriate replication/backup considered.

## 16. Shared File Storage with EFS

A shared file system is suitable when multiple machines need to access the same filesystem over the network. On AWS, EFS can be mounted by multiple EC2 instances in the same VPC or over supported network connections.

Example creating a file system and mount targets:

```hcl
resource "aws_efs_file_system" "shared" {
  encrypted        = true
  performance_mode = "generalPurpose"
  throughput_mode  = "elastic"

  tags = {
    Name        = "shared-application-data"
    Environment = var.environment
  }
}

resource "aws_efs_mount_target" "shared" {
  for_each = var.private_subnet_ids_by_az

  file_system_id  = aws_efs_file_system.shared.id
  subnet_id       = each.value
  security_groups = [var.efs_mount_security_group_id]
}
```

The map `private_subnet_ids_by_az` is assumed to be an input map keyed by AZ. In practice, ensure mount targets and security groups allow NFS (TCP 2049) only from the appropriate workloads, without opening it to the entire network unnecessarily.

EFS has a different performance and cost model than EBS. Determine access patterns, throughput, concurrent client count, lifecycle tiers, and backups. If a workload needs a block device attached per machine, EFS is not a direct replacement for EBS.

## 17. Backup and Recovery

Backup is part of storage design, not an optional step after creating a volume. Define:

- RPO: maximum tolerable data loss measured in time.
- RTO: target time to restore the service.
- Snapshot/backup schedule and retention.
- Encryption keys and restore permissions.
- Target region/account for copies when disaster recovery is required.
- Periodic restore testing procedures.

EBS snapshots can be used to create new volumes; object storage can use versioning/replication; EFS can integrate with appropriate backup services. Backups should be protected from deletion permissions of regular workloads and pipelines.

Do not treat `prevent_destroy` as a backup. It only blocks certain Terraform-planned destroy operations while the resource block remains present; it does not protect data from application bugs, manual operations, or account incidents.

## 18. Choosing the Right Lifecycle for Compute and Storage

Stateless compute can usually be replaced when the image or launch template changes. Storage holding persistent data requires an independent lifecycle and an explicit migration procedure.

| Resource | Common Lifecycle Behavior | What to Control |
| --- | --- | --- |
| Stateless EC2 instance | Can be replaced when AMI/immutable attributes change | Health checks, rollout, traffic draining, and capacity |
| Root EBS volume | Usually deleted with the instance if `delete_on_termination` is enabled | Image rebuild and backup if any data must be kept |
| Data EBS volume | Can exist independently of the instance | Attachment, filesystem, snapshots, and AZ |
| ASG instance | Can be replaced by autoscaling/health replacement | Launch template version, desired capacity, and lifecycle hooks |
| S3 bucket | Usually long-lived; destruction may be blocked when objects remain | Versioning, retention, empty/delete policy, and backup |
| EFS file system | May contain long-lived shared data | Backup, mount targets, access policy, and retention |

Do not apply the same `lifecycle` block to every resource. `create_before_destroy`, `prevent_destroy`, and `ignore_changes` have different effects; use them only when you understand provider semantics and consequences for data.

## 19. Separating Compute and Storage Modules

Modules should have clear responsibilities. A compute module can accept subnets, security groups, image, and scaling settings; a storage module can manage volumes/buckets/file systems, encryption, and backups.

Example root module connecting the two modules:

```hcl
module "compute" {
  source = "./modules/compute"

  ami_id             = var.ami_id
  private_subnet_ids = module.network.private_subnet_ids
  security_group_id  = module.security.application_security_group_id
}

module "storage" {
  source = "./modules/storage"

  environment = var.environment
  kms_key_arn = var.storage_kms_key_arn
}
```

If compute needs to mount EFS or attach EBS, the root module can coordinate the linkage via clear outputs/inputs. Avoid letting the storage module create compute just to attach a volume, as that blurs ownership and reusability.

Outputs should expose needed attributes such as volume ID, bucket ARN, filesystem ID, or mount target DNS. Do not export entire resource objects or unnecessary secrets.

## 20. Checking and Reviewing the Plan Before Apply

Compute and storage can incur costs, downtime, or data loss. Before applying:

1. Run `terraform fmt -check` and `terraform validate`.
2. Run module tests with mock providers or in a sandbox when appropriate.
3. Generate `terraform plan` and store the plan securely per security procedures.
4. Inspect resource creates/updates/replaces/destroys.
5. Separately review changes to root/data volumes, buckets, snapshots, encryption, and retention.
6. Verify account, region, subnet/AZ, and state backend match the target environment.
7. Review IAM, security groups, KMS key policies, and backup/restore permissions.
8. Apply the exact approved plan within the change window.
9. Verify instance health, disk mounts, application I/O, and storage policies.

Pay special attention to plans with destroys/replacements on data-holding resources. If it is unclear whether data can be recovered, stop and clarify backup/restore before applying.

## 21. Post-Deployment Observability and Operations

After deployment, monitor both compute and storage:

- CPU, memory, network throughput, and instance health.
- ASG desired/in-service/pending/terminating capacity.
- Disk utilization, IOPS, throughput, queue length, and latency.
- Snapshot/backup job success and age of the latest backup.
- S3 requests, storage size, lifecycle transitions, and access denied events.
- EFS throughput, client connections, and burst/elastic throughput behavior.
- Encryption status, public access, policy changes, and audit events.
- Drift on Terraform-managed resources.

Terraform manages desired configuration and can detect some drift via plan. Monitoring and cloud service metrics reflect runtime performance. Both must be combined to verify that resources are both properly configured and meeting SLOs.

## 22. Common Mistakes

| Mistake | Consequence | How to Address |
| --- | --- | --- |
| Storing sole data on a root disk with delete-on-termination | Data loss when the instance is terminated | Separate data volumes or use durable storage and backups |
| Attaching an EBS volume from a different AZ | Cannot attach under standard design | Create/restore the volume in the matching AZ |
| Managing the same disk via multiple resource patterns | Drift or ownership conflicts | Pick one mechanism for managing block devices/attachments |
| Assuming updating an ASG launch template replaces instances immediately | Old instances continue running old configuration | Design instance refresh/rollout and verify status |
| Fixing desired capacity when driven by an autoscaler | Terraform may overwrite runtime capacity | Define ownership and deliberately consider `ignore_changes` |
| Enabling public access on a bucket for testing convenience | Data may become publicly exposed | Public access block, bucket policy, and IAM review |
| Enabling versioning without retention/backup policies | Growing costs and unverified recovery | Define lifecycle, protect versions, and test restores |
| Treating prevent_destroy as a backup | Cannot recover from data corruption or out-of-band deletion | Maintain snapshots/backups and test restores |
| Using one EFS for all workloads without evaluation | Unsuitable performance/cost or access isolation | Analyze access patterns, throughput, and isolation |
| Failing to review replacement/destroy in plans | Unintended downtime or data loss | Review plan and take backups before applying |

## 23. Compute and Storage Modeling Checklist

- [ ] Workloads are classified as stateless or stateful.
- [ ] Instance type, image, and CPU architecture are suitable.
- [ ] Compute is deployed in subnets/AZs matching the design.
- [ ] IMDSv2 and security groups are configured per standards.
- [ ] Root disk has explicit encryption and delete behavior.
- [ ] Data disks are separated when they must survive replacement.
- [ ] EBS volumes and instances are in the same AZ; attachments are explicitly managed.
- [ ] ASG min/desired/max, launch template, and scaling policies are reviewed.
- [ ] S3 buckets have appropriate public access blocks, encryption, versioning, and lifecycle rules.
- [ ] Shared file systems have mount targets, network rules, and backups.
- [ ] Snapshots/backups define RPO, RTO, retention, and restore tests.
- [ ] Lifecycle guardrails are not mistaken for backups.
- [ ] Compute/storage modules have clear ownership and interfaces.
- [ ] Plans are thoroughly reviewed for all data-related destroys/replacements.
- [ ] Monitoring, auditing, and drift detection are established.

## 24. Conclusion

Terraform models compute and storage using resources with distinct lifecycles. Single servers can use `aws_instance`; scalable workloads typically use launch templates and Auto Scaling Groups. Root disks usually follow the instance, while data volumes must be managed independently if they must survive replacement. EBS fits AZ-scoped block storage, S3 fits object storage, and EFS fits shared file storage.

Clearly define ownership, encryption, backup, retention, and lifecycle for each data type. Use references to express dependencies between compute, disks, and storage; avoid managing the same resource through multiple mechanisms. Before applying, review replacements/destroys, capacity, AZs, permissions, and costs; after deployment, verify health, mounts, I/O, and restore capability. Clean separation in modeling lets teams scale compute while keeping data durable and recoverable.
