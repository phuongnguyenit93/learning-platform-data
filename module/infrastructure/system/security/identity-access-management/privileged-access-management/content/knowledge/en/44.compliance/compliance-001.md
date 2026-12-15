# Privileged Access Evidence

A PAM system can grant privileges to the right people and record a large volume of logs, yet still struggle to answer a simple question: **who used what privilege, on which resource, for what reason, during what time window, and on what basis can that answer be trusted?** Evidence refers to the data collected and managed to verify those assertions.

In the Compliance chapter of the Privileged Access Management module, this lesson examines evidence from an operational and engineering perspective: privileged account inventory, least privilege, JIT/JEA, vaulting, credential rotation, session monitoring, and incident investigation. The goal is to build a traceable and re-verifiable record, rather than merely exporting a multi-line report.

## 1. Learning Outcomes

After this lesson, learners can:

- Translate a privileged access control objective into verifiable assertions.
- Identify required evidence for administrative accounts, service accounts, and workloads.
- Correlate identity, request, authorization decision, access session, target activity, and privilege revocation.
- Identify gaps between having logs and proving that a control operated effectively.
- Assemble an evidence package with clear scope, provenance, integrity information, access controls, and limitations.
- Reconcile the full in-scope access population before sampling for deep review.

The control IDs and timestamps in this lesson are internal examples for learning how to design evidence. They are not identifiers from an external standard and do not by themselves establish compliance with a specific legal obligation or certification.

## 2. Distinguishing Logs, Evidence, and Control Conclusions

### 2.1. Logs Are Records; Evidence Depends on the Question

A log is a record of what a component observed or performed. For example, PAM logs a lease issuance event; the target server logs a login event; the work management system logs an approval decision.

A record becomes suitable evidence when it can be tied to the verification question, subject, time, source, and interpretation method. A successful login log on a server can support the assertion that an account was used, but it does not by itself prove that the user was approved.

| Data | Can Help Prove | Insufficient to Prove |
|---|---|---|
| Approved ticket | A decision existed for a specific request | Actual privileges matched the approved scope and duration |
| JIT grant event | PAM recorded the authorization decision or grant action | The target system applied the privileges as intended |
| Vault credential retrieval record | An authorized principal received or used a credential through a recorded flow | All subsequent actions went through PAM |
| Session recording | Content actually captured by the recording mechanism | Every channel or every activity on the server was covered |
| Session termination event | The observed connection ended | All tokens, leases, and temporary privileges were revoked |
| Rotation success report | The rotation component reported the operation succeeded | All copies of the old credential have been invalidated |

### 2.2. Conclusions Must Be Less Than or Equal to the Scope of Evidence

You may conclude:

> Within the reconciled population of 240 in-scope sessions, 238 sessions had an appropriate approval decision prior to the start time; the remaining two sessions lack approval records and are under verification.

You must not turn that statement into:

> All privileged access across the enterprise is approved.

The second conclusion expands the subject set, time range, and level of certainty. Good evidence not only clarifies what is known, but also preserves the boundaries of what remains unknown.

### 2.3. Three Layers That Must Be Separated

**Control design** describes what should happen: requesters do not self-approve; temporary privileges have an expiration; sessions in a defined category must be monitored.

**Control operation** shows the actual events during the period: who requested, who approved, what was granted, what was used, and how it was revoked.

**Control review** shows that a responsible person reconciled the data, handled discrepancies, and recorded the outcome. A correct policy configuration does not replace operational evidence; a review report likewise does not replace the underlying data sources of the report.

## 3. Starting from the Assertion to Be Verified

Do not start by asking "What reports can PAM export?". Start from the control objective, then determine the evidence needed to verify that objective.

| Example ID | Assertion to Verify | Primary Evidence | Additional Reconciliation |
|---|---|---|---|
| PAM-EV-01 | The principal using the privilege is identified and active at the time of use | Stable identity ID, authentication event, active identity status over time | HR or workload management source, target account mapping |
| PAM-EV-02 | Privilege is granted for the approved purpose and scope | Request, decision, policy version, grant scope | Effective privileges on target, effective start time |
| PAM-EV-03 | Temporary privilege is revoked according to internal rules | Lease, expiration schedule, revocation and verification results | Target privilege state, reusability of tokens or credentials if a safe test exists |
| PAM-EV-04 | Activity within monitoring scope is traceable | Session ID, operation logs, or recordings per design | Server, database, or control plane logs |
| PAM-EV-05 | Credentials are managed according to the defined lifecycle | Credential ID or version, issuance, rotation, and revocation events | Verification result on target system, dependency errors |
| PAM-EV-06 | Exceptions and break-glass have an accountable owner | Exception declaration, justification, duration, post-incident review record | Incident timeline and remediation results |

For each row, also determine:

1. Which account groups and resources the control applies to.
2. What behavior is expected and what conditions qualify as an exception.
3. Which source is authoritative for each type of fact.
4. Who collects, who reviews, and who holds risk acceptance authority.
5. What evidence is sufficient to reach a conclusion, and what gaps require keeping the status undetermined.

A control stating "all admin privileges must have a ticket" remains ambiguous without defining what constitutes a valid ticket, approved scope, validity window, and how automated accounts are handled.

## 4. The Evidence Chain of a Single Access Event

A single access event can generate multiple records across multiple systems. It is not necessary to force everything into a single file; they must be linked using stable identifiers and explainable relationships.

~~~text
Identity or workload
        |
        v
Request + purpose + resource
        |
        v
Decision + approver/policy
        |
        v
Grant / lease / credential / certificate
        |
        v
Target authentication + access session
        |
        v
Actual actions + results + changes
        |
        v
Session end + revocation + verification
        |
        v
Reconciliation + exception review + evidence retention
~~~

This is the model for access requiring on-demand approval. For a workload pre-authorized via policy, the "decision" node may be a policy evaluation tied to the workload identity and an approved deployment, rather than a manual approval click by a person.

### 4.1. Identifiers Commonly Needed

- **subject_id**: stable identifier of a person or workload; display name and email are only supporting attributes.
- **request_id**: the access request or work item serving as the basis.
- **decision_id**: the specific decision, including approval, denial, or policy-based allowance.
- **grant_id / lease_id**: the specific privilege grant or lease.
- **session_id**: the connection session observed by PAM or the gateway.
- **resource_id**: stable target resource identifier, accompanied by environment and management region when needed.
- **target_account_id**: the account or principal used by the target system.
- **credential_ref**: credential reference and version when needed, containing no secret values.
- **event_id**: event identifier at the source.
- **review_id**: review record linked to the evidence set and findings.

Do not assume every system shares a common session ID. When a mapping table between PAM IDs and server IDs is needed, store the mapping source, timestamp, matching method, and confidence level. Matching by identical account name and close timestamps can be useful for investigation, but is weaker than a relationship propagated directly via a controlled ID.

### 4.2. A JIT Privilege Grant Example

An operator needs to read the replication status of a production database. The request only allows a predefined set of read commands for 20 minutes.

Appropriate evidence needs to clarify:

- The operator's identity and how the target account is mapped.
- Which person or policy approved it, and whether it is independent by design.
- Whether the actual privilege is the required read privilege or a broader administrative role.
- When the lease took effect and when it expired.
- Which session used that lease, and on which database cluster.
- Whether observed activity aligned with the approved scope.
- Upon expiration, whether the target privilege was removed or only a revocation schedule existed.
- What discrepancies were detected and who resolved them.

A ticket labeled "read-only" does not prove the target account only had read privileges. You must reconcile the actual permission object, group, role, or command-restriction mechanism.

## 5. Designing Explainable Evidence Data

### 5.1. Minimum Fields of an Event

A normalized event should preserve answers to the questions: who, did what, on what, when, with what outcome, and recorded by which source.

~~~json
{
  "schema_version": "1",
  "event_id": "pam-prod:event-48172",
  "event_type": "privilege.grant.created",
  "occurred_at": "2026-11-20T02:00:00Z",
  "observed_at": "2026-11-20T02:00:02Z",
  "ingested_at": "2026-11-20T02:00:05Z",
  "source_system": "pam-prod",
  "source_record_id": "event-48172",
  "subject": {
    "kind": "human",
    "id": "person-128",
    "target_account_id": "db-ops-read"
  },
  "resource_id": "db-prod-cluster-07",
  "request_id": "req-9321",
  "decision_id": "decision-9321-1",
  "grant_id": "grant-506",
  "lease_id": "lease-506",
  "policy": {
    "id": "db-operations-read",
    "version": "12"
  },
  "scope": ["replication.status.read"],
  "valid_from": "2026-11-20T02:00:00Z",
  "valid_until": "2026-11-20T02:20:00Z",
  "outcome": "success"
}
~~~

This is an illustrative schema for a grant event, not a requirement that every event carry the exact same fields. A denial event may not have a grant yet; a revocation event needs to reference an existing grant. Required rules should be defined per event type.

Keep raw data and normalized data separate. If fields are renamed, time zones converted, result codes decoded, or events merged, store the transformer version so others can reproduce the interpretation.

### 5.2. Three Different Types of Time

**occurred_at** is the time the action happened according to the source. **observed_at** is when the collector observed the event if the design includes this field. **ingested_at** is when the platform received the data.

These three timestamps can diverge due to buffering, network interruptions, queues, or source clocks. Therefore:

- Store the time zone or normalize to UTC without losing the meaning of the original timestamp.
- Monitor time synchronization and data ingestion latency.
- Define a waiting window for late-arriving data before concluding evidence is missing.
- When two sources have clock skew, do not assert second-by-second ordering without sufficient basis.
- Separate expected expiration time from verified revocation time.

If a decision was recorded at 02:00:03 but the target recorded a login at 02:00:01, investigate clock skew and event semantics before concluding post-access approval.

### 5.3. Historical State Matters More Than Current Snapshots

Checking that a person is locked today does not indicate whether they were active at the time of access last week. Similarly, a current "read-only" role may differ from the role of the same name at the time the session occurred.

Evidence needs to retain effective-dated versions or snapshots of:

- Grant policies and approval conditions.
- Relevant group memberships and role assignments.
- Mappings from identities to privileged accounts.
- Inventory of in-scope resources.
- Lists of allowed commands or actions under JEA.
- Active exceptions.

It is not always necessary to snapshot the entire system for every session; change logs combined with periodic snapshots can be used if they are sufficient to reconstruct state at the time under review.

## 6. Evidence Quality: Properties to Evaluate Together

### 6.1. Relevance and Sufficient Granularity

Evidence must answer the exact assertion. A chart of total session counts is insufficient to verify approval for each session; a ticket list is insufficient to confirm revocation timing.

Granularity must also be proportional to the purpose. To prove authentication using a given mechanism, the mechanism type, outcome, and assertion reference may be needed, without storing OTPs, private keys, or access tokens.

### 6.2. Completeness Within the Declared Scope

Completeness is always tied to a defined population. "Complete PAM logs" does not mean "all privileged access" if direct SSH, local accounts, emergency paths, or APIs bypassing the gateway exist.

Reconcile in at least two directions when suitable sources exist:

- From PAM to target systems: do PAM-recorded grants and sessions have corresponding traces on the target?
- From target systems back to PAM: does privileged activity on the target have a valid relationship to PAM or a declared exception?

Unintegrated resources, broken log sources, and unobservable channels must appear as limitations or findings, not be silently excluded from the report.

### 6.3. Integrity and Source Authenticity

Hashes help detect whether an artifact has changed compared to a retained trusted hash value. A hash does not by itself prove the artifact reflects reality, does not verify its creator, and does not protect against a single actor who can modify both the artifact and the manifest.

You can combine:

- Authenticated collection channels with source identification.
- Separation of write permissions from read/review permissions where appropriate.
- Storage with tamper-resistance or write-restriction mechanisms by design.
- Signed manifests or manifests stored in an independent control domain.
- Logs of evidence access, exports, and collection configuration changes.
- Key management and signature verification mechanisms where applicable.

Immutable storage only protects data that has already been ingested into that storage mechanism. It does not fix missed source events or data altered prior to collection.

### 6.4. Usability and Reproducibility

Evidence must remain readable even after reporting software changes. Retention packages should include schema, encoding, column descriptions, queries, filters, tool versions, and verification instructions.

A recording that still exists without its required player or decryption key may fail its intended purpose. Test actual retrieval and readability, not just storage capacity.

## 7. Collecting Evidence Across Different Access Types

### 7.1. Interactive Human Access

The chain typically includes request, approval, authentication, grant, session, and revocation. Separate the personal account used for authentication from the target account used to execute privileges.

If multiple people share a single target account through PAM, evidence must preserve the mapping between the user and each session or credential checkout. Knowing only the target account name is insufficient to attribute accountability to an individual.

Understand observation scope as well: screen recording, terminal recording, command logs, and application audit logs are distinct sources. Do not treat screen recordings as a complete record of all database-layer actions.

### 7.2. Service Accounts and Workloads

Do not mechanically apply a requirement of "one human approval click per API call" if the control is designed around automated authorization. The basis may include:

- Workload identity, environment, and accountable owner.
- Access-allowing policy and effective version.
- Deployment or pipeline serving as the execution origin.
- Credential, certificate, or lease issued with a defined scope.
- Execution outcome on the target resource.
- Expiration, rotation, or revocation events upon lifecycle changes.

Do not tie evidence solely to a service account name. Distinguish between workloads or deployments sharing that account if traceability to the execution source is needed. If the architecture does not yet allow distinction, explicitly document that limitation.

### 7.3. Break-Glass and Exceptions

An emergency process may allow privilege usage prior to standard approval. Evidence must accurately reflect the emergency path rather than creating backdated fake tickets to make records look like standard flows.

The record should link:

1. Activation event and reason for using break-glass.
2. Identity or control mechanism for the recipient of emergency privilege.
3. Target resource, scope, and actual usage duration.
4. Alerts, logs, and notifications generated.
5. Revocation, credential rotation, and post-use state restoration.
6. Post-incident review, reviewer, and remediation actions.

An approved time-bound exception remains an exception; do not reclassify it as "standard flow compliant" simply because it was documented.

## 8. Population and Reconciliation: Avoiding Pretty Reports That Miss Access

### 8.1. Define the Population Before Computing Ratios

Population is the complete set of objects or events within the verification scope. For approval controls, the unit of inspection may be a grant; for monitoring, a session; for credential lifecycle, an issuance or credential version.

You must declare:

- Event time window and data cutoff time.
- List of resources, environments, and privilege types.
- Counting unit and deduplication rules.
- Population generation source and source coverage.
- Exclusions along with rationale and approver.
- Handling of late-arriving records, missing join keys, or source outages.

Do not use the number of sessions with recordings as the denominator for the recording coverage ratio. The denominator must come from the set of sessions required to be recorded or an independent authoritative source defining that set.

### 8.2. Two-Source Reconciliation Example

In a hypothetical period, PAM recorded 240 sessions to a production server group. Target audit logs showed 243 privileged sessions after normalization and deduplication according to published rules.

Upon reconciliation:

- 240 target sessions matched PAM sessions.
- Two target sessions used the break-glass channel, with exception records and post-incident review.
- One target session had no matching grant, PAM session, or valid exception.

The sound conclusion is that there is one unexplained access event within the reconciled population. It cannot automatically be concluded that this was an attack; nor can it be concluded that all access was controlled.

If the target audit source lost data during part of the period, the figure 243 reflects only the observed portion. The report must keep findings on unmatched access separate from source coverage limitations.

### 8.3. Illustrative Query to Retain Missing Cases

Assume two normalized datasets exist:

- **target_privileged_sessions**: privileged sessions on the target, with a `target_session_id` unique within source and resource scope.
- **accepted_access_mapping**: verified relationships between target sessions and valid PAM grants or exceptions. This dataset has already checked timing, resource, identity, and validity of the basis.

~~~sql
SELECT
    t.source_system,
    t.resource_id,
    t.target_session_id,
    t.target_account_id,
    t.started_at,
    t.ended_at
FROM target_privileged_sessions AS t
LEFT JOIN accepted_access_mapping AS m
    ON m.source_system = t.source_system
   AND m.resource_id = t.resource_id
   AND m.target_session_id = t.target_session_id
WHERE t.started_at >= :period_start
  AND t.started_at <  :period_end
  AND m.target_session_id IS NULL;
~~~

This is illustrative SQL, not a ready-to-run query for a specific product. Data and parameters must be prepared according to the actual system.

The key point to preserve is the `LEFT JOIN`: target sessions lacking a mapping remain in the result. Starting with an `INNER JOIN` can make the very sessions needing investigation disappear. Likewise, do not treat any arbitrary `request_id` string as a valid basis; the relationship must be verified for content and validity, not just presence.

The query above selects sessions by start time. If the goal is all sessions active during the period, define an interval-overlap condition with the period, handling ongoing sessions and sessions that started prior to the period. The population unit must be consistent with the control question.

## 9. Building a Deliverable Evidence Package

An evidence package should contain the necessary data and enough context for the recipient to understand how it was produced. Everything does not have to be bundled into one archive if sensitive data must be accessed through a separate controlled repository.

~~~text
evidence-package/
  scope.md
  manifest.json
  sources/
    pam-events.jsonl
    target-audit.jsonl
    access-decisions.jsonl
  mappings/
    access-chain.csv
  queries/
    reconciliation.sql
  derived/
    reconciliation-results.csv
    exceptions.csv
  reviews/
    review-record.json
~~~

This is a conceptual structure, not a requirement to create these files in the current exercise.

### 9.1. Contents of the Scope File

The `scope.md` file should describe the verification objective, data period, resources, counting units, sources, and known limitations. It also specifies which copies are raw data, which are transformed results, and which are redacted.

### 9.2. Contents of the Manifest

A manifest can hold:

- Package ID, creator person or service, and creation timestamp.
- Event period and data cutoff timestamp.
- Artifact paths or references.
- Byte size, record count where applicable, and hash algorithm.
- Hash computed from the exact bytes of the packaged artifact.
- Provenance, export conditions, schema version, and transformation tool.
- Data classification, authorized access groups, and applicable retention policy.
- Relationships among raw, normalized, and redacted copies.

Do not put a placeholder hash into a real manifest. Hashes must be computed on actual artifacts after export completes. If content, encoding, or line endings change, create a new artifact version and update the manifest through a controlled process.

### 9.3. Raw Copies and Redacted Copies

Redaction is a transformation, not an invisible operation. Record the rationale, scope of redacted fields, tool or rule used, and reference to the protected original copy.

A redacted copy will have a different hash from the original. Reviewers need to know which copy they are inspecting, which conclusions remain verifiable, and when an authorized person must compare against the original.

## 10. Protecting Evidence as Sensitive Data

PAM evidence may contain administrator names, system topologies, operational commands, host addresses, terminal contents, and business data. An evidence repository must not become a centralized store of secrets downloadable by many people.

Apply these principles:

- Collect only content necessary for the defined purpose.
- Do not place passwords, private keys, OTPs, or bearer tokens into logs to "prove usage".
- Use credential references, versions, and outcomes instead of secret values.
- Control permissions separately for viewing recordings, detailed logs, downloading, and exporting packages as needed.
- Log who accesses or exports evidence and for what purpose.
- Protect data in transit and at rest using mechanisms appropriate for the system.
- Determine retention periods per applicable policy; do not arbitrarily choose "keep forever" or an arbitrary number of days.

Terminal recordings may inadvertently capture secrets displayed by applications. Prevent this in usage workflows and with appropriate masking mechanisms; also maintain a procedure for handling discovered secrets in evidence. Do not unilaterally delete an entire trail needed for investigation; coordinate evidence preservation and secret remediation under proper authority.

Retention expiration may need to be suspended for datasets preserved for an investigation or valid hold request. Decisions to retain, delete, or extend must have an owner and audit trail, rather than modifying the repository directly without a record.

## 11. Review Workflow from Request to Conclusion

### Step 1: Lock the Question and Scope

Example: "Did JIT grants for reading production database status created during the period have properly scoped approval before privileges took effect, and verified revocation results?"

This question clearly defines the grant unit, resource, and two assertions to verify. It does not by itself imply that every command executed was safe.

### Step 2: Identify and Verify Sources

Check whether sources operated during the period, whether exports hit row limits or missed pagination, and whether time ranges and time zones are accurate. Record record counts and discrepancies across extractions if any.

For pipeline failures, separate three situations: the source did not emit the event, the collector failed to fetch it, or the storage failed to process it. Remediation and confidence levels differ across them.

### Step 3: Build the Population and Reconcile

Retain unmatched records, ID conflicts, and duplicates to handle according to published rules; do not count duplicate records as multiple inspection items. Do not export only the successfully matched portion. When modifying matching rules, save the version and re-run for reproducible results.

### Step 4: Verify Each Assertion

For each grant, reconcile decision, scope, timing, related sessions, and revocation outcome. A grant with all fields populated but a broader role than requested is still a discrepancy.

A `revoke.requested` event only indicates revocation was requested. Understand the completion event and actual verification depth on the target; if absent, explicitly note that it could not be verified.

### Step 5: Perform Deep Sampling When Needed

Automated reconciliation can run over the entire population, followed by sampling to inspect recordings or assess context. Document the sampling method, risk criteria, and selected items.

Do not extrapolate the defect rate of the entire population from a risk-based sample. Sampling focused on break-glass or broad privileges serves deep investigation, not an inherently representative random sample.

### Step 6: Record Findings and Remediate

Each finding needs:

- The affected control assertion.
- Related records or datasets.
- What was observed and what remains undetermined.
- Impact level per the organization's methodology.
- Owner, due date, and next actions.
- Additional evidence to confirm remediation.

Do not mark "fixed" solely because a ticket was closed. If the defect was unrevoked privilege, closure evidence must include revocation results and appropriate verification on the target.

### Step 7: Finalize Conclusions and Handoff Package

Separately document compliant scope, discrepancies, data limitations, and open items. The reviewer confirms the exact package version and query results they inspected.

## 12. End-to-End Case: Verifying a Temporary Privilege

An operator was granted privilege to read replication status for `db-prod-cluster-07`. All times below are UTC and illustrative only.

| Time | Observed Fact | Meaning and What to Verify |
|---|---|---|
| 01:56 | Request `req-9321` created | Request purpose and scope recorded |
| 01:58 | `decision-9321-1` approved | Check approver and approval authority at that time |
| 02:00 | `grant-506` valid until 02:20 | Reconcile actual role and effective application time on target |
| 02:02 | PAM session started, linked to grant | Reconcile target account and session |
| 02:03–02:10 | Target logs record read actions | Supports checking actions stayed within approved scope |
| 02:12 | Session ended | Does not by itself prove the grant expired |
| 02:20 | Orchestrator requested revocation | Request existed, no target outcome yet |
| 02:23 | Target check shows privilege removed | Verifies state at 02:23; exact removal time depends on other sources |

If only a snapshot at 02:23 exists, do not assert that the privilege remained active for exactly three minutes past expiration. The snapshot proves privilege was removed at the check time, but does not determine the prior removal timestamp.

Two outcomes must be kept separate:

1. Approval and access scope can be verified using existing sources.
2. Timely revocation lacks sufficient evidence if policy requires confirmation at 02:20 and no suitable record exists.

Conversely, if target audit logs explicitly show the privilege still existed at 02:21 and was removed at 02:22, there is basis to record late revocation. Distinguishing between missing evidence and an observed discrepancy avoids both overly strong conclusions and missed risks.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using a dashboard screenshot as the sole source | Hard to reproduce filters and underlying data | Retain exports, queries, scope, and raw data references |
| Exporting only successful records | Hides denials, grant failures, and revocation failures | Define event types to retain per assertion |
| Joining only by account name | Merges multiple people or workloads into one | Use stable IDs and effective-dated mappings |
| Checking only current configuration | Cannot reconstruct state during the period | Retain necessary versions, snapshots, and change history |
| Dropping sessions without a request ID | Removes the exact set needing investigation from population | Retain unlinked records as a reconciliation set |
| Treating a hash as proof of truth | Misses forged sources or missing data prior to hashing | Combine source authentication, collection controls, and reconciliation |
| Treating logout as full privilege revocation | Misses lingering leases, tokens, or privileges | Check the lifecycle of each privilege and credential type |
| Writing secrets into evidence | Creates additional secret exposure points | Store references and metadata sufficient for verification |
| Convenience sampling then concluding for the whole | Conclusion exceeds the inspection method | Declare population, sampling method, and limitations |
| Editing raw data to "clean up" reports | Loses transformation traceability | Keep raw data, create derived copies, and document processing rules |

## 14. Exercise: Designing an Evidence Record

Suppose an operations team manages 30 servers and three databases. They have interactive administrative access, one service account running nightly jobs, and a break-glass channel. During the period, one server's collector stopped sending logs for two hours.

Design a record answering the question: "Were privileged accesses during the period granted on a valid basis, used within allowed scope, and terminated according to the defined lifecycle?"

Deliverables to describe:

1. Population for grants, sessions, and credential issuances; why these units must be separated.
2. Sources to collect and the authoritative source for each fact.
3. Join keys from identity to resource and from session to grant basis.
4. How to reconcile direct target access with PAM data.
5. How to represent the two-hour log gap and its impact on conclusions.
6. Records for workloads and break-glass, including authorization basis and post-incident review.
7. Manifest, integrity verification method, and access controls for the evidence package.
8. One clearly scoped compliant conclusion, one discrepancy finding, and one undetermined case.

An appropriate approach is to keep the log-missing server in the scope inventory, flag the time window with insufficient observability, and seek verifiable supplementary sources. If unrecoverable, retain that limitation in the conclusion; do not exclude the server to inflate coverage metrics.

If choosing to inspect recordings of selected sessions, explain the selection method and what can be concluded from the sample. There is no need to collect real secrets or perform privileged access on production systems to complete this design exercise.

## 15. Self-Check Questions

**Is a ticket approved before the session sufficient to prove least privilege?**

No. You must reconcile requested scope, approved scope, and effective privileges granted on the target, including indirect privileges from related groups or roles.

**Is a package with SHA-256 stored in tamper-resistant storage guaranteed to be complete?**

No. Those mechanisms support integrity verification within design limits, but do not automatically detect unsent source events or uncollected access paths. Completeness requires population definition and reconciliation.

**Does the absence of a revocation event mean the privilege was definitely not revoked?**

Not necessarily. Data may be missing or the source may not log the required event type. Check target state and other sources, while recording the evidence gap.

**Is a workload without per-call human approval automatically an exception?**

Not automatically. Evaluate the approved authorization design, effective policy, workload identity, and policy evaluation trail. Automated flows must have verification bases appropriate to their design.

**Does a report with zero findings mean zero risk?**

No. Results depend on scope, source quality, and verification method. A valid conclusion must state the tested population, observability limitations, and open items.

## 16. Key Takeaways

Privileged access evidence must link **grant basis, effective privileges, observed activity, and privilege termination lifecycle** to the right identity, resource, and time.

The value of a record lies in its re-verifiability: which source produced the data, which population was covered, what transformations were applied, who reviewed it, and which conclusions are actually supported by evidence. When sources are missing or discrepancies exist, preserving that information is part of responsible PAM management.
