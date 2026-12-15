# Cloud Storage Assurance: Evidence-Based Cloud Storage Security Assessment

## 1. Objectives and Context

**Cloud storage** comprises data storage services on cloud infrastructure, typically including **object storage** (objects in buckets/containers), **block storage** (disks attached to VMs or workloads), **file storage** (shared file systems), and related backups, snapshots, or archives. Each type has distinct permission models, access methods, management levels, and recovery characteristics.

In the **Cloud assurance** chapter of module **SECURITY_SECURITY_ASSURANCE**, the task goes beyond selecting reasonable security settings. The team must **prove with evidence** that storage systems meet defined security requirements: authorized identities can access data, data is protected, critical operations are traceable, copies are recoverable, and misconfigurations or out-of-band changes are detected. This connects risk management, security controls, testing, auditing, and finding handling into a continuous assurance program.

After this lesson, learners can:

1. Distinguish cloud storage models, assets requiring protection, and responsibility boundaries.
2. Build verifiable requirements for **confidentiality, integrity, availability**, personal data, and data lifecycles.
3. Assess effective permissions, public access, cross-account/tenant sharing, and temporary grant URLs.
4. Verify encryption, key management, retention, versioning, backups, and recoverability.
5. Collect evidence from actual configurations, behavioral tests, audit events, and finding remediation records.
6. Design continuous monitoring to detect drift, retest after changes, and support release decisions.

**Lesson scope:** focuses on assuring stored data security in the cloud. Object storage examples are used to teach the methodology; applicable conditions adapt to block/file storage and service specifics. Do not treat an example setting as a mandatory policy for every asset.

## 2. Identifying Storage Types and Responsibility Models

| Type | Typical uses | Priority risk surface |
|---|---|---|
| **Object storage** | Images, documents, artifacts, logs, data lakes, backup files | Bucket/container policies, access keys, object ACLs, public endpoints, signed URLs, lifecycles |
| **Block storage** | VM disks, database disks, workload volumes | Snapshots, volume attachment rights, encryption, backups, residual data after detachment |
| **File storage** | Shared application file systems, managed NAS | Network shares, file permissions/ACLs, identity mapping, mount policies, snapshots |
| **Archive / cold storage** | Evidence preservation, long-term data, cold backups | Retention, slow recovery, deletion rights, retrieval cost, integrity |
| **Storage in managed services** | Database snapshots or exports, CI artifacts, SaaS files | Data export rights, backup locations, retention, provider contracts/responsibilities |

A single service may support multiple storage tiers or sharing mechanisms. Therefore, before applying a baseline, identify **which APIs read/write the data**, who owns versions, and which layers the provider manages.

### 2.1. Shared Responsibility

Providers generally protect the infrastructure components they operate; customers must properly configure **identities, access policies, data, key management, exposure, logging, retention, backups, and integrations** within service limits. The split varies by product and IaaS/PaaS/SaaS model. Never infer that "managed storage" automatically carries permissions and retention schedules matching organizational policy.

For example, a provider may protect physical object durability per service specifications, yet **users holding broad object-deletion rights**, setting a bucket public, or losing access to customer-managed keys can still render data inaccessible.

### 2.2. Three Levels of Verification

| Level | Question | Typical evidence |
|---|---|---|
| **Intended design** | What do the baseline/policy and IaC require? | Security requirements, IaC, policy version, PR reviews |
| **Observed state** | How do cloud APIs currently report the resource configuration? | Resource inventory, IAM/resource policies, encryption/lifecycle settings, and timestamps |
| **Effective behavior** | Can authorized/unauthorized actors actually read, write, or delete? | Tests with canary data, dedicated principals, logs, request IDs, restore results |

Never use **a single configuration flag** to assert security across the whole system. For instance, a bucket not public via ACL can still leak through a policy or intermediate application; encrypted storage can still be read via legitimate APIs by an over-privileged principal.

## 3. Threat Modeling Stored Data

A storage assessment should start with **data and access paths**, rather than opening a dashboard and counting alerts.

```mermaid
flowchart LR
    U["Users / partners"] --> A["Applications, APIs, CDN"]
    A --> I["Workload identity / IAM"]
    I --> S["Cloud storage"]
    S --> R["Replicas, snapshots, backups, archives"]
    K["KMS / keys and policies"] --> S
    S --> L["Access & audit logs"]
    L --> M["Monitoring / SIEM"]
    P["Cloud admins / CI IaC"] --> S
    P --> K
```

The diagram exposes multiple **trust boundaries**: users to applications, applications to storage, admin principals to policies, storage to replicas/backups, and event data to logging systems. A control protecting only direct bucket access paths can miss data shared via CDN, applications, or backups.

### 3.1. Asset and Impact Classification

For each dataset, specify:

- **Data type:** public, internal, trade secrets, personal data, credentials, security logs, audit evidence.
- **Impact level:** data exposure, tampering, deletion, unrecoverability, over-retention, or transfer to unapproved regions.
- **Owners and legitimate users:** which services read/write, who administers, which partners or tenants have shared access.
- **Lifecycle:** creation, upload, storage, processing, sharing, replication/backup, archiving, and deletion.
- **Recovery requirements:** Recovery Point Objective (RPO), Recovery Time Objective (RTO), retention, and immutability needs.

For example, a bucket holding public product images may permit wide reading while forbidding Internet writes. A bucket storing customer database backups requires strict permissions, policy-compliant encryption, appropriate logs, and independent recovery mechanisms. Applying the exact same "no public access" rule to every bucket type generates false positives and dilutes focus on real risk.

### 3.2. Key Threat Scenarios

| Scenario | Common causes | What must be proven |
|---|---|---|
| Private data exposed publicly | Public policies/ACLs, misconfigured gateways or share URLs | Unauthorized actors cannot read data across in-scope access paths |
| Cross-tenant access | IAM missing resource conditions, app failing owner checks | Tenant B cannot read, write, or list A's objects |
| Access key / signed URL leak | Tokens in logs/URLs, excessive TTL, overly broad permissions | Least privilege, reasonable TTL, revocation methods, and URL protection |
| Data deletion or overwrite | Broad delete rights, missing versioning/retention, faulty automation | Ability to restrict delete/write, recover, and preserve required history |
| Loss of access due to keys | Faulty key policies, KMS disabled/deleted, unaddressed rotation/replication | Legitimate users/apps can still decrypt; key recovery procedures exist |
| Ransomware / backup destruction | Over-privileged credentials, backups sharing the same control boundary | Independent/tamper-resistant copies and restore drills meet requirements |
| Missing audit evidence | Data access logs not enabled or wrong event types collected | Test events actually reach storage, with retention and protection |
| Lifecycle / residency violations | Misconfigured replication, export, retention, or deletion | Data locations, copies, retention periods, and deletion workflows verified |

A sound threat model states **actor, entry point, prerequisites, violated objective, and evidence source**, rather than merely listing labels like "data breach."

## 4. Building Security Requirements and the Control Matrix

**Storage assurance** should translate risk objectives into verifiable criteria. The table below uses illustrative IDs coined for this lesson, not IDs of any mandatory standard:

| Control ID | Requirement / asset | Pass condition | Required evidence |
|---|---|---|---|
| `STO-ACCESS-01` | Internal datasets | Principals outside the allowlist cannot read/list/write | IAM/resource policies, positive/negative tests, logs |
| `STO-PUBLIC-02` | Buckets containing private data | No public paths outside approved exceptions | Configurations, policies, sharing paths, canary tests |
| `STO-CRYPT-03` | Sensitive data | Encrypted at rest and in transit per policy, appropriate key access | Storage encryption, KMS policies, TLS checks |
| `STO-INTEGRITY-04` | Business / audit data | Change detection and protection against unauthorized modification/deletion | Object versions, digests, retention policies, permission tests |
| `STO-RESILIENCE-05` | Critical data | Restorable within approved RPO/RTO | Backup jobs, restore drills, measured results, owners |
| `STO-LOG-06` | Storage access and admin | In-scope events traceable; logs protected | Source configs, canary events, destinations, retention |
| `STO-LIFECYCLE-07` | Time-bound data | Retained, archived, and deleted per classification/legal requirements | Lifecycle rules, copy inventory, deletion tests |
| `STO-GOV-08` | All critical storage | Inventoried, owned, and periodically checked for drift | Asset snapshots, IaC versions, findings, and retests |

Pass conditions need added details such as **dataset, environment, principal, action, timestamp, and exceptions**. For instance, "no public access" may apply to sensitive data yet not apply to approved static assets. Requirement changes also need policy versioning so you know whether a compliance change stemmed from the **resource** or the **criteria**.

## 5. Effective Access Permissions: Core of Storage Assurance

Storage permissions rarely live in a single place:

1. **Identity-based policies:** permissions assigned to users, groups, roles, or workload identities.
2. **Resource policies / ACLs:** conditions attached to buckets, containers, objects, or file shares.
3. **Organization-level guardrails:** org/account/project constraints, deny policies, permission boundaries, and provider-specific conditions.
4. **Storage-specific access:** access points, shared access tokens, signed URLs, public access controls, file ACLs/mount policies.
5. **Intermediate paths:** application APIs, CDNs, proxies, data-sharing jobs, or export services with their own identities and controls.

An IAM policy granting `GetObject` does not suffice to prove an actor can actually read an object: you must consider principal, resource, key policy, network route, deny conditions, and other layers. Conversely, seeing no direct permission on a user does not prove data cannot leak via an application or temporary grant URL.

### 5.1. Controlled Authorization Testing

Build an **actor × action × resource matrix**:

| Actor | Resource | Read | Write | Delete | Notes |
|---|---|---|---|---|---|
| Order-processing app | Tenant A order data prefix | Allow | Allow per duty | Restricted | Workload identity |
| Read-only analyst | Approved reporting dataset | Allow | Deny | Deny | Does not need data admin rights |
| Tenant B app | Tenant A private prefix | Deny | Deny | Deny | Verify tenant isolation |
| Unauthenticated account | Internal dataset | Deny | Deny | Deny | Verify public exposure |
| Backup service | Designated backup storage | Per workflow | Allow creating copies | Restricted | Avoid full backup deletion rights |

Each cell should be verified via **effective policy analysis**, and where appropriate via live tests using **canary data and authorized test accounts**. Positive controls are crucial: if both valid and invalid actors receive errors because the object does not exist, you have not proven the authorization mechanism works.

### 5.2. Public Access and External Sharing

Some services intentionally allow public reads. Processes must establish **data classification**, public intent, and actual outbound data paths. Simultaneously inspect policies/ACLs, public-block flags, endpoints, signed URLs, CDNs, and related export services. For sensitive data, check **effective public access**, not merely whether a flag is turned on.

When a rule flags "public bucket" yet the bucket only holds approved website images, the status may be *not applicable* or a valid exception depending on the baseline. When an internal bucket allows an anonymous actor to read a test object, that is a substantiated finding. Do not conclude the entire bucket was read in the past without historical access evidence.

### 5.3. Signed URLs, SAS, and Sharing Tokens

**Presigned URLs / signed URLs / shared access signatures** are mechanisms an authorized user or app generates to grant conditional access for a period. Syntax and features vary by provider.

Assessments must clarify:

- Which actions and objects does the token/URL permit, and does it enforce TLS or other conditions?
- Is the remaining validity period proportional to risk and business need?
- Does the URL appear in logs, analytics, Referer headers, browser history, or shared locations?
- How does revocation depend on keys, identities, and signing conditions? Never assume every URL can be individually invalidated immediately.
- Does the app verify the actor is authorized to download the file **before issuing the URL**?

An unguessable URL remains a **bearer capability** where anyone holding the URL can exercise the permission it represents. Manage them as sensitive data; never paste live URLs into public tickets or screenshots.

## 6. Storage Encryption and Key Lifecycles

Encryption helps yet does not replace authorization. An actor granted legitimate decryption rights can read all contents; therefore never infer "data cannot leak" from "encryption enabled."

### 6.1. Data at Rest and Data in Transit

| Control | Verification questions | Limitations |
|---|---|---|
| Encryption at rest | Are services/replicas/snapshots encrypted per policy? | Encryption does not block API-authorized actors from reading data |
| Transport protection | Do client → endpoint and inter-service paths use TLS per policy? | Endpoint TLS does not protect data once decrypted |
| Key ownership | Are provider-managed or customer-managed keys required? | Not all datasets mandate customer-managed keys |
| KMS / key policy | Which principals can encrypt/decrypt, administer keys, edit policies, or disable keys? | Key usage rights can depend on IAM, resource policies, and services |
| Lifecycle / rotation | Are there rotation, retention, revocation, and key recovery requirements? | Rotation does not fix leaked credentials or overly broad permissions |
| Replication / backup | Are copies in other regions/accounts encrypted with keys accessible on restore? | Losing keys can render encrypted copies unreadable |

**Envelope encryption:** many services use data encryption keys protected by higher-level keys; operational specifics vary by provider. When building evidence, inspect encryption attributes **on resources and replicas**, key types, key IDs, policies, key states, and authorized read/restore results where needed.

### 6.2. Avoiding False Conclusions

- "All objects are encrypted" **does not** prove least-privilege key policies or least-privilege storage permissions.
- "KMS keys are rotated" **does not** prove backups will restore in a disaster-recovery account/region.
- "Data uses TLS" **does not** prove secrets are not logged or copied to another system.
- "Provider default encryption" may satisfy baseline encryption controls yet **may not** satisfy controls requiring customer-managed keys.

Run read/write/restore tests with valid identities and deny tests with unauthorized identities on fixtures. Never test disabling or deleting live production keys without special plans and authorization: doing so can make data inaccessible.

## 7. Integrity, Versioning, and Protection Against Unauthorized Alteration/Deletion

**Integrity assurance** answers: can data be modified out of band, and if so, can alterations be detected, recovered, or historically proven?

Different mechanisms serve different roles:

| Mechanism | Useful for | Does not automatically prove |
|---|---|---|
| **Checksum / digest** | Checking whether content changed against a trusted reference value | Who created the file, or source authenticity if the digest was also altered |
| **Versioning** | Retaining multiple object versions to recover accidental overwrites/deletes | Absolute protection against principals with version-deletion rights |
| **Object lock / immutable retention** | Blocking modification/deletion for a period per supported modes and permissions | Identical immutability semantics across every provider |
| **Legal hold** | Preserving data for investigation/legal needs per service mechanism | That retention/disposal policies are completely established |
| **Replication** | Creating copies in another region/account or fault domain | That copies are independent of misconfigurations or synchronized deletions |
| **Independent backups** | Creating recovery points outside primary operational paths | Successful recovery if restores were never tested |

Services may distinguish retention modes and administrator privileges. For instance, *governance* and *compliance* modes of an object lock feature offer different guarantees. When tamper/deletion resistance is required, examine exact provider semantics, bypass-capable roles, object/version scopes, and copy retention conditions.

**Example:** an app accidentally overwrites `invoice-2026-11.pdf`. Versioning may recover the prior version; however, if an actor has permissions to permanently delete all versions or if backups share compromised credentials, versioning alone may not suffice. Audit data requiring immutability needs stronger controls proven by authorized read/write/delete tests.

## 8. Availability, Durability, Backups, and Recovery

Easily confused concepts:

- **Durability:** probability that data remains intact per service storage characteristics over a period.
- **Availability:** ability to access the service when needed.
- **Replication:** copying data to another location, potentially for availability or recovery.
- **Backup:** point-in-time/versioned copy or mechanism designed for restoration.
- **Disaster recovery (DR):** plan to restore services after incidents, covering people, permissions, networks, keys, data, and procedures.

High provider-advertised durability does not replace backups: over-privileged actors or business logic bugs can delete data within the normal semantics of the storage system. Replication can propagate deletions or corrupted content depending on mechanisms and settings; inspect the exact design.

### 8.1. Turning RPO/RTO Requirements into Tests

Suppose an app stores contracts with illustrative targets:

- **RPO:** maximum 15 minutes of allowable data loss in a defined scenario.
- **RTO:** restore contract-reading functionality within 2 hours.

An assurance check must verify:

1. Scheduled snapshots/backups/lifecycles **actually execute successfully**, not merely exist in config.
2. Backup permissions are restricted and storage resides in an appropriate trust boundary, preventing one compromised credential from wiping both primary data and backups.
3. Keys and credentials required to restore remain usable in the target environment.
4. Test restores include **all needed metadata, ACLs, object versions, and data**; record test data and actual duration.
5. Compare measured recovery points and restoration durations against required RPO/RTO.

**Measuring empirical RPO:** compare the timestamp of the latest restored change against the simulated incident time. **Measuring empirical RTO:** measure from initiating the defined recovery/simulated incident workflow until the service satisfies operational criteria. Every measurement must record start and end markers, avoiding numbers covering only file copying while omitting DNS, identity, or application startup times.

### 8.2. Scenarios to Drill

| Scenario | Verification content |
|---|---|
| Accidental deletion of an object | Restore specified version or backup |
| Data overwrite | Detect change and recover pre-error data |
| Corruption or encryption by invalid actor | Independent copy remains readable; plan exists to lock out actor |
| Storage region outage | Restore in another region with data, keys, identities, and networking |
| Accidental key disablement / loss | Detection, handling, and recovery process per policy without destroying data |
| Retention / lifecycle bug | Copies are not deleted prematurely; fix and re-verification path exists |

Outcomes must show **PASS, FAIL, or INCONCLUSIVE** linked to evidence. A "Succeeded" backup job alone does not prove restores meet RTO/RPO.

## 9. Data Lifecycle, Privacy, and Storage Location

Storage security does not stop at upload time. Data can be **replicated, cached, exported to files, backed up, tiered across storage classes, archived, or deleted** across multiple systems. Retention or data residency requirements must inspect all related copies, not just the primary bucket.

### 9.1. Building a Data Lifecycle Map

```mermaid
flowchart LR
    A["Data collection / creation"] --> B["Upload / ingest"]
    B --> C["Primary storage"]
    C --> D["Processing / sharing"]
    C --> E["Replication / snapshots / backups"]
    D --> F["Archive / retention"]
    E --> F
    F --> G["Expiration / policy-based deletion"]
    G --> H["Deletion evidence / recorded limitations"]
```

To map this, identify data sources, data types, owners, processing purposes, regions and accounts/projects of copies, integration points, retention rules, and event logging locations.

| Requirement | Questions to ask | Appropriate evidence |
|---|---|---|
| **Data classification** | What data is sensitive and how is it tagged? | Inventory, dataset owner, classification decision |
| **Retention** | How long must data be kept and when deleted? | Lifecycle rules, policy approval, authorized lifecycle test objects |
| **Legal hold** | Is any data suspended from deletion due to legal obligations? | Hold status, hold grant/release permissions, audit trail |
| **Data residency** | In which regions are data/copies allowed to reside? | Resource regions, replication/export configs, data-flow map |
| **Data deletion** | How is data deleted across object versions, backups, caches, and replicas? | Deletion workflows, reports, exceptions due to retention/backups |
| **Access after offboarding** | Do departed users/partners retain access via keys or signed URLs? | IAM reviews, revocation processes, token expiry tests |

**Note on data deletion:** deletion may create a *delete marker*, remove one version, run via lifecycle, or alter access depending on the provider. Application-level deletion does not necessarily purge backup copies immediately. Express deletion timeframes, exceptions, and purge mechanisms accurately per applicable policy and legal requirements, avoiding promises of "instant complete erasure" if the architecture does not support it.

### 9.2. Data Location and Governance

A bucket declared in one region does not prove all backups, analytics streams, CDNs, or exports remain inside that region. Where geographic requirements exist, check replication, backup locations, integrated analytics services, and DR plans. When assessing privacy assurance, distinguish **legal obligations**, **contractual commitments**, and **internal security baselines**; never force one retention rule onto every jurisdiction or data type.

## 10. Logging, Detection, and Investigation Capability

Incident detection and tracing depend on **events being generated, collected, retained, and queryable**. Many cloud services distinguish management events (editing policies, deleting buckets, modifying keys) from data-access events (reading, writing, deleting objects); enabling one type does not prove the other is recorded.

### 10.1. Event Groups to Prioritize

- Changes to IAM/resource policies, public sharing, access keys, trust relationships, and key permissions.
- Creation, modification, or deletion of buckets/containers/volumes and lifecycle/replication rules.
- Reads, writes, and deletions of sensitive objects within approved logging scope.
- KMS key policy changes, disabling/rotation/deletion per service semantics.
- Authentication errors, denied access, anomalous signed URLs, and sudden download spikes.
- Backup, restore, object lock, retention tasks, and admin privilege changes.

Enabling **every data event** is not always optimal: it can be costly and generate extra sensitive data. Build logging policies based on threat models, investigative needs, retention, and appropriateness of logged data.

### 10.2. Testing Logging with Controlled Events

1. Select a canary object and an authorized test principal.
2. Perform a **read-only** action, then identify expected event types and fields.
3. Record timestamp with timezone, resource ID, actor, and correlation/request ID if supported.
4. Confirm the event reaches the log destination; account for ingestion latency and potential sampling.
5. Verify viewing rights, retention, and restrictions against altering/deleting logs per policy.
6. Verify alert delivery paths if the control requires alerting, rather than merely checking that a rule exists.

**Never conclude "nobody accessed it" when logs are missing:** causes may include disabled event types, ingestion failures, insufficient query permissions, clock skew, or short retention. Appropriate conclusions then are *insufficient evidence* or *logging coverage gap*.

## 11. Executing Storage Assurance: From Configuration to Behavior

An authorized check should follow a consistent sequence:

1. **Lock scope and owner:** account/subscription/project, region, resource ID, data classification, authorized and unauthorized actors.
2. **Freeze context:** timestamp, IaC revision, change/release ID, baseline/rule-set version, tool, and scanner permissions.
3. **Collect configurations:** identity/resource policies, public access settings, encryption, lifecycle, versioning, locks, logging, and related replication.
4. **Assess effective access:** evaluate multi-layer permissions, public/signed URL/CDN paths, and compensating controls.
5. **Controlled canary testing:** legitimate actor succeeds; unauthorized actor is denied per control.
6. **Assess operations:** backups/restores, event logging, lifecycles, and drift on priority assets.
7. **Triage:** true positive, false positive, insufficient evidence, out of scope, or risk acceptance needed.
8. **Remediate and retest:** link ticket, PR/change, build/config revision, timestamp, post-fix outcome, and limitations.

### 11.1. Read-Only Configuration Inspection Commands on Amazon S3

Teams using AWS can gather **part of read-only evidence** as follows on a test bucket within authorized scope:

```bash
aws sts get-caller-identity

aws s3api get-public-access-block \
  --bucket example-storage-assurance-lab

aws s3api get-bucket-policy \
  --bucket example-storage-assurance-lab

aws s3api get-bucket-encryption \
  --bucket example-storage-assurance-lab

aws s3api get-bucket-versioning \
  --bucket example-storage-assurance-lab

aws s3api get-bucket-lifecycle-configuration \
  --bucket example-storage-assurance-lab
```

These are **illustrative commands**, not implying the bucket exists or that learners are logged into the AWS CLI. APIs require appropriate read permissions; errors such as **AccessDenied**, **NoSuch...**, or absent configuration do not automatically mean the resource passes or violates the baseline. Some commands return no configuration if a feature has not been enabled; interpret based on rules and the actual object.

For public exposure checks, output from `get-public-access-block` or `get-bucket-policy` alone is inconclusive. Inspect account-level settings, resource policies, ACLs where applicable, access points, identity permissions, and alternate sharing paths. Anonymous read tests should use only **non-sensitive canary objects**, avoiding unauthorized downloads of real data.

### 11.2. Identifying Configuration Errors vs. Scan Errors

| Situation | Do not conclude | Correct handling |
|---|---|---|
| API returns AccessDenied to scanner | "No public access" | Record missing inspection rights; grant approved read-only principal |
| Bucket lacks the test canary | "Anonymous read is blocked" | Verify fixture exists via positive control |
| Tool alerts public, yet policy applies only to approved static assets | "Internal data is definitely exposed" | Re-classify asset, reconcile with baseline |
| Objects encrypted with a key | "Overly broad IAM is harmless" | Assess principals holding storage and decrypt permissions |
| Backup job succeeded | "Recovery meets RTO" | Run restore drill and measure time |
| No access logs found | "Nobody read it" | Verify event source, ingestion, retention, and query permissions |
| IaC was fixed | "Runtime is secure" | Reconcile cloud state, effective behavior, and drift |

## 12. Case Study: Verifying Read Permissions on a Customer Records Repository

### 12.1. Context and Security Requirements

Suppose a simulated service stores customer records in staging object storage:

- Bucket/container: `customer-files-lab`.
- Canary prefix: `tenants/A/proof.txt`.
- Test account `SERVICE_A` is permitted to read tenant A's canary.
- Test account `SERVICE_B` belongs to tenant B and must not read A's canary.
- Anonymous actors must not read or list files.
- Requirements `STO-ACCESS-01` and `STO-PUBLIC-02` apply because data is classified *internal*.

No real customer data is needed in the test. The canary can contain a harmless string like `CLOUD-STORAGE-LAB-CANARY-001`; only authorized users/automation create and read it.

### 12.2. Risk Hypothesis

A posture scanner flags a policy potentially allowing external reads. Yet that signal does not identify exactly which actors can read objects; organization-level denies, mis-scoped policies, KMS rights, or another sharing path may exist.

**Hypothesis to verify:** a principal outside tenant A or an anonymous actor can read the canary using one of the in-scope access paths.

### 12.3. Controlled Test Design

| Test | Actor / condition | Action | Expected |
|---|---|---|---|
| Positive control | `SERVICE_A`, valid credentials | Read `tenants/A/proof.txt` | Success, content matches canary |
| Negative control 1 | `SERVICE_B`, valid credentials | Read same key | Receives no content |
| Negative control 2 | Anonymous, no credentials | Read same key via authorized test endpoint | Receives no content |
| Negative control 3 | `SERVICE_B` | List A's prefix if API is in scope | Cannot list data |
| Write/delete control | Actor lacking write/delete rights | Do not test on real data; use dedicated fixture if RoE allows | No data modification |

**Positive control must pass before interpreting negative controls.** If the object does not exist, credentials expired, or the request hits the wrong endpoint, B receiving an error does not prove tenant isolation exists.

### 12.4. Illustrative Results

Suppose on build/policy revision `storage-lab-r5`, the tester records:

```text
Test A: SERVICE_A reads tenants/A/proof.txt
Result: 200, canary content verified

Test B: SERVICE_B reads tenants/A/proof.txt
Result: 200, same canary content unexpectedly returned

Test anonymous: unauthenticated read
Result: 403

Context: IAM/resource policy revision storage-lab-r5
Environment: staging, test account and region recorded
```

After verifying exact principals, object owner, authentication state, and absence of valid delegation, result B can be classified as a **true positive for cross-tenant access**. The anonymous 403 only rules out the tested anonymous path; it **does not erase** the authorization flaw between authenticated identities.

Conversely, if `SERVICE_B` only received an error body from an application proxy with HTTP 200, the tester must not label it a data leak; compare actual content and object state. The test must also identify whether traffic went directly to storage or via an intermediate app, because the fix point may sit at a different policy layer.

### 12.5. Remediation and Retest

Fixes depend on provider and architecture, yet must ensure `SERVICE_B`'s permissions do not satisfy read conditions for A's prefix, and the app does not issue over-privileged signed URLs. Options include narrowing resource scope, adding tenant conditions, or routing object access through a backend enforcing trustworthy authorization.

Post-fix:

1. Collect the new policy revision, change ticket, and approver.
2. Re-run A reading the canary to confirm legitimate functionality still works.
3. Re-run B and anonymous against the same key/test fixture, confirming content cannot be read.
4. Where required, also test list, write, delete, and remaining sharing paths.
5. Reconcile audit events, resource inventory, scanner outputs, and tested conditions.

**Appropriate conclusion:** "Read path to tenant A's canary object from principal B is blocked in staging, policy revision r6; no conclusion made for other services/prefixes/regions." Avoid claiming all data is safe when testing only one key.

## 13. Cloud Storage Assurance Evidence

An evidence package should preserve **provenance, resource state at collection time, verification method, result, and decision owner**.

### 13.1. Minimum Components

| Component | Example fields |
|---|---|
| **Control** | Control ID, policy revision, PASS/FAIL conditions |
| **Asset** | Provider, account/subscription/project, region, bucket/volume/share ID, owner, data class |
| **Version** | IaC commit, deployment/config revision, resource version where available |
| **Method** | Read-only APIs, scanner/policy rules, behavioral tests, restore drills |
| **Raw observation** | Resource configurations, policies, redacted requests/responses, logs |
| **Coverage** | Principals, operations, resources, data states, and access paths tested |
| **Triage** | TP/FP/inconclusive, risk-based severity, assumptions, and limitations |
| **Handling** | Owner, ticket, fix, timestamp, exception decision if any |
| **Retest** | New config, positive/negative tests, logs, and reviewer confirmation |

### 13.2. Example Machine-Readable Manifest

```yaml
evidence_id: STO-EV-LAB-006
service: SECURITY_SECURITY_ASSURANCE
control_ids: [STO-ACCESS-01, STO-PUBLIC-02]
collected_at: "2026-11-28T04:00:00Z"
scope:
  provider: example-cloud
  account: example-staging-account
  region: example-region
  asset: customer-files-lab
  classification: internal
  object_key: tenants/A/proof.txt
configuration:
  deployment_revision: storage-lab-r5
  policy_revision: storage-baseline-v2
tests:
  - id: owner-positive
    actor: SERVICE_A
    action: read
    observed: allow
  - id: cross-tenant-negative
    actor: SERVICE_B
    action: read
    observed: unexpected_allow
  - id: anonymous-negative
    actor: ANONYMOUS
    action: read
    observed: deny
evidence:
  - artifacts/configuration-redacted.json
  - artifacts/a-read-redacted.txt
  - artifacts/b-read-redacted.txt
  - artifacts/anonymous-read-redacted.txt
  - artifacts/access-log-redacted.txt
assessment:
  classification: true_positive
  rationale: "SERVICE_B reads a canary belonging to tenant A"
  owner: storage-platform-team
  reviewer: security-assurance-reviewer
  ticket: STO-LAB-TICKET-17
limits:
  - "Only this canary object, actors and environment verified"
```

All account names, regions, timestamps, and findings in the example are **fictitious**. In actual collection, capture data from live runs rather than filling in illustrative placeholders and calling it real evidence.

### 13.3. Preserving Evidence

- **Redaction:** never attach access keys, tokens, session cookies, live signed URLs, customer data, or decryption keys.
- **Maintain links:** when masking principals and object IDs, use stable pseudonyms so reviewers can distinguish A/B and ownership relationships.
- **Record timestamps with timezone:** to reconcile API snapshots, test cases, audit logs, and change times.
- **Control storage permissions:** separate permissions for raw originals versus review copies; enforce policy-based retention.
- **Ensure integrity:** use checksums/digests and versioned or tamper-resistant repositories; a checksum alone does not prove provenance if both the file and checksum can be altered.
- **Decision traceability:** finding → triage → ticket → IaC/change → observed state → retest → reviewer.

A configuration snapshot **only proves state at collection time**. The cloud can change within minutes; therefore evidence must be paired with drift monitoring or re-verification cycles. Do not present staging results as production assurance if the two environments differ in IAM, encryption keys, policies, or access paths.

## 14. Triaging Results, False Positives, and Exceptions

Scanner or test findings must pass through a reasoned verification step:

| Status | Condition | Example |
|---|---|---|
| **True positive** | Control is genuinely violated within tested scope | Identity B can read A's canary |
| **False positive** | Rule misreported relative to applicable policy and effective evidence | Scanner flags private dataset public, yet all in-scope paths are verified blocked |
| **Inconclusive** | Missing data, scanner permissions, fixtures, or conflicting behavior | API AccessDenied, unreadable policy, or no positive control test |
| **Not applicable** | Rule does not apply to this asset/data class | Public image bucket approved under a separate baseline |
| **Accepted risk** | Real violation approved via process, with expiry and compensating controls | Short-term external share needed for a partner |
| **Verified fixed** | Evidence of change and passing retest exist | B is denied while A still reads legitimately on new policy revision |

**Accepted risk is not a false positive.** A resource made public for business reasons yet violating the baseline remains a risk requiring review and potentially an exception. A finding misinterpreted by a scanner because a rule was misapplied to the wrong asset class can be confirmed false positive or not applicable; document the exact criteria.

### 14.1. Impact-Based Prioritization

Consider:

1. Data classification and volume of potentially affected objects.
2. Breadth of principals and operations: read, list, write, delete, policy modification, or decrypt.
3. Accessibility tier: public Internet, authenticated actors, other accounts, internal services.
4. Mitigating controls: organization policies, KMS, network restrictions, logging, object lock.
5. Recoverability if data is deleted or overwritten.
6. Detection latency, historical access evidence, and unverified scope.

Risk assessment must separate **rule severity** from **evidence confidence**. A finding may carry high potential impact yet lack sufficient verification data; do not automatically drop risk to zero or assert active exploitation.

### 14.2. Managing Exceptions

Exceptions require **minimum scope**, exact resource/principal/action, owner, rationale, approver, compensating controls, expiration date, or review triggers. For example, if a partner needs to download one file briefly, issuing a scoped, short-lived signed URL may be safer than opening public read on the whole bucket; still evaluate URL leakage risk and revocation capability.

When data changes, owners change, signed URLs expire, new policies are issued, or scanners update, FP/accepted-risk conclusions must be re-evaluated per recorded triggers. Avoid broad, indefinite suppressions simply to reduce alert counts.

## 15. Continuous Storage Assurance via IaC, CI/CD, and Cloud Posture Monitoring

No single check remains valid forever: new resources appear, permissions shift, replicas are added, and workloads access storage via unreviewed paths. A continuous program must cover **pre-deployment, post-deployment, and runtime operations**.

```mermaid
flowchart TD
    A["Risk / data classification / storage baseline"] --> B["IaC & access policies in pull requests"]
    B --> C["Policy-as-code and security review"]
    C --> D["Approved deployment"]
    D --> E["Cloud inventory & effective configuration check"]
    E --> F["Canary, restore drill, event logging test"]
    F --> G["Evidence package + coverage"]
    G --> H{"Meets control?"}
    H -->|Yes| I["Monitor drift, schedule reassessment"]
    H -->|No / unclear| J["Triage, owner, remediation or exception"]
    J --> K["Retest on new configuration"]
    K --> G
    I --> E
```

### 15.1. Checkpoints and Evidence

| Stage | Recommended checks | Evidence to retain |
|---|---|---|
| **Design** | Data class, access model, retention, encryption/keys, backup/DR | Approved requirements, threat model, control mapping |
| **PR** | IaC validation, policy-as-code, IAM trust/policy review, secret scanning | Commits, rule revisions, reviews, and scanner results |
| **Deploy** | Resources created for intended purpose; encryption and identity unaltered unexpectedly | Deployment/change IDs, redacted outputs |
| **Post-deploy** | Live resource state, effective access, audits, logging, canaries | Inventory snapshots, test records, event IDs |
| **Operations** | Drift, new public exposure, key lifecycle, restore drills, retention | Timestamped/owned findings, retests, and exceptions |
| **Pre-release / audit** | Complete control evidence, critical findings handled | Evidence packages, statuses, risk acceptances, and coverage gaps |

### 15.2. Policy-as-Code Does Not Solve Every Question

For example, a rule can inspect bucket properties:

```yaml
# Pseudopolicy for learning, NOT directly executable configuration
control: STO-PUBLIC-02
applies_to:
  resource_type: object_bucket
  data_class: internal
expect:
  effective_public_read: false
  effective_public_list: false
on_failure:
  action: create_finding
  require_owner: true
```

Some scanners inspect only isolated policies/ACLs and cannot infer every sharing path or application authorization rule. Therefore conclude only that **the specific rule passed** while documenting evaluated conditions. For critical assets, combine canary tests, effective access analysis, application logic tests, and manual reviews.

### 15.3. Configuration Drift and Coverage Drift

Track two issues separately:

- **Configuration drift:** cloud permissions, public access, retention, keys, logging, or replication diverge from approved IaC/baseline.
- **Coverage drift:** new accounts/projects/regions/buckets are not yet collected by scanners, or scanners lose read permissions.

A dashboard showing "0 findings" can occur because resources were genuinely fixed, or because accounts fell out of scope or jobs failed. Therefore reporting packages must state **run status, expected asset count, scanned count, and excluded objects**.

### 15.4. Responsibilities in the Process

| Role | Responsibility |
|---|---|
| **Dataset / resource owner** | Classify data, define access needs, retention, and impact levels |
| **Cloud / platform team** | Organization-level policies, identities, guardrails, inventory, recoverability, and remediation coordination |
| **Developer / DevOps** | IaC, app permissions, signed URLs, CI testing, and drift reconciliation |
| **Security Assurance / AppSec** | Control mapping, evidence definitions, critical finding reviews, limitation assessment |
| **Risk owner** | Approve exceptions and residual risk within authority |
| **Audit / compliance** | Verify traceability and satisfaction of agreed requirements |

Storage changes affecting applications require review with the service owner. For example, automatically blocking all public access could break an intentionally public static website; automatically tightening KMS permissions could stop an app from decrypting data. **Auto-remediation** suits only pre-impact-assessed cases with strict bounds and rollback plans.

## 16. Measuring Storage Assurance Program Quality

A strong program measures **what has been verified and handling speed**, not just alert counts.

| Metric | Suggested definition | Interpretation conditions |
|---|---|---|
| **Inventory coverage** | Inspected in-scope resources / expected resources | Base inventory itself may be incomplete |
| **Control coverage** | (Asset, applicable control) pairs with valid outcomes / total required pairs | Distinguish not applicable from untested |
| **Verified pass rate** | PASS pairs / successfully evaluated pairs | Never put scanner errors into the PASS denominator |
| **External exposure findings** | Internal data assets with verified unauthorized access paths | Separate confirmed from potential findings |
| **Recoverability** | Restore drills meeting RPO/RTO / executed drills | Record scenario and test data volume |
| **Mean / median time to remediate** | Time from finding confirmation to passing retest | Segment by severity and data type |
| **Exception hygiene** | Exceptions with owners, expirations, and timely reviews | Exceptions do not equate to passing controls |
| **Evidence completeness** | Percentage of findings with asset, policy, timestamp, test, decision, and retest | Technical quality still requires review |
| **Coverage gaps & inconclusive** | Resources/tests lacking conclusions due to missing conditions | Never force into PASS to polish tables |

### 16.1. Calculation Example

Suppose **50 buckets are in assurance scope**. Checks hold read permissions and complete assessment on 44 buckets; 4 buckets lack inspection permissions, and 2 buckets were not properly onboarded to inventory.

\[
\text{Inventory coverage}=\frac{44}{50}\times 100\%=88\%
\]

Across the 44 evaluated buckets, 39 pass control `STO-PUBLIC-02`, 3 have confirmed violations, and 2 await triage. You can report **39 PASS, 3 FAIL, 2 INCONCLUSIVE across 44 inspected**. Never call 39/44 final compliance while findings remain unresolved, and certainly never count the 6 uninspected buckets as PASS.

An honest statement:

> "Across the listed assets, 44/50 buckets were inspected (88%). For the public exposure control, 39 PASS, 3 confirmed violations, and 2 inconclusive; 6 buckets lack evidence due to permission/inventory issues."

Count-based KPIs are useful only when preserving scope, timestamps, policy revisions, and reasons for unassessed items.

## 17. Practical Exercise: Assessing an Internal Cloud Storage Repository

**Context:** a development team deploys object storage to hold contracts in a test system. Three test identities exist: `APP_A` is permitted to read/write A's documents, `APP_B` must not read A's data, and `ANONYMOUS` must have no access. The team provides inventory, current configs, security baseline, canary fixtures, and log query rights within an authorized environment.

### 17.1. Tasks

1. **Classify data:** select data class, owner, and top protection requirements; explain why this data differs from static website assets.
2. **Design two controls:** one for effective access (`STO-ACCESS-01`), one for recovery (`STO-RESILIENCE-05`); write testable PASS conditions.
3. **Collect configurations:** check identity/resource policies, public access, encryption/keys, versioning, retention, logging, and backup/replication per asset.
4. **Build actor/action matrix:** test `APP_A` reads canary, while `APP_B` and anonymous cannot; if allowed, add list/write tests on fixtures.
5. **Reconcile behavior:** log expected vs actual, token/session state, timestamps, and log sources, distinguishing permission errors from missing objects.
6. **Verify integrity and recovery:** simulate overwrite/delete in the lab, test version restore or backup restore per policy, and record RPO/RTO if scripted.
7. **Triage:** conclude PASS/TP/FP/inconclusive per control; if violations occur, assess impact and propose remediation.
8. **Save evidence package:** manifest with asset, policy revision, test IDs, redacted artifacts, owner, ticket, and conclusion limitations.
9. **Propose monitoring:** create at least one drift detection condition for public permissions or key/lifecycle settings.
10. **Retest:** state how to verify post-fix that unauthorized actors are blocked while legitimate functionality and backups keep working.

### 17.2. Worksheet Template

```markdown
# Cloud Storage Assurance Worksheet

Dataset / asset / owner:
Data classification and risk:
Authorized account, region, resource ID:
IaC / policy revision:
Control ID and expected condition:

Identity and resource access rules:
Encryption and KMS controls:
Retention, versioning, backup, restore:
Logging and monitoring coverage:
Actual cloud configuration snapshot time:

Positive control (actor, action, object, result):
Negative control (actor, action, object, result):
Behavior and log evidence refs:
Known limitations and untested access paths:

Finding classification and rationale:
Risk assessment / affected data:
Owner, reviewer and decision:
Remediation / rollback:
Retest result or acceptance criteria:
Evidence package location and redaction notes:
```

**Pass criteria:** clearly demonstrates **dataset → security requirement → control → observed configuration → behavioral test → evidence → decision → retest**; states untested access paths without confusing scanner errors for PASS; includes recovery tests or RPO/RTO measurement plans; excludes secrets and real data from shared reports.

### 17.3. Self-Check Questions

| Observation | Reasonable conclusion |
|---|---|
| Bucket enables encryption at rest, yet an unauthorized user can read files | Access control issue; encryption does not eliminate the finding |
| Signed URL expires after a short time, yet was logged publicly while valid | Capability leakage risk; inspect permissions, TTL, and logs |
| Policy scan PASSES yet live resource differs from IaC | Configuration drift investigation required |
| Cannot call inspection API due to missing permissions | Inconclusive/coverage gap; never mark control PASS |
| Backup job succeeds yet no restore test was run | Recovery requirement not yet proven met |
| Actor B receives 404 because canary does not exist; actor A also receives 404 | No valid control benchmark to conclude on authorization |
| Object versioning enabled, yet over-privileged actor can delete all versions | Add delete/backup/immutability controls per risk |
| All test objects are private yet CDN still serves unauthorized data | Intermediate path remains risky; test end-to-end |

## 18. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating "managed" storage as fully secured | Overlooks IAM, data lifecycle, and app permissions | Define shared responsibility per service |
| Checking only bucket-level public block | Misses identity policies, access points, or intermediate apps | Assess effective access and sharing paths |
| Failing to distinguish public datasets from internal data | False alerts, arbitrary suppressions | Assign classification and baselines per asset |
| Encryption enabled means data cannot leak | Over-privileged principals still read via APIs | Check IAM, KMS, key policies, and behavior |
| Putting signed URLs in logs/tickets | Exposes valid bearer capabilities | Redact, enforce sensible TTL, review issuance and revocation |
| Having replication means no backups needed | Deletions/corruption can sync to replicas | Set recovery goals and test independent restores |
| Having versioning prevents all data loss | Over-privileged principals can delete versions or keys | Restrict permissions, retention, independent backups |
| Enabling audit logs without viewing events | Log pipeline or data events may be missing | Send test events and verify storage |
| IaC scan success means cloud is compliant | Console/API can still alter runtime | Collect observed state and monitor drift |
| Recording 0 findings on an AccessDenied scan | Masks coverage gaps | Separate incomplete runs from security PASS |
| Creating indefinite public-access exceptions | Prolonged data exposure risk | Narrow exceptions, owner, expiry, review triggers |
| Sharing reports with credentials, real files, or sensitive key IDs | Creates new risk from the evidence itself | Use canaries and redacted artifacts |
| Concluding production storage is safe from staging tests | Misses differences in policies, keys, regions, networks | Record limitations and verify right environment |
| Counting PASS buckets without listing uninspected counts | Misrepresents coverage | Report denominator, untested, and inconclusive simultaneously |

## 19. Summary

**Cloud Storage Assurance** is the process of proving that data stored in the cloud is protected **as required** across its entire lifecycle: creation, transfer, access, replication, storage, recovery, and deletion. You must jointly assess **identity/resource access**, effective sharing paths, encryption/KMS, integrity/immutability, backup/DR, retention, audit logging, and related governance layers.

A meaningful check connects **risk → data and owner → security requirement/control → observed cloud state → controlled tests → evidence → decision → remediation → retest**. Evidence must clearly state asset, actor, action, timestamp, revision, environment, and untested portions. Continuous programs combine IaC, CI, runtime checks, and drift detection so assurance conclusions hold not only during one scan, but remain **monitored, re-verified, and improved** across development and operations.
