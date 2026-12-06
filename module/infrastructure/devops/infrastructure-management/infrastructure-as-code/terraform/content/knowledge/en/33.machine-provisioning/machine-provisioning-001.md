# Distinguishing Infrastructure Provisioning from In-Machine Configuration and Management

When deploying a virtual machine, two groups of tasks are often lumped together. The first group provisions resources outside the machine: network interfaces, subnets, IP addresses, disks, security groups, instances, and cloud dependencies. The second group prepares the operating system and software inside the machine: creating users, installing packages, configuring services, updating files, deploying agents, and maintaining the desired configuration over time.

Terraform primarily manages the first group through providers and resources. Operating system installation and configuration are typically handled by cloud-init/user data, pre-built images, or configuration management tools such as Ansible, Chef, Puppet, and Salt. Understanding this boundary helps design repeatable, recoverable workflows and prevents turning a single apply into an unmanageable installation script.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, this lesson focuses on distinguishing the lifecycle of infrastructure resources from the lifecycle of in-machine configuration, choosing appropriate tools, and coordinating steps to produce a ready-to-serve workload.

## Objectives

After this lesson, learners can:

- Distinguish between infrastructure provisioning and machine configuration management.
- Identify what Terraform manages through resources and providers.
- Explain the role of cloud-init, user data, and image baking.
- Describe how Ansible or an equivalent tool configures the operating system after a machine is created.
- Understand why Terraform state is not a complete inventory of packages and files inside a machine.
- Identify the limitations and risks of creation-time provisioners.
- Design pipelines that separate provisioning, bootstrapping, configuration, and readiness checks.
- Handle configuration changes in an idempotent, repeatable, and verifiable manner.
- Choose between an immutable image model or a mutable configuration model suited to the workload.
- Securely manage credentials and network access between the runner and the target machine.

## 1. Two Layers of Work in the Machine Lifecycle

A VM-based workload typically has at least two layers:

| Layer | Tasks | Commonly Used Tools |
| --- | --- | --- |
| Infrastructure provisioning | Creating VMs/instances, NICs, subnets, disks, firewalls, IAM roles, load balancers, and DNS | Terraform, cloud providers, cloud APIs |
| In-machine configuration | Installing OS packages, creating users, editing files, configuring daemons, agents, runtimes, and applications | cloud-init, Ansible, Chef, Puppet, Salt, image pipeline |

For example, when creating a web server:

1. Terraform creates the instance, subnet attachment, security group, disk, and IAM role.
2. Cloud-init runs on first boot to create an administrative user, install basic packages, and set up bootstrapping.
3. Configuration management connects to the machine to configure Nginx, TLS, log agents, and service settings.
4. A readiness check confirms that the service port is open, the health endpoint works, and the machine has been added to the load balancer.

Each step has its own purpose and state. An instance in the running state does not guarantee the application is ready. Conversely, Nginx running properly does not prove that security groups, routes, or disks are managed correctly.

## 2. What Is Infrastructure Provisioning?

Infrastructure provisioning is the process of creating, modifying, and destroying the resources a workload needs to exist and connect to its surrounding environment.

For example, with an EC2 instance, Terraform can manage:

- VPC and subnets.
- Route tables and routes.
- Security groups and network interfaces.
- EC2 instances and EBS volumes.
- IAM instance profiles and role attachments.
- Load balancers, target groups, and listeners.
- DNS records.

HCL example:

```hcl
resource "aws_instance" "web" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.application.id
  vpc_security_group_ids = [aws_security_group.web.id]

  tags = {
    Name        = "web"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
```

The provider calls the cloud API to create or read the resource. Terraform compares the configuration, state, and data returned by the provider to build a plan for changes.

Terraform manages resource lifecycles by address in state. When configuration changes, the plan may propose update, replace, or destroy depending on the provider's schema and semantics.

## 3. What Is Machine Configuration Management?

Machine configuration management manages the desired state inside the operating system after the machine already exists.

Examples include:

- Ensuring the Nginx package is installed and at a supported version.
- Creating a service user with the appropriate UID, group, and directory permissions.
- Configuring Nginx files, the SSH daemon, audit agents, and log forwarding.
- Ensuring services are enabled and running.
- Updating certificates or trust stores.
- Installing runtimes such as Java, .NET, or a container runtime.
- Removing packages or configurations that are no longer permitted.

Configuration management typically requires idempotency: running it repeatedly with the same inputs must bring the machine to the same desired state without creating duplicate users or writing different file contents on each run.

Ansible, Chef, Puppet, and Salt use different agent/agentless, catalog, state, or playbook models. What they have in common is focusing on state inside the machine rather than managing the entire cloud resource graph.

## 4. Boundary of Responsibility: Terraform Is Not a Tool for Managing Every Package

Terraform can invoke certain operations inside a machine, but that does not mean Terraform is the best choice for tracking every package, service, and configuration file.

| Need | Appropriate Place to Manage |
| --- | --- |
| Creating an instance and attaching a network interface | Terraform resource |
| Attaching a disk and security group | Terraform resource |
| Creating a DNS record | Terraform resource |
| Installing packages on first boot | cloud-init/user data or baked image |
| Maintaining packages at a desired version | Configuration management or immutable image pipeline |
| Managing configuration file contents | Configuration management, image build, or artifact deployment |
| Monitoring service health | Monitoring/health check |
| Updating load balancer target membership | Terraform or deployment controller depending on lifecycle |

If you use Terraform to run package installation commands over SSH, state typically only records the resource/provisioner relationship and declared triggers; it does not automatically become a reliable inventory of every package and file inside the machine.

## 5. What Does Terraform State Record?

Terraform state binds a resource address to the actual object managed by the provider. State contains metadata and the resource attributes that the provider schema/state needs to store for refresh, plan, and apply.

State may contain some information related to machine configuration, such as:

- Instance ID, subnet ID, and private IP.
- AMI/image ID or machine size.
- User data or resource configuration attributes stored by the provider.
- Volume, NIC, role, and security group associations.

However, state is not a complete package inventory. Terraform does not automatically know which additional packages an administrator installed over SSH if those packages are not modeled as resources or tracked by another system.

This leads to two types of drift:

- **Infrastructure drift:** an instance is resized, a security group is modified, or a disk is detached outside Terraform.
- **Configuration drift:** a package, file, user, or service inside the machine is changed outside the configuration management tool.

To detect configuration drift, you need configuration management reporting, an agent/inventory, a compliance scanner, or appropriate runtime checks. A normal Terraform plan cannot prove that every file in the OS is still compliant.

## 6. Cloud-init and User Data

Cloud-init is an instance initialization mechanism commonly used on Linux cloud images. The cloud platform provides user data to the machine at boot; cloud-init reads that data and runs modules according to its configuration.

User data can be used to:

- Create users or SSH authorized keys.
- Install an initial set of packages.
- Write bootstrap configuration files.
- Start basic services.
- Register the machine with a configuration management or monitoring system.

Cloud-config example:

```yaml
#cloud-config
package_update: true
packages:
  - nginx
  - curl

write_files:
  - path: /etc/nginx/conf.d/health.conf
    owner: root:root
    permissions: "0644"
    content: |
      server {
        listen 8080;
        location /health {
          return 200 "ok";
        }
      }

runcmd:
  - [systemctl, enable, nginx]
  - [systemctl, restart, nginx]
```

Terraform can pass user data to a resource:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.application.id

  user_data = file("cloud-init.yaml")
}
```

Cloud-init is suitable for initial bootstrapping and small, controlled configurations. When installation logic becomes complex, requires frequent updates, or needs compliance reporting, consider an image pipeline or dedicated configuration management.

## 7. User Data Is Not Continuous Configuration

Many cloud images use cloud-init to process user data during instance initialization. Changing user data in Terraform does not guarantee that every script inside the machine will automatically re-run immediately on a running instance.

Exact behavior depends on:

- Cloud provider and instance type.
- Image/OS and cloud-init version.
- How the provider handles the user data attribute.
- Which cloud-init modules are configured to run once or on every boot.
- Lifecycle settings such as replacement when user data changes.

With the AWS provider, attributes related to user data changes can affect replacement behavior depending on configuration and provider version. Read the schema and documentation for the version in use before relying on that behavior.

Do not treat user data as a continuous configuration management system. If you need to ensure Nginx stays at a desired version months later, you need periodic configuration verification and convergence or redeployment from an immutable image.

## 8. Immutable Images and Mutable Configuration

There are two common approaches to preparing the operating system:

### Immutable image

Build an image that already has packages, agents, and baseline configuration installed. At deployment time, Terraform simply creates machines from the tested image.

Advantages:

- Shorter boot and bootstrap time.
- Deployment results are easily reproducible by image version.
- Less dependency on downloading packages from the Internet at boot time.
- Images can be tested before reaching production.

Limitations:

- Requires an image build, scan, test, and release pipeline.
- Images must be rebuilt when the OS or packages have vulnerabilities.
- May require rolling out new instances instead of modifying running machines directly.

Packer is commonly used to build machine images from templates and provisioners during the build phase.

### Mutable configuration

Machines are created from a base image, and configuration management installs and updates configurations at runtime.

Advantages:

- Can update a portion of configuration without rebuilding the entire image.
- Easy to apply the same playbook/state across many existing machines.
- Suitable for environments with dynamic configuration requirements.

Limitations:

- Machines can drift in state if convergence is not run periodically.
- Deployment time depends on network and package repositories.
- Credentials and connectivity to each machine must be protected.

The two models can be combined: the image contains the security baseline and agents; configuration management applies service-specific settings after the machine is provisioned.

## 9. Packer in the Provisioning Workflow

Packer builds versioned machine images. An image build pipeline can:

1. Select an approved base image.
2. Launch a temporary build environment.
3. Install packages and agents.
4. Apply the hardening baseline.
5. Run tests and vulnerability scans.
6. Produce an image artifact.
7. Attach version, metadata, and provenance.
8. Publish the image for Terraform to consume.

Terraform references the image ID or image version via an input variable:

```hcl
variable "ami_id" {
  type        = string
  description = "ID of the tested and approved image"
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

Avoid having every Terraform apply build a different image if the goal is reviewable plans and repeatable deployments. Images should be built and published as independent artifacts, then pinned by version/ID in the deployment configuration.

## 10. Configuration Management with Ansible

Ansible typically connects to machines over SSH or WinRM and applies playbooks. Terraform can export machine addresses via outputs, or the pipeline can pull inventory from the cloud API.

Playbook example:

```yaml
---
- name: Configure web servers
  hosts: web
  become: true
  tasks:
    - name: Ensure nginx is installed
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure nginx is enabled and running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
```

Ansible modules like `package` and `service` describe desired state. When re-run, Ansible only makes the changes needed to converge state.

A pipeline can:

1. Have Terraform create instances and networking.
2. Have Terraform output instance IDs or private IPs.
3. Have the pipeline generate inventory for Ansible.
4. Have Ansible configure the OS and services.
5. Run smoke tests to confirm the application works.
6. Mark the deployment complete in the pipeline.

Do not place private keys or passwords in Terraform outputs. Use SSH certificates, short-lived credentials, or a secret manager to authorize the configuration step.

## 11. Other Configuration Management Tools

| Tool | High-Level Model | Best Suited For |
| --- | --- | --- |
| Ansible | Agentless, playbooks/tasks, typically over SSH/WinRM | Configuring small to large fleets, workflow-based automation |
| Chef | Agent and recipes/cookbooks | Continuous configuration management at large scale |
| Puppet | Agent/catalog and desired state | Periodic configuration convergence, long-lived fleet management |
| Salt | States and remote execution, optional agent | System management and distributed automation |
| cloud-init | Bootstrap via cloud image and user data | First-time initialization at instance boot |
| Packer | Build images before deployment | Standardizing OS images and immutable infrastructure |

Tool selection depends on fleet scale, operating systems, convergence requirements, network access, operating model, and team skills. There is no need to use multiple tools for the same responsibility if they overlap in managing the same files or packages.

## 12. Why Provisioners Should Not Be the Default Choice

Terraform provides provisioners such as `local-exec` and `remote-exec` to run commands when creating or destroying a resource. They are useful in special situations, but they have limitations:

- Terraform does not fully model the internal machine state produced by arbitrary commands.
- Commands may not be idempotent.
- Mid-execution failures make it hard to determine how far machine changes progressed.
- SSH/WinRM connectivity, keys, and network paths become dependencies of `apply`.
- Provisioners may re-run on lifecycle triggers or replacement, causing unpredictable side effects.
- Debugging and testing are usually harder than with structured configuration management.

HashiCorp recommends preferring cloud-init or image management over provisioners whenever possible. If a provisioner is needed, limit its scope, handle errors explicitly, and do not rely on it for continuous configuration maintenance.

## 13. `remote-exec` Example and Risks

The following example illustrates syntax only and is not a default deployment pattern:

```hcl
resource "aws_instance" "legacy" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  provisioner "remote-exec" {
    inline = [
      "sudo apt-get update",
      "sudo apt-get install -y nginx",
      "sudo systemctl enable nginx"
    ]

    connection {
      type        = "ssh"
      user        = "ubuntu"
      host        = self.private_ip
      private_key = var.bootstrap_private_key
    }
  }
}
```

This example has issues that must be resolved before use:

- The runner must be able to route to the instance's private IP.
- The security group must allow SSH from the runner or bastion.
- Private keys are sensitive data and can enter Terraform state or logs if mishandled.
- Package repositories must be reachable from the target machine.
- Installation commands must be safe to re-run.
- Terraform does not accurately track package versions after the command finishes.

If `remote-exec` fails after the instance has already been created, the instance may still exist. Terraform does not automatically undo every side effect or roll back all installations inside the machine.

## 14. How `local-exec` Differs from `remote-exec`

- `local-exec` runs commands on the machine/runner executing Terraform.
- `remote-exec` runs commands on the target machine over the declared connection.

`local-exec` is often used to call external scripts or tools, such as generating an artifact or notifying another system. It does not run inside the newly created VM itself.

Conceptual example:

```hcl
resource "terraform_data" "notify" {
  input = aws_instance.web.id

  provisioner "local-exec" {
    command = "echo instance-created"
  }
}
```

Do not use this echo/command example as a configuration management mechanism. If a pipeline needs to invoke Ansible or a deployment system, it is usually better for pipeline orchestration to invoke it directly after the Terraform stage completes so retries, logs, and status are clear.

## 15. Terraform Dependency Graph and Machine Configuration Steps

Terraform's dependency graph orchestrates resource operations within a root module. It does not automatically orchestrate external pipelines like Ansible or Packer unless the pipeline declares those dependencies.

Example deployment flow:

```mermaid
flowchart TD
    A[Build and scan machine image] --> B[Terraform plan]
    B --> C[Review and apply infrastructure]
    C --> D[Wait for instance readiness]
    D --> E[Generate inventory]
    E --> F[Run configuration management]
    F --> G[Run smoke and security tests]
    G --> H[Register workload in service]
```

Steps must have clear completion conditions. Do not treat successful resource creation as proof that cloud-init has finished or that the application is ready.

## 16. Bootstrap and Readiness

Bootstrap is the minimal preparation required for a machine to join the next management stage. Readiness confirms that the machine meets the conditions to serve a workload.

For example, bootstrap may:

- Register the machine with an inventory.
- Install a configuration management agent.
- Configure a trust store or proxy.
- Fetch non-sensitive bootstrap configuration.
- Send a heartbeat to the control plane.

Readiness may require:

- Instance health checks passing.
- Cloud-init completing without errors.
- SSH/WinRM or the agent management channel being available.
- Required packages/services being installed.
- Health endpoints returning the expected response.
- Security baseline and monitoring agents operating.

Readiness checks must run from an appropriate location. A successful HTTP request from the runner does not prove that every client or load balancer has a valid network path.

## 17. Idempotency and Convergence

Configuration management should describe desired state rather than merely executing a one-off sequence of commands.

Example of a non-idempotent command:

```bash
echo "server { listen 80; }" >> /etc/nginx/conf.d/site.conf
```

If run multiple times, the same line can be appended repeatedly.

Example of declaring desired state with Ansible:

```yaml
- name: Ensure application configuration is present
  ansible.builtin.copy:
    src: files/site.conf
    dest: /etc/nginx/conf.d/site.conf
    owner: root
    group: root
    mode: "0644"
    backup: true
```

This task describes the target file and required metadata. When the content is already correct, subsequent runs do not need to modify the file.

Convergence is the process of bringing the actual system into the desired state. For large fleets, you must define run frequency, drift detection, rollout strategy, and handling of offline machines.

## 18. Managing Secrets During In-Machine Configuration

Machine configuration often requires credentials to access package registries, secret managers, databases, or internal systems. Do not embed long-lived secrets in:

- User data or cloud-init scripts.
- Committed Terraform source or `.tfvars` files.
- Plaintext Ansible playbooks or inventories.
- Command lines or shell history.
- Bootstrap logs or cloud-init output.
- Shared image artifacts.

Prefer:

- Instance roles/managed identities or workload identities.
- Secret managers issuing short-lived credentials.
- SSH certificates or ephemeral access.
- Runtime secret injection with least privilege.
- Encrypted state and restricted access to read state/plans.

User data may be stored in metadata or state depending on the platform/provider. Treat user data as readable by principals with appropriate permissions in the cloud or Terraform state; do not place passwords or tokens directly in it.

## 19. Network Access Between Runner and Target Machine

Agentless configuration management like Ansible requires connectivity from the runner to the target. These paths differ from provider API connectivity.

Examples:

| Connection | Source | Destination | Purpose |
| --- | --- | --- | --- |
| Provider API | Terraform runner | Cloud API | Create and read instances |
| Backend | Terraform runner | State backend | Read/write state and locking |
| SSH | Config runner/bastion | VM private IP | Configure Linux |
| WinRM | Config runner/bastion | Windows VM | Configure Windows |
| Agent control | VM | Configuration management service | Receive policy/catalog or report status |

Do not open SSH/WinRM to the entire Internet just to simplify automation. Use private networks, bastions, VPNs, an agent pull model, or an appropriate service control plane. Restrict source CIDRs and OS account permissions.

## 20. Does a Configuration Change Require Replacing the Instance?

Not every change inside a machine requires replacing the instance.

| Change | Common Handling |
| --- | --- |
| Modifying an Nginx config file | Configuration management or deployment |
| Minor package update | Configuration management or image rollout depending on policy |
| Major OS version upgrade | Usually build a new image and replace/roll out |
| Changing instance type | Terraform update/replace depending on provider and attributes |
| Changing subnet | May require replacing network interface/instance depending on cloud and resource |
| Changing base image | Usually roll out new instances from the new image version |
| Updating runtime secrets | Secret manager/rotation; does not necessarily replace the machine |

The decision depends on in-place update capability, immutability requirements, downtime tolerance, and rollback capability. For production, roll out in small batches with health checks before replacing the entire fleet.

## 21. Instance Lifecycle and Configuration Drift

Terraform can detect certain changes to resource attributes through provider refresh. However, changes inside the OS—such as manually upgraded packages, edited configuration files, or disabled services—may not appear in the plan.

Configuration management can detect drift in its own ways:

- Running periodically and comparing desired state against machine state.
- Agents reporting inventory and compliance status.
- Running audit scripts or vulnerability scanners.
- Marking non-compliant nodes and removing them from load balancers.
- Reapplying configuration or replacing nodes according to policy.

Do not assume Terraform refresh can replace an agent or configuration inventory. Define which system is the source of truth for each type of state.

## 22. Avoiding Multiple Tools Managing the Same Attribute

If Terraform, cloud-init, and Ansible all edit the same file or service, they can overwrite each other.

Example:

- cloud-init writes `/etc/ssh/sshd_config`.
- Ansible replaces the same file according to the baseline.
- A script in user data runs again and overwrites Ansible's values.

The result depends on execution order and reboot timing. To avoid this:

- Assign a single owner for each file, package, and service.
- Use cloud-init for minimal bootstrapping.
- Move long-term configuration to configuration management or the image.
- Explicitly document the order and conditions between stages.
- Prevent user data from repeatedly modifying configuration managed by another tool.

## 23. Windows Machine Provisioning

For Windows VMs, Terraform still manages infrastructure such as instances, NICs, disks, subnets, and security groups. Inside Windows, you can use:

- EC2Launch or the image/cloud bootstrap mechanism.
- PowerShell DSC.
- Ansible over WinRM.
- Chef/Puppet agents.
- Golden images built with Packer.

Workflows must account for WinRM certificates, firewall rules, domain joining, service accounts, and local administrator privileges. Do not expose WinRM publicly so a runner can connect directly.

For example, DSC can declare the desired state of packages, services, or Windows features. Use securely managed credentials or domain identities and do not write plaintext secrets into Terraform variables or user data.

## 24. Updating OS and Packages Across the Lifecycle

OS patching is an ongoing operational responsibility. It can be performed via:

- Scheduled image pipelines building updated images.
- Configuration management running patch policies during maintenance windows.
- Cloud-native patch management services.
- Rolling replacement to introduce new machines before retiring old ones.

Terraform can swap the image ID or update a launch template/instance group configuration to trigger a rollout. It does not automatically ensure packages inside running machines stay updated if packages are not modeled as resources.

Distinguish patching from provisioning: provisioning creates the foundation for the workload to run; patching maintains the OS and packages according to policy throughout the lifecycle.

## 25. End-to-End Pipeline Example

An application machine deployment pipeline can be divided into:

| Stage | Action | Completion Criteria |
| --- | --- | --- |
| Image build | Packer builds, scans, and tests image | Image is versioned and approved |
| Infrastructure plan | Terraform init/validate/plan | Plan is reviewed |
| Infrastructure apply | Create network, instance, disk, IAM | Resources exist and state is updated |
| Bootstrap | cloud-init or user data | Bootstrap status complete |
| Configuration | Ansible/DSC/agent | Desired state applied |
| Verification | Smoke tests, compliance, and monitoring | Health checks pass |
| Release | Add target to load balancer/service | Traffic shifted per rollout policy |

If a stage fails, the pipeline needs to know which resources have been created and how far machine configuration progressed. Do not automatically run destroy as a default rollback if data or shared resources are involved.

## 26. Rollback and Recovery

Infrastructure rollback and in-machine configuration rollback can be two separate operations.

- Infrastructure: shift traffic back to old targets, restore routes, or revert to the previous launch template version.
- Image: redeploy the previous image version if the new image has defects.
- Configuration: reapply a known-good configuration version or use backup files.
- Application: roll back the artifact or release version.
- Secret: rotate or restore a secret version according to policy.

Before rollout, ensure you have:

- The previous image/version still available.
- Version-controlled configuration and traceable artifacts.
- Snapshots/backups for data that must be preserved.
- Health checks and rollout halt criteria.
- An owner authorized to decide on rollback.
- A way to verify state and remote infrastructure after rollback.

Terraform state does not store a complete copy of the OS or configuration files for machine rollback. Manage images, configuration artifacts, and data backups separately.

## 27. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Terraform apply passes but application is not running | Instance created, but bootstrap/configuration not finished | Add readiness checks and a dedicated configuration stage. |
| User data changed but packages did not update | Cloud-init runs only per boot/instance semantics | Use configuration management or replace per image policy. |
| Provisioner timeout | Runner cannot route to target or SSH/WinRM is blocked | Check network path from runner, bastion, and firewall. |
| Apply failed but instance still exists | Resource was created before provisioner failed | Inspect state/remote objects, fix configuration, and run a new plan. |
| Package drift does not appear in Terraform plan | Packages are not modeled by provider resources | Use configuration management, inventory, or a compliance scanner. |
| cloud-init and Ansible overwrite the same file | Ownership not clearly separated | Assign one tool to own the file and separate bootstrap from long-term config. |
| Secret appears in user data | Credentials embedded directly in bootstrap | Revoke/rotate secret; use workload identity or a secret manager. |
| New machine cannot install packages | Package repository/DNS/proxy unreachable | Check egress or use an image with pre-installed packages. |
| Machines behave differently across deploys | Image or package versions not pinned | Pin image, package sources, and configuration versions. |
| Destroying instance causes data loss | Disk/data lifecycle not separated | Use separate volume/data resources, backups, and review destroy plans. |

## 28. Tool Selection Checklist

Before deciding between Terraform, cloud-init, images, or configuration management, ask:

- Is this a cloud resource or state inside the OS?
- Does the state need to be managed once or converged periodically?
- Is post-deployment inventory of packages/files/services required?
- Can the configuration be pre-built into an image?
- Will machines be replaced frequently?
- Does the runner have secure network access to targets?
- How are credentials issued and revoked?
- Is the tool idempotent and does it report status?
- Is there a clear owner for each package/file/service?
- When a rollout fails, can you revert to the previous image/configuration version?

## 29. Hands-On Exercise

Design a cloud web server using Terraform and an in-machine configuration tool. No production resources need to be created; you can complete this using diagrams, HCL, and sample playbooks.

Requirements:

- Terraform creates the subnet, security group, instance, and IAM role.
- An image or cloud-init prepares the OS baseline.
- Ansible installs Nginx, writes the configuration file, and ensures the service is running.
- A readiness check verifies the health endpoint.
- The pipeline adds the instance to the load balancer only after configuration completes.

Steps:

1. Draw a diagram of the resources managed by Terraform and the steps running inside the VM.
2. Write input variables for image ID, instance type, subnet, and environment.
3. Write HCL to create the instance and attach minimal bootstrap user data.
4. Write an Ansible playbook describing the desired state of packages and services.
5. Identify which endpoints the runner must reach for the backend, provider API, and target.
6. Specify which data must never be written into user data, state, outputs, or logs.
7. Design the readiness check and the condition for adding the machine to the load balancer.
8. Describe how to update Nginx without replacing all network resources.
9. Describe how to build a new image when a major OS version upgrade is needed.
10. Design a rollback for image/configuration and explain which parts Terraform state cannot restore.

### Analysis Questions

- If Terraform creates the instance successfully but Ansible fails, what might the state of the infrastructure and machine look like?
- If a package is installed manually over SSH, will Terraform detect the drift?
- When should configuration be moved from user data to an image pipeline?
- How do you ensure cloud-init does not overwrite files managed by Ansible?
- Why should `remote-exec` not be used for all installation tasks?

## Self-Check

- How does infrastructure provisioning differ from machine configuration management?
- Which resources does Terraform manage when creating a virtual machine?
- What types of tasks are cloud-init and user data suited for?
- Why is user data not a continuous configuration management mechanism?
- How does Packer support the immutable image model?
- How does Ansible idempotency help when configuring machines?
- Why is Terraform state not a package inventory?
- What risks do provisioners pose to apply and state?
- What network access does a runner need to configure machines via SSH/WinRM?
- How do you separate ownership so Terraform, cloud-init, and Ansible do not overwrite each other?
- How do image rollback, configuration rollback, and infrastructure rollback differ?

## References

- Terraform provisioners: https://developer.hashicorp.com/terraform/language/resources/provisioners/syntax
- Terraform remote-exec: https://developer.hashicorp.com/terraform/language/resources/provisioners/remote-exec
- AWS EC2 user data: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/user-data.html
- cloud-init documentation: https://cloudinit.readthedocs.io/
- Ansible documentation: https://docs.ansible.com/
- Packer documentation: https://developer.hashicorp.com/packer/docs
