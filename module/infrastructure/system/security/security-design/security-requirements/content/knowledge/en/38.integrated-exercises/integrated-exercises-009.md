# Integrated Practice: Designing an Audit Logging Policy

## 1. Objectives and Deliverables

An **audit logging policy** is the set of rules defining which actions must be recorded, which data may appear in events, durability and queryability, access permissions, lifecycle, and handling when recording fails.

Audit is not merely adding a log statement. The policy must help answer who requested, which identity executed, which resource scope was involved, what the system decided, which side effects truly completed, and the confidence level of the evidence.

This practice exercise requires creating:

1. Scope, purposes, assets, and investigative questions to support.
2. Catalog of mandatory events with semantics, sources, and trigger conditions.
3. Versioned schema, event examples, and sensitive-data rules.
4. Commitments for durable writes, event delivery, querying, and gap detection.
5. Permissions for reading, searching, exporting, administering, and ending retention.
6. Policies for retention, legal/special holds, deletion, and recovery.
7. Measurable requirements, acceptance criteria, and traceability to test evidence.

Learners should write an initial draft before comparing with the samples. Durations, capacities, and identifiers in the exercise are practice assumptions, not compliance mandates or universal security settings.

A good policy never claims it can record every detail under every failure. It states guarantees under a defined failure model, protective behavior when recording fails, and gaps that must remain transparent.

## 2. Problem Statement and Finalized Decisions

### 2.1. Business Context

The learning platform serves multiple organizations. Users log in, admins change roles, support staff receive temporary permissions, and authorized users request learner report exports.

The API creates jobs; the worker reads data and creates files; the download gateway serves content. Each job and report belongs to exactly one organization. One person may have permissions in A while lacking permissions in B.

The system comprises a business store, audit ingestion channel, search store, long-term archive store, and recovery process. Components have dedicated technical identities. Learner data, session credentials, permissions, metadata, and audit events are all assets requiring protection.

### 2.2. Audit Usage Purposes

| Purpose | Questions the policy must support |
| --- | --- |
| Access investigation | Which identity requested or received data, via which path, under which permissions? |
| Privilege management | Who granted, altered, or revoked permissions; what were scope, approver, and duration? |
| Response verification | Was an isolation command acknowledged or enforced at which points? |
| Background-job analysis | How does the initiator link to the worker, file, and content deliveries? |
| Gap detection | Which source stopped emitting, which events went undelivered or unindexed? |
| Auditing the audit itself | Who read, exported, modified policy, or deleted audit data? |

Diagnostic logs help debug errors, while metrics and traces observe performance. They do not automatically replace audit unless they satisfy the policy's semantics, durability, permissions, and lifecycle.

### 2.3. Sample Policy Profile

| Attribute | Decision used in the exercise |
| --- | --- |
| Mandatory events | No sampling or silently dropping events in the mandatory catalog |
| Permission changes in business store | Effects and outbox audit records must be written atomically within the supported transaction |
| Report content delivery | Durably record the release-allow decision before sending the first protected content byte |
| Target search latency | Maximum 120 seconds from the durable-write milestone defined for each source |
| Standard retention | 180 days from durable ingestion at the audit domain, unless a special hold decision applies |
| Storage tiering | First 30 days directly searchable; remaining retention stored in an appropriate tier |
| Archive search restoration | Maximum 4 hours from receiving a valid request until the requested scope is searchable |
| Access permissions | By role, investigation case, and organization scope, with audited actions |
| Special holds | With authority, scope, justification, owner, and termination condition |

The 120-second latency is a commitment to design and verify within finalized operational scope. When an incident causes an exceedance, record and handle the violation; do not assume a target becomes an unconditional guarantee against all outages.

30-day direct search and 180-day retention are two distinct limits. Do not delete data on day 30 merely because it leaves the hot search tier. Nor retain all data indefinitely because one investigation case remains open.

## 3. Scoping Events from Risks

### 3.1. Linking Risks to Evidence Needs

| Risk | Data needed | Sources to inspect |
| --- | --- | --- |
| R-AUD-01: cross-org access | Principal, requested org, owning org, resource, and permission outcome | API, worker, download gateway |
| R-AUD-02: support abuse | Grant, issuer and approver, scope, duration, active user | Permission source and enforcement points |
| R-AUD-03: job unattributable to initiator | Request linkage, job, technical identity, and outcome | API, queue, worker |
| R-AUD-04: false isolation completion report | Command, recording source, per-point effect, and errors | Session, permission services, and content-delivery points |
| R-AUD-05: trail tampering or deletion | Admin permissions, policy versions, action history | Audit domain and appropriate independent admin trail |
| R-AUD-06: logs leak data | Event fields, error contents, search and export permissions | Emitters, receiver, stores, and display tools |
| R-AUD-07: blind spots go unnoticed | Watermarks, latency, gaps, and ingestion errors | Outbox, pipeline, search store |
| R-AUD-08: evidence unreadable when needed | Data, schemas, keys, configs, and recovery rights | Long-term store and recovery procedures |

You need not log full report content to know which report was served. You need not store tokens to correlate a session when a non-login reference identifier exists.

### 3.2. Explicitly State Out-of-Commitment Scope

The policy must identify environments, components, and data in scope. A vendor retaining one log type for only a short window is a dependency to resolve, not grounds to treat that source as compliant.

If an older API lacks events, document the gap and remediation action. If test environments are excluded from a commitment, establish rationale and controls so real data or real permissions never enter them against policy.

## 4. Event Catalog and Semantics

### 4.1. Name Events After What Was Observed

| Event group | Trigger condition | Semantics and specific fields |
| --- | --- | --- |
| identity.authentication.succeeded / failed | Authentication outcome at an in-scope source | Permitted method or level, verification source; store no secret credentials |
| session.terminated | Session termination recorded at source | Reference session, reason, commanding principal; does not by itself prove effect everywhere |
| authorization.decided | Sensitive-catalog permission decision occurred | Action, resource, allow/deny outcome, and policy version |
| role.change.committed | Role-change transaction and outbox succeeded | Target principal, before/after role scope per allowed-log catalog |
| support.grant.requested / approved / revoked | Grant request or change occurred | Requester, grantee, approver, action, scope, and duration |
| export.request.accepted | Job created per contract | Initiator, organization, referenced data scope, and job |
| export.processing.started / completed / failed | Worker transitions state accordingly | Executing identity, attempt, job, and result reference or classified error reason |
| report.release.authorized | Allow-delivery decision durably recorded | Principal, report, object or version, and release attempt |
| report.delivery.observed | Download gateway logs observable transfer result | Completion level, server-defined byte count, known error, and release linkage |
| response.action.requested / observed | Incident action command or per-point check result | Scope, commander, enforcement point, and effective status |
| audit.accessed / exported | Policy-governed read or export occurred | Reader, case, safe query/export scope, and outcome |
| audit.policy.changed / retention.action | Config change, hold decision, or lifecycle action | Version, authority, scope, and outcome |

This catalog is a framework for the exercise. Submissions must state exactly which actions must emit `authorization.decided`, avoiding wording that lets implementers log only convenient branches.

Denied decisions still require catalog events. When the system cannot record them, it must still deny unauthorized actions while signaling lost observability via the designed path; never fail open to avoid missing logs.

### 4.2. Decisions Do Not Mean Side Effects Completed

`report.release.authorized` indicates the system permitted one content delivery; it does not prove the recipient received the whole file. `report.delivery.observed` describes only what the download gateway observed; server-reported byte counts do not prove a person read or used the data.

`role.change.committed` must bind to an actually succeeded transaction. Never emit it before a change that could roll back and let reports treat permissions as changed. If pre-commit intent events are needed, use distinct names and semantics.

Similarly, `session.terminated` at the source and per-point isolation verification are distinct events. Do not treat a successfully sent command as proof every cache or download path stopped serving data.

### 4.3. Severity, Action, and Outcome Are Distinct Attributes

A deny event may be normal behavior or an investigative signal; a success event can also be critical. Do not hardcode every failure as highest severity and every success as low.

Keep `event_type`, `decision`, `operation_outcome`, and `severity` under clear schemas. If a field does not apply to an event type, define how it is omitted or uses controlled values; avoid free-form wording hard to query.

## 5. Versioned Event Schema

### 5.1. Example Content-Delivery Decision

```json
{
  "schema_version": 1,
  "event_id": "ev-204",
  "event_type": "report.release.authorized",
  "event_time": "2030-01-01T09:00:05.120Z",
  "source": "report-gateway",
  "source_instance": "gateway-2",
  "initiator_id": "user-17",
  "effective_principal_id": "svc-report-reader",
  "session_reference": "session-display-82",
  "requesting_tenant_id": "org-A",
  "resource_owner_tenant_id": "org-A",
  "resource_type": "report",
  "resource_id": "report-51",
  "resource_version": "version-3",
  "action": "report.download",
  "decision": "allow",
  "reason_code": "EXPORT_POLICY_SATISFIED",
  "policy_version": "authorization-12",
  "correlation_id": "req-582",
  "release_attempt_id": "release-9"
}
```

This is test data. `session_reference` must be an unprivileged identifier, not the session token browsers use to authenticate. User, organization, and resource IDs may still be sensitive data requiring appropriate read permissions.

The ingestion channel adds its own metadata such as receipt time, verified source, schema validation result, and storage location. Do not let senders spoof receiver metadata fields to make them look independently verified.

### 5.2. Fields Requiring Definition

| Field or group | Rules to document |
| --- | --- |
| event_id | Unique ID per chosen mechanism; delivery retries of the same event keep the same ID |
| event_type, schema_version | Catalog, meaning, required fields, and version handling |
| event_time | Source timestamp; known time source, timezone, and resolution |
| received_at, indexed_at | Recorded by ingestion or search layer; do not overwrite source time |
| initiator_id | Business-initiating principal when established; not inferred from worker identity |
| effective_principal_id | Technical executing identity, distinct from business permissions |
| Tenant fields | Specify which come from authoritative sources versus proposed caller inputs |
| resource_id, resource_version | Actual resource decided or acted upon |
| decision, reason_code | Controlled values; never embed full input data inside reasons |
| correlation_id | Links flows; creates no permissions and does not by itself prove causality |
| attempt_id | Distinguishes business/execution attempts from redelivery counts of one event |
| policy_version | Version of evaluated rules, when determinable by the source |

When a principal is unverified during a failed authentication, do not assign a caller-claimed account ID as a confirmed identity. If keeping that input is needed, use a clearly named field with appropriate data limits.

### 5.3. Data Constraints and Schema Evolution

Define lengths, types, value sets, and size limits for every field. User-controlled data must have provenance markers, validation, and safe presentation. Structured JSON avoids certain ambiguities but does not make values automatically safe in UIs or exports.

New schemas require backward-read capability for old data, compatibility tests, and rollout milestones. If a new field is needed for investigations yet an older emitter lacks it, report partial coverage; do not assume a new parser reconstructs past data.

Schema-invalid events must not silently vanish. Require a rejection sink or controlled quarantine, alerts, and fix/replay policies; that sink may also hold sensitive data and needs its own lifecycle.

## 6. Durability and Consistency with Business Effects

### 6.1. Event Delivery Model

```mermaid
flowchart LR
    P1["Permission-change API"] -->|atomic transaction| D1[("Business data and outbox")]
    D1 --> R["Event relay process"]
    P2["Content-delivery gateway"] -->|write before sending content| Q[("Durable audit channel")]
    R --> Q
    Q --> C["Validate, ingest, and index"]
    C --> S[("Search store")]
    C --> A[("Policy-compliant archive store")]
```

An outbox is a pending-delivery event record inside the same durable transaction as business changes per store capabilities. It prevents situations where permissions changed yet the matching event was never written. It does not prove delivery to the search store or existence of an independent copy from the source store.

### 6.2. Permission Changes in Transactions

For role or grant changes in the exercise:

1. Verify required permission and data conditions.
2. In the appropriate transaction, apply changes and insert the outcome event into the outbox.
3. Confirm success only when the transaction commits under the durability contract.
4. If both effect and event cannot be kept, roll back per transaction semantics.
5. Relay events to the audit domain with retry and progress tracking.

Do not wait on a separate write to a remote audit store and assume two stores became atomic. If a design writes to two stores without a matching consistency protocol, analyze failure windows and make appropriate commitments.

The 120-second latency clock for this source starts at the durable transaction commit, not when the relay process finally happens to run.

### 6.3. Content Reads and Delivery Lack Similar Rollbacks

At the download gateway, durably write `report.release.authorized` per contract before sending the first protected content byte. If writing fails within the specified timeout, do not begin sending content.

Then record observed transfer outcomes within realistic visibility. The process may crash after sending partial bytes yet before writing the outcome event. That case must record an unknown or incomplete outcome, never defaulting to "nothing transferred".

Data that has left the system cannot be rolled back like an internal database transaction. Policy must reflect this limit instead of promising a guaranteed completion record for every transfer under every failure.

### 6.4. Defining Durable Writes and Failure Models

Design dossiers must define what durable acknowledgment means: location, storage mechanism, replication, and protected failure classes. For example, a design might promise survival if one processing node dies in a chosen domain, yet not cover loss of an entire deployment region.

Writing to an in-memory buffer or merely calling a send function does not satisfy durability commitments. Also avoid words like "zero loss possible" without stating the failure model and dependencies.

Application-account permissions on outbox, audit store, and admin history must be restricted. If one principal can alter both data and all related trails, atomic writes alone do not mitigate active trail tampering.

## 7. Delivery, Ordering, and Gap Detection

### 7.1. Accept Duplicate Delivery; Do Not Assume Exactly-Once

Designs may deliver at-least-once under chosen conditions: the same event resent after lost acknowledgments. Preserve `event_id` across those retries, while new business attempts receive their own corresponding IDs.

Stores or indexing layers must deduplicate appropriately so an event delivered twice does not become two business actions. Do not use raw record counts as download counts or role-change counts without accounting for this.

If the same ID arrives with different content, do not silently overwrite. Handle the conflict, preserve evidence, and alert to identify faulty data sources or implementations.

Event deduplication does not make business logic idempotent. A job executed twice may require two real observations; policy must distinguish duplicate telemetry delivery from duplicate business effects.

### 7.2. Ordering and Time

Keep `event_time`, `received_at`, and `indexed_at` distinct. Late-arriving events must not have their source timestamps altered to look recent. Normalizing to UTC keeps representations consistent without fixing a wrong clock.

When measuring latency, know time sources and skew bounds sufficiently to evaluate. Do not take two uncontrolled clocks and interpret differences as precise measurements.

Correlation IDs link flows without proving sequence or causality. Source sequence numbers, state versions, or parent–child links may be needed. If source restarts reset sequence domains, record generation IDs or matching rules.

Do not force two closely spaced events from two sources into a definite order when clock uncertainty exceeds their separation.

### 7.3. Slow Delivery, Silent Sources, and Rejected Data

Track backlog counts, oldest record age, progress watermarks, relay errors, schema errors, store write health, and indexing lag. Alert thresholds must allow intervention before violating targets or exhausting capacity.

To test end-to-end pipelines, emit clearly identifiable test events and confirm searchability. A process heartbeat alone does not prove mandatory application events travel the full path.

Sequence numbers help detect gaps within a defined domain, yet do not prove a source emitted every required event. Reconcile against transactions, outboxes, or grounded test behaviors.

When gaps are detected, record source, known time window, confidence level, recovery steps, and owner. Never backfill speculative data as though it were original events.

### 7.4. When Channels Fill Up or Fail Prolongedly

Never silently sample mandatory events. Designs need capacity limits, rate controls, backpressure, and behavior when writes cannot be guaranteed.

In this exercise:

- Permission changes failing atomic event writes do not confirm success.
- Content delivery failing durable allow-event writes does not begin sending content.
- Unauthorized requests remain denied even when recording denial events fails.
- Recording failures must signal through an appropriately independent operational path.
- Lost audit must not cause infinite retries or uncontrolled load.

Error events should not create unbounded logging loops. Define aggregation for repeated operational signals if needed, without calling that aggregation retention of dropped mandatory business events.

## 8. Data Protection and Integrity

### 8.1. Allow Needed Fields; Exclude Secrets at the Source

Allowed field catalogs must be controlled per event type. Prefer internal IDs and reason codes over copying full requests, responses, report contents, or data-bearing stack traces into audit.

Never log passwords, authentication tokens, access-capable session credentials, secret keys, or secret-bearing content URLs. Encrypting the audit store does not make those items permissible to log.

Names, contact addresses, IPs, and device signals also need appropriate purpose, scope, and retention if kept. Pseudonymized IDs can still link to a person; do not treat them as unprotected data.

### 8.2. Caller Data Must Not Spoof Trusted Metadata

If accepting external correlation IDs, validate format and length while distinguishing them from server-issued IDs. Never let caller-submitted fields overwrite verified identities, owning organizations, or ingestion sources.

Denial reasons and error messages should use controlled codes. Free-text content must be bounded and safely handled where displayed or exported. Control characters, newlines, and data interpretable by target tools require appropriate test cases.

If masking or transforming data at the receiver, know what was lost and why. Do not mask a secret in the UI while letting raw copies flow into widely readable sinks.

### 8.3. Integrity and Accountability

Verify emitters, restrict write permissions, protect admin history, and control edits or deletions. Integrity checks, manifests, or append-only/WORM storage may apply per chosen design and threat model.

A digest detects changes in a byte sequence relative to a reference value when that reference is properly protected. It does not prove the source was uncompromised before creating the event, or that all actions were logged.

Signatures or event-chaining mechanisms also depend on keys, permissions, and state. Never write "non-repudiation" as an absolute property solely due to hashing. Policy must specify how far the system supports attribution and which parts need corroborating sources.

### 8.4. Evidence Collection During Incidents

When exporting data for investigations, preserve artifacts, sources, query scopes, timestamps, tools, operators, and limits or errors. Derived data, such as redacted views or normalized tables, must link back to collected originals.

Never alter collected originals to make timestamps appear aligned. When normalizing, retain rules and uncertainty bounds. Absence of events must be interpreted alongside source coverage, never as automatic proof no action occurred.

## 9. Access Permissions and Lifecycle

### 9.1. Sample Permission Matrix

| Role | Permitted actions | Restrictions |
| --- | --- | --- |
| Event-emitting service | Send event types granted to that source | Cannot read, alter, or delete the whole store |
| Ingestion service | Validate, persist, and return functional status | Holds no business permission to export learner reports |
| Pipeline operator | View status, errors, capacity, and needed metadata | Does not inherently read all event contents |
| Investigator | Search and read per granted case and scope | Cannot expand to unauthorized orgs or timeframes |
| Evidence exporter | Create exports under separate permission if granted | Records purpose, scope, destination, and outcome |
| Lifecycle manager | Execute holds or deletions per decision | Cannot alter rationale or delete admin history |
| Policy approver | Approve changes within authority | Approval label does not replace enforcement evidence |

One person may hold multiple roles, yet combined permissions and risks require assessment. Reading one's own organization's audit does not grant viewing another organization's identity or action on a denied cross-org attempt.

Auditing reads or exports should not create infinite recursive loops. Policy chooses which access actions require logging and how layers record them; do not require every ingestion insert to emit another unbounded same-type event.

### 9.2. Retention Periods and Tiering

In the exercise profile, standard retention anchors at system-managed durable ingestion in the audit domain, not caller-asserted timestamps. Retain source timestamps separately for investigation.

At day 30, data may leave the hot search tier yet must remain discoverable and restorable for search within the 4-hour target for validly requested scopes. Manifests or catalogs must link to corresponding storage objects and schemas.

The 180-day mark ends standard retention and triggers retention-end processing. The exercise chooses cleanup across active search and storage copies within at most the next 24 hours unless a valid hold applies. Thus, 180 days must not be misdescribed as a promise every byte everywhere vanishes instantly at that mark.

Recovery backups require their own policy regarding retaining expired data, read permissions, and re-applying deletion decisions on restore. If those bounds remain undefined, note backup lifecycle as incomplete; do not claim deletion across all backups.

### 9.3. Special Holds and Retention Termination

Special hold decisions require an ID, justification, authority, scope, start date, owner, and termination condition. Deletion mechanisms must check hold status with sufficient consistency to avoid deleting right as a hold takes effect.

When releasing a hold, re-evaluate standard retention. Do not default to extending another 180 days just because a hold was lifted. If retention has already passed, apply retention-end behavior per policy.

Decision changes, deletions, and inability to delete full scope must be logged. Never create an ownerless permanent hold flag.

### 9.4. Values That Must Be Confirmed in Real Projects

The 180-day, 30-day, 24-hour, and 4-hour figures are exercise data. Accountable owners must confirm purposes, investigative needs, costs, obligations, and vendor constraints before adopting them for a product.

Do not apply one blanket legal or contractual duration to every event type. Nor shorten retention just because current storage is running low without a decision and impact assessment.

## 10. Investigation, Search, and Recovery

### 10.1. Business Queries to Support

The submission must show how authorized roles answer:

- Which user or grant requested and downloaded a report?
- By whom, under which scope and policy version were permissions granted or revoked?
- Which worker processed it, were there retries, and under which version was output published?
- Which content deliveries were allowed, what did transfer observation show, and what remains unknown?
- When did a source stop emitting or data become unsearchable?
- Who read, exported, or altered retention policy for related events?

Queries must enforce organization boundaries and case permissions, even when filtering by a correlation ID spanning multiple organizations' events. Aggregations or result counts must also not leak out-of-scope data.

### 10.2. Restoring Evidence Readability

Drills require data, catalogs, schemas, configurations, keys, and necessary identities. Restoring objects that cannot be decrypted or parsed fails search objectives.

After recovery, re-apply current permissions, holds, and deletions rather than restoring old read rights as if still valid. A backup predating someone's permission revocation must not grant them renewed access.

Measure the 4-hour archive-restoration target from receipt of a valid request until authorized users can query the required scope. That limit is not a full-platform recovery target or a regional-outage target.

### 10.3. Reporting Coverage and Uncertainty

If a source stopped emitting during an interval, tools should inform investigators when reliable gap data exists. Never present an empty result set as conclusive proof no actions occurred.

Source timestamps, transfer observations, and identity links all carry limits. Reports must distinguish observed facts, inferences, and items requiring verification. Using a token or session does not prove which human actually controlled it.

## 11. Translating Policy into Measurable Requirements

| Requirement | Commitment | Verification method |
| --- | --- | --- |
| AL-01 | Actions in mandatory catalog produce exact event types and schema-compliant fields | Generate valid, denied, and failed action chains across API, worker, download gateway |
| AL-02 | Source metadata, principal, and scope cannot be spoofed by caller-supplied values | Test forged fields, unauthorized emitters, and reconcile system relations |
| AL-03 | Permission changes and outbox events share designed atomic transaction semantics | Inject faults before, during, after commit; inspect both data and events |
| AL-04 | Do not send protected content before required durable audit confirmation | Test timeouts, write-channel errors, process kills; observe first bytes |
| AL-05 | Event redelivery does not inflate action counts; same-ID conflicts are not silently overwritten | Duplicate sends, lost acks, and same ID with different content |
| AL-06 | Search latency at most 120 seconds per source milestone and finalized conditions; violations detected | Measure from commit or durable ack per source type, under load and errors |
| AL-07 | No secrets or prohibited contents in events, errors, or rejection sinks | Identifiable canary data; inspect storage tiers, UIs, and exports |
| AL-08 | Read, export, admin, and delete permissions stay scoped with proper trails | Test roles, cases, organizations, and emergency paths |
| AL-09 | Retention, tiering, retention-end, and deletion meet milestones and authoritative decisions | Clock control, concurrent hold vs. delete, and inspect in-scope copies |
| AL-10 | Recovered evidence, metadata, and permissions meet search targets within scope | Drill long-term archive, keys, schemas, and old permission states |

Each row must expand into full records with risk sources, scope, owners, parameters, and failure behavior. Do not use a "log everything" line as the criterion for all ten requirements.

### 11.1. Example Criteria for AL-03

```text
Given:
  - Admin has permission to change member roles in organization A.
  - Change and outbox event are designed inside the same transaction.

When:
  - Controlled faults are injected before and after commit.

Then:
  - No committed success state lacks the matching outbox event.
  - No commit-outcome event is published as succeeded for rolled-back transactions.
  - Relay retries produce no duplicate fake role-change action.
  - Indeterminate responses from lost connections are resolved via operation ID
    and contracted status queries, never assumed definitely failed.
```

This case verifies the design's exact semantics. It does not prove source store and audit store cannot both be altered unlawfully by a super-privileged admin; AL-08 and integrity assessments cover that part.

### 11.2. Bidirectional Traceability

```text
R-AUD-03: unable to attribute job to initiator
  -> Identity and correlation policy
  -> AL-01, AL-02, AL-05
  -> API, queue, worker, download gateway, and receiver
  -> Create, retry, download, and denial cases
  -> Schema, event, version, and scope evidence
```

From an event, find which commitments it satisfies; from a requirement, know which sources remain missing. The number of log-enabled sources does not substitute for action- and semantic-level coverage.

## 12. Required Test Cases and Drills

| Case | Scenario | What to observe |
| --- | --- | --- |
| TC-AL-01 | Valid user creates job and downloads report | Accurate chain of identity, organization, resource, decision, and outcome observation |
| TC-AL-02 | User A references real resource of B | Denied without content leakage; event grants A no cross-audit read access |
| TC-AL-03 | Worker retries after lost response | Preserves distinction between event redelivery and genuinely new business attempts |
| TC-AL-04 | Role-change transaction rolls back | No false commit events; business state and outbox stay consistent |
| TC-AL-05 | No durable ack received prior to download | Sends no content; records accurately show unknown or failed state |
| TC-AL-06 | Process stops after sending partial data | Does not report definitely untransferred; links allow decision and partial observation |
| TC-AL-07 | Late, duplicate, schema-invalid, or gapped events | Not silently dropped; watermarks, errors, and coverage status reflect gaps |
| TC-AL-08 | Inputs contain canary tokens, newlines, or control chars | No secret exposure, metadata spoofing, or forged records/displays |
| TC-AL-09 | Operators, investigators, and exporters have differing rights | Stays in scope, no self-expansion, admin actions audited |
| TC-AL-10 | Hitting day 30, day 180, and cleanup deadline | Tiering and retention-end match semantics; no premature deletion or baseless retention |
| TC-AL-11 | Active hold when deletion schedule runs | Not deleted against decision; lifting hold does not extend infinitely |
| TC-AL-12 | Restoring long-term archive after losing search tier | Readable data, intact integrity, schemas and current permissions work |

### 12.1. Evidence to Retain

Record policy version, event catalog, schema, build, configuration, environment, test data, load or fault conditions, and results. Use identifiable test data rather than placing real secrets in reports to prove detection capability.

For deadlines, use controllable clocks for logic and verify real timestamps in integration at relevant points. For end-to-end latency, measure skew and justify load, capacity, and dependency timings the design is built to support.

Distinguish passed, failed, not run, blocked, and partially met. One clean sample event does not prove every source, error branch, and lifecycle stage works.

### 12.2. Re-Review Triggers

Update upon new actions, new APIs, different download paths, or changes to schemas, permission sources, outbox mechanisms, audit stores, keys, or retention policies. Incidents and drill results invalidating assumptions must also feed back into requirements.

Old evidence remains valid only where appropriate impact assessment supports it. Never keep statuses green after changing configurations or admin permissions that affect conclusions.

## 13. Self-Evaluation and Common Mistakes

### 13.1. Illustrative Rubric

| Criterion group | Max points | Signs of a strong submission |
| --- | --- | --- |
| Purpose and scope | 15 | Clear investigative questions, assets, sources, and gaps |
| Events and schema | 25 | Consistent semantics, complete identities, minimal data, versioned |
| Durability, delivery, errors | 25 | Separates commit, decisions, transfers, retries, and gaps |
| Permissions and lifecycle | 20 | Scope, holds, deletion, integrity, keys, and recovery |
| Verification, traceability | 15 | Test cases, evidence, and conclusion limits |

Total points do not override core requirements. A policy logging many fields yet storing replayable session tokens, or reporting changes succeeded while missing mandatory events, still needs fixing before concluding compliance.

### 13.2. Mistakes to Avoid

| Symptom | Problem | How to fix |
| --- | --- | --- |
| Logging full requests and responses | Risks exposing secrets and out-of-purpose data | Per-event allowlist of permitted fields |
| Logging action and user only | Unclear resource, organization, technical ID, and outcome | Schema with clear semantics and sources per field |
| Calling send function means durable | Data may sit in memory or be unacknowledged | Define acknowledgment points and failure models |
| Change permissions first, try logging later | Creates windows losing outcome trails | Transactional outbox or suitable consistency mechanism |
| Logging success before rollbackable change | Events fail to reflect actual effects | Separate intent from outcome; bind to commit |
| Authorized means download finished | Exceeds observable reality | Separate release decision from transfer observation |
| Redelivery generates new event IDs | Inflates action counts | Keep ID per event; separate business attempts |
| Hashed so non-repudiable | Ignores origin, keys, and history-edit rights | Evaluate the entire evidence chain |
| Error logs sent only into broken sink | Loss of observability goes unnoticed | Design appropriate fallback signals |
| 180 days means bytes vanish on the dot | Ignores cleanup, backups, and special holds | Define milestones, completion behavior, and per-store scope |
| Restoring old permissions too | Can reopen data to revoked users | Reconcile current permissions and lifecycle decisions |
| No events means no access | Source or pipeline may have dropped data | Report coverage and unknowns |

## 14. Practice Steps and Handover Conditions

### 14.1. Steps to Execute Yourself

1. Select scope and investigative questions for exports and permission management.
2. Catalog mandatory events, denied actions, and emitters.
3. Distinguish intent, decision, commit, and effect observation.
4. Write schemas, authoritative sources, prohibited fields, and data limits.
5. Select durable write points per action type and define failure models.
6. Specify redelivery, deduplication, conflicts, ordering, and latency.
7. Build permission matrices for reading, exporting, administering, holding, and deleting.
8. Pick lifecycles and document backups or obligations requiring confirmation.
9. Write measurable requirements, criteria, and fault tests capable of distinguishing pass from fail.
10. Drill a sequence involving permission changes, background jobs, partial downloads, slow sources, and recovery.
11. Report verified scope, gaps, owners, and residual risks.

The exercise does not require enabling collection on live systems or accessing customer data. If doing separate hands-on implementation, use permitted data, identities, and environments, then evaluate against finalized policies.

### 14.2. Handover Checkpoints

- Usage purposes and mandatory sources are clearly documented.
- Initiating identity, technical identity, organization, and resources are distinguished.
- Events do not report outcomes beyond what sources actually observe.
- Business changes and audit durability share consistent semantics.
- Content delivery has appropriate pre-write conditions without promising rollbacks of sent data.
- Redelivery, deduplication, conflicts, and gap detection exist.
- Timestamps and latency use accurate anchors while keeping uncertainty bounds.
- Secrets and out-of-purpose data do not enter logs or rejection sinks.
- Audit access and admin rights are verified within scope.
- Retention, tiering, deletion, backups, and holds have clear owners.
- Evidence data, schemas, keys, and current permissions are recoverable.
- Requirements, tests, and evidence carry versions and conclusion limits.

A usable audit logging policy helps an organization understand and verify security decisions without creating extra data-exposure paths or misleading evidence. Policy quality lies in consistency across actions, records, permissions, and lifecycles, plus the ability to prove those commitments even under failure conditions.
