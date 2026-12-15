# Session metadata in PAM

Session metadata is the dataset describing a PAM-managed access session: who initiated it, to which resource, using which effective identity, based on which decision, through which component, at what time, and with what observed outcome.

Metadata is not the entire session content. A metadata record may show that engineer An opened an SSH connection to a production server using a maintenance account, without by itself showing every command and impact inside the server. To inspect further, it must link to operation events, session recordings, or target system logs depending on actual observability.

In Privileged Access Management (PAM), metadata preserves individual accountability when accessing via administrative or shared accounts. It also serves as the linkage layer across approvals, JIT/JEA, vault credentials, gateways, session evidence, and privilege revocation.

## 1. Learning objectives

After this lesson, learners can:

- Distinguish metadata, events, content recordings, and types of session identifiers.
- Design the field groups needed to trace privileged access.
- Preserve the originating identity, effective identity, and verification source for each attribute.
- Represent session opening, disconnection, reconnection, termination, and evidence status without conflating states.
- Handle duplicate, late-arriving, missing-timestamp, or conflicting-source events.
- Construct audit and investigation queries while accounting for metadata limitations.

## 2. How does metadata differ from related data?

| Data type | Examples | What does it help answer? |
| --- | --- | --- |
| Session metadata | Session ID, initiator, target, protocol, timestamps, state | Which session, who participated, where, and in what context? |
| Session event | Connection started, target authentication succeeded, disconnected, termination requested | What changes or observed milestones occurred? |
| Session recording | Captured terminal stream, video, or protocol content | Within the observed portion, how did the session unfold? |
| Target logs | Logins, role changes, or actions logged by the target system | What did the target observe and execute? |
| Operational telemetry | Heartbeats, latency, recording upload failures | Are the session management and capture systems healthy? |

A session list UI is usually an aggregation built from events. State in the UI may lag behind the gateway or target. Know the data source and update timestamp before using it to draw conclusions.

Metadata should hold references to related evidence. Do not stuff entire videos or terminal output into a single summary record merely because they belong to the same session.

## 3. Defining "one session" before designing the schema

### 3.1. Multiple session layers can coexist

| Layer | Illustrative identifier | Scope |
| --- | --- | --- |
| Authentication session with IdP or PAM portal | `authn_context_ref` | User authenticated with the authorization system |
| Logical access session in PAM | `session_id` | Unit of access management per PAM design |
| Connection through gateway | `connection_id` | One connection setup or a specific transport branch |
| Session or connection on target | `target_session_ref` | Object recognized by the target OS, database, or application |
| Content recording | `recording_id` | Captured evidence set, potentially spanning multiple segments |

Relationships are not necessarily one-to-one. One PAM session may have multiple reconnects; one protocol may open multiple channels; one session recording may be split into multiple segments.

In some graphical environments, client disconnection does not necessarily log off the session at the target. In terminals, launched processes or tasks may also continue after the access channel closes. The metadata model must preserve the distinctions that the architecture can observe.

### 3.2. Identification rules

Use stable identifiers with clear scope that avoid collisions across tenants, environments, or emitters. Never rely solely on username, IP, or a start/end timestamp pair to identify a session.

Define clearly when reconnect keeps the `session_id`, when it creates a new logical session, and how parent-child relationships are represented. If a session moves through another gateway, record the history or new connection rather than silently overwriting all old sources.

Distinguish reference IDs from tokens used to resume or take over a session. A `session_id` should only be used as an identifier when the design treats it as an identifier. Resume tokens, cookies, or bearer capabilities must be protected as authentication material, never written to audit logs merely because they also contain the word "session".

### 3.3. Multiple participants

If there is live monitoring, assistance, or session takeover, retain each person's identity along with their role and participation interval. Do not turn an observer into the actor of every operation.

When control is transferred, record the handover event and new controller per product capability. A single overwritten `owner` field can erase the accountability of the prior controller.

## 4. Core field groups

### 4.1. Originating identity and effective identity

| Group | Illustrative fields | Interpretation |
| --- | --- | --- |
| Initiating subject | `actor.subject_id`, `identity_source`, `actor.type` | Human or workload initiating the request |
| Authentication | `authn_context_ref`, `authenticated_at` | Reference to authentication evidence and related timestamp |
| Executing component | `gateway_id`, `broker_id`, `agent_id` | Service executing part of the flow on behalf of the user |
| Requested identity | `requested_principal_ref` | Account or role the user wants to use |
| Observed effective identity | `effective_principal_ref` | Identity that an authoritative source reports is in use at the target |
| Other participants | `participant_ref`, `participant_role` | Supervisor, helper, or controller when present |

Suppose An authenticates with an individual account, but the gateway logs into the target under the shared account `ops-maint`. If only `ops-maint` is logged, investigators do not know who initiated it. If only An is logged, they do not know what privileges were used at the target.

Keep both and record the verification source. An account name entered by the user does not equal an authenticated target identity. Separating `requested_principal` from `observed_principal` may be necessary if those two steps have not completed.

When privilege elevation or role switching occurs, do not overwrite history into a single identity. Log the change event, timestamp, and observation source. Visibility into elevation depends on the gateway, agent, and target logs; do not assume every role-switching command is parsed accurately.

### 4.2. Target and access path

| Illustrative field | Purpose |
| --- | --- |
| `target_id` | Links to a stable asset in the inventory |
| `tenant_ref`, `environment` | Distinguishes organization, account, or environment |
| `endpoint_observed`, `protocol`, `port` | Records the actual connection path appropriate to sensitivity |
| `gateway_id`, `connection_id` | Identifies the component and connection attempt |
| `source_address`, `device_ref` | Provides source context, without replacing identity |
| `target_trust_ref` | Reference to target identity verification if provided by the architecture |

IPs can be shared behind NAT, change over time, or represent a proxy. They are supporting data, not standalone proof that a specific individual acted.

If a reverse proxy is present, trust forwarded address information only from explicitly trusted components. Do not let a client-asserted header become a "verified origin IP".

Target IDs must carry inventory and time context. An old IP may be reassigned to another machine; a DNS name may point to a different node after failover.

### 4.3. Authority and granted scope

Useful references include `request_id`, `approval_ref`, `decision_id`, `policy_id`, `policy_version`, `grant_id`, and `credential_version_ref` where applicable.

The goal is to reconstruct the access basis at session start time, not merely read current policy. If the policy version is no longer stored or retrievable, a version ID string alone may not suffice to explain the decision; corresponding evidence retention must be designed.

Keep approved scope separate from observed actions. Metadata tagged JEA or "maintenance only" does not prove the target mechanism actually prevented out-of-scope tasks.

Do not store password values, private keys, tokens, or credential bundles in metadata fields. Use version references to link to credential lifecycles without exposing secrets.

## 5. Timestamps and lifecycle states

### 5.1. Timestamp milestones

| Milestone | Usable meaning |
| --- | --- |
| `requested_at` | Request was created |
| `authorized_at` | Allow decision was recorded |
| `connection_started_at` | Gateway began establishing connection |
| `target_authenticated_at` | Evidence of successful target authentication |
| `last_observed_at` | Most recent time a source observed state |
| `disconnected_at` | A connection dropped per the observing source |
| `ended_at` | Logical session ended per chosen definition |
| `recording_finalized_at` | Recording set finalized per separate criteria |
| `received_at` | Event or update was ingested by the system |

Do not use these milestones interchangeably. When the gateway receives a request differs from when the target accepts authentication; recordings may finalize after the connection has ended.

Use explicit timezone formats and normalize for correlation. Keep both occurrence time and ingestion time when late-arriving data must be handled.

Time synchronization aids investigation but does not establish an absolute total order across hosts. When a source has clock skew or lacks trusted time, record appropriate quality or uncertainty.

### 5.2. States must have source and meaning

A model may use `requested`, `connecting`, `active`, `disconnected`, `reconnecting`, `terminated`, `ended`, `failed`, and `unknown`. State names depend on the product, but transition conditions must be clear.

Do not assign `active` solely because policy allowed it. Nor assign `ended` at the target solely because the gateway stopped heartbeating. Cases that are no longer observable need an unknown state or corresponding confidence indicator.

If a request is denied prior to connection, it still needs denied-access evidence, but should not be counted as an active target session.

### 5.3. Outcomes to track separately

| State dimension | Examples |
| --- | --- |
| Access | Allowed, denied, evaluation incomplete |
| Connection | Connecting, active, disconnected, unknown |
| Logical session | Open, closed, policy-terminated |
| Evidence | Capturing, awaiting upload, complete, missing segments, failed |
| Target privilege | Active, revocation succeeded, revocation failed, unverified |
| Credential | No action needed, pending rotation, rotated, failed |

Keeping these dimensions separate prevents a single green "completed" label from masking unrevoked JIT privileges or missing recording segments.

## 6. Data correlation model

```mermaid
flowchart LR
    ACTOR[Human or workload] --> REQ[Request and approval]
    REQ --> DEC[Decision and grant]
    DEC --> SESSION[PAM logical session]
    ACTOR --> SESSION
    SESSION --> CONN[Connection attempts]
    CONN --> TARGET[Target session or evidence]
    SESSION --> EVENTS[Lifecycle events]
    SESSION --> RECORD[Manifest and recording segments]
    SESSION --> CRED[Credential reference]
    EVENTS --> VIEW[Metadata projection]
    RECORD --> VIEW
    TARGET --> VIEW
```

The logical session is the join point, not a container for every payload. A search-friendly projection can be built from events and references; primary evidence should be preserved per storage design.

Do not use a search index as the sole source of truth without appropriate protection or rebuild capability. When the index is slow or failing, distinguish unindexed/unfound data from non-existent data.

## 7. Illustrative metadata schema

The following example is an active summary projection, not a mandatory standard or API format:

```json
{
  "schema_version": "1.0",
  "session_id": "sess-orders-003",
  "metadata_revision": 4,
  "tenant_ref": "tenant-production",
  "actor": {
    "subject_id": "idp:user:an-1042",
    "identity_source": "corporate-idp",
    "type": "human",
    "authn_context_ref": "authn-318"
  },
  "authorization": {
    "request_id": "req-205",
    "approval_ref": "approval-571",
    "decision_id": "decision-675",
    "policy_id": "orders-maintenance",
    "policy_version": "17",
    "grant_id": "grant-804",
    "approved_scope_ref": "scope-orders-maintenance-205",
    "access_until": "2026-11-26T02:30:00Z"
  },
  "target": {
    "target_id": "asset:orders-prod-02",
    "environment": "production",
    "requested_principal_ref": "account:orders-prod-02:ops-maint",
    "effective_principal_ref": "account:orders-prod-02:ops-maint"
  },
  "connection": {
    "connection_id": "conn-003-a",
    "gateway_id": "gateway-prod-01",
    "protocol": "ssh",
    "source_address": "192.0.2.44",
    "target_endpoint": "orders-prod-02.corp.example",
    "target_port": 22
  },
  "times": {
    "connection_started_at": "2026-11-26T02:00:03Z",
    "target_authenticated_at": "2026-11-26T02:00:05Z",
    "last_observed_at": "2026-11-26T02:04:00Z",
    "ended_at": null,
    "projection_updated_at": "2026-11-26T02:04:02Z"
  },
  "states": {
    "logical_session": "active",
    "connection": "active",
    "recording": "collecting",
    "privilege_revocation": "not_due"
  },
  "evidence": {
    "recording_manifest_ref": "recording-manifest-003",
    "credential_version_ref": "credential-version-119"
  },
  "quality": {
    "connection_state_source": "gateway-prod-01",
    "target_session_ref": null,
    "target_session_ref_missing_reason": "not_collected_by_this_integration"
  }
}
```

Target addresses and names in the example are illustrative data. No passwords, tokens, cookies, or key material appear in the record.

Here `ended_at=null` means no end timestamp exists yet in the projection, not a guarantee the session still lives indefinitely. Check `last_observed_at`, source, and update quality before concluding current status.

`recording=collecting` does not prove the final evidence set will be complete. `access_until` is the granted limit; it does not prove privileges on the target were actually revoked at that exact timestamp.

`target_session_ref` is absent because the illustrative integration did not collect it, not because the target definitely lacks a session. Retaining missing reasons helps investigators avoid false inferences.

## 8. Data sources and per-attribute quality

### 8.1. Distinguishing declared, observed, and verified

A value may be user-entered, gateway-observed, or confirmed by an authoritative system. These levels must be distinguished whenever they affect conclusions.

| Attribute | Possible source | Limitations to state |
| --- | --- | --- |
| Access purpose | Declared by requester | Does not prove all actions matched the purpose |
| User identity | IdP and identity mapping step | Requires right source, subject, and authentication context |
| Source IP | Trusted gateway or proxy | May represent NAT or an intermediary |
| Effective account | Gateway, agent, or target logs | Must know whether source reports requested account or authenticated account |
| Target session end | Agent or target logs if available | Closing gateway channel does not always equal target session end |
| Recording completeness | Manifest, collector, and upload checks | Needs criteria for segments, gaps, and integrity |

There is no need to attach a single global trust flag to the entire record if fields come from different sources. Provenance can be stored at the group or attribute level depending on needs and system capability.

### 8.2. Missing, unknown, and not applicable

Missing data, unknown, and not applicable are distinct states. For example, a workload lacking a human approver may be a valid flow under policy; a session requiring approval that lacks an approval link requires investigation.

Do not replace missing timestamps with the current time just to satisfy validation. Do not use empty strings for all cases if doing so loses reason and meaning.

If data is inferred, explicitly record that it is inferred, how it was inferred, and the related source when needed. Never represent an estimated end time as a confirmed target event.

### 8.3. Handling changes and data corrections

Inventory details can change after a session. Retain enough identifiers and context from access time so an old session is not attributed to a new owner or asset merely because current names changed.

When correcting erroneous metadata, maintain an audit trail of who edited it, the reason, previous value or reference, and confirming source. Never silently alter primary evidence to make reports look consistent.

## 9. Duplicate, late-arriving, and conflicting events

### 9.1. Distinguishing events from projections

Each event should have an identifier, type, source, timestamp, and relevant payload per schema. Metadata projections can carry a revision so consumers know which version they are reading.

Not every architecture requires event sourcing. However, a method is needed to preserve key milestones and update projections without losing auditable history.

### 9.2. Duplicate events

Sources resending after dropped acknowledgments can produce duplicates. Use stable event identifiers and idempotent processing within a defined scope.

If the same event ID appears with different content, do not assume the later arrival overwrites the earlier one. Detect the conflict, preserve appropriate evidence, and investigate the source.

### 9.3. Late-arriving events

Suppose the gateway already reported connection termination, and an old `active` heartbeat arrives at the central store later. Taking only the last-received record could falsely reopen the session in the UI.

Use state transition rules, connection identifiers, occurrence timestamps, and per-source ordering information. A real reconnect must have matching context, never inferred solely from a delayed heartbeat.

Source sequence numbers need scope and restart behavior, such as pairing with a producer epoch when needed. Do not assume sequence numbers from two different gateways form a global order.

### 9.4. Conflicting or silent sources

The gateway may see a closed channel while the target reports the session still exists. This can be a difference in observation layer rather than one side being wrong. Retain both and interpret each session type accurately.

If a source stops heartbeating, transition observation quality or state appropriately. Do not automatically conclude the session ended safely just because new data stopped arriving.

Reconciliation needs time bounds, an owner, and processing status. Once a source recovers, backfilled data must be identifiable so historical reporting and current status are not mixed up.

## 10. Metadata supporting control decisions

### 10.1. Least privilege, JIT, and JEA

Metadata can link a session to granted roles, grants, and scope. Operations teams can thereby find sessions still open past limits or privileges lacking revocation evidence.

However, an `access_until` field does not terminate a session on its own. Blocking new opens, closing connections, and revoking privileges must be enforced in the respective capable components.

For JEA, retain references to the permitted task set and the constraint enforcement source. If only purpose metadata exists without a restriction mechanism, one cannot conclude the session was constrained to the exact tasks.

### 10.2. Session termination with accountable actors

If a supervisor requests termination, record the requester, reason, timestamp, receiving component, and observed outcome. A sent command differs from a closed channel or terminated target session.

Avoid using a single `terminated=true` field to represent both request and outcome. When confirmation is absent, a pending or unknown state is needed for follow-up.

### 10.3. Post-session credentials and evidence

Metadata can link to check-in outcomes, credential rotation, and privilege cleanup. These states should have separate sources rather than being inferred from the user closing a window.

Similarly, an existing recording ID does not mean the video or terminal stream is complete. Link manifests, upload status, and integrity details where needed.

## 11. Audit and investigation queries

### 11.1. Questions metadata can support

- Which humans or workloads accessed production targets during a given window?
- Which sessions used a shared privileged account and who were the corresponding originating identities?
- Which sessions lack approval links while applicable policy required approval?
- Which connections reported disconnection while the target still showed evidence of an active session?
- Which sessions ended while recordings still miss segments or JIT rights lack revocation confirmation?
- Who monitored, took over, requested termination, or viewed evidence of a session?

Results need provenance and data quality so readers understand what has been proven.

### 11.2. Time-range queries

Finding sessions "started in range" differs from finding sessions "active during range". A session opened before 09:00 and continuing until 10:00 remains relevant to an investigation at 09:30.

The pseudocode below expresses query intent:

```text
find sessions for target_id
whose observed active intervals overlap investigation_window
include connection history, unresolved states and evidence references
report source freshness and missing fields
```

A session lacking `ended_at` may still be active or may be missing end data. Do not blindly replace all missing values with infinity or treat all of them as ended at last-seen without recording assumptions.

When calculating duration, define explicitly whether it is open-to-close time, total connection time, or observed active time. Summing overlapping connections can double-count; unobserved intervals should not be presented as verified active duration.

### 11.3. Do not conclude beyond the data

A source IP does not by itself prove a person; `effective_principal=root` does not by itself prove a specific action; `recording_complete` does not by itself prove no access paths exist outside PAM.

Finding no sessions may result from wrong scope, index lag, silent sources, or unintegrated access paths. Empty results must be read in the context of coverage.

Metadata provides a starting point to link evidence. To draw conclusions about impact inside a target, additional appropriate data such as OS, application, database, or cloud resource logs is required.

## 12. Protecting metadata and retention lifecycle

Metadata can expose usernames, work schedules, source addresses, infrastructure topology, and sensitive resources. Do not treat it as public data simply because it lacks passwords.

Apply authorization by tenant, environment, asset scope, and job role as appropriate. Someone allowed to view session lists should not automatically see full content recordings or bulk-export data.

Log views, exports, edits, and retention policy changes per governance requirements. Protect ingest paths so an unauthorized source cannot spoof metadata on behalf of another gateway.

Validate schema, length, format, and client-supplied data to prevent corrupting logs or UIs. Displaying target labels, justifications, and display names must treat them as untrusted input, never trusting them as safe code or pre-sanitized content.

Retention must account for relationships across metadata, recordings, audits, and revocation status. A long-retained reference does not guarantee the referenced artifact still exists.

If a recording has expired past retention, represent that state clearly rather than making retrieval errors look like unexplained missing evidence. If an investigative hold exists, apply it per organizational scope and procedure.

## 13. Scenario: investigating the Orders maintenance session

An receives approval for a session to `asset:orders-prod-02` using a shared maintenance account. PAM creates `sess-orders-003`; the gateway opens the first connection and records successful target authentication.

### Step 1: Preserving both identities

Metadata retains An's subject from the identity source, the effective account `ops-maint`, request, approval, and authorization decision. The shared account does not obscure the initiator.

Mid-session, an elevation request occurs. If the integration observes the outcome, it logs an effective-identity transition event with source; if not, the record does not assert the effective privilege changed based solely on a task label.

### Step 2: Disconnecting and reconnecting

The first connection drops due to a network error. Under the illustrative architecture's rules, reconnect creates a new `connection_id` under the same logical session after passing required checks.

Metadata keeps both connections. Do not overwrite the session start time with the reconnect time, nor count it as two logical sessions when reporting the number of approved requests.

### Step 3: Out-of-order events

The gateway already sent termination for the first connection, but an old heartbeat reaches the central store afterward. The aggregator uses context and per-source ordering to avoid reopening the closed connection.

If the target source shows a task still running, that information is kept separately. Channel closure is not described as proof that all processes stopped.

### Step 4: Ending with incomplete evidence

The logical session ends, but a recording segment is still pending upload and JIT grant revocation fails. Metadata reflects that the session ended, recording is incomplete, and privileges have not been confirmed revoked.

Operations resolves the two remaining items and records corresponding outcomes. Do not replace everything with a single "success" status that hides pending steps.

### Step 5: Investigation

Investigators search by target and active window, correlating actor, effective account, connection history, approval, and target evidence. Conclusions explicitly separate what was observed from what needs additional logs, rather than extrapolating from metadata to every action inside the server.

## 14. Acceptance testing and common mistakes

| Test case | Pass condition |
| --- | --- |
| User via shared account | Original identity and effective account preserved separately |
| Reconnect or multiple channels | Session-connection relationship matches definition, history preserved |
| Supervisor or takeover | Appropriate role, timestamps, and accountability recorded |
| Duplicate events | No duplicate states or session counts |
| Stale heartbeat arrives after termination | Closed session not erroneously reopened from old data |
| Source loses heartbeat | Observation state unknown, not assumed safely closed |
| Skewed or missing timestamps | Clear source, quality, and assumptions |
| Session ends while recording incomplete | Both states represented separately |
| Unrevoked grant | Not inferred as revoked from session state |
| Incorrect or edited metadata | Controlled with modification audit trail |
| Queries across tenants or environments | Restricted per read permissions |
| Logs and exports | Contain no session resume tokens, cookies, or credentials |

Common mistakes include logging only the shared username, treating IP as identity, using ingestion time instead of occurrence time, overwriting identity after elevation, and conflating connection state with target privilege state.

Another mistake is testing only the live happy-path UI without testing late-arriving data or silent sources. Projections that work well in normal flows can still produce false conclusions when incidents occur.

## 15. Design exercise

Design metadata for a gateway SSH session and a graphical session that can disconnect and resume:

1. Define logical session, connection, and target session; identify one-to-many relationships.
2. Select field groups for originating identity, effective identity, target, and authority.
3. Record the source of each critical attribute, distinguishing declared and observed values.
4. Define separate states for connection, recording, JIT privileges, and credential handling.
5. Simulate duplicate events, late heartbeats, and gateway loss of observability.
6. Write a query finding sessions active during an interval, including sessions started beforehand.
7. Identify data excluded from metadata and read/export authorization rules.
8. Describe supplemental evidence needed before concluding an action occurred at the target.

The design meets requirements when an investigator can accurately link subject, privileges, resource, and evidence while clearly seeing observation limits. In PAM, session metadata has value when it faithfully describes what is known, what is unknown, and the source of each conclusion.
