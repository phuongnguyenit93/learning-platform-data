# Cloud Configuration in Configuration Assurance

## 1. From cloud configuration to security evidence

**Cloud configuration** is the set of settings determining how cloud resources are provisioned, connected, accessed, encrypted, logged, backed up, monitored, and governed. These settings can span multiple layers: account/organization, subscription/project, networking, storage services, virtual machines, containers, database management systems, key management services, and identity systems.

Within **Configuration Assurance**, the goal does not stop at "a security option was turned on." Teams must hold **verifiable evidence** that running configurations satisfy agreed requirements, security controls, and risk levels. This mission sits within the **SECURITY_SECURITY_ASSURANCE** module, connecting risk management, security requirements, and controls to testing, auditing, finding remediation, and continuous improvement.

A resource can be provisioned securely at first yet become risky after an operator edits a network rule, modifies an IAM policy, enables public access, or alters a service setting. Therefore, cloud configuration assurance is a **continuous** process encompassing baseline design, pre-deployment checks, actual-state verification, drift detection, remediation, and evidence retention.

After this lesson, learners can:

1. Distinguish intended configuration in IaC from the **effective state** of cloud resources.
2. Build a risk-prioritized baseline for IAM, networking, data, keys, logging, and workloads.
3. Evaluate a configuration against policies, explaining the root cause and impact of findings.
4. Implement the **policy-as-code → CI → deploy → runtime checks → drift detection → remediation** lifecycle.
5. Prepare an evidence package with sufficient provenance and scope for assessments, audits, and release decisions.
6. Manage exceptions, cross-environment differences, and shared responsibilities between cloud providers and customers.

## 2. Shared responsibility model and control boundaries

Cloud providers typically secure the **underlying service infrastructure** within their managed scope; customers are responsible for configuring and using services appropriately. Customer responsibility varies across IaaS, PaaS, and SaaS, as well as across individual products. Never use a generic diagram to assume the provider automatically configures every service to match the organization's security policy.

| Model | Provider primarily operates | Customer must still assure |
|---|---|---|
| **IaaS** | Data centers, physical hardware, virtualization platform of the service | IAM, networking, OS/workloads, data, storage configuration, secrets, logging, and monitoring |
| **PaaS / managed services** | Adds OS or runtime/platform software depending on service | Authorization, service configs, network access, data, encryption/keys per service capabilities, connectivity, and logging |
| **SaaS** | Most of the application and operational platform | Identities, accounts, data sharing, retention, integrations, auditing, and customer-managed options |

**Example:** a managed database service may have its OS patched by the provider, yet the customer can still configure over-privileged DB accounts or overly broad network access. Either can lead to data exposure even when the provider fulfills its infrastructure duties properly.

When establishing an assurance program, **map control owners**: who owns the decision, who implements it, where evidence is collected, and which party can actually remediate. For provider-controlled components, rely on provider-issued assurance documents, certifications, or reports rather than attempting unauthorized commands against restricted infrastructure.

## 3. Map of cloud configuration layers

A change at an upper layer can impact hundreds of child resources. Thus, scanning individual VMs or buckets alone is insufficient.

```mermaid
flowchart TD
    A["Organization / tenant: governance, identity, org policy"] --> B["Account / subscription / project"]
    B --> C["Network: routing, security groups, firewall, private endpoints"]
    B --> D["Data: object storage, databases, backup, KMS"]
    B --> E["Compute: VM, container, serverless"]
    B --> F["Logs, monitoring, asset inventory"]
    C --> G["Effective security posture"]
    D --> G
    E --> G
    F --> G
    G --> H["Evidence + control checks"]
    H --> I["Findings, exceptions, remediation, retest"]
```

| Layer | Typical configurations | Assurance questions |
|---|---|---|
| Organization/tenant | Landing zones, org-level policies, environment separation | Are all accounts inside governance and managed policies? |
| IAM | Users, roles, trust policies, federation, MFA, service identities | Who can do what on which resources, under what conditions? |
| Network | VPC/VNet, firewalls, security groups, routes, load balancers | Which access paths are actually open from the Internet or across trust zones? |
| Data | Buckets, databases, snapshots, backups, replication | Is data public, lacking access controls, or missing policy-mandated protection? |
| Cryptography | KMS keys, rotation policies, key access, TLS | Who manages keys, which services use them, which paths require protection? |
| Compute | Images, metadata services, containers, orchestration, serverless | Do runtimes have appropriate rights, updates, and required isolation? |
| Observability | Audit logs, event routing, alerts, retention | Are critical activities recorded and queryable/investigable? |
| Resilience | Backups, versioning, restores, multi-zone | Can systems recover within committed RPO/RTO targets? |

**Effective configuration** can depend on multiple layers simultaneously. For example, a bucket may have a "block public" flag at the resource level, yet data access still depends on IAM policies, access points, CDN sharing, and signed URL issuance. Evaluating a single attribute cannot prove the entire data store is protected.

## 4. Security baseline: turning objectives into checkable conditions

A **security baseline** is an organization-approved set of minimum configuration requirements for an asset group or environment. Frameworks such as CIS Benchmarks, NIST SP 800-53, CSA Cloud Controls Matrix, and provider guides serve as references, yet must be **translated into clearly scoped checkable conditions** matching actual risks, services, and architecture.

A good control specifies: *which target*, *which condition*, *which evidence*, *who owns it*, and *how exceptions work*.

| Illustrative Control ID | Target | Expected condition | Recommended evidence |
|---|---|---|---|
| `CLOUD-IAM-01` | Interactive admin accounts | Strong auth/MFA per policy using centralized identity | IAM/IdP policies, MFA status of in-scope identities |
| `CLOUD-NET-02` | Databases holding private data | No public Internet access path unless required by architecture | Firewalls/routes, endpoint configs, authorized connectivity checks |
| `CLOUD-DATA-03` | Internal storage | No public access outside approved cases | Resource configs, access policies, ACLs, and effective access checks |
| `CLOUD-CRYPT-04` | Sensitive data | Encryption at rest per approved standard using appropriate keys | Encryption attributes, key IDs, and key access permissions |
| `CLOUD-LOG-05` | Administrative activity | Audit events collected, stored, and protected per retention | Event sources, destinations, sample events, edit permissions, retention |
| `CLOUD-BCP-06` | Critical data | Backups exist and recovery tested against RPO/RTO | Backup policies, job status, restore test records |

These IDs and policies are **illustrative**, not default requirements for all cloud workloads. For instance, a public bucket serving a static website may be legitimate; controls must distinguish **private data buckets** from **approved public resources**. Never flag every Internet-facing resource as a defect if it is an intentionally designed public ingress with proper protections.

### 4.1. Tiering baselines

Baselines should be tiered to avoid misapplying one profile to every service:

- **Organization baseline:** account governance, foundational auditing, environment separation, identity boundaries.
- **Environment baseline:** production, staging, and development have differing requirements and data levels; non-production environments must still protect secrets and real data if present.
- **Service baseline:** object storage, managed databases, Kubernetes, API gateways, and queues carry distinct risks and config APIs.
- **Data/risk tier:** public, internal, sensitive, and critical assets carry commensurate control levels.

Conditions should be written as **testable invariants**, e.g.: "Every database holding customer data in production accepts connections only from authorized subnets or private endpoints; no direct public route exists." This is far more concrete and verifiable than "databases must be secure."

## 5. Critical control groups to inspect

### 5.1. Identity and Access Management (IAM)

IAM governs actions on cloud resources. Common pitfalls include overly broad permissions, roles with unneeded trust relationships, stale credentials, service accounts using static keys, and unprotected privileged accounts.

Checks should cover:

1. **Interactive identities:** IdP/SSO integration where appropriate, MFA, offboarding workflows, audited break-glass accounts.
2. **Least privilege:** task-aligned policies; reviewing wildcard permissions, IAM modification or secret-reading rights, resource conditions.
3. **Workload identities:** prefer workload-bound identities or managed short-lived tokens over embedding long-lived access keys in images or CI variables.
4. **Trust policies:** who may assume a role, federation/issuer/audience conditions, boundaries across accounts or tenants.
5. **Privileged actions:** are policy edits, log disabling, backup deletion, and key creation monitored with separation of duties?

Note that **effective permissions** are the net evaluation of allow policies, deny policies, boundaries, organization-level restrictions, and request context; you cannot read a role name and assert it can access every resource. For important findings, verify exact principal, resource, and action via simulation/authorized testing tools.

### 5.2. Network exposure and segmentation

Assess both **ingress and egress** flows, not merely whether a port is open. For instance:

- Do databases and administrative consoles have public IPs or direct routes?
- Which ports are targeted by `0.0.0.0/0` or `::/0` rules? Is this approved Internet ingress or a mistake?
- Is the web tier separated from private databases, management planes, and partner networks?
- Are required private endpoints, network policies, and egress controls in place to limit lateral movement?
- How do cloud firewalls, security groups, route tables, gateways, and workload firewalls combine?

A rule opening `443/TCP` for a public load balancer can be valid; a rule opening an admin port to the entire Internet usually demands urgent review. Alerting must reflect the asset's **function and data**, rather than assuming all public resources are defects.

### 5.3. Object storage, databases, and backups

For object storage, inspect effective public access, bucket/resource policies, ACLs where still applicable, encryption, versioning, and data lifecycle. For databases, examine network endpoints, access rights, authentication mechanisms, encryption at rest/in transit, auditing, and backups.

**Default encryption** in a service does not always satisfy requirements for **customer-managed keys**, key usage permissions, or separation of duties. Determine whether the control requires encryption alone or dedicated customer-managed keys and key lifecycles.

**Backup configuration does not prove recoverability.** Evidence must cover job success, retention, protection against unauthorized deletion/tampering, and **restore tests** against RPO/RTO targets. An existing snapshot that cannot restore or lacks critical data is insufficient evidence.

### 5.4. Logging, monitoring, and audit trails

Evaluate all three stages: **event generation → transport and storage → detection and response**:

- Are administrative activities and config changes logged across the monitored scope?
- Do data-plane logs require separate enablement, and are there significant costs or limits?
- Are logs from all accounts/projects and regions aggregated or covered by a unified collection plan?
- Who holds permissions to disable logging, alter retention, or delete evidence?
- Are system clocks synchronized and do events include correlation IDs for investigation?
- Have alerts been tested with authorized test events rather than merely defined as rules?

"Audit logging enabled" is insufficient if the delivery pipeline is broken, the destination rejects events, retention is too short, or log deletion rights are overly broad. Observe a **sample event** and verify retrieval permissions per policy.

### 5.5. Workloads and managed services

For VMs/containers/serverless, focus on updated images, runtime privileges, secret injection, metadata service policies, network egress, and control-plane reachability. For managed Kubernetes, also inspect RBAC, network policies, admission controls, secret storage, auditing, and workload policies. Never infer that a managed control plane means the provider owns every workload configuration inside the cluster.

## 6. Infrastructure as Code and actual cloud state

**Infrastructure as Code (IaC)** describes resources declaratively or programmatically (e.g., Terraform, CloudFormation, Bicep). IaC supports change reviews, early policy checks, and traceability from commit to deployment. However, IaC files represent only **intended state** or the managed slice; resources can be modified directly via console/API, drift from policy, or exist outside the repo.

| Observation source | What does it tell us? | Limitations |
|---|---|---|
| IaC in Git | Design intent and review history | Does not guarantee deployed config matches |
| Plan/preview deployment | Changes the tool intends to apply | Depends on state/provider; not yet effective config |
| API/control plane snapshot | Resource attributes at a point in time | May lack context and effective permissions |
| Policy-as-code scanner | Violations of automatically checkable rules | Has false positives/negatives and rule coverage limits |
| Change logs | Who did what, when, via which API | May miss events if logging coverage is incomplete |
| Runtime/behavior test | Whether access paths or privileges actually work | Proves only tested scope and conditions |

**The core assurance challenge:** compare **desired state**, **observed state**, and **effective behavior**. For instance, IaC specifies a private network yet the running workload still has a manually created public endpoint; or IaC enables logging yet a new account is not enrolled in central collection.

### 6.1. Terraform example: bucket holding internal data

The snippet below illustrates selected Amazon S3 attributes. This is a **learning example**, not a complete production module; production requires bucket policies, IAM, lifecycle, auditing, tagging, deletion protection, and system-specific checks.

```hcl
resource "aws_s3_bucket" "internal_data" {
  bucket = "example-internal-data-unique-name"
}

resource "aws_s3_bucket_public_access_block" "internal_data" {
  bucket = aws_s3_bucket.internal_data.id

  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "internal_data" {
  bucket = aws_s3_bucket.internal_data.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "internal_data" {
  bucket = aws_s3_bucket.internal_data.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "aws:kms"
      kms_master_key_id = aws_kms_key.internal_data.arn
    }
  }
}
```

The sample assumes `aws_kms_key.internal_data` is defined and the deployer holds key usage permissions. In real environments, verify **key policies, principal rights, region, service integrations, recovery procedures, costs**, and additional requirements. Versioning aids object version recovery but does not replace independent backups or deletion controls. Globally named resources must pick available names, so the illustrative name cannot necessarily be provisioned.

A control may require:

> **`CLOUD-DATA-03`:** Buckets tagged `data_class=internal` must not be public via any effective policy or ACL; any exception requires approval.

IaC analysis can check block-public-access properties, yet full assurance requires reconciling **actual buckets**, IAM/access point policies, active access constraints, and related exposure surfaces.

### 6.2. Pre-deployment checks

In a pull request, teams can:

1. Validate formatting and IaC syntax.
2. Analyze source or plan against a versioned policy ruleset.
3. Detect newly public resources, overly broad IAM, or missing policy-mandated logging.
4. Link findings to file/line, security control, and owner.
5. Require review before merge; retain check results and source commit.

**Do not blindly trust a "plan pass":** resources may be created via API/console outside IaC, permissions may depend on org policies, or runtime settings may lie outside scanner analysis. Post-deploy verification remains essential.

## 7. Policy-as-code and automated configuration checking

**Policy-as-code** expresses portions of security policy as machine-checkable conditions. It turns statements like "internal data resources must not be public" into checks runnable consistently across PRs, CI, and cloud resource inventories.

Example rule written in **pseudocode**, not executable syntax for a specific tool:

```yaml
control_id: CLOUD-DATA-03
applies_to:
  type: object_storage_bucket
  labels:
    data_class: internal
require:
  effective_public_access: false
evidence_fields:
  - resource_id
  - account_or_project
  - region
  - access_configuration
  - evaluated_at
on_violation:
  classification: needs_review
  owner: storage_platform_team
```

The rule states **intent and evaluation data**. To run in practice, implement it in the schema supported by your tooling; many engines evaluate only single attributes and cannot accurately infer `effective_public_access` across all access paths. In that case, decompose the rule into multiple conditions with supplementary checks.

### Where to integrate checks?

| Checkpoint | Input data | Outputs to collect |
|---|---|---|
| **Developer/IDE** | Local IaC | Early diagnostics, file/line, rule |
| **PR/CI pre-deploy** | Source, plan, and policy revision | PASS/FAIL/PENDING, resource, commit, job link |
| **Post-deploy** | Resource configs from cloud APIs | Resource ID, observed config, timestamp, reconciliation |
| **Continuous posture monitoring** | Inventory/asset events, periodic snapshots | New drift/findings, owner, history, and SLAs |
| **Audit/release review** | Verified evidence and exceptions | Scoped conclusion, risk acceptance, retests |

Tooling can include IaC scanners, policy engines, and Cloud Security Posture Management (CSPM) services. Cloud ecosystems also provide native inventory, policy, and configuration compliance services. Never assume **one tool** covers all effective permissions, network paths, data-plane behavior, and services across every provider.

### Rule version control

Every result must attach **rule ID + policy version**. If a rule changes a month later, the same resource may flip from PASS to FAIL without any config change. Separating fluctuations caused by **resource changes** from fluctuations caused by **criteria changes** prevents confusion in KPIs and audits.

## 8. Configuration drift: when deployment and reality diverge

**Configuration drift** is the divergence between managed/expected configuration and existing resource configuration. Drift arises from direct console edits, competing automation, provider updates, out-of-pipeline provisioning, or policy changes without corresponding resource updates.

Not every change is dangerous drift. What matters is evaluating whether it violates the baseline, increases attack surface, or invalidates evidence.

```mermaid
flowchart LR
    A["Baseline + IaC / approved state"] --> B["Deploy"]
    B --> C["Observed cloud state"]
    D["Console / API / other automation"] --> C
    C --> E["Compare against policy and inventory"]
    E --> F{"Any anomaly?"}
    F -->|No| G["Save point-in-time evidence"]
    F -->|Yes| H["Triage change, risk, owner"]
    H --> I["Restore, update IaC, or approved exception"]
    I --> J["Verify post-change"]
    J --> G
```

### Three forms of drift to distinguish

1. **State drift:** cloud attributes differ from IaC configuration, e.g., a security group had its admin port widened.
2. **Policy drift:** baseline, ruleset, or audit requirements updated while resources have not yet conformed.
3. **Coverage drift:** new accounts, regions, or services go unscanned by tooling; old dashboards still show few findings because new resources were never collected.

**Real-world example:** operations temporarily opens ingress `0.0.0.0/0:22` on a VM to handle an incident and forgets to close it. IaC still shows a private CIDR while the cloud security group changed. Source scanning misses it; inspecting cloud state, audit events, or drift detection catches the change.

Good processes record who changed what, when, why, impact, and remediation status. If a brief exception must remain, restrict IPs/duration, record the approver, and set expiration criteria; avoid letting an emergency exception become an unreviewed new baseline.

### Remediation: fix cloud or fix IaC?

There is no single fixed answer:

- If the direct change **violates policy**, prioritize returning the cloud resource to the approved configuration via change control.
- If the direct change is **legitimate and must persist**, review and update IaC, policy, or exception records to unify the management source.
- If the resource is unmanaged by IaC, identify an owner and decide on onboarding or governing via an alternative control mechanism.

Do not automatically "roll back all drift" when doing so could break services, lock out operations, or disrupt incident recovery. Impactful changes must be evaluated and carry rollback plans before execution.

## 9. Hands-on inspection: a bucket suspected of being public

### 9.1. Assumptions and objective

A team protects an object store holding internal records. A CSPM scanner flags the bucket as potentially public. Simulated security requirement:

> **`CLOUD-DATA-03`:** Buckets tagged `data_class=internal` must not allow unauthorized actors to read objects via any access path within the assessed scope.

**Scope:** a staging test bucket in a designated cloud account and region; test objects hold no real data. The team is authorized to inspect configurations and run non-destructive access checks.

### 9.2. Layer-by-layer investigation

| Question | Appropriate evidence | Why needed? |
|---|---|---|
| Which bucket was flagged? | Resource ID/ARN, account, region, tags, timestamp | Avoid confusing similarly named buckets |
| What is the bucket's classification? | Data classification, owner, intended use | Avoid flagging an approved public static asset bucket as wrong |
| What is resource-level public access? | Public access block, bucket policy, ACLs if applicable | Reveals surface configuration |
| Are there indirect access paths? | Access points, CDNs, app proxies/signed URLs, related policies | Avoid missing data-serving paths |
| Who can modify the policy? | Relevant IAM/resource policies and boundaries | Prevent recurrence due to overly broad privileges |
| What is actual access behavior? | Test canary object read as unauthorized actor within scope | Reconciles expected vs. actual |
| Is there drift or an exception? | IaC commit, audit events, tickets, approvals | Explains root cause and accountability |

For Amazon S3, a **read-only** investigation step might reference:

```bash
aws s3api get-public-access-block --bucket example-internal-data-unique-name
aws s3api get-bucket-policy --bucket example-internal-data-unique-name
aws s3api get-bucket-encryption --bucket example-internal-data-unique-name
```

These commands illustrate authorized resource and read permissions. If a command errors due to missing permissions, nonexistent bucket, or unset attribute, record the reason; never interpret an API error as PASS. Inspect each API result alongside other policies and access paths, and avoid pasting full policies containing sensitive info into public tickets.

**Behavioral control:** use a canary object holding no real data; access under an authorized identity must succeed per policy, while unauthorized actors must be denied. A failed request could stem from a wrong object key, DNS failure, missing credentials, or WAF; confirm those factors before concluding.

### 9.3. Example finding and conclusion

Suppose scanning shows the bucket policy grants read rights to a public principal and testing the canary confirms unauthenticated users can download content. When the baseline requires private, this is a **true positive** within test scope. The record must state:

- Finding: `CLOUD-DATA-03` violated.
- Resource: account + region + bucket ID + internal classification tag.
- Observed: policy allows public read; unauthenticated request reads canary.
- Expected: unauthorized actors cannot read objects.
- Impact: risk of data exposure in the bucket if sensitive objects share the policy.
- Remediation: fix policy/public access controls per design, review legitimate sharing paths, retest.

Do not assume every object was exposed or downloaded by an actor. Proving historical **data exposure** requires separate evidence such as previously enabled access logs and corresponding historical records; absent logs do not prove absence of access.

### 9.4. Post-fix retest

After policy updates via a tracked build/change:

1. Re-check actual configuration via API/cloud inventory, not just IaC.
2. Verify unauthorized actors cannot download the canary while valid actors still operate per policy.
3. Inspect overall bucket rules and related access paths; verify the change did not break authorized integrations.
4. Reconcile event logs, tickets, PRs, timestamps, and reviewers.
5. Update finding to `verified fixed` with scope limits; continue monitoring drift.

### Reconciling tool signals and behavior

| Observation | Initial classification |
|---|---|
| Policy is public only for a bucket approved to host a static website | Check scope/control; may be not applicable or approved exception |
| Internal bucket has public permissions and canary is readable | TP; assess impact and remediate |
| Rule flags bucket public, yet effective access config proves only allowed principals | FP with evidence, post-review |
| Cannot read policy or access points; test lacks permissions | Inconclusive; gather additional data |
| Bucket is now private, yet logs show it was public earlier | Assess historical risk; do not delete past findings just because fixed now |

## 10. Evidence package: proving configuration state

Assurance needs a traceable evidence chain from **control** to resource state and remediation decisions. A console screenshot alone is insufficient without account, region, resource ID, timestamp, or confirmation that the image represents configuration at assessment time.

### 10.1. Evidence record template

| Component | Content to retain |
|---|---|
| Objective and control | Security requirement, baseline ID, policy version, PASS/FAIL criteria |
| Asset | Cloud provider, organization/account/project, region, resource ID, owner, data classification |
| Environment | Production/staging/dev, IaC commit, deployment/change ID |
| Method | Read-only APIs, policy scanners, authorized behavioral tests, frequency |
| Raw data | Sanitized configurations, API outputs, scanner reports, change logs |
| Result | Actual vs. expected, TP/FP/inconclusive, confidence level, and risk |
| Handling | Owner, ticket, decision, exception approval if applicable |
| Verification | Timestamp, fix revision, post-fix state snapshot, and additional tests |
| Missing scope | Accounts/regions lacking collection permissions, uncovered resources |

**Simulated** manifest example for presenting evidence, not real scan data:

```yaml
evidence_id: CLOUD-EV-EXAMPLE-007
service: SECURITY_SECURITY_ASSURANCE
control_id: CLOUD-DATA-03
policy_revision: baseline-example-r3
collected_at: "2026-11-28T03:15:00Z"
cloud:
  provider: aws
  account_alias: example-security-staging
  region: ap-southeast-1
resource:
  type: object_storage_bucket
  id: example-internal-data-unique-name
  classification: internal
source:
  type: cloud_control_plane_api
  configuration_ref: artifacts/bucket-config-redacted.json
  iac_commit: example-commit-abc123
assessment:
  expected: "No unauthorized public read access"
  actual: "Public-read path confirmed against canary object"
  classification: true_positive
  reviewer: "Security assurance reviewer"
tracking:
  ticket: CLOUD-EXAMPLE-127
  retest: pending
limits:
  - "Only designated staging bucket and canary object checked"
```

The manifest must state clearly that data is a **point-in-time snapshot at collection**, not a promise that configuration will remain unchanged later. With automation, record tool version, access scope, asset inventory timestamp, and job completion/incomplete status.

### 10.2. Integrity, confidentiality, and traceability

An evidence package might contain `manifest.yml`, `policy-results.json`, `resource-snapshot-redacted.json`, `audit-events-redacted.json`, `triage.md`, and `retest-report.json`. When computing SHA-256 hashes for artifacts, store manifests/checksums in a system with restricted write access, change history, or policy-mandated signatures; a hash alone proves no provenance if an attacker can modify both file and checksum.

Cloud configurations sometimes include internal network names, ARNs/resource IDs, policy principals, secret references, and sensitive metadata. **Never store access keys or tokens in shared evidence.** Apply data minimization and redaction, keeping only configuration portions truly supporting the conclusion. If the unredacted original is stored separately, record which version produced the redacted copy.

### 10.3. Distinguishing "configured" from "operating"

| Control | Configuration evidence | Supplementary operational evidence |
|---|---|---|
| Audit logging | Policy enabling log stream and destination | Test event appears and is retained per policy |
| Backup | Backup plan and schedule | Successful restore test, measured RPO/RTO |
| Private database | Network ACL/firewall blocks Internet | Authorized connectivity check from external zone |
| Least privilege | IAM policy describing intended rights | Effective permissions evaluation, role action test |
| Encryption | Attribute specifying KMS/TLS | Check keys, permissions, valid operations, and connection paths |

Not every control requires runtime testing on every scan. However, for critical risks or multi-layer dependencies, a single config flag is rarely enough evidence.

## 11. Implementing assurance across AWS, Azure, and Google Cloud

Cloud providers use different resource models, attribute names, and tools, yet **security objectives** can usually be standardized at the organizational level. Do not port rule names verbatim from one cloud to another without accounting for how permission models and access paths work.

| Objective | AWS examples | Azure examples | Google Cloud examples |
|---|---|---|---|
| Inventory / posture | AWS Config and related asset inventory | Azure Resource Graph, Azure Policy | Cloud Asset Inventory, Organization Policy |
| Authorization | IAM policies, roles, Organizations controls | Azure RBAC, Microsoft Entra ID, Azure Policy | Cloud IAM, organization policies |
| Network | VPC, security groups, network ACLs | Virtual Network, NSG, firewall | VPC firewall rules, hierarchical policies |
| Object storage | S3 bucket policies and public access controls | Storage account/container access settings | Cloud Storage IAM and public access controls |
| Audit | CloudTrail and service-level logs | Azure Activity Log, diagnostic settings | Cloud Audit Logs and service-level logs |
| Keys / encryption | KMS, service encryption options | Key Vault and encryption options | Cloud KMS and encryption options |

This is a **conceptual map** suggesting where to collect data, not a guarantee that each tool checks every control completely. For instance, management events, data events, and data access rights may be logged through different mechanisms. Verify event types, scopes, regions, enablement modes, and costs in the specific architecture.

### 11.1. Common rule, tailored measurement

An organization-level requirement might state:

> "Every workload handling sensitive data must block public administrative access and maintain audit logs of privilege changes."

For each provider, identify the resources/APIs to inspect, permission evaluation combinations, network routes, and distinct log sources. Therefore, evidence should pair a **common control ID** with **cloud-specific test procedures**. This enables multi-cloud comparison while preserving technical accuracy.

### 11.2. Watch out for multi-layer permissions

An organization-level policy can deny an action even if a resource policy allows it. Conversely, a role without wildcards can combine multiple permissions to achieve a sensitive action. In networking, a public endpoint may sit behind a gateway, CDN, or proxy with its own policy. **Effective behavior** must be determined across the entire execution path, not from an isolated policy.

## 12. Triage, exceptions, and remediation

When a tool flags a "policy violation," the first step is **verification**, not immediately shutting down the resource. A configuration change can affect operations, availability, or emergency administrative access.

### 12.1. Statuses to distinguish

| Status | Explanation | Action |
|---|---|---|
| **True positive** | Effective configuration violates applicable condition | Assess risk, find owner, remediate or request risk acceptance |
| **False positive** | Rule misreports compared to actual config and policy | Save evidence, tune rule/scope or apply narrow suppression |
| **Inconclusive** | API/scan lacks permissions, incomplete inventory, unclear effectivity | Gather more data; never count as PASS |
| **Not applicable** | Condition does not apply to this asset class/data tier | Record rationale and policy version |
| **Accepted risk** | Real violation conditionally accepted by authorized authority | Record owner, expiry, mitigations, and review schedule |
| **Verified fixed** | Evidence confirms config or behavior passes post-change | Store retest; continue monitoring drift |

**Example:** a security group opening `0.0.0.0/0` on an internal VM's admin port is a priority finding for investigation. If that port is actually a public reverse proxy port designed for users, the rule may be mis-scoped. If the rule is right yet operations temporarily needs broad access, that is a **risk exception** requiring time limits and approval—not a false positive.

### 12.2. Risk-based prioritization

Prioritization should weigh:

- **Data/asset sensitivity:** secrets, personal data, payment details, administrative systems.
- **Reachability:** public Internet, partner networks, internal VPCs, restricted principals.
- **Effective privileges:** reading data, altering policies, creating credentials, destroying backups, halting logging.
- **Exploitability and conditions:** authentication required, supplementary defenses, indirect paths?
- **Blast radius:** single resource or whole organization, one region or multiple accounts.
- **Supporting evidence:** logs indicating unauthorized changes or live behavior, versus heuristic alerts alone.

Scanner severity is an input, never a substitute for system-level risk assessment. Do not automatically treat every "public" rule as Critical or every missing-log alert as Low.

### 12.3. Safe remediation

Recommended workflow:

1. **Confirm finding:** resource ID, owner, current state, baseline, and context.
2. **Assess change impact:** which services depend on the rule; will legitimate customers/automation be blocked?
3. **Prepare controlled change:** PR/IaC or ticket per policy; include rollback plan.
4. **Deploy in appropriate window:** prefer managed pipelines with auditing.
5. **Re-verify:** confirm observed state, effective access/behavior, and valid functionality.
6. **Close evidence loop:** record commit/change ID, timestamp, reviewer, retest results, and remaining gaps.

For resources involved in an ongoing incident, emergency procedures may differ from standard workflows. Even then, record an audit trail and reconcile IaC/baseline afterward.

### 12.4. Exceptions must be narrow, conditional, and time-bound

An exception record should include:

```yaml
exception_id: CLOUD-EXAMPLE-EX-012
control_id: CLOUD-NET-02
resource: example-admin-bastion
reason: "Temporary maintenance access through approved source IP"
allowed_scope:
  source_cidr: "192.0.2.10/32"
  port: 22
owner: platform_operations
approved_by: security_risk_owner
expires_at: "2026-12-01T00:00:00Z"
compensating_controls:
  - "Restricted identity and audit logging"
review_trigger:
  - "Maintenance ends"
  - "Network path or role changes"
```

This is a fictitious template using a documentation-range IPv4 address. Real addresses must match the organization's authorized sources. Exceptions should never simply say "Ignore until further notice"; they must link findings, resource scope, accountable owners, and automatic expiration or review triggers.

## 13. Organizing a continuous configuration checking program

A sustainable workflow connects multiple roles: resource owners, cloud/platform teams, developers, security teams, and risk approvers. Never hand total responsibility to a single CSPM dashboard.

| Role | Responsibility |
|---|---|
| Service / resource owner | Define access needs, classify data, remediate findings, confirm impact |
| Platform / cloud team | Manage landing zones, accounts, foundational IAM, policy enforcement, and telemetry |
| Developer / DevOps | Maintain IaC, review PRs, avoid introducing out-of-band drift |
| Security Assurance / AppSec | Define check criteria, verify critical findings, evaluate evidence quality |
| Risk owner / approver | Decide accepted risk within authority; set expiry and compensating controls |
| Audit / compliance | Verify traceability of controls, evidence, and decisions; surface non-compliant scope |

### Recommended workflow

```text
1. Inventory: know accounts, projects, regions, resources, and owners
2. Classification: data, risk tiers, and applicable baselines
3. Prevention: guardrails, IaC validation, and policy-as-code in PRs
4. Deployment: reviewed changes, recording build/change IDs
5. Detection: scan observed state, audit events, and inventory deltas
6. Triage: verify TP/FP/inconclusive and impact
7. Remediation: resolve via safe change or approved exception
8. Retest: verify controls and behavior, update evidence
9. Review: measure drift, coverage, and policy effectiveness; refine baselines
```

### Avoiding monitoring blind spots

New accounts may sit outside inventory; a skipped region can keep dashboards "green" while assets go unassessed. Each aggregation run must record **total expected resources, assessed resources, excluded resources, and reasons for gaps**.

Never use falling finding counts as the sole metric. Findings may drop because resources were fixed—or because scanner permissions were revoked or tooling broke. Track execution health and coverage to interpret trends accurately.

## 14. Metrics for evaluating effectiveness

| Metric | How to measure | Known limitations |
|---|---|---|
| **Inventory coverage** | Checked accounts/projects, regions, and resources / total in scope | Source inventory itself may be incomplete |
| **Baseline compliance** | Share of applicable resources passing post-verification | Do not compare across differing baseline/rule revisions |
| **Time to detect drift** | Time from policy-violating change to finding creation | Depends on log/snapshot latency and timestamps |
| **Time to remediate** | Time from confirmed TP to passing retest | Segment by severity and asset class |
| **Finding owner rate** | Findings with real assignees and tickets | Wrongly assigned owners still inflate numbers |
| **Inconclusive count** | Findings lacking permissions or data to decide | Never auto-close to shrink backlogs |
| **Overdue exception rate** | Accepted risks unreviewed past expiry | Watch for expired exceptions lacking rollback |
| **Evidence completeness** | Findings/runs holding resource, rule, time, actual, decision, retest | Complete fields do not guarantee technical accuracy |

**Example:** 200 resources are in scope; 180 were checked successfully by the scanner, 12 lacked API read permissions, and 8 are not yet onboarded. Coverage is `180/200 = 90%`. If 162 of the 180 checked resources pass baseline verification, compliance **within the checked set** is `162/180 = 90%`. Never report "the entire cloud achieved 90% compliance" without noting the 20 unassessed resources.

Ratios are meaningful only with clear denominators, stable asset scope, and known policy versions. Legitimately excluded assets must also be disclosed in reports so reviewers understand exact conclusion boundaries.

## 15. Practice exercise: evidence-backed cloud configuration assessment

**Scenario:** A development team stores internal files in object storage in a test environment. A scanner raises finding `CLOUD-DATA-03`: "Bucket allows potential public access." You are granted read-only access to cloud configurations, policy results, IaC source, and a canary object containing no personal data.

### Tasks

1. **Define scope:** cloud account, region, resource ID, environment, owner, and data classification.
2. **Write control condition:** expected behavior of an internal bucket and how to verify across multiple permission layers.
3. **Reconcile IaC and observed state:** identify which configs appear in code and which are effective.
4. **Verify alert:** check policy/resource settings and run an authorized read-only canary test, paired with a valid-actor control.
5. **Triage:** classify as TP, FP, or inconclusive with evidence, not relying on a single scanner alert.
6. **If TP:** assess impact, propose remediation, describe integration effects, and outline rollback.
7. **Design retest:** verify private read is denied to unauthorized actors, valid actors still work, and IaC aligns.
8. **Assemble evidence package:** record manifest, expected/actual, sanitized snapshots, policy version, owner, ticket, and limitations.
9. **Extend:** explain how to monitor drift so similar alerts do not recur.

### Practice worksheet

```markdown
Control ID / policy revision:
Resource ID / account / region:
Environment / data classification:
Owner and authorized scope:
Baseline requirement:
IaC commit / planned configuration:
Observed cloud configuration and collected_at:
Effective access / behavior test:
Positive and negative control:
Expected vs actual:
Finding classification and rationale:
Risk and impacted data assumptions:
Remediation / rollback plan:
Retest evidence:
Exception reference if applicable:
Untested paths and limitations:
Reviewer:
```

**Pass criteria:** clear traceability **control → resource → planned configuration → actual state → check results → decision → retest**; explicit separation of real issues from insufficient data; secrets protected; safe remediation plan; and no claims exceeding scope.

## 16. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using IaC scan alone to declare cloud policy compliance | Misses drift and manually created resources | Verify observed state post-deploy and maintain continuous inventory |
| Reading only a single "public" flag | Misses effective access and alternate sharing paths | Reconcile policies, ACLs, principals, access paths, and behavior |
| Treating every public resource as a vulnerability | False positives on intentionally public services | Classify assets, expected behavior, and valid exceptions |
| Assuming enabling encryption guarantees data protection | Key policies may be overly broad or read rights mis-scoped | Check key access, identities, lifecycle, and data model |
| Enabling logging without testing event delivery | Log pipeline may be broken or incomplete | Verify sample events, destinations, retention, and delete rights |
| Having backup jobs without restore tests | Does not prove RPO/RTO compliance | Run recovery tests and record results |
| Concluding PASS from zero scanner findings | May reflect missing permissions, regions, or resources | Monitor coverage and collection errors |
| Fixing directly in console without updating IaC | Drift returns on next deployment | Reconcile management source and review changes |
| Auto-remediating every policy violation | Can disrupt production services | Assess impact, bound automation, prepare rollback |
| Suppressing findings indefinitely | Risky configs persist unmanaged | Narrow exceptions with owners, expiry, and review triggers |
| Pasting raw configs with secrets into public tickets | Leaks sensitive system details | Redact and access-control evidence packages |
| Using staging results to claim production security | Differences in policies, IAM, network, or data | Disclose limitations and verify production per policy |

## 17. Summary

**Cloud Configuration Assurance** is the continuous process of verifying that operational configurations satisfy approved requirements and security baselines. It must span **resources, permissions, networking, data, cryptography, logging, recovery, workloads, and governance policy layers**, while accounting for differences between IaC, observed state, and effective behavior.

Its core value for **SECURITY_SECURITY_ASSURANCE** is the evidence chain **risk → security control → expected configuration → actual configuration check → evaluation → remediation or exception → retest → audit**. Only with clear provenance, scope, timestamps, accountable owners, and repeatability does a "compliant" outcome carry enough weight to support security decisions in development and operations.
