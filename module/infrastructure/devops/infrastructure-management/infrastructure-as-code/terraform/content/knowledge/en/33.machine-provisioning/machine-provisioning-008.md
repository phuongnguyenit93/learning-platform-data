# Combining Terraform with Immutable Images or Configuration Management Tools

Terraform describes and manages infrastructure: networks, virtual machines, disks, access permissions, and related resources. Once a machine is created, the operating system and software inside it still need to be prepared, updated, and verified. This can be addressed by building **immutable images** tested prior to deployment, or by using **configuration management tools** to bring running machines to a desired state.

Both approaches can work alongside Terraform in the same pipeline. What matters is defining clearly which tool owns each slice of state, how versions are released, and how machines are safely replaced when configuration changes.

After this lesson, learners can:

- Distinguish the responsibilities of Terraform, image build workflows, and configuration management tools.
- Design a workflow for building, testing, and publishing images and passing image identifiers into Terraform.
- Connect Terraform-provisioned infrastructure to Ansible or equivalent tools.
- Choose the appropriate approach and handle updates, machine replacement, secrets, and configuration drift.

## 1. Dividing Responsibilities Between Tools

A server has at least two layers to manage:

| Layer | Examples | Appropriate Ownership |
|---|---|---|
| Infrastructure | VPC, subnets, security groups, instances, disks, load balancers, IAM roles | Terraform |
| OS and software | System packages, runtimes, agents, service configuration, applications | Image pipeline or configuration management tool |

Terraform can initialize machines and pass startup data, yet it should not become the tool that installs and maintains every software package on a machine. Changes inside a machine typically follow different lifecycles, testing methods, and recovery mechanisms than infrastructure resources.

For instance, Terraform can create a group of application instances in a private subnet, attach security groups, and assign an instance profile. An image pipeline prepares the operating system, runtime, and monitoring agents. At deployment time, Terraform references the published image. If each environment requires a few distinct settings, Ansible can configure them once machines boot and accept connections.

## 2. Using Immutable Images

### 2.1. What Is an Immutable Image?

An *immutable image* is a machine template prepared and tested before entering the runtime environment. Images typically contain a patched OS, foundational packages, runtimes, agents, and software components that change infrequently per environment. When upgrades are needed, the team builds a new image version and deploys new machines from that image.

Images are treated as immutable during operations: operators do not log into individual machines to make manual edits and treat those machines as a new version. Changes go through the image build, test, publish, and deploy workflow. This ensures all machines at a given version start from a consistent, traceable foundation.

A commonly used tool for building images is HashiCorp Packer. Packer produces artifacts for target platforms, such as AMIs on AWS or images on other virtualization platforms. Terraform then consumes the ID of the published artifact. Both tools play sequential roles: Packer builds the image; Terraform deploys infrastructure using that image.

### 2.2. Image Build and Release Flow

```mermaid
flowchart LR
    A[Source and base configuration] --> B[Image pipeline]
    B --> C[Scan and test image]
    C --> D[Publish versioned image]
    D --> E[Pass image ID to Terraform]
    E --> F[Plan and deploy new machines]
    F --> G[Health check and monitoring]
    G -->|Pass| H[Serve traffic]
    G -->|Fail| I[Roll back to stable image]
```

A typical workflow includes these steps:

1. Store image definitions, installation scripts, and base configurations in version control.
2. The pipeline pulls an approved base image, installs required components, and creates a new image.
3. Run tests: confirm the image boots, required services run, critical package vulnerabilities are addressed, and agents ship telemetry.
4. Tag the image with a version or build ID, store metadata, and publish the image ID.
5. Pass that ID to the Terraform pipeline as an input variable.
6. Review the change plan, deploy in waves, verify health checks, and only then expand traffic.

Avoid selecting the latest image automatically during production deployments. If an image lookup filter returns different results over time, the same Terraform configuration can produce different machines across two runs. Pin a specific ID or version, then deliberately bump the input variable once a new image passes testing.

### 2.3. Referencing Images in Terraform

The following example uses the AWS provider and `aws_instance`. The image ID is passed from the pipeline rather than looking up the latest image on every apply:

```hcl
variable "image_id" {
  description = "ID of the tested and approved image"
  type        = string
}

variable "image_version" {
  description = "Image version for deployment traceability"
  type        = string
}

variable "instance_type" {
  description = "Virtual machine type for the workload"
  type        = string
  default     = "t3.small"
}

resource "aws_instance" "app" {
  ami           = var.image_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.app.id

  vpc_security_group_ids = [aws_security_group.app.id]

  tags = {
    Name         = "app-server"
    ImageVersion = var.image_version
    ManagedBy    = "Terraform"
  }
}

output "app_instance_id" {
  value = aws_instance.app.id
}
```

Pipelines can supply variables via `-var`, a `.tfvars` file generated during deployment, or the CI/CD system's variable mechanism. Example variable file for a release:

```hcl
image_id      = "ami-0123456789abcdef0"
image_version = "2026.11.1"
instance_type = "t3.small"
```

The ID in this example is illustrative only. The actual image must exist in the right account and region, and be compatible with the instance type, CPU architecture, storage devices, and workload boot requirements.

When `ami` changes, the AWS provider typically needs to replace the instance so the new machine boots from the new image. Read the Terraform plan carefully. For services requiring high availability, deploy via Auto Scaling Groups, launch templates, rolling updates, or blue/green deployments. Never assume replacing a standalone instance will occur without disruption.

## 3. Using Configuration Management Tools

### 3.1. Role and Operation

Configuration management tools bring operating systems and software to a declared state. Popular choices include:

- **Ansible**: connects to machines via SSH or WinRM, executes playbooks, and supports idempotent task definitions.
- **Puppet**: uses agent or agentless architectures, maintaining resource state across periodic convergence runs.
- **Chef**: describes configuration via recipes and cookbooks, typically deployed through an agent.
- **Salt**: manages state and orchestrates commands across many machines.

Idempotency means running the same configuration repeatedly converges the machine toward the same desired state rather than introducing redundant changes on each run. This property is essential for retrying after network errors or partial deployment failures.

Terraform is responsible for creating machines, network addresses, permissions, and infrastructure dependencies. Configuration management is responsible for installing packages, creating configuration files, managing services, and deploying in-machine components. Terraform outputs can supply machine addresses or IDs to the configuration management step.

### 3.2. Connecting Terraform with Ansible

Example of Terraform exporting a machine's private IP address:

```hcl
output "app_private_ip" {
  description = "Private address for configuring the application machine"
  value       = aws_instance.app.private_ip
}
```

After Terraform creates the machine, the pipeline reads the output and builds an inventory for Ansible. For a single machine, a static inventory might look like:

```ini
[app]
10.0.2.15 ansible_user=ubuntu
```

In real environments, addresses should be pulled directly from outputs or dynamic inventory rather than copied manually. A simple playbook can install and enable a service:

```yaml
---
- name: Configure application hosts
  hosts: app
  become: true
  tasks:
    - name: Install application runtime
      ansible.builtin.apt:
        name: openjdk-21-jre-headless
        state: present
        update_cache: true

    - name: Ensure application service is enabled
      ansible.builtin.service:
        name: app-service
        enabled: true
        state: started
```

Package and service names are illustrative only and must match the actual OS and application. Before running the playbook, the pipeline must wait for the machine to finish booting, have proper network routing, and accept administrative connections. You can use Ansible's connection-wait mechanisms or a dedicated health check; Terraform reporting instance creation success alone does not prove SSH or internal services are ready.

A typical CI/CD flow looks like:

```text
terraform init
terraform plan
terraform apply
terraform output -json
Generate inventory from output
Wait for machine readiness
ansible-playbook -i inventory.ini configure.yml
Verify services and health endpoints
```

In production pipelines, every step must check exit codes and retain appropriate logs. If configuration fails, the system must clearly determine whether the playbook can be re-run, the image needs fixing, or the machine must be replaced. Never let a pipeline report deployment success solely because `terraform apply` completed.

### 3.3. Scoping `cloud-init` and User Data

Terraform can often pass `user_data` or similar startup data for cloud-init to perform initial configuration. This is useful for small bootstrap tasks such as setting machine identification markers, installing public certificates, registering agents, or kicking off the next configuration step.

Keep bootstrap short, inspectable, and retryable. A long script installing the entire application inside `user_data` easily turns into a hard-to-track configuration management system: errors happen after the instance is created, logs live inside the machine, and script edits can trigger resource replacement or updates depending on the provider. For complex configuration, move the work to an image pipeline or a dedicated configuration management tool.

## 4. Choosing Immutable Images or Configuration Management?

| Criterion | Immutable Image | Configuration Management Tool |
|---|---|---|
| When applied | Before machine creation | After machine startup or during ongoing operations |
| Machine state | Starts from a standardized image | Converges incrementally toward desired state |
| Consistency | High when sharing the same image version | Depends on playbooks, agents, connectivity, and task ordering |
| Startup speed | Typically faster because most components are pre-installed | Can be slower due to installation and setup at deploy time |
| Updates | Build a new image and deploy new machines | Run updated configuration on existing or new machines |
| Best suited for | Stable platforms, workloads needing fast boot and easy rollback | Frequently changing config, multi-environment differences, or ongoing state convergence |
| Operational cost | Requires build, test, and storage pipelines for image versions | Requires maintaining inventories, access rights, agents, or management connections |

Prefer immutable images when high repeatability, short boot times, patch control, and versioned machine replacement are priorities. Use configuration management when settings change often, many live machines need convergence, or environment-specific differences must be managed.

A hybrid model is often practical: the image holds the patched OS, runtime, and foundational agents; configuration management sets environment-specific values, registers services, and tunes application configs. Agree on ownership for every attribute. For example, if both the image pipeline and Ansible install or pin the same package version, the two workflows can overwrite each other's results.

## 5. Avoid Using Provisioners as the Primary Configuration Tool

Terraform provides `local-exec` and `remote-exec` provisioners to run commands locally or on remote machines. They can help in special cases, but they are not the default choice for installing and maintaining software.

Provisioners commonly carry these limitations:

- Terraform does not fully understand internal machine state produced by arbitrary commands.
- Connection or script errors can leave resources created with configuration half-applied.
- Re-running, retrying, and handling drift are less predictable than with standard Terraform resources.
- Connection details and secrets can leak in configurations, logs, or state if passed carelessly.

Prefer standardized images, cloud-init for small bootstrapping, or configuration management tools for tasks requiring convergence. Use provisioners only when no better mechanism exists and error handling, re-runs, and credential protection are clearly designed.

## 6. Managing Secrets, Versions, and Reliability

Images and machine configurations can expose sensitive information if workflows are carelessly designed. Apply these principles:

- Never bake passwords, private keys, access tokens, or long-lived credentials into images. Images can be copied and retained long after secrets are revoked.
- Never pass secrets directly via `user_data` if the platform stores this data in metadata, logs, or Terraform state. Use a secret manager and role-based access so machines fetch secrets when needed.
- Never treat `sensitive = true` as a state encryption mechanism. That attribute mainly limits display in certain outputs; state still requires a secure backend, encryption, access control, and locking.
- Use instance profiles or workload identities with least privilege instead of static credentials.
- Attach image version, commit SHA, build timestamp, and test results to metadata to trace running machines back to specific artifacts.
- Scan for vulnerabilities and verify artifact signatures or provenance per platform capabilities; schedule periodic image rebuilds to absorb OS and library patches.
- Retain the previous stable image for the rollback window while enforcing a deprecation policy for old images to avoid accumulating unsupported artifacts.

For updates, distinguish two activities: infrastructure changes and software changes. A Terraform plan shows which resources will be created, modified, or replaced; application tests and health checks confirm new machines can serve traffic. Shift traffic only after new machines pass required checks.

## 7. Sample Deployment Workflow

A workflow can be organized in this order:

1. **Define management boundaries.** List resources owned by Terraform, components baked into images, and settings managed by Ansible or an equivalent tool.
2. **Build traceable images.** Build from version-controlled definitions, pin base images and build tools, and attach a unique version.
3. **Test before release.** Launch a test machine from the image and verify services, permissions, patches, agents, and observability.
4. **Publish artifacts.** Push the image to the platform registry or catalog, recording ID, region, architecture, and build metadata.
5. **Update Terraform inputs.** Pass the approved image ID into variables, run plan, and carefully inspect changes that could replace instances.
6. **Deploy with control.** Use rolling updates or blue/green if the workload must maintain availability; cap simultaneous machine replacements.
7. **Configure remaining settings.** Once machines are ready, generate inventory and run configuration management for environment-specific values.
8. **Verify and record evidence.** Check health endpoints, logs, metrics, and actual running image versions; mark the release complete only when criteria pass.
9. **Roll back when needed.** Revert to a known-good image or configuration version, then investigate root cause before releasing again.

### Example of an Upgrade

Suppose an application is running on image `2026.10.3`. The operations team needs to apply OS patches and upgrade the runtime. The pipeline builds image `2026.11.1`, runs tests, and publishes a new AMI. The deployment pipeline updates `image_id` and `image_version` in Terraform inputs.

The Terraform plan shows existing instances need to be replaced. The operations team confirms the rolling update strategy has enough spare capacity, deploys a small batch first, and inspects health endpoints and logs. If healthy, replacement continues for the remaining batches. If unhealthy, the rollout stops and the launch template or deployment configuration is reverted to image `2026.10.3`. Do not patch the new machine manually to mask image defects; fix the build workflow or source configuration and publish the next version.

## 8. Common Issues and Remediation

| Symptom | Possible Cause | Inspection and Resolution |
|---|---|---|
| Machine runs an old image | Pipeline failed to pass new ID, used wrong workspace, or wrong region | Inspect input variables, Terraform plan, tags, and actual image ID on the machine |
| Machine created but Ansible cannot connect | Machine still booting, route/security group wrong, or SSH not ready | Check instance status, routes, network rules, and add a connection-wait step before playbook |
| Re-running playbook causes repeated changes | Tasks are not idempotent or script appends config each time | Use stateful modules, check conditions before editing, and re-run to confirm zero unexpected diff |
| Terraform plan replaces more machines than expected | Image ID, force-replacement attribute, or shared input changed | Inspect every resource in the plan, determine rollout scope, and split changes |
| Machines drift after deployment | Manual edits occurred or multiple tools manage the same attribute | Assign a single owner, move changes into canonical config, and eliminate overwrites |
| Rollout causes downtime | Replacing a standalone instance directly or lacking spare capacity | Use rolling/blue-green strategies, verify capacity, health checks, and traffic shift rules |

## 9. Design Practice

A team needs to deploy 12 application machines across staging and production. All machines require the same OS, runtime, and monitoring agents; each environment has distinct service endpoints and several custom parameters. The team wants to roll out OS patches in waves and be able to revert to the previous version if health checks fail.

Propose a design by answering these questions:

1. Which components should be packaged in the image? Which should be configured after machines boot?
2. Which metadata should the image pipeline store so Terraform deploys the exact artifact?
3. How should Terraform receive the image ID and version? What must be inspected in the plan before applying?
4. Where does Ansible or an equivalent tool get the machine list, and how does it confirm machines are ready?
5. Which rollout approach lets staging validate before production? What criteria allow proceeding to the next wave?
6. If a wave fails, which version does the team revert to, and what evidence must be preserved?

A sound solution uses a shared, tested image for the OS, runtime, and agents; Terraform creates resources and references a pinned image ID; configuration management sets environment-specific parameters; the pipeline deploys in waves and proceeds only when health checks pass. Secrets are retrieved from a secret manager using workload identity rather than stored in the image. The team retains the previous image along with metadata for rollback and traceability.

## 10. Key Takeaways

Terraform manages infrastructure lifecycles and connects resources into a system. Immutable images standardize initial machine state; configuration management brings machines to desired state after boot. Both approaches can be combined, provided every attribute has a clear owner, images are version-pinned, pipelines test before release, and machine replacement includes health checks and a rollback plan.
