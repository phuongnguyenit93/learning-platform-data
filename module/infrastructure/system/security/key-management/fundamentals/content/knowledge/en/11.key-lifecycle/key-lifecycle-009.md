# Activate key: bringing a cryptographic key into authorized use

> **Chapter:** Key lifecycle  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

**Activate key** is the step of transitioning a cryptographic key that has been generated, imported, or provisioned from a state **not yet permitted for a given purpose** to a state **authorized to perform approved cryptographic operations**, within a defined scope and timeframe. Activation is not merely flipping a flag from `false` to `true`: in real systems, a key may already exist in KMS/HSM while still prohibited from encrypting new data, signing documents, generating MACs, or participating in decapsulation; conversely, a key stopped from **new usage** is sometimes still needed for decrypting or verifying historical data.

For example, a company prepares to replace the **data-encryption key (DEK)** used for orders. The security team can generate the new DEK, verify policies, back up key material in protected form, and run tests beforehand. Only after policies, permissions, applications, monitoring mechanisms, and recovery paths are ready is the new DEK **activated to encrypt new orders**. Old orders continue to be decrypted using their corresponding key/version; you cannot relabel old records and pretend the data was re-encrypted.

In **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, activation directly links the lifecycle steps **generate → provision → store → activate/use → rotate → retire → revoke → destroy**. It impacts symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, **envelope encryption**, access control, and auditing. This lesson focuses on the **activation boundary**: when a key is truly permitted to participate in a cryptographic action, who decides it, and what the system must prove before opening permissions.

After this lesson, you can:

- Distinguish **generate/import**, **register**, **enable**, **activate**, **publish**, **select for new operations**, **retire**, and **destroy**.
- Describe key states and **cryptoperiod**: time allowed for creating new data/signatures differs from time allowed for decrypting/verifying old data.
- Design activation conditions across **algorithm, key purpose, owner, IAM, KMS/HSM policy, time, environment, and auditing**.
- Build runbooks to activate DEKs/KEKs, signing keys, HMAC keys, or KEM keys without disrupting the system.
- Manage cutover across multi-node/tenant/region clusters, handling caches, retries, aliases, and rollbacks.
- Identify incidents: premature activation, overly broad permissions, missing public-key trust, wrong key-version selection, or disabling/destroying old keys too early.

## 1. What is key activation?

A key may exist as **cryptographic material** yet not yet exist as a valid option for **applications**. Conditions for "active" to be meaningful usually include:

1. **Valid key:** key material/handle has the right algorithm and size, neither destroyed nor unavailable.
2. **Right purpose:** e.g., signing-only, decryption-only, wrapping-only, MAC-generation-only, or data-encryption-only.
3. **Right consumer identity:** principal/workload holds permission to use the exact key ID and exact operation.
4. **Right time:** within the approved usage window, neither suspended nor marked compromised.
5. **Right business context:** appropriate tenant, environment, record type, approval, and data limits.
6. **Right deployment route:** the application selects that key version for **new operations** and records enough metadata to read it back later.

A key simply being *enabled in KMS* may satisfy only **part** of the list above. For instance, an administrative `EnableKey` API on a provider may put a key into a state usable per service policy, without automatically updating every application, certificate trust store, or the rule "only use this key to sign approved invoices."

### 1.1. Easily confused verbs

| Term | Primary meaning | What must **not** be inferred |
|---|---|---|
| **Generate / Create** | Generate fresh key material or a new key object | The key is already used by all applications |
| **Import** | Bring existing key material into key management | Key provenance, validity, and lifetime are accepted |
| **Register** | Record key ID, owner, purpose, metadata, public key/trust | Runtime already holds permission to use private/symmetric key |
| **Enable** | Permit certain operations per KMS/HSM/provider state | Key is selected for new data or valid for every business purpose |
| **Activate** | Admit key into a **defined usage scope** | All roles have permission or old data now uses the new key |
| **Publish** | Publish public key/certificate or metadata for consumers | Public key is authenticated and trusted by recipients |
| **Select / Route** | Have new workloads pick a key version as current issuing/encrypting key | Every node observes the same version instantaneously |
| **Retire for new use** | Stop creating new ciphertexts, signatures, or MACs with the old key | Old data can no longer be decrypted/verified |
| **Disable / Revoke** | Block permissions or usability via a specific mechanism | All key copies were deleted, or issued plaintext/signatures were recalled |
| **Destroy** | Destroy key material per procedure | Data requiring that key for decryption remains recoverable |

**"Active" must accompany purpose and scope.** A key may be usable to `Decrypt` old records yet **forbidden** to `Encrypt` new data. A public key may stay in a historical signature verification store while the private key is retired from new signing.

## 2. Activate's position in the key lifecycle

A **conceptual** state model (not a mandatory API for every KMS) typically includes:

```mermaid
stateDiagram-v2
    [*] --> PreActive: KeyGen / Import / Register
    PreActive --> Active: Activate after preflight
    Active --> Suspended: Controlled pause
    Suspended --> Active: Re-enable after review
    Active --> Retired: End of cryptoperiod for new use
    Suspended --> Retired: Decision to stop using
    Retired --> Destroyed: Retention ended / migration complete
    PreActive --> Destroyed: Discard key never put into use
    Active --> Compromised: Exposure confirmed or suspected
    Suspended --> Compromised: Incident detected
    Retired --> Compromised: Historical key leak detected
    Compromised --> Destroyed: Migration and revocation complete
    Destroyed --> [*]
```

The diagram provides no **Compromised → Active** path as a routine recovery action. Once key material is exposed, confidentiality cannot be regained by flipping an `enabled` flag back on. You must create a replacement key, assess affected data/signatures, and revoke trust/permissions per risk level.

### 2.1. Pre-active state

The key has been generated or imported yet is **not permitted to produce new cryptographic outputs in production**. This is the preparation stage:

- Verify algorithm, key size/curve, exportability, and policy.
- Register key ID/version, owner, tenant, environment, and key purpose.
- Verify public key/certificate and backups/recovery when required.
- Configure IAM/grants, tracing/auditing, metadata format, and rotation workflow.
- Test with authorized test data before bringing into business flows.

**Pre-active does not mean key material is missing or invalid**. It may already be securely protected in an HSM while lacking runtime authorization for its final purpose.

### 2.2. Active state

The key is **approved for one or more specific operations**. For example: a DEK encrypting new objects, a signing private key signing JWTs, or an HMAC key tagging webhooks. **Multiple active keys can coexist** across different scopes: per tenant, per signer, per region, per algorithm, or during rotation overlap windows.

An active key must never bypass checks for **IAM, authorization, quotas, algorithms, and metadata**. Active state is only one condition in deciding whether to execute an operation.

### 2.3. Retired, suspended, and compromised

- **Retired:** no longer used to create new cryptographic outputs; may still be needed to open old ciphertexts or verify historical signatures per policy.
- **Suspended/disabled:** temporarily halts some or all operations. Verify whether the provider allows **Decrypt** when a key is disabled; many KMS platforms block both decrypt and encrypt when disabled.
- **Compromised:** evidence or serious suspicion that key material/usability/trust was violated; decisions to withdraw trust and replace the key must follow incident response.

**Warning:** exact state names and operations differ across KMS, HSM, PKI, applications, and lifecycle standards. Do not treat a self-written state table as proof that the real cloud system enforces it that exact way.

## 3. Cryptoperiod: active time is not the same as old-data read lifetime

**Cryptoperiod** is the time span during which a key is accepted for a cryptographic purpose/activity. For many systems, there are at least **two distinct intervals**:

1. **Originator-usage period:** when it is permitted to **create** new ciphertexts, signatures, MACs, or cryptographic outputs.
2. **Recipient-usage period:** when it remains permitted to **process/read/verify** previously created data, which can extend longer due to retention.

For example, an old AES key creates data in January, while data must remain readable through year-end:

```text
Key: orders-dek-v7
Created:         2026-01-01
Activate new use:2026-01-02
Stop new use:    2026-02-01
Legacy decrypt:  may be needed until 2026-12-31
Destroy:         only after retention/migration verified
```

Ending the **originator-usage period** does not make old ciphertexts vanish, and should not be equated with destroying the DEK. Conversely, a retired key must not slip back into new encryption merely because the library still lets the API be called.

### 3.1. Effective date and provider state

An `activateAt` field in a database carries security meaning only if **every key usage path** enforces that check. If an app sets `activateAt=09:00 UTC` while the KMS key is already enabled, an authorized workload can call KMS directly before 09:00 unless system policy blocks it.

Likewise, if servers run across multiple regions with caches, a flag in a config table does not ensure all writers switch keys on the exact same millisecond. Controlled routing, version validation, and handling of asynchronous state are required.

### 3.2. Scope and purpose of active

| Key | What "activated" can mean | Still requires separate checks |
|---|---|---|
| **AES DEK** | Used to `Encrypt` new records | Nonce, AAD, key ID, tenant/object scope, encryption budget |
| **KMS KEK** | Used to wrap/unwrap DEKs per policy | IAM, key material availability, quotas, DEK lifecycle |
| **Private signing key** | Permitted to `Sign` approved content | Approval, canonical bytes, public key trust, key usage |
| **HMAC key** | Permitted to create new tags/MACs | Right partner, purpose, replay controls, verifier key version |
| **Private KEM key** | Permitted for decapsulation per protocol | Public-key authenticity, key agreement context, authorization |
| **TLS certificate/private key** | Used by endpoint to authenticate new handshakes | Valid certificate, server name, KU/EKU, trust store, TLS config |

## 4. Five condition layers for a key to be genuinely Active

Never treat a `status: ACTIVE` flag as the entire policy. A key-usage decision can be modeled as:

\[
\mathrm{AllowUse} =
\mathrm{ValidMaterial}
\land \mathrm{ActiveForPurpose}
\land \mathrm{AuthorizedPrincipal}
\land \mathrm{AuthorizedContext}
\land \mathrm{WithinCryptoperiod}.
\]

Additional conditions like quotas, dual approval, allowed algorithms, and attestation results can be attached to specific policies.

### 4.1. Key material and algorithm layer

- Key spec/size/curve matches algorithm: AES-GCM cannot use an RSA private key as an AES DEK; Ed25519 is a signing key, not a KEM key.
- Proper RNG/key-material generation source; for imported keys, verify format, provenance, and expiry.
- KMS/HSM key object is ready, not pending deletion, unavailable, or awaiting imported material.
- **Non-exportable** property if required, with appropriate backup/recovery capability.

### 4.2. IAM and key policy layer

Only approved principals/workloads may call the right operation on a specific key ID. For example, `invoice-signer` may Sign, not Decrypt or edit key policy. Never give a runtime role key-deletion rights merely because it must sign data.

**Non-exportable keys** reduce the risk of copying private keys, yet if an attacker compromises a workload holding `Sign` or `Decrypt` rights, they can still abuse the operation.

### 4.3. Business authorization layer

KMS normally does not know whether an invoice was approved, which records a tenant may access, or whether a payment instruction is legitimate. Signing/encryption/decryption services must check **permissions on the exact object and content** before calling KMS or using a key.

### 4.4. Application routing/version layer

Applications must select the **active key version** for new operations. This can be a registry entry, alias, deployment config, or routing service; it needs controlled updates, stale-config protection, and saving **key ID/version on each ciphertext/signature**.

### 4.5. Time, quota, and monitoring layer

Operations must fall within the cryptoperiod, stay under algorithm operation/volume limits, and emit audit events. An active AES-GCM key may still have to stop encrypting if its **nonce budget** or block count hits policy thresholds.

## 5. Preflight before Activate: what must be proven?

Before opening permissions for a key, operators should have **activation readiness evidence** covering:

| Group | Verification questions | Example evidence |
|---|---|---|
| **Key identity** | Are key ID/version, owner, tenant, environment, and purpose clear? | Key registry record/approval |
| **Specification** | Are algorithm, mode, key spec, and exportability right? | KMS/HSM metadata and API checks |
| **Generation source** | Did KeyGen/import follow RNG/provenance and policy? | Provider attestation or procedure log |
| **Permissions** | Who can Sign/Encrypt/Decrypt/GenerateMac? Who can edit grants? | IAM review, least-privilege policy |
| **Application readiness** | Do services read the exact key ID/version and produce valid record formats? | Integration tests in permitted env |
| **Data protection** | Are nonce/AAD/tag, wrapped DEK, and metadata persisted completely? | Round-trip tests, negative tests |
| **Trust distribution** | Have public keys/certificates/JWKS been published via a trusted source? | Chain/fingerprint checks, consumer readiness |
| **Recovery** | If the key is disabled/lost, can old data still be read? | Restore test per procedure |
| **Monitoring** | Are audits, metrics, quotas, alerts, and playbooks active? | Dashboards/event tests |
| **Approval** | Who approved activation, and is separation of duties enforced? | Approval ID, change ticket |

An organization does not necessarily need manual paperwork for every short-lived DEK: much evidence can be **automated** in KMS, policy-as-code, and CI/CD. Yet automation's value lies in actually running checks, not automatically stamping `ACTIVE` while skipping conditions.

### 5.1. Testing before opening production paths

Useful tests:

- **Round-trip:** encrypt with new key, decrypt with new key; never mix up key IDs.
- **Negative tests:** wrong key, wrong tag, wrong AAD, wrong tenant permissions, wrong algorithm must fail.
- **Legacy decrypt/verify:** old records/signatures still process with the right key/version when needed.
- **Permission denial:** unauthorized principals cannot successfully call Sign/Decrypt.
- **Rollback/cutover:** can shift new-usage routing back to an approved key if allowed, without breaking data created during transition.
- **Failure modes:** KMS unavailable, stale key caches, IAM propagation delays, or un-replicated regions must have defined behavior.

## 6. Activate in KMS/HSM: technical state and business state

In many KMS platforms, key objects have provider states like enabled/disabled, pending import, pending deletion, unavailable, or equivalent. Each state impacts APIs differently, and there is no mandatory universal state catalog across all products.

**Technical state** answers: does KMS/HSM currently accept requests to use key material for this operation?

**Business state** answers: does the system **authorize** using that key to create new data/signatures for this purpose/tenant/environment?

The two states must be **semantically aligned**, yet are not identical. For example:

```text
KMS key object: Enabled
Application registry:
  keyId: "orders/dek/v12"
  lifecycle: PRE_ACTIVE
  allowedForNewEncryption: false
  allowedForLegacyDecryption: false

=> Key is ready in KMS but not yet approved for application use.
```

**Security warning:** if the KMS key is Enabled and a principal holds `Encrypt`, merely setting `allowedForNewEncryption=false` inside one application does not stop that principal from calling KMS via another path. When enforcement is required, adjust **IAM/key policies, network/API access paths, and key usability** accordingly.

### 6.1. HSM key handles, attributes, and activation

An HSM may enforce object attributes such as `sign`, `decrypt`, `derive`, and `extractable` depending on the interface/device. Importing or generating a key in a slot does not mean it can perform every operation. Non-exportable traits, algorithmic purposes, and role permissions can be fixed at key creation time.

An `ACTIVE` update in an application database **cannot override** immutable attributes bound by the HSM onto the key object. If purpose, algorithm, or export policy was wrong at creation, you normally need to **create a new key** with proper attributes rather than forcing "activation" by bypassing security controls.

### 6.2. Imported key material

An **imported** key may depend on imported material expiration, origin validation, and provider backup rules. Never activate when key material is unavailable, has the wrong algorithm, or is nearing expiration without a recovery plan. If imported material expires, the key object may remain visible in the registry while cryptographic operations fail.

### 6.3. Enable does not replace key selection

For instance, enabling a new KEK in KMS **does not automatically make** applications wrap DEKs with that KEK. You must **switch key ID/alias routing**, update encryption service policies, and save key metadata. If applications keep calling the old explicit key ID, enabling the new key has no effect.

Similarly, if a provider supports **automatic rotation of key material** under one logical key ID, behavior can differ from **manual migration to a new key ID**. Understand the actual contract before designing activation/cutover policies.

## 7. Activating DEKs and KEKs in envelope encryption

In **envelope encryption**:

- **DEK (data-encryption key)** encrypts actual data using an algorithm like AES-GCM.
- **KEK (key-encryption key)** protects DEKs via wrap/unwrap or a KMS data-key mechanism.

Activating a new DEK for **Encrypt** and activating a new KEK for **Wrap** are **two distinct operations**.

```mermaid
flowchart TD
    APPROVE["Preflight and approval"] --> ROUTE["Select active DEK / KEK version"]
    ROUTE --> DEK["New DEK for Encrypt"]
    ROUTE --> KEK["KEK in KMS/HSM to Wrap DEK"]
    P["Plaintext"] --> ENC["AES-GCM Encrypt"]
    DEK --> ENC
    N["Unique nonce under DEK"] --> ENC
    A["Canonical AAD"] --> ENC
    ENC --> C["Ciphertext + tag"]
    KEK --> WRAP["Wrap DEK"]
    DEK --> WRAP
    WRAP --> W["Wrapped DEK"]
    W --> STORE["EncryptedRecord + key IDs/versions"]
    C --> STORE
    N --> STORE
    A --> STORE
```

### 7.1. Activating a DEK: non-repeating nonce condition

For AES-GCM, activating a new DEK must come with a strategy assigning a **compliant fresh nonce per encryption under the same DEK**. A CSPRNG-generated DEK where nodes reuse a fixed nonce is still broken. Control encryption counts, total writers sharing a DEK, retries, snapshots, and key lifetime.

If each object has its **own DEK**, nonce scope is per DEK; if an entire bucket shares one DEK, the budget belongs to **total encryptions across all nodes**, not each node individually.

### 7.2. Activating a new KEK does not automatically re-encrypt data

Once a new KEK is active, new DEKs can be wrapped under the new KEK. However, old DEKs already wrapped under the old KEK **do not change automatically**, and data ciphertexts remain encrypted with their original DEKs. **Rewrapping a DEK** changes only the key-protection layer; **re-encrypting data** with a new DEK changes data ciphertexts and nonces/tags.

| Action | What changes? | What stays unchanged? |
|---|---|---|
| Activate KEK v2 for new wraps | Newly wrapped DEKs use KEK v2 | Ciphertexts already encrypted with old DEKs |
| Rewrap DEK from KEK v1 to v2 | Wrapped DEK + KEK metadata | Plaintext DEK and data ciphertext may stay unchanged |
| Rotate DEK and re-encrypt data | DEK, data ciphertext, nonce, tag, key metadata | Business data retains its value after verification |
| Only switch current key alias | Routing of **new requests** | Old records do not automatically change key material |

### 7.3. Encryption and decryption may require different policies

An app may use **DEK v2 for new Encrypt**, while still needing **DEK v1 for old Decrypt**. Do not disable v1 at the KMS layer if doing so breaks all decrypt/unwrap calls for old data without an alternative path.

**Stopping new usage** and **revoking old decryption ability** must be two decisions with distinct operational impacts. If a key is compromised, faster disablement and data migration may take priority, accepting downtime per incident response.

## 8. Activating a private signing key: Sign differs from Verify

A **private signing key** creates digital signatures, while its corresponding public key lets recipients verify signatures. When activating a new signing key, clarify **both sides**:

1. **Signer readiness:** private key is permitted to sign the right message types, right algorithm, through approved workflows.
2. **Verifier readiness:** verifiers have the **trusted public key/certificate**, right key ID, algorithm allowlist, and trust rules.

If the signer switches to the new key before verifiers update, issued signatures may be mathematically valid yet **rejected by clients** because the new key is not yet trusted. Conversely, publishing the public key early can serve preparation before granting runtime Sign rights.

### 8.1. Signing key activation flow

```mermaid
sequenceDiagram
    participant SEC as Security / key admin
    participant KMS as KMS/HSM
    participant REG as Trust registry / JWKS
    participant APP as Signing service
    participant VER as Verifier
    SEC->>KMS: Create private/public key, check policy
    SEC->>REG: Publish public key v2 via trusted source
    REG-->>VER: Verifier fetches public key v2
    VER-->>SEC: Report readiness to verify v2
    SEC->>APP: Activate v2 for new signatures
    APP->>KMS: Sign with key ID v2 and valid identity
    KMS-->>APP: Signature v2
    APP-->>VER: Message + signature + key ID v2
    VER->>VER: Verify signature + issuer/purpose/expiry
    Note over APP,VER: Key v1 stops new signing per policy; may still verify history
```

This workflow is an **organizational option**: not all verifiers always acknowledge readiness; sometimes overlap periods, JWKS cache TTLs, certificate rollouts, or negotiation protocols are used. What to avoid is not knowing who still relies on the old public key and which applications do not yet trust the new public key.

### 8.2. Activating JWT keys

For JWTs issued by an issuer:

- The new signer must use an **explicit `kid`**, an accepted algorithm, and a private key with the right purpose.
- JWKS/registry must publish the new public key through a **trusted configured source**; never fetch arbitrary public key URLs from client-sent token headers.
- Verifiers must enforce **`iss`, `aud`, `exp`, `nbf`, token type, algorithm, key ID**, and resource authorization.
- In normal rotation, the old public key can stay published until old tokens expire and acceptable skew/cache delays pass.
- When an old private key is compromised, a **normal grace period may be unsafe**: evaluate withdrawing trust from the old key and revoking issued tokens/sessions.

A valid signature only proves cryptographic association with the corresponding private key; it **does not prove the token is authorized to call any API**.

### 8.3. Certificates, TLS, and document signing

For a TLS server certificate, activation involves **private key + certificate chain**, hostname/SAN, KU/EKU, certificate validity, and endpoint config. Simply enabling a private key in an HSM **is not enough** if the certificate is missing, invalid for server authentication, or clients lack the trust anchor.

For signed documents needing long-term verification, **stopping new signing with the old private key** does not mean deleting the old public key/certificate; historical verification may need trusted timestamps and certificate status evidence at signing time. A signer-asserted `signedAt` field **is not itself a trusted timestamp**.

## 9. Activating HMAC keys and authentication secrets

**HMAC** is a symmetric-key MAC for message authentication, not a digital signature verifiable with a public key. When activating an HMAC key for webhooks or service communication:

1. Identify **partner/workload**, purpose, message format, HMAC algorithm, tag length, and key version.
2. Distribute the secret key via a protected channel or use KMS/HSM `GenerateMac`/`VerifyMac` APIs when supported.
3. Ensure the **verifier** knows how to locate the exact key version before the sender begins generating new MACs.
4. Activate the new key for **tag creation**, while accepting the old key for verification during an approved window if needed.
5. Once the transition window ends, stop trusting tags using the old key; if the key is compromised, follow emergency procedures instead of waiting out TTL.

```text
Webhook v1:
  sender active MAC key: mac-v7
  receiver verifies:    mac-v7

Prepare v2:
  sender still uses:     mac-v7
  receiver accepts:     mac-v7, mac-v8

Cutover:
  sender uses:           mac-v8
  receiver accepts:     mac-v7, mac-v8  // only during grace period

Retire:
  sender uses:           mac-v8
  receiver accepts:     mac-v8
```

**Never share one HMAC key across all tenants/partners** just to simplify activation. Someone compromising one partner's key must not be able to forge valid tags for other partners. Activated keys must bind to **recipient, purpose, environment**, and usage limits.

**HMAC does not inherently prevent replay.** A valid message and tag can be replayed intact; check timestamp, message ID, TTL, replay window, or idempotency state per protocol.

### 9.1. Do peppers and passwords need key activation?

A **password salt** is normally a public value stored with the verifier, **not a secret key requiring activation in KMS**. If a system uses a **pepper** as an extra secret in password hashing, activating a new pepper version may follow secrets-manager or KMS/HSM **read/availability/rotation** policies.

Pepper rotation must include a plan to **verify old credentials and migrate**; merely enabling a new secret in a vault without updating verification flows can break logins. For password verifiers, stored salt/algorithm/cost must be preserved accurately throughout verification.

## 10. Activating KEM and key agreement keys

In a **KEM (Key Encapsulation Mechanism)**, the sender uses the recipient's public key to generate an **encapsulation ciphertext and shared secret**; the recipient uses the matching private key to **decapsulate**. Activating a KEM recipient key has at least two distinct conditions:

- **Recipient public key is published with verified identity**, explicit algorithm, parameter set, and key ID.
- **Recipient private key is ready to Decapsulate**, protected and granted only to workloads authorized to open data.

If a sender fetches an attacker's public key by mistake, the KEM can still execute algorithmically while data is protected for the **wrong recipient**. Hence public-key authentication is a core prerequisite before enabling new encapsulation paths.

### 10.1. Static keys and ephemeral keys

- **Static recipient KEM keys** may serve long-term stored data: keep the private key or migration capability to open old encapsulations.
- **Ephemeral keys** used for a single handshake session are short-lived and destroyed when no longer needed, per forward secrecy requirements.

Do not activate a multi-year static KEM key and assume the protocol provides forward secrecy. If the recipient private key leaks later and an attacker recorded past encapsulations, historical data can be impacted.

### 10.2. Algorithm and policy support

**X25519/DHKEM, ML-KEM**, or hybrid schemes have differing support across libraries, KMS/HSMs, and protocols. Never call `EnableKey` on an arbitrary key object and assume every `Decapsulate` API implements ML-KEM FIPS 203. Verify parameter sets, wire format, KDF/context, chosen-ciphertext protection, side-channel controls, and metadata.

## 11. Scheduled activation and distributed clusters

A cloud service typically runs across **multiple nodes, regions, and application versions**. Therefore, key activation is a **distributed event**, not an operation confined to a single database.

### 11.1. Prepare → Publish → Cutover → Observe phases

```mermaid
flowchart LR
    PRE["Prepare: KeyGen, policy, format, tests"] --> PUB["Publish: key metadata and trust"]
    PUB --> READY{"Verifiers/writers ready?"}
    READY -->|"No"| HOLD["Keep new key in pre-active"]
    HOLD --> READY
    READY -->|"Yes"| CUT["Cutover: select new key for new operations"]
    CUT --> OBS["Observe: audit, metrics, decrypt/verify errors"]
    OBS --> RET["Retire old key from new operations"]
    RET --> MIG["Migrate legacy / retention"]
    MIG --> END["Destroy when eligible"]
```

**Prepare:** new key exists, policies and record format verified; no new production traffic uses the key yet.

**Publish:** consumers needing to verify/decrypt receive metadata/keys/certificates they are authorized to hold. For symmetric keys, do not "publish raw DEKs" like public keys; only expose key IDs and necessary configs to authorized principals.

**Cutover:** the system selects the new key for **new operations** per policy; the old key stops being selected for that purpose.

**Observe:** monitor encryption/decryption error rates, signature verification, KMS latency, key ID metadata, and differences across nodes. Only retire the old key for its purpose when conditions are met.

### 11.2. Aliases are routing tools, not ciphertexts

An alias like `orders/current` can point to the current key version for **new Encrypt**. After cutover:

```text
Before:
  alias orders/current -> key-v12
  New writes            -> key-v12

After:
  alias orders/current -> key-v13
  New writes            -> key-v13

Old record:
  keyId                  = key-v12
  ciphertext             = data previously encrypted with key-v12

Reading old records must select key-v12 or a provider-supported decrypt path.
Never rewrite old metadata to key-v13 unless the data was actually migrated.
```

Alias updates can exhibit **propagation latency**, caching, and provider-specific semantics. Do not use a dynamic alias as proof that all writers switched keys simultaneously; track **actual key IDs in outputs**.

### 11.3. Clocks, TTLs, and activationAt

If scheduling an activation timestamp, use a consistent time source, avoid relying on client device clocks, and control **clock skew**. However, even when all nodes use UTC, caches and IAM propagation prevent instantaneous cluster-wide switchovers.

A safer workflow can rely on an **epoch/version published by a coordinating source**, requiring writers to produce data only with the approved version's key ID rather than each node comparing local clocks to swap keys. Handle in-flight requests, retries, and controlled rollbacks.

### 11.4. Versioning and compare-and-swap

When two operators or pipelines activate keys concurrently, **compare-and-swap (CAS)** or optimistic locking detects competing updates:

```text
registry["orders/current"] = { keyId: "v12", epoch: 41 }

Activate v13:
  require epoch == 41
  require v13 preflightPassed == true
  update atomically to { keyId: "v13", epoch: 42 }

If another admin already incremented epoch, the operation must re-read and re-evaluate,
never silently overwriting a newer key selection.
```

**CAS only guarantees consistency at the write store**, not that all caches have refreshed. Measure client rollout progress as well.

## 12. Activation permissions and separation of duties

Never let one runtime workload create a key, mark it active, open full IAM, and delete the old key without justification and special controls.

| Role | Appropriate permissions | Permissions that should not be granted by default |
|---|---|---|
| **Key custodian / key admin** | Create/import, configure key objects, and manage lifecycle per approval | Sign arbitrary vouchers or read all customer data |
| **Security approver** | Approve policies, algorithms, environments, and cutover | Directly use raw keys or decrypt business data |
| **Activation operator / pipeline** | Shift routing/state per change ticket and approved version | Export private keys, grant self admin rights, unilaterally destroy keys |
| **Encryption workload** | Encrypt/GenerateDataKey/Wrap for permitted key IDs | UpdatePolicy, ScheduleDeletion, Decrypt all data outside scope |
| **Decryption workload** | Decrypt/Unwrap after object authorization | Self-select new keys to encrypt for all tenants |
| **Signing workload** | Sign per purpose and approval | Export private key, edit public-key trust registry |
| **Security auditor** | Read audits, metadata, approvals, and policy events | Arbitrarily invoke Sign/Decrypt or swap keys |

**Least privilege** applies to both **operations** and **key IDs**. A role holding `kms:Encrypt` on all keys could accidentally use a dev key for production data, or vice versa. Binding keys to owner, tenant, region, environment, and purpose reduces this risk.

### 12.1. Dual control and break-glass

For high-impact keys (e.g., legal document signing keys or service root keys), require **two approvers** before activation or trust changes. For severe incident response, **break-glass** procedures must be pre-defined: who may intervene, what evidence must be logged, and who reviews afterward.

Never let a break-glass mechanism turn into a permanent unmonitored admin account with static secrets.

### 12.2. IAM and applications must enforce consistently

If the application registry says a key is **PRE_ACTIVE** while KMS IAM lets any workload call `Sign` directly, an attacker can bypass the application flag. Conversely, if KMS disables a key while apps still route requests to it, apps can trigger widespread outages.

The goal is **non-contradictory technical layers**: key objects, IAM, routing, business policy, and auditing must all reflect the same usage decision.

## 13. Runbook for activating a new key version

The runbook below is a **general process template**, needing adjustment for algorithm, KMS/HSM provider, data, and legal requirements.

### Phase A — Preparation

1. Define **key purpose**, owner, environment, objects/tenants, and cryptoperiod.
2. Generate/import key using an approved algorithm; assign an **immutable key ID/version**.
3. Configure least-privilege **KMS/HSM policies and IAM grants**, separating administrative from runtime permissions.
4. Design record format storing **key ID/version, algorithm, nonce/tag, wrapped DEK/AAD**, or signature metadata as appropriate.
5. Verify key availability, recovery tests, and backup/retention where required; never log key material.

### Phase B — Preflight

6. Run round-trip and negative tests with test data in an authorized environment.
7. For signing or KEM keys, publish the public key/certificate via a **trusted channel** and verify verifiers/recipients received it.
8. Check metrics, audits, alerts, KMS error paths, key caches, failover, and rollback plans.
9. Complete approvals; persist approval ID, timestamp, and policy version to be applied.

### Phase C — Controlled activation

10. Open only the exact **technical capabilities** needed in KMS/HSM per approved policy.
11. Switch the **active key pointer/epoch** or new route via a controlled operation; avoid competing overwrites.
12. Run a canary by tenant/traffic if supported; observe actual key IDs of newly created records/signatures.
13. Ensure **all new requests** use the right key, while still handling old data via old versions as needed.

### Phase D — Verification and closure

14. Check Encrypt/Decrypt, Sign/Verify, MAC verify, or Decaps errors and KMS latency/quotas.
15. Once stable, retire the old key from **new use**; do not disable/delete if legacy decrypt/verify is needed.
16. Migrate legacy data or verify retention per plan.
17. Mark completion and preserve audits; destroy old key material only when no dependencies remain and policy conditions are met.

**Definition of done must be measurable:** not just "Activate API returned success," but "new traffic uses the right key version, all required consumers handle it, old data remains readable/verifiable where needed, and no out-of-scope permissions remain."

## 14. Java 17: simulating controlled PRE_ACTIVE → ACTIVE transition

The following Java example focuses on **activation checks in an application registry**, containing no key material and **not implementing a KMS**. It illustrates:

- Key v13 must be **PRE_ACTIVE** with preflight approval before selection.
- Activation runs against **expected current key + epoch** to prevent concurrent overwrites.
- Key v12 transitions to **RETIRED for new encryption**, while remaining recognizable for old data processing.
- A key in **COMPROMISED** cannot return to ACTIVE via ordinary activation APIs.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

public final class ActivateKeyDemo {
    enum State {
        PRE_ACTIVE, ACTIVE, RETIRED, COMPROMISED, DESTROYED
    }

    record KeyVersion(
            String id,
            State state,
            Instant activateAt,
            Instant stopNewAt,
            boolean readinessApproved) {

        KeyVersion withState(State next) {
            return new KeyVersion(
                    id, next, activateAt, stopNewAt, readinessApproved
            );
        }
    }

    record Snapshot(
            Map<String, KeyVersion> keys,
            String activeForNewEncryption,
            long epoch) {}

    static final class Registry {
        private final AtomicReference<Snapshot> state;
        private final Clock clock;

        Registry(Snapshot initial, Clock clock) {
            state = new AtomicReference<>(initial);
            this.clock = clock;
        }

        // Illustrative; approval authorization must be verified
        // in a separate layer, not merely checking a non-blank approvalId string.
        void activate(
                String candidateId,
                String expectedOldId,
                long expectedEpoch,
                String approvalId) {
            if (approvalId == null || approvalId.isBlank()) {
                throw new IllegalArgumentException("Approval is required");
            }

            while (true) {
                Snapshot before = state.get();
                if (before.epoch() != expectedEpoch
                        || !before.activeForNewEncryption()
                                .equals(expectedOldId)) {
                    throw new IllegalStateException("Stale activation plan");
                }

                KeyVersion candidate =
                        before.keys().get(candidateId);
                KeyVersion previous =
                        before.keys().get(expectedOldId);
                if (candidate == null || previous == null
                        || candidate.state() != State.PRE_ACTIVE
                        || previous.state() != State.ACTIVE
                        || !candidate.readinessApproved()) {
                    throw new IllegalStateException("Preflight failed");
                }

                Instant now = clock.instant();
                if (now.isBefore(candidate.activateAt())
                        || !now.isBefore(candidate.stopNewAt())) {
                    throw new IllegalStateException(
                            "Outside new-use cryptoperiod"
                    );
                }

                Map<String, KeyVersion> updated =
                        new HashMap<>(before.keys());
                updated.put(candidateId,
                        candidate.withState(State.ACTIVE));
                updated.put(expectedOldId,
                        previous.withState(State.RETIRED));

                Snapshot after = new Snapshot(
                        Map.copyOf(updated),
                        candidateId,
                        before.epoch() + 1
                );

                if (state.compareAndSet(before, after)) {
                    // In practice: write immutable audit and emit event
                    // to a trusted registry/stream transactionally.
                    return;
                }
            }
        }

        boolean canEncryptNew(String keyId) {
            Snapshot current = state.get();
            KeyVersion key = current.keys().get(keyId);
            Instant now = clock.instant();
            return key != null
                    && current.activeForNewEncryption().equals(keyId)
                    && key.state() == State.ACTIVE
                    && !now.isBefore(key.activateAt())
                    && now.isBefore(key.stopNewAt());
        }

        boolean isRetiredForNewUse(String keyId) {
            KeyVersion key = state.get().keys().get(keyId);
            return key != null && key.state() == State.RETIRED;
        }
    }

    public static void main(String[] args) {
        Clock fixedClock = Clock.fixed(
                Instant.parse("2026-11-28T09:00:00Z"),
                ZoneOffset.UTC
        );
        KeyVersion v12 = new KeyVersion(
                "orders-dek-v12",
                State.ACTIVE,
                Instant.parse("2026-10-01T00:00:00Z"),
                Instant.parse("2027-01-01T00:00:00Z"),
                true
        );
        KeyVersion v13 = new KeyVersion(
                "orders-dek-v13",
                State.PRE_ACTIVE,
                Instant.parse("2026-11-28T00:00:00Z"),
                Instant.parse("2027-02-01T00:00:00Z"),
                true
        );

        Registry registry = new Registry(
                new Snapshot(
                        Map.of(v12.id(), v12, v13.id(), v13),
                        v12.id(),
                        41
                ),
                fixedClock
        );

        registry.activate(
                v13.id(), v12.id(), 41, "approval-2026-42"
        );
        System.out.println("Encrypt new with v13: " +
                registry.canEncryptNew(v13.id())); // true
        System.out.println("Encrypt new with v12: " +
                registry.canEncryptNew(v12.id())); // false
        System.out.println("v12 retired for new use: " +
                registry.isRetiredForNewUse(v12.id())); // true
    }
}
```

### 14.1. What does this pattern guarantee?

Within a **single process**, `AtomicReference.compareAndSet` transitions the snapshot conditionally from `epoch 41` to `epoch 42`. If the current state already changed, requests with an old epoch are rejected.

In real systems, the registry needs **durable storage, authorization, and proper distributed transactions**; an in-JVM `AtomicReference` does not synchronize across pods/regions and vanishes on restart. Passing `"approval-2026-42"` as a string in the demo is not a secure approval mechanism.

### 14.2. What does this pattern NOT guarantee?

1. No private/symmetric key material, KMS/HSM, or IAM. A caller permitted to call KMS directly can bypass `canEncryptNew()` if the application is the only enforcement layer.
2. Does not model **Decrypt** for old records. Real decryption must read the **record's key ID/version** and verify object permissions, key state, retention, and AAD/tag.
3. No **outbox, transactional audit, event delivery**, or multi-node cache refresh.
4. No safe rollback once v13 has encrypted real records; those records continue needing v13 to decrypt.
5. No handling of **COMPROMISED**, keys requiring trust withdrawal, usage quotas, or key-specific constraints.

**Lesson from the example:** activation is more than mutating a `state` field. It must bind **conditions, expected version, timing, and usage permissions**; then coordinate with KMS and real application paths.

## 15. Pseudocode orchestrating activation with KMS and auditing

A production system may execute a workflow like:

```text
activateKey(activationPlan):
    require caller.identity in approvedActivationOperators
    require verifyApproval(activationPlan.approvalId)
    require activationPlan.environment == "production"
    require activationPlan.candidateKeyId belongsTo configuredService
    require activationPlan.algorithm/purpose match approvedPolicy

    key = kms.describeKey(activationPlan.candidateKeyId)
    require key.materialAvailable
    require key.usage == activationPlan.requiredUsage
    require key.notCompromised
    require approvedRuntimeGrantsAreInPlace(key.id)
    require readbackTestPassed(key.id)
    require auditAndRollbackPlanPresent

    if publicKeyIsNeeded:
        require trustRegistryPublishedAndVerified(key.publicKey)

    // Enable only the exact KMS operations required.
    providerEnableIfRequired(key.id, activationPlan.approvedActions)

    // Switch key pointer using compare-and-swap or transaction.
    result = registry.compareAndSwap(
        expectedEpoch = activationPlan.expectedEpoch,
        newKeyId      = key.id,
        purpose       = activationPlan.purpose
    )

    require result.success
    emitAuditableEvent("KEY_ACTIVATED", key.id, result.newEpoch,
                       activationPlan.approvalId)
    verifyCanaryRequestsAndActualKeyIds()

    // Do not auto-disable old key if legacy decrypt/verify is still needed.
```

This is **conceptual pseudocode**, not a universal API across all providers. Operations like `describeKey`, `enable`, or `grant` differ in features and states across KMS/HSMs.

**Especially important:** switching the key pointer and writing the audit often live in separate systems. When high correctness is needed, use **transactional outbox, append-only audit, event retry/idempotency**, or equivalent mechanisms to avoid selecting a key as active without evidence of who approved it. If KMS enable succeeds yet CAS routing fails, there must be a way to return the system to a **safe and auditable** state instead of ignoring the error.

### 15.1. Minimum metadata format for a key version

```yaml
# This is an illustrative config record, NOT a provider KMS policy.
keyId: "orders/dek/v13"
algorithm: "AES-256-GCM"
purpose: "encrypt-new-orders"
environment: "prod"
owner: "orders-security"
status: "PRE_ACTIVE"
activationAt: "2026-11-28T00:00:00Z"
stopNewUseAt: "2027-02-01T00:00:00Z"
cryptoperiodPolicyVersion: "v4"
providerKeyReference: "<kms-key-handle>"
exportAllowed: false
approvalId: "approval-2026-42"
generation: 42
legacyDecryptPolicy: "retain-until-migrated"
auditRequired: true
```

`providerKeyReference` is only a **handle/key ID**, not a storage location for a plaintext DEK. Metadata must be protected against unauthorized edits, with owner and version; values fixed at key creation must come from/be reconciled against a trusted source rather than blindly trusting a YAML line.

## 16. Case study: rotating order encryption keys across three regions

Suppose `orders-service` runs in three regions, writing 200,000 records/minute. Each record is AES-GCM encrypted with a versioned DEK, protected via a KEK in KMS. Current key is `orders-dek-v12`; goal is to activate `orders-dek-v13`.

### 16.1. Before activation

- Security generates DEK v13 from a secure random source, registering **key ID, purpose, tenant scope, and timeframes**.
- Encryption services already support reading records with compatible **key ID/nonce/tag/AAD/wrapped DEK**.
- All regions can fetch/unwrap DEKs per permissions and recovery plans.
- Verified v13 encrypts/decrypts test records; v12 still decrypts historical records.
- Metrics count Encrypt calls by key ID and detect writers still using v12 for new data.

### 16.2. During cutover

1. Have a small subset of writers or a canary tenant select v13.
2. Monitor **actual ciphertext key IDs**, not just config flags.
3. Gradually raise new-request percentage to v13 once error-free.
4. Apply policy stopping selection of v12 for **new Encrypt** after cutover; do not disable v12 if dependent records remain and provider disablement blocks Decrypt.
5. Continue reading records by their stored key ID regardless of the alias now pointing to v13.

Record example:

```text
Record #A (before cutover):
  keyId = orders-dek-v12
  nonce = N12
  ciphertextWithTag = C12

Record #B (after cutover):
  keyId = orders-dek-v13
  nonce = N13
  ciphertextWithTag = C13

Decrypt #A -> select v12.
Decrypt #B -> select v13.
Never modify #A's keyId to v13 unless #A was re-encrypted.
```

### 16.3. When one region has not updated yet

Suppose the third region still caches the old epoch and keeps encrypting with v12. Operations must have a clear policy:

- **Block new writes** on writers not meeting the required epoch; or
- Allow an **approved overlap window** with monitored auditing and key budget; or
- Controlled routing so only writers holding the new epoch perform new Encrypts.

Never declare "100% migrated to v13" simply because an alias update command returned success. Check counts of new records by key version to verify reality.

### 16.4. When v13 fails after writing real data

If v13 causes high decrypt failure rates, rolling back the **new Encrypt** route to v12 can be a temporary measure **if v12 remains safe and permitted by policy**. However, records **already created with v13** must retain v13 metadata and a v13 decrypt path.

If the cause is **v13 compromise or severe nonce reuse**, do not simply turn v13 back on to lower errors; switch to another safe key, isolate ciphertexts, and handle data per incident response.

## 17. Rollback and cutover are not equivalent to recalling data

**Control-plane rollback:** restoring routing or config so **new** tasks reuse an authorized option.

**Cryptographic data rollback:** changing data already encrypted/signed with a new key to another key requires **re-encrypting, rewrapping, verifying, and updating metadata** per procedure. You cannot reverse an already-created ciphertext by swapping an alias.

### 17.1. Safe rollback conditions

- Rollback target key remains **uncompromised**, within its cryptoperiod/nonce budget.
- Operators are authorized and the action is audited.
- Writers with in-flight requests know the exact key used for their outputs.
- Records created during the error window retain **complete key ID/version** for decrypt/verify.
- Never use rollback to evade migration or hide signs of key compromise.

### 17.2. Example where rollback is forbidden

Private signing key v7 was leaked. Some clients have not yet updated public key v8, so ops wants to turn v7 back on for Sign to avoid errors. That is a dangerous choice: the attacker can also create signatures with v7. **Fix trust distribution and communications**, never revert to a key that lost confidentiality.

### 17.3. Activating and disabling are two different permissions

Someone authorized to **activate** does not necessarily hold permission to **disable/delete**. During incidents, emergency rights may require separate authorization. If one pipeline can change every policy and delete keys, a CI/CD bug can cause widespread data loss.

## 18. When key activation causes a security incident or outage

A failed activation does not merely cause API errors. It can cause the system to **lose decryption capability**, sign with a key clients do not trust, or misuse an overly privileged key.

### 18.1. Incident classification

| Scenario | Symptom | Possible impact |
|---|---|---|
| **Activated wrong key ID / tenant** | New ciphertexts carry another tenant's key ID | Tenant isolation and data access boundaries violated |
| **IAM not yet synchronized** | Spikes of `AccessDenied` from KMS/HSM post-cutover | Encryption, decryption, or signing disrupted |
| **Verifiers do not trust new public key yet** | New JWT/signatures fail Verify | Users cannot log in or partners reject documents |
| **Old key disabled too early** | Old records report invalid/unavailable key on decrypt | Stored data becomes unreadable |
| **Imported key material expired** | KMS key object still visible yet operations fail | Services fail to encrypt/decrypt |
| **Key active past cryptoperiod** | New records produced with retired/expired key | Policy violation, extended exposure window |
| **Compromised key re-enabled** | New signatures/tags/ciphertexts use leaked key | Raises forgery or unauthorized decryption risk |
| **Nonce allocator buggy after activation** | `(key, nonce)` pair repeats under same DEK | Can break AES-GCM confidentiality and integrity |
| **KMS quota or network overloaded** | Latency and error spikes using new key | Outage, retry storms |
| **Wrong metadata/alias** | Old records pointed to new key | Decrypt fails; data may be misprocessed |

### 18.2. Ordered response workflow

```mermaid
flowchart TD
    DETECT["Detect error post-Activate"] --> SCOPE["Identify key ID, purpose, tenant, region, time"]
    SCOPE --> CLASS{"Signs of compromise or crypto misuse?"}
    CLASS -->|"Yes"| CONTAIN["Stop new-use, revoke bad perms, preserve evidence"]
    CLASS -->|"Unclear / ops error"| DIAG["Inspect IAM, KMS state, cache, trust, metadata"]
    CONTAIN --> REPLACE["Prepare safe replacement key, assess ciphertexts/signatures"]
    DIAG --> PLAN["Choose approved fix-forward or rollback"]
    REPLACE --> RESTORE["Re-encrypt/rewrap/update verifiers/trust as needed"]
    PLAN --> RESTORE
    RESTORE --> VALIDATE["Test Encrypt/Decrypt, Sign/Verify, and audits"]
    VALIDATE --> CLOSE["Retire/destroy per policy after dependencies end"]
```

**Step 1 — Contain spread.** Stop selecting the faulty key for new operations if needed, isolate compromised access paths, and pause tasks risking further harm. Do not destroy the key immediately if still needed for decryption/evidence, unless emergency procedures have clear grounds.

**Step 2 — Scope impact.** Collect **key ID/version, actor, operation ID, tenant, timestamp, region, algorithm, activation event, policy, and affected records**. Never print private keys, plaintext DEKs, active tokens, or customer data into tickets/debug logs.

**Step 3 — Separate operational errors from compromise.** A "KMS permission denied" error does not prove the key leaked. Conversely, successful API calls do not prove the key is safe if an unfamiliar actor holds Sign/Decrypt permissions or key material was copied.

**Step 4 — Choose the right remediation.** Fix forward on the new key, roll back routing to a **still-safe old key**, or replace the key on compromise. Already encrypted/signed data must be evaluated against the actual key used, never altering metadata to mask errors.

**Step 5 — Verify recovery.** Check permissions, trust, key budgets, AAD/tags, and old-data readability; watch errors/metrics until stable. Record conclusion, root cause, and runbook improvements.

### 18.3. If activating a key from an untrusted source

For signing/KEM keys, an incident may stem from **publishing a fake or unauthenticated public key**. When an attacker tampers with the trust registry, attacker-generated signatures can Verify against the substituted public key. Restore the registry under control, inspect key update history, and audit accepted documents/tokens.

**Replacing the real issuer's private key does not automatically fix** data previously encrypted/signed to the attacker's key. Activity during the period trust was compromised must be evaluated.

## 19. Audits, metrics, and Activate completion evidence

In key management, a `KEY_ACTIVATED` event must answer **who**, **which key**, **for what purpose**, **when**, **under which approval**, and **whether the result actually took effect**.

### 19.1. Illustrative audit event

```json
{
  "eventType": "KEY_ACTIVATED",
  "service": "orders-service",
  "keyId": "orders-dek-v13",
  "previousKeyId": "orders-dek-v12",
  "purpose": "encrypt-new-orders",
  "environment": "production",
  "actorWorkload": "key-activation-controller",
  "approvalId": "approval-2026-42",
  "previousEpoch": 41,
  "newEpoch": 42,
  "result": "SUCCESS",
  "timestamp": "2026-11-28T09:00:00Z"
}
```

The sample records **metadata only**, never key material. Audits may need binding to trusted identity sources, signatures/hash chains, or append-only stores to detect unauthorized edits/deletions. Log fields must be standardized with retention and read controls per policy.

### 19.2. Metrics to monitor

| Metric / signal | Purpose |
|---|---|
| **Ratio of new operations by key ID** | Know whether writers actually switched keys |
| **KMS/HSM success/error/latency** | Detect permission, quota, and regional issues |
| **Decrypt / unwrap errors** | Detect legacy data dependencies or bad metadata |
| **Verify/JWKS/certificate errors** | Detect untrusted new public keys or bad certificates |
| **Requests using keys past cryptoperiod** | Identify bypass paths/stale caches |
| **IAM/grant/policy and alias changes** | Detect unauthorized tampering or broken workflows |
| **Nonce budget / Encrypt counts per DEK** | Prevent exceeding encryption mode limits |
| **Records still using retired keys** | Decide when old keys can be migrated/destroyed |
| **Key usage by tenant/region/workload** | Identify scope and anomalous traffic |

### 19.3. Do not treat testing one request as sufficient

One successful canary encrypt/decrypt proves **one path works**, not that every pod, tenant, region, IAM role, or peer verifier is compatible. Test across the service's **scope matrix** and observe post-cutover.

If part of traffic fails to switch keys properly, investigate **which writer**, **which path**, **which version**, and **whether the key remains safe to use**. Never force-rewrite old ciphertext metadata.

## 20. Key activation anti-patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Setting `enabled=true` and declaring the key active everywhere | Apps, IAM, or trust are not ready | Separate provider state from business/routing state; test end-to-end |
| Generating a key in production and using it immediately without preflight | Missing reliable policies/backups/metadata | Pre-active stage, tests, approval before cutover |
| Granting a runtime role permission to create, activate, delete, and export all keys | Compromising one identity impacts everything | Least privilege and separation of duties |
| Writing raw DEKs or private keys into configs/logs for fast rollout | Key material copied, hard to revoke | KMS/HSM/secret stores and use key handles whenever possible |
| Swapping aliases without checking actual key IDs in ciphertexts | Stale-cache writers keep using the old key | Audit key ID per operation and monitor rollout |
| Changing key ID on old records without re-encrypting | Decrypts with wrong key, risk of data loss | Keep key ID intact or migrate with verification |
| Disabling old key right after cutover | Cannot decrypt/unwrap stored data | Separate new-use retirement from legacy-use retention |
| Keeping old keys open forever for Encrypt/Sign "to be safe" | Exceeds cryptoperiod, widens blast radius | Set overlap deadlines and retirement policy |
| Activating signing key before verifiers update public keys | Valid signatures/tokens get rejected | Publish trust first, verify readiness, then cut over |
| Trusting client-sent `kid` or JWKS URL to pick keys | Attacker can redirect trust | Trusted issuer/key registry and algorithm allowlist |
| Activating one shared DEK indefinitely with random AES-GCM nonces | Exceeds key budget or increases reuse probability | Track invocation count, partition DEKs, rotate |
| Rotating KEK and thinking DEKs/ciphertexts re-encrypt automatically | Old data has not changed keys or remediated risks | Distinguish rewrap from re-encrypt |
| Letting clients supply `activateAt` as authorization basis | Can bypass time controls, clock skew | Authoritative server-side policy, audit, and controlled epoch |
| Rolling back to a compromised private key | Attacker can still sign/decrypt | Create replacement key, update trust, and run incident response |
| Treating "non-exportable" as unabusable | Actors with Sign/Decrypt rights can still misuse it | Control IAM, business rules, and auditing |
| Destroying retired keys solely because new-ciphertext end date passed | Loses historical read/verification ability | Inventory retention and test migration before destruction |
| Not storing algorithm/version/nonce/tag/kid | Cannot handle key rotation or historical decryption | Format ciphertexts/signatures with full metadata |
| Not testing activation concurrency | Two pipelines overwrite key versions/epochs | CAS/transactions and idempotency controls |

## 21. Before, during, and after Activate checklist

**Before Activate**

- [ ] Exact **key ID/version, owner, purpose, algorithm, environment, and tenant scope**.
- [ ] Valid key material with proper provenance; provider key available, not pending deletion/compromised.
- [ ] Reviewed IAM/grants, key policies, HSM attributes, and **least privilege**.
- [ ] Defined **originator-use** and **recipient-use cryptoperiods** and retention periods.
- [ ] Record format/metadata (key ID, nonce, AAD, tag, wrapped DEK, or signature scheme) supports reading back.
- [ ] Tested positive/negative paths: Encrypt/Decrypt, Sign/Verify, MAC Verify, or Decaps per purpose.
- [ ] Public keys/certificates/JWKS published **via a trusted source** if needed by consumers.
- [ ] Appropriate backup/restore/migration, KMS failure paths, and incident response plans.
- [ ] Audits, metrics, alerts, approval ID, and separation of duties in place.

**During Activate**

- [ ] KMS/HSM operations open **only approved permissions/operations**.
- [ ] Routing/aliases/registry transition via **conditional version/epoch**, no blind overwrites.
- [ ] Canary or safe observation workflow; verify **actual key ID** on outputs.
- [ ] In-flight requests handled consistently with the key they selected.
- [ ] Detection for writers/regions still using old configs.
- [ ] Old key is not disabled/destroyed while data still needs decrypt/verify.

**After Activate**

- [ ] New traffic uses the right key/version without exceeding quotas, cryptoperiod, or key budgets.
- [ ] Legacy decrypt/verify functions per exact metadata and policy.
- [ ] Audit events record actor, key ID, purpose, approval, epoch, timestamp, and outcome.
- [ ] Confirmed verifier/partner compatibility if rotating signing/HMAC/KEM keys.
- [ ] Scheduled retire/migrate/destroy milestones for the old key per retention and risk.
- [ ] Emergency plans ready for **compromise, trust failure, KMS outage, or metadata errors**.

## 22. Self-check questions

**1. Is a key generated and Enabled in KMS guaranteed safely activated for production?**  
Not yet. Purpose, principal/IAM, cryptoperiod, business state, routing, metadata, auditing, and old-data handling must still be verified.

**2. What is the most important difference between Activate and Generate key?**  
**Generate** creates key material/objects; **Activate** authorizes an existing key for an **approved purpose and scope**. The two actions can happen far apart in time.

**3. Why not disable the entire old key immediately when the new key starts Encrypting?**  
Because old data may still need the old key for Decrypt/Unwrap; a disabled KMS key may reject Decrypt too. Policies for **stopping new encryption** must be separated from **maintaining legacy decryption**.

**4. Does pointing alias `orders/current` to v13 automatically re-encrypt v12 records under v13?**  
No. Aliases normally affect **new requests**. Old data must keep key ID v12 or undergo controlled migration/re-encryption.

**5. New signing key is active yet JWT verification fails; where could the cause lie?**  
Verifiers have not received the new public key, wrong `kid`/issuer mapping, disallowed algorithm, invalid JWT claims, or invalid certificate/trust. Inspect both signer and verifier.

**6. Can an application registry hold PRE_ACTIVE while the KMS key is Enabled?**  
Technically yes, yet if principals hold permission to call KMS directly they can **bypass** business state. Consistent technical policies are needed to enforce the decision.

**7. Can a newly active DEK use AES-GCM nonce 0 for every record?**  
No. New DEKs must still obey nonce rules and algorithm limits. Repeating `(key, nonce)` breaks confidentiality and authenticity.

**8. If two pipelines simultaneously Activate two new keys, how is it controlled?**  
Use **epoch/version + compare-and-swap or transactions**, approvals bound to expected state, auditing, and idempotency to prevent competing overwrites.

**9. When a signing private key leaks, should you roll back to it if verifiers do not support the new key yet?**  
No. The attacker can still use exposed key material. Fix key/trust and compatibility paths; never re-enable a compromised key for new signatures.

**10. Why do KMS/HSM non-exportable keys still need Sign/Decrypt permission limits?**  
Because attackers holding API permissions can abuse KMS as a **signing/decryption oracle**, without ever extracting raw private keys or KEKs.

**11. Does ending the ciphertext-creation cryptoperiod mean the key must be destroyed immediately?**  
No. Recipient-use/retention periods may extend longer; destroy only when dependent data/evidence no longer needs the key, after migration and retention rules are met.

**12. What is the most reliable evidence confirming Activate succeeded across a cluster?**  
No single signal suffices. Combine **registry epoch, provider state, IAM, actual output key IDs, Encrypt/Decrypt or Sign/Verify capability, multi-node metrics, and audits**.

**13. In envelope encryption, does Activating KEK v2 change data ciphertexts encrypted with DEK v1?**  
No. KEKs protect DEKs. **Rewrapping DEKs** may alter only wrapped-key metadata; **re-encrypting** with a new DEK changes data ciphertexts.

**14. Why must a KEM or signing public key be published via a trusted source before switching keys?**  
Because senders/verifiers must know the public key belongs to the **right recipient/issuer**. If an attacker swaps the public key, math succeeds yet serves the wrong identity.

## 23. Key takeaway

**Activate key is the control point that moves a generated/imported and fully prepared key into an approved cryptographic usage scope.** It differs from **Generate**, **Enable**, **Publish**, **Route**, **Rotate**, **Retire**, and **Destroy**. A key should only be active for the **right algorithm, right purpose, right principal, right data, and right cryptoperiod**, backed by verifiable IAM/KMS/HSM policies and audits.

In operations, follow **Prepare → Preflight → Publish trust/metadata → Activate/Cutover → Observe → Retire old new-use → Migrate/retain → Destroy when safe**. Separate **creating new data/signatures** from **decrypting/verifying history**; always store key ID/version and required cryptographic metadata. KMS/HSM can hold keys and enforce operations, yet applications must still check **business permissions, timing, scope, and version routing**.

Proper activation lets a key begin delivering data protection value; improper activation can cause data loss, reject valid transactions, or allow forgery. Thus **activation conditions, readiness evidence, controlled rollout, and incident response** must be designed into the key management lifecycle from the start.
