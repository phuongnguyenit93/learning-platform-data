# Rules for Deployment Regions, Tags, Network Configuration, and Encryption

Infrastructure as Code (IaC) helps describe and deploy infrastructure consistently, but a syntactically valid configuration does not necessarily satisfy an organization's security, compliance, or operational requirements. A resource may be successfully created in an unapproved region, lack tags for cost allocation, open administrative ports to the Internet, or store data without enabling encryption.

Control rules (policies) turn organizational requirements into conditions that can be checked before and during deployment. They help teams detect non-compliant configurations early, block risky changes, and maintain common standards across multiple repositories, modules, and pipelines.

This lesson focuses on four common rule categories: deployment regions, resource tags, network configuration, and encryption. Rules should be expressed across appropriate layers: input validation in modules, policy-as-code during plan review, organizational policies on the cloud platform, and post-deployment drift monitoring.

## 1. Policies and Guardrails in IaC

A **policy** is a rule describing what is allowed, required, or prohibited. A **guardrail** is a technical mechanism that enforces or monitors a policy to prevent changes from crossing established boundaries.

Examples:

- Allow creating resources only in regions approved by the organization.
- All taggable resources must have Environment, Owner, Project, and ManagedBy.
- Do not allow SSH or RDP ports to be open to the entire Internet.
- Databases and storage containing data must have encryption at rest enabled.
- Connections to internal services must go through a private network or approved endpoints.
- Do not allow disabling backup, logging, or deletion protection on critical resources without an exception.

A good policy should clearly state:

1. **Scope:** which resource types, environments, accounts, or attributes apply.
2. **Condition:** which states are allowed or prohibited.
3. **Enforcement level:** warn, require review, or block deployment.
4. **Exceptions:** who has authority to approve, for what reason, and for how long.
5. **Evidence:** which logs or results prove the policy was checked.

Do not simply write a list of rules in documentation and expect everyone to comply voluntarily. Rules must be tied to specific checkpoints in the IaC lifecycle.

## 2. Policy Enforcement Layers

No single layer is sufficient to control all risks. Multiple layers can be combined:

| Layer | Timing | Example | Role |
|---|---|---|---|
| Input validation | When users supply variables | Only accept regions in an allowlist | Catch invalid inputs early |
| Module invariant | When configuring a module | Always attach required tags | Create secure defaults |
| Static analysis | Before plan or in CI | Detect public configurations or missing encryption | Check source code |
| Plan policy | After plan generation | Block resource changes violating policy | Evaluate intended actual actions |
| Cloud organization policy | When APIs create or update resources | Restrict regions or resource types | Enforce at account/organization level |
| Runtime monitoring | After deployment | Detect drift or storage with encryption disabled | Monitor actual state |

For example, input validation can prevent a module user from choosing the wrong region. However, if another repository does not use that module, validation has no effect. Policies at the cloud organization level can create a broader boundary. Plan policies help accurately review pipeline changes; runtime monitoring detects discrepancies that appear later.

Place rules at the closest layer that has sufficient information to evaluate them, while adding defense-in-depth layers for critical requirements.

## 3. Controlling Deployment Regions

The deployment region affects where data is stored, latency, resilience, cost, and legal requirements. Organizations often restrict regions because data must stay within a specific jurisdiction, services must be close to users, or only certain regions are security-approved.

### Allowlist in a Terraform Module

Region variables can be validated directly at input:

~~~hcl
variable "deployment_region" {
  type        = string
  description = "Approved region for deploying the workload"

  validation {
    condition = contains(
      ["ap-southeast-1", "ap-southeast-2"],
      var.deployment_region
    )
    error_message = "deployment_region must be in the approved region list."
  }
}

provider "aws" {
  region = var.deployment_region
}
~~~

In this example, the module only accepts the two listed regions. When the allowlist needs to change, the team can update the module through a review process.

Do not allow callers to arbitrarily pass the entire allowlist if the policy must be controlled by the organization. If the list is passed from an input controlled by the deployer themselves, they could add regions outside the approved scope.

### Organization-Level Enforcement

Input validation only applies where that module is used. For broader control, cloud provider policies can be used:

- AWS Organizations Service Control Policies (SCPs) can restrict API requests by region using conditions such as aws:RequestedRegion. Global services and supporting APIs must be considered to avoid inadvertently blocking valid administrative operations.
- Azure Policy can use policy definitions and initiatives to restrict allowed locations for resources.
- Google Cloud Organization Policy can apply resource location constraints for supported services.

Organization policies are often a strong guardrail layer because they apply even when users deploy with other tools. However, the scope and exceptions of each service must be tested before broad rollout.

### Points to Verify

- Is the provider or deployment target region in the allowlist?
- Does the resource support the selected region?
- Are dependent services deployed into a different region?
- Do snapshots, backups, replicas, and logs comply with data residency requirements?
- Are there global services or control-plane APIs requiring exceptions?
- Are dev/test environments allowed to use different regions than production?

Checking only the region of a primary resource is insufficient if data is replicated to buckets, backup vaults, or database replicas in another region.

## 4. Controlling Resource Tags

Tags or labels help identify the owner, environment, project, purpose, sensitivity level, and cost center. Consistent tagging supports:

- Cost allocation and reporting.
- Finding resources by team or service.
- Automating backups, patching, and cleanup.
- Identifying the owner during alerts or incidents.
- Applying policies by environment or data classification.
- Auditing compliance and resource lifecycles.

A common tag set:

| Tag | Purpose | Example |
|---|---|---|
| Environment | Environment | dev, staging, prod |
| Owner | Responsible team or role | platform-team |
| Project | Project or product | payments |
| ManagedBy | Management tool | terraform |
| CostCenter | Cost allocation code | CC-204 |
| DataClassification | Data classification | internal, confidential |
| Service | Business service | checkout |

Tag values should follow standard conventions. For example, consistently use prod instead of mixing production, PROD, and live. If tags are used in policies or billing, spelling differences can make reports and controls inaccurate.

### Generating Common Tags with Local Values

~~~hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "owner" {
  type = string
}

variable "project" {
  type = string
}

variable "extra_tags" {
  type    = map(string)
  default = {}
}

locals {
  required_tags = {
    Environment = var.environment
    Owner       = var.owner
    Project     = var.project
    ManagedBy   = "terraform"
  }

  resource_tags = merge(var.extra_tags, local.required_tags)
}
~~~

The argument order in merge matters: maps passed later override duplicate keys in earlier maps. In the example, required tags are placed after extra_tags so callers cannot alter Environment, Owner, Project, or ManagedBy by passing duplicate keys.

A resource can use:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name
  tags   = local.resource_tags
}
~~~

The AWS provider also supports default_tags in the provider configuration for taggable resources. Consult provider documentation and per-resource exceptions; not every resource supports the same set of tags. Modules or policies must check resources that do not accept tags to avoid creating the false impression that common tags were applied to everything.

### Validating Tag Values

Beyond checking tag existence, verify:

- Values are not empty or whitespace-only.
- Environment belongs to the standard list.
- Owner is a contactable team or identity.
- CostCenter matches the required format or belongs to a valid catalog.
- DataClassification accurately reflects the data type.
- Required tags are not overwritten by extra_tags.
- Resources that do not support tags are tracked via another inventory mechanism.

Tags are not an authorization mechanism. Attaching Owner=platform-team does not automatically prevent another team from deleting the resource. IAM, policies, and ownership maps still need to be designed separately.

## 5. Controlling Network Configuration

Network misconfigurations can expose services to the Internet, allow administrative access from untrusted sources, or create paths that bypass segmented network zones.

Common rules:

- Do not open SSH (22) or RDP (3389) to 0.0.0.0/0 or ::/0.
- Allow ingress only from approved CIDRs, security groups, or identities.
- Do not place databases in public subnets if the architecture requires private placement.
- Restrict egress when security requirements call for controlling outbound connections.
- Use private endpoints or private links for internal services where appropriate.
- Do not bypass firewalls, route tables, network ACLs, or security groups just to make pipelines pass more easily.
- Ensure public load balancers are intentional decisions with appropriate protection layers.

### Example Security Group Restricting Access Sources

~~~hcl
variable "admin_cidr_blocks" {
  type        = list(string)
  description = "Approved administrative CIDRs"

  validation {
    condition     = length(var.admin_cidr_blocks) > 0
    error_message = "At least one administrative CIDR must be declared."
  }
}

resource "aws_security_group" "admin" {
  name        = "payments-admin"
  description = "Administrative access from approved networks"
  vpc_id      = var.vpc_id

  ingress {
    description = "SSH from approved admin networks"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = var.admin_cidr_blocks
  }
}
~~~

The example only ensures the CIDR list is non-empty. To prevent overly broad CIDRs, inspect the actual contents using appropriate validation, policy-as-code, or platform network policies. A syntactically valid CIDR can still be broader than the organization permits.

Do not put real administrative ranges in public examples or hardcode personal addresses in code. CIDRs should come from an approved configuration source with an accountable owner.

### Rules for Databases and Internal Workloads

Databases should normally only accept connections from application security groups or required internal network ranges. Avoid ingress rules for the entire VPC if only a subset of workloads needs access. Check both IPv4 and IPv6; blocking only 0.0.0.0/0 while forgetting ::/0 can still expose the service over IPv6.

In addition to security groups, check route tables, internet gateways, NAT gateways, public IPs, load balancer schemes, and subnet routing. A resource labeled private that sits on a publicly reachable network path remains unprotected.

## 6. Controlling Encryption

Encryption must be applied appropriately at rest and in transit.

### Encryption at Rest

Resources that typically need review:

- Database instances, clusters, and snapshots.
- Object storage buckets and objects.
- Block volumes, file systems, and backups.
- Queues, logs, and artifacts containing sensitive data.
- IaC state backends.
- Backups and cross-region replicas.

Example S3 bucket configuration enabling default encryption with KMS:

~~~hcl
resource "aws_s3_bucket_server_side_encryption_configuration" "logs" {
  bucket = aws_s3_bucket.logs.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = var.kms_key_arn
    }
  }
}
~~~

Example database configuration:

~~~hcl
resource "aws_db_instance" "app" {
  identifier        = "payments-prod"
  engine            = "postgres"
  instance_class    = var.instance_class
  allocated_storage = 100

  storage_encrypted = true
  kms_key_id        = var.kms_key_arn
}
~~~

Exact attributes depend on the resource and provider. Some services require enabling encryption at creation time; changing it later may require snapshot/restore or resource replacement. Verify the behavior of the specific resource type before deployment.

### Encryption in Transit

For connections between applications, databases, APIs, and internal services, use appropriate TLS:

- HTTPS for web/API endpoints.
- TLS for database connections if supported by the service.
- Verify certificate chains and hostnames.
- Do not disable certificate verification as a workaround for temporary errors.
- Use mTLS when mutual authentication between workloads is required.
- Manage certificate and private key lifecycles.
- Do not store plaintext private keys or passwords in repositories.

Encryption at rest does not protect data in transit. Conversely, TLS does not protect snapshots or objects when stored. Apply both according to data classification and service requirements.

### Encryption Key Management

When using customer-managed keys, determine:

- Who creates and owns the key.
- Which principals are allowed to encrypt/decrypt.
- Which services need permission to use the key.
- How key rotation is performed.
- Whether key policies and IAM policies are consistent.
- Which backups and historical data depend on which keys.
- Procedures when a key is disabled or scheduled for deletion.

Deleting or disabling a key can render data unreadable. Key lifecycles must therefore be managed alongside data and backup lifecycles.

## 7. Policy-as-Code: Checking Change Plans

Input validation and module defaults are helpful, but they cannot guarantee every repository uses standard modules. Policy-as-code allows inspecting configurations or plans at a broader level.

Common tools:

- **OPA (Open Policy Agent):** general-purpose policy engine using the Rego language to evaluate JSON data.
- **Conftest:** runs OPA/Rego policies against configurations or input data, commonly used in CI.
- **Terraform Sentinel:** policy framework integrated with compatible Terraform Enterprise/Cloud workflows.
- **Checkov, tfsec, and static scanners:** check common IaC security and configuration rules; capabilities and rule sets depend on version.
- **Cloud provider policies:** SCPs, Azure Policy, Organization Policy, and equivalent mechanisms.

Policies can evaluate source code before planning or JSON plans after Terraform computes changes. Checking the plan usually provides richer details about resource actions and projected attributes, making it well-suited for blocking actions about to be deployed.

### Exporting a Terraform Plan to JSON

~~~bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
conftest test tfplan.json
~~~

The JSON file may contain sensitive data or internal details. Do not store artifacts publicly; restrict access permissions and retention duration. Apply the exact reviewed plan, avoiding generating a different plan after policy passes without re-running checks.

### Example OPA Policy for Security Groups

The illustrative policy below denies a plan that creates or updates a security group with a TCP rule opening SSH to the entire Internet:

~~~rego
package terraform.guardrails

import rego.v1

deny contains msg if {
    change := input.resource_changes[_]
    change.mode == "managed"
    change.type == "aws_security_group"

    rule := change.change.after.ingress[_]
    rule.protocol == "tcp"
    rule.from_port <= 22
    rule.to_port >= 22
    cidr := rule.cidr_blocks[_]
    cidr == "0.0.0.0/0"

    msg := sprintf(
        "Security group %s opens SSH to the entire Internet",
        [change.address],
    )
}
~~~

This is a minimal example for the AWS provider's plan JSON schema. Production policies must handle null and unknown attributes, IPv6, protocol -1, nested rule resources, and standalone security group rule types. Write tests for both allowed and denied cases.

### Example Policy Requiring Tags

~~~rego
package terraform.guardrails

import rego.v1

deny contains msg if {
    change := input.resource_changes[_]
    change.mode == "managed"
    change.type == "aws_instance"

    after := change.change.after
    not after.tags.Environment

    msg := sprintf(
        "Instance %s is missing the Environment tag",
        [change.address],
    )
}
~~~

This example checks only one resource type and one tag. Real-world policies must cover all taggable resources, validate tag values, and handle cases where tags are unknown at plan time. Do not treat a short sample policy as a complete control suite.

## 8. Handling Unknown Values in Policies

A plan may contain attributes that remain unknown until apply. For example, a provider may only return an endpoint or computed attribute after the resource is created. Policies need to distinguish:

- Attributes that are known and violating.
- Attributes that are known and valid.
- Attributes that are unknown and therefore inconclusive.
- Attributes that are null or unsupported by the resource.

For critical security attributes like encryption or public exposure, do not automatically treat unknown as passing. You can require explicit configuration in code, enforce via module invariants, or deny the plan when mandatory conditions cannot be proven.

For tags or computed attributes, policies may need to evaluate values from the configuration rather than reading only change.after. The Terraform plan JSON structure includes after_unknown and configuration sections; policies should be based on the official schema and tested against real plans from the Terraform/provider versions in use.

## 9. Combining Policy-as-Code with Cloud Guardrails

Policies in CI can block a pull request before apply, but users might still create resources via the console, another CLI, or non-compliant pipelines. Cloud-level guardrails govern APIs at the account or organization scope.

Examples:

| Requirement | IaC/CI Check | Platform Guardrail |
|---|---|---|
| Approved regions only | Region variable validation and plan policy | SCP, Azure Policy, or Organization Policy |
| Required tags | Module locals/default tags and plan policy | Tag policy or audit/enforce policy if supported by the service |
| No public admin ports | Static scan and plan policy | Firewall, security service, or appropriate cloud policy |
| Storage/database encryption enabled | Module defaults and plan policy | Cloud policy or config compliance rule |
| Prevent backup deletion | Plan review and destroy policy | IAM deny, retention lock, or backup vault policy |

Not every cloud policy can prevent every type of change or support every resource. Some policies only audit, some deny, and some require remediation. Check modes, scopes, and supported services.

Platform guardrails can also cause Terraform apply to fail if code violates policy. That is intentional, but error messages must be clear so teams know which rule was violated and how to fix it.

## 10. CI/CD Workflow Applying Policies

A pipeline can be structured in sequence:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Format and validate"]
    B --> C["Static IaC scan"]
    C --> D["Terraform plan"]
    D --> E["Export plan JSON"]
    E --> F["Policy-as-code checks"]
    F --> G{"Policy pass?"}
    G -->|No| H["Block and return violation message"]
    G -->|Yes| I["Review plan and approve"]
    I --> J["Apply exact saved plan"]
    J --> K["Runtime compliance and drift monitoring"]
~~~

Key steps:

1. Format and validate the configuration.
2. Run static analysis to detect common errors.
3. Generate the plan with the correct workspace, account, region, and input variables.
4. Export plan JSON in a protected environment.
5. Run policy-as-code checks.
6. Block violating changes or require an approved exception.
7. Review the plan and approve according to risk.
8. Apply the exact checked saved plan.
9. Monitor post-deployment compliance and drift.

If the policy bundle changes between plan and apply, record the policy version that evaluated it. For sensitive changes, re-running policy checks before apply or ensuring the plan artifact and policy version are bound to the same review can be required.

## 11. Enforcement Levels and Exceptions

Not every policy needs to block immediately from the start. They can be classified as:

- **Informational:** provides information so teams know the standards.
- **Advisory/warn:** warns without blocking yet.
- **Mandatory/deny:** violations cannot be merged or applied.
- **Exception with approval:** allows special cases within a defined scope and duration.

When introducing a new policy to an organization, you can start with audit or warn to measure violation rates and identify rules causing false positives. After fixing modules and workflows, gradually transition mandatory rules to deny.

Exceptions require:

- Specific resource or scope.
- Business/technical justification.
- Accountable owner.
- Approver.
- Expiration date.
- Compensating controls and monitoring method.

Avoid exceptions that skip an entire repository or an entire production environment. Indefinite exceptions easily become permanent loopholes.

## 12. Testing Policies Before Broad Rollout

Policies are also code and can contain bugs. A flawed policy can block valid deployments or let dangerous configurations slip through.

Include:

- Unit tests for each rule.
- Positive tests: valid configurations must pass.
- Negative tests: violating configurations must fail.
- Tests for unknown, null, and missing attributes.
- Tests across multiple resource types and provider versions.
- Plan JSON fixtures representing resource create, update, delete, and replace.
- Reviewing policy changes like application code reviews.
- Versioning and changelogs for policy bundles.

Example test matrix:

| Case | Expected Result |
|---|---|
| Region in allowlist | Pass |
| Region outside allowlist | Deny |
| Instance has all valid tags | Pass |
| Missing Owner or Environment | Deny |
| SSH allowed only for admin CIDR | Pass |
| SSH open to 0.0.0.0/0 or ::/0 | Deny |
| Bucket enables standard encryption | Pass |
| Bucket lacks encryption configuration | Deny or require additional information |
| Encryption attribute unknown | Must not pass by default; require further inspection |

When modifying rules, run tests against plan JSON generated by the corresponding Terraform and provider versions. Do not test only a small configuration file and conclude the policy works for the entire module.

## 13. Post-Deployment Compliance and Drift Monitoring

Policy checks in CI verify proposed changes. After resources are created, actual state can still change due to manual actions, other services, or another tool.

Combine:

- Cloud configuration inventory and compliance services.
- Cloud audit logs to identify who made changes.
- Periodic Terraform plans or refresh-only reviews.
- Policy scans against actual state when supported by tools.
- Alerts when resources lose tags, enable public access, or disable encryption.
- Workflows to handle drift and bring valid changes back into the source of truth.

If a resource is found violating policy, do not automatically remediate in every case. A firewall rule may have been relaxed during an incident; a tag may have been removed by a migration workflow; a bucket may have special retention requirements. Identify the owner, impact, and source of change before restoring.

## 14. Common Mistakes

**Relying solely on standard modules.** Other repositories or console users can bypass modules. Add plan policies and cloud-level guardrails.

**Allowing deployers to define the allowlist themselves.** If callers can add arbitrary regions, validation no longer enforces organizational policy. Approved lists must be controlled by an authoritative source.

**Using tags as a security mechanism.** Tags support classification and auditing but do not replace IAM, network policies, or encryption.

**Checking IPv4 only.** Ignoring IPv6 can leave public access paths open. Check both 0.0.0.0/0 and ::/0 and equivalent rules.

**Enabling encryption only for the primary resource.** Snapshots, backups, replicas, volumes, and logs can also contain data. Identify all data paths and copies.

**Marking policies as passing when attributes are unknown.** Unknown is not proof of compliance. For mandatory requirements, perform additional checks or block until sufficient information is available.

**Overly broad policies causing false positives.** Rules that disregard resource type, environment, or valid exceptions can block safe changes. Test with real data and clearly state denial reasons.

**Using exceptions without an owner or expiration date.** Long-lived exceptions undermine guardrails. Each exception must be reviewed periodically.

**Not recording the policy version.** When investigating an older deployment, teams do not know which rules were applied. Attach the policy version or commit to pipeline results.

**Checking only in CI.** Manual changes after deployment can cause drift. Combine runtime compliance, audit logs, and remediation workflows.

## 15. Takeaways

Policy enforcement turns standards for regions, tags, networking, and encryption into testable and enforceable conditions. Use input validation to catch errors early, module defaults to create secure configurations, policy-as-code to check plans, cloud organization policies to establish broad guardrails, and runtime monitoring to detect drift.

Rules need clear scope, enforcement levels, understandable messages, tests, and time-bound exception workflows. Check all data paths, both IPv4/IPv6, backup copies, and resources that do not support tags. Do not treat unknown as passing by default and do not treat CI policy checks as the sole layer of defense. When layers work together, teams can deploy faster within safe boundaries and explain why a change was allowed or blocked.
