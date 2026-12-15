# Evidence Requests: Scoping and Specifying Verifiable Audit Evidence

## 1. What Is an Evidence Request and What Is It Used For?

An **evidence request** is a structured request to gather documents, records, configurations, or test results in order to **verify a specific claim regarding the design or operation of a control**. In audit and security assurance activities, the request must specify the **test objective, scope, period, subject, provider, format, data protection level, and acceptance criteria** so the recipient knows exactly what must be demonstrated.

In the **Audit and Evidence** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the evidence request bridges security objectives, risks, security controls, testing, auditing, and finding remediation. The module's goal is to build a discipline of **evidence-based evaluation that systems meet security requirements**, and sustain that evaluation across development and operations. Writing a solid request is therefore a technical skill: it determines whether the evidence received is sufficient to support a reliable conclusion.

For example, a vague request like "send a screenshot of MFA settings" might only yield a screen showing **MFA is currently enabled**, whereas what needs verification is **that all production administrative accounts were subject to MFA policy throughout the entire three-month review period, with tracked exceptions and remediation upon deviations**. Testing that statement requires defining the full population, policy configuration, in-period changes, exclusion scope, and relevant operational records.

After this lesson, learners can:

- Distinguish **evidence requests**, supplied evidence, test results, and audit findings.
- Write actionable requests covering both **design effectiveness** and **operating effectiveness** of security controls.
- Collect accurate **population, period, point-in-time, source, provenance, and exceptions**.
- Evaluate evidence relevance, completeness, reliability, and confidentiality; decide to accept, clarify, or request supplements.
- Manage the request lifecycle, overdue items, findings, remediation outcomes, and re-auditability.

## 2. Where Does an Evidence Request Sit in the Assurance Chain?

A typical verification chain looks like this:

```mermaid
flowchart LR
    A["Risks and security objectives"] --> B["Requirements/Control"]
    B --> C["Assertion to verify"]
    C --> D["Evidence request"]
    D --> E["Evidence from authoritative source"]
    E --> F["Quality checks and testing"]
    F --> G{"Sufficient basis to conclude?"}
    G -->|Yes| H["Scoped conclusion"]
    G -->|No| I["Clarify, supplement, or record gap/finding"]
    I --> D
    H --> J["Retain records, track next period"]
```

An **assertion** is a statement that must be proven or disproven. For example:

> "All administrative accounts with in-scope production access are authenticated with MFA per approved policy during the test period."

Evidence may include IAM/SSO exports, privileged account lists, enforcement configurations, policy change logs, approved exception lists, and sample operational checks. A screenshot of a single account cannot prove an assertion containing **"all."**

| Component | Question to Answer |
|---|---|
| **Control objective** | What objective must be achieved? |
| **Control description** | Who performs what control, at what frequency and scope? |
| **Assertion** | Verifiable statement—e.g., "all," "within 90 days," "prior to grant" |
| **Evidence request** | What data must be received to verify it? |
| **Evidence item** | Actual record/file/path provided |
| **Testing procedure** | What conditions are checked using the evidence, and how? |
| **Test result** | Passing, failing, or inconclusive conditions |
| **Finding / exception** | Gaps, deviations, or limitations requiring follow-up |
| **Remediation / retest** | Fix measures and post-fix verification |

Never equate **the recipient having uploaded files** with **the control passing**. Submitting files is only one workflow step; next comes evaluating what the evidence actually says and whether it is reliable enough for a conclusion.

## 3. Distinguishing Design Evidence and Operating Evidence

A control can be **soundly designed** yet **fail to operate properly in practice**.

| Evidence Type | Purpose | Examples | Limitations to Watch |
|---|---|---|---|
| **Design evidence** | Confirms rules, configs, or processes are defined to meet requirements | MFA policy; access approval flow diagram; backup configuration | Does not prove operators consistently follow it |
| **Implementation evidence** | Confirms controls are deployed on specific assets and systems | Exported active policies, SIEM resources, list of covered systems | May reflect only a single point in time |
| **Operating evidence** | Confirms controls operated during the period | Approval logs, daily job outputs, alert logs, triage records, restore tests | Must verify completeness, exceptions, cadence, and period |
| **Monitoring evidence** | Shows deviations or failures are tracked | Log-source dashboards, drift alerts, remediation tickets | A "green" dashboard does not prove every case conforms |
| **Remediation evidence** | Confirms findings were fixed and retested | Tickets with config changes, test results, finding closure approvals | Ticket status "Done" does not prove the defect is resolved |

For instance, the control "departing employees' access is revoked within the approved deadline" also requires **the complete list of leavers, access termination timestamps, in-scope systems, and individual execution outcomes**. HR policies or offboarding SOPs only state what the organization *intends to do*.

A single request may require multiple evidence types; break them into clear items so providers do not mistake "any single file" for completing the request.

## 4. Minimum Information Required in a Request

A useful request typically includes the following fields:

| Field | Meaning | Example |
|---|---|---|
| `request_id` | Durable identifier for communication and audit trail | `EVR-IAM-0042` |
| `audit_id` / `engagement_id` | Assessment cycle or scope | `AUD-2026-Q4` |
| `risk_control_ref` | Link to risk, objective, and control | `CTRL-IAM-07` |
| `assertion` | Statement being verified | "MFA is enforced for privileged accounts" |
| `scope` | Systems, tenants, regions, accounts, environments | "Production tenants A and B" |
| `period_start`, `period_end` | Operating period requiring evidence | "2026-09-01 to 2026-11-30, UTC" |
| `as_of` | Snapshot timestamp if point-in-time check | "2026-11-30 23:59:59 UTC" |
| `population_definition` | Subject set to cover and authoritative source | "All privileged identities" |
| `required_items` | List of artifacts and mandatory fields | Policy export, user roles, exceptions, change logs |
| `collection_method` | How to extract data, filters, queries, or source system | "Direct export from IdP console/API" |
| `acceptance_criteria` | How the assessor decides sufficient/insufficient | "All subjects and timestamps reconcilable" |
| `owner` | Who is accountable for responding | "IAM operations owner" |
| `requester`, `reviewer` | Who requests and who has acceptance authority | "Security Assurance reviewer" |
| `due_at` | Agreed response deadline | "2026-12-03 17:00 ICT" |
| `classification` / `delivery_channel` | How evidence is protected and transmitted | Role-restricted vault; no tokens via email |
| `exception_process` | How to respond if unable to provide or non-conforming | "State reason, scope, risk, owner, and ETA" |

Not every request needs a lengthy form; a small check can be concise. However, **objective, scope, timeframes, required data, accountable owner, and sufficiency criteria** must always be explicit.

### 4.1. Wording That Causes Confusion vs. Clear Wording

| Weak Request | Clearer Request |
|---|---|
| "Send this month's logs." | "Export admin permission change logs from production tenant A from Nov 1 00:00 to Nov 30 23:59 UTC, including event ID, actor, target, outcome, event time, and the query/filter used." |
| "Send backup screenshots." | "Provide current backup policy, job catalog for transactional databases, in-period job history, and the latest restore test results with timestamps, test dataset, and measured RPO/RTO." |
| "Send access control docs." | "Provide the access approval procedure and the full set of production grants in period, including requester, approver, approval timestamp, and grant timestamp." |
| "Prove MFA compliance." | "Export the privileged account population, MFA policy/scope, and time-bound exceptions; reconcile cases not governed by policy or lacking in-period data." |
| "Let us know if incidents were detected." | "Send mandatory log source status, enabled detection rules, alert test results, and sample in-period response records across in-scope systems." |

Clear requests cut down back-and-forth, yet must balance with **data minimization**. Ask only for fields and periods needed for verification; do not demand an entire database containing sensitive data when metadata or appropriate samples suffice.

## 5. Lock Scope Before Collecting

Every evidence request must frame three types of scope:

1. **Organizational scope:** company/unit, process owner, production or test environment, region, cloud account, tenant, vendor, or application.
2. **Control scope:** specific policy, action, subjects, and frequency. For instance, "revoke privileged access" differs from "revoke all application accounts."
3. **Temporal scope:** *point-in-time* check versus *period-of-time* check, boundary rules, and late-arriving data.

If checking a requirement over Q3 but receiving today's screenshot, the screenshot supports current posture only and proves nothing about changes during Q3. When historical data cannot be obtained, state the **evidence limitation** and adjust conclusions accordingly.

### 5.1. Point-in-Time and Period-of-Time

| Check Type | Scenario | Evidence Typically Needed |
|---|---|---|
| **Point-in-time** | At timestamp T, do all production buckets enable a protection policy? | Inventory at T, policy export at T, scope completeness data |
| **Period-of-time** | Over T1–T2, were all grants approved prior to provisioning? | Full-period change population, approval logs, timestamps, exception records |
| **Event-driven** | When a high-severity alert fires, does on-call triage within SLA? | All in-scope alerts, case/ack timestamps, SLA rules |
| **Recurring control** | Do daily backup verification jobs run and handle failures on time? | Daily job schedules and runs, failure events, remediation tickets, verification results |

Choose time boundaries **explicitly with timezone and inclusion/exclusion rules**. A useful query practice is representing half-open intervals `[start, end)`, such as from `2026-09-01T00:00:00Z` to strictly before `2026-12-01T00:00:00Z`. This avoids end-of-day boundary ambiguity.

## 6. Lifecycle of an Evidence Request

```mermaid
flowchart TD
    A["Draft request per objective/control"] --> B["Review scope and sensitivity"]
    B --> C["Send to owner; set due date"]
    C --> D{"Owner understands and accepts?"}
    D -->|No| E["Clarify, split, or reassign to rightful owner"]
    E --> C
    D -->|Yes| F["Collect, protect, and submit evidence"]
    F --> G["Verify source, scope, period, and completeness"]
    G --> H{"Evidence usable?"}
    H -->|No| I["Request supplement or record limitation"]
    I --> F
    H -->|Yes| J["Test control per procedure"]
    J --> K{"Outcome"}
    K -->|Conforms in scope| L["Accept evidence, record conclusion"]
    K -->|Deviation| M["Finding, owner, action, retest"]
    K -->|Inconclusive| N["Gap/limitation and next steps"]
    M --> O["Archive assessment period records"]
    N --> O
    L --> O
```

Request tracking statuses may include:

- `draft`: request not yet approved to send.
- `sent`: dispatched to accountable point of contact.
- `acknowledged`: recipient confirmed scope, deadline, or requested clarification.
- `in_progress`: collecting and internally reviewing.
- `submitted`: one or more evidence items uploaded, awaiting review.
- `clarification_required`: information unclear or insufficient.
- `accepted`: evidence satisfies the request's acceptance criteria.
- `closed_with_gap`: request closed with documented evidence gap/limitation.
- `cancelled_or_superseded`: request obsolete or replaced by another linked request.

**`accepted` is the status of the evidence relative to the collection request, not a "control effective" verdict.** Even after accepting evidence, testing may reveal the control failed. Therefore, track **evidence fulfillment** separately from **control test result**.

## 7. Who Writes, Who Responds, Who Evaluates?

For a security control request, responsibilities are typically divided as follows:

| Role | Responsibilities |
|---|---|
| **Requester / Auditor / Assurance analyst** | Defines assertion, scope, evidence items, test procedure, and sufficiency criteria |
| **Control owner** | Explains control design, accepts operational accountability, and responds to findings |
| **Evidence provider / System owner** | Exports data from source, explains extraction method, notes limits, confirms provenance |
| **Security/IAM/SRE/Data/HR owner** | Supplies domain data and explains mappings, timestamps, and exceptions |
| **Evidence coordinator / Audit PMO** | Tracks due dates, questions, statuses, versions, storage locations, and unowned requests |
| **Legal / Privacy / Compliance** | Advises on sharing limits, confidentiality duties, and in-scope data handling |
| **Independent reviewer** | Verifies conclusion consistency, sample sufficiency, and exceptions |
| **Risk owner / management** | Decides on gaps, remediation plans, or authorized risk acceptance |

A control may be operated by Security while evidence sits in HR, IdP, and SIEM. The request must **assign one coordinating owner** alongside component providers. Never broadcast a massive request to multiple teams expecting them to guess who owns it.

If the tester is also the person who configured the control, enforce **independent review appropriate to the governance model**; at minimum, preserve an inspection trail so another party can reproduce the conclusion.

## 8. From Audit Question to Concrete Evidence List

A layered design approach:

1. **Security objective:** e.g., accounts with admin privileges must not be accessed unauthorizedly.
2. **Control:** mandatory MFA policy for privileged identities and exception monitoring.
3. **Assertion:** all production privileged identities in period are governed by enforcement, with exceptions approved and handled per rules.
4. **Population:** all identities holding or having held privileged rights during the period; includes service accounts, emergency accounts, and group-inherited rights if within policy.
5. **Evidence items:** privileged assignments export, IdP config, change logs, exceptions, policy test evidence.
6. **Testing:** reconcile population against policy scope, inspect gaps, test sample cases, and verify exceptions.
7. **Conclusion:** conforms within scope, deviation found, or insufficient evidence; state coverage and limitations.

The benefit of this approach is that **every file has a clear reason to exist**. Do not demand a suite of dashboard screenshots when an exportable config and log set suffice for verification.

### 8.1. Selecting the Right Evidence Format

| Test Objective | Appropriate Evidence Format | When Are Screenshots Insufficient? |
|---|---|---|
| Current policy configuration | Config export with timestamp, resource ID, source | When proving coverage across all resources or change history |
| Approved permission grants | Ticket population + workflow approvals + IAM change logs | When a screenshot shows just one tidy ticket |
| Daily operational process | Full-period job logs, schedule, failure outcomes, handling | When an image shows only the latest job status |
| Recoverable backups | Restore exercise outputs, checkpoints, RPO/RTO, business validation | When "Backup completed" fails to prove restore |
| Alert response | Alert population, case timelines, ack/escalation logs | When a dashboard shows only closed-alert counts |
| Timely data deletion | Lifecycle config, expired population, execution logs, holds/exceptions | When a screen shows only that a rule is enabled |

Screenshots still hold value when **export is impossible**, to capture UI state or aid explanation. However, include **screen identifier, environment, timestamp, account/source, scope, and method** to limit misinterpretation.

## 9. Structured Evidence Request Template

Below is a **human-readable YAML request specification**, not a mandatory GRC tool API or schema.

```yaml
request_id: EVR-IAM-0042
audit_id: AUD-2026-Q4
control_ref: CTRL-IAM-07
title: "Verify MFA for production privileged accounts"
requester: security-assurance
control_owner: identity-security
evidence_provider: idp-operations
reviewer: independent-assurance-reviewer
status: sent

objective: >
  Verify that production privileged identities are governed
  by MFA policy per approved requirements.
assertion: >
  Every privileged identity in the in-period population has
  policy enforcement and tracked exceptions.
scope:
  environments: [production]
  tenants: [tenant-a, tenant-b]
  privileged_roles:
    - "approved privileged role inventory"
  exclusions:
    - "Documented exclusions only"
  timezone: UTC
period:
  start_inclusive: "2026-09-01T00:00:00Z"
  end_exclusive: "2026-12-01T00:00:00Z"

population:
  definition: >
    All identities holding privileged assignments at any
    time within the assessment period.
  authoritative_sources:
    - iam-role-assignment-history
    - identity-directory
  required_fields:
    - principal_id
    - role_or_group
    - start_at
    - end_at
    - tenant_id

evidence_items:
  - id: E1
    kind: population_export
    description: "Full privileged identities and assignment history"
  - id: E2
    kind: configuration_and_change_history
    description: "MFA policy, scope, changes during audit period"
  - id: E3
    kind: exceptions
    description: "Approvals, expiry and mitigation for exceptions"
  - id: E4
    kind: operational_records
    description: "Representative policy evaluation and monitoring records"

submission:
  due_at: "2026-12-03T10:00:00Z"
  channel: approved-restricted-evidence-repository
  classification: confidential
  do_not_include:
    - passwords
    - session_tokens
    - private_keys
  required_metadata:
    - source_system
    - export_time_utc
    - query_or_filter
    - exporter
    - item_id
  no_data_response: "explain_scope_reason_and_next_action"

review:
  criteria:
    - "Population reconcile with IAM role assignments"
    - "Evidence covers specified tenants and full period"
    - "Exceptions identifiable and dated"
    - "Records traceable to source and internally consistent"
  result: pending
```

All IDs and timestamps are **hypothetical**, illustrating how to draft a request. Privileged accounts and MFA policies may require excluding certain technical accounts per architecture; if excluded, verify **justification and compensating controls** rather than silently dropping hard-to-measure accounts.

Never treat a provider-filled `source_system` field as independent verification. When higher assurance is required, cross-check exports against **authoritative sources** or directly observe extraction.

## 10. Evidence Sources, Provenance, and Reproducibility

**Provenance** describes where evidence originated and every step it passed through. A CSV or PDF file is genuinely useful only when you know:

- Source system, tenant/account, environment, and exporter's permissions.
- Data generation timestamp, export timestamp, and filtered time window.
- Query, filters, retrieval method, pagination limits, and potential truncation.
- Data types, schema, and meaning of key fields; definitions of status codes.
- How data was transformed, sorted, redacted, merged, and whether rows/columns were removed.
- Source record IDs or how to reconcile back to a selected record.
- Storage location, access list, change history, and retention duration.

There is a major difference between:

1. **Direct export** from a governed source with explicit query/filter and reproducible output.
2. **Summary report** generated by a third-party tool from a source with documented transformation logic.
3. **Manual spreadsheet** created or edited by staff without reconcilable source backing.

The third type is not necessarily worthless; for example, interview notes or manual sign-off confirmations are appropriate evidence for certain claims. However, when an assertion covers **all permission grants in a period**, population completeness and source systems must be verified.

### 10.1. Integrity Differs from Authenticity

You can generate a SHA-256 hash for an evidence file post-collection, for example using PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath ".\privileged-users.csv"
```

Hashing helps compare checks to detect whether a file changed **since the hash was computed**. It **does not prove** the file came from the real system, used the right query, or that original data was unaltered. Combine hashes with source records, permissions, collection methods, and audit trails.

For high-assurance needs, use digital signatures, append-only/tamper-resistant repositories, or procedural sealing. These mechanisms must likewise be verified for proper scope and actual configuration.

## 11. Population: Evidence of the "Whole" Before Sampling

One of the most common audit errors is **sampling from a dataset not verified as complete**. For instance, requesting production grants over three months yet receiving only closed tickets omits out-of-ticket grants or open tickets, artificially inflating apparent compliance.

Sound workflow:

1. **Define universe/population:** what subjects *ought to be present*, based on criteria and period.
2. **Select authoritative source:** IAM change logs, HR events, CMDB, cloud audits, or corresponding control catalogs.
3. **Reconcile sources:** compare totals, IDs, dates, and scope against independent systems where reasonable.
4. **Verify completeness:** pagination, filters, time windows, late-arriving data, API-limit drops, and duplicates.
5. **Preserve population snapshot:** save query, timestamp, row count, definition, and source.
6. **Sample with rationale:** random, materiality-based, risk-based, or hybrid; record method and seed where applicable.
7. **Trace samples backward:** from each sample to source records and supporting data.

**A complete population does not equal an effective control**; it merely provides the basis to test. Conversely, 10 passing samples do not prove "100% of accounts" conform.

### 11.1. Population Coverage Check Example

Suppose the IAM source records **240 privileged permission changes** in the quarter, yet the approval tracker matches only **228 records**. The gap of **12 changes** must be clarified: they could be valid automation actions, filtered data, missing tickets, or unapproved changes.

Do not conclude 228/228 = 100% compliant. Initial match rate is:

\[
\frac{228}{240}\times100\% = 95\%
\]

And the **unreconciled 5%** is an item requiring investigation, not an automatic violation. Only after understanding those 12 cases can you determine which are in-control, valid exceptions, or deviations.

### 11.2. What Are the Limits of Sampling?

When a population contains thousands of rows, sampling is appropriate for certain procedures. Still, disclose:

- Population scope and size.
- Sample selection criteria and bias controls.
- Definition of a deviation.
- Error-detection power of the chosen sampling approach.
- Limitations when extrapolating from sample to population.

A risk-based test may prioritize **privileged accounts, off-hours actions, emergency changes, failed job logs**, yet results primarily reflect the chosen cases. If statistical inference is required, use valid sampling and interpretation methods rather than calling a handful of hand-picked samples "statistically representative."

## 12. Evidence Quality and Acceptance Criteria

A strong evidence item typically satisfies multiple attributes simultaneously:

| Attribute | Verification Check | Insufficient Sign |
|---|---|---|
| **Relevance** | Directly tied to assertion and control | Policy mentions topic but omits tested behavior |
| **Completeness** | Covers population, period, sources, fields, and exceptions | Missing tenant; exports only successful records |
| **Accuracy** | Matches source, timestamps, and definitions | Wrong ID mapping; truncated data |
| **Reliability** | Authoritative source, clear collection process, verifiable | Manual spreadsheet lacking source cross-checks |
| **Timeliness** | Reflects requested timestamp or full period | Current snapshot used to prove last quarter |
| **Integrity** | Change-controlled, checksum/manifest verified if needed | File edited post-export with no history |
| **Traceability** | Includes record IDs, query/filter, owner, and source | Cannot navigate back to original record |
| **Confidentiality** | Minimized data protected with proper permissions | File contains tokens or customer lists sent publicly |
| **Understandability** | Includes glossary, schema, code meanings, and scope | Column `status=2` lacks documentation |

Reviewers can apply a decision table:

| Situation | Response |
|---|---|
| Correct source, full scope, metadata present, usable | **Accept for testing**; still must execute test procedure |
| Missing fields or timestamps but supplementable | **Clarification / supplementary evidence** with explicit reason |
| Fails to cover population or required period | **Reject as insufficient** or partially accept with explicit limits |
| Untraceable source or suspected tampering | **Validate provenance** and request independent re-export |
| Evidence reveals control deviation | **Evidence accepted, test failed**; log finding/exception |
| System cannot produce historical data | **Evidence gap / scope limitation**; assess impact and next steps |
| Collection would expose excessive sensitive data | **Adjust method**, redact, or perform controlled on-site inspection |

Supplemental requests must **state specifically what is missing, why it is needed, and the minimum acceptable response**, avoiding vague rejections like "not enough evidence" that cause endless back-and-forth.

## 13. Example 1 — Evidence Request for Provisioning and Revocation

**Control objective:** individuals who leave or change roles lose access within process-owner-approved deadlines.

**In-period assertion:** for all personnel in Q4 offboarding events, in-scope production application access was revoked within timing rules; deviations were investigated and resolved.

A request may ask for:

| Item | Requirement | Purpose |
|---|---|---|
| **E1 — HR events** | Leaver/role-change population: employee ID, effective time, event type, scope | Defines universe from authoritative source |
| **E2 — Access inventory** | User → application/role mapping, privileged rights, linked accounts | Identifies which permissions needed revocation |
| **E3 — Deprovisioning events** | Action, target, timestamp, status, event ID, request/ticket ID | Verifies execution and timing |
| **E4 — Workflow approvals / exceptions** | SLA rules, exception approvals, timestamps, and approvers | Validates legitimacy and handles deviations |
| **E5 — Monitoring / reconciliation** | Post-offboarding lingering-access reports, alerts, and resolution tickets | Verifies continuous monitoring operates |

Testing may calculate **revocation lag** as elapsed time from defined effective timestamp to actual technical revocation once reliable timestamps are established. Never substitute ticket closure time for technical revocation time if tickets can close before or after the actual system change.

For shared accounts or service accounts not mapped directly to a single employee, include how permissions and ownership are reviewed. Never drop them from scope merely because mapping is complex.

## 14. Example 2 — Evidence Request for Backups and Restorability

**Control objective:** critical transactional data can be recovered within approved RTO/RPO.

Requesting backup job history alone is insufficient because a "success" job might not restore cleanly. The evidence set should include:

1. **BIA/requirements:** systems, data, RTO/RPO, and approvers.
2. **Backup policy/config:** job scope, storage targets, schedule, retention, deletion protection, and permissions.
3. **In-period job population:** scheduled runs, actual runs, failures, completion times, recoverable data checkpoints.
4. **Restore exercises:** restored dataset, target environment, start/end times, checkpoints, consistency test records, and business validation.
5. **Exceptions/remediation:** failed jobs, failed restore tests, or missing logs; tickets, owners, and retest results.

Suppose a drill starts at **10:00 UTC**, latest consistent data restores to **09:50 UTC**, and business operations resume full capacity at **12:20 UTC**. If required RPO is 5 minutes and RTO is 3 hours, then **RPO fails (10-minute lag)** and **RTO passes (2 hours 20 minutes)** within the drill scope. The request must specify upfront which timestamps and verification tests must be captured so assessors do not guess.

## 15. Example 3 — Evidence Request for Detection and Incident Response

**Control objective:** critical security alerts are generated, triaged, and handled per procedure.

Suggested evidence set:

| Group | Specific Evidence | What to Verify |
|---|---|---|
| **Telemetry scope** | Mandatory log source catalog, agent health, ingest lag, and gaps | Are target systems actually observable? |
| **Detection rules** | Rule ID/version, enabled status, change history, test fixtures | Are rules active and capable of detecting defined behaviors? |
| **Alert population** | All in-scope/in-severity alerts during period, event ID, `created_at` | Is universe complete, not just closed alerts? |
| **Case / triage** | Acknowledge, priority, analyst, escalation, timeline, closure reason | Was triage timely and justified? |
| **Exceptions** | Broken alerts, suppressions, downtime, failed tests, change approvals | How were deviations logged and handled? |
| **Operational validation** | End-to-end test results creating event → alert → case | Does the real chain work in test scenarios? |

If zero alerts occurred during the period, **"0 alerts" does not by itself prove the system is safe or rules are effective**. Evidence of source coverage, rule health, controlled test outputs, and uncovered variants may be required. Good requests distinguish **no malicious behavior** from **unobserved behavior**.

## 16. Handling Sensitive Evidence and Data Minimization

Evidence requests can touch employee identities, customer data, internal details, network diagrams, security configs, vulnerabilities, and investigation records. Sharing workflows must meet organizational security and privacy obligations.

Principles:

- **Collect only what is necessary.** Prefer IDs, metadata, statuses, and timestamps when verification does not require inspecting sensitive payloads.
- **Exclude secrets** such as passwords, access tokens, private keys, session cookies, connection strings with credentials, or irrelevant sensitive data from the evidence repository.
- **Classify prior to sharing** and use approved role-restricted channels; limit public links and overly broad download permissions.
- **Controlled redaction:** record redacted fields, method, and reason. Redaction must not strip fields required for reconciliation or render samples untestable.
- **Encryption and retention:** protect in transit/at rest; enforce retention limits and deletion procedures per obligations, applying legal holds when warranted.
- **Separate source data from working copies:** preserve provenance and inspection copies; avoid editing original records directly.
- **Verify assessor authorization.** Where data cannot be transferred, consider on-site inspection, time-bound access, recorded sessions, or supplemental attestations commensurate with risk.

**Redaction does not always equal anonymization.** Pseudonymous IDs can still be re-linked with auxiliary data. Access permissions and usage restrictions must still be governed.

For evidence tied to investigations or potential legal proceedings, preservation procedures and **chain of custody** may need stricter controls than routine operational audits. Specific application depends on obligations and case risk.

## 17. Packaging Evidence: Manifests and Audit Trails

An evidence package should never be a folder full of files named `final2_latest.csv`. Include a **manifest** linking requests, evidence items, sources, versions, and inspection statuses.

Descriptive CSV example (hypothetical data):

```csv
request_id,item_id,file_name,source_system,exported_at_utc,period_start_utc,period_end_utc,sha256_ref
EVR-IAM-0042,E1,privileged-assignments.csv,idp,2026-12-02T08:00:00Z,2026-09-01T00:00:00Z,2026-12-01T00:00:00Z,hash-record-E1
EVR-IAM-0042,E2,mfa-policies.json,idp,2026-12-02T08:10:00Z,2026-09-01T00:00:00Z,2026-12-01T00:00:00Z,hash-record-E2
EVR-IAM-0042,E3,approved-exceptions.csv,grc,2026-12-02T08:20:00Z,2026-09-01T00:00:00Z,2026-12-01T00:00:00Z,hash-record-E3
```

In real systems, store **actual hash values** when using checksums; `hash-record-E1` is merely an illustrative label, not a SHA-256 digest. Manifests may add exporter, reviewer, query, row count, classification, storage path, version, and change history.

The request audit trail should record:

- Who created and approved the request, initial content, and scope changes.
- Who acknowledged, supplied, or declined to supply evidence; timestamps and explanations.
- Which evidence was submitted when, which file/version superseded which, source, and collection method.
- Who inspected it, what was insufficient, supplemental requests, and final outcome.
- When findings arise: finding ID, severity, action, owner, due date, approvals, and retest.

**Never silently overwrite prior submissions**: when re-exporting, preserve versions, reasons, and links so assessors understand why two copies differ.

## 18. Organizing a Tracker to Coordinate Multiple Requests

A tracker coordinates multiple stakeholders and audit cycles. Minimum fields:

| Group | Fields |
|---|---|
| Identification | Audit ID, request ID, control ID, priority, scope |
| Coordination | Requester, control owner, evidence provider, reviewer |
| Progress | Status, sent date, acknowledgement, due date, last update |
| Evidence | Item IDs, source, version, `received_at`, classification, location |
| Quality | Coverage, completeness, clarification count, reviewer decision |
| Results | Test ID, pass/fail/inconclusive, finding ID |
| Remediation | Remediation owner, deadline, risk decision, retest status |
| History | Who edited, when, which field changed, reason |

Example operational rules:

1. Request overdue without acknowledgement → notify coordinating owner.
2. Evidence submitted → run malware and security checks per procedure before opening/ingesting.
3. Reviewer flags missing population → issue clarification specifying missing fields and deadline.
4. Request `accepted` → route to testing; do not automatically close findings.
5. Finding fixed → open retest linked to **new control state and evidence version**, without altering historical results.

These steps can be automated via workflow/GRC/ticketing tools, provided **acceptance rules are human-verified and documented**. Misconfigured automation marking evidence accepted can skew results at scale.

## 19. When Evidence Is Missing or Cannot Be Provided

Missing evidence must be recorded candidly, yet **is not immediately enough to conclude the control failed to operate**. Distinguish:

| Situation | Meaning | Resolution |
|---|---|---|
| Control was not executed | Required activity did not occur | Log control deviation, assess risk, and remediate |
| Control operated but evidence was not retained | Activity may have happened, yet cannot be fully re-verified | Record evidence gap, design continuous capture, scope out historical claim |
| Logs expired past retention | Historical data no longer exists | Verify retention policy, check compensating sources and assurance impact |
| Source inaccessible due to system failure | Collection temporarily blocked | Record cause, owner, recovery/re-collection schedule |
| Data contains restricted info | Cannot share raw copy | Use redaction, remote review, or restricted inspection procedure |
| Evidence out of scope | Control does not apply to examined asset/process | Record `not_applicable` basis, approver; avoid silent omission |
| Unclear owner | Unassigned collection accountability | Coordinate confirming system/control owner, escalate reasonably |
| Partial evidence submitted | Only part of assertion verified | Conditionally accept, disclose what is missing, do not conclude beyond scope |

A good "unable to provide" response specifies **which item is missing, why, alternative sources checked, impact level, accountable owner, and review date**. Never fabricate data, backdate minutes, or submit today's screenshot as historical evidence.

### 19.1. When Must a Request Trigger a Finding?

When evidence demonstrates a deviation from control requirements, the assessor documents **actual condition, criterion, scope, known cause, impact, evidence, and required action**. When evidence is missing, log a separate **assurance limitation / evidence gap**; severity depends on risk, obligations, and alternative verification possibilities.

Not every overdue request equals a technical security failure. However, repeated delays, missing owners, or inability to export audit logs can indicate an **assurance process failure** requiring remediation.

## 20. Case Study: Verifying MFA for Administrative Accounts

**Hypothetical context:** the identity system operates two production tenants. Assertion: "all accounts with privileged permissions are within MFA enforcement scope per approved requirements during Q3/2026."

The reviewer initially receives only a current screenshot showing "Conditional Access: Enabled." This is insufficient because:

- Unclear **which tenants** and **which roles/groups** the policy covers.
- No **population** of privileged identities during the quarter.
- Unknown whether the policy was disabled or modified mid-period.
- No list of exceptions or handling of non-applicable cases.
- Screenshot provides no test proving actual enforcement.

The reviewer issues a supplemental request with four items:

| Item | Required Content | Expected Verification |
|---|---|---|
| **E1** | Privileged assignment history for both tenants in the quarter | Defines population and timeframes each account held privileges |
| **E2** | MFA policies, scope, exclusions, and in-period config changes | Verifies enforcement applies per subject and timestamp |
| **E3** | Audit logs/monitoring reflecting policy changes and status | Detects intervals where policy was disabled or drifted |
| **E4** | Approved exceptions, expirations, and compensating controls | Verifies exceptions are justified and none slipped through |

Suppose reconciled population reveals **26 identities** held privileged rights during the quarter. Inspection shows **24 identities** covered by enforced policy; one emergency identity holds an approved exception with compensating controls; one service account **lacks evidence** of policy coverage or equivalent controls.

An accurate conclusion distinguishes:

- **24 identities:** evidence supports enforcement within inspected scope.
- **1 identity:** valid exception requiring evaluation of effectiveness, compensating protection, and approval conditions.
- **1 identity:** evidence gap or potential deviation requiring clarification, not automatic pass.
- **Full period:** policy stability and in-period changes must still be verified, not just current status.

If the control allows approved exceptions with compensating measures, the reviewer may treat that case as conforming under **approved criteria**, while still ensuring service accounts are not overlooked merely because human MFA does not directly apply to them.

**Assurance value:** a thorough request upgrades the conclusion from "MFA is enabled" to **"population identified, scope evaluated, exceptions tracked, and unverified account flagged."** This is a valuable outcome even prior to achieving 100% compliance.

## 21. Measuring Evidence Request Process Effectiveness

| Metric | Interpretation | Caution When Interpreting |
|---|---|---|
| **On-time submission rate** | Share of requests submitted by planned deadline | On-time does not mean accurate or complete |
| **First-pass acceptance** | Share of evidence meeting criteria on first submission | Can be artificially inflated if criteria are weakened |
| **Clarification cycles** | Average follow-up rounds per request | Distinguish vague requests from missing source data |
| **Population coverage** | Share of population identified within actual scope | Denominator must be sourced; do not extrapolate beyond observed scope |
| **Evidence age / freshness** | Age of evidence relative to evaluation timestamp | Acceptable age varies by control |
| **Reproducibility rate** | Share of samples reconcilable back to source/query | Harder to apply uniformly to interviews and manual docs |
| **Missing-owner backlog** | Requests lacking accountable owner | Governance metric; does not prove control failure |
| **Late critical requests** | Overdue critical requests and their impact | Prioritize by risk, not merely days overdue |
| **Evidence gap/finding closure** | Speed of resolving gaps and retesting | "Ticket closed" differs from "retest passed" |
| **Sensitive-data handling exceptions** | Incidents of sending evidence via wrong channel or with banned data | Remediate promptly per severity |

Never optimize by **reducing every request to a screenshot** to boost first-pass acceptance. Program quality must be judged by **reliability, coverage, and re-auditability**.

## 22. Common Pitfalls and Remedies

| Mistake | Consequence | Remedy |
|---|---|---|
| "Send all relevant docs" | Collects noise; unclear what to evaluate | Start from assertions and acceptance criteria |
| Failing to specify period and scope | Current evidence used to infer history | Specify period, tenant/account, environment, UTC |
| Requesting only samples without knowing population | Biased sampling, missed exceptions | Require sourced universe and reconcile first |
| Accepting dashboard screenshots alone | Fails to prove completeness or underlying outcomes | Require exports/queries, record IDs, and sources |
| Forgetting policy change history | Period-end state masks non-compliant intervals | Request change history and check time boundaries |
| Confusing evidence accepted with test passed | Concludes compliance merely because files arrived | Separate intake workflow from test procedures |
| Redacting all identifier fields | Cannot join population, policies, and exceptions | Design controlled pseudonym/token maps where needed |
| Requesting tokens or raw customer data | Sensitive data exposure exceeding purpose | Minimize data, secure channels, use metadata |
| Omitting queries/filters | Cannot reproduce results or detect faulty filtering | Store query, timestamp, exporter, source, and row count |
| Overwriting updated evidence | Loses history, obscures changes | Version files and maintain manifests |
| Treating missing evidence as compliant execution | Masks assurance gaps | Record gap, seek alternative sources, adjust conclusion |
| Treating missing evidence always as control failure | May misclassify operational vs. evidence issues | Separate operational failure from evidence limitation |
| Omitting owner, deadline, and escalation | Stalled requests with no response | Maintain tracker and explicit assignments |
| Measuring only on-time submission | Poor-quality evidence counted as success | Measure coverage, quality, and retests |

## 23. Practice Exercise: Drafting an Evidence Request for Production Change Control

**Hypothetical context:** an organization requires all security-impacting production changes to be approved prior to deployment; emergency changes follow a dedicated post-approval review mechanism. An audit aims to evaluate the past three months across the API application and IAM platform.

Build a structured evidence request:

1. Define the **control objective**, assertion, and concrete success criteria for standard and emergency changes.
2. Define the inspection period as `[start, end)` in UTC; list source systems and owners.
3. Define **population** using actual deployments (deployment audit/change logs), avoiding reliance solely on approved tickets.
4. Write the list of evidence items: change catalog, deployment timestamps, deployers, approvals, emergency flags, post-implementation reviews, and exceptions.
5. Specify fields needed to join `deployment_id` ↔ `change_request_id` ↔ `approval_id` and how to handle deployments lacking tickets.
6. Choose a sampling approach with rationale prioritizing privilege/IAM changes and off-hours changes; document extrapolation limits.
7. Design metadata/provenance and protection controls for evidence that may contain sensitive configs.
8. Define at least four acceptance criteria: completeness, period, timestamps, reproducibility, plus rules for requesting supplements.
9. Build a results table for a hypothetical outcome: 70 deployments in logs, only 66 with tickets, 2 of which are emergency changes with post-review, and 4 unreconciled. State what remains **inconclusive** and what additional evidence to seek.
10. Describe the response when one case lacks proper approval, including finding, owner, action, due date, and retest.

**Passing standard:** the request is specific enough for another engineer to export the exact scope without guessing; the assessor has a clear population, evidence with provenance, inspection criteria, and exception handling; outcomes distinguish **evidence submitted**, **assessed**, and **control conforming or not**.

## 24. Key Takeaways

An evidence request delivers value when it turns a control claim into **specific, safe, and traceable test inputs**:

**Risk/objective → control → assertion → scope + population + period → sourced evidence request → quality review → testing → scoped conclusion → finding/remediation.**

In **SECURITY_SECURITY_ASSURANCE**, evidence request quality shapes the quality of many audit conclusions. A precise request does not guarantee controls always pass, yet ensures the assessor **knows what is being checked, what evidence was received, what is missing, and why conclusions are or are not adequately supported**.
