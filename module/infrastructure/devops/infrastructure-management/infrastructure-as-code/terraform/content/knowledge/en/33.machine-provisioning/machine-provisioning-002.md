# Using User Data or cloud-init for Appropriate Initialization

## 1. Role of User Data and cloud-init

When creating a virtual machine, Terraform can declare CPU, memory, image, network interfaces, and disks. However, a newly launched instance usually still needs operating system and application configuration steps: installing packages, creating directories, writing configuration files, enabling services, registering monitoring agents, or fetching runtime configuration.

On Amazon EC2, **user data** is the mechanism for passing data or scripts into an instance at launch. On many Linux images, **cloud-init** reads user data and performs initialization tasks across boot stages. User data is the input; cloud-init is one of the components capable of interpreting and executing that input.

These mechanisms are suited for initial bootstrapping and small, repeatable configurations. They do not completely replace image baking, configuration management, or orchestration systems when machines require continuous configuration changes throughout their lifecycle.

## 2. Choosing the Right Tool for Each Configuration Layer

| Mechanism | Best Suited For | Example |
| --- | --- | --- |
| Machine image | Base software and stable, shared configuration | Patched OS, runtime, standard agents |
| EC2 user data | Per-instance or per-launch bootstrapping | Writing environment configuration, invoking init scripts |
| cloud-init | Modular, boot-stage Linux configuration | Installing packages, writing files, creating users, running commands |
| Configuration management | Long-term, repeated, state-controlled configuration | Ansible, Puppet, Chef, or internal tools |
| Application deployment system | Releasing and updating applications | CI/CD, container platforms, deployment agents |

A common architectural pattern is to bake base software into the image, use cloud-init to configure environment-specific values and register the machine into management systems, and let the deployment system manage the application lifecycle.

Avoid putting entire heavy installation workflows, multi-gigabyte downloads, or data migrations into user data. Overly long bootstrapping increases instance readiness time and makes startup failures harder to investigate.

## 3. User Data Lifecycle on EC2

On Linux images with cloud-init, user data is typically processed during boot stages. Cloud-init modules can execute at different stages, such as detecting the datasource, configuring networking, configuring the system, and running final-stage tasks.

With standard shell script user data, cloud-init usually executes the script once per instance. Rebooting the machine does not mean the script will automatically re-run. Cloud-init offers other mechanisms such as per-boot or boothook, but they have distinct semantics and should only be used when genuinely needed.

On Windows EC2, user data processing depends on the image and agents such as EC2Launch/EC2Launch v2. Do not assume Linux cloud-config syntax will run directly on Windows. Check the documentation for the image and agent in use.

Key points to remember:

- User data is not a continuous configuration monitoring daemon.
- A first-boot script may not re-run after a reboot.
- Changing user data in Terraform does not guarantee the configuration is applied as intended on a running instance.
- To achieve repeatable changes and state convergence, you need idempotent scripts or an appropriate configuration tool.

## 4. Common User Data Formats

cloud-init detects content format based on the header and user data metadata. Common formats include:

| Format | Indicator | Purpose |
| --- | --- | --- |
| Shell script | Starts with `#!` such as `#!/bin/bash` | Run sequential bootstrap commands |
| cloud-config | Starts with `#cloud-config` | Declare packages, files, users, services, and commands |
| MIME multipart | MIME header with multiple parts | Combine cloud-config, shell scripts, and other content |
| boothook | `#cloud-boothook` | Very early boot tasks; requires clear understanding of run frequency |
| Include | `#include` | Fetch additional content from specified sources; requires source and availability control |

Choose the simplest format that meets the need. When managing multiple configuration files and packages, cloud-config is often easier to read and more structured than a long shell script.

## 5. Shell Script User Data

Example script to bootstrap a Linux machine and install Nginx:

```bash
#!/bin/bash
set -euo pipefail

if ! command -v nginx >/dev/null 2>&1; then
  if command -v dnf >/dev/null 2>&1; then
    dnf install -y nginx
  elif command -v yum >/dev/null 2>&1; then
    yum install -y nginx
  elif command -v apt-get >/dev/null 2>&1; then
    apt-get update
    DEBIAN_FRONTEND=noninteractive apt-get install -y nginx
  else
    echo "Unsupported package manager" >&2
    exit 1
  fi
fi

systemctl enable nginx
systemctl start nginx
```

The script checks whether the package exists before installing to reduce redundant work. This example still needs to be tailored to the Linux distribution, repositories, and your organization's package management practices. `set -euo pipefail` helps certain errors fail the script early, but it does not replace checking the result of each step.

Avoid assuming every image uses the same package manager or service name. When using Amazon Linux, Ubuntu, or custom images, verify package and service names in the corresponding image.

## 6. cloud-config for Declaring Packages, Files, and Services

cloud-config allows declaring configuration steps in structured YAML:

```yaml
#cloud-config
package_update: true
packages:
  - nginx

write_files:
  - path: /etc/nginx/conf.d/health.conf
    owner: root:root
    permissions: '0644'
    content: |
      server {
        listen 8080;
        location /health {
          return 200 'ok';
        }
      }

runcmd:
  - [systemctl, enable, nginx]
  - [systemctl, restart, nginx]
```

`packages` requires reachable package repositories. `write_files` creates files with the declared owner and permissions. `runcmd` executes commands in the final stage of cloud-init; commands run in the root context on typical Linux images.

This example assumes Nginx and systemd are present on the image. Validate cloud-config syntax with the tooling of the image's cloud-init version and verify configuration file validity before restarting services.

## 7. Creating Users and Configuration Files with Control

cloud-config can create users, add public SSH keys, and set directory permissions. Example:

```yaml
#cloud-config
users:
  - default
  - name: deploy
    gecos: Deployment user
    groups: [adm]
    shell: /bin/bash
    sudo: ["ALL=(ALL) NOPASSWD:/usr/bin/systemctl restart example-app"]
    ssh_authorized_keys:
      - ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExamplePublicKey deploy@example

write_files:
  - path: /etc/example-app/environment
    owner: root:root
    permissions: '0640'
    content: |
      APP_ENV=staging
      LOG_LEVEL=info
```

The SSH key in the example is a public placeholder. Never put private keys or passwords into user data. Sudo configuration should be scoped to specific commands; do not grant `NOPASSWD:ALL` merely to simplify bootstrapping.

If the user or file already exists in the image, explicitly determine whether cloud-init will update or preserve it based on the module and configuration. Do not use user data to replace centralized identity management.

## 8. Passing User Data into `aws_instance`

With the AWS provider, `aws_instance.user_data` accepts text user data content; the provider handles the necessary encoding when sending it to the API. Example using `templatefile`:

```hcl
variable "app_environment" {
  type        = string
  description = "Application environment"
}

locals {
  user_data = templatefile("${path.module}/templates/bootstrap.sh.tftpl", {
    app_environment = var.app_environment
  })
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.private_subnet_id

  user_data = local.user_data
}
```

Separating templates into files keeps HCL readable and allows independent script review. `templatefile` only substitutes variables in the template; it does not check shell syntax or guarantee script safety.

## 9. Passing User Data into a Launch Template

With `aws_launch_template`, the `user_data` attribute expects Base64-encoded content:

```hcl
resource "aws_launch_template" "app" {
  name_prefix   = "app-"
  image_id      = var.ami_id
  instance_type = var.instance_type

  user_data = base64encode(templatefile("${path.module}/templates/cloud-init.yaml.tftpl", {
    app_environment = var.app_environment
  }))
}
```

Distinguish between the two cases to avoid double encoding:

- `aws_instance.user_data`: pass text content per the provider schema.
- `aws_launch_template.user_data`: pass a Base64 string per the launch template API.

Base64 is encoding, not encryption. Anyone with permission to read user data from metadata/API or read the relevant Terraform state/plan can decode the content. Do not use Base64 to protect secrets.

## 10. Using `templatefile` Safely

Templates help inject environment-specific values without duplicating nearly identical files:

```bash
#!/bin/bash
set -euo pipefail

APP_ENV='${app_environment}'
install -d -m 0755 /opt/example-app
printf 'APP_ENV=%s\n' "$APP_ENV" > /etc/example-app.env
```

In Terraform:

```hcl
locals {
  rendered_user_data = templatefile("${path.module}/templates/bootstrap.sh.tftpl", {
    app_environment = var.app_environment
  })
}
```

Pass only validated, controlled values. If a variable could contain shell metacharacters, do not interpolate it directly into shell commands without proper context-aware escaping/validation. For complex configurations, prefer a structured configuration format and appropriate parser rather than arbitrary shell string concatenation.

Do not pass passwords, tokens, or private keys into template variables. Interpolated values can end up in user data, Terraform state, saved plans, instance metadata, or bootstrap logs.

## 11. Size and Complexity Limits

EC2 limits standard user data to 16 KiB prior to Base64 encoding. When content exceeds the limit, the API may reject the request or the configuration may not be delivered as expected. Verify current service and provider limits before releasing.

If bootstrapping grows long:

- Bake stable packages and scripts into the AMI.
- Store non-sensitive scripts in a versioned artifact/repository with integrity checks.
- Download scripts from an internal endpoint authenticated via the instance role.
- Split the process into a small bootstrap phase and retryable deployment steps.
- Avoid downloading scripts from public URLs without checksum or signature verification.

Do not use user data as storage for large files or binary payloads. That slows down booting, complicates auditing, and can hit API size limits.

## 12. Designing Idempotent Scripts

Idempotent means that running the same step multiple times does not leave the system in an invalid state or produce unnecessary side effects. Even though standard user data only runs once, scripts should still be safe if re-invoked by an operator or a retry mechanism.

Some techniques:

- Check packages/services/files before creating or installing them.
- Use `install -d` rather than assuming a directory does not yet exist.
- Write files with deterministic content and explicit permissions.
- Avoid creating duplicate users or rules on every run.
- Check command exit codes and stop on genuine failures.
- Use locks or concurrency guards if multiple actors can run.
- Separate retryable steps from irreversible ones such as data migrations.

Example of writing a file declaratively to a desired state:

```bash
install -d -m 0755 /etc/example-app
cat > /etc/example-app/app.conf <<'EOF'
environment=staging
log_level=info
EOF
chmod 0640 /etc/example-app/app.conf
chown root:root /etc/example-app/app.conf
```

The file-writing commands can run multiple times with the same outcome. However, before restarting the application, validate the configuration and consider restarting only when the content changes.

## 13. Separating Bootstrap from Long-Term Configuration

Bootstrap should complete only the minimal steps required for the machine to join the system:

1. Verify the operating system and environment metadata.
2. Install or enable required foundational agents.
3. Create directories and non-sensitive configuration files.
4. Set up permissions and service accounts.
5. Register the instance with management/monitoring systems.
6. Report readiness status to the deployment system.

Subsequent application changes should be deployed by CI/CD or configuration management. If every release requires editing user data and replacing instances, deployment times and operational risk increase.

For workloads requiring fast recreation, consider building an immutable AMI containing tested runtimes and packages. User data then only receives environment configuration instead of reinstalling the entire stack on every launch.

## 14. Do Not Put Secrets in User Data

User data is not a secret store. On EC2, user data can be read via instance metadata/API by principals with appropriate permissions; content can also appear in Terraform state/plans or cloud-init logs.

Do not pass directly:

- Database passwords.
- Long-lived API tokens or cloud access keys.
- Private SSH keys or TLS private keys.
- Registry or artifact repository credentials.
- Long-lived secret manager tokens.

Instead, attach an IAM instance profile/role with least privilege so the machine fetches secrets at runtime from AWS Secrets Manager, Systems Manager Parameter Store, or an equivalent service. When using workload identity, scope the role to specific resources and actions, and enable auditing and rotation.

Do not assume `sensitive = true` or `base64encode()` protects user data. `sensitive` primarily masks certain Terraform display outputs; Base64 only changes data representation. Secrets can still be stored or read elsewhere.

## 15. IAM and Runtime Access Permissions

If bootstrap needs to download artifacts or fetch configuration, use an instance role rather than embedding access keys in the script.

Example attaching an instance profile:

```hcl
resource "aws_iam_instance_profile" "app" {
  name = "application-instance-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.app.name

  user_data = local.user_data
}
```

The IAM role needs a policy allowing access only to the exact secrets/artifacts and logs/metrics required. Do not grant `AdministratorAccess` just to make a bootstrap script work.

If the instance uses IMDS, enforce IMDSv2 per security requirements and configure a hop limit appropriate to the environment. Applications inside containers or separate network namespaces may require separate evaluation of metadata endpoint access.

## 16. Network Dependencies During Bootstrapping

cloud-init may need access to package repositories, artifact registries, secret managers, DNS, or management endpoints. An instance in a private subnet does not automatically have connectivity to those services.

Before using user data to fetch packages or scripts, check:

- Required route tables and NAT/proxy or VPC endpoints.
- DNS resolvers and endpoint hostnames.
- Security groups, NACLs, and egress firewall rules.
- IAM permissions and endpoint policies.
- TLS certificate trust and system time.
- Whether package repositories are available in the region/network.
- Whether target services are ready before bootstrap calls them.

If bootstrap relies on the public Internet, consider an internal mirror or private endpoints to reduce variability and attack surface. Use backoff retries for transient errors; do not retry indefinitely when credentials or policies are wrong.

## 17. User Data Changes and Instance Lifecycle

Changing user data in Terraform does not behave identically across all resources and providers. With AWS `aws_instance`, the provider offers the `user_data_replace_on_change` option to control whether changing user data requires replacing the instance. When replacement is not enabled, changes may cause a stop/start depending on provider semantics; check the documentation for your exact AWS provider version and review the plan before applying.

Example:

```hcl
resource "aws_instance" "app" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  user_data                   = local.user_data
  user_data_replace_on_change = true
}
```

When `user_data_replace_on_change` is enabled, user data changes can create a new instance and destroy the old one according to the Terraform plan. Ensure appropriate health checks, load balancer draining, and data persistence strategies are in place before applying.

Do not enable replacement for machines with tightly coupled stateful data without designing migration first. For machines in an ASG, manage rollouts via launch template versions and instance refresh rather than manipulating individual instances manually.

## 18. User Data in Launch Templates and Auto Scaling Groups

When user data resides in a launch template, changing its content creates a new launch template version. The ASG can reference `$Latest`, `$Default`, or a specific version. However, having the ASG reference a new version does not automatically guarantee that all running instances are replaced immediately.

You can configure instance refresh to roll out instances according to policy:

```hcl
resource "aws_autoscaling_group" "app" {
  name                = "application-asg"
  min_size            = 2
  desired_capacity    = 2
  max_size             = 6
  vpc_zone_identifier = var.private_subnet_ids

  launch_template {
    id      = aws_launch_template.app.id
    version = aws_launch_template.app.latest_version
  }

  instance_refresh {
    strategy = "Rolling"

    preferences {
      min_healthy_percentage = 75
      instance_warmup        = 180
    }
  }
}
```

This example illustrates the structure only; select `min_healthy_percentage`, warmup, checkpoints, and `skip_matching` based on actual SLOs, health checks, and capacity. Verify provider/ASG version behavior to avoid triggering unintended refreshes on every plan.

Before rolling out, verify that new instances can complete bootstrap, register with the target group, and pass health checks. Maintain sufficient capacity during replacement and have a plan to halt or roll back if new instances are unhealthy.

## 19. Windows User Data

Windows EC2 typically uses EC2Launch or the image's corresponding agent to process user data. Some images support PowerShell syntax such as:

```powershell
<powershell>
$ErrorActionPreference = "Stop"

New-Item -ItemType Directory -Force -Path "C:\ProgramData\ExampleApp" | Out-Null
Set-Content -Path "C:\ProgramData\ExampleApp\environment.txt" -Value "staging"

if (Get-Service -Name "ExampleService" -ErrorAction SilentlyContinue) {
    Set-Service -Name "ExampleService" -StartupType Automatic
    Start-Service -Name "ExampleService"
}
</powershell>
```

Syntax and execution frequency depend on the EC2Launch version, agent configuration, and image metadata. Check Windows image documentation to know whether user data runs on initial launch, every boot, or per task configuration; do not assume Linux cloud-init behavior applies.

PowerShell scripts also need to be idempotent, check exit statuses, and avoid writing secrets to transcripts or logs. Follow your organization's standards for execution policy and system permissions.

## 20. Syntax Checking and Pre-Deployment Testing

Before putting user data into production:

1. Check HCL with `terraform fmt` and `terraform validate`.
2. Render the template with sample values and review the final output.
3. For cloud-config, use `cloud-init schema` if the image's cloud-init version supports it.
4. Check shell scripts with `shellcheck` or an appropriate linter if available in your workflow.
5. Launch a test instance in a sandbox or test account.
6. Verify packages, files, permissions, users, and services after boot.
7. Test rebooting to verify tasks do not re-run unexpectedly.
8. Simulate network/package repository failures and verify retry/failure behavior.
9. Inspect logs, metadata, and state to ensure no secrets are exposed.
10. Verify whether user data changes trigger stop/start or replacement as expected.

Do not test bootstrap scripts directly in production just to see if syntax is valid. Use disposable images and dummy data in an isolated environment.

## 21. Monitoring and Diagnosing cloud-init

On Linux systems with cloud-init, the following commands and files are commonly useful:

```bash
cloud-init status --long
sudo cloud-init analyze show
sudo tail -n 200 /var/log/cloud-init.log
sudo tail -n 200 /var/log/cloud-init-output.log
sudo journalctl -u cloud-final --no-pager
```

Paths and commands may vary by image and cloud-init version. `cloud-init.log` holds detailed module logs; `cloud-init-output.log` typically contains task stdout/stderr. Check the system journal and package manager/service logs as well when needed.

When bootstrap fails, check in order:

- Was user data passed properly and in the right format?
- Did cloud-init recognize and parse the content?
- Which stage did the module run in, and did it execute?
- Are package repositories, DNS, and network paths reachable?
- Does the IAM role have the required permissions?
- Do the commands match the distribution and service manager?
- Are file permissions, disk space, and filesystems adequate?
- Did the script exit early due to `set -e` or a non-zero command exit code?

On Windows, inspect the EC2Launch/agent logs in the directory defined by the image version and check the Windows Event Log. Do not apply Linux log paths to Windows.

## 22. Common Errors

| Error | Cause | Resolution |
| --- | --- | --- |
| Script does not run | Invalid format, missing shebang, or cloud-init inactive | Inspect user data and cloud-init status/logs |
| Script re-runs unexpectedly on every reboot | Using per-boot/boothook or non-default agent configuration | Check module and frequency semantics |
| Script runs only once despite wanting updates | User data is not continuous configuration management by default | Use a configuration tool or deployment agent |
| `terraform init/plan` does not show expected changes | Resource/provider has specific user data semantics | Check diff, provider version, and replace-on-change attributes |
| New launch template created but old machines keep running | No instance refresh/rollout configured | Configure instance refresh and health checks |
| Package install timeout | Missing route, DNS, NAT/endpoint, or repository failure | Verify network/IAM and use an appropriate mirror |
| cloud-config YAML parse error | Incorrect indentation, data types, or schema | Validate against the image's cloud-init version |
| User data exceeds size limit | Script/template too large | Bake into AMI or download verified artifacts |
| Secret appears in metadata/logs/state | Secret interpolated into user data or commands | Rotate secret and switch to runtime retrieval |
| Script succeeds on one distro but fails on another | Package manager/service names differ | Pin image family and test each image |

## 23. User Data / cloud-init Design Checklist

- [ ] User data only handles necessary bootstrapping, not the entire configuration management system.
- [ ] Appropriate format selected: shell, cloud-config, MIME, or Windows user data.
- [ ] Execution frequency and post-reboot behavior of the image/agent are understood.
- [ ] Scripts include error checking and are idempotent to the degree needed.
- [ ] Package, repository, DNS, and network dependencies are verified.
- [ ] Templates only accept controlled inputs and do not interpolate secrets.
- [ ] No passwords, tokens, or private keys placed in user data.
- [ ] Instance role uses least privilege to fetch runtime secrets or artifacts.
- [ ] Distinguished `aws_instance.user_data` from Base64 user data on launch templates.
- [ ] Base64 is not mistaken for encryption.
- [ ] Content stays within user data size limits and contains no large payloads.
- [ ] Reviewed stop/start/replacement behavior when user data changes.
- [ ] ASG has appropriate instance refresh and health check strategies.
- [ ] Tested in a sandbox image/account and checked logs after boot.
- [ ] Observability exists for bootstrap failures, retries, and rollbacks.

## 24. Conclusion

User data is the bootstrap input for an instance; cloud-init on Linux can interpret that content in shell, cloud-config, or MIME formats and run it across boot stages. Terraform can pass content through `aws_instance.user_data` or `aws_launch_template.user_data`, though the two resources have different encoding requirements. Changing user data can also cause stop/start, replacement, or a new launch template version depending on the resource and rollout configuration.

Keep bootstrap small, error-checked, and idempotent; bake base software into images where appropriate; and use an instance role to fetch secrets at runtime rather than embedding credentials in user data. For machine groups, combine launch template versions, instance refreshes, and health checks for safe rollouts. Testing in a sandbox, reading cloud-init/agent logs, and verifying post-boot results turn initialization into a reproducible and observable part of your Terraform infrastructure.
