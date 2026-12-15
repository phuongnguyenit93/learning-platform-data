# Log and Audit Assets

## 1. Why Are Logs and Audits Assets Needing Protection?

Logs help explain what the system observed or performed. Audit trails help trace critical actions: who changed permissions, who exported data, which decisions were applied, and what outcomes occurred.

This information supports operations, incident detection, investigation, and reconciliation. At the same time, it may contain user IDs, organization relationships, resource names, infrastructure details, or sensitive data logged by mistake. When altered, deleted, or stopped from collection, they can cause teams to misread incidents or lose traceability grounds.

Therefore, **log and audit assets** encompass both event records and the components and configurations determining how events are generated, transmitted, stored, queried, retained, and restored.

Examples:

- Sign-in, data access, and privilege-change events.
- Records awaiting forwarding, queues, and event collectors.
- Primary raw stores, search indexes, and long-term archives.
- Policies for data filtering, access control, retention, and deletion.
- Reports, alerts, and investigation exports.

Proper classification turns "have logs" into concrete, measurable, and verifiable security requirements.

After this lesson, learners can inventory log and audit assets, assess impact across confidentiality, integrity, and availability, and link them to requirements for authentication, authorization, data, logging, and recovery.

## 2. Distinguishing Log, Audit Trail, and Audit Activity

### 2.1. Logs Are Records of Events or Activities

Logs can serve multiple purposes:

- Error and performance diagnosis.
- Operational monitoring.
- Detecting anomalous behavior.
- Tracing changes and access.
- State reconciliation across components.

A log line saying "processing succeeded" lacking subject, resource, and correlation ID may be useful for diagnostics yet insufficient for auditing.

### 2.2. Audit Trail Is a Traceability Record

An **audit trail** is a set of records designed to reconstruct actions or changes within a defined scope.

A useful trail should answer questions such as:

- Which subject performed or requested the action?
- Which target object and organization were affected?
- Was the action a request, an authorization decision, a committed change, or a processing outcome?
- When and in which component was the event created?
- Can the outcome be linked back to the initial request?

Audit trails can be built from structured logs, transaction records, and other sources. A filename or storage location does not automatically make a record sufficient-quality evidence.

### 2.3. Audit Activity Uses and Evaluates Evidence

Audit activity—inspecting or evaluating within a scope—uses evidence to examine whether policies, procedures, or controls are operating.

Audit records serve as inputs to that activity. A set of logs self-reporting "success" does not prove all controls worked properly.

For example, an "export permitted" event confirms a decision was recorded. It does not prove the file generated accurate data or that the recipient actually read the entire file.

### 2.4. Categories Can Overlap

| Record Category | Primary Purpose | Example | Points Requiring Attention |
|---|---|---|---|
| Operational logs | Track processing health | Data store connection failed | May expose system names or internal details |
| Diagnostic logs | Find root cause of errors | Error code, execution duration, processing context | Easily logs excessive input data or secrets |
| Security logs | Detect and analyze behavior | Denied sign-in, anomalous access | Needs trustworthy source, timestamp, and context |
| Audit trail | Trace critical actions | Permission grant, data export, config change | Needs completeness, linkage, and protection against unauthorized edits |

One event may serve multiple categories. Protection policies must reflect actual content, impact, and intended use.

## 3. Inventorying the Entire Event Creation and Usage Chain

### 3.1. Assets Commonly Missed

| Asset | Content or Function | Typical Risks |
|---|---|---|
| Records at source | Events emitted by APIs, jobs, or admin tools | Missing writes, wrong semantics, or containing secrets |
| Buffers or pending-forward records | Hold events when not yet sent | Running out of capacity, lost on process crash, or unauthorized read |
| Transport channels and collectors | Receive, verify origin, and normalize | Source spoofing, content tampering, duplicate sends, or overloading |
| Raw store | Persist records per policy | Unauthorized edits, deletions, or overly broad permissions |
| Search index | Enables searching and analysis | Concentrates multi-org data; restoration lacks access controls |
| Long-term archive | Retains infrequently accessed data | Hard to restore, fails to expire, or lacks needed keys |
| Pipeline configuration | Field filtering, routing, retention, and permissions | Config changes to halt logging or exfiltrate data |
| Reports and alerts | Aggregated data or analysis results | Data exposure via notification channels and collaboration tools |
| Investigation exports | Event copies serving a case | Loss of permission control, retention, and sharing locations |
| Verification evidence | Reference checkpoints, test outputs, confirmed configs | Altered alongside data undetected |

Do not inventory only the directory holding logs. If records are copied into an analytics store or downloaded files, those copies still need classification and management.

### 3.2. Dividing Responsibilities

Distinguish:

- **Purpose and data owner:** defines which events must be kept, permitted content, and business impact.
- **Event-producing team:** ensures semantics and fields at the source.
- **Pipeline management team:** maintains collection, permissions, and configurations.
- **Consuming teams:** operate, investigate, or evaluate within granted scope.
- **Special-retention decision-maker:** approves retaining data for a specific purpose or case per policy.

One team can hold multiple roles. Accountability must still stay clear for each asset and interface.

## 4. Classifying by Confidentiality, Integrity, and Availability

### 4.1. Confidentiality: Logs Can Be Concentrated Sensitive Data Stores

Events can contain identities, organizations, contact details, resource IDs, internal errors, or user behavior info. Aggregating many records can increase the ability to infer individual or organizational activity.

Session tokens, passwords, recovery codes, and private keys should not become routine log data. Logging them by mistake creates another place where access privileges can be exploited.

Internal IDs instead of real names can reduce direct personal data. If IDs remain linkable to users, do not treat the log set as completely anonymous.

### 4.2. Integrity: Both Content and Semantics Matter

Integrity encompasses:

- No unauthorized edits or deletions.
- Source and target recorded accurately.
- "Success" status has clear meaning.
- Required fields are not lost during transformations.
- Duplicate records are not misinterpreted as multiple distinct actions.
- Basis exists to detect missing gaps or discrepancies.

An event transmitted intact can still be wrong at the source. Authenticating the sender does not prove everything the sender asserts is true.

### 4.3. Availability: Must Be Usable During Investigation and Recovery

A log store containing data that cannot be searched, read, or decrypted during an incident may fail its purpose.

Requirements to examine:

- Ingestion capacity under load spikes.
- Buffer capacity and behavior when nearly full.
- Forwarding, search, and alerting latency.
- Recoverability of indexes, raw data, and permission configurations.
- Dependencies on keys, accounts, and query tools.

### 4.4. Illustrative Matrix

| Asset Set | Confidentiality | Integrity | Availability | Classification Basis |
|---|---|---|---|---|
| Technical logs without user content | Per actual details | Per operational purpose | Per dependency level | System names and error details can still be sensitive |
| Auth and access-denied events | High depending on content | High | High for detection | Tied to identity and access investigation |
| Privilege-change history | High depending on context | Very high | High | Needed to trace who opened or revoked permissions |
| Multi-org aggregated index | High | High | High | Expands data scope within a single query location |
| Investigation exports | Per exported data | High | Per case | Easily creates copies outside normal workflows |
| Filtering and retention config | May not need full secrecy | Very high | High | Editing config can drop events or expand collection |

Levels above exemplify reasoning. Each organization must define impact levels and corresponding policies.

## 5. Defining Required Evidence Quality

### 5.1. Completeness Must Have a Denominator

A requirement to "log all important events" must be replaced with a scoped list, such as:

- Creating, editing, and revoking administrative permissions.
- Starting and completing data export jobs.
- Initiating file delivery and denied access attempts.
- Changing identity-source or logging configurations.
- Performing data recovery.

If reporting coverage ratios, the denominator must be the defined actions and execution paths. Counting only existing events will miss an omitted administrative path.

Having no log of an action is insufficient to conclude the action never occurred. Consider whether the source failed to log, the channel broke, or data exceeded its retention period.

### 5.2. Event Origin and Identifiers

Each event needs an authenticated origin via an appropriate mechanism. A self-declared source name inside the payload should not be the sole reason to trust the event came from that component.

Event IDs need clear uniqueness scopes, such as combining source and event ID. This provides a basis for detecting duplicate forwarding, not proof the data itself is valid.

When using sequence numbers to detect gaps, handle restarts, source switches, and partitioning. A gap may warrant investigation; it does not explain its own cause.

### 5.3. Time and Ordering

Distinguish:

- When the source recorded the event.
- When the collector received the event.
- When the data became searchable or triggered alerts.

Clock skew and transmission time can make display order differ from business order. Correlation IDs, data versions, and inter-step links may be needed to reconstruct sequences.

Sorting all events by a single timestamp does not establish absolute ordering across all distributed components.

### 5.4. Outcome Semantics

Clearly distinguish:

```text
Request received
    != permission granted
    != job ran
    != change committed
    != file created
    != recipient read all content
```

For example, a "download started" event records that the system began serving content per policy. A "send completed" event from the server's perspective also does not prove the user read or understood the content.

## 6. Log and Audit Asset Classification Process

### Step 1: Identify Purpose and Users

For each dataset, state operational, detection, investigative, or reconciliation purposes. Record who needs access and required granularity.

Do not collect extra content merely because it "might be needed later" without determining impact and accountability.

### Step 2: List Sources, Channels, and Copies

Trace flows from origin to querying, alerting, archiving, and exporting. Mark where owners, access permissions, environments, or trust assumptions change.

### Step 3: Inspect Actual Content per Flow

Examine fields, error messages, and supplementary data across both success and failure cases. Normal configs might omit sensitive data while diagnostic modes log entire requests.

When applying this process to products, use appropriate test data to avoid introducing real secrets into verification activities.

### Step 4: Assess Impact and Required Quality

Determine consequences when data is disclosed, altered, lost, delayed, or uncorrelatable. Record requirements for origin, required fields, latency, and action scope.

### Step 5: Assign Accountability and Define Policies

State owners, technical custodians, usage permissions, retention, deletion methods, special holds, and recovery targets.

### Step 6: Link to Risks and Requirements

Each key risk needs requirements, enforcement points, and evidence. For instance, token-leak risk involves log producers, collectors, store permissions, and remediation workflows when data is logged by mistake.

### Step 7: Set Review Conditions

Review when adding fields, sources, tools, organizations, recipients, diagnostic modes, or retention periods. Event-schema changes can also break detection and traceability even while the app runs normally.

## 7. Example: Audit Chain of a Multi-Organization Reporting Service

### 7.1. Scope

A service lets users view, export reports, and manage organization permissions. APIs and background jobs generate events. Analytics stores serve operations, while some events are exported for authorized investigations.

```mermaid
flowchart LR
    subgraph APP["Application domain"]
        A["APIs and admin operations"]
        W["Report export jobs"]
        O["Durable event records at source"]
        A --> O
        W --> O
    end

    subgraph LOG["Log and audit domain"]
        C["Collector verifying source and validating schema"]
        R[("Raw store")]
        I[("Search index")]
        H[("Policy-compliant archive")]
        Q["Permission-controlled query UI"]
        C --> R
        R --> I
        R --> H
        I --> Q
    end

    O -->|"Monitored forwarding"| C
    Q --> U["Authorized users"]
    Q -->|"Authorized export"| E["Scoped and time-bound investigation file"]
    P["Pipeline health monitoring"] --> O
    P --> C
    P --> R
    P --> I
```

Sources must minimize sensitive data before recording or transmitting. Collectors can run extra checks to guard against errors, yet central filtering does not eliminate the risk that data already appeared in upstream buffers or channels.

Domains in the diagram require real permissions and responsibilities. A separate box on a diagram does not create isolation by itself.

### 7.2. Concise Asset Inventory

| Asset ID | Content | Typical Owner | What Needs Protection |
|---|---|---|---|
| LOG-AUD-01 | Permission grant and revocation events | Permission policy owner | Actor, organization, outcome, and history |
| LOG-PIPE-01 | Pending records and forwarding channels | Application and operations teams | Durability, sender origin, limits, and sensitive data |
| LOG-RAW-01 | Raw event store | Audit operations team | Write, edit, delete permissions, and recoverability |
| LOG-IDX-01 | Search index | Analytics operations team | Query authorization and consistency with raw data |
| LOG-ARCH-01 | Long-term archive | Data owner and operations | Retention, readability, and restore permissions |
| LOG-XPT-01 | Case export files | Investigation lead | Scope, recipients, and expiration time |
| LOG-POL-01 | Filtering, permission, and retention config | Pipeline management team | Authorized changes and config trail |

## 8. Designing Structured and Semantically Accurate Records

The example below shows a permission-change event after transaction commit. All values are illustrative data:

```json
{
  "schema_version": "1",
  "source_id": "access-service-demo",
  "event_id": "evt-demo-00017",
  "event_type": "permission.granted",
  "occurred_at": "2026-01-10T08:00:00Z",
  "received_at": "2026-01-10T08:00:02Z",
  "actor_type": "user",
  "actor_id": "usr-demo-17",
  "organization_id": "org-demo-a",
  "target_type": "membership",
  "target_id": "member-demo-31",
  "action": "grant_report_reader",
  "outcome": "committed",
  "policy_version": "policy-demo-7",
  "correlation_id": "corr-demo-89"
}
```

Fields must have clear sources and meanings:

- Actor and organization are established from trusted context.
- `received_at` is set by the collector per policy rather than trusting self-declared values.
- `outcome` accurately describes the business milestone.
- `correlation_id` aids linking and must not serve as authentication proof.
- Schema versioning helps manage changes and check readability.
- Content must suffice for investigation without containing tokens or report data.

Structured JSON logging helps separate fields from values. Still validate types, lengths, characters, and rendering. Values containing newlines or control characters must be handled as data rather than forging entries in log viewers.

Limiting fields and event sizes also reduces risks of filling storage or causing abnormal costs via user-controlled input.

## 9. Translating Classification into Verifiable Requirements

### 9.1. Action Coverage and Transaction Linkage

**LOG-COVER-01:** Actions listed in the audit policy must emit events with accurate semantics and required fields. For permission changes in the example, a successful transaction must have a durable event record linked to that change.

One option is writing pending-forward events within the same data transaction. Rely on atomicity guarantees only to the extent the storage design actually supports them.

**Acceptance criteria:**

- Every in-scope permission-change path has a corresponding event.
- Committed outcomes are not logged when transactions roll back.
- Process crashes after commit do not lose pending records under the chosen fault-tolerance scenario.
- Duplicate forwarding is not interpreted as multiple distinct permission changes.

**Evidence:** action list, transaction-failure tests, and event reconciliation.

### 9.2. Data Minimization and Secret Protection

**LOG-DATA-01:** Sources record only fields permitted for each event type. Passwords, tokens, recovery codes, private keys, and report contents are excluded from the example's allowed list.

**Acceptance criteria:**

- Test data containing secrets does not appear in in-scope success, error, or diagnostic-mode logs.
- Full request bodies are not forwarded merely for traceability.
- Out-of-schema fields and over-limit values are handled per policy.
- Alert channels and exports also obey data limits.

**Evidence:** event schemas, output data inspections, and source configurations.

### 9.3. Source Authentication and History Modification Limits

**LOG-INTEGRITY-01:** Collectors accept only sources authenticated under the chosen verification mechanism. Permissions to append, edit, delete, and administer history must be separated per policy.

**Acceptance criteria:**

- Unauthorized identities cannot submit events as valid sources.
- Append-only accounts do not automatically hold permissions to edit or delete history.
- Policy or store permission changes leave a trail and are monitored per requirements.
- If the design includes tamper-detection mechanisms, tests confirm both data and verification anchors are protected.

**Evidence:** effective permissions, spoofed-source tests, unauthorized edit attempts, and tamper-detection checks.

A hash stored alongside the data does not provide independent assurance if the same party can alter both. Hash chains or signatures also need clear trust anchors, key management, and coverage scope. They do not prove the source stated business truth.

### 9.4. Authorizing Queries and Data Exports

**LOG-ACCESS-01:** Log read permissions must be restricted by role, organization, data type, and approved purpose. Application operational permissions do not automatically grant permission to read all events.

**Acceptance criteria:**

- Users permitted to view only A's data cannot query or export B's data.
- Controls are enforced server-side on query and export paths.
- Investigators with cross-organization privileges act only within granted scope.
- Export files have an accountable owner, recipients, storage location, and expiration.
- Sensitive query or export operations are logged per audit policy.

**Evidence:** permission matrix and tests across both query and export UIs and APIs.

Log access trails must be designed to avoid infinite logging loops or copying full sensitive query results into another store.

### 9.5. Latency and Pipeline Failure Behavior

**LOG-DELIVERY-01:** Under defined load and conditions, example audit events must become searchable within 60 seconds of source recording. Pipeline outages must be detected within 2 minutes via designed health signals.

Buffer capacity, retry counts, deduplication, and behavior when unable to store must be specified.

**Acceptance criteria:**

- Measure timestamps at source, collector, and search availability.
- Reports capture delayed, missing, or rejected events, not just successful ones.
- When channels break within design bounds, durable records forward after recovery.
- When mandatory events for permission changes cannot be persisted, those changes do not commit per the example policy.
- Diagnostic logs have separate policies for throttling or sampling; never silently apply them to mandatory audits.

**Evidence:** latency measurements, outage drills, capacity figures, and discrepancy counters.

Figures are illustrative choices. Real scenarios must lock down load, event sizes, capacity, and how detection signals are generated.

### 9.6. Purpose-Based Retention and Deletion

**LOG-RETENTION-01:** Every log set, archive, and export must have a lifetime and enforcement method. The example policy allows searching for 30 days and retaining archives up to 180 days, both measured from first receipt recorded by a trusted system.

Those two windows do not add up to 210 days. Re-indexing or copying does not automatically extend lifecycle limits.

**Acceptance criteria:**

- Expired records are no longer served in stores within deletion scope.
- Export files obey dedicated approved lifetimes.
- Legal or investigative holds require decisions with scope, owner, and termination conditions.
- Backups have expiration policies and appropriate data-handling procedures upon restoration.
- Data deletion does not destroy evidence still required to be retained outside agreed policies.

**Evidence:** configurations, time-boundary tests, and special-hold records.

The 30- and 180-day periods are not universal requirements or legal defaults. Products must select values based on purpose and actual applicable obligations.

### 9.7. Data and Access-Permission Recovery

**LOG-RECOVER-01:** Recovery procedures must restore needed data and access controls while confirming evidence completeness before serving queries.

The example selects an index-loss scenario while the raw store remains intact. The target is restoring search within 2 hours for a test set of 1 million events, each at most 4 KiB, with zero loss of events confirmed durably stored by the collector in the raw store.

**Acceptance criteria:**

- Events in the restored index reconcile against raw data.
- Re-forwarding or re-indexing does not cause duplicate interpretation.
- Unauthorized users cannot read data in the recovery environment.
- Schemas, fields, and organization scopes remain accurate.
- Unverified data gaps or recovery errors are clearly reported.

**Evidence:** drill reports, reconciled counts and IDs, and query/permission tests.

A zero-data-loss target when the raw store is intact does not automatically apply when the raw store itself is corrupted. Data-loss scenarios need dedicated recovery point objectives and reconciliation methods.

## 10. Handling Success, Failure, and Forwarding Events

### 10.1. Do Not Trade Off Transaction Correctness

For permission changes, a design can write permission data and pending-forward audit records within one local transaction:

```text
Begin transaction:
    verify subject and execution permissions
    check change conditions
    update permission data
    write durable event linked to change
Commit

After commit:
    forward event
    deduplicate by source and event ID
    track errors and backlog
```

If writing events post-commit without an appropriate durability mechanism, crashes between the two steps can create untraceable changes.

Do not hold transactions open merely waiting for an external log system response without assessing impact. Design must clarify consistency, bounds, and failure behavior.

### 10.2. Denied Events Have Distinct Semantics

An unauthorized request has no business change to commit. Denial events must follow designed logging paths and should not assume all caller-submitted identity fields were authenticated.

Verified principals can be distinguished from self-asserted identifiers in dedicated fields. Never log raw input secrets to explain why a login failed.

### 10.3. Limits to Prevent Resource Exhaustion

User-controlled inputs can generate high event volumes. Enforce appropriate limits on fields, sizes, storage capacity, and rates.

Some diagnostic events may be sampled per policy. For mandatory audits, if aggregation or rate limiting is used, evaluate whether traceability goals are still met.

If an operation must halt when audits cannot be stored, teams also need to protect write capacity and isolate load sources to limit attackers deliberately causing denial of service.

## 11. Verification via Scenario Matrix

| Scenario | What to Observe |
|---|---|
| Permission change succeeds | Event exists with right actor, organization, resource, and commit point |
| Permission-change transaction rolls back | No event misleads readers into thinking the change committed |
| Process crash after commit | Pending record survives per scenario guarantee |
| Forwarding channel outage | Signals fire, backlog is bounded, and no records lost beyond limits |
| Forwarding same event multiple times | Does not artificially inflate business-action counts |
| Submission from unauthorized source | Rejected as invalid source |
| Input containing newlines or control chars | Does not forge records or distort display |
| Test data containing tokens and passwords | Absent from prohibited channels |
| User from A searches or exports B's data | Receives no out-of-scope data |
| Append-only account attempts edit or deletion | Restricted per policy |
| Changing filter or retention config | Proper authority, audit trail, and impact identified |
| Data or export files expire | Handled per retention, deletion, and exception policies |
| Index recovery | Data, schema, permissions, and time targets confirmed |

Positive paths must also be tested. Overly tight access preventing investigators from using needed data can also cause the asset to fail its purpose.

Evidence must tie to code version, event schema, pipeline configuration, and environment. An old report may become invalid when sources are added or search tools change.

## 12. Management Profile and Lifecycle

### 12.1. Asset Profile Template

```text
Asset ID and type:
Origin and purpose:
Event types and covered actions:
Data fields, prohibited fields, and schema version:
Data owner:
Producer, collector, operations, and consumer teams:
Confidentiality, integrity, availability impact levels:
Sources, channels, raw store, index, copies, and exports:
Read, write, edit, delete, and admin permissions:
Latency, capacity, alerting, and failure behavior:
Retention, deletion, and special holds:
Recovery, keys, and dependencies:
Risks, requirements, evidence, and confirmation date:
Review or retirement triggers:
```

### 12.2. From Creation to Retirement

When adding features, determine events and classification during design. During implementation, check content and semantics. At release, verify actual permission, filtering, alerting, and retention configurations.

In operations, monitor silent sources, forwarding errors, latency, capacity, and permission changes. Monitoring a source solely by received event count may miss a source that stopped logging; health heartbeats or reconciliation against in-scope activity may be needed.

When retiring a service, decide which data must still be kept, who is accountable, how to revoke submission rights, and how to maintain readability for the remaining retention period.

### 12.3. Changes Requiring Re-Evaluation

- Adding fields or enabling diagnostic modes.
- Sending data to external tools or new alert channels.
- Combining multiple organizations into one index.
- Changing event schemas, origins, or identifiers.
- Altering retention, export permissions, or storage methods.
- Migrating stores, keys, or recovery environments.
- Changing how transactions and event forwarding are implemented.

Every change can affect confidentiality, evidence quality, and queryability. Profiles and requirements must be updated alongside the design.

## 13. Common Mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Treating logs as secondary data | Permissions and copies go unmanaged | Inventory content, pipeline, and configuration |
| Logging all data to ease troubleshooting | Concentrates secrets and unnecessary data | Select fields by purpose, minimize data at source |
| Treating every log as an audit trail | Missing actors, targets, or semantics | Specify audit events and coverage scope |
| Logging success prior to commit | Investigations misread state | Bind events to actual business milestones |
| Trusting self-declared source names | Events can be spoofed from other components | Authenticate sources and restrict submission rights |
| Assuming JSON prevents all spoofing | Display or structure can still be abused | Validate types, lengths, serialization, and rendering |
| Using same permission to write and delete all history | One identity can hide actions | Separate permissions and protect verification anchors |
| Granting log access based on app ops rights | Operators read data beyond need | Grant permissions by role, purpose, and scope |
| Keeping investigation files indefinitely | Creates uncontrolled copies | Manage recipients, storage, and expiration |
| Backing up without test restores | Unknown whether data is readable and searchable | Drill data, schemas, permissions, and dependencies |

## 14. Applied Exercise

A platform allows staff to download documents, administrators to change permissions, and support teams to export events for investigation. APIs, background jobs, and admin tools all generate logs; an external service provides the search store.

Perform the following:

1. List at least seven assets in the log and audit chain, including copies and configurations.
2. Distinguish diagnostic logs from trails needed to trace permission changes.
3. Select required and prohibited fields for document-download, access-denied, and permission-change events.
4. Classify each set across confidentiality, integrity, and availability; explain the impact of aggregating multiple organizations.
5. Write requirements for senders, query authorization, tamper resistance, retention, and recovery.
6. Choose criteria for rolled-back transactions, failed forwarding channels, and duplicate events.
7. Describe how to manage investigation exports, including scope, recipients, and expiration.
8. Identify required evidence and one change that triggers re-verification.

Profiles should help readers identify what data is kept, what it proves, who may use it, when it expires, and how to know whether sources or storage chains were disrupted or tampered with.
