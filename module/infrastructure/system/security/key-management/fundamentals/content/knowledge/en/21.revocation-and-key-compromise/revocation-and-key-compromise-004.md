# Suspend Key – Temporarily Suspending Cryptographic Keys When Risk Is Suspected or Usage Needs Isolation

**Suspend key** is the action of **temporarily halting some or all key-usage capabilities within a controlled scope**, in order to prevent new cryptographic operations, isolate a suspected compromise, or buy investigation time **without immediately executing an irreversible key-material destruction operation**. The goal of suspension is to **reduce present risk and preserve subsequent decision-making options**; it **does not by itself prove the key remains secret**, does not invalidate external copies, and does not replace **revoke, rotate, re-encrypt, trust update, or destroy** procedures when an incident requires them.

Within the **Revocation and compromise** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, key suspension sits between **key usage** and **revocation/handling of potentially exposed keys**. It connects directly to the full lifecycle—**generation → provisioning → storage → usage → rotation → revocation → destruction**—as well as symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, key inventory, cryptoperiods, auditing, and backup/DR.

> **Most important principle:** **Pausing KMS calls cannot force an attacker to forget a raw key they already know.** Conversely, **disabling a KEK** while data still depends on it can prevent legitimate applications from **unwrapping DEKs** and cause major disruption. Suspension must have **scope, objectives, approval authority, a recovery path, and exit criteria**—never treat it as an “absolute safety” button.

## 1. What is Suspend Key?

There are three common ways an organization implements the concept of “suspend”:

1. **Application/usage-policy suspension:** stop creating new ciphertexts or signatures with a key while permitting certain legacy read/Verify operations if policy allows. Example: Sign with S1 is disabled while verifying historical signatures continues under separate rules.
2. **Access-permission suspension:** revoke or temporarily lock grants, service accounts, role sessions, or key policies for a group of principals/operations. Key material stays inside KMS/HSM; other principals may continue using it if policy explicitly allows.
3. **Key-object disabling at KMS/HSM:** the provider blocks a set of cryptographic operations on a disabled key. Exact mechanics and scope **depend on the service and key type**, sometimes blocking both Decrypt/Unwrap and Encrypt/Wrap rather than only new writes.

In all three cases, the organization must know whether **it suspended *key material*, *key object*, *key usage*, *principal*, or *trust acceptance***. These are distinct layers.

### 1.1. Goals of suspension

- **Containment:** reduce or halt usage paths showing signs of abuse.
- **Time to investigate:** retain key material and evidence while verifying risk.
- **Limit further signing/encryption:** block unapproved new protections.
- **Reversible response when appropriate:** provide a path to restore service once root cause is fixed and the key is proven trustworthy.
- **Controlled migration:** facilitate moving to a successor key or ensuring legacy usage no longer generates new data.
- **Auditability:** record who decided, scope, rationale, duration, affected parties, and test outcomes.

**Do not treat reversibility as a promise that resuming is always allowed.** If investigation confirms a private key leaked, you typically must **rotate/revoke** rather than re-enabling it. Suspension may be an interim step toward **final revocation**.

### 1.2. Short example

Payment Service signs payment events with private signing key S1 in an HSM. SOC detects an unknown workload calling Sign S1. The security team can:

1. Block the unknown workload or revoke its credentials immediately.
2. Temporarily suspend new Sign operations under S1 within the appropriate scope.
3. Investigate issued signatures and consumers still trusting S1.
4. Generate key S2 under approval, distribute public key S2, and switch the signer.
5. Decide whether to **resume S1 or permanently revoke it** based on compromise evidence.

If S1 is the primary signing key for live transactions, disabling it completely could cause an outage. A containment option might be **blocking the anomalous principal first**, deploying a standby signer, and only then disabling S1, depending on severity. However, if letting S1 keep signing poses unacceptable harm, safety may outweigh availability.

## 2. How do suspend, revoke, disable, retire, expire, and destroy differ?

Across systems, state names are often inconsistent. What matters is the **actual security effect**.

| Concept | Purpose | Reversible? | Consequences to check |
| --- | --- | --- | --- |
| **Suspend** | Halts usage during investigation, maintenance, or transition. | **Potentially**, depending on policy and incident type. | Must verify which operations are actually blocked. |
| **Disable key** | Disables the key object via provider API. | May have `EnableKey`, though not every state/provider supports it. | Can block Decrypt/Unwrap as well and cause availability loss. |
| **Revoke access/grant** | Cuts permissions for an actor/identity. | Can re-grant legitimate access after approval. | Active sessions, propagation, and other roles may remain. |
| **Revoke trust/certificate** | Stops accepting an identity or public key per trust policy. | Mechanism-dependent; do not assume undoable. | Consumer caches, offline Verify, CRL/OCSP, and time policy. |
| **Retire key** | Ends new-task usage while possibly keeping historical reads. | Depends on lifecycle policy. | Do not confuse read-only legacy with fully disabled key object. |
| **Expire/cryptoperiod end** | Usage or validity window ended per policy. | Usually needs successor/separate exception; do not silently extend. | Expired keys may still be needed to decrypt historical data. |
| **Rotate key** | Creates/transitions to new material or key version. | Should not revert to a compromised key. | Consumer compatibility, historical data/signatures, and backups. |
| **Destroy/delete key** | Removes key material via approved mechanism. | May be **irreversible**. | Can permanently lose ability to decrypt data/restore long-term backups. |

### 2.1. Suspend is a business state; disable is a technical operation

An organization may define:

~~~text
Policy state = SUSPENDED
Provider key state = ENABLED
Allowed operations = { VERIFY_PUBLIC_HISTORICAL } (if appropriate)

Or:
Policy state = SUSPENDED
Provider key state = DISABLED
Allowed provider crypto operations = per KMS/HSM contract
~~~

These two configurations are not equivalent. If you need to **keep legacy Decrypt while forbidding new Encrypt**, a command to **disable the entire KMS key** may not meet the goal. You may need **application policies, operation-scoped IAM permissions, key-version routing, or a successor key** to enforce that separation.

**Never claim `SUSPENDED` blocked usage merely by flipping a database flag that other services ignore.** Effectiveness must be proven with **negative tests at enforcement points**.

### 2.2. “Certificate hold” is not a universal suspend

In some PKI systems, you may encounter **certificate hold** statuses/indicators or temporary suspension mechanisms. **Do not assume every CA, OCSP responder, client, or PKI system supports un-holding/resuming uniformly.** Certificate revocation, KMS key disable, and application-level Sign suspension are different mechanisms that must follow **actual contracts and profiles**.

## 3. At which system layer should suspension occur?

~~~mermaid
flowchart TD
    CALLER["Principal / workload / user"] --> IAM["Identity, session, IAM grants"]
    IAM --> APP["Application authorization + key-use policy"]
    APP --> KMS["KMS/HSM key object"]
    KMS --> OPS["Sign / Encrypt / Unwrap / Decrypt"]
    OPS --> OUT["Ciphertext, wrapped DEK, signature, temporary plaintext"]
    APP --> TRUST["Registry / JWKS / PKI trust"]
    TRUST --> VER["Verify public signature at consumer"]
    OUT --> STORAGE["Object storage / cache / backup"]
~~~

**Suspend** controls can be placed at one or multiple layers:

- **Identity layer:** revoke credentials/sessions, lock roles.
- **Authorization layer:** block specific services or tenants.
- **Key-use policy layer:** forbid new operations on a key even while the key object remains enabled.
- **Provider key layer:** disable the key object or adjust crypto permissions via API.
- **Trust layer:** stop accepting signatures or public-key bindings per policy.
- **Data layer:** block plaintext reads or transition to a new DEK/KEK.
- **Replication/backup layer:** ensure recovery sources do not resurrect old policy/key state.

A severe incident may require applying **multiple layers simultaneously**. For example, revoking an IAM principal does not address DEKs already returned in plaintext; disabling a private signing key does not automatically stop a Ledger from trusting old signatures if the Ledger verifies completely offline.

## 4. When should you suspend instead of immediately destroying?

Situations suitable for considering suspension:

| Situation | Why suspension helps | What must be verified |
| --- | --- | --- |
| **Suspected Sign abuse by a principal** | Halts new signing to investigate before concluding the private key leaked. | Source identity, KMS Sign logs, sessions/grants, signer availability. |
| **Key suspected used for wrong purpose** | Stops new data generation while preserving read paths for migration. | Key usage, ciphertext dependencies, policy scope. |
| **IAM policy mistakenly granted Decrypt** | Locks principal/grant quickly while reviewing access. | Did any Decrypt/Unwrap succeed or return DEK/plaintext? |
| **Audit finds legacy algorithm** | Forbids weak new writes; allows time to migrate historical records. | Cryptoperiod, reader compatibility, migration plan. |
| **Key suspected misconfigured in HSM/KMS** | Pauses sensitive operations while verifying key provenance. | Key generation/import, backups, audits, and provider status. |
| **Risky key maintenance operation** | Isolates usage while swapping infrastructure per runbook. | RPO/RTO, cutover, controlled rollback. |
| **Private key suspected leaked via CI artifact** | Blocks Sign/Decrypt, preserves evidence, and evaluates rotation. | Raw key could have been copied, who downloaded artifact, timeline. |
| **Legal/policy freeze on usage** | Stops new usage while preserving evidence/retention as required. | Retention duties, permission scope, approvals. |

**Do not merely suspend and wait indefinitely** when there is evidence a raw DEK, KEK, or private key leaked. Treat that as a **material compromise** incident, assess **rotate/re-encrypt/revoke trust**, and use the suspended state only as a short containment step.

### 4.1. Cases where suspension alone is insufficient

- **Plaintext DEK exposed:** an attacker can still decrypt captured ciphertexts; assess DEK rotation and re-encryption.
- **Plaintext KEK exposed:** an attacker can unwrap wrapped DEKs held outside KMS; disabling the key object does not make them forget the KEK.
- **Plaintext private signer exposed:** an attacker can sign using a copy outside the HSM; disabling the HSM object alone does not protect verifiers.
- **HMAC/PSK exposed:** unauthorized parties can forge MACs or spoof sessions per protocol; secret rotation and consumer transition are needed.
- **Wrong trust mapping:** suspending a KMS key does not remove a spoofed public key from verifier caches/trust stores.
- **Ciphertext used weak mode/nonce:** disabling the key does not fix already-created data; analyze and migrate at the right layer.
- **IAM credential exposed:** revoke credentials/sessions/grants, not merely update a status table.

## 5. Determining suspension scope by key type

| Key type | Operations to control | System impact |
| --- | --- | --- |
| **AES-GCM DEK** | Stop Encrypt/Decrypt by key ID/DEK lineage in app/KMS per design. | If plaintext DEK is cached in app, disabling KEK may not block all DEK usage. |
| **KMS KEK / wrapping key** | Block GenerateDataKey/Wrap, possibly Unwrap/Decrypt when provider disables. | Old wrapped DEKs may become un-openable, affecting Billing/DR. |
| **Signing private key** | Block Sign on key/principal; review trust/revocation at verifiers. | Recipients may still Verify S1 signatures offline. |
| **Public key/certificate** | Block trust acceptance for the relevant purpose/issuer. | No need to “destroy” public key bytes; update consumer policy. |
| **HMAC/PSK** | Block secret use for Sign/Verify MAC, auth, or sessions. | All parties sharing the secret must coordinate a successor secret. |
| **TLS identity key / session secret** | Block new auth, revoke credentials/sessions per protocol. | Existing connections may persist; timeout policy is critical. |
| **Root/CA key** | Block issuance/signing and trust per scope, quorum, and PKI policy. | Huge blast radius; cannot use the same runbook as a single-file DEK. |
| **HSM recovery/backup shares** | Lock recovery path usage / quorum approvals. | May impact disaster recovery and key destruction. |

### 5.1. Specifically for KEKs and envelope encryption

In envelope encryption:

~~~text
Invoice plaintext
   |
   v
AES-GCM encrypt with DEK-A
   |
   +--> Ciphertext + nonce + tag + AAD
   |
   +--> DEK-A wrapped under KEK-3
             |
             v
          WrappedDEK-A
~~~

When **KEK-3 is disabled**, a service lacking plaintext DEK-A in RAM generally cannot call KMS to **unwrap WrappedDEK-A** if the provider blocks Unwrap. The data **remains in the DB**, yet online decryption capability may be lost.

Conversely, a service already caching plaintext DEK-A can **keep decrypting data** until the cache clears or the process stops. This means:

- **Disabling a KEK does not invalidate all DEK copies.**
- **Encrypted data is not deleted** on disable.
- **RPO/RTO and recovery** require valid key versions/unwrap paths.
- If the goal is solely to **stop new writes** under KEK-3, moving writers to KEK-4 and restricting `GenerateDataKey/Wrap` by policy may fit better than full disable.
- If KEK-3 may be compromised, allowing legacy Unwrap must be **approved by the security owner** with a deadline and auditing; never treat availability as an automatic reason to re-enable.

### 5.2. Specifically for digital signatures

Private key S1 signs payment events. If disabled in KMS:

- **KMS Sign(S1)** may be rejected when the key object is actually disabled.
- **Verify(signature, public S1)** at the Ledger **does not need to call KMS Sign**, because verification can run offline.
- **Existing signatures do not change bytes** when S1 is suspended.
- To make the Ledger stop accepting new S1 signatures, update **trust/acceptance/revocation policies** and address caches.
- For historical signatures, separate **mathematical correctness** from **trust/business validity along the timeline**.

Never report “S1 has been revoked across the whole system” just because `DisableKey` succeeded in KMS.

## 6. Key states and safe state transitions

An organization can build an internal state model:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Provision & approve
    ACTIVE --> SUSPEND_REQUESTED: Incident/policy approved
    SUSPEND_REQUESTED --> SUSPENDED: Provider/policy deny verified
    SUSPEND_REQUESTED --> SUSPEND_REQUESTED: Retry/reconcile
    SUSPENDED --> RESUME_REQUESTED: Evidence + independent approval
    RESUME_REQUESTED --> ACTIVE: Provider/policy allow verified
    SUSPENDED --> REVOKED: Compromise confirmed / policy
    REVOKED --> DESTROY_PENDING: Retention & dependency review
    DESTROY_PENDING --> DESTROYED: Authorized destruction
~~~

**This is an illustrative business state model.** Providers may expose `Enabled`, `Disabled`, `PendingDeletion`, or other states; **never assume** a one-to-one mapping between this model and actual APIs.

### 6.1. Why are two phases needed for suspension?

Two systems cannot easily share a single transaction:

1. **Key registry/policy store** holding state and intent.
2. **KMS/HSM provider** enforcing key operations/key state.

If you call provider disable first and the registry update fails, the registry still says Active while KMS is locked. If you update the registry first and provider disable fails, consumers relying directly on KMS can keep using the key if they **bypass the policy registry**.

A resilient approach:

- Record **SUSPEND_REQUESTED** via CAS/transaction and emit an audit/outbox event.
- Ensure all **policy-aware callers** reject dangerous operations as soon as they see the intent.
- Call KMS/HSM using the approved **canonical key reference**.
- Read back provider state and run planned **negative operation tests**.
- Transition to **SUSPENDED** only once the required enforcement is verified.
- If the provider call times out, **retry/reconcile** from the intent state rather than claiming completion.

**There is no free “atomic distributed transaction”** between KMS and a database. You need **reconciliation**, idempotency, and auditing.

### 6.2. States must fail closed

| Policy state | New Sign/Encrypt operations | Legacy Decrypt/Verify | Operational tasks |
| --- | --- | --- | --- |
| **ACTIVE** | Per current IAM/key-use policy. | Per policy. | Normal. |
| **SUSPEND_REQUESTED** | **Deny** in all policy-aware callers. | Per approved incident process; not by default. | Disable/revoke, reconcile, audit. |
| **SUSPENDED** | **Deny** per defined and verified scope. | Only when mechanism/incident policy permits. | Investigate, migrate, recovery readiness. |
| **RESUME_REQUESTED** | **Deny** until all checks complete. | Per policy. | Approval, security state verification. |
| **REVOKED** | **Deny**; never auto-resume. | Evaluate historical data/signatures separately. | Successor, migration, retirement. |
| **DESTROY_PENDING** | **Deny**; preserve destruction records. | May not function depending on provider. | Retention/dependency review. |
| **DESTROYED** | Material unusable within destroyed provider domain. | Cannot decrypt if no valid copy path remains. | Audit evidence, residual risk. |

**A status flag in a database cannot protect Sign/Decrypt paths if callers go directly to KMS**, bypassing the policy gate. You must configure **IAM/provider enforcement, identity restrictions, and eliminate bypass paths**.

## 7. W1–W8 workflow for suspending a key

~~~mermaid
flowchart TD
    DETECT["W1 Detect anomaly"] --> TRIAGE["W2 Triage key type/actor/usage"]
    TRIAGE --> SCOPE["W3 Inventory and blast radius"]
    SCOPE --> APPROVE["W4 Select scope, approver, and containment"]
    APPROVE --> INTENT["W5 Record intent, deny paths, and call provider"]
    INTENT --> VERIFY["W6 Read provider state, negative tests"]
    VERIFY --> MONITOR["W7 Audit, monitor, recover/migrate"]
    MONITOR --> END{"W8 Conclusion"}
    END -->|No compromise and approved| RESUME["Controlled resume"]
    END -->|Compromise/policy forbids| REVOKE["Revoke/rotate/re-encrypt"]
    END -->|Insufficient evidence| HOLD["Keep suspended + periodic review"]
    HOLD --> MONITOR
~~~

### W1 – Detect and initiate incident

Sources may include KMS Sign/Decrypt spikes, role/grant changes, secret leak scans, certificate mismatches, anomalous AEAD errors, or operational requests.

Create an **incident ID**; record asset type, key reference, principal, timestamp, and accountable owner. Never copy raw keys into tickets.

### W2 – Triage: which key, what suspicion?

Answer:

- Is it a **raw DEK, KEK, private signing key, HMAC/PSK, public trust binding, or only a KMS credential**?
- **Did material actually leave KMS/HSM?** Were there successful KMS `Decrypt/Unwrap` calls to an unauthorized principal?
- Key purpose: Encrypt/Decrypt, Wrap/Unwrap, Sign/Verify, TLS auth, or recovery?
- Which tenant, application, environment, and cryptographic domain?
- Does usage conform to current policy? Are there offline sessions/consumers?
- Which data/signatures depend on it, and are there special availability needs?

**Never rely on an alias name alone.** An alias can point to a different key object, especially across rotations; inventory requires **canonical provider resource IDs, material versions, or provider-guaranteed identifiers**.

### W3 – Inventory dependencies and risk

~~~text
Key S1 / KEK-3
  |
  +-- OWNER --> Security/Billing/Payment
  +-- ACTIVE_OPERATIONS --> Sign / GenerateDataKey / Unwrap
  +-- ALLOWED_PRINCIPALS --> workloads, roles, grants
  +-- WRAPS --> DEK-A, DEK-B -> ENCRYPTS --> invoices/backup
  +-- SIGNS --> payment events -> VERIFIED_BY --> Ledger/partners
  +-- REPLICA / BACKUP --> DR region, recovery slots
  +-- PREDECESSOR/SUCCESSOR --> key versions
~~~

Know the **blast radius** before disabling a multi-consumer key. However, urgent incidents may require **containment before inventory is complete**; the runbook must define who is authorized to make that trade-off.

### W4 – Choose the narrowest effective measure

Options include:

1. **Block a principal/grant** if the root cause is a mis-issued credential with no evidence of key material exposure.
2. **Stop new writes/new Sign** by policy to prepare rotation, keeping legacy reads bounded if appropriate.
3. **Disable the key object** if the key itself is untrusted or broad provider-level blocking is needed.
4. **Isolate service/network/sessions** if KMS call paths cannot be blocked instantly via existing policies.
5. **Revoke verifier trust or token acceptance** if risk lies in signatures, certificates, or public-key mappings.
6. **Rotate/re-encrypt** when raw keys or data could have been exposed.

**Choosing a narrower measure does not mean choosing a weaker measure.** Base it on **ongoing risk**, enforceability, and service impact.

### W5 – Record decision and execute

Record at minimum:

- Key ref/canonical resource ID, domain, key family, and owner.
- Incident/approval reference; authenticated actor identity.
- Reason code, scope: blocked operations/principals.
- Effective time and **review deadline**; communication runbook.
- Before/after state in registry and provider.
- Expected consequences for decrypt/sign/restore.
- Recovery owner, required negative tests, and auditing.

**Never grant `kms:*` to migration jobs or operators merely for speed.** Enforce **least privilege, JIT, and separation of duties** where the platform supports them.

### W6 – Verify suspension effectiveness

Do not just look at a UI reporting **Disabled**. Test according to your threat model:

- **Unauthorized principals** cannot Sign/Decrypt/Unwrap after propagation.
- **Other applications** cannot bypass the registry/policy gate.
- **New writes** no longer use the suspended key.
- **Cached DEKs/session secrets** are handled via an explicit strategy.
- **Ledger/verifiers** stop accepting new signatures from untrusted keys if that is the goal.
- **Read/restore paths** behave as intended: blocked if the incident demands it, or preserved via a separate approved path.
- **Audit events** record operations and outcomes without exposing secrets.

When systems use caches or IAM eventual consistency, **“policy update API succeeded” does not mean instant blocking on every node**. Measure lag and apply supplementary containment if the risk window is unacceptable.

### W7 – Monitor and investigate

- Watch **denied attempts**, new KMS Sign/Decrypt/Unwrap calls, and grant changes.
- Build a timeline from provider audits, app authorization, and data access.
- Monitor legitimate application error rates and RTO/RPO.
- Check snapshots/archives/key versions and DR readiness.
- Determine whether raw material/credentials left the trust boundary.
- You may need to **create a successor**, rewrap DEKs, re-encrypt data, rotate signing keys, or reset tokens.
- Update the **suspension deadline**; do not leave keys in limbo for months.

### W8 – Resume, revoke, or keep suspended

This is an **explicit decision**, never automatic after “24 hours elapsed”:

- **Resume:** only with solid evidence the key remains safe to use, root cause is fixed, policy/trust/backups are verified, and an authorized approver signs off.
- **Revoke/rotate:** when key material was/may have been compromised or risk policy no longer accepts the old key.
- **Keep suspended:** while investigation is ongoing, with an owner, review milestone, and availability plan.

**Never use an application rollback to silently call EnableKey and reopen a key involved in an incident.**

## 8. Designing permissions, timing, and approvals

### 8.1. Separation of duties

| Role | Responsibility | Should not hold by default |
| --- | --- | --- |
| **Security/key owner** | Decides suspend/resume rationale, material compromise, and successor transition. | Running routine Sign/Decrypt calls with the key. |
| **Incident commander** | Prioritizes containment vs availability and coordinates teams. | Bypassing audits or deleting evidence. |
| **KMS/HSM operator** | Executes disable/grant adjustments/restores per approval. | Decrypting unrelated customer data. |
| **Application owner** | Updates key-use policies, cuts over writers, verifies impact and recovery. | Altering trust roots/KMS policies out of scope. |
| **IAM/platform team** | Revokes principals/sessions/grants, blocks privilege escalation. | Exporting KEKs/private signing keys to investigate. |
| **Data owner** | Identifies affected data, retention, obligations, and DR. | Choosing algorithms/key profiles outside security policy. |
| **SRE/DR team** | Runs canaries, restore drills, monitoring, and recovery. | Resuming a compromised key unilaterally to fix an outage. |
| **Auditor/SOC** | Protects logs, correlates events/timelines, post-incident review. | Raw key materials or HSM recovery shares. |

### 8.2. Separate Suspend and Resume permissions

Especially for a key suspected of compromise, whoever is authorized to **emergency suspend** must not automatically be authorized to **resume**.

- **Suspend** can be delegated rapidly in emergencies with immediate auditing.
- **Resume** should require **investigation, evidence, and independent approval**, especially for root KEKs, signers, or trust roots.
- **Destroy** must have separate approval/retention/dependency gates; never bundle it into a suspend button.
- **A suspension expiry** is a review checkpoint, **not an auto-enable**.
- **Break-glass** requires scope, actor, TTL, audit, and revocation of special privileges afterward.

### 8.3. Timing and cryptoperiods

Suppose signing key S1 has an originator-usage period until T2, and operators suspend it at T1 due to suspected abuse. Suspension **can end signing permission earlier than T2**. Afterward:

- If S1 is proven safe, **resuming is valid only within the remaining permitted cryptoperiod**, never silently extending the old period.
- If the key has expired/retired, **do not re-enable new Sign simply because the incident closed**.
- Verifying old signatures can follow historical/timestamp policy; that does not mean S1 may issue new signatures.

Similarly for KEKs, separate **new Wrap/GenerateDataKey** from **legacy Unwrap/Decrypt**. Some providers' key disable does not control those two operation types independently; choose the appropriate mechanism.

## 9. Java 17: coordinating key suspension with state, KMS, and CAS

The example below focuses on **state coordination and verification**, not implementing cryptographic algorithms. It uses Java 17 to model:

- **Approval** coming from an identity-checked workflow, not self-asserted input.
- **Key registry** storing canonical key reference, domain, purpose, revision, and incident.
- **KMS adapter** acting only on the approved key object.
- **Compare-and-swap (CAS)** recording intent first, then calling the provider and confirming state.
- **Audit outbox** persisted atomically with the state transaction, never logging secrets.
- **Idempotency:** if retried while intent exists, continue reconciling instead of causing conflicting transitions.
- **Fail closed:** policy-aware consumers must reject new sensitive operations immediately at `SUSPEND_REQUESTED`.

**Important limitation:** `KeyProvider` is a **conceptual architectural interface**, not a ready-made KMS API with identical names across providers. Production must map states and behavior per provider, and handle eventual consistency, permissions, async disabling, timeouts, retries, and real auditing.

~~~java
import java.util.Objects;

public final class KeySuspensionCoordinator {
    enum RegistryState {
        ACTIVE, SUSPEND_REQUESTED, SUSPENDED,
        RESUME_REQUESTED, REVOKED, DESTROY_PENDING, DESTROYED
    }

    enum ProviderState {
        ENABLED, DISABLED, UNAVAILABLE, OTHER
    }

    enum Result {
        SUSPENDED, ALREADY_SUSPENDED,
        CONFLICT, PROVIDER_NOT_CONFIRMED
    }

    // Metadata in trusted registry; contains no raw key bytes.
    record KeyRecord(
            String canonicalKeyRef,
            String domain,
            String purpose,
            RegistryState state,
            long revision,
            String incidentRef) {}

    // Approval must have signature/permission/expiry verified at ApprovalGate.
    record SuspensionApproval(
            String incidentRef,
            String canonicalKeyRef,
            String actorRef,
            String reasonCode,
            String approvedScope) {}

    record ProviderMetadata(
            String canonicalKeyRef,
            ProviderState state) {}

    interface ApprovalGate {
        void requireApprovedSuspension(
                SuspensionApproval approval,
                KeyRecord key);
    }

    interface KeyRegistry {
        KeyRecord load(String canonicalKeyRef);

        // Update state + revision + incidentRef + audit outbox
        // within the SAME transaction if revision/state match.
        boolean transitionWithAuditOutbox(
                KeyRecord observed,
                RegistryState next,
                String incidentRef,
                String reasonCode);
    }

    interface KeyProvider {
        // Must query canonical resource, never an arbitrary alias.
        ProviderMetadata describe(String canonicalKeyRef)
                throws Exception;

        // Disable request must be idempotent/reconcilable.
        // NEVER delete or export material.
        void disable(String canonicalKeyRef) throws Exception;
    }

    private final ApprovalGate approvals;
    private final KeyRegistry registry;
    private final KeyProvider provider;

    public KeySuspensionCoordinator(
            ApprovalGate approvals,
            KeyRegistry registry,
            KeyProvider provider) {
        this.approvals = Objects.requireNonNull(approvals);
        this.registry = Objects.requireNonNull(registry);
        this.provider = Objects.requireNonNull(provider);
    }

    private static void validate(SuspensionApproval request) {
        if (request == null
                || request.incidentRef() == null
                || request.incidentRef().isBlank()
                || request.canonicalKeyRef() == null
                || request.canonicalKeyRef().isBlank()
                || request.actorRef() == null
                || request.actorRef().isBlank()
                || request.reasonCode() == null
                || request.reasonCode().isBlank()
                || !"DISABLE_PROVIDER_KEY".equals(
                        request.approvedScope())) {
            throw new SecurityException("Invalid suspension request");
        }
    }

    private ProviderMetadata inspectMatching(String keyRef)
            throws Exception {
        ProviderMetadata metadata = provider.describe(keyRef);
        if (metadata == null
                || !keyRef.equals(metadata.canonicalKeyRef())
                || metadata.state() == null) {
            throw new SecurityException("Untrusted provider key identity");
        }
        return metadata;
    }

    public Result suspend(SuspensionApproval request)
            throws Exception {
        validate(request);

        KeyRecord original = registry.load(
                request.canonicalKeyRef());
        if (original == null
                || !request.canonicalKeyRef().equals(
                        original.canonicalKeyRef())
                || original.domain() == null
                || original.domain().isBlank()
                || original.purpose() == null
                || original.purpose().isBlank()
                || original.state() == null) {
            throw new SecurityException("Unknown or invalid key");
        }

        // Approve exact key/domain/purpose/incident/actor;
        // only trusted approval service grants authorization.
        approvals.requireApprovedSuspension(request, original);

        if (original.state() == RegistryState.REVOKED
                || original.state() == RegistryState.DESTROY_PENDING
                || original.state() == RegistryState.DESTROYED
                || original.state() == RegistryState.RESUME_REQUESTED) {
            throw new SecurityException("Key state forbids suspension");
        }

        if (original.state() == RegistryState.SUSPENDED) {
            // Do not trust registry alone: verify provider too.
            if (inspectMatching(original.canonicalKeyRef()).state()
                    != ProviderState.DISABLED) {
                throw new SecurityException("Key state drift");
            }
            return Result.ALREADY_SUSPENDED;
        }

        if (original.state() == RegistryState.ACTIVE) {
            // Record intent before calling external KMS.
            // Policy-aware callers MUST deny upon seeing intent.
            if (!registry.transitionWithAuditOutbox(
                    original,
                    RegistryState.SUSPEND_REQUESTED,
                    request.incidentRef(), request.reasonCode())) {
                return Result.CONFLICT;
            }
        } else if (original.state() == RegistryState.SUSPEND_REQUESTED) {
            if (!request.incidentRef().equals(original.incidentRef())) {
                throw new SecurityException(
                        "Different incident owns suspension intent");
            }
        } else {
            throw new SecurityException("Unsupported state");
        }

        // Re-read to avoid overwriting another incident/transition.
        KeyRecord intent = registry.load(request.canonicalKeyRef());
        if (intent == null
                || intent.state() != RegistryState.SUSPEND_REQUESTED
                || !request.incidentRef().equals(intent.incidentRef())) {
            return Result.CONFLICT;
        }

        ProviderMetadata before = inspectMatching(
                intent.canonicalKeyRef());
        if (before.state() == ProviderState.ENABLED) {
            provider.disable(intent.canonicalKeyRef());
        } else if (before.state() != ProviderState.DISABLED) {
            return Result.PROVIDER_NOT_CONFIRMED;
        }

        ProviderMetadata after = inspectMatching(
                intent.canonicalKeyRef());
        if (after.state() != ProviderState.DISABLED) {
            // Keep SUSPEND_REQUESTED for retry/reconciliation.
            return Result.PROVIDER_NOT_CONFIRMED;
        }

        // CAS: finalize only if intent still belongs to same revision/incident.
        boolean committed = registry.transitionWithAuditOutbox(
                intent, RegistryState.SUSPENDED,
                request.incidentRef(), "PROVIDER_DISABLED_CONFIRMED");

        return committed ? Result.SUSPENDED : Result.CONFLICT;
    }

    // RESUME is a SEPARATE workflow: must verify evidence, approvals,
    // cryptoperiod, material compromise, IAM, and provider state.
    // No auto-enable or auto-resume here.
}
~~~

### 9.1. Why does the code not call DisableKey at the very start?

If you call KMS before recording **intent**, a process crash could leave KMS locked while the key registry still reports **ACTIVE**. Recording intent and audit first signals to consumers that the key is being suspended and tells retries which action to resume.

**Yet this is not an absolute synchronous guarantee:** an application calling KMS directly while bypassing the registry can still use the key until provider disable takes effect. In emergencies, supplement with **IAM/network/session containment** and negative verification.

### 9.2. What the code *intentionally* does not do

- Does not export raw DEKs, KEKs, private signing keys, or HSM material.
- Does not pick key references from unauthenticated request bodies; **ApprovalGate** checks authoritatively.
- Does not call `DeleteKey`/`ScheduleDeletion`; suspension is not destruction.
- Does not allow arbitrary transitions from `REVOKED` or `DESTROYED` back to `ACTIVE`.
- Does not auto-**Enable** keys after a timeout; resuming is a separate workflow with independent approval.
- Does not claim the provider disabled the key if `describe()` does not confirm it.
- Does not log raw secrets to audit; the outbox carries **classified metadata and reason codes**.
- Does not confuse `SUSPEND_REQUESTED` with **every key usage path being blocked**.

### 9.3. Additions needed before production

1. **Provider state mapping:** different HSMs/KMSs have different key states and APIs; some do not support toggling disable/enable.
2. **Provider confirmation:** even `describe=DISABLED` may not cover all consumers/caches; real negative tests are needed.
3. **IAM scopes:** key references/actors/operations need controls in both registry and provider; audit roles and escalation paths.
4. **Approval authenticity:** `SuspensionApproval` is structured data, **not inherently trustworthy**. The gate must verify permissions, signatures/approval records, TTLs, and request context.
5. **Transactional outbox:** events must persist atomically with revision changes; delivery/retries need idempotency and no secret exposure.
6. **Reconciliation loop:** handle cases where provider disable succeeded yet CAS finalization failed, jobs restarted, timeouts occurred, or state drifted.
7. **Competing requests:** two incidents/operators may target the same key; enforce CAS, ownership, and escalation rather than overwriting.
8. **Read path:** verify systems understand `SUSPEND_REQUESTED` with no fallback to aliases/other keys.
9. **Resume protocol:** separate workflow with evidence, inventory, cryptoperiod checks, provider enablement, propagation, and testing.
10. **Risk/availability:** a KEK holding DEKs for millions of records can cause an outage when disabled; needs runbook/DR.
11. **Metrics:** track suspend duration, provider status, denied operations, sessions, caches, and reconciliations.
12. **Tests:** integration negative tests with approved principals/key resources; never test out-of-scope actions on production keys.

**Do not treat illustrative code as a production HSM governance mechanism.** It only shows where state, verification, and responsibility boundaries belong.

## 10. Resuming a key: only when trust conditions remain satisfied

A lesson on suspension must also explain **conditions for safely resuming**.

### 10.1. Cases where resuming may be considered

- Investigation confirms a **false positive** with no evidence of raw material leakage.
- KMS key was disabled for **approved maintenance**, not compromise.
- Misconfigured policy/permission was fixed, exposed credentials were revoked, and operators verified **key material was not accessed without authorization** within investigative scope.
- Dependencies/DR were checked and the key remains within its permitted **cryptoperiod/usage policy**.
- Applications, verifiers, and clients understand the current key/trust version.
- Security/key owners and independent approvers confirm resuming aligns with the threat model.

**Insufficient logs do not equal proof of no incident.** If the key could have been exported raw via an unaudited path, any resume decision must be cautious and explicitly state residual risk.

### 10.2. Minimum prerequisites before resuming

| Check group | Mandatory questions |
| --- | --- |
| **Incident decision** | Why was it suspended? What are the investigative findings and residual risk? |
| **Material custody** | Could the raw key have been copied? Are KMS/HSM attestation/provenance still trusted? |
| **Cryptoperiod** | Is the key still permitted for new Encrypt/Sign, or only legacy read/Verify? |
| **IAM/sessions** | Were wrong roles/grants/credentials revoked with no remaining escalation paths? |
| **Algorithm/profile** | Do primitive/mode/nonce/key strength still comply with policy? |
| **Dependencies** | Are consumers, data objects, backups, and DR in a consistent state? |
| **Trust acceptance** | Do verifiers/JWKS/PKI know the current revocation/version state? |
| **Provider state** | Is the key genuinely permitted to re-enable per provider and approvals? |
| **Rollout** | Are canaries, negative tests, audit/monitoring, and safe rollback ready? |
| **Independent approval** | Who is accountable for authorizing re-enablement, and for what duration? |

### 10.3. Controlled resume procedure

1. Create a **resume proposal** linked to the incident, root cause, and evidence.
2. Verify the key is **not in REVOKED/DESTROY_PENDING/DESTROYED** and key usage remains valid.
3. Verify owner, independent approval, and consumer scope.
4. Record `RESUME_REQUESTED` while maintaining **deny on new operations**.
5. If provider-disabled, execute **enable** per API/approval.
6. Confirm provider key state; roll out policy/consumer readiness.
7. Run approved positive + negative tests: authorized principals succeed, unauthorized principals remain denied.
8. CAS transition to `ACTIVE` upon completion; write audit/outbox and monitor closely initially.

If any step reveals **material compromise could have occurred**, prioritize **rotate/revoke** rather than forcing a resume.

## 11. Suspension does not solve compromise by itself

### 11.1. Exposed DEK

If raw DEK-A left the trust boundary:

~~~text
Ciphertext-A = AES-GCM-Encrypt(DEK-A, invoice, nonce, AAD)
DEK-A leaked --> attacker holding ciphertext can decrypt.

Disable KEK or suspend app --> does not erase DEK-A from attacker.
Re-wrap DEK-A under KEK-B --> still DEK-A.

Restore protection for data that must remain confidential:
  DEK-B = GenerateFreshKey()
  Ciphertext-B = AES-GCM-Encrypt(DEK-B, invoice, fresh nonce, proper AAD)
  WrappedDEK-B = Wrap(approved KEK, DEK-B)
~~~

Assess **DEK scope, accessed ciphertexts, backups, and plaintext history**. Re-encrypting active data protects going forward, yet **cannot take back information the attacker already read**.

### 11.2. Exposed KEK

A raw KEK can open many wrapped DEKs. Suspending the key object in KMS does not delete an external raw KEK. Responses may require:

- Creating a **KEK successor** and moving new wraps to it.
- Re-wrapping **DEKs assessed as still safe** through an approved KMS/HSM.
- For DEKs potentially exposed via raw KEK + accessed wrapped blobs, evaluating **DEK rotation/re-encryption**, not just re-wrapping.
- Reconciling old KEK dependencies, archives, snapshots, and DR.
- Blocking/revoking anomalous permissions and preserving evidence.
- Not destroying the old KEK while recovery still needs it without a replacement.

### 11.3. Exposed private signing key

If private key S1 was copied, an attacker can continue **signing outside KMS**. Even if KMS disables S1, signatures made with the copy can still verify mathematically.

You must:

1. Prevent new signing through legitimate systems and isolate the leak path.
2. Create S2 in KMS/HSM and cut over the signer.
3. Distribute **public key S2** to verifiers via an authenticated trust path.
4. Update **current key acceptance, issuer, audience, key usage, and revocation**.
5. Verify events/artifacts from the suspected compromise window; enforce anti-replay/idempotency.
6. Never auto-resume S1 simply because the attacker is no longer visible in KMS logs.

### 11.4. KMS credential exposed while key is non-exportable

Revoke **credentials/roles/grants/sessions** and investigate **Sign/Decrypt/Unwrap calls that occurred**, without assuming the raw KEK or private signing key was exported. Impact depends on **API permissions**:

- `Sign` can suffice to create forged signatures even if the raw key stays inside the HSM.
- `DecryptDataKey` can return plaintext DEKs to the wrong workload.
- `CreateGrant/ChangeKeyPolicy` can perpetuate abusive access.
- `ScheduleKeyDeletion` can trigger an availability incident.

Conversely, if the raw key was copied earlier, **revoking IAM is not enough**. Report the exact exposure class accurately.

## 12. Caching, sessions, key replication, and blind spots

### 12.1. Application DEK caches

KMS checks permissions **only when the API is called**. Once an app receives a plaintext DEK, it may cache it by TTL or usage count. Suspending a KEK may **have no effect on DEK-A already in cache**.

Controls depending on threat model:

- **Invalidate DEK caches** when a key family is suspended or compromised, via an implemented and tested mechanism.
- Limit **TTLs, usage limits, memory retention**, and debug/dump permissions.
- Monitor service instances that have not received the suspension event.
- Never log raw or full wrapped DEK blobs into APM/traces.
- If the DEK itself leaked, evaluate **DEK rotation** rather than trusting a cache clear.

### 12.2. Offline Verify and verifier caches

A public key/certificate can be cached in many places. When a private signer is suspended:

- A verifier may still accept S1 signatures until it fetches the new policy.
- JWT/key lookups may use JWKS caches lasting hours.
- Artifacts verified offline do not see KMS state.
- Trust revocation requires **distribution, TTLs, monotonic versions, and failure handling**.

**Never equate “KMS Sign blocked” with “new signatures made with an S1 copy are rejected.”**

### 12.3. Key replicas and HSM clustering

- A key object may replicate across regions/HSM nodes per provider contract.
- Disabling at primary can have specific **propagation semantics** to replicas.
- Key inventory must track **replication groups, accounts, regions, material origin, and backups**.
- Never assume calling Disable on one key ID changes state across the entire key family.
- DR keys may be protected inside an approved production recovery domain, yet must never become a suspension bypass channel.

### 12.4. Active connections and sessions

Revoking a TLS identity key or IAM credential does not automatically end every existing session if protocol/session management permits persistence. You may need to:

- Terminate connections/sessions or tighten session TTLs.
- Invalidate resumption tickets/tokens where supported.
- Verify role/policy propagation.
- Reject session refreshes from revoked credentials.
- Inspect nodes after key-state changes.

**A suspension policy must define effectiveness over time**, not just a database boolean.

## 13. Backup/DR: balancing containment and recoverability

Keys sit on the boundary between security and availability. Disabling an old KEK can prevent reading old snapshots; re-enabling too early can let an incident resume.

### 13.1. What must be reconciled

| Source | Question |
| --- | --- |
| **Primary DB** | Which ciphertexts use wrapped DEKs under the suspended key? |
| **Backups/snapshots** | Which key versions do historical copies need to restore? |
| **Cold archive/object storage** | Is there data outside online migration paths? |
| **Key inventory** | Are WRAPS/ENCRYPTS/SIGNS dependencies and predecessors/successors complete? |
| **KMS/HSM backup** | Does the provider restore key material when disabled/restored? |
| **DR region/account** | Is there a valid decrypt/verify path respecting approvals and current incident state? |
| **Caches/queues** | Are there plaintext DEKs/keys or pending new Sign/Encrypt jobs? |
| **PKI/JWKS registry** | Do old snapshots contain revoked key trust? |

### 13.2. RPO/RTO may shift during suspension

- **RPO:** amount of data state allowed to be lost after an incident.
- **RTO:** target time to restore service.

When suspending a KEK, **RTO may be missed** if no successor or approved legacy-read path exists. Incident/SRE/Security teams must decide whether to **accept disruption, restrict Decrypt, shift traffic, or run migration** based on risk.

**Never use “DR emergency” to unilaterally re-enable a compromised key.** Break-glass requires review, scope, auditing, and a re-locking plan.

### 13.3. Restoring snapshots can resurrect risks

An old snapshot may contain:

- Key registry state `ACTIVE` from before suspension.
- Revoked IAM grants or trust metadata.
- Application configs pointing to old keys.
- Wrapped DEKs depending on a suspended KEK.

After restore, **reconcile against incident state and current revocation policy** rather than restoring snapshot permissions and key acceptance verbatim.

### 13.4. Suspend differs from crypto-shredding

Suspend **retains key material** to allow further handling. Crypto-shredding has a different objective: rendering data **un-decryptable** within a defined scope by eliminating the corresponding key material.

**Never claim data is crypto-shredded simply because a key object is Disabled.** Conversely, if a key is actually destroyed with no remaining backups, data can become permanently unrecoverable.

## 14. Auditing, alerts, and evidence

### 14.1. Sample suspension audit event

~~~json
{
  "eventType": "KEY_SUSPENSION_CONFIRMED",
  "incidentRef": "INC-2026-KEY-073",
  "keyRef": "kms-prod-payment-signing-s1",
  "cryptographicDomain": "production",
  "keyPurpose": "SIGN_PAYMENT_EVENT",
  "actorRef": "approved-security-operator",
  "reasonCode": "SUSPECTED_UNAUTHORIZED_SIGN",
  "scope": "DISABLE_PROVIDER_KEY",
  "registryState": "SUSPENDED",
  "providerState": "DISABLED",
  "policyVersion": "key-incident-policy-v5",
  "outcome": "CONFIRMED",
  "correlationId": "opaque-request-ref"
}
~~~

**This is only an illustrative event.** Never log **raw DEKs/KEKs/private keys, seeds, credentials, recovery shares, large wrapped key blobs, data plaintexts, or full KMS SDK responses**. Key IDs/tenantRefs can be sensitive metadata; restrict audit access accordingly.

### 14.2. Other events to record

- `SUSPEND_REQUESTED`, `SUSPEND_PROVIDER_CALL`, `SUSPEND_CONFIRMED`, or `SUSPEND_RECONCILIATION_REQUIRED`.
- Revoked IAM grants/sessions/tokens and negative-check effectiveness.
- Denied new Sign/Encrypt attempts, retries, and source principals.
- Provider key state drift and replica inconsistencies.
- Time-bounded legacy Decrypt/Verify exceptions granted.
- Policy/registry versions and authorizers/approvers.
- Successor creation, cutover, rewrap/re-encrypt, and trust publication.
- Resume proposals, evidence reviews, approvals, provider enablement, and post-enable tests.
- Backup restore tests, key dependency backlogs, retention, and subsequent destruction decisions.

### 14.3. Correlating KMS and application audits

KMS may know **which workload called Decrypt on which KEK**, without knowing **whether an end user was authorized to view an invoice**. To investigate:

~~~text
API request / authenticated user / tenant
       |
       v
Application authorization decision
       |
       v
KMS request ID + workload principal + key ref + operation
       |
       v
Encrypted object ID / key version / incident timeline
~~~

**You need correlation IDs and classified audit metadata** on both sides. Never use raw key bytes to link logs.

### 14.4. Useful metrics

- Time from `DETECTED` to `SUSPEND_REQUESTED` to `CONFIRMED`.
- Provider operations blocked after suspension time.
- Nodes/caches/sessions not yet updated to the new key-use policy.
- KMS `AccessDenied` and anomalous Sign/Decrypt/Unwrap counts.
- Wrapped DEKs or ciphertexts dependent on a suspended KEK.
- Percentage of new writes moved to the successor key.
- Verifiers still trusting an old signer outside policy.
- Incidents past review deadline or lacking an owner.
- DR restore failures caused by key disabling.
- Cases of **state drift** between registry and provider.

**Do not measure only how many times “Suspend” was clicked.** Measure **security effectiveness and system impact**.

## 15. Testing: proving suspension works

| Scenario | Expected result |
| --- | --- |
| Key Active, valid approval | Records intent and audit, provider disables, confirms new state. |
| Missing approval or wrong actor | **Deny**, no provider call made. |
| Requested key ref differs from canonical registry/provider | **Deny**, state unchanged. |
| Two operators suspend the same key | CAS prevents overwrite; retry is idempotent. |
| Provider disable succeeds, DB finalize fails | Retains intent/reconciles, does not report false success. |
| KMS timeout after disable | Retries checking provider state; does not delete key. |
| Provider in PendingDeletion or disable unsupported | Reports unsuitable, does not pretend Suspended. |
| Unauthorized principal calls Sign after suspend | **Rejected** by enforced mechanism. |
| Unauthorized principal calls Decrypt/Unwrap after suspend | Rejected if scope requires; properly audited. |
| App holds DEK cache | Verify invalidation/cache TTL; never assume KMS disable blocks all. |
| Ledger verifies S1 signature offline | Can still verify mathematically; trust policy governs acceptance. |
| JWT/JWKS cache still holds old public key | Revocation/TTL/monotonic version updated per policy. |
| KEK disabled while DB holds wrapped DEKs | Availability/DR warning and clear read policy. |
| KMS provider disable not yet propagated | Do not claim system-wide block; add containment. |
| Incident confirms raw signing key leaked | **Do not resume**; rotate/revoke + update trust. |
| False positive with reliable evidence | Resume via separate approval workflow and check cryptoperiod. |
| Key retired/expired | Do not re-enable new Sign/Encrypt merely on incident closure. |
| DR restores pre-suspend snapshot | Does not resurrect old policy/trust/key state. |
| Logs/traces/audits scanned | Contain no raw keys, credentials, or plaintext. |
| Legacy read exception expires | Denied; no permanent bypass remains. |

### 15.1. Unit tests are not enough

A unit test can verify the coordinator calls `provider.disable()` and transitions to `SUSPENDED` in a mock. It does not prove **real IAM principals are blocked**, sessions/caches were invalidated, or PKI verifiers stopped trusting that key.

For production, run **approved integration/negative tests** on safe key resources in the right environment and scope. **Never test disabling or Sign/Decrypt in production outside approved authority and plans.**

### 15.2. Read-only legacy is not automatically safe

If suspending a KEK due to **one abused actor**, letting other actors decrypt under policy may be acceptable. If the **KEK itself was compromised**, keeping legacy Unwrap open is not safe by default. Every exception must carry **incident, actor, purpose, TTL, and audit**.

## 16. Real-world scenarios: Billing, Payment, and Ledger

Assume a platform has:

- **Billing Service:** encrypts invoices with AES-256-GCM; DEKs generated by KMS and wrapped under KEK-Billing.
- **Payment Service:** signs payment events using private Ed25519 key S1 in KMS/HSM.
- **Ledger Service:** verifies payment events using public keys S1/S2 authenticated in a trust registry; checks authorization and prevents replay.

### 16.1. Scenario A – Suspected IAM misconfiguration on Billing KEK

SOC detects a test principal holding `DecryptDataKey` on the Billing production KEK. No evidence of raw KEK leakage yet.

**Appropriate containment:**

1. Block grants/sessions of the test principal; fix policy/assume-role paths.
2. Temporarily suspend Unwrap permissions outside authorized workloads, or disable the KEK if risk demands.
3. Inspect provider audits to find any successful `DecryptDataKey` calls.
4. Check whether plaintext DEKs were returned to non-prod/logs/caches.
5. Assess the share of Billing operations requiring that KEK; prepare key successor/DR if needed.
6. Test that the test principal cannot call production KMS and data authorization still blocks wrong tenants.
7. Decide whether to resume or rotate based on evidence; never treat IAM revocation as “deleting” any DEKs already returned.

**Key point:** Merely disabling the KEK may stop Billing from reading old invoices while cached DEKs remain usable. Controls must combine **provider policy, app caches, auditing, and availability**.

### 16.2. Scenario B – Anomalous Payment Sign activity

A legacy workload unexpectedly invokes `Sign(S1)`. Unknown whether private key S1 leaked outside the HSM.

**Runbook:**

1. Suspend Sign S1 or block the unknown principal based on severity.
2. Preserve KMS audit request IDs and classified signed event IDs.
3. Verify S1 is **non-exportable** and inspect related import/backup paths.
4. Prepare signer S2; have Ledger ingest public key S2 via trusted registry.
5. Investigate accepted S1 signatures; verify issuer/tenant/authorization and replays.
6. If proven to be merely an unauthorized legacy job with uncompromised key material, consider an approved resume; if leakage risk exists, **revoke/rotate and block acceptance**.

**Key point:** Disabling a private key blocks Sign at one KMS boundary; **verifiers can still accept S1 signatures** until trust policy changes.

### 16.3. Scenario C – Misused KEK during rotation

Billing is migrating KEK v3 → v4. A pipeline continues generating new wrapped DEKs under v3 even though v3's originator-usage period ended.

**Remediation:**

1. Block new `GenerateDataKey/Wrap` under v3 via **enforceable policy** and move writers to v4.
2. Maintain legacy `Unwrap` under v3 per policy if old data must still be read and the key is uncompromised.
3. Re-wrap DEKs to v4 per supported provider API, using CAS when updating blobs/key versions.
4. Reconcile archives/snapshots/DR before disabling v3 entirely.
5. Do not destroy v3 while wrapped DEKs still need recovery.
6. Monitor metrics until zero new wraps occur under v3.

**Key point:** This situation fits **retiring originator usage**, not necessarily **disabling the entire key**.

### 16.4. Scenario D – Raw DEK leaked in logs

A debug log contains plaintext DEK-A. Suspending the associated KEK may help contain certain paths, yet **does not resolve the material exposure incident**.

Trace records encrypted with DEK-A, restrict ciphertext/log access, generate a new DEK, evaluate **re-encrypting data**, scan logs/archives per retention, and document residual risk for historical data.

**Key point:** **Never use the Suspended state to close an incident** when a secret was improperly distributed.

## 17. Common mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Treating Suspend = Destroy | Leads to unnecessary data loss or misreporting security. | Separate key usage state from material destruction. |
| Treating Suspend = Permanent revoke | Lacks review/resume workflow or rotation triggers. | Establish lifecycle transitions, incident policy, and owners. |
| Only setting `status=SUSPENDED` in DB | Callers hitting KMS directly keep using the key. | Provider/IAM policy enforcement, negative tests. |
| Disabling KEK merely to halt new writes | Decrypting old data may fail completely. | Per-operation policy/cutover if supported. |
| Disabling KEK and assuming DEK caches are dead | Apps still hold raw DEKs in RAM. | Cache invalidation/TTLs, app controls. |
| Disabling signing key and assuming Ledger stops verifying | Offline public-key verification still succeeds. | Trust/acceptance/revocation rollout. |
| Auto-enabling on timeout without review | Compromised keys get reused. | TTL triggers review only; resume requires independent approval. |
| Resuming after raw key leaked | Attacker still holds old key material. | Rotate/revoke and evaluate historical data/signatures. |
| Destroying KEK while archives still need Unwrap | Backups become unrecoverable. | Dependency scans and DR drills. |
| Revoking only one IAM grant | Principal may hold other roles or active sessions. | Audit all access paths and propagation. |
| Assuming KMS disable is instant across all replicas | Some regions/nodes/caches still use the key. | Provider semantics and reconciliation/negative tests. |
| Using alias instead of canonical key ID | Wrong key suspended or material versions missed. | Authoritative registry and provider identity matching. |
| Letting callers choose which key ID to suspend | Leads to denial of service/privilege abuse. | ApprovalGate, authorization, scope allowlist. |
| Same person proposes and resumes a root key | Violates separation of duties. | Dual control/quorum for sensitive keys. |
| Trusting KMS `DescribeKey=Disabled` means system-wide safety | Ignores app caches, offline Verify, raw copies. | End-to-end validation and exposure analysis. |
| No intent/CAS between registry and provider | State drift; retries behave wrongly. | State machines, transactional outbox, reconciliation. |
| Omitting incident ID/approvals | Cannot trace rationale or accountability. | Typed audit metadata, immutable retention. |
| Logging raw DEK/KEK while debugging Suspend | Creates a new key leak path. | No-secret logging, metadata allowlists. |
| Re-enabling keys after DB restore | Resurrects revoked permissions/trust. | Reconcile against current incident/security state. |
| Treating certificateHold as a universal API | Clients/CAs may not support resume/revocation as assumed. | Check provider/PKI profiles and acceptance semantics. |
| Assuming legacy-read is always safe | May let attackers keep exploiting a compromised key. | Scope/TTL/approvals tailored to incident type. |
| Granting `kms:*` for break-glass | Opens overly broad Decrypt/Export/Delete paths. | JIT least privilege, quorum, and audit. |
| Closing incident when disable API returns success | Unknown whether all consumers and sessions are blocked. | Negative tests, caches, audits, dependency metrics. |
| Confusing expired keys with resumable keys | Violates cryptoperiod and key usage policies. | Check state/cryptoperiod before any resume. |

## 18. Checklist when suspending a key

1. **Identification:** Are key ID/version/canonical resource, owner, domain, and purpose verified?
2. **Reason:** Which incident, policy exception, or maintenance requires suspension?
3. **Exposure:** Has raw secret leakage been confirmed/assessed, or is it only credential/grant misuse?
4. **Operations:** Must Sign, Encrypt, Wrap, Decrypt, Unwrap, Verify, or all operations be blocked?
5. **Principals:** Who holds permissions and which roles/grants/sessions must be revoked?
6. **Enforcement mode:** Suspend at app/policy, IAM, or key object? Are bypass paths closed?
7. **Provider semantics:** Which operations does the disable API block, and can it be re-enabled?
8. **Dependencies:** Are DEKs, ciphertexts, signers, consumers, backups, replicas, and DR inventoried?
9. **Availability:** Is impact on online decrypt, Sign, latency, and RPO/RTO assessed?
10. **Approval:** Are actor/independent approver and scope/incident authenticated?
11. **Intent:** Are CAS/`SUSPEND_REQUESTED` status and audit recorded prior to the provider call?
12. **Fail closed:** Do callers deny new operations as soon as intent appears?
13. **Provider verification:** Are canonical identity and actual provider state confirmed?
14. **Negative tests:** Can wrong principals/keys/tenants still invoke crypto operations?
15. **Caches/sessions:** Are cached DEKs, JWT/JWKS, sessions, and HSM replicas handled?
16. **Audit:** Are event, actor, reason, policy version, and correlation ID logged without leaking secrets?
17. **Monitoring:** Are alerts active for ongoing key use and state drift after suspend?
18. **Investigation:** Are KMS Sign/Decrypt/Unwrap events correlated with application authorization?
19. **Successor:** Is a new key, re-wrap/re-encrypt/re-sign, or trust update needed?
20. **Cryptoperiod:** Is the key still within its new-use period if resume is anticipated?
21. **Resume criteria:** Are evidence, owner, independent approval, and post-enable tests defined?
22. **Revocation:** If compromise is confirmed, has suspension transitioned to rotate/revoke?
23. **Backups/DR:** Could restored snapshots resurrect old policies/key states?
24. **No destructive shortcuts:** Was key destruction avoided before checking retention/dependencies?
25. **Review date:** Who reviews the incident if it remains suspended, and when?
26. **Residual risk:** Are plaintexts/signatures potentially taken prior to containment documented?

## 19. Self-check questions

1. Is **Suspend key** a business/policy state or a single identical API across all KMSs?
2. Why can suspension be a good containment step without guaranteeing an exposed secret becomes secret again?
3. How does **disabling a key object** differ from **revoking an IAM grant**?
4. If you only want to forbid new Encrypt while needing legacy Decrypt, why might disabling the whole KEK be unsuitable?
5. If an app already cached a plaintext DEK, does disabling the KEK definitely block all Decrypt calls?
6. Why can offline Verify with public S1 still run when private S1 is disabled in the HSM?
7. When should you choose suspension, and when must you rotate/revoke immediately?
8. What happens if a KEK is destroyed before knowing which backups still depend on it?
9. Why is a **canonical resource ID** needed rather than an alias when suspending a key?
10. Why have `SUSPEND_REQUESTED` instead of only ACTIVE and SUSPENDED?
11. When provider disable succeeds yet the registry CAS fails, what must the runbook do?
12. Is a provider response reporting `Disabled` enough to declare all sessions/replicas blocked?
13. Should someone authorized for emergency suspension be allowed to unilaterally resume a key suspected of compromise?
14. What evidence is required before resuming?
15. Does suspension change a key's cryptoperiod or extend its validity?
16. If a raw DEK leaked, does re-wrapping the DEK under a new KEK fix it?
17. If a raw KEK leaked, why must old wrapped DEKs also be evaluated?
18. If a private signer leaked, how must both the signer and verifiers be updated?
19. If only a KMS credential leaked, why must Sign/Decrypt/Unwrap history be investigated?
20. How can a non-exportable KMS/HSM key be abused without exporting it?
21. Why must application audits and provider audits be correlated?
22. Which data is allowed in audits, and which secrets must never be logged?
23. How can a DR snapshot resurrect risks that were suspended?
24. Why must every suspension event have an owner, review deadline, and residual-risk assessment?
25. Which negative tests show suspension is truly enforced at **key-usage points**?
26. What are the differences among **suspend key**, **retire key**, and **crypto-shredding**?

**Key takeaway:** **Suspend key** is a **measure to temporarily halt usage permissions or key-object state to isolate risk**, not a method to restore confidentiality to an exposed secret. Safe implementation requires knowing **key types, operations, canonical key identities, IAM/provider semantics, cryptoperiods, caches, public verifier trust, and data/backup dependencies**, alongside **approvals, state machines, CAS, reconciliation, auditing, and negative tests**. **Resuming** is appropriate only when a key **remains trustworthy and approved for use**; if material compromise occurs or policy no longer accepts it, transition to **revoke/rotate/re-encrypt/trust update** tailored to the key type. Only when **containment effectiveness, recoverability, and historical risk** are all evaluated does suspension deliver real security value.
