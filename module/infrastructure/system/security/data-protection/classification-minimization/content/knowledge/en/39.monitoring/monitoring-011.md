# Remediation backlog

Within the **Monitoring** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, the **Remediation backlog** is the governed inventory of findings, drift, and data-handling obligations that **remain unresolved or lack verification evidence**, tracked across systems, owners, controls, and deadlines. It is not merely a bug list for developers to patch: the backlog must show the organization **which data is affected, where risk resides, who holds decision authority, what is blocking progress, which data copies remediation touches, and how trustworthy the outcome is**.

The module scope spans **data classification from inventory and sensitivity labeling through purpose/sharing minimization, masking, collection limits, retention, deletion, and lifecycle protection across logs, copies, and test data**. Consequently, a backlog item may stem from an unclassified column, an endpoint returning excess fields, a wrong label, overly broad export permissions, a CI copy containing PII, an unpurged DLQ, tokens captured in logs, or a vendor that has not confirmed disposition. Each category entails distinct technical obligations, evidence standards, and approval workflows.

Hypothetical example: a delivery system deletes recipient details from its primary database. The team closes the `DELETE_CUSTOMER` ticket after a query returns 404, yet Redis still caches the record, a Kafka DLQ retains old events, a partner already downloaded a CSV, and backups could restore the row. If the backlog simply checks off "source deleted," the organization both **misses downstream copies** and misreports completion. A sound backlog records separately **source row verified disposed**, **cache pending**, **DLQ pending**, **partner response unknown**, and **backup retained under approved schedule/restore gate**, claiming completion strictly for the evidenced scope.

> **Core principle:** **Detect -> prioritize by risk -> remediate under proper authority -> test on the data plane -> verify per object/copy -> monitor for recurrence.** "Ticket closed," "pull request merged," "provider returned Accepted," and "scanner shows no further alerts" are **never automatic proof that an issue is fully resolved**.

All policies, field names, labels, thresholds, deadlines, roles, and code examples in this lesson are educational illustrations, **not any organization's official policy, default SLO, or universally applicable legal rule**. Consult data owners, security/privacy/legal teams as applicable, records management, contracts, and real vendor configurations.

## 1. Learning objectives

After this lesson, learners should be able to:

1. Explain the role of a remediation backlog across **monitoring, data classification, minimization, DLP, access, retention, deletion, and lifecycle governance**.
2. Distinguish **detection, finding, vulnerability, incident, task, remediation plan, exception, accepted risk, and verified closure**.
3. Construct an actionable ticket specifying **source/field/copy scope, classification, purpose, owner, finding evidence, desired control, dependencies, due policy, and verification criteria**.
4. Design a **state machine**, transition rules, authorization controls, re-open handling, SLA/OLA tracking, holds, and deadline history.
5. Prioritize by **risk tier, exposure, exploitability, volume, time, confidence, and owner readiness** rather than treating all tickets equally.
6. Maintain a **duplicate/correlation/parent–child ticket graph** without inflating or distorting counts during splits, merges, or reassignments.
7. Author playbooks for mislabeling, missing classification, API over-sharing, masking gaps, DLP findings, logs, SaaS, AI/RAG, events, backups, and nonproduction copies.
8. Distinguish **source fix, containment, temporary mitigation, compensating control, durable remediation, accepted exception, and per-copy verified disposition**.
9. Compute and interpret **backlog size, aging, time-to-triage, time-to-remediate, overdue, inflow/outflow, reopen rate, burn-down, and risk exposure time**.
10. Build **SQL fact tables/queries, YAML policies, JSON tickets, Java services, and Mermaid diagrams**, while recognizing data limitations.
11. Design **alerts, dashboards, runbooks, incident escalations, audit trails, evidence vaults, and least privilege** without turning the backlog into a raw PII warehouse.
12. Apply **unit/integration/E2E/contract tests** to verify outcomes and prevent regression instead of stopping at "fix committed."

## 2. What a remediation backlog is—and is not

A backlog focuses on **work items with concrete actions, owners, and verifiable closure criteria**. A single finding can spawn multiple tracks: blocking public access first, correcting labels, fixing pipelines, disposing of copies, testing, and re-verifying.

| Entity | Meaning | What must not be inferred |
|---|---|---|
| **Detection signal** | Scanner or monitor observed an indicator. | Confirmed accuracy. |
| **Finding** | Categorized issue with scope and evidence. | Complete remediation plan exists. |
| **Remediation ticket** | Work item with owner, action, and priority. | Fix has been applied. |
| **Incident** | Event requiring structured incident response. | Can wait in a sprint backlog. |
| **Containment** | Reduces ongoing exposure immediately. | Root cause and copies are resolved. |
| **Root-cause fix** | Fixes the defect generating the issue. | Existing data and leaked copies vanished. |
| **Compensating control** | Mitigates risk before the root cause is fixed. | Equivalent to durable remediation. |
| **Risk exception/acceptance** | Authorized decision within defined scope. | Issue verified as fixed. |
| **Verification evidence** | Measurements or readbacks from the data plane. | Nothing unknown exists outside scope. |
| **Closure** | Contract-governed conclusion backed by evidence. | Every copy worldwide has ceased to exist. |

### 2.1. Backlogs hold technical debt and data obligations

A missing label is governance debt; a public Restricted export can be an incident; a pending vendor copy deletion is a lifecycle obligation; a stale access grant is a security finding. Do not force all of them into one code-bug mold.

### 2.2. Never substitute a backlog for incident response

When exposed live credentials, public endpoints serving Restricted records, or unauthorized privilege changes are discovered, **immediate containment and incident escalation** may be required, using the backlog afterward to track durable fixes and copy cleanup. Never queue active critical exposures for ordinary sprint planning.

### 2.3. Never turn the backlog into a data lake

Tickets need only controlled refs, finding type, status, owner, severity, `evidenceRef`, and safe summaries; **never attach raw phone numbers, card numbers, tokens, full logs, email bodies, or CSV exports** as proof.

## 3. Scope: types of data-protection backlog items

Backlogs can span:

| Category | Examples |
|---|---|
| Inventory gap | SaaS app, bucket, or topic lacks an owner or connector. |
| Classification gap | New field marked `UNKNOWN`; unlabeled file. |
| Misclassification | Raw contact labeled `Public`; conflicting labels. |
| Label propagation | ETL or RAG index drops classification/ACL metadata. |
| Collection overreach | Form mandates fields unnecessary for the purpose. |
| Processing overreach | Job reads/retains raw inputs when aggregates suffice. |
| Access/ABAC | Role can read raw data outside its authorized purpose. |
| Masking | UI masks values while API returns raw fields. |
| Sharing/DLP | Sensitive CSV sent to wrong recipient or public link. |
| API/event contract | Full entity emitted onto a shared topic. |
| Logs/telemetry | Request bodies or credentials captured in gateway/APM logs. |
| Test/development | Production data exported into CI or developer laptops. |
| Retention | Past due without disposition; failing purge job. |
| Deletion/correction | Deleted at source while search or warehouse retains data. |
| Backup/restore | Restore risks resurrecting tombstoned records. |
| Third-party/SaaS | Provider has not confirmed cleanup. |
| Analytics/AI | Datasets or model prompts use data outside approved purpose. |
| Quality/accuracy | Wrong source field drives erroneous decisions. |
| Monitoring coverage | Connector 403s, partial scans, QA false negatives. |

### 3.1. Multiple findings can share one root cause

An ORM entity serializing all attributes may cause overexposure simultaneously in REST responses, logs, and event streams. A parent remediation fixes the root cause while **retaining child work items** to address each emitted copy and recipient.

### 3.2. Zero observed issues does not imply safety

A scanner losing permissions stops reporting new issues. Missing telemetry and unobservable copy paths are valid findings in themselves—never close them as "zero incidents."

### 3.3. Prioritize high risk over cosmetic dashboard metrics

One public Restricted object may outweigh thousands of unlabeled Internal fields. Backlogs direct capacity toward **consequence and active exposure**, not merely item counts.

## 4. Management units and finding scope

A finding must identify an **object and condition** specific enough for an owner to fix and a verifier to test.

| Finding unit | Illustrative identity | How to verify |
|---|---|---|
| Field/schema path | `sourceRef` + `fieldPathRef` + version | Label readback, schema diff |
| API operation | `serviceRef` + `operationRef` + profile | Actual response + auth tests |
| Object/version | `storageRef` + `opaqueObjectRef` + version | Effective ACL/label/retention |
| Sharing edge | `sourceRef` -> `recipientRef` + purpose | Recipient scope/contract |
| Event field | `topicRef` + `eventType` + `schemaVersion` + path | Payload contract/broker ACL |
| Log stream | `emitterRef` + `eventSchemaRef` | No raw field + sink inspection |
| Data copy | `copyRef` + `sourceVersion` + location | Disposition/readback |
| IAM grant | `principalRef` + `resourceRef` + action | Effective access after change |
| Retention job | `recordFamilyRef` + `scheduleRef` | Job outcomes and exceptions |
| Connector gap | `sourceRef` + scan capability | Complete scan + health |
| AI/RAG index | `indexRef` + `sourceSet` + `policyVersion` | Current ACL/label/lineage |
| Incident effect | `incidentRef` + affected scope | Approved response milestones |

### 4.1. Overly broad issues resist proper closure

"Delete PII across the system" has no measurable completion boundary. Split by source, copy, operation, tenant scope, recipient, and risk tier under a coordinating parent.

### 4.2. Overly granular issues trigger ticket storms

If a misconfigured logger generates 50,000 matching log events, a parent ticket fixing the logger plus a child copy-disposition plan is far more effective than 50,000 duplicate tickets, while preserving occurrence counts, affected scope, and evidence.

### 4.3. Unknown membership

A lineage edge showing a warehouse dataset *may* contain affected data does not prove which specific rows belong. Mark the ticket `CANDIDATE_COPY/UNKNOWN` and resolve membership before destructive operations.

## 5. Keeping finding taxonomy and severity taxonomy separate

**Finding category** describes what went wrong; **severity** reflects current/potential impact; **priority** determines execution order based on risk and capacity.

### 5.1. Deviation categories

- `MISSING_LABEL`, `INVALID_LABEL`, `STALE_LABEL`, `LABEL_DOWNGRADE`, `LABEL_CONFLICT`.
- `UNINVENTORIED_SOURCE`, `UNOBSERVABLE_CONNECTOR`, `PARTIAL_SCAN`, `UNOWNED_ASSET`.
- `EXCESSIVE_COLLECTION`, `EXCESSIVE_RESPONSE_FIELD`, `UNAUTHORIZED_RECORD_ACCESS`.
- `UNMASKED_RAW_FIELD`, `UNAPPROVED_SHARE`, `PUBLIC_SENSITIVE_OBJECT`.
- `RAW_SECRET_IN_LOG`, `SQL_BIND_CAPTURE`, `EVENT_PAYLOAD_OVEREXPOSURE`.
- `RETENTION_EXPIRED_UNDISPOSED`, `UNVERIFIED_DELETION`, `STALE_REPLICA`.
- `UNCONTROLLED_TEST_COPY`, `AI_CONTEXT_OUTSIDE_PURPOSE`, `RESTORE_RESURRECTION`.
- `MISSING_AUDIT`, `UNKNOWN_VENDOR_COPY`, `UNSUPPORTED_DATA_MODALITY`.

### 5.2. Base severity on impact, not detector name

A missing label on Public documentation differs starkly from a missing label on a publicly linked credential file. Factor in expected classification, effective access/exposure, environment, volume, Integrity/Availability impact, and obligations.

### 5.3. Handle confidence carefully

Low detector confidence does not diminish potential impact if a public object appears to contain credentials. Open `REVIEW_HIGH_IMPACT` and apply policy-authorized containment while verifying content through authorized workflows; avoid gating action solely on an uncalibrated ML threshold.

### 5.4. Do not derive statutory deadlines from severity

Remediation timelines stem from internal policy, contracts, regulators, or incident plans. Labels like S1/S2 and hour limits in this lesson are illustrative, not substitutes for approved requirements.

## 6. What makes a remediation ticket actionable?

Suggested template:

| Field | Function | Safety notes |
|---|---|---|
| `findingRef`/`ticketRef` | Identity, deduplication | Opaque; no raw PII |
| `findingCategory` | Standardized violation type | Enum; avoid arbitrary free text |
| `sourceRef`/`unitRef`/`version` | Target requiring remediation | Access-controlled mapping |
| `scope`/`environment`/`tenantCompartment` | Coverage boundary | Never include tenant secrets |
| `classification`/`riskTier` | Prioritization | From trusted evidence |
| `dataPurpose`/`recipientScope` | Context | Requires owner approval |
| `detectedAt`/`firstSeenAt` | Aging | Separate event time from scan time |
| `evidenceRef`/`detectorRef` | Reproducibility | Never attach raw matches |
| `observedControlState` | Current reality | Note scan mode and limitations |
| `requiredEndState` | Acceptance bar | Measurable criteria |
| `accountableOwner`/`executor`/`reviewer` | Accountability | RACI and SoD |
| `severity`/`priority`/`reason` | Triage | Per approved scoring |
| `duePolicyRef`/`effectiveDueAt` | Timeliness | Versioned history |
| `dependencies`/`parentRef` | Work graph | Guard against cycles |
| `state`/`stateChangedAt` | Workflow | Append-only transitions |
| `remediationPlanRef`/`changeRef` | Remediation design | Scope and rollback plan |
| `exception`/`hold` refs | Exceptions | Never convert automatically into Verified |
| `verificationPlanRef` | Test/readback plan | Executed before ticket closure |
| `actualOutcome`/`evidenceAt` | Result | Verified/Pending/Held/Unknown |
| `recurrenceRef` | Recurrence | Never resets prior history |

### 6.1. Tickets need both expected and actual states

"Block public download" is an objective; **observing effective `DENY` for anonymous principals against the exact object/version** is part of the evidence. Note limitations because a single test does not cover every alternate path.

### 6.2. Never paste sample sensitive values

Use categories such as "payment credential found in gateway telemetry" alongside a controlled `evidenceRef`; never write raw JWTs or first/last 4 card digits in ticket titles or chat messages.

### 6.3. Frame descriptions in actionable terms

Instead of "fix sensitive data," write "remove raw `recipientPhone` from `OrderStatusView` response, add negative contract tests, and review retained API gateway logs."

## 7. Remediation backlog state machine

An illustrative state machine separating findings from copy-disposition outcomes:

~~~mermaid
flowchart TD
    A["DETECTED"] --> B["TRIAGE"]
    B --> C{"Valid finding?"}
    C -->|No, verified false positive| X["FALSE_POSITIVE_CLOSED"]
    C -->|Yes| D["OWNED_AND_SCOPED"]
    D --> E["PLANNED"]
    E --> F["IN_REMEDIATION"]
    F --> G["READY_FOR_VERIFICATION"]
    G --> H{"Evidence passes?"}
    H -->|Yes, complete scope| I["VERIFIED_CLOSED"]
    H -->|No| J["REOPENED"]
    J --> D
    D --> K["BLOCKED_OR_DEPENDENT"]
    K --> E
    D --> L["EXCEPTION_REVIEW"]
    L --> M["RISK_ACCEPTED_WITH_EXPIRY"]
    M --> N["REVIEW_AT_EXPIRY"]
    N --> D
    F --> O["INCIDENT_ESCALATED"]
    O --> F
~~~

### 7.1. Define strict state semantics

`DETECTED` does not mean confirmed; `TRIAGE` may identify duplicates or false positives; `READY_FOR_VERIFICATION` means the executor asserts deployment and submits evidence; `VERIFIED_CLOSED` is granted solely by an authorized verifier meeting acceptance criteria.

### 7.2. Keep closure types distinct

`FALSE_POSITIVE_CLOSED` requires reason and evidence; `DUPLICATE_LINKED` points to a canonical ticket; `RISK_ACCEPTED_WITH_EXPIRY` is not remediation; `VERIFIED_CLOSED` represents contract-verified completion. Dashboards must distinguish them rather than labeling all closed items "fixed."

### 7.3. Never reset finding age on reopen

If a finding opened last month was prematurely closed, reopening it must preserve `originalFirstSeenAt`, incident links, and copy history. Never open a fresh ticket to reset SLA clocks.

### 7.4. Incident escalation is an event, not necessarily a terminal state

A critical public exposure requires parallel incident workflows; the backlog retains durable remediation tasks and recovery evidence rather than parking the incident as "blocked" waiting on a sprint.

## 8. State transition rules and authorization controls

| Transition | Authorized actor | Required evidence / conditions |
|---|---|---|
| Detected -> Triage | Scanner/rules/triage bot | `sourceRef`, category, `observedAt` |
| Triage -> Confirmed | Qualified triager | Scope, confidence, control evidence |
| Triage -> False positive | Risk-tiered independent reviewer | Reason, validation evidence |
| Confirmed -> Owned | Accountable owner assignment | Owner acceptance / routing |
| Owned -> Planned | Executor + owner | Scoped remediation plan / rollback |
| Planned -> In progress | Executor | Work item / `changeRef` |
| In progress -> Ready to verify | Executor | Deployed config/version, tests |
| Ready -> Verified closed | Authorized verifier | Actual readbacks, checks, copy outcomes |
| Ready -> Reopened | Verifier/monitor | Failed acceptance, `evidenceRef` |
| Any active -> Blocked | Owner/triager | Dependency, blocker reason, next action |
| Active -> Exception review | Approved risk authority | Scope, justification, expiry |
| Exception -> Risk accepted | Independent authority | Mitigations, residual risk, review date |
| Expired exception -> Active | Policy/reviewer | Updated risk re-triage |
| Active -> Incident escalation | Security/incident trigger | `incidentRef`, containment decision |

### 8.1. Separation of duties

For high-risk findings, the author of a fix should not verify and close their own ticket when policy mandates independent verification. Data owners govern classification, IAM owners verify effective privileges, and records/legal review holds and retention.

### 8.2. Never transition to CLOSED on PR merge

"PR merged," "deployment green," or Jira status "Done" indicate workflow progress, not remediation. Verify actual production/staging outputs against the live deployment environment and in-scope copied data.

### 8.3. Record full transition history

Log actor, prior/new states, `occurredAt`, `policyVersion`, reason/category, and `evidenceRef`. Never overwrite historical transitions when changing owners, priorities, or due dates.

## 9. Severity, priority, urgency, and SLA/OLA

Four frequently confused concepts:

- **Severity:** Potential or ongoing impact based on sensitivity, exposure, Integrity/Availability, and obligations.
- **Urgency:** Time sensitivity driven by exposure window, approaching deadlines, public reachability, or business events.
- **Priority:** Execution ordering weighing severity, urgency, dependencies, cost/risk reduction, and organizational policy.
- **SLA/OLA/SLO:** Authoritative commitments, internal agreements, or targets for response/remediation; severity does not invent legal deadlines.

### 9.1. "Critical" may trigger an incident rather than waiting in backlog

A public export containing authentication credentials may demand immediate containment and rotation under incident protocols, while the backlog tracks root-cause fixes and downstream cleanup.

### 9.2. A Medium task can block a Critical fix

A missing API gateway audit permission (Medium) may block verification that a Restricted export (Critical) was actually halted. Prioritize the Medium dependency along the critical path without fabricating a Critical severity for it.

### 9.3. Timeboxes never erase obligations

An expiring risk acceptance does not eliminate classification or deletion duties where legal or contractual obligations prohibit waivers. Authorities must respect hard constraints.

## 10. Explainable risk-scoring model

An illustrative internal score helps sort backlogs **without replacing owner judgment or incident triggers**:

~~~text
Inputs (bounded, controlled):
  impactTier           = 1..5
  effectiveExposure    = 1..5
  exploitationEase     = 1..5
  affectedScope        = 1..5
  evidenceUncertainty  = 1..5
  timeCriticality      = 1..5

examplePriorityScore =
    4 * impactTier
  + 3 * effectiveExposure
  + 2 * exploitationEase
  + 2 * affectedScope
  + 1 * evidenceUncertainty
  + 3 * timeCriticality
~~~

### 10.1. Scores are heuristics, not loss probabilities

Coefficients like 4, 3, 2 are purely illustrative. Never present this score as expected financial loss or probability; production scoring requires approved policy, calibration, and bias review.

### 10.2. Never assign UNKNOWN to LOW

An unscanned source might contain Restricted data. High uncertainty raises review priority without substituting for true classification. Apply conservative risk tiers and explicit uncertainty flags until resolved.

### 10.3. Hard overrides

Certain triggers mandate a priority floor or incident escalation regardless of score: publicly exposed Restricted data, leaked active credentials, unauthorized bulk exports, hold violations, or resurrection of deleted records.

### 10.4. Avoid optimizing solely for "quick wins"

Optimizing weekly closed ticket counts encourages closing 200 Low items while leaving 1 Critical exposure open. Report risk-weighted exposure reduction alongside throughput.

## 11. Due dates, aging, and SLA clocks

Each ticket tracks at least **`detectedAt`/`firstSeenAt`, `triagedAt`, `assignedAt`, `startedAt`, `readyAt`, `verifiedAt`, and `effectiveDueAt`**. To measure backlog aging accurately, never alter `firstSeenAt` on splits or reassignments.

### 11.1. Age of an open issue

\[
A_i(t)=\max(0,\;t-\mathrm{firstSeenAt}_i)
\]

`firstConfirmedAt` may be tracked separately, but never swap clocks silently across reports. Age measures how long an issue remained in scope, not active engineering effort.

### 11.2. Response time vs remediation time

`Time-to-triage = triagedAt - firstSeenAt`; `Time-to-owner = ownerAcceptedAt - firstSeenAt`; `Time-to-verify = verifiedAt - firstSeenAt`. Incidents maintain separate containment clocks. Do not compare these four metrics as one uniform SLA.

### 11.3. Clocks during BLOCKED / HOLD

Time spent waiting on a vendor remains active risk exposure; track active engineering duration separately, **never subtract blocked age from total exposure**. Legal holds alter permitted disposition without rendering sensitive exposure harmless.

### 11.4. Due date policies and edit history

`effectiveDueAt` must reference its source policy, start condition, decision-time priority, approved extensions, and full audit history. Never rewrite `firstSeenAt` to clear overdue flags; extensions require formal authority and residual-risk visibility.

### 11.5. Business calendars, timezones, and leap conditions

A 3-business-day SLA differs from 72 hours. Version business calendars, timezones, and holiday schedules per approved policy; store timestamps in UTC/offset and convert cleanly for display rather than parsing naive date strings.

## 12. Ownership and RACI for remediation

| Role | Authority / decisions | Prohibited actions |
|---|---|---|
| Data owner | Purpose, classification, declassification approval | Running production deletions without an operator |
| Data steward | Inventory, label lineage, policy consistency | Downgrading Restricted labels without authority |
| Application owner | Modifying API/DTO/event/storage logic | Unilaterally authorizing external raw sharing |
| IAM/platform owner | ACLs, effective access, service identities | Overriding records retention rules |
| SRE/operations | Deployments, monitoring, availability validation | Closing privacy findings lacking data evidence |
| Security reviewer | Incident triage, threat/control validation | Using an incident as pretext to retain raw data forever |
| Privacy/records/legal (as applicable) | Obligations, retention/holds, rights requests | Granting blanket runtime access to staff |
| Vendor/partner sponsor | Contracts, external copy follow-up | Claiming full vendor deletion without proof |
| QA/verifier | Scoped acceptance testing | Altering policy rules to make tests pass |
| Program/backlog manager | Prioritization, dependencies, aging, escalation | Changing severity solely to meet KPIs |
| Auditor | Read-only scoped evidence access | Modifying ticket history or raw sources |

### 12.1. Accountable owner vs execution assignee

A data owner decides classification; a developer writes the PR; an IAM owner tightens grants; a verifier checks outputs; a program manager coordinates. Tickets must distinguish accountability from execution.

### 12.2. Ownership gaps are findings too

An unowned bucket must never become `CLOSED_BY_DEFAULT`. Create an `UNOWNED_ASSET` / `OWNER_ESCALATION` finding routed to default accountable groups with timelines and conservative access controls.

### 12.3. Third-party dependencies require an internal sponsor

Never leave a ticket indefinitely "waiting on vendor" without an internal owner, expected next check-in, response evidence, and review deadline. The internal sponsor remains accountable for follow-through.

## 13. Finding sources and the backlog ingest pipeline

A remediation backlog should not rely solely on manual tickets; it needs automated feeds carrying **provenance and completeness metadata** from governance and operational systems.

| Producer | Typical findings | Checks required |
|---|---|---|
| Data catalog/inventory | Missing label, unknown owner | Scope, last scan time, staleness |
| DLP/content classifier | Sensitive content in wrong location | Confidence, FPs, safe match handling |
| IAM/access review | Overprivileged service account, public link | Effective privileges, role trust |
| API/contract CI | Unapproved response fields | Serializer/runtime behavior |
| Database schema diff | New JSON field or column | Source label and consumers |
| Object storage scan | Public sensitive export, versioned copy | Source/version, real ACL |
| SaaS inventory | Unapproved app, guest, or link | Provider API limitations |
| Logging/APM detector | Raw bodies, tokens, customer IDs | Detector provenance, downstream copies |
| Messaging broker | Unreviewed consumer, DLQ retention | Historical schema versions |
| Retention/deletion service | Failed or pending disposition | Holds, copy evidence, restore |
| Backup/DR exercise | Stale ACLs or tombstones on restore | Isolated validation |
| Analytics/RAG/ML | Index missing source labels/purposes | Lineage, rights, derived outputs |
| CI/test scanner | Production-like fixtures, secrets in Git | Incident/credential handling |
| Human report | Mislabeling or improper sharing | Safe evidence, independent validation |

### 13.1. No single producer yields absolute truth

A scanner spotting a `"phone"` column infers PII without verifying contents; API detectors can miss error paths; SaaS inventories miss local exports. Record `observedAt`, scan mode, confidence, and source limits.

### 13.2. Idempotent ingest

Re-running a scanner 10 times must not spawn 10 duplicate tickets. Normalize fingerprints by finding type, source/version, affected rule, and tenant scope—while avoiding merging distinct incidents across separate time episodes merely due to identical paths.

### 13.3. Never treat ingest failures as zero findings

Connector 403s, full queues, throttling, or incomplete pagination must open a monitoring-coverage gap with an owner. Never claim backlog reduction when a finding producer goes dark.

### 13.4. Exclude raw matches from source ingest events

Even if a DLP matcher identifies a card number or secret, ingest needs only category, `sourceRef`, `policyRef`, occurrence count, and a controlled `evidenceRef`. Keep matched strings out of Jira and Slack.

## 14. Normalization, deduplication, clustering, and recurrence

### 14.1. Fingerprints must represent the underlying issue

An illustrative normalized fingerprint:

~~~text
fingerprint = H(
    findingCategory,
    canonicalResourceRef,
    tenantScopeRef,
    affectedFieldOrPolicyRef,
    ruleVersion
)
~~~

`H()` is merely an internal hash or synthetic ID—**it does not anonymize inputs**; refs remain linkable and require governance. Never include raw PII in fingerprints.

### 14.2. When to merge?

Merge duplicate alerts sharing root cause and scope when one fix and verification cover them, retaining occurrence windows, affected counts, and detected versions. Never merge "phone leaked via API" with "phone leaked in backups" into one closure when backends need distinct remediation.

### 14.3. When to split?

Split when recipients or copies have distinct owners, privileges, holds, or verification needs. A parent may state "stop raw body logging," while children track gateway config, APM vendor purge, CI artifacts, and historical SIEM exports.

### 14.4. False positives differ from duplicates

A false positive has approved evidence showing detector error or absent conditions; a duplicate reflects an existing finding already tracked elsewhere. Both require closure reasons and linked `canonicalRef` pointers.

### 14.5. Recurrence after verification

An issue reappearing post-verification must create a recurrence link/`episodeRef` preserving prior incident history—never reset `firstSeen` or obscure past remediation failure.

## 15. Parent–child backlogs and copy-level work

A primary misconfiguration leaves multiple copies behind, so a single "fix source" parent cannot describe complete closure.

~~~mermaid
flowchart TD
    P["Parent: raw contact in delivery status output"] --> S["Fix source DTO projection"]
    P --> G["Review API gateway historical logs"]
    P --> C["Invalidate scoped client/cache copies"]
    P --> E["Audit event/DLQ historical payload"]
    P --> W["Reconcile warehouse materializations"]
    P --> V["Partner/SaaS recipient follow-up"]
    P --> B["Backup and restore constraints"]
    S --> T["Regression tests for future outputs"]
    G --> X["Actual evidence per copy"]
    C --> X
    E --> X
    W --> X
    V --> X
    B --> X
    T --> Z["Review parent closure readiness"]
    X --> Z
~~~

### 15.1. Parent closure predicate

Depending on approved scope, a parent achieves `VERIFIED_CLOSED` only when all mandatory children reach valid end states such as `VERIFIED_DISPOSED`, `VERIFIED_RESTRICTED`, or `HELD_APPROVED` per contract; `PENDING` or `UNKNOWN` children cannot silently pass as success.

### 15.2. Never break backups just to close a parent

Immutable backups bound by legal/contractual retention often cannot be purged immediately. The parent may transition under an approved scoped hold/exception with restore gates and scheduled disposition—never falsely claiming universal erasure.

### 15.3. Dangling dependencies

A "vendor copy disposition" child requires an internal sponsor. If the vendor provides no delete capability, document limitations and pursue approved risk/contract escalation instead of marking "No Action Needed" unapproved.

### 15.4. Scope creep and new secondary copies

During investigation, a support engineer might export full logs into a CSV, spawning a new copy. Copy ledgers and change controls must track secondary artifacts.

## 16. Dependency graphs and critical paths

Remediation often follows a sequence: **stop active egress -> scope impact -> fix source -> run regression tests -> dispose of copies -> verify**. Lower-severity items do not always go last.

### 16.1. Dependency categories

- **Technical:** SDK/client version, schema migration, deployment window, cache key changes.
- **Authorization:** data owner approval, IAM grants, security review.
- **External:** provider tickets, contracts, deletion APIs, region/location constraints.
- **Lifecycle:** legal holds, retention expiry, backup rotation.
- **Evidence:** missing connectors, source readbacks, scanner calibration.
- **Business:** partner migration, supported client upgrades, DR availability.

### 16.2. Blockers do not pause risk clocks

A ticket blocked by a vendor outage may still expose public data; track `blocked_duration` alongside `total_open_exposure_age` while evaluating temporary containment and escalation.

### 16.3. Safe parallel execution

Source fixes and historical log reviews can run concurrently, whereas deletion actions require record-membership and hold verification first. Never trigger batch purges before approvals and scope are verified.

### 16.4. Circular dependency graphs

If a data owner awaits scanner classification while the scanner awaits owner-granted permissions, the backlog manager must surface the cycle and escalate rather than letting tickets sit in "Waiting" indefinitely.

### 16.5. Critical-path visibility

Dashboards should highlight tasks blocking Critical/High parents and the earliest safe actions. A Medium connector fix can be a prerequisite for High deletion verification.

## 17. Triage: from raw detection to actionable work

A structured triage checks:

1. Which source emitted the finding—direct evidence or inference?
2. Does the asset still exist in current scope, or is it stale?
3. What is the data classification, and what risk applies if `Unknown`?
4. Is there active exposure, a public link, unauthorized access, live secrets, or a deletion violation?
5. Is this an incident requiring immediate containment?
6. Have preliminary root cause and affected flows/copies been identified?
7. Is there an existing duplicate or open parent remediation?
8. Who are the accountable owner, executor, and (if needed) independent verifier?
9. What are the required end state and closure tests?
10. Which SLA/priority policy and external deadlines apply?
11. What dependencies remain unresolved?
12. Which records, privacy, security, or vendor reviewers are needed?
13. What exposure risk does the evidence, ticket, or log collector itself introduce?
14. Are short-term mitigations available without sacrificing Integrity/Availability?
15. Where data is insufficient, what `Unknown` state is logged and who owns resolution?

### 17.1. Missing owners do not excuse skipping triage

Route via default accountable groups from source inventories, escalate, and discover ownership. An unowned public storage asset must still be contained under incident policy when authorized.

### 17.2. Detector quality shapes triage without erasing risk

A regex finding may turn out to be a false positive. For high-impact exposures, prioritize access containment first where justified, then verify contents through authorized channels.

### 17.3. Never copy raw samples during review

If human reviewers must inspect payload contents, view them inside authorized source systems or evidence vaults—never copy raw matches into the backlog. Record `resultRef` and validation type only.

## 18. Remediation types and verified criteria

| Action type | Example | Verification needed |
|---|---|---|
| **Contain** | Disable public read on bucket | Effective denial / readback |
| **Correct classification** | Replace wrong Public tag with Restricted | Source label + downstream propagation |
| **Minimize collection** | Drop mandatory raw DOB from form | Payload absent + server-side rejection |
| **Minimize processing** | Filter early; eliminate `SELECT *` | Query/trace/row-scope checks |
| **Output projection** | Remove raw contact from DTO | Negative tests on actual API responses |
| **Enforce authorization** | ABAC tenant/field checks | Cross-tenant and raw exports denied |
| **Mask/redact** | Backend masked representation | Raw values never reach unapproved clients |
| **DLP/block sharing** | Export policy blocks Restricted files | Policy decision + egress tests |
| **Stop raw logging** | Disable body/header/SQL bind capture | App/gateway/APM sink checks |
| **Expire/delete** | Purge expired logs and caches | Per-copy readbacks and hold checks |
| **Restrict retained copy** | Isolate backup access | Effective IAM + restore gate |
| **Reclassify derived data** | Update RAG index source labels | ACL, label, and retrieval tests |
| **Fix scanner** | Resolve 403s and pagination bugs | Complete eligible scan and watermark |
| **Vendor disposition** | Partner purge request | Recipient evidence and documented limits |
| **Change process** | CI regression gate | Passing automated tests + owner adoption |

### 18.1. "Fixed in code" is a step, not an outcome

If code changes fail to deploy or older replicas stay running, the data plane remains vulnerable. Require `deploymentRef`, environment, and `testRef`, not just commit hashes.

### 18.2. Check retention and holds before destructive actions

Overdue data cannot always be deleted immediately when legal holds apply. Restrict access, preserve under hold controls, and schedule disposition upon hold release.

### 18.3. State verified scope explicitly

"API v2 no longer returns raw phone across 3 tested operations and 2 roles" is an evidenced claim; "phone is gone everywhere" overclaims unless logs, caches, and partners were verified.

## 19. Classification backlog: missing, invalid, stale, and conflicting labels

### 19.1. Missing labels

Data owners establish trusted classifications and purposes at the source; automated suggestions can assist, but never auto-approve `PUBLIC` simply because no PII pattern matched.

### 19.2. Incorrect lower labels

If a source holding credentials is tagged `Internal`, apply an approved `Restricted` correction and check downstream propagation; active external sharing may demand an incident review. Label downgrades require formal authority and justification.

### 19.3. Stale labels after schema updates

A verified dataset adding a new unstructured column does not retain verified status across every field. Spawn child tasks to classify the new field, verify inherited parent policies, and update consumer profiles.

### 19.4. Cross-system label conflicts

Source is `Restricted`, while a warehouse copy reads `Internal`. Do not resolve solely by string comparison: approved transformations (aggregation/redaction) may justify lower sensitivity if backed by owner approval and evidence; if raw values were copied, treat the conflict as high risk.

### 19.5. Units and denominators

One unlabeled field spanning two table versions represents two eligible units. Avoid closing one generic ticket while runtime v1, v2, and backups remain unchecked; update coverage denominators by scope and version.

### 19.6. Verification

Read back trusted source labels/versions, source-to-sink mappings, owner approvals, and runtime controls (ACLs, masking, DLP) where applicable. A newly added catalog tag alone proves nothing about downstream enforcement.

## 20. Data minimization backlog: removing excess collection and API exposure

Minimization fixes often entail functional trade-offs: features must continue working once superfluous raw fields are removed.

### 20.1. Collection overreach

A form collects phone and address merely to display order status when `session`/`userRef` already suffices. Assess necessity per purpose and strip unneeded fields from input DTOs, forms, validation, storage, and downstream pipelines.

### 20.2. Processing overreach

An ETL job pulls full customer tables solely to count orders. Move projection and aggregation to the source within tenant/purpose bounds; test against `SELECT *` and intermediate raw datasets.

### 20.3. Excessive API responses

Backend returns an ORM entity and leaves masking to UI code. Refactor to explicit DTO/repository projections and field authorization; test JSON payloads (happy and error paths), nested GraphQL fields, gRPC messages, and caches.

### 20.4. Event payload over-sharing

`DeliveryStatusChanged` broadcasts full addresses and phones to analytics consumers. Introduce minimal event schemas and audit consumer migrations, outboxes, DLQs, backfills, and replays; wire compatibility does not equal privacy approval.

### 20.5. Verification requires positive functional tests

If removing data breaks legitimate delivery workflows, remediation fails acceptance. Pair negative leak checks with authorized positive functional tests—never "deny everything" just to clear the backlog.

## 21. Masking, ABAC, and sensitive access remediation

### 21.1. UI masking never replaces backend access control

Rendering `*******` in the browser while HTTP JSON carries the raw string fails remediation. Transform representations before the backend->client boundary.

### 21.2. Separating fields and actions

`READ_MASKED`, `REVEAL_RAW`, `COPY_RAW`, `EXPORT`, `UPDATE`, and `DELETE` are distinct actions. Granting `READ` must not imply `EXPORT`; test across users, tenants, and cases.

### 21.3. Label-based ABAC needs trusted inputs

Never trust client-supplied `"classification":"PUBLIC"` or `tenantRef` attributes. Resolve active labels, owners, and purposes from trusted registries and identities from verified sessions; test spoofing attempts.

### 21.4. Effective access spans multiple paths

IAM groups, resource policies, signed URLs, OAuth scopes, external guests, service-account impersonation, backup restore rights, and local SaaS roles all confer privileges. A single 403 for user A does not prove every path is closed.

### 21.5. Readback and drift monitoring

After tightening grants, evaluate effective privileges and external recipient paths natively per platform; deploy periodic canaries and access reviews rather than relying solely on IaC diffs.

## 22. DLP, sharing, and external recipient backlogs

A DLP alert may signify data was **already shared**, not merely that a policy is missing. Remediation separates preventing future leaks from addressing existing copies.

### 22.1. Input scope

Data class, owner/purpose, recipient type, sharing channel (email, SaaS link, API, USB, partner webhook), policy decision, observed exposure, time window, and existing copies.

### 22.2. Egress boundary controls

- Block, restrict, warn, require justification, or enforce approval per policy.
- Restrict recipient domains, tenant/record scopes, link ACLs, and expiry.
- Encrypt where required, noting that encryption never legitimizes out-of-purpose sharing.
- Enforce action-specific quotas and bulk-export permissions.
- Tighten event topic/consumer ACLs and contract allowlists.

### 22.3. False positives, overrides, and exceptions

DLP matchers can misidentify formatted strings. Closing a false positive needs verified evidence; owner overrides require scope and expiry, never blanket allow-alls to turn dashboards green.

### 22.4. Partners have already downloaded files

Revoking a link halts future fetches without erasing already downloaded copies. External recipient follow-ups, contractual notices, retention tracking, and evidence form separate child tasks; never mark "globally resolved" solely on link revocation.

### 22.5. AI providers and external processors

Sending raw prompts or records to an external model provider is egress. Establish approved field profiles, purposes, regions, retention contracts, and evidence; removing raw data from new calls never proves historical provider copies disappeared.

## 23. Logging, telemetry, and secret leakage remediation

### 23.1. Capturing at source prior to collectors

If a Spring controller logs full request DTOs, scrubbing downstream at a vendor collector leaves local stdout, sidecar, and process logs exposed. Fix at the source using structured metadata-only logs excluding bodies, headers, tokens, and SQL bind parameters.

### 23.2. Commonly overlooked producers

API gateways, WAFs, service meshes, HTTP wire debugging, ORM bind loggers, exception cause chains, distributed trace baggage, APM SDKs, Kafka consumer error handlers, CI reports, and support ticket attachments.

### 23.3. Credential leaks are incident candidates

Real bearer tokens in logs demand immediate rotation/revocation review plus session, recipient, vendor-export, and copy analysis. Never paste leaked tokens into tickets to verify a match.

### 23.4. Sampling does not substitute for minimization

Even 1% sampling retains raw secrets across some records. Test sinks with synthetic canaries, inspect production-like configs, and verify source omission rather than equating lower log byte volume with compliance.

### 23.5. Historical log copies

Fixing the source stops future leaks, while log indexes, cold archives, alert emails, dashboard exports, and backups retain separate lifecycles. Track disposition or restriction outcomes per copy and scope.

### 23.6. Closure criteria

For logging fixes: deployed code/config changes + safe log schema + negative canary checks across tested paths + historical copy decisions/evidence + preserved mandatory security audits. Never close on a single logger unit test alone.

## 24. Retention, deletion, correction, and restore backlogs

### 24.1. Retention expired vs approved for deletion

Data past its retention trigger usually enters disposition, yet legal holds, contractual duties, active investigations, and recovery rules may alter actions. Verify schedules and holds before deleting.

### 24.2. Per-copy states

- **PENDING:** awaiting action or confirmation.
- **RESTRICTED:** blocked from serving under approved controls, though not necessarily physically erased.
- **VERIFIED_DISPOSED:** actual readback/disposal evidence within scope.
- **HELD:** preserved under a scoped legal hold.
- **FAILED:** action or verification failed.
- **UNKNOWN:** lacking evidence or recipient visibility.
- **NOT_APPLICABLE_APPROVED:** reviewed and proven outside scope by competent authority.

### 24.3. Source DELETE differs from universal erasure

Deleting a primary DB row leaves Redis, Kafka outboxes/DLQs, warehouses, search/vector indexes, exports, partners, and backups untouched. Parent tickets map the graph; child tasks verify every copy.

### 24.4. Correction propagation

Fixing an incorrect address only at the source leaves decision engines, BI, RAG indexes, and partner caches operating on stale values. Track propagation and verification or document explicit limits.

### 24.5. Backup restore gates

Legitimately retained backups may still hold deleted records. Restores must apply active deletion/correction tombstones plus current label/ACL/purpose policies and pass verification prior to serving. Never destroy DR backups merely to hit deletion KPIs.

### 24.6. Provider-reported vs verified

HTTP 202 Accepted or an email saying "received" means `PENDING`/`RECIPIENT_REPORTED`, never `VERIFIED_DISPOSED`. When verification is impossible, mark `UNKNOWN` with an owner and next action instead of reporting false fulfillment.

## 25. Development, test, and CI/CD environment backlogs

Nonproduction environments are not Public zones by default. Production snapshots copied to staging or laptops often carry raw contacts, support notes, payment references, and secrets.

### 25.1. Typical findings

- Developers pulling production DB dumps to debug serialization bugs.
- Synthetic fixtures accidentally containing real emails or phones, notifying real people during tests.
- CI runners printing environment variables or JWTs into build logs.
- Browser test screenshots capturing real customer account details.
- Preview environments using production credentials or public buckets.
- Secrets purged from HEAD yet remaining in Git history.
- Remote developer workspaces and cloud-synced folders retaining raw CSVs.
- Test datasets hashing phones yet remaining linkable via timestamps, ZIP codes, and `orderRef`.

### 25.2. Root-cause fix vs copy cleanup

Switching to synthetic fixtures and secret managers prevents recurrence, while existing Git clones, CI artifacts, exported datasets, and screenshots require independent disposition. Never close a secret finding merely by updating `.gitignore`.

### 25.3. Nonproduction access governance

If representative data is needed for performance or ML testing, secure owner/purpose approval, apply field/record minimization, assess re-identification risk, and enforce regions, ACLs, retention, and deletion/hold plans. A 1% production sample is not automatically de-identified.

### 25.4. Verification criteria

Clean CI secret scans within scope, tests running strictly on synthetic fixtures, preview apps stripped of production bindings, evidenced disposition of old artifacts, and intact legitimate test suites.

## 26. Analytics, AI/RAG, and model-derived copies

### 26.1. Training-purpose drift

A warehouse holds `supportNote` for CS operations, which an AI training pipeline later ingests directly. Missing purpose approval and overcollection are separate findings even when the dataset is tagged `Confidential`.

### 26.2. RAG label and ACL propagation

A `Restricted` document gets chunked, embedded, and indexed under `Internal`. Remediation requires source lineage, active document/tenant ACLs, vector-index policies, retrieval authorization, and reindexing/disposition of stale chunks—re-tagging the source file alone is not enough.

### 26.3. Tool and function access

An AI agent gets `SQL_QUERY_ALL_TABLES` when it only needs `OrderStatus`. Remediate with scoped service APIs, row/field/purpose authorization, bounded tool schemas, and activity auditing; prompt instructions do not constitute runtime access control.

### 26.4. Prompt and inference logs

Model providers and APMs may store raw prompts, contexts, and tool outputs; disabling logging inside your app does not delete vendor copies. Audit recipients/subprocessors, logging defaults, retention, contracts, and cleanup evidence.

### 26.5. Model deletion limits

Deleting a training file does not prove a trained model has unlearned it. Backlogs may track model impact assessments, retraining/retirement/restriction decisions, and model-owner evidence rather than claiming unverified "complete unlearning."

### 26.6. Derived sensitivity

Small aggregates or risk scores can infer personal attributes. Never auto-downgrade data to `Public` simply because it was transformed, tokenized, or hashed.

## 27. SaaS, cloud, and external vendor backlogs

### 27.1. Technical controls outside engineering's direct codebase

SaaS platforms hold local roles, direct shares, and OAuth grants invisible to corporate IdPs. Cloud accounts have resource policies, role trusts, signed URLs, service accounts, and restore permissions. Remediation verifies effective state inside the provider, not just a Jira checkbox.

### 27.2. Internal sponsors own vendor delays

Tickets must carry `vendorCaseRef`, `contactedAt`, `nextExpectedResponseAt`, contractual obligations, provider-reported status, authority, and unresolved evidence. "Blocked by vendor" never removes items from aging reports.

### 27.3. Recipient contract changes

A vendor changing regions, adding subprocessors, or expanding OAuth scopes changes the data flow and recipient boundary. Trigger policy-required reviews and verify what fields are actually transmitted, not merely the service name.

### 27.4. SaaS deletion proof

202 Accepted responses or scheduled-deletion confirmations remain `PENDING`. Once provider readbacks confirm scoped erasure, mark verified within observable limits while noting historical external exports and unmanaged copies as explicit limitations.

### 27.5. Cloud retention and backups

Never disable object versioning or destroy shared encryption keys simply to close a ticket, risking Availability loss or hold breaches. Follow owner-approved disposition and recovery plans.

## 28. Metric contracts for remediation backlogs

Without clear definitions of **populations and events**, backlog figures mislead stakeholders.

| Metric | Denominator / population | Meaning | Caveats |
|---|---|---|---|
| Active backlog count | Canonical active findings | Open work volume | Sensitive to dedup/split changes |
| Active high-risk count | Active Critical/High items | Priority workload | Depends on severity version |
| Unknown owner count | Active items lacking accepted owner | Ownership gap | Cannot auto-delete |
| Overdue count | Active items past `effectiveDueAt` | Timeliness | Depends on due-date history |
| Aged backlog | Active items exceeding policy age band | Exposure duration | Depends on clock start rules |
| Inflow | New distinct confirmed findings/window | Discovery rate | Shifts with detector coverage |
| Verified outflow | Tickets genuinely verified closed/window | Successful fixes | Exclude accepted risk |
| Reopen rate | Closed items later reopened | Fix durability | Requires episode identity |
| False-positive rate | Validated false findings / reviewed | Detector precision | Skewed by review sampling |
| Exception exposure | Active risk-accepted items | Residual risk | Not equivalent to fixed |
| Blocked count/age | Active blocked items | External/internal drags | Risk continues accruing |
| Time-to-triage | `firstSeen` -> `triaged` | Triage speed | Depends on accurate event time |
| Time-to-contain | Exposure found -> contained | Incident speed | Not durable remediation |
| Time-to-verify | `firstSeen` -> `verified` | End-to-end lead time | Censored by still-open items |
| WIP/throughput | In-progress / verified per window | Operational flow | Does not replace risk reduction |
| Verified copy fraction | Verified copies / eligible copies | Copy progress | Keep Holds/Unknown separate |
| Recurrent root cause | Same underlying issue returning | Fix sustainability | Must retain history |
| Risk exposure time | Impact-weighted open duration | Priority focus | Policy heuristic |
| Coverage gap rate | Unreadable/partial sources | Detection confidence | 0 issues does not mean clean |

### 28.1. Event time vs report time

A vulnerability may exist on Monday and be discovered on Thursday. `firstObservedAt`, `detectorReportedAt`, and `confirmedAt` serve distinct roles. Never falsify event time to polish SLOs; record scanner capabilities and lag.

### 28.2. Candidate vs confirmed backlogs

Keep `DETECTED_UNTRIAGED`, `CONFIRMED_ACTIVE`, and `RISK_ACCEPTED_ACTIVE` separate. Mixing them lets raw scanner noise swing trend lines. Always disclose which populations enter each denominator.

### 28.3. Closed tickets do not equal verified remediations

`FALSE_POSITIVE`, `DUPLICATE`, `RISK_ACCEPTED`, `CANCELLED`, `SUPERSEDED`, and `VERIFIED_CLOSED` mean entirely different things. Never label total closures as "issues fixed."

### 28.4. Zero population does not equal 100%

When eligible copies equal zero, verified copy percentage is `N/A`. When scanners or ingest pipelines fail, `active = 0` signals **unknown telemetry state**, never zero risk.

## 29. Backlog flow: inflow, outflow, and consistency

Under a consistent canonical definition of active tickets:

\[
B_{t}=B_{t-1}+N_t+R_t+S^\mathrm{in}_t-
V_t-F_t-D_t-S^\mathrm{out}_t
\]

Where:

- \(B_t\): active backlog at end of window.
- \(N_t\): newly confirmed active findings.
- \(R_t\): reopened findings returning to active state.
- \(S^\mathrm{in/out}_t\): audited adjustments from migrations, scope transfers, or split/merge changes measured in **the same ticket-equivalent unit**.
- \(V_t\): verified remediated exits.
- \(F_t\): verified false-positive exits.
- \(D_t\): justified duplicate-linked or cancelled exits.

### 29.1. Never count risk acceptance inside verified fixes

If accepted risks leave the "active engineering queue," transfer \(E_t\) into a separate **residual risk portfolio** rather than adding it to \(V_t\). Report \(E_t\) explicitly with owners and expiry so risks never vanish silently.

### 29.2. Splits and merges break additivity

Splitting 1 parent into 5 children increases counts by 4 without changing real exposure. Track canonical `issueRef`/episodes, unit counts, and exposure-weighted metrics separately, documenting structural adjustments.

### 29.3. Reopens are not new discoveries

If remediation fails post-closure, reopen with original lineage, timestamps, and evidence. Open a new finding episode only for genuinely distinct new exposures, keeping parent links clear.

### 29.4. Rising inflow can be good news

Connecting a new scanner may uncover 200 hidden gaps; inflow rises because coverage improved. Annotate trends alongside scope/connector additions and classification precision.

### 29.5. Little's Law requires steady-state assumptions

\(L\approx\lambda W\) can inform rough flow intuition under stable arrivals, exits, and consistent windows. Because backlogs involve priority classes, incidents, burst scans, and shifting policy scopes, never treat it as a rigid SLA law.

## 30. Aging, burn-down/burn-up, and risk-weighted backlogs

### 30.1. Age bands

Buckets like "new," "aging," and "overdue" depend on approved risk-tier due policies. A 30-day Low ticket may be on schedule, whereas a Critical item open for hours may already breach policy. Display both exact age and policy-bound overdue state.

### 30.2. Burn-down

Burn-down charts track active backlog within a fixed scope over time. If scope expands (adding SaaS/cloud connectors), active counts rise from better visibility; track scope deltas so teams are not penalized for discovery improvements.

### 30.3. Burn-up offers transparency across changing populations

Plot cumulative confirmed discoveries against cumulative verified remediations; the gap mirrors active backlog after adjusting for exceptions and scope shifts. Annotate coverage additions and split/merge events.

### 30.4. Risk-weighted open exposure

An illustrative priority index:

\[
R_{\mathrm{open}}(t)=
\sum_{i \in \mathrm{Active}(t)}w_i
\]

Where \(w_i\) is an approved tier weight based on impact and exposure—**not predicted monetary loss**. Version weight policies and avoid double-counting parents alongside children for the same underlying risk.

### 30.5. Area under the open-risk curve

To assess prolonged exposure, integrate \(R_{\mathrm{open}}(t)\) over time:

\[
X_{[t_0,t_1]}=\int_{t_0}^{t_1}R_{\mathrm{open}}(t)\,dt
\]

Measured in weight x time, this serves purely as an internal heuristic comparing windows or options under a single policy—never as calibrated probability or legal damages.

### 30.6. Risk reduction vs ticket closure

Containing public access sharply lowers immediate exposure before durable code fixes and copy cleanups finish. Track contained risk separately from unresolved residual risk so temporary mitigations do not trigger premature closure.

## 31. Alerts and escalations for the backlog

| Alert type | Policy trigger | Action |
|---|---|---|
| Critical incident candidate | Active Restricted exposure / credential | Immediate incident response |
| No accountable owner | Unclaimed Critical/High finding | Route and escalate owner |
| Time-to-triage breached | Triage clock overdue | Notify on-call / data steward |
| Remediation overdue | Past `effectiveDueAt` without verification | Escalate to owner |
| Aged blocked | Vendor/permission dependency past limit | Escalate to sponsor |
| Expiring risk exception | Exception nearing expiry | Reassess, renew, or remediate |
| High-risk reopen | Verified fix regressed | Re-triage root cause |
| Repeated false positives | Noisy detector | Trigger detection QA |
| Finding ingestion unhealthy | Scanner/queue loses visibility | Open monitoring coverage incident |
| Stale verification evidence | Label/control changed post-closure | Reopen and re-evaluate |
| Deletion copy pending | Recipient/copy unconfirmed | Lifecycle owner follow-up |
| Backup restore resurrection | Deleted record re-served | Block restore and escalate incident |
| Unexpected public link | Sensitive object shared publicly | Immediate access review |
| SLA clock manipulated | Unauthorized edit to due date/`firstSeen` | Governance audit |

### 31.1. Severity floors and incident overrides

Never wait for average backlog aging or threshold breaches when a high-risk public object appears. Route critical events straight into incident workflows while opening parent backlog tickets for durable cleanup.

### 31.2. Never send raw PII in alerts

Include `ticketRef`, category, severity, owner group, `policyRef`, age, and a controlled `evidenceRef`; exclude phone numbers, secrets, user-identifying object paths, and unmasked screenshots.

### 31.3. Noise suppression must expire

Deduplication and snoozes require owners, justifications, scopes, and expiry while remaining visible in exposure reporting. Indefinite suppression masks recurring leaks.

### 31.4. Scanner health is mandatory telemetry

A green backlog dashboard backed by broken DLP feeds creates silent risk. Alert on silence, last scan timestamps, truncated pagination, exporter drops, and missing source coverage.

## 32. Dashboards: balancing volume, risk, and data quality

### 32.1. Leadership view

- Active backlog by risk tier, business area, and trend.
- Overdue Critical/High items and incident candidates.
- Inflow vs verified outflow annotated with scope discovery shifts.
- Risk-accepted and expiring exceptions shown separately.
- Containment progress and residual risk.
- Source connector coverage and `Unknown` data flows.

### 32.2. Owner work queue

- `ticketRef`, category, severity, `dueAt`, age, owner, dependencies.
- Next action with expected test/outcome and `changeRef`.
- Blocked age, vendor reply dates, exception reviews.
- Evidence stage: planned/deployed/ready/verified.
- Parent/child graph and affected copies.
- Reopen and recurrence history.

### 32.3. Security/privacy and records view

- Public sensitive exposures and unapproved recipients.
- Missing/stale labels and risky declassifications.
- Unauthorized raw fields/exports and DLP blocks.
- Data-subject requests, overdue retention, and legal holds.
- Verified vs Pending/Held/Unknown copy dispositions.
- Event, AI, log, and test-data exposure lifecycles.

### 32.4. Quality and confidence view

- False-positive, duplicate, and confirmation rates.
- Coverage by `sourceType` and detector capability.
- Unreachable/partial connectors and scan watermarks.
- Verification evidence and readback quality.
- Duplicate/split-adjusted flow rates.
- Retention compliance for evidence and ticket attachments.

### 32.5. Drill-downs require separate authorization

Summary counts can be visible more broadly than controlled evidence or raw asset details. Enforce RBAC/ABAC, tenant scoping, query/export audits, and live authorization checks; never turn signed evidence URLs into open bypasses.

### 32.6. Charts cannot explain causation by themselves

Backlog drops caused by scanner outages look identical on naive lines to drops from verified fixes. Annotate every chart with coverage, sampling, taxonomy/policy version, and workflow changes.

## 33. PostgreSQL: ticket and event-history model

The following DDL illustrates a **PostgreSQL** layout, not a production-verified schema. Production deployments require indexes, typed enums, tenant-aware foreign keys, RLS, transactions, authorization, audit integrity, retention, and versioned policies.

~~~sql
CREATE TABLE governed_remediation_tickets (
    ticket_ref               TEXT PRIMARY KEY,
    canonical_finding_ref    TEXT NOT NULL,
    tenant_scope_ref         TEXT NOT NULL,
    source_ref               TEXT NOT NULL,
    unit_ref                 TEXT NOT NULL,
    finding_category         TEXT NOT NULL,
    risk_tier                TEXT NOT NULL,
    priority_band            TEXT NOT NULL,
    workflow_state           TEXT NOT NULL,
    owner_role_ref           TEXT,
    executor_role_ref        TEXT,
    verification_role_ref    TEXT,
    policy_version_ref       TEXT NOT NULL,
    evidence_ref             TEXT,
    required_outcome_ref     TEXT NOT NULL,
    parent_ticket_ref        TEXT,
    first_seen_at            TIMESTAMPTZ NOT NULL,
    confirmed_at             TIMESTAMPTZ,
    effective_due_at         TIMESTAMPTZ,
    ready_for_verify_at      TIMESTAMPTZ,
    verified_closed_at       TIMESTAMPTZ,
    exception_ref            TEXT,
    updated_at               TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (parent_ticket_ref)
      REFERENCES governed_remediation_tickets(ticket_ref)
);

CREATE TABLE governed_remediation_state_events (
    event_ref              TEXT PRIMARY KEY,
    ticket_ref             TEXT NOT NULL,
    tenant_scope_ref       TEXT NOT NULL,
    previous_state         TEXT,
    new_state              TEXT NOT NULL,
    actor_ref              TEXT NOT NULL,
    reason_code            TEXT NOT NULL,
    change_or_evidence_ref TEXT,
    policy_version_ref     TEXT NOT NULL,
    occurred_at            TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (ticket_ref)
      REFERENCES governed_remediation_tickets(ticket_ref)
);

CREATE TABLE governed_remediation_copy_outcomes (
    ticket_ref           TEXT NOT NULL,
    tenant_scope_ref     TEXT NOT NULL,
    copy_ref             TEXT NOT NULL,
    copy_category        TEXT NOT NULL,
    action_state         TEXT NOT NULL,
    hold_ref             TEXT,
    retention_rule_ref   TEXT NOT NULL,
    actual_evidence_ref  TEXT,
    verified_at          TIMESTAMPTZ,
    PRIMARY KEY (ticket_ref, copy_ref)
);

CREATE TABLE governed_remediation_dependencies (
    ticket_ref             TEXT NOT NULL,
    dependency_ticket_ref  TEXT NOT NULL,
    dependency_kind        TEXT NOT NULL,
    created_at             TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (ticket_ref, dependency_ticket_ref),
    CHECK (ticket_ref <> dependency_ticket_ref)
);
~~~

### 33.1. Composite tenant integrity

A single-column FK on `ticket_ref` alone fails to stop a tenant B child row from linking to a tenant A ticket if application code errs. Production requires tenant-aware composite FKs, actor authorization, and row-level security.

### 33.2. Never overwrite state history

Enforce append-only state events via application logic, database grants, and retention controls. Current-state columns support queries while event history preserves auditability under separate controls.

### 33.3. Detect cycles in dependency graphs

`CHECK (ticket_ref <> dependency_ticket_ref)` prevents only self-links. Production needs cycle checks, depth bounds, transactional integrity, and owner escalation.

### 33.4. Keep raw evidence out of tickets

Store only `evidenceRef` and metadata; retain genuinely required raw PII/credentials inside a scoped evidence vault. Even `sourceRef`/`unitRef` values can be linkable.

### 33.5. Backlog lifecycle governance

Ticket events, attachments, exports, alert messages, and audit records carry their own classifications, purposes, and retention limits; never store sensitive tracking data indefinitely under a generic compliance excuse.

## 34. SQL: active, overdue, owner, and age metrics

These queries against Section 33 bind `:authorized_tenant_scope_ref` from a verified identity rather than client-supplied headers. Production implementations enforce parameterized queries and backend row/tenant access controls.

~~~sql
WITH active AS (
    SELECT
        ticket_ref,
        tenant_scope_ref,
        finding_category,
        risk_tier,
        workflow_state,
        owner_role_ref,
        first_seen_at,
        effective_due_at,
        EXTRACT(EPOCH FROM (
            :snapshot_at::timestamptz - first_seen_at
        )) / 3600.0 AS age_hours
    FROM governed_remediation_tickets
    WHERE tenant_scope_ref = :authorized_tenant_scope_ref
      AND workflow_state IN (
        'DETECTED',
        'TRIAGE',
        'OWNED_AND_SCOPED',
        'PLANNED',
        'IN_REMEDIATION',
        'READY_FOR_VERIFICATION',
        'REOPENED',
        'BLOCKED_OR_DEPENDENT',
        'EXCEPTION_REVIEW'
      )
)
SELECT
    risk_tier,
    COUNT(*) AS active_count,
    COUNT(*) FILTER (
      WHERE owner_role_ref IS NULL
    ) AS unowned_count,
    COUNT(*) FILTER (
      WHERE effective_due_at IS NULL
    ) AS missing_due_count,
    COUNT(*) FILTER (
      WHERE effective_due_at IS NOT NULL
        AND effective_due_at < :snapshot_at::timestamptz
    ) AS overdue_count,
    COUNT(*) FILTER (
      WHERE age_hours >= :aging_threshold_hours
    ) AS aged_count,
    MAX(age_hours) AS oldest_age_hours
FROM active
GROUP BY risk_tier
ORDER BY risk_tier;
~~~

### 34.1. Report accepted risks separately

`RISK_ACCEPTED_WITH_EXPIRY` is excluded from the engineering active queue; track it in a dedicated residual-risk register with expiry alerts rather than counting it among verified fixes.

### 34.2. NULL dueAt does not mean "on time"

A High ticket missing a due date is a governance gap. Surface `missing_due_count` for policy review and assignment.

### 34.3. Reopens preserve original firstSeenAt

Keep original exposure age upon reopening; track `currentEpisodeStartAt` separately for active cycle metrics instead of overwriting `first_seen_at`.

### 34.4. Thresholds are merely parameters

`aging_threshold_hours` is not a universal SLA across all risks. Factor in business calendars, policy versions, timezones, and approved extensions.

## 35. SQL: per-copy outcomes and verified flow events

### 35.1. Inspecting unresolved copies

~~~sql
SELECT
    t.ticket_ref,
    t.risk_tier,
    COUNT(c.copy_ref) AS known_copies,
    COUNT(c.copy_ref) FILTER (
        WHERE c.action_state = 'VERIFIED_DISPOSED'
    ) AS verified_disposed_copies,
    COUNT(c.copy_ref) FILTER (
        WHERE c.action_state IN (
            'PENDING', 'FAILED', 'UNKNOWN'
        )
    ) AS unresolved_copies,
    COUNT(c.copy_ref) FILTER (
        WHERE c.action_state = 'HELD'
    ) AS held_copies
FROM governed_remediation_tickets t
LEFT JOIN governed_remediation_copy_outcomes c
  ON c.ticket_ref = t.ticket_ref
 AND c.tenant_scope_ref = t.tenant_scope_ref
WHERE t.tenant_scope_ref = :authorized_tenant_scope_ref
  AND t.ticket_ref = :authorized_ticket_ref
GROUP BY t.ticket_ref, t.risk_tier;
~~~

`known_copies = 0` does not prove zero copies exist. Check inventory completeness, external vendors, archives, and lineage coverage. `HELD` differs from disposed.

### 35.2. Verified backlog closure events

~~~sql
SELECT
    DATE_TRUNC('day', occurred_at) AS day_bucket,
    COUNT(DISTINCT ticket_ref) FILTER (
      WHERE new_state = 'VERIFIED_CLOSED'
    ) AS verified_close_events,
    COUNT(DISTINCT ticket_ref) FILTER (
      WHERE new_state = 'REOPENED'
    ) AS reopen_events,
    COUNT(DISTINCT ticket_ref) FILTER (
      WHERE new_state = 'RISK_ACCEPTED_WITH_EXPIRY'
    ) AS accepted_risk_events
FROM governed_remediation_state_events
WHERE tenant_scope_ref = :authorized_tenant_scope_ref
  AND occurred_at >= :window_start
  AND occurred_at < :window_end
GROUP BY DATE_TRUNC('day', occurred_at)
ORDER BY day_bucket;
~~~

### 35.3. Not net outflow when tickets reopen multiple times

Per-day `COUNT(DISTINCT ticket_ref)` counts the same ticket across multiple days if reopened and re-closed. Computing net flow requires full transition history, canonical episodes, transfers, and parent/child splits rather than summing daily counts.

### 35.4. Reporting timezones and history

`DATE_TRUNC` uses the database session timezone on `timestamptz`; normalize explicitly when business days follow a specific timezone, keeping `occurredAt` in UTC with `eventRef` idempotency.

### 35.5. New state enums alter the metric contract

Adding a state such as `WAITING_VENDOR` without updating active-state queries causes phantom drops in dashboards. Contract tests must flag missing states and preserve schema/metric compatibility.

## 36. JSON: metadata-only ticket with copy states

~~~json
{
  "ticketRef": "RMD-DEMO-00047",
  "canonicalFindingRef": "FND-DEMO-290",
  "parentTicketRef": "RMD-DEMO-00040",
  "findingCategory": "UNVERIFIED_DELETION",
  "sourceRef": "order-platform-production",
  "unitRef": "opaque-record-family-ref",
  "environment": "production",
  "tenantScopeRef": "tenant-opaque-scope",
  "classificationRef": "CONFIDENTIAL_APPROVED",
  "riskTier": "HIGH",
  "priorityBand": "P1_POLICY_DEFINED",
  "evidenceConfidence": "SOURCE_VERIFIED_COPY_UNKNOWN",
  "detectedAt": "2026-11-30T08:00:00Z",
  "firstSeenAt": "2026-11-30T08:00:00Z",
  "triagedAt": "2026-11-30T08:15:00Z",
  "effectiveDueAt": null,
  "duePolicyRef": "APPROVED_POLICY_RULE_PENDING",
  "ownerRoleRef": "data-lifecycle-owner",
  "executorRoleRef": "messaging-platform-owner",
  "verifierRoleRef": "independent-data-security-review",
  "workflowState": "BLOCKED_OR_DEPENDENT",
  "requiredOutcomeRef": "ALL_KNOWN_COPIES_EVALUATED",
  "copyOutcomes": [
    {
      "copyRef": "primary-db-ref",
      "state": "VERIFIED_DISPOSED",
      "actualEvidenceRef": "evidence-controlled-100"
    },
    {
      "copyRef": "kafka-dlq-ref",
      "state": "PENDING",
      "actualEvidenceRef": null
    },
    {
      "copyRef": "partner-external-ref",
      "state": "UNKNOWN",
      "actualEvidenceRef": null
    },
    {
      "copyRef": "backup-archive-ref",
      "state": "HELD",
      "actualEvidenceRef": "hold-controlled-13"
    }
  ],
  "blockerCategory": "VENDOR_CONFIRMATION_PENDING",
  "nextAction": "RECONFIRM_RECIPIENT_COPY_STATUS",
  "evidenceRef": "evidence-controlled-101",
  "policyVersionRef": "DATA-DISPOSITION-V3",
  "notesRedacted": true
}
~~~

### 36.1. No raw record values

The ticket excludes `customerPhone`, addresses, payment IDs, and event payloads. Authorized reviewers inspect raw records via an approved evidence view rather than pasting JSON into issue trackers.

### 36.2. Missing due date is a governance gap

`effectiveDueAt` is null here because `duePolicyRef` is pending. This **never** lets a High issue remain open indefinitely; owners must resolve the applicable policy or incident path and record approvals.

### 36.3. Parent readiness

Pending DLQ and unknown partner states block claiming complete disposition; the `HELD` backup requires scoped hold justification, expiry review, and policy-compliant restore gates.

### 36.4. Timestamps do not prove absence

202 Accepted or `SUCCESS` logs may still require readback. Claim verified status strictly for checked copies, scopes, and tested paths—never asserting external backups disappeared when unobservable.

## 37. YAML: policy-as-code for backlog governance

This is an **illustrative policy model** for data, security, and platform owners to refine and translate into ITSM, data catalog, incident, and CI/CD controls. It is **not executed directly by Spring, Jira, Prometheus, or DLP tools**, requiring dedicated parsers, authoritative registries, tested enforcement, and approvals.

~~~yaml
policy_id: REMEDIATION-BACKLOG-GOVERNANCE-DEMO
version: 3
state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Monitoring
lesson: Remediation backlog

governance:
  accountable_owner_registry_ref: APPROVED_DATA_OWNERS
  data_classification_registry_ref: TRUSTED_LABEL_CATALOG
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  retention_registry_ref: APPROVED_RETENTION_SCHEDULE
  required_reviewer_roles:
    - security_review_when_high_risk
    - data_owner_for_classification
    - records_owner_for_retention_and_hold
  high_risk_independent_verification: true
  unknown_owner: escalate_not_auto_close

ingest:
  sources:
    - discovery_and_classification
    - dlp_and_egress
    - api_and_schema_contract_tests
    - log_and_apm_canaries
    - iam_effective_access
    - retention_and_disposition
    - backups_and_restore
    - saas_vendor_and_partner
    - analytics_ai_rag
    - ci_test_data_scanners
  unique_finding_scope: category_resource_policy_episode
  connector_failure: create_observability_gap
  raw_sensitive_match_in_ticket: prohibited
  evidence_payload: metadata_and_controlled_reference_only

workflow:
  require_confirmed_scope_before_implementation: true
  preserve_original_first_seen_at: true
  preserve_state_history: true
  false_positive_closure_requires_evidence: true
  duplicate_closure_requires_canonical_reference: true
  reopen_retains_original_history: true
  fixed_in_code_does_not_equal_verified: true
  high_risk_incident_escalation: independent_from_queue
  approved_risk_acceptance:
    counts_as_verified_fix: false
    needs_scope_owner_justification_and_expiry: true
  blocked_ticket:
    retains_aging_and_exposure_metrics: true
    requires_owner_next_action_and_review_date: true

closure:
  current_policy_version_required: true
  approved_source_readback_required: true
  runtime_negative_and_positive_tests: required_when_applicable
  independent_verifier_for_high_risk: true
  scope_and_connector_coverage_must_be_recorded: true
  affected_copy_inventory_review: required
  pending_or_failed_required_copy: prevents_verified_closure
  unknown_required_copy: prevents_unqualified_erase_claim
  held_copy:
    verify_hold_scope_and_restore_gate: required
    not_equivalent_to_deleted: true
  vendor_accepted_deletion: not_automatically_verified
  evidence_retention_ref: APPROVED_REMEDIATION_EVIDENCE_SCHEDULE

prioritization:
  source_policy_ref: APPROVED_RISK_AND_ESCALATION_POLICY
  unknown_sensitive_data: conservative_review
  public_high_risk_exposure: incident_priority_floor
  active_credential_leak: incident_priority_floor
  out_of_purpose_bulk_export: immediate_security_review
  work_queue_order:
    - incident_priority
    - residual_risk_and_deadline
    - blocking_dependencies
    - sustainable_root_cause_fix
  risk_score_is_not_probability_of_loss: true

metrics:
  - active_backlog
  - active_high_risk_backlog
  - unowned_issues
  - untriaged_age
  - overdue_by_policy
  - inflow_confirmed
  - verified_outflow
  - reopened_count
  - blocked_age
  - risk_acceptance_with_expiry
  - verified_copy_disposition
  - unknown_external_copies
  - remediation_evidence_coverage
  - detection_connector_health
  exclude_false_positive_from_fixed_count: true
  export_aggregate_labels_only: true
  preserve_policy_and_snapshot_version: true

data_protection:
  do_not_log_raw_identifiers_or_credential_values: true
  issue_description: bounded_categories_and_evidence_refs
  dashboard_access: role_tenant_purpose_scoped
  raw_evidence_vault: separately_authorized
  export_requires_explicit_permission: true
  alerts_without_raw_matches: true
  tracking_copy_has_own_retention_and_disposal: true

review_triggers:
  - source_or_schema_changed
  - label_or_purpose_changed
  - new_data_recipient
  - role_or_effective_access_changed
  - new_copy_or_restore
  - deletion_or_hold_changed
  - policy_exception_expired
  - source_fix_failed_regression
  - detector_connector_unhealthy
~~~

### 37.1. A YAML file does not enforce itself

"Pending required copy prevents closure" holds only when write APIs validate trusted copy states and active policies—never let a frontend toggle Verified freely.

### 37.2. No raw evidence by default

If an `evidenceRef` points to PII-bearing material, the vault must enforce live actor/purpose checks, expiry, retention, and auditing. Never convert an `opaqueRef` into a perpetual signed URL.

### 37.3. Policies are not one-size-fits-all statutes

Risk thresholds, SLAs, holds, exceptions, and retention derive from approved schedules, regulations, and contracts. Where undefined, record `PENDING_POLICY_REVIEW` rather than inventing numbers.

## 38. Java: evaluating VERIFIED_CLOSED conditions

The Java snippet below illustrates decision logic over **system-verified facts** (authenticated actor, trusted evidence service, copy inventory) rather than client-submitted flags. It executes no destructive deletions and does not replace production transaction or security logic.

~~~java
import java.util.List;
import java.util.Objects;

enum RemediationKind {
    CLASSIFICATION, API_DATA_LEAK, LOGGING, ACCESS, DATA_DISPOSITION
}

enum CopyState {
    PENDING, FAILED, UNKNOWN, HELD,
    VERIFIED_DISPOSED, VERIFIED_RESTRICTED,
    NOT_APPLICABLE_APPROVED
}

record VerifiedReviewer(
    String actorRef,
    boolean authorizedToVerify,
    boolean independentHighRiskReviewer
) {}

record TrustedCopyFact(
    String copyRef,
    CopyState state,
    boolean policyAndEvidenceValidated,
    boolean holdScopeAndRestoreGateValidated
) {}

record TrustedRemediationFacts(
    String ticketRef,
    String executorActorRef,
    RemediationKind kind,
    boolean highRisk,
    boolean currentPolicyResolved,
    boolean sourceFixDeployedAndReadBack,
    boolean requiredPositiveAndNegativeTestsPassed,
    boolean applicableControlsVerified,
    boolean affectedCopyInventoryComplete,
    boolean verificationEvidenceCurrent,
    List<TrustedCopyFact> affectedCopies
) {}

record ClosureEvaluation(
    boolean mayCloseVerified,
    String reasonCode
) {}

public final class RemediationClosurePolicy {
    public ClosureEvaluation evaluate(
        VerifiedReviewer reviewer,
        TrustedRemediationFacts facts
    ) {
        Objects.requireNonNull(reviewer);
        Objects.requireNonNull(facts);

        if (!reviewer.authorizedToVerify()) {
            return deny("VERIFIER_NOT_AUTHORIZED");
        }
        if (facts.highRisk()
            && (!reviewer.independentHighRiskReviewer()
                || reviewer.actorRef().equals(facts.executorActorRef()))) {
            return deny("INDEPENDENT_REVIEW_REQUIRED");
        }
        if (!facts.currentPolicyResolved()) {
            return deny("CURRENT_POLICY_UNKNOWN");
        }
        if (!facts.sourceFixDeployedAndReadBack()) {
            return deny("SOURCE_FIX_NOT_VERIFIED");
        }
        if (!facts.requiredPositiveAndNegativeTestsPassed()) {
            return deny("REQUIRED_TESTS_NOT_VERIFIED");
        }
        if (!facts.applicableControlsVerified()) {
            return deny("CONTROL_STATE_UNVERIFIED");
        }
        if (!facts.verificationEvidenceCurrent()) {
            return deny("EVIDENCE_STALE");
        }

        if (facts.kind() == RemediationKind.DATA_DISPOSITION) {
            if (!facts.affectedCopyInventoryComplete()) {
                return deny("COPY_SCOPE_INCOMPLETE");
            }
            if (facts.affectedCopies() == null
                || facts.affectedCopies().isEmpty()) {
                return deny("COPY_MEMBERSHIP_UNVERIFIED");
            }
            for (TrustedCopyFact copy : facts.affectedCopies()) {
                if (!copy.policyAndEvidenceValidated()) {
                    return deny("COPY_EVIDENCE_MISSING");
                }
                if (copy.state() == CopyState.HELD) {
                    if (!copy.holdScopeAndRestoreGateValidated()) {
                        return deny("HOLD_OR_RESTORE_GATE_UNVERIFIED");
                    }
                    // HELD can be an approved disposition outcome
                    // only when the ticket's end-state contract allows it.
                    continue;
                }
                if (copy.state() != CopyState.VERIFIED_DISPOSED
                    && copy.state() != CopyState.VERIFIED_RESTRICTED
                    && copy.state() != CopyState.NOT_APPLICABLE_APPROVED) {
                    return deny("REQUIRED_COPY_STILL_UNRESOLVED");
                }
            }
        }

        return new ClosureEvaluation(true, "VERIFIED_WITHIN_SCOPE");
    }

    private static ClosureEvaluation deny(String reason) {
        return new ClosureEvaluation(false, reason);
    }
}
~~~

### 38.1. Code serves only as a preliminary gate

It omits verified auth sources, policy resolvers, transactions, persisted evidence, copy-membership engines, and state-transition APIs. Specifically, a `HELD` copy is acceptable **only when the exact required end-state contract allows retention under hold** with reviewer, hold, and restore evidence—production must verify that contract instead of unconditionally calling `continue`.

### 38.2. Never trust client booleans

A caller posting `sourceFixDeployedAndReadBack=true` is untrustworthy. Build `TrustedRemediationFacts` server-side from deployment registries, test runners, readbacks, active hold/retention policies, verified identities, and scoped copy inventories.

### 38.3. Exclude raw finding data from error reasons

Keep `reasonCode` a bounded enum. Never inject source object paths, customer IDs, or secret matches into exceptions; diagnostic logs should emit only safe `ticketRef` and category identifiers.

### 38.4. Separate workflows for false positives and accepted risks

Do not reuse `VERIFIED_CLOSED` evaluation for `FALSE_POSITIVE_CLOSED` or `RISK_ACCEPTED_WITH_EXPIRY`; each requires independent policy gates, authorities, justifications, and expiry controls.

## 39. Java/Spring Boot: audited and concurrency-safe ticket closure service

A "mark closed" service must check current state and invoke the Section 38 evaluator over trusted facts. This snippet is a **service skeleton** omitting concrete persistence adapters.

~~~java
import org.springframework.stereotype.Service;

interface AuthenticatedReviewerResolver {
    VerifiedReviewer requireReviewer();
}

interface RemediationTicketRepository {
    TrustedRemediationFacts loadTrustedFactsForUpdate(String ticketRef);
    void updateToVerifiedClosed(String ticketRef, String reasonCode);
}

interface RemediationEvidenceWriter {
    void appendVerifiedTransition(
        String ticketRef,
        String reviewerRef,
        String reasonCode
    );
}

@Service
public final class RemediationVerificationService {
    private final AuthenticatedReviewerResolver reviewers;
    private final RemediationTicketRepository tickets;
    private final RemediationEvidenceWriter evidence;
    private final RemediationClosurePolicy policy;

    public RemediationVerificationService(
        AuthenticatedReviewerResolver reviewers,
        RemediationTicketRepository tickets,
        RemediationEvidenceWriter evidence,
        RemediationClosurePolicy policy
    ) {
        this.reviewers = reviewers;
        this.tickets = tickets;
        this.evidence = evidence;
        this.policy = policy;
    }

    // Production: wrap state read/update/evidence write in a
    // transaction with tenant-scoped locking/version checks.
    public ClosureEvaluation tryVerify(String ticketRef) {
        VerifiedReviewer reviewer = reviewers.requireReviewer();
        TrustedRemediationFacts facts =
            tickets.loadTrustedFactsForUpdate(ticketRef);

        ClosureEvaluation decision = policy.evaluate(reviewer, facts);
        if (!decision.mayCloseVerified()) {
            return decision;
        }

        tickets.updateToVerifiedClosed(
            ticketRef, decision.reasonCode()
        );
        evidence.appendVerifiedTransition(
            ticketRef, reviewer.actorRef(), decision.reasonCode()
        );
        return decision;
    }
}
~~~

### 39.1. Never let repositories resolve tenants from caller input

`ticketRef` can be guessed; repositories must enforce the verified principal, authorized tenant/record/finding scope, current state, evidence membership, and read permissions—none of which appear in the skeleton.

### 39.2. TOCTOU and state races

A legal hold could arrive between read and update. Production needs optimistic locking/transactions, near-action revalidation, and idempotent event emission or domain outboxes.

### 39.3. Never let audit writes fail silently

Updating state to `CLOSED` while audit append fails creates an accountability gap. Use atomic transactions/outboxes and delivery verification without falsely promising exactly-once delivery on external sinks.

### 39.4. Never auto-close parents

When children exist, the evaluator must enforce child-status closure contracts rather than relying on `sourceDeployed` while DLQ or partner cleanups remain `Pending`.

### 39.5. Data-plane readbacks

Verify live API responses, ACLs, labels, and retention-provider readbacks per use case; merged commits and `Done` database rows do not prove runtime enforcement.

## 40. REST/event data contract for remediation workflows

A remediation platform's ticket APIs and events must separate **safe operational metadata** from raw evidence.

### 40.1. Sample request/response shape

~~~json
{
  "request": {
    "ticketRef": "RMD-DEMO-00047",
    "expectedWorkflowState": "READY_FOR_VERIFICATION",
    "verificationPlanRef": "PLAN-CONTROLLED-5"
  },
  "response": {
    "ticketRef": "RMD-DEMO-00047",
    "decision": "REJECT",
    "reasonCode": "REQUIRED_COPY_STILL_UNRESOLVED",
    "reviewedAt": "2026-11-30T09:00:00Z"
  }
}
~~~

### 40.2. Never trust caller-asserted verifiers or evidence

Derive `actorRef` from authentication. `verificationPlanRef` acts solely as an authorized lookup key; verify test outputs, evidence, and versions directly from controlled systems.

### 40.3. Event envelope

~~~json
{
  "eventRef": "evt-remediation-00047",
  "eventType": "REMEDIATION_VERIFICATION_REJECTED",
  "schemaVersion": "1",
  "ticketRef": "RMD-DEMO-00047",
  "reasonCode": "REQUIRED_COPY_STILL_UNRESOLVED",
  "occurredAt": "2026-11-30T09:00:00Z",
  "policyVersionRef": "REMEDIATION-V3"
}
~~~

Never broadcast raw customer data, source payloads, or attached logs to arbitrary consumers. Enforce topic ACLs, retention, replay/dedup, and consumer approvals.

### 40.4. Controlled PATCH state transitions

Never accept `state=VERIFIED_CLOSED` with arbitrary evidence written directly to storage. State updates must pass through authorization, state-machine checks, active-policy validation, and field-level whitelists blocking mass assignment.

### 40.5. API errors and monitoring

On verification failure, return bounded reason codes and `requestRef` without echoing secret matches. Emit metrics by category/severity/state rather than putting `ticketRef` into high-cardinality Prometheus labels.

### 40.6. Data contract evolution

Adding `rawFieldSample` or `arbitraryAttributes` to ticket JSON alters recipient and privacy boundaries even when optional and parser-compatible; require data owner and security review.

## 41. CI/CD and runtime guardrails for remediation

~~~mermaid
flowchart TD
    A["Detection or code/policy change"] --> B["Affected finding and field scope"]
    B --> C["Owner, risk and purpose review"]
    C --> D["Ticket + acceptance criteria"]
    D --> E["Source fix and migration"]
    E --> F["Static schema/secret/access checks"]
    F --> G["Contract and negative authorization tests"]
    G --> H["Synthetic data/copy/restore tests"]
    H --> I{"Required evidence ready?"}
    I -->|No| J["Keep active, assign next action"]
    I -->|Yes| K["Deploy staged with rollback"]
    K --> L["Runtime source/control readback"]
    L --> M["Reconcile affected copies and holds"]
    M --> N{"Verifier approves scope?"}
    N -->|No| J
    N -->|Yes| O["Verified closure + recurrence watch"]
~~~

### 41.1. Developer merges never auto-close tickets

CI may validate DTO tests or IaC syntax, yet production gateways, CDNs, or SaaS configs might not have updated. Require `rolloutRef`, target environment, and live runtime checks.

### 41.2. Test synthetic leak paths

Inject fake contacts and canary tokens across API error paths, logs, events, and screenshots to verify forbidden fields stay absent—never send real customer data into CI.

### 41.3. Registry and policy updates

When a field rises from `Internal` to `Restricted`, CI/schema diffs should flag downstream field profiles for re-review so legacy static tests cannot rubber-stamp newly prohibited raw exports.

### 41.4. Independent verification accountability

For high-risk work, data owners or security verifiers review real evidence; executors must not edit both ticket states and approval policies to force closure.

### 41.5. Rollbacks carry exposure risk too

Rolling back a release can restore raw endpoints or verbose loggers. Rollback plans must evaluate current classification, data contracts, and retained-copy effects rather than blindly reverting binaries.

## 42. Evidence standards: what counts as "resolved"?

### 42.1. Input evidence

Trusted finding reports capturing `sourceRef`/version/scope, observed label/ACL/field path, `detectedAt`, scan capability, `policyVersion`, and `evidenceRef`. Raw matches open strictly inside authorized vaults when unavoidable.

### 42.2. Action evidence

`changeRef`, `deploymentRef`/config diff, approved owner/action, timestamp, environment/tenant scope, and rollback reference. PR merge proves code acceptance, not live execution.

### 42.3. Verification evidence

- Source label, ACL, and effective permission readbacks.
- Actual API/event payload fields matched against contracts.
- Positive/negative test runs and synthetic canaries.
- Log, APM, and vendor sink inspections within scope.
- Retention/deletion/hold decisions and per-copy outcomes.
- Connector/lineage coverage and unknown-recipient accounting.
- Independent verifier approval and timestamp.
- Freshness/version controls and post-closure recurrence monitoring.

### 42.4. Evidence is not a file dumping all raw data

JSON logs containing secrets frequently leak inside Jira attachments. Metadata-only artifacts plus scoped evidence vaults minimize duplicate copies, and vault access/exports must be audited.

### 42.5. UNKNOWN is not a shameful failure

If a vendor lacks readbacks or scanners miss historical exports, record `UNKNOWN` alongside an owner and next action. Honest limitation reporting is essential—never rewrite `UNKNOWN` to `VERIFIED` to inflate KPIs.

### 42.6. Per-copy decisions must remain lawful and operational

Do not force physical erasure of held immutable backups or cripple DR availability. Mark `VERIFIED_RESTRICTED`/`HELD_APPROVED` within valid end-state contracts accompanied by restore gates and review dates—never call it "physically deleted."

### 42.7. Stale evidence triggers reopening

Labels, serializers, partners, purposes, retention rules, and export grants evolve after closure; regression monitors detect new exposures, linking recurrences and re-triaging without erasing history.

## 43. Testing strategy for remediation backlogs

Never test only whether the UI renders a Closed badge. Validate **ingest, policies, state machines, access controls, evidence handling, metrics, and lifecycles**, including scanner, vendor, and backup failure modes.

### 43.1. Unit tests

- Risk/priority classifiers use exact versioned taxonomies and rules.
- Finding deduplication preserves exposure episodes and parent/child scope.
- Age, time-to-triage, and overdue logic follow clock definitions.
- Reopens retain original `firstSeenAt`; exceptions do not reset SLA clocks.
- Blocked durations continue counting toward total exposure.
- `sourceFixDeployed` alone is insufficient for Verified closure.
- `PENDING`, `FAILED`, and `UNKNOWN` copies block closure when required.
- `HELD` stays distinct from disposed and requires restore-gate verification.
- Independent verification is enforced for high-risk items.
- Distinct closure semantics for false positives, duplicates, and accepted risks.
- Null `dueAt` surfaces as a review gap rather than "on time."
- Unknown connector states never report zero findings.
- Priority floors trigger for public Restricted items and active credentials.
- Audit event histories use bounded reason codes with zero raw data.
- Zero population yields `N/A`, not 100%.

### 43.2. Java/JUnit: testing closure policy

Assume the Section 38 records/enums reside in a compatible Java module/test source. Tests use synthetic refs, never production data.

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

public class RemediationClosurePolicyTest {
    private final RemediationClosurePolicy policy =
        new RemediationClosurePolicy();

    private VerifiedReviewer reviewer() {
        return new VerifiedReviewer(
            "verified-reviewer-demo", true, true
        );
    }

    private TrustedRemediationFacts dataDisposition(
        List<TrustedCopyFact> copies,
        boolean inventoryComplete
    ) {
        return new TrustedRemediationFacts(
            "ticket-demo",
            "separate-executor-demo",
            RemediationKind.DATA_DISPOSITION,
            true,   // high risk
            true,   // current policy resolved
            true,   // source readback verified
            true,   // positive and negative tests pass
            true,   // applicable controls verified
            inventoryComplete,
            true,   // evidence current
            copies
        );
    }

    @Test
    void pendingCopyPreventsVerifiedClosure() {
        var facts = dataDisposition(List.of(
            new TrustedCopyFact(
                "copy-a",
                CopyState.VERIFIED_DISPOSED,
                true, false
            ),
            new TrustedCopyFact(
                "copy-b",
                CopyState.PENDING,
                true, false
            )
        ), true);

        ClosureEvaluation result = policy.evaluate(
            reviewer(), facts
        );
        assertFalse(result.mayCloseVerified());
        assertEquals(
            "REQUIRED_COPY_STILL_UNRESOLVED",
            result.reasonCode()
        );
    }

    @Test
    void incompleteInventoryPreventsClosure() {
        var facts = dataDisposition(List.of(
            new TrustedCopyFact(
                "copy-a",
                CopyState.VERIFIED_DISPOSED,
                true, false
            )
        ), false);

        assertEquals(
            "COPY_SCOPE_INCOMPLETE",
            policy.evaluate(reviewer(), facts).reasonCode()
        );
    }

    @Test
    void independentVerificationRequiredForHighRisk() {
        var sameExecutor = new VerifiedReviewer(
            "separate-executor-demo", true, false
        );
        var facts = dataDisposition(List.of(
            new TrustedCopyFact(
                "copy-a",
                CopyState.VERIFIED_DISPOSED,
                true, false
            )
        ), true);

        assertEquals(
            "INDEPENDENT_REVIEW_REQUIRED",
            policy.evaluate(sameExecutor, facts).reasonCode()
        );
    }

    @Test
    void eligibleCopiesMayCloseWithinVerifiedScope() {
        var facts = dataDisposition(List.of(
            new TrustedCopyFact(
                "copy-a",
                CopyState.VERIFIED_DISPOSED,
                true, false
            ),
            new TrustedCopyFact(
                "copy-b",
                CopyState.VERIFIED_RESTRICTED,
                true, false
            )
        ), true);

        assertTrue(
            policy.evaluate(reviewer(), facts).mayCloseVerified()
        );
    }
}
~~~

### 43.3. Unit test limitations

Booleans are supplied manually, so these tests validate only **closure decision logic**. Production needs trusted adapters fetching real evidence, enforcing tenant boundaries, hold/end-state contracts, transactions, copy membership, and independent reviews. Sample code never demonstrates regulatory compliance.

### 43.4. Integration tests

- Idempotent scanner/ITSM ingest under retries and out-of-order delivery.
- Canonical identities and merge/split/reopen histories.
- IAM/resource/tenant access checks for tickets and evidence lookups.
- Source label/ACL/config readbacks from live providers or high-fidelity sandboxes.
- Synthetic regression paths across APIs, events, logs, and CI.
- Parent–child dependency graphs, cycle detection, and blocked tasks.
- Vendor accepted vs actual verified states.
- Retention/hold transitions and immutable backup restoration.
- Outbox transactions, audit appends, and idempotent status updates.

### 43.5. End-to-end scenario

Expose a Restricted synthetic object inside an approved sandbox; verify detector discovery -> incident routing -> ticket -> owner -> containment -> effective access check -> root-cause fix -> copy lineage -> per-copy outcomes -> independent verification -> closure -> simulated recurrence. Never use real personal data or publish test objects uncontrollably.

## 44. Remediation backlog test matrix

| Test case | Expected behavior to verify |
|---|---|
| Detector emits event before verification | `DETECTED`/`TRIAGE`, not fixed |
| Scanner resends identical `eventRef` | Idempotent ingest |
| Scanner hits truncated pagination | `PARTIAL` / coverage gap |
| Scanner gets 403 | Unknown connector + owner |
| Source lacks an owner | Escalation, never auto-closed |
| Finding includes raw token in title | Rejected/sanitized; no leak |
| Label `UNKNOWN` on sensitive source | Conservative review |
| Low ML confidence on public sensitive asset | High-impact review/containment |
| Confirmed false positive | Evidence + `FALSE_POSITIVE_CLOSED` |
| Duplicate with same root cause | Linked via `canonicalRef` |
| Two physical copies differ in hold state | Separate child scopes |
| Parent has unresolved child | Parent cannot reach Verified |
| Ticket split into multiple children | Preserves risk/flow history |
| Ticket merge reduces raw count | Reports flow adjustment |
| Reopened from Verified | Preserves original `firstSeen` |
| Reopened issue recreated as new to reset due date | Governance finding |
| Critical public object | Incident escalation |
| Active credential leak | Rotation/response workflow |
| High-risk ticket missing assignee | Owner escalation |
| Blocked vendor ticket overdue | Sponsor escalation + aged exposure |
| Medium task blocks Critical fix | Dependency priority override |
| Dependency cycle A <-> B | Validation failure / escalation |
| Source fix committed but not deployed | Not ready for verification |
| Fix deployed but negative test fails | Reopen / keep active |
| UI masks phone, API sends raw | Finding stays active |
| GraphQL nested raw field accessible | ABAC/control failure |
| Support `READ_MASKED` can run `EXPORT_RAW` | Action authorization finding |
| SQL projection uses `SELECT *` | Minimization review |
| Event producer emits whole entity | Payload over-sharing finding |
| Kafka DLQ retains old raw payload | Unresolved copy disposition |
| Partner only accepted deletion | `PENDING`, not Verified |
| Partner non-responsive | `UNKNOWN`, owner follow-up |
| Source row deleted, Redis retains value | Partial progress only |
| Lawfully held backup | `HELD` + scope/restore gate |
| Hold expires without scheduled disposition | New lifecycle finding |
| Restore resurrects tombstoned record | Gate failure / incident |
| Data correction applied at source only | Downstream propagation pending |
| API logging fixed, APM still captures body | Finding stays active |
| Synthetic canary appears in gateway logs | High-risk regression |
| Secret removed from HEAD, present in Git history | Copy cleanup pending |
| CI screenshot displays personal record | Test-data leak finding |
| AI provider receives raw support note | Purpose/recipient review |
| RAG chunk drops source ACL | Classification/authorization issue |
| Verifier equals executor for high risk | Reject Verified closure |
| Low-risk independent verifier optional per policy | Permitted if policy allows |
| Current policy version unknown | Block Verified closure |
| Current evidence stale | Require re-verification |
| Source fix deployed with incomplete copy inventory | Block universal closure |
| Copy inventory empty despite export lineage | `UNKNOWN`, not success |
| `HELD` copy treated as deleted | Metric/control failure |
| Risk accepted counted as Fixed | Misreporting flagged |
| Risk exception lacks expiry | Policy violation |
| Exception expires | Triggers reopen/review |
| Ticket `dueAt` null where rule requires it | Governance gap |
| SLA clock paused during active exposure | Still reports total age |
| Business-day vs elapsed-hour deadline | Accurate calendar calculation |
| Critical task downgraded to Low to game queue | Priority review |
| Score weights changed without versioning | Incomparable trend flagged |
| 100 Low closed, 1 Critical open | Risk-tier reporting surfaces risk |
| Backlog drops when detector stops | Monitoring coverage alert |
| Inflow rises after new connector added | Annotated discovery shift |
| Parent/child double-counts risk exposure | Canonical risk adjustment |
| Auditor can alter ticket evidence | Access violation |
| Cross-tenant `ticketRef` lookup | Denied |
| Read-only dashboard user attempts raw export | Denied without export grant |
| Ticket history overwritten | Audit integrity failure |
| Alert posts raw match to chat | Evidence spill |
| Evidence signed URL never expires | Authorization flaw |
| Vendor reports Accepted; old exports unknown | No universal erasure claim |
| Source deleted, topic replay restores it | Restore/replay gate failure |
| Manual classification fix with approval | Label readback + downstream checks |
| Public link revoked; downloaded CSV persists | Copy lifecycle stays open |
| Compensating control deployed, root cause remains | Residual risk tracked |
| Negative tests pass, legitimate flow breaks | Positive/Availability tests fail |
| Missing metrics time series | `N/A` / health alert, not zero risk |
| Zero issues while discovery unreachable | Unknown coverage |
| False-positive rate spikes post-detector upgrade | QA and rule review |
| SLO green after moving due date unapproved | SLA history violation |
| High-risk issue age shows 0 after reopen | Original age preserved |
| Single-tenant closure accidentally clears all | Tenant scope failure |
| External provider lacks delete API | Document limits / approval follow-up |
| Shared DR key destroyed to close finding | Unacceptable Availability risk |
| Remediation done without required audit | Closure evidence gap |
| New schema version reintroduces raw field | Regression and recurrence |
| Output label fixed, consumer still stores raw | Downstream child unresolved |
| Short time-to-contain, long time-to-verify | Stages measured separately |
| Ticket creation leaks customer email via ID | Minimize identifiers |
| Latest scanner reports blank due to outage | Source health blocks clean claim |
| Production policy forbids deletion under hold | Hold-aware disposition; no destruction |

### 44.1. Tie test assertions to end-state reality

Assert not only `state=VERIFIED_CLOSED`, but also observable source, control, and copy states per principal and scope. If the backend returns 403, the test must report `FAIL`/`UNKNOWN`, never treating absent output as proof.

### 44.2. Use synthetic test fixtures

Use synthetic contacts, harmless JWT-like canaries, reserved domains, dummy tenants, and isolated buckets—never copy production secrets or PII into CI reports.

### 44.3. Validate SLA and risk metrics using historical events

Tickets closed/reopened/closed, merged then split, or reprioritized must produce consistent metrics per the contract. Never extrapolate historical trends from current-state-only queries.

## 45. Runbook for Critical backlog items or Active leaks

### 45.1. Triggering signals

A DLP rule flags raw `recipientPhone` in a public export file, or a CI canary catches an active bearer token in API gateway logs. Coordinate with incident response immediately rather than waiting for weekly triage.

### 45.2. Execution steps

1. **Validate source signal:** Check `detectorRef`, `observedAt`, affected source/copy/operation, classification, confidence, exposure path, and limitations.
2. **Open incident per policy:** Notify on-call, security, and data owner; log `incidentRef`. Keep raw secrets/PII out of tickets.
3. **Authorized containment:** Revoke public links, disable broken endpoints, or halt raw log capture under approved procedures—never execute destructive actions beyond authority.
4. **Protect credentials if involved:** Identify issuer and rotate/revoke tokens without printing them in diagnostic logs.
5. **Create parent remediation:** Document root cause, affected scope, owner, severity, required end state, and dependencies.
6. **Create child copies:** Caches, logs/APM, events/DLQs, warehouses, exports, backups, partners/AI providers, local/CI artifacts.
7. **Review obligations:** Purpose, data class, retention, legal holds, vendor contracts, and active deletion policies with data owners and records reviewers.
8. **Fix source:** Update DTO projections, ABAC, masking, DLP, secret management, log sanitizers, IAM, or schema validators as appropriate.
9. **Controlled deployment:** Roll out in stages; validate access/outputs with positive and negative tests, live versions, and rollback gates.
10. **Reconcile copies:** For each candidate copy, confirm membership and authority, apply appropriate disposition/restriction/hold, and record outcomes.
11. **Collect evidence:** Source readbacks, timelines, affected recipients, test results, `policyVersion`, and scoped proof/limitations.
12. **Independent verification:** Authorized reviewer checks next state directly rather than trusting executors or commits alone.
13. **Close strictly in scope:** Where `Pending`/`Unknown` items remain, log residual risk and continue tracking instead of declaring universal erasure.
14. **Postmortem and recurrence:** Identify upstream control gaps, detector blind spots, missing CI tests, and alert/sourcing failures; update guardrails.

### 45.3. Containment must preserve Integrity and Availability

Never delete backup vaults or KMS keys to "stop a leak" if doing so breaks recovery or violates holds. Use IAM isolation, disable sharing, rotate scoped credentials, or suspend exporters per incident plans.

### 45.4. Understand limits on "no access observed" evidence

Access logs with missing coverage or sampling do not prove zero external downloads occurred. Document exact time ranges, sources, audit health, and unknowns. Post-containment negative access tests say nothing about prior historical copies.

### 45.5. Distinguish incident closure from remediation closure

An incident may stabilize after containment while durable code fixes, vendor cleanups, and copy dispositions continue in the backlog. Cross-link both histories without conflating their closure dates.

## 46. Case study: delivery platform, 42 backlog items, and a masked critical issue

### 46.1. Hypothetical architecture

Order Service (Spring Boot), Delivery Service, API Gateway, PostgreSQL, Redis, Kafka, Data Warehouse, Support SaaS, Partner Gateway, APM, backup vault, CI runners, and a RAG chatbot.

Fields: `orderRef`/`status`/`estimatedDeliveryAt` belong to an operational profile; `recipientPhone`/address are `Confidential`; `paymentCredentialRef` is `Restricted`; `supportNote` is `Unknown` unstructured text; raw API tokens are secrets. Labels are illustrative only.

### 46.2. Baseline backlog

At snapshot T, the dashboard reports 42 active findings across 10 sources:

| Category | Active count | Risk tier / notes |
|---|---|---|
| Missing/stale labels | 14 | Mostly Low/Medium |
| Overbroad sharing/ABAC | 8 | 2 High |
| Logging/telemetry | 5 | 1 Critical suspected |
| Retention/deletion copies | 7 | 3 High |
| Test/CI/raw exports | 4 | 1 High |
| AI/RAG purpose/label | 2 | 1 High |
| Connector/coverage gap | 2 | Unknown risk |
| **Total** | **42** | Scanned/known scope |

Among the 2 connector gaps, one SaaS app returns 403 and a file-share scanner drops pagination, meaning 42 is **not the full universe of existing issues**.

### 46.3. A public Restricted object is not offset by good overall averages

An exported object holding `recipientPhone` and addresses sits publicly readable. Even though 28/42 items are minor labeling gaps, policy assigns this item incident priority. The team blocks public read promptly while reviewing old signed links, CDN caches, logs, and downloaded files.

### 46.4. Parent–child remediation plan

Parent **RMD-CASE-001** addresses stopping API/event over-sharing and resolving downstream impacts. Children:

| Child | Responsible role | Evidence / progress |
|---|---|---|
| Remove `rawPhone` from `OrderStatusView` | Application owner | Deployed; API tests pass |
| Verify ABAC raw reveal/export | Security/app owner | Negative tests pending |
| Kafka v1 DLQ cleanup | Messaging owner | Pending; retention review |
| Old Redis cache values | Cache owner | Invalidation verified within scope |
| Warehouse BI extract | Analytics owner | Copy membership unresolved |
| SaaS partner export | Partner sponsor | Vendor ticket acknowledged; deletion unknown |
| APM raw logs | Observability owner | Source capture stopped; old copies under review |
| Backup restored dataset | Infra/records owner | Held under schedule; restore gate planned |

### 46.5. Why it cannot yet close as Verified

Deploying the source DTO does not remediate DLQs, warehouses, or partners. The "source fix verified" child can close within its narrow scope while the parent remains active on remaining dependencies. Legitimately held backups stay marked `HELD` with restore gates—never reported as deleted.

### 46.6. Illustrative weekly flow

Start of week \(B_0=42\). During the week: 12 newly confirmed findings, 3 reopens, 9 verified closures, 4 false-positive closures, and 2 evidenced duplicate exits, with zero split/merge transfers. Applying Section 29:

\[
B_1=42+12+3-9-4-2=42
\]

Ending backlog remains 42, **yet 9 issues were genuinely fixed** and discovery added 12. Judging performance by "backlog didn't shrink" alone misses high-risk aging, confirmed inflow, verification quality, residual risk, and newly instrumented sources.

### 46.7. Never merge accepted risk into fixed counts

Where a partner cannot purge legacy copies immediately, data owner, security, and records authorities evaluate decisions and compensating controls against obligations. Time-bound approved exceptions move to the residual-risk portfolio rather than counting as verified fixes.

### 46.8. Post-deployment verification

Positive delivery-status flows continue functioning, cross-tenant and raw-export negative tests pass, synthetic phones stay absent from HTTP responses/events/logs, Redis keys remain scoped, restores block re-serving deleted synthetic records, and external copies remain explicitly logged as `Pending`/`Unknown`.

### 46.9. Accurate reporting

"Across 10 connected sources: 42 active backlog items, 9 verified fixes this week, 1 public exposure contained with copy disposition ongoing; 2 sources have incomplete scans, and provider copies remain Pending/Unknown." Never report "42 open issues with zero remaining risk" or "all PII deleted."

## 47. Learner scenario exercises

### A. Ticket closed after PR merge

**Question:** Is it Verified?

**Guidance:** No—not without live runtime readbacks, acceptance tests, and copy remediation. `READY_FOR_VERIFICATION` is appropriate.

### B. High-risk issue BLOCKED by vendor for 20 days

**Question:** Does aging stop?

**Guidance:** Total exposure age keeps growing; track blocked days separately alongside sponsor escalation, containment, and authorized exceptions.

### C. Restricted source field relabeled as Public

**Question:** Does this count as remediation?

**Guidance:** Only with valid classification/declassification authority and documented transformation evidence; never downgrade labels merely to improve KPIs.

### D. One logging bug emits 2,000 alerts

**Question:** Should we create 2,000 tickets?

**Guidance:** Open one canonical root-cause parent tracking copy scopes and occurrences; never discard historical copies during deduplication.

### E. Zero new tickets because scanner hit 403

**Question:** Does a greener dashboard mean lower risk?

**Guidance:** No. Coverage is unknown; log a connector gap finding and never report zero risk.

### F. Vendor emails "deletion request received"

**Question:** Which copy status applies?

**Guidance:** `Pending`/`Recipient-reported`; Verified requires concrete evidence within policy scope.

### G. Backup under valid legal hold

**Question:** Delete it anyway to close the parent?

**Guidance:** No. Apply hold-scoped disposition, access restrictions, and restore/tombstone gates; report as `HELD`, not disposed.

### H. Developer masks rawPhone using CSS

**Question:** Which acceptance test fails?

**Guidance:** Live network responses still return raw values; negative field-contract tests and backend authorization must fail.

### I. Backlog drops 50% after merging tickets

**Question:** Did the team cut exposure by 50%?

**Guidance:** No. Account for identity/split/merge adjustments, canonical risk/flow, and verified outflows.

### J. High finding blocked by a Medium dependency

**Question:** How should work be ordered?

**Guidance:** Elevate the execution priority of the critical-path Medium task without artificially changing its severity to Critical.

### K. Support agent with dashboard access downloads raw evidence CSV

**Question:** What control is missing?

**Guidance:** Action/tenant/purpose ABAC for exports and restricted evidence vaults; dashboard read never grants raw export.

### L. Old Kafka event replayed after deletion

**Question:** Can the source-delete parent close?

**Guidance:** Not if old events re-materialize deleted records; enforce tombstone/restore gates and copy reconciliation first.

### M. ML detector raises more false positives after upgrade

**Question:** Does higher backlog mean higher risk?

**Guidance:** Evaluate detector precision/recall, scan coverage, and versions before drawing conclusions during triage.

### N. Exception expires while ticket stays marked accepted

**Question:** What workflow triggers?

**Guidance:** Trigger policy-driven re-review/reopening while retaining original history, owners, and next actions.

### O. Verified ticket still leaks raw exception on 404 path

**Question:** What action is needed?

**Guidance:** Reopen as a regression finding, add negative error-path tests, and inspect logs/APM copies.

### P. High-risk ticket lacks a dueAt

**Question:** Should it be treated as "not overdue"?

**Guidance:** No; treat missing due dates as a governance gap requiring owner escalation without inventing statutory deadlines.

## 48. Anti-patterns in remediation backlog governance

| Anti-pattern | Consequence | Alternative |
|---|---|---|
| Done = PR merged | Data plane remains unverified | Runtime readbacks |
| Closed = fixed | Blends FPs, duplicates, and accepted risks | Explicit outcome taxonomy |
| Zero tickets = zero risk | Dead feeds go unnoticed | Connector health / unknown tracking |
| Counting tickets only | High-risk exposures get buried | Risk tiers / aging / exposure weighting |
| Tag Public to clear missing label | Misclassification | Owner / provenance review |
| Lower severity to hit SLOs | Metric gaming | Audited justifications / approvals |
| Reset `firstSeen` on reopen | Masks exposure duration | Immutable timelines |
| Edit `dueAt` arbitrarily | Fake on-time rates | Policy/ref/approval histories |
| Pause age when blocked | Hides vendor delays | Total vs active work age |
| Risk acceptance = verified | Erases residual risk from reports | Separate accepted-risk register |
| Close parent while child Pending | Copies stay exposed | Parent closure predicate |
| Source DELETE = all erased | Backups, SaaS, DLQs remain | Per-copy outcomes |
| Hold = disposed | Physical copies persist unmonitored | `HELD` + restore gates |
| Provider Accepted = Verified | No real verification | Readbacks and documented limits |
| Reader role grants raw export | Over-sharing | Action/field ABAC |
| UI masking suffices | Raw bytes over network | Backend projections |
| Happy-path testing only | BOLA and error-path leaks | Positive/negative E2E tests |
| Attach raw matches to tickets | Backlog itself leaks data | Metadata-only `evidenceRef` |
| Non-expiring signed evidence URLs | Bypasses IAM | Authorized detail views |
| Merge alerts ignoring scope | Drops recipients | Parent/child + copy ledger |
| Split tickets to boost closures | Ticket gaming | Canonical issue/flow adjustments |
| Automated risk score alone | Bypasses critical overrides | Policy floors + incident triggers |
| Ignore root-cause recurrence | Fragile fixes | Reopen / episode histories |
| Treat incidents as sprint backlog | Delayed containment | Independent incident workflows |
| Delete backup key to close finding | Destroys Availability / holds | Scoped controls / recovery policies |
| Export prod data to laptop to debug | Uncontrolled secondary PII copies | Scoped, controlled investigation |
| Metric labels with `ticketRef` / raw paths | Cardinality / metadata leaks | Aggregated dimensions |
| Unversioned snapshot changes | Broken historical comparisons | Versioned metric contracts |
| Unprivileged scanner reports 0 issues | False green state | Unknown coverage reporting |
| Track overdue by raw counts only | Distorted priorities | Risk-weighted / age bands |
| Accept stale closure evidence | Silent regressions | Active policy / retest requirements |
| Vendor retains unchecked local copies | False universal erasure claims | Recipient tracking + `unknown` |
| Leave orphaned sources unowned | Perpetual stalled issues | Accountable escalation |
| Production creds inside test fixtures | New security incident | Synthetic fixtures |
| Permanent exceptions | Indefinite bypasses | Timebound scope and review |

## 49. Implementation and handover checklist for Remediation backlog

### 49.1. Scope and finding quality

- [ ] Backlog ingests appropriate feeds from inventory, classification, DLP, IAM, API, logs, backups, vendors, AI, and test scanners.
- [ ] Authoritative source registries and detector health monitoring handle 403, partial, and unknown states.
- [ ] Findings include canonical ID, category, source/unit/version, severity, and `observedAt`.
- [ ] Data class, purpose, and recipients resolve from trusted sources; `Unknown` never defaults to `Public`.
- [ ] Raw matched personal data and secrets stay out of tickets, chats, and alerts.
- [ ] Duplicates and recurrences preserve `canonicalRefs` and history without dropping affected scopes.
- [ ] Scanner evidence captures confidence, capabilities, `policyVersion`, and limitations.

### 49.2. Triage and governance

- [ ] Critical exposures route immediately to incident response rather than waiting for sprints.
- [ ] Data owners, executors, verifiers, and escalation paths exist for orphaned assets.
- [ ] Severity, priority, due policies, and clock rules trace to approved sources.
- [ ] High-risk items undergo independent verification per policy.
- [ ] Blocked and vendor tasks track owners, next actions, and review dates.
- [ ] Dependency graphs remain acyclic with critical paths prioritized.
- [ ] Splits and merges never reset `firstSeen` or distort flow metrics.
- [ ] Risk exceptions enforce authority, scope, expiry, and residual-risk reporting.

### 49.3. Remediation and evidence

- [ ] Root-cause fixes and historical copy cleanups are tracked distinctly.
- [ ] Positive business workflows continue working after remediation.
- [ ] Negative tests catch cross-tenant, field, export, and PII leaks.
- [ ] Code merges count only as progress until deployed and read back at runtime.
- [ ] API, event, and log payloads exclude forbidden fields across tested paths.
- [ ] Outboxes, DLQs, caches, warehouses, exports, vendors, and backups record copy outcomes.
- [ ] Legal holds, retention, and restore gates are evaluated before destructive actions.
- [ ] Accepted and provider-reported states stay distinct from `VERIFIED_DISPOSED`.
- [ ] Parent closure checks mandatory child scopes and explicitly notes `Unknown` limits.
- [ ] Verification evidence is fresh and sourced from trusted services.
- [ ] Universal deletion or absence is never claimed beyond observable scope.

### 49.4. Metrics and monitoring

- [ ] Active backlog and risk-tier counts maintain stable population definitions.
- [ ] Verified outflows exclude false positives, duplicates, and accepted risks.
- [ ] Reopens, blocked age, overdue counts, unowned items, and exceptions are reported.
- [ ] Backlog flows record audited adjustments for splits, merges, and transfers.
- [ ] High-risk exposures and time-to-contain/verify align with policy definitions.
- [ ] Missing due dates, missing telemetry, and scanner outages never display green.
- [ ] Metrics use bounded dimensions without raw identifiers or paths.
- [ ] Trend views annotate detector/coverage shifts and taxonomy/policy updates.
- [ ] Dashboards and evidence exports enforce RBAC/ABAC, tenant, and purpose scopes.
- [ ] Ticket/event histories and verification artifacts carry explicit retention rules.

### 49.5. Closure and recurrence monitoring

- [ ] Closure uses exact outcomes: Verified, FP, Duplicate, Accepted risk, or Escalated.
- [ ] Every mandatory acceptance criterion holds scoped observed evidence.
- [ ] Active policy, hold, and approved recipient contexts are enforced.
- [ ] Independent verifier sign-off recorded where required by policy.
- [ ] Tickets preserve original `firstSeen`, reopen, and change histories.
- [ ] Post-fix recurrence monitoring, canaries, contracts, and CI guardrails are active.
- [ ] `Unknown`, `Pending`, and `Held` items remain visible with owners and next actions.
- [ ] Contained incidents do not erase remaining durable backlog items.
- [ ] Reports honestly qualify scanned sources, copy scopes, and evidence limits.
- [ ] STEP 4 technical completion is not conflated with specialist Content QA or production sign-off.

---

**Key takeaways:** A **remediation backlog** governs **remaining data risk**, not a scoreboard of `Done` tickets. It connects **detection/evidence -> risk classification -> owners & deadlines -> containment -> root-cause fixes -> copy disposition -> readbacks -> independent verification -> recurrence monitoring**. Across classification, minimization, masking, DLP, logs, retention, deletion, backups, tests, and AI/SaaS, **Verified status holds meaning only within evidenced scope where applicable controls are truly satisfied**. **Accepted risk, Held, Pending, and Unknown are never "fixed,"** and shrinking counts caused by broken scanners or ticket merges do not represent risk reduction. Dashboards must track **severity, age, inflow/outflow, blocked dependencies, residual risk, coverage gaps, and per-copy outcomes**, while tickets and evidence stores strictly avoid retaining raw PII or secrets. A mature remediation program measures **exposure prevention, durable fixes, and verifiable proof** rather than maximizing green status badges.
