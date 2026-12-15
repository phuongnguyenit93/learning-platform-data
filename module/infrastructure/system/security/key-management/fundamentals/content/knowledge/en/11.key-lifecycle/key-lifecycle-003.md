# Suspended state: The suspended state in the cryptographic key lifecycle

A payment service signs transaction records using a private key held in an HSM. Operations detects a sudden spike in **Sign** API calls and suspects a service account has been compromised. Deleting the private key immediately could destroy the ability to investigate or recover workflows that depend on the key; continuing to allow signing creates the risk of issuing additional unauthorized signatures. The appropriate choice in many incident response playbooks is to **temporarily suspend key usage** while verifying the situation and deciding on the next action.

**Suspended state** is a lifecycle state indicating that a key is **temporarily unavailable for operations within the suspension scope**, while **key material and metadata are retained** and a controlled path to **restoring operation** may exist. It is not synonymous with destroying the key, nor does it **prove the key was never exposed**. The state diagram, list of blocked operations, and reactivation rules **must be defined according to the specific standard, KMS/HSM, protocol, and policy**; not every provider exposes an API state named **SUSPENDED**.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, the suspended state connects the lifecycle of **generation, provisioning, storage, usage, rotation, revocation, and destruction** with AES-GCM, digital signatures, asymmetric cryptography, KMS/HSM, envelope encryption, IAM, and auditing. The goal is to know **when key operations must be blocked, where to enforce the block, what old data is affected, and when restoration is permitted**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the **suspended state** and distinguish it from **active**, **deactivated**, **disabled**, **revoked**, **compromised**, and **destroyed**.
2. Design a **decision matrix by state × key purpose × operation × caller identity** instead of checking a single boolean.
3. Analyze the impact of suspending a **DEK, KEK, private signing key, HMAC key, or key agreement key** on historical data or signatures.
4. Build a **suspend → investigate → reactivate or retire/rotate/revoke** workflow with clear approvals, auditing, and conditions.
5. Identify risks from **cached keys, session keys, multi-region propagation, race conditions, aliases, and running batch jobs**.
6. Write a policy-check model in Java 17 and understand why an application demo does not replace KMS/HSM blocking mechanisms.
7. Prepare a business recovery plan without prematurely reopening usage of a potentially compromised key.

## 2. What is Suspended and what is it not?

Conceptually, a key can be created and verified, then **activated** for use per purpose, and then **temporarily suspended** when a temporary block is needed. Once the cause is addressed and policy permits, the key may return to active; if exposed, expired, or no longer trusted, it may have to move to another remediation path.

~~~mermaid
stateDiagram-v2
    [*] --> PreActive: Create and register
    PreActive --> Active: Approve activation
    Active --> Suspended: Temporarily block per policy
    Suspended --> Active: Review and approve restoration
    Suspended --> Deactivated: Retire long-term
    Active --> Deactivated: Cryptoperiod end / retirement
    Active --> Compromised: Exposure/hijack confirmed
    Suspended --> Compromised: Investigation confirms exposure
    Compromised --> Destroyed: Destroy when eligible
    Deactivated --> Destroyed: Destroy when no dependencies remain
    Destroyed --> [*]
~~~

This diagram is a **learning model**, not a mandatory API or state transition diagram for every KMS. Real systems may use names like **Enabled/Disabled**, **PendingDeletion**, **Archived**, **Revoked**, or application-defined states. Do not assume recoverability simply because a state name looks similar.

### 2.1. Comparing easily confused concepts

| Concept | General meaning | Usage or recovery capability |
|---|---|---|
| **Pre-active** | Created/imported and registered, not yet authorized for official use | Awaiting activation per policy |
| **Active** | Permits operations matching purpose, key state, and IAM | Does not mean every caller can run every operation |
| **Suspended** | **Intentional temporary block** pending review/event resolution | May be reactivated if policy and risk assessment permit |
| **Deactivated/retired** | Retired per lifecycle or end of cryptoperiod | May retain permission for historical data processing per policy |
| **Disabled** | Operational state or flag blocking APIs on a product | May overlap technically with suspend, but does not automatically share business meaning |
| **Revoked** | Trust or usage rights withdrawn under a policy system | Not automatically synonymous with destroying key bytes; notably distinct from certificate revocation |
| **Compromised** | Key exposed or reasonable grounds to consider confidentiality/integrity untrustworthy | Not automatically restored like a routine temporary outage |
| **Destroyed** | Key material destroyed under applicable mechanism/scope | Normally cannot perform operations with destroyed material; check copies and backups |

**A key can be simultaneously marked Suspended in the application and Enabled in KMS** if the two systems are out of sync. In that case, blocking in the UI **does not guarantee** the KMS API rejects operations. Actual behavior must be verified at the **enforcement point**.

### 2.2. Suspended does not mean key material has vanished

When suspended, the following components usually **still exist**:

- Private key/DEK/KEK in the key store or HSM, if no destruction operation was performed.
- Key ID, version, purpose, owner, cryptoperiod, policy history, and audit trail.
- Ciphertexts, encrypted/wrapped DEKs, signatures, and historical messages.
- Copies of **exported DEKs/derived keys/session keys** in processes, caches, or other devices.
- Distributed public keys/certificates/JWKS cached by verifiers or partners.

This explains why **suspend is not crypto-erasure**, cannot recall leaked copies, and does not automatically block **offline** operations.

### 2.3. Two independent axes: lifecycle state and usage permissions

To decide whether an operation is valid, checking **state == ACTIVE** alone is insufficient. At minimum, evaluate:

~~~text
decision = Policy(
    keyLifecycleState,
    keyPurposeAndAlgorithm,
    keyVersion,
    requestedOperation,
    authenticatedPrincipal,
    tenantAndResource,
    approvalAndRiskState,
    effectiveTimeAndRegion
)
~~~

For example, an RSA key that is **Active** with purpose restricted to **Sign** must still have the **Decrypt** API blocked. Conversely, an old signature can still be verified with a public key stored at a verifier, **even while the signing private key is Suspended in KMS**. Whether to **accept** that signature operationally still depends on trust policy and timing.

## 3. Which operations must be blocked when a key is Suspended?

There is no single permission table correct for every system. The table below is an **illustrative fail-closed policy** for operations using secret key material in a central KMS. If a product or organization needs **decrypt-only for data recovery**, it must define a controlled exception/path rather than implicitly assuming "Suspended still allows decryption."

| Operation | Active with right purpose/IAM | Suspended by default | Exceptions or notes |
|---|---|---|---|
| **Encrypt with managed DEK/KEK** | Allowed | **Blocked** | Can switch to a new key version |
| **Decrypt with managed DEK/KEK** | Allowed | **Blocked** | Recovery decrypt-only only when policy/approval and KMS support it |
| **Wrap/Unwrap DEK** | Allowed per purpose | **Blocked** | Rewrap/migration plans need a dedicated permission path |
| **Sign with private key** | Allowed | **Blocked** | Do not issue new signatures from a key under investigation |
| **GenerateMac with HMAC key** | Allowed | **Blocked** | Stop creating new MACs; rotate version if needed |
| **VerifyMac in KMS with HMAC key** | Allowed | **Blocked** | Historical verification needs a dedicated policy path if any |
| **DeriveKey from root secret** | Allowed per scope | **Blocked** | Previously exported/cached child keys are not automatically invalidated |
| **ECDH/KeyAgreement with private key** | Allowed | **Blocked** | Already established sessions may continue running unless terminated |
| **Verify signature with public key** | Allowed if trust valid | **Not automatically blocked by private key state** | Must check trust/certificate status and verifier policy |
| **Encrypt with public key** | Allowed if public key trusted | **Not automatically blocked on offline sender** | Must stop publishing/accepting key version per policy; risk of creating undecryptable ciphertexts |

**Distinguish two questions:** (1) *Does the device still allow calling the operation?* and (2) *Does the business still trust that result?* A device can block **Sign**, yet the public key certificate may not be revoked yet. A verifier can continue verifying old signatures, yet policy may forbid **accepting** signatures created after the time the key was determined to be exposed.

### 3.1. "Read/decrypt-only" policy while Suspended

Some systems need to retain the ability to read encrypted data while halting new ciphertext generation. This **should not necessarily** be represented by Suspended:

- If a key has **expired for new encryption yet remains trustworthy to read old ciphertexts**, a **Deactivated/Retired/Decrypt-only** state may express it more clearly.
- If a key is **suspected of compromise**, permitting broad **Decrypt** can increase damage and conceal abuse. Restrict or halt per runbook.
- If controlled recovery is unavoidable, use **break-glass authorization**, explicit purpose and time limits, two approvers, or a dedicated migration tool if policy requires.

Do not set **allowDecryptWhenSuspended=true** in the application and treat it as a KMS guarantee. Verify whether the product supports it and ensure **all direct call paths** pass through corresponding enforcement.

## 4. When should you Suspend?

### 4.1. Typical scenarios

| Scenario | Why Suspend may fit? | Next step |
|---|---|---|
| **Suspected service account compromise** | Block signing/decryption or issuing new keys during investigation | Revoke credentials, audit, evaluate whether rotation is needed |
| **Sudden key usage spike** | Mitigate potential incident before root cause is clear | Inspect caller, request, tenant, policy, and workload logs |
| **IAM/KMS policy misconfiguration** | Temporarily block while fixing overly broad usage permissions | Test deny/allow after fix and approve reactivation |
| **Pending approval or compliance** | Prevent operations when governance conditions are unmet | Complete approval, record reason and deadline |
| **Planned HSM maintenance or service pause** | Prevent calls during a cutover window if needed | Coordinate traffic, failover, and recovery path |
| **Suspected RNG/nonce issue** | Halt issuing new keys or potentially unsafe encryption | Isolate, change key/nonce strategy, re-encrypt if needed |
| **Legal hold/internal investigation** | Temporarily preserve key material and evidence, block new ops | Establish permissions, retention, closing event, and approvals |

**Not every outage is a suspended state.** If KMS is unreachable due to network issues, services may fail to use the key even while metadata remains Active. Distinguish **operational unavailability** from a governance **suspend** decision to avoid erroneous reporting and recovery actions.

### 4.2. Suspend is not for masking a confirmed compromise

When there is evidence that a private key or root/DEK has been exposed, **suspension** can be the first emergency action, but must never be treated as the final state:

1. Block key usage permissions and related credentials immediately once grounded.
2. Scope affected keys/versions, leak source, timeframe, and ciphertexts/signatures/derived keys.
3. Generate a **replacement key from a secure source**, verify public key trust and dependent systems.
4. Execute **rotate, revoke, re-encrypt, rewrap, token/session revocation** as appropriate.
5. Move the old key to a state aligned with risk policy; never simply "resume" a key confirmed compromised.

If a DEK is compromised, merely **rewrapping the same DEK** under a new KEK does not fix the fact that old data can be decrypted. If a signing private key is compromised, turning off the Sign API **does not erase private key copies already exfiltrated** and cannot stop offline signature generation.

## 5. State transitions and recovery conditions

### 5.1. Active → Suspended

A state transition request should include:

- **Exact key ID and version**, not just an alias that could point to another key.
- Authenticated **Actor**, **SuspendKey** permission, approval source, or ticket.
- Structured **Reason code**: SUSPECTED_COMPROMISE, POLICY_VIOLATION, MAINTENANCE, COMPLIANCE_HOLD, etc.
- **Time, expiry/review deadline**, tenant/workload scope, and notification plan.
- **Policy revision / event ID** to handle concurrency, retries, and investigation.

High-level workflow:

~~~mermaid
sequenceDiagram
    participant SOC as Security/Ops
    participant KM as Key Management Control Plane
    participant KMS as KMS/HSM
    participant APP as Workload
    participant AUD as Audit
    SOC->>KM: Suspend(keyId, version, reason, ticket)
    KM->>KM: Authenticate + authorize + validate state
    KM->>KMS: Block operations per policy/provider
    KMS-->>KM: Confirmation or explicit error
    KM->>AUD: State transition, actor, revision, result
    KM-->>SOC: Result + effective scope
    APP->>KMS: Sign/Decrypt/Unwrap by key reference
    KMS-->>APP: Denied if suspension is effective
~~~

**Do not declare suspension successful merely because the admin UI/API accepted the request.** Understand when the decision takes effect on the **data plane**, which regions/replicas have applied it, whether in-flight operations are blocked, and how to verify it.

### 5.2. Suspended → Active (reactivation)

Reopening a key must be a **new controlled decision**, not automatically clearing a flag after a timeout:

1. Verify the suspension cause has been resolved and there is **no evidence of key exposure** under accepted criteria.
2. Revoke/fix credentials, IAM, key policies, RNG source configuration, and workloads if relevant to the cause.
3. Verify actual state on KMS/HSM, key version, cryptoperiod, purpose, and trust policies.
4. Assess impact on ciphertexts, tokens, signatures, and active sessions.
5. Obtain proper approval, potentially requiring **separation of duties** or two-person approval.
6. Update state with a revision-checked update, log audit trail, and actually test **allowed/denied operations**.
7. Restore traffic via monitored rollout with rate limits and rollback criteria.

**Do not reactivate a key confirmed compromised merely by changing state.** When the key material itself is no longer trustworthy, the solution is normally a **new key**, while the old key remains restricted, handled per investigation/archival requirements, and ultimately destroyed.

### 5.3. Suspended → Retired/Compromised/Destroyed

Prolonged suspension does not mean the key can be deleted immediately. Before retiring/destroying:

- Check if old ciphertexts require **Decrypt**, **Unwrap**, or unmigrated backup data exists.
- Check if public-key signatures must be verified within the retention period.
- Check whether the key still exists in **KMS aliases, HSM partitions, backups, replicas, or key caches**.
- Determine whether to **rewrap DEKs, re-encrypt payloads**, rotate signing keys, or update trust stores/JWKS.
- Approve the destruction plan and execution evidence; never bypass legal hold or retention policies.

## 6. Suspended state in distributed systems

A database state cannot immediately control every instance if **actual enforcement** resides in caches or other services.

### 6.1. Places that may continue using the old key

| Where key or permission is held | Risk on Suspend | Controls |
|---|---|---|
| **KMS/HSM directly** | Some APIs/regions have not applied state yet or have in-flight requests | Understand consistency/provider contract, verify data plane |
| **Plaintext DEK cache in JVM** | Application continues AES-GCM without calling KMS | Short TTL, invalidation, scope limits, stop workloads if needed |
| **Key handle/session in HSM** | Open sessions may have distinct behavior | Check session revoke/close policy and vendor semantics |
| **Private key file outside KMS** | Can be used offline even if KMS "suspends" an alias | Manage copies/exports, OS IAM, rotate key, and revoke trust |
| **Public key at verifier** | Verifying old signatures still runs offline | Acceptance policy, certificate status, key registry, timestamps |
| **Public encryption key at partner** | Continues encrypting DEKs for old public key | Stop publishing/accepting version, notify and migrate |
| **Derived session keys** | Existing connections/sessions may continue | Revoke sessions/credentials, TTL, reset sessions per threat model |
| **Batch jobs/queues** | Running jobs or jobs that fetched DEK before the block | Check state at enforcement point, cancel/pause, inspect results |

### 6.2. Race condition between state check and key usage

The following code is not safe enough if state and operation are not bound together:

~~~java
if (keyRepository.isActive(keyId)) {
    // After the check, Ops may transition the key to SUSPENDED.
    cipher.encryptWithCachedKey(plaintext);
}
~~~

This is a **time-of-check/time-of-use (TOCTOU)** problem. If the **Cryptographic Operation** runs inside KMS/HSM, state checks can sit inside the same control boundary as the operation per provider design. When using exported local DEKs, KMS state **cannot directly block encryption occurring inside the JVM**.

Measures depend on required assurance:

1. **Enforcement where material is used:** mandatory policy at KMS/HSM or crypto gateway.
2. **Bounded cache/lease:** issue key-use leases with defined TTL and revocation capability, understanding the remaining validity window.
3. **Version/revision checks:** do not trust stale state copies; have invalidation and risk-appropriate fail-closed behavior.
4. **Emergency procedures:** block traffic, stop workers, or revoke credentials/sessions if exported keys cannot be blocked.
5. **Audit in-flight operations:** record operations completing after the suspension request and evaluate impact.

**Strong consistency of a metadata store cannot fix the fact that key bytes left the store.** Policy must clearly define how far and when the suspended state binds, avoiding promises of "instantaneous system-wide cutoff" when the architecture cannot deliver it.

### 6.3. Multi-region, retries, and event ordering

If the control plane emits **KeySuspended(keyId, version, revision=42)** over an event bus, consumers must:

- Apply state by **monotonically increasing revision** so a late **KeyActivated(revision=41)** event does not accidentally reopen it.
- Handle duplicate events idempotently and verify source event signature/authentication if required by protocol.
- Prevent fail-open when fresh state cannot be fetched if policy mandates confirmation before every operation.
- Track which regions have confirmed the policy revision and operate under limits until propagation completes.
- Never use **alias** changes to bypass handling a suspended key version.

Cross-region blocking behavior, already-authorized APIs, and active workers must be documented concretely in **runbooks**, not just drawn as a state machine diagram.

## 7. Impact on envelope encryption, DEKs, and KEKs

In **envelope encryption**, a **DEK (Data Encryption Key)** encrypts data, typically with **AES-GCM**; a **KEK (Key Encryption Key)** protects the DEK through **wrap/unwrap**. The KEK may live in KMS/HSM. Suspending a **KEK** and suspending a **DEK** have different effects.

~~~mermaid
sequenceDiagram
    participant App as Java Service
    participant KMS as KMS/HSM holding KEK
    participant DB as Database
    App->>KMS: GenerateDataKey/WrapDEK with KEK-v3
    KMS-->>App: Ephemeral DEK + wrapped DEK
    App->>App: AES-GCM Encrypt(plaintext, DEK, nonce, AAD)
    App->>DB: ciphertext+tag, nonce, wrapped DEK, keyRef
    Note over KMS: Security transitions KEK-v3 to Suspended
    App->>DB: Read old ciphertext
    DB-->>App: wrapped DEK + ciphertext metadata
    App->>KMS: Unwrap/Decrypt(wrapped DEK, KEK-v3)
    KMS-->>App: Denied per suspended policy
    Note over App: Do not auto-fallback to plaintext or another key
~~~

**Note:** This illustrates a KMS flow with **GenerateDataKey/Decrypt** semantics; providers differ in key types, payloads, and features. Do not infer that a specific KMS always has a distinct Suspended state or blocks the same set of APIs.

### 7.1. When a KEK is Suspended

- If KMS **blocks Unwrap/Decrypt** for KEK-v3, services may **fail to open wrapped DEKs** of old records, even though AES-GCM ciphertexts/tags remain intact.
- If a workload already holds a **plaintext DEK in cache**, it can keep decrypting for some time without calling KMS; a KMS-only suspend policy will not block caches.
- Even if KEK-v4 is active, **old records do not automatically migrate to v4** just because an alias changed. Authorized rewrapping or an appropriate recovery path is needed.
- If key version v3 is suspected **compromised**, reopening v3 for data migration may violate policy. An **approved recovery workflow** with narrow scope and auditing must be used.

### 7.2. When a DEK is Suspended

If a DEK is managed as a key handle in a crypto service, Encrypt/Decrypt can be blocked directly by key ID. However, if the DEK was exported as a **byte[] or SecretKeySpec** in Java, KMS cannot directly stop the JVM from using those bytes. Ensuring a DEK stops being used requires managing where DEKs are held, cache TTLs, workload credentials, sessions, and ciphertext access permissions.

In AES-GCM, **nonces must not repeat under the same DEK**. Suspending does not **reset nonce history** nor allow reusing an old nonce upon later reactivation. Encryption volume limits and nonce allocator state must be preserved across restarts and rotations.

### 7.3. Suspend, rotate, and rewrap are not the same

| Operation | Which key material changes? | Old AES-GCM data |
|---|---|---|
| **Suspend KEK** | Usually no material change; permissions/state change | DEK unwrap path may be blocked |
| **Reactivate KEK** | Usually no material change | Unwrap may resume if trust and policy allow |
| **Rotate KEK** | Creates or switches to a new KEK | **Same DEK** can be rewrapped; payload ciphertext unchanged |
| **Rotate DEK** | Creates a new DEK | Old data wanting the new DEK requires re-encryption |
| **Revoke usage rights** | May not change key | Blocks caller via IAM; cached DEK may remain |
| **Destroy KEK/DEK** | Destroys material per contract | May permanently lose readability of data if no other recovery path exists |

A **compromised DEK** does not become secret again when the KEK is rewrapped. You must evaluate replacing the DEK, re-encrypting payloads, investigating collected ciphertexts, and handling copies/backups per the threat model.

## 8. Impact on digital signatures, public keys, and PKI

A signing key has two parts: the **private signing key** used for **Sign**, and the **public verification key** used for **Verify**. The Suspended state typically targets usage of the **private key** within a management boundary, without causing already-published public keys to vanish.

### 8.1. Stopping new Sign is different from ceasing to trust old signatures

Example: **auth-sign-v4** is used to sign JWTs:

1. The security team transitions private key **auth-sign-v4** to Suspended in KMS.
2. Auth Service must **stop issuing new tokens with v4**; it can switch to prepared v5 if policy permits.
3. API Gateway may still have **public key v4** in its JWKS cache and can still verify v4 tokens.
4. If v4 is only paused for maintenance, still-valid v4 tokens can continue to be accepted **per policy**.
5. If v4 is suspected compromised, evaluate **revoking sessions/tokens, removing or changing trust**, the acceptance window for v4, and incident scope; do not rely solely on KMS blocking Sign.

**kid** in a JWT is only a hint for picking a key from an **authenticated** key set. Never let a token arbitrarily supply a public key URL or algorithm to bypass state decisions. A **signed** JWT does not automatically provide payload confidentiality; use appropriate encryption when confidentiality is needed.

### 8.2. Certificate revocation is a separate mechanism

**Suspending a private key in KMS** and **revoking an X.509 certificate** are not the same operation:

| Action | Impact surface |
|---|---|
| Suspend key in KMS/HSM | Operations passing through the key service per contract |
| Revoke certificate via PKI mechanism | Trust decisions by verifiers checking certificate status |
| Remove or rotate JWKS key | Key selection capability at JWKS verifiers, subject to caching |
| Rotate private signing key | New signatures use the new key pair/version |
| Revoke sessions or tokens | Business permissions of previously issued credentials |

A certificate may be revoked while a verifier that **does not check revocation status** still accepts signatures using basic verify steps. Conversely, a private key may be Suspended for operational reasons with **no grounds to revoke identity/certificates**. Security procedures must coordinate layers based on the situation.

### 8.3. Long-term signed documents

Electronic documents needing verification years later may require retaining the **certificate chain, trusted timestamps, revocation status information at the relevant time, algorithms, and related evidence**. Simply keeping the public key and running Verify does not solve legal requirements or historical signature trustworthiness. The current Suspended state **does not automatically prove** all historical signatures valid or invalid.

## 9. Suspended with HMAC, KDFs, and key agreement keys

### 9.1. HMAC keys

A Suspended **HMAC key** generally needs new **GenerateMac** operations blocked. **VerifyMac** for historical messages may be blocked completely or handled via a dedicated path depending on policy. If recipients hold a copy of the HMAC key themselves, they can still compute MACs offline even if KMS suspends the primary copy.

An HMAC tag is not an asymmetric digital signature: both sender and receiver sharing the secret key can forge tags. Replay protection requires **timestamps, message IDs, expiry, and idempotency**, which are not built into HMAC or key states.

### 9.2. KDF root keys, PRKs, and derived keys

A system using **HKDF** can derive multiple keys from a root secret:

~~~text
root-v3 (IKM) --> HKDF-Extract --> PRK
    |
    +--> HKDF-Expand(info=tenant-42/DATA_ENCRYPTION) --> DEK-A
    |
    +--> HKDF-Expand(info=tenant-42/REQUEST_MAC) --> MAC-A
~~~

If **root-v3** is suspended in the derivation service:

- New **DeriveKey** calls through the management API can be blocked.
- **PRKs, OKMs, or DEKs already in cache** still exist and are not automatically invalidated.
- Deleting a derived key in a process does not guarantee crypto-erasure if root and info still permit **re-derivation**.
- If root is exposed, merely changing the **info** label does not protect subsequent derived keys. The **root secret** must be replaced and affected branches remediated.

HKDF salt and info typically do not need to remain secret; they must be reproduced accurately and validated in context. When rotating the root or changing derivation versions, data using old derived keys **does not migrate automatically**.

### 9.3. Key agreement and session keys

When an ECDH/X25519 private key is Suspended, the system should stop **establishing new sessions** with that key per policy. However, **already-derived session keys** may continue operating until sessions close or are revoked. If private key/credential compromise is suspected, it may be necessary to **terminate sessions, revoke tokens, and evaluate historical session security** depending on protocol design, ephemeral key handling, and forward secrecy.

Do not assume HKDF or TLS automatically inherits the **Suspended** state of a managed key: control-plane state and session-key usage in the data plane are two separate concerns.

## 10. Designing a policy state-machine in Java 17

The following example models a **fail-closed** decision: when a key record is **SUSPENDED**, the application rejects all operations using **secret keys/private keys** in the managed list. Each transition increments **revision** and uses **compare-and-set** to avoid concurrent state overwrites within **a single JVM**. This is a **teaching model**, not a complete KMS or distributed system.

~~~java
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

public final class SuspendedKeyPolicyDemo {
    enum State {
        PRE_ACTIVE, ACTIVE, SUSPENDED,
        DEACTIVATED, COMPROMISED, DESTROYED
    }

    enum Operation {
        ENCRYPT, DECRYPT, SIGN, WRAP, UNWRAP,
        GENERATE_MAC, VERIFY_MAC, DERIVE_KEY
    }

    // Key ID, version, and revision are all metadata, not raw keys.
    record KeyRecord(
            String keyId,
            int keyVersion,
            State state,
            Set<Operation> allowedPurposes,
            long revision
    ) {
        KeyRecord {
            allowedPurposes = Set.copyOf(allowedPurposes);
        }
    }

    record Decision(boolean allowed, String reason, long revision) {}

    static final class Gate {
        private final AtomicReference<KeyRecord> current;

        Gate(KeyRecord initial) {
            current = new AtomicReference<>(initial);
        }

        Decision authorize(
                Operation operation,
                boolean principalAuthorized,
                boolean tenantAuthorized) {
            KeyRecord key = current.get();
            if (!principalAuthorized || !tenantAuthorized) {
                return new Decision(false, "IAM_OR_TENANT_DENIED",
                        key.revision());
            }
            if (key.state() != State.ACTIVE) {
                return new Decision(false, "KEY_NOT_ACTIVE",
                        key.revision());
            }
            if (!key.allowedPurposes().contains(operation)) {
                return new Decision(false, "PURPOSE_DENIED",
                        key.revision());
            }
            return new Decision(true, "ALLOW", key.revision());
        }

        // Administrative permissions, actor authentication, and durable auditing
        // must be enforced by the control plane outside this demo.
        KeyRecord suspend(String actor, String ticket) {
            if (actor.isBlank() || ticket.isBlank()) {
                throw new IllegalArgumentException("Missing audit context");
            }
            return transition(State.ACTIVE, State.SUSPENDED);
        }

        KeyRecord reactivate(String actor, String ticket,
                             boolean securityReviewApproved) {
            if (actor.isBlank() || ticket.isBlank()
                    || !securityReviewApproved) {
                throw new SecurityException("Approval is required");
            }
            return transition(State.SUSPENDED, State.ACTIVE);
        }

        private KeyRecord transition(State expected, State target) {
            for (;;) {
                KeyRecord old = current.get();
                if (old.state() != expected) {
                    throw new IllegalStateException(
                            "Invalid transition from " + old.state());
                }
                KeyRecord next = new KeyRecord(
                        old.keyId(), old.keyVersion(), target,
                        old.allowedPurposes(), old.revision() + 1);
                if (current.compareAndSet(old, next)) {
                    return next;
                }
            }
        }
    }

    public static void main(String[] args) {
        KeyRecord key = new KeyRecord(
                "billing-sign-key", 3, State.ACTIVE,
                Set.of(Operation.SIGN), 7L);
        Gate gate = new Gate(key);

        System.out.println("Sign before suspend: "
                + gate.authorize(Operation.SIGN, true, true).allowed());
        System.out.println("Decrypt on sign-only key: "
                + gate.authorize(Operation.DECRYPT, true, true).allowed());

        KeyRecord suspended = gate.suspend("security-operator", "INC-123");
        System.out.println("State after suspend: " + suspended.state());
        System.out.println("Sign while suspended: "
                + gate.authorize(Operation.SIGN, true, true).allowed());

        try {
            gate.reactivate("security-operator", "INC-123", false);
            throw new AssertionError("Approval should be required");
        } catch (SecurityException expected) {
            System.out.println("Reactivation without approval rejected");
        }

        KeyRecord active = gate.reactivate(
                "security-operator", "INC-123", true);
        System.out.println("State after approved review: " + active.state());
        System.out.println("Sign after approved review: "
                + gate.authorize(Operation.SIGN, true, true).allowed());
        // This is only a policy demo; there is no real signing or real IAM.
    }
}
~~~

Save as **SuspendedKeyPolicyDemo.java**, then run with JDK 17+:

~~~bash
javac SuspendedKeyPolicyDemo.java
java SuspendedKeyPolicyDemo
~~~

Expected output:

~~~text
Sign before suspend: true
Decrypt on sign-only key: false
State after suspend: SUSPENDED
Sign while suspended: false
Reactivation without approval rejected
State after approved review: ACTIVE
Sign after approved review: true
~~~

### 10.1. Why is the demo not enough for production?

1. **Only uses AtomicReference within one JVM.** It does not synchronize with other nodes, HSMs, KMS, or already-exported plaintext keys.
2. **Pre-operation check is not atomic with the operation.** A race can happen between **authorize** and the actual **Sign** call. Enforcement should live at the cryptographic execution point or use a lease/revision mechanism with a clear contract.
3. **IAM/tenant booleans are mocked data.** Production must authenticate identity and check permissions by key ID/version, purpose, tenant, and environment.
4. **The securityReviewApproved parameter is illustrative only.** It does not replace an approval workflow, investigation evidence, or separation of duties.
5. **No provider error or propagation state.** Real KMS/HSM failures, consistency, retries, timeouts, and in-flight operations must be handled.
6. **Does not manage key material.** The record holds no private key or DEK and performs no cryptographic operations; all material must stay in a protected store.
7. **No durable auditing.** Production must persist actor, reason/ticket, key version, policy revision, decision, and effective time in a controlled audit system.
8. **Not all operations share the same policy.** Public-key verification can run outside KMS; deactivated may allow decrypt-only, while compromised normally cannot be reactivated.

What the example gets right is **denying by state before permitting purpose/IAM**, **policy versioning**, and **valid-only transitions**. Guarantees on suspension timing, synchronization, and reliability must come from the real control-plane/data-plane architecture.

## 11. Testing the Suspended state properly

### 11.1. Test matrix by state and operation

| Test case | Expected | Meaning |
|---|---|---|
| ACTIVE + valid caller/tenant/purpose + Sign | **ALLOW** | Standard operational path |
| ACTIVE + caller lacks permission + Sign | **DENY** | State does not bypass IAM |
| ACTIVE + Sign-only key + Decrypt | **DENY** | State does not bypass purpose |
| SUSPENDED + Sign/Encrypt/Wrap | **DENY** | Blocks producing new security outputs per policy |
| SUSPENDED + Decrypt/Unwrap/DeriveKey | **DENY by default** | Recovery if needed must use a separate controlled path |
| SUSPENDED + Verify with offline public key | **Depends on verifier trust policy** | Do not infer from private key API |
| SUSPENDED + reactivation request lacking approval | **DENY** | Do not unlock merely on timer expiration |
| COMPROMISED + reactivation request | **DENY** | Do not treat compromise as maintenance |
| DESTROYED + any secret-key operation | **DENY** | No material left to use by design |
| Event ACTIVE revision 41 arrives after SUSPENDED revision 42 | **Must not overwrite back to ACTIVE** | Stale-event protection |
| KMS unavailable during state check | **Fail per policy; do not auto-ALLOW** | Prevent unintended fail-open |
| Cipher/Sign request started before suspension | **Defined behavior and audited** | Control in-flight races |

Tests must verify **real behavior**, not just database field values. For instance, after confirming suspension of a specific key ID, attempt to call KMS **Sign/Decrypt** using a previously authorized workload in a safe test environment. Never use production keys or expose raw key material just to prove policy.

### 11.2. Testing with caches, aliases, and distributed clients

- **Cached DEK:** service fetched the DEK before receiving the suspend command; verify cache lifetime, workload shutdown capability, and real impact.
- **Key alias:** alias points from v3 to v4; verify clients holding **version v3** are blocked properly without bypassing via an old alias.
- **Multi-region:** verify when state takes effect and report replication lag per the provider contract.
- **In-flight batch:** a job decrypting many objects must support pausing/canceling per policy and complete auditing.
- **State revision:** old events must not "wake up" a key after a newer suspend event.
- **Recovery:** reactivation must fail if approval is missing, cryptoperiod expired, or key is marked compromised.
- **Auditing:** test that logs contain **key ID/version, actor, reason, timestamp, decision**, without leaking DEK/private key/PII.

### 11.3. Avoid bad tests

There is no basis for writing a test claiming "YAML says SUSPENDED so no old ciphertext can be decrypted." With DEK caches, plaintext keys outside KMS, or private keys on another host, that can be false. Also do not test by destroying a production key just to verify blocking; destruction is normally irreversible and requires its own workflow.

## 12. Incident runbook when a key must be suspended

A runbook should define **owner, key reference parameters, impact bounds, trigger criteria, approval authority, testing, and exit criteria**.

### 12.1. Before suspending

1. **Identify the key:** confirm key ID, version, algorithm, owner, purpose, environment, and tenant. Do not operate ambiguously via an alias when multiple versions exist.
2. **Define the incident:** suspension reason, evidence, risk level, incident/ticket ID, and expected impact.
3. **Review dependencies:** which services call **Encrypt/Decrypt/Sign/Unwrap/DeriveKey**, which jobs are running, and which caches hold keys.
4. **Prepare safe fallback:** is there a verified replacement key version, queue/retry mechanism, or appropriate read-only mode? Never fall back to plaintext, default keys, or weak algorithms.
5. **Approve per policy:** in emergencies a security role may suspend immediately, whereas reactivation requires a stricter workflow.

### 12.2. During execution

1. **Issue the suspend command** through the trusted control plane or update policy at the enforcement point per provider.
2. **Audit** actor, keyRef/version, reason, ticket, effective time, policy revision, and outcome.
3. **Verify data plane:** try a previously valid operation in a safe test environment/path and ensure the expected denied result.
4. **Reduce exposure outside KMS:** assess cached DEKs, session keys, exports, background jobs, tokens, key handles, and IAM.
5. **Monitor business errors:** queues, request timeouts, failed decrypts, failed signings, key aliases, open sessions, and un-updated regions.

### 12.3. After suspending

1. **Investigate:** determine whether the key was genuinely exposed or merely a configuration/operational error; scope the timeline and anomalous operations.
2. **Choose the branch:** approved reactivation, migrate/retire, or mark compromised and replace the key.
3. **If migrating:** determine whether **rewrap** or **re-encrypt** is needed, how old data can be recovered, and when the key may be destroyed.
4. **If reactivating:** verify safety conditions, policy, key purpose/cryptoperiod, approvals, and update all enforcement points.
5. **Preserve evidence:** audit logs, key-state transitions, decisions, and verification tests; do not store raw secrets in tickets.

### 12.4. Quick decision matrix

| Investigation outcome | Recommended decision | What must NOT be done |
|---|---|---|
| Misconfiguration fixed, no signs of key exposure, policy allows | Review and **reactivate** | Reopen before verifying enforcement and IAM |
| Reached retirement deadline, key material still trusted | Move to **deactivated/decrypt-only** if supported | Treat it as a compromise incident |
| Unclear whether key was exposed, risk remains high | Keep **suspended**, narrow permissions, investigate/rotate | Resume just to clear alerts |
| Confirmed private key/DEK/KEK exposure | Handle as **compromised**, revoke/replace, migrate data | Simply transition Suspended back to Active |
| Old data still needs the key for recovery | Plan approved **recovery/migration** | Destroy immediately without testing restore |
| No dependencies left, retention and approvals satisfied | Destroy per **key destruction process** | Confuse deleting an alias/UI record with destroying all key material |

## 13. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Only updating **status=SUSPENDED** in a database | KMS/HSM still allows operations | Block at enforcement point, verify data plane |
| Equating **Suspended** with **Destroyed** | Wrong expectations on recovery and remaining key material | Separate lifecycle state from material destruction |
| Thinking suspending a private key invalidates all old signatures | Offline verifiers still have public key and mathematically valid signatures | Design trust, certificate revocation, and time policies |
| Allowing **Decrypt** by default while Suspended without policy checks | Key under investigation may continue to be abused | Fail-closed, approved recovery exception |
| Re-enabling after timeout without investigation | Exposed key could be reused | Security review and risk-based decision |
| Only suspending KEK while apps cache plaintext DEKs | Data can still be read/encrypted offline | Cache policy, revoke credentials, stop workloads when needed |
| Changing alias without checking key versions | Bypass or broken historical ciphertexts | Pin/resolve version, audit migration |
| Ignoring multi-region propagation | Another region keeps processing Sign/Decrypt | Track policy revision and effective regions |
| Letting old ACTIVE event overwrite new SUSPENDED | Unintentionally reopens permissions | Monotonic revision, event authentication |
| Falling back to a local key on KMS timeout | Bypasses suspended state | Fail-closed when required by policy, approved recovery path |
| Rewrapping a compromised DEK and calling it safe | Attacker still holds the DEK | Rotate DEK, re-encrypt, and assess incident scope |
| Destroying KEK before handling old wrapped DEKs | Loses ability to read ciphertexts | Restore tests, migration, backup/retention review |
| Logging plaintext keys during investigation | Creates a new leak | Log only key ID/version, actor, operation, reason, outcome |
| Trusting KMS non-exportable prevents all abuse | Callers can still abuse Sign/Decrypt APIs | IAM, policy, quotas, auditing, and incident response |

## 14. Comprehensive scenario: Suspending a signing key and a data key

A Java platform has a **Billing Service** signing invoices with **RSA-PSS or Ed25519**, a **Customer Service** encrypting records with **AES-GCM**, and KEKs plus private signing keys managed in KMS/HSM.

An incident occurs when Billing Service credentials are suspected stolen and **Sign** volume exceeds normal thresholds. Simultaneously, Customer Service receives an alert that KMS policy allows too many workloads to call **Unwrap**.

**Response path:**

1. **Identify:** Security records exact **billing-sign-v5** and **customer-kek-v3**, purpose, owner, tenant/workload, and related assets.
2. **Suspend signing key:** block the Sign API for **billing-sign-v5** at the enforcement point; preserve metadata/audit for investigation. Do not export the private key into debug environments.
3. **Handle signed JWTs/documents:** distinguish already-issued signatures, cached public keys, and cases requiring trust revocation. If private key exposure is not yet confirmed, do not assume every prior document is forged.
4. **Suspend or tighten Unwrap policy:** for **customer-kek-v3**, choose blocking appropriate to risk level and data-read requirements. Do not grant a blanket decrypt exception just to avoid downtime while bypassing IAM.
5. **Inspect caches:** determine which DEKs Customer Service holds, their TTLs, and whether to stop instances or revoke sessions.
6. **Activate replacement:** create/verify new key versions in KMS/HSM; switch new operations to the new version once safe.
7. **Migration:** if KEK v3 remains trustworthy and policy permits, rewrap old DEKs. If the DEK itself was exposed, evaluate re-encrypting payloads with a new DEK.
8. **Audit/review:** record all transitions, denied operations, approved recovery operations, and data-plane verification results.
9. **Conclusion:** reactivate only if the root cause is resolved and there is no evidence of compromise; if the key was exposed, proceed with controlled replacement and destruction.

This scenario shows why the **Suspended** state should never be built as a simple on/off toggle in a UI. It must operate alongside **IAM, actual enforcement, auditing, historical data, trust policy, and key transition plans**.

## 15. Design review checklist for the Suspended state

1. **State definition:** what semantics does the name Suspended actually carry in the product and business system?
2. **Operations:** which Encrypt, Decrypt, Sign, Verify, Wrap, Unwrap, GenerateMac, and DeriveKey operations are blocked by policy?
3. **Enforcement:** is blocking enforced at the control plane, KMS/HSM data plane, or only the application? Are there bypass paths?
4. **Key reference:** do state transitions target explicit key ID/version, owner, and purpose rather than ambiguous aliases?
5. **IAM:** who has permission to Suspend, Reactivate, ManagePolicy, and execute crypto operations? Is separation of duties enforced?
6. **Incident evidence:** are reason, ticket, actor, timestamp, policy revision, and approval durably audited?
7. **Propagation:** are effective time, in-flight operations, and multi-region consistency defined?
8. **Cached material:** how can local DEKs/private keys/session keys/derived keys continue being used and how are they revoked?
9. **Cryptoperiod:** is reactivation denied if the key is expired, revoked, or compromised?
10. **History:** which ciphertexts, wrapped DEKs, signatures, public-key trusts, backups, and sessions still depend on the key?
11. **Recovery:** are there plans for decrypt-only exceptions, rewrap, re-encrypt, rotation, and restore testing before destruction?
12. **Testing:** are ALLOW/DENY, races, retries, stale events, fail-closed behavior, and recovery tested against the real enforcement point?
13. **Monitoring:** are there alerts for signature failures, KMS denials, cache bypasses, policy drift, and unauthorized reactivation events?
14. **Destruction/revocation:** is suspend separated from disable, certificate revocation, token revocation, crypto-erasure, and destruction?

### Self-check questions

**Question 1.** Does marking a key record SUSPENDED in a database guarantee preventing all Sign/Decrypt API calls?

**Answer:** **No.** You must identify and test the **enforcement point**. KMS/HSM, offline private keys, or cached DEKs may not read application state.

**Question 2.** When a signing private key is Suspended, do previously issued signatures automatically lose mathematical validity?

**Answer:** **No.** The public key can still Verify them. Whether to accept historical signatures still depends on trust policy, certificate status, timing, and investigation results.

**Question 3.** Can a key proven compromised be reactivated merely because the suspension timeout has expired?

**Answer:** **No.** A compromised key requires incident response/replacement; never treat timeout expiration as proof the material is safe.

**Question 4.** Why can suspending a KEK make old data unreadable even though AES-GCM ciphertexts did not change?

**Answer:** Because the application may need to **Unwrap the DEK** through the suspended KEK before decrypting. If KMS blocks Unwrap and there is no cached DEK or authorized recovery path, plaintext cannot be recovered.

**Question 5.** Does suspending a KEK guarantee stopping an application holding a plaintext DEK in cache from decrypting?

**Answer:** **No.** The application can use the DEK offline. Caches, credentials, workloads, and sessions must be managed per the threat model.

**Question 6.** Does returning a key to Active and rewrapping DEKs make a compromised DEK secure again?

**Answer:** **No.** Rewrapping does not replace the DEK. If the DEK was exposed, you must consider rotating the data key, re-encrypting, and evaluating affected ciphertexts.

**Question 7.** Can a verifier using a public key stored in a JWKS cache accept a JWT signed before the key was suspended?

**Answer:** **Possibly**, depending on policy. Suspending a private key in KMS does not automatically update JWKS caches, token/session revocation, or verifier trust rules.

**Question 8.** Is it acceptable to treat a KMS timeout as SUSPENDED and automatically fall back to a local key to avoid downtime?

**Answer:** **No.** Operational unavailability differs from a suspension decision. Uncontrolled fallback can bypass policy; fail-closed behavior or an approved recovery path is required.

**Question 9.** An Active event revision 41 arrives after Suspended revision 42. Should the late event be applied to reactivate?

**Answer:** **No.** Revisions and event sources must be checked; old events must not overwrite newer states merely by arriving late.

**Question 10.** Are Suspended and Destroyed equivalent?

**Answer:** **No.** Suspended generally preserves key material and permits controlled recovery; Destroyed involves destroying key material per contract. Both are also affected by backups and copies outside the key store.

**Core takeaway:** **The Suspended state is a controlled temporary block in the key lifecycle, not key destruction or proof that the key remains safe.** A proper implementation must specify **blocked operations, IAM, enforcement location, effective time, key ID/version, caches, historical data, auditing, and investigation/recovery paths**. Restoration may only occur when policy and security evidence permit; compromised keys must undergo replacement, revocation, and destruction under the appropriate lifecycle.
