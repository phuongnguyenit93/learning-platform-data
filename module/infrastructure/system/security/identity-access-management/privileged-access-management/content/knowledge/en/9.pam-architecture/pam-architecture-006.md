# Audit service in PAM architecture

The audit service is the component that ingests, normalizes, protects, and provides evidence of privileged access activity. In a Privileged Access Management (PAM) system, this service helps answer: who requested access, who approved it, which policy applied, which privileges were actually granted, what the user did, and whether the privileges have been revoked.

A single "login succeeded" record reflects only one point in the activity chain. For administrative accounts, service accounts, and sensitive infrastructure, the entire chain from request to access termination must be linked. That forms the foundation for auditing, incident investigation, and verifying enforcement of least privilege, Just-in-Time (JIT) access, and Just Enough Administration (JEA).

## 1. Objectives and scope of responsibilities

After this lesson, you will be able to:

- Identify the audit service's position in PAM architecture and distinguish audit logs from session recordings.
- Design events containing sufficient identity, grant context, and correlation details.
- Explain how to preserve evidence across duplicate events, late arrivals, connectivity loss, or storage failures.
- Separate PAM administration privileges from audit evidence administration privileges.
- Trace a JIT request from approval to revocation and spot missing links.

The audit service does not directly replace the policy engine, vault, or session gateway. The policy engine decides per policy; the vault manages secrets; the gateway or equivalent mechanism enforces access and may record sessions. The audit service receives evidence from those components, preserves context, and serves controlled queries.

| Component | Example activities to record | Value for auditing |
| --- | --- | --- |
| Request portal and approval workflow | Request creation, approval, denial, cancellation | Identifies purpose, accountable individuals, and approved duration |
| Policy engine | Allow or deny; policy version; accompanying obligations | Explains decision basis at evaluation time |
| Vault | Credential issuance, checkout, version updates, rotation outcomes | Proves credential lifecycle without logging secret values |
| Session gateway and target resource | Session open, task execution, connection termination | Reconciles privilege usage against granted scope |
| JIT/JEA orchestrator | Privilege grant, expiration, revocation, revocation failure | Verifies whether privileges were truly bounded and terminated |
| Audit service | Ingestion, storage, export, viewing, deletion per process | Controls access to and governance of the evidence itself |

## 2. Audit events, telemetry, and session recordings

The following three data types may relate to one another yet do not serve the same purpose:

| Data type | Examples | Primary question |
| --- | --- | --- |
| Audit events | `privilege.granted`, `credential.rotation.failed`, `audit.exported` | Who acted on which object, under what authority, and with what outcome? |
| Operational telemetry | Queue lag, write error rate, buffer utilization | Are the collection and storage systems operating reliably? |
| Session recordings | Screen video, terminal streams, or protocol captures | Within observable scope, how did the session unfold? |

Do not apply arbitrary sampling to mandatory audit events merely because the telemetry system uses sampling. At the same time, do not assume a session video contains approval justifications or policy versions. Audit events must link to related evidence using stable identifiers.

Visibility scope depends on protocols and implementation. For instance, a gateway may see a connection open yet be unable to read actions inside an end-to-end encrypted channel; command logs alone also do not prove all side effects inside an executed program. Operational documentation must state what is observed and what requires correlation with logs from target hosts or applications.

## 3. Reference processing flow

```mermaid
flowchart LR
    REQ[Request portal and approvals] --> IN[Audit ingestion point]
    POLICY[Policy engine] --> IN
    VAULT[Vault] --> IN
    GATE[Session gateway] --> IN
    TARGET[Target agent or logs] --> IN
    IN --> BUFFER[Durable queue]
    BUFFER --> CHECK[Schema validation and normalization]
    CHECK --> EVIDENCE[Protected evidence store]
    EVIDENCE --> INDEX[Search index]
    INDEX --> QUERY[Role-based query and export]
    CHECK --> DETECT[Detection and SIEM integration]
    GATE --> RECORD[Session recording store]
    RECORD -. linked by identifiers .-> EVIDENCE
```

This is a reference flow; not every system needs the exact same number of services. Steps can be combined as long as required properties are preserved:

1. **Authenticate producers:** the audit service identifies event sources and each source's submission permissions. For example, a gateway may only submit within its assigned environment or organization.
2. **Durable ingestion:** define clearly when an event is considered safely received. Returning HTTP success while data sits only in memory is not equivalent to durable storage.
3. **Validate and normalize:** check schema version, required fields, lengths, data types, and values that could corrupt log formatting.
4. **Store evidence:** protect raw data, normalized data, and links to session recordings per the chosen design.
5. **Query and analyze:** build indexes, correlate events, and detect anomalous patterns.
6. **Manage lifecycle:** retain, apply legal/investigative holds, perform controlled exports, and delete per approved procedures.

If the search index fails, raw evidence must still exist so re-indexing is possible. If the SIEM stops receiving, PAM evidence must still be retained per system commitments; forwarding events to a SIEM does not replace local evidence-retention responsibility.

## 4. Designing context-rich events

### 4.1. Core field groups

| Group | Illustrative fields | Meaning |
| --- | --- | --- |
| Identification | `event_id`, `event_type`, `schema_version` | Distinguishes each occurrence and how to interpret event structure |
| Source and timing | `producer_id`, `producer_sequence`, `occurred_at`, `received_at` | Identifies source, per-source ordering, and ingestion timestamp |
| Subject | `actor.subject_id`, `actor.type`, `authn_context_ref` | Preserves initiating human or workload identity with required auth context |
| Effective identity | `effective_principal` | Actual account or role used on the target system |
| Target | `target_id`, `environment`, `resource_scope` | Identifies exact resource and permission scope |
| Authority | `request_id`, `approval_ref`, `policy_id`, `policy_version`, `decision_id` | Links request, approval, and policy decision |
| Action and outcome | `action`, `outcome`, `reason_code` | Distinguishes what was requested from observed execution outcome |
| Correlation | `grant_id`, `session_id`, `credential_version_ref`, `recording_ref` | Links evidence belonging to the same access chain |
| Integrity | Manifest reference, checksum, signature where applicable | Supports verifying integrity and evidence provenance |

Not every event carries all fields. A denied login may lack a `session_id`; an automated workload may bypass manual approval. Schemas must define which fields are required per event type and how non-applicable fields are represented.

Use stable identifiers instead of recording only display names. Usernames, group names, or IP addresses can change, be shared, or be reused. For identities federated across systems, store both identity source and object ID when needed to avoid misattributing two identically named principals.

### 4.2. Preserve both originating identity and effective identity

Suppose engineer An logs in with an individual account yet accesses a server under a PAM-managed `root` account. Logging only `root` prevents investigators from knowing who used the privilege. Logging only An prevents readers from knowing what actual target privilege was used.

Therefore, connect:

- Initiating principal: individual account or identified workload.
- Authentication context: reference to the auth event and appropriate assurance level.
- Grant decision: request, approval, policy, and validity scope.
- Effective target identity: administrative account, temporary role, or service account used.
- Execution evidence: results from the gateway, target system, or both.

For automated access, log `actor.type=workload`, workload ID, and run ID. Service ownership is a separate governance attribute; do not attribute every process action directly to the owner as an individual actor.

### 4.3. Example of a privilege-grant event

The JSON below is an illustrative schema, not a mandatory format for any product:

```json
{
  "schema_version": "1.0",
  "event_id": "evt-7f3c2",
  "event_type": "privilege.granted",
  "producer_id": "jit-controller-prod-01",
  "producer_sequence": 8421,
  "occurred_at": "2026-11-26T02:00:03Z",
  "received_at": "2026-11-26T02:00:04Z",
  "actor": {
    "subject_id": "idp:user:an-1042",
    "type": "human",
    "authn_context_ref": "authn-318"
  },
  "effective_principal": "role:temporary-db-maintainer",
  "request_id": "req-482",
  "approval_ref": "approval-922",
  "decision_id": "decision-675",
  "policy_id": "prod-db-maintenance",
  "policy_version": "17",
  "grant_id": "grant-804",
  "target_id": "asset:db-prod-02",
  "environment": "production",
  "resource_scope": ["database:orders"],
  "action": "grant_temporary_role",
  "outcome": "success",
  "reason_code": "APPROVED_MAINTENANCE",
  "valid_until": "2026-11-26T02:30:03Z"
}
```

This event proves the orchestrator reported granting access. It does not prove the user opened a session, performed actions, or that privileges were revoked. Those require separate events. `valid_until` describes the grant duration; a revocation success event or target-side expiration evidence confirms post-window state.

Never log passwords, private keys, access tokens, MFA recovery codes, or connection strings containing secrets in events. Instead, log secret object identifiers and version references when correlation is needed. Command strings, URLs, and error messages may also contain secrets and require collection, masking, and access-control rules right at the source.

## 5. Linking evidence across the access lifecycle

A typical JIT chain can include the following events. Event names are illustrative conventions:

| Phase | Events | What to verify |
| --- | --- | --- |
| Request | `access.requested` | Who requested which privilege, on which resource, for how long, and for what purpose? |
| Approval | `access.approved` or `access.denied` | Who decided, approved scope, and timestamp? |
| Evaluation | `policy.evaluated` | What were the decision, policy version, and attached obligations? |
| Provisioning | `privilege.granted` or `privilege.grant_failed` | Was privilege created on the target or merely requested? |
| Usage | `session.started`, observable action events | Who actually used the privilege, under which effective account? |
| Session end | `session.ended` or `session.terminated` | How did the session end; do any connections remain? |
| Revocation | `privilege.revoked` or `privilege.revoke_failed` | Was privilege revoked on the target, or did revocation fail? |
| Credential handling | `credential.rotated` or `credential.rotation_failed` | Were credentials requiring post-use rotation updated successfully? |

Do not infer that "session closed" means "all privileges are gone." Target-side rights may persist; issued tokens may remain valid depending on mechanism; launched background jobs may continue after disconnect. The audit service must represent distinct states so operations can spot lingering access.

For JEA, gather enough data to reconcile permitted tasks against observed actions. For instance, a request allowing only one service restart while the session permits opening a general shell warrants investigation. The audit service supplies reconciliation evidence; JEA must be enforced at a component capable of blocking actions.

Denial events are also valuable: repeated out-of-scope requests, auth failures, or unauthorized resource probes can reveal privilege probing. However, rate-limit and bound capacity so a faulty or compromised producer cannot overwhelm the entire ingestion pipeline.

## 6. Integrity, completeness, and provenance

These three properties must be evaluated separately:

- **Integrity:** has stored data been modified or replaced?
- **Completeness:** were events that should have appeared omitted?
- **Provenance:** from which component was the event received and how was that component authenticated?

A file with a valid checksum can still be missing events. An authenticated producer can still emit false reports if the producer itself is compromised. Hence, no single field or technique proves all properties.

### 6.1. Protecting stored data

Measures can combine append-only stores, immutable or time-locked WORM storage, separate storage admin permissions, encryption, and separated key management. Check permissions to alter retention settings or destroy decryption keys; protecting records from edits while letting a single administrator delete keys can still render evidence unusable.

Checksums help detect alteration when reference values are protected. If the same actor can modify both data and checksum, that checksum provides no independent guarantee. Hash chains, signed manifests, or batch signatures add verifiability, yet still require protecting keys, auditing key usage, and managing trusted anchor references.

Hash chains alone do not guarantee detection of tail truncation without an independent reference point. Nor should data be called "immutable" merely because the application UI lacks an edit button; evaluate storage admin permissions, backups, and underlying infrastructure as well.

### 6.2. Detecting missing events

Per-producer sequence numbers help detect gaps, combined with heartbeats, sent/received counters, and source reconciliation. Sequence numbers must define behavior on process restarts; add producer session IDs or epochs if counters reset.

Newly detected gaps may stem from late-arriving events rather than permanent data loss. The system needs gap-tracking state, reconciliation deadlines, and recovery markers. Never silently ignore gaps merely to make reports appear complete.

Cross-source reconciliation increases confidence. For example, a gateway has an active session while the audit service lacks a session-open event; or a vault issued a credential with no linked request and decision. Investigate such discrepancies rather than synthesizing success events to plug gaps.

## 7. Reliable delivery and failure handling

### 7.1. Duplicate and out-of-order events

Designs often retry sending when durable confirmation is missing, producing duplicates. Producers should preserve the same `event_id` across retries of the same event; ingestion applies idempotency within the defined identifier scope.

If the same `event_id` arrives with differing content, treat it as a conflict for investigation rather than letting the later copy overwrite silently. Conflicting evidence can be quarantined securely with alerts raised.

Never assume all producers deliver in order. A session-end event may arrive before session-open due to differing paths or queues. Keep both occurrence and ingestion timestamps; use relational IDs and producer sequences to reconstruct chains instead of sorting solely by receipt time.

Clock synchronization aids correlation without turning clocks into absolute truth. Flag source time quality when skew exceeds thresholds. Avoid asserting strict cross-host ordering solely from two close timestamps.

### 7.2. Connectivity loss to the audit service

Producers may need durable protected buffers and backfill when connectivity returns. Buffers must have capacity limits, age limits, read permissions, and near-full policies. Do not use an unbounded buffer as a universal answer to storage failures.

| Scenario | Behavior to design explicitly | Evidence to retain |
| --- | --- | --- |
| Audit service unresponsive | Controlled retries, buffering, and alerting | Disconnect time, backlog count, retry attempts |
| Evidence store write fails | Do not acknowledge success prior to committed durability | Write error, unconfirmed event status |
| Invalid schema | Controlled quarantine; notify producer | Rejection reason, producer ID, safely protected bad payload |
| Buffer near capacity | Escalate alerts and apply approved operating mode | Capacity milestones, throttling or halt decisions |
| Buffer full | Enforce risk policy for the corresponding access type | Blocked actions or exception-permitted actions, accountable owners |
| Session recording upload incomplete | Separate session status from evidence status | List of missing segments, upload progress, and errors |

For privileged operations with strict evidence requirements, opening new sessions may be rejected when safe recording is impossible. For emergencies, organizations may allow a break-glass path under a dedicated process, with local logging if feasible, alerts, and post-event reconciliation. This choice must be pre-designed and approved; the audit service must not alter behavior ad hoc merely upon hitting an error.

Exception mode must never be reported as full evidence coverage when gaps actually occurred. Upon recovery, mark backfilled data, unrecoverable data, and impact scope clearly.

### 7.3. Avoiding gaps between execution and recording

There are two symmetric bugs: granting access while losing the audit event, or logging "success" before the target system actually executes. Do not fix this by always logging success ahead of every task.

For state inside one component's database, a transactional outbox can persist state changes and outbound events atomically, then dispatch events asynchronously. However, that transaction does not span remote target servers or external APIs.

For external actions, record request steps, execution attempts, observed outcomes, and subsequent reconciliation. When responses are lost, status can be `unknown` or `pending_reconciliation`; do not force-classify as failure or success without evidence.

## 8. User controls and audit service administration

PAM administrators can configure privileged access, yet should not inherently be able to edit or erase trails about themselves. Separation of duties must be implemented across the application layer, storage layer, and key management.

| Illustrative role | Typically needed permissions | Limits to consider |
| --- | --- | --- |
| PAM operations | View audit pipeline health and integration errors | Cannot alter stored evidence |
| Incident responder | Search events, view session recordings within granted scope | Restricted by environment, organization, case, and time limit |
| Auditor | Read or receive approved evidence packages | Cannot modify policies or data sources under review |
| Audit store admin | Maintain storage, backups, recovery | Separate permissions for reading content, changing retention, and deletion |
| Key administrator | Manage key lifecycles | Avoid concentrating data read, edit, and key control in one person |

The audit service must also log its own sensitive actions: admin logins, collection filter edits, retention changes, read-permission grants, session-recording views, evidence exports, key rotations, and deletions.

Protect administrative change audit streams with an appropriate independent boundary. If someone who can disable auditing can also erase all traces of disabling it, the design retains a major weakness.

Audit logs may hold personal data, resource names, and sensitive operational details. Apply data minimization, field- or object-level authorization where appropriate, and log sensitive reads. For session recordings, define masking or data-reduction controls before sensitive inputs enter recordings.

## 9. Retention, querying, and evidence export

### 9.1. Retention by data category

Do not pick a single global retention period merely for configuration convenience. Policy decision events, session data, and operational telemetry may carry different retention periods depending on organizational, contractual, and applicable requirements. This lesson does not mandate a specific day count.

Manage lifecycles synchronously between events and referenced artifacts. Retaining `recording_ref` for years does not mean the video still exists if the video store purged it sooner. At expiration, deletion must also cover replicas, indexes, exports, and legal/investigative holds on active cases.

Holds require a requester, scope, justification, and release workflow. Likewise, backups require restoration tests proving evidence remains readable, decryptable, and correlatable after an incident.

### 9.2. Investigative queries

Practical questions include:

- Who accessed production systems using administrative accounts during a given window?
- Which high-privilege sessions cannot be linked to a valid decision or exception?
- Which JIT privileges expired without revocation evidence?
- Which credential usages lack post-use rotation results per applicable policy?
- Which producers show sequence gaps, high latency, or stopped reporting?
- Who viewed or exported session recordings tied to an incident?

Query results must distinguish "no events found" from "proven action did not occur." If indexing lags, a producer was offline, or filters used wrong scope, empty results are insufficient to conclude non-occurrence.

### 9.3. An inspectable evidence package

When exporting evidence for a case, include a manifest detailing time range, selection criteria, time zone, event IDs, schema versions, associated files, and checksums. If signatures are used, provide details to verify signatures and corresponding trust anchors.

Log who requested, who performed the export, timestamp, destination, and subsequent custody transfers per organizational workflow. Checksums verify data integrity post-export; chain-of-custody records track evidence handling. The two complement each other.

If redacted copies are needed, explicitly mark them as derived copies, document redacted parts, and link back to the protected original. Never silently alter originals and present them as raw data.

## 10. End-to-end scenario: production database maintenance

An needs maintenance access to the `orders` database for 30 minutes. The workflow requires approval and allows only designated maintenance tasks via a configured JEA mechanism.

1. The request portal creates `req-482`, recording An's identity, resource, purpose, and proposed window.
2. An authorized approver consents. The event logs approver, time, and approved scope—not merely a string "approved."
3. Policy engine evaluates context and issues `decision-675` with policy version. Reference to auth result is kept for correlation.
4. Orchestrator issues `grant-804` and receives target confirmation. Grant event states effective principal and lifetime.
5. Gateway opens a session with a unique `session_id`. Session events link back to request, decision, and grant; recording references the manifest.
6. During the session, a task outside the permitted list is blocked. The enforcing mechanism emits a deny event; audit service stores and links it to the session.
7. User disconnects. Session-end event appears, yet the orchestrator receives no revocation confirmation due to a target API failure.
8. Audit reflects `privilege.revoke_failed` or pending-reconciliation status rather than marking the entire access cleanly completed.
9. Operations resolves the error, reconciles the target, and logs successful revocation. If the credential requires post-use rotation, rotation outcome is also linked.
10. Investigators query the chain by correlation IDs, verify record integrity, and clearly see the duration privileges persisted after session close.

The lesson from this scenario is the distinction between intent, decision, and execution outcome. An audit service is valuable when it faithfully represents failed and indeterminate steps, rather than collecting only success messages.

## 11. Operational metrics and common design mistakes

Metrics should tie to the ability to preserve and use evidence:

| Metric | What to observe |
| --- | --- |
| Ingestion and indexing lag | Distinguishes safely stored data from searchable data |
| Oldest event age in queue | Detects slow backfill and buffer-limit risks |
| Buffer utilization and growth rate | Forecasts when operations must be throttled before saturation |
| Gaps per producer | Tracks late events, data loss, and reconciliation progress |
| Schema rejection rate, ID conflicts | Detects integration bugs or anomalous behavior |
| Complete session recording ratio | Identifies un-uploaded segments, corrupt files, and missing manifests |
| Silent producers missing heartbeats | Detects dead agents, gateways, or connectors |
| Evidence restoration test outcomes | Verifies data and decryption keys remain usable |

Set thresholds based on investigative needs and actual risk. Low average latency can mask an important producer that stopped sending hours ago, so monitor per source and environment.

Common design mistakes include:

- Logging only shared accounts, losing the originating user or workload.
- Logging allow decisions without execution outcome and revocation events.
- Treating the search index as the sole copy of evidence.
- Letting one administrator both use privileges and erase all related trails.
- Logging secrets for easier debugging, then granting overly broad audit read access.
- Believing video alone captures every action and every side effect.
- Labeling an entire session successful despite missing recording segments or unrevoked privileges.
- Testing only normal flows without defining behavior when audit connectivity drops.

## 12. Design exercise

Design auditing for an administrator SSH access path and a workload retrieving vault credentials. Do not select specific products; focus on flows and evidence.

1. List producers and event types from request through end of privilege usage.
2. Choose identifiers linking originating identity, effective identity, decision, credential, and session.
3. Write one success event, one deny event, and one indeterminate outcome event; indicate required fields for each.
4. Describe behavior when a producer loses connectivity, sends duplicates, suffers clock skew, or nears buffer exhaustion.
5. Define who may read, export, modify retention, and delete data; explain how those actions themselves are audited.
6. Construct a chain where a session closed yet privileges remained unrevoked. Write a query condition to detect this state.
7. Specify how exported evidence packages are verified and how missing recording segments are represented.

Exercise outputs should show which events support each conclusion and where visibility limits lie. In PAM, a well-designed audit service enables teams to trace privilege usage and recognize where evidence is insufficient for a conclusion.
