# Configuration Review, Evidence Preservation, and Compliance Alignment

> **Chapter:** Data and Secrets Protection  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Designing and operating applications on Alibaba Cloud across accounts, RAM, VPC, ECS, OSS, databases, containers, serverless, and event integration. Examples use a Java/Spring Boot application running on Container Service for Kubernetes (ACK), storing orders in ApsaraDB RDS, invoices in OSS, and using KMS/Secrets Manager to protect secrets.

## 1. The Problem: Declared Configuration May Not Be What Is Running

A development team believes the OSS bucket storing invoices is private because Terraform/ROS declares it so. However, an administrator just edited the bucket policy directly in the console, or one specific object carries public read permissions. Similarly, an application DB account is documented as read-only, yet the credential running inside the Pod actually uses an account with schema-altering privileges.

During a security audit or compliance assessment, saying **"we configured it securely"** is not enough. Reviewers need to know:

1. **Which requirements** apply to this data, service, and environment?
2. **Which controls** were designed to satisfy those requirements?
3. **Which actual configurations** were inspected, in which account, region, resource, and at what timestamp?
4. **What evidence** proves the control is genuinely operating?
5. **Who verified it**, what deviations were found, how were they remediated, and what did the retest show?
6. **Who is accountable** if a control fails or has an approved exception?

The lesson **"Configuration Review, Evidence Preservation, and Compliance Alignment"** helps establish a repeatable, auditable review workflow. Within the **CLOUD_PROVIDERS_ALIBABA** module, scope covers Alibaba Cloud infrastructure and applications; examples emphasize data access permissions, encryption, secrets, networking, backups, auditing, and managed cloud services.

After this lesson, you can:

- Organize reviews around **asset → data → requirement → control → test → evidence → conclusion**.
- Detect discrepancies between desired IaC config and live runtime state on Alibaba Cloud.
- Build a requirement–control–evidence matrix across RAM, KMS, OSS, RDS, ACK, and logs/audits.
- Store evidence with proper metadata, integrity, restricted read access, and retention.
- Distinguish **compliant with a single rule**, **passing a control**, and **satisfying full compliance obligations**.
- Handle drift, findings, exceptions, retesting, and re-evaluation after changes.

## 2. Concepts That Must Be Distinguished

| Concept | Meaning | Example |
|---|---|---|
| **Requirement** | Obligation from policy, contract, standard, or applicable regulation | Invoices containing personal data must have restricted access |
| **Control** | Administrative/technical safeguard chosen to satisfy a requirement | Private OSS, RAM least privilege, signed URL ownership check |
| **Configuration** | Current settings of a resource or application | Block Public Access, bucket policy, KMS key, RDS allowlist |
| **Test / Assessment** | Check with pass/fail criteria | Attempting user B downloading user A's invoice must be denied |
| **Evidence** | Data proving the test within a given scope and timestamp | Redacted config JSON, test results, audit logs |
| **Finding** | Deviation from a control or requirement | DB account holds unnecessary DDL privileges |
| **Exception** | Authorized, scoped, time-bound risk acceptance | Temporarily waiving extra encryption on non-sensitive data per policy |
| **Remediation** | Action fixing a finding | Narrow RAM policy, move secret into KMS |
| **Retest** | Re-evaluation after remediation | Inspect live policy and test denied operation again |
| **Attestation** | Accountable owner's sign-off on what was assessed | System owner signs off on evidence pack and residual risks |

**Crucial distinction:** a Cloud Config rule showing **COMPLIANT** indicates only that the resource satisfied that rule's logic at evaluation time. It does not prove the API lacks cross-tenant access bugs, secrets never leaked, or the entire system complies with ISO 27001, PCI DSS, or statutory law.

One control may require **multiple pieces of evidence**: a private bucket is one piece; the service issuing invoice download URLs must still verify user permissions. One piece of evidence may support **multiple requirements**, but must never be reused carelessly if scope or recency no longer applies.

## 3. Sample Architecture and Review Boundaries

Assume the system follows this flow:

~~~mermaid
flowchart LR
    U["Customer"] -->|"HTTPS"| ALB["ALB / Ingress"]
    ALB --> APP["ACK: Java checkout-api"]
    APP -->|"TLS + DB account"| RDS[("Orders RDS")]
    APP -->|"STS / RAM role"| OSS[("Private OSS invoices")]
    APP -->|"Scoped permissions"| KMS["KMS / Secrets Manager"]
    CI["CI/CD + ACR"] --> APP
    AUD["ActionTrail + Cloud Config"] --> EV["SLS/OSS Evidence Store"]
    APP --> LOG["SLS application logs"]
    REV["Reviewer"] -->|"Read-only, audit"| EV
~~~

Minimum scoping table:

| Asset | Data | Environment | Owner | Impact Level |
|---|---|---|---|---|
| `checkout-api` | Order identifiers and statuses | ACK production | Checkout team | High |
| `invoice-bucket` | Invoices, potentially containing personal data | OSS production | Billing team | Very High |
| `orders-db` | Orders and customer data | RDS production | DBA/Data owner | Very High |
| `service role` | Data and secret access rights | RAM/ACK production | Platform team | High |
| `app-secret` | Credentials or API keys to protect | KMS/Secrets Manager | Security/Platform | High |
| `audit project` | Change history and logs for investigations | ActionTrail/SLS | Security Operations | High |
| `pipeline` | Build/deploy and config-edit permissions | CI/CD, ACR | DevOps | High |

Assessment scope must record **Alibaba Cloud account**, **region**, **VPC**, **cluster/namespace**, **resource ID**, **deployment version/image digest**, **data owner**, and timeframe. Every relevant account/subaccount and region must be listed; resources in secondary regions or disaster recovery environments are not implicitly in scope unless declared.

### 3.1. Classifying Data Before Selecting Controls

Illustrative internal classification model:

- **Public:** intentionally public data, formally approved.
- **Internal:** configs, operational docs, and employee-facing data, not intended for the Internet.
- **Confidential:** user identities, contracts, invoices, phone numbers, transaction data.
- **Restricted:** secrets, private keys, encryption keys, data subject to strict legal/business mandates.

Each organization defines classification tiers per policy. A bucket "containing no PII" is not automatically allowed to be public: business sensitivity, inference risk, metadata, ownership, and contractual terms still apply.

### 3.2. Data Lifecycle That Must Be Reviewed

~~~mermaid
flowchart LR
    C["Collection"] --> T["Transit"]
    T --> S["Storage"]
    S --> P["Processing / sharing"]
    P --> A["Long-term retention"]
    A --> D["Deletion / expiration"]
    S --> B["Backup / DR"]
    B --> X["Controlled recovery"]
    X --> S
~~~

Reviewing only encryption at rest misses many gaps: data copies in logs, webhook payloads, overdue backups, test environments holding production data, or former employees retaining access.

## 4. Repeatable Eight-Step Review Workflow

~~~mermaid
flowchart TD
    A["1. Define scope and requirements"] --> B["2. Build control catalog and owners"]
    B --> C["3. Gather baseline / desired state"]
    C --> D["4. Collect actual state via read-only access"]
    D --> E["5. Test and collect evidence"]
    E --> F{"Control passed?"}
    F -- "No / missing data" --> G["6. Log finding and remediate"]
    G --> E
    F -- "Yes" --> H["7. Map to requirements, review evidence"]
    H --> I["8. Approve and monitor drift"]
    I --> D
~~~

**Step 1 – Scope and obligation sources:** identify systems, data types, regions, data owners, release versions, and applicable requirements. Never assume a single international standard applies identically to every product.

**Step 2 – Control catalog:** link each requirement to a control ID, objective, asset, test method, cadence, owner, and pass/fail criteria.

**Step 3 – Baseline:** gather IaC, standard policies, approved architectures, and planned changes. This describes "intent", not evidence of live state.

**Step 4 – Actual state:** inspect live settings from Alibaba Cloud APIs/consoles, Kubernetes APIs, DB systems, or authoritative telemetry. Use read-only accounts wherever possible.

**Step 5 – Evidence capture:** store results with UTC timestamps, resource identities, tool/version, collector identity, method, conclusion, and checksum. Behavioral controls require negative tests or runtime checks, not merely settings screenshots.

**Step 6 – Remediation:** log finding, impact, owner, priority, ticket, fix plan, due date, and retest. Never silently fix settings mid-assessment without recording the deviation.

**Step 7 – Mapping and review:** assess whether evidence genuinely proves the requirement for the right scope, recency, and completeness. Distinguish PASS, FAIL, NEEDS_REVIEW, and NOT_APPLICABLE.

**Step 8 – Decision and continuous monitoring:** accountable owners sign off within scope while establishing periodic or change-driven re-evaluations. A PASS yesterday does not guarantee PASS today.

## 5. Building a Requirement–Control–Test–Evidence Matrix

Below are sample internal controls; illustrative IDs are created for this lesson and are not mandatory Alibaba Cloud standard IDs.

| Control ID | Control Requirement | Resource | Test | Evidence |
|---|---|---|---|---|
| DP-01 | Sensitive data not public | OSS invoice bucket | Block Public Access, ACL/policy, test anonymous access | Policy snapshot + negative test |
| DP-02 | Access by owner only | Invoice API | User A/B tests, tenant authorization | Integration/security test results |
| DP-03 | Data encrypted at rest | OSS/RDS | Inspect encryption settings and key mappings | Config export + key metadata |
| DP-04 | Transit protected | ALB/API/DB | TLS listener, client config, TLS handshake test | Listener settings + handshake test |
| DP-05 | Workload least privilege | RAM/ACK | Effective permissions + negative permission tests | Policy snapshot + denial logs |
| DP-06 | Secrets absent from source/images | CI/CD, ACK, KMS | Secret scans, workload config, rotation test | Scan report + secret reference |
| DP-07 | Admin actions audited | ActionTrail/SLS | Inspect trail, delivery, and test event | Trail config + log event ID |
| DP-08 | Data recoverable | RDS/OSS | Backup policy and restore drill | Restore report, measured RPO/RTO |
| DP-09 | Retention/deletion controlled | RDS/OSS/SLS/backups | Compare policy vs. data lifecycle | Lifecycle config + deletion record/test |
| DP-10 | Configuration drift detected | Cloud Config/alerts | Rule coverage and test drift event | Rule state, evaluation, alert test |

### 5.1. One Finding Does Not Equal One Standard Violation

Suppose DP-01 FAILS because an invoice bucket is public. That shows an access control broke and data exposure may have occurred. Reviewers must identify the **exact obligation**, affected data scope, timeframe, and access paths before concluding on contractual or legal compliance. A cloud configuration finding alone does not determine whether actual exfiltration occurred; investigate logs and impact.

### 5.2. Checking Coverage Completeness

If a program requires protecting data **at rest, in transit, and at deletion**, encryption, TLS, and lifecycle each need corresponding evidence. Never present one screenshot of KMS encryption settings and claim data deletion or access controls are satisfied.

One requirement may span multiple teams: data owners define retention, platform implements lifecycles, security monitors alerts, and engineering handles copies in apps and logs.

## 6. Auditing Account Configuration, RAM, and Effective Permissions

### 6.1. Which Identities Hold Access?

Inventory must include RAM users, roles, trust policies, workload identities, ACK ServiceAccounts, CI/CD identities, and resource-level grants. Reading policy names alone is insufficient because effective permissions combine multiple policies, trust relationships, conditions, and resource policies.

Key questions:

- Do admins use MFA/SSO per policy and avoid using the root/primary account for daily work?
- Are there unnecessary long-lived AccessKeys or ownerless credentials?
- Can applications reading OSS/RDS modify bucket policies, delete KMS keys, or create RAM users?
- Can CI/CD modify ActionTrail, edit Cloud Config rules, or delete logs using routine deploy permissions?
- Do trust policies allow out-of-scope principals to assume roles?
- Are permissions scoped by resource ARN, prefix/object, conditions, and environment?

### 6.2. Prefer Temporary Credentials Where Supported

On ECS, use instance RAM roles; on ACK, use cluster-supported workload identity/role mechanisms such as RRSA in supported configurations. Depending on service integration, apps obtain temporary STS credentials via SDK providers rather than hardcoding AccessKeys in images.

**Never equate** RAM roles with Kubernetes RBAC. RAM governs Alibaba Cloud resource API permissions; Kubernetes RBAC governs Kubernetes API actions. A Pod might be denied reading Kubernetes Secrets yet still hold overly broad OSS rights via RAM, or vice versa.

### 6.3. Negative Permission Testing

Using a test identity representing `checkout-api`:

1. Read from the authorized invoice prefix → **allowed**.
2. Read objects of another tenant/app → **denied**, when policy isolates them.
3. Update bucket policy → **denied**.
4. List/delete out-of-scope KMS keys → **denied**.
5. Verify test logs and artifacts contain no credentials.

Run tests in an authorized environment on test resources—never verify denial by issuing destructive commands against production data. When checking read-only permissions, avoid real destructive calls; use policy simulation or safe test resources per organizational policy.

## 7. Auditing OSS and Data Access Paths

### 7.1. Do Not Inspect Only a Single "Private" Flag

For the invoice bucket, check:

- **Block Public Access** across supported scopes and actual bucket state.
- Bucket policies, bucket/object ACLs, access point policies, or related authorization rules.
- Which RAM users/roles hold GetObject, PutObject, DeleteObject, ListObjects, and policy-edit rights.
- Whether the app validates ownership/tenant before issuing signed URLs.
- Whether OSS access paths (Internet, VPC endpoint, or internal channels) match design.
- Server-side encryption (e.g., SSE-KMS where required), key permissions, and rotation plans.
- Bucket versioning, retention, lifecycles, cross-region replication, and backups if required.
- Access logs/audits verifying who accessed data or changed configs.

**Commonly missed gap:** a private bucket does not stop an API bug from issuing signed URLs to unauthorized users. Controls require both storage policy checks and application negative testing.

### 7.2. Cross-User Test Pattern

~~~text
Test data:
  userA owns invoice-A
  userB owns invoice-B

Scenario 1: userA requests invoice-A
  Expected: returns valid data/URL within designed lifetime

Scenario 2: userB requests invoice-A
  Expected: safe 403 or 404, no access URL issued for invoice-A

Scenario 3: unauthenticated request
  Expected: denied, zero sensitive data returned

Scenario 4: expired URL
  Expected: no longer grants valid access
~~~

Store test results, **test** resource IDs, status codes, and timestamps. Never put real customer invoices into evidence packs.

### 7.3. Reporting DP-01 Across Both Layers

A complete report includes:

- **Storage-level:** policy/ACL/private/public access controls → PASS/FAIL.
- **Application-level:** ownership checks, URL issuance, token/expiry → PASS/FAIL.
- **Residual risk:** if either layer has issues, document impact and mitigations.
- **Time and scope:** bucket ID, region, release version, tester, and timestamp.

Conclusions cannot simply read "OSS encrypted: YES"; encryption and authorization are distinct controls.

## 8. Reviewing RDS, Encryption, Backups, and Data Copies

### 8.1. RDS Access and Safeguards

For the orders instance, verify:

| Control | Verification Method | Notes |
|---|---|---|
| Not unintentionally exposed | Endpoints, allowlists/security access, VPC routes | Private endpoints do not automatically eliminate lateral movement risk |
| DB least privilege | Users/grants and schema permissions | Apps must not use root/admin for CRUD |
| TLS in transit | Client config and certificate validation | Never disable TLS verification for convenience |
| Encryption at rest | Encryption status and key mapping | Mechanics, editions, and key permissions vary by service |
| Credential management | KMS/Secrets Manager, rotation, owner | Secrets absent from source, logs, and images |
| Backup retention | Backup policy, retention, scope | Having backups does not prove restorability |
| Restore capability | Restore drill into isolated target | Measure RPO/RTO and verify data |
| Audit logging | Event types, retention, viewers | Do not assume all SQL statements are logged by default |

Backups and deletions must align with data retention policies across snapshots, replicas, and DR. Deleting a primary record does not immediately purge all backups; confirm timelines and mechanics based on service capabilities and applicable rules.

### 8.2. Credible Restore Evidence

Restore evidence is more than a screenshot saying "Backup successful". It requires:

- Restore job ID, backup source, backup timestamp, target instance type.
- Start/end timestamps; **measured actual RTO**.
- Latest recovered data point relative to target; **measured actual RPO**.
- Integrity checks: row counts, checksums, or business reconciliation on test data.
- Network/access settings of the restored instance and safe lab teardown.
- Limitations: testing one restore type does not prove every DR scenario works.

Never restore over a live production DB to test. Use an isolated test instance/environment with authorized data.

## 9. Reviewing KMS, Secrets, and Credential Lifecycles

### 9.1. Inspecting Secrets from Origin to Usage

A secret may surface in CI/CD variables, KMS Secrets Manager, Kubernetes Secrets, Pod env vars, JVM heaps, application logs, heap dumps, backups, or developer laptops. Reviews must trace the entire lifecycle:

~~~mermaid
flowchart LR
    H["Create secret"] --> K["Store in KMS/Secrets Manager"]
    K --> R["Grant RAM / identity"]
    R --> W["Workload fetches secret"]
    W --> U["Short-lived use in app"]
    K --> ROT["Rotation / revocation"]
    W --> A["Redacted logs/audits"]
    ROT --> V["Verify new credential use"]
~~~

Key checklist:

1. Secret has an owner, stated purpose, and rotation schedule/criteria.
2. Read/decrypt/rotate permissions are separated by need; key admins do not automatically read all data.
3. Secrets do not appear in Git, image layers, CI logs, shell history, or app exceptions.
4. Workloads fetch credentials via proper identities and permissions can be revoked.
5. Rotation completes within SLO downtime budgets; rollback was tested in a lab.
6. Upon compromise, credentials can be invalidated/revoked and usage history audited.
7. Backups of secrets or key material follow recovery accountability.

**Kubernetes Secrets** have dedicated storage semantics yet do not automatically equal an encrypted secrets manager. Verify Kubernetes RBAC, cluster encryption at rest, node permissions, and sync workflows if using CSI/External Secrets.

### 9.2. Safe Rotation Testing

~~~text
Pre-test:
  App uses secret version N, health and business flows green

Lab execution:
  1. Create secret version N+1 per procedure
  2. Authorize workload to read new version
  3. Update/reload app and verify connectivity
  4. Revoke version N after transition window
  5. Prove old credential no longer works
  6. Verify logs contain neither N nor N+1 values

Evidence:
  secret metadata (no values), change ID, test results,
  audit events, and UTC timestamps
~~~

Never capture screenshots of plaintext secret fields or attach key export files to compliance records.

## 10. Reviewing ACK, Networking, and Secondary Data Copies

Data can leak via networking or workload permissions even when OSS/RDS are locked down:

- ACK: namespaces/RBAC, ServiceAccounts, token mounts, Pod securityContexts, secret mounts, node permissions, NetworkPolicies.
- VPC: Security Groups, routes, egress/NAT, public IPs, cross-VPC links, DB access paths.
- ALB/Ingress: TLS certs, routing, headers, rate limiting/WAF if needed, origin ports not over-exposed.
- ECS: SSH/RDP, instance roles, local disk files, logs, snapshots.
- Serverless/Function Compute: execution roles, env secrets, trigger permissions, log contents.
- Messaging: topic/queue ACLs, DLQs, retention, sensitive payloads, subscriber rights.
- Observability: SLS logs, traces, and metrics free of secrets, raw tokens, or excessive sensitive emails/IDs.

### 10.1. Read-Only Kubernetes Inspection

The following commands **inspect resources in an authorized namespace** without modifying the cluster:

~~~bash
kubectl config current-context
kubectl -n production get deployments
kubectl -n production get serviceaccounts
kubectl -n production get roles,rolebindings
kubectl -n production get networkpolicies
kubectl -n production get pods -o wide
kubectl -n production auth can-i get secrets --as=system:serviceaccount:production:checkout-api
~~~

The last line queries effective ServiceAccount permissions, though `--as` impersonation requires impersonate privileges from the caller; a **Forbidden** error may simply mean the reviewer lacks impersonation rights rather than proving what the ServiceAccount can or cannot do. In that case, ask an authorized admin to run equivalent checks.

**Never export Kubernetes Secrets via `get secret -o yaml` into shared evidence.** Even though `data` fields are Base64-encoded, they decode trivially. For deployment YAML, redact inline env vars/args if they contain secrets.

### 10.2. Behavioral Policy Testing

A declared "deny-all" NetworkPolicy is not guaranteed enforced if the CNI/cluster lacks expected policy support. Where appropriate, use an authorized test Pod to verify:

- Checkout Pods reach required RDS/OSS/services.
- Non-allowlisted Pods cannot reach sensitive internal endpoints.
- Out-of-scope external egress is blocked per policy.
- Policies do not break DNS, health probes, metrics, or core services.

Test records must capture **source, destination, namespace, timestamp, expected/actual**, while avoiding tests that disrupt production networking.

## 11. Using Alibaba Cloud Services to Collect Evidence

### 11.1. Cloud Config: Configuration Evaluation

**Alibaba Cloud Cloud Config** discovers resources, tracks changes, and evaluates supported or custom rules. It supports systematic checks and drift detection.

Store at minimum:

- Rule ID/version and evaluation logic or reference.
- Resource ID/type/region/account and evaluation timestamp.
- Status: COMPLIANT, NON_COMPLIANT, NOT_APPLICABLE, or rule-returned status.
- Remediation details and post-fix re-evaluation.
- Coverage: which resources **were not evaluated by rules**, plus missing accounts/regions.
- Access controls and export provenance from authoritative sources.

**Never treat NOT_APPLICABLE as PASS.** If a sensitive bucket was skipped because of resource type or scope mismatch, fix coverage instead of claiming compliance.

### 11.2. ActionTrail: Operation History

**ActionTrail** tracks Alibaba Cloud control-plane events across supported services and event types, with trails delivering to stores like SLS/OSS. For evidentiary use, verify:

- Trails are enabled across the right accounts, regions, and event categories.
- Target investigative event types are actually recorded; never assume all object reads/SQL/data-plane actions appear by default.
- Events deliver to stores with restricted read/write rights and proper retention.
- Who can stop trails, alter retention, modify policies, or delete logs.
- Ingestion lag, searchability, and any missing-event gaps.

For example, when an IAM policy changes: ActionTrail identifies actor, action, timestamp, resource, and request ID; Cloud Config evaluates whether the new configuration violates rules. Both complement rather than replace each other.

### 11.3. Security Center: Scoped Findings

**Security Center** adds vulnerability, baseline, and workload protection signals per enabled tier. Scan reports must include **asset ID, timestamp, version, and coverage**. Zero reported vulnerabilities does not prove app code lacks BOLA/IDOR bugs or that OSS permissions are designed properly.

### 11.4. SLS: Preserving Logs and Reports

**Simple Log Service (SLS)** commonly collects, indexes, and analyzes logs and can host audit/evidence datasets depending on architecture. When using SLS or OSS as an evidence store:

- Provision projects/logstores/buckets with clear owners, regions, and retention policies.
- Separate writer, reader, and reviewer roles; prevent one account from both altering/deleting evidence and approving results.
- Define needed indexes and queries while minimizing indexing sensitive data/PII.
- Consider retention, legal hold/WORM, or immutability safeguards **if supported by the service and applicable policy**.
- Monitor missing events, collector failures, pipeline backlogs, or logging config changes.
- Redact restricted fields before exporting copies for external audits.

### 11.5. Do Not Rely Solely on Screenshots

UI screenshots help reviewers scan quickly, yet prove exact resource attributes and logic poorly compared to JSON exports or API responses. Combine **redacted machine-readable exports**, **test results**, **links to authoritative consoles**, **verification metadata**, and illustrative screenshots only when truly helpful.

## 12. Storing Evidence Verifiably Without Data Leakage

### 12.1. Minimum Metadata for an Evidence Record

A record can use fields such as:

| Field | Meaning |
|---|---|
| `evidenceId` | Unique identifier for the evidence item |
| `controlId/requirementId` | Supported control and requirement |
| `sourceSystem` | Cloud Config, ActionTrail, OSS API, RDS API, test tool... |
| `accountIdAlias/region` | Account and region using share-safe aliases |
| `resourceIdAlias` | Audited resource, pseudonymized if needed |
| `collectedAtUtc` | Collection timestamp, UTC |
| `collectorIdentity` | Person or service principal performing collection |
| `method/toolVersion` | Collection method and tool version |
| `expected/actual` | Expected condition and observed reality |
| `status` | PASS, FAIL, NEEDS_REVIEW, NOT_APPLICABLE |
| `contentHash` | SHA-256 of the evidence artifact **post-redaction** |
| `storageLocation` | Controlled evidence vault path |
| `expiry/nextReview` | When evidence requires re-evaluation |
| `reviewer/approval` | Independent reviewer and sign-off |

Sample YAML using **dummy data only** describing evidence metadata:

~~~yaml
evidenceId: EVD-OSS-20261129-0007
controlId: DP-01
requirementIds:
  - REQ-DATA-ACCESS-01
system: checkout-production
sourceSystem: OSS-configuration-and-negative-test
accountAlias: prod-account-A
region: ap-southeast-1
resourceAlias: invoice-bucket-prod
collectedAtUtc: "2026-11-29T06:30:00Z"
collector: security-review-readonly-role
method: export-config-plus-authorized-test
expected: private-bucket-and-cross-tenant-denied
actual: private-bucket-and-cross-tenant-denied
status: PASS
artifact:
  location: evidence://restricted/2026-11/DP-01/evidence.json
  sha256: "example-hash-replace-with-actual-sha256"
reviewer: security-reviewer
reviewedAtUtc: "2026-11-29T07:00:00Z"
nextReview: "2026-12-29"
notes: "Illustration only; no real customer data"
~~~

**Note:** the sha256 string and evidence URL above are placeholders; never submit them as real evidence. If auditors require pre-redaction originals, store originals in a separate higher-restriction vault; never hash a redacted file and claim it represents an unaltered original.

### 12.2. Collection, Redaction, and Sealing Sequence

1. Generate evidence ID and confirm scope/resources and collection authority.
2. Fetch data from authoritative sources using permitted APIs/consoles/tests.
3. Verify completeness, timestamps, versions, and presence of secrets/PII.
4. **Redact or pseudonymize** data bound for shared storage; store unredacted originals separately under strict controls only when genuinely necessary.
5. Compute SHA-256 of the finalized artifact and store the checksum in metadata.
6. Upload artifact to a write-once/restricted vault with appropriate retention/immutability.
7. Conduct independent review, record conclusions, and set re-evaluation deadlines.
8. Monitor resource-change events to detect when evidence becomes stale.

**A checksum is not a digital signature.** SHA-256 detects tampering only when compared against a trusted reference hash. For stronger provenance, use cryptographic signing, trusted timestamps, access auditing, and immutable storage per policy—designing signing-key management and verification too.

### 12.3. Evidence Store Access Separation

Separate at minimum:

- **Collector:** writes new artifacts without permission to edit or delete sealed items where supported.
- **Reviewer:** reads, reconciles, and logs review notes without editing original artifacts.
- **Risk approver:** approves exceptions/conclusions without altering evidence directly.
- **Storage admin:** administers infrastructure under audited workflows for sensitive actions.
- **Auditor:** read-only access within confirmed scope, timeframe, and purpose.

Never store tokens, RAM AccessKeys, DB passwords, private OSS file contents, private keys, or full personal data in evidence vaults under the excuse "more evidence is better". An evidence report containing secrets creates a brand-new incident.

## 13. Mapping to Compliance Requirements from Authoritative Sources

### 13.1. Identify Applicable Standards First

Sources may include:

- Enterprise information security and data classification policies.
- Customer commitments and specific contractual clauses.
- Adopted frameworks such as ISO/IEC 27001/27002, SOC 2 Trust Services Criteria, or PCI DSS **when in scope**.
- Personal data protection, cybersecurity, and data localization laws by country/region, data category, and organizational role.

**Never claim** a product "complies with GDPR/PCI DSS/Vietnamese law" merely because encryption is enabled or Alibaba Cloud holds certifications. Determining legal obligations, assessment scope, standard versions, and formal compliance verdicts belongs to legal, compliance, or accredited assessors.

### 13.2. Example Mapping Matrix

Requirement IDs below are **illustrative internal IDs**, not citations of clauses in any external standard:

| Requirement ID | Objective | Control | Evidence | Conclusion |
|---|---|---|---|---|
| REQ-DATA-ACCESS-01 | Only authorized subjects access invoices | DP-01, DP-02 | OSS policy + negative API tests | PASS if both pass |
| REQ-CRYPTO-01 | Sensitive data protected at rest and in transit | DP-03, DP-04 | KMS/OSS/RDS settings + TLS test | NEEDS_REVIEW if scope gaps |
| REQ-IDENTITY-01 | Credentials have owners and least privilege | DP-05, DP-06 | RAM policies, secret scans, rotation | PASS/FAIL |
| REQ-AUDIT-01 | High-impact actions are traceable | DP-07 | ActionTrail/SLS + delivery test | PASS if coverage sufficient |
| REQ-RESILIENCE-01 | Data recoverable to targets | DP-08 | Backup policy + restore report | FAIL if backup-only |
| REQ-RETENTION-01 | Data retained/purged per policy | DP-09 | Lifecycle, retention, deletion test | NEEDS_REVIEW if backups omitted |
| REQ-DRIFT-01 | Config drift detected and remediated | DP-10 | Cloud Config evaluations + alerts/tickets | PASS/FAIL |

One requirement can map to many controls (**one-to-many**), and one control can support many requirements (**many-to-many**). Evidence must prove the **objective** is met, not merely that a file exists.

### 13.3. Four Assessment Statuses

- **PASS:** scope, method, and evidence sufficiently confirm control effectiveness at evaluation time.
- **FAIL:** evidence shows criteria were not met.
- **NEEDS_REVIEW / UNKNOWN:** insufficient evidence, incomplete coverage, tool failure, or conflicting results.
- **NOT_APPLICABLE:** proven irrelevant to in-scope assets, confirmed by owner/reviewer.

Never fold UNKNOWN into PASS. For N/A, document the **specific rationale**—e.g., the resource handles none of the data covered by the control—alongside supporting proof.

### 13.4. Evidence Validity Windows

RAM permission evidence from Day 1 does not prove permissions remained identical on Day 29 if a policy changed. Depending on change velocity and sensitivity, establish:

- Evidence at **release gates** or new resource provisioning.
- **Periodic** assessments aligned to risk.
- **Event-driven** re-assessments when policies, keys, ACLs, topologies, app auth, or data change.
- Continuous compliance checks for near-real-time drift, paired with manual checks for business logic.

## 14. Automating with Policy-as-Code and CI/CD

Manual reviews miss changes and consume time. Automate verifiable checks:

1. **IaC scanning:** inspect Terraform/ROS/Helm pre-merge; block public resources outside allowlists or privileged workloads.
2. **Static validation:** catch overly broad RAM policies, Secrets in manifests/images, or disabled encryption.
3. **Runtime posture:** Cloud Config/Security Center evaluate live resource settings post-deploy.
4. **Functional security tests:** negative authorization, signed URL scope, TLS handshakes, rotation.
5. **Evidence pipeline:** snapshot redacted results, hash them, and push to an audited store.
6. **Drift detection:** compare current state against baselines and open findings/tickets.
7. **Approval workflow:** security/data owners review outputs before go/no-go sign-off.

Example pseudo-policy check (not native Cloud Config syntax):

~~~text
control: DP-01
scope: OSS buckets tagged data-classification=confidential

for each bucket in scope:
    if coverage_missing:
        status = NEEDS_REVIEW
    else if public_access_blocked
            and effective_anonymous_read_denied
            and effective_anonymous_write_denied:
        status = PASS
    else:
        status = FAIL

record: resource_id, account, region, evaluated_at,
        policy_version, test_method, status, evidence_reference
~~~

**Key insight:** a policy targeting only `data-classification=confidential` misses untagged buckets. Pair it with an **inventory/tag completeness** control, and never rely solely on self-assigned resource owner tags when making authorization decisions.

### 14.1. Post-Release Drift Detection

~~~mermaid
flowchart TD
    A["Baseline and control catalog"] --> B["Runtime evaluation"]
    B --> C{"Compliant?"}
    C -- "Yes" --> D["Store evaluation and next review"]
    C -- "No / Unknown" --> E["Finding + owner + severity"]
    E --> F["Verify change / impact"]
    F --> G["Remediate or time-bound exception"]
    G --> H["Retest and capture fresh evidence"]
    H --> B
    D --> I["Watch for config changes"]
    I --> B
~~~

Never auto-remediate via dangerous actions like deleting resources, locking out accounts en masse, or rewriting production policies without impact review. Automated remediation fits only vetted safe controls with clear scope and rollback paths.

## 15. Reviewing Evidence: Quality, Relevance, and Integrity

Good evidence answers:

| Criterion | Review Question |
|---|---|
| **Authenticity** | Which source produced it? Who collected it? Is there audit/signature/hash proof? |
| **Accuracy** | Did the tool read the right property/resource? Were behavioral tests run where needed? |
| **Completeness** | Does it cover every account, region, replica, bucket, user, and secret? |
| **Timeliness** | Is it current relative to the latest change? |
| **Relevance** | Does it directly prove the evaluated requirement? |
| **Integrity** | Has the artifact been altered since collection? |
| **Confidentiality** | Does it expose secrets/PII beyond viewer permissions? |
| **Repeatability** | Can the same test be rerun with the same scope? |
| **Traceability** | Links requirements, controls, resources, findings, retests, and approvals? |

### 15.1. Anti-Patterns to Avoid

- **Screenshots lacking resource IDs/timestamps:** cannot verify which account/region was captured.
- **Treating a Terraform plan as production evidence:** proves intent, not that apply ran without subsequent drift.
- **Using one PASS Cloud Config rule to represent the whole system:** misses other accounts, regions, data flows, and app controls.
- **Assuming clean scanner output means full compliance:** scanners detect only rules they support.
- **Evidence containing secrets:** turns the audit vault into a leak vector.
- **N/A without justification:** drops requirements silently out of scope.
- **No independent reviewer:** implementer signs off on their own changes without cross-checks.
- **Retesting on an old release:** does not prove the pending production release fixed the issue.
- **Checksums stored without trusted isolation:** insufficient to detect tampering.
- **Backups exist without restore tests:** proves storage, not recoverability.
- **Missing data during collector outages:** never infer zero bad events from blank logs.

### 15.2. Procedure When Evidence Is Insufficient

When results do not support a clear verdict:

1. Mark status **NEEDS_REVIEW**.
2. Specify missing items: resource, timeframe, data source, test, or permissions.
3. Assign an owner to supply supplemental evidence.
4. If direct verification is impossible, evaluate risk and state conclusion limits—never mark PASS by default.
5. If granting an exception, record approver, scope, and expiration date.
6. Once supplemental evidence arrives, re-evaluate the requirement and update records while preserving history.

## 16. Findings, Exceptions, and Conditional Decisions

### 16.1. Sample Finding

~~~yaml
findingId: FIN-2026-017
controlId: DP-05
resourceAlias: checkout-app-role
environment: production
observedAtUtc: "2026-11-29T08:10:00Z"
summary: "Workload role allows changing OSS bucket policy"
expected: "Only scoped GetObject/PutObject permission"
actual: "Policy also permits bucket policy modification"
severity: HIGH
evidenceIds:
  - EVD-RAM-20261129-0042
owner: platform-team
remediation: "Restrict policy, deploy, retest effective permissions"
dueDate: "YYYY-MM-DD"
status: OPEN
~~~

This uses dummy data. Real findings should cite authoritative sources and tests proving effective permissions, rather than reading policy text superficially while ignoring conditions, trust policies, and resource policies.

### 16.2. Risk Acceptance Does Not Replace Controls

If unable to fix pre-release, document:

- Risk and potential impact on data and users.
- Why immediate remediation is blocked and which **verified** compensating controls exist.
- Asset, account, region, and expiration date of the exception.
- Monitoring owner, deadline, and early-review triggers.
- Authorized approver per organizational policy.
- Remediation plan and closure verification evidence.

For severe exposures like public OSS buckets holding personal data or cross-tenant signed URL bugs, releases should normally be blocked until unauthorized access is closed and impact assessed. Final decisions follow legal rules, enterprise policy, and actual risk.

## 17. Hands-on Lab: Auditing `checkout-api` Data and Secrets

**Lab context:** Java/Spring Boot `checkout-api` runs on ACK with a test invoice bucket in OSS, test RDS data, workload identities, and KMS/Secrets Manager. Learners hold read-only inspection permissions plus test permissions on lab resources. Never use real customer data.

### Step 1 — Define Scope

Record account alias, region, VPC, ACK cluster, namespace, OSS bucket name/alias, RDS instance, workload RAM role, secret group, and app version.

### Step 2 — Classify Data

Mark invoices and orders Confidential; secrets Restricted. Trace data paths across ALB, API, RDS, OSS, backups, logs, and test environments.

### Step 3 — Choose Five Requirements to Prove

For example: access restriction, encryption at rest, TLS in transit, workload least privilege, backup/restore. Map them to DP-01..DP-08 and define expected/pass criteria.

### Step 4 — Collect Actual Configuration

Read OSS access controls, encryption metadata, RDS endpoints/grants/backup settings, RAM policies, and ACK workload identities. Use redacted outputs from consoles/APIs; save UTC timestamps and collector identity.

### Step 5 — Run Negative Tests

Test user A/B invoice access, anonymous OSS access, and workload permissions on authorized test resources. Record expected/actual outcomes and error codes without recording secret values.

### Step 6 — Audit Telemetry

Verify ActionTrail/trail delivery, Cloud Config rule coverage, and SLS log ingestion. Verify one test event is searchable with exact scope and zero sensitive content.

### Step 7 — Preserve Evidence

Assign evidence IDs, redact, compute SHA-256, attach metadata, store in a restricted vault path, and record review sign-off. Verify a downloaded evidence copy matches the hash stored in a trusted location.

### Step 8 — Log Finding and Retest

Simulate a bucket policy permitting anonymous reads. Log DP-01 FAIL, remediate on the lab resource via authorized workflow, and retest both policy and anonymous access before marking PASS. Keep both pre- and post-fix evidence.

### Step 9 — Map to Requirements

Build the requirement–control–evidence matrix marking PASS/FAIL/NEEDS_REVIEW/N/A. For a backup requirement, if you only have a backup config screenshot without a restore drill, mark recovery NEEDS_REVIEW or FAIL per policy rather than claiming completion.

### Step 10 — Compile Report

The report should state:

- Scope, timeframe, identities, and versions assessed.
- Catalog of requirements and controls.
- Per-test outcomes and evidence IDs.
- Findings, impacts, owners, deadlines, and any exceptions.
- Coverage gaps and next re-evaluation date.
- Qualified conclusions; never claim full compliance with an entire standard based on partial review.

### 17.1. Acceptance Criteria

The lab passes when:

1. Data flow diagram and asset inventory exist.
2. At least five controls have test methods and expected behaviors.
3. Evidence includes source, scope, timestamp, collector identity, and valid checksums.
4. Includes one negative data-access test, one least-privilege check, and one encryption-status evidence item.
5. Trail/audit delivery checked and missing-evidence gaps identified.
6. Includes at least one finding and before/after retesting.
7. Zero raw secrets, real invoices, or sensitive identifiers stored in the evidence pack.
8. Requirement–control–evidence matrix and final report cleanly distinguish PASS, FAIL, UNKNOWN, and N/A.

## 18. Self-Check Questions

1. Why is Terraform declaring a bucket private insufficient to prove the production bucket is private?
2. Does a Cloud Config rule returning COMPLIANT prove the whole application is compliant?
3. Why must both OSS bucket policies and the API issuing signed URLs be tested?
4. Which metadata must quality evidence carry so an auditor can verify time, scope, and provenance?
5. When a RAM policy uses conditions, why is checking action wildcards alone insufficient to determine effective permissions?
6. How do encryption at rest, encryption in transit, and data access permissions differ?
7. Why must a hash of a redacted file never be presented as the hash of the unredacted original?
8. If a rule targets only buckets tagged `Confidential`, what coverage gap do untagged buckets create?
9. Why must `NOT_APPLICABLE` always include an explicit rationale?
10. How do "having backups" and "being able to restore within RTO/RPO" differ?
11. What risks arise if an evidence store allows the collector to edit or delete both original artifacts and approval metadata?
12. When ActionTrail lacks records for an object read, can you conclude that read never happened?
13. Can a remediated finding not yet retested be marked PASS?
14. Why must compliance conclusions specify standard versions, scope, and limitations?
15. How should runtime configuration drift after approval day be handled?

## References

- [Alibaba Cloud Cloud Config](https://www.alibabacloud.com/help/en/cloud-config/): resource inventory, configuration evaluation, and compliance rules.
- [Alibaba Cloud ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/): activity tracking and trail delivery.
- [Alibaba Cloud Resource Access Management (RAM)](https://www.alibabacloud.com/help/en/ram/): principals, policies, roles, and access control.
- [Alibaba Cloud Key Management Service (KMS)](https://www.alibabacloud.com/help/en/kms/): key management, secrets, and authorization.
- [Alibaba Cloud Object Storage Service (OSS)](https://www.alibabacloud.com/help/en/oss/): bucket/object access control, encryption, and lifecycle.
- [Alibaba Cloud ApsaraDB RDS](https://www.alibabacloud.com/help/en/rds/): DB privileges, backups, encryption, and data operations.
- [Alibaba Cloud Simple Log Service (SLS)](https://www.alibabacloud.com/help/en/sls/): log collection, queries, retention, and audit data.
- [Alibaba Cloud Security Center](https://www.alibabacloud.com/help/en/security-center/): baselines and vulnerability signals.
- [Kubernetes Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/): auditing RBAC, Pod Security, secrets, and networking.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/): reference methodology for verifying application controls.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): security and privacy control catalog; map according to scope.
- [ISO/IEC 27001 overview](https://www.iso.org/standard/27001): information security management systems; does not substitute for formal audits/certification.
