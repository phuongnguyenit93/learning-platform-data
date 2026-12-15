# Session evidence retention

## Lesson objectives

In the **Session management** chapter, session evidence retention is defining and enforcing the storage lifecycle for privileged session evidence: capture, protection, retrieval, recovery, holds when needed, and policy-driven deletion.

In **Privileged Access Management (PAM)**, evidence can attach to administrative accounts, service accounts, and sensitive infrastructure. It helps explain privilege usage, verify least privilege and JIT/JEA, link vault credentials to target sessions, and support auditing and incident response.

**Keeping a recording file does not prove sufficient evidence was retained.** It is necessary to know which session the file belongs to, which identities and decisions relate, whether content is complete, whether it remained unaltered, and whether it stays readable throughout the required period.

After this lesson, you can:

- Classify session evidence and determine retention scope.
- Design retention policies with clear calculation milestones, owners, and exceptions.
- Protect confidentiality, integrity, and retrievability of evidence.
- Link recordings to requests, identities, credentials, and target systems.
- Manage copies, long-term archives, keys, and playback formats.
- Preserve evidence for investigations and verify deletion upon expiration.

## 1. What does session evidence include?

Depending on access path and solution capability, a session record may include:

| Type | Examples | Questions it can support |
| --- | --- | --- |
| Session metadata | IDs, timestamps, target, protocol, broker | Which session was established and where? |
| Identity evidence | Original principal, target account, verified context | Who requested and who executed at target? |
| Access decision | Policy, version, approvals, JIT scope | Why was the session permitted? |
| Content recording | Video, interactive data, or transcript per capability | Which activities were observed? |
| Target system audit | Auth, operations, privilege changes, or outcomes | What did the target log? |
| Session lifecycle | Start, reconnect, timeout, stop request, confirmation | How was the session handled? |
| Credential lifecycle | Version ref, checkout, rotation, or revocation | Which credential was involved and how was it managed? |
| Handling records | Alerts, notes, exports, investigative decisions | How was evidence used and safeguarded? |

Not every session has video or transcripts. Never promise content that protocols and integrations do not actually capture.

### Evidence has observation scope

A screen recording does not prove every action on the target system. A transcript may not cover operations over other paths. Database audits may log only a shared account without knowing the original user.

Policies must state both available data and its limits. Storing an incomplete dataset for a long time does not make it complete.

## 2. For what purposes is evidence retained?

Typical purposes include:

- Checking whether access matched approvals and scope.
- Reviewing privileged usage and exceptions.
- Investigating events discovered after the session occurred.
- Reconciling actions across PAM, vault, and target systems.
- Verifying timeouts, revocations, or response actions.
- Assessing control effectiveness and remediating gaps.

Translate purposes into concrete data requirements.

For instance, if identifying who made a change is required, keeping video while losing the link between requester and target account may miss the goal. If verifying session termination is needed, keeping only client window-close timestamps is insufficient.

### Do not choose retention duration by free disk space

Capacity is a constraint to plan for, not the sole determiner of retention period.

Duration must reflect validated goals, sensitivity, typical discovery and handling times, and practical requirements applicable to the organization.

There is no single universal day count suitable for all PAM evidence types.

## 3. Classify before setting retention

Classification can be based on:

- Privilege level and resource sensitivity.
- Session or task type.
- Environment.
- Evidence type and reproducibility.
- Sensitivity of captured content.
- Linked incidents or investigative cases.

A read-only status session in a test environment may use a different profile from production administration. Metadata, recordings, and audits can also carry distinct durations if goals are still satisfied.

### Keep sufficient links

If a recording is kept longer than the metadata needed to interpret it, the file may become unusable data. If metadata remains while decryption keys were lost, content recordings become irretrievable.

Identify dependencies that must stay valid alongside evidence rather than managing each data type as an isolated silo.

### Avoid lumping everything into an unmanageable bucket

If one storage object holds data from multiple profiles, partial deletion or per-request holds become difficult to execute.

Partitioning, packaging, keys, and indexes must support the chosen management unit. Never simply slap a retention label on and assume the system enforces it per session.

## 4. Retention policy contract

A retention profile should answer:

| Group | Content |
| --- | --- |
| Scope | Session types, resources, environments, and evidence types |
| Purpose | Questions or processes to support |
| Duration | Retention span and basis for decision |
| Calculation milestone | From which event and which time source |
| Retrieval | Who may search, view, replay, and export |
| Protection | Encryption, integrity, admin rights, and copies |
| Recovery | Target retrieval times and required dependencies |
| Preservation holds | Conditions, deciders, and how holds end |
| Disposal | Copy scope, condition checks, and proof |
| Accountability | Policy owner, evidence owner, and operations team |

### Calculation milestones must be explicit

Candidate milestones include session end per source definition or recording finalization. Each option must handle anomalies.

For example:

- If counted from recording finalization, stalled uploads must be detected and handled.
- If counted from a termination event, know whether it refers to broker or target session.
- If no termination event exists, apply handling rules rather than storing forever or deleting immediately.

A broker closing a session can be a profile milestone, yet does not thereby become proof all target processes stopped.

### Do not silently reset deadlines

Moving data to cold storage, replaying, or receiving a duplicate resend must not silently reset retention clocks unless policy specifies explicit rules for that case.

When profiles change, decide the impact on existing data. Never treat new config as automatically shortening prior retention commitments.

## 5. Evidence lifecycle architecture

~~~mermaid
flowchart TD
    Capture[Capture session and audit] --> Buffer[Protected buffer]
    Buffer --> Ingest[Ingest and verify]
    Ingest --> Store[Evidence store]
    Store --> Catalog[Metadata and links]
    Store --> Archive[Long-term archive]
    Catalog --> Retrieve[Search and replay]
    Archive --> Retrieve
    Store --> Hold[Investigative hold]
    Archive --> Hold
    Store --> Expiry[Evaluate expiration]
    Archive --> Expiry
    Hold --> Expiry
    Expiry --> Delete[Controlled deletion]
    Delete --> Receipt[Disposal proof]
~~~

The diagram shows logical responsibilities. One solution may merge multiple blocks, yet it remains necessary to know which component owns each stage.

### From capture to durable storage

Buffers should not delete data simply because an upload request was sent. Understand what acknowledgments from receivers mean: received at ingress, durably written, or fully verified.

On errors, use controlled retries and avoid creating conflicting records.

### From storage to usability

An object written to storage without accurate metadata may be unsearchable. A recording missing segments might still appear in the UI.

Separate storage, integrity, indexing, completeness, and playback states per requirements rather than using one "uploaded" flag.

## 6. Linking and identifying evidence

A manifest or linkage record may require:

- PAM session ID.
- Request and access decision IDs.
- Original principal and target account.
- Resource ID, tenant, and environment.
- Broker, node, or emitter source.
- Timestamps, timezone, or unified time standard.
- Policy and schema versions.
- List of recording components, ordering, and statuses.
- Target audit references.
- Retention profile, calculation milestone, and matching deadline.
- Hold or deletion status.
- Integrity check details and key-retrieval method.

Never write passwords, tokens, or private keys into manifests.

### Identification by source and point in time

Account names or usernames can change. Use stable IDs and context to prevent conflating environments or distinct lifespans.

Also preserve the ability to explain roles and authority at session time. The current owner is not necessarily accountable for an old decision.

### Credential references, not storing secrets

Audits can retain the ID of the credential version used without keeping its value. The goal is explaining lifecycles, not creating a backdoor to recover revoked passwords.

Evidence retention neither extends credential validity nor replaces rotation.

## 7. Integrity and completeness

### 7.1. Checking content remained unaltered

Hashes for segments and manifests, signatures, or protected storage mechanisms can be used depending on design. Know where verification values live and who can alter them.

If someone modifying a file can easily edit all reference hashes too, tamper detection may fail its goal.

Signatures require key management and verification workflows. They do not prove the capture source was uncompromised prior to generating the recording.

### 7.2. Checking recordings have all components

For segmented recordings, know:

- Which segments were expected.
- Corresponding sequence and time intervals.
- Which segments were received.
- Whether a valid ending or final manifest exists.
- Whether gaps occurred due to errors or capture conditions.

A set of segments all passing hash checks can still miss the tail. Evidence of termination state and capture scope is needed, not just per-file hashing.

### 7.3. Source limitations

One cannot prove all activity from a source that only captures a portion. Target audits, session metadata, and collector health may need cross-referencing.

If recording dropped or paused under a workflow, reflect that gap explicitly. Never create the illusion of continuous complete recording when reality differs.

## 8. Protecting secrets and sensitive data

Session recordings may contain:

- Passwords typed or displayed inadvertently.
- Tokens in commands or outputs.
- Configuration file contents.
- Data queried from target systems.
- Personal or internal information.
- Infrastructure topologies, addresses, and privilege paths.

Therefore, the evidence store is also a sensitive resource.

### Minimize unnecessary collection

Determine what data is needed for purpose, masking/redaction capability, and technical limits of that method.

Do not assume every protocol masks every secret. Data can surface in outputs, screens, parameters, or error messages.

If a masked copy must be created for sharing, manage it as a derived artifact linked to the source, transformation workflow, and matching rights. Never overwrite the source and lose the ability to explain changes.

### Encryption and keys

Evidence needs protection in transit and at rest per design. Decryption keys must remain usable throughout retrieval needs while tightly access-controlled.

Rotating store encryption keys does not revoke passwords accidentally captured in recordings. When secret exposure is found, handle credential lifecycles and incidents separately.

### View permissions do not follow target admin rights

Someone authorized to open a session does not automatically get to read all recordings. Resource owners should also not automatically view all data from other sessions.

Search, content viewing, export, and store administration permissions must tie to specific purposes.

## 9. Access, playback, and exporting evidence

| Action | What to control |
| --- | --- |
| Search metadata | Resource scope, identities, and displayed fields |
| Play back content | Purpose, view permissions, and data sensitivity level |
| Download or export | Recipients, storage destination, copies, and lifecycle |
| Add annotations | Identity, timestamp, and non-alteration of source |
| Alter policy or rights | Authority, change control, and audit |
| Delete | Expiration criteria, hold status, and execution scope |

These permissions can belong to distinct roles. Someone allowed to search metadata need not be permitted to export full content.

### Evidence access trails

Log who searched, viewed, exported, or changed rights on sensitive evidence. Logs need not duplicate recording contents themselves.

Exports should capture evidence package ID, scope, filters, timestamp, actor, and approved recipient or channel.

### Exports are copies requiring management

Retention in the primary store does not automatically delete downloaded or transferred copies.

Know which exports sit inside control scope, who holds them, and which policy applies. Never claim all copies were deleted if only the primary object was removed.

For copies outside management reach, record limitations and follow procedures rather than assuming revoking view rights makes copies disappear.

## 10. Investigative preservation holds

An incident may surface just as evidence nears expiration. A mechanism to hold data upon authorized decision is required to avoid scheduled deletion during active analysis.

A hold record should contain:

- Case reference or purpose.
- Decider and scope of authority.
- Session set, resources, timeframe, and evidence types.
- Effective timestamp.
- Review owner.
- Conditions and decision to release.
- Protected copies, keys, and links.

### Scoped holds

Do not default to holding the entire store indefinitely because one session is relevant. Scope sufficiently for the task with ability to expand as new evidence emerges.

Search metadata, manifests, and needed keys must also be preserved alongside content. Holding video while letting links or keys expire destroys usability.

### Conflicts with deletion jobs

Before irreversible deletion steps, the system must check current hold status and active policy version.

Coordination mechanisms are needed so a deletion worker does not run on stale decisions while a new hold took effect. One early check followed by independent execution may be insufficient.

If data was deleted prior to the hold decision, state the facts clearly; no mechanism recreates unpreserved evidence merely by flipping a label.

## 11. Long-term archiving and playback capability

Moving to cold storage can trim costs while adding operational requirements.

Retain:

- Format and data version.
- Manifest and component ordering.
- Metadata to locate the right object.
- Keys and decryption configs.
- Compatible tools or playback capability.
- Recovery permissions and procedures.
- Integrity verification evidence.

An object still on disk without decryption means or format readers fails retrieval goals.

### Do not auto-change deadlines on tiering

Recordings must preserve original milestones and policy or approved change decisions. Tiering must not implicitly restart retention clocks.

### Format migration

If migrating formats to sustain readability, keep provenance of the source, transformation tool or version, verification results, and policies for both source and derived copies.

Hashes differing across two formats are expected. Link and verify the conversion rather than concluding data corrupted solely because hashes changed after intentional conversion.

Retention of the source copy depends on goals and policy decisions, never auto-deleting the source post-conversion without verification.

## 12. Backup and recovery

Backup protects resilience, while retention defines what data must exist and until when. Both mechanisms must coordinate, yet they are not the same.

### Objectives to define

- **RPO:** acceptable data loss in recovery scenarios.
- **RTO:** target time to restore required retrieval capability.
- Scope protected by backups or replication.
- Needed keys, catalogs, manifests, and rights.
- Post-recovery playback capability.
- Detecting missing, duplicate, or conflicting data.

Opening a data store does not prove investigators can find and play back required sessions within target times.

### Recovery must not resurrect deleted data

Old backups can hold evidence already expired and deleted from the primary store.

Restore procedures must reapply deletion, hold, and permission states before exposing data for use per design. Minimal records of disposed objects may be needed for reconciliation.

Never use restores to accidentally reset retention.

### Testing recovery

Verify data, metadata, keys, and players or readers. Representative samples can be tested by profile and risk, alongside integrity checks per designed data unit.

Full playback of every recording on each test is unnecessary, yet conclusions need sound scope and coverage basis.

## 13. Deletion upon expiration

A controlled deletion flow may include:

1. Identify objects eligible per policy.
2. Verify hold statuses and still-needed dependencies.
3. Confirm authority or approved automation mechanism.
4. Execute across the exact scope.
5. Track each storage location and errors.
6. Verify outcomes.
7. Record minimal evidence of decision and operation.

### Defining copy scope

| Component | Questions |
| --- | --- |
| Primary store | Were content and old versions handled? |
| Replicas | Does data persist on other nodes or regions? |
| Cold archive | Do long-term archive objects remain? |
| Indexes and caches | Do unintended sensitive contents or metadata persist? |
| Managed exports | Who owns handling and confirmation? |
| Backups | When does data age out of backup lifecycles, and how do restores handle it? |
| Keys | Does keeping or deleting keys conflict with other data? |

Never report "deleted everywhere" when only a catalog-removal request was dispatched.

### Shared data and deduplication

When multiple sessions reference a shared storage chunk, removing one session's reference does not delete physical content.

Conversely, deleting a shared chunk can corrupt evidence still within retention or under hold.

Track references and storage conditions. Distinguish logical deletion, loss of access, and physical deletion per actual mechanism.

### Cryptographic erasure has limits

Key destruction can render data undecipherable in some designs, yet scope of keys, key backups, and copies exported in other forms must be understood.

If keys are shared, destroying them can wipe data still needed. If plaintext or out-of-scope keys remain, one cannot infer all copies are inaccessible.

Never treat one key-management action as absolute proof for every form of deletion.

## 14. Capacity estimation by profile

A simple model:

~~~text
Daily content volume
    = sessions per day
    × average duration
    × average output data rate

Baseline capacity by retention
    = daily volume
    × assumed retention days
~~~

Use measured data from real recording types. Graphical sessions, terminals, metadata, and audits carry different characteristics.

### Calculation example

Suppose a recording group has:

- 2,000 sessions per day.
- Average 20 minutes per session.
- Post-capture/compression output averaging 50 kB per second.
- Assumed 90-day retention.

Using decimal units:

~~~text
2,000 × 1,200 seconds × 50,000 bytes
    = 120,000,000,000 bytes per day
    = 120 GB per day

120 GB × 90
    = 10,800 GB
    = 10.8 TB
~~~

This is a hypothetical example for sizing, not a recommended retention span or standard data rate.

With two full copies, content alone is roughly 21.6 TB before additions. Also account for metadata, indexes, manifests, overhead, backups, exports, holds, and growth.

Do not assume cold tiering or deduplication always hits a fixed reduction ratio. Measure and assess impact on retrieval, deletion, and failure blast radius.

## 15. End-to-end example: production maintenance session

An engineer opens a maintenance session via a broker. Evidence includes request metadata, JIT decision, segmented recording, and target audit.

### 15.1. Ingestion

The broker sends segments to the store. One segment resends after a network error. The receiver reconciles IDs and payloads to avoid double-counting while checking the final manifest.

If the same ID arrives with different content, never quietly drop one copy. Log the conflict and investigate.

The recording is marked complete only once defined criteria pass. Metadata retains status on any unverified parts.

### 15.2. Storage and retrieval

The store retains recordings per profile while maintaining links to requester, target account, and decision.

When moved to cold storage, profile and deadline do not auto-change. Playback tools, manifests, and keys must stay retrievable per targets.

### 15.3. Anomaly found near expiration

A related alert surfaces near scheduled deletion. An authorized person requests holding a set of sessions and related audits.

The deletion job checks current status right before irreversible steps and skips objects under hold scope.

Investigators discover a missing data interval. Conclusions must state the gap rather than calling the recording complete just because the rest plays back.

### 15.4. Releasing the hold

Once released, the system re-evaluates retention eligibility. Never automatically grant another full retention cycle unless policy specifies it.

Deletion must traverse in-scope storage layers, logging errors or pending items. Investigative exports also carry their own owners and lifecycles.

## 16. Illustrative retention record

The following example is a **design description, not directly runnable product config**. Specific durations are referenced from organization-approved profiles.

~~~yaml
evidence_package:
  reference: session-evidence-example
  pam_session_reference: pam-session-example
  target_session_reference: protected-target-session-reference
  requester_reference: verified-identity-reference
  policy_version_reference: approved-policy-version

artifacts:
  - type: session-recording
    manifest_reference: protected-recording-manifest
  - type: access-decision
    reference: protected-decision-reference
  - type: target-audit
    reference: protected-audit-reference

retention:
  profile_reference: approved-production-maintenance-profile
  basis: finalized-recording-time
  incomplete_capture_rule_reference: approved-exception-process
  archive_move_resets_deadline: false

protection:
  encryption_reference: managed-evidence-encryption
  integrity_reference: protected-manifest-verification
  access_policy_reference: evidence-access-by-purpose

preservation:
  status: active
  case_reference: protected-investigation-reference
  review_owner_reference: assigned-investigation-owner

disposal:
  revalidate_policy_and_preservation: required
  managed_copy_inventory: required
  restore_reconciliation: required

evidence:
  credential_values_in_metadata: prohibited
  deletion_result_reference: not-created-while-preservation-active
~~~

Because hold status is active, data must not be deleted merely because standard expiration arrived.

Every reference field must resolve and be authoritative. Arbitrary client-sent tags neither initiate nor release preservation holds.

## 17. Role assignment and verification

| Role | Typical responsibilities |
| --- | --- |
| PAM policy owner | Defines evidence scope and goals |
| Resource or service owner | Explains sensitivity, impact, and operational needs |
| PAM operations team | Captures and links sessions within assigned scope |
| Storage management team | Operates storage, protection, tiering, backups, and deletion |
| Security or investigation team | Evaluates evidence and proposes hold scopes |
| Authorizing decider | Approves profiles, exceptions, or hold decisions per delegation |
| Independent reviewer | Inspects outcomes and limits with appropriate independence |

Assign an escalation point when uploads miss segments, keys are lost, playback fails, or a copy fails deletion. Merely sending alerts does not guarantee intake.

### Suggested verification matrix

| Scenario | Outcome to verify |
| --- | --- |
| Normal completed session | Content, metadata, manifest, and links accurate |
| Disconnection during upload | Retries, completeness, and unknown states handled |
| Segment altered or missing | Integrity or missing-component signal raised |
| Out-of-scope user views or exports | Restricted per policy with matching audit evidence |
| Restoring from backup | In-scope portions searchable, decryptable, and playable |
| Data hits deadline while on hold | Not deleted under normal schedule |
| Policy changes while delete job queued | Effective state checked before execution |
| Deleting object sharing chunks | Does not corrupt other evidence still under retention |
| Restore contains deleted data | Reapplies status before publishing per design |

Checks must use appropriate data and environments. Never test-delete production evidence that needs preserving.

## 18. Tracking metrics and conclusion limits

Track:

- Sessions with complete evidence packages per profile.
- Recordings missing segments or final manifests.
- Latency from capture end to retrievability.
- Integrity, key, or playback tool failures.
- Retrieval requests meeting recovery targets.
- Overdue unaddressed data and root causes.
- Holds awaiting review.
- Exports lacking clear owners or lifecycles.
- Deletion jobs unconfirmed across full scope.

Define denominators and states clearly. Successfully stored file counts do not equal sessions with complete evidence. Dispatched delete requests do not equal fully disposed packages.

A strong integrity rate across received files also does not prove zero files failed to ship. Combine collector health with expected component lists.

## 19. Common mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Storing video only | Loses identities, decisions, and links | Manage evidence packages by purpose |
| All data shares one duration | Under-retains or over-keeps unnecessarily | Classify and define profiles |
| Reporting complete on upload finish | May miss segments or metadata | Verify manifests and capture status |
| Treating hashes as absolute proof | Overlooks source, keys, and uncaptured actions | State assumptions and cross-check sources |
| Cold tiering resets retention | Lifecycle drifts from policy | Preserve milestone or explicit change decision |
| Neglecting keys and readers | Data remains yet unusable | Manage recovery dependencies |
| Session openers view all recordings | Out-of-task data exposure | Enforce separate evidence-access rights |
| Deleting accounts deletes evidence | Loses audit history | Separate account and evidence lifecycles |
| Deleting catalog reported as all copies gone | Replicas and backups may persist | Track actual processing scope |
| Restore brings back expired data | Deletion policy defeated | Reconcile statuses post-restore |
| Holding whole store indefinitely for one case | Bloat and governance burden | Scoped holds, owners, and reviews |
| Writing secrets into investigation manifests | Creates extra credential exposure | Use references and handle secrets separately |

## 20. Self-assessment exercise

An organization keeps recordings in cold storage while deleting metadata earlier. Decryption keys are managed by a legacy team and lack recovery testing. Near expiration, an investigative hold opens, yet the deletion job read its target list the prior day. Operations assumes accidental deletion can be recovered from backup.

Answer:

1. Why is having the recording file insufficient for evidence goals?
2. Which dependencies are needed to locate and play it back?
3. Why must deletion jobs re-evaluate holds?
4. Can backups substitute for timely hold mechanisms?
5. How must restores handle expired or deleted data?
6. How should status be reported if part of the evidence was lost?

### Analysis hints

**Usability:** missing metadata can sever links to people, resources, and decisions. Missing keys or readers render content irretrievable.

**Dependencies:** require catalog, manifest, permissions, keys, format, reader tools, and matching time context.

**Holds:** yesterday's list may be stale. Coordination before irreversible steps is essential.

**Backups:** do not guarantee exact data presence, freshness, or timely retrieval; never a reason to drop deletion controls.

**Restores:** must reconcile holds, deletions, and permissions before exposing data per design.

**Missing evidence:** explicitly report lost scope, remaining sources, and conclusion limits. Never treat one playable file as proof the whole session remains intact.

## 21. Key takeaways

- Retention governs a contextual evidence package, not just a video file.
- Duration, calculation milestones, profiles, and accountability must be explicit; no single day count fits all cases.
- Integrity must accompany completeness, trusted sources, and retrievability.
- Both session content and metadata can be sensitive; never turn evidence into a second secret store.
- Cold storage, keys, readers, and backups must be managed as evidence dependencies.
- Investigative holds must coordinate with deletion jobs; restores must never silently revive data slated for disposal.
- Conclude strictly within verified scope, covering copies, failures, and remaining limits.
