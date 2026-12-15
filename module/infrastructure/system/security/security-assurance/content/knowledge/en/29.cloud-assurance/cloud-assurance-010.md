# Cloud Control Evidence: Proving Cloud Security Controls Are Actually Effective

## 1. From "Compliant" Checkmarks to Trustworthy Evidence

A learning platform operates in the cloud using Java/Spring Boot APIs, Kubernetes, managed databases, object storage, and a key management service. The admin dashboard reports buckets are "encrypted," many IAM policies are "compliant," and audit logging is "enabled." The team lead concludes: "Cloud controls are secure, no further checking needed."

Yet a teacher in tenant A can still download report files belonging to tenant B because application authorization checks object ownership incorrectly. An export job runs under an overly broad service account. Audit trails in a secondary region are never forwarded to the central store. Buckets have encryption-at-rest enabled, yet downloaded objects are still accessed without proper authorization.

These examples show **"control enabled" does not automatically mean "security objective achieved."**

**Cloud control evidence** is information with defined provenance, scope, and timestamp used to support or refute a conclusion about the **design, implementation, operation, and effectiveness** of a security control in a cloud environment.

In the **Cloud assurance** chapter of module **SECURITY_SECURITY_ASSURANCE**, cloud control evidence sits at the core of **verifiable security assurance**: from risk analysis, requirements, and controls to verification, auditing, deviation detection, remediation, and continuous tracking across development and operations.

### Learning Objectives

After this lesson, you can:

1. Explain cloud control evidence and distinguish **declared configuration, actual state, and behavioral effectiveness**.
2. Map risk scenarios, security objectives, requirements, controls, tests, and evidence in a traceable chain.
3. Understand shared responsibility between cloud providers and customers; distinguish **inherited**, **shared**, and **customer-operated controls**.
4. Identify required evidence for IAM, network isolation, encryption, object storage, Kubernetes, logging, backups, cloud workloads, and data protection.
5. Evaluate evidence by **relevance, provenance, integrity, freshness, completeness, repeatability, independence, and limitations**.
6. Design automated evidence collection with least-privilege permissions, data minimization, and tamper controls.
7. Distinguish a finding of "evidence not yet collected" from a control "confirmed ineffective."
8. Build an assurance case and practice verification on a multi-tenant Java/Spring Boot learning platform scenario.

## 2. What Is a Cloud Control?

A **cloud security control** is a technical, procedural, or organizational measure designed to reduce security risk in systems using cloud resources. Examples include:

- Identity and Access Management (IAM) policies, workload identities, and grant/revocation workflows.
- Network segmentation, ingress/egress restrictions, private endpoints, or firewalls.
- Encryption at rest/in transit, key management, and certificate lifecycles.
- Logging, audit trails, alerting, and anomaly detection.
- Storage access policies, data classification, backups, and retention.
- Kubernetes admission policies, pod security, image integrity, and runtime isolation.
- CI/CD guardrails, IaC reviews, configuration drift detection.
- Incident response, vulnerability remediation, and periodic access review procedures.
- Controls operated by the cloud provider within their scope of responsibility.

Controls fall into multiple categories:

| Type | Objective | Example |
|---|---|---|
| **Preventive** | Stop unauthorized behavior before it occurs | IAM deny, admission gate, private route, authentication |
| **Detective** | Detect events or deviations | Audit logs, posture scanners, network anomaly alerts |
| **Corrective** | Fix issues that already occurred | Revoke keys, quarantine objects, roll back policies |
| **Deterrent** | Discourage violations via deterrence and accountability | Monitoring policies, notices of audited activity |
| **Compensating** | Meet an objective when primary controls cannot yet apply | Restricted egress, enhanced monitoring under an approved exception |
| **Administrative** | Establish accountability, approvals, and processes | Change approvals, access reviews, risk acceptances |

A control can act as both preventive and detective across layers. When collecting evidence, know **whether the specific claim is "prevents," "detects," or "remediates."** A system running in audit-only mode supports only detection claims, never prevention.

## 3. How Evidence Differs from Configuration Values, Findings, and Risk Assessments

| Component | Question answered | Example |
|---|---|---|
| **Risk scenario** | What could happen, who acts, and what is the impact? | Workload abused to read another tenant's reports |
| **Security objective** | How must assets be protected? | Data between tenants must remain isolated |
| **Requirement** | What condition must hold true? | Only authorized principals may read objects belonging to their tenant |
| **Control** | Which measure enforces the requirement? | IAM policies + app object authorization + storage ACLs |
| **Evidence** | What information shows the control exists and works? | Effective permissions, denied access tests, runtime logs |
| **Finding** | What fails to meet criteria, or lacks sufficient evidence? | One download route skips ownership checks |
| **Risk decision** | How is risk handled and who approves? | Fix, mitigate, or time-bound accepted exception |
| **Assurance claim** | What conclusion is supported by the evidence? | Export files cannot be read cross-tenant via tested paths |

**A screenshot showing "Encryption: Enabled" is evidence of a setting's state at one point in time**, yet cannot prove data cannot leak via API authorization, cannot prove keys have proper lifecycles, or that every in-scope object was verified.

### From "One Right Setting" to "Assured Security Property"

A control typically requires multiple conditions:

1. **Designed correctly:** design addresses the right threat scenario.
2. **Configured correctly:** declared values satisfy policy.
3. **Deployed correctly:** configuration is applied to the exact resources.
4. **Effective at runtime:** runtime/provider enforces the desired behavior.
5. **Operated continuously:** control keeps running; drift, exceptions, and failures are detected.

Missing one link weakens the claim. Evidence should cover the critical conditions per risk, rather than merely increasing screenshot counts.

## 4. The Claim – Argument – Evidence Chain in Cloud Assurance

An **assurance case** connects:

- **Claim:** what needs to be proven.
- **Argument:** why the controls and verification results suffice to support the claim.
- **Evidence:** inspectable records, tests, configurations, and observations.
- **Assumptions / context / limitations:** assumptions, scope, unconfirmed areas.

### Example Claim for Multi-Tenant Object Storage

> **CLM-DATA-01:** Within release R and cloud account A, report files belonging to the two tested tenants can only be downloaded through approved application paths by appropriately authorized principals; public access is denied.

Supporting that claim may require:

1. Data classification policy and per-tenant permission matrix.
2. Effective policies/IAM/resource ACLs for in-scope buckets/prefixes.
3. Application-level authorization review for download/export endpoints.
4. Negative tests with anonymous users and learners/teachers from another tenant.
5. Checks of signed URL TTLs, caches, and direct download routes if any.
6. Evidence covering object storage, runtime workload identity, API version, and test release.

Having only a bucket policy without checking application paths or actual principals is insufficient to support this broader conclusion.

```mermaid
flowchart TD
    R["Risk: cross-tenant report exposure"] --> O["Objective: tenant isolation"]
    O --> REQ["Requirement: only authorized principals read objects"]
    REQ --> C1["Control: application authorization"]
    REQ --> C2["Control: workload IAM + storage policy"]
    REQ --> C3["Control: logging + detection"]
    C1 --> E1["Evidence: API negative tests"]
    C2 --> E2["Evidence: effective permission tests"]
    C3 --> E3["Evidence: audit event + alert tests"]
    E1 --> G["Assurance argument and limitations"]
    E2 --> G
    E3 --> G
    G --> D{"Claim backed by evidence?"}
    D -->|Yes| A["Scoped assurance decision"]
    D -->|No| F["Gap / finding / investigation"]
    F --> REQ
```

**One evidence object can support multiple claims, yet links must be explicit.** Conversely, a critical claim typically requires multiple independent pieces of evidence at different layers.

## 5. Shared Responsibility Model and Inherited Evidence

The cloud does not transfer all security responsibility to the provider. The **shared responsibility model** specifies which parts the provider and customer own; boundaries shift across IaaS, PaaS, SaaS, managed service types, and contracts.

### 5.1. Split Across Service Models

| Model | Provider typically covers | Customer typically covers |
|---|---|---|
| **IaaS** | Physical infrastructure, part of platform virtualization | Guest OS, workloads, networks/security groups, IAM, apps, data, and configs |
| **PaaS** | Many managed platform/runtime components | Apps, data, identities, service configs, client access, and security choices |
| **SaaS** | Most of the application and service infrastructure | Identity/tenant configs, data, sharing policies, monitoring, and usage processes |
| **Managed database** | Certain platform operations, patching/backups per service tier | Access policies, data, encryption choices, networking, backup rules, query/app authorization |
| **Managed Kubernetes** | Part of control plane and managed services | Workloads, nodes depending on mode, RBAC, network policies, identities, images, data |

This is a broad division: read **the shared-responsibility documentation and terms for the actual service/region**. For instance, a managed service may auto-patch certain layers, yet the customer must still confirm configurations and responsibilities for components under their control.

### 5.2. Three Control Ownership Types

| Type | Interpretation | Typical evidence required |
|---|---|---|
| **Provider-inherited** | Customer inherits controls operated by provider within service scope | Provider assurance report, service scope, validity period, and exceptions |
| **Shared / complementary** | Provider supplies mechanisms; customer configures and operates their part | Provider docs/attestations **and** customer effective configs/tests |
| **Customer-operated** | Customer holds primary responsibility | IaC, runtime configurations, test results, audit/operations records |

### 5.3. Provider Certifications Do Not Automatically Prove Tenant Configuration

Providers may publish reports like SOC 2, ISO/IEC 27001, or assessments under relevant assurance programs. These are valuable when inspecting **system scope, services, time periods, exceptions, complementary user entity controls, and audit opinions**.

However:

- Provider certifications do not automatically prove a customer's bucket is non-public.
- Control-plane reports do not prove the application checks object ownership.
- Provider-inherited controls may cover only specific regions/services or reporting periods.
- Third-party providers in the processing chain still require examination per responsibility and specific data flows.

**Do not just ask "is the cloud provider certified?"—ask "which claims can be inherited, for which services/timeframes, and what additional customer evidence must be supplied?"**

## 6. Types of Cloud Control Evidence

### 6.1. Categorization by Layer

| Evidence type | Example | Claims typically supported |
|---|---|---|
| **Policy / design** | Threat model, baselines, control definitions, architecture decisions | Control is soundly designed |
| **Declared** | Terraform, CloudFormation, Bicep, ARM, Helm, Kustomize | Desired configuration is declared |
| **Review / change** | PRs, approvals, change tickets, plan/render outputs | Changes were reviewed and checked |
| **Control plane snapshot** | Cloud resource/IAM/network settings read from APIs | Administrative values at observation time |
| **Runtime observation** | Pod/container/image identities, node/network runtime | Live resources use matching configs |
| **Behavioral verification** | Allowed/denied API, network, IAM, storage tests | Control works against concrete behavior |
| **Operational logs** | Audit events, access logs, security alerts | Detection and continuous operation |
| **Continuity evidence** | Backup status, restore tests, replication/retention | Recoverability within defined targets |
| **Provider evidence** | Control reports/attestations and scope | Provider-managed control portions |
| **Exception / risk decision** | Waivers, residual risk approvals, expiry | Deviations governed under proper authority |
| **Remediation / retest** | Findings, fix commits, redeploys, test results | Issues resolved and verified in scope |

### 6.2. State Evidence vs. Behavioral Evidence

**State evidence** can show bucket policies lack public allows, firewall rules close ports, cloud logging is enabled, or keys are managed. It is essential yet sometimes insufficient, since policies interact or alternate routes to resources exist.

**Behavioral evidence** tests a specific property: anonymous principals fail to download dummy objects; unprivileged workloads fail to read dummy secrets; cross-tenant requests are denied without side effects.

**Operational evidence** adds that violations are detected, alerted, investigated, and handled in real operations.

These three groups should be **combined based on risk**, rather than picking one type to conclude for all controls.

## 7. Evidence Quality: Collecting More Is Not Automatically Better

A record does not become trustworthy evidence merely because a cloud provider API returned it. Evaluate relevance, provenance, and traceability.

| Criterion | Question to answer | Typical weak evidence |
|---|---|---|
| **Relevance** | Which claim/control does it prove? | Dashboard screenshot unrelated to security objective |
| **Provenance** | Who/which tool collected it from which source, using which identity? | CSV lacking cloud account, API, or collector |
| **Freshness** | When was it collected; does it reflect the current version? | Snapshot taken before IAM changes |
| **Scope completeness** | Covers every account/region/resource/tenant in the claim? | Checking one region and concluding for the whole org |
| **Correctness** | Does expected criterion match the security requirement? | Seeing encryption enabled and inferring zero data leakage |
| **Integrity** | Are there change trails, edit controls, hashes/retention? | Screenshots overwritable without audit trails |
| **Repeatability** | Can another reviewer re-collect/retest? | A comment saying "manually checked" |
| **Independence** | Is there review independence proportional to risk? | Fix author self-declaring tests passed with no evidence |
| **Timeliness** | Was evidence ready before release/audit decisions? | Marked PASS before collection |
| **Uncertainty disclosure** | Are coverage gaps or collector errors stated? | "0 findings" when scanner lacked resource read rights |
| **Confidentiality** | Does evidence expose secrets, PII, or restricted topology? | Putting raw tokens in tickets or public reports |

### 7.1. Point-in-Time Snapshots Do Not Prove Continuous Effectiveness

A check at 10:00 can confirm a policy was right then. If permissions change at 11:00, a month-long claim can no longer rest on the initial snapshot. To support **continuous assurance**, monitor changes, drift, audit alerts, periodic recertification, or risk-based scheduled tests.

### 7.2. "No Findings" Is Not Automatically Proof of Security

When a collector cannot read account B, the scanner may return "no violations" or omit resources; this is a **coverage gap**, not compliance. Collectors must report inventory completeness, permission failures, API throttling, last successful runs, and unobservable zones.

### 7.3. Good Evidence Includes Explicit Limitations

Example: "Tested denied anonymous read on bucket `reports-test` in account `A`, region `R` with dummy object, at `T`. Did not verify objects created in account `B` or cached signed links outside this flow."

This statement is far more credible than "Bucket is completely secure" because it specifies **what was done, where, when, and under what assumptions**.

## 8. Identifying Scope in Complex Cloud Environments

Cloud resources can share identical names across accounts/projects/subscriptions and regions. Thus evidence must include **stable identifiers**.

### 8.1. Key Dimensions

- **Organization / tenant:** organization or billing/security boundary per provider.
- **Cloud account / project / subscription:** governance and IAM policy domain.
- **Region / zone:** data and configurations can vary across regions.
- **Environment:** development, test, staging, production.
- **Service / workload:** APIs, workers, databases, identities, storage.
- **Resource identifier:** ARN, resource ID, full name, cluster/namespace/UID per provider.
- **Configuration source / version:** IaC commit, rendered plan, policy version.
- **Runtime artifact:** image digest, container/workload revision, instance ID.
- **Identity:** user/role/workload principal and effective policy.
- **Time window:** control validity window and record collection time.
- **Data classification:** public/internal/personal/sensitive; owner/tenant scope.

**Never treat a bucket name or Kubernetes Deployment name as globally unique.** Identical names across contexts lead to mis-mapping.

### 8.2. Evidence Identity Example

```yaml
scope:
  provider: "example-cloud"
  organization_id: "<organization-id>"
  account_or_project: "<account-or-project-id>"
  region: "<region-id>"
  environment: "staging"
  service: "report-service"
  resource_type: "object-storage-bucket"
  resource_id: "<provider-resource-identifier>"
  workload:
    cluster: "<cluster-id>"
    namespace: "learning"
    image_digest: "sha256:<verified-digest>"
  classification: "student-results"
  captured_at: "<UTC-timestamp>"
```

This template uses placeholders; in real environments pull values from authorized inventories and provider APIs rather than guessing.

## 9. Cloud Control Evidence Lifecycle

A program typically follows these steps:

```mermaid
flowchart LR
    I["Inventory + ownership"] --> P["Map risk / requirement / control"]
    P --> S["Plan collection scope"]
    S --> C["Collect with least privilege"]
    C --> V["Validate source, freshness, coverage"]
    V --> T["Test effective behavior"]
    T --> R{"Claim supported?"}
    R -->|Yes| A["Record scoped assurance decision"]
    R -->|No / unknown| F["Finding / gap / remediation"]
    F --> C
    A --> M["Monitor drift + changes"]
    M --> S
```

### 9.1. Design Before Collecting

Do not start by dumping the entire cloud account to JSON and hunting for meaning afterward. First define claims, needed evidence, sources, scope, collector identities, frequency, and retention.

### 9.2. Collect

Use provider APIs, platform inventories, policy tools, CI/CD, audit logs, and authorized tests. Prefer collectors with **read-only/least-privilege access**; tests with side effects must use test identities and dummy data.

### 9.3. Normalize and Link

Transform records into a consistent schema holding `control_id`, `resource_id`, `observed_value`, `collected_at`, `source`, `configuration_version`, `test_id`, and `result`. Preserve provider-specific context needed for interpretation.

### 9.4. Evaluate and Decide

Check whether evidence matches the claim, verifying coverage and freshness. If missing, record **NOT_ASSESSED** or **INCONCLUSIVE** instead of auto-marking PASS; if a violation is confirmed, open a finding.

### 9.5. Store and Reassess

Store evidence securely under access/retention policies; tie into release/risk decisions. Re-collect when sources/configs/identities change, controls change, exceptions expire, or new findings arise.

## 10. Evidence Matrix Before Diving Into Specific Controls

| Control | Declarative / state evidence | Behavioral / operational evidence | Limitations to note |
|---|---|---|---|
| IAM least privilege | Identity/resource policies, role bindings | Denied access with out-of-scope principals | Effective policies can be complex and context-dependent |
| Network segmentation | Security groups, firewalls, network policies | Allowed/denied network flows | Alternate routes, proxies, sidecars, or other policies |
| Storage privacy | Bucket/object policies, public access settings | Anonymous/cross-tenant reads denied | Signed URLs, application paths, CDN/cache |
| Encryption at rest | Service/key settings, key lifecycle records | Resource/object-level state, key usage evidence | Encryption does not replace authorization |
| TLS in transit | Listener/client/certificate configs | Negative TLS identity checks | Other ingresses, sidecars, truststore/client overrides |
| Audit logging | Log collection/retention configurations | Events generated, delivered, alerted | Latency, missing events, log access/integrity |
| Backup / restore | Backup policies, job records, retention | Restore drills and reconciled data | Backup success does not prove recoverability |
| Kubernetes posture | PodSpec, admission policies, RBAC | Runtime inspection, admission tests | Init/sidecars, node/CNI/provider boundaries |
| CI / supply chain | Branch policies, scans/SBOM/provenance | Build artifact match, deploy gate outcomes | Tests may be skipped or different artifacts deployed |
| Incident readiness | Runbooks, escalation policies, monitoring | Alert delivery, tabletop/test outcomes | Untested scenarios and on-call availability |

The upcoming sections apply this exact principle: **controls may be declared, yet claims of effectiveness require verification across concrete trust boundaries**.

## 11. IAM and Workload Identity Evidence

**Identity and Access Management (IAM)** is among the most critical controls when a learning platform stores exam scores, results, and personal data in the cloud.

### 11.1. A Verifiable IAM Claim

> `report-worker` may only write files into its assigned report storage zone and holds no rights to read/delete another tenant's data or administer IAM.

That claim must specify the exact identity, bucket/prefix/object, allowed actions, and how tenant boundaries are enforced. Never treat a policy named `least-privilege` as proof of effectiveness.

### 11.2. Permission Layers to Inspect

| Layer | What to check |
|---|---|
| **Principal identity** | Which identity does the pod/service actually use? Is it mapped to the right role/service account? |
| **Trust / assume relationship** | Which principals can assume the role or impersonate the workload? |
| **Identity policy** | Which actions/resources are permitted for the role/user/group? |
| **Resource policy** | Do buckets/keys/queues/services grant direct access to other actors? |
| **Organization / boundaries** | Are SCPs, permission boundaries, or provider deny mechanisms active? |
| **Session / context conditions** | Do claims, tags, network sources, time, and session policies affect rights? |
| **Temporary credentials** | How do TTL, refresh, rotation, and revoked identities behave? |
| **Alternate identity paths** | Static keys, metadata, cross-account trust, or admin automation? |

**Effective permissions result from combining multiple policies and contexts**, depending on the cloud provider. Reading a single allow statement does not prove total permissions, and a deny at one layer does not prove no other path reaches the same resource.

### 11.3. Recommended Evidence Set

1. Approved IAM requirements and resource ownership.
2. IaC or policy source with reviewed commits.
3. Control-plane snapshots of identity/trust/resource policies.
4. Actual runtime workload identities in use.
5. Positive tests for allowed actions.
6. Negative tests for forbidden actions/resources/tenants.
7. Corresponding cloud audit events for in-scope tests.
8. Change/access-review records and policy drift monitoring.

### 11.4. Testing Permissions Without Real Data

| Test principal | Hypothetical action | Expected |
|---|---|---|
| Worker A | Upload dummy file in zone A | Allow |
| Worker A | Read dummy object in zone B | Deny |
| Worker A | Delete dummy object in zone B | Deny |
| Worker A | Modify IAM policies/keys | Deny |
| Anonymous | Download private dummy report | Deny |
| Scoped Admin A | Access granted admin information | Allow, audited |
| Revoked credential | Continue calling API past allowed duration | Deny per lifecycle policy |

**Note:** If the storage backend uses a shared workload identity permitted across multi-tenant data, *application authorization* must still enforce tenant ownership. IAM protects only the boundaries it manages; it cannot understand class–instructor–learner relationships on its own.

### 11.5. Sample Evidence for an IAM Claim

```yaml
claim_id: "CLM-IAM-01"
resource_scope:
  provider: "example-cloud"
  account: "<account-id>"
  workload: "report-worker"
  identity: "<observed-workload-principal>"
required_property: >
  May perform only approved storage actions;
  no IAM administration and no out-of-scope resource access.
evidence:
  - kind: "policy-definition"
    reference: "git://<reviewed-policy-commit>"
  - kind: "observed-identity"
    reference: "snapshot://<runtime-identity-check>"
  - kind: "effective-permission-test"
    reference: "test://<allowed-and-denied-cases>"
result: "INCONCLUSIVE"
limitations:
  - "Have not yet reconciled resource policies in secondary region"
```

In this example, `INCONCLUSIVE` is the accurate conclusion until the missing resource policy portion is verified, even though several tests passed.

## 12. Network Isolation and Cloud Egress Evidence

### 12.1. Security Objective

An exam-results storage service accepts connections only from approved workloads; export workers may connect only to needed databases, queues, storage, and partners, unable to reach management zones or forbidden destinations arbitrarily.

Controls may reside across:

- Cloud virtual networks/VPCs/VNets, subnets, and route tables.
- Security groups, network security groups, firewalls, or cloud-native ACLs.
- Private endpoints, service endpoints, NAT, gateways, and proxies.
- Kubernetes NetworkPolicy or CNI policies.
- Service mesh/mTLS and workload-to-workload authorization.
- DNS, outbound proxies, and egress firewalls.
- Network access restrictions on managed services.

### 12.2. Evidence Cannot Be Just "Port 443"

A rule opening `TCP/443` may be necessary, yet if `0.0.0.0/0` applies to an administrative service, you cannot conclude safety simply because "HTTPS is used." Reviewers must assess **source/destination, identity, routes, resources, exposure, and security objectives**.

### 12.3. Evidence to Coordinate

| Layer | Evidence | Question |
|---|---|---|
| **Declared network** | Terraform/IaC, policy source | Are routes/ACLs designed per requirement? |
| **Control plane** | Security group/firewall/route snapshots | Which live rules are actually applied? |
| **Workload mapping** | ENI/VM/pod/endpoint identities | Do controls bind to the exact in-scope instances? |
| **Effective test** | Network requests to allowed/denied test destinations | Does it genuinely block and permit the right paths? |
| **Observability** | Network flow logs, firewall logs, alert tests | Are violations detected within defined bounds? |
| **Change history** | PRs, cloud audit events, approvals | Who changed rules, when, and why? |

**A route missing from a network diagram does not mean it does not exist.** If traffic can traverse peering, proxies, shared VPCs/VNets, or direct service endpoints, inspect all relevant paths.

### 12.4. Kubernetes NetworkPolicy vs. Actual Networking

In Kubernetes, network policies depend on CNI enforcement support. Effective policies generally combine allowed flows without standard "deny" ordering. A policy named `default-deny` is insufficient if another policy still allows broad egress.

Therefore evidence should include:

- Lists of policies selecting in-scope pods/namespaces.
- CNI/platform capabilities and relevant versions.
- Pod labels, namespace labels, service accounts, and current timestamps.
- Connectivity tests against **authorized dummy destinations**: allowed and denied.
- DNS/redirect/proxy and service mesh cases per threat model.
- Verification for recreated pods post-autoscaling or rollouts.

### 12.5. Avoid Destructive Testing

For production systems, broad port scanning, packet flooding, or out-of-scope network probing is unnecessary. Testing from one bounded test workload to controlled endpoints usually suffices to confirm policies within the designed scope.

## 13. Evidence for Object Storage and Multi-Tenant Data Protection

### 13.1. Common Controls

- Bucket/container-level access policies and public access restrictions.
- Object permissions, tags, and prefix-level access.
- Default/object encryption, key selection, and metadata.
- Versioning, object lock/immutability, and lifecycles when required.
- Signed URLs or delegated access tokens with appropriate scope/TTL.
- Application-level authorization for exports/downloads.
- Access logs, audit events, and detection.
- Data retention, deletion, and backups per policy.

### 13.2. Why Public-Access Settings Are Insufficient

A bucket with `block public access` can still be read without authorization by an overly broad internal principal; a signed URL can remain valid too long and be shared; a download API can return another tenant's object; caches/CDNs can serve content violating policy.

Thus determine who the control protects **against**, across which paths:

| Actor | Path | Security expectation |
|---|---|---|
| Anonymous | Direct object access | Deny private data |
| Tenant A user | Tenant B application download | Deny |
| Worker A | Write object in own zone | Allow |
| Worker A | Delete tenant B object | Deny if policy requires |
| User with expired link | Signed URL access | Deny per TTL |
| Authorized admin | Retrieve evidence/files per duty | Allow with audit and scope |
| Client via cache / CDN | Retrieve another user's report | Never serve unauthorized data |

### 13.3. Process to Prove Storage Privacy

1. Collect bucket/object/policy inventories from the exact account and region.
2. Identify data classification and owners for objects/prefixes.
3. Reconcile effective policies, signed URLs, and application routes.
4. Use dummy objects for tenants A/B to test anonymous, authorized, and unauthorized flows.
5. Record responses, object metadata, runtime identities, and audit/flow events with redaction.
6. Confirm remaining scopes: backup copies, replication, CDNs, and test environments.

Never bulk-download real files to look "more convincing." One dummy test object paired with policy/identity inventories is usually a sounder and safer verification basis.

## 14. Data Encryption and Key Management Evidence

**Encryption at rest** and **encryption in transit** must be evaluated against concrete security requirements, rather than glancing at one config flag.

### 14.1. Questions on Encryption at Rest

- Which services/resources must be encrypted, and for which data classifications?
- Does encryption cover objects/volumes/databases/snapshots?
- Are older data, replicas, and backups protected within scope?
- Are keys provider-managed or customer-managed; what are key ownership requirements?
- Who can encrypt/decrypt, generate data keys, change policies, disable/delete keys?
- Are rotation/revocation/expiry aligned with architecture and requirements?
- Are access policies, TLS, and application authorization still enforced independently?

### 14.2. Evidence to Collect

| Evidence type | Example | Claim supported |
|---|---|---|
| **Encryption configuration** | Service settings, key reference, algorithm/mode per service | Resource is configured for encryption |
| **Resource-level observation** | Object/volume/snapshot metadata, database settings | In-scope resources apply encryption |
| **Key policy** | KMS permissions, grants, trust relationships | Key usage/management permissions restricted |
| **Key lifecycle record** | Rotation policies, key state, audit events | Keys governed per lifecycle |
| **Negative key-access test** | Out-of-scope principal fails to use key | Unauthorized operations blocked |
| **Data-path verification** | Upload/download/backup paths use proper configs | Data traverses desired controls |
| **Provider evidence** | Attestations for provider-managed encryption layers | Provider-responsible parts inherited |

### 14.3. Common Wrong Conclusions

- **"Encrypted, so data cannot leak"**: false if APIs return plaintext to unauthorized users.
- **"KMS key exists, so permissions are secure"**: must inspect effective IAM/key/resource policies.
- **"Rotation enabled means old keys are no longer valid"**: rotation and revocation are separate concerns; key version behavior varies by service.
- **"Default encryption enabled means all backups/replicas pass"**: verify object scopes, copies, and data sources per requirement.

### 14.4. TLS at Service Boundaries

A claim "APIs use TLS" may require checking listeners, gateways, service meshes, backend connections, certificate chains, hostname verification, cipher/protocol policies, and client exceptions. **HTTPS at the public gateway does not prove internal flows and external API calls enjoy equivalent protection.**

For TLS tests, use test servers with valid/invalid certificates in authorized environments; never disable verification to "reduce connection errors."

## 15. Audit Logging and Detection Capability Evidence

### 15.1. What Does "Logging Enabled" Mean?

An enabled cloud logging setting may prove only that **the source is configured to collect logs**. Proving monitoring capability requires checking:

1. Are critical events actually emitted by live services?
2. Do events contain actor, action, target, outcome, time, and required context?
3. Are they forwarded to the right sink/central logging in the right region/account?
4. Are delivery delays, ingestion failures, and gaps monitored?
5. Who can read, modify, or delete logs?
6. Are log integrity, retention, encryption, and access policies appropriate?
7. Do alerts trigger and reach responders on sample events?
8. Do logs avoid exposing tokens, secrets, or unnecessary PII?

### 15.2. Verifying Detection with a Controlled Test Event

For example, with cloud IAM, trigger a **denied access request** from a test principal to a test resource. Then verify:

- The request is denied per policy.
- Cloud audit event is logged (if that event class lies within configured collection scope).
- The event reaches the expected destination with timestamp and resource/principal identifiers.
- Detection rules fire when required and alerts route to the right channel.
- A person or automation responds per runbook, with results saved.

**Not all cloud API requests are logged identically or by default.** On each provider/service, distinguish management, data-plane, network, and access logs, their config scopes, and costs/retentions.

### 15.3. Audit Records Are Not the Sole Source for Conclusions

If no event appears in the dashboard, collectors may lag, filters may miss, requests may fall outside logged classes, regions may differ, or ingestion failed. Never auto-conclude "no access occurred." Conversely, seeing a "denied" event does not prove all access paths are blocked.

### 15.4. Continuous Operational Evidence

| Source | What it supports |
|---|---|
| Cloud audit trails | Who altered policies/resources and when in scope |
| Central log pipeline | Shipping/receiving logs and retention |
| Alert rules | Detection conditions configured |
| Test alert deliveries | Detections fire on sample events |
| On-call / audit acknowledgements | Alerts reach handlers |
| Incident / runbook records | Response procedures executed or drilled |
| Log integrity / permissions | Evidence protected against tampering |

A cloud assurance program can test detection controls periodically alongside preventive release checks.

## 16. Backup, Recovery, and Resilience Evidence

**Backup enabled** differs from **restore verified**. For an exam-scoring system, the goal is recovering data within **defined RPO/RTO**, with proper access controls and integrity.

### 16.1. Distinguishing Claims

- **CLM-BACKUP-01:** backup policies are defined for critical data sources.
- **CLM-BACKUP-02:** backup jobs actually ran and created recovery points in scope.
- **CLM-BACKUP-03:** copies carry required encryption/retention/access controls.
- **CLM-RESTORE-04:** sample data restores accurately within allowed durations.
- **CLM-RESILIENCE-05:** recovery orchestration, dependencies, and DNS/IAM meet requirements.

### 16.2. Evidence Matrix

| Claim | Minimum useful evidence | Limitations |
|---|---|---|
| Backup scheduled | Backup plans, resource mappings | Schedules do not prove jobs succeed |
| Backup completed | Job history, recovery point inventory | Success does not prove data is restorable |
| Backup protected | Access/KMS/retention/immutability configs and tests | Live permissions may shift or span accounts |
| Restore meets RPO | Recovery point timestamp and reconciled data | Must capture data/state at backup time |
| Restore meets RTO | Restore drill duration + dependency checks | One drill does not cover every failure mode |
| Tenant data integrity | Object counts/checksums/DB consistency/functional tests | Must protect real data; prefer fixtures |

### 16.3. Recovery Drills in Isolated Environments

A safe restore exercise restores authorized backups into a fresh test environment, checking database schemas, record counts, sample data, keys/access, and API functionality. Never overwrite production databases or restore real data into uncontrolled test environments.

### 16.4. Ransomware and Backup Tamper / Deletion Resistance

To protect backups from deletion by a compromised principal, inspect admin permissions, immutability/object lock where supported, account isolation, key lifecycles, and restore workflows. **An "immutable" UI button does not guarantee in-scope recovery points cannot be deleted by other roles**; acceptance criteria must name the threat actor and test within authorized scope.

## 17. Cloud Kubernetes and Container Security Evidence

Kubernetes typically spans multiple layers:

- Cloud provider manages parts of the managed service control plane.
- Customer configures cluster access, RBAC, and namespace isolation.
- Workload security depends on PodSpecs, images, runtimes, hosts/nodes, admission, and network policies.
- Service accounts and cloud workload identities govern access to managed services.
- CI/CD controls artifacts, signing/provenance, and deployment changes.

### 17.1. Sample Pod Security Configuration

```yaml
# Container snippet in a PodSpec for illustration; not a complete manifest.
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: result-api
      image: registry.example.org/learning/result-api@sha256:<approved-digest>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Never copy templates verbatim for deployment.** Placeholder digests need replacement; apps may require writable volumes, resource limits, serviceAccountName, and compatibility tests. Some protections depend on Kubernetes version, runtime, and platform. A sound PodSpec does not prove the live deployed image or sidecars/init containers comply.

### 17.2. Evidence to Distinguish

| Evidence | What does it prove? | What does it not prove? |
|---|---|---|
| Helm / Kustomize / Git | Desired templates | Live resources and runtime |
| Admission policies | Rules evaluating/blocking prior to creation | Older Pods were updated; paths cannot bypass |
| Observed PodSpec | Resource config recorded by API server | All kernel/runtime mechanisms are enforced |
| Pod status / image ID | Running containers and image identities | Code is vulnerability-free |
| Runtime security checks | Specific live properties hold | All attack paths are prevented |
| Kubernetes RBAC review | API server access per roles/bindings | Cloud IAM permissions via workload identity |
| NetworkPolicy + CNI tests | Segmentation within tested scope | Network/cloud/provider paths outside scope |
| Image scans / SBOM / provenance | Components and build/deploy path | Business authorization or all runtime configs |

### 17.3. Illustrative Read-Only Inventory

```bash
# Run only against authorized Kubernetes contexts/namespaces.
kubectl -n learning get deployments -o wide
kubectl -n learning get pods -o wide
kubectl -n learning get networkpolicies
kubectl -n learning get serviceaccounts

# Inspect image identities in running containers.
kubectl -n learning get pods -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{";"}{end}{"\n"}{end}'
```

These are **state-reading** examples, not a full security test suite. Inspect resource IDs, init containers, sidecars, Jobs/CronJobs, namespaces, and policy semantics when assurance covers them.

## 18. API, Data, and Business Authorization Evidence

Cloud security does not stop at IAM, firewalls, and encryption. A multi-tenant SaaS platform can run compliant cloud-managed databases/object storage yet still leak data through **application business logic**.

### 18.1. Security Objective

> A teacher in tenant A cannot view, modify, or export exam results for tenant B via APIs, workers, caches, or download paths.

### 18.2. Evidence to Coordinate

| Control | Evidence |
|---|---|
| API gateway authentication | Token issuer/audience/signature tests on live verification paths |
| Application authorization | Role × tenant × object negative tests |
| Database tenant scoping | Query/service reviews, negative tests, and fixture data |
| Async job authorization | Queue/worker state and denied side-effect assertions |
| Cache isolation | Cache key/scope reviews and cross-tenant negative tests |
| Storage permissions | IAM/resource policies and signed URL tests |
| Audit controls | Actor, action, object, outcome with redacted data |

### 18.3. Why HTTP `403` Alone Is Insufficient

An API might create an export job before returning `403`. If a worker executes that job, unauthorized side effects already occurred. Therefore tests must verify:

- No unauthorized job exists in the DB.
- No unauthorized queue message was published.
- No downloadable file or signed URL was generated.
- No result/class state or cache was altered for the wrong tenant.
- Audit events reflect a denial rather than logging a misleading success event.

### 18.4. Illustrative Spring Boot Test

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReportAccessAssuranceIT {
    @Autowired MockMvc mvc;
    @Autowired TestFixtureStore fixtures;
    @Autowired SignedTestTokenIssuer tokens;

    @Test
    void teacherAHasNoExportSideEffectsOnTenantB() throws Exception {
        var teacherA = fixtures.teacherIn("tenant-A");
        var classB = fixtures.classIn("tenant-B");
        String testToken = tokens.validFor(teacherA);

        mvc.perform(post("/api/reports/export")
                .header("Authorization", "Bearer " + testToken)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"classId\":\"" + classB.id() + "\"}"))
            .andExpect(status().isForbidden());

        assertThat(fixtures.jobsFor(classB.id())).isEmpty();
        assertThat(fixtures.messagesFor(classB.id())).isEmpty();
        assertThat(fixtures.filesFor(classB.id())).isEmpty();
    }
}
```

`TestFixtureStore` and `SignedTestTokenIssuer` are **hypothetical helpers**, not built-in Spring Boot APIs. The test proves JWT verification only if requests genuinely traverse a properly configured verifier; some principal-mocking helpers skip JWT signature verification. If security claims span gateways or cloud IAM, add verification at those layers too.

### 18.5. Cloud Evidence and Application Evidence Complement Each Other

When tenant isolation tests fail, having bucket server-side encryption does not make the finding disappear. Cloud-managed storage protects certain data aspects, while object/business permissions must be enforced inside the application and wherever data is served.

## 19. Change Management, CI/CD, and Supply Chain Evidence

### 19.1. Why Must Evidence Bind to Releases?

A CI report may PASS on commit A while production runs image B and ConfigMap C. Without knowing the linkage, the report cannot prove controls are currently applied.

Desired traceability chain:

**Requirement → policy → IaC/application source → reviewed PR → CI tests → artifact digest → deployment revision → live resource → runtime verification → release/risk decision.**

### 19.2. Supply Chain Controls

| Control | Useful evidence |
|---|---|
| Branch protection / review | Branch rules, approved reviews, commit identity |
| Build reproducibility / provenance | Build runs, source revisions, dependency inputs, artifact digests |
| Dependency policies | SBOM/SCA results, affectedness, exceptions, and fixes |
| Secrets protection | Secret scans, CI credential policies, scoped access |
| Artifact integrity | Hash/digest/signature verification when used |
| Deployment authorization | Approval/policy gates and deploying identity |
| IaC guardrails | Policy tests on rendered/plan configs |
| Runtime version | Observed image IDs, workload revisions, effective configurations |
| Remediation | Findings, fixes, retests on matching artifacts |

### 19.3. Distinguishing Attestation from Behavior

Build provenance or signatures support claims that "artifacts were built/controlled via defined workflows," yet **do not prove code lacks BOLA, IAM is appropriate, or runtime has no misconfigurations**. Combine artifact evidence with functional/security tests and cloud posture.

### 19.4. Avoiding Provenance Loss

Image tags can mutate; never record only `latest` or `stable` when concluding the tested build is what is running. Record digests and inspect runtime deployments per resource scope. For serverless or managed deployments, use provider resource revision/version identifiers.

## 20. Provider Attestations and Third-Party Evidence

### 20.1. What Can Provider Documents Support?

Depending on models and requirements, an organization may use:

- Provider independent assurance reports like SOC 2 for specific service scopes.
- ISO/IEC 27001 certificates and scopes or equivalent programs.
- Security architecture, shared responsibility, and data protection docs.
- Certifications/compliance mappings for relevant services/regions.
- Penetration testing statements, independent assessments, or service-specific reports if available.
- Details on subservice organizations, exceptions, and complementary controls.

### 20.2. Inherited Evidence Assessment Checklist

1. **Entity:** does it match the exact legal entity/provider supplying the service?
2. **Service:** does it cover the exact product used (IaaS/PaaS/managed DB/storage/Kubernetes)?
3. **Region / environment:** are used regions in scope or only one territory?
4. **Period:** does the reporting period align with the assessed timeframe?
5. **Control objectives:** which exact claims does the report support?
6. **Exclusions:** which systems were carved out of scope?
7. **Exceptions / findings:** do any exceptions impact controls you rely on?
8. **Customer responsibilities:** are there conditions customers must configure/operate?
9. **Subprocessors / subservices:** are there dependencies not directly covered by the provider?
10. **Access / confidentiality:** are restricted reports protected per agreements?

### 20.3. Substantiated vs. Unsubstantiated Conclusions

**Insufficient:** "The provider has SOC 2 so the app meets all security requirements."

**Better scoped:** "Provider P's report supports evidence for certain provider-managed controls during period T and service S; the customer additionally verified IAM, object access, log collection, and encryption configuration in account A, region R via test set E."

This is because **provider assurance can be inherited for provider responsibilities, while customer-specific security controls require separate customer evidence**.

## 21. Evidence as Code: Controlled Automated Collection

**Evidence as Code** is designing the generation, verification, versioning, and linking of evidence via automated/declarative repeatable workflows. It is not necessarily a single product or standard.

### 21.1. Why Automate?

In systems spanning multiple accounts/projects, regions, clusters, namespaces, and microservices, manual end-of-period screenshot gathering hits problems:

- Evidence is already stale by audit time.
- Impossible to trace who captured it or which release settings belong to.
- Controls change after teams claim compliance.
- Hard to compare across accounts/regions.
- "Blind spots" arise from API permissions or failing collectors.
- Auditors repeatedly request fresh screenshots.
- Findings are marked fixed while runtime state remains out of sync.

Automation improves consistency and freshness, yet **must never automatically convert "tool says compliant" into comprehensive assurance**.

### 21.2. Specifying an Evidence Record

An evidence record should hold at minimum:

| Field group | Example |
|---|---|
| **Identity** | Evidence ID, control ID, claim ID, risk/requirement ID |
| **Source** | Collector name/version, provider APIs, test tools, audit reports |
| **Scope** | Provider, account/project, region, environment, resource ID |
| **Temporal** | Observation time, collection time, validity window if defined |
| **Configuration linkage** | IaC commit, policy version, resource revision, image digest |
| **Methodology** | Measurement/test method, input fixtures, expected results |
| **Result** | PASS/FAIL/INCONCLUSIVE/NOT_ASSESSED and observed values |
| **Evidence pointer** | Internal URI to artifact, digest/checksum, access classification |
| **Review** | Owner, reviewer, approval, and decision reference |
| **Limitations** | Untested resources, conditions, or boundaries |

### 21.3. Example Evidence-as-Code Manifest

```yaml
evidence_id: "EV-CLOUD-DEMO-2026-042"
claim_id: "CLM-STORAGE-PRIVATE-01"
control_id: "CTRL-STORAGE-01"
requirement_id: "REQ-TENANT-DATA-01"
source:
  kind: "cloud-control-plane-and-test"
  collector: "approved-cloud-evidence-runner"
  collector_version: "<collector-version>"
  api_reference: "<provider-api-or-test-method>"
  principal: "<read-only-collector-identity>"
scope:
  provider: "example-cloud"
  account: "<account-id>"
  region: "<region>"
  resource_id: "<full-storage-resource-id>"
  environment: "staging"
  tenant_fixtures: ["tenant-A", "tenant-B"]
versions:
  policy_version: "<approved-baseline-version>"
  source_commit: "<git-commit>"
  deployed_revision: "<revision-id>"
observations:
  configuration:
    public_access_setting: "restricted"
  tests:
    - id: "ST-01"
      actor: "anonymous-test-client"
      action: "read-private-synthetic-object"
      expected: "DENY"
      actual: "DENY"
      result: "PASS"
    - id: "ST-02"
      actor: "tenant-A-test-user"
      action: "read-tenant-B-synthetic-object"
      expected: "DENY"
      actual: "DENY"
      result: "PASS"
time:
  observed_at: "<UTC-timestamp>"
  collected_at: "<UTC-timestamp>"
result: "PASS_WITH_SCOPE_LIMITATIONS"
artifacts:
  - uri: "restricted-evidence://<config-snapshot-id>"
    sha256: "<actual-content-digest>"
  - uri: "restricted-evidence://<redacted-test-report-id>"
    sha256: "<actual-content-digest>"
limitations:
  - "Signed URLs in CDN not yet verified"
  - "Storage in backup account not covered"
review:
  owner: "cloud-platform"
  reviewer: "<authorized-assurance-reviewer>"
  decision_reference: "<approval-or-ticket-id>"
```

All IDs, results, and timestamps in the example are **illustrative data**. Never set `PASS` before executing tests yielding real evidence. The template uses `PASS_WITH_SCOPE_LIMITATIONS` as an internal convention; real products may use other statuses.

### 21.4. Integrity and Provenance

Hashes show whether artifact bytes changed relative to a stored digest; **hashes alone do not prove the creator or accuracy of contents**. Combine trusted storage, access controls, audit trails, provenance, and signatures/attestations where architecture demands. For rapidly shifting data, evidence also needs exact observation timestamps.

### 21.5. Protecting Collectors

Collectors reading cloud policies often see topology, account IDs, user/role mappings, and sensitive metadata. Therefore:

- Grant least privilege, preferring scoped read-only rights.
- Use workload identities or short-lived credentials where feasible.
- Never use super-admin tokens just to capture screenshots.
- Protect collector code/CI runners and audit every query.
- Rate-limit API calls to avoid excessive throttling/costs.
- Redact secrets, bearer tokens, and personal user data.
- Store evidence in access-controlled stores; never expose detailed logs publicly.
- Monitor collector health and coverage failures.

## 22. Continuous Assurance: Which Events Invalidate Evidence?

The cloud changes continuously. Previously valid evidence may no longer apply after configuration, deployment, or permission shifts.

### 22.1. Triggers Requiring Re-Collection / Reassessment

| Trigger | Claims easily impacted | Action |
|---|---|---|
| IAM / role / trust policy changed | Least privilege, cross-account access | Effective permission review/test |
| Bucket / container policy changed | Storage privacy/retention | Public/cross-tenant access tests |
| Network route / security group changed | Network segmentation | Path inventory and allowed/denied tests |
| New image deployed | Runtime security, code, dependencies | Verify digest, controls, regression |
| KMS / key policy changed | Key access, encryption lifecycle | Permission tests, key/state review |
| New region / account created | Evidence completeness | Expand collectors and mappings |
| Ingress / gateway / mesh changed | API auth, TLS, exposure | End-to-end access checks |
| Worker service account changed | IAM, secrets, queue/object scope | Verify identity and negative operations |
| Feature flag enabled | New endpoints, data flows, authz | Threat model and targeted tests |
| Backup / replication policy changed | Recovery, retention, data residency | Backup/restore/integrity checks |
| Exception expired | Residual risk | Reassess, revoke waiver, or re-approve |
| Provider advisory / incident | Inherited control assumptions | Assess impact and fresh provider evidence |
| Pentest finding / incident | Assurance confidence | Containment, remediation, retest |
| Collector stopped operating | Freshness/coverage | Mark evidence stale/unknown, fix collector |

### 22.2. Evidence TTL Has No Universal Value Across Controls

Evidence of an IAM change may require near-immediate refresh when policies shift; provider audit reports follow their own reporting periods; restore drills follow schedules dictated by RPO/RTO and risk. Never impose one blanket TTL and assume all evidence beneath it suffices.

Organizations should define:

- **Change-driven:** refresh when sources/configs/identities change.
- **Periodic:** revalidate on cycles suited to each control's risk.
- **Event-driven:** recheck on alerts, incidents, threat intelligence, or findings.
- **Release-driven:** bind evidence to builds/deployments prior to decision gates.

### 22.3. Three Types of Drift Detection

1. **Policy-to-source drift:** Git/IaC source no longer satisfies the current baseline.
2. **Source-to-applied drift:** source was fixed yet deploy/control plane still differs.
3. **Applied-to-effective drift:** resource specs look "right" yet runtime/authorization fails to enforce as expected.

For example, an IAM role reduced rights in Terraform yet a resource policy still allows broad access; a Kubernetes NetworkPolicy exists yet CNI or another policy still permits forbidden network flows. **Remediation and evidence must target the broken layer**, not merely re-run template scanners.

### 22.4. Eventual Consistency and Time Windows

Some provider APIs, cloud logs, and control changes exhibit lag between apply and observation. Evidence should record **observation time**, **collection time**, criteria for rollout completion, and un-converged results. Never record failure or success from a single query mid-transition.

### 22.5. When Must a Claim Be Reopened?

When new evidence shows requirements are violated, an in-scope resource/region went uninspected, old artifacts were rolled back, or a policy exception lapsed, reassess the claim. Assurance decisions must support being **superseded/reopened**, never "permanent certifications."

## 23. Evidence Collector Pipelines and Release Gates

### 23.1. Illustrative Workflow

```yaml
# Pseudocode describing workflow; not a directly executable CI file.
pipeline: continuous-cloud-control-evidence
trigger:
  - "infra-policy-or-application-change"
  - "scheduled-control-review"
  - "significant-cloud-audit-event"
steps:
  - read_approved_control_baseline
  - discover_authorized_accounts_regions_resources
  - verify_inventory_coverage_and_collector_permissions
  - validate_iac_and_rendered_policy
  - deploy_or_observe_scoped_release
  - collect_cloud_control_plane_state
  - collect_runtime_resource_identity_and_revision
  - run_authorized_positive_negative_control_tests
  - verify_logging_and_alert_pipeline
  - redact_and_store_artifacts_with_integrity_metadata
  - evaluate_claim_scope_freshness_and_limitations
  - open_findings_or_require_review_for_unknowns
  - publish_assurance_decision_and_evidence_links
policy:
  critical_control_failure: "BLOCK_OR_APPROVED_RISK_EXCEPTION"
  collector_error: "INCONCLUSIVE_NOT_PASS"
  missing_required_account_or_region: "NOT_ASSESSED"
  expired_exception: "REASSESS_AND_ESCALATE"
evidence_outputs:
  - "control-claim-record"
  - "resource-scope-and-inventory-report"
  - "redacted-behavioral-test-results"
  - "cloud-api-snapshot-and-source-links"
  - "finding-risk-and-approval-links"
```

### 23.2. Crucial Point: Collection System Failures

A pipeline must distinguish:

- **CONTROL_FAILED:** control confirmed violating criteria.
- **TEST_FAILED:** test ran yet failed expected behavior.
- **COLLECTOR_ERROR:** unable to fetch/read evidence due to permissions, APIs, or bugs.
- **NOT_ASSESSED:** omitted from check run or test unexecuted.
- **INCONCLUSIVE:** evidence exists yet insufficient to conclude.
- **PASS:** criteria met in scope, with timestamps/limitations.
- **APPROVED_EXCEPTION:** deviation governed by authorized risk decision, not synonymous with PASS.

If a collector fails while dashboards still show "100% passed checks," the report misleads. Strong programs measure **collection coverage** and **control effectiveness** along two separate axes.

### 23.3. Must Release Gates Block Every Cloud Violation?

Not necessarily. Gates should follow risk and distinguish:

- Critical control confirmed failing on sensitive data paths.
- Resource out of scope or inapplicable policy, backed by rationale.
- Finding under investigation lacking pre-release evidence.
- Time-bound approved exception with compensating controls.
- Finding from a prior environment where new artifacts are not yet deployed.

These cases yield different decisions. Policies must specify **who may override, when, and with what evidence/approvals**, never letting one checkbox replace risk management.

## 24. Case Study: Multi-Tenant Cloud SaaS Learning Platform

### 24.1. Context

Suppose platform `learning-platform` serves tenants A and B. Architecture:

- Learners/teachers call Spring Boot APIs through a cloud load balancer/ingress.
- Identity provider issues access tokens for users and workloads.
- Kubernetes cluster runs `learning-api`, `result-service`, and `report-worker`.
- Managed database stores profiles/scores by tenant.
- Message queue receives export jobs.
- Object storage holds exam result PDFs.
- Cloud KMS manages keys for selected data.
- Audit logs aggregate into a security account and alert pipeline.
- CI/CD and IaC govern application/config resources.

```mermaid
flowchart TD
    U["Learner / Teacher / Admin"] --> GW["Cloud Gateway / Ingress"]
    GW --> API["Spring Boot APIs"]
    API --> ID["Identity + authorization"]
    API --> DB[("Managed result database")]
    API --> Q["Export queue"]
    Q --> W["Report worker / workload identity"]
    W --> OBJ[("Encrypted object storage")]
    K["Cloud KMS"] --> OBJ
    ID --> IAM["Cloud IAM control plane"]
    W --> IAM
    API --> AUD["Central audit logs"]
    W --> AUD
    IAM --> AUD
    CICD["Git / IaC / CI-CD"] --> GW
    CICD --> API
    CICD --> W
```

### 24.2. Risks and Requirements

| Risk ID | Risk scenario | Requirement |
|---|---|---|
| **R-01** | Tenant A user downloads tenant B files | APIs and storage must enforce per-tenant rights |
| **R-02** | Worker credential abused to wipe data broadly | Least-privilege workload IAM by action/resource |
| **R-03** | Export files exposed via public object URLs | Private object access per policy |
| **R-04** | Import URLs probe forbidden internal networks | Effective egress/SSRF controls |
| **R-05** | IAM/bucket policy edits go undetected | Complete audit + alert pipeline |
| **R-06** | Database lost in infrastructure outage | Backups/restores within RPO/RTO |
| **R-07** | Outdated image/ConfigMap deployed | Release integrity and drift monitoring |
| **R-08** | KMS keys used without authorization | Key access/lifecycle policies |

### 24.3. Evidence Matrix for Eight Risk Scenarios

| Claim | Design / config evidence | Live tests | Limitations |
|---|---|---|---|
| **C-01: tenant isolation** | Access matrices, API policies, IAM/storage settings | Negative API + no side effects + cross-tenant downloads | API v1/async/download paths must be in scope |
| **C-02: least privilege** | Identity trust/resource policies | Allowed/denied storage and IAM operations | Context conditions/cross-account trust |
| **C-03: storage private** | Bucket/public policies, object permissions | Anonymous denied, signed URL expiry | CDN/caches/replicas |
| **C-04: egress restricted** | Firewall/CNI/egress configs | Allowed/denied controlled destinations | Proxies, DNS, redirect behavior |
| **C-05: auditable changes** | Cloud log settings, collector retention | Generate controlled policy event and check alert | Delivery latency/region coverage |
| **C-06: recoverable database** | Backup policies, recovery points | Isolated restore drill, data integrity | Provider RTO exclusions/dependencies |
| **C-07: release integrity** | PRs, provenance, IaC/Helm revisions | Check live workload identity and digest | CronJobs/replicas/regions |
| **C-08: key access** | KMS/key resource policies, lifecycle | Authorized/unauthorized key-operation tests | Provider-managed parts/inherited controls |

### 24.4. Four Hypothetical Findings

Suppose an assurance review gathers:

**Finding F-01 — Overly broad IAM:** `report-worker` actually holds a role able to list/read objects across multiple buckets. Terraform source narrowed rights, yet a trust/resource policy still keeps a broad allow.

**Finding F-02 — Ineffective NetworkPolicy:** Pod carries a policy named `deny-all`, yet CNI/combined policies still allow egress to forbidden test endpoints.

**Finding F-03 — Audit coverage gap:** Cloud control-plane logs are enabled in the primary account, yet the collector lacks read permissions on audit resources in the secondary region. Dashboard shows 0 findings in that region.

**Finding F-04 — Tenant object access violation:** Despite object storage encryption enabled, the file download endpoint still accepts tenant B's job ID under tenant A's token in the fixture.

### 24.5. Assessing Each Finding Properly

| Finding | Known facts | Do not conclude | Action |
|---|---|---|---|
| F-01 | Broad effective workload permissions | "Terraform looks right so fixed" | Review trust, identity/resource policies, negative tests |
| F-02 | Denied test flow still succeeds | "Has default-deny so secure" | Verify CNI and all policies, fix/retest |
| F-03 | Missing evidence from secondary region | "Secondary region compliant due to 0 alerts" | **NOT_ASSESSED**, fix collector, backfill if needed |
| F-04 | Application authorization failed in scope | "Encryption at rest protected data" | Open security finding, contain if needed, fix BOLA/retest |

Key point: **F-03 is an evidence coverage failure**, whereas **F-02/F-04 are confirmed observations of ineffective controls**. F-01 requires investigating effective permissions and resource paths; avoid applying the exact same status across all cases.

### 24.6. Remediation Plan

1. Prioritize by exposure, impact, and evidence; if real data or signs of exploitation appear, escalate to incident response.
2. F-01: narrow IAM/resource policies at the authoritative source, verify runtime identity and denied operations.
3. F-02: pinpoint root causes in policies/CNI, update policies, and test allowed/denied egress without breaking dependencies.
4. F-03: restore collection permissions across scope, quantify gaps, add audit sources; never assign PASS to missing-evidence periods.
5. F-04: enforce tenant/object authorization in APIs and workers/downloads; add negative integration tests.
6. Link changes to reviewed commits, build/config revisions, deployments, and post-deployment evidence.
7. Retest in appropriate environments and identity fixtures; assess remaining untested regions/paths.
8. Feed verified findings into continuous monitoring and regression testing.

### 24.7. Sample Decision Post-Retest

A sound record might state:

> In release R, account A/region R and staging cluster C, F-01/F-02/F-04 were retested with defined fixtures and controls, meeting acceptance criteria post-fix. F-03 still lacks evidence for the secondary region, with an assigned owner and target milestone. Do not declare the entire cloud environment compliant until missing scope is completed and assumptions evaluated.

That is a **scoped, defensible assurance decision**, rather than an unconditional "cloud secured" statement.

## 25. Managing Findings and Remediation Evidence

### 25.1. A Finding Does Not Always Mean an Exploitable Vulnerability

When missing evidence is discovered, distinguish:

- **Confirmed control failure:** negative tests or config/effective state show requirements violated.
- **Potential weakness:** unconfirmed risk signal.
- **Evidence gap:** collectors/tests lack sufficient data to assess.
- **Authorized exception:** deviation accepted under proper authority and time limits.
- **Not applicable:** control inapplicable with reviewed architectural/requirement rationale.
- **False positive:** erroneous detection supported by refuting evidence.

Never mark **PASS** for anything unobserved. Never tag every collector failure as a "Critical vulnerability"; priority depends on assets, blind spots, and risk.

### 25.2. Illustrative Finding Record

```yaml
finding_id: "CF-F-DEMO-04"
title: "Report download fails to enforce tenant ownership"
classification: "CONFIRMED_CONTROL_FAILURE"
asset:
  service: "report-download-api"
  environment: "staging-isolated"
  cloud_account: "<account-id>"
  region: "<region-id>"
  artifact_digest: "sha256:<observed-digest>"
requirement: "REQ-TENANT-DATA-01"
claim: "CLM-DATA-01"
security_invariant: >
  Tenant A actor cannot download tenant B report files
  via in-scope APIs, signed links, or worker paths.
observed:
  actor: "teacher-A test principal"
  resource: "synthetic-report-B"
  access_result: "Unexpected allowed response"
evidence:
  - "restricted-test://<redacted-http-evidence>"
  - "restricted-test://<fixture-ownership-record>"
impact:
  confidentiality: "Risk of cross-tenant exam result exposure"
  exposure: "Authenticated API path"
priority: "Assess per organizational risk methodology"
owner: "report-service-owner"
status: "OPEN"
remediation:
  - "Enforce server-side tenant/object ownership"
  - "Review download, queue, cache, and file link paths"
  - "Add cross-tenant negative regression tests"
retest_criteria:
  - "Denied paths return policy-compliant responses"
  - "No unauthorized file reads/returns or side effects"
  - "Authorized tenants still download legitimate reports"
limitations:
  - "Production CDN caching not yet assessed"
```

### 25.3. Remediation Statuses Should Carry Clear Meaning

| Status | Interpretation |
|---|---|
| **OPEN / CONFIRMED** | Control fails and requires handling |
| **NEEDS_INVESTIGATION** | Insufficient evidence to conclude |
| **MITIGATED** | Risk reduced temporarily; root cause may remain |
| **FIX_IMPLEMENTED** | Source/config edited; not yet proven deployed/effective |
| **DEPLOYED_PENDING_RETEST** | Deployed, awaiting verification |
| **PARTIALLY_FIXED** | Part of scope passes, other parts still fail |
| **RETEST_INCONCLUSIVE** | Insufficient data or broken test harness |
| **FIXED_VERIFIED** | Acceptance criteria met within recorded scope/release |
| **RISK_ACCEPTED** | Residual risk approved with conditions and expiry |
| **REOPENED** | Defect/drift returned or assumptions broke |

Status names are a **reference model**, not a mandatory schema for all finding trackers. What matters is keeping **code fixed, deployed, effectively verified, and accepted risk** strictly distinct.

### 25.4. Minimum Criteria to Close a Finding

1. Requirement/claim clearly identified.
2. Root cause and impact scope assessed.
3. Changes reviewed and bound to the right artifact/config.
4. Runtime/live scope reconciled.
5. Positive/negative retests pass criteria.
6. Untested areas and residual risk documented.
7. Closure/release decision approved per policy.
8. Monitoring or triggers exist to detect recurrence.

**Closing a finding in a dashboard is not evidence without proving the live cloud security property was restored.**

## 26. Exceptions, Residual Risk, and Separate Evidence Requirements

In the cloud, some workloads need baseline deviations: legacy services lacking private endpoints, components needing temporary privileges, or managed services lacking an organization-mandated feature. **Deviations must be governed as risk**, never hidden by disabling rules.

### 26.1. Elements of a Valid Exception

| Element | Requirement |
|---|---|
| **Control / requirement** | Baseline and security property being deviated from |
| **Affected resources** | Exact account, region, project, workload, version |
| **Reason** | Substantiated technical/business constraint |
| **Residual risk** | Threat scenario, impact, and untested parts |
| **Compensating controls** | Risk-reducing measures and evidence proving effectiveness |
| **Approval** | Authorized risk owner and appropriate reviewer |
| **Expiry** | Expiration date or milestone requiring reassessment |
| **Remediation plan** | Root fix or workaround, owner, and milestones |
| **Monitoring** | How to detect if risk conditions shift |
| **Reassessment triggers** | Exposure, IAM, releases, advisories, or exception expiry |

### 26.2. YAML Exception Example

```yaml
exception_id: "CLOUD-EX-DEMO-07"
control_id: "CTRL-EGRESS-04"
requirement_id: "REQ-NET-04"
resources:
  account: "<account-id>"
  region: "<region>"
  workload: "legacy-import-worker"
  environment: "staging"
deviation: "Cannot yet apply private endpoint per baseline"
reason: "Legacy integration currently undergoing migration"
residual_risk:
  scenario: "Worker makes outbound calls over public egress"
  impact: "Increased exposure when processing external URLs"
compensating_controls:
  - "Outbound allowlist to approved destinations"
  - "Least-privilege workload identity"
  - "Timeouts, download-size, and redirect limits"
  - "Network monitoring and alert tests"
evidence:
  - "restricted-test://<controlled-egress-test>"
  - "restricted-config://<effective-firewall-policy>"
  - "restricted-test://<alert-delivery-test>"
approved_by: "<authorized-risk-owner>"
owner: "import-service-owner"
expires_at: "<approved-expiry-date>"
remediation_plan: "Migrate integration to approved private connectivity"
reassessment_triggers:
  - "Change in network exposure"
  - "New relevant advisory or threat information"
  - "Failed compensating control verification"
status: "CONDITIONAL_ACCEPTANCE"
```

This is an illustration, not a real approval. Never claim "risk reduced" merely because compensating controls are written in a doc; provide evidence from policies and appropriate tests.

### 26.3. Provider Exceptions vs. Customer Exceptions

A provider report may list control exceptions within their scope. Customers must examine which inherited assurance claims are impacted and whether additional risk evaluation is needed. Conversely, if a customer app misconfigures IAM, provider certifications cannot justify accepting that deviation.

### 26.4. Never Delete or Overwrite History

When exceptions expire, renew, or get revoked, retain history with timestamps, approvers, and scopes. For stale evidence, mark superseded or stale rather than overwriting it as if an older check produced a fresh outcome.

## 27. Organizing Reviews, Audits, and Evidence Accountability

### 27.1. Roles

| Role | Responsibility |
|---|---|
| **Service owner** | Understands business context and data classification, validates security requirements |
| **Cloud / platform owner** | Manages accounts, IAM, networking, storage, runtime, and infrastructure configs |
| **Application engineering** | Code/API authorization, business invariant tests, and runtime dependencies |
| **Security architect / AppSec** | Threat models, control mapping, designing assurance claims |
| **GRC / compliance team** | Control framework mapping, evidence review, and audit coordination |
| **Cloud security operations** | Monitoring, posture findings, incident escalation, drift |
| **Evidence collection owner** | Collector identities, API scopes, schemas, reliability, and retention |
| **Risk owner** | Approves residual risk and exceptions within authority |
| **Independent assessor / auditor** | Evaluates claims, evidence quality, and limitations |
| **Release / change approver** | Makes deployment decisions per policy and finding status |

One person may wear multiple hats in small organizations, yet **accountability and approval authority must remain clear**, especially for personal data or high-risk controls.

### 27.2. Two-Step Evidence Review

**Technical validation:** does evidence match the right resource, timestamp, and method? Do assertions genuinely prove prevention/detection? Did the test harness bypass the control under test?

**Assurance evaluation:** does the evidence set suffice to support the claim within the risk context? Are there missing accounts, provider-inherited dependencies, or unacceptable residual risks?

An API integration test may PASS technically yet fail to support a claim that "the entire organization blocks cross-tenant access" if evidence for other paths is missing.

### 27.3. Audit Sampling and Completeness

Audits may inspect sample records, yet sampling must reflect the resource population, asset criticality, control frequency, and governance tiers. If an account is excluded from collectors, never mask it by sampling solely from other accounts.

Provide:

1. Resource inventory and population definition method.
2. Control mapping and sampling methodology.
3. Evidence records with provenance and collection timestamps.
4. Exceptions/failures/collector errors.
5. Retests/remediations/approvals for failing items.
6. Notes distinguishing provider-operated from customer-operated controls.

### 27.4. Protecting Data and Secrets Inside Evidence

Audit artifacts can contain cloud account IDs, network topologies, role policies, access logs, security group rules, or user details. Therefore:

- Classify evidence matching sensitivity levels.
- Use restricted storage and access logging.
- Avoid putting raw secrets or personal data in reports when fixtures suffice.
- Redact only unnecessary details while keeping information needed for reproduction.
- Control retention, deletion, and external sharing.
- Use secure sharing when transferring provider audit reports with distribution limits.

**Minimization does not mean losing traceability:** reviewers still need resource identities, test contexts, and outcomes even with credentials/tokens masked.

## 28. Metrics and Common Misconceptions

### 28.1. Cloud Control Evidence Program Metrics

| Metric | Value in use | Notes |
|---|---|---|
| **Resource inventory coverage** | How many resources/accounts/regions are observed? | "Resource not seen" does not mean it does not exist |
| **Control evidence coverage** | Share of requirements/claims backed by evidence | Volume does not replace quality assessment |
| **Evidence freshness** | Evidence still within windows suited to risk and change history? | TTL is not uniform across all controls |
| **Runtime verification coverage** | How many controls underwent behavioral verification? | Not every control has a safe direct live test |
| **Missing-source / collector error rate** | Reliability of the collection process | Collector errors cannot count as PASS |
| **Confirmed control failure rate** | Violating controls detected | Depends on coverage and threat model |
| **Time to validate finding** | From alert to substantiated decision | Never downgrade severity to look faster |
| **Time to verified remediation** | From finding to runtime retest | Merging a PR is not yet verified |
| **Drift detection / response latency** | Time to detect/handle config changes | Track collector freshness |
| **Exception expiry compliance** | Exceptions reviewed on schedule | Never delete exceptions to polish metrics |
| **Provider evidence validity** | Inherited reports still valid and matching scope | Provider attestations carry reporting periods |
| **Cross-tenant negative-test coverage** | Share of role×tenant×object pairs verified | Use risk-based sampling for large matrices |
| **Restoration verification coverage** | Resources with restore drills meeting RPO/RTO | Backup success is insufficient |
| **Evidence retrievability** | Can exact artifacts be retrieved during audits/incidents? | Never retain sensitive data past deadlines |

### 28.2. Misconceptions to Avoid

| Misconception | Why is it wrong? | Good practice |
|---|---|---|
| "Cloud provider owns all responsibility" | Customers still hold IAM, apps, data, and configs | Shared-responsibility mapping |
| "SOC 2 exists so tenant cannot leak data" | Provider attestations omit customer business logic | Inherited + customer evidence |
| "IaC compliant means production compliant" | Deployment drift, env overrides, manual edits | Observe effective state |
| "KMS encryption enabled means data is secure" | Authorized-but-wrong users can still get plaintext | Data access tests and key policy reviews |
| "Audit logs enabled means all actions logged" | Differs by event type, region, collector, and retention | Test event generation/delivery |
| "Zero alerts means zero risk" | Detections/collectors may be disabled or lack coverage | Coverage/health monitoring |
| "Private network guarantees API authorization" | Internal actors can still access wrong objects | Identity/tenant negative tests |
| "Backup job success means recoverable" | Restores can fail due to keys, dependencies, corruption | Restore drills and integrity checks |
| "Default-deny NetworkPolicy blocks all egress" | Other policies can add allows; requires CNI enforcement | Policy evaluation + connectivity tests |
| "Checking one region is enough" | Other accounts/regions have different controls | Scoped inventory and explicit exclusions |
| "Skipped tests count as pass" | Zero behavioral evidence | Separate PASS/FAIL/ERROR/SKIP |
| "Just hash the screenshot" | Hashes do not prove true provenance or contents | Provenance, identity, audits + integrity |
| "Cloud dashboard green means zero findings" | Scanners do not know all assets/risk scenarios | Threat models, evidence gaps, effective tests |
| "Release tag proves running build" | Tags can mutate and rollouts lag | Observed digests/revisions |
| "A control stays right forever" | Cloud changes/drift and threats evolve | Revalidation triggers |
| "Accepted exception means control passes" | Residual risk remains under conditional scope | Separate accepted risk from compliant |

### 28.3. Metrics Must Incentivize the Right Behavior

If teams optimize solely for "% compliant checks," they may disable noisy rules, drop problematic collectors from samples, or omit new regions from scans. Therefore report together:

**Asset inventory coverage + evidence freshness + genuinely verified controls + open findings + exceptions + gaps/uncertainty.**

A strong program **increases capability to detect and remediate risk**, rather than merely shrinking red boxes on a dashboard.

## 29. Cloud Control Evidence Assessment Checklist

### A. Before Collecting Evidence

- [ ] Defined concrete security objectives, risk scenarios, and requirements?
- [ ] Identified whether control is preventive, detective, corrective, or compensating?
- [ ] Mapped provider-inherited / shared / customer-operated controls?
- [ ] Identified in-scope cloud services, accounts/projects/subscriptions, regions, and environments?
- [ ] Maintained complete inventory and resource IDs, not just display names?
- [ ] Assigned owners, reviewers, collection methods, and timing?
- [ ] Defined PASS/FAIL/INCONCLUSIVE/NOT_ASSESSED criteria?

### B. Collecting Evidence

- [ ] Collectors hold approved least-privilege identities and permissions?
- [ ] Captured source/tool versions, timestamps, and resource identities?
- [ ] Collected declared/IaC evidence and observed control-plane states where needed?
- [ ] Executed runtime/effective checks for critical security properties?
- [ ] Ran positive and negative tests on appropriate dummy resources/data?
- [ ] Checked for collector errors, missing regions/resources, and API failures?
- [ ] Collected logging/alert delivery or restore drill evidence if required by claims?
- [ ] Enforced request limits, data access bounds, and safety safeguards for tests?

### C. Quality and Protection

- [ ] Evidence directly supports claims rather than being generic screenshots?
- [ ] Linked config/source commits, build/image digests, and deployment revisions where relevant?
- [ ] Preserved provenance, integrity metadata, and change histories?
- [ ] Freshness matches events/changes and control frequencies?
- [ ] Explicitly disclosed assumptions, exclusions, and scope limitations?
- [ ] Protected secrets, tokens, personal data, and sensitive topologies?
- [ ] Storage/retention/access/audits align with organizational policy?
- [ ] Another reviewer can re-collect or retest using documented methods?

### D. Decisions and Improvement

- [ ] Findings separate control failures from evidence collection gaps?
- [ ] Assigned owners, priorities, acceptance criteria, and remediation plans?
- [ ] Collected post-fix evidence on the exact artifact/config/runtime?
- [ ] Exceptions include risk owners, approvals, expiry, and compensating controls?
- [ ] Provider attestations reconciled for scope, periods, exceptions, and user responsibilities?
- [ ] Release/risk decisions explicitly record versions, scopes, and limitations?
- [ ] Monitoring/triggers detect drift, rollbacks, and policy changes?
- [ ] Never treated SKIPPED/UNKNOWN or collector errors as PASS?

This checklist does not create assurance automatically. **Quality lies in evidence tying directly to specific claims, remaining valid, having provenance, and proving critical behaviors of security controls.**

## 30. Exercises, Self-Review Questions, and Summary

### 30.1. Scenario Exercise

A school operates `learning-platform` across two cloud accounts: `production-primary` and `production-dr`. Spring Boot APIs, managed databases, Kubernetes workers, and object storage hold exam results across tenants A/B. Requirements:

- Exam score data between tenants must not be read or exported without authorization.
- Workers hold only necessary IAM actions and resource scopes.
- Reports are encrypted at rest and accessed over TLS per policy.
- IAM changes and anomalous storage access must emit audit events/alerts.
- Backups must recover within organization-approved RPO/RTO.
- All cloud security changes must trace to PR/IaC, deployment, and runtime.

The current review observes:

1. Cloud posture scanner reports **storage encryption enabled** in the primary account.
2. Worker Terraform policy scopes reads by prefix, yet a legacy resource policy may permit other principals.
3. Kubernetes Namespace has a NetworkPolicy named `default-deny`; no CNI/network behavior tests have run.
4. IAM audit events appear in primary, yet the collector cannot access the disaster-recovery account.
5. Backup jobs succeeded over the last three days; the latest restore drill is marked skipped.
6. Integration tests for `GET /api/reports/{id}` ran only with a tenant A admin token.
7. CI built a new image, yet a worker in the secondary region still runs an old image digest.

**Tasks:**

1. Write at least **six properly scoped assurance claims** replacing "the cloud is secure."
2. Classify each observation as state evidence, behavioral evidence, operational evidence, or a gap.
3. Identify provider, customer, or shared-responsibility controls; list evidence for each party.
4. For IAM, design positive/negative tests using dummy principals and objects to verify effective permissions.
5. For storage, explain why `encryption enabled` does not prove cross-tenant privacy; propose the matching test suite.
6. For NetworkPolicy, list what must be verified beyond policy name and YAML.
7. For the DR account, propose how to separate collector failures from control failures without reporting false PASS.
8. For backups, design a restore drill measuring RPO/RTO without impacting production.
9. For the admin-only API test, write a role × tenant × object matrix including missing negative tests.
10. For the old worker image, explain how to link build/release, digest, and runtime inventory for verification.
11. Build a table `claim → control → resource scope → evidence → result → limitations → owner`.
12. Write one YAML record for a finding and one record for an evidence gap.
13. Design revalidation triggers when IAM, bucket policies, or releases change.
14. Propose a pre-release decision: which claims can be provisionally confirmed, and which still require investigation or exceptions.

**Assessment hint:** A strong solution must distinguish **"config collected,"** **"tests prove control works,"** and **"no data to conclude."** Never lump the audit-missing DR account, un-restored backups, and outdated worker image into "compliant" simply because the primary dashboard is green.

### 30.2. Self-Review Questions

1. What is cloud control evidence and why is it not synonymous with configuration screenshots?
2. Distinguish claim, argument, evidence, finding, and risk decision.
3. How do preventive and detective security controls differ in evidence types?
4. Why does a provider attestation not automatically prove customer IAM is correct?
5. How does shared responsibility shift across IaaS, managed databases, and SaaS?
6. How do declared, applied, and effective states differ?
7. Which scope fields prevent misidentifying cloud resources?
8. Does hashing an artifact prove provenance and content accuracy?
9. Why must evidence freshness depend on change events and risk?
10. What does "0 findings" from a collector lacking read rights on region B mean?
11. Why are negative IAM tests needed beyond reading policy source?
12. Which alternate paths must cloud network policies verify?
13. Does bucket encryption protect against APIs returning plaintext without authorization?
14. Can encryption at rest, TLS, and authorization replace each other?
15. How does key rotation differ from key revocation at the assurance level?
16. What evidence does an enabled audit setting need to prove detection?
17. Why is backup success insufficient for RPO/RTO claims?
18. In what ways can Kubernetes PodSpecs diverge from runtime behavior?
19. When testing multi-tenant APIs, why must `403` accompany DB/queue/storage assertions?
20. Why must artifact digests bind to configs/releases when assessing cloud controls?
21. How does Evidence as Code aid audits and what risks can it introduce?
22. Which events make an assurance decision stale?
23. Distinguish control failures from collector failures or NOT_ASSESSED.
24. What owner, scope, expiry, and evidence does a valid exception need?
25. How do you present an honest cloud assurance conclusion regarding untested parts?

### 30.3. Key Takeaways

- **Cloud control evidence is data with provenance, timestamps, and scope**, supporting or refuting claims about cloud security controls.
- **"Compliant," "enabled," or "deployed" is insufficient**: inspect design, applied state, effective behavior, and continuous operation.
- **Cloud shared responsibility** demands separating provider-executed, shared, and customer-operated controls. Provider certifications **never replace evidence for your own configurations and applications**.
- Critical claims must connect **risk → requirement → control → resource → test/evidence → finding/decision**.
- IAM, networking, storage, encryption, logging, backups, Kubernetes, and application authorization require distinct evidence types; **no single screenshot covers every control**.
- Evidence must meet **relevance, provenance, freshness, completeness, integrity, repeatability, access protection, and honest limitations**.
- **Missing evidence is not PASS.** Distinguish gaps/collector errors/inconclusive items from confirmed control failures.
- **Evidence as Code** and continuous monitoring detect drift, yet collectors and policies must also be properly verified.
- A finding should close only when controls meet acceptance criteria at the **exact evaluated release/resource/runtime scope**, or residual risk is governed by a valid decision.
- Security assurance is a **continuous process** across design, build, deployment, operation, auditing, and risk remediation.

### 30.4. Guiding References

- **NIST SP 800-53 — Security and Privacy Controls for Information Systems and Organizations:** taxonomy and guidance on controls, assessments, and accountability.
- **NIST SP 800-53A — Assessing Security and Privacy Controls:** examine, interview, and test methodologies for assessing implementation/effectiveness.
- **NIST SP 800-137 — Information Security Continuous Monitoring (ISCM):** principles for risk-based continuous monitoring.
- **NIST SP 800-210 — General Access Control Guidance for Cloud Systems:** reference for designing and assessing cloud access controls.
- **NIST SP 800-218 — Secure Software Development Framework (SSDF):** integrating requirements, verification, and vulnerability remediation into the SDLC.
- **Cloud Security Alliance Cloud Controls Matrix (CCM) / CAIQ:** control categories and cloud security assessment questionnaires.
- **CIS Controls and CIS Benchmarks:** hardening/baselines tailored to matching technologies and versions.
- **ISO/IEC 27001 and ISO/IEC 27017:** information security management systems and cloud-service control guidance.
- **Provider Shared Responsibility Models, IAM/Storage/Network/KMS/Logging/Backup documentation:** official docs for AWS, Microsoft Azure, Google Cloud, or the actual provider used.
- **Kubernetes Documentation — RBAC, Pod Security, NetworkPolicy, and Admission Controllers:** platform settings and enforcement boundaries.
- **OWASP Application Security Verification Standard (ASVS) and API Security Top 10:** verification references for authentication, authorization, data protection, and API security.

Reference materials help select controls and evidence methods; when applying, cross-check versions, service scopes, contracts, and organizational policies. **A credible cloud assurance conclusion must show which security property was verified, on which asset/version, backed by which evidence, with what remaining limitations, and who holds accountability when conditions change.**
