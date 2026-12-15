# Control Evidence: Control Evidence in Security Assurance

## 1. Why Does a Security Control Need Evidence?

Consider three claims engineering teams often make during a security assessment:

- “All admin accounts have MFA enabled.”
- “Customer data cannot be accessed across tenants.”
- “The system has backups, so it can recover from ransomware.”

These statements sound positive, yet are **insufficient to form a conclusion**. They fail to answer which accounts are in scope, in which environment the configuration is active, which access paths were tested, when recoverability was measured, and who verified the results.

Suppose an enterprise enabled MFA for regular admin accounts yet missed break-glass accounts; authorization integration tests checked only the GET API and skipped export; daily backup jobs reported success while the last restore drill failed due to missing decryption keys. The mere presence of controls does not ensure **security objectives are met within the scope needing protection**.

**Control evidence** consists of information, records, test results, configurations, documents, or artifacts with an identifiable origin, used to **support or refute conclusions** about the design, implementation, and operating effectiveness of a security control.

In the **Control framework** chapter of the **SECURITY_SECURITY_ASSURANCE** module, control evidence bridges:

1. **Risk scenarios** and security objectives to achieve.
2. **Security requirements** and controls selected from frameworks or baselines.
3. **Testing, monitoring, and audits** evaluating design/operation.
4. **Findings, remediation, retests**, and residual risk assessment.
5. **Continuous security assurance** across development and operations.

> **A documented control differs from an implemented control; an implemented control differs from a control with evidence of effective operation.** A credible assurance record must clearly distinguish these three states.

### Core Question

Do not merely ask “is there a green MFA-enabled screenshot?”, ask: “**Which in-scope privileged identities are protected by MFA via which mechanism and version, during which period, with what exceptions, and what checks show no bypass paths remain?**”

## 2. Distinguishing Control, Assertion, Artifact, Evidence, and Conclusion

These terms are related yet not synonymous:

| Concept | Meaning | MFA Example |
|---|---|---|
| **Security control** | Organizational, technical, or procedural measure addressing a risk/objective. | Mandatory MFA for administrative access. |
| **Control objective** | Protective outcome to achieve, with scope and conditions. | Admin accounts cannot interactively access via standard paths using passwords alone. |
| **Claim / assertion** | Statement requiring proof. | “All in-scope interactive admin accounts enforce MFA per policy.” |
| **Artifact** | Collected file, configuration, report, log, or record. | Identity Provider policy export, sign-in report, account list. |
| **Control evidence** | Artifact **placed in the context of a claim**, with provenance and evaluated support level. | Policy export reconciled against admin population, exceptions, and live-path login tests. |
| **Test of control** | Method to test design or operation against predefined criteria. | Test privileged user lacking MFA, including bypass paths. |
| **Assessment finding** | Discovered non-conforming condition or insufficient evidence. | One admin account sits outside policy, or evidence covers too short a period. |
| **Assurance conclusion** | Scoped determination grounded in argument and evidence. | “MFA operates on 27/28 tested accounts; 1 open exception.” |

**A file may be an artifact without serving as sufficient evidence for the claim under review.** For example, a UI screenshot showing “MFA enabled” does not prove service accounts, break-glass accounts, or legacy access paths are protected.

Conversely, evidence can **refute a claim**: a successful login test without MFA is adverse evidence that must enter the assessment, not a reporting error to discard.

### Statuses to Distinguish in Reports

- **Implemented:** a measure has been deployed according to current information.
- **Design assessed:** design was evaluated against requirements and scenarios.
- **Operating tested:** the control underwent operational testing for a specific period and scope.
- **Effective within scope:** meets criteria in the verified portion, with stated limitations.
- **Partially effective / failed:** evidence shows the control fails partially or wholly.
- **Not tested / insufficient evidence:** lacks basis to conclude; **must never auto-convert to PASS**.
- **Not applicable:** valid argument that the requirement does not apply to the defined scope.
- **Exception:** an exception decision approved under proper authority; **does not mean the control passes**.

## 3. Frameworks Provide Requirements; Evidence Proves Application

A **control framework** offers structure to select, organize, and track protective objectives or measures. Depending on purpose, an organization may reference:

| Reference Source | Typical Usage | Notes When Building Evidence |
|---|---|---|
| **ISO/IEC 27001** | Managing information security at management-system level; selecting and operating appropriate controls. | Define ISMS scope, risks, selected controls, and operational records; do not assume one document proves all controls work. |
| **ISO/IEC 27002** | Guidance on practicing information security controls. | Translate guidance into testable requirements aligned with real systems and data. |
| **NIST SP 800-53** | Catalog of security/privacy controls supporting system design and assessment. | Select right controls, enhancements, and parameters per org baseline/tailoring; trace test scope. |
| **NIST Cybersecurity Framework (CSF)** | Organizing cybersecurity governance and outcomes by function/outcome groups. | An outcome typically requires multiple controls/evidence; an outcome is not itself a concrete tech config. |
| **CIS Controls / Benchmarks** | Structured hardening practices and safeguards. | Scan results must tie to benchmark version, OS/asset, profile, and exceptions. |
| **SOC 2** | Reporting assessment of a service organization against trust criteria within a defined scope. | Evidence must match system description, controls, and assessment **period**; do not treat a vendor report as proof all customer configs are right. |
| **PCI DSS** | Requirements for protecting payment data within applicable scope. | First determine data flows and relevant scope; check requirements and testing methods per the actually applicable version. |

Versions, clauses, document licensing, and applicable obligations must be verified from organization-approved sources. The table above **distinguishes framework roles**, without asserting any standard automatically binds every system.

### Mappings Require Argument, Not Just Labels

For instance, a control “Object-level authorization for Invoice API” may support multiple access-control and data-protection requirements. However:

- Mapping a control to a framework **does not prove** it is implemented.
- A passing test for GET invoice **does not prove** edit, delete, export, or batch rights are handled.
- One control can support **multiple requirements**, yet each claim must check scope and uncovered portions.
- One requirement may need **multiple controls**: IAM policy, business permission checks, periodic reviews, and monitoring.

Therefore maintain a **control mapping register** with linkage rationale, owners, and versions. Never use a checkbox mapping sheet as the sole evidence.

## 4. The Claim – Argument – Evidence (CAE) Model

One way to present assurance is **Claim – Argument – Evidence**:

- **Claim:** what is the organization asserting, in which scope/version/period?
- **Argument:** why do control mechanisms and checks suffice to support the claim?
- **Evidence:** which real artifacts show each step of the argument holds or fails?

### Data Access Claim Example

**Claim:** “In release 2.8, in-scope invoice read endpoints allow users to retrieve **only invoices of tenants they are authorized for**, even when knowing another tenant's ID.”

**Argument:** “The principal's tenant comes from verified identity data; queries and authorization check tenant/object; positive and negative tests cover listed roles and endpoints; tested build matches deployed build.”

**Evidence:**

1. Versioned API inventory listing in-scope endpoints.
2. Role/tenant/action matrix approved by business/data owner.
3. Code/config of authorization enforcement points.
4. Allowed and **disallowed** integration tests, with assertions that data state is not disclosed.
5. CI results linked to commit, artifact/release, and deployment evidence.
6. Untested cases, exceptions, and open findings.

If the export endpoint remains untested, do not broaden the claim to “**all invoice data** is protected across all access paths” merely because GET tests passed.

~~~mermaid
flowchart LR
    A["Risk scenario + security objective"] --> B["Requirement / control"]
    B --> C["Scoped and time-bound claim"]
    C --> D["Argument on protective mechanisms"]
    D --> E["Test / observation / artifact"]
    E --> F["Assessment: sufficient, missing, adverse"]
    F --> G["Finding / remediation / residual risk"]
    G --> H["Retest + decision"]
    H --> E
~~~

**Distinguishing raw evidence from assessment opinion:** a test report showing PASS is observational data; concluding the **overall control is effective** is an additional judgment valid only once coverage, period, and adverse cases are weighed.

## 5. Design Effectiveness and Operating Effectiveness

A control can be well designed yet not run, or run consistently yet **fail to address the right risk**.

### 5.1. Design Effectiveness: Is the Control Properly Designed?

Evaluate:

1. Does the control address the **right security objective and threat scenario**?
2. Does control scope cover relevant assets, accounts, and data paths?
3. Are there **trusted inputs**, clear decision logic, fail-safe defaults, and appropriate separation of privilege?
4. Are there owners, operators, execution frequency, and an exception process?
5. Is there a way to **detect when the control stops working** and handle that detection?

For example, a “quarterly access review” design may omit revoking unneeded rights. Even if staff hold meetings on time, that design is insufficient to ensure privileges are resolved.

### 5.2. Operating Effectiveness: Does the Control Actually Operate?

Evaluate:

- State and behavior **over the period needing confirmation**, not just a single moment.
- Are relevant populations fully covered?
- Do authorized personnel execute the activity at the right cadence and act on exceptions?
- Are results reproducible and independently verified to an appropriate degree?
- Is there evidence testing **failure paths and unsafe conditions**?

For instance, a system mandates MFA for all admins yet retains a legacy login path: a correct policy on the primary UI does not prove operating effectiveness for protecting **all in-scope login paths**.

### 5.3. Control Configuration vs. Control Outcome

| Situation | Design / Configuration Evidence | Operating / Outcome Evidence |
|---|---|---|
| Admin MFA | Policy, group/account list, login flow diagram. | Tests of each critical path, auth events, and exception reviews. |
| Multi-tenant authz | Access matrix spec, code review, policy. | Negative tests for tenant B, export/edit/batch, and corresponding production checks. |
| Backups | Backup schedule, storage, encryption, and retention. | Restore drill measuring RTO/RPO, post-restore data reconciliation. |
| Security logging | Event contract and pipeline diagram. | Source→SIEM event tests, alerts, log-loss handling, and access-permission checks. |
| Vulnerability management | Scan policy, fix SLAs, scanner coverage. | Scope report, findings/statuses, verified patches, and retests. |
| Change control | Approval workflow and review requirements. | Period change samples with approvals, tests, deploys, and post-checks. |

Never treat “dashboard exists” as sufficient evidence for **both design and operation**.

## 6. Common Types of Control Evidence

Evidence must fit control type and testing purpose. An evidence set may combine:

| Type | Typical Artifacts | Value | Limitations to Note |
|---|---|---|---|
| **Documentary** | Policies, standards, runbooks, risk registers, role matrices. | Proves design rules, accountability, and approvals. | Does not itself prove the activity took place. |
| **Configuration** | IAM policies, cloud configs, KMS settings, network rules, IaC. | Establishes design or deployment state at a specific point in time. | May miss effective access, bypass paths, or drift over time. |
| **Transaction / audit record** | Provisioning logs, policy changes, deploy events, request logs. | Supports tracing actions, timestamps, and outcomes. | Logs may drop, have skewed clocks, or lack provenance. |
| **Test evidence** | Integration/security tests, pentests, restore drills, failover exercises. | Demonstrates behavior under test conditions. | Limited to tested scope, version, data, and environment. |
| **Monitoring / operating record** | SIEM alerts, telemetry, ingestion health, SLIs, dashboard history. | Verifies continuous operation and deviation detection. | Signals exist only while monitoring sources function. |
| **Review/approval evidence** | Access review minutes, change sign-offs, audit reviews, risk decisions. | Proves a governance process occurred. | A signature alone does not prove content was reviewed accurately. |
| **Independent assessment** | Audit/pentest reports from qualified parties, attestations. | Adds confidence depending on scope, method, and independence. | Must inspect period, exceptions, and in-/out-of-scope systems. |
| **Physical / operational observation** | Controlled walkthroughs, alert-trigger tests, drills. | Confirms the control is operating. | One observation does not represent the entire period. |

### Direct Evidence vs. Indirect Evidence

**Direct evidence** tests closest to what must be proven—for example, testing that a tenant A user cannot download a tenant B file.

**Indirect evidence** supports only indirectly—for instance, an enterprise policy requiring authorization checks or developer training results. Both can complement each other, yet indirect evidence rarely replaces a targeted behavioral test.

When selecting evidence, ask **what could still be wrong even if this artifact is completely accurate?** That question usually exposes gaps needing further checks.

## 7. Evidence Quality: Sufficient, Relevant, Reliable, and Current

A large evidence repository does not equal high assurance. Quality must be judged by clear criteria:

| Criterion | Assessment Question | Failing Example |
|---|---|---|
| **Relevance** | Does the artifact support the stated claim and risk? | Using sign-in logs to prove per-invoice read authorization. |
| **Sufficiency** | Is the evidence set enough to conclude, across sources and scope? | One MFA screenshot representing hundreds of accounts. |
| **Completeness** | Were full population, endpoints, regions, and exceptions included? | Omitting export APIs and service accounts. |
| **Accuracy** | Are fields, measurements, outcomes, and scope right? | “Restore succeeded” report that only booted the VM without checking data. |
| **Reliability** | Are source, collection mechanism, and tamper resistance controlled? | Manually edited CSV with no source trail. |
| **Freshness** | Matches current version, timeframe, environment, and post-change state? | Tests run prior to switching Identity Providers used for new production. |
| **Repeatability** | Are inputs, run steps, expected criteria, and environment recorded? | “Tested manually, looked fine” with no recorded steps. |
| **Integrity** | Are artifacts protected against tampering and traced across handoffs? | Report edited directly without version history. |
| **Independence** | Does the reviewer have competence and risk-appropriate separation? | Person fixing a critical bug self-signs off with no mandatory review. |
| **Confidentiality** | Do records expose secrets, PII, or attack paths to unauthorized parties? | Uploading logs with customer tokens to a shared drive. |

### Evidence Gap vs. Control Failure

If test records were not saved or logging broke, **insufficient evidence** can be an assurance finding even though the control may still be running. If a test confirms a user read unauthorized data, that is **evidence of control failure**. The two cases demand different actions:

- **Evidence gap:** add checks/monitoring/collection; remain cautious with conclusions.
- **Control failure:** contain unsafe state, assess impact, fix root cause, retest, and update risk.

Never “patch” a control failure merely by adding paperwork or flipping a dashboard to PASS.

## 8. Scope, Population, Period, and Testing Frequency

When an auditor asks about a control across a quarter, a configuration from the last day of the quarter may not prove what happened **throughout the quarter**.

### 8.1. Point-in-Time vs. Period-of-Time

- **Point-in-time:** verifying state at one moment, e.g., bucket permissions at 16:00 on assessment day.
- **Period-of-time:** examining whether the control operated across an interval, e.g., all privilege grants/revokes in the quarter.

A **snapshot** suits proving state at a fixed point. To prove continuous operation over a quarter, you may need change audits, job histories, event logs, periodic observations, and exception records.

### 8.2. Population and Sample

**Population** is the complete set of in-scope units the claim addresses: admin accounts, privilege grants, endpoints, backup jobs, buckets, production changes, or alerts. A **sample** is the subset selected for detailed testing.

For example, IAM had 600 privilege changes in the quarter. Inspecting 30 changes and finding all 30 properly approved is useful evidence **for those 30 cases**, yet **does not automatically prove 600/600 complied**. Sampling methodology, exception-evaluation rules, and confidence levels must match the audit purpose.

When using samples, document:

1. How the **population source** was checked for completeness.
2. **Selection criteria**: random, high-risk, spread across time/teams, or judgmental.
3. **Sample size and rationale**; never fabricate one universal number for all controls.
4. **Attributes checked**, PASS/FAIL criteria, and handling of missing artifacts.
5. **Exceptions and deviations** found; how testing expands upon signs of systemic issues.
6. **Conclusion limits**, never exaggerating sample results to the whole population.

Never treat dashboard counts as a full population if the dashboard itself omits out-of-pipeline changes or accounts in a secondary Identity Provider.

### 8.3. Control Frequency and Evidence

A control operating **on every transaction** requires different evidence from a **periodic access review**. A quarterly review document may prove one review occurred in the quarter, yet does not prove every access request was approved prior to grant.

Align evidence with **control frequency, acceptable exposure window, risk level, and system volatility**.

## 9. Control Evidence Lifecycle Management Process

Evidence should not be scrambled together a week before an audit. A mature program manages it from requirement definition until evidence expires.

~~~mermaid
flowchart TD
    A["Control objective + framework mapping"] --> B["Define claim, scope, period"]
    B --> C["Evidence plan + owner + criteria"]
    C --> D["Collect / generate safely"]
    D --> E["Validate completeness, origin, freshness"]
    E --> F{"Sufficient to support claim?"}
    F -- "No" --> G["Finding / evidence gap / escalation"]
    G --> C
    F -- "Yes" --> H["Protect, index, link to control"]
    H --> I["Review and assurance conclusion"]
    I --> J["Monitor changes, expiry, retention"]
    J --> K{"Change invalidates evidence?"}
    K -- "Yes" --> C
    K -- "No" --> J
~~~

### Step 1 — Define Control and Verification Question

Take security requirements and framework mappings as inputs. Clearly state **claim**, scope, frequency, owner, and what conditions refute the claim.

For instance, “Backups are restorable” must record recovery scenarios, data types, environments, RTO/RPO, and verification results, rather than just “Backup enabled.”

### Step 2 — Build an Evidence Plan

Select artifacts to collect, accountable parties, source systems, verification methods, timing, and protection measures. If evidence contains sensitive data, design redaction and access controls upfront.

### Step 3 — Collect From Authoritative Sources

Prefer API exports or test results carrying **timestamp, source, scope, run ID, and version**. Screenshots may be used where appropriate, though images lacking verifiable provenance can be weaker than version-controlled configs and test reports.

### Step 4 — Inspect and Reconcile

Verify the population, compare state against criteria, and check failures and exceptions. For automated pipelines, watch for collector errors, permission failures, schema drift, and stale data.

### Step 5 — Store and Link

Link evidence to control ID, asset, risk, release, period, and assessor. Restrict edit/delete permissions, grant access on a need-to-know basis, and ensure auditors can view **authorized versions**.

### Step 6 — Form Bounded Conclusions

Conclusions state **PASS/FAIL/PARTIAL/NOT TESTED**, rationale, covered scope, period, and findings. If reliability is lacking, downgrade assurance; never rubber-stamp “Complete.”

### Step 7 — Refresh, Retain, and Retire

When versions/configs/data sources change or retention expires, evidence must be revisited. Retention policies govern when to purge or preserve per obligations/incident records; do not store all sensitive logs indefinitely out of fear of losing evidence.

## 10. Evidence Metadata: Records Must Be Traceable

An evidence record may include:

| Attribute | Meaning |
|---|---|
| **evidence_id** | Stable ID enabling referencing and versioning. |
| **control_id / requirement_id** | Specific clause being substantiated. |
| **claim and test_objective** | Explicit statement and test condition. |
| **scope** | Systems, assets, environments, roles, tenants, APIs, regions, and exclusions. |
| **assessment_period / collected_at** | Assessment period and collection timestamp. |
| **source / producer** | System, person/tool generating evidence, and retrieval mechanism. |
| **methodology / population / sample** | Testing approach and examined units/sample. |
| **expected vs observed** | Required criteria and observed outcomes. |
| **result / limitations** | PASS/FAIL/PARTIAL/NOT TESTED and limiting conditions. |
| **artifact_ref / integrity_info** | Access-controlled path, version, and integrity checks where needed. |
| **owner / reviewer** | Control owner, collector, and assessor. |
| **finding_id / remediation_ref** | Links to deviations, fix plans, and retests. |
| **retention / classification** | Protection tier and evidence retention period. |

### Illustrative Evidence Record YAML

The example below illustrates only a learning record structure, **not lesson metadata or a mandatory tool schema**:

~~~yaml
evidence_id: EVID-AUTHZ-INVOICE-2026-011
control_id: CTRL-INVOICE-OBJECT-AUTHZ
requirement_id: REQ-DATA-TENANT-ISOLATION
framework_mappings:
  - "Internal access control standard"
claim: >
  In-scope invoice read operations reject principals
  from an unauthorized tenant.
scope:
  service: "invoice-api"
  release: "2.8"
  environment: "test and verified production deployment"
  endpoints:
    - "GET /api/invoices/{id}"
  exclusions:
    - "Bulk export is assessed under a separate test"
assessment_period:
  from: "2026-11-20"
  to: "2026-11-28"
collection:
  timestamp: "2026-11-28T02:00:00Z"
  producer: "authorized-ci-security-test"
  test_run: "run-8421"
  source_revision: "example-commit-id"
test_method:
  positive: "Tenant A reads authorized invoice A"
  negative: "Tenant A cannot read invoice B"
  expected: "No unauthorized invoice content returned"
observed:
  positive: "PASS"
  negative: "PASS"
result: "PASS within stated scope"
artifact_ref: "restricted-evidence-repo/authz/run-8421"
integrity_reference: "Managed artifact version, validated by repository"
limitations:
  - "Export endpoints have separate open assessment"
control_owner_role: "Invoice Service Owner"
assessor_role: "Security Assurance"
review_status: "Reviewed for stated scope"
reassessment_triggers:
  - "Authorization logic or tenant model changes"
  - "New invoice data access path"
~~~

All IDs, timestamps, paths, results, and entities in this sample are **illustrative assumptions**, not real test reports. In real projects, store actual artifacts, test runs, deployment versions, and review decisions.

### A File Path Alone Is Not Enough Evidence

A URI to an evidence repository can break, have altered contents, or lose read access. Evidence management systems should verify existence, version, source, and artifact status, while enabling properly authorized reviewers to inspect content per policy.

## 11. Preserving Integrity, Provenance, and Chain of Custody

When a security control is suspected of failing, evidence may be used in incident investigations, internal reviews, independent audits, or disputes. **Origin and integrity** become especially critical.

### 11.1. Provenance: Where Did the Evidence Come From?

Identify:

- Which system generated the artifact, in which environment/version.
- Which human or service identity collected it and via what mechanism.
- What filtering, masking, parsing, or format conversion the raw data underwent.
- How **event occurrence time** is distinguished from **collection/upload time**.
- By what query or test method the evidence can be reproduced.

If logs are exported from a SIEM, verify whether the SIEM ingests completely from all sources; a CSV export does not itself prove upstream completeness.

### 11.2. Integrity: Has the Evidence Been Altered?

Measures may include write/delete access controls, versioning, retention locks, storing originals separately from redacted copies, hash/signature verification where suitable, and audit logging of access or edits.

**Hashes alone do not prove provenance or completeness.** If a reference hash was computed after a file was altered or left unprotected, hash matching cannot prove the original file was valid. To add value, govern when and by what trusted source the reference value is generated.

### 11.3. Chain of Custody

For investigative artifacts requiring high confidence, record **who collected it, timestamp, tool, scope, custody storage, who accessed it, every copy/transfer, and integrity checks**. Do not assume every routine audit screenshot needs full forensic chain of custody; protection rigor must be **proportionate to risk and intended use**.

### 11.4. Protecting Data Within Evidence

Evidence can contain PII, secrets, network topology, exploit paths, and customer logs. You must:

- Restrict access by role and business need.
- Minimize content, using samples/synthetic data, masking, or pseudonymization where appropriate.
- Never place passwords, access tokens, private keys, or unneeded sensitive data into evidence.
- Keep separately protected originals when required for investigation, and record transformations on redacted copies shared externally.
- Govern retention, backups, exports, and sharing with assessors or vendors.

Redaction reduces exposure yet can **remove attributes needed for assessment**. Determine which fields reviewers must see, plus a protected source for verification when needed.

## 12. Case Study A: Multi-Tenant SaaS Authorization Evidence

### Context

A SaaS invoicing platform serves multiple enterprises. A security requirement states: **principals of tenant A must not read, edit, or export invoices of tenant B**.

Engineering states “Authorization is implemented at the API Gateway”; security testing discovers a bulk-export endpoint uses an over-privileged service account and skips tenant checks.

### Step 1 — Define Claim and Scope

**Unproven broad claim:** “Cross-tenant access does not exist anywhere in the system.”

**Testable claim:** “For the listed invoice GET/PATCH endpoints in the release, authorization denies unauthorized tenant requests; exports are evaluated on a separate path.”

Scope must state release, environment, actors/roles, endpoints, data, caches, batches/workers, and out-of-scope paths. Relying only on gateway tests misses **direct service calls, background jobs, or object storage**.

### Step 2 — Create Verification Checks

| Test ID | Condition | Expected | Required Evidence |
|---|---|---|---|
| **TEN-01** | User A reads authorized invoice A. | Succeeds, data within scope. | Test run and controlled expected data. |
| **TEN-02** | User A reads invoice B of another tenant. | Denied, no B content leaked. | Negative test, redacted response. |
| **TEN-03** | User A modifies invoice B. | Data unchanged; event audited if required. | Test, DB reconciliation, and audit log. |
| **TEN-04** | User lacking export rights creates job. | Denied; no file created. | API/job test and object store state. |
| **TEN-05** | Worker receives event with tampered tenant. | Does not export out-of-scope data. | Replay/tamper test, service account permissions. |
| **TEN-06** | User B knows A's export file URL. | Cannot download file; authorization enforced on real path. | CDN/storage/link test and access logs. |
| **TEN-07** | Expired token/permission. | Unauthorized access does not persist. | Session, cache, and revocation policy tests. |

**Concluding evidence:** version-matched test results, coverage inventory, authorization code reviews, service account permissions, environment config, and confirmed deployed release.

### Step 3 — Evaluate Conflicting Results

If TEN-02 passes while TEN-04 fails, the conclusion cannot be “Authorization PASS” for all data. Split it:

- The GET control has effectiveness evidence within tested scope.
- The bulk-export path has a **control failure** and data-disclosure risk.
- Containment/remediation, testing all similar paths, and assessing impacted data are required.

### Step 4 — Retest and Update Residual Risk

Engineering fixes export authorization in the service/worker, adds negative tests, and scopes down the service account. The assessor confirms commit/release, deployment, and re-runs affected cases. The **likelihood** of unauthorized access may drop once the control is proven effective; **impact if leakage still occurs** does not necessarily drop unless scope/consequence limits are evidenced.

Never treat a “Done” ticket or merged PR as operating effectiveness evidence; you must **read results from the exact target environment version**.

## 13. Case Study B: Cloud Storage and Configuration Evidence

An organization has many buckets storing customer data. Control objective: “No sensitive production bucket allows public read outside approved exceptions.”

### Evidence Plan

1. **Population:** bucket list from cloud inventory, reconciled across accounts/projects/regions and data classification.
2. **Control design:** policy and baseline defining non-public configuration and exception workflow.
3. **Point-in-time test:** read effective public-access settings and IAM/bucket policies on each in-scope bucket.
4. **Period test:** policy change logs, IaC deployments, and config drift alerts covering the relevant interval.
5. **Negative test:** use an unprivileged identity to verify a legitimate test object cannot be fetched in an authorized environment.
6. **Response evidence:** if public access is found, record finding, correction, readback, and exposure window assessment.

### Why Can “Bucket Private = PASS” Be Wrong?

- Inventory omitted a project holding sensitive data.
- The main bucket is private, yet a CDN, signed link, or IAM grant opens another access path.
- The audit snapshot ran right after a manual fix; **it does not prove the entire prior month**.
- The control can only prove **current state**, not conclude data was never exfiltrated.
- Storage evidence does not prove sensitive data was properly classified in the data catalog.

### Bounded Claim

“Production buckets reconciled in inventory at assessment time do not permit public read via inspected configuration paths; CDN paths and period changes are assessed separately.” This narrow claim is far more credible than “cloud is completely secure.”

## 14. Case Study C: Backup and Restore Evidence

**Control objective:** critical transaction data can be recovered after data loss or ransomware within business-owner-approved recovery targets.

Operations provides a report “Backup job SUCCESS 100%.” That is evidence **the backup job reported completion**, not evidence **it can restore with intact data**.

### Test Scenario

| Component | Question | Evidence |
|---|---|---|
| **RPO** | How far back at most can data roll based on recovery points? | Actual recovery point, latest transactions, reconciliation. |
| **RTO** | How long does restoring the service take per business definition? | Drill timeline from kickoff until transactions resume. |
| **Integrity** | Is restored data consistent with a valid state? | Row-count checks, checksums/business control totals, transaction tests. |
| **Secrets/keys** | Can copies be decrypted and used if primary accounts are lost? | Key access drills, permission recovery per procedure. |
| **Isolation** | Could backups be deleted/encrypted alongside the primary incident? | Permission reviews, fault domains, immutable settings if used, delete-permission tests. |
| **Recovery repeatability** | Are there instructions, owners, and multi-drill evidence? | Runbook version, drill history, unresolved issues. |

### When the Test Fails

Suppose restore fails due to a missing decryption secret key. The control protecting backup data may still work, yet the claim “recoverable” **fails**. The team must open a finding, fix key/procedure management, rerun the drill, and confirm usable data.

**Do not flip the report to PASS** simply because backups ran again. Residual risk for data loss/disruption must be updated based on real recovery capability.

## 15. Evidence Automation and Continuous Security Assurance

Periodic manual collection makes evidence stale quickly, loses context, and burdens operations. **Evidence-as-code / continuous control monitoring** turns scoped checks into repeatable jobs traced by run and alerting on condition changes.

### Reference Architecture

~~~mermaid
flowchart LR
    A["Risk + Control register"] --> B["Control tests / evidence contracts"]
    C["CI/CD + IaC"] --> B
    D["Cloud/IAM/DB/Logs"] --> E["Evidence collectors"]
    B --> E
    E --> F["Normalize + validate provenance"]
    F --> G[("Protected evidence repository")]
    G --> H["Control dashboards / Review"]
    H --> I["Finding / remediation / risk decision"]
    I --> B
    J["Change events / expiry monitor"] --> E
~~~

### Requirements for an Automated Evidence Collector

- Use only **minimum required read permissions** to fetch evidence, avoiding excess secret collection.
- Record **source, timestamp, environment, account/region, API version, and collector version**.
- Handle **missing sources / failed queries / partial pagination** instead of defaulting empty results to PASS.
- Ensure inventory and mappings do not drop new sources; monitor asset-count drift.
- Separate **observed state** from **expected policy**, emitting results with reasons.
- Include retries, alerts, and post-checks when collectors stop running.
- Store evidence with retention, access controls, redaction, and version history.
- Provide a way to **replay or re-verify** when auditors question results.

### Pseudocode Example Checking Public Access

This snippet illustrates control logic, **not a ready-to-use cloud script**:

~~~text
assets = inventory.list_in_scope(classification="Confidential")
if assets.status != COMPLETE:
    record("INSUFFICIENT_EVIDENCE", reason="Inventory not complete")
    stop_assessment()

for asset in assets:
    response = cloud.read_effective_access_policy(asset)
    if response.failed or response.incomplete:
        record(asset, "NOT_TESTED", reason=response.error)
        continue

    exception = exceptions.find_active_for(asset)
    if response.public_read_enabled and not exception.valid:
        record(asset, "FAIL", observed=response.safe_summary)
        create_finding(asset, owner=asset.control_owner)
    elif response.public_read_enabled and exception.valid:
        record(asset, "EXCEPTION", approval=exception.reference)
    else:
        record(asset, "PASS", checked_at=response.timestamp)

publish_results_with_scope_version_and_artifact_refs()
~~~

What matters is not tool syntax, but **never turning collection errors into PASS** and preserving links among population, results, exceptions, and raw evidence.

### CI/CD and Production Are Two Distinct Evidence Sources

A policy-as-code test in a pull request verifies IaC lacks public settings in the checked portion. It **does not prove** production was not manually edited, no assets sit outside IaC, or other grant paths do not open access.

Combine **shift-left pre-deploy checks** with **live operational state verification**, matched to risk level and observability.

## 16. Sampling and Deviation Evaluation Methods

When a control runs thousands of times per period, inspecting every instance can be hard. Organizations need sampling methods proportional to risk, or 100% automated checks for feasible properties.

### Example: Granting Privileged Access

Initial population: 600 privilege grant events in the quarter. Sample 30 events across multiple weeks, app groups, and privilege tiers. Outcome: 28 had full approvals, 2 lacked pre-grant approval evidence.

**Do not conclude:** “Only 2/30 failed, so the exact enterprise failure rate is 6.67%.”

**Conclude:** “Across 30 events selected per the stated methodology, 2 cases lacked approval evidence; we must evaluate whether the deviation is systemic and its impact on population conclusions.”

Next actions may include:

1. Verify whether those two cases truly lacked approval or artifacts were misplaced.
2. Inspect current privileges and consequences if privileges were wrongly granted.
3. Expand the sample or inspect the entire group sharing those traits per risk assessment.
4. Assess process/automation root cause, fix, and retest.
5. Never draw conclusions exceeding evidence and applicable audit criteria.

### Do Not Confuse Coverage With Quality

Checking 100% of buckets with a config scanner **does not mean** all data-sharing paths were checked if the scanner ignores CDNs or signed URLs. Checking 30 cases under sound sampling alongside effectiveness tests can yield stronger evidence for a specific claim than a 100% table built on flawed data.

## 17. Audit Evidence Requests and Evidence Packs

An audit often asks to substantiate **which control, in which system, over which timeframe, and why the conclusion holds**. Preparing evidence packs by control is far more effective than each team dumping an unindexed folder.

### Recommended Evidence Pack Structure

1. **Cover sheet:** scope, assessment period, control ID and owner, framework mappings.
2. **Control narrative:** objective, mechanism, accountability, frequency, and enforcement points.
3. **Evidence index:** list of artifacts, timestamps, sources, versions, and access links.
4. **Population/method:** population sources, sampling criteria, and completeness checks.
5. **Results:** tests, expected/observed comparisons, exceptions, and failures.
6. **Findings/remediation:** findings, impact, plans, owners, and retests.
7. **Assurance conclusion:** bounded conclusion and related residual risk/approvals.

### Evidence Request Example

**Request:** “Prove the offboarding access revocation process operated during Q3 across in-scope systems.”

**Insufficient:** sending an HR policy “must revoke within 24 hours” and one screenshot of a user disabled today.

**What to inspect:** population of departing employees and identity state changes in Q3, list of related apps/privileges, actual request/revocation timestamps, tests or reconciliations per approved method, late/exception cases, remediation proof, and post-departure residual access.

If a SaaS tool lacks revocation history logs or sits outside central IAM, **state the gap** and evaluate impact rather than claiming “HR approved it.”

### Evidence Is Not Certification

A solid evidence pack lets an assessor draw conclusions **within tested scope**; it does not itself issue an ISO certificate, SOC 2 report, or prove compliance with all obligations. Formal outcomes depend on the applicable standard, assessor qualifications, methods, and formal processes.

## 18. Managing Findings, Exceptions, and Retests

Evidence does not just polish reports. When it reveals missing controls, faulty operation, or insufficient evidence, a **handling path is needed until resolved or risk is decided under proper authority**.

### Issue Classification

| Situation | Record As | Resolution Path |
|---|---|---|
| Control absent yet requirement applies. | Control design/implementation gap. | Design/implement, assess risk, and test. |
| Control exists yet fails to operate right. | Operating effectiveness failure. | Contain, fix, re-verify, find root cause. |
| Insufficient evidence to conclude. | Evidence gap / NOT TESTED. | Check collection, sources, coverage, run appropriate tests. |
| Passes in narrow scope yet other paths unchecked. | Partial coverage. | Narrow claim or expand assessment. |
| Valid approved exception exists. | Exception with risk decision. | Verify scope, expiry, compensating controls, review triggers. |
| Fix tested passing yet production un-updated. | Remediation pending deployment/verification. | Confirm production release and retest real scope. |

### Closed-Loop Process

**Finding → Owner → Priority → Treatment plan → Implementation → Re-test → Evidence review → Residual risk decision → Monitoring.**

The milestone **“code merged”** does not equal **“risk reduced in production.”** Staging tests do not prove the target release runs right. Post-fix conclusions should preserve old test results (FAIL), new results (PASS), **versions, and timestamps** for historical traceability.

### Risk Acceptance Authority

The **Control owner** accounts for control design and operation. The **Risk owner** or governance-authorized role decides residual risk treatment/acceptance within delegated scope and conditions. The **Assessor** inspects evidence and delivers conclusions, without automatically holding exception-approval authority.

Do not treat acceptance as control effectiveness: it is a **governance decision** on residual risk, potentially time-bound and conditional. Mandatory legal or contractual obligations are not waived merely by signing an internal form.

## 19. Roles and RACI in Evidence Governance

| Role | Key Contribution |
|---|---|
| **Control owner** | Defines objectives, scope, frequency, evidence obligations, and deviation handling. |
| **Control operator** | Operates measures, records events, provides data on actual outcomes and errors. |
| **Service/system owner** | Confirms architecture, versions, and control effectiveness on the service. |
| **Data/business owner** | Assesses business impact, data sensitivity, and permitted access. |
| **Evidence platform owner** | Manages collection, storage, integrity, permissions, and retention of evidence. |
| **Security assurance / assessor** | Designs independent checks where appropriate, evaluates quality, and delivers bounded conclusions. |
| **Risk owner** | Decides residual risk per authority and applicable conditions. |
| **Internal/external auditor** | Assesses per assigned scope, standard, and audit program. |
| **Privacy/legal/compliance** | Confirms obligations for handling/sharing sensitive evidence, retention, and legal terms when needed. |

### Sample RACI for IAM Controls

**R** = Responsible, **A** = Accountable, **C** = Consulted, **I** = Informed. Illustrative table:

| Activity | IAM/control owner | IAM operator | Assurance | Risk owner | Business/data owner |
|---|---|---|---|---|---|
| Define objective and control evidence plan | **A/R** | C | C | I | C |
| Export population and run access check process | **A** | **R** | C | I | C |
| Assess completeness/evidence and test independently | C | C | **A/R** | I | C |
| Fix wrong permissions and retest operation | **A** | **R** | C | I | C |
| Decide conditional residual risk acceptance | C | I | C | **A/R** | C |

Real RACIs must be approved by the organization; scenarios involving multiple business owners or specific obligations must add appropriate decision levels.

## 20. Assurance Scorecard and Metrics

An evidence dashboard helps show which controls **have been tested**, yet avoid making artifact count the ultimate goal.

| Metric | Governance Question | Pitfall to Avoid |
|---|---|---|
| **Control coverage** | How many in-scope controls/requirements have evidence plans and owners? | Incomplete inventory denominators and wrong mappings. |
| **Evidence freshness** | How much evidence remains valid against changes and assessment periods? | Using file age instead of checking whether changes invalidated it. |
| **Operating test pass rate** | Did tests meet expectations in which scope? | Dropping NOT TESTED/FAIL from denominator to inflate rates. |
| **Evidence gap count/age** | Which claims lack sufficient evidence and for how long? | Treating evidence gaps as zero risk. |
| **Finding remediation/retest** | Are deviations verified fixed or merely ticket-closed? | Counting merged PRs as verified fixes. |
| **Exception expiry and scope** | Are any exceptions expired or exceeding approved scope? | Treating exceptions as PASS. |
| **Collector health** | Are any sources silent, dropping ingestion, failing permissions/pagination, or drifting schemas? | “No alerts” read as “no incidents.” |
| **Residual risk beyond tolerance** | Which risks remain over threshold despite controls? | Optimizing control counts instead of risk-reduction outcomes. |

### Explainable Status Examples

| Control | Design | Operating | Evidence Quality | Illustrative Conclusion |
|---|---|---|---|---|
| AUTHZ-INVOICE | Passes on GET API | GET tested; export untested | Partial | PARTIAL – only GET claim has evidence. |
| MFA-ADMINS | Passes with main policy | 1 break-glass account outside test scope | Incomplete | NOT FULLY VERIFIED – open finding/limitation. |
| RESTORE-ORDERS | Runbook sufficient | Restore drill failed on key | Evidenced FAIL | FAIL – must fix and re-drill. |
| LOG-SECURITY | Event catalog approved | Collector failed for 2 days | History gaps | INSUFFICIENT – cannot conclude across whole period. |

**Scorecards must preserve granularity**, never merging “Design PASS” and “Operating FAIL” into “50% secure.” Assurance levels and residual risk must be evaluated per claim and real consequence.

## 21. Common Mistakes to Avoid

| Misconception | Accurate Understanding |
|---|---|
| “Policy exists so the control has evidence.” | Policy is design/rules; implementation and operation within scope must be proven. |
| “A green screenshot is the best evidence.” | Needs provenance, scope, timestamp, config/effective behavior, and re-checkability. |
| “Testing one endpoint proves all APIs.” | Conclude only for tested flows, roles, and versions. |
| “100% assets scanned means 100% system security.” | Inventory, scanner coverage, and threat scenarios may still leave gaps. |
| “Zero incident logs means the control works.” | Log emission, collection, monitoring, or retention might be broken. |
| “More evidence files means stronger proof.” | Quality, relevance, and coverage matter more than volume. |
| “Code merged means the bug is fixed.” | Needs deployment verification, retest, and review of past impact. |
| “Certified control means zero residual risk.” | Conclusions have scope/conditions; risk does not drop to 0. |
| “Vendor evidence proves customer configurations.” | Shared responsibility and document scope must be verified. |
| “30 passing samples prove 600/600 pass.” | Requires complete population, sound sampling, and bounded conclusions. |
| “A hash proves an artifact came from a legitimate source.” | Hashes check integrity when a trusted reference exists; provenance needs separate evidence. |
| “No evidence, so fill PASS since no issues were seen.” | Missing evidence must be explicitly flagged, weighing assurance and risk impact. |
| “Internal evidence sharing needs no data protection.” | Records can hold secrets, identifiers, or vulnerability details; manage access/retention. |

## 22. Checklist for Evaluating Control Evidence

Before accepting an artifact for an audit or security assurance review, ask:

1. **Claim:** is the statement under test clear, measurable, and bounded?
2. **Mapping:** are related requirement/control IDs and risks identified?
3. **Scope:** which services, assets, environments, releases, roles, tenants, and periods are covered?
4. **Population:** has the population source been reconciled for completeness?
5. **Method:** is the control assessed for design or operation; do tests include success/failure scenarios?
6. **Result:** are expected vs. observed distinguished; are failures, exceptions, and untested areas noted?
7. **Provenance:** which source/tool generated the evidence; are timestamps, versions, and run IDs present?
8. **Integrity:** is the artifact protected from tampering/deletion with auditable history?
9. **Sensitivity:** does data contain secrets/PII; are viewing rights and retention appropriate?
10. **Independence:** does the assessor have proportionate separation and competence?
11. **Conclusion:** does the conclusion stay within scope, clearly stating limits and confidence?
12. **Action:** do findings, remediation, retests, risk decisions, and review triggers have owners/deadlines?

## 23. Practical Exercises and Hints

### Exercise A — MFA Enabled Yet Scope Unknown

The IAM team provides a policy screenshot “Enforce MFA” stating it applies enterprise-wide. The auditor asks about break-glass accounts and legacy apps with separate login paths.

**Hint:** The screenshot proves only one configuration at a specific time. You need account population, policy mappings, login paths, exceptions, MFA enforcement tests/records, and assessment period. If break-glass remains untested, bound the conclusion or log an evidence gap.

### Exercise B — Scan Report Shows Zero Issues

Pipeline security scans report “0 critical findings” on the invoicing app. The team uses this to assert there are no cross-tenant authorization flaws.

**Hint:** Scanners may not test tenant/object logic. Results carry value for the rules and scope run, yet do not prove authorization claims. You need a threat model, access matrix, and negative tests across distinct users/tenants.

### Exercise C — Restore Reports Success Yet Lacks Business Data

A recovery drill reports the system booted in 45 minutes, yet has no check on transaction balances or order statuses.

**Hint:** This may be evidence for restoring some infrastructure components; **it is insufficient for data integrity or end-to-end transaction recovery claims**. Data reconciliation, service-defined RPO/RTO, and post-restore business tests are needed.

### Exercise D — Evidence From 30 Samples

A change-review control has 200 deployments in the period. The assessor checks 30 deployments and finds three missing approval evidence. Engineering reports 90% pass and proposes closing the control.

**Hint:** The 27/30 rate describes the **inspected sample**, not necessarily the exact population. Inspect change types, severity, sampling method, whether systemic failure exists, and open findings/expanded checks. “PASS” is inappropriate when unresolved criteria violations exist.

### Exercise E — Artifact Invalidated by Architecture Change

Storage permission tests passed before adding a new CDN. Post-release, the app serves file downloads via CDN, yet the claim still cites old test results.

**Hint:** Access path scope changed; old evidence no longer supports the new claim. Update data flows, trust boundaries, permission criteria, and test at the CDN/target path; retest and update risk.

### Exercise F — Collecting Evidence Containing Live Tokens

An audit request asks for authentication event logs. Staff export raw request headers, including access tokens and session cookies, into a widely shared folder.

**Hint:** Evidence itself is creating a credential-exposure risk. Secure the artifact, restrict permissions, redact/minimize data per verification needs, and assess potential token compromise. Maintain a separate policy for originals kept for investigation if mandatory, with access auditing.

### Exercise G — Control Tests PASS, Collector Broken

IAM tests pass in staging, yet the evidence collector platform received no production logs for four days. The dashboard still displays “Compliant 100%.”

**Hint:** “Tests PASS in staging” differs from “production operating effectiveness in period.” Detect silent sources, log an evidence gap, verify production state appropriately, fix the collector, inspect missed events, and adjust the dashboard to separate PASS from NOT TESTED.

## Conclusion

**Control evidence** is the foundation of an **accountable security assurance** program. Frameworks indicate which objectives and controls to inspect; evidence lets you evaluate **whether design is right, whether controls genuinely operate in the relevant scope and period, and whether deviations were discovered and fixed**. Evidence must tie to concrete claims, carrying provenance, integrity, coverage, test methods, limitations, and accountable owners. In **SECURITY_SECURITY_ASSURANCE**, a trustworthy cycle does not end with collecting screenshots or green reports: it runs from risks and requirements to controls, tests, evidence, findings, remediation, retests, and residual risk decisions, and is reassessed whenever the system changes. **Conclude only what the evidence truly supports, strictly within the tested scope**.
