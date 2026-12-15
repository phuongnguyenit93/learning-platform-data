# Key rotation

## 1. Audits must answer how far a key change has progressed

A service creates a new key version, receives a success response from the key management system, and logs "rotation completed." However, two workers still use the old version to create new data, backups still need the old key for decryption, and nobody knows which account requested the change. The log line exists, yet is insufficient to prove the transition cycle finished.

**Key rotation** is the process of changing a key or key version in use according to a defined scope and policy. In the Logging and Auditing chapter, the focus is on producing evidence of decisions, actions, outcomes, and transition conditions for that process.

Key material does not need to enter audits to prove rotation occurred. Needed information usually consists of key identifier, version, intended purpose, acting subject, status, and references to storable evidence.

In the security requirements module, the goal is translating key-management risks into measurable requirements linked to authorization, data protection, logging, and recovery. After this lesson, learners will be able to:

- Distinguish creating a new version, switching new usage, and retiring an old version.
- Specify audit events for each meaningful milestone.
- Design schemas free of key material or administrative credentials.
- Define evidence required to declare rotation complete within a specific scope.
- Test retries, partial failures, recovery, and historical verifiability.

## 2. Logical keys, versions, and usage purposes

### 2.1. One key name can represent multiple versions

Separate these concepts:

| Concept | Meaning | Secret-free example |
|---|---|---|
| Logical key | Managed object serving a specific purpose | `payment-record-encryption` |
| Key version | Specific version within the object's lifecycle | Version reference managed by registry |
| Alias or active reference | Name or pointer used to select a version | `current-encryption-version` |
| Key material | Actual cryptographic data | Never recorded in routine audits |
| Usage purpose | Operations and scope the key is permitted to serve | Encrypt, decrypt, sign, verify |

Changing an alias does not prove every consumer switched to the new version. Consumers may hold caches, static configurations, or stale credential copies.

Key names and IDs are also internal metadata requiring appropriate access permissions. Not being key material does not mean the entire key catalog and system relationships can be public.

### 2.2. Rotation is not a single identical operation for all key types

| Situation | What audits must distinguish |
|---|---|
| Data encryption key | Version used for new encryption vs. versions still needed to decrypt old data |
| Signing key | Version creating new signatures vs. info needed to verify historical signatures |
| Envelope encryption | Data encryption keys vs. key-encrypting keys; rewrapping differs from re-encrypting all data |
| Audit-protection key | Ability to verify history when the audit signing or encryption key itself changes |
| Application credentials | Switching credentials at issuer and consumer, plus revoking old values |

Do not infer that certificate renewal always creates new key material. Nor call a metadata change a key replacement if the system lacks evidence of it.

If a project module uses the term rotation for API credentials, document scope clearly. Avoid merging credentials, encryption keys, and signing keys into a single unexplainable event type.

## 3. States must bind to permitted operations

### 3.1. "Old key disabled" is an incomplete description

A version may no longer be permitted to encrypt new data while still needed to decrypt existing data. With asymmetric signing keys, the private key is no longer used for new signatures while public key info may remain needed for historical verification.

Therefore, schemas should capture both state transitions and purposes:

```text
v1: used for new data
  -> v2 prepared
  -> v2 selected for new operations
  -> confirm consumers switched to v2
  -> v1 blocked for new operations
  -> v1 serves only permitted historical needs
  -> retire remaining uses once conditions met
  -> schedule destruction or destroy per agreed lifecycle
```

This is an illustrative flow, not a mandatory state machine across all providers. Actual state names must map to verifiable meanings.

### 3.2. Separating control, observation, and conclusion

These three statements are not equivalent:

1. The orchestrator sent the command to switch the active version.
2. The key management system confirmed the change took effect at its boundary.
3. All in-scope consumers stopped using the old version for new operations.

Each statement requires different events and evidence. A successful HTTP response may confirm only command acceptance, depending on the API contract. Do not substitute it for effect confirmation.

Similarly, "scheduled for destruction" does not mean "destroyed." Audits must preserve the distinction and state the actual evidence level the system possesses, such as confirmation from the key management service. Do not claim to have verified physical destruction in an unobservable infrastructure.

## 4. Risks driving audit requirements

| ID | Condition and behavior | Potential consequence |
|---|---|---|
| R-KR-01 | Logging completion as soon as a new version is created | Consumers keep using old version while records show transition complete |
| R-KR-02 | Omitting requester, executor, or policy | Cannot separate legitimate changes from unauthorized actions |
| R-KR-03 | Logging admin responses or raw key objects | Key material, credentials, or sensitive data enter the audit store |
| R-KR-04 | Losing events between provider changes and app recording | Actual key state diverges from traceable history |
| R-KR-05 | Destroying old keys before checking data, backups, and historical needs | Loss of required decryption or verification capability |
| R-KR-06 | Retries or concurrent rotations mis-merged | Unclear which version is actually active or which operation failed |
| R-KR-07 | Rotating audit-protection keys while dropping old verification info | Unable to verify history or misinterprets integrity |
| R-KR-08 | Rollback re-enables a key suspected of compromise | Restores usability of an untrusted trust anchor |

Example causal scenario:

> When the create-new-version command succeeds, the orchestrator logs `KEY_ROTATION_COMPLETED` without confirming workers switched versions. Operators rely on that event to disable the old version, halting part of the write flow or rendering a backup unreadable under agreed recovery needs.

Remediation is not merely "log more." Fix the completion definition, consumer inventory, deactivation preconditions, and required evidence types.

## 5. Lifecycle event catalog

Names below are design examples, not standard events of any specific provider.

| Event | Fact to represent | What must not be inferred |
|---|---|---|
| `KEY_ROTATION_REQUESTED` | Request with source and scope received | Change already happened |
| `KEY_ROTATION_AUTHORIZED` | Request satisfied authorization and applicable approval conditions | New key already created |
| `KEY_VERSION_CREATED` | Authoritative source confirmed new version created | Consumers already using that version |
| `KEY_NEW_USE_ACTIVATION_CONFIRMED` | Version selected for new uses at stated boundary | All caches and consumers already switched |
| `KEY_CONSUMER_ADOPTION_CONFIRMED` | In-scope consumer has evidence of switching usage | Other consumers or historical data processed |
| `KEY_DATA_TRANSITION_PROGRESS` | A rewrap or migration scope has reconciliation results | All data completed |
| `KEY_OLD_USE_RESTRICTED` | Old version restricted for specific operations | Key material destroyed |
| `KEY_DESTRUCTION_SCHEDULED` | Scheduled destruction request accepted | Final destruction finished |
| `KEY_DESTRUCTION_CANCELLED` | Scheduled destruction cancelled under authority | Key auto-regains all old usage rights |
| `KEY_DESTRUCTION_CONFIRMED` | Destruction confirmed per source's evidence level | All copies outside source boundary observed |
| `KEY_ROTATION_FAILED` | A specific step failed | Prior steps definitely rolled back |
| `KEY_ROTATION_COMPLETED` | Completion criteria verified for declared scope | Every old key across all systems destroyed |

Not every project needs all types above. Select based on architecture and risk model while ensuring failed, cancelled, and indeterminate states are never turned into success.

Automated rotations also need provenance: executing service, applicable policy or schedule, schedule config changes, and relevant versions. Never assign a fake human username to system-executed actions.

## 6. Schema: who, which key, what action, and where is the evidence?

### 6.1. Fields with clear purposes

| Group | Illustrative fields | Trusted source |
|---|---|---|
| Contract | `schemaVersion`, `eventType` | Schema registry and managed producers |
| Correlation | `eventId`, `rotationId`, `operationId` | Orchestration state or source system |
| Subject | `initiatorRef`, `executorRef`, `actorType` | Verified auth and delegation context |
| Authority | `policyRevision`, `approvalRef`, `reasonCode` | Evaluation outcome and referenced record |
| Target | `keyRef`, `previousVersionRef`, `targetVersionRef` | Registry or authoritative source metadata |
| Scope | Tenant, environment, purpose, consumer group | Confirmed context, not solely client headers |
| Transition | Prior state, new state, and permitted operations | Outcome observed at right boundary |
| Outcome | `SUCCEEDED`, `FAILED`, `UNKNOWN`, and reason code | Safe mapping from actual outcome |
| Time | Occurrence time, observation or ingest time | Clock sources and per-field semantics |
| Evidence | Provider event ID, batch, or reconciliation record | Storage with appropriate access and content |

Initiator is the starting subject; executor is the principal making the call. Staff requesting rotation through a worker should not be logged as if the worker acted alone, nor pretend staff directly made every API call.

Additional approvals or separation of duties depend on action policy. When applicable, audits must link applied evidence; never fabricate approvals when a flow has no approval step.

### 6.2. Example confirmation of version switch for new operations

```json
{
  "schemaVersion": 1,
  "eventType": "KEY_NEW_USE_ACTIVATION_CONFIRMED",
  "eventId": "3fad334a-2e1b-4104-bd9a-7385d8672f33",
  "rotationId": "72e5221d-14f4-4aa9-9993-6c95a11e0e0d",
  "operationId": "activate-new-encryption-version",
  "initiatorRef": "usr-operations-17",
  "executorRef": "svc-key-rotation",
  "keyRef": "payment-record-encryption",
  "previousVersionRef": "version-004",
  "targetVersionRef": "version-005",
  "purpose": "ENCRYPT_NEW_DATA",
  "observationBoundary": "key-management-control-plane",
  "outcome": "SUCCEEDED",
  "reasonCode": "SCHEDULED_ROTATION",
  "policyRevision": "key-policy-r9",
  "occurredAt": "2026-11-27T04:20:00Z",
  "evidenceRef": "provider-event-fixture-81"
}
```

All values are synthetic data. The event confirms only the milestone at the stated control plane. Consumers not yet confirmed to have switched need separate status; never rename the event "system-wide complete."

`evidenceRef` must point to controlled evidence. Never embed URLs containing access tokens or full admin responses in this field.

### 6.3. Data prohibited in routine audits

- Plaintext key material, private keys, symmetric keys, or seeds.
- Credentials calling key management services, access tokens, cookies, and auth headers.
- Secrets embedded in config objects, exceptions, request dumps, or connection strings.
- Plaintext data to encrypt, signed payloads, or business data unnecessary for audit goals.
- Wrapped key blobs or key exports without dedicated purposes and appropriate handling policies.

An encrypted blob does not automatically become safe for broad-access logs. Avoid copying key materials or artifacts when only version references are needed.

Never hash secret keys yourself to create audit fingerprints. If fingerprints of public key info are needed, define source and purpose per project format. Registry metadata is usually preferable to letting loggers touch key material.

## 7. Java example: metadata-only activation confirmation DTO

This example uses Java 17+ and internal registry UUID references. It illustrates a narrow event: an authoritative source confirmed activation for new operations. It performs no cryptographic operations or real rotations.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class KeyRotationAudit {
    private KeyRotationAudit() {}

    public enum Purpose {
        ENCRYPT_NEW_DATA,
        CREATE_NEW_SIGNATURE
    }

    public enum EventType {
        KEY_NEW_USE_ACTIVATION_CONFIRMED
    }

    public record VersionRef(UUID keyRef, UUID versionRef) {
        public VersionRef {
            Objects.requireNonNull(keyRef);
            Objects.requireNonNull(versionRef);
        }
    }

    public record ConfirmedActivation(
        UUID rotationId,
        UUID initiatorRef,
        UUID executorRef,
        VersionRef previousVersion,
        VersionRef targetVersion,
        Purpose purpose,
        UUID evidenceRef,
        Instant occurredAt
    ) {
        public ConfirmedActivation {
            Objects.requireNonNull(rotationId);
            Objects.requireNonNull(initiatorRef);
            Objects.requireNonNull(executorRef);
            Objects.requireNonNull(previousVersion);
            Objects.requireNonNull(targetVersion);
            Objects.requireNonNull(purpose);
            Objects.requireNonNull(evidenceRef);
            Objects.requireNonNull(occurredAt);

            if (!previousVersion.keyRef().equals(targetVersion.keyRef())) {
                throw new IllegalArgumentException("KEY_SCOPE_MISMATCH");
            }
            if (previousVersion.versionRef().equals(targetVersion.versionRef())) {
                throw new IllegalArgumentException("VERSION_NOT_CHANGED");
            }
        }
    }

    public record ActivationEvent(
        int schemaVersion,
        EventType eventType,
        UUID eventId,
        ConfirmedActivation activation
    ) {}

    public static ActivationEvent create(
        UUID eventId,
        ConfirmedActivation activation
    ) {
        return new ActivationEvent(
            1,
            EventType.KEY_NEW_USE_ACTIVATION_CONFIRMED,
            Objects.requireNonNull(eventId),
            Objects.requireNonNull(activation)
        );
    }
}
```

Security-meaningful choices:

- Schema accepts no key objects, key bytes, credentials, or Throwables.
- Version and evidence identifiers are internal references, not authorizing data.
- Factory never generates new event IDs or timestamps per exporter retry.
- Purpose is restricted to new operations, preventing misinterpretation that the old key was destroyed.
- Both versions must belong to the same logical key in this illustrative model.

The name `ConfirmedActivation` does not prove the action occurred. Records must be built from source-verified evidence and bound to the right operation. Never deserialize user-submitted JSON and treat it as key-management confirmation.

Real schemas may add outcomes, policy revisions, environments, and observation boundaries per allowlist. If an event describes migrating between two distinct logical keys, use a separate contract rather than arbitrarily dropping scope checks to reuse the template.

## 8. When may rotation completion be logged?

### 8.1. Locking criteria by scope

An illustrative definition for an encryption key:

```text
Rotation is considered complete for the declared scope when:
  the new version is created and verified per policy;
  version selection for new operations has taken effect;
  all mandatory consumers in the catalog have transition evidence;
  the old version is blocked for new operations per policy;
  historical decryption, migration, and recovery needs have clear status;
  mandatory milestones have reconcilable audit evidence;
  remaining exceptions are properly authorized and not counted as passed.
```

If the completion definition does not require immediate old-version destruction, events must capture that distinction. Do not use a `completed = true` flag that leads readers to infer destruction as well.

"All consumers" must be a concrete set per catalog revision. Omitting a month-end job or restore environment can falsify overall conclusions even if all online consumers pass.

### 8.2. Data transition and key rotation are related yet distinct jobs

Changing the version used for new encryption does not automatically move old ciphertexts to the new version. Depending on architecture, old data may continue needing the old version, undergo re-encryption, or have data keys rewrapped.

In envelope encryption, rewrapping a data key under a new key-encrypting key does not mean all data was re-encrypted with a different data key. Audits must record exact operations, batches, scopes, and reconciliation evidence.

Do not count API calls as successfully migrated records if calls can retry or batches finish partially. Reconcile data states per the migration model.

### 8.3. Evidence that consumers switched

Evidence may include effective configuration, version chosen in synthetic operations, rollout status, and per-version usage metrics within authorized observation scope.

A single config check may not prove runtime cleared old caches. Conversely, seeing zero old-version usage over a short window does not prove a rarely run job switched. Combine evidence per inventory and relevant operational cycles.

Do not log every encrypted or signed payload just to prove new-version usage. Operation references and data-minimized metadata are usually more appropriate.

## 9. Event reliability and cross-system gaps

### 9.1. Designating authoritative sources

The orchestrator is authoritative on requests, progress, and coordination decisions. The key management system is authoritative on changes within its boundary. Consumers hold evidence on their own runtime configs or usage.

An aggregate event must state which source it relies upon. Never replace provider events with a "command sent" line, or elevate consumer self-claims into evidence exceeding what was observed.

Collectors must authenticate producers and restrict emitted event types. Audit readers must not forge destruction or activation confirmations as if from the key management source.

### 9.2. An outbox does not create transactions across providers

A local transaction can bind orchestration state to an outbox. However, operations in remote key management services usually sit outside that transaction.

```text
Record intent and operation ID
  -> call key management source per contract
  -> receive or query reconcilable outcome
  -> persist observed state and outbox
  -> deliver event to audit store
  -> reconcile source, orchestration, and audit states
```

If the process crashes after the source changed but before saving the outcome, the system needs query or reconciliation mechanisms. Never auto-log FAILED and assume the key did not change.

If the outcome cannot be verified, `UNKNOWN` is more meaningful than fake success or failure. Recovery must bind to the original operation, avoiding creating extra versions or uncontrolled state reversals.

### 9.3. Retries and concurrent changes

Preserve the event ID across redeliveries of the same logical event. A new operation retry may have its own attempt ID while remaining linked to the rotation ID and step.

Distinguish redelivering an event from re-executing a command. Deduplication in the audit store does not stop a rotation command from being invoked twice.

For concurrent rotations, enforce state preconditions or expected versions by design. A request prepared from v4 must not silently overwrite activation to v6 after another request moved v4 to v5 without conflict handling.

If using sequences or revisions, define issuer and scope. Timestamps alone do not guarantee causal ordering across multiple producers.

### 9.4. Audit unavailability

If policy requires durably recording intent before an administrative operation, do not execute the operation while that condition is unmet. If a durable outbox is accepted, a collector outage may pause delivery within agreed bounds.

For provider-initiated automatic rotations, the application may not control execution timing. Requirements then focus on source ingestion, gap detection, and practical reconciliation. Never claim ability to block operations at a boundary you do not control.

## 10. Protecting audit stores and historical data

### 10.1. Permissions on key-management history

Separate permissions to request rotation, execute, read audits, export, and manage retention per organizational needs. Producers typically need only scoped writes, not rights to modify stored history.

Administering one tenant does not automatically grant viewing key names, consumers, or incidents of another tenant. Audit search APIs must enforce scope rather than merely checking login status.

Append-only storage, tamper-resistant storage, or integrity verification mechanisms can support specific requirements. They do not prove content written by a compromised producer is true. Threat models must state who can create, modify, delete, or withhold events.

### 10.2. Rotating keys that protect audits themselves

If audits are signed, records must link to info sufficient to verify the exact key version and algorithm per contract. Rotating a new signing key does not re-verify history; old verification info must be managed per retention needs.

With asymmetric signatures, retaining suitable public key info enables historical verification without continuing to use the old private key for new signing. Do not generalize that approach to all MAC or symmetric-key mechanisms, where secret management models differ.

If audits are encrypted, discarding old decryption keys can render still-needed history unreadable. Reconcile data retention, re-encryption plans, and recovery before destruction.

### 10.3. Compromised keys alter how evidence is trusted

A mathematically valid signature does not prove it was created before key compromise. If someone else gained signing capability, they could forge additional data with valid signatures under that key.

Therefore, post-incident historical assessment requires policies on timestamps, independent storage roots, pre-existing evidence, and trust bounds. Keeping old public keys alone does not resolve all questions of record provenance and timing.

Audits for emergency rotation should link incidents, trust-level shift milestones, and history-handling decisions. Never silently alter old events to make them look signed by the new key.

## 11. Emergency rotation, rollback, and recovery

### 11.1. Emergencies differ from scheduled maintenance

Rotations due to suspected compromise may forbid keeping old-key overlap windows as in scheduled plans. Specify protection goals, consumer impact, and decision authority.

Do not use one fixed overlap duration for all key types. For old data or signatures, keeping decryption or verification capability depends on purpose and risk model. For access credentials, revocation carries different semantics.

Reason codes should separate maintenance, policy change, incident, and manual operation. Sensitive incident details can sit in restricted-access case files while audits keep appropriate references.

### 11.2. Rollbacks must create new history

If a version switch fails, record actual per-step states and corrective actions. Never delete prior activation events to make history appear unchanged.

Never roll back to a version marked untrusted just to restore service quickly. Recovery plans must satisfy currently active security conditions.

Once key material is destroyed in the source model, reverting may be impossible. Writing "rollback if needed" does not replace checking irreversible consequences beforehand.

### 11.3. Backups and recovery environments

Inventories must account for old data, backups, copies, unmigrated batches, and keys needed to read them. Restores may reintroduce configurations or ciphertexts using old versions.

Recovery drills must verify key usage conditions, current policies, and decryption or verification capability per agreed needs. Never auto-reenable old key usage rights simply because a restore errored.

Rotation does not delete data, and destroying a key does not automatically prove all data copies are unreadable. Also examine key versions, key copies, alternate wrapping paths, and decrypted data outside scope. All claims must stay within evidenced boundaries.

## 12. Sample acceptable security requirements set

The codes below are specification templates, not certification that any product complies.

| ID | Requirement | Evidence |
|---|---|---|
| KR-AUD-01 | Each rotation type has clear scope, purpose, versions, and completion criteria | Lifecycle contract and inventory revision |
| KR-AUD-02 | Request, confirmed effect, consumer adoption, and destruction distinguished by event semantics | Schema and state machine |
| KR-AUD-03 | Audits link initiator, executor, policy, and applicable authority evidence | Trusted context and delegation records |
| KR-AUD-04 | Events contain no key material, credentials, raw payloads, or uncontrolled exceptions | Canaries and checks across all in-scope sinks |
| KR-AUD-05 | Event ID stable across redeliveries; operations and rotations have distinct correlations | Retry, dedup, and reconciliation tests |
| KR-AUD-06 | Gaps between KMS source, orchestration, and audits have detection and UNKNOWN handling | Process-stop drills at milestones |
| KR-AUD-07 | Only authorized producers emit authoritative events; reads and exports match tenant or scope | Spoofed-source tests and permission matrix |
| KR-AUD-08 | Completion requires evidence for all mandatory consumers; unverified parts never count as passed | Inventory reconciliation, rollout, and runtime observation |
| KR-AUD-09 | Restricting or destroying old versions has evidence of data, historical, and recovery preconditions per policy | Migration results, backups, and restore drills |
| KR-AUD-10 | Failures, rollbacks, and emergency rotations preserve history with safe reasons | Partial-failure cases and synthetic incident files |
| KR-AUD-11 | Rotating audit-protection keys preserves required semantics, identifiers, and verifiability | Reading or verifying records pre- and post-rotation |
| KR-AUD-12 | Clock sources, retention, copies, and replays specified; latency and backlogs have observable signals | Effective configuration and reconciliation records |

### 12.1. Detailed specification for completion criteria

```text
Scope:
  Record encryption key and consumer set per finalized inventory revision.

Completion event:
  Emitted only after mandatory milestones have evidence.

Milestones:
  Target version confirmed at key management source.
  Mandatory consumers use target version for new operations.
  Prior version restricted to permitted uses per policy.
  Old data, migration, and backup status reconciled.
  Step audits traceable by rotation and operation IDs.

Must not be inferred:
  Creating a new version does not mean the entire rotation completed.
  Completing rotation does not mean the old version was destroyed.

Limits:
  Separately record unobserved consumers and sources lacking evidence.
```

If rotating for only one consumer group, scope names and conclusions must reflect that group. Never use local results as system-wide claims.

## 13. Testing with fixtures and fault injection

### 13.1. Using synthetic data

Fixtures may use synthetic key references, version references, and operation IDs. To test anti-leakage, place canaries holding zero real access rights in positions likely to carry secrets in test requests, responses, or exceptions.

Never put real key material into log environments just to see if filters work. Lifecycle tests using test keys must respect project environments and boundaries; this lesson never requires touching production keys.

### 13.2. Illustrative test matrix

| Case | Trigger condition | Pass condition |
|---|---|---|
| TC-KR-01 | Normal rotation within fixture scope | Milestones have accurate semantics, actors, versions, and linkable evidence |
| TC-KR-02 | Version creation succeeds without activation | No completed event emitted merely because new version exists |
| TC-KR-03 | Activation confirmed while one consumer has not switched | Incomplete state or exception accurately reflects policy |
| TC-KR-04 | Source changes state then process crashes before saving outcome | Recovery reconciles accurately without pretending operation never occurred |
| TC-KR-05 | Timeout leaves outcome indeterminate | UNKNOWN recorded with verification mechanism; no blind command retries |
| TC-KR-06 | Redelivering same event or retrying attempt | Event dedup not confused with operation state |
| TC-KR-07 | Two concurrent rotations expecting same active version | Conflict handled; audit does not mask competing changes |
| TC-KR-08 | Collector stops or backlog fills | Behavior matches committed durability; lost or pending data signals emitted |
| TC-KR-09 | Canary inside key object, credential, or exception cause | No canaries emitted to prohibited sinks |
| TC-KR-10 | Unauthorized user or producer emits confirmation event | Cannot forge authoritative events |
| TC-KR-11 | Different tenant or role searches and exports | Cannot read metadata or evidence outside scope |
| TC-KR-12 | Schedule destruction, cancel schedule, then confirm destruction | States separated; scheduled destruction not called destroyed |
| TC-KR-13 | Backups or old data still need previous version | Historical conditions not skipped during restriction or destruction |
| TC-KR-14 | Emergency rotation and proposed rollback to untrusted version | Never auto-restores use of that version; decision traceable |
| TC-KR-15 | Audit-protection key rotates | Reading or verifying history meets contract without altering original IDs or timestamps |
| TC-KR-16 | Replaying or restoring events with old metadata | Not treated as new rotation; preserves order and inference bounds |

### 13.3. Oracles must verify both events and state

Do not just look for a `KEY_ROTATION_COMPLETED` line. Reconcile source state, orchestration, consumers, and historical evidence per case conditions.

For post-change timeout cases, prove the source actually changed before dropping the response. If the command never reached the source, that is a pre-effect failure and does not test the post-effect UNKNOWN branch.

For anti-leakage cases, verify the exporter actually ran and check exception formatters and secondary sinks in the catalog. Not seeing a canary in the central store immediately is insufficient if the pipeline lags or sampling dropped events.

Cases concluding destruction or recoverability must state actual evidence levels. Key management confirmation and data-read tests are different evidence types; never substitute one with a generic status.

## 14. Operations and lifecycle reconciliation

Useful signals may include rotations pending beyond policy limits, unconfirmed consumers, new operations still using old versions, source events unmatched in audits, unresolved UNKNOWNs, and export backlogs.

Set thresholds per project needs. Never use an arbitrary rotation schedule or overlap duration as a universal rule for all key types and environments.

Metrics should use event groups, step types, or statuses with controlled value sets. Rotation IDs and key reference details usually fit better in separately authorized searchable logs rather than becoming unbounded metric labels.

Reconciliation must know metric provenance. "No old-key usage observed" could mean zero workload, missing collectors, or an unobserved consumer—not always completed migration.

When providers or policies auto-rotate, verify schedule changes, automation configs, and outcome events. An existing schedule does not prove the scheduled run succeeded.

## 15. Traceability from risks to acceptance criteria

An illustrative chain:

```text
R-KR-01: new version creation mistakenly logged as rotation completed
  -> KR-AUD-01, KR-AUD-02, KR-AUD-08
  -> state machine separating creation, activation, and adoption
  -> consumer inventory and completed criteria
  -> TC-KR-01, TC-KR-02, TC-KR-03
  -> source metadata, rollout outcomes, and runtime observation
  -> conclusion within scope of finalized build, policy, and inventory
```

Acceptance records need build, schema version, policy, consumer inventory, event collection config, executed cases, and observation limits. Evidence references must not become secret-download paths for audit readers.

A measurable criterion might be:

> For the keys, purposes, and consumers in acceptance scope, every mandatory state transition has a schema- and source-valid logical event; partial-failure cases produce no false completion conclusions; zero canary secrets appear in prohibited sinks; source states and audit records reconcile within the agreed window. Unverified portions are recorded separately and never counted as PASS.

This conclusion holds within the evidenced scope. It does not assert every key copy, unlisted consumer, or physical operation outside the boundary has been verified.

## 16. Specification exercise for a payment system

A system uses one key to protect payment record data keys and another to sign audits. A rotation job creates a new version, switches the alias, and logs one line "done." One worker caches the old version, backups have not undergone restore drills, and the exporter may deliver duplicate events. Support teams have broad log-read permissions but no key-management permissions.

Build a specification covering:

1. Distinguish the two key types, logical keys, versions, and protected operations.
2. State machine and completion criteria for each rotation scope.
3. Event catalog separating request, activation, adoption, rewrap, and destruction.
4. Schema with initiator, executor, version, policy, outcome, and secret-free evidence.
5. Handling when the source changed yet the application has not recorded the outcome.
6. Rules for retries, event IDs, operation IDs, and concurrent rotation conflicts.
7. Old-key restriction conditions, backup needs, and historical audit verifiability.
8. Read, write, export, and evidence-reference permissions for the support team.
9. Test matrix covering unswitched consumers, timeouts, canary secrets, and replays.
10. Reconciliation record detailing what was verified, what remains UNKNOWN, and assigned owners.

Results should allow others to reconstruct who changed what, at which boundary, which evidence confirmed the effect, and why a rotation cycle was deemed complete, while actual key data stays outside routine audit streams.
