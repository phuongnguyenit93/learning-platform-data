# Static Analysis for Detecting Insecure Configurations

Infrastructure as Code (IaC) puts infrastructure definitions into files that can be reviewed, version-controlled, and automatically deployed. While this makes changes reproducible, it also means an insecure configuration can be replicated across multiple environments with a single merge. For example, a security group opening an administrative port to the Internet, a bucket allowing public access, or an IAM role with overly broad permissions can be deployed repeatedly if not caught beforehand.

**Static analysis** is the inspection of IaC source code and configurations without provisioning real resources. Analysis tools read Terraform, CloudFormation, Kubernetes manifests, or other IaC formats to detect structural errors, risky settings, and policy violations. Findings can be surfaced in pull requests and CI/CD pipelines so teams resolve issues before changes reach live infrastructure.

Static analysis does not prove a system is completely secure. It only catches issues observable through its rules and available input data. Therefore, scanners must be paired with human review, plan inspection, secret management, testing, and post-deployment monitoring.

## Where Does Static Analysis Fit in the IaC Testing Workflow?

An IaC change can be verified across multiple layers. Each layer answers a different question:

| Check Layer | Focus | Requires Creating Real Resources? | Examples |
| --- | --- | --- | --- |
| Formatting | Does the code follow formatting conventions? | No | `terraform fmt -check` |
| Syntax and structure | Is the configuration valid against Terraform/provider schemas? | No | `terraform validate` |
| Linting and quality | Are there common bugs, suspicious settings, or convention violations? | Usually no | TFLint, module and naming checks |
| Security static analysis | Are there public exposures, overly broad permissions, missing encryption, or missing controls? | No | Checkov, Trivy config, KICS |
| Policy as Code | Does the config or plan violate organizational policies? | No | OPA/Conftest, Sentinel, or equivalent policy engine |
| Plan review | Which resources does Terraform propose to create, update, replace, or destroy? | Does not apply changes; may require cloud read access | `terraform plan` and plan JSON inspection |
| Integration / runtime testing | Do real resources and services work properly? | Yes | Sandbox deployment, network, IAM, and health checks |

`terraform fmt` and `terraform validate` are valuable, but they do not replace security scanners. An HCL file can be syntactically valid and still expose SSH to the entire Internet. Similarly, a scanner may flag a risky setting in code without knowing the full real-world state of the cloud account.

## What Does Static Analysis Check?

Rules are typically grouped by risk category to make findings easier to understand and prioritize.

### 1. Publicly Exposed Networks and Services

A common mistake is opening administrative or data ports to all IPv4 (`0.0.0.0/0`) or IPv6 (`::/0`) addresses. For example:

```hcl
resource "aws_security_group" "admin" {
  name = "admin-access"

  ingress {
    description = "SSH from anywhere"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
```

This rule permits SSH connections from any IPv4 address. In most systems, administrative ports should be restricted to approved VPN, bastion, or management network CIDR ranges. If a service must be public, expose only the required application ports and combine them with authentication, TLS, WAF, or appropriate controls.

Scanners should inspect ingress rules for public CIDRs and administrative or database ports such as SSH/RDP. Both IPv4 and IPv6 must be checked; checking only `0.0.0.0/0` misses `::/0`. It is also important to distinguish intentional public application ports from administrative ports that should never be exposed.

### 2. Overly Broad IAM Permissions

Wildcard `*` in `Action` or `Resource` can grant a much wider scope than required. For example:

```hcl
resource "aws_iam_policy" "application" {
  name = "application-admin"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "*"
      Resource = "*"
    }]
  })
}
```

This policy permits every action on every resource within the principal's reachable scope. Instead, grant specific actions on required ARNs or resources, separate read and write permissions where appropriate, and use conditions to constrain regions, tags, or API call contexts.

Not all wildcards carry equal risk. Some APIs require `Resource: "*"` because they do not support resource-level permissions; in such cases, restrict `Action`, add conditions where possible, and document the rationale. Scanners may flag wildcards to prompt review, while organizational policies should evaluate context rather than simply matching `*`.

### 3. Missing Encryption and Data Protection

Configurations to verify include:

- Buckets or object storage without default encryption enabled.
- Unencrypted volumes, disks, or database storage.
- Databases unintentionally allowing public access.
- Backups or snapshots with overly broad sharing permissions.
- Disabled TLS, weak protocols, or unverified certificates.
- Logs containing sensitive data or lacking proper retention policies.

Example S3 bucket enabling default encryption and blocking public access:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name
}

resource "aws_s3_bucket_server_side_encryption_configuration" "logs" {
  bucket = aws_s3_bucket.logs.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "logs" {
  bucket                  = aws_s3_bucket.logs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
```

This example uses S3 and the corresponding AWS provider resources. For data requiring customer-managed keys, an organization may need SSE-KMS instead of SSE-S3, along with appropriate key policies and decryption permissions. Encryption does not replace access control or backups.

### 4. Hard-Coded or Leaked Secrets

Scanners can detect patterns resembling access keys, passwords, tokens, private keys, or connection strings inside `.tf`, `.tfvars`, shell scripts, cloud-init/user data, and config files. Placeholder values in examples may also trigger alerts, so the source and context must be verified.

Do not embed secrets directly in configuration:

```hcl
variable "db_password" {
  type      = string
  sensitive = true
}

resource "example_database" "app" {
  password = var.db_password
}
```

Marking `sensitive = true` instructs Terraform to redact the value in certain outputs, but it does not prevent the value from being stored in state or plan files. Supply secrets from a secret manager or suitable runtime mechanism, restrict state read permissions, and avoid printing values into logs.

If a scanner detects a real secret that was committed, removing the line in a new commit is not enough. Revoke or rotate the credential, inspect Git history and logs, identify where the secret may have been accessed, and purge copies according to organizational procedures. Never include real secrets in scanner reports or tickets.

### 5. Missing Logging, Monitoring, and Backups

A configuration may create resources successfully yet lack the ability to investigate incidents or recover data. Typical rules check:

- Is control-plane audit logging enabled and sent to an appropriate destination?
- Are logs encrypted, read-restricted, and governed by retention policies?
- Do critical databases have backups, retention, and restore plans?
- Does object storage have versioning or retention when business requirements demand it?
- Do resources have necessary metrics, alerts, or health checks?
- Are backups placed in an appropriate independent failure domain or account?

A scanner can detect a missing `backup_retention_period` attribute or disabled logging, but it cannot prove a backup can be restored. Recoverability must be verified through actual restore testing.

### 6. Insecure Versions and Supply Sources

Static analysis can also inspect module, provider, image, and package sources:

- Providers lacking explicit version constraints.
- Git-sourced modules tracking mutable branches instead of controlled tags or commits.
- Container images using the `latest` tag, allowing contents to shift between deployments.
- Images or packages fetched from untrusted registries.
- Versions with known vulnerabilities or past end-of-support.
- Provider lockfiles omitted from commits or modified outside review.

Version pinning aids reproducibility but does not guarantee a chosen version is free of vulnerabilities. Pipelines should combine advisory checks, source verification, checksums/signatures where available, and controlled upgrade workflows.

### 7. Metadata and Operational Settings

Organizational policies may require tags for owner, environment, system, cost center, data classification, or contact details. Missing metadata is not always a direct vulnerability, but it hinders access control, cost allocation, incident response, and resource decommissioning.

Scanners can check required tags, resource names, allowed regions, instance types, public IP settings, and operational attributes. Rules should reflect organizational standards, with documented exceptions when workloads genuinely require deviations.

## Source Code Scanning vs. Terraform Plan Scanning

Source scanning and plan scanning complement each other.

### IaC Source Scanning

Source scanning reads configuration files before Terraform generates a plan. It catches dangerous configurations written literally in code, such as public ingress, disabled encryption, or IAM wildcards. Its advantage is running early, usually without cloud credentials, and providing immediate pull-request feedback.

Its limitation is that the scanner may not know the final resolved values of variables, loaded modules, data sources, or provider evaluations. A variable might be passed from another file or CI environment; if the scanner cannot resolve it, findings may be incomplete.

### Computed Plan Scanning

A Terraform plan reflects the intended actions after combining configurations, variables, modules, providers, state, and provider-read data. You can export the plan to JSON for inspection by a policy engine:

```bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
```

Plan JSON can contain sensitive values. Protect the file as a sensitive artifact: never commit it, never post it in public logs, restrict access permissions, and limit retention.

Plan scanning can detect final outcomes such as a resource becoming public, an IAM policy being generated, or a database about to be replaced. However, it still does not prove runtime attributes or service behavior. You must use a policy engine that understands the plan schema for the corresponding Terraform version.

### When Should Both Be Used?

| Scenario | Source Scan | Plan Scan |
| --- | --- | --- |
| New PR editing HCL | Early feedback pinpointing exact config location | Can run after init and plan generation |
| Values dependent on environment variables | May not know actual values | Usually sees resolved values if known at plan time |
| Provider-computed resource changes | May miss replace actions | Shows create/update/replace/destroy actions |
| Policy checks across the full plan | Sees source code and partial context | Better suited for evaluating intended impact |
| No cloud access available | Typically still runs | May be limited if providers must read cloud data |

Run source scanning early and plan scanning prior to approval/apply. For small changes or sandbox environments, depth may differ from production, yet baseline policies for secrets, public exposure, and overly broad permissions should apply consistently.

## Common Static Analysis Tools

Tools differ in supported formats, rule sets, customizability, and integration patterns. Choose tools based on your actual IaC stack and pin tool versions in the pipeline.

| Tool / Category | Common Role | Notes |
|---|---|---|
| Checkov | Scans IaC configs and some plan types for insecure settings | Select the proper framework and input format; review rule details and relevance |
| Trivy config | Analyzes IaC configs and manifests for misconfigurations | Results depend on scanner version and policy bundle |
| KICS | Scans multiple IaC formats using security query sets | Requires managing queries, exceptions, and scanned file scopes |
| TFLint | Lints Terraform configs, checking errors and provider rules | Does not replace dedicated security scanners |
| OPA/Conftest or Sentinel | Enforces custom policies on config or plan data | Requires policy management, policy testing, and input schema alignment |
| Secret scanner | Finds potentially committed tokens, keys, and credentials | Requires handling false positives and rotating leaked real secrets |

Example commands on an IaC directory:

```bash
# Format and validate Terraform
terraform fmt -check -recursive
terraform init -backend=false
terraform validate

# Scan configuration with Checkov
checkov -d . --framework terraform

# Scan configuration with Trivy
trivy config .

# Lint Terraform
tflint --init
tflint
```

These commands are common examples; syntax and output can vary by version, framework, plugins, or repository config. In CI, pin tool versions, record the rule sets used, and verify documentation for the installed version.

## Reading and Triaging Findings

Scanners typically report rule IDs, file, line, resource, severity, and risk descriptions. Do not look solely at total error counts; determine which findings actually carry meaningful security impact.

### Severity and Prioritization

Findings can be categorized by impact and exploitability:

| Severity | Examples | Typical Handling |
| --- | --- | --- |
| Critical | Hard-coded production credentials; public sensitive storage; broad privilege-escalation permissions | Block merge/deploy, revoke or rotate secrets, remediate immediately |
| High | Public SSH/RDP; public databases; IAM wildcards on critical resources | Block deployment to critical environments or require emergency exception approval |
| Medium | Missing logging, backups, encryption, or mandatory tags on moderate-risk resources | Create time-bound remediation tasks prioritized by data and environment |
| Low / Info | Naming, metadata, or configuration recommendations | Fix per standards; may not block pipelines |

This is an example prioritization model, not a universal scoring rubric for every organization. A medium finding on a production database may take priority over a high finding in a test environment holding no real data. Scanner severity must be weighed alongside resource criticality, exposure, and blast radius.

### Verifying Context Before Concluding

For each finding, check:

1. Did the scanner identify the exact file, resource, and attribute?
2. Is the flagged value literal or passed from a variable/another module?
3. Is the resource truly public or the permission genuinely broad in its deployment context?
4. Are there compensating controls such as firewalls, organization policies, or private endpoints?
5. Are those controls visible to the scanner and independently tested?
6. Does any exception have a clear business justification, owner, and expiration date?

Never dismiss a finding simply because "the system is working." A configuration can operate normally while still introducing security risk.

## False Positives and Controlled Exceptions

A false positive is an alert that does not reflect an actual issue in the given context. For instance, a scanner flags a security group opening a port to `0.0.0.0/0`, yet the resource is an intentionally public endpoint behind a WAF, authentication, and a documented business requirement. However, the presence of a WAF does not automatically make every open port safe; actual traffic flows and architecture must be verified.

When handling exceptions:

- Verify the finding and document why the rule does not apply.
- Scope the exception to the specific resource or rule; never disable the entire scanner.
- Assign an accountable owner and an approver.
- Record a review deadline or expiration date.
- Document compensating controls and how they are verified.
- Monitor changes so an exception does not persist once the configuration changes.

Never suppress findings from reports without an audit trail. Exceptions without an owner or expiration tend to become permanent vulnerabilities.

### Baselines for Legacy Systems

When introducing a scanner to an existing repository with many legacy warnings, immediately blocking the entire pipeline can disrupt delivery. You can establish a baseline recording existing findings, block any new findings, and remediate legacy issues over time based on risk.

Baselines should be reviewed, scoped by repository, and paired with a burn-down plan. Do not auto-update baselines on every run, as doing so can silently accept newly introduced vulnerabilities as normal.

## Writing Custom Policies for Organizational Standards

Default rule sets cannot cover every business requirement. Organizations can author policies to enforce:

- Deployments allowed only in approved regions.
- Production resources required to carry owner, environment, and data classification tags.
- Production databases required to enable encryption and minimum backup retention.
- Disallowing public IPs on workloads handling sensitive data.
- Prohibiting application roles from holding account-admin permissions.
- Container images required to be pinned by digest or approved version.
- Storage resources required to have policy-compliant logging and retention.

Conceptual policy logic example:

```text
FOR EACH resource in planned_changes:
    IF resource.environment == "prod":
        REQUIRE resource.tags.owner
        REQUIRE resource.tags.data_classification

    IF resource.type == "database" AND resource.environment == "prod":
        REQUIRE resource.encryption_enabled
        REQUIRE resource.backup_retention >= policy.minimum_backup_days

    IF resource.has_public_admin_ingress:
        DENY unless approved_exception_exists(resource)
```

This is pseudocode illustrating the concept, not directly executable syntax. When implementing in OPA, Sentinel, or another tool, write policies against the actual data schema and test them with representative inputs.

### Testing Policies

Policies are code too and can contain bugs. Build a test suite covering:

- Secure configurations that are allowed.
- Insecure configurations that are denied.
- Valid configurations carrying an approved exception.
- Missing, null, or unknown values handled explicitly.
- Ensuring Terraform plan schema updates do not cause policies to miss data.

Policies should be reviewed and versioned on release. When rules change, record which version evaluated each plan.

## Integrating Static Analysis into CI/CD

Scanners deliver the greatest value when run automatically at a stage where authors can fix defects cheaply. An IaC pipeline can be structured into stages:

```text
Pull Request
     |
     v
Formatting and syntax checks
     |
     v
Secret scanning
     |
     v
Lint and static security scanning
     |
     v
Custom policy checks
     |
     v
Terraform plan
     |
     v
Plan JSON / policy on planned changes
     |
     v
Review findings and plan
     |
     v
Approval -> Apply -> Runtime verification
```

### Running Scanners on Pull Requests

Pull requests should receive fast feedback showing findings with file and line numbers. Scanners can run on changed files or the full repository depending on tool capabilities. Full-repository scans catch pre-existing issues but can lengthen CI times; differential scans must ensure impacts propagating into shared modules or variables are not missed.

### Setting Reasonable Blocking Thresholds

Not every finding warrants the same blocking behavior. A policy might:

- Block merge when real secrets, public databases, or broad high-risk permissions are detected.
- Block production apply if unresolved or unapproved critical/high findings exist.
- Allow low/info findings while logging them for improvement.
- Require an owner and remediation deadline for medium findings.

Thresholds must be agreed upon, published, and applied consistently. If a scanner floods teams with irrelevant warnings, trust erodes and findings tend to be ignored.

### Storing Reports and Evidence

Pipelines should retain scanner reports, tool versions, rule versions, commit SHAs, and policy results. Reports must never contain plaintext secrets. Plan and plan JSON artifacts must be protected separately because they can expose sensitive data.

### Scheduled Scanning Outside Pull Requests

A repository may remain unchanged while rule sets, security advisories, or upstream module sources update. Scheduled scans detect newly emerging issues against current standards. Results should be compared against baselines and converted into owned remediation tasks.

## Illustrative GitHub Actions Pipeline Example

The following workflow illustrates static checks for Terraform. Action and tool versions should be pinned and verified against organizational supply-chain policies before production use.

```yaml
name: IaC static checks

on:
  pull_request:
    paths:
      - "**/*.tf"
      - "**/*.tfvars"
      - ".terraform.lock.hcl"

permissions:
  contents: read

jobs:
  static-analysis:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: "1.9.8"

      - name: Format check
        run: terraform fmt -check -recursive

      - name: Initialize without backend
        run: terraform init -backend=false -input=false

      - name: Validate
        run: terraform validate

      - name: Checkov scan
        uses: bridgecrewio/checkov-action@v12
        with:
          directory: .
          framework: terraform
          quiet: true
```

This workflow is only an example. In real environments, pin actions by commit SHA rather than mutable tags, verify supported Terraform and scanner versions, manage provider plugin caches securely, configure severity thresholds, and handle reports properly. Do not grant cloud credentials to source-scanning jobs unless necessary.

If the pipeline needs to scan a plan, use a separate job with permissions to read state and invoke the necessary providers. That job must be isolated, protect plan artifacts, and never auto-apply solely because the scanner reported no errors.

## Limitations of Static Analysis

Static analysis cannot observe full runtime state and behavior. Common limitations include:

- **Dynamic values:** runtime variables, data sources, or outputs from external state can prevent source scanners from knowing final values.
- **External modules:** scanners may fail to fetch or fully evaluate private modules, Git sources, or dynamically generated modules.
- **Effective permissions:** IAM configurations interact with organization policies, SCPs, permission boundaries, or resource policies invisible to the scanner.
- **Actual networking:** traffic paths depend on routes, peering, firewalls, DNS, endpoints, and configurations outside the repository.
- **Service state:** a declared attribute does not prove the service applied it properly or is operating securely.
- **Runtime data:** scanners cannot verify whether a database holds sensitive records or whether logs leak information in practice.
- **Business logic flaws:** a configuration may satisfy generic security rules yet fail an application's specific requirements.

Therefore, "no findings" should never be interpreted as "the system is secure." It only means the executed rules did not flag issues within the analyzed data scope.

## Static Analysis Implementation Checklist

Before adopting a scanner into an IaC workflow, verify:

- Have the IaC formats and repository scanning scope been defined?
- Does the scanner support the exact Terraform, provider, and module versions in use?
- Does it check public exposure, IAM, encryption, secrets, logging, backups, and supply sources?
- Is there a clear distinction between source scanning and plan scanning?
- Are tools, actions, rule bundles, and policies version-pinned?
- Are severity levels and merge/apply blocking thresholds agreed upon?
- Do findings include clear file, line, resource, description, and remediation guidance?
- Do false positives have an exception workflow with owner and expiration?
- Are baselines reviewed and burned down over time?
- Do custom policies have tests for compliant, non-compliant, and exception cases?
- Are reports, plans, and plan JSON protected against sensitive data leakage?
- Does the pipeline record commit SHA, tool versions, and policy versions for auditing?
- Are scheduled scans and triage workflows in place for newly discovered findings?
- Do integration and runtime tests verify layers that static analysis cannot observe?

Static analysis turns many insecure configuration mistakes into early feedback during development. When combining source scanning, plan scanning, Policy as Code, exception governance, and runtime verification, teams can identify risks prior to apply, reduce the spread of dangerous configurations, and generate auditable control evidence for CI/CD workflows.
