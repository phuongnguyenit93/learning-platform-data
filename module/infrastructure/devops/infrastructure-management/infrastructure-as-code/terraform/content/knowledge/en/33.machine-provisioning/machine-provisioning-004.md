# Identifying Risks of Putting Secrets into User Data and Templates

Terraform frequently passes startup configuration to virtual machines or services when provisioning infrastructure. On AWS, this data may reside in user data; Azure has custom data or extension settings; Google Cloud has startup scripts and metadata. Templates help generate per-environment or per-instance configurations, but once rendered, the entire output becomes input data sent to the provider and platform APIs.

If passwords, API tokens, private keys, or credentials are injected into user data or templates, secrets can appear in source code, variable files, rendered output, plans, Terraform state, API requests, machine metadata, cloud-init logs, process arguments, or bootstrap logs. Marking a variable as `sensitive` only masks certain display outputs; it does not automatically exclude the value from state, plans, or data sent to the cloud.

The security principle is: **do not use user data or templates as a distribution channel for long-lived secrets**. Pass non-sensitive configuration and secret references; grant an identity to the workload; and let the application or bootstrap agent fetch secrets directly from a secret manager at runtime. If a legacy system forces passing a secret during provisioning, audit every storage location, limit permissions, shorten lifetimes, and establish a rotation process.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, this lesson belongs to the **Machine Provisioning** chapter. It covers user data, cloud-init, and templates; leakage paths from Terraform to the platform; safe template usage; workload identity and secret managers; protecting state/plans/logs; and procedures for assessing and responding when secrets are exposed.

## 1. What Are User Data and Templates Used For?

User data is configuration data or a script supplied to a compute instance upon initialization. The platform or an in-machine agent can read this data to install packages, create configuration files, register services, set up monitoring, or run bootstrap tasks.

A template is a text pattern containing placeholders. Terraform can render templates via `templatefile` or construct strings directly in HCL. The rendered output is commonly passed to resource attributes such as user data, custom data, startup scripts, or extension configurations.

Appropriate purposes include installing packages and agents, setting non-sensitive endpoints or regions, writing credential-free application configuration, registering environment-specific services, triggering scripts that fetch secrets via workload identity, or passing a secret identifier for the workload to access on its own.

Data that should never be placed directly into user data or templates includes database passwords, API keys, bearer tokens, SSH private keys, cloud access keys, service principal secrets, certificate private keys, administrative passwords, and external system credentials.

### 1.1. User Data Is Not a Secret Store

User data is commonly stored in or transmitted through the cloud control plane and can be accessed by principals with permission to inspect instance configuration. Depending on the platform, the data may also be exposed to the machine via metadata services, cloud-init, or initialization agents.

Therefore, user data should be treated as configuration data readable by authorized operational components—not a protected secret storage area like a secret manager. Do not assume the data exists only for a few seconds at boot. Platforms, metadata, images, snapshots, logs, and backups can retain copies.

### 1.2. Templates Do Not Make Data Safer

Templates simply replace placeholders with values. A template file may contain no passwords, yet if Terraform renders a password into it, the output is still a secret.

You must evaluate three layers: the template source in the repository, the input values Terraform uses, and the rendered output passed to providers or external systems. Securing the template source is necessary but insufficient; risk typically materializes in the rendered output.

## 2. Data Flow and Potential Leakage Points

When Terraform sends user data to the cloud, data traverses multiple components. Each point can create additional copies or exposure surfaces.

```mermaid
flowchart TD
    A["HCL, tfvars, environment"]
    B["Terraform expression / templatefile"]
    C["Rendered user data"]
    D["Plan and saved plan"]
    E["Terraform state"]
    F["Provider API request"]
    G["Cloud control plane / instance metadata"]
    H["cloud-init or startup agent"]
    I["Bootstrap logs and files on machine"]
    J["Application process"]
    A --> B --> C
    C --> D
    C --> E
    C --> F --> G --> H --> I
    H --> J
```

This diagram shows areas that require evaluation; it does not claim every provider or cloud stores data in the exact same way. Specific behavior depends on provider schemas, APIs, platforms, and logging configurations.

### 2.1. Repositories and Variable Files

Secrets can be committed in `terraform.tfvars`, `*.auto.tfvars`, YAML/JSON files read via `file` or `yamldecode`, templates with default values, shell scripts embedded in HCL, or build-generated files.

Adding files to `.gitignore` only prevents untracked files from being committed in the future. It does not erase values already present in Git history, pull requests, caches, or artifacts.

### 2.2. Plans and Saved Plans

Terraform plans can contain inputs and rendered values. Saved plans must be treated as sensitive data because they can carry configuration values, even when the CLI masks them on screen.

Do not post plan files or plan JSON to public issues, chat, unrestricted artifacts, or pipeline logs. If plans must be reviewed, use an artifact store with appropriate access controls, retention, and provenance.

### 2.3. Terraform State

Providers may store user data or rendered configuration values in state per the resource schema. In that case, anyone with permission to read state can extract secrets interpolated into that data.

`sensitive = true` does not guarantee a value is absent from state. Local state, remote backends, state versions, backups, and state downloads must all be treated as sensitive data.

### 2.4. Cloud Control Plane and Metadata

Depending on the platform, user data or startup metadata may be readable via management APIs, consoles, metadata endpoints, or operational tools. Principals with permissions to describe instances or access metadata may be able to read bootstrap data.

Metadata services must also be protected. Insecure configurations can allow a compromised workload to obtain information or tokens it should not have. Apply platform-appropriate metadata protections and grant only necessary identity permissions.

### 2.5. cloud-init, Startup Scripts, and Logs

Bootstrap scripts can write sensitive content to cloud-init logs, startup services, console output, configuration files, shell history, process arguments, package manager logs, crash dumps, or diagnostic bundles.

Even if a script deletes a file after running, logs or copies already shipped to observability systems may persist. Never print secrets to stdout/stderr and never enable shell tracing while handling credentials.

## 3. Risks of Interpolating Secrets Directly into User Data

The example below illustrates an unsafe practice:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  user_data = <<-USERDATA
    #!/bin/bash
    cat > /etc/application/database.env <<'EOF'
    DATABASE_PASSWORD=`D`{var.database_password}
    EOF
  USERDATA
}
```

Even though the variable is marked `sensitive`, Terraform must still construct the user data value to send to the provider. If the resource schema stores this attribute, state may retain the rendered content; saved plans may also contain the value. The cloud control plane and the instance itself may retain additional copies.

Anyone with permission to read state or plans can extract the password; anyone with permission to read user data via API or console can view the content; files on the machine can be read by processes with sufficient privileges; cloud-init logs or console output may record the content. When the password changes, Terraform may update user data or replace the instance depending on resource/provider behavior.

Do not rely on terminal masking to conclude that a secret is protected.

### 3.1. Same Risk When Using `templatefile`

Template source:

```text
#!/bin/bash
cat > /etc/application/database.env <<'EOF'
DATABASE_PASSWORD=`D`{database_password}
EOF
```

Terraform rendering the template:

```hcl
locals {
  rendered_user_data = templatefile(
    format("%s/templates/application.sh.tftpl", path.module),
    {
      database_password = var.database_password
    }
  )
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
  user_data     = local.rendered_user_data
}
```

Extracting the template into a file improves source readability and reusability, but it does not change the risk of the rendered output. The password still flows through Terraform and lands in user data.

### 3.2. Shell and Quoting Risks

If a secret contains quotes, newlines, dollar signs, backticks, or shell-significant characters, direct interpolation can cause syntax errors or command injection.

Do not assemble shell commands manually from uncontrolled inputs. Use appropriate configuration formats, proper quoting, and validation for non-sensitive data. Proper quoting only addresses syntax; it does not solve secrets being stored in state, plans, or metadata.

## 4. Patterns to Avoid When Passing Secrets into Templates

| Practice | Risk |
|---|---|
| Interpolating a password variable into a heredoc | Secret ends up in rendered user data |
| Reading a secret via a data source and putting it in a template | Data source values can enter state/plans and rendered output |
| Reading a secret from a file via `file` | Secret flows through Terraform expressions and can enter plans/state |
| Passing a secret via `templatefile` vars | Template renders into a string containing the secret |
| Using `local-exec` to write a secret to a file | Secret can appear in commands, process lists, logs, and filesystems |
| Using `remote-exec` to send a password over SSH | Secret traverses commands/channels and can enter logs |
| Writing a secret in `user_data` and then deleting the file | Metadata, state, or logs may still retain copies |
| Putting a secret in an environment variable and dumping env | Logs or diagnostic output can expose the value |
| Using a sensitive output to pass a secret to another module | Value can still exist in state |
| Storing secrets in images or snapshots | Copies persist after instances change |

### 4.1. Data Sources Do Not Automatically Make Secrets Safe

Example of a data source reading a secret from AWS Secrets Manager:

```hcl
data "aws_secretsmanager_secret_version" "database" {
  secret_id = var.database_secret_arn
}
```

If `secret_string` is subsequently referenced in user data, the value has passed through Terraform. Data sources can write values into state; marking outputs as sensitive does not automatically strip that data.

If the workload can read the secret using an IAM role, pass only the ARN or secret identifier into the runtime configuration.

### 4.2. Provisioners Are Not a Secret Delivery System

`local-exec` and `remote-exec` serve specific provisioning tasks, not secret management. Secrets passed via command lines, scripts, SSH, or environment variables can leak in process lists, shell history, logs, and temporary files.

Prefer cloud-init to install only agents or non-sensitive configuration; let agents or workloads retrieve secrets via their identity. If a dedicated configuration management tool is needed, use that tool's secret integration with proper access controls and auditing.

## 5. Using Templates for Non-Sensitive Configuration

Templates remain useful when content consists solely of non-sensitive configuration. You can pass environment names, endpoints, ports, regions, and secret references.

Template file:

```text
#!/bin/bash
set -euo pipefail

install -d -m 0755 /etc/application

cat > /etc/application/runtime.conf <<'EOF'
ENVIRONMENT=`D`{environment}
REGION=`D`{region}
API_ENDPOINT=`D`{api_endpoint}
DATABASE_SECRET_ARN=`D`{database_secret_arn}
EOF

systemctl enable application-bootstrap.service
systemctl start application-bootstrap.service
```

Terraform:

```hcl
locals {
  rendered_user_data = templatefile(
    format("%s/templates/runtime.sh.tftpl", path.module),
    {
      environment          = var.environment
      region               = var.region
      api_endpoint         = var.api_endpoint
      database_secret_arn = aws_secretsmanager_secret.database.arn
    }
  )
}

resource "aws_instance" "application" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.subnet_id
  iam_instance_profile        = aws_iam_instance_profile.application.name
  user_data                   = local.rendered_user_data
  user_data_replace_on_change = true
}
```

This example passes only the secret identifier and non-sensitive configuration information. The instance profile must attach an IAM role with permission to read that exact secret. The application or bootstrap service uses the AWS SDK to fetch the secret when needed.

On other platforms, choose the equivalent resource/identity: Managed Identity on Azure, service account/workload identity on Google Cloud, or the supported identity mechanism.

### 5.1. Scoping Bootstrap Identity Permissions

An instance role should only read the specific secrets it requires. Do not grant list/read permissions across the entire secret store if the workload only needs a single secret.

Separate roles by application, environment, and function. A development instance should not hold an identity capable of reading production secrets.

### 5.2. Avoid Writing Long-Lived Secrets to Files

If the application can read secrets directly from the secret manager, let the SDK fetch secrets and hold them in memory as needed. If a file is strictly required, create it only at runtime with owner-only permissions; keep its contents out of images, snapshots, and unnecessary backups; never log its contents; delete the file according to lifecycle needs; define how reloads happen upon rotation; and restrict access to both the file and the host.

Deleting a file does not replace rotation if the secret has already been exposed or appeared in logs.

## 6. Workload Identity and Runtime Secret Managers

The preferred pattern is for Terraform to create networking, compute, roles/policies, and secret references; secret values are managed by a secret manager or a separate security workflow. When the machine starts, the workload uses its platform-assigned identity to obtain short-lived credentials and read the secret.

```mermaid
flowchart TD
    A["Terraform"]
    B["Create instance and workload identity"]
    C["Grant read access to a specific secret"]
    D["User data contains secret reference"]
    E["Workload starts"]
    F["Metadata / identity endpoint"]
    G["Short-lived credentials"]
    H["Secret manager"]
    I["Application uses secret at runtime"]
    A --> B
    A --> C
    A --> D
    D --> E
    B --> F --> G
    E --> G --> H --> I
```

Terraform does not need to read the secret value in this flow. It manages only permissions and references; the workload authenticates directly with the secret manager.

### 6.1. Example with an AWS Instance Profile

A role can be created with a policy scoped to reading a single secret:

```hcl
resource "aws_iam_role" "application" {
  name = "application-runtime-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "ec2.amazonaws.com"
      }
      Action = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_policy" "read_database_secret" {
  name = "application-read-database-secret"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = aws_secretsmanager_secret.database.arn
    }]
  })
}

resource "aws_iam_role_policy_attachment" "application_secret" {
  role       = aws_iam_role.application.name
  policy_arn = aws_iam_policy.read_database_secret.arn
}

resource "aws_iam_instance_profile" "application" {
  name = "application-runtime-profile"
  role = aws_iam_role.application.name
}
```

This is a condensed example of identity and permissions. Configure trust relationships, encryption key permissions if the secret uses a KMS customer-managed key, logging, and resource lifecycles suited to your environment.

### 6.2. Azure Managed Identity

On Azure, attach a system-assigned or user-assigned Managed Identity to the compute resource. Grant the appropriate role on the exact Key Vault or secret scope. Pass only the vault/secret name or URI—never secret values—in custom data.

The application uses the Azure SDK and `DefaultAzureCredential` or the equivalent identity mechanism to obtain a token and read the secret. Do not place client secrets into custom data or extension settings.

### 6.3. Google Cloud Service Account

On Google Cloud, attach an appropriate service account to the VM or workload. Grant the Secret Manager Secret Accessor role on the specific secret. The startup script passes the secret resource name; the application uses ADC and Google client libraries to read the secret.

Do not store service account key JSON inside startup scripts, metadata, or images.

## 7. Terraform `sensitive`, `ephemeral`, and Write-Only: Limitations to Understand

Terraform offers features that reduce display exposure or storage of certain sensitive values. They are helpful, but they do not turn user data into a secret store.

### 7.1. `sensitive` Only Masks Display

```hcl
variable "bootstrap_password" {
  type      = string
  sensitive = true
}
```

`sensitive = true` causes Terraform to mask values in certain CLI outputs and interfaces. However, when assigned to a standard resource argument, the provider may write it into state. Saved plans can also contain the value.

`sensitive` does not mean omitted from state, absent from saved plans, withheld from cloud APIs, omitted from user data/metadata, or absent from cloud-init logs.

### 7.2. Ephemeral Values Do Not Stop the Cloud from Storing User Data

Terraform supports ephemeral values and ephemeral resources in permitted contexts. They can avoid persisting temporary values inside Terraform state or plans.

However, if an ephemeral value is sent to an API as user data, custom data, or startup metadata, the target platform may still retain that value. Ephemeral governs only how Terraform handles the value; it does not alter cloud resource retention behavior.

### 7.3. Write-Only Arguments Do Not Solve Cloud-Side Retention Either

Write-only arguments, when supported by a provider, send a value to a resource without reading it back into state. This eliminates one storage surface inside Terraform.

Still, if the argument represents user data retained by the cloud control plane, the secret can persist on the cloud side. Always check resource schemas, API behavior, and whether user data can be read back before deciding.

### 7.4. Comparison Table

| Mechanism | Effect | Solves Secrets in User Data? |
|---|---|---|
| `sensitive = true` | Masks certain Terraform outputs | No |
| Ephemeral value | Reduces storage in state/plans in permitted contexts | No, cloud may still store it |
| Write-only argument | Provider does not read value back into state per schema | No, cloud may still store it |
| Secret reference | Passes only the secret's location/name | Yes, avoids putting secret values into user data |
| Workload identity | Issues short-lived credentials to workload | Preferred approach for runtime secret retrieval |

## 8. Protecting State, Plans, Backends, and Artifacts

Because user data may contain rendered content, protect Terraform artifacts as sensitive data even when modules do not intentionally pass secrets.

- Use a remote backend with encryption at rest, TLS, and access controls.
- Restrict state read access by workspace, environment, and team.
- Protect state versions and backups.
- Never commit state, saved plans, or plan JSON.
- Restrict access to pipeline artifacts.
- Set appropriate retention policies for plans and logs.
- Never send plans/state to chat, tickets, or public repositories.
- Review provider debug logging settings before enabling them in production.
- Never use outputs to print rendered user data.
- Separate Terraform execution permissions from workload identities.

If a secret was ever placed in state, handle state history and backups under your incident process. Removing the value from current configuration does not remove it from older state versions.

## 9. Protecting cloud-init and Startup Scripts on the Machine

Even when user data contains no secrets, bootstrap scripts can introduce risks if left uncontrolled.

### 9.1. Do Not Enable Debug Output When Handling Credentials

Avoid `set -x` in script sections that might read tokens or passwords. Do not use `echo`, `cat`, or debug commands to print secrets. Do not pass secrets via command-line arguments if process lists could expose them.

If an SDK or CLI has a debug mode, enable it only in test environments and scrub sensitive data before sharing logs.

### 9.2. Protecting Files and Permissions

If bootstrap must create a configuration file, create directories with minimal permissions; set appropriate owner/group; use restrictive modes such as `0600` for files containing secrets; never place secrets in a web root or shared directory; omit the files from images/snapshots if unnecessary; and enforce cleanup and rotation policies.

File permissions only restrict access inside the guest OS; they do not protect state, plans, cloud metadata, or backups outside the machine.

### 9.3. Protecting the Metadata Endpoint

Configure the metadata service per platform recommendations. On AWS, consider requiring IMDSv2 and scoping the hop limit to match the workload. On other platforms, apply equivalent metadata/identity endpoint protections.

Grant instance or pod identities only the permissions they need. Do not allow untrusted workloads to access another workload's tokens through proxies, shared network namespaces, or misconfigured hosts.

## 10. Managing User Data Changes and Lifecycle

Changing user data can trigger different behaviors depending on the resource and provider: metadata updates, reboots, or instance replacements. Read the specific resource documentation and inspect plans before applying.

AWS EC2 example:

```hcl
resource "aws_instance" "application" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.subnet_id
  user_data                   = local.rendered_user_data
  user_data_replace_on_change = true
}
```

Choosing between replacement and in-place update is an operational decision. If changing user data may replace an instance, verify Auto Scaling Group or rollout settings, health checks, spare capacity, volume data lifecycles, maintenance windows, and rollback plans.

Do not try to keep secrets in user data just to avoid restarts. Design applications to refresh credentials and roll out safely.

## 11. Responding When a Secret Is Found in User Data or Templates

If you discover a secret was ever interpolated into user data, treat it as a potential credential exposure incident even without evidence of unauthorized access.

1. **Stop further spread:** halt pipelines or applies that continue rendering the secret.
2. **Identify the secret:** credential type, owner, target systems, and granted permissions.
3. **Rotate/revoke:** invalidate the old credential and generate a new value.
4. **Switch to runtime retrieval:** adopt workload identity and a secret manager.
5. **Identify copies:** repository history, plans, state versions, backend backups, cloud metadata, console output, cloud-init logs, and artifacts.
6. **Restrict access:** secure or revoke access to copies containing the secret.
7. **Check audit logs:** search for API access, secret retrievals, instance access, and anomalous activity.
8. **Update resources:** remove the secret from user data and deploy through a reviewed rollout.
9. **Record evidence:** log timestamps, scope, rotation actions, and responsible owners.
10. **Review root cause:** examine modules, templates, pipelines, and review rules to prevent recurrence.

Do not simply delete the secret from the template file and consider the issue closed. The old value must still be rotated if it passed through accessible systems or logs.

## 12. Automated Checks to Prevent Secrets from Entering User Data

### 12.1. Checking Source Code and Templates

Use secret scanning across HCL, `.tfvars`, `.tftpl` templates, shell scripts, cloud-init YAML, JSON/YAML files used as user data, pipeline configs, and generated files before packaging artifacts.

Pattern matching can catch common tokens or private keys, but it does not prove source code is safe. Secret scanning should be paired with data-flow inspection.

### 12.2. Checking Plans

If your pipeline uses policy-as-code, inspect user data, custom data, and startup script attributes according to provider schemas and organizational rules. Avoid printing plan JSON containing sensitive data into policy engine logs.

Policies should block or require review when user data contains credential-like strings, templates accept sensitive inputs, resources are granted overly broad identities, workloads lack a secret retrieval path, or user data is modified outside the review workflow.

### 12.3. Do Not Rely Solely on Variable Names

Names like `password`, `token`, or `secret` help detection, but secrets can be named differently or encoded. Inspect both data sources and consumption targets.

Evaluating data flow from variables/data sources into resource arguments is more reliable than simple variable-name string matching.

## 13. Common Errors and Remediation

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Variable masked but secret remains in state | Confusing `sensitive` with non-storage | Remove secret from user data and protect state history |
| Secret appears in plan artifact | Terraform renders secret into resource argument | Switch to secret references and runtime identity |
| Secret exposed in cloud-init logs | Script prints variables or runs shell tracing | Remove debug output, rotate secret, inspect logs |
| Template source is clean but rendered content has secret | Placeholder was passed a secret value | Replace input with a secret identifier |
| Secret persists after removal from template | Cloud metadata, state versions, or backups retain copies | Inventory copies, restrict access, and rotate |
| Instance replaced when user data changes | Provider/resource lifecycle requires replacement | Review plan, use rolling updates and health checks |
| Workload cannot read secret at runtime | Identity trust or IAM scope misconfigured | Check identity, audience, role, and secret resource |
| Workload can read too many secrets | Policy uses wildcards or shared identity | Separate identities and narrow secret scope |
| Secret file has overly broad permissions | Bootstrap created file with default mode | Use restricted owner/group and mode; verify cleanup |
| Plan policy fails to catch secret | Only checks variable names or simple patterns | Add data-flow analysis and secret scanning |
| Rotation breaks application connectivity | Workload does not refresh credentials | Design refresh, overlap, or rolling restarts |
| Secret remains in Git history | File only removed in a newer commit | Rotate secret and remediate repository history per incident process |

## 14. Secure User Data and Template Design Workflow

1. **Inventory bootstrap data:** classify public configuration, internal metadata, and secrets.
2. **Identify storage targets:** user data, metadata, guest OS files, logs, state, plans, and artifacts.
3. **Eliminate secret values:** replace with secret identifiers or workload identity.
4. **Design identity:** assign a dedicated role/service account to the workload.
5. **Scope permissions:** allow reading only required secrets for the specific environment.
6. **Author templates:** accept only non-sensitive variables and secret references.
7. **Check quoting:** prevent shell injection, debug output, and command-argument leakage.
8. **Check Terraform state/plans:** assess provider schema and resource behavior.
9. **Check cloud behavior:** verify whether APIs/metadata store user data and who can read it.
10. **Add policy/scanning:** scan HCL, templates, rendered output, and plans.
11. **Test bootstrap:** confirm the workload fetches secrets at runtime without logging values.
12. **Test rotation:** confirm the application refreshes credentials without embedding secrets in user data.
13. **Review rollout:** evaluate instance replacement, availability, and rollback.
14. **Monitor and audit:** log access to metadata, secret managers, state, and pipelines.

## Checklist

- [ ] Classified user data into non-sensitive configuration and secrets.
- [ ] No hardcoded passwords, tokens, private keys, or access keys in HCL/templates.
- [ ] No secret values passed via `templatefile`, heredocs, or user data.
- [ ] No secrets read via data sources solely to interpolate into bootstrap.
- [ ] `local-exec`/`remote-exec` are not used as secret distribution channels.
- [ ] Evaluated rendered output, plans, state, and provider schemas.
- [ ] `sensitive` is not confused with non-storage.
- [ ] Understood that ephemeral/write-only does not prevent cloud-side user data retention.
- [ ] User data contains only non-sensitive configuration and secret references when needed.
- [ ] Workload has a dedicated identity and least-privilege secret read permissions.
- [ ] Secrets are fetched from a secret manager at runtime.
- [ ] Bootstrap scripts do not print secrets or enable shell tracing while handling credentials.
- [ ] Runtime files use restricted owner/group and permissions if creation is unavoidable.
- [ ] Metadata endpoints are protected per platform recommendations.
- [ ] State, plans, logs, artifacts, and backups have proper access controls.
- [ ] Rotation, revocation, and copy-remediation procedures exist for exposed secrets.
- [ ] Evaluated instance replacement and rollout impacts when user data changes.
- [ ] Secret scanning and policies inspect user data/templates.
- [ ] Runtime retrieval and rotation tested in an isolated environment.

## References

- [Terraform: Manage Sensitive Data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)
- [Terraform: Ephemeral Values](https://developer.hashicorp.com/terraform/language/manage-sensitive-data/ephemeral)
- [Terraform: templatefile Function](https://developer.hashicorp.com/terraform/language/functions/templatefile)
- [Terraform: AWS Provider - aws_instance](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/instance)
- [AWS EC2: User Data and Instance Metadata](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/user-data.html)
- [AWS: Configure Instance Metadata Options](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html)
- [AWS Secrets Manager](https://docs.aws.amazon.com/secretsmanager/latest/userguide/intro.html)
- [Azure: Custom Data and Cloud-init](https://learn.microsoft.com/azure/virtual-machines/custom-data)
- [Azure Managed Identities](https://learn.microsoft.com/entra/identity/managed-identities-azure-resources/overview)
- [Google Cloud: Startup Scripts](https://cloud.google.com/compute/docs/instances/startup-scripts)
- [Google Cloud Secret Manager](https://cloud.google.com/secret-manager/docs/overview)
