# Controlled key-state transitions in the key lifecycle

## 1. What is a controlled key-state transition?

**Controlled key-state transition** is changing the usage state or trust level of a cryptographic key **only when predefined security, business, operational, and audit conditions are satisfied**.

For example, an AES key currently encrypting new data can transition from **ACTIVE** to **RETIRED** after the system creates a replacement key. The old key must no longer encrypt new data, yet may need to serve **historical data decryption** during a permitted period. Conversely, if a key is exposed, the system must block usage and remediate impact under an **emergency workflow**, rather than merely swapping a label in a database.

This is a core topic of the **Key lifecycle** chapter in the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module. It binds **key generation, provisioning, storage, usage, rotation, revocation, and destruction** to symmetric cryptography, asymmetric cryptography, digital signatures, **KMS/HSM**, envelope encryption, IAM, and auditing.

~~~text
Generate key material ----> Assign purpose + policy
                                 |
                                 v
                             PRE_ACTIVE
                                 |
                        Readiness checks
                                 |
                                 v
                               ACTIVE
                                 |
                         Controlled change
                                 |
                  +--------------+---------------+
                  |              |               |
                  v              v               v
              SUSPENDED        RETIRED         REVOKED
                  |              |               |
                  +--------------+---------------+
                                 |
                       Handle dependencies
                                 |
                                 v
                        PENDING_DELETION
                                 |
                   Confirm actual destruction
                                 |
                                 v
                             DESTROYED
~~~

**Distinguish three things:**

1. **Governance state** recorded by the system (e.g., ACTIVE, RETIRED).
2. **Technical state** enforced by KMS/HSM (e.g., enabled, disabled, pending deletion).
3. **Trust state at consumers or verifiers** (e.g., clients still accepting old certificates, JWKS, or cached public keys).

These three **do not synchronize automatically**. A sound design must verify all three before concluding a state transition is complete.

> **Scope note:** The states and rules below are a **reference model for designing state machines**, not a mandatory state-name list across all standards or KMS providers. State names, reversibility, and API semantics must be mapped to the concrete system.

## 2. Why can you not just edit the status field?

Suppose a database contains:

~~~yaml
keyId: payments-kek
version: v3
algorithm: AES-256
state: ACTIVE
~~~

An operator updates it directly to:

~~~yaml
state: DESTROYED
~~~

Yet the key material still resides in KMS and services still hold permission to **Decrypt/Unwrap**. The governance system claims the key is destroyed while the key **remains usable**. The reverse case is worse: KMS deletes the KEK while many DEKs remain protected solely by that key, rendering historical data undecryptable.

Common failures when mutating status without controls:

- **Unverified permissions:** ordinary services can self-activate, revoke, or delete keys.
- **Unchecked preconditions:** deleting a KEK while dependent encrypted DEKs remain.
- **Uncoordinated applications:** new signing key becomes ACTIVE before verifiers receive the new public key.
- **Unhandled race conditions:** two concurrent requests overwrite each other's state.
- **Uncontrolled caches:** a key is REVOKED yet some apps keep using old aliases or trust stores.
- **Missing evidence:** unknown who approved the state transition, why, and when.
- **No recovery plan:** an irreversible deletion runs before checking backups.

Therefore, a transition needs at minimum **source state, target state, allowed conditions, actor identity, approval evidence, technical changes, auditing, and postcondition verification**.

## 3. Common states in the key lifecycle

You can define a state machine at the **key material/version** level, for example:

| State | Operational meaning | Typical operations |
|---|---|---|
| **PRE_ACTIVE** | Key material generated/imported and registered, not yet authorized for official use | Verification/provisioning per permissions only; no production Encrypt or Sign yet |
| **ACTIVE** | Within approved usage window | Encrypt, Decrypt, Sign, Verify, Wrap, Unwrap per key usage and IAM |
| **SUSPENDED** | Temporarily paused due to suspicion, bug, or maintenance | Block sensitive operations per policy; await follow-up decision |
| **RETIRED** | Stopped creating new data/signatures, yet may serve controlled historical needs | Usually blocks new Encrypt/Sign/Wrap; may allow legacy Decrypt/Verify/Unwrap |
| **REVOKED** | Usage rights or trust in the key withdrawn, usually due to risk/incident | Block new operations; handle history per incident workflow and trust policy |
| **PENDING_DELETION** | Key entered destruction workflow, awaiting confirmed completion | Disallow normal use; monitor deadlines and dependencies |
| **DESTROYED** | Key material destruction confirmed by evidence from the protection mechanism | No further operations depending on that private/symmetric key material |

### 3.1. State is system policy, not every device capability

A KMS may expose only states like **enabled, disabled, pending deletion**. An application may need to distinguish **SUSPENDED** from **RETIRED** and **REVOKED**, even when KMS represents all of them as disabled. Therefore:

- Store **business lifecycle state** in a controlled registry.
- Store **KMS provider state** and reconcile against reality.
- Enforce **permissions in KMS/HSM**, not just UI rejections.
- For public keys, track **trust distribution/certificate revocation** at verifiers too.

**REVOKED does not necessarily mean DESTROYED.** A revoked key may need to stay isolated during investigation or controlled recovery decryption. Conversely, destroying a key may not erase already-stolen copies.

### 3.2. Is Compromised a state or a reason?

A system may add a **COMPROMISED** state. In this lesson's model, **compromise is recorded as a security reason/event** and the key transitions to **REVOKED** to represent enforced behavior.

Example:

~~~yaml
keyId: signing-invoices
materialVersion: v4
state: REVOKED
reasonCode: SUSPECTED_COMPROMISE
incidentId: SEC-241
~~~

This helps avoid confusing "investigating an exposed key" with "all permissions locked." If a system chooses a dedicated COMPROMISED state, it must define **which operations are blocked immediately** and how it relates to REVOKED.

## 4. Recommended state transition diagram

~~~mermaid
stateDiagram-v2
    [*] --> PRE_ACTIVE: Generate / Import
    PRE_ACTIVE --> ACTIVE: Activate with approval
    PRE_ACTIVE --> PENDING_DELETION: Destroy before activation

    ACTIVE --> SUSPENDED: Emergency/temporary suspend
    SUSPENDED --> ACTIVE: Resume after re-evaluation

    ACTIVE --> RETIRED: Switch to replacement version
    SUSPENDED --> RETIRED: Permanently retire
    ACTIVE --> REVOKED: Revoke / compromise
    SUSPENDED --> REVOKED: Risk confirmed
    RETIRED --> REVOKED: Old key exposure detected

    RETIRED --> PENDING_DELETION: Retention and dependencies ended
    REVOKED --> PENDING_DELETION: Incident / dependencies handled
    PENDING_DELETION --> DESTROYED: KMS confirms destruction
    DESTROYED --> [*]
~~~

Main transitions:

| From | To | Use case |
|---|---|---|
| PRE_ACTIVE | ACTIVE | Activate a ready key |
| PRE_ACTIVE | PENDING_DELETION | Destroy a mistakenly created/never-activated key |
| ACTIVE | SUSPENDED | Temporarily pause on suspicion or operational incident |
| SUSPENDED | ACTIVE | Restore after risk is addressed and approved |
| ACTIVE/SUSPENDED | RETIRED | Stop using for new creation, move to replacement key |
| ACTIVE/SUSPENDED/RETIRED | REVOKED | Revoke due to compromise, policy violation, or trust decision |
| RETIRED/REVOKED | PENDING_DELETION | Data/evidence inventoried and destruction eligible |
| PENDING_DELETION | DESTROYED | Key material destruction evidence from management mechanism |

**There is no transition from DESTROYED back to ACTIVE.** If material was truly destroyed, wanting a new key requires **Generating** a new version/material.

**There is no REVOKED → ACTIVE** in this reference state machine, to prevent accidentally re-trusting a key marked risky. If business requires reconsideration, use a dedicated recovery workflow with evidence, replace the key, or adopt another approved model; never mutate status directly.

Some KMS platforms support **canceling scheduled deletion** within a grace window. The reference model intentionally **disallows automatic cancellation**, because reversibility depends on provider, pre-deletion state, and approval workflow. If supported, model the transition and preserve history explicitly, never treating cancel as ACTIVATE.

## 5. Control conditions (transition guards)

A **guard** is a mandatory condition before permitting a transition. A guard is not just an edge from state A to B, but **a set of evidence and authorization decisions**.

| Transition | Typical guards |
|---|---|
| **PRE_ACTIVE → ACTIVE** | Valid key material; algorithm/usage permitted; IAM ready; public key/certificate distributed if needed; technical checks passed; owner approved |
| **ACTIVE → SUSPENDED** | Principal authorized to suspend; reason/incident; sensitive operations blocked; effective timestamp recorded |
| **SUSPENDED → ACTIVE** | Risk resolved; key material, policy, and audit re-verified; authoritative approval; no unresolved compromise |
| **ACTIVE → RETIRED** | Replacement key operational; writers/signers switched; readers/verifiers can handle historical version; no new creation using old key |
| **ACTIVE/RETIRED → REVOKED** | Revocation decision or incident exists; key/principals isolated; propagation plan to verifiers; incident/audit evidence |
| **RETIRED/REVOKED → PENDING_DELETION** | Inventoried dependent DEKs/ciphertexts, backups, tokens, and signatures; retention expired; destruction approved; destruction breaks no valid data |
| **PENDING_DELETION → DESTROYED** | Provider/HSM confirmed completion; backups and copies in managed scope handled; audit logged; zero permissions left on key material |

### 5.1. Must emergency revocation wait for full approvers?

**Not necessarily.** During a key compromise incident, waiting for standard approval workflows can escalate risk. A design can permit **break-glass** to block dangerous operations immediately, accompanied by:

- Recorded emergency identity and reason.
- Tightly scoped break-glass permissions with strong authentication.
- Mandatory post-facto approval and investigation.
- Tracking trust withdrawal/client synchronization through completion.

Conversely, **irreversible key destruction** normally requires stricter guards, such as multi-tier approval and dependency checks.

### 5.2. Guards must rely on evidence from trusted systems

Never accept a request like:

~~~json
{
  "targetState": "DESTROYED",
  "dependenciesCleared": true,
  "approved": true
}
~~~

and blindly trust two caller-supplied booleans. **`dependenciesCleared`** must be **computed or confirmed from inventory**, approvals must come from a trusted IAM/workflow system, and actual destruction must be confirmed by KMS/HSM.

## 6. Usage permission matrix by state

The table shows a **conservative default policy**; each system must tailor it by key usage, key type, and legal rules.

| State | New Encrypt / Wrap | New Sign | Historical Decrypt / Unwrap | Historical signature Verify |
|---|---|---|---|---|
| PRE_ACTIVE | No | No | No | Controlled testing only |
| ACTIVE | Yes, if IAM allows | Yes, if IAM allows | Yes, per permissions | Yes, after trust checks |
| SUSPENDED | No | No | Blocked by default; recovery exception if approved | Depends on trust policy |
| RETIRED | No | No | May allow to read old data | May allow per timestamp and evidence |
| REVOKED | No | No | Controlled rescue/forensic workflow only if allowed | Never accept blindly; assess time and trust |
| PENDING_DELETION | No | No | No by default; resolve dependencies before scheduling | Only public keys/evidence still permitted by policy |
| DESTROYED | No | No | No, if private/symmetric material destroyed | Public keys/historical evidence may remain stored |

**Special note:** Verifying digital signatures can use the **public key**, so disabling/destroying the private signing key **does not invalidate the mathematical equation for old signatures**. Deciding to trust a signature still requires certificates, revocation status, trusted timestamps, purpose, and retention rules.

For **DEKs/KEKs**, decrypting past data requires the key material or unwrap capability. Destroying DEKs/KEKs while dependent ciphertexts remain can make data unrecoverable.

### 6.1. Originator-use and recipient-use periods

Two usage spans can be distinguished:

- **Originator-use period:** time permitted to create new cryptographic protections, e.g., **Encrypt, Sign, or Wrap**.
- **Recipient-use period:** time permitted to process previously protected data, e.g., **Decrypt, Unwrap, or Verify** per policy.

In this model, **ACTIVE** usually covers originator-use. **RETIRED** may continue recipient-use, yet this must be applied specifically per algorithm, object, and risk. Never assume RETIRED makes every operation valid.

## 7. Managing state per key material version

Suppose alias **payments-kek** previously referenced KEK v2 and later switched to KEK v3.

~~~text
Alias: payments-kek
  |
  +--> v2: RETIRED (unwrap authorized historical encrypted DEKs only)
  |
  +--> v3: ACTIVE  (wrap new DEKs)
~~~

**An alias is a logical pointer, not proof key material changed.** Pointing an alias to a new ID while both objects still hold identical key material fails to reduce risk if the old key leaks.

To avoid drift:

1. Manage **materialVersion** independently of aliases.
2. Record exact key reference and version alongside ciphertexts, encrypted DEKs, or signatures.
3. Use the **exact version** when checking dependencies and investigating incidents.
4. Separate the state of the **old version** from the state of the **new version**.
5. Check policies at both **alias resolution** and actual execution permissions inside KMS.

### 7.1. Logical state differs from a version's state

An alias may be "ACTIVE" because v3 is ready, while v2 is RETIRED or REVOKED. Never store a single field on an alias and assume it describes all material versions.

An illustrative record:

~~~yaml
# Illustrative data; not a KMS provider schema
keyId: payments-kek
materialVersion: v3
algorithm: AES-256-KEY-WRAP
owner: payment-platform
tenantScope: production
purpose: wrap-data-keys
lifecycleState: ACTIVE
kmsKeyRef: provider/key/material-v3
stateRevision: 17
policyVersion: 4
createdAt: "2026-11-20T09:00:00Z"
activatedAt: "2026-11-22T10:00:00Z"
~~~

**stateRevision** supports concurrency control; **policyVersion** indicates which policy applied when state changed.

## 8. Activating a key (PRE_ACTIVE → ACTIVE)

**Activation** is the decision permitting a key to execute approved production operations. Never let GenerateKey automatically activate and grant broad permissions to every workload if the architecture requires separate review.

Reference flow:

~~~mermaid
sequenceDiagram
    participant O as Operator / Workflow
    participant R as Key Registry
    participant K as KMS/HSM
    participant C as Consumer / Verifier
    O->>R: Request activate(key v3, expectedRevision)
    R->>R: Check IAM, policy, owner, readiness
    R->>K: Check key material/usage/state
    K-->>R: Key ready
    R->>C: Check reference/public key distribution
    C-->>R: Consumer ready
    R->>R: Commit transition by revision
    R-->>O: ACTIVE + audit event
~~~

Before transitioning to ACTIVE, verify:

- Key has right algorithm, length/curve, origin, and **key usage**.
- Secret was not exposed during generation/import.
- **Encrypt, Sign, Wrap...** permissions are scoped to workload/environment.
- If a signing key, public key/certificate has a trusted source and verifiers are ready.
- If a KEK, applications and contexts needing wrap/unwrap have been tested.
- System-level auditing and monitoring are active.

**Not every new key needs publishing to verifiers.** Public-key provisioning is a guard for corresponding signing/asymmetric keys; symmetric DEKs have no public verification key.

## 9. Controlled rotation: ACTIVE → RETIRED

**Rotation is not merely changing a status value, but shifting traffic or duties to new key material.**

~~~mermaid
flowchart TD
    A["Key v1 ACTIVE"] --> B["Generate v2 PRE_ACTIVE"]
    B --> C["Grant permissions + check provider and consumers"]
    C --> D["Activate v2"]
    D --> E["Switch writers/signers to v2"]
    E --> F{"Zero new-creation ops left with v1?"}
    F -->|No| G["Monitor and migrate legacy workloads"]
    G --> F
    F -->|Yes| H["Retire v1"]
    H --> I["Read/verify historical data per policy"]
    I --> J["Inventory for destruction when eligible"]
~~~

Key steps:

1. **Generate genuinely fresh material** and assign a new version.
2. Prepare applications to accept the new version, including signature verifiers and legacy data readers.
3. Switch **new Encrypt/Sign/Wrap** to the new key via controlled configuration.
4. Verify no producers still use the old key, including un-updated workers, batch jobs, retry queues, and deployment regions.
5. Transition the old key to **RETIRED** to block new creation.
6. Retain capability to process old data/signatures per cryptoperiod and retention policy.
7. Check destruction eligibility later.

### 9.1. KEK rotation vs. DEK rotation

- For a **KEK**, you can **rewrap encrypted DEKs** under the new KEK without re-encrypting plaintext data if the DEK is uncompromised and the design supports it.
- For a **DEK**, changing key material usually requires **re-encrypting data** with the new DEK.
- For a **signing key**, publish the new public key/certificate; historical signatures may continue to be checked via old evidence per policy.

If a DEK was compromised, rewrapping alone does not fix the incident: an adversary may hold a copy of the old plaintext DEK.

### 9.2. Never use retire to handle an active compromise

**RETIRED** fits planned transitions while material remains trusted within historical scope. When a key is stolen or suspected exposed, use **SUSPENDED/REVOKED** and incident procedures—not merely RETIRED while leaving all apps free to decrypt/unwrap.

## 10. SUSPENDED: temporary pause and safe restoration

The **SUSPENDED** state helps block threats immediately when evidence is not yet sufficient to conclude compromise.

Examples:

- Monitoring detects anomalous **Decrypt/Unwrap** volume from a workload.
- HSM reports a configuration error or risk of improper key operations.
- A principal permitted to Sign is suspected compromised.
- An operational incident requires pausing while assessing.

**SUSPEND flow:**

1. Record incident/operational reason.
2. Block sensitive operations at **KMS/HSM/policy**, not just hiding a UI button.
3. Update registry state and version, write audit.
4. Notify producers/consumers without leaking secrets.
5. Monitor propagation across policies, caches, and active sessions.

**RESUME flow:**

1. Prove the cause was resolved with no unresolved compromise.
2. Inspect key material, provider, IAM, and anomalous activity.
3. Obtain procedural approval; require an independent approver if risk demands.
4. Restore least-privilege rights and verify in both registry and KMS.
5. Audit the restoration, evidence, and policy changes.

**Do not allow RESUME if the key was REVOKED for compromise** in this reference state machine. Generating a new key is safer whenever old material cannot be trusted.

## 11. REVOKED: withdrawing usage rights and trust

**Revocation** is the decision to **withdraw usage rights or withdraw trust** in a key. It may occur when a private signing key leaks, a KEK is stolen, IAM is abused, or an algorithm/config is banned.

### 11.1. Distinguish revoke, disable, and delete

| Action | Target impacted | Sufficient to stop an adversary? |
|---|---|---|
| **Disable key in KMS** | Calls through that KMS API | No if the adversary holds a plaintext key copy |
| **Revoke certificate/trust** | Verifiers that actually refresh and enforce revocation info | Not immediately if caches/offline clients have not updated |
| **Revoke IAM principal** | Invocation rights of that identity in effective IAM domain | Does not erase key material or already-exfiltrated data |
| **Destroy key material** | Copies inside KMS/HSM destruction scope | Not guaranteed to erase previously exported/leaked copies |
| **Invalidate tokens/sessions** | Sessions and credentials in systems supporting revocation | Depends on verification mechanisms at each service |

Therefore, a **REVOKED status in the registry** does not automatically mean the incident is fully contained. Verify **real enforcement** of API blocks and trust updates.

### 11.2. Emergency revocation workflow

~~~mermaid
flowchart TD
    I["Detect incident or compromise"] --> S["Block Sign/Encrypt/Decrypt per scope"]
    S --> R["Mark REVOKED + incident ID"]
    R --> N["Generate replacement key from trusted source"]
    N --> T["Update public trust/KEK/DEK and clients"]
    T --> V["Verify all consumers, caches, regions"]
    V --> D["Investigate affected data/signatures/sessions"]
    D --> E["Decide retention, recovery, and destruction"]
~~~

**Old signatures** may still verify mathematically. Continuing to accept them requires checking **trusted timestamps, certificate status at signing time, issuance evidence, and legal/business rules**. Never automatically declare all historical signatures forged or blindly trustworthy.

**Data encrypted with a compromised DEK** may already have been copied and decrypted. Generating a new DEK protects future data, yet **cannot restore lost confidentiality**.

## 12. PENDING_DELETION and DESTROYED: conditional destruction

Destroying key material can be **irreversible** and cause valid data loss. Hence transitioning to **PENDING_DELETION** must rely on dependency checks, retention checks, and approval authority.

### 12.1. Before scheduling destruction

For **KEKs**:

- Found all dependent encrypted DEKs?
- Rewrapped or resolved their recovery paths?
- Do backups/archives in other regions still require the KEK?
- Is there a disaster recovery restore plan?

For **DEKs**:

- Has data under the DEK been lawfully deleted, re-encrypted, or reached crypto-shredding eligibility?
- Are any data/forensic/backup retention duties still active?

For **private signing keys**:

- Stopped new signing, revoked Sign rights, and switched to the new key?
- Must public keys, certificates, CRL/OCSP/timestamps, or other evidence be retained to verify old documents?
- Must private key backups be handled per policy?

**Crypto-shredding** renders encrypted data undecryptable by destroying the sole remaining key material allowing decryption, yet works only if **no key copies, plaintext copies, or recovery paths** exist outside the destruction scope.

### 12.2. When can it be marked DESTROYED?

Only after obtaining appropriate evidence:

1. KMS/HSM or protection mechanism confirms **key material destruction** across managed locations.
2. Handling of backups/copies is documented and policy-compliant.
3. Registry records timestamp, target, version, decision, and destruction evidence.
4. No applications can invoke operations requiring the destroyed material via normal paths.
5. Forensics/recovery teams note unverifiable limits, e.g., **already-stolen copies cannot be "remotely destroyed."**

Never call ScheduleDelete and **mark DESTROYED immediately**. In many services, **scheduling deletion** and **actual deletion** happen at different times. Some platforms support canceling schedules, which must follow vetted policy and state models.

## 13. Synchronizing the state machine with KMS/HSM

Real systems typically have two control layers:

- **Control plane:** state registry, approval workflows, IAM, incident management, auditing.
- **Data plane:** KMS/HSM or crypto provider actually allowing or denying Encrypt, Decrypt, Sign, Unwrap.

If the registry says REVOKED while workloads still hold credentials calling KMS Decrypt directly, revocation has not taken effect. Conversely, KMS disabling a key while the registry still shows ACTIVE can break apps and obscure incidents.

~~~mermaid
flowchart TD
    U["Transition request"] --> W["IAM, guards, and approvals"]
    W --> I["Transition intent / operation ID"]
    I --> P["Apply policy or change state at KMS/HSM"]
    P --> O["Read observed provider state"]
    O --> C{"Postconditions met?"}
    C -->|Yes| R["Finalize registry + audit"]
    C -->|Not yet| E["Fail-safe, retry, and reconciliation"]
    E --> O
    R --> N["Notify consumers / verifiers"]
    N --> V["Confirm propagation"]
~~~

### 13.1. Desired state and observed state

| Field | Example | Meaning |
|---|---|---|
| **desiredLifecycleState** | REVOKED | State required by policy |
| **observedProviderState** | DISABLED | What KMS/HSM actually reports |
| **transitionPhase** | APPLYING, VERIFYING, COMPLETED, FAILED | Workflow progress |
| **transitionId** | op-20261128-001 | Idempotency identifier |
| **stateRevision** | 27 | Version preventing concurrent overwrites |
| **lastReconciledAt** | 2026-11-28T02:10:00Z | Last provider read time |
| **trustPropagationState** | IN_PROGRESS | Verifier update progress, if applicable |

Never assign `observedProviderState` equal to `desiredLifecycleState` by assumption. Observed values must come from authoritative APIs/evidence, never guessed.

### 13.2. Provider states do not map one-to-one

A *reference* mapping:

~~~text
Business lifecycle      KMS/provider
-----------------------------------------------------
PRE_ACTIVE              Key exists, no usage granted yet
ACTIVE                  Enabled + least-privilege permissions
SUSPENDED               Disabled or deny policy
RETIRED                 Deny new Encrypt/Sign, may keep legacy Decrypt
REVOKED                 Deny + withdraw trust at verifiers
PENDING_DELETION        Schedule deletion and deny usage
DESTROYED               Confirmed key material destruction
~~~

This is not a promise that every provider supports all policies above. If KMS cannot separate Encrypt from Decrypt permissions, the architecture must adjust key partitioning, add an execution layer, or select a suitable provider.

### 13.3. Fail-safe when the two layers diverge

During incidents, prioritize **blocking unsafe usage**. When transitioning ACTIVE to REVOKED, workflows should block operations at gateways and IAM/KMS as early as possible, then verify all critical invocation paths are denied.

If PRE_ACTIVE is activating while trust stores/consumers are unready, **do not mark ACTIVE complete** just because KMS reports enabled. Keep the operation in progress and reconcile.

## 14. Concurrency, idempotency, and distributed updates

Multiple operators and workers may act concurrently on one key version:

- Operator A requests planned ACTIVE → RETIRED.
- Incident responder requests ACTIVE → REVOKED.
- An old worker retries an ACTIVATE command from stale state.
- Consumers cache old aliases or policies.

Without control, a stale rotation command can overwrite REVOKED and reopen a dangerous key.

### 14.1. Optimistic locking with stateRevision

Every transition must specify **`expectedRevision`**. Update only when state and revision match:

~~~sql
-- Illustrative SQL; syntax varies by database.
UPDATE key_registry
SET lifecycle_state = :target_state,
    state_revision = state_revision + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE key_id = :key_id
  AND material_version = :material_version
  AND lifecycle_state = :expected_state
  AND state_revision = :expected_revision;
~~~

If **0** rows update, the request must **re-read and re-evaluate all guards**, never dropping the WHERE clause to overwrite blindly.

### 14.2. Idempotency

Every request should carry a stable **`operationId`/`idempotencyKey`**. Retrying with the same ID must return the recorded outcome or resume the in-progress action, never scheduling deletion twice or creating duplicate key versions.

~~~json
{
  "operationId": "op-key-20261128-001",
  "keyId": "payments-kek",
  "materialVersion": "v3",
  "fromState": "ACTIVE",
  "toState": "REVOKED",
  "expectedRevision": 27,
  "reasonCode": "SUSPECTED_COMPROMISE",
  "incidentId": "SEC-241"
}
~~~

**Idempotency does not automatically turn multiple systems into an exactly-once transaction.** Retrying a provider API needs state readback, postcondition checks, or operationId locking per platform behavior.

### 14.3. KMS and database rarely share an ACID transaction

A `DisableKey` call in KMS and an `UPDATE` in DB are not automatically atomic. Reference handling:

1. Write **transition intent** with operation ID, revision, and phase in DB.
2. Block dangerous usages at execution gates when transitioning to reduced permissions.
3. Call KMS/HSM API under safe retry rules.
4. Re-read provider to confirm observed state.
5. Commit/finalize state and write an **outbox event** in one local transaction where possible.
6. Reconciler catches operations stuck too long in APPLYING/VERIFYING.
7. On conflict with an incident REVOKED state, forbid old workflows from accidentally restoring usage.

### 14.4. Stale events and fencing

Message buses may redeliver or reorder events. Consumers must compare **`stateRevision`/`materialVersion`** and discard older events.

When multiple workers coordinate, use a **fencing token** or trusted lease to prevent a deposed worker from applying stale actions. For instance, an ACTIVATE worker holding revision 10 cannot re-enable a key after an incident REVOKED it at revision 11.

## 15. IAM, separation of duties, and break-glass controls

| Action | Application | Key operator | Security approver | Incident responder | Auditor |
|---|---|---|---|---|---|
| Request Generate/Activate | May request | May execute per policy | May approve | Per permissions | View only |
| Activate | Not unilaterally | Per approval | Approves when needed | When authorized | View only |
| Emergency suspend | Report incident | Per permissions | Per permissions | May break-glass | View only |
| Resume | Not unilaterally | After re-evaluation | Approves if needed | Proposes | View only |
| Retire | Per workflow | Executes | Approves if needed | May propose | View only |
| Revoke | Not unilaterally | Per policy | Approves/post-reviews | May emergency-block | View only |
| Schedule destruction | Not unilaterally | After inventory | Independent approval | May request | View only |
| Confirm destroyed | Never self-assign | Based on provider | Confirms per policy | Per role | Inspect evidence |

**Separation of duties** prevents one person from creating a key, self-approving, destroying the key, and deleting audits. **Irreversible** actions may require dual control.

However, **stopping an actively exposed key** must not be delayed by routine destruction bureaucracy. **Break-glass** can block immediately with scoped rights, strong identity, auditing, and mandatory post-review.

Permission checks are needed across layers:

- **IAM/KMS policy** governs which cryptographic operations a caller may execute.
- **Workflow service** verifies requester, approvers, and guards.
- **Business authorization** verifies tenant, data, and permitted tasks.
- **Verifier policy** checks trust in public keys, certificates, and signature timestamps.

KMS may grant a workload Sign rights, yet cannot automatically know a voucher lacks business approval. Signing decisions must be controlled at the application layer.

## 16. Audit events and state-transition evidence

A transition must produce a clear audit trail:

~~~json
{
  "eventType": "KEY_LIFECYCLE_TRANSITION",
  "operationId": "op-key-20261128-001",
  "keyId": "payments-kek",
  "materialVersion": "v3",
  "fromState": "ACTIVE",
  "toState": "REVOKED",
  "actor": "security-incident-workflow",
  "approverRefs": ["approval-789"],
  "reasonCode": "SUSPECTED_COMPROMISE",
  "incidentId": "SEC-241",
  "policyVersion": 4,
  "expectedRevision": 27,
  "resultRevision": 28,
  "requestedAt": "2026-11-28T02:01:00Z",
  "effectiveAt": "2026-11-28T02:01:20Z",
  "providerConfirmationRef": "kms-event-ref-123",
  "result": "COMPLETED"
}
~~~

This is an **illustrative format**, not a schema for every KMS.

Audits must answer: **who** requested and approved, **which key/version**, **why**, **which guards**, **what provider actions ran**, **when it genuinely took effect**, **which consumers received it**, and **what retries or errors occurred**.

Distinguish timestamps for **REQUESTED, registry commit, provider confirmed, and verifier propagated**. An API returning success for scheduling does not prove the state is effective everywhere.

**Never log private keys, plaintext DEKs, HMAC secrets, ECDSA nonce k, seeds, active tokens, or sensitive data.** Audits need only metadata, correlation IDs, actors, policies, outcomes, and references. Audit data must be protected against unauthorized edits or deletions.

## 17. Java 17: enforcing the state machine and transition guards

The Java 17 code below implements only **decision logic**. It does not call KMS, access a database, or authenticate approval evidence itself; this is the illustrative core of a workflow, **not a production key management system**.

~~~java
import java.util.Set;

public final class KeyLifecycleStateMachine {
    public enum State {
        PRE_ACTIVE, ACTIVE, SUSPENDED, RETIRED,
        REVOKED, PENDING_DELETION, DESTROYED
    }

    public record KeyRecord(
            String keyId, String materialVersion,
            State state, long revision) {}

    public record Command(
            State target, long expectedRevision,
            String reason, String operationId) {}

    // Evidence must come from authenticated IAM/workflow/inventory/provider,
    // NEVER trust client-sent booleans.
    public record Evidence(
            boolean authorized,
            boolean readyForActivation,
            boolean incidentResolved,
            boolean replacementReady,
            boolean dependenciesCleared,
            boolean retentionSatisfied,
            boolean destructiveApprovalGranted,
            boolean kmsDestructionConfirmed) {}

    private static boolean allowedEdge(State from, State to) {
        return switch (from) {
            case PRE_ACTIVE -> Set.of(
                State.ACTIVE, State.PENDING_DELETION).contains(to);
            case ACTIVE -> Set.of(
                State.SUSPENDED, State.RETIRED, State.REVOKED).contains(to);
            case SUSPENDED -> Set.of(
                State.ACTIVE, State.RETIRED, State.REVOKED).contains(to);
            case RETIRED -> Set.of(
                State.REVOKED, State.PENDING_DELETION).contains(to);
            case REVOKED -> to == State.PENDING_DELETION;
            case PENDING_DELETION -> to == State.DESTROYED;
            case DESTROYED -> false;
        };
    }

    public static KeyRecord decide(
            KeyRecord current, Command command, Evidence evidence) {
        if (!evidence.authorized()) {
            throw new SecurityException("Unauthorized");
        }
        if (command.reason() == null || command.reason().isBlank()
                || command.operationId() == null
                || command.operationId().isBlank()) {
            throw new IllegalArgumentException(
                "Reason and operationId required");
        }
        if (current.revision() != command.expectedRevision()) {
            throw new IllegalStateException("Stale revision");
        }
        if (!allowedEdge(current.state(), command.target())) {
            throw new IllegalStateException(
                "Illegal transition: " + current.state()
                    + " -> " + command.target());
        }

        switch (command.target()) {
            case ACTIVE -> {
                if (!evidence.readyForActivation()
                        || (current.state() == State.SUSPENDED
                        && !evidence.incidentResolved())) {
                    throw new IllegalStateException(
                        "Readiness/risk assessment incomplete");
                }
            }
            case RETIRED -> {
                if (!evidence.replacementReady()) {
                    throw new IllegalStateException(
                        "Replacement not ready");
                }
            }
            case PENDING_DELETION -> {
                if (!evidence.dependenciesCleared()
                        || !evidence.retentionSatisfied()
                        || !evidence.destructiveApprovalGranted()) {
                    throw new IllegalStateException(
                        "Destruction prerequisites missing");
                }
            }
            case DESTROYED -> {
                if (!evidence.kmsDestructionConfirmed()) {
                    throw new IllegalStateException(
                        "Provider destruction not confirmed");
                }
            }
            case SUSPENDED, REVOKED -> {
                // Incident/authorization policy at workflow layer.
            }
            case PRE_ACTIVE -> throw new IllegalStateException(
                "Cannot return to PRE_ACTIVE");
        }

        // Returns intended decision; does not update DB/KMS yet.
        return new KeyRecord(
            current.keyId(), current.materialVersion(),
            command.target(), current.revision() + 1);
    }

    public static void main(String[] args) {
        KeyRecord key = new KeyRecord(
            "payments-kek", "v3", State.ACTIVE, 7);
        Command retire = new Command(
            State.RETIRED, 7, "Planned rotation", "op-001");
        Evidence verified = new Evidence(
            true,   // authorized
            false,  // activation readiness: not applicable
            false,  // incident resolved: not applicable
            true,   // replacement ready
            false, false, false, false);

        KeyRecord result = decide(key, retire, verified);
        if (result.state() != State.RETIRED
                || result.revision() != 8) {
            throw new IllegalStateException("Transition failed");
        }
        System.out.println("Transition policy OK");
    }
}
~~~

**Key takeaways:** the enum restricts states; `allowedEdge` limits permitted paths; `revision` catches stale requests; guards constrain activation and destruction; `DESTROYED` has no outgoing edges; `REVOKED` cannot return to `ACTIVE` in this model.

**For production**, the service must verify trusted evidence itself, commit CAS in DB, invoke KMS APIs with readback, orchestrate outbox/idempotency/reconciliation, enforce IAM on execution paths, and write audits. On emergency transitions to REVOKED, block sensitive permissions **for real**, without waiting on a status boolean.

## 18. Designing state-transition APIs and transition workflows

A reference API allowing state transition requests by **key version** and revision:

~~~http
POST /key-versions/payments-kek/v3/transitions
Idempotency-Key: op-20261128-001
Authorization: Bearer <access-token>

{
  "targetState": "REVOKED",
  "expectedRevision": 27,
  "reasonCode": "SUSPECTED_COMPROMISE",
  "incidentId": "SEC-241"
}
~~~

This is an **illustrative contract**, not a universal standard API. Clients must never set an `approved=true` flag to bypass IAM/approval workflows.

For asynchronous operations, the server may respond:

~~~json
{
  "operationId": "op-20261128-001",
  "keyId": "payments-kek",
  "materialVersion": "v3",
  "desiredState": "REVOKED",
  "transitionPhase": "APPLYING",
  "statusUrl": "/key-transition-operations/op-20261128-001"
}
~~~

Accepting the request **does not mean the provider has finished**. Clients and monitoring systems must track the operation to verifiable postconditions.

### 18.1. Operation phases

- **REQUESTED:** client submitted request; no decision yet.
- **VALIDATED:** system verified permissions, guards, and approvals.
- **APPLYING:** applying changes across KMS/HSM/IAM/trust.
- **VERIFYING:** reading observed state and checking required consumers.
- **COMPLETED:** specified postconditions satisfied.
- **FAILED / REQUIRES_ATTENTION:** unmet; preserve fail-safe controls, alert, and handle via workflow.

These are **operation phases**, not new key-material states. Mixing APPLYING into `lifecycleState` can trick applications into misinterpreting key authorization.

### 18.2. Outbox events for consumers

~~~json
{
  "eventType": "KEY_VERSION_REVOKED",
  "keyId": "payments-kek",
  "materialVersion": "v3",
  "stateRevision": 28,
  "operationId": "op-20261128-001",
  "effectiveAt": "2026-11-28T02:01:20Z"
}
~~~

Consumers process events **idempotently**, ignore stale revisions, check matching versions, and apply policy at execution points. Under compromise, an event bus does not replace immediate IAM/KMS blocking.

## 19. Case study: multi-tenant payment platform

A Java system manages three key groups:

- **AES-GCM DEKs** encrypting individual records, wrapped under a KEK.
- **Tenant-scoped KEKs** in KMS, protecting encrypted DEKs.
- **Document signing keys** in HSM; partners verify with trusted public keys/certificates.

### 19.1. Scenario A — Planned KEK rotation

Tenant-A's KEK v2 is ACTIVE and must rotate to v3.

1. Generate v3, set PRE_ACTIVE, verify algorithm, tenant scope, and key usage.
2. Configure IAM/auditing for v3, verify KMS readiness.
3. Activate v3; shift all application **new Wrap** calls to v3.
4. Inventory old encrypted DEKs still depending on v2 and plan appropriate **rewrapping**.
5. Block all **new Wrap** operations with v2, including offline jobs and retries.
6. Transition v2 to RETIRED; allow historical Unwrap only per permissions and time bounds if needed.
7. Only after confirming data, backups, and restores have zero dependencies left, consider PENDING_DELETION and destruction.

**Risk:** registry marks RETIRED while an old batch job keeps wrapping under v2. Real provider policies must be verified and stale producers monitored.

### 19.2. Scenario B — Suspected signing key compromise

A workload with Sign permissions is hijacked.

1. Isolate the principal, **SUSPEND** Sign calls in KMS/HSM, and log an incident.
2. Distinguish **Sign API abuse** from **private key export** to bound scope.
3. If needed, REVOKE the old version, generate a new key version, and audit permissions.
4. Issue new public keys/certificates; update all verifiers, JWKS/trust stores/caches.
5. Investigate documents/tokens signed in the suspected window using audits and time evidence.
6. Retain needed public keys/evidence; schedule private key destruction per legal/operational requirements.

**Risk:** HSM may have disabled the key while an un-updated client keeps accepting signatures forged offline with a leaked private key copy. **Technical revocation and trust revocation** must be coordinated.

### 19.3. Scenario C — Destroying a key for data deletion

Tenant-B requests data deletion; the system plans to destroy Tenant-B's KEK for crypto-shredding.

Before scheduling deletion, prove that KEK **protects no other tenant's data**, has zero data under retention duties, and has no out-of-scope recovery keys or DEK copies. If the KEK is shared, destroying it can erase another party's valid data. Individual DEKs may need destruction or dependencies migrated first.

**Lesson:** `dependenciesCleared` is evidence gathered from real systems, not a self-asserted checkbox.

## 20. State transition testing matrix

| Test scenario | Expected outcome |
|---|---|
| PRE_ACTIVE → ACTIVE meeting conditions | Succeeds, revision increments, audited |
| PRE_ACTIVE → ACTIVE missing readiness/trust | Rejected or not finalized |
| ACTIVE → RETIRED while producers still use old key | Incomplete or guard violation reported |
| ACTIVE → SUSPENDED on incident | Blocks sensitive usage per policy |
| SUSPENDED → ACTIVE before resolving cause | Rejected |
| REVOKED → ACTIVE | Rejected under reference state machine |
| DESTROYED → any state | Rejected |
| PENDING_DELETION → DESTROYED before KMS confirmation | Rejected |
| Schedule deletion while dependent DEKs remain | Rejected or requires approved migration |
| Two requests sharing expectedRevision | Only one commits; other must re-evaluate |
| Retry an operationId after timeout | No unsafe duplicate execution |
| Old revision event arrives after newer event | Consumer ignores stale event |
| KMS disable succeeds while DB update fails | Reconciliation detects and ensures fail-safe |
| DB marks REVOKED while IAM still permits Decrypt | Test catches enforcement gap on execution path |
| Rotate KEK and rewrap DEKs | Old data remains decryptable per policy |
| Rotate signing key | Verifiers accept new key, handle history properly |
| Certificate revoked while cache un-updated | Detects incomplete propagation |
| KMS timeout during activation | Does not bypass provider; operation not COMPLETED |
| Break-glass revoke | Blocks promptly, audited and post-reviewed |
| Destroy key with backup/retention dependencies | Blocked or requires inventory and approval |
| State transition audit event | Complete actor, key/version, revision, reason, outcome; no secrets |

Testing must cover **multi-region, multi-instance, restarts/failovers, queue retries, cache TTLs, backups, and out-of-order events**. Unit testing enums and guards alone does not prove the entire workflow is safe.

## 21. Common mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Only changing state in DB | Provider still allows using key material | KMS/IAM enforcement and reconciliation |
| Merging state of an alias and all material versions | Old REVOKED key may be hidden | Track state per key ID/version |
| REVOKED → ACTIVE via manual update | Re-activates exposed key | Deny in state machine; generate new key |
| Omitting `expectedRevision` | Race conditions overwrite emergency actions | CAS/optimistic locking |
| Retrying destruction with a new operation ID | Multiple inconsistent workflows | Idempotency and transition logs |
| Declaring complete on initial provider ACK | Trust/clients/caches not yet updated | Verify observed state and propagation |
| Trusting caller-sent `approved=true` | Bypasses approval controls | Query real IAM, workflows, and evidence |
| Retiring KEK while readers still depend on it | Cannot decrypt old data | Explicit originator/recipient-use policy |
| Destroying KEK before rewrap | Loses ability to unwrap DEKs | Dependency inventory, restore testing |
| Deleting historical public keys immediately | Loses evidence to verify old signatures | Retain public keys/certificates/timestamps per policy |
| Only disabling signing key in KMS | Private key copies outside KMS still sign | Revoke trust and update all verifiers |
| Unaudited break-glass | Hard to investigate privilege abuse | Scope permissions, audit, post-review |
| Granting Delete/ChangePolicy to key-using services | Can delete or widen permissions improperly | Least privilege, separation of duties |
| Logging secrets during investigation | Creates new key leak incident | Log only safe metadata/evidence |
| Stale workflow reactivates post-compromise | Accidentally undoes REVOKED decision | Revisions, fencing, and incident precedence |
| Equating scheduled deletion with destroyed | Misreports actual destruction state | Wait for provider confirmation and backup controls |

## 22. Self-check questions

**Question 1. Why is ACTIVE → RETIRED not just a status edit?**  
**Answer:** Because new-creation operations under the old key must stop, producers switch to the new key, provider enforcement must be verified, and valid historical data/signature processing maintained.

**Question 2. How does SUSPENDED differ from REVOKED?**  
**Answer:** SUSPENDED is a temporary pause open to re-evaluation; REVOKED withdraws rights/trust, normally requiring key replacement and incident response rather than returning to ACTIVE.

**Question 3. Can DESTROYED be assigned right when calling ScheduleDelete?**  
**Answer:** No. Only once actual key material destruction is confirmed and copies/dependencies inside the management scope are handled.

**Question 4. Why can usage durations differ between signing keys and encryption keys?**  
**Answer:** Public verification keys may be needed to verify historical signatures after private signing keys are destroyed; encrypted data requires DEKs/KEKs for decryption/unwrapping throughout retention.

**Question 5. Does disabling a signing key in KMS cause old signature Verify to fail?**  
**Answer:** Not automatically. Public-key verification may still pass mathematically; verifiers must enforce trust, revocation status, timestamps, and business policy.

**Question 6. What is `expectedRevision` for?**  
**Answer:** Detecting stale/concurrent requests and preventing transitions based on outdated state from overwriting newer outcomes.

**Question 7. Does idempotency guarantee exactly-once between KMS and DB?**  
**Answer:** No. Orchestration, safe retries, outbox, and reconciliation are needed.

**Question 8. Under compromise, must blocking Sign wait for a two-person approval workflow?**  
**Answer:** Not necessarily. Break-glass emergency blocking can apply with scoped rights, auditing, and post-facto review.

**Question 9. How does desired state differ from observed provider state?**  
**Answer:** Desired is the policy target; observed is the actual KMS/HSM state. The two can diverge due to latency or failures.

**Question 10. Does rotating a KEK necessarily require re-encrypting data?**  
**Answer:** No. When DEKs are uncompromised, DEKs can simply be rewrapped under the new KEK. Replacing DEKs usually requires re-encrypting affected data.

**Question 11. Why monitor verifier caches after REVOKED?**  
**Answer:** Stale caches can keep trusting exposed public keys and accept forged signatures/tokens.

**Question 12. Why must destroying a KEK check backups?**  
**Answer:** Backups may hold encrypted DEKs unwrappable only by the old KEK, so premature destruction can lose data recoverability.

**Question 13. Who may confirm the DESTROYED state?**  
**Answer:** An authorized workflow relying on actual provider destruction evidence, backup controls, and policy approvals—never a caller-asserted flag.

**Question 14. Is the Java example already a production workflow?**  
**Answer:** No. It only illustrates the state machine and guards; production needs IAM, KMS/HSM, CAS, idempotency, auditing, reconciliation, outbox, and distributed tests.

## 23. Checklist and key takeaways

Before permitting a key-state transition:

- **Key identity:** exact key ID, `materialVersion`, tenant, algorithm, key usage?
- **State:** from/to on a valid edge, revision not stale?
- **Authorization:** valid actor, approver, separation of duties, and break-glass?
- **Reason:** explicit change request/incident, rationale, and cryptoperiod?
- **Guards:** replacement readiness, trust distribution, dependency inventory, retention, and backups checked from trusted sources?
- **Provider:** does KMS/HSM genuinely block/open required operations, not just a registry edit?
- **Data:** remaining dependent encrypted DEKs/ciphertexts or rewrap/re-encrypt needed?
- **Signing:** public keys/certificates updated, verifier caches and historical signatures handled per policy?
- **Concurrency:** CAS, idempotency, retries, event ordering, fencing, and reconciliation designed?
- **Postconditions:** `observedProviderState`, consumer propagation, and `effectiveAt` verified?
- **Auditing:** logged identities, versions, decisions, and outcomes without leaking key material?
- **Incidents:** if a transition partially fails, does the system maintain fail-safe behavior and workflow recovery?
- **Destruction:** confirmed actual destruction, copies/backups, and retention duties before marking DESTROYED?

**Key takeaway:** **Controlled key-state transition is an enforced and verified security process, not a status-field edit.** A safe transition requires **a state machine, guards, IAM/approvals, revisions, KMS/HSM enforcement, verifier synchronization, data-dependency handling, auditing, and incident procedures**. These controls keep the **generate–provision–use–rotate–revoke–destroy** lifecycle of **DEKs/KEKs, envelope encryption, and digital signing keys** consistent, reducing risks of data loss or privilege abuse.
