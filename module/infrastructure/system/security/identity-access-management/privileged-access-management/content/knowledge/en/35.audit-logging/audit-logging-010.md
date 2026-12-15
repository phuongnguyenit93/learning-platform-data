# Preventing Subjects from Modifying Audit Logs

## Objectives and Scenario

In a Privileged Access Management (PAM) system, a subject is the entity performing an action: an administrator, service account, automated workload, or granted access session. Audit logs serve as evidence to answer who requested privilege, who approved it, which privilege was granted, which actions took place, and what the outcome was.

The problem arises when the same subject both performs sensitive operations and can modify evidence of those operations. An administrator granted server admin rights can stop agents, delete log files, or alter log forwarding settings. A workload with storage admin privileges can erase records showing it read a credential. In such cases, simply “having auditing enabled” does not yield trustworthy evidence.

The objective of this lesson is to design controls so subjects cannot alter or remove evidence already received by the system, while detecting attempts by subjects to disrupt log collection. Learners must distinguish three requirements:

- **Integrity:** stored records are not altered without authorization.
- **Completeness:** events requiring logging are actually generated and delivered to storage.
- **Availability:** responsible parties can retrieve evidence within the required timeframe.

These three requirements are related yet do not substitute for one another. An immutable record can be completely accurate regarding received content while still missing a window of events because the source was disabled.

## 1. What Actions Does “Prevent Modification” Cover?

Do not think of “modifying logs” merely as editing a line in a text file. A subject can undermine evidence value along many vectors.

| Impact Vector | Example in PAM | Control Required |
| --- | --- | --- |
| Modifying content | Changing secret read outcome from success to failure | Do not grant update permissions on received records |
| Deleting records or entire store | Deleting objects containing admin session logs | Block deletion during mandatory retention window |
| Overwriting old identifiers | Resending an object with the same name to replace the old one | Receiver generates identifiers; no upsert path for subjects |
| Stopping log generation | Disabling auditing on vault or target service | Protect configuration and detect changes from independent sources |
| Stopping log transport | Stopping agent or changing collector address | Monitor heartbeats, latency, queues, and configuration |
| Making logs unreadable | Destroying decryption keys or locking store access | Separate key management permissions from evidence read paths |
| Affecting lifecycle | Shortening retention or setting early deletion lifecycles | Retention enforced at store with separated change permissions |
| Distorting context | Altering account mappings so user cannot be identified | Retain stable IDs and necessary mapping history |
| Injecting misleading data | Sending fake events or newlines creating extra records | Validate schemas, authenticated sources, and display safety |

Protection rules must cover both the **data plane** and **control plane**. The data plane covers writing, reading, updating, and deleting data. The control plane covers policies, log pipeline configuration, encryption keys, operational accounts, and storage lifecycles. Blocking object deletion while letting a subject alter store policies leaves a gap.

Rejecting an action in the PAM UI is also insufficient. A subject may hold API tokens, cloud accounts, OS admin rights, or deployment pipelines to bypass that interface.

## 2. Establish Trust Boundaries Before Assigning Permissions

### 2.1. Identify the Exact Subject to Constrain

Suppose an engineer is granted database administrative privileges for 20 minutes to fix an incident. Involved components may use distinct identities:

1. Requester identity in the identity provider.
2. PAM session identity and grant ID.
3. Target account used to operate on the database.
4. Agent or log forwarding service identity.
5. Collector identity writing to the audit store.
6. Store operator and investigator reader identities.

These identities must be linkable for investigations, yet must not share credentials or be assigned the same administrative role. If the engineer can extract the collector's token from the host being administered, “collector-only” permissions can still be used by the engineer.

A permission model table should explicitly state: which resources the subject controls, which other identities it can assume, whether it can grant privileges to itself, and whether it controls policy enforcement points.

### 2.2. Do Not Keep All Evidence Inside a Domain Controlled by the Subject

If a subject holds full administrative rights on a machine, an audit file residing solely on that machine can hardly be considered immutable evidence against that subject. The subject can alter the file, modify the writing process, or change system state observed by that process.

Therefore, a typical design ships events to a collector and storage residing in a separate administrative domain. That domain may be an independent account, project, or collection system depending on organizational architecture. The boundary is meaningful only when privileges in the business system do not entail administrative rights over the log pipeline.

A “separate account” name alone does not prove isolation. Examine permission inheritance paths:

- Can a high-level admin group administer both domains?
- Can the subject spoof or assume the store operator identity?
- Can a pipeline editable by the subject deploy policies to the audit store?
- Are store admin credentials stored in a vault readable by the subject?
- Can the subject alter IdP configuration to assign themselves the evidence-custodian role?

No design provides absolute guarantees against an entity controlling its entire root of trust. When an organization retains a supreme administrative privilege able to modify the whole system, document where that privilege sits in the threat model, monitor via independent domains, and apply multi-party controls wherever enforceable.

## 3. Separate Event Emission, Ingestion, and Preservation Privileges

A minimal model includes the following roles.

| Role | Required Permissions | Permissions That Should Not Be Bundled |
| --- | --- | --- |
| Subject performing work | Business privileges per JIT/JEA grant | Modifying audit store or collection configs about themselves |
| Event emitter | Send permitted event types to ingestion endpoint | Choosing arbitrary storage paths, overwriting, or deleting history |
| Collector | Receive, authenticate sources, create records, write to store | Administering all policies, shortening retention, or destroying storage keys |
| Audit reader | Search and read assigned data subsets | Altering source records or altering retention mechanisms |
| Retention manager | Manage lifecycle within assigned scope | Arbitrarily deleting protected data or performing audited business work |
| Audit platform admin | Maintain infrastructure within needed scope | Permanent unchecked omnipotence without independent monitoring |

This is a responsibility model, not a requirement that every row always maps to a separate human. A small organization can use automation and approvals to carry out multiple responsibilities. However, assigning roles to the same person must never turn into an identity able to perform an action, delete the evidence, and self-approve the deletion.

### 3.1. Apply JIT/JEA to the Audit Platform Too

Operating collectors and audit stores is also privileged access:

- Grant maintenance privileges only when needed and time-bound.
- Scope actions by task; maintaining an agent does not equate to managing all retention.
- Require an independent approver separate from the requester for sensitive changes.
- Log grant decisions, applied policies, and actual operations.
- Automatically revoke sessions and credentials per design; verify revocation outcomes.

JIT reduces privilege lifetime, yet does not magically turn a dangerous permission safe. A two-minute permission to wipe the entire store can still destroy all evidence within those two minutes.

### 3.2. Distinguish Read Permissions from Modify Permissions

An administrator may need to view logs to troubleshoot incidents. Allowing reads does not require allowing updates or deletions. If logs contain sensitive data, provide filtered views or scoped query access.

Conversely, a “read-only” role is unsafe if allowed to bulk-export data containing secrets. Integrity and confidentiality are two separate control axes: preventing log modification must go hand in hand with preventing logs from becoming a credential leak channel.

## 4. A Protectable Audit Ingestion Pipeline

The following diagram describes a logical flow, independent of specific products:

```mermaid
flowchart LR
    S[Subject and PAM session] --> T[Target system]
    P[PAM: request, approval, grant] --> C[Source-authenticating collector]
    T --> A[Agent or audit source]
    A --> C
    C --> R[Raw record store with protected retention]
    R --> V[Views and search indexes]
    V --> I[Authorized investigators]
    C --> M[Latency and gap monitoring]
    R --> M
    M --> O[Independent monitoring focal point]
```

Subjects have no direct administrative write path to the raw record store. Log emitters may only submit events via a narrow interface. The collector authenticates sources, attaches ingestion metadata, and writes records under mechanisms that do not update stored history.

### 4.1. Emitters Must Not Own Record Names and Full Lifecycles

An error-prone ingestion design lets emitters specify a filename and perform “create or replace.” If the emitter reuses an old name, it can overwrite history using nothing more than the “write log” API.

A tighter design has these properties:

- Emitters are authenticated and bound to registered source scopes.
- The collector generates its own ingestion identifier and determines storage location.
- Events carry a source-side identifier to prevent duplicate writes; this ID does not grant update rights to old records.
- Duplicate events with identical content can be recognized as resends per policy.
- Same source-side ID with differing content is logged as a conflict or rejected; never silently overwrite history.
- Size, schema, and submission rate limits are enforced at the receiver.

Deduplication must be precise enough not to drop distinct business events. A second secret read must never be collapsed with the first merely because user, path, and time are close.

### 4.2. Preserve Raw Records and Separate Derived Data

The raw record store should be separated from search indexes. Indexes can be rebuilt, enriched with classification fields, or reprocessed when parsers change—without altering original evidence.

When a record is discovered to contain incorrect data, proper handling typically creates a correction record linked to the old record, stating reason, performer, and timestamp. Never rewrite history to make it look like the system never logged wrongly.

Later enrichments must also remain identifiable: which fields came from the source emitter, which were added by the collector, and which were inferred by analytics tools. Investigators must distinguish original observations from derived conclusions.

### 4.3. Channel Authentication Does Not Replace Content Trustworthiness

An encrypted, authenticated channel protects transit and identifies the sender. It does not prove the event fully reflects reality.

For instance, an agent on a host controlled by a subject can still use valid credentials to send a structurally valid event with false content. To reduce this risk, reconcile multiple independent sources: PAM grants, target authentication events, vault activity, infrastructure events, and session recordings if available.

## 5. Append-Only, Immutable Retention, and Integrity Verification

### 5.1. Append-Only Is a Property of Enforced Permissions

“Append-only” means the subject identity can only add new records through a permitted interface, without updating or deleting old records. You must also ask: who can alter that interface, policy, or identity?

A database table lacking a delete button in the UI is not necessarily append-only against a DBA account. Likewise, a file opened in append mode by an application can still be replaced by a high-privilege OS account.

Therefore, specify against whom the property holds: business users, source host admins, collectors, or store admins.

### 5.2. Enforce Retention Periods at the Storage Layer

Stores with write-once or retention-lock mechanisms can block modification or deletion for a defined window, according to the chosen platform's actual capabilities and configuration. Directly verify:

- Which mechanism enforces retention on each record or object?
- Which identities can shorten retention, remove locks, or use bypass paths?
- Do old versions and replicas carry the same required protection?
- Can lifecycle changes purge data earlier than committed?
- Does destroying encryption keys or owning accounts render evidence unreadable?
- Once retention expires, how is deletion controlled and logged?

Do not treat retention modes across all products as equivalent. Without verifying specific configuration, you can only state what the design requires, not conclude the deployment satisfies it.

Retention duration is an organizational data governance choice. This lesson does not dictate a universal day count for all systems. Balance investigative goals, applicable obligations, and minimizing storage of sensitive data.

### 5.3. Hashes and Signatures Aid Tamper Detection, Not Deletion Prevention

Record hashes help check whether content changed relative to a reference value. If the subject can alter both the record and the adjacent hash, that check ceases to be independent evidence.

A hash chain can link records sequentially:

```text
h_i = HASH(h_prev || canonical_encode(event_i) || sequence_i)
```

This example illustrates the concept only. Implementation must define exact encoding, field boundaries, algorithms, and genesis anchor management. Do not concatenate strings arbitrarily and call it a complete integrity mechanism.

Reliable verification requires reference values or checkpoints held in a domain the subject cannot alter. A chain kept solely inside one file can be rewritten completely; its tail can be truncated unnoticed without independent checkpoints.

Digital signatures help verify the holder of the signing key signed the content. If the subject steals that key or controls the signing service, signatures do not prove content is truthful. Signatures also do not prove no events were omitted.

Immutable retention choices and cryptographic verification choices solve different parts of the problem; they can be combined, never equated.

## 6. Binding Evidence to the Right Person and Grant

In PAM, one target account may be used across multiple sessions via a broker. Recording only the target account name cannot establish accountability.

An ingested record might carry logical fields as follows. This is synthetic sample data, not a mandatory schema:

```json
{
  "receipt_id": "rcpt-demo-00418",
  "source_id": "pam-control-plane-demo",
  "source_event_id": "event-demo-02031",
  "event_type": "credential_access_decision",
  "actor_id": "person-demo-017",
  "workload_id": null,
  "session_id": "session-demo-088",
  "grant_id": "grant-demo-031",
  "request_id": "request-demo-226",
  "target_id": "database-demo-prod",
  "action": "read_credential",
  "outcome": "denied",
  "reason_code": "grant_expired",
  "event_time": "2030-05-12T08:31:04Z",
  "received_time": "2030-05-12T08:31:06Z",
  "source_sequence": 2031,
  "schema_version": 1
}
```

Fields must reflect true provenance:

- `actor_id` uses a stable identifier so links are not broken when users change display names.
- `session_id`, `grant_id`, and `request_id` connect actions to sessions, grants, and approval decisions.
- `event_time` is source-recorded time; `received_time` is provided by the receiver. Differences help detect latency or clock issues.
- `source_sequence` is meaningful for gap detection only when the source contract defines numbering, restarts, and partitioning.
- `outcome` must clarify whether it describes an authorization decision, operation result, or log receipt state.

Never blindly trust an `actor_id` submitted by an arbitrary source. The collector must bind events to authenticated source identities, validate which data types that source may assert, and maintain reconciliation capability.

Never place passwords, tokens, private keys, or full secret contents into audit logs. Typically only resource ID, action, outcome, and linkage traces are needed. If a command might contain secrets, perform purposeful redaction before content reaches the store and indexes; never log all parameters by default hoping to clean them later.

## 7. Protecting Configuration and Detecting Gaps

### 7.1. Audit the Audit Platform Itself

Monitor the following changes as privileged operations:

- Enabling, disabling, or changing audit levels.
- Adding sources, removing sources, changing collector endpoints.
- Altering write, read, delete, or role-assumption permissions.
- Changing retention, lifecycle, immutability settings, or key configurations.
- Stopping collectors, changing parsers, deploying new versions.
- Disabling alerts, changing recipients, or altering detection thresholds.
- Using break-glass accounts on the audit platform.

Records of configuration changes must ship to a place the changer cannot easily alter simultaneously. If an audit-disabled alert travels inside the very audit stream just turned off, detection capability becomes weak.

Independent monitoring can read control plane state, periodically check configurations, or receive admin events from another domain. Organizations must verify that the independent path does not share the same administrative control.

### 7.2. Monitor Silence, Not Just Bad Events

Absence of events does not mean absence of activity. A gap-detection design typically combines:

- Heartbeats or source health statuses.
- Latency from event time to receipt time.
- Unsent queues and delivery error rates.
- Sequence gaps within defined scopes.
- Abnormal shifts in event volume.
- Reconciling open PAM sessions against target activity received.
- Checking closed sessions missing expected evidence.

Thresholds must match source behavior. An idle host may emit no business events for hours; heartbeats distinguish this from a stopped agent. A batch-shipping source has different expected latency from a real-time source.

Sequences are also not absolute proof: a compromised source can regenerate contiguous sequence numbers. They help catch transport bugs or some tampering, yet require pairing with independent observations.

### 7.3. Decisions When the Audit Path Drops

Not every system should enforce the same policy when collectors stop receiving logs. Pre-define behavior by action and risk:

| Situation | Possible Design Handling | Evidence to Keep |
| --- | --- | --- |
| New high-sensitivity admin session request | Pause granting while audit conditions are unassured | Denial decision and audit-path status |
| Active session performing critical work | Per policy: restrict actions, safely stop, or continue within defined window | Degraded duration and chosen action |
| Temporary disconnect, source still trusted | Bounded buffering and resend upon reconnect | Backlog count, buffer duration, resend result |
| Buffer near full or source untrusted | Alert and apply approved degradation policy | Potentially missing data segment and impact scope |

These are design options, not universal halt-or-proceed rules. Subjects must never be allowed to pick a “skip audit” mode for convenience.

Local buffering helps survive disconnects yet stays within the source machine's domain. If the subject administers that machine, local buffers lack the trustworthiness of records received by an independent collector. Never report “evidence preserved” solely from local write success messages.

## 8. Negative Testing Matrix

Testing must use the actual subject identity and real access paths. A store administrator checking that the UI lacks a delete button does not prove the subject is blocked.

Before testing, create synthetic data and confirm test scope. For potentially destructive operations, use test resources with identical protection policies; never disable protections on the production store just to prove deletions fail.

| Test Case | Expected Outcome | How to Gather Evidence |
| --- | --- | --- |
| Subject updates received record | Denied | Operation result, applied policy, original intact |
| Subject deletes object within protected window | Denied | Store response and object read-back |
| Emitter resends same ID with differing payload | Does not overwrite prior record | Original record, conflict handling outcome |
| Subject edits policy to grant self delete rights | Denied across all tested paths | Admin event in independent store |
| Subject shortens retention or uses bypass path | Denied under declared permission model | Before/after config and check outcome |
| Subject stops agent on host they administer | May stop at source, yet gap must be detected | Missed heartbeat, alert, and PAM session reconciliation |
| Collector temporarily unreachable | Handled per defined degradation policy | Latency, queue metrics, and session grant decision |
| Subject attempts to spoof another source | Blocked or denied spoofed source identity | Authentication outcome and denial event |
| Authorized admin rebuilds index | Index changes while original records stay intact | Reconcile raw store vs. rebuilt source data |
| Retrieve evidence after key maintenance | Data remains decryptable and accessible | Read result using authorized identity |

The “stop agent” case illustrates the boundary between prevention and detection. If a subject holds sufficiently high OS privileges on a source host, do not set a flawed criterion claiming they can never stop any process. Realistic criteria are that source permissions cannot alter already-shipped records, degradation is detected, and follow-up actions obey policy.

Each test result should record executing identity, resource, timestamp, active permissions, expected result, actual result, and evidence location. For denied tests, distinguish “blocked by policy” from “API network error,” “wrong endpoint,” or “object not found.”

Positive testing is also necessary. Collectors must still record valid events and investigators must still read assigned data. A store that rejects every operation fails operational audit goals.

## 9. End-to-End Example: Database Maintenance Session

Suppose engineer An needs to modify configuration on a production database. The organization designs the flow as:

1. An submits a request with work purpose, resource, and duration.
2. Another accountable person approves the privilege within permitted scope.
3. PAM issues a JIT grant, opens a broker session, and logs the session ID.
4. The target system logs authentication and operation events within its observation capability.
5. Events from PAM and target are received by an independent collector; raw records are stored under protection policy.
6. Upon expiration, PAM terminates privileges and records revocation outcome.

An has high enough privileges to change some OS settings on the target. An attempts to stop the agent and continue operating out of scope.

The design must guarantee these outcomes:

- Already-received request, approval, and session-open events cannot be modified by An.
- An cannot read credentials used to administer the audit store from the target.
- Heartbeat or independent monitoring detects the agent stopped sending.
- Session policy explicitly defines whether to block further actions, restrict the session, or safely terminate.
- Responders receive alerts carrying session ID, last log receipt time, and source status.
- Revoking An's privileges generates an audit trail independent of the suspect target host.
- Investigation reports clearly disclose the missing observation window; never infer that zero actions occurred during that window.

If the collector holds an “An closed session successfully” event yet the target lost earlier logs, you can only assert the collector received a close event from the corresponding source. You cannot infer from that single event that every action in the session was observed.

## 10. Break-Glass and Evidence Lifecycle

### 10.1. Break-Glass Must Not Become a Trail-Erasing Path

The audit platform may require emergency access to restore service. Break-glass paths must be designed beforehand:

- Emergency identities are custodied and issued under separate procedures.
- Privileges suffice only to restore defined functions.
- Usage is detected via independent monitoring channels whenever possible.
- Sensitive operations have multi-party controls where enforcement supports them.
- Post-incident, revoke sessions, rotate involved credentials, and re-verify permissions.

If an emergency identity can destroy keys or alter all retention policies, that is a powerful exception that must be documented explicitly. Never call a store “immutable to everyone” while such a path exists.

A ticket approval does not create a technical block if someone still holds credentials to act directly. Distinguish procedural controls from system-enforced controls.

### 10.2. Authorized Deletion After Expiration

Protecting audits does not mean keeping all data forever. When retention expires and no other preservation hold applies, lifecycle mechanisms may delete data under approved policy.

The key point is that the subject of audited activity must not decide to delete evidence about themselves during the protected window. Authorized deletion requires defined scope, expiration, executing identity, and proper operational evidence; lifecycle evidence itself must also be protected as needed.

When a secret is found to have leaked into logs accidentally, never let the subject edit originals to “clean up.” Restrict access, rotate exposed credentials, remediate copies/indexes, and follow authorized sensitive-data handling procedures. Handling of originals must align with actual retention mechanics while preserving decision and impact trails.

## 11. Common Design Mistakes

**Using the same account for business administration and audit administration.** If the account is compromised, attackers gain both action rights and evidence-tampering rights. Separate identities, credentials, and grant paths.

**Protecting files only on the source.** File permissions block normal users yet fail to establish a boundary against administrators controlling the host. Ship records to an independent domain and detect source loss.

**Blocking only DELETE while allowing UPDATE or overwrite.** Evidence content can be altered without deleting. Evaluate full operations and data versioning.

**Protecting objects while ignoring encryption keys and policies.** Data remains present yet unreadable, or delete rights get re-granted through the control plane. Analyze the entire privilege chain.

**Treating checksums beside files as tamper-proof.** If the same subject can alter both, no independent reference value exists. Protect reference checkpoints or appropriate verification mechanisms.

**Assuming all signed logs are complete.** Signatures confirm signed content per key, not that the emitter logged every event. Reconcile sources and monitor gaps.

**Testing only the UI path.** APIs, CLIs, pipelines, and inherited rights may permit the same operation. Testing must follow effective permissions and real access paths.

**Letting operators disable both auditing and alerts.** One change can destroy evidence silently. Monitor control changes from an appropriate domain.

**Logging credentials to “make investigations easier.”** Logs become an uncontrolled secret store outside the vault. Log identifiers and outcomes, minimizing sensitive data at the source.

## 12. Self-Check Exercises

### Scenario A: Separate Store Yet Shared Admin Rights

A team has two infrastructure accounts: an application account and an audit account. Every member of the application admin group can assume the admin role in the audit account.

**Question:** Does separating accounts like this prevent subjects from altering evidence?

**Guidance:** No. Subject privileges still cross the account boundary to affect the store. Inspect and restrict assume permissions, role assignments, pipelines, and assumable identities; then test directly as the subject. Different resource names or locations do not replace separation of effective permissions.

### Scenario B: Immutable Data Yet Destroyable Keys

A subject cannot delete protected logs, yet can request destruction of the sole key needed to decrypt those logs.

**Question:** Has the evidence-protection goal been achieved?

**Guidance:** No. Byte-level immutability does not guarantee evidence usability. Separate key-administration permissions, evaluate platform-supported protection and recovery conditions, monitor changes, and verify readability after valid maintenance tasks.

### Scenario C: Hashes Verify Cleanly Yet 15 Minutes Are Missing

All received records pass hash verification. However, in the middle of an open PAM session there is a 15-minute gap with no events from the target.

**Question:** Can you conclude the subject performed no actions during that gap?

**Guidance:** No. Hashes only verify existing records against references. Investigate source health, connectivity, queues, system clocks, and other observation sources; disclose evidence limitations clearly.

### Scenario D: Correcting Investigative Metadata

An event logged a wrong display name due to slow data synchronization. An investigator wants to overwrite the name in the raw record.

**Question:** Which approach preserves history better?

**Guidance:** Preserve the raw record, create linked correction metadata with provenance, and use stable identifiers to look up mapping history. Investigative views may display corrected values while still letting viewers see original content and correction time.

## Conclusion

Preventing subjects from modifying audit logs is a requirement concerning permission boundaries and evidence lifecycles. Protect received records, collection configurations, retention policies, encryption keys, and grant paths that can affect them.

In PAM, a design proves valuable when it links actions to humans and grants, keeps raw records outside subject-controlled domains, detects disrupted observation windows, and proves those properties through real-permission testing. Unaltered records and complete evidence are two goals that must be evaluated separately.
