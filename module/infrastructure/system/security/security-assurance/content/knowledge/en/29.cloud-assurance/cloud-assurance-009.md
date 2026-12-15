# Cloud Configuration Review: Evidence-Based Cloud Configuration Assessment

In a cloud environment, a small configuration change can significantly alter the security posture: an IAM permission group is broadened, a storage repository becomes public, an administrative endpoint is exposed to the Internet, or an audit log source is turned off. Many settings can be changed through management consoles, APIs, Infrastructure as Code (IaC), automation services, and operators' emergency actions. Therefore, an organization must inspect the **currently effective configuration state**, compare it against security requirements, verify findings, and retain point-in-time evidence.

**Cloud configuration review** is the methodical evaluation of cloud account, service, and resource configurations to determine whether they satisfy control objectives and accepted risk levels. In the **SECURITY_SECURITY_ASSURANCE** module, it is part of **continuous security assurance**: linking requirements and security controls to technical evidence, verification results, deviation findings, and remediation workflows.

A sound review must answer five questions: **Which resources are being inspected? What should the correct configuration be? What is the actual state? Why does the deviation create risk in this context? What evidence proves both the conclusion and the remediation?**

## 1. Objectives and Boundaries of Cloud Configuration Review

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Define review scope from inventories of accounts, services, resources, and data flows.
2. Establish configuration baselines tied to security objectives and the cloud service's responsibility model.
3. Collect configuration state via APIs, config exports, or IaC; assess effective permissions and applicability conditions instead of reading a single isolated attribute.
4. Classify findings by risk level, distinguishing true deviations, approved exceptions, and insufficient-evidence cases.
5. Produce traceable reports and close the loop through remediation, retesting, and configuration drift monitoring.

### 1.2. How Configuration Review Differs from Other Activities

| Activity | Core question | Example evidence |
|---|---|---|
| **Configuration review** | Does the currently effective configuration meet baselines and control objectives? | Policy/IAM exports, network parameters, encryption options, log configs, reconciliation results. |
| **Vulnerability assessment** | Do workloads or software have known vulnerabilities? | Version lists, CVE scan results, and exploitability assessments. |
| **Penetration testing** | What impact can be achieved by exploiting a weakness chain within authorized scope? | Technical evidence chains and verified impact levels. |
| **Architecture / security design review** | Do design, trust segmentation, and control choices match risks? | Architecture diagrams, data flows, threat models, design decisions. |
| **Compliance audit** | Is there sufficient evidence meeting defined audit/regulatory requirements? | Procedures, periodic control execution, sampling results, and exceptions. |
| **Cloud Security Posture Management (CSPM)** | Can configuration deviations be continuously detected, aggregated, and tracked at scale? | Automated findings, affected resources, drift history, and remediation tracking. |

These activities complement rather than replace one another. A tool reporting "encryption enabled" does not prove keys are properly authorized; a firewall configuration without public admin ports does not prove the application lacks vulnerabilities; a provider certification does not prove a tenant has applied the customer's baseline.

### 1.3. Shared Responsibility Determines Assessment Scope

Reviews must align with what the customer can configure and the obligations they must meet. With IaaS virtual machines, customers typically manage security groups, guest OS, administrative accounts, and in-VM software. With managed databases, the provider may manage the host and runtime, yet the customer remains responsible for connectivity, database permissions, policies, backup options, and certain service parameters. With SaaS, customers focus on tenant settings, SSO/MFA, user roles, data sharing, integrations, and retention where supported.

If a setting falls under CSP control, request assurance evidence suited to the service scope. Never mark a control "passed" simply because the customer cannot see that setting. Record each party's tasks and the organization's accountable owner.

## 2. Building Baselines from Risks and Requirements

A **configuration baseline** is a set of expected conditions for each resource type or environment. Baselines must have a version, owner, security rationale, applicability conditions, and verification methods. They can draw from internal policies, threat models, contractual requirements, CSP hardening guides, and reference frameworks like CIS Benchmarks, CSA Cloud Controls Matrix, or NIST SP 800-53. Never treat a reference baseline as a mandatory configuration applied verbatim to every environment.

A control should clearly separate:

- **Objective:** the security outcome to guarantee, e.g., "only authorized accounts may read customer data."
- **Configuration requirement:** the concrete condition, e.g., "public access is blocked and read permissions are restricted to approved identities."
- **Applicability:** which resources, which environments, and which technical exceptions.
- **Verification:** where to pull data, which conditions to check, and what evidence suffices.
- **Owner and response:** who handles findings, who approves exceptions, and when to reassess.

Example of a sufficiently concrete baseline:

| ID | Target | Expected criterion | Verification method |
|---|---|---|---|
| IAM-01 | Interactive administrative accounts | MFA is enforced per policy for all in-scope principals. | Export IAM/SSO configs, principal lists, policies, and evaluate effective state. |
| IAM-02 | Machine and service roles | Permissions are scoped to duties; no unapproved broad wildcards. | Effective policies, trust relationships, cross-account permission analysis. |
| NET-01 | Network ingress | Administrative ports are not open to the Internet unless an approved exception has safeguards. | Security groups/NSGs, firewalls, routes, public IPs, and actual connectivity paths. |
| DATA-01 | Object storage containing sensitive data | Not publicly accessible in violation of policy. | Public-access settings, bucket/container policies, ACLs, inherited policies, and safe access tests if allowed. |
| DATA-02 | Databases and storage | Encryption is enabled as required; key usage rights are restricted. | Encryption status, key metadata, key policies, and related permissions. |
| LOG-01 | Org/account-level auditing | Required management logs are enabled, sent to protected storage, and have proper retention. | Log source configs, storage destinations, ingest health, and verification events. |
| RES-01 | Managed databases | Only needed connections permitted and backups meet approved recovery goals. | Network endpoints, access rules, backup policies, and restore drill results. |
| GOV-01 | Critical resources | Has owner, data classification, and environment to determine policy. | Inventory, tags/metadata, application maps, and system owner confirmation. |

The entries in this table are **illustrative guidelines**. For real-world implementation, replace them with organization-approved control IDs, rules, and thresholds. For example, "all admin ports must be closed" might not fit a dedicated bastion; reviews must examine access paths, authentication conditions, and exceptions.

### Scope Matrix

Do not apply every check to every resource. You can construct a table as follows:

| Resource type | Production with sensitive data | Development without real data |
|---|---|---|
| Object storage | Block public access, least privilege, encryption, audit, appropriate retention/backup. | Block public access per policy, least privilege, encryption and logging matched to risk level. |
| VM / compute | Segmentation, access permissions, secrets, image config, logging, and host protection. | Check exposure, IAM, images, and logs at required level; remove unused resources. |
| Managed database | Private connectivity if required, authentication, encryption, backups, and restore capability. | Do not connect to real data unless approved; separate permissions and secrets. |
| Control plane | MFA/SSO, separation of duties, audit, protect privileged roles. | Still requires access control and audit; restrict permissions from test environments into production. |

**Core principle:** baselines derive from **risks and control objectives**; strictness varies by environment, yet rationales must be documented and properly approved.

## 3. Defining Scope and Building a Reliable Inventory

Review quality depends on answering "what has been sufficiently inspected?" You cannot take clean results from a subset of resources and conclude the entire system is secure.

At minimum, define:

1. **Organizational scope:** accounts/subscriptions/projects, management groups/organizations, tenants, OUs, and linked accounts.
2. **Technical scope:** regions, VPCs/VNets, subnets, identity providers, compute, containers, serverless, databases, storage, key management, logging, and managed services.
3. **Business scope:** applications, data sensitivity levels, data processors, Internet connectivity, external systems, and operational criticality.
4. **Configuration sources:** consoles, APIs, IaC, organization-level policies, deployment pipelines, automation, runtime settings, or manual changes.
5. **Timeframe:** data export timestamp, resource lifecycle, review frequency, log timeframe, or covered drift history.

Inventories should pull from appropriate multiple sources: resource management APIs, asset/CMDB systems, IaC state, and application owner records. When querying APIs under a low-privilege principal, confirm that results are not missing resources due to permissions, regions, pagination, or filters.

For example, configuration exports from one region **do not represent** unscanned regions. Similarly, data stores created directly in the console may not appear in IaC code. Both omissions must be recorded as *coverage gaps* and handled separately.

### Scope Representation Model

~~~text
Organization / Tenant
  ├─ Organization-level policies and centralized identities
  ├─ Production account
  │    ├─ Region A: VPC, Load Balancer, VM, Database, Storage
  │    └─ Region B: Backup, Logs, KMS
  ├─ Development account
  │    └─ Ephemeral resources and pipelines
  └─ SaaS / third-party services
       └─ Tenant settings, SSO, sharing policy, audit
~~~

This diagram only depicts layers to inventory. For hybrid or multi-cloud systems, add cloud-to-on-premises links, federation, cross-account permissions, data-transfer paths, and operational service providers.

## 4. Collecting Configurations and Re-Verifiable Evidence

### 4.1. Choosing Appropriate Data Sources

Three common sources exist:

- **Actual state via API / control plane:** reflects configurations currently reported by the cloud management plane at collection time. This is the primary source for verifying what is deployed.
- **Infrastructure as Code and policy-as-code:** reflects intended configurations, review history, and pre-deployment gates. May omit manually created resources or post-deployment edits.
- **Audit logs and control execution results:** show who changed what and when, plus operational control proof. Logs may not cover all settings or events if not previously enabled.

Sometimes **effective permissions** must be read, encompassing resource-attached policies, identity policies, organizational inheritance, trust relationships, ACLs, and blocking layers. A single attribute cannot prove actual access capability.

Perform most checks using read-only permissions with the minimum necessary scope. Tests that generate traffic, expose data, alter settings, or impact services require explicit approval/scope. Never include tokens, private keys, personal data, or full secrets in reports.

### 4.2. Attributes to Record for a Review

| Evidence field | Purpose |
|---|---|
| Control ID, baseline version | Know what expectation was applied. |
| CSP name, service type, account/project, region | Know which exact location/resource the conclusion applies to. |
| Resource ID, environment, owner, classification | Know criticality and remediation owner. |
| Data source, collector identity, UTC timestamp | Assess evidence provenance and freshness. |
| Check / rule version and observed value | Enable re-running and reproducing results. |
| Inherited conditions, related layers, exceptions | Avoid false conclusions from inspecting only one config layer. |
| Result, risk level, finding ID, retest evidence | Track through closure of the remediation loop. |

A **screenshot** can aid explanation but usually lacks the precision needed to trace configurations accurately. Prefer data exports with timestamps and resource IDs; restrict access to the evidence store. If proving data has not been tampered with is required, use checksums and audit trails for evidence files per organizational policy.

### 4.3. When "Intended" Configuration Differs from Actual State

For example, an IaC repository defines a private bucket. Post-deployment, an administrator edits the policy in the console to share externally. Results:

- Reading IaC source yields **PASS for intended configuration**.
- Reading control-plane state yields **FAIL for actual state**.
- Comparing both sources yields a **configuration drift** finding.
- Audit logs may identify the actor and timestamp if sufficiently recorded.

Both evidence types should be retained, because fixing directly in the console does not update IaC source, and fixing IaC does not prove successful deployment.

## 5. Configuration Areas Requiring Deep Review

### 5.1. Identity, Access, and Administrative Privileges

Inspect root/break-glass accounts, MFA/SSO, user lifecycles, service accounts, privileged roles, wildcard permissions, assume-role policies, cross-account access, long-lived tokens/API keys, and session durations. In the cloud, **an indirect delegation path** can be riskier than permissions attached directly to an account.

Sample question: Can a workload in a development account assume a role to read production data? If policies on both sides permit it, inspecting only the production account's policies might miss the privilege escalation path.

Evidence to inspect includes **effective permissions**, organizational constraints, policy conditions, trust policies, target resources, and actual access flows. When effective permissions cannot be determined automatically, mark as requiring manual verification.

### 5.2. Network Exposure and Segmentation

Review public addresses, routes, NAT/Internet gateways, firewalls, security groups/NSGs, network ACLs, private endpoints, peering, VPNs, load balancers, and management paths. Never conclude a port is Internet-reachable solely from one allow rule, as routes, firewalls, subnets, public IPs, and other blocking layers apply.

Prioritize exposed administrative endpoints, Internet-facing databases violating design, "allow all" rules, and unsegmented connections across trust zones. When verifying reachability, use network path models or authorized tests with bounded impact.

### 5.3. Storage, Databases, and Data Protection

Check public read/write exposure, resource policies/ACLs, encryption at rest, TLS, key-administration separation, data versioning, logging, retention, backups, and data deletion configurations. Data classification and sharing models matter: a public static website may be intentional, whereas an invoice bucket must remain private.

Do not confuse **encryption feature availability** with **proper encryption configuration**. Reconcile the chosen key type, who can use/delete keys, which services use the keys, and the impact of disabling a key. For backups, examine recoverability, replica-deletion rights, and independence required by risk tolerances.

### 5.4. Logging, Monitoring, and Alerting

Review enabled audit event types, covered regions/accounts, retention periods, log destinations, log modification/deletion rights, SIEM integration, alerting on critical events, and finding workflows. A configured log sink **does not prove** events reach monitoring systems; verify ingestion and run an authorized test event.

If log sources themselves are disabled in high-privilege accounts, that can be a top-priority risk even if no anomalous behavior has been recorded.

### 5.5. Workloads, Containers, and CI/CD

For VMs, evaluate machine images, metadata service access, attached IAM roles, network ports, managed identities, and customer-controlled workload protections. For Kubernetes, inspect RBAC, admission policies, network policies, secret management, service account permissions, API server exposure, and cluster logging; responsibility scopes differ between self-managed and managed clusters.

For serverless, review execution permissions, public triggers, environment variables holding secrets, network settings, and log sources. For CI/CD, inspect pipeline permissions to create/modify cloud resources, OIDC identity bindings, and secret handling. A secure deployment manifest combined with an overly privileged pipeline remains a major risk vector.

### 5.6. Governance and Organization-Level Configurations

Foundational configurations include policy guardrails, region restrictions, centralized logging accounts, resource creation rules, ownership tagging, separation of duties, key/secret policies, and exception processes. Inspect both **organization-level policies** and actual individual resource settings. A guardrail blocking new actions may not automatically remediate legacy resources; verify actual effect.

## 6. Review Process from Planning to Conclusion

~~~mermaid
flowchart TD
    A["Define security objectives and scope"] --> B["Establish inventory and versioned baseline"]
    B --> C["Collect actual state and IaC sources"]
    C --> D["Run checks and store evidence"]
    D --> E["Verify context, effective rights, and exceptions"]
    E --> F{"Control conclusion"}
    F -->|PASS| G["Save result and recheck schedule"]
    F -->|FAIL| H["Assign owner, assess risk, and remediate"]
    F -->|INCONCLUSIVE| I["Gather missing data or controlled test"]
    F -->|NOT_APPLICABLE| J["Record non-applicability rationale"]
    H --> K["Retest on actual state"]
    I --> D
    K --> F
    G --> L["Monitor drift and changes"]
    J --> L
    L --> C
~~~

An assessment cycle can proceed as follows:

**Step 1 — Planning.** Tie the review to business context, data classification, threat models, and control requirements. Assign system owners, cloud/platform teams, security assurance, and risk approvers. Lock evidence timestamps, scope, and verification methods.

**Step 2 — Verify completeness.** Reconcile accounts, regions, and resources against approved scope. Explicitly list inaccessible accounts, unsupported regions, or resource types lacking rules; never merge "uninspected" items into PASS rates.

**Step 3 — Collect state.** Export configurations from APIs and related policy sources, check inherited settings, and compare with IaC if present. Record timestamps, rule versions, and resource IDs. If API results are truncated by permissions or pagination errors, mark evidence incomplete.

**Step 4 — Compare against baseline.** Run automated rules for machine-checkable conditions; use manual reviews for complex conditional policies, trust paths, business exceptions, or effective outcomes that cannot be trivially inferred.

**Step 5 — Triage and confirm.** Check context: data types, environment, Internet exposure, permission enforceability, compensating controls, and exception approvals. Avoid filing tickets for "vulnerabilities" stemming solely from scanner misinterpretation of an asset.

**Step 6 — Record findings.** Each finding needs expected conditions, observations, risks, potential impact, evidence, and remediation steps. Distinguish PASS, FAIL, INCONCLUSIVE, and NOT_APPLICABLE statuses.

**Step 7 — Remediate and retest.** Apply changes via configuration management; update IaC or guardrails to prevent recurrence; verify post-deployment state and close tickets with evidence. If risk must be accepted, obtain authorized decisions, validity dates, and compensating controls.

**Step 8 — Continuous review.** Run checks on PRs, pre-deploy, post-significant-changes, and on risk-based schedules. Drift alerts must route to actionable owners rather than merely populating a dashboard.

## 7. Concluding Based on Control Status

A clear outcome schema prevents painting unverified states green.

| Status | Definition | Handling |
|---|---|---|
| **PASS** | Scope and evidence suffice to confirm control criteria are met. | Retain evidence, timestamps, and re-review schedule. |
| **FAIL** | Evidence shows actual state fails applicable requirements. | Create finding, set priority and owner, fix, then retest. |
| **INCONCLUSIVE** | Missing data, unable to determine effective permissions, scan failure, or insufficient basis to conclude. | Collect additional data, manually confirm; never mark PASS. |
| **NOT_APPLICABLE** | Control genuinely falls outside resource scope per approved applicability rules. | Record rationale and verifier; re-review upon change. |

An **approved exception** is a governance attribute on a FAIL or deviation, not a transformation into PASS. For example, a public admin port violating the baseline yet having temporary approval and compensating controls: technical status still records the deviation alongside the accepted risk until expiration.

### Contextual Prioritization

Do not rank purely by a scanner's "critical" label. Evaluate:

- **Impact:** sensitive data, administrative roles, application criticality, disruption potential.
- **Exploitability:** actual Internet reachability, authentication conditions, ability for outsiders or other principals to abuse permissions.
- **Chained attack paths:** misconfigurations enabling secret access, role assumption, or lateral movement from development to production.
- **Scope and persistence:** how many resources are affected, how long the state existed, whether logs exist.
- **Compensating controls:** actual effectiveness and reliability of proven mitigating measures.

For instance, a security group allowing port 22 from all IPs on a VM lacking an Internet route may not be directly reachable yet; it still needs review since subsequent routing changes could expose it. Conversely, a public database holding sensitive data with weak admin accounts warrants much higher priority. Conclude based on reachability paths and evidence rather than guessing from one attribute.

## 8. Illustrating Detection, Verification, and Remediation

Hypothetical scenario: an accounting app stores invoices in object storage within a production account. The baseline forbids public access. A scanner detects a policy granting read permissions to a broad principal.

**Do not immediately conclude data was exposed.** Verify whether the policy is effective or blocked by another configuration layer, the resource and object types, applicable conditions, whether sensitive data is present, and whether evidence of actual access exists. Simultaneously, do not dismiss the alert solely because a "block public" flag is enabled if alternate grant paths remain.

Illustrative review record in YAML, **not representing any CSP schema or API**:

~~~yaml
review:
  id: CLOUD-REV-2026-011
  baseline_version: "1.3"
  collected_at_utc: "2026-11-28T03:00:00Z"
  scope:
    account: "production-example"
    region: "region-a"
    resource_id: "object-storage/invoices-prod"

control:
  id: DATA-01
  objective: "Disallow public access to invoices"
  applicability: "Object storage containing confidential data"
  expected: "No effective public access path"

observation:
  source: "Cloud configuration API"
  policy_allows_broad_read: true
  organization_level_block: "unknown"
  resource_level_block: false
  effective_public_access: "not_yet_confirmed"

assessment:
  result: "INCONCLUSIVE"
  reason: "Inherited policies and effective permissions not yet fully verified"
  next_action: "Reconcile inherited policies, principals, and access conditions"
  evidence_reference: "evidence-store/reviews/CLOUD-REV-2026-011"

ownership:
  accountable: "Accounting Service Owner"
  remediation_owner: "Cloud Platform Team"
  risk_approver: "Authorized Risk Owner"
~~~

The IDs, region, timestamps, and outcomes are hypothetical data to present structure. Unconfirmed conditions must remain **INCONCLUSIVE**; do not guess FAIL or PASS.

If subsequent verification confirms an effective policy-violating public access path, create a finding:

| Attribute | Illustrative content |
|---|---|
| **Finding** | DATA-01 — Object storage containing invoices has effective public read access |
| **Evidence** | Resource ID, current policies, public-block configs across layers, timestamps, authorized access-path test results |
| **Impact to assess** | Outsiders can read data; must determine object scope, sensitivity, and access history |
| **Immediate action** | Restrict permissions to legitimate principals; preserve logs and assess potential data incident |
| **Preventive action** | Fix IaC policies, guardrails, and pipeline checks to prevent recurrence |
| **Closure criteria** | Actual state blocks unauthorized access, retest PASSES, ticket and evidence links attached |

If the review uncovers severe ongoing exposure, organizational incident response and data protection processes may need activation alongside configuration fixes. Never test by downloading real customer data without authorization.

### Distinguishing Configuration Checks from Impact Proof

A policy allowing broad access is evidence of a **potentially risky configuration**. Asserting "data was accessed without authorization" requires activity evidence such as access logs, audit events, or investigation findings; many environments lack sufficient telemetry for certainty about past events. Reports must separate **exposure**, **exploitability**, and **observed access**.

## 9. Automation with Policy-as-Code and Drift Detection

CSPM tools or cloud scanners can collect configurations on schedule and apply rules. CI/CD checks can block misconfigurations pre-deployment. Both must use approved baselines with versions and owners.

**Pseudocode** example illustrating control logic only, not a policy usable directly on a CSP:

~~~text
FOR each resource IN inventory:
    baseline = applicable_baseline(resource)
    IF baseline is unknown:
        result = INCONCLUSIVE
    ELSE:
        observed = read_effective_configuration(resource)
        IF observed is incomplete:
            result = INCONCLUSIVE
        ELSE IF resource is outside applicability:
            result = NOT_APPLICABLE
        ELSE IF meets_all_requirements(observed, baseline):
            result = PASS
        ELSE:
            result = FAIL
            create_finding(resource, baseline, observed, owner)
    store_evidence(resource, result, timestamp, baseline.version)
~~~

In practice, `read_effective_configuration` must resolve inherited policies, IAM, and complex rules. A scanner may only surface a **candidate finding** for expert verification. Checks based on IaC state must be kept distinct from running-state assessments.

A control workflow can connect:

~~~text
IaC pull request
  -> Format check, policy-as-code, and peer review
  -> Change approval
  -> Pipeline deployment
  -> Deployed configuration scan via API
  -> Deviation detection / route alert with owner
  -> Fix configuration source and retest
  -> Store evidence in control register
~~~

For short-lived resources, weekly scans can miss their entire lifecycle. Combine creation-time controls, preventive guardrails, change events, and sufficiently frequent risk-based scans. For drift, retain baseline and policy history to distinguish criteria changes from resource changes.

### Risks of Automated Remediation

Auto-remediation can shorten exposure windows yet also cause outages—for example, automatically blocking a live user-facing endpoint or altering a key policy so an application loses decryption rights. Only auto-fix pre-approved cases with clear rules, logging, rollback, and error handling. High-impact cases require human verification and proper change planning.

## 10. Ensuring Review Quality

### 10.1. Avoiding Common Misinterpretations

| Phenomenon | Cause | Proper handling |
|---|---|---|
| **False positive** | Rule sees a broad permission, yet an organizational layer blocks all related access paths. | Verify effective permissions; store evidence of the blocking layer. |
| **False negative** | Only scanning IaC while configurations were modified directly in the console. | Reconcile API state, audit logs, and drift. |
| **Incomplete scope** | Scanner lacks permission to read an account or skips a region. | Mark coverage gap, grant appropriate read permissions, and re-run. |
| **Orphaned exceptions** | Deviations ignored without an owner or expiration date. | Manage exceptions with rationale, risk, compensating controls, and review schedules. |
| **Stale evidence** | Snapshot captured prior to a major change. | Reassess post-change; record timestamps and link to resource versions. |
| **Counting alerts only** | One rule generates duplicate or outdated findings. | Group by control, resource, root cause, and confirmed status. |
| **Checking only "enabled"** | Logging/backup service is turned on yet fails to operate fully. | Verify effectiveness via test events/restores and observed data. |

### 10.2. Measuring Coverage and Effectiveness

Useful metrics include:

- **Inventory coverage:** proportion of in-scope resources discovered and uniquely identified.
- **Assessment coverage:** proportion of (resource, applicable control) pairs evaluated with sufficiently fresh evidence.
- **Evidence freshness:** proportion of evidence still within policy-accepted age windows.
- **Open findings by priority:** confirmed unresolved findings, broken down by age and owner.
- **Mean time to remediate (MTTR):** average duration from finding confirmation to verified remediation.
- **Recurrence / drift rate:** rate at which defects from the same root cause reappear after fixes.

For example, out of 100 in-scope resource–control pairs, 8 pairs failed data collection and 5 pairs had data yet could not be verified: **evidence-backed assessment coverage is 87/100 = 87%**. Never shift the 13 unverified pairs into PASS to polish reports.

Each metric must clearly define its denominator, measurement window, scope, and handling of added or deleted resources. Dropping alert counts may reflect genuine improvement or **loss of visibility**; review coverage alongside finding counts.

### 10.3. Verifying Source Reliability

For every review, confirm collectors hold sufficient read rights, APIs returned no errors or missed pagination, inherited settings were evaluated, the baseline matches the current version and time, resource sampling represents the full scope, and applicability rules are clear. If environments change rapidly across API calls, record the collection window and re-verify affected resources.

Formal reports must state **review limitations**. For instance, "no findings in scanned accounts" differs from "the entire cloud environment satisfies the baseline."

## 11. Handoff and Finding Lifecycle

A review report should contain: objectives, scope, collection date/time and methods, baseline version, control mappings, coverage and gaps, PASS/FAIL/INCONCLUSIVE/NOT_APPLICABLE results, confirmed findings, owners, risks, exceptions, evidence, remediation plans, and retests.

Practical responsibility model:

| Role | Primary responsibility |
|---|---|
| **Service / Application Owner** | Define business needs, classify data, remain accountable for service risks. |
| **Cloud Platform / Operations** | Maintain resources, technical baselines, IaC, and execute configuration fixes within managed scope. |
| **Security Assurance / Cloud Security** | Define verification methods, review outcomes, confirm findings, and assess evidence quality. |
| **Risk / Compliance** | Map applicable obligations, track exceptions and authorized risk acceptance processes. |
| **CSP / Managed Service Provider** | Deliver responsibilities, features, evidence, and support per service/contract scope. |

The **executor** may differ from the **accountable party**. Especially with managed services, delineate customer-managed settings from provider-operated configurations.

## 12. Scenario Exercise

An enterprise moves an ordering system to the cloud. The first review observes:

- A security group opens an administrative port from all IP addresses, yet the associated VM currently lacks a public IP.
- A bucket storing documents is configured as private in IaC, yet the actual policy was changed manually after the last deployment.
- Production account audit logging is enabled; however, operations finds no records forwarded to the SIEM over the past two days.
- The CSPM tool reports 100% PASS across 60 visible resources, while the business inventory lists 75 resources in scope.

**Question:** Can we conclude the environment meets configuration security standards? What actions and evidence are needed first?

**Suggested resolution:**

1. **We cannot conclude the entire environment passes.** Fifteen resources lack coverage; investigate causes (read permissions, regions, service types, or missing inventory) and flag a coverage gap.
2. For the **security group**, inspect routes, public endpoints, and effective access paths; do not assume the VM is Internet-reachable or safe. Assess residual risk, routing-change potential, and whether the admin port is genuinely needed.
3. For the **bucket**, export effective policy state and compare with IaC; check inherited conditions, public permissions, and data contents. If deviating from baseline, fix both the live policy **and** IaC source, investigate change logs, and retest.
4. For **logging**, inspect the pipeline from source to ingestion: sink settings, permissions, transmission errors, quotas, retention, and filter rules. Generate a safe test event if permitted and confirm it appears in the monitoring system.
5. Update the report with actual scanned scope, timestamps, individual control statuses, technical evidence, priorities, owners, and deadlines. Close findings only after post-fix evidence is verified.

The key takeaway of **Cloud configuration review** is that assurance quality does not depend on a "compliant" number shown by a tool. Conclusions must rest on **appropriate baselines, complete scope, verified effective configurations, traceable evidence, and remediations backed by retesting**.
