# Selecting Images or Templates and Controlling Reproducibility

When Terraform creates servers, HCL configurations typically reference a machine image or a launch template. The image provides the operating system and baseline software state; the template describes how a server is launched, including the image used, machine type, disks, network interfaces, metadata, and user data. If a configuration only picks the latest image or a default template version, the same Terraform commit can produce different infrastructure across runs.

Reproducibility requires teams to explicitly identify which artifact is deployed, how it was built and tested, which template version is used, and which runtime parameters can alter the outcome. For critical environments, images should be built through a controlled pipeline, tested, and published under an immutable identifier; Terraform receives that exact approved identifier.

This lesson explains how to distinguish images from templates, set image selection criteria, discover images via data sources, pin image IDs and template versions, build golden images, manage lifecycles, and deploy reproducibly. Examples use AWS AMIs and EC2 Launch Templates for illustration; similar principles apply to images and templates on other cloud platforms.

## 1. Distinguishing Machine Images and Launch Templates

A machine image is an artifact used to boot a virtual machine. Depending on the platform, it may include the operating system, boot configuration, packages, agents, security settings, and a root disk snapshot. On AWS, the common machine image is an Amazon Machine Image (AMI).

A launch template is a specification of launch parameters for one or more instances. A template typically references an image and declares instance type, storage mappings, network interfaces, security groups, IAM instance profile, metadata options, user data, and other settings.

| Component | Question Answered | Example |
| --- | --- | --- |
| Image | Which OS and baseline software does the machine boot from? | Ubuntu LTS AMI with agents and patches installed |
| Launch template | With which hardware and runtime config is the machine launched? | EC2 type, subnet, security group, IAM profile, user data |
| Terraform module | How are resource rules and structures reused? | Module creating an Auto Scaling Group and Launch Template |
| Terraform state | Which remote objects is Terraform currently managing? | IDs of the launch template, instances, and version resources |

Images and templates address two different layers. A template can be updated to point to a new image; a single image can be used by multiple templates or multiple workload groups.

## 2. Layers Determining Reproducibility

The same HCL file does not guarantee the exact same server. The outcome also depends on:

- Selected image ID or image version.
- Template version and template configuration.
- Provider version and cloud API behavior.
- Region, account/project/subscription, and CPU architecture.
- Variables, secrets, user data, and data fetched during boot.
- Package repositories, URLs, or external artifacts used by bootstrap scripts.
- Deployment rules such as rolling updates, capacity, and instance replacement timing.

Reproducibility can be viewed as a chain:

```mermaid
flowchart TD
  A[Source code and build recipe] --> B[Immutable image artifact]
  B --> C[Image ID per region/account]
  D[Template source and parameters] --> E[Template version]
  C --> E
  E --> F[Reviewed Terraform plan]
  G[Provider lock and pinned inputs] --> F
  F --> H[Apply and instances]
  H --> I[Runtime verification and evidence logging]
```

To reproduce a result, teams must record the image/template identifiers and key inputs alongside the commit, provider lock file, and approved plan. Saving HCL alone without saving artifact identifiers may not be sufficient.

## 3. Setting Image Selection Criteria Before Searching

Do not pick an image based solely on name or most recent creation date. Define workload requirements first:

| Criterion | Questions to Answer |
| --- | --- |
| Operating system | Linux distribution or Windows? Is the release still supported? |
| CPU architecture | x86_64 or arm64? Does the instance type support it? |
| Region and account | Is the image available in the target region/account? Does it need copying or sharing? |
| Boot mode | BIOS or UEFI? Is Secure Boot required? |
| Root device | EBS-backed or instance store? What size and volume type? |
| Virtualization | HVM or virtualization type supported by the instance family |
| Drivers and agents | Are required network/storage drivers and SSM/monitoring/security agents included? |
| Security | What are the patches, hardening baseline, encryption, and scan results? |
| Licensing | Does the image or preinstalled software require separate licensing? |
| Workload | Are GPU drivers, runtimes, container engines, or specific packages needed? |
| Support | Is the image still supported by the publisher and covered by an update policy? |

Criteria should be documented as part of the workload or module input contract. This helps reviewers understand why an image is accepted and avoids selecting an image just because it matched a search name.

## 4. Discovering AMIs via Data Sources

The AWS provider offers the `aws_ami` data source to search for AMIs by owner and filters. Example:

```hcl
data "aws_ami" "approved_base" {
  owners      = ["123456789012"]
  most_recent = true

  filter {
    name   = "name"
    values = ["org-app-base-*"]
  }

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }

  filter {
    name   = "state"
    values = ["available"]
  }

  filter {
    name   = "root-device-type"
    values = ["ebs"]
  }
}
```

The example restricts the owner to an internal publishing account, image name, architecture, state, and root device type. Add appropriate filters for boot mode, virtualization type, or workload as needed. Do not use wildcard owners or overly broad name filters without verifying the source.

This data source returns the matching AMI at read time. When a newer matching image appears, the result can change. Therefore, `most_recent = true` is convenient for test environments or intentional auto-update pipelines, but can reduce reproducibility if used directly in production.

## 5. Why `most_recent` Does Not Guarantee Stable Results

With `most_recent = true`, Terraform picks the newest image in the result set seen by the provider during that read. If a pipeline runs today and tomorrow, a newly published image between runs can cause the data source to return a different ID even though the HCL commit has not changed.

Potential consequences include:

- A new plan proposes replacing instances or the launch template.
- The new image has different packages, kernel, or agents.
- An insufficiently tested release gets selected prematurely.
- Two environments deployed from the same commit use different images.
- Rollback becomes hard to reproduce if the old image was deregistered or access was lost.

If you want to automatically pick up the latest image, turn the update into a controlled change: a pipeline detects the new image, inspects metadata and scans, runs tests, and then updates the approved image ID in configuration. Do not let a production apply silently swap images just because a data source found a new match.

## 6. Pinning Image IDs in Configuration

For environments requiring reproducibility, pass the approved image ID as an input:

```hcl
variable "ami_id" {
  description = "Tested and approved AMI ID for this environment"
  type        = string
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

The value can be passed via environment variables or securely managed tfvars files. If the ID is non-sensitive, it can be checked into configuration; if a pipeline manages values per environment, store the mapping in a reviewed configuration source.

Pinning IDs specifies the exact image Terraform will request. To upgrade an image, open a pull request changing the ID along with build records, test results, scans, and update rationale. Reviewers can see the artifact change directly in the diff.

## 7. Image IDs Are Scoped by Region and Account

AWS AMI IDs are region-scoped. An AMI existing in one region does not automatically have the same ID or exist in another region. If a workload deploys across multiple regions, the image release process must copy the AMI and associated snapshots to each region and record the corresponding IDs.

Example mapping:

```hcl
variable "ami_by_region" {
  type = map(string)
}

provider "aws" {
  region = var.aws_region
}

resource "aws_instance" "application" {
  ami           = var.ami_by_region[var.aws_region]
  instance_type = "t3.small"
}
```

Validate that the map has keys for all allowed deployment regions. If using provider aliases for multiple regions, bind each resource/data source to the provider for the proper region. For private AMIs, verify the target account has launch permissions and decrypt permissions on the snapshots via the appropriate KMS key.

## 8. Filtering Images by Trusted Owner and Metadata

When using a data source to discover images, verify:

- Approved owner ID or publisher.
- Image name following release conventions.
- Architecture and `available` state.
- Creation date and image deprecation status if applicable.
- Root device, boot mode, and virtualization type.
- Snapshot encryption and KMS key.
- Tags indicating build pipeline, source revision, and patch baseline.
- Whether the image is shared with the right accounts/organization.

Image names and tags are metadata that publishers can modify depending on permissions. They help filter and identify images, but do not replace checking owner, build provenance, or signatures/attestations if the platform supports them.

Do not use a name filter as sole proof that an image belongs to the organization. Combine owner identity, publishing permissions, metadata, and an approval process.

## 9. Building Golden Images via Pipeline

A golden image is a base image built and maintained by the organization to a consistent baseline. An image build pipeline typically includes:

1. Selecting a base image from a trusted publisher and recording its ID/version.
2. Installing OS patches as of a specific point in time or pinned package repository snapshot.
3. Installing agents, runtimes, and packages required by the workload.
4. Applying hardening baselines and logging configuration.
5. Scanning for vulnerabilities, packages, and configuration compliance.
6. Running boot, network, storage, and application smoke tests.
7. Recording build ID, source revision, tool versions, and package list.
8. Publishing the image to a controlled account/registry.
9. Copying/sharing the image to target regions/accounts.
10. Approving the image and publishing the ID mapping for Terraform.

Packer or cloud image builder services can automate this. Build recipes and scripts must be version-controlled; the pipeline should pin plugins, packages, and download sources to prevent drift over time.

## 10. Recording Provenance for Images

Each published image should carry sufficient metadata for traceability:

| Metadata | Purpose |
| --- | --- |
| Image ID and region | Identify the deployed artifact |
| Base image ID/version | Identify the upstream origin |
| Source commit | Trace build recipes and scripts |
| Build pipeline/run ID | Identify the specific build run |
| Build tool version | Reproduce the build environment |
| Package inventory or SBOM | Know software included in the image |
| Patch baseline/time | Know security patch level |
| Scan/test results | Quality and security evidence |
| Publisher/owner | Identify accountable party |
| Approval/change ID | Link to release decision |

This information can be stored in tags, an image catalog, or an artifact manifest. Do not stuff entire SBOMs or long reports into tags; use a stable artifact reference for lookup.

## 11. Managing Patches While Preserving Reproducibility

Fixed images enable reproducibility, but that does not mean keeping outdated images indefinitely. When security patches arrive, build a new image instead of manually patching live machines:

- Build a new image from identified base image and package versions.
- Document the CVEs or change requests addressed.
- Run scans and tests.
- Publish the new image with a new ID.
- Update Terraform configuration via pull request.
- Roll out in small batches and monitor health.
- Retain the previous image for the appropriate rollback window.

Artifact immutability lets teams know the exact version running while still supporting controlled upgrades. Do not use a `latest` tag as an automatic patching policy for production.

## 12. Distinguishing Image Versions from Image IDs

Some clouds offer names, aliases, or version labels to reference images. Aliases like `latest`, `current`, or a family name can point to different images over time. A specific ID usually identifies an artifact more precisely, though you still must ensure the image and its snapshots are not deleted or stripped of access permissions.

When the platform supports immutable image versions, specify the version explicitly. If only region/account-scoped IDs exist, manage ID mappings in a repository or release catalog. Record publisher, region, and metadata to avoid mixing up IDs across environments.

Do not confuse image versions with Terraform provider versions. The provider lock file locks provider packages; it does not lock the contents of referenced AMIs, VM images, or templates.

## 13. Distinguishing Template Source and Template Version

A template source is the configuration declaring how machines are launched. On AWS, an EC2 Launch Template maintains a version history; each time a new version is created, the template retains previous versions.

Example:

```hcl
resource "aws_launch_template" "application" {
  name_prefix   = "application-"
  image_id      = var.ami_id
  instance_type = var.instance_type

  metadata_options {
    http_tokens = "required"
  }

  block_device_mappings {
    device_name = "/dev/xvda"

    ebs {
      encrypted             = true
      volume_size           = 30
      volume_type           = "gp3"
      delete_on_termination = true
    }
  }
}
```

The example illustrates a template pinning image ID via input, enabling IMDSv2, and encrypting the root volume. Network, IAM instance profile, security groups, and user data should be added per workload requirements.

A template version is the result of a template update. During deployment, record the specific version used by the Auto Scaling Group or launch mechanism.

## 14. Avoiding Dynamic Template Version References

AWS Launch Templates allow referencing `$Latest` or `$Default` in certain consuming configurations. These values can point to a different version when the template is updated or the default version changes.

For workloads needing reproducibility, prefer passing a specific reviewed numeric version. Example:

```hcl
variable "launch_template_version" {
  description = "Reviewed numeric launch template version"
  type        = string
}

resource "aws_autoscaling_group" "application" {
  name = "application-asg"

  launch_template {
    id      = aws_launch_template.application.id
    version = var.launch_template_version
  }
}
```

In real deployments, the version must match an existing, tested template version. If Terraform creates a new version in the same apply, ensure the output version passed to the consumer is explicit; avoid supplying a stale value or unapproved dynamic reference.

## 15. Controlling Template Parameters

A template can significantly alter server behavior even when the image stays the same. Review parameters:

- Instance type, CPU architecture, and accelerators.
- Network interfaces, subnets, security groups, and public IPs.
- IAM instance profile and workload permissions.
- Root/data volumes, encryption, IOPS, throughput, and deletion policies.
- Metadata service options and hop limits.
- User data, cloud-init, and bootstrap scripts.
- Shutdown behavior, monitoring, and placement.
- Key pairs or administrative access mechanisms.

Critical parameters should be managed via typed inputs with validation. Do not allow a template to pull values from external environments without recording them in configuration.

## 16. User Data Can Break Reproducibility

A pinned image ID and template version are still insufficient if user data downloads the latest software at boot time. For instance, a script invoking a package repository without pinning versions may install different packages on different days.

Common sources of instability:

- `apt-get upgrade` or `yum update` without locking package sets.
- Downloading installers from URLs pointing to the latest release.
- Cloning a default Git branch instead of a commit.
- Pulling container images using the `latest` tag.
- Fetching configuration from mutable endpoints without recording revisions.
- Depending on unmanaged DNS or repository mirrors.

To improve reproducibility, bake tested packages and configuration into the image; pin artifact versions; use repository snapshots; or store dependency manifests. Bootstrap scripts should be short, safe to re-run, and emit logs free of secrets.

## 17. Making Bootstrap Idempotent

An idempotent bootstrap can run multiple times without leaving invalid state or repeating unwanted side effects. Scripts should:

- Check current state before making changes.
- Declare package versions explicitly.
- Avoid creating duplicate users, files, or rules.
- Handle errors and exit codes explicitly.
- Never write secrets to logs.
- Use appropriate timeouts and retries.
- Separate environment configuration from installation code.

If bootstrap depends on an external API or artifact, record the version and checksum of downloaded content. When changes are needed, release a new image/template version rather than relying on a mutable URL.

## 18. Testing Images Before Release

New images must be tested before being provided to production Terraform:

1. Launch a test machine from the image.
2. Verify boot and cloud-init complete cleanly.
3. Inspect architecture, kernel, drivers, and filesystem.
4. Confirm security, monitoring, and logging agents are operating.
5. Verify users, SSH policies, firewall rules, and metadata access.
6. Run vulnerability scans and compliance baselines.
7. Run workload smoke tests.
8. Confirm no sensitive data or build credentials remain inside the image.
9. Record test results alongside the image ID and build ID.
10. Tear down the test environment per cleanup procedures.

Tests must run against the exact image artifact intended for release. If rebuilt after testing, the new artifact must be re-tested; do not infer that old test results apply to a new image.

## 19. Managing Image Encryption and Snapshots

For snapshot-based images, verify encryption of the underlying snapshots and KMS key permissions. An image can be shared, yet consumers still fail to launch if they lack decrypt permissions or the key policy forbids access.

When copying images across regions/accounts:

- Identify the source image and snapshots.
- Confirm the copy preserves required encryption.
- Select a KMS key in the target region.
- Update key policies and grants appropriately.
- Record the new image ID in the target region.
- Verify launch permissions from the consuming account.
- Maintain linkage between the source build ID and its copies.

Do not place KMS key material or secrets into Terraform outputs/evidence. Reference only key IDs/ARNs and necessary metadata.

## 20. Managing Image Deprecation and Lifecycle

Images can be marked deprecated, reach end of support, or be deleted by publishers. Teams need policies covering:

- Support duration for each image family.
- Rebuild and security patching cadence.
- Notification process for upcoming image end-of-support.
- Retention window for old images to allow rollback.
- Image retirement process once no instances use it.
- Inspection of associated snapshots and storage costs.

Do not deregister old images immediately after rollout. Verify no workloads require rollback and no snapshot dependencies remain before deleting per policy.

## 21. Updating Images Without Service Disruption

Changing an image usually requires instances to be replaced or refreshed. With Auto Scaling Groups, instance refresh or rolling deployment strategies can replace machines in batches.

Before rollout:

- Determine minimum and maximum capacity during replacement.
- Check health checks and load balancer integration.
- Define batch size, warm-up, and wait times.
- Verify rollback capability to the previous launch template version.
- Confirm application data does not depend on instance ephemeral disks.
- Evaluate temporary cost increases from running two groups in parallel.

`create_before_destroy` can be helpful for certain resources, but does not by itself guarantee safe rolling updates. Use deployment mechanisms suited to the resource and verify capacity, quotas, naming, and dependencies.

## 22. Using Module Inputs to Clarify Image/Template Contracts

Modules should accept image and template versions via explicit inputs instead of searching for the latest image internally:

```hcl
variable "machine_image" {
  description = "Approved image artifact"
  type = object({
    id           = string
    architecture = string
    release      = string
  })

  validation {
    condition     = contains(["x86_64", "arm64"], var.machine_image.architecture)
    error_message = "architecture must be x86_64 or arm64."
  }
}

variable "instance_type" {
  type = string
}

resource "aws_instance" "application" {
  ami           = var.machine_image.id
  instance_type = var.instance_type
}
```

The contract lets module callers provide IDs along with metadata for review. However, HCL validation does not verify that the image ID actually belongs to an approved owner; that must be enforced through a catalog, pipeline, or policy gate.

## 23. Inspecting Images/Templates in the Plan

When reviewing a plan, pay attention to changes such as:

- AMI ID changing to a new image.
- Launch template creating a new version.
- Auto Scaling Group switching to a different version.
- Instances being replaced due to image or immutable attribute changes.
- Root volume changing size, encryption, or delete behavior.
- User data changing and potentially triggering replacement/update.
- Instance type changing architecture or machine capacity.

The plan must be cross-checked against the change request and image build evidence. A new image ID alone does not prove the image was tested; reviewers need links to scan/test reports and approvals.

If the plan includes replacements, assess downtime, capacity, data persistence, health checks, and rollback before applying. Do not rely solely on the create/destroy counts in the summary.

## 24. Saving Evidence to Reproduce Deployments

For every release, record:

- HCL commit and Terraform CLI version.
- Provider lock file and module revisions.
- Image IDs per region/account.
- Image build ID, base image, and source commit.
- SBOM, scan, and test results.
- Launch template ID and numeric version.
- Inputs used, excluding secrets.
- Plan artifact hash and approvals.
- Apply run, state version, and health check results.

Do not store raw secrets or state inside manifests. Use artifact IDs, hashes, and links to protected storage. If rollback is needed, verify that old image/template versions remain available and access permissions remain valid.

## 25. Common Anti-Patterns

| Anti-Pattern | Issue | Improvement |
| --- | --- | --- |
| `most_recent = true` in production | Results can change between plans | Pin approved image IDs |
| Overly broad image name filter | Can pick the wrong owner or build | Filter by owner and metadata, verify provenance |
| Using `latest` for templates/images | Aliases can shift to new content | Specify concrete IDs/versions |
| Template consumers using `$Latest` | Selected version can change unpredictably | Pin reviewed numeric versions |
| User data downloading latest packages | Later machines differ from earlier ones | Pin packages or bake into image |
| Rebuilding an image after testing without retesting | Evidence does not match the artifact | Test the exact final artifact |
| Deleting old images immediately after rollout | Loses rollback capability | Retain per retention policy |
| Using the same image ID across all regions | ID may not exist in target regions | Manage per-region ID mappings |
| Relying solely on an `approved` tag | Tags can be modified | Verify owner, provenance, and approval records |

## 26. Image/Template Selection and Release Workflow

An applicable workflow:

1. Define OS, architecture, region, boot mode, storage, and workload requirements.
2. Select a base image from an approved publisher.
3. Build a golden image from pinned recipes and dependencies.
4. Run security scans, generate an SBOM, and test the final artifact.
5. Record provenance and publish an immutable image.
6. Copy/share the image to target regions/accounts and record corresponding IDs.
7. Update Terraform inputs with the approved image ID.
8. Create a new template version with reviewed parameters.
9. Pin the numeric template version in consumers.
10. Generate a plan, evaluate replacement/rollout, and approve.
11. Apply using a rollout strategy with health checks.
12. Record image/template versions, state, and post-deployment results.
13. Retain prior artifacts per rollback policy and retire upon expiration.

## 27. Pre-Deployment Checklist

- [ ] OS, architecture, boot mode, and workload requirements are defined.
- [ ] Image owner/publisher and publishing source are verified.
- [ ] Specific image IDs are pinned per region/account.
- [ ] No reliance on `most_recent` or dynamic aliases outside approved workflows.
- [ ] Image has build ID, source revision, and provenance.
- [ ] SBOM, vulnerability scan, and test results exist for the exact artifact.
- [ ] Snapshot encryption and KMS permissions are verified.
- [ ] Template source and numeric version are specified.
- [ ] User data does not fetch mutable or unpinned dependencies.
- [ ] Instance type is compatible with architecture and image.
- [ ] Plan replacements and data/downtime impacts are reviewed.
- [ ] Capacity, health checks, and rollback strategy are in place.
- [ ] Old images are retained per retention policy.
- [ ] Artifacts, plans, and evidence are protected.

## 28. Self-Check Questions

1. How do machine images and launch templates differ in their roles?
2. Why can `most_recent = true` cause two applies from the same commit to create different machines?
3. When should image IDs be pinned instead of using a data source to look up images?
4. Why do AMI IDs require per-region mapping?
5. Which provenance metadata should a golden image pipeline record?
6. Does the provider lock file lock image contents?
7. Why do dynamic template versions like `$Latest` reduce reproducibility?
8. How can user data cause different boot outcomes even when image and template remain unchanged?
9. What must be verified when copying an encrypted AMI to another region/account?
10. Why must the exact final image artifact be tested before publishing?
11. What conditions need evaluation when rolling out a new image?
12. What evidence helps reproduce a specific deployment?

When learners can answer these questions, they can select images and templates using clear criteria, manage artifacts via immutable versions, reduce dependence on time-varying data, and reproduce Terraform environments with explainable, verifiable, and rollback-ready results.
