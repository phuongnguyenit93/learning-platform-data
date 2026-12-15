# Automated Evidence Collection: Building a Continuous Chain of Evidence for Security Assurance

## 1. Learning Objectives

After this lesson, learners can:

- Explain **automated evidence collection** in **continuous security assurance**, distinguishing **collected data**, **qualified evidence**, **check results**, **control assessments**, and **assurance conclusions**.
- Translate a **security objective** into **requirements → controls → control instances → test assertions → evidence requirements** with clear verification scope.
- Design collection architectures from **cloud, IAM, Kubernetes, CI/CD, artifact registry, application, security logging, vulnerability management, backup/DR, and third parties** using appropriate collectors.
- Define **scope, population, time, provenance, access permissions, baseline version, data sources, and confidence levels** for each evidence record.
- Choose **scheduled pull, event-driven, pipeline-attached, API/webhook, or on-demand** models according to control characteristics and evidence validity windows.
- Distinguish **point-in-time snapshots** from **operating effectiveness over a period**; never use a current snapshot to claim the entire past period complied.
- Implement principles of **least privilege, data minimization, separation of duties, secret protection, integrity, retention, and audit trails** for the collection system.
- Detect blind spots: **collector failed, source lag, permission denied, missing accounts, schema drift, stale data, evidence lacking full scope coverage, false PASS**.
- Design rules for **freshness, evidence validity, data quality, triage, and reassessment** when systems or data sources change.
- Use **YAML templates, pseudocode, coverage SQL, test matrices, and case studies** to build a verifiable automated collection program.
- Express conclusions using **PASS/FAIL/UNKNOWN/NOT_TESTED/EXCEPTION** without equating a successful job run with the system meeting security requirements.

This lesson belongs to the **Continuous assurance** chapter of the `SECURITY_SECURITY_ASSURANCE` service, aiming to build an **evidence-based** way to evaluate whether a system meets security objectives, from risk analysis, requirements, and security controls to testing, auditing, and finding remediation. The assurance program must continue throughout development and operations, not only appear before audit day.

**Core message:** a system can automatically download millions of records and still fail to yield a trustworthy assurance conclusion if it **collects from the wrong source, wrong scope, wrong time, lacks verification logic, or fails to see uncollected portions**.

## 2. What Is Automated Evidence Collection?

**Automated evidence collection** is the process of using controlled tools and workflows to **identify, retrieve, record, normalize, validate, and store data capable of supporting an assertion about a security control** without humans downloading individual screenshots or manually copying configurations.

It may include:

- Querying IAM state and effective permissions in cloud accounts.
- Collecting traces that CI/CD ran security checks on the deployed artifact.
- Reconciling actual security settings in Kubernetes against the policy baseline.
- Collecting health and coverage of audit collectors from production clusters.
- Checking data recovery results and security gates in a DR drill.
- Collecting admin privilege review results and approver confirmations.
- Retrieving attestations or reports from vendors to the extent automatable.
- Recording change data to assess whether a control remains valid after deployment.

### 2.1. Automated Does Not Mean Self-Certifying

For example, a collector successfully downloads policies for 100 cloud storage buckets. That only proves **the collector retrieved policy records** if backed by appropriate evidence. To conclude "no bucket is public" still requires:
1. Identifying **the full in-scope bucket population**.
2. Understanding policy semantics and other public access paths.
3. Reconciling **effective access**, not just a single flag field.
4. Assessing collector permissions and health.
5. Checking collection time and subsequent config changes.
6. Handling unreadable buckets or missing data.
7. Storing results and evidence sources for each assertion.

**Collection success ≠ evidence sufficiency ≠ control PASS ≠ security objective achieved.**

### 2.2. Why Automate?

Manual collection fits certain evidence needing expert judgment, but for rapidly changing infrastructure it creates many problems:

- Snapshots can become stale immediately after export.
- Multiple cloud accounts, namespaces, and vendors make coverage inconsistent.
- Screenshot-based data is hard to reproduce and hard to diff.
- Audits ask about a three-month period when only a final-day snapshot exists.
- Collectors may inadvertently skip failing or inaccessible assets.
- Evidence is unlinked from running baselines and deployments.
- Changes/incidents break controls while assurance records still show PASS.

The goal of automation is to **close the gap between operational reality and assurance conclusions**, while remaining traceable and updated when contradicting evidence appears.

## 3. Distinguishing Evidence, Raw Data, Test Results, and Assurance Conclusions

One of the foundational errors in continuous assurance is treating all collected data as "evidence proving security."

| Component | Role | Example | Does Not Automatically Prove |
|---|---|---|---|
| **Raw observation** | Retrieved source data | IAM policy JSON at 10:00 | Effective permissions of every principal |
| **Evidence artifact** | Data with source, scope, time, and verifiability | IAM JSON + source ID + hash + collection metadata | That the control surely passes |
| **Assertion** | Checkable statement with expected criteria | "Service role has no admin privileges beyond baseline" | That it has been checked |
| **Test / evaluation** | Compare expected vs observed per method | Policy analysis + effective access check | That out-of-scope assets also comply |
| **Assessment** | PASS/FAIL/UNKNOWN conclusion for a control instance | IAM-01 PASS on account A at T | That the system is permanently secure |
| **Assurance claim** | Higher-level argument about a security objective | "Privileged access is properly restricted in production scope" | Automatically met from one passing subclaim |
| **Risk decision** | Action/risk acceptance per authority | Restrict rollout due to missing IAM coverage | Evidence that the control is met |

### 3.1. Typical Example

The automated system collects:

```json
{
  "resource_id": "storage-prod-01",
  "public_access_block": true,
  "observed_at": "2026-11-28T08:00:00Z"
}
```

This is an **illustrative** record. It is **insufficient** to conclude there is no public exposure if:
- Policies outside this flag permit another path.
- A CDN or public proxy sits in front.
- The snapshot comes from staging rather than production.
- The asset registry misses new buckets.
- The collection API returns stale data.
- A change after 08:00 overwrote the state.

If the requirement is **no public data paths**, additional tests/observations for relevant access paths are needed. If the requirement is merely **enabling a specific setting**, evidence still must match source, time, and scope.

## 4. Start from Security Objectives, Not from APIs

Every collector worth building must answer: **which statement does this evidence support?** Without assertions and usage decisions, data easily turns into an expensive log store serving no assurance purpose.

### 4.1. Traceability Chain

```mermaid
flowchart TD
    A["Business objective / risk scenario"] --> B["Security objective"]
    B --> C["Requirement / control baseline"]
    C --> D["Control instance on actual asset"]
    D --> E["Assertion and expected result"]
    E --> F["Test method + evidence specification"]
    F --> G["Collector and raw observations"]
    G --> H["Normalization + provenance + quality checks"]
    H --> I["Evaluated evidence / result"]
    I --> J["Assessment: PASS / FAIL / UNKNOWN"]
    J --> K["Assurance claim + scoped report"]
    K --> L["Finding / remediation / risk decision"]
    L --> E
```

A solid traceability path lets auditors or reviewers trace backward from **report conclusions** to **specific source records** and forward from source records to which controls they serve.

### 4.2. Concrete Linkage Example

| Layer | Fictional Example |
|---|---|
| Risk | Attacker uses an over-privileged service account to read customer data |
| Objective | Restrict data access by least privilege |
| Requirement | `REQ-IAM-01`: service account holds only permissions needed for its function |
| Control instance | `IAM-LP-01@cloud-account-prod-a/svc-export` |
| Assertion | Service principal has no effective privileges beyond approved role set |
| Evidence specification | Effective IAM grants, group/trust paths, policy version, principal ID, timestamp |
| Collector | Read-only API collector with effective-access analysis permissions |
| Test | Compare effective permissions against reviewed allowlist; negative tests as needed |
| Assessment | PASS/FAIL/UNKNOWN for principal within period/scope |
| Action | Finding if privileges exceed baseline or evidence is missing |

Do not generate PASS simply because `iam_policy.json` exists. Do not use a test on a **user account** to prove a **service identity** when privilege models differ.

## 5. Defining Population, Scope, and Evidence Units

**Scope** specifies what must be checked. **Population** is the set of all in-scope objects belonging in the denominator. **Evidence unit** is the unit binding an observation to an assertion.

### 5.1. Key Scope Dimensions

- **Business:** services, processes, criticality per BIA.
- **Technical:** cloud account, project, cluster, namespace, workload, endpoint, artifact.
- **Identity:** admin, human user, service principal, federation, vendor support.
- **Data:** PII, transactions, secrets, backups, logs, data exports.
- **Environment:** production, staging, DR, customer-hosted, multi-tenant.
- **Time:** snapshot time, observation window, running release.
- **Requirement:** policy/control version, applicable criteria, and exceptions.
- **Control ownership:** maintaining team, approver, vendor.
- **Operating mode:** normal, rollout, maintenance, degraded, failover, or incident.
- **Threat scope:** attacker capabilities and use cases needing assurance.

### 5.2. The Denominator Must Come from an Appropriate Independent Source

If a collector lists only resources **the collector itself can access**, it can miss accounts lacking permissions. In that case:

> "100% resources collected are compliant"

is not evidence that "100% **in-scope resources** were checked."

You need an approved population source reconciled against cloud organization, CMDB, deployment registry, or appropriate asset discovery sources. **Unknown assets** must become findings or data-quality gaps, never silently dropped from the denominator.

### 5.3. Counting Units Must Be Consistent

Suppose:
- One service runs on three clusters.
- Each cluster has 5 workloads.
- Each workload has multiple security controls.

If the metric is **percentage of services adequately checked**, you cannot add 15 workload snapshots and call them 15 services. Map **service → asset instances → mandatory assertions**, then apply approved aggregation rules.

## 6. Classifying Evidence by How It Is Formed

Different evidence types do not share identical semantics and cannot be swapped arbitrarily.

| Type | Example | Time Unit | Support Level |
|---|---|---|---|
| **Configuration snapshot** | IAM role, network policy, encryption setting | At `observed_at` | Observed configuration state |
| **Event/audit record** | Grant/revoke, login, privileged action | `event_time`/`ingested_at` | Recorded behavior or change |
| **Test result** | Negative authz test, SAST, DAST, restore drill | `executed_at` + test scope | Assertion verified per procedure |
| **Attestation** | Build provenance, artifact signature, review approval | Recorded period/version | Source confirmation per scope and trust mechanism |
| **Operational measurement** | Source coverage, ingest lag, control heartbeat | Observation time range | Control health/performance |
| **Workflow record** | Access review, exception approval, change sign-off | Process and period | Recorded decision/activity |
| **Inventory/relationship** | Asset owner, dependency map, data lineage | Snapshot or validity span | Defines objects needing verification |
| **External/vendor artifact** | Service provider report, contract evidence | Report scope and period | Only controls within source scope |
| **Human review evidence** | Risk acceptance, exception rationale | Specific decision | Governance and accountability; does not prove runtime |

### 6.1. Point-in-Time Differs from Operating Effectiveness

A snapshot at 10:00 can prove `audit_enabled=true` when the API responded. It **does not** prove auditing worked continuously from day 1 to day 30.

To evaluate **operating effectiveness over time**, you may need:
- Change logs and config history.
- Event delivery canaries/health checks with coverage.
- Continuous observation or justified sampling per rules.
- Identifying telemetry loss intervals.
- Reconciling incident/change records.
- Evaluating completeness of event sources and retained data.

Choose evidence types by **control objective semantics**, not by what is easiest to fetch.

## 7. Evidence Specification: Contract for Each Assertion

Before building collectors, create an **evidence specification** (evidence contract) so builders, reviewers, and tools agree on exactly what must be collected.

### 7.1. Fields to Include

| Field | Meaning |
|---|---|
| `evidence_spec_id` | Unique, versioned ID |
| `requirement_ref` | Requirement and baseline version |
| `control_id` / `assertion_id` | Link to what needs checking |
| `unit_of_analysis` | Asset, principal, deployment, service, request, event |
| `population_source` | Authoritative source defining full set to check |
| `scope_filter` | Accounts, regions, environments, data sensitivity |
| `source_type` | Cloud API, CI pipeline, audit sink, vendor artifact |
| `collection_method` | Polling, event hook, on-demand, replay |
| `expected_fields` | Minimum fields in the record |
| `time_semantics` | Event time, observation time, collection time, assessment period |
| `freshness_policy` | When records become stale by change rate/risk |
| `validation_rules` | Schema, coverage, signature, duplicate, temporal checks |
| `expected_result` | PASS/FAIL/UNKNOWN conditions per assertion |
| `retention/privacy` | Data allowed to be collected and retained |
| `owner/reviewer` | Operational and assessment accountability |
| `invalidating_changes` | Events requiring evidence re-verification |

### 7.2. IAM Control Example

**Assertion:** within defined production accounts, all service principals have effective access matching their functional allowlist.

**Collection:** principal inventory; direct/inherited grants; trust policies; permission boundaries; query timestamp; policy baseline version; role mappings and other platform-required sources.

**Validation:** analyze effective permissions across **the exact principal population**, not just policy text comparison; if an API does not support a permission path, mark **coverage unknown**.

**Assessment:** control PASSes when all mandatory assertions have sufficient valid evidence with no privileges above baseline; FAILs when violating privileges are verified; UNKNOWN when sources are missing or effective permissions cannot be determined.

## 8. Automated Evidence Collection Architecture

A sound architecture typically separates **sources**, **collectors**, **quality gates**, **evidence store**, **evaluation**, and **reporting**.

```mermaid
flowchart TD
    S1["Cloud / IAM / Kubernetes APIs"] --> C["Collectors: read-only / scoped"]
    S2["CI/CD + artifact registry"] --> C
    S3["Audit / SIEM / telemetry"] --> C
    S4["Risk, asset, vendor, BIA registry"] --> C
    S5["DR tests / app security tests"] --> C
    P["Control + evidence specifications"] --> O["Orchestrator / scheduler"]
    O --> C
    C --> Q["Normalize / validate / provenance"]
    Q --> D{"Schema + scope + time + completeness PASS?"}
    D -->|"Yes"| E["Versioned evidence store"]
    D -->|"No / partial"| X["Quality finding + retry + UNKNOWN"]
    E --> V["Assertion evaluation"]
    V --> A["Scoped control assessment"]
    A --> R["Assurance case / dashboards"]
    A --> F["Findings, owners, re-tests"]
    F --> O
    X --> R
```

### 8.1. Layer Responsibilities

1. **Source systems:** actual observation points with their own permissions and auditing.
2. **Orchestrator:** decides when collectors run, with which scope and version.
3. **Collector:** fetches data from sources under least privilege, preserving source identifiers.
4. **Normalizer:** standardizes resource/identity IDs, schemas, and timestamps.
5. **Quality gate:** checks coverage, validity, provenance, and missingness.
6. **Evidence store:** stores raw/original or trusted copies with metadata and lifecycle.
7. **Evaluator:** runs assertion logic against versioned baselines and test semantics.
8. **Assessment engine/reviewer:** decides PASS/FAIL/UNKNOWN per control instance.
9. **Reporting:** presents with scope, N, timestamps, limitations, owners, and actions.
10. **Feedback loop:** connects drift, failures, incidents, or exceptions to new collection/tests.

### 8.2. Separate Collection from Evaluation

If a collector hardcodes `PASS` whenever an API returns 200 OK, flawed logic spreads to every report. A sound design has collectors record **observed facts**, evaluators independently check **expected conditions**, and reviewers able to inspect both.

Store originals or sufficient data to audit **exact sources and transformations**, alongside versions of normalization/evaluation logic. Control volume and access permissions rather than keeping every sensitive response forever.

## 9. Pull, Push, Event-Driven, and Pipeline-Attached Evidence

Each model has strengths and blind spots.

| Model | Example | Benefits | Risks |
|---|---|---|---|
| **Scheduled pull** | Query IAM/cloud config hourly | Easy cycle control, reproducible | Misses rapid changes between polls |
| **Event-driven push** | IAM change event, CI/CD deploy hook | Fast reaction to changes | Events may be lost or arrive late |
| **Pipeline-attached** | Build attestation, SBOM, scan result | Bound to specific artifact/release | Does not prove runtime matches scanned artifact |
| **Continuous stream** | Audit logs, telemetry, detector health | Observes activity sequence | Ingestion/retention/schema/clock issues |
| **On-demand** | Assessor triggers recheck after finding | Flexible, timely verification | Does not replace continuous monitoring |
| **Periodic review workflow** | Access certification, vendor assessment | Includes approvals and human judgment | Cannot be fully automated |
| **Synthetic test** | Authorized security canary, negative authz | Evaluates control behavior | Covers only tested scenarios and times |

### 9.1. Choosing by Security Claim Type

- Claim "storage bucket is currently non-public": needs **snapshot/effective-access check** near evaluation time, plus source coverage.
- Claim "admin actions continuously audited this month": needs **period-wide event/source coverage**, health, and retention.
- Claim "all production releases passed policy gates": needs **build/deploy provenance** and runtime release mapping.
- Claim "service recovers within RTO/RPO": needs **exercise results**, reconciliation, and business/security acceptance; not backup status alone.
- Claim "vendor contract response met": needs contract scope, vendor evidence, and real checks on the customer side.

### 9.2. Combining Push and Reconcile

Event-driven tells you **something changed**, while periodic pull catches **lost events or un-seen assets**. Critical systems usually need both or an equivalent mechanism:
- Event arrives → invalidates old evidence, triggers re-evaluation.
- Periodic reconciliation runs → compares expected inventory with observed actual state.
- If delta exists → creates finding and collects fresh evidence.
- If event stream fails → flags degraded and schedules controlled backfill.

## 10. Designing Collectors with Least Privilege

Automated collectors often receive access to many sensitive systems. Therefore **collectors are critical security components**, not mere file-reading scripts.

### 10.1. Access Control

- Use separate identities **per environment/source group**, avoiding one org-wide super-credential.
- Prefer **read-only permissions scoped to required resources and APIs**.
- Do not request permissions to alter IAM, delete data, or create accounts just to collect evidence.
- Use short-lived credentials/federation and managed identities where appropriate.
- Protect secrets, restrict token audience and scope.
- Audit collector access to sources and the evidence store.
- Separate **collector**, **policy evaluator**, **report viewer**, and **closure approver** identities.
- Review permissions periodically and when adding data sources.

**Read-only does not mean low risk**: permission to read logs, IAM graphs, secret metadata, or customer data can expose topology and sensitive data.

### 10.2. Collector Preflight

Each collection run should begin by:
1. Verifying identity and authorization for the scope.
2. Reading the approved population inventory.
3. Checking source API health and rate/quota.
4. Defining collection window and baseline version.
5. Checking clock/UTC semantics and data retention.
6. Handling pagination, eventual consistency, and quotas.
7. Recording `collection_run_id` and idempotency key.
8. Attaching correlation/tracing for subsequent audits.

Never execute system-altering requests just to make evidence look cleaner. If **active testing** is needed, enforce separate authorization, scope, safety limits, and procedures.

### 10.3. Failure Semantics

A collector encountering HTTP 403, timeout, or schema errors is neither PASS nor necessarily control FAIL. Usually it is **COLLECTION_FAILED or UNKNOWN** for dependent assertions, with error details, affected scope, and action. Only when the API actually returns evidence of a violating configuration is there basis for **control FAIL**.

## 11. Cloud and IAM: Easy-to-Fetch Sources That Are Easy to Misinterpret

Cloud control planes offer rich APIs, yet **API-returned configurations** do not necessarily reflect every effective access path or prior periods.

### 11.1. Targets to Consider

| Target | Automatable Evidence | Additional Checks Needed |
|---|---|---|
| Organizations/accounts | Account inventory, enrollment, owner mapping | Missing new accounts, suspended/hidden accounts |
| IAM users/roles | Principals, policies, group memberships, trust relations | Effective permissions, credential/session paths |
| Network | Security groups, firewall rules, routes, load balancers | External exposure and actual paths |
| Compute | Images, runtime configs, metadata, security settings | Drift, provenance, vulnerability relevance |
| Storage | Access policies, encryption, retention settings | Effective public paths, data copies, cloud service semantics |
| Keys/secrets | Key IDs, versions, policy metadata, rotation config | KMS grants, decrypt capability, stale sessions |
| Logging | Enabled sources, collector configs, sink health | End-to-end canary events and data gaps |
| Backups | Job status, retention, and snapshot catalog | Restore success, data integrity, and security gates |

### 11.2. Effective Access vs Attached Policy

A service principal can receive permissions through:
- Direct role/policy grants.
- Group/federation membership.
- Cross-account or delegated trust.
- Resource-based policies.
- Short-lived assumed roles or sessions.
- Admin/break-glass bypasses.
- Organization-level restrictions and policy evaluation rules.

If a collector reads only directly attached policies, the claim "no privileges above baseline" may lack substantiation. Record **permission-path coverage** and analytical limits; assign UNKNOWN when effective access cannot be determined.

### 11.3. Snapshots and Changes Between Polls

If polling every 24 hours, a public policy existing for 10 minutes before being fixed may never appear in snapshots. To assess **control always enforced**, you need change audit/history, event sources, and matching preventive controls. Never infer from two clean snapshots that **no drift occurred in between**.

## 12. Kubernetes, Containers, and Runtime Evidence

Kubernetes has desired state and observed state; collectors reading only manifests/IaC can miss actual configs, controllers, or bypasses.

### 12.1. Primary Information Sources

- Kubernetes API for Deployments, StatefulSets, Jobs, Pods, Namespaces.
- ServiceAccounts, RBAC Roles/ClusterRoles, and Bindings.
- Admission policies, workload security contexts, and policy decisions.
- NetworkPolicies and corresponding policy plugins.
- Image digests, node/workload relationships, runtime versions.
- Audit events, API access logs, collector health.
- Cluster inventory, namespaces, and owner mapping.
- CRDs/operators and configuration controllers.

### 12.2. Example Assertion

**Assertion:** "All production workloads under policy `POD-SEC-01` must not run privileged, unless covered by an active, approved exception."

The collector needs:
1. The set of **production clusters/namespaces** from an owner-mapped inventory.
2. **Running** Pod specs, controller templates, and observed state.
3. All privilege fields defined by policy (not just `privileged` if policy is broader).
4. Exception registry with scope, owner, expiry, and approval.
5. Timestamps, resource UIDs, and release references.
6. Rule logic version and collector health.

A query from **one cluster** does not prove "all production workloads." An approved exception does not automatically convert a control violation into PASS; it may require reporting **EXCEPTION_APPROVED** and separate residual risk.

### 12.3. Checking Continuity

A Pod running cleanly today while a CronJob or Operator retains a dangerous template can recreate the bad state. Thus evidence is needed from both **runtime and recreation sources**, plus drift/change events, rather than snapshotting a single Pod.

## 13. Evidence from CI/CD and the Software Supply Chain

Release security assurance must connect **reviewed code → built artifact → security checks → deployment → running runtime**.

### 13.1. Commonly Collected Artifacts

| Stage | Evidence |
|---|---|
| Source | Commit ID, branch protection/review records, signed changes where applicable |
| Build | Build run ID, builder identity, source revision, artifact digest |
| Dependencies | SBOM, dependency inventory, scan results, and tool/database versions |
| Quality/security checks | SAST/SCA/IaC scans, tests, policy gate results, exceptions |
| Signing/attestation | Artifact signatures, provenance, and verification results |
| Deployment | Approval, environment, deployment run, release digest |
| Runtime | Actual image digest, workload mapping, config/IAM state |
| Revalidation | Re-scan/re-test after vulnerability disclosure or changes |

### 13.2. Risk of "Pipeline PASS While Runtime Differs"

If a build has scan `PASS` while production deploys an artifact with a **different digest**, that build's evidence does not support claims about production. Collectors must **join on immutable artifact identity** and verify runtime mapping.

An artifact scanned before a new vulnerability disclosure may also need re-evaluation. Do not equate **historical scan PASS** with **absence of currently known exploitable risk**.

### 13.3. Security Gate Resulting in UNKNOWN

If a CI runner loses network access and the scanner fails to run while the pipeline stays green due to `allow_failure`, the collector must not treat "pipeline success" as "SAST PASS." Check:
- Did the test job actually **execute**?
- Scanner version and rule set?
- Result and target revision?
- Reason for skip/exception?
- Required or optional gate?
- Were any artifacts/releases deployed via bypass?

Assign `NOT_TESTED` or `EXCEPTION_APPROVED`/`UNKNOWN` per policy rather than defaulting to PASS.

## 14. Application, Data Protection, and Privacy Evidence

When assuring data controls, the collection system must also mind **the sensitivity of the evidence itself**.

### 14.1. Potential Sources

- Schema/data classification catalog.
- Encryption configurations and key-access policies.
- Data-access audits and privileged query records.
- Export/report job inventory.
- Application authorization tests, sanitized request traces.
- DLP alerts or data-flow inventories.
- Retention/deletion job outcomes.
- Backup/replica/object storage metadata.
- Consent/legal workflow records when backed by appropriate obligation sources.

### 14.2. Do Not Copy Sensitive Plaintext Just to Prove Compliance

Evidence that "row-level tenant isolation PASSES" rarely requires storing raw PII responses. You can store:
- Test case ID, tenant pseudonyms, resource class.
- Expected vs actual HTTP outcome or predicate checks.
- Appropriate hashed/test fixture IDs.
- Application release, endpoint, timestamp, environment.
- Reproducible on **test data** and confirmed by reviewers.

If real forensic data must be kept, enforce access controls, encryption, retention, and legal holds per procedure; never put it into broad-access metrics stores.

### 14.3. Privacy and Obligations

Encryption or audit-enabled controls do not automatically prove compliance with all privacy obligations. Determine **applicability, jurisdiction, controller/processor roles, data categories, processing purposes, and source requirements** approved by authorized roles. Collectors must not infer legal compliance from a few flags.

## 15. Audit Logging, Monitoring, and Detection Evidence

For security monitoring, evidence must prove both **log source existence** and **usable signals**.

### 15.1. Layers to Check

1. **Event generation:** do auditable actions generate events per policy?
2. **Emission:** are events written at the right source?
3. **Transport:** do collectors/agents receive and forward to the pipeline?
4. **Ingestion:** does the index/warehouse ingest and make them queryable?
5. **Normalization:** are critical fields preserved without drops/mis-mappings?
6. **Detection:** do rules/correlations detect intended scenarios?
7. **Delivery:** do alerts reach SOC or responders per convention?
8. **Retention/integrity:** does evidence persist for the full period and remain protected?
9. **Coverage:** are all accounts, clusters, apps, and event classes included?
10. **Incident linkage:** are findings tied into assurance/response processes?

A dashboard showing `no alerts` is not evidence of effective detection if **the log source went silent** due to a dead collector.

### 15.2. Canaries and Health Signals

An **authorized audit canary** can be used to:
- Trigger a benign action required by policy to be logged.
- Record event time and source identifier.
- Verify arrival at the protected sink.
- Check schema, actor, target, outcome, and timing.
- Test data-source coverage/collector alerts when the canary goes missing.

Design canaries to avoid business impact and limit volume. A passing canary **does not prove all event types** are logged; select scenarios representative or sufficient for threat/control requirements.

### 15.3. Detection MTTD Is a Separate Metric

Evidence for **Mean Time to Detect** needs defined incident start and detection timestamps, qualifying incident counts, and missing data. Collectors gathering alert timestamps do not automatically know **true incident start**, and metrics over detected incidents do not represent missed ones. When reporting, separate mean/median/tail, valid N, missing items, and detection coverage.

## 16. Backup/DR and Business-Continuity Evidence

A system can automatically collect daily backup job statuses, yet cannot conclude from that alone that **services recover within RTO/RPO**.

### 16.1. Distinct Evidence Types

| Assertion | Typical Evidence | What Is Insufficient |
|---|---|---|
| Backup created | Backup/snapshot catalog, job logs | Does not prove restorability |
| Backup protected | Encryption, IAM, immutability/retention config | Does not prove data is clean/complete |
| Restore works | Restore execution logs, checksums/reconciliation | Does not prove service RTO |
| Data loss within RPO | Transaction commit markers vs recovery point | A replication lag chart alone |
| Service meets RTO | DR exercise timeline to minimum business service | VM Ready or DB started |
| Recovery is secure | KMS, authz, network, audit, identity gates | Health endpoint PASS |
| Recovery plan valid | Dependency mapping, runbook, owner, rehearsal | Runbook file existing in repo |

### 16.2. Conditional Drill Automation

A system can automatically record start/end timestamps, test outcomes, recovery dependencies, and data integrity results during an approved drill. Still, some steps require **business owner confirmation**, legal evaluation, or business-semantic data verification; never auto-flip everything to PASS from one job return code.

## 17. Third-Party Evidence and External Sources Outside Control

Vendors may supply audit reports, certifications, contract statements, questionnaires, service health, or API-generated attestations. Automated downloading solves only **document transport**, not assurance value assessment.

### 17.1. Mandatory Context

- Vendor/service/entity and legal boundary.
- Whether control belongs to provider or customer/shared.
- Report/attestation type and issuer.
- Audit/report period.
- Scope: product, region, data center, subservice, tenants.
- Exclusions and complementary user entity controls where relevant.
- Qualifications/limitations and unresolved findings.
- Expiry/freshness and owner review.
- Customer-side tests or evidence still required.

### 17.2. Misinterpretation Example

A vendor provides a report covering **platform infrastructure controls**. The organization uses that SaaS without configuring MFA and leaves unmanaged admin sessions active. The provider's report **does not prove customer MFA controls pass**.

A good automated evidence system attaches the report to the right **provider control evidence node** while keeping the customer MFA assertion `UNKNOWN/FAIL` if untested or misconfigured.

### 17.3. Do Not Manufacture Approvals from Emails/Attachments

An email saying "security is handled" is not an independent, fully scoped attestation. If only a statement exists, keep `DECLARED` and require appropriate reviewer verification; never promote to `VERIFIED` simply because the system auto-ingested an email.

## 18. Timestamp Semantics: When Is Evidence True?

Automated evidence often contains **multiple timestamps**; mixing them distorts conclusions.

| Field | Meaning |
|---|---|
| `event_occurred_at` | When action happened at source, per source clock |
| `source_recorded_at` | When source system recorded the event |
| `ingested_at` | When pipeline received and could process the event |
| `collected_at` | When collector retrieved the artifact |
| `observed_at` | When state was verified or snapshot reflects |
| `test_executed_at` | When check actually ran |
| `evaluated_at` | When evaluator compared assertion and evidence |
| `reviewed_at` | When reviewer approved/assessed outcome |
| `effective_from/to` | Span during which assertion, policy, or evidence applies |
| `valid_until/review_due_at` | Governance re-evaluation deadline per policy |
| `report_cutoff_at` | Data freeze cutoff for reporting |

### 18.1. Download Time Does Not Prove Data Freshness

The collector downloads on 11/28, yet the vendor report covers a period ending in September. `collected_at = 11/28` does not make the report prove controls operated in November.

Similarly, an event occurring at 10:00 and reaching SIEM at 10:40 does not prove the detector caught it at 10:00. Keep **event time** and **availability time** separate.

### 18.2. UTC, Clock Skew, and Time Windows

Store offset-aware timestamps with consistent timezone rules; monitor clock sync where possible. For records with inverted order, clock skew, missing timezone, or backfill data, raise a **quality flag** rather than silently clamping negative durations to 0 or altering timestamps to PASS.

### 18.3. Freshness Is Not One Global TTL

- IAM grants can change within minutes → require near-real-time events or appropriate polling.
- Training attestations have longer cycles → different freshness policy.
- DR drills represent the tested configuration → revalidate after major dependency changes even before expiry.
- Vendor assurance reports must check report period and service scope, not just upload date.

A record with `valid_until` in the future **is not guaranteed accurate** if an intervening change invalidated it earlier.

## 19. Data Quality: Gate Before Evidence Enters Assessment

Low-quality data should never silently enter the PASS denominator.

### 19.1. Nine Critical Quality Checks

1. **Completeness:** are all required records and expected population present?
2. **Validity:** are schemas, data types, enums, and timestamps valid?
3. **Accuracy:** do observed fields reflect true source values and semantics?
4. **Consistency:** do IDs, releases, environments, and timezones align across sources?
5. **Uniqueness:** are record IDs and event retries deduplicated?
6. **Timeliness:** is data fresh enough for the assertion and reporting period?
7. **Provenance:** are source, collector, identity, and query/version recorded?
8. **Integrity:** was the artifact altered without authorization post-collection?
9. **Representativeness:** do collection windows/test cases represent intended scope?

### 19.2. Applicable Quality States

| Quality State | Handling |
|---|---|
| `VALIDATED` | Eligible to enter evaluator per matching assertion |
| `PARTIAL_COVERAGE` | Supports only collected scope; remainder UNKNOWN |
| `STALE` | Do not use to prove current state if rule requires fresh |
| `SOURCE_UNAVAILABLE` | Record missing evidence and source health failure |
| `SCHEMA_INVALID` | Quarantine, investigate parser/schema |
| `PROVENANCE_UNTRUSTED` | Do not use for material conclusions prior to review |
| `CONFLICTING` | Two sources disagree; reconcile and review |
| `UNVERIFIED_DECLARATION` | Treat as statement only, not test evidence |
| `DUPLICATE_OR_REPLAY` | Deduplicate with audit and idempotency rules |
| `OUT_OF_SCOPE` | Never use to extrapolate claims beyond scope |

**Quality validated** does not equal **control PASS**: a completely valid record may reveal a bad IAM grant, meaning the control **FAILS**.

### 19.3. Distinguishing Collection Errors from Security Failures

Examples:
- **API permission denied:** collector cannot read resource → `UNKNOWN/COLLECTION_FAILED`; investigate authorization/scope.
- **Policy read succeeds and permits public access violating baseline:** control FAILS if assessment rule is sound.
- **Collector cannot find resource in registry:** asset may be retired or inventory wrong → reconcile rather than auto-PASSing.
- **Zero audit events:** may reflect zero actions, log loss, or disabled source → check coverage/tests/health rather than assuming safety.

## 20. What Goes Unobserved: Missing Data and False Assurance

**Missingness is a reportable state**, not data to hide.

### 20.1. Types of Missingness

| Condition | Example | Action |
|---|---|---|
| `MISSING_POPULATION` | New account omitted from inventory | Asset reconciliation, owner assignment |
| `MISSING_SOURCE` | Cluster not yet onboarded to audit | Data-source coverage finding |
| `ACCESS_DENIED` | Collector lost permissions | Investigate access; do not grant global admin |
| `SOURCE_LAG` | 2-hour SIEM backlog | Record time gap, re-evaluate on backfill |
| `RETENTION_GAP` | Logs before date X deleted | Do not conclude period-wide operating effectiveness |
| `MISSING_FIELDS` | IAM API response lacks principal ID | Fix schema/collector |
| `UNMATCHED_ID` | Artifact scan fails to join runtime digest | Identity/provenance issue |
| `STALE_BASELINE` | Control criteria changed version | Re-evaluate against new baseline |
| `UNEXECUTED_TEST` | CI security job skipped | NOT_TESTED, review bypass |
| `UNOBSERVED_BEHAVIOR` | No negative test for tenant isolation | Coverage gap, never auto-PASS |

### 20.2. "No Violations Found" Differs from "No Violations Exist"

A query returning `0 violations` is meaningful only after verifying:
- Expected population is complete.
- Data source is healthy.
- Collector queried the right time/scope.
- Evaluation logic covers relevant cases.
- No source lag/permissions truncated data.
- Empty result truly denotes **zero violations**, not **zero records**.

For critical controls, place **records expected vs observed** and **source health** metrics right next to violation counts.

### 20.3. Do Not Arbitrarily Turn Missing into FAIL

Missing data does not always prove a control failed; it may simply reflect insufficient observability. However, **missing telemetry itself can violate a separate control** on logging coverage. In that case:
- Logging control may **FAIL** (because a mandatory source is inactive).
- Other log-dependent controls become **UNKNOWN**.
- Keep the two assessments linked without arbitrarily merging them.

## 21. Data Normalization, IDs, and Evidence Joins

A common technical problem: cloud sources use resource ARNs, Kubernetes uses UIDs, CI/CD uses commit SHAs, GRC uses control IDs. Without canonical join keys, evidence attaches to the wrong object.

### 21.1. Required Identity Model

- `business_service_id`: stable business service.
- `asset_id`: inventory asset identifier; preserve alias/version mappings.
- `environment_id`: explicit production/staging/DR.
- `account_id`, `cluster_id`, `namespace_id`, `principal_id` as needed.
- `control_id` and `control_instance_id`.
- `requirement_id`, `baseline_version`.
- `assertion_id`, `test_id`.
- `evidence_id`, `source_record_id`, `collection_run_id`.
- `artifact_digest`, `deployment_id`, `schema_version` where relevant.
- `effective_from/to` to interpret mappings before/after migrations.

### 21.2. Deduplication and Idempotency

If a collector retries a page after timeout, duplicate records may be ingested. Use stable logical keys, such as:

> `(source_system, source_record_id, source_version)`

or where appropriate:

> `(asset_id, assertion_id, observed_at, observation_version)`

Do not use a timestamp alone as a unique key if multiple events share the same instant. For event streams, use checkpoints/watermarks, sequence numbers when supported, and explicit replay rules.

### 21.3. When Bad Joins Cause False PASS

A PASS scan carries `artifact_digest=A` while production runs `digest=B`. Joining solely on `service_name` makes the evaluator apply scan A to B. **Version/digest is part of scope**, not decorative metadata.

Similarly, cloud accounts changing owners or moving projects must retain historical mappings rather than relying on mutable display names instead of stable IDs.

## 22. Provenance, Integrity, and Chain of Custody

Automated evidence must answer **who/what collected it, from which source, when, by which method, and whether it was altered afterward**.

### 22.1. Provenance Metadata

An artifact may record:

- `source_system` and source API endpoint/version.
- `source_record_id` and resource identity.
- `collector_id`, version, execution identity, and job run ID.
- `collection_method` and query/filter.
- `observed_at`, `collected_at`, `ingested_at` as applicable.
- `raw_artifact_ref`, content type/schema version.
- `digest_algorithm` and `content_hash`.
- `validation_status`, quality flags.
- `storage_ref`, reviewer, and access classification.
- `transformation_chain`: normalization/evaluation steps and versions.

### 22.2. What Does a Hash Prove?

If you SHA-256 hash an artifact at collection and store the hash in a trusted location, you can later verify the artifact **was not altered relative to the hashed content** (assuming custody and mechanism). Yet a hash **does not prove**:
- The source returned truthful data.
- The collector did not omit records.
- The source clock was accurate.
- Operators did not manipulate state right before collection.
- The assertion interpreted data semantics properly.
- The collector identity itself was protected.

**File integrity differs from evidence authenticity, correctness, and completeness.**

### 22.3. Signatures and Immutable Storage

Depending on risk, use digital signatures/attestations, write-once or versioned storage, audit trails, and retention limits. Govern:
- Signing keys and rotation.
- Authorized writers/readers.
- Separation of duties.
- Data lifecycle, legal hold, deletion policies.
- Timestamping/trusted time where needed.
- Auditing edits to metadata, results, or statuses.

Never store plaintext passwords/tokens/secrets in artifacts and assume "encrypted at rest" suffices. Minimization and access control remain essential.

## 23. Data Lifecycle: From Raw Evidence to Reporting

A governed lifecycle spans multiple states:

```mermaid
flowchart LR
    A["SPECIFIED"] --> B["COLLECTING"]
    B --> C["COLLECTED_RAW"]
    C --> D["QUALITY_CHECKED"]
    D --> E["EVALUATED"]
    E --> F["REVIEWED / ASSESSED"]
    F --> G["REPORT_SNAPSHOT"]
    G --> H["RETAINED / SUPERSEDED"]
    B --> X["COLLECTION_FAILED"]
    C --> Y["QUARANTINED / INVALID"]
    E --> Z["FAIL / UNKNOWN FINDING"]
    X --> R["RETRY / ESCALATE"]
    Y --> R
    Z --> R
    R --> B
```

### 23.1. Do Not Erase Traces When Results Change

Suppose at 10:00 an IAM control FAILS, at 11:00 the team fixes it, and at 11:30 the collector reports PASS. Keep:
- Initial FAIL evidence.
- Change/remediation ID.
- Post-fix PASS evidence.
- Assessment validity windows.
- Who reviewed and when.
- Risk exposure between 10:00 and the fix.

Never overwrite the FAIL record so history looks as if the control always passed.

### 23.2. Evidence Snapshots and Live State Differ

- **Live dashboard:** latest state; must show `last_successful_collection_at` and health.
- **Period assessment:** state over a window; needs coverage and sampling/event methodology.
- **Audit package:** relatively immutable snapshot with source/version/cutoff.
- **Historical restatement:** adjusting past figures when new sources emerge; needs revision and rationale.

Never treat last period's report as "live" and silently rewrite it without an audit trail.

## 24. Sample YAML Evidence Specification and Collection Record

This is an **illustrative model**, not a standard schema or real evidence. All IDs/URIs below are fictional.

```yaml
evidence_spec:
  id: SPEC-IAM-PROD-001
  version: "1.3"
  program: SECURITY_SECURITY_ASSURANCE
  security_objective_ref: OBJ-LEAST-PRIVILEGE-01
  requirement_ref: REQ-IAM-01
  baseline_ref: "policy://iam/least-privilege-v3"
  control_id: IAM-LP-01
  assertion_id: AS-EFFECTIVE-PRIVILEGE
  unit_of_analysis: service_principal
  population_source: "inventory://prod/service-principals"
  required_scope:
    environment: production
    cloud_accounts: [prod-a, prod-b]
  evidence_kind: effective_access_snapshot
  collection:
    mode: "scheduled_and_change_triggered"
    collector_id: col-cloud-iam
    collector_version: "2.2.0"
    identity_scope: "read-only-iam-inventory"
  required_fields:
    - principal_id
    - account_id
    - effective_permissions
    - observed_at
    - source_record_ref
  freshness_policy:
    max_age_minutes: 60
    invalidate_on:
      - iam_policy_change
      - principal_created
      - membership_change
      - relevant_baseline_update
  expected:
    rule: "effective_permissions subset of approved permissions"
    rule_version: "4"
  quality_requirements:
    complete_population: true
    provenance_required: true
    no_unresolved_schema_errors: true
  owner: identity-security
  reviewer: security-assurance

collection_run:
  id: RUN-2026-11-28-001
  spec_ref: SPEC-IAM-PROD-001
  started_at: "2026-11-28T10:00:00Z"
  completed_at: "2026-11-28T10:03:00Z"
  run_status: PARTIAL
  expected_population_count: 20
  observed_population_count: 18
  missing_population_ids: [svc-example-19, svc-example-20]
  source_health: DEGRADED
  quality_flags:
    - PARTIAL_COVERAGE
  collector_identity_ref: "identity://collector/iam-prod-reader"
  raw_batch_ref: "evidence://raw/RUN-2026-11-28-001"
  normalized_batch_ref: "evidence://normalized/RUN-2026-11-28-001"
  data_protection_class: INTERNAL_RESTRICTED

evidence_record:
  id: EVID-IAM-0018
  collection_run_ref: RUN-2026-11-28-001
  control_instance_id: "IAM-LP-01@prod-a/svc-export"
  principal_id: svc-export
  source_system: cloud_iam
  source_record_ref: "source://iam/prod-a/svc-export"
  observed_at: "2026-11-28T10:01:00Z"
  collected_at: "2026-11-28T10:02:00Z"
  baseline_ref: "policy://iam/least-privilege-v3"
  schema_version: "1"
  artifact_ref: "evidence://objects/EVID-IAM-0018"
  content_hash_sha256: "SAMPLE_HASH_NOT_VALID"
  provenance_status: UNVERIFIED
  quality_status: PARTIAL_COVERAGE
  evaluation:
    rule_version: "4"
    status: UNKNOWN
    reason: "Population incomplete; no full-scope assertion"
    evaluated_at: null
  review:
    status: PENDING
    reviewer: security-assurance
    reviewed_at: null
```

### 24.1. Reading the YAML Example Correctly

- `expected_population_count = 20` and `observed_population_count = 18` → collection coverage is **90%**, not 100%.
- `run_status: PARTIAL` and `source_health: DEGRADED` mean **you cannot claim full-scope PASS**.
- `content_hash_sha256: SAMPLE_HASH_NOT_VALID` is a placeholder, **not a real digest**.
- `provenance_status: UNVERIFIED` does not yet permit trusting the artifact as integrity-verified.
- `evaluation.status: UNKNOWN` does not mean the IAM control definitely fails; it states current evidence is **insufficient to conclude across the relevant scope**.
- `review.status: PENDING` is not yet an approval.
- `evidence://`, `policy://`, `source://` are illustrative paths.

### 24.2. Separate Specification, Run, and Evidence Record

- **Specification:** what to collect, which assertion it serves, freshness/quality rules.
- **Collection run:** whether the run completed, met expected population, and sources were healthy.
- **Evidence record:** each observation bound to a control instance, resource ID, and provenance.
- **Evaluation/assessment:** comparison outcome and verifier.

A single flat table putting everything into one row easily causes **double counting, missing versioning, or mixing fresh and stale data**.

## 25. Pseudocode for a Safe, Verifiable Collector

The example below is **conceptual pseudocode**, not production cloud-connecting or mutating code. It illustrates missingness handling, idempotency, and collection state.

```text
input: evidence_spec, approved_population_snapshot, run_id
start_run(run_id, spec_version, population_version, started_at)

for each asset in approved_population_snapshot:
    assert asset is in approved scope
    try:
        response_pages = read_source_api(
            asset_id=asset.id,
            credential=short_lived_scoped_identity,
            pagination=true,
            read_only=true
        )
        raw_ref = store_original_with_metadata(
            run_id, asset.id, response_pages, source_clock, collected_at
        )
        observations = normalize_and_validate(
            raw_ref, expected_schema, source_semantics
        )

        if observations missing required fields:
            mark(asset, SCHEMA_INVALID)
            continue

        if not provenance_and_time_valid(observations):
            mark(asset, PROVENANCE_UNTRUSTED)
            continue

        upsert_idempotently(
            asset.id, assertion_id, observation_version, observations
        )
        mark(asset, COLLECTED_VALID)
    catch ACCESS_DENIED:
        mark(asset, COLLECTION_FAILED_ACCESS)
    catch TIMEOUT_OR_RATE_LIMIT:
        mark(asset, COLLECTION_RETRYABLE)
    catch UNKNOWN_ERROR:
        mark(asset, COLLECTION_FAILED_UNKNOWN)

reconcile expected_population with observed_records
persist missing_asset_ids, source_health, retry_summary

if any mandatory assets missing or source health unknown:
    mark_collection_run(PARTIAL_OR_FAILED)
    prevent_full_scope_pass()

evaluate only eligible records by versioned rules
publish scoped results with explicit UNKNOWN and limitations
```

### 25.1. What Should Not Be Over-Automated

- Do not escalate collector privileges on HTTP 403 without review.
- Do not drop an asset from population simply because it returned no data.
- Do not collect more sensitive data than the evidence spec requires.
- Do not automatically expand scope into unauthorized tenants/accounts.
- Do not conclude PASS when API succeeds but records lack required fields.
- Do not retry infinitely, overloading APIs or impacting services.
- Do not mark a job successful when part of targets failed.
- Do not "massage" raw artifacts to match expected; every transformation must preserve lineage.

### 25.2. Collector Execution Differs from Control Testing

Collectors can confirm **a configuration**; sometimes active tests are needed to prove **behavior**. For instance, an IAM policy snapshot does not replace testing that a revoked token no longer works if that is a mandatory assertion. Separate **read-only collection** from **active security tests** requiring explicit authorization and safety controls.

## 26. SQL for Coverage Checks Instead of Just Counting Collected Evidence

Reports must start from **the set of mandatory control instances**, not merely from existing evidence records.

Suppose three illustrative tables:

- `expected_assertions(control_instance_id, assertion_id, in_scope)`: all assertions needing evidence.
- `evidence_assessments(control_instance_id, assertion_id, evidence_id, status, evidence_quality, observed_at, assessed_at)`: recorded results.
- The current period is a simple snapshot; the evaluator must confirm records match the right baseline/release before assigning `VALIDATED`.

### 26.1. Illustrative Read-Only PostgreSQL

```sql
WITH required AS (
  SELECT control_instance_id, assertion_id
  FROM expected_assertions
  WHERE in_scope = TRUE
),
latest_result AS (
  SELECT
    control_instance_id,
    assertion_id,
    evidence_id,
    status,
    evidence_quality,
    observed_at,
    ROW_NUMBER() OVER (
      PARTITION BY control_instance_id, assertion_id
      ORDER BY assessed_at DESC, evidence_id DESC
    ) AS rn
  FROM evidence_assessments
),
scoped AS (
  SELECT
    r.control_instance_id,
    r.assertion_id,
    l.evidence_id,
    CASE
      WHEN l.evidence_id IS NULL THEN 'NOT_COLLECTED'
      WHEN l.evidence_quality IS DISTINCT FROM 'VALIDATED'
        THEN 'UNKNOWN'
      WHEN l.status IN ('PASS', 'FAIL', 'UNKNOWN')
        THEN l.status
      ELSE 'UNKNOWN'
    END AS assessment_status
  FROM required AS r
  LEFT JOIN latest_result AS l
    ON l.control_instance_id = r.control_instance_id
   AND l.assertion_id = r.assertion_id
   AND l.rn = 1
)
SELECT
  COUNT(*) AS required_assertions,
  COUNT(*) FILTER (
    WHERE evidence_id IS NOT NULL
  ) AS assertions_with_records,
  COUNT(*) FILTER (
    WHERE assessment_status = 'PASS'
  ) AS verified_pass,
  COUNT(*) FILTER (
    WHERE assessment_status = 'FAIL'
  ) AS verified_fail,
  COUNT(*) FILTER (
    WHERE assessment_status = 'UNKNOWN'
  ) AS unknown,
  COUNT(*) FILTER (
    WHERE assessment_status = 'NOT_COLLECTED'
  ) AS not_collected,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE assessment_status = 'PASS'
    ) / NULLIF(COUNT(*), 0),
    2
  ) AS verified_pass_percent_of_scope
FROM scoped;
```

### 26.2. Limitations and Extension Requirements

- `expected_assertions` must be complete and versioned. If the registry misses a new cluster, the SQL will not detect it; separate reconciliation is needed.
- The query retrieves **the latest assessment**, which does not prove the control worked across the entire period; time-bounded state/event coverage is needed if the requirement is continuous.
- `evidence_quality = VALIDATED` is a **quality gate outcome**, not self-verifying hashes, reviewers, scope, or TTL.
- The `status` field is evaluator output; if evaluator logic is wrong, SQL can still return pretty numbers.
- No freshness condition exists in the query because the example model lacks rule/version/window; real systems must join specifications and evaluate expiration/change invalidation.
- An assertion requiring multiple mandatory evidence items needs **contract-based aggregation**, not just taking the latest row.
- If duplicate results share the same timestamp, tie-breaking must be deterministic on `assessed_at/evidence_id`; record IDs must be unique.
- `NOT_COLLECTED` means no record exists; `UNKNOWN` means a record exists but lacks sufficient basis/determinability. Report both separately.
- Percentages are **assertion-level**; do not casually call them "percentage of secure services."

### 26.3. Difference Between Coverage and Pass Rate

Suppose there are 100 mandatory assertions, 85 have evidence records, of which:
- 70 PASS.
- 10 FAIL.
- 5 UNKNOWN.
- 15 NOT_COLLECTED.

Then:
- **Collection record coverage:** 85/100 = **85%**.
- **Verified PASS over total scope:** 70/100 = **70%**.
- **Conditional PASS among collected records:** 70/85 ≈ **82.4%**, not representative of total scope.
- **Unresolved:** 5 UNKNOWN + 15 NOT_COLLECTED = **20%**.
- **Verified FAIL:** 10/100 = **10%**.

Publish **N and denominator**. If assertion count changes between periods, trends must annotate **population drift** and like-for-like cohorts.

## 27. Continuous Validity: Evidence Can Expire After Changes

An artifact that previously PASSED can stop supporting a claim when:
- A new release alters authentication/authorization.
- IAM roles or memberships change.
- A new cloud account/region/cluster is created.
- Keys/secrets or network policies change.
- Data classification or legal applicability changes.
- Collector schemas/rule engines change.
- An incident reveals threat or architectural assumptions were wrong.
- A third-party dependency changes or loses availability.
- Evidence exceeds its freshness policy.
- A test is found to lack coverage.

### 27.1. Invalidating Events

A change event can trigger:

```mermaid
flowchart TD
    A["Change / incident / drift / policy update"] --> B["Find affected asset + control instances"]
    B --> C["Identify linked assertions and evidence"]
    C --> D["Invalidate or mark for review"]
    D --> E["Collect current observations"]
    E --> F["Run versioned evaluation"]
    F --> G{"Enough trustworthy evidence?"}
    G -->|"Yes"| H["Scoped PASS or FAIL assessment"]
    G -->|"No"| I["UNKNOWN + coverage/quality finding"]
    H --> J["Update assurance claims + report"]
    I --> J
    J --> K["Owner remediation / revalidation"]
    K --> E
```

### 27.2. Do Not Delete Old Evidence When Invalidated

Keep old evidence to prove **state at the earlier point in time**; append a new record or mark `SUPERSEDED/STALE_FOR_CURRENT_ASSESSMENT`. If evidence supported last month's report, the report snapshot must still retrieve the same sources and evaluation logic used then.

### 27.3. Scope Drift

An application adds an export endpoint, switches from single-tenant to multi-tenant, or adds a cloud account. Old tests may PASS on initial APIs while **failing to cover new paths**. Evidence validity must bind to **scope/version**, not merely "test under 30 days old."

## 28. Operational Reliability of the Evidence Pipeline

Continuous collectors add value only when monitored and governed themselves.

### 28.1. Operational Requirements

- **Bounded retries**, exponential backoff, respecting rate limits.
- **Pagination correctness** and handling partial pages.
- **Checkpoints/watermarks** for streams, protecting against skips/duplicates.
- **Dead-letter/quarantine** for schema-invalid records.
- **Tracked backfills** distinguishing event time vs ingest time.
- **Source health/heartbeats** and alerts when sources go abnormally silent.
- **Run completeness**: expected, succeeded, failed, skipped target counts.
- **Collector code/version provenance** and change review.
- **Segregation of duties** between collector admins and assurance reviewers.
- **Evidence storage monitoring**: errors, retention, permission drift.
- **Incident handling** if the pipeline is attacked or altered without authorization.
- **Disaster recovery** for the evidence store if conclusions/audits require continuity.

### 28.2. A Healthy Dashboard Must Expose Degradation

A screen showing only "Latest PASS" while a collector has been broken for 48 hours is dangerous. Display:
- `last_successful_collection_at`.
- `last_attempted_at` and latest status.
- `expected_population/observed_population`.
- `source_health` and ingestion lag.
- `freshness_status` of conclusions.
- `open_collection_findings`.
- `current_evaluation_status` and review time.
- `control_version` and `scope_version`.

**No new data does not mean the old state still holds.**

## 29. Monitoring and Alerting for Evidence Collection Quality

Monitor the evidence pipeline itself like a service with objectives and risks.

| Signal | What Is Monitored | Action |
|---|---|---|
| Collector job success | Job ran/failed | Retry, alert when budget exceeded |
| Asset coverage | Expected vs observed identities | Reconcile and open finding |
| Missing source | No heartbeat/canary | Source-health incident |
| Pipeline lag | Event-to-ingest and processing delays | Inspect backlog/throughput |
| Schema errors | Parser/normalizer rejects | Quarantine, version fix |
| Duplicate/replay | Duplicate event IDs, cursor rollbacks | Deduplicate and audit |
| Evidence freshness | Artifacts exceeding valid age | Recollect/retest |
| Integrity failures | Hash/signature mismatches | Suspend artifact use, investigate |
| Permission drift | Collector identity permissions changed | IAM review, restore least privilege |
| Baseline changes | New requirement/rule version | Re-evaluate impacted assertions |
| Storage failures | Write/read/retention problems | Protected retries and recovery |
| Reporting lag | Assessment not updated post-run | Check dependencies and owners |

Do not alert solely on "red job." A collector finishing cleanly yet returning **0 records** due to a bad filter can be worse than a loud job failure. Implement **semantic quality gates** on counts, scope, and expected data.

## 30. Security Assurance Statuses and Conclusion Rules

To prevent false assurance, **separate collection state from evaluation and governance state**.

### 30.1. Three Status Layers

**Collection state**
- `COLLECTED_COMPLETE`, `PARTIAL`, `FAILED`, `SKIPPED`.

**Evidence quality state**
- `VALIDATED`, `STALE`, `UNTRUSTED`, `MISSING_FIELDS`, `CONFLICTING`.

**Control assessment state**
- `PASS`, `FAIL`, `UNKNOWN`, `NOT_TESTED`, `EXCEPTION_APPROVED`, `NOT_APPLICABLE` per organizational rules.

Never map `COLLECTED_COMPLETE → PASS` directly. A complete collection can yield solid evidence that the control **FAILS**.

### 30.2. Hard-Gate Aggregation

Suppose a control instance has three mandatory assertions:

1. IAM role meets baseline.
2. Revoked old tokens no longer work.
3. Privileged actions have end-to-end auditing.

Illustrative rules:
- Any mandatory assertion **FAILS** → control FAILS in scope.
- No FAILs, yet one assertion **UNKNOWN/NOT_TESTED** → insufficient basis for PASS.
- All mandatory assertions PASS with valid evidence → control can PASS **within scope/time**.
- Exceptions change only risk governance if approved; they do not erase mandatory requirements.
- Higher-level claims must evaluate argument logic, not merely count control IDs.

### 30.3. When "100% Automatically Collected" Still Falls Short

100% of control instances might have artifacts while 30% of artifacts are stale or from the wrong release. Disclose:
- **Record coverage**.
- **Quality-validated coverage**.
- **Verified PASS**.
- **FAIL/UNKNOWN/NOT_TESTED**.
- **Exceptions/residual risk**.
- **Date and baseline/scope version**.

A single aggregate number can hide material risks.

## 31. Governing Permissions and Stakeholder Responsibilities

Automated collection does not remove the need for **people accountable for source quality, control logic, and decisions**.

| Role | Responsibility |
|---|---|
| **Business/risk owner** | Security objectives, risk impact, and decision authority |
| **Control owner** | Expected state, assertions, baselines, and change review |
| **Asset/service owner** | Population completeness, technical context, and remediation |
| **Source owner** | API/source availability, semantics, access, and retention |
| **Collector engineer** | Code, identities, retries, normalization, source-health monitoring |
| **Evidence steward** | Evidence schema, integrity, lifecycle, privacy, and lineage |
| **Security assurance assessor** | Verify evidence sufficiency, assessments, and conclusion limits |
| **Compliance/legal/privacy** | Applicability and specialized obligations where relevant |
| **Internal auditor/independent reviewer** | Check reproducibility, authority, and operational controls |
| **Executive report owner** | Present with scope, thresholds, risk, and decisions/actions |

Small setups can combine roles, yet high-risk decisions require **commensurate independent review**. Do not let the person fixing a control evaluate all of it and sign PASS when policy mandates separation of duties.

### 31.1. Changing a Collector Changes Trust Assumptions

When updating API versions, source schemas, normalization code, or evaluation rules, review **whether before/after evidence remains comparable**. One collector bug can corrupt thousands of conclusions; run impact analysis and re-evaluate affected evidence.

## 32. Metrics to Measure Evidence Collection Program Quality

Good metrics reflect **evidence sufficiency** and **usability in assurance**, not just successful HTTP requests.

| Metric | Suggested Numerator/Denominator | Warning |
|---|---|---|
| **Collection coverage** | Control assertions with records / mandatory assertions | Having a record does not guarantee trustworthiness |
| **Validated evidence coverage** | Assertions with evidence passing quality gates / required | Does not mean control PASSES |
| **Verified control pass coverage** | Control instances with all mandatory PASS / in-scope control instances | Must retain FAIL/UNKNOWN |
| **Freshness compliance** | Evidence within valid window / evidence needing freshness | Invalidating changes may occur inside TTL |
| **Source availability** | Source periods meeting health requirements / expected monitored periods | Heartbeats do not prove all event classes |
| **Collection failure rate** | Failed runs / eligible runs | Partial successes need separate reporting |
| **Schema reject rate** | Invalid records / input records | Bad parsers can hide violations |
| **Evidence latency** | Collected/available time − source event/observation time | Separate event vs ingestion times |
| **Revalidation after change** | Affected assertions rechecked / needing recheck | Needs accurate change mapping |
| **Unknown assessment rate** | UNKNOWN/NOT_TESTED assertions / in-scope assertions | Never fold UNKNOWN into PASS |
| **Integrity failure rate** | Mismatched/untrusted records / checked records | Hashes do not prove truthful sources |
| **Finding closure verified** | Remediations passing retest / eligible findings | Ticket Done differs from retest PASS |
| **Reviewer backlog** | Assessments awaiting review / needing review | Automation does not replace risk judgment |

### 32.1. Numerical Example

Suppose there are **120 mandatory assertions**:
- 108 have evidence records.
- Of 108, 96 pass quality gates.
- Of 96 validated, 82 PASS, 9 FAIL, 5 UNKNOWN.
- 12 were not collected at all.
- 12 have records failing quality gates.

Outcomes:
- **Record coverage:** 108/120 = **90%**.
- **Validated evidence coverage:** 96/120 = **80%**.
- **Verified PASS over scope:** 82/120 ≈ **68.3%**.
- **FAIL over scope:** 9/120 = **7.5%**.
- **UNKNOWN validated:** 5/120 ≈ **4.2%**.
- **Unvalidated records:** 12/120 = **10%**.
- **Not collected:** 12/120 = **10%**.

Categories sum 82 + 9 + 5 + 12 + 12 = 120. Never conclude "90% secure" from record coverage. Report **absolute counts and %**, stating the assumption that each assertion has one normalized final state in the period.

### 32.2. Do Not Reward Volume Regardless of Value

Collecting another million logs proves no additional security objective if redundant or unlinked to assertions. Conversely, adding evidence for **one critical IAM bypass path** can outweigh 500 low-value snapshots. Prioritize by **risk and assurance gaps**, not gigabytes of data.

## 33. Case Study 1: Automating IAM Evidence While Missing New Accounts

**Fictional context:** an organization manages 12 production cloud accounts requiring service account privilege reviews under baseline `IAM-LP-01`. A collector runs daily at 02:00 and posts "100% IAM PASS" on a dashboard.

### 33.1. Audit Findings

The assurance reviewer discovers:
- The collector uses a **hardcoded list of 10 account IDs**.
- Two new accounts were created after the last collector update.
- Role `svc-billing` in account 11 holds an unapproved admin grant.
- The dashboard computes PASS over collected principals and omits uncollected accounts.
- Collector jobs always return HTTP 200, so the dashboard looks "healthy."
- IAM queries do not cover cross-account trust paths.
- No `population_version` or per-account source health exists.

### 33.2. Why Is This False Assurance?

- **Wrong denominator:** 10/10 accounts collected, yet intended scope is **12**.
- **Coverage gap:** 2/12 accounts went unassessed.
- **Control failure:** an over-broad privilege was verified in account 11, hidden because the account was skipped.
- **Method gap:** even across 10 accounts, direct grants fail to check full effective permissions.
- **Data-quality failure:** HTTP success cannot guarantee population completeness.

### 33.3. Remediation

1. Adopt **approved account inventory** as population source; reconcile with organization APIs.
2. Instantiate control instances for all service principals per baseline.
3. Collect direct/inherited/trust permissions from authoritative sources; record unsupported sources.
4. Record expected/observed population per run, missing asset IDs, and reasons.
5. Open findings for account 11 and missing IAM coverage.
6. Re-run collection across full scope and verify effective access evidence.
7. Set event-driven invalidation when new accounts/principals are created.
8. Assign reviewers to verify evidence and determine scoped status.
9. Restate prior reports with quality limitations where needed; never delete old versions.

### 33.4. Responsible Assurance Conclusion

> "The collector ran successfully yet covered only 10/12 production accounts, invalidating prior overall PASS results across full scope. Reconciliation uncovered a non-baseline privileged grant in account 11. Effective-permission assertions still require cross-account trust analysis. Full IAM program status is **not yet demonstrated**, alongside a finding for one confirmed violation."

Takeaway: **collector system health is a separate claim from IAM control effectiveness**.

## 34. Case Study 2: CI/CD Scan PASS While Production Lacks Verification

**Fictional context:** application `orders-api` has a pipeline building artifacts, running dependency scanning and SAST, generating reports, and saving `scan_status=PASS`. An executive dashboard uses this to conclude "all production releases passed security checks."

### 34.1. Collected Evidence

- Pipeline run `build-1200` on commit A has SAST PASS.
- Artifact digest A was pushed to registry.
- A production deployment runs digest B from a manual hotfix.
- Digest B has no matching scan record.
- A security job in another build was skipped by an optional rule.
- Old scan results lack tool/rules database versions.
- Collector joined solely on application name.

### 34.2. Flawed Conclusion

"Application has CI scan PASS" does not support "production runtime runs a release that passed security gates" if:
- Digests mismatch.
- Scan jobs were bypassed.
- Evidence is stale due to new vulnerability disclosures.
- Production deploy path went unchecked.

### 34.3. Proper Evidence Design

| Claim/Assertion | Evidence | Verification |
|---|---|---|
| Artifact built from approved source | Source commit, build provenance, signing | Verify identity/integrity per policy |
| Mandatory scans actually ran | Job status, rule/tool version, target digest | Never use overall pipeline success as proxy |
| No unauthorized gate skips | Required jobs, approval/exception records | Missing/skipped → NOT_TESTED or exception |
| Production runs the right artifact | Runtime image digest, deployment ID | Join on digest |
| Release remains baseline-compliant | Re-scan/re-evaluate on policy/vuln changes | Change-triggered revalidation |

### 34.4. Accurate Conclusion

> "Build A has a PASS scan for its respective scope and time. Production runs artifact digest B lacking valid scan evidence and traversed an unmonitored deployment path. Therefore the assertion 'all production artifacts passed security gates' is **UNKNOWN or FAIL for mandatory gate requirements**, depending on approved rules; scan A cannot be used to prove digest B."

## 35. Case Study 3: Silent Audit Collector Causes Lost Detection Evidence

**Fictional context:** the security team uses SIEM to evidence that IAM privilege changes across 8 accounts are audited. An automated hourly dashboard queries "violating IAM events" and reports 0 for two days.

### 35.1. Findings

- Collectors for two accounts had permissions altered and returned 403.
- Pipeline swallowed errors, writing an empty array as "no events."
- Reports failed to distinguish `0 events` from `0 records collected`.
- A critical IAM change occurred during the log gap.
- Events might remain in source retention yet went unbackfilled.
- No canary/heartbeat existed, leaving the report green.

### 35.2. Separating Three Conclusions

1. **Telemetry assurance:** audit coverage of 2/8 accounts is **FAIL or DEGRADED** per requirement, because mandatory sources were not collected.
2. **IAM control assessment:** if relying on audit events to conclude all privileged grants were checked, the 2-account scope is **UNKNOWN** until proper evidence is collected.
3. **Incident conclusion:** you cannot state "no malicious behavior occurred" during the source outage; investigate source history and record uncertainty.

### 35.3. Verified Remediation

- Restore collector access under least privilege.
- Add source-level error propagation and health checks.
- Reconcile expected accounts/actual events.
- Backfill from source retention where possible, preserving `event_time` and `ingested_at`.
- Run a controlled audit canary confirming delivery/fields.
- Re-evaluate affected reports and issue restatements.
- Add alerts when collectors see zero events/heartbeats within thresholds.
- Review privileged changes during the gap via independent sources.
- Close findings only after retesting and complete in-scope evidence.

**Never repaint the past as PASS if logs were irrecoverably lost.**

## 36. Practical Exercise: Designing an Automated Evidence Collection System

**Scenario:** a multi-tenant SaaS platform runs on cloud and Kubernetes with CI/CD, managed databases, IdP, SIEM, and a payment provider. The security team needs to automate assurance for **least privilege, tenant isolation, security logging, secure release, and DR**.

Fictional observations:

| Code | Observation |
|---|---|
| A | Asset registry lists 20 production services, yet collector knows only 18 |
| B | Cloud IAM inventory covers 9/10 accounts; the new account has an overly broad service role |
| C | K8s manifests are non-privileged, yet one runtime Pod runs privileged |
| D | Pipeline SAST PASSES for digest A; production deploys digest B |
| E | A CI security job is skipped while overall pipeline status stays success |
| F | Logging sources from 2/12 clusters failed for 36 hours |
| G | Evidence store holds artifact hashes, yet collector identity went unreviewed |
| H | Encryption config PASSES at snapshot; no negative key-access test exists |
| I | Backup jobs run daily; no DR restore tests exist for 4 critical services |
| J | Vendor report downloaded today, yet report period ended three months ago |
| K | A new release altered tenant authorization logic after the latest test |
| L | Dashboard shows "96% controls green" without reporting N/UNKNOWN |

### 36.1. Requirements

1. Design an **evidence specification** for at least 5 assertions, including scope, sources, mandatory fields, frequency, invalidation, and quality gates.
2. For A/B, define **population sources** and how to alert on expected vs observed without using the collector's self-discovered list as denominator.
3. For C, propose how to collect **desired and runtime state**, plus controller sources capable of recreating configurations.
4. For D/E, design the join **commit → build → scan → artifact digest → deployment → runtime** and handle skipped security jobs.
5. For F, determine statuses for logging controls and log-dependent claims; never equate missing logs with zero incidents.
6. For G, explain **what hashes prove and do not prove**, proposing added identity, provenance, and storage permissions.
7. For H, distinguish configuration snapshots from effective key-access tests.
8. For I, identify additional evidence needed to prove RTO/RPO and security gates.
9. For J, propose metadata to check before using a vendor report to support provider controls.
10. For K, design **change-triggered invalidation** and retesting for tenant authorization.
11. For L, propose an executive scorecard showing **record coverage, validated coverage, PASS, FAIL, UNKNOWN, NOT_COLLECTED, and source health**.
12. Create YAML for a collection run with `run_status: PARTIAL`, errors, and missing IDs.
13. Create a fictional dataset of 100 assertions: 85 with records, 70 PASS, 10 FAIL, 5 UNKNOWN, 15 NOT_COLLECTED; compute exact percentages and state limitations.
14. Write retry/backfill pseudocode handling pagination, rate limits, duplicates, and scope.
15. Design at least 8 collector test cases: 403, timeout, missing pages, wrong schema, stale timestamp, wrong environment, duplicate event, source recovery.
16. Write a 200–300 word assurance conclusion: what has sufficient evidence, what cannot yet be concluded, risks, and owned actions.

### 36.2. Self-Evaluation Hints

- **A/B:** missing population in collector → cannot claim full-scope PASS; finding an unauthorized admin grant is a separate **FAIL**.
- **C:** clean IaC/manifests do not refute a privileged runtime Pod.
- **D/E:** digest mismatch and skipped gates leave release assurance unsubstantiated.
- **F:** logging availability may FAIL; log-based claims become UNKNOWN.
- **G:** hashes do not prove source truthfulness.
- **H:** config snapshots are insufficient for effective-access assertions.
- **I:** backup job success does not mean RTO/RPO verified.
- **J:** a fresh `collected_at` does not change an old audit period.
- **K:** old evidence must be re-evaluated after security-relevant changes.
- **L:** dashboards must display denominators and untested states.

A strong submission includes **data models, quality gates, governance, and negative-path tests**, not merely lots of API integrations.

## 37. Common Mistakes

1. **Collecting data before defining assertions:** many files without knowing which claims they support.
2. **Counting HTTP 200 as control PASS:** transport success differs from security effectiveness.
3. **Fetching only assets the collector can access:** missing population is hidden.
4. **Unversioned baselines:** unclear which policy was checked against.
5. **Collecting desired state only:** runtime drift and controller bypasses are missed.
6. **Taking only period-end snapshots:** fails to prove controls operated throughout the period.
7. **Failing to separate event and ingestion times:** wrong conclusions on detection latency.
8. **Using screenshots as sole evidence for dynamic controls:** irreproducible.
9. **Not checking fields/schemas:** malformed records treated as valid.
10. **Not preserving source provenance:** artifacts difficult to audit.
11. **Using hashes as proof of accurate sources:** confusing integrity with correctness.
12. **Over-privileged collectors:** the assurance system becomes an attack target.
13. **Copying unnecessary PII/secrets:** creates privacy risks.
14. **Lacking expiration and invalidation:** stale PASS evidence persists indefinitely.
15. **Not reconciling populations:** new cloud accounts/clusters omitted.
16. **Not handling API pagination:** dropped pages while jobs report success.
17. **Not managing retries/idempotency:** double-counting findings, logs, and tests.
18. **Pulling scans from different artifacts:** joining on service name instead of digest.
19. **Dropping skipped tests from reports:** NOT_TESTED becomes false PASS.
20. **Not checking cloud IAM effective access:** direct policies are insufficient.
21. **Treating feature flags/configs as behavioral proof:** behavioral tests never ran.
22. **Not collecting audit source health:** 0 alerts read as safe.
23. **Not isolating vendor report scope:** customer controls assumed checked.
24. **Using report download date as audit period:** stale data looks fresh.
25. **Equating backup job success with verified DR:** no restore, RPO/RTO, or integrity proof.
26. **Storing raw data without parser versions:** evaluations cannot be reproduced.
27. **Overwriting FAIL evidence after fixes:** loses risk exposure history.
28. **Not keeping report snapshots/cutoffs:** last month's numbers silently shift.
29. **Not separating reviewer roles:** fixer signs their own PASS.
30. **Auto-accepting exceptions via technical rules:** bypasses risk approvals.
31. **Using overall rates as absolute safety thresholds:** a critical gate FAIL gets buried.
32. **Not distinguishing UNKNOWN from FAIL:** imprecise conclusions.
33. **Claiming 100% automation and skipping judgment reviews:** legal/threat scopes still need experts.
34. **Not protecting the evidence store:** audit data tampered with or deleted.
35. **No pipeline monitoring:** collectors die while dashboards stay green.
36. **Not tracking remediation retests:** collecting lots of evidence without reducing risk.

## 38. Automated Evidence Collection Implementation Checklist

### 38.1. Before Developing Collectors

- [ ] Every evidence specification links clearly to security objective, requirement, and assertion.
- [ ] Every assertion has expected scope/population and owner.
- [ ] Evidence sources are authoritative with documented limitations.
- [ ] Collector identities enforce least privilege and are audited.
- [ ] Data classification/minimization/retention are defined.
- [ ] Time semantics, baseline versions, and freshness policies are agreed.
- [ ] Plans exist for handling partial, missing, stale, and permission-denied cases.
- [ ] Scheduled/event-driven/CI pipelines match control behavior.
- [ ] Techniques link assets, releases, policies, and evidence IDs.
- [ ] Risks of the evidence pipeline itself have been reviewed.

### 38.2. During Collection and Evaluation Execution

- [ ] Raw observations carry provenance and collection run IDs.
- [ ] Schemas/fields/clocks/duplicates/quality are verified.
- [ ] Expected vs observed populations are reconciled.
- [ ] Failures and UNKNOWNs surface clearly, never silently dropped.
- [ ] Evidence store protects integrity and read access.
- [ ] Evaluators apply exact control/baseline versions, never hardcode PASS.
- [ ] PASS/FAIL/UNKNOWN attach to exact control instance/time scope.
- [ ] Change invalidation triggers re-collection/re-evaluation.
- [ ] Reports include denominators, cutoffs, data-source health, and limitations.
- [ ] Findings, owners, remediation, and retests are linked.

### 38.3. During Continuous Operations

- [ ] Monitor collector/source lag, schema drift, and API failures.
- [ ] Maintain canaries/reconciliation for critical sources.
- [ ] Audit version history of collectors, rules, and metric definitions.
- [ ] Review access/credentials and data copies in the evidence store.
- [ ] Re-run assessments after policy or security-relevant changes.
- [ ] Mark affected conclusions UNKNOWN/DEGRADED when sources drop.
- [ ] Preserve historical evidence and publish restatements when needed.
- [ ] Measure record coverage, validated coverage, and verified PASS separately.
- [ ] Escalate high-risk findings per risk policy.
- [ ] Accountable staff can explain and reproduce every conclusion.

## 39. Summary

**Automated evidence collection** shifts security assurance from **pre-audit document scrambles** to **continuous observation, verification, and response**. Yet automation's value lies not in artifact volume or job frequency; it lies in producing **evidence for the right target, right security assertion, right policy/baseline, right time, complete and from trusted provenance**.

In `SECURITY_SECURITY_ASSURANCE`, the verification chain must stay intact: **business/security objective → requirement → control instance → assertion/test → evidence specification → collector → provenance/quality → evaluation → scoped assessment → finding/remediation → re-test**. When collectors lose permissions, log sources fail, new assets go unonboarded, or evidence expires, the proper outcome is **UNKNOWN/NOT_TESTED and remediation action**, not a green PASS dashboard.

A mature automated evidence collection system knows how to **collect data**, but more importantly knows **when data is insufficient to conclude**, **how to substantiate conclusions**, **how to protect evidence**, and **how to update assurance after every material security change**.
