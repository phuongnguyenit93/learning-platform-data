# Forensics evidence: requirements for digital investigation evidence

## 1. Why must investigation evidence be designed upfront?

When an incident occurs, the investigation team needs to answer who performed the action, which resources were impacted, via which path data may have left the system, and what information supports those conclusions. If the system does not record the right identities, retain permission history, or export source data with context, many questions will be unanswerable post-incident.

**Forensic evidence** in this lesson is digital data and artifacts collected, preserved, analyzed, and linked to an investigative question. A log file, state snapshot, configuration export, or event from an external service can contribute as evidence, yet their value depends on provenance, integrity, scope, and interpretation.

In security requirements design, the goal is not "log everything." The goal is creating capability to obtain necessary information that is auditable and appropriately protected, while avoiding creating unmanaged sensitive data stores.

After this lesson, learners can:

- Translate investigative questions into requirements for events, metadata, and data export capabilities.
- Distinguish integrity of a collected copy from trustworthiness of the original source.
- Specify intake, handoff, and handling history of evidence.
- Handle timestamps, data gaps, and conclusion certainty levels.
- Design access controls, lifecycles, and verification methods for evidence stores.

Requirements, retention periods, and scenarios below are learning examples. Collection scope, retention duration, and evidence usage must be based on purpose, authority, and applicable obligations confirmed by responsible roles. Technical procedures alone do not guarantee evidence acceptance in every external proceeding.

## 2. Distinguishing source data, artifacts, and conclusions

### 2.1. One event does not automatically tell the whole story

| Object | Role in investigation | Limits to remember |
| --- | --- | --- |
| Operational or audit event | Records an observation or decision of a component | May miss fields, be delayed, misrecorded, or come from an affected source |
| Collected artifact | Data copy retrieved from a source by a defined method | Does not automatically contain all data that ever existed at the source |
| Collection metadata | Explains what was taken, from where, when, and how | Must be protected and accurately linked to the artifact |
| Working copy or derived data | Results of extraction, parsing, filtering, normalization, or redaction | Can lose info relative to collected copy if transforms are unrecorded |
| Hypothesis | Explanation needing further testing | Must not be presented as confirmed fact |
| Conclusion | Grounded assessment from one or more sources | Must state scope, assumptions, and evidence limits |

For instance, a log showing a credential used to download a report does not by itself identify the specific human controlling that credential. Data transfer logs also do not prove the recipient read or used all contents.

### 2.2. Properties to specify

A usable evidence set needs to be considered across these properties:

- **Relevance:** supports or refutes a specific investigative question.
- **Provenance:** identifies source, collector, and collection method within known bounds.
- **Integrity:** mechanisms exist to detect changes to collected and handed-off copies.
- **Context and coverage:** knows time range, resources, filters, and missing portions.
- **Reproducibility:** authorized personnel can inspect artifacts and re-run appropriate analysis steps.
- **Handling traceability:** knows who received, copied, transformed, exported, or ended retention.
- **Confidentiality and availability:** only authorized users access it, yet it remains readable and recoverable when needed.

No property is completely replaced by one hash value or a line stating "saved in secure store."

## 3. Starting from risk scenarios and investigative questions

### 3.1. Asking questions before selecting data

A generic requirement like "the system must support investigation" is hard to implement and verify. Tie it to scenarios in the threat model.

| Scenario | Questions to answer | Data that may be needed |
| --- | --- | --- |
| Account compromised | Which credentials or sessions were used, when, with what privileges? | Authentication events, sessions, permission changes, and resource accesses |
| Wrong-organization access | Which scope did the principal belong to, who owned the resource, which point allowed it? | Organization relationships, permission decisions, APIs, workers, and content delivery points |
| Support staff abuse | Were actions within approvals and time limits? | Permission grant records, approvers, scope, and action audits |
| Data modified or deleted | Which changes occurred, under which identity, which copy is trustworthy to restore? | Change history, admin audits, data versions, and related backups |
| Technical identity abused | Which workload ran, what were its config and permissions at that time? | Workload events, deployments, service permissions, and config history |
| Audit disrupted | Which interval lacks data and at which step was it lost? | Source status, queues, ingestion, and data export outcomes |

Collect only within permitted scope and purpose. If expansion is needed, a corresponding decision is required; tool convenience does not grant rights to pull every organization's data.

### 3.2. Recording what may be lost before collection

Some data is short-lived, such as process states, connections, caches, or temporary resources. Other sources have log rotation schedules, query limits, or data export windows. Know these conditions upfront to set availability and collection priority requirements.

No rigid collection order suits every incident. Collecting live state may alter the source; powering off may lose volatile data yet stops harm. Decisions must weigh response goals, impact severity, and authority, while clearly recording actions and evidence impact.

## 4. Specifying data sufficient to link system layers

### 4.1. Initiating identity differs from executing identity

In asynchronous systems, users create tasks while workers use service identities to read data. Recording only the worker identity makes it hard to know who triggered the action and under what business authority.

Event requirements should distinguish initiator, executing identity, requesting organization, resource-owning organization, relevant permission or decision, and correlation identifier. These fields must come from authoritative sources, not merely copying caller-supplied parameters.

An illustrative JSON event:

```json
{
  "event_id": "evt-204",
  "schema_version": 1,
  "source": "report-content-gateway",
  "event_time": "2030-01-01T09:00:05Z",
  "observed_time": "2030-01-01T09:00:08Z",
  "initiator_id": "support-17",
  "effective_principal_id": "svc-report-reader",
  "requesting_tenant_id": "org-A",
  "resource_owner_tenant_id": "org-B",
  "resource_id": "report-82",
  "action": "report.download",
  "authorization_result": "allow",
  "correlation_id": "req-582"
}
```

The event above is a sign needing review because requesting organization differs from owning organization. It does not by itself prove a violation: granted permissions, exact field semantics, content delivery outcomes, and source reliability must be checked.

### 4.2. Sources from platforms or external services

Vendor audits, gateway logs, and application logs may use different identifiers, resolutions, and representations. Store source account, source scope, filters, API or schema version, pagination method, and export timestamp.

Do not assume a success code in a transaction carries the same meaning across every layer. One layer might record request accepted, another start of transfer, and the application business completion. A field-meaning map avoids linking events solely because they share a number or similar label.

## 5. Writing verifiable evidence requirements

### 5.1. An illustrative requirement set

| Identifier | Commitment | Primary verification method |
| --- | --- | --- |
| FE-01 | Sensitive operations must have fields sufficient to link principal, permission, organization, and resource | Generate test action chain and reconcile events across layers |
| FE-02 | Forensic export functions must retain collected content along with source and scope metadata | Export data with pagination, filters, and known gaps |
| FE-03 | Only authorized persons may collect or expand collection scope | Test out-of-scope identities, organizations, and time windows |
| FE-04 | Ingested artifacts must have mechanisms to detect modification and verify post-transfer | Test modified data, altered metadata, and incomplete transferred copies |
| FE-05 | Intake, handoff, and transformation history must be traceable | Reconstruct handling chain from records to artifacts and derived copies |
| FE-06 | Time analysis must preserve raw timestamps and normalization info | Check timezones, skew, resolution, and event ordering |
| FE-07 | Evidence store must restrict read, export, edit, and delete permissions by role | Test permissions, admin action audits, and emergency access |
| FE-08 | Retention periods, legal/deletion holds, and hold release must have basis and authority | Test lifecycle and conflicts between special holds and deletion schedules |
| FE-09 | Analysis results must identify artifacts, tools, and transformations used | Re-run analysis on confirmed working copy |
| FE-10 | Evidence and necessary dependencies must be recoverable per requirements | Drill reading, decrypting, integrity checking, and post-recovery permissions |

Each commitment must be concrete per source, environment, and target. If choosing a target to ingest events into the query store within at most 120 seconds, define start milestone and queryable condition. This is an ingestion limit, not automatically an incident detection limit.

### 5.2. Specifying when sources lack sufficient capability

If a source does not support consistent snapshots or full data retrieval, record limitations and approaches: multiple reconciled exports, progress checkpoints, deduplication IDs, or supplemental sources. Do not report an export as complete if the tool grabbed only the first page or stopped on errors silently.

If lacking capability to answer key investigative questions, record requirement gaps and residual risk. Do not apply a "forensic ready" label merely because a logging option was enabled.

## 6. Lifecycle from source to report

```mermaid
flowchart TD
    A[Data sources and permitted scope] --> B[Logged collection]
    B --> C[Artifact and metadata intake]
    C --> D[Verify and preserve collected copy]
    D --> E[Create working copy]
    E --> F[Analyze and create derived data]
    F --> G[Evidence-linked conclusion]
    D --> H[Manage permissions, retention, and recovery]
    G --> H
    H --> I[Release hold or continue per decision]
```

### 6.1. Collected copies are not always full original state

For running systems, data can change during collection. An API export may be a result set across multiple timestamps rather than an atomic snapshot. Accurately describe that nature in metadata.

Clearly label it "collected copy from source" when unable to affirm it is a complete or immutable copy of the entire source. Do not apply an "original" label in ways misleading readers into thinking all pre-collection state was preserved.

### 6.2. Keeping collected copies and working on traceable copies

After intake, protect collected copies per chosen rules and create working copies for analysis. Each working copy needs links to the source artifact, copy method, and appropriate integrity checks.

If decompressing, transcoding, or parsing into tables, create separate derived objects. Do not overwrite collected source data and lose the ability to re-verify results with other tools.

### 6.3. Tools and operations are also part of context

Record tool names and versions, configs, filters, limits, timestamps, and errors. If commands or parameters contain secrets, do not store secrets in logs; use safe recording methods that still explain the operation and authority used.

If a tool drops fields, alters timestamps, or truncates content, know and record it. A prettier report must not erase traces of what changed from ingested data.

## 7. Integrity, hashes, and provenance

### 7.1. Hashes detect modifications to a defined object

A digest computed from an artifact's bytes can assist copy checks or detecting post-collection changes, if the mechanism and protection of reference values match policy.

Define which object is hashed: exported source file, compressed archive, individual files inside, or derived copy. An archive's hash is not automatically the hash of extracted data. The same business content re-exported in a different order or format can yield different bytes and digests.

During handoffs, the recipient must verify received objects against suitably protected reference values. Sending a file and checking only a hash supplied by the very entity capable of altering the file does not address risks of modifying both file and metadata.

### 7.2. Hashes do not prove the source told the truth

If the source was compromised prior to collection, a perfectly hashed file can still contain fabricated events or missing data. Hashes do not prove who created data, whether data reflects real activity, or whether the collector was authorized.

Combine provenance, collection paths, admin history, access controls, and appropriate reference sources. Signatures or manifest-protection mechanisms can supplement package origin verification, yet still depend on key management and signer trustworthiness.

### 7.3. Manifests and preservation stores

Manifests should link artifact ID, size, policy-defined digests, source, timestamps, collection method, scope, errors, and dependent copies. Manifests must also be protected; do not treat them as harmless data editable freely.

Stores with append-only or immutability mechanisms reduce some modification or deletion paths. Still, inspect configs, retention, admin rights, policy-modification capabilities, and related metadata layers. An "immutable" label alone does not prove the entire chain cannot be tampered with.

An integrity failure must flag the artifact and trigger handling, never silently updating the digest to match new data and continuing as if unchanged.

## 8. Time, ordering, and completeness

### 8.1. Keeping source time and observation time separate

Distinguish event time recorded by the source, time seen by ingestion, export time, and analysis time. They serve different questions.

Converting to UTC provides consistent representation without fixing a wrong clock. If estimating clock skew, keep estimation source info, measurement time, and uncertainty. Do not alter raw artifact timestamps to make events appear aligned.

For example, if skew is defined as source clock minus reference clock, estimated reference time equals source time minus skew. This is a derived value with corresponding error bounds, not absolute truth replacing raw values.

### 8.2. Do not infer order solely from two close timestamps

Two sources with different resolutions or skews may record an order differing from reality. Use correlation IDs, sequence numbers, request-response relationships, or other evidence when available.

If grounds are insufficient to determine order, record a time range or plausible possibilities. Do not conclude causality solely because one event has a timestamp a few milliseconds earlier.

### 8.3. Proving collected scope, not just file counts

An export needs to record query time range, source, filters, pagination method, page count or progress checkpoints, record count, and encountered errors. For sources changing during export, know how late, duplicate, or boundary records are handled.

When events are absent, distinguish:

- No corresponding action occurred within observed scope.
- Source does not log that action type.
- Data rotated out or has not reached the store.
- Filters, permissions, or export tools excluded the data.
- Source or ingestion path may have been affected.

Seeing no evidence is not by itself evidence of no activity. Conclusions must accompany observation capabilities and limitations.

## 9. Chain of custody: control and handling history

### 9.1. Recording accountability at every step

**Chain of custody** is the history linking intake, control, transfer, and handling of an artifact. Exact procedures must suit intended use; in digital systems, include copying, privileged access, and data transformations, not just handing over a physical device.

| Handling event field | Content to record |
| --- | --- |
| Identifier | Artifact, handling event, and related investigation record |
| Acting person or system | Accountable identity, not merely a shared account name |
| Action | Intake, copy, handoff, analyze, export, hold, or delete |
| Timestamp and time source | Execution milestone with necessary context |
| Source and destination | Store, person, or system before and after operation |
| Basis and scope | Purpose, approval, or applied permission |
| Verification | Verified object, result, and errors if any |
| Derivation links | Source copy, newly created copy, tool, and transformation |

Not every read must be an ownership transfer. Distinguish access, copy, responsibility transfer, and derived-copy creation so history reflects what actually occurred.

### 9.2. History also needs protection

If the same person can edit artifacts and erase all handling history without independent trails, auditability weakens. Design must separate permissions and provide suitable recording locations for critical operations.

When correcting wrong record info, preserve previous value, corrected value, reason, and editor. Never silently rewrite history. If a handoff segment lacks sufficient info, record the gap and impact on conclusions rather than backfilling as though recorded originally.

### 9.3. Analysis reproducibility

Reports need to specify which artifacts and versions, tools, queries, filters, and transformations were used. If a result relies on manual operations, record enough steps for others to understand and reasonably verify.

Re-running does not always yield identical bytes if tools add timestamps or non-determinism. Define which results must match, which factors may differ, and why. Do not hide differences affecting conclusions.

## 10. Security, lifecycle, and recovery of evidence stores

### 10.1. Permissions by case, organization, and purpose

System operators do not automatically need to read contents of every artifact. Investigators for one organization also do not automatically gain rights to expand to other organizations. Separate collect, read, analyze, export, store admin, and hold-release permissions when appropriate.

Emergency access needs conditions, expiration, and audits. If sharing outside the team is necessary, check recipients, data scope, and transfer channels; never create public links to bypass access-control hurdles.

### 10.2. Encryption and keys must maintain valid availability

Encryption at rest and in transit must accompany key and identity management. A store holding data without usable keys fails investigative goals. Conversely, keeping keys where anyone can read them defeats protection properties.

Recovery drills need to read artifacts, metadata, and related history, verify integrity, and preserve current permissions. Do not relax permissions merely to make a drill pass or restore old revoked access rights.

### 10.3. Special holds do not mean keeping everything forever

Retention periods must tie to confirmed purposes and obligations. If a deletion suspension decision exists, specify artifacts, scope, decision maker, validity conditions, and termination methods.

Lifecycle tests must verify deletion schedules do not override active holds, while data is not kept indefinitely merely due to an unmanaged status flag. Upon termination, record handling of copies or derived copies within manageable scope.

### 10.4. Redacted copies are derived objects

When creating redacted copies for sharing, keep links to collected copies and redaction rules. Compute separate digests for the new object if process requires. Do not replace collected copies with redacted ones and lose reviewable information.

Redaction capability must be verified across content, metadata, and related container layers. A document appearing redacted in UI might still retain data elsewhere in the format; results must be checked using methods suitable for the artifact type.

## 11. Example: investigating a report accessed outside support scope

### 11.1. Initial questions and scope

Support staff member `support-17` was approved to work with organization A, yet content delivery events relate to organization B's report. The team must determine permissions at that time, access paths, data potentially delivered, and certainty regarding the executing identity.

Initial scope covers approval records, permission history, authentication events, task-creation APIs, workers, content delivery points, and related storage within the authorized time window. Expansion requires decisions and rationale, not automatically pulling all customer data.

### 11.2. Illustrative artifact catalog

| Artifact | Content | Supporting questions | Limitations |
| --- | --- | --- | --- |
| EV-01 | Approval records and edit history | Which organization, actions, and time window were permitted? | Must know whether record reflects state at event time |
| EV-02 | Identity and session events | Which credentials were used? | Does not automatically identify the human controlling the session |
| EV-03 | API and worker audits | Who created tasks, how were data and target org selected? | May miss parts if pipeline disrupted |
| EV-04 | Content delivery and file store events | Which path allowed it, how was data transfer recorded? | Byte counts and statuses need source-specific interpretation |
| EV-05 | Related configs and versions | What were effective permission rules at review time? | Current config does not automatically represent the past |

Each artifact carries collection metadata, scope, integrity info, accountable owner, and protected location. Query failures or unretrieved portions are also recorded.

### 11.3. Linking sources and preserving certainty

The team uses correlation IDs to link requests to tasks and content delivery paths. Timestamps are normalized in working analysis while keeping raw source values. If two sources lack sufficiently reliable clocks, do not force ordering conclusions from tiny differences.

Approval records may prove approved scope was A. Audits may show the system allowed a transaction tied to B. Content delivery sources may record transferring bytes via that transaction. Conclusions must rely on verifying relationships and event semantics, not merely seeing the same username.

An appropriate way to record results:

- Which relationships are confirmed from specific sources and versions.
- What grounds exist regarding content delivery path and resource scope.
- What remains undetermined regarding session controller or subsequent data use.
- How log gaps or affected sources limit conclusions.
- Which further data or checks are needed to distinguish remaining hypotheses.

Reproducing a bug in a test environment helps understand a possible technical path. It does not by itself prove that path was used in a past transaction without corresponding historical evidence.

### 11.4. Results feeding back into requirements

If owning organization cannot be determined from events, update FE-01. If log export drops late-arriving records, update FE-02 with test cases. If store permissions are too broad or data is altered untracked, address FE-04 and FE-07.

Each task needs an assignee, acceptance criteria, and verification evidence. Do not just add a field to a schema and close the gap if event-emitting components do not yet populate that field accurately.

## 12. Verifying requirements with test data and scenarios

### 12.1. A compact verification matrix

| Requirement | Test scenario | What must be proven |
| --- | --- | --- |
| FE-01 | User creates task, worker processes, download point grants or denies | Links accurate principal, organization, resource, and outcome |
| FE-02 | Multi-page source, late arrivals, duplicates, and one failing page | Export and metadata reflect scope, omissions, and errors; do not falsely report complete |
| FE-03 | Out-of-record identity or wrong org requests data collection | Denied, no out-of-scope export created |
| FE-04 | Modify artifact, alter manifest, or drop data post-transfer | Detected accurately and change not silently validated |
| FE-05 | Copy, handoff, create redacted copy, and analyze | History reconstructed and objects linked |
| FE-06 | Sources with differing timezones, skews, or resolutions | Raw copies unchanged, analysis retains normalization method and uncertainty |
| FE-07 | Read, export, delete, and admin by different identities | Permissions properly separated, critical operations audited |
| FE-08 | Deletion schedule meets active hold then properly released | Data follows specified lifecycle and authority |
| FE-10 | Primary store unavailable, recover in permitted environment | Data, metadata, keys, and permissions read and verified |

For FE-09, have an authorized person use the same artifacts and analysis procedure to re-verify results. Differences due to tool versions or configs must be explained and addressed if affecting conclusions.

### 12.2. Evidence conditions of the test run itself

Store requirement versions, test sources, schemas, tools, builds, configurations, inputs, and results. Use controlled test data; do not pull real production data merely to prove a permission branch or pagination.

A unit test for a digest function does not prove exports are complete or stores cannot be tampered with. Pick the right layer: component tests, integration tests, config reviews, drills, and record checks per commitment.

If checking only one source among many mandatory sources, the conclusion must be partial. Keep not run, blocked, failed, and passed-in-scope separate rather than merging into one complete status.

## 13. Common mistakes in specifying and interpreting evidence

| Symptom | Problem | Fix |
| --- | --- | --- |
| Having logs is enough to investigate | May lack principal, org, timing, or processing path | Start from questions and fields needed to answer |
| Hash matches so source data is definitely right | Only proves byte relationship to reference under certain conditions | Assess source, collection method, and corroborating evidence |
| Saving only screenshots | Can lose raw data, filters, and metadata | Keep suitable exports with context; screenshots supplement when needed |
| Exporting one file means got everything | May miss pages, time windows, or late records | Record progress checkpoints, errors, and coverage evaluation |
| Converting to UTC means clocks are right | Timezone is not clock skew | Keep source time, normalization, and uncertainty separately |
| Account name equals actual human actor | May be hijacked session or shared identity | Separate credentials, technical identities, and human attribution |
| Editing source data for easier analysis | Loses ability to re-verify collected copy | Create derived copies and log transformations |
| Same person edits artifacts and deletes history | No reliable change-control basis | Separate permissions and protect history properly |
| No events means no activity | Recording, collection, or export may be missing | State observability capabilities and omissions |
| Collecting everything and keeping indefinitely | Expands risk and exceeds purpose or authority | Bound scope, permissions, and lifecycle with decisions |
| Redacted copy replaces collected copy | Loses info or reconciliation ability | Manage redacted copies as derived objects |
| Encrypted store without key recovery | Evidence may be unreadable when needed | Drill data, keys, metadata, and permissions together |

## 14. Practice and handoff criteria

### 14.1. Requirements design exercise

A multi-organization system has an API, queue, worker, and file store. A user reports downloading data after permissions were revoked. Application logs keep the requester; file store logs keep only the service identity; the two sources have differing timestamps. The log export function uses pagination and may return new data during export.

Perform the following:

1. Write questions to answer and define initial collection scope.
2. Distinguish source data, collected copies, metadata, working copies, and conclusions.
3. Specify fields linking requester, worker, organization, resource, and content delivery path.
4. Write data export requirements handling pagination, late records, mid-export errors, and signs of missing data.
5. Design integrity records and handoff history, clearly stating what hashes cannot prove.
6. Record how source timestamps, normalization, and uncertain ordering are handled.
7. Design read, export, special hold, hold release, and recovery permissions for the evidence store.
8. Draft a grounded conclusion alongside a list of items that cannot yet be determined.
9. Choose verification methods for each requirement and test data to prepare.

There is insufficient basis to conclude a specific individual read all data merely from one service success code. Work must preserve the accurate relationship between observed facts, valid inferences, and items lacking evidence.

### 14.2. Handoff checkpoints

- Investigative questions, purpose, scope, and authority are defined.
- Needed sources along with volatility or query limits are recorded.
- Events suffice to connect principal, technical identity, organization, resource, and action.
- Collected copies have source, scope, method, timestamp, and error metadata.
- Integrity mechanisms have clear target objects and protected reference values.
- Intake, handoff, access, and transformation history are auditable.
- Raw timestamps, normalization methods, and uncertainty levels are kept separate.
- Working copies, redacted copies, and derived data link back to source artifacts.
- Permissions, encryption, keys, retention, and recovery meet chosen targets.
- Conclusions distinguish facts, hypotheses, gaps, and attribution limits.
- Requirements link to tests, drills, evidence, and accountable owners.

Strong investigative capability starts with data requirements and controls designed before an incident. Useful evidence is evidence whose provenance can be explained, whose handling can be audited, and which supports a properly scoped conclusion while being protected against alteration, loss, and misuse.
