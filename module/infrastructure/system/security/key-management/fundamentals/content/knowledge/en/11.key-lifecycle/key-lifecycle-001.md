# Pre-activation state — The pre-activation state in the cryptographic key lifecycle

## 1. What is the pre-activation state?

**Pre-activation state** is the stage in which a **cryptographic key has been generated or established and is managed as an asset**, but is **not yet authorized to perform operational cryptographic operations for its intended purpose**. The key may already exist in a KMS/HSM and already have an identifier, algorithm, owner, policy, and approved backup; however, protecting new data or creating production signatures with that key must **remain closed**.

For example, an enterprise prepares to replace the invoice signing key `invoice-signing-v1` with `invoice-signing-v2`. Key `v2` is generated early in the HSM, the associated public key and certificate are distributed to verifiers, and usage permissions are reviewed, but the official cutover time has not yet arrived. During that period, `v2` is in the **pre-activation** state under the lifecycle management model, and the production invoice signing service must not be allowed to call `Sign` with `v2`.

The benefit of this state is **separating key preparation from authorization to use the key**. As a result, teams have time to verify key material, distribute metadata, configure IAM, rehearse failure handling, and obtain approvals before the key produces any production cryptographic output.

Within the scope of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, pre-activation is a cross-cutting control point across **key generation, provisioning, storage, usage, rotation, revocation, and destruction**, connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

> **Principle:** **A key being created does not mean the key is authorized for use.** Pre-activation is only secure when there is a mechanism preventing unauthorized *cryptographic use* at the enforcement point, rather than merely labeling `PRE_ACTIVATION` in a database.

### Learning objectives

After this lesson, learners should be able to:

1. Distinguish the **pre-activation** state from key generation, provisioning, active, suspended, and deactivated.
2. Establish **activation conditions** with an owner, custodian, approvals, and audit evidence.
3. Design **fail-closed** mechanisms so applications do not accidentally use a new key.
4. Plan safe **rotation/cutover** for DEKs, KEKs, signing keys, and agreement keys.
5. Understand the difference between **policy-level** lifecycle states and **actual KMS/HSM states**.

## 2. Key state concepts and lifecycle diagram

In the key management model commonly used in documents such as **NIST SP 800-57**, logical key states are distinguished by **capability and authorization for use**. Specific naming can vary across standards, libraries, and products; the following diagram is an **educational model**, not a universal API for every KMS.

~~~mermaid
stateDiagram-v2
    [*] --> PreActivation: Generate or establish key
    PreActivation --> Active: Conditions met and approved
    PreActivation --> Compromised: Suspected exposure or bad provenance
    PreActivation --> Destroyed: Destroy before use
    Active --> Suspended: Temporarily block per policy
    Suspended --> Active: Restore after review
    Active --> Deactivated: Stop using for new operations
    Suspended --> Deactivated: Officially retire from use
    Active --> Compromised: Key exposure detected or suspected
    Suspended --> Compromised: Compromise confirmed/detected
    Deactivated --> Compromised: Historical compromise detected
    Deactivated --> Destroyed: No dependencies and retention ended
    Compromised --> Destroyed: Remediate impact, destroy material
    Destroyed --> [*]
~~~

### Meaning of the main states

| State | Governance meaning | Typical operational cryptographic operations |
| --- | --- | --- |
| **Pre-activation** | Key has been generated/established but is not yet authorized for its intended use | Production use **not yet permitted**; testing/administration only under a separate policy |
| **Active** | Key is approved and within its usage period | Permits only the specified operations such as `Encrypt`, `Sign`, `GenerateMac`, `DeriveKey`, etc. |
| **Suspended** | Temporarily paused while awaiting investigation or review | By conservative default, blocks sensitive operations; exceptions depend on policy |
| **Deactivated** | No longer used to protect/create new data | May still permit `Decrypt`, `Verify`, or legacy retrieval according to policy |
| **Compromised** | Key is exposed or considered no longer trustworthy | Requires isolation, permission restriction, impact assessment, and key replacement |
| **Destroyed** | Key material has been destroyed via a verified mechanism | Can no longer perform operations using that material |

**Active does not mean "every operation is permitted"**. For example, an active signing key should only be used to sign content within its business scope; it is not automatically permitted to decrypt, perform key agreement, or sign every incoming API request.

**Deactivated does not necessarily mean `Disabled` in a KMS**. An old decryption key may no longer be used to encrypt new data while remaining open for authorized decryption operations. In that case, the KMS may still report the resource as `Enabled`; business policy is what distinguishes *protecting new data* from *unprotecting old data*.

### Pre-activation is not a "non-existent" key

A **planned** record where a key has not yet been generated is usually only a resource plan; a key in the **pre-activation** state already has an identifier and key material or a key handle according to the architecture. **Generating a key**, **placing it into a key store**, and **authorizing key usage** are three milestones that can occur at different times.

## 3. Why is a pre-activation phase necessary?

### 3.1. Reducing the risk of unready deployment

Generating a signing key before the release date gives operations teams time to:

- Register the **key ID/version** and owner.
- Issue a certificate with the right public key, algorithm, and key usage.
- Distribute the **public verification key/certificate** to relying parties.
- Test that recipients support the intended algorithm and trust chain.
- Configure policy so only approved signing services can call `Sign`.
- Rehearse the cutover, incident, and rollback plans without producing production signatures with the new key too early.

If a key is enabled immediately upon generation before parties receive the public key, newly signed data may fail verification. Conversely, if the public key is distributed early while the private key is not yet protected, the waiting period can become an attack window.

### 3.2. Preventing environment and purpose mix-ups

Keys for `dev`, `test`, `staging`, and `production` must have separate scopes. A new key accidentally created in production should not automatically be allowed to `Decrypt` or `Sign`. The pre-activation model requires **explicit proof** that the key has the right type, environment, tenant, data scope, algorithm, lifecycle, and consumer.

### 3.3. Separation of duties in key operations

The **key owner** approves purpose and timing; the **key custodian** ensures the key is generated/stored securely; the **security reviewer** evaluates configuration and risk; and the **application/key user** only executes granted operations. A single principal should not create a key, edit policy, self-approve, and activate it to sign sensitive data.

### 3.4. Supporting zero-downtime key rotation

Separating **preparation** from **activation** enables a dual-version rollout model:

~~~text
T0: v1 is active; v2 is newly created and in pre-activation
T1: v2 has policy, metadata, documentation, and verification path ready
T2: approval and cutover: v2 becomes active to protect new data
T3: v1 stops creating new data/signatures, may remain usable for historical data
T4: v1 is retired or destroyed after dependencies and retention end
~~~

T2 must not be treated as "just swap an alias and call it done" when multiple services, KMS policies, certificate stores, backups, and clients depend on it.

## 4. What is permitted during pre-activation?

It is necessary to distinguish **administrative/validation activities** from **using the key for production cryptographic tasks**.

| Activity | Permitted before activation? | Conditions |
| --- | --- | --- |
| Generate key and create key handle | **Yes** | Appropriate CSPRNG/DRBG, correct algorithm and provenance |
| Record key ID, owner, usage, key version | **Yes** | Trustworthy metadata containing no secret key material |
| Distribute public key/certificate | **Possible** | Verify identity, certificate, and distribution channel; do not announce for new signing yet |
| Inspect metadata, parameters, certificate | **Yes** | Without opening production usage permissions |
| Test proof of possession or trial operations | **Possible** | Only through an approved test workflow isolated from business data |
| Create backup or configure replication | **Possible** | Per key policy and KMS/HSM-supported backup mechanisms |
| Prepare IAM and conditional policies | **Yes** | Production permissions must remain blocked until activation |
| Use to encrypt new production data | **No** | Only when active and granted corresponding permissions |
| Use to sign production documents | **No** | Only when active and the signing workflow is approved |
| Use as an agreement key for production sessions | **No** | Only after protocol/key usage permits it |
| Export private key/DEK to a file for debugging | **Should not** | Usually violates key protection policy; not a prerequisite for activation |

**Subtle point:** Certain cryptographic verification checks or **proof of possession** operations may be permitted during pre-activation, depending on standards and procedures. Therefore, do not state rigidly that "every cryptographic command is illegal before activation." What must be prohibited is **unapproved business/production use**; special verification operations must be governed and audited separately.

### Key usage before activation can be constrained per operation

For example, for a signing key, `GetPublicKey` and certificate inspection may be allowed, while `Sign` from production applications must be blocked. For a KEK, `DescribeKey` metadata reads may be allowed without opening `WrapKey` for new DEKs. For a generated DEK, algorithm and storage permissions may be verified, while prohibiting use on real data.

Any testing exception must use **test data**, **test identities**, an approved scope, and approval evidence; exceptions must not be used to perform disguised production operations.

## 5. Prerequisites to meet before activation

An activation readiness checklist should include at least six groups of conditions.

### 5.1. Key validity and generation provenance

- Key material is generated by an approved **CSPRNG/DRBG** or cryptographic module, not from a timestamp, fixed seed, or predictable random source.
- Algorithm, key size, curve, purpose, and parameters match policy (e.g., AES-256, ECDSA P-256, RSA-PSS, X25519 as applicable).
- If importing a key into a KMS/HSM, there is evidence of **imported material provenance**; putting a weak key into an HSM does not make it strong.
- No compromise incident, duplicate key material from cloning, private key leakage, or untrusted generation source has been detected.

### 5.2. Identification and metadata

- Key ID/version is unambiguous and bound to the right environment, tenant, owner, and application.
- Metadata exists for key usage, cryptoperiod, algorithm, protection level, and recovery plan.
- Aliases, certificates, and public keys point to the **intended key version**, not confused with the currently active version.

### 5.3. Access permissions and separation of duties

- IAM/key policies restrict `Encrypt`, `Decrypt`, `Sign`, `GenerateMac`, `DeriveKey`, `Wrap`, and `Unwrap` to actual operational need.
- Only authorized humans/software can change state, modify policy, or update aliases.
- An independent approver is accountable; sensitive operations may require **dual control**.
- Auditing for key creation, configuration, and approval is active; logs do not contain private keys, DEKs, KEKs, or session secrets.

### 5.4. Operability and compatibility

- Necessary flows have been tested in an **isolated environment or approved test mechanism**, without confusing pre-activation testing with serving production.
- Clients/recipients have received the new public key/certificate if signature verification is required.
- Operations teams have runbooks for failed activation, rollback, key version incidents, and owner contacts.

### 5.5. Backup and recovery

- It has been determined whether losing the key causes loss of data decryption capability.
- For non-exportable private keys/KEKs, actual KMS/HSM replication and backup/DR mechanisms have been evaluated.
- Do not create plaintext copies of key material just for "easy recovery"; if recovery is needed, use an approved and strictly controlled mechanism.

### 5.6. Approval and timing

- An **activation date/time** and standardized timezone exist, typically stored in UTC using an `Instant` type.
- The procedure clearly defines **pass/fail** criteria. Missing any mandatory condition must **fail closed**.
- It is decided who has authority to delay, cancel the plan, execute rollback, and notify dependent services.

## 6. Pre-activation and cryptoperiod

**Cryptoperiod** is the time span during which a key is authorized for a specific purpose under cryptographic policy. The **activation date** is often a key milestone in the cryptoperiod, though it does not replace the full usage lifetime concept.

A key can have multiple time boundaries:

~~~text
key_created_at:       2030-01-02T08:00:00Z
activation_not_before:2030-01-10T00:00:00Z
new_protection_until: 2030-04-10T00:00:00Z
legacy_processing:    per policy after the new-protection period
destroy_after:        only after dependencies and retention end
~~~

This is an **example schedule**, not an actual policy. Key `v2` may be created on January 2 yet **not permitted for production signing/encryption** before January 10.

### 6.1. "Scheduled activation" must have state control

Do not simply check `now >= activationNotBefore` and automatically open permissions. Both are needed:

~~~text
AllowedNewUse =
    (lifecycleState == ACTIVE)
    AND approvalIsEffective
    AND (now >= activationNotBefore)
    AND (now < newUseNotAfter)
    AND principalHasRequiredPermission
    AND operationMatchesKeyUsage
    AND keyIsNotCompromised
~~~

Application-level checks are only **one layer**. Actual permissions at the KMS/HSM, key policy, and key provisioning layer must stay synchronized with state. If metadata says `PRE_ACTIVATION` yet a principal can call `Sign` directly via the KMS, the control model **has failed**.

### 6.2. Clocks and timezones

- Store timestamps in UTC and use `Instant`/timestamps with explicit timezones; do not rely on ambiguous local time strings.
- Have a policy for **clock skew**, time source health, and handling incorrect system clocks. Avoid each node independently deciding activation on different unsynchronized clocks.
- Effective time should be established by a **trusted control plane**, rather than solely by each application process's local clock.
- If changing activation time or performing an emergency pause, ensure the change **takes effect before new operations**, without depending on un-invalidated caches.

**Do not confuse activation timestamps with digital signature timestamps.** The time a key is **authorized to sign** is a governance policy. A **trusted timestamp from a TSA** for a signature is cryptographic evidence of a hash/signature's existence at or before the attested time. The two pieces of information do not substitute for each other.

## 7. Pre-activation by key type

### 7.1. Symmetric DEKs: preparing before encrypting new data

A DEK used for AES-GCM must have key material with sufficient entropy, a key ID/version, encryption permissions, and nonce rules. During pre-activation, the system may generate the new DEK and verify metadata and DEK protection paths. However, it **should not start using the new DEK to encrypt production records** before the official cutover.

Upon activation, all instances writing new data must identify the right DEK version. Using the same DEK across multiple nodes also requires managing **non-repeating AES-GCM nonces under the same key**. Activating the right key while allocating nonces incorrectly can still break security.

**Pre-generating every DEK is not always necessary.** Many systems generate DEKs on demand and activate them almost immediately within a workflow; pre-activation can be very short and contained inside a controlled transaction. The state concept remains useful for defining conditions that permit usage.

### 7.2. KEKs and envelope encryption

A KEK in a KMS/HSM may be generated in advance to prepare for rotating DEK wrapping. The pre-activation state allows verifying **Wrap/Unwrap** permissions and policy access, while not yet using that KEK as the **official protection layer for new DEKs** before the approved time.

For example, `kek-v2` is created and configured in the KMS, while the system continues wrapping new DEKs under `kek-v1` until cutover. After `kek-v2` becomes active, new encryption flows use `kek-v2` per policy. **Rewrapping old DEKs** is a separate process, often requiring `kek-v1` to be retained for `Unwrap` until confirming no dependent wrapped keys remain.

**Switching KEKs is not the same as switching DEKs.** Changing only the KEK may allow data ciphertexts to remain untouched; changing the DEK typically entails evaluating data re-encryption.

### 7.3. Digital signing keys

Signing keys usually require the most preparation: generating the private key, protecting it as non-exportable when appropriate, issuing a certificate, distributing the public key, validating the trust chain and key usage, configuring service identity, `Sign` policy, and planning continued verification of old signatures.

During pre-activation, it is especially important to block **production signing** with the new key before its public key/certificate has been accepted by verifiers. If proof of possession or technical verification checks happen before activation, they must be controlled and must not produce unintended business signatures.

**A certificate's validity start time (`NotBefore`)** and the time the private signing key is authorized for use by procedure **are not the same concept**. A certificate may already be valid in PKI while the organization has not yet approved the key for production signing. Conversely, internal policy cannot make an expired or not-yet-valid certificate accepted by recipients.

### 7.4. ECDH/X25519 key agreement keys

For **static agreement keys**, pre-activation can be the phase for distributing the public key and verifying peer trust before allowing `DeriveKey` for new sessions. When rotating keys, both sides must agree on group, format, KDF, key version, and anti-MITM policy.

For **ephemeral ECDHE**, the pre-activation phase may be very brief or managed **implicitly inside the handshake state machine**: an ephemeral key pair is generated, the peer key is authenticated per protocol, and only then is the shared secret fed into the traffic key derivation schedule for the session. Each short-lived ECDHE private key should not require a manual approval workflow, yet the system must still ensure **the secret is not used before required protocol checks complete**.

### 7.5. HMAC keys and password-derived KEKs

A new HMAC key should only begin generating production MACs after verifiers have received the right key version and corresponding permissions. For password-derived KEKs, "pre-generating" may not apply because the KEK is only derived once a valid password/secret input is provided; pre-activation here mainly means **preparing the algorithm, salt/KDF parameters, wrapped DEK format, and recovery path**.

Do not treat pre-activation as a reason to **store passwords, raw KEKs, or private keys in plaintext** inside configuration systems.

## 8. Key inventory: what to record before activation

An inactive key is still a **sensitive asset** and needs its own management record. A conceptual schema:

~~~yaml
keyId: "billing-signing-v2"
version: "v2"
lifecycleState: "PRE_ACTIVATION"
purpose: "SIGN"
algorithm: "ECDSA_P256_SHA256"
environment: "production"
owner: "billing-security-owner"
custodian: "platform-key-management"
keyMaterialLocation: "HSM key handle (contains no secret)"
createdAtUtc: "2030-01-02T08:00:00Z"
activationNotBeforeUtc: "2030-01-10T00:00:00Z"
newUseNotAfterUtc: "2030-04-10T00:00:00Z"
allowedProductionOpsBeforeActivation: []
approvedSignService: "billing-signing-service"
approvalRef: "approval-record-id"
testEvidenceRef: "reviewed-test-report-id"
certificateRef: "certificate-identifier"
recoveryPolicyRef: "policy-version"
auditCorrelationId: "request-id"
~~~

This is **illustrative metadata**, **not a YAML file to commit to a repo or a config accepted directly by a KMS**. Fields such as `owner`, `approvalRef`, and `policyRef` must cross-reference the real authorization system. Never store raw private keys, DEKs, KEKs, seeds, passwords, or HMAC keys in inventory.

### Rules for metadata

- `keyId` + `version` must clearly distinguish key versions, rather than relying solely on mutable aliases.
- `algorithm`, `purpose`, and `environment` must be checked against the actual **key type** and material format, rather than blindly trusting metadata strings.
- `lifecycleState` and `approvalRef` must be updated by a **trusted control plane**; an arbitrary application must not write `ACTIVE` itself.
- `activationNotBeforeUtc` is a **necessary condition**, not a sufficient condition.
- When unplanned changes occur, record version history, approver, reason, timestamp, and final state.

## 9. KMS/HSM: conceptual states and product states do not match

A major implementation challenge is that **NIST-style lifecycle states** and **KMS provider resource states** do not share the same set of names or semantics.

| Concept | Lifecycle model | How it may be represented in a specific KMS/HSM |
| --- | --- | --- |
| Key created but not yet used | **Pre-activation** | Created resource + policy blocking cryptographic operations; or product-specific pending/import state |
| Key authorized for use | **Active** | Key enabled + appropriate IAM/key policy + cutover time + app routing |
| Temporarily paused permissions | **Suspended** | Disable or block principals/operations per policy |
| Stopped protecting new data | **Deactivated** | Applications stop selecting old key version; may retain decrypt/verify permissions |
| Suspected exposure | **Compromised** | Incident state outside KMS + disable/revoke/grant cleanup/rotate |
| Destruction | **Destroyed** | Material deletion/destruction, possibly going through pending deletion and backup rules |

**Not every KMS has a `SetKeyState(PRE_ACTIVATION)` API**. Moreover, some KMS services create new keys in a state that is **immediately usable** if a principal is granted permission. If the design requires pre-activation, the team must build an **actual blocking layer** using IAM/key policies, disable controls, routing/aliases, and control-plane gates according to what the product supports.

### Avoid "application-only flagging"

Failure mode:

~~~text
App database: lifecycleState = PRE_ACTIVATION
KMS API: service-role is still granted kms:Sign on the newly created key
=> service-role or an attacker calling KMS directly can still sign.
~~~

The remediation is **defense in depth**:

1. Block pre-activation usage in the application's **control plane/routing**.
2. Restrict operational permissions **at the KMS/HSM or provider side** until the authorized time.
3. Require permission/time/state checks on the request-handling path.
4. Audit **state changes**, **policy edits**, **alias changes**, and **actual cryptographic operations**.
5. Test that application principals **cannot** call `Sign`/`Encrypt`/`DeriveKey` on an inactive key, even when bypassing the normal application layer.

### When can KMS `Disabled` be used to simulate pre-activation?

This **can** be a measure if the service supports appropriate enable/disable semantics and does not block legitimate preparation steps. However, `Disabled` may block **all** operations, including certain tests or valid decryptions. State changes must be evaluated for their impact on other permissions rather than treated as an absolute 1-to-1 mapping with pre-activation.

**Pending import, pending replication, or pending deletion** also carry platform-specific semantics and are not automatically equivalent to pre-activation.

## 10. Java 11+ example: checking policy before using a new key

The following code illustrates an **application-layer policy gate**: a key is only allowed for protecting new data when its logical state is `ACTIVE`, the current time is within the approved window, and the operation matches its purpose. **There is no key material** in this example; everything is metadata. Thus, the code **neither creates nor executes a real key** and **cannot replace KMS/HSM IAM**.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.EnumSet;

public final class PreActivationGateDemo {

    enum LifecycleState {
        PRE_ACTIVATION, ACTIVE, SUSPENDED,
        DEACTIVATED, COMPROMISED, DESTROYED
    }

    enum Operation {
        ENCRYPT, SIGN, GENERATE_MAC, DERIVE_SESSION_KEY
    }

    static final class KeyMetadata {
        final String keyId;
        final LifecycleState state;
        final Instant activationNotBefore;
        final Instant newUseNotAfter;
        final EnumSet<Operation> permittedOperations;

        KeyMetadata(
                String keyId,
                LifecycleState state,
                Instant activationNotBefore,
                Instant newUseNotAfter,
                EnumSet<Operation> permittedOperations) {

            if (keyId == null || keyId.isEmpty()
                    || state == null
                    || activationNotBefore == null
                    || newUseNotAfter == null
                    || !activationNotBefore.isBefore(newUseNotAfter)
                    || permittedOperations == null) {
                throw new IllegalArgumentException("Invalid metadata");
            }

            this.keyId = keyId;
            this.state = state;
            this.activationNotBefore = activationNotBefore;
            this.newUseNotAfter = newUseNotAfter;
            this.permittedOperations = permittedOperations.clone();
        }
    }

    static void requireAuthorizedForNewUse(
            KeyMetadata key, Operation requested, Clock clock) {

        Instant now = Instant.now(clock);

        if (key.state != LifecycleState.ACTIVE) {
            throw new SecurityException(
                    "Key is not active: " + key.keyId);
        }
        if (now.isBefore(key.activationNotBefore)
                || !now.isBefore(key.newUseNotAfter)) {
            throw new SecurityException("Outside activation window");
        }
        if (requested == null
                || !key.permittedOperations.contains(requested)) {
            throw new SecurityException("Operation not permitted");
        }
    }

    public static void main(String[] args) {
        Instant from = Instant.parse("2030-01-10T00:00:00Z");
        Instant until = Instant.parse("2030-04-10T00:00:00Z");
        Clock demoClock = Clock.fixed(
                Instant.parse("2030-01-11T12:00:00Z"),
                java.time.ZoneOffset.UTC);

        KeyMetadata pending = new KeyMetadata(
                "billing-signing-v2",
                LifecycleState.PRE_ACTIVATION,
                from, until, EnumSet.of(Operation.SIGN));

        try {
            requireAuthorizedForNewUse(
                    pending, Operation.SIGN, demoClock);
            throw new AssertionError("Must not authorize pending key");
        } catch (SecurityException expected) {
            System.out.println("PRE_ACTIVATION: rejected");
        }

        // ACTIVE metadata is only issued by the control plane
        // after verifying approvals and applying policies at the HSM/KMS.
        KeyMetadata activated = new KeyMetadata(
                "billing-signing-v2",
                LifecycleState.ACTIVE,
                from, until, EnumSet.of(Operation.SIGN));

        requireAuthorizedForNewUse(
                activated, Operation.SIGN, demoClock);
        System.out.println("ACTIVE: allowed for SIGN");

        try {
            requireAuthorizedForNewUse(
                    activated, Operation.ENCRYPT, demoClock);
            throw new AssertionError("Wrong operation must fail");
        } catch (SecurityException expected) {
            System.out.println("ENCRYPT: rejected for signing key");
        }
    }
}
~~~

### Expected output

~~~text
PRE_ACTIVATION: rejected
ACTIVE: allowed for SIGN
ENCRYPT: rejected for signing key
~~~

### What the example gets right

- State and timestamps are **both checked**, rather than looking only at an alias.
- Using `Instant` and `Clock` makes UTC boundary checks deterministic to test.
- A signing key only permits `SIGN`, not expanding by default to `ENCRYPT`.
- During pre-activation, usage requests are blocked **fail closed**.

### What the example does not solve yet

**This is only a policy logic example.** Production additionally requires:

1. **Principal identity authentication** and permission checks at the control plane/KMS/HSM.
2. **A trusted metadata source**, preventing callers from supplying `state=ACTIVE` themselves.
3. **Atomic activation** with versioning/compare-and-swap, preventing two actors or two jobs from writing conflicting states.
4. **Operation ordering guarantees:** KMS permissions, routing aliases, and active records must transition via a controlled workflow; partial update failures must be handled.
5. **Immediate revocation capability:** if compromise is detected, application metadata caches must not continue permitting use of the old key.
6. **TOCTOU controls:** between `requireAuthorizedForNewUse` and the `KMS Sign` call, the key might have been suspended. The KMS operation itself must also be constrained by current permissions/state.
7. **Audit and monitoring:** checking approval decisions, verification results, actual usage operations, and alerts.

Do not treat a caller-instantiated `KeyMetadata activated` object as proof of approval in production. In the example, constructing an `ACTIVE` object only illustrates check logic across two states; real state-change authority must be tightly restricted.

## 11. Activating and switching key versions: signing key case study

Suppose **billing-service** needs to rotate from `signing-v1` to `signing-v2` while still allowing customers to verify old invoices.

### Safe steps

1. **Key owner** approves the algorithm, purpose, cryptoperiod, and planned cutover milestone.
2. **Key custodian** creates `signing-v2` in the HSM, preferably with a non-exportable private key per policy. Key `v2` is in pre-activation, with production `Sign` blocked.
3. Obtain the certificate/distribute public key `v2` and verify clients' ability to validate signatures. Technical tests are isolated from production invoice flows.
4. Verify trust stores, key usage, algorithm, certificate validity times, IAM, logs, and that no party is accidentally using `v2`.
5. **Security reviewer** confirms preflight; an independent approval workflow authorizes the state transition.
6. The control plane brings `v2` into the permitted scope and shifts **new signing** traffic to `v2` via a controlled mechanism; every change is audited.
7. After confirming most/all new signing flows have switched, stop allowing `v1` to sign new data and move `v1` to the appropriate retirement state.
8. Retain `v1`'s public verification key, certificate, and necessary evidence to verify **historical signatures**. Only destroy private key `v1` when no dependencies remain and retention requirements are satisfied.

~~~mermaid
sequenceDiagram
    participant Owner as Key owner
    participant Custodian as Key custodian
    participant Control as Control plane
    participant HSM as HSM/KMS
    participant App as Billing service
    participant Verifier as Verifier
    Owner->>Custodian: Approve creation of signing-v2
    Custodian->>HSM: Create key v2, block production Sign
    HSM-->>Control: Key ID v2, metadata, public key
    Control->>Verifier: Distribute public key/certificate v2
    Verifier-->>Control: Confirm verification readiness
    Owner->>Control: Approve activation per policy
    Control->>HSM: Apply v2 activation permissions/state
    Control->>App: Cutover new-signing routing to v2
    App->>HSM: Sign with authorized key v2
    HSM-->>App: Signature v2
    Control->>HSM: Stop new Sign with v1 per policy
    Note over Verifier: Still able to verify historical v1 signatures
~~~

The diagram is an illustrative architecture; the **exact implementation sequence** must match KMS capabilities, permissions, idempotency, and multi-service cutover plans. In particular, during the cutover window, behavior of nodes still holding stale caches/aliases must be controlled.

### Rollback plans must be prepared while the key is still in pre-activation

If `v2` has not yet been used in production, canceling the plan is relatively straightforward: keep `v1` active, revoke preparation permissions, and record the reason. However, if `v2` **has already issued real signatures or encrypted real data**, rollback **cannot assume new data does not exist**:

- Invoices already signed with `v2` still require the public key/certificate and valid verification evidence.
- Ciphertexts using DEK/KEK `v2` must remain decryptable or be migrated with verification.
- Do not destroy `v2` merely because applications routed back to `v1`.

**Routing rollback** is different from **destroying key material**.

## 12. Case study: preparing a KEK for envelope encryption

A service storing user records uses `KEK-v1` in KMS to wrap DEKs. The organization needs to create `KEK-v2` for a planned rotation.

### During pre-activation

- Create `KEK-v2` via a supported KMS mechanism ensuring proper randomness provenance.
- Record `keyId/version`, owner, **WRAP/UNWRAP** purpose, algorithm, policy, and cryptoperiod.
- Prepare permissions by service group, but **do not grant production Wrap permissions** to `v2` before approval.
- Ensure the service/metadata store can record **wrapped DEKs alongside the exact key version**, avoiding `v1`/`v2` confusion.
- Prepare a **rewrap** plan for old DEKs and test restore capability before stopping or deleting `v1`.

### When active

- Allow wrapping **new DEKs** under `KEK-v2` within the approved scope.
- Existing `v1` wrapped keys continue to be unwrapped with `KEK-v1` while dependent data remains.
- When rewrapping, verify integrity and update the wrapped DEK/metadata only after confirmed success. Do not confuse rewrapping with data re-encryption.
- Audit identity, key version, wrap/unwrap operations, state changes, and incidents, **without logging raw DEKs/KEKs**.

### Risk of skipping the pre-activation gate

If `KEK-v2` is usable immediately upon creation, a new instance could start wrapping DEKs with `v2` before older instances support unwrapping it. The result is that **some records are written successfully yet cannot be read by services still running older configurations**. This outage stems from lifecycle governance and rollout failure, not necessarily a flaw in AES or the KMS.

## 13. Separation of responsibilities and auditing

### Roles

| Role | Responsibilities before activation | Should not be permitted by default |
| --- | --- | --- |
| **Key owner** | Approve purpose, cryptoperiod, consumers, activation milestone, and risk | Edit IAM directly to use the key bypassing workflow |
| **Key custodian** | Generate/store key, configure KMS/HSM, backups, policy, and record evidence | Use private keys/DEKs outside assigned duties |
| **Application owner** | Compatibility testing, rollout preparation, routing/key version handling | Self-change logical state to ACTIVE |
| **Security reviewer** | Review algorithm, key usage, permissions, fail-closed design, and DR | Create approval evidence for their own changes |
| **Auditor** | Cross-check approvals, changes, test results, and state history | Modify audit logs or access key material |
| **Incident responder** | Authority to isolate, suspend, or revoke under emergency procedures | Permanently delete keys before dependency inventory |

### Minimum logging

A monitoring system should record:

~~~text
eventType: KEY_ACTIVATION_APPROVED
keyId: billing-signing-v2
fromState: PRE_ACTIVATION
toState: ACTIVE
requestedBy: identity-A
approvedBy: identity-B
effectiveAtUtc: 2030-01-10T00:00:00Z
appliedPolicyVersion: policy-07
controlPlaneRevision: revision-38
result: SUCCESS
correlationId: request-xxx
~~~

This sample record **contains no secrets**; in a real system, log integrity, identity source, and timestamps must be protected. An `approvedBy` field alone does not prove dual control if both identities are controlled by the same person.

Additionally audit **CREATE, IMPORT, GRANT, POLICY_CHANGE, ALIAS_CHANGE, ACTIVATE, SUSPEND, DEACTIVATE, DESTROY_SCHEDULED, DESTROY_COMPLETED** and actual cryptographic calls at the level of detail supported by the service.

### Useful monitoring metrics

- Number of pre-activation keys **past their planned date** without a follow-up decision.
- Number of production usage requests blocked on keys not yet active.
- Number of keys activated **missing approval evidence** or with invalid effective timestamps.
- Number of active keys lacking a current owner/custodian.
- Number of policy/alias edits near cutover milestones and unexpected version usage counts.
- Number of rollback incidents or ciphertexts/signatures produced with the wrong key version.

**Do not treat a metric of "0 blocks" as definitive proof that the policy works**: it may also mean nobody has run blocking tests. Direct **negative tests** against the protected principals and API paths are required.

## 14. Handling pre-activation failures

There are reasons an unused key still must be discarded or investigated.

| Scenario | Risk | Handling approach |
| --- | --- | --- |
| Wrong algorithm/length/curve vs. policy | Incompatible output or below security requirement | Do not activate; generate a new key with proper parameters |
| Key generated from untrusted entropy/RNG | Key material may be predictable | Do not use; evaluate source and regenerate from a trusted source |
| Private key exported outside procedure | Key may be exposed even without production signing | Isolate, investigate, generate replacement; do not just relabel |
| Wrong public key/certificate distributed | Recipients may trust the wrong key or fail verification | Halt cutover, fix trust distribution, and reconcile |
| IAM accidentally allowed `Sign` before activation | Key may have already produced real signatures | Block permission, inspect logs, identify generated signatures/ciphertexts |
| Missing approval or inappropriate approver identity | Unauthorized change | Fail closed, require independent approval |
| Desynchronization across nodes/regions | Some instances use v1, others use v2 off-plan | Pause rollout, restore routing, keep enough key versions to read data |
| Incorrect system time | Premature/late activation or service disruption | Use a trusted control plane, assess UTC/clock skew |
| Test used production key outside procedure | Test material/outputs may mix into real data | Separate environments/identities, investigate, and replace key if needed |
| Key scheduled for deletion | Risk of losing usage/recovery capability | Pause cutover, assess service state, cancel/recover per supported mechanism |

### When an inactive key is suspected of compromise

**You cannot assert "it isn't active yet, so it's certainly harmless."** Even without production use, the public key may have been registered with partners, material may have been backed up, API permissions may have been misconfigured, or test actions may have touched sensitive data. Copies and places trusting that key must be inventoried.

Actions typically include **blocking use**, preserving evidence, identifying the leak source, **generating new key material**, updating public keys/certificates/metadata, notifying dependent parties, and only proceeding with activation after a fresh preflight cycle.

### Can a key already marked Compromised be reactivated?

Usually you **should not** reuse key material that the organization has concluded is compromised. Changing an alias, rotating a keystore password, or moving it into an HSM does not erase stolen copies. A new key must be generated from a trusted source and historical impact assessed.

## 15. Common mistakes

| Mistake | Why it is wrong | Prevention |
| --- | --- | --- |
| Merging **CREATED** and **ACTIVE** into one state | Permits usage before approval | Separate logical state from execution permissions |
| Only storing `pre_activation=true` in a DB | KMS API can still accept `Sign`/`Encrypt` | Block at provider/IAM and actual execution paths |
| Using local server time without timezone | Nodes activate at different moments | UTC/`Instant`, consistent control plane |
| Pointing alias `current` to v2 before verifiers receive the key | New signatures cannot be verified | Preflight trust distribution and controlled cutover |
| Enabling new KEK before old code supports the version | Newly wrapped keys cannot be opened by some services | Deploy compatible readers first, then cut over |
| Using pre-activation to grant broad `Sign` rights for testing | Can be abused as a signing oracle | Dedicated test permissions, restricted data, and auditing |
| Treating KMS `Enabled` as owner-approved | Ignores purpose, timing, and policy | Independent lifecycle control plane |
| Treating KMS `Disabled` as always equivalent to pre-activation | May block testing or required data reads | Map states according to product semantics |
| Skipping backup/DR for private decrypt keys | Key loss causes data loss | Recovery policy, controlled restore tests |
| Deleting key v1 immediately after cutover | Loses ability to decrypt/verify historical data | Dependency inventory, retirement per key usage |
| Testing only the happy path, not denial paths | Pre-activation key may still be usable | Negative tests with application/KMS principals |
| Letting the same admin create, approve, and activate | Lacks separation of duties | Dual control/independent approval when required |
| Updating state after calling production crypto operations | Creates ciphertexts/signatures with an inactive key | Fail closed before every operation and at provider gates |
| Not keeping audit records of state changes | Hard to investigate who authorized key usage | Authenticated logs, retention, and review |
| Rotating keys without updating tokens, certificates, aliases | Clients cannot decrypt/verify | Complete rollout plan covering dependent systems |

## 16. Checklist for development and operations teams

Before transitioning a key from **PRE_ACTIVATION** to **ACTIVE**, verify:

1. **Key identity:** Are key ID/version, owner, custodian, environment, and purpose confirmed?
2. **Key material:** Was it generated/imported with proper entropy source, algorithm, length, and curve; with no evidence of leakage or misconfiguration?
3. **Storage location:** Does the key reside in an appropriate KMS/HSM/keystore with export/backup policies and access controls?
4. **Key usage:** Are allowed operations (`Encrypt`, `Sign`, `DeriveKey`, `Wrap`…) and authorized consumers clearly restricted? Are signing, decryption, ECDH, and HMAC separated per policy?
5. **Pre-activation blocking:** Have production calls been tested and rejected through the **actual KMS/HSM API**, not only via a database state flag?
6. **Approvals:** Is there approval evidence, separation of duties, authority to postpone/cancel, and an emergency procedure?
7. **Timing:** Are activation windows/cryptoperiods stored in UTC and enforced consistently by the control plane?
8. **Certificate/public key:** For signing or ECDH keys, have recipients received and verified the right key/cert/curve?
9. **Compatibility:** Do clients and services know how to look up the new key version, with valid fallback/rollback without using inactive keys?
10. **KMS/HSM:** Are the semantics of `Enabled`, `Disabled`, pending import/replication/deletion understood and mapped accurately?
11. **Symmetric keys and nonces:** For AES-GCM DEKs, are non-repeating nonce generation rules and key usage limits controlled?
12. **Envelope encryption:** For new KEKs, have wrap/unwrap/rewrap flows, wrapped-key metadata, and old ciphertexts been tested?
13. **Old data/signatures:** When v2 is active and v1 stops serving new business operations, do sufficient permissions remain to verify/decrypt history per policy?
14. **Auditing:** Are `CREATE`, `APPROVE`, `ACTIVATE`, `POLICY_CHANGE`, `USE`, `SUSPEND`, and `DESTROY` logged without exposing secrets?
15. **Incidents:** If the key is suspected compromised during pre-activation, is there a runbook to isolate, replace the key, and notify partners?
16. **Post-check:** After cutover, have active key versions in use, denial errors, latency, and impact on applications/recipients been observed?

### Key takeaway

**Pre-activation state** is the state where **a key has been generated or established but is not yet permitted for operational cryptographic use**. It separates **key preparation** from the **activation decision** to ensure algorithm, entropy provenance, key usage, KMS/HSM policies, permissions, certificates, recoverability, rotation schedules, and auditing are all ready. During implementation, **do not confuse logical lifecycle states with KMS resource states**: a key may be `Enabled` yet still must be blocked from production use until approved, and conversely `Disabled` is not the universal representation of every pre-activation. The most critical control is **failing closed directly at the operation execution point**, combined with independent approval and time/version checks. From here, the key lifecycle can proceed safely to **Active**, then **Suspended/Deactivated**, respond to **Compromised**, and finally reach **Destroyed** per policy, without losing the ability to protect or recover data that must be retained.
