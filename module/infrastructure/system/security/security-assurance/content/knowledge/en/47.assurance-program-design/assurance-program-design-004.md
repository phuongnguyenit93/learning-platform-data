# Defining Evidence in Security Assurance Program Design

## 1. What Is Evidence and Why Define It from the Start?

**Security Assurance** is the activity of building an evidence-based argument that a system meets security objectives, from risk analysis, security requirements, and controls through testing, operations, audit, and finding remediation. Within the **SECURITY_SECURITY_ASSURANCE** program, **defining evidence** is the design step that determines **what must be proven, what evidence to use, where it comes from, when it must be collected, and who verifies its trustworthiness**.

An assurance program can run dozens of scanners, generate thousands of log lines, and store numerous reports, yet still lack a sufficient basis to conclude that the system is secure. **Having data does not mean having appropriate evidence.** Every piece of evidence must link to a specific security assertion, with defined scope, timestamp, inspection method, and interpretation limits.

For example, the objective **"production administrative privileges are protected by MFA"** is not proven merely by a screenshot of an "MFA enabled" toggle in an admin console. You must determine which accounts are in scope, which login paths enforce MFA, whether break-glass or service accounts exist, what the effective configuration is, and whether bypass paths have been tested. A screenshot may be accurate yet **insufficient** to support a broader assertion.

Designing evidence early helps:

- Verify whether every objective and security control has supporting evidence.
- Select appropriate data sources, accountable owners, and collection costs.
- Detect measurement gaps before release, audit, or incident.
- Determine when a conclusion must be recorded as **PASS**, **FAIL**, **UNKNOWN**, or **not applicable**.
- Trace from requirements to checks and decisions, even as configurations or risks change over time.
- Avoid scrambling during audit periods to locate lost logs, screenshots, and approvals.

**Core principle:** Define the *claim* (what must be proven) first, then design the *evidence requirement*. Never start from a list of files a system happens to export.

## 2. Distinguishing Evidence, Assertions, Controls, and Assurance Conclusions

| Concept | Role | Example for Production Admin Privileges |
| --- | --- | --- |
| **Security objective** | Security outcome to achieve | Limit compromise of administrative privileges |
| **Security requirement** | Condition that must hold to meet the objective | Interactive admin users must use MFA |
| **Security control** | Measure implementing the requirement or reducing risk | Identity provider enforces MFA for the admin group |
| **Claim / assertion** | Verifiable statement about a defined scope | All interactive admin accounts in environment P are governed by an active MFA policy |
| **Argument** | Reasoning explaining why the evidence supports the claim | Complete inventory + correct policy applied + login/exception tests |
| **Evidence requirement** | Description of conditions for evidence to collect | Admin list, policy version, enforcement check results, timestamp, and confirmer |
| **Evidence artifact** | Concrete data/document collected | IAM config JSON, test report, audit event, approval record |
| **Finding / evidence gap** | Technical deviation or missing basis of proof | An account lacks MFA; or policy cannot be retrieved for one tenant |
| **Assurance conclusion** | Conclusion based on evidence and limitations | PASS for verified scope at time T; UNKNOWN for accounts lacking data |

One control can support multiple claims, and one claim often requires **multiple evidence sources**. Evidence that a control is appropriately *designed* does not prove it is *implemented* correctly, and evidence of correct implementation does not necessarily prove the control *operates effectively over time*.

### 2.1. Three Verification Levels to Distinguish

1. **Design effectiveness:** does the control design address the risk and satisfy the requirement? For example, a policy mandates MFA for administrators.
2. **Implementation effectiveness:** do configuration and deployment on the right assets match the design? For example, the production IAM tenant actually enforces that policy.
3. **Operating effectiveness:** does the control operate consistently over the period and detect/handle exceptions? For example, authentication logs, test results, and drift monitoring during the period.

A test result from November 1 does not automatically prove effectiveness for all of November if configuration changed afterward. When defining evidence, specify whether it supports a **point-in-time claim** or a **period-of-time claim**.

## 3. From Security Objectives to Evidence Requirements

Design using a **Claim – Argument – Evidence (CAE)** structure or an equivalent model. This is a method for organizing reasoning; having a CAE diagram does not make the evidence automatically valid.

```mermaid
flowchart TD
    A["Security objective: protect customer data"] --> B["Risk scenario: unauthorized access"]
    B --> C["Requirement: restrict and verify access privileges"]
    C --> D["Control: RBAC, MFA, access review, logging"]
    D --> E["Scoped claim with assessment period"]
    E --> F["Argument: configured properly and operating effectively"]
    F --> G["Evidence requirements and acceptance criteria"]
    G --> H["Collection sources, verification, and evidence storage"]
    H --> I{"Evidence sufficient and valid?"}
    I -->|"Yes"| J["Scoped assurance conclusion"]
    I -->|"No"| K["Evidence gap / finding / risk treatment"]
    K --> H
```

### 3.1. Defining Scope Directly in the Claim

A strong claim has at least five elements:

- **Subject:** which services, assets, identities, data, or processes?
- **Property:** what control or security state needs verification?
- **Environment:** which production, staging, tenant, cloud account, cluster, or region?
- **Time:** a specific point-in-time snapshot or an operational period?
- **Exclusion conditions:** authorized exceptions, non-applicable assets, how special accounts are governed?

Initial claim example: "The entire system is encrypted."

A more verifiable claim: "As of 12:00 on 2026-11-28 (UTC+07), production storage buckets in the payment service inventory, excluding objects with separately disclosed valid exceptions, have encryption-at-rest configured in accordance with policy version 3."

The second claim still requires evidence of **inventory completeness**, **actual bucket configurations**, **policy version**, **comparison results**, and **exceptions**. It does not inherently prove encryption in transit, key management, backups, or data stored outside inventory buckets.

### 3.2. Deriving Evidence from Risk Scenarios

If threat modeling identifies the risk "an attacker uses compromised admin credentials to access data," the evidence set must cover the key conditions of the scenario: which privileged identities exist, where MFA applies, alternative login paths, effective permissions, anomaly detection, and response measures.

Collecting only an MFA configuration file misses the other conditions. Therefore, the evidence catalog should link **risk ID**, **requirement/control ID**, and **claim ID**, so assessors can see what is covered and what remains missing.

## 4. Building an Evidence Requirements Matrix (ERM)

An **Evidence Requirements Matrix** specifies which evidence each claim demands, the criteria used to evaluate it, and who is responsible.

| Claim ID | What Must Be Proven | Required Evidence | Source / Collection Method | Acceptance Criteria |
| --- | --- | --- | --- | --- |
| `CL-IAM-01` | Production interactive admins use MFA | Privileged inventory, effective IAM policy, auth test results | Identity provider API + testing | Covers all in-scope accounts, policy accurate, bypass paths evaluated |
| `CL-NET-02` | Admin ingress only from approved networks | Network baseline, active rules, network-path evaluation | IaC/CMDB + cloud API + network probe when needed | No non-compliant rules, full coverage |
| `CL-LOG-03` | Critical event logs are traceable | Log source inventory, heartbeat/ingestion, retention policy, event samples | SIEM and log-generating sources | No missing sources, latency and retention meet criteria |
| `CL-REL-04` | Released artifacts passed security checks | Artifact digest, SBOM, scan report, decision record | CI/CD, artifact registry | Gate results bound to exact artifact and approved |
| `CL-REM-05` | High findings remediated with verification | Change/deploy record, retest, residual risk status | Ticket, pipeline, test report | Fix in target environment, retest passed, remaining risk assessed |

This table is an **example**, not a mandatory control list for every organization. Requirements must be defined per actual service, risk, obligations, and policies.

A good ERM must specify **which source proves which part of a claim**. If a claim requires three types of evidence, list them as three separate requirements so the system does not mark "sufficient" when only one file is attached.

### 4.1. Classifying Evidence by Purpose

- **Normative evidence:** policies, requirements, standards, approved baseline versions.
- **Design evidence:** architecture, threat models, control designs, security reviews.
- **Implementation evidence:** deployed configurations, commits, IaC plans, image digests, access grants.
- **Operating evidence:** logs, events, health checks, monitoring results, periodic checks.
- **Assessment evidence:** SAST/DAST/SCA, pentests, audit findings, scoped test cases and results.
- **Decision evidence:** approvals, risk acceptances, exceptions, change records, release decisions.
- **Remediation evidence:** corrective actions, retests, closures, residual risk tracking.

One evidence set can be reused across multiple claims, provided references to the **original artifact and context** are preserved. Do not copy the same screenshot into multiple records without linking source, timestamp, and scope.

## 5. Evidence Quality Criteria

An assurance program should define evidence acceptance criteria **before** collection. Key attributes:

| Attribute | Verification Question | Example |
| --- | --- | --- |
| **Relevance** | Does the evidence directly support the claim? | Checking MFA on the actual production tenant |
| **Scope coverage** | Does it include all in-scope assets, users, regions, timeframes, and access paths? | Inventory includes break-glass accounts |
| **Accuracy** | Does the data reflect actual state / the right version? | Reading policy from the active IAM system |
| **Authenticity** | Is the creator/tool known and trusted under policy? | Authenticated API collector, signed attestation when needed |
| **Integrity** | Has the evidence been tampered with since generation? | Digests, versioning, audit trails, and signature checks |
| **Freshness** | Is the evidence still valid for the conclusion milestone/period? | Config snapshot before release, log health during the period |
| **Completeness** | Are required fields, test cases, assets, or negative results missing? | Test report includes failed cases and exclusions |
| **Reproducibility** | Can an independent reviewer re-collect and reconcile per documented method? | Tool version, command/config, input ref, timestamp |
| **Independence** | Is there a conflict of interest if the implementer also self-verifies? | Retest by reviewer commensurate with risk level |
| **Timely actionability** | Does data arrive early enough to prevent violations or inform release decisions? | Alert on log loss within operational thresholds |
| **Confidentiality** | Could evidence contain secrets/PII/sensitive architecture? | Appropriate access controls, masking, and retention |

Attributes may require different stringency levels. A screenshot may suffice to illustrate training, yet is weak evidence for continuous compliance across all of production.

### 5.1. Avoiding Overclaiming from Evidence

For instance, a report showing `scan=PASS` for artifact A **only** states that the scanner and rule set evaluated A within a specific scope and at a specific time. It does not assert that unknown vulnerabilities do not exist, that every environment runs A, or that no dynamically loaded plugins exist.

Evidence reviewers must state **what the evidence proves and what it does not prove**. Each claim can include explicit `assumptions` and `limitations`.

## 6. Selecting Evidence Sources: Trustworthiness and Scope

### 6.1. Evaluating Sources by Inspection Purpose

No single source hierarchy holds in every situation; sources must fit the claim.

| Source | Strengths | Limitations to Document |
| --- | --- | --- |
| Live configuration APIs (cloud/IAM/Kubernetes) | Reflects observed resource state at call time | Missing read permissions, API lag, out-of-scope assets |
| CI/CD and artifact registry | Binds checks to commit/build/digest | Green pipeline does not prove entire runtime |
| IaC/GitOps repositories | Captures intent and change review | Desired state may drift from actual; Git may hold flawed policies |
| Audit logs/SIEM | Event time, actor, action, and history | Dropped events or broken log pipelines |
| Control execution tests | Proves behavior is allowed/denied under defined conditions | Covers only tested cases; potential production impact risk |
| Scanners and pentests | Discovers vulnerabilities within scanned scope | Dependent on plugins, credentials, test scope, and timing |
| Approval/exception records | Proves governance decisions were issued | Does not prove actual configuration or technical effectiveness |
| Screenshots/manual exports | Fast, readable, aids review | Easily loses metadata, easily cropped/edited, hard to re-verify |

For critical controls, combine **configuration evidence** and **operating evidence**. For example, "logging enabled" requires ingestion and event-sample checks because configuration may be turned on while the log pipeline is broken.

### 6.2. Assessing the Source's Trust Boundary

An evidence source can be compromised or controlled by the very actor under assessment. If the audited party can alter logs and history without a trace, assurance conclusions weaken.

Explicitly determine:

- Collector identity and permissions; which system issues credentials to the collector?
- Is the data source tamper-evident or reliably versioned?
- Who has permission to alter baselines, evidence, verdicts, and approvals?
- Is evidence transmitted and stored with integrity protection?
- Is independent verification, attestation, or cross-checking against a second source needed?

Independence should be **proportional to risk**. Not every screenshot or log requires a digital signature, but major conclusions should rely on independently verifiable sources.

## 7. Designing a Long-Term Manageable Evidence Catalog

An **evidence catalog** should separate **evidence requirements** from **concrete evidence instances**.

| Requirement Field | Meaning |
| --- | --- |
| `evidence_requirement_id` | Stable identifier for the obligation to provide evidence |
| `claim_id`, `control_id`, `risk_id` | Traceability to purpose, requirement, and risk |
| `asset_scope_ref` | Applicable assets, environments, tenants, user groups, or data |
| `evidence_type` | Config snapshot, log sample, test report, approval record, etc. |
| `source_system`, `collector_method` | Source system, API, pipeline, or collection method |
| `collection_trigger`, `cadence` | Scheduled, on-change, per-release, or event-driven |
| `freshness_policy`, `period_covered` | Validity window and time period proven |
| `acceptance_criteria` | Specific quality and pass/fail rules |
| `requirement_owner`, `evidence_owner`, `reviewer` | Who sets the requirement, who provides it, and who confirms it |
| `confidentiality_class`, `retention_policy` | Access permissions, masking, and retention |
| `automation_status` | Manual, partially automated, automated |
| `exception_policy` | Rules when collection is impossible or alternative evidence is needed |

Each generated **evidence instance** should carry `evidence_id`, `requirement_id`, `subject_id`, `observed_at`, `collected_at`, `period_start`/`period_end` where applicable, `source_ref`, `object_digest`, `tool_version`, `validation_result`, `reviewer_id`, and `reviewed_at`. Use repository paths or references rather than free-text descriptions alone.

### 7.1. Data Model Example

The following JSON sample is **proposed by this lesson** for illustration, not a standard schema or real evidence:

```json
{
  "requirement_id": "EV-IAM-MFA-001",
  "claim_id": "CL-IAM-01",
  "control_id": "IAM-MFA-01",
  "asset_scope_ref": "PROD-PRIVILEGED-IDENTITIES",
  "evidence_type": "iam-policy-and-enforcement-test",
  "source_system": "production-identity-provider",
  "collection_trigger": ["daily", "privilege_change", "release_review"],
  "acceptance_criteria_ref": "AC-IAM-MFA-V3",
  "evidence_owner_role": "IAM Operations",
  "reviewer_role": "Security Assurance",
  "freshness_policy": {
    "maximum_age_hours": 24,
    "review_window": "daily"
  },
  "instance": {
    "evidence_id": "EVID-20261128-201",
    "subject_id": "TENANT-PROD-01",
    "observed_at": "2026-11-28T09:00:00+07:00",
    "collected_at": "2026-11-28T09:03:00+07:00",
    "source_ref": "IAM-SNAPSHOT-201",
    "integrity_ref": "SHA256-REF-201",
    "tool_version": "collector-v3",
    "validation_result": "REVIEW_REQUIRED",
    "missing_subject_count": 2,
    "limitations": [
      "Two privileged identities were not returned by the collector"
    ]
  }
}
```

In this example, **MFA cannot be concluded as passing for the entire scope** because two identities were missing. `maximum_age_hours=24` is only an illustrative parameter for a daily-monitored control, not a universal rule.

### 7.2. Avoiding Metadata-Free Evidence Files

A filename like `report-final-v2-really-final.pdf` fails to distinguish release, tool, timestamp, or result. Evidence needs **structured metadata** for searchability, authorization, freshness calculation, and conclusion reproducibility.

When replacing an original file with a new version, retain history or create a new instance; never lose track of the evidence that supported prior decisions.

## 8. Point-in-Time vs. Period-of-Time Evidence

This is a critical distinction when designing evidence.

**Point-in-time evidence:** a snapshot at 09:00 proves the configuration observed at 09:00, within the collector's reliability. It does not directly prove the configuration remained unchanged at 08:00 or 18:00.

**Period-of-time evidence:** proving "controls operated throughout November" requires evidence spanning the period: event history, health metrics, periodic configurations/checks, change logs, and handling of telemetry interruptions.

### 8.1. Deciding Collection Cadence

| Control Category | Appropriate Evidence Trigger | Why |
| --- | --- | --- |
| Privileged access/role grants | Per grant/revoke and periodic snapshot | Detect excessive privileges before they persist |
| Release security gate | Per artifact digest / release candidate | Check results for another artifact cannot be reused |
| KMS/key rotation | On key rotation event and periodic policy review | Prove changes and monitor state |
| Security logging health | Heartbeat, ingestion, and short-interval sample checks | Controls can break between audit cycles |
| Backup/restore readiness | Job results and scheduled restore drills | Successful backups do not prove recoverability |
| Risk acceptance/exceptions | Upon approval, scope change, review, and expiry | Decisions are valid only under defined conditions/timeframes |
| User access review | Per governance cycle and material changes | Authorized reviewers must confirm access remains needed |

Cadence is governed by **volatility, risk level, detectability, and obligations**. Evidence must be checked **at decision time**: for instance, a release approval at 15:00 should not rely on a scan run on a different artifact at 10:00.

### 8.2. Freshness Depends on Evidence Type

`freshness = as_of - observed_at` measures data age, yet low age **does not automatically prove sufficient scope**. An MFA snapshot taken 5 minutes ago still fails to cover an omitted break-glass account. Conversely, a security architecture decision from months ago may remain relevant if nothing changed and validity checks exist.

Store **freshness**, **scope**, **subject version**, and **invalidation conditions** separately. Events such as a new release, policy change, new asset, configuration drift, or new CVE may require re-collecting evidence even before the cadence expires.

## 9. Complete Evidence Must Include Non-Passing Results

An assurance program must not keep only PASS scans or successful screenshots.

- **PASS:** trusted source and checks pass within defined scope and timeframe.
- **FAIL:** evidence confirms the control does not meet criteria.
- **UNKNOWN / EVIDENCE_GAP:** missing source, wrong read permissions, lost telemetry, insufficient scope, or unverified evidence.
- **NOT_APPLICABLE:** control does not apply per approved and justified scope rules.
- **ACCEPTED_DEVIATION:** technical deviation exists, governed conditionally by risk/exception; must be reported separately and not turned into a technical PASS.

A collector returning no assets could mean **no assets exist**, **API permissions are missing**, **connection failed**, or **inventory is incomplete**. Without checking, "no violations found" may simply mean "system not visible."

### 9.1. Distinguishing Evidence Gaps from Control Failures

| Result | Scenario | Action |
| --- | --- | --- |
| `CONTROL_FAILED` | Trusted data confirms audit logging is disabled | Remediate control, assess exposure, investigate per risk |
| `EVIDENCE_MISSING` | Cannot fetch audit logs because collector lost permissions | Restore evidence source, investigate blind spot and risk level |
| `EVIDENCE_STALE` | Snapshot exceeded validity window after production change | Re-collect evidence for the new version |
| `SCOPE_INCOMPLETE` | 100 hosts exist, only 80 have data | Expand coverage, report 20 hosts as UNKNOWN |
| `EVIDENCE_INVALID` | Hash/attestation mismatch or unauthentic file | Reject result; investigate integrity |
| `NOT_APPLICABLE` | Control applies only to human interactive accounts; service identities follow another policy | Document scope rule and corresponding control requirement |

Control failures can coexist with evidence gaps. For example, if 5 out of 80 inspected hosts have logging disabled and 20 hosts lack telemetry: report **5 confirmed fails, 20 unknown**, rather than lumping everything into fail or pass.

## 10. Sampling, Coverage, and Conclusion Confidence

For large asset populations, sampling may be used for assessment, provided **sample conclusions** are distinguished from **population conclusions**.

### 10.1. Define the Population First

Consider a quarterly access review program. The "population" must be all in-scope privileges at the cutoff milestone, including cloud accounts, IAM groups, production Kubernetes, and special service-account privileges if covered by policy. Pulling lists from only one IAM system may miss privileges granted directly in the cloud.

Record **population source, snapshot ID, timestamp, and cross-reconciliation against the asset inventory**. You cannot claim "100% of privileges reviewed" without knowing the denominator.

### 10.2. Justified Sampling Selection

Options include:

- **Full population (census):** suitable for small sets or high-risk controls testable via automation across everything.
- **Risk-based:** prioritizes production assets, sensitive data, high privilege, Internet-facing systems, exceptions, and controls with failure history.
- **Random or stratified:** applicable when evaluating a process across a population; requires appropriate sample sizing and conclusion limits.
- **Change/event-driven:** inspects items recently changed, deployed, or triggering alerts.

Do not take a few convenient samples and infer zero defects across the entire population. Where statistical conclusions are required, use an approved sampling methodology and confidence level; **never interpret the pass rate of a biased sample as the pass rate of the entire system**.

### 10.3. Coverage Counting Example

Suppose 20 production services are in scope, each requiring evidence for three critical controls. That totals **60 evidence obligations** (control–service instances). After verification:

| Status | Obligation Count |
| --- | ---: |
| Valid evidence and control PASS | 48 |
| Valid evidence and control FAIL | 2 |
| Missing evidence | 6 |
| Expired/invalidated evidence | 4 |
| **Total** | **60** |

**Valid evidence coverage** = (48 + 2) / 60 = **83.33%**. **Technical pass rate within evaluated set** = 48 / 50 = **96%**. **Obligations proven PASS across full scope** = 48 / 60 = **80%**. The remaining 10 obligations are **UNKNOWN** due to insufficient evidence.

These three rates answer **three different questions**. Never announce "96% of the entire system is compliant" based solely on the 50 items with data.

For critical controls, segment by service criticality, risk level, and evidence-gap age to avoid letting aggregate percentages obscure critical assets.

## 11. Designing the Evidence Collection, Verification, and Storage Pipeline

```mermaid
flowchart TD
    A["Objectives, risks, and security requirements"] --> B["Claims, controls, and evidence requirements"]
    B --> C["Catalog: scope, criteria, owner, cadence"]
    C --> D["Collector: API, CI, audit log, test, or manual"]
    D --> E["Raw evidence + provenance + timestamp"]
    E --> F{"Check integrity, scope, and freshness"}
    F -->|"Missing/invalid"| G["Evidence gap, owner, and due date"]
    F -->|"Valid"| H["Evaluate control and reconcile against claim"]
    H --> I{"PASS / FAIL / UNKNOWN / N-A"}
    I --> J["Reviewer, decision, and risk linkage"]
    J --> K["Evidence store with versioning, retention, and audit log"]
    K --> L["Assurance report, release gate, audit, and reassessment"]
    G --> C
```

### 11.1. Controls Required in the Pipeline

1. **Acquisition:** collector has an identity and least privilege, recording source, observation time, and collection time.
2. **Validation:** structural checks requiring asset ID, version, timestamps, digest/ref, and scope.
3. **Normalization:** standardize asset IDs, timestamps, and statuses; retain raw evidence so original semantics are preserved.
4. **Comparison:** apply rules using the baseline/control version valid at inspection time.
5. **Review:** automated or manual based on risk level; record confirmer and exceptions.
6. **Storage:** repository with access controls, object versioning, integrity protection, and audit trail.
7. **Retention/disposal:** retention policies by evidence type and obligations, secure deletion upon expiry.
8. **Reevaluation:** triggers to re-collect/re-evaluate upon changes to releases, configs, threats, controls, or evidence sources.

**Immutability of the evidence record** does not imply all source data is immutable. Snapshots and trusted references can be stored to preserve the content used at the time of conclusion.

### 11.2. Managing Sensitive Data

Evidence can contain user IDs, privileged permission structures, internal IP addresses, vulnerability inventories, secret references, and occasionally personal data. Classify, restrict access, and mask per purpose, avoiding copying tokens/passwords/private keys into tickets or reports.

Use hashes or secret version references when you only need to prove differences. When highly sensitive originals must be retained, manage them in an appropriately controlled storage system with view permissions and audit logs rather than pasting them directly into public tools.

## 12. Roles and Responsibilities in the Evidence Program

| Role | Responsibility | Example Decision |
| --- | --- | --- |
| **Program owner** | Defines assurance objectives, scope, and investment priorities | Which controls require evidence for release |
| **Risk owner** | Confirms risks and evidence level required for decisions | Whether to accept residual risk or require additional checks |
| **Control owner** | Defines how the control works and pass/fail criteria | What conditions prove MFA is enforced |
| **Evidence owner / data producer** | Provides and maintains sources, and handles collection disruptions | IAM team maintains collector and asset mapping |
| **Security Assurance / GRC** | Designs ERM, assesses sufficiency, quality, and traceability | Whether evidence suffices to support the claim |
| **Technical verifier / tester** | Performs verification or independent testing where appropriate | Retesting an authorization bug in the target environment |
| **Service/asset owner** | Confirms population, environments, and impacting changes | Whether the production service list is complete |
| **Auditor / independent reviewer** | Examines methodology, evidence, and decisions at review cycles | Whether claims are supported for the right time/scope |

Evidence may be collected automatically yet still require someone accountable for **coverage and data sources**. Automation does not replace risk acceptance approvals or evaluation of complex scenarios.

### 12.1. Segregation of Duties

One actor should not have unrestricted power to alter baselines, production configs, evidence records, and audit conclusions without traces or oversight. Based on risk, enforce independent reviewers, signatures/digests, separated write permissions, and audit logs.

In small teams, one person may hold multiple roles, but compensating controls are needed: periodic cross-reviews, snapshots from independent sources, or authorized approval for critical decisions.

## 13. Practical Example: Designing Evidence for Production Admin Privileges

An enterprise has 120 operations and admin identities across three cloud environments. Policy mandates that every **human privileged account** in production use MFA; non-interactive service accounts are governed by a separate control. A break-glass group has its own mechanism requiring monitoring and post-use review.

### 13.1. Formulating Verifiable Claims

- **Claim A:** every human privileged identity in the production population requires MFA across supported login paths.
- **Claim B:** every administrative privilege has an owner and is reviewed per policy cadence.
- **Claim C:** break-glass sessions are controlled, logged, and reviewed per dedicated requirements.

Do not write "every account has MFA" if service accounts authenticate only via workload identity, keys, or certificates; scope must follow policy definitions.

### 13.2. Evidence Plan per Claim

| Claim | Evidence | Trigger/Cadence | Acceptance Criteria |
| --- | --- | --- | --- |
| A | Privileged population in cloud and IdP, ID reconciliation | Each assessment cycle and after privilege changes | Covers all in-scope identities; unambiguous mapping |
| A | Active MFA policy + login path test results | After policy change, periodically, before major decisions | No unapproved bypasses; tested on live tenant |
| B | Grants/role bindings + reviewer approvals | Per access review cycle | Authorized reviewer, decisions and revocations tracked |
| C | Break-glass inventory, usage events, approvals, and post-use reviews | Every usage | Complete events, alerts, timely reviews, and revocation/checks |
| A/B/C | Exception/acceptance register | At reporting time and when exceptions change | Valid scope, approver, conditions, and active validity |

### 13.3. Detecting Evidence Gaps

After data retrieval, the system has an inventory of 120 identities but matches only 118 records with the IdP. The remaining two identities might be revoked accounts, mismatched aliases, or accounts outside control mechanisms. There is **insufficient basis** to assert Claim A passes for 120/120 identities.

Actions:

1. Create an `EVIDENCE_GAP` for the two identities and assign the IAM owner to verify sources and identity mapping.
2. Check whether they have login rights and hold privileges; if signs show no MFA enforcement, create an appropriate technical finding.
3. Do not automatically treat the two identities as not applicable; prove it with policy and data.
4. After collecting supplementary data, create a new evidence instance and re-evaluate the claim with corresponding timestamp/version.
5. If an exception exists, record a separate risk-owner decision and do not merge the exception into MFA PASS results.

### 13.4. Conclusion Limits

Suppose ultimately 118 identities have complete passing evidence, and 2 remain unverified. The conclusion can state: "MFA has been verified as passing for 118/120 identities in the defined population at milestone T; 2 identities are pending verification." Do not state "98.33% security level" in the sense of system protection probability; it is merely the **proportion of subjects with passing evidence**.

## 14. Defining Evidence for Release Assurance and Remediation

### 14.1. Release Gate

Claim: "The artifact to be deployed to production has passed mandatory security checks per policy."

Evidence must identify **artifact digest**, commit, builder/pipeline ID, SBOM, timestamped and scoped check results, policy version, exceptions/approvals, and deployment digest.

If the pipeline scans artifact A while production deploys artifact B, **the evidence does not support the release claim for B** even if tags share the same name.

### 14.2. Remediation Closure

Claim: "Finding `FIND-123` has been remediated in the production application."

Evidence requires finding scope, root cause, change/deployment ref, verification of configuration or source code in production, initial detection and regression tests, timestamp, reviewer, and residual risk assessment.

A merged commit or ticket moved to "Done" is insufficient. If only a temporary WAF mitigation exists, the claim should state "exploit path sample X has been mitigated at gateway Y," while keeping the original finding and the task to fix application logic open.

### 14.3. Operating Control

Claim: "Audit logs of administrative actions are fully collected and retained per policy throughout the month."

Evidence requires log-source inventory, telemetry freshness, count of check events from source to sink, retention config, search/retrieval capability, outage intervals, and pipeline incident handling records.

A single screenshot showing "logging enabled" at month-end is **insufficient** to prove continuous logging throughout the month.

## 15. Automating Gap Detection in the Evidence Catalog

Organizations can automatically reconcile evidence obligations against valid instances within a period.

Suppose illustrative tables exist:

- `evidence_obligations`: `obligation_id`, `claim_id`, `asset_id`, `required_by`, `status`.
- `evidence_instances`: `evidence_id`, `obligation_id`, `observed_at`, `validated_at`, `validation_result`, `expires_at`.

The following PostgreSQL query identifies obligations **due without valid evidence as of reporting time**, under simple assumptions:

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-11-28 12:00:00+07' AS as_of
),
valid_instances AS (
    SELECT DISTINCT i.obligation_id
    FROM evidence_instances AS i
    CROSS JOIN params AS p
    WHERE i.validation_result = 'ACCEPTED'
      AND i.validated_at <= p.as_of
      AND i.observed_at <= p.as_of
      AND (i.expires_at IS NULL OR i.expires_at > p.as_of)
)
SELECT
    o.obligation_id,
    o.claim_id,
    o.asset_id,
    o.required_by,
    'EVIDENCE_GAP' AS review_flag
FROM evidence_obligations AS o
CROSS JOIN params AS p
LEFT JOIN valid_instances AS v
  ON v.obligation_id = o.obligation_id
WHERE o.status = 'ACTIVE'
  AND o.required_by <= p.as_of
  AND v.obligation_id IS NULL
ORDER BY o.required_by, o.claim_id, o.asset_id;
```

This is **illustrative logic**. An instance with `validation_result=ACCEPTED` and non-expired status is usable only if it also matches the **asset, control version, evidence requirement, applicable period, and release/config version**. In real deployments, add version keys and claim-type freshness checks rather than relying solely on `expires_at`.

More importantly, querying current data with a past `as_of` **does not guarantee accurate historical reconstruction** if obligations or evidence were edited. Historical reporting requires event logs, versioning, or point-in-time snapshots.

### 15.1. Prioritizing Evidence Gaps by Risk

Do not handle gaps strictly in order of appearance. Assign severity based on:

- Criticality of the control and asset.
- Likelihood of unmonitored insecurity without observable evidence.
- Duration of the missing-evidence interval.
- Whether release/acceptance decisions depend on that evidence.
- Whether actual indicators of control failure, incident, or exploitation exist.
- Whether compensating controls and other trusted evidence sources exist.

An evidence gap may result in **UNKNOWN** in assurance reports or **block release** per policy, but should not automatically become a technical conclusion of "control failed" without proof.

## 16. KPIs for Evaluating Evidence Design and Operations

| KPI | Formula / Meaning | Interpretation Conditions |
| --- | --- | --- |
| **Claim coverage** | Claims with at least one defined evidence requirement set / total claims needing proof | "Defined" does not guarantee "sufficient evidence" |
| **Obligation coverage** | Evidence obligations with valid instances / total due obligations in scope | Explicitly disclose population and cycle |
| **Evidence freshness** | Proportion of instances within policy age limits | Does not replace coverage/scope checks |
| **Evidence validity** | Proportion of instances passing integrity, schema, and source checks | Does not equate to control PASS |
| **Confirmed control compliance** | Control instances with valid evidence and PASS result / total in-scope control instances | Must report UNKNOWN separately |
| **Evidence gap age** | Duration due obligations lack sufficient evidence; median/P95 by risk | Identify lingering backlogs |
| **Automation coverage** | Obligations collected/checked automatically at defined level / total automatable obligations | Does not measure quality if merely counting collectors |
| **Review timeliness** | Results requiring human review confirmed on time / total due | Check independence and authority as well |
| **Traceability completeness** | Evidence with full claim, control, asset, time, source, and decision refs / evaluated evidence | Measures auditability |
| **Reassessment latency** | Time from material change until evidence and claims are re-evaluated | Useful for Continuous Assurance |

Do not chase "100% evidence PASS" by removing hard-to-monitor assets from the denominator. KPIs must report **PASS / FAIL / UNKNOWN / N-A** breakdowns and track **inventory coverage**, especially for critical assets.

### 16.1. Goodhart's Law in Assurance

When teams are rewarded by the count of uploaded documents, they may generate many similar reports without increasing proof. Real improvement means **right claim, right scope, right version, easy to verify, and driving right decisions**. Evidence quality matters more than file count.

## 17. Common Design Pitfalls

**1. Collect first, think about claims later.** Systems hold plenty of logs without knowing what needs proof. Fix: build objectives, requirements, claims, and ERM first.

**2. Storing only screenshots.** Easily loses metadata, fails to cover thousands of assets, and is hard to verify independently. Prefer API/source evidence with identifiers and integrity; use screenshots when truly appropriate.

**3. Keeping only passing samples.** Missing failed tests, exceptions, stale records, and missing telemetry create biased conclusions. Retain failing outcomes and gaps too.

**4. Failing to define the population.** "All accounts," yet pulling data from a single IdP. Define source inventories and cross-reconciliation methods.

**5. Confusing policy with enforcement.** A document requiring encryption does not prove buckets are encrypted. Require observed configs and appropriate tests.

**6. Omitting release/config version bindings.** Scanner PASS belongs to a different build. Bind evidence to artifact digests, asset versions, and timestamps.

**7. Ignoring temporal validity.** A one-day snapshot used to prove an entire quarter. Design event, sampling, and freshness rules aligned with claims.

**8. Neglecting source quality.** Files or logs editable without traces. Manage collector identities, digests, permissions, and risk-appropriate independent reviews.

**9. Recording PASS despite missing evidence.** UNKNOWN must be disclosed and assigned to owners for resolution, never silently converted to PASS.

**10. Mismanaging retention and data sensitivity.** Retaining logs containing PII or private keys indefinitely creates new risks. Define access permissions, masking, retention, and secure disposal.

**11. Using approvals as technical evidence.** Risk acceptance/exceptions authorize conditional decisions; they do not prove vulnerabilities are patched or controls pass.

**12. Lacking evidence governance accountability.** Collectors fail for weeks unnoticed. Assign evidence owners, quality SLAs, and coverage-loss alerts.

## 18. Assurance Program Design Exercise

An e-commerce system has three security objectives: **protect customer data**, **control administrative privileges**, and **detect anomalous behavior**. The application runs on production containers, uses cloud IAM, and ships logs to SIEM. Engineering wants release authorization when security checks "pass," while internal audit wants monthly control operating assessments.

Design requirements:

1. Write **three specific claims** with clear scope and point-in-time/period definitions.
2. For each claim, identify **at least two distinct evidence sources**, specifying what each proves.
3. Select appropriate **collection triggers, acceptance criteria, evidence owners, and reviewers**.
4. Describe how to represent a 6-hour SIEM telemetry outage and a case where the release scan passed while the deployed artifact had a different digest.
5. Design a reporting table that separates **evidence sufficiency** from **control compliance**.

### 18.1. Suggested Solution

| Claim | Key Evidence | Trigger | Limitations |
| --- | --- | --- | --- |
| `CL-DATA`: production buckets in inventory holding customer data are encrypted per policy at release time | Bucket inventory/metadata, KMS config, actual checks, policy version | Pre-release, on bucket/KMS change, periodic review | Does not automatically prove data in transit is encrypted |
| `CL-IAM`: interactive admin accounts in production scope are subject to MFA and privileges per policy | IAM population, MFA enforcement, role grants, and access review decisions | On privilege change and review cycle | Separate scope needed for break-glass and service identities |
| `CL-DETECT`: critical admin event logs are collected and queryable during the period | Log-source inventory, heartbeat, end-to-end event tests, retention/query checks | Continuous health + periodic tests | Loss of SIEM telemetry creates UNKNOWN and requires assessment of missed detection |

If SIEM fails to receive logs for 6 hours, **the claim for full-period log operation lacks complete supporting proof**; record the blind window, check whether generating sources still retained logs, investigate, and treat per risk. If the deployed artifact differs in digest from the scanned one, **do not apply the old scan verdict to the new artifact** and generate corresponding check evidence.

A well-designed report table has columns: `claim_id`, `asset_scope`, `control_id`, `obligation_count`, `valid_evidence_count`, `control_result`, `evidence_status`, `as_of`, `owner`, `exception_or_risk_ref`, and `next_action`. Thus `evidence_status=COMPLETE` can pair with `control_result=FAIL` when complete evidence proves the control failed.

### 18.2. Self-Check Questions

- Is a signed policy file sufficient to prove a control operates in production? Why or why not?
- Two different scanners report PASS on two different asset sets; can results be summed to conclude the entire scope passes?
- What evidence proves a security control **operated over a period**, rather than **at a single point in time**?
- Why might a valid evidence instance not bound to an artifact digest be unsuitable for a release gate?
- When data is missing because a collector lost permissions, should `UNKNOWN` or `PASS` be recorded, and who must handle it?
- How do you prove a risk acceptance decision was issued with proper authority without mistaking it for remediation evidence?

---

**Key takeaway:** Defining evidence means designing **the verifiable link among security objectives, claims, security controls, data sources, acceptance criteria, and governance decisions**. Evidence is valuable when it covers the right subject, at the right time, completely, reliably, and supports conclusions strictly within the inspected scope. A sustainable assurance program must capture passing results, failing results, and evidence gaps, and use them to continuously improve controls and risk governance.
