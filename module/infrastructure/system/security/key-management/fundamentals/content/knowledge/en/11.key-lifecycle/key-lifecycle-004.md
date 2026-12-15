# Deactivated state — The deactivated state for stopping new business key usage

In the **Key lifecycle** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, the **deactivated state** is the lifecycle state when a cryptographic key is **no longer permitted to create new protections** under policy. The key may have reached the end of its *cryptoperiod*, been replaced by a new key, or no longer suit its original purpose. However, the key material and certain processing capabilities may still need to be retained to **decrypt, unwrap keys, or verify previously protected data**, depending on key type, trust level, and retention rules.

The most common confusion is that **deactivated does not necessarily mean disabled at the KMS/HSM level, revoked, or destroyed**. A provider's `DisableKey` API may block both encryption and decryption; whereas business policy may desire **forbidding new encryption while permitting decryption of historical data**. Therefore, logical states in the key lifecycle and technical states of the provider must be clearly mapped.

This lesson connects deactivation with symmetric/asymmetric cryptography, digital signatures, HMAC, KMS/HSM, envelope encryption, IAM, auditing, rotation, recovery, and destruction to design key protection systems that are **secure without losing valid data access**.

## 1. Learning objectives

After this lesson, you can:

- Explain the **deactivated state**, reasons for transitioning to it, and differences from `ACTIVE`, `SUSPENDED`, `COMPROMISED`, `REVOKED`, or `DESTROYED`.
- Distinguish the **protection cryptoperiod** from the timeframe needed to process or verify old data (*processing/verification lifetime*).
- Identify which operations must be rejected after deactivation: creating signatures, encrypting with an old DEK, wrapping new DEKs, creating new MACs, or establishing new sessions.
- Design decryption, unwrapping, and verification of historical data without turning the old key into a shortcut for creating new data.
- Understand why **deactivating in a registry** and **disabling in a KMS/HSM** can have very different operational consequences.
- Propose rotation runbooks, access controls, logging, monitoring, incident response, and key destruction procedures.

## 2. What is the deactivated state?

A conceptual key lifecycle model:

```mermaid
flowchart TD
    A["Planned / Pre-activation"] --> B["Active: create new protections"]
    B --> C["Deactivated: no new protections"]
    B --> S["Suspended: paused per policy"]
    S --> B
    S --> C
    B --> X["Compromised: suspected leak or abuse"]
    C --> X
    C --> D["Destroyed: destroy key material"]
    X --> D
    C --> R["Retain historical check/decryption"]
    R --> D
```

This is an **explanatory architectural model**, not a mandatory API list for every KMS. Across key lifecycle systems and standards, state names and transitions can differ; in particular, **revoked** sometimes refers to **certificates/trust** rather than the key material itself.

**Key meanings of deactivation:**

1. **Close the door on creating newly protected data:** stop signing, encrypting, wrapping, or generating new MACs with a key past its authorized usage period.
2. **Preserve historical compatibility when needed:** may permit decrypting/unwrapping old ciphertexts or verifying old signatures/MACs per policy.
3. **Preserve evidence:** retain key ID, version, algorithm, permission history, transition timestamps, locations of dependent data, and audits.
4. **Prepare for removal:** when no valid dependencies remain, proceed to planned archival/destruction rather than destroying reflexively.
5. **Limit risk:** keeping old keys—especially private keys or symmetric keys—continues to create attack surface, so permissions and retention time must be reduced.

### 2.1. Intuitive example

On Dec 01, a system switches to `billing-dek-v2` to encrypt new invoices and stops using `billing-dek-v1` for new writes. Last month's invoices are still encrypted with `v1` and must be readable during retention. Then:

```text
Before rotation:
  write new invoice --> Encrypt with billing-dek-v1
  read old invoice  --> Decrypt with billing-dek-v1

After rotation and deactivating v1:
  write new invoice --> Encrypt with billing-dek-v2
  read old invoice  --> Decrypt with billing-dek-v1 if permissions/policy match
  write with v1     --> DENY
```

"Still allowing decryption with v1" here is a **controlled policy decision**, and does not mean every workload retains access to the old key indefinitely.

### 2.2. Cryptoperiod and required data lifetime

There are two independent milestones:

- **Protection/usage cryptoperiod:** the period during which the key is used to **apply new protection**, such as `Encrypt`, `Sign`, `GenerateMac`, or `WrapKey`.
- **Processing/verification lifetime:** the period during which **previously protected information still needs processing**: decrypting old ciphertexts, unwrapping old DEKs, or verifying historical signatures.

A signing private key may stop signing after 90 days, while the **public verification key** is still needed to verify records for years. A KEK may stop new wrapping while still needing to unwrap historical DEKs unless all have been rewrapped.

**Do not use the end date of the protection cryptoperiod as an automatic key-deletion trigger** without knowing dependent data.

## 3. Distinguishing easily confused states

| State / action | Typical meaning | Still usable for old data? | Notes |
| --- | --- | --- | --- |
| **`ACTIVE`** | Key is permitted for new business operations under its granted purpose. | Yes, if policy allows. | Permissions must still be scoped by principal, purpose, and tenant. |
| **`DEACTIVATED`** | Stops creating new protections using the old key. | May allow `Decrypt`, `Unwrap`, `Verify` within controlled scope. | Does not imply all KMS APIs remain operational. |
| **`SUSPENDED`** | Paused due to investigation, incident, or operational requirement. | Depends on cause; normally fail closed until decided. | May have a path back to `ACTIVE`, depending on policy. |
| **`COMPROMISED`** | Key material suspected exposed or usage permissions abused. | Only per incident assessment and evidence; never trust old data blindly. | Normal deactivation **does not resolve** exposure risk. |
| **Certificate `REVOKED`** | Certificate is no longer trusted under PKI mechanisms. | Historical signature verification depends on time/evidence/policy. | Does not automatically erase private keys across all copies. |
| **Provider **`DISABLED`**** | A flag or API blocking operations on a key. | May block **both** encrypt and decrypt/unwrap/sign depending on platform. | Read the exact API contract before using it for deactivation. |
| **`DESTROYED`** | Key material has been destroyed within the management scope. | Destroyed private keys/DEKs normally cannot decrypt again; public keys may still verify signatures. | Never promise recoverability when required material is gone. |

A key can be **deactivated in the application registry yet remain `Enabled` in KMS** to process old data. If so, the policy layer must **disallow new `Encrypt`/`Sign`**, and KMS permissions must align. Merely changing state in a database while leaving principals with broad direct KMS permissions fails to enforce deactivation.

Conversely, if a key is **fully disabled in KMS**, legitimate tasks like reading backups or verifying MACs may fail. Do not perform this action without checking the API and legacy data access plan.

## 4. What deactivation means varies by key type

| Key type | What should stop when deactivated | What may still be needed for historical data | Specific risks |
| --- | --- | --- | --- |
| **AES DEK** | Encrypting **new** records/messages with the old DEK. | Decrypting ciphertexts validly created before the stop milestone. | Exposing DEK allows reading old data; must manage nonces and record binding. |
| **Symmetric KEK** | Wrapping **new** DEKs under the old KEK. | Unwrapping previously wrapped DEKs until rewrap/migration completes. | Deleting KEK before rewrap can make data unreadable. |
| **Private signing key** | `Sign` on new documents, tokens, or artifacts. | Normally **private key is not needed** to verify old signatures. | Do not retain private key indefinitely just for historical verification. |
| **Public verification key** | Not a signing operation. | `Verify` old signatures, with required trust/certs/evidence. | Public key alone does not prove identity if unauthenticated. |
| **HMAC key** | Creating new MAC tags. | Verifying old MACs within a policy-allowed window. | Secret can still forge tags; replay remains dangerous. |
| **Hybrid encryption / KEM recipient private key** | Using old key pair for protocols receiving **new** data per policy. | Decapsulating/unwrapping ciphertexts sent to the old public key. | Private key leak can expose confidentiality of previously collected ciphertexts. |
| **Ephemeral ECDH key** | Never reuse for new sessions. | Normally not retained to recreate ended sessions. | Keeping ephemeral private keys too long weakens forward secrecy goals. |
| **Root/derivation key** | Deriving new child keys for closed purposes. | May need to re-derive old child keys if design does not store them. | Long retention and broad permissions increase blast radius. |

**Important:** "allowing processing of historical data" does not mean trusting a client-claimed `createdAt` to decide data is old. An attacker could backdate the timestamp. Server-controlled metadata protected by signature/MAC/AEAD, a trusted inventory, or authoritative server evidence is required.

## 5. When to transition a key to deactivated?

Common reasons:

1. **End of cryptoperiod:** reaching the scheduled end of using the key to protect new information per policy.
2. **Scheduled rotation:** a replacement key has been generated and put into service, shifting new creation tasks to the new key.
3. **Purpose or scope change:** an application/tenant stops using an old key after architectural changes or environment splits.
4. **Algorithm migration:** moving from an older algorithm/configuration to a current suite while legacy data still needs processing.
5. **Attack surface reduction:** placing rarely used keys into a legacy-only processing mode with narrow permissions.

**Suspected key exposure must not be treated as a routine deactivation.** When a private key/DEK is compromised, you must contain, lock related permissions, evaluate confidentiality loss, and replace key material; data may need re-encryption. A `DEACTIVATED` metadata transition does not retrieve lost secrets.

### 5.1. Preconditions before deactivation

A short checklist for operations teams:

- Has the replacement key been **securely generated** via CSPRNG/KMS/HSM and registered with exact ID/version?
- Have new writers/signers switched to the **replacement key**, or do old nodes/jobs and un-updated releases remain?
- Can readers/verifiers route by **actual key ID**, rather than relying on a dynamic `current` alias?
- Which backups, snapshots, archives, batch jobs, and external partners still depend on the old key?
- Are policies for historical operations, identities, resources, tenants, and quotas clear?
- How does KMS/HSM enforce "deny new encrypt/sign, allow old decrypt/verify"?
- Is there an **approved** rollback plan if migration fails without accidentally reusing the old key for new writes?

Do not rely solely on "the new service deployment succeeded": queues, retries, old consumers, cron jobs, secondary regions, and offline clients can still trigger operations with the old key.

## 6. Transition workflow from active to deactivated

A safe procedure must separate the **write path** from the **read path**:

```mermaid
sequenceDiagram
    participant Sec as Security/Key admin
    participant KMS as KMS/HSM
    participant Writer as Writer/Signer
    participant Registry as Key registry & policy
    participant Reader as Reader/Verifier
    participant Store as Data storage
    Sec->>KMS: Create key v2 / new key pair
    KMS-->>Sec: keyId v2 + metadata/public key
    Sec->>Registry: Register v2, prepare policy change
    Sec->>Writer: Deploy v2 for new operations
    Writer->>Store: Write with actualKeyId=v2
    Sec->>Reader: Ensure reading both v1 and v2 objects
    Reader->>Registry: Look up exact metadata/keyRef
    Registry-->>Reader: Permission to process v1 historical data
    Sec->>Registry: Atomically transition v1 ACTIVE -> DEACTIVATED
    Sec->>KMS: Adjust provider permissions without blocking legacy reads
    Writer->>Registry: Request Encrypt/Sign with v1
    Registry-->>Writer: DENY
    Reader->>KMS: Legacy Decrypt/Unwrap per policy
    KMS-->>Reader: Result if identity is authorized
    Sec->>Sec: Audit, monitor, and plan dependency removal
```

In real systems, ordering also depends on the **policy enforcement** mechanism. If all workloads can call KMS directly with the old key ID without going through the registry, updating the registry first will not prevent new operations. IAM/key policies must be updated or unmonitored call paths removed. If KMS does not support per-operation or per-version permissions as required, a dedicated proxy/service, architectural adjustment, or completing migration before full disablement may be necessary.

### 6.1. Preventing race conditions during state transition

An encryption request might begin before the deactivation time and finish afterward. If the system asserts "no new objects are encrypted with the old key after time T," it must specify the **decision point** and handle in-flight requests.

Measures:

- Use versioning or compare-and-set for atomic state updates, preventing two admins from overwriting each other.
- Revoke *new protection* permission early, then **drain** queues/old requests per policy before declaring completion.
- Bound key/policy cache TTLs; include cache invalidation before finishing the cutover.
- Monitor `Encrypt`/`Sign`/`Wrap` on the old key ID; new-creation operations after cutoff must reach zero per an authoritative audit source.
- Never use client clocks for authorization decisions; use trusted server clocks and protected events/versions.

Multi-region systems must account for propagation time. Do not downgrade state and turn off legacy read permissions simultaneously without a rollout plan, especially when data spans multiple stores.

## 7. Enforcing deactivation via policy, not just labels

The **key registry** records logical state, while **IAM/KMS/HSM** enforces permissions. Both layers must agree.

An illustrative policy:

```text
ACTIVE key:
  ENCRYPT, DECRYPT, WRAP, UNWRAP, SIGN, VERIFY, MAC_CREATE, MAC_VERIFY
  -> every operation still passes dedicated purpose/algorithm/role checks

DEACTIVATED key:
  ENCRYPT       -> DENY
  WRAP          -> DENY
  SIGN          -> DENY
  MAC_CREATE    -> DENY
  NEW_AGREEMENT -> DENY
  DECRYPT       -> CONDITIONAL: trusted historical ciphertext + allowlist
  UNWRAP        -> CONDITIONAL: trusted historical wrapped DEK + scope
  VERIFY        -> CONDITIONAL: old artifact + trust/time/policy
  MAC_VERIFY    -> CONDITIONAL: bounded window, anti-replay

COMPROMISED or DESTROYED key:
  normal application traffic   -> DENY
  specialized forensics/recovery -> dedicated incident workflow
```

This is not a blanket permission granted to any principal. Historical `DECRYPT` or `UNWRAP` operations must still check **identity, tenant, purpose, object origin, time, business permissions, and auditing**.

### 7.1. A typical permission matrix

| Principal/role | ACTIVE key | DEACTIVATED key | Notes |
| --- | --- | --- | --- |
| `data-writer` | Encrypts with current key. | Forbidden to Encrypt/Wrap with old key. | Normally only uses alias pointing to the new key. |
| `data-reader` | Decrypts records per permissions. | Only decrypts/unwraps authorized historical data. | Controls tenant and actual key ID; no broad permissions. |
| `token-issuer` | Signs tokens with current key. | Never signs with old private key. | Old key must never be used as fallback. |
| `token-verifier` | Verifies against trusted public key set. | May verify old tokens within TTL/policy. | Must check `iss`, `aud`, `exp`, `alg`, and anti-replay as needed. |
| `security-admin` | Creates/rotates/manages keys per approval. | Transitions state, schedules destruction. | Separated from permissions to read business data. |
| `auditor` | Views metadata and logs. | Verifies usage/deactivation evidence. | Never receives secrets/plaintext. |
| `recovery-service` | Per approved recovery permissions. | Legacy unwrap/decrypt with approval and time bounds. | Must prevent abuse and log in detail. |

A **public verification key** is not secret, yet verifier acceptance must be governed by **trust policy**. Signature revocation cannot be solved solely by adjusting private-key access permissions in KMS.

### 7.2. Why separate the write path and read path?

A service sharing one credential with both `Encrypt` and `Decrypt` permissions across all old/new keys makes deactivation hard to enforce. Split into two roles:

- **Writer:** uses only the current key to protect new data.
- **Reader/recovery:** reads the exact key reference from the stored envelope and is authorized to process valid data during retention.

"Only use old keys for reading" must be enforced at the **cryptographic operation point** or via a separate API disallowing new encryption; not merely as a documented convention.

## 8. Java 17: simulating a policy gate for a deactivated key

The following example performs no encryption and stores no key material. It illustrates **checking state and purpose before calling cryptographic APIs**. Real policies must also be enforced in IAM/KMS and must never trust user-supplied flags.

```java
import java.time.Instant;

public class DeactivatedKeyPolicyDemo {
    enum KeyState {
        ACTIVE, DEACTIVATED, SUSPENDED, COMPROMISED, DESTROYED
    }

    enum Operation {
        ENCRYPT, DECRYPT, WRAP, UNWRAP,
        SIGN, VERIFY, MAC_CREATE, MAC_VERIFY, NEW_AGREEMENT
    }

    record KeyMetadata(
            String actualKeyId,
            String purpose,
            KeyState state,
            Instant deactivatedAt) {}

    // Constructed only by the server after verifying IAM, tenant, purpose, and
    // historical metadata from a trusted source. NEVER map directly from client JSON.
    record TrustedContext(
            boolean principalAuthorizedForKey,
            boolean historicalObjectVerified,
            boolean recoveryAccessApproved) {}

    static boolean allow(
            KeyMetadata key, Operation operation, TrustedContext context) {
        if (!context.principalAuthorizedForKey()) return false;

        return switch (key.state()) {
            case ACTIVE -> true; // Still requires algorithm/capability checks downstream
            case DEACTIVATED -> switch (operation) {
                case DECRYPT, UNWRAP ->
                    context.historicalObjectVerified()
                    && context.recoveryAccessApproved();
                case VERIFY, MAC_VERIFY ->
                    context.historicalObjectVerified();
                default -> false; // No new protections created
            };
            case SUSPENDED, COMPROMISED, DESTROYED -> false;
        };
    }

    public static void main(String[] args) {
        KeyMetadata oldKey = new KeyMetadata(
                "tenant17/dek-v1",
                "customer-records",
                KeyState.DEACTIVATED,
                Instant.parse("2026-12-01T00:00:00Z"));

        TrustedContext trustedHistoricalRequest =
                new TrustedContext(true, true, true);

        System.out.println("New encrypt allowed: " +
                allow(oldKey, Operation.ENCRYPT, trustedHistoricalRequest));
        System.out.println("Historical decrypt allowed: " +
                allow(oldKey, Operation.DECRYPT, trustedHistoricalRequest));
        System.out.println("New signing allowed: " +
                allow(oldKey, Operation.SIGN, trustedHistoricalRequest));

        TrustedContext untrustedRequest =
                new TrustedContext(true, false, false);
        System.out.println("Unproven decrypt allowed: " +
                allow(oldKey, Operation.DECRYPT, untrustedRequest));
    }
}
```

Expected output:

```text
New encrypt allowed: false
Historical decrypt allowed: true
New signing allowed: false
Unproven decrypt allowed: false
```

**Do not use the `allow` primitive above directly as a production security engine.** Reasons:

- `ACTIVE -> true` only simulates state: **key-type capabilities**, scope/tenant, algorithm, quotas, and real authorization must still be checked.
- `historicalObjectVerified` and `recoveryAccessApproved` must be produced by the **server based on trusted evidence**, not client-declared booleans.
- Application-level state checks do not replace permission restrictions **directly at KMS/HSM** or controlling all invocation paths.
- **TOCTOU** (*time-of-check to time-of-use*) must be prevented: state can change between the check and the KMS call. Versioned policy enforcement, short TTLs, or authorization right at the execution point may be required.
- Do not rely solely on `deactivatedAt` or a timestamp supplied inside the data object to decide whether a ciphertext truly belongs to the historical phase.
- The `COMPROMISED` state is denied by default on business flows; forensic investigation or verification needs a separate policy rather than arbitrarily transitioning back to `ACTIVE`.

The example uses Java 17 `record`, `enum`, and `switch expression`. The objective is to illustrate policy placement, **not a KMS SDK**.

## 9. Deactivation with AES DEKs, KEKs, and envelope encryption

Envelope encryption typically uses a **DEK** to encrypt data with AEAD, while a **KEK** in KMS/HSM wraps the DEK. Deactivation must consider both layers.

### 9.1. When a DEK is deactivated

Suppose a stored record looks like:

```json
{
  "recordId": "r-501",
  "tenantId": "t-17",
  "cipherFormat": "aes-gcm-v1",
  "dekKeyRef": "deks/r-501-v1",
  "kekKeyRef": "keks/billing-v3",
  "wrappedDek": "<encrypted-DEK>",
  "nonce": "<base64url-nonce>",
  "ciphertextAndTag": "<base64url-ciphertext-and-tag>"
}
```

This is an **illustrative schema**, not a complete cryptographic format. Critical fields must be authenticated/bound per protocol. After deactivation:

1. The writer creates a **new DEK** for new objects or fetches a key per current policy.
2. The reader uses the stored `dekKeyRef` to decrypt **valid objects** and verifies the AEAD tag.
3. Never encrypt new records with the old DEK, even if the DEK remains in cache or KMS permits the operation.
4. If the DEK must be destroyed, ensure all related ciphertexts have been lawfully deleted or re-encrypted with a new DEK per plan.
5. If the DEK is compromised, deactivation does not restore confidentiality of collected ciphertexts; incident response and re-encryption evaluation are required.

### 9.2. When a KEK is deactivated

The KEK protects DEKs rather than directly encrypting every record. When rotating `KEK-v3` to `KEK-v4`:

```text
Before:
  DEK --> Wrapped under KEK-v3
  Data ciphertext --> AES-GCM with DEK

After scheduled rewrap:
  DEK --> Wrapped under KEK-v4
  Data ciphertext --> still AES-GCM with the same DEK (may remain unchanged)
```

**Rewrapping** keeps the DEK unchanged; **re-encrypting** creates a new DEK and re-encrypts the data. Rewrapping may suffice for routine KEK rotation when there is no sign of related key material exposure. However, if the old KEK was compromised and an attacker obtained wrapped DEKs, data may already be affected; rewrapping alone does not make the attacker forget the old DEK.

When the old KEK is still needed for unwrapping during migration, do not call `DisableKey` if the provider will block **all** unwraps. It may be necessary to keep the KEK enabled with a narrow policy, migrate all wrapped DEKs before disabling, or design a monitored historical unwrap service.

### 9.3. Backups and cold copies

For multi-year backups, a KEK appearing "unused" in the primary environment can still be the **sole decryption prerequisite** for a snapshot. Before destroying:

- Inventory online data, cold storage, disaster-recovery regions, and infrequently read backups.
- Test restoring **an actual data sample** through the intended post-deactivation KMS/policy path.
- Plan rewrapping/re-encrypting updatable backups; for immutable backups, define key retention/retirement strategy per policy.
- Do not assume a database backup implies **non-exportable** private keys/KEKs can be recovered if the provider does not support it.

## 10. Deactivation with digital signatures, JWTs, and HMAC

### 10.1. Signing private key stops signing, public key may continue verifying

When rotating `sign-v1` to `sign-v2`, the rule is **create no new signatures with private v1**. Nevertheless, a document signed with `v1` during its valid window may still need **public key v1** for verification.

```mermaid
sequenceDiagram
    participant Issuer as Token issuer
    participant KMS as KMS/HSM
    participant JWKS as JWKS/trust registry
    participant Verify as Token verifier
    Issuer->>KMS: Create signing key v2
    KMS-->>Issuer: keyId v2 + public key v2
    Issuer->>JWKS: Publish v2 alongside v1 before use
    Verify->>JWKS: Refresh trusted keys
    JWKS-->>Verify: v1, v2
    Issuer->>Issuer: Switch new signing to v2
    Issuer->>KMS: Stop Sign permission on v1
    Verify->>Verify: Verify old v1 tokens within allowed TTL
    Note over Issuer,Verify: After v1 tokens expire + cache/skew handled
    Issuer->>JWKS: Remove v1 when no dependencies remain
```

Verifiers must still check **signature, allowed `alg`, issuer `iss`, audience `aud`, `exp`, `nbf`, and anti-replay/session revocation rules as needed**. A JWT signed with a deactivated key **does not make the token automatically valid**; acceptance still depends on time, identity, and session status.

For **long-term signed records**, retain public keys/certificates, trust evidence, trusted signing time info, and revocation status per business requirements. The signing private key may be destroyed earlier than the signature retention period once no longer needed for signing.

### 10.2. Certificate expiry/revocation is not deactivation

An X.509 certificate can expire or be revoked while key material still exists. Deactivating a signing private key **does not automatically publish CRL/OCSP or update PKI**. Conversely, revoking a certificate does not erase all copies of the private key.

For historical signatures, trust determinations may depend on signing time, timestamp evidence, certificate status at the relevant time, and verification policy. Neither treat a signer-declared `signedAt` field as a trusted timestamp, nor assume every old signature becomes invalid the instant a certificate is revoked.

### 10.3. Deactivated HMAC key: replay and forgery risks

If a webhook sender switches to `hmac-v2` for new requests, the receiver may need to accept `hmac-v1` during a **bounded transition window**. This differs from keeping a public verification key: **HMAC verification requires the secret key itself**.

- Do not generate new MACs with `hmac-v1` after cutoff.
- Only verify old tags within an appropriate time/scope policy.
- Include a **MAC-protected** timestamp/nonce or request ID and check idempotency to prevent replay.
- If `hmac-v1` is compromised, merely allowing normal verification could let an attacker forge tags; incident response is required, not just a deactivated state.
- Once the valid window ends and no dependencies remain, revoke secret v1 per policy.

## 11. Monitoring, auditing, and deactivation evidence

A state transition is only trustworthy when the system can prove **no new protection operations occur with the old key** and **historical read paths operate within limits**.

Example logical audit event:

```json
{
  "eventType": "KEY_DEACTIVATED",
  "keyId": "billing/kek-v3",
  "previousState": "ACTIVE",
  "newState": "DEACTIVATED",
  "effectiveAt": "2026-12-01T00:00:00Z",
  "reason": "scheduled-rotation",
  "replacementKeyId": "billing/kek-v4",
  "changeId": "chg-2026-015",
  "approvedBy": "security-review",
  "policyVersion": 9
}
```

This is illustrative metadata, not taken from a live system. In production, authenticity, integrity, and edit permissions for logs/metadata must be protected.

Events worth monitoring:

| Signal | Meaning |
| --- | --- |
| `ENCRYPT`/`SIGN`/`WRAP` requested with a deactivated key. | Stale node/client or intentional policy bypass attempt. |
| Sudden spike in old `DECRYPT`/`UNWRAP`. | Could be legitimate migration or unauthorized access; investigate by tenant/actor. |
| High volume of requests denied due to key disabled. | KMS may have been disabled too early, or invalid requests. |
| Policy, alias, or key state modified outside change window. | Risk of administrative privilege abuse. |
| Old ciphertexts fail decryption during DR drill. | Evidence of unhandled key/backup dependencies. |
| Old public key accepted for too long. | Unnecessarily widens acceptance window for old tokens/objects. |

**Do not log:** plaintext keys, private keys, raw DEKs, HMAC secrets, sensitive data contents, or active tokens. Key ID, version, operation, actor, purpose, result, request ID, and sanitized scope details can be stored per data policy.

### 11.1. Post-transition verification requirements

Technical verification can include:

1. Send a new `Encrypt` or `Sign` request with the old key → **rejected**.
2. Send the same request with the new key and proper IAM → **accepted**.
3. Read an old ciphertext/record with the old key ID using approved historical permissions → **succeeds**.
4. Read the same object from an unauthorized principal/tenant → **rejected**.
5. Send ciphertext with tampered metadata → **AEAD/tag or policy fails**.
6. Verify no KMS/policy bypass paths, stale credentials, key caches, or unrolled-out regions remain.
7. Confirm audits/metrics accurately record state, transition timestamp, key ID, and policy version.

Results must be measured across **multiple instances/regions** in distributed systems, not just on one test machine.

## 12. Scenario: a payment system needing both key rotation and record retention

A payment system stores vouchers for years, signs transaction commands, and sends webhooks to partners. Three key groups must be deactivated under different policies:

1. **Invoice KEK:** stop wrapping new DEKs under `billing-kek-v1`; old DEKs are rewrapped to `v2` in batches. During migration, only recovery workers can unwrap `v1` for valid objects.
2. **Transaction signing key:** signers switch to `payments-sign-v2`; private `v1` stops signing. Public `v1` is retained with evidence to verify historical vouchers, while short-lived tokens have a separate JWKS window.
3. **Webhook HMAC:** senders switch to `partner-hmac-v2`; verifiers support `v1` briefly per policy. Afterward, `v1` is removed so tags are neither created nor accepted.

A rollout workflow:

```text
T-7 days:  Create v2, verify permissions, publish metadata/public key if needed
T-2 days:  Deploy readers/verifiers understanding v1 + v2
T0:        Switch writers/signers to v2
T0 + verify:
           Deactivate v1 in registry + appropriate IAM
           Deny all new protection creation using v1
T+N:       Migrate DEKs/wrapped data, monitor v1 usage
When eligible:
           Destroy or archive old private/secret key per policy
```

Milestones are **planning examples**, not mandatory deadlines. For keys suspected compromised, the acceptance window must be shortened and **incident response** followed rather than keeping a routine maintenance schedule.

In real projects, the central question is: "Which systems still need `Decrypt/Unwrap/Verify` with the old key, until when, and can we prove that usage right is legitimate?"

## 13. Common mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Equating `DEACTIVATED` with KMS `DisableKey`. | May lose ability to decrypt/unwrap old data. | Check provider API and design policy per operation. |
| Only changing state in DB while KMS still allows direct `Encrypt`/`Sign`. | Old key keeps creating new data/signatures via bypass. | Enforce IAM/KMS/key policy or proxy at execution point. |
| Deleting key immediately at end of protection cryptoperiod. | Un-rewrapped/un-re-encrypted data becomes unreadable. | Inventory dependencies, keep controlled read path or migrate before destruction. |
| Not attaching actual key ID to ciphertext/signature. | Do not know which key to use for decrypt/verify after rotation. | Store key ID/version/algorithm in trusted envelope/metadata. |
| Trusting client-supplied `createdAt` to allow historical decrypt. | Attacker can backdate new objects. | Trust server-protected metadata, auditing, and policy. |
| Not draining queues/caches during key cutover. | `Encrypt`/`Sign` operations keep running with old key after cutoff. | Bound TTLs, drain, multi-region rollout, verify metrics. |
| Sharing one writer/reader credential with access to all keys. | Cannot properly enforce read-only deactivation. | Split new-creation and historical-processing roles, reduce KMS permissions. |
| Assuming signing private key must be kept to verify old signatures. | Retains secret unnecessarily, increases exposure risk. | Keep public key/trust/evidence, destroy private key when eligible. |
| Keeping old HMAC key to verify without anti-replay. | Old messages with valid MACs can be replayed. | MAC-protected timestamp/nonce/request ID, check business state. |
| Marking a compromised key as routine deactivated and declaring it safe. | Attacker still has key material or old signatures/DEKs. | Incident response, assess re-encrypt, revoke trust, notify if needed. |
| Rewrapping a DEK after DEK compromise and claiming confidentiality restored. | Attacker can still decrypt data with the known DEK. | Generate new DEK, re-encrypt affected data. |
| Removing old public key from JWKS too early. | Non-expired tokens get rejected. | Prepare overlap covering TTL, caches, and clock skew. |
| Keeping old public key in trust indefinitely for short-lived JWTs. | Old tokens/verification paths live longer than required. | Define acceptance window, remove after dependencies end. |
| Not checking backups before destroying KEK. | DR restore fails, unrecoverable data loss. | Inventory, restore drills, rewrap or retention plan. |
| Not auditing state/policy changes. | Cannot trace privilege abuse or operational errors. | Log change ID, actor, approval, key ID, before/after, and outcome. |

## 14. Checklist before confirming a key is deactivated

1. **Policy:** clearly defined which operations deactivation stops and which legacy data operations remain permitted?
2. **Replacement:** new key securely generated, with proper key ID/version, metadata, and purpose permissions?
3. **Actual key reference:** do ciphertexts, wrapped DEKs, signatures, and verifiers reference the exact actual key?
4. **Writer/Signer:** have all new-data paths—including cron jobs, queues, and secondary regions—switched to the new key?
5. **KMS/HSM:** do provider state and IAM block creating new protections while still supporting historical reads per policy?
6. **Reader/Verifier:** are tenant, purpose, trust, authenticated timestamps/metadata, and anti-replay enforced?
7. **Policy propagation:** have caches, credentials, aliases, and offline workers been handled; avoiding TOCTOU and in-flight tasks?
8. **Backup/DR:** are all data copies and wrapped keys known; have restores been tested under post-deactivation policy?
9. **Compromise:** any signs of key exposure? If yes, was incident response executed instead of routine deactivation?
10. **Monitoring:** proven that new `Encrypt`/`Sign`/`Wrap` with the old key is blocked while valid reads still work?
11. **Audit:** are state change, actor, approval, cutoff, and key version logged without leaking key material?
12. **Destruction plan:** determined when no dependencies remain, owner approval, and safe destruction/retirement method?

## 15. Self-check questions

1. Why might a key in the `DEACTIVATED` state still need to be kept in the system?
2. What are the differences between **stopping new encryption**, **disabling a key in KMS**, **revoking a certificate**, and **destroying key material**?
3. Why is the protection cryptoperiod usually shorter than the timeframe needed to verify signatures or decrypt data?
4. An old KEK was used to wrap millions of DEKs: can it be deleted immediately once the new key is active? What must be inventoried?
5. Why is the old signing private key normally unnecessary to verify old signatures? Does an old public key prove trustworthiness on its own?
6. After rotation, an application still sends a few `Encrypt` requests with the old key from cache. What control gap does this indicate?
7. If a KMS offers a `Disable` button blocking all cryptographic operations, how do you design a historical data read path?
8. When an HMAC key is deactivated yet still used to verify during a transition window, how must replay be prevented?
9. If data has a client-declared `createdAt` before deactivation, is that enough to prove it is a valid historical ciphertext?
10. If a DEK is compromised, does rewrapping it under a new KEK make old data confidential again? Why?
11. In the Java example, why cannot a client-sent `historicalObjectVerified` boolean be used as authorization evidence?
12. Before transitioning a key from `DEACTIVATED` to `DESTROYED`, how should you test data recovery and historical verification capabilities?

**Key takeaway:** **The Deactivated state marks the end of using a key to create new cryptographic protections, not automatically key deletion or loss of legacy data processing.** A sound design must align registry and KMS/HSM, separate new-creation permissions from historical-processing permissions, maintain accurate metadata/key IDs, control rotation and incident response, monitor enforcement, audit, and destroy key material only after all valid dependencies are resolved.
