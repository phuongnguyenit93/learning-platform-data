# HSM or KMS

**HSM (Hardware Security Module)** and **KMS (Key Management Service/System)** are both concerned with protecting and using cryptographic keys, but they are **not two mutually exclusive choices**. An HSM focuses on dedicated hardware and a protected cryptographic execution boundary; a KMS focuses on **key lifecycle management, identity/usage permissions, APIs, policies, auditing, and operations**, and a KMS itself can use an HSM underneath.

In an OAuth 2.0/OIDC system, if the **authorization server (AS)** issues JWT access tokens using a private key with RS256/PS256/ES256, that private key is a **particularly sensitive asset**: an attacker who can sign as the AS can mint tokens trusted by multiple resource servers (RS), unless issuer, token type, audience, scope, lifetime, and other authorization checks stop them. Storing private keys in source code, logged environment variables, PEM files across many hosts, or copying them to each RS all increase exposure risk. KMS/HSM helps **reduce the scope of key material exposure**, but **does not automatically prevent an AS from issuing tokens with wrong permissions**.

A common architecture:

```text
       OAuth Client                          Authorization Server (AS)
           |                                           |
           | Authorization Code + PKCE /               | policy validates client,
           | Client Credentials, etc.                  | subject, scope, resource
           +------------------------------------------>|
                                                       |
                                   Allowed signing key + alg selected by AS
                                                       |
                                                       v
                                                 KMS sign API
                                                 IAM + key policy
                                                       |
                                                       v
                                              HSM-backed key operation
                                             private key not given to AS
                                                       |
                                                       v
                                            signature of JWS signing input
                                                       |
                                                       v
                                           AS serializes signed JWT
                                                       |
                              JWT access token for orders-api
                                                       |
                                                       v
    Orders Resource Server <----------------------------+
            |
            +-- Obtain trusted issuer public JWK/JWKS
            +-- Verify JWS signature and algorithm/key type
            +-- Validate iss, aud, typ, exp, nbf, scope
            +-- Enforce tenant/resource authorization
            +-- Check revocation state if architecture requires
            |
            +-- ALLOW only if all checks pass; otherwise DENY
```

**Key point:** The AS can ask KMS/HSM to **sign** without receiving the private key bytes. An RS only needs the public verification key/JWKS, **does not need** permission to call `Sign`, and must never receive the private key. However, a principal granted overly broad `Sign` permission can abuse KMS as a **signing oracle** to sign arbitrary payloads. Therefore, **IAM/key policy, claim policy, and separation of privileged roles** matter just as much as keeping keys inside hardware.

This lesson belongs to the **Key management** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The module examines trust models and the security token lifecycle, JWT/opaque tokens, and access/refresh tokens in authentication, authorization, and OAuth 2.0/OIDC: issuance, validating claims, scope, audience, storage, revocation, and defending against token theft/replay. Here we focus on **when to use an HSM, a KMS, or a combination of both**, the architectural decisions that keep keys serving tokens for their intended purpose, Java/Spring integration, and the required testing and operations.

## 1. Learning objectives

After this lesson, you will be able to:

1. Accurately explain **what an HSM is**, **what a KMS is**, and why a KMS service can be **HSM-backed** without being a customer's dedicated single-tenant HSM.
2. Distinguish **key custody, generation, usage, access control, non-exportability, wrapping, rotation, destruction**, and **audit**.
3. Build a requirements matrix to choose between a **managed KMS, a dedicated HSM, or a hybrid solution** based on threat model, compliance, latency, cost, and operational burden.
4. Design the **AS signs JWT -> trusted JWKS -> RS verifies** path without exposing the private signing key.
5. Distinguish **signing key**, **encryption key**, **HMAC secret**, **JWE decryption key**, **opaque-token digest key**, and **refresh token storage**.
6. Understand **HS256, RS256, PS256, ES256, EdDSA**, verify key type/size and JOSE algorithm policy before using KMS/HSM.
7. Design **IAM/key policies**, service identity, least privilege, and separation of duties to block signing oracles and cross-tenant/key substitution.
8. Plan **JWKS/key rotation**, old-key verification windows, emergency key compromise response, auditing, HA/DR, and multi-region consistency.
9. Integrate signing via a **Java JCA PKCS#11 provider or KMS API**, distinguishing **JWS Signing Input** bytes, DER ECDSA signatures, and JOSE ECDSA signatures.
10. Write tests for issuance, verification, key policy, KMS outages, rollback, grant revocation, security monitoring, and key-lifecycle incidents.

## 2. At what layer does an HSM differ from a KMS?

### 2.1. HSM: a protected cryptographic execution boundary

A **Hardware Security Module** is a dedicated hardware device/service designed to protect keys and perform cryptographic operations inside a boundary with appropriate tamper-resistance mechanisms, such as:

- Generating keypairs/secret keys using the module's entropy source/cryptographic provider.
- Storing private keys/symmetric keys according to object policies and usage attributes.
- Signing/verifying, encrypting/decrypting, wrapping/unwrapping, or generating keys per granted capabilities.
- Restricting private key export when created with **non-exportable/sensitive** attributes per policy/hardware capabilities.
- Providing administrative/audit events, operational role separation, and device-specific backup/replication mechanisms.

**Not every key in an "HSM" is automatically non-exportable.** Key exportability, backup mechanisms, key attributes, firmware, providers, administrative roles, and security certifications are **specific properties that must be verified**. A misconfigured HSM or overly permissive gateway IAM can still be abused.

### 2.2. KMS: lifecycle management layer and key usage API

A **Key Management Service** typically provides:

- Key identifiers, versions, aliases, and metadata (purpose, algorithm, status).
- APIs for `CreateKey`, `Sign`, `Verify`, `Encrypt`, `Decrypt`, `GenerateDataKey`, or equivalent operations **depending on the provider**.
- Policy/IAM to define which workload/role can perform which operations on which key.
- Rotation, disabling, scheduled deletion, auditing/monitoring, and integration with secret/config systems.
- Quotas, availability, failover, networking, compliance controls, and centralized governance.

A KMS may store keys in **provider-operated HSMs**, use software cryptography in certain products/profiles, or combine multiple layers; you must **read the provider's actual assurance/provenance documentation**, rather than assuming from the word "KMS" that keys always reside in an HSM certified to a specific level.

### 2.3. Do not equate product names with cryptographic guarantees

| Attribute | Dedicated HSM | Managed KMS | KMS backed by dedicated HSM |
| --- | --- | --- | --- |
| Primary focus | Protected cryptographic boundary | Key lifecycle/service API/policies | Key management + isolated hardware boundary |
| Device operations | Organization or provider depending on model | Usually managed by provider | Service-dependent, with additional administrative constraints/rights |
| Firmware/hardware control | Can be high, but high operational burden | Typically abstracted away | Depends on deployment contract |
| IAM and service integration | Requires gateway/provider/PKCS#11 client/SDK | API/IAM/audit usually built in | KMS API paired with dedicated HSM infrastructure |
| Non-exportable signing | Configurable if supported | May be supported depending on key type/tier | Depends on key/policy/hardware |
| RSA/EC/EdDSA/PSS | Depends on firmware/provider | Depends on API, region, and key type | Must verify both KMS and HSM path |
| Latency/throughput | Local/network HSM and sessions | Network API + quotas | Network orchestration + HSM capacity |
| Cost/complexity | Hardware, HA, firmware, backups, specialists | Per-API/key fees + IAM/cloud dependencies | Higher depending on isolation/assurance |
| Compliance | Depends on module, version, mode, and certificate | Depends on service/tier/certified conditions | Must verify certification scope |

**There is no universal rule that "HSM is always more secure than KMS" or "KMS always replaces HSM."** These are two axes: the **hardware security boundary** and the **management/service security boundary**. A properly configured HSM-backed managed KMS can meet the needs of most services; organizations with strict requirements for device ownership, custody, or offline signing may need a dedicated HSM.

## 3. Choose a solution from requirements, not from labels

Before deciding to purchase/deploy, ask:

| Question | Why does it affect the choice? |
| --- | --- |
| May the private key ever leave the cryptographic boundary? | Determines non-exportability/custody requirements |
| Who is allowed to call `Sign`? | Signing oracle is part of the threat model |
| Is **single-tenant/dedicated hardware** mandatory? | Governs assurance and isolation |
| Are `PS256`, `ES256`, Ed25519, or only HMAC required? | Not every provider/tier supports all algorithms |
| Are specific FIPS/certifications required? | Must check exact module/version/mode/approved operations |
| What are peak issuance TPS and latency budget? | Remote signing incurs quota/network costs |
| How many regions/issuers/tenants exist? | Key replication/HA/namespace and JWKS propagation |
| Are BYOK/HYOK/external key controls needed? | Key import/origin/administration trade-offs |
| What failover/DR time must be met? | HSM cluster/backups vs managed KMS redundancy |
| On compromise, how fast can all verifiers stop trusting the key? | Emergency distrust matters more than just rotating the signer |
| Does the team have HSM/PKCS#11 operational skills? | Firmware, HA, PKCS#11 sessions, key recovery |
| What are operational cost/availability targets? | Managed services and appliances have different cost models |

### 3.1. Architecture selection examples

**Case A — Mid-sized cloud SaaS using PS256 JWT access tokens.** A managed KMS supporting asymmetric `Sign`, per-AS-workload IAM, key non-exportability, auditing, and suitable regions/availability is typically a **sensible starting choice**; RS only receives public JWKs. If the KMS service is HSM-backed, you do not need to self-manage a physical HSM solely because tokens are signed with RSA.

**Case B — Environment requiring dedicated hardware, independent custody, and control over the physical/administrative domain.** A dedicated HSM cluster with a PKCS#11/JCA provider and dual-control administration may fit, at the cost of designing HA, key backup, PKCS#11 sessions, latency management, firmware upgrades, and disaster recovery.

**Case C — Need centralized key policy/API but a dedicated cryptographic boundary.** A managed KMS with **dedicated/external HSM integration** or a custom security-reviewed key-service layer on top of an HSM can combine both sides. Do not invent a custom signing protocol; use standard providers/SDKs with protected channels, caller authentication, and authorization.

**Case D — Opaque access tokens generated randomly by the AS and stored server-side.** The primary needs may be CSPRNG, secure token storage/indexing, KMS-encrypted persistence, and introspection; an **asymmetric JWT signing HSM is not necessarily required** for that token type. However, database encryption keys, secrets, or client assertions still have their own key-management requirements.

### 3.2. Choices you should not default to

- "Every key must be manually copied as PEMs into containers because KMS adds latency."
- "Only an HSM is needed; IAM or auditing is unnecessary."
- "KMS uses an HSM, so the AS cannot issue tokens with the wrong `scope`."
- "Adding an HSM removes the need for TLS/issuer/audience checks."
- "Use one HSM key across all issuers, tenants, token types, and environments to save cost."
- "If KMS connection drops, fall back to signing with a default secret."

These are symptoms of **missing a threat model, lacking key purpose separation, or lacking an availability/security contract**.

## 4. Threat model of token signing keys

Suppose the AS signs access JWTs with private key K1 and an RS verifies with public K1. Key assets:

1. **Private signing key or HMAC secret**: if exposed, an attacker can forge valid signatures/MACs.
2. **Permission to call `Sign` on KMS/HSM**: if abused, an attacker can obtain valid signatures **even if key material is never exported**.
3. **Trust registry/JWKS/public key mapping**: if tampered with, an RS can be tricked into trusting an attacker's key.
4. **Issuer policy**: issuing tokens with wrong subject/scope/audience still produces valid signatures.
5. **Revocation/token store**: stale or wrong grant state can allow revoked tokens to keep working or be reissued.
6. **Logs, CI, backups, caches**: can leak credentials or retain old keys/tokens too long.

### 4.1. Four distinct compromise modes

| Incident | What does the attacker have? | Impact and priority |
| --- | --- | --- |
| **Private key bytes exposed** | Can sign outside KMS/HSM | Emergency distrust of K1, investigate forged tokens, issue K2 |
| **IAM `Sign` compromised** | Cannot export key, calls signing service | Disable principal/policy, audit signing requests, assess tokens issued in window |
| **JWKS/trust configuration tampered** | Replaces public key trusted by verifiers | Restore trust anchor, revoke forged tokens, invalidate caches |
| **AS business logic altered** | Forces AS to issue wrong scope/aud under real key | Fix authorization gates, halt bad issuance, investigate tokens/permissions |

**HSM/KMS best solves key custody and operation control; it cannot replace the threat model of the entire AS.** If an attacker compromises the AS application at a point after policy approval but before calling `Sign`, they can craft arbitrary signing inputs when signing rights are not constrained by additional policy/app checks.

### 4.2. Critical identity boundaries

```text
Registered OAuth client ≠ AS workload identity
Authenticated end user  ≠ key administrator
Resource server          ≠ token signer
KMS key operator         ≠ application policy authority

Permission "can call Sign" ≠ "is allowed to issue every token"
```

Design role separation, policy change approval, least privilege, and auditing so that no single person or system can easily both modify claims issuance logic and grant themselves `Sign`.

## 5. Cryptographic key lifecycle

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> GENERATED: HSM/KMS trusted key generation
    GENERATED --> PREPUBLISHED: Metadata/public JWKS prepared
    PREPUBLISHED --> ACTIVE: Approved for signing
    ACTIVE --> VERIFY_ONLY: Stop signing new tokens
    VERIFY_ONLY --> RETIRED: Old tokens expire + cache window
    RETIRED --> DESTROYED: Authorized destruction process
    ACTIVE --> COMPROMISED: Suspected/confirmed compromise
    VERIFY_ONLY --> COMPROMISED: Compromise discovered
    COMPROMISED --> QUARANTINED: Disable sign + distrust key
    QUARANTINED --> DESTROYED: Incident-approved action
```

This is a **conceptual state machine**, not a universal set of KMS API state names. Some KMS providers only expose Enabled/Disabled/PendingDeletion and provider-specific key versions. You must map technical states onto this **security lifecycle**.

### 5.1. Key generation

- Use trusted entropy/CSPRNG or **key generation inside the HSM/KMS**.
- Set **key usage = sign/verify** or **encrypt/decrypt** to match the requirement.
- Pin the algorithm and key parameters: RSA modulus, EC named curve, HMAC length.
- Define the scope: issuer, environment, token type, tenant/security domain.
- Establish ownership, IAM, aliases/IDs, and a rotation plan.
- **Do not generate an RSA/EC private key in CI and copy plaintext into KMS** if the goal is a non-exportable hardware-generated key.

### 5.2. Activating signing

Only after:

- Public key/JWK has been published by the issuer via a **trusted JWKS URI** if applicable.
- Verifiers have been updated to **accept the right algorithm/key ID**.
- Only the intended workload is granted minimal `Sign` access.
- AS policy enforces authorization/claim issuance gates.
- Monitoring has key-specific safe identifiers, rate/latency alarms, and reconciliation with issuance audits.

### 5.3. Stop signing while continuing verification

During a planned rotation, the old key can be **disallowed from signing new tokens** while an RS temporarily **still verifies old tokens** during a bounded overlap window. With HSM/KMS, a "disabled" key state may also block the KMS verify API depending on the product, whereas RS verification via cached public keys is an **independent** operation. Distinguish **KMS key operation state** from **RS trust state**.

### 5.4. Retirement, destruction, and backups

Deleting a key is not just deleting an alias; the private key may persist in snapshots, backups, disaster recovery copies, or HSM cluster replication. Policy must define **cryptographic erasure, retention, deletion approval, recovery, and audit** based on provider capabilities. Never promise "immediate and irreversible destruction" if the service actually enforces a waiting period or backup retention.

### 5.5. Compromise follows a separate path

When private key K1 is suspected compromised, **do not wait for the planned overlap window to expire**. You must:

1. Halt K1 signing operations.
2. Block the suspected compromised principal.
3. Stop RS trust in K1 per the incident plan, including JWKS caches.
4. Generate/activate a new key through the trusted process.
5. Audit tokens/refresh tokens/grants/clients and API actions within the exposure window.
6. Verify that all verifiers have stopped accepting K1 before the emergency deadline.

## 6. Token signing: algorithms and key purpose

| JOSE `alg` | Signing key | RS verification key | Management notes |
| --- | --- | --- | --- |
| **`HS256`** | HMAC secret ≥256-bit with sufficient entropy | **Same secret** | Any RS holding the secret can also sign, enlarging blast radius |
| **`HS384`** | HMAC secret ≥384-bit | Same secret | Never use passwords or predictable hashes |
| **`HS512`** | HMAC secret ≥512-bit | Same secret | Do not equate hash output length with entropy |
| **`RS256`** | RSA private key, PKCS#1 v1.5 + SHA-256 | RSA public key | JWA requires RSA modulus ≥2048 bits |
| **`PS256`** | RSA private key, PSS + SHA-256 | RSA public key | PSS parameters per JWA; provider must support them |
| **`ES256`** | EC P-256 private key, ECDSA + SHA-256 | EC P-256 public key | JOSE ECDSA signature encoding differs from common DER |
| **`EdDSA`** | Ed25519/Ed448 private key per profile | Public OKP | KMS/HSM/JOSE support varies by provider |

**JWA minimums are not automatically enterprise policy minimums.** For example, an organization may require RSA-3072 for new signatures to target ~128-bit classical strength; RSA-2048 remains the JWA minimum for RSA JWS but only corresponds to roughly 112-bit classical security in standard reference tables. Never describe a 3072-bit modulus as "3072-bit security."

### 6.1. Why choose asymmetric signing for AS -> multiple RS?

```text
AS holds private signing key in KMS/HSM
  |
  +--> Orders RS has public verification key only
  +--> Payments RS has public verification key only
  +--> Profile RS has public verification key only

Compromise of one RS public verification key:
  does not let attacker produce AS signatures.
```

With HS256, every verifier holding the shared secret **can also compute valid MACs**. Asymmetric signing generally provides cleaner privilege separation when multiple parties verify tokens, though HMAC still has valid use cases within a tight trust boundary.

### 6.2. Token format does not solely dictate HSM usage

- **JWT access token:** needs protection of the signing private key or HMAC secret; managed signing may fit.
- **Opaque access token:** typically a random reference with AS-stored state; needs token store protection, random generation, hashing/lookup keys, and introspection credentials, not necessarily asymmetric JWS signing.
- **Refresh token:** a highly sensitive credential needing secure storage, rotation, and reuse detection, potentially protected by DB encryption keys and server-side digests; an HSM does not replace token family policies.
- **OIDC ID token:** signed by the OP per client registration/profile; the RP verifies solely with the trusted public key.
- **JWE:** requires key management to protect the **decryption key/CEK**, distinct from JWS signing.
- **Client assertion `private_key_jwt`:** the private signing key belongs to the **OAuth client**, and the AS verifies with client-registered public keys; do not substitute the AS JWT signing key for it.

### 6.3. Never share one key across all purposes

```text
Key K_AS_JWS   -> AS JWT access/ID signing (or separate by profile)
Key K_DATA_KEK -> encryption/wrapping for databases
Key K_WEBHOOK  -> webhook HMAC signing
Key K_LOOKUP   -> opaque/refresh token lookup digest HMAC
Key K_CLIENT   -> registered OAuth client assertion signing
Key K_DPOP     -> client proof-of-possession signing
```

**Key separation** reduces cross-protocol confusion risk, limits blast radius, and enables independent rotation by purpose. Even if the same AS signing key signs both ID tokens and access JWTs where provider/profile allows it, RS/RP must still enforce **explicit token typing and audience validation**; prefer separate keys when risk policy requires it.

## 7. What "non-exportable" does and does not mean

An HSM/KMS can allow **signing with a private key without ever exporting key bytes**. That reduces the risk of:

- PEM files committed to repositories.
- Private keys sitting in heap dumps or container memory.
- Ops copying keys via email or support channels.
- Backups of multiple AS nodes containing plaintext secrets.

However, it **does not prevent**:

- A workload with `Sign` permission signing forged payloads/tokens if the application is compromised.
- An administrator **modifying key policy or adding a signer principal**.
- An attacker altering public JWKS/key registry to make RS trust another key.
- The AS signing claims with wrong permissions due to business logic bugs.
- Bearer JWTs being stolen from clients/logs and replayed.
- An RS skipping issuer/audience/scope/expiry/revocation checks.

### 7.1. Non-exportability must be verified per key and path

For each key, ask:

1. **Where was the key generated**: inside the HSM/KMS or imported as plaintext?
2. Is the **key origin** hardware-generated, imported/BYOK, or external/HYOK? Which mode controls export attributes?
3. Do `ExportKey`, `WrapKey`, or backup/restore APIs exist, and which principals are allowed to call them?
4. Can key aliases/metadata be repointed to another key?
5. Do KMS key policies and HSM object attributes restrict extractable/sensitive flags?
6. Is there evidence and auditing to verify those assumptions?

**Do not treat an "HSM-backed" marketing slide as sole proof** of non-exportability, tenant isolation, or compliance.

### 7.2. BYOK, HYOK, and CMEK are not synonymous

- **BYOK (Bring Your Own Key):** the customer brings or imports key material using a provider mechanism; affects key origin/custody.
- **HYOK (Hold Your Own Key):** a term commonly describing key custody outside the provider, though **exact semantics depend on the product and contract**.
- **CMEK (Customer-Managed Encryption Key):** the customer manages policy/lifecycle of keys used by a service's encryption features; does not automatically grant key export or physical HSM ownership.

Do not assume from an acronym alone that it covers **JWT signing keys**, as many CMEK features only support **data-at-rest encryption** and do not provide JOSE `Sign`.

## 8. IAM and key policy: preventing a signing oracle

**Never grant `kms:*` or all PKCS#11 functions to an AS role just because it needs to sign JWTs.** Apply least privilege across principal, key, algorithm, environment, and network/operation controls where supported by the provider.

### 8.1. Permission matrix

| Principal | Permitted key/action | Must NOT have |
| --- | --- | --- |
| **AS JWT signer workload** | `Sign` on approved private key K_AS, audited | `ExportPrivateKey`, `DeleteKey`, IAM changes, signing other keys |
| **RS JWT verifier** | Read issuer public JWKS via trusted endpoint | `Sign` or read private key |
| **AS revocation service** | Read/write grant state per role; does not necessarily sign tokens | HSM/JWT signing key admin unless required |
| **Key custodian/operator** | Create/rotate/disable under approval and audit | Minting tokens with arbitrary business claims |
| **Security reviewer** | Read metadata/audits, approve changes | Unbounded runtime `Sign` credentials |
| **CI/test runner** | Test keys in isolated environments | Production signing permissions |
| **Application developer** | Dev/test key administration per role | Plaintext prod private keys or prod `Sign` |

### 8.2. Conceptual policy template

```yaml
# ILLUSTRATIVE SCHEMA, NOT CLOUD PROVIDER IAM SYNTAX
key_id: as-access-signing-2026-a
environment: production
key_purpose: JWS_SIGNING
algorithm: PS256
min_rsa_modulus_bits: 3072
origin: HSM_MANAGED
exportable: false
authorized_signers:
  - workload://prod/auth-server/issuer-A
authorized_operations:
  - Sign
restricted_token_profile:
  issuer: https://id.example.test
  token_use: access_token
  audience_set: [orders-api, profile-api]
require_audit: true
require_approval_for:
  - DisableKey
  - AddSigner
  - ReplaceAlias
```

**Major caveat:** General-purpose KMS services typically **do not understand JWT claims** like `aud`, `iss`, or `scope`. Fields like `restricted_token_profile` in the example represent **policy enforced by the AS or a dedicated application signing gateway**, not something KMS enforces natively. KMS can restrict algorithm/key/principal, while **business claims validation must be enforced by the AS or a signer service with an explicit trust/authorization boundary**.

### 8.3. Workload identities should be short-lived

Prefer platform workload identity, temporary credentials, or mTLS over hardcoding a static KMS API key in a container image. When deploying:

- Pin workload identity to the exact AS deployment/service account.
- Verify trusted instance/namespace/tenant context.
- Restrict network egress to the key service per policy.
- Audit role changes, key policies, and service account trust bindings.
- Rotate credentials and revoke access immediately upon suspected compromise.

### 8.4. Separation of duties and dual control

In high-assurance environments, do not let a single operator create keys, grant `Sign` permissions, alter JWKS, and delete audit logs. Require **dual approval**, separation of duties, and tamper-evident auditing where appropriate. Still, preserve a fast **emergency disable** path when a key is compromised; layered approvals must not render incident response impossible.

## 9. JWKS: public verification keys and trust anchors

For asymmetric JWS, public keys can be published via the issuer's JWKS:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "as-ps256-2026-a",
      "use": "sig",
      "alg": "PS256",
      "n": "BASE64URL_PUBLIC_MODULUS_PLACEHOLDER",
      "e": "AQAB"
    }
  ]
}
```

`n` here is a placeholder, not usable for real verification. An RSA public JWK **must never include private parameters** such as `d`, `p`, `q`, `dp`, `dq`, or `qi`. An RS must:

1. Select the issuer/registration from **trusted configuration**, never from self-asserted URLs inside tokens.
2. Fetch public JWKS over TLS with proper trust and caching policy.
3. Resolve `kid` **within that issuer's key set**; `kid` is only a selector and does not create trust on its own.
4. Pin allowed `alg`, key type/size/curve/`use`/`key_ops` matching the token profile.
5. Verify the JWS signature.
6. Validate `iss`, `aud`, `typ`, `exp`/`nbf`, scope, client/tenant/resource policy, and revocation if needed.

### 9.1. KMS Key ID differs from JOSE `kid`

A KMS resource ID may be an internal URI/ARN/provider name; `kid` is an **issuer-managed** identifier for JOSE headers/JWKS. They can be mapped:

```text
JOSE kid: as-ps256-2026-a
    |
    v (trusted AS key registry)
KMS signing key reference: kms://prod/issuer-A/key-v42
    |
    v
HSM-backed RSA private signing operation
```

Do not place raw internal KMS secrets/credentials in JWT headers. Never allow callers to supply a `kid` that is interpolated directly into a KMS key path/URL without verifying issuer, mapping, and allowed key versions. **The issuer must control the `kid` and algorithm of issued tokens.**

### 9.2. JWKS URL and `jku`

A JWT header may contain `jku`/`x5u`, but an RS **must not arbitrarily fetch URLs sent in an unverified token**, as an attacker could point to an attacker-controlled JWKS or an internal SSRF endpoint. The JWKS URI must be pinned via trusted issuer registration/discovery profiles; restrict redirects, fetches, rates, and caching.

### 9.3. JWKS propagation can lag behind a KMS key switch

Switching KMS signing to K2 immediately does not guarantee every RS has fetched public K2. **Pre-publish** K2 in the trusted JWKS, allow verifiers to refresh, and only then switch signing to K2. When retiring K1, account for token TTL, clock skew, cache TTL, offline verifiers, and third parties.

### 9.4. Public keys are not secret, but integrity is critical

If an attacker can alter an issuer's JWKS, they can **inject their own public key** so RS trusts forged tokens; even though private K1 remains safe in the HSM, the RS trust boundary is broken. Protect the JWKS endpoint, DNS/TLS/configuration, key registry, and change approvals; test deliberate wrong-key injection.

## 10. Where does the KMS Sign operation sit in a JWT?

A compact JWS JWT has three parts:

```text
BASE64URL(protected_header)
    .
BASE64URL(payload)
    .
BASE64URL(signature)
```

The standard **JWS Signing Input** is **precisely**:

```text
ASCII(BASE64URL(UTF8(protected_header)) + "." + BASE64URL(payload))
```

Signing must adhere to the **JWS profile and algorithm**. A KMS may offer API modes such as:

- **Raw message signing:** the provider hashes the message before signing.
- **Digest signing:** the client hashes the message and the service signs the digest under the specified algorithm.
- **Provider/JCA signing:** a `Signature` implementation invoking HSM/KMS underneath.

**Never double-hash or omit hashing when required by the algorithm.** For example, `PS256` is RSA-PSS with SHA-256 and JWA salt/MGF parameters; generic "RSA sign" is not specific enough. Check the exact provider signing algorithm and how the API handles `MessageType=RAW`/`DIGEST` or equivalent options.

### 10.1. Illustrative signing flow

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant P as AS Token Policy
    participant K as KMS/HSM Signer
    participant R as Resource Server
    C->>AS: Request token via approved OAuth grant
    AS->>P: Validate client, grant, scope, audience and state
    P-->>AS: Approved claims + token profile
    AS->>AS: Serialize protected JWS header + claims
    AS->>K: Sign JWS signing input (approved key + algorithm)
    K->>K: Authenticate IAM role, check key policy, sign
    K-->>AS: Signature bytes
    AS->>AS: Encode signature as JOSE and construct JWT
    AS-->>C: JWT access token
    C->>R: Authorization: Bearer JWT
    R->>R: Verify issuer public key, JWS signature and claims
    R-->>C: Policy-based response
```

### 10.2. Key type and algorithm must match

| Token header | KMS/HSM operation | What RS must verify |
| --- | --- | --- |
| `alg=RS256` | RSA PKCS#1 v1.5 SHA-256 signing | RSA public key, RS256 allowlist |
| `alg=PS256` | RSA-PSS SHA-256 with JWA-compliant PSS parameters | RSA public key, PS256 allowlist |
| `alg=ES256` | ECDSA P-256 SHA-256 | EC P-256 public key, JOSE `R\|\|S` signature |
| `alg=EdDSA` | Ed25519/Ed448 per profile | OKP public key + approved curve/algorithm |

**You cannot change the `alg` string in the JWT header while keeping the old signature scheme.** When migrating RS256 -> PS256, verify that KMS supports exact PSS parameters and RS accepts the corresponding algorithm/key.

### 10.3. ECDSA DER vs JOSE signature

Many signing APIs and JCA providers return ECDSA signatures as **ASN.1 DER SEQUENCE(r,s)**, whereas **compact JWS ES256 requires a fixed 64-byte raw `R || S` signature** (32 bytes per component for P-256). ES384 requires 96 bytes, and ES512 (P-521) requires 132 bytes. Use a **JOSE library** to convert DER <-> JOSE accurately; never slice signatures by blindly "taking the last 64 bytes."

An ES256 signature returned by KMS can be **cryptographically valid yet fail verification at RS** if the AS appends raw DER bytes to the compact JWT. That is a **serialization/profile bug**, not a broken HSM.

### 10.4. Key aliases and key versions

If `kid=as-ps256-2026-a` but the application calls a mutable KMS alias `current-signer` that now points to K2, the JWT may carry `kid=K1` with a K2 signature -> RS verification fails. Your design should:

- Select an **immutable key version/reference** synchronized with `kid` and the public JWK.
- Perform **atomic signing configuration updates** during rotation or ensure consistent mappings.
- Prevent stale caches/hot-reloads from producing mismatched signers and headers.
- Test concurrent rotation, multiple AS nodes, and KMS alias updates.

## 11. Java/JCA: signing with a key inside an HSM

In some systems, the HSM provides **PKCS#11** and a **JCA/JCE provider** so Java calls `Signature` using a **private key handle**. The Java `PrivateKey` object is then a handle referencing the key inside the HSM rather than exportable raw key bytes; exact behavior depends on the provider and PKCS#11 object attributes.

### 11.1. JCA provider model

```text
Java Authorization Server
    |
    +-- JCA Signature("RSASSA-PSS", approved provider)
    |
    +-- provider-backed PrivateKey handle
            |
            +-- authenticated PKCS#11 session
                    |
                    +-- HSM key K1 (no raw private key in AS)
```

**Do not build a custom PKCS#11 protocol over sockets.** Use a tested provider/driver, and verify algorithm support, PIN/session handling, concurrency, and key object attributes. When running a network HSM appliance, design retry logic and failure states without falling back to an unprotected local private key file.

### 11.2. Java `Signature` RSA-PSS with explicit parameters

```java
import java.security.PrivateKey;
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;

public final class Ps256JcaSigner {
    private static final PSSParameterSpec PS256_PARAMS =
        new PSSParameterSpec(
            "SHA-256",
            "MGF1",
            MGF1ParameterSpec.SHA256,
            32, // Salt length in bytes for PS256
            1   // Trailer field
        );

    public static byte[] signJwsInput(
        byte[] signingInput,
        PrivateKey providerBackedPrivateKey
    ) throws Exception {
        if (signingInput == null || signingInput.length == 0) {
            throw new IllegalArgumentException("Empty JWS signing input");
        }

        // Production: select an explicitly configured and tested JCA provider.
        Signature signer = Signature.getInstance("RSASSA-PSS");
        signer.setParameter(PS256_PARAMS);
        signer.initSign(providerBackedPrivateKey);
        signer.update(signingInput);
        return signer.sign();
    }
}
```

**Scope limitations:** this is an **illustrative JCA signing snippet**, not a production OAuth token issuer or JWT builder. `signingInput` must be the **exact JWS Signing Input produced by a JOSE library**, the key must be an RSA private key registered for `PS256`, the provider/HSM must genuinely support RSA-PSS SHA-256/MGF1/SALT32, and the key must be authorized for signing. Never construct JWT claims blindly from client requests or let callers specify `kid`/`alg`.

### 11.3. Java public key RSA modulus guard

```java
import java.security.interfaces.RSAPublicKey;

public final class KeyStrengthGuard {
    public static void requireRsa3072(RSAPublicKey publicKey) {
        if (publicKey == null ||
            publicKey.getModulus().bitLength() < 3072) {
            throw new SecurityException("RSA modulus below policy");
        }
    }
}
```

`3072` is an **organizational minimum example**, not a universal JWA minimum; JWA requires at least a 2048-bit RSA modulus for RSA JWS algorithms. Measure modulus bit length on the parsed key, not the string length of a PEM file or Base64 `n` field.

### 11.4. Only the signer may touch the private key handle

If the AS exposes an internal `/sign-anything` endpoint to all microservices, one compromised service can request arbitrary JWS signatures. **Build a key service with a strict boundary**:

- Only the OAuth token issuance component may call it.
- Signing inputs must come from a **path that has verified grants, authentication, and consent**.
- Key reference, algorithm, and issuer are pinned, never dictated by external requests.
- IAM/PKCS#11 roles restrict access to exact permitted key usages.
- Audit caller/workload, token type, and a safe request ID without logging raw access or refresh tokens.

### 11.5. PKCS#11 sessions and PINs

When using a PKCS#11 HSM:

- Session/slot/token selection must remain deterministic across restarts and failovers.
- Never place PINs or authentication credentials in source code, CI configs, command lines, or logs.
- Bound session pooling; never share stateful session objects unsafely across threads.
- Handle `CKR_*` errors per provider/driver guidance, especially around retries and key object invalidation.
- Do not retry signing requests unboundedly when it is unclear whether signing completed; AS issuance requires proper idempotency and transaction semantics.

## 12. Java: remote KMS signing APIs differ from local JCA

Many managed KMS offerings provide an **HTTPS API** rather than a JCA `PrivateKey`. The flow:

1. OAuth AS authenticates the client/grant and builds approved claims.
2. JOSE library builds the protected header and valid JWS Signing Input.
3. AS calls **KMS Sign** using its workload identity against a pinned key/reference.
4. KMS checks authentication, IAM, key state, and algorithm, then returns the signature.
5. JOSE adapter converts the signature into the algorithm's expected representation and finalizes the JWS.
6. AS **may locally verify** the signature using the registered public key as defense-in-depth/testing.
7. AS returns the access/ID token per profile.

### 12.1. Remote signing abstraction

```java
/**
 * Conceptual contract for an adapter to a KMS providing PS256.
 * Not an existing cloud SDK interface.
 */
public interface RemoteJwtSigningKey {
    String joseKeyId();

    /**
     * Accepts the exact JWS signing input.
     * Adapter must know whether the KMS API expects RAW message or SHA-256 digest.
     * Adapter enforces the PS256 RSA-PSS SHA-256/MGF1/salt profile.
     */
    byte[] signPs256(byte[] jwsSigningInput)
        throws SigningServiceUnavailableException;
}
```

**Pseudocode contract:** these classes, methods, and exceptions do not exist in the JDK/Spring. In a real implementation, build an adapter over the provider SDK, pin key versions, and enforce deadlines, cancellation, retry policies, key policies, and metrics. Do not accept an arbitrary `String algorithm` parameter and pass it straight through to KMS.

### 12.2. Watch out for RAW vs DIGEST

```text
JOSE signing input:
  bytes("base64url(header).base64url(payload)")

Option A: KMS receives RAW message and internally SHA-256 hashes it.
Option B: AS SHA-256 hashes input and tells KMS "DIGEST" mode.

Wrong:
  AS hashes input AND KMS hashes again in RAW mode.

Wrong:
  AS sends RAW input to KMS "DIGEST" mode.
```

Confirm **algorithm + message type + output format** in the SDK/provider docs. Signatures will mismatch expected JWS bytes if double-hashed, given wrong PSS salt/MGF parameters, or left as unconverted ECDSA DER bytes. Never "fix verification failures" by disabling signature verification.

### 12.3. Java local verification of a KMS-produced PS256 signature

```java
import java.security.Signature;
import java.security.interfaces.RSAPublicKey;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;

public final class RemoteSignerVerification {
    public static boolean verifyPs256Signature(
        byte[] jwsSigningInput,
        byte[] signatureBytes,
        RSAPublicKey trustedPublicKey
    ) throws Exception {
        Signature verifier = Signature.getInstance("RSASSA-PSS");
        verifier.setParameter(new PSSParameterSpec(
            "SHA-256", "MGF1", MGF1ParameterSpec.SHA256, 32, 1
        ));
        verifier.initVerify(trustedPublicKey);
        verifier.update(jwsSigningInput);
        return verifier.verify(signatureBytes);
    }
}
```

This checks **a single signature**, not full OAuth/JWT validation. In production, use a JOSE/JWT library to parse compact serialization and validate `typ`/`iss`/`aud`/`exp`/scope alongside API authorization. Always verify with a public key **from a trusted issuer**, never letting a caller supply their own public key to verify their own signature.

### 12.4. Retry models and one-time issuance

Remote signing can time out after the HSM **has signed** but before the AS receives the response. Re-signing the same JWS input can yield different signature bytes under randomized schemes/nonces without altering claims; however, the **token issuance business transaction** must preserve these invariants:

- Authorization codes are redeemed under strict one-time semantics.
- Refresh token rotation does not accidentally spawn multiple token families due to retries.
- `jti` and issuance audit records maintain stable transaction linkage.
- AS never issues tokens when policy has not approved, even after retries.
- Callback timeouts never silently fall back to unapproved signers or keys.

Design transaction state and idempotency explicitly; KMS **knows nothing about** your application's authorization codes or refresh families.

## 13. Spring Security: separating AS signing from RS verification

A **Spring Security Resource Server** at the RS only needs a **verifier** and should not receive AS signing permissions. For JWT:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test
```

In production deployments, add **audience**, token type, algorithm allowlists, and resource-level policies. `issuer-uri` is one trust/configuration element, not proof that every security requirement is satisfied.

### 13.1. Accept only PS256 and the API's expected audience

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class OrdersJwtVerifierConfig {
    private static final String ISSUER = "https://id.example.test";

    @Bean
    JwtDecoder ordersJwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri("https://id.example.test/oauth2/jwks")
            .jwsAlgorithm(SignatureAlgorithm.PS256)
            .build();

        OAuth2TokenValidator<Jwt> standard =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience().contains("orders-api")
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token", "Wrong audience", null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(standard, audience));
        return decoder;
    }
}
```

**Scope limitations:** this example pins PS256 and checks issuer/audience/timestamps via validators. It **does not automatically enforce** all key parameters such as policy-mandated RSA modulus ≥3072, `typ=at+jwt`, sender-binding, revocation, tenant/object authorization, or other required claims. Add validators, JOSE key selection policies, and integration tests matching your Spring Security/Nimbus versions.

### 13.2. Filter chain: scope and object policy

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiResourceSecurity {
    @Bean
    SecurityFilterChain apiFilter(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(
                Customizer.withDefaults()
            ));
        return http.build();
    }
}
```

This illustrates **method/scope routing**. Applications must still verify user/tenant/order ownership at the business authorization layer, define CSRF/session rules if browser cookies are also used, and never trust arbitrary HTTP headers as the authenticated principal.

### 13.3. AS with Spring Authorization Server

Spring Authorization Server exposes extension points for token generation, `JWKSource`, `OAuth2AuthorizationService`, and policy components depending on version. **Do not assume** passing a KMS key ID as if it were a JCA `RSAPrivateKey` is enough.

Integration patterns:

1. **PKCS#11/JCA provider:** a non-exportable private key handle backed by JCA `Signature`/JOSE signer (verify provider, sessions, and algorithms).
2. **Remote KMS/JWS signer adapter:** implement the JOSE library's **version-matching** signer interface, supplying signing input and format conversion while preserving trusted key mappings.
3. **Dedicated signer service:** an authorized component receiving approved token claims/transaction references and signing strictly under pinned issuer/alg/key profiles, protected against arbitrary payload signing.

Every pattern requires real **functional + security integration tests** against an HSM/KMS sandbox. Never ship a custom signer to production based solely on unit tests mocking `Sign` to return a byte array.

## 14. Envelope encryption: KMS/HSM for stored data

Not every key-management use case is JWT signing. **Refresh token material, client secrets, authorization records, and configuration data** may require encryption at rest or **one-way protected lookups**.

### 14.1. What is envelope encryption?

```text
KMS/HSM Key Encryption Key (KEK)
       |
       +--> Generate or wrap Data Encryption Key (DEK)
                    |
                    v
            DEK encrypts application data using AEAD
                    |
                    v
       Stored:
         ciphertext + tag + IV/nonce
         encrypted/wrapped DEK
         key/version metadata (no plaintext DEK)
```

KMS `GenerateDataKey` or equivalent may return a **plaintext DEK to the workload** alongside the encrypted DEK; **in that design, the DEK still appears in application memory**. Envelope encryption **does not mean every key or datum never leaves the HSM**. If your security objective demands non-exportable data keys executing strictly inside hardware, choose a different mechanism/execution path.

### 14.2. Signing key vs KEK/DEK

| Attribute | JWT signing private key | KMS KEK | DEK |
| --- | --- | --- | --- |
| Purpose | Generate signatures for tokens | Wrap/unwrap/protect data keys | Encrypt payloads/storage |
| Needed by RS? | Public verify key | Usually not | Usually not |
| Plaintext in app? | Should avoid via non-exportable design | Typically avoided | Temporarily in RAM in envelope architectures |
| Rotation | Coordinated with JWKS, `kid`, and token TTL | Can rewrap/wrap new DEKs | Re-encrypt data per strategy |
| Per-token revocation? | No | No | No |

Never misuse symmetric KMS `Encrypt` as JWT `Sign`, or use a private signing key to encrypt DB rows. **Key purpose separation is a mandatory boundary.**

### 14.3. Opaque token and refresh token storage

For **high-entropy** opaque bearer or refresh tokens, the AS can store only a **hash/keyed digest** for lookup/verification rather than the raw token whenever business design does not need plaintext recovery. For example:

```text
tokenValue: CSPRNG-generated high-entropy string
tokenDigest: HMAC(K_lookup, tokenValue) for DB lookup
dbRecord:
  tokenDigest
  client/grant/subject reference
  expiry, status, refresh family, rotation metadata
```

A keyed HMAC digest mitigates token DB dump exposure under certain threat models, but `K_lookup` must be protected and rotated consistently with the storage/indexing design. **Never reuse the JWT signing key as the token lookup digest key.** And if a token leaks via request/log exposure, DB hashing will not protect the bearer token.

### 14.4. Refresh rotation and revocation are independent of encryption

KMS encryption protects data at rest; **it does not automatically detect refresh token reuse or revoke access tokens**. The AS must enforce a state machine:

```text
Refresh R1 ACTIVE
   -> successful refresh
   -> R1 ROTATED; issue R2 + A2

Reuse R1 (according to AS policy)
   -> reject invalid_grant
   -> potentially revoke family/grant

RS using access A2
   -> check active/revocation state if freshness required
```

Grant/family cascade behavior depends on AS policy; do not assume all providers act identically. Never assume "revoking a refresh token" implies "disabling the KMS key."

## 15. OIDC, client assertions, DPoP, and mTLS

### 15.1. OIDC ID tokens and AS signing

The OIDC OP signs ID tokens with the algorithm registered for the client; the RP validates issuer, audience `client_id`, expiry, nonce where applicable, and claims per the OIDC profile. The OP's public JWKS serves **verification**; RPs never need the OP's private signing key. KMS/HSM protects the OP signer, **not nonce/`azp`/`auth_time` checks or session/consent state**.

### 15.2. `private_key_jwt` belongs to the client, not the AS

For OAuth client authentication:

```text
OAuth Client:
  owns private key K_client (possibly in own KMS/HSM)
  signs short-lived client assertion

Authorization Server:
  trusts registered K_client public key/JWKS
  validates client_id, iss/sub/aud/exp/jti and algorithm policy
```

Do not use the AS's `K_AS_JWS` to verify client assertions; that is a **separate trust registry**. Even if the client private key also lives in a KMS/HSM, the AS **does not control** client key operations—it only verifies assertions against registered client keys/policies.

### 15.3. Client-held DPoP proof keys

DPoP (RFC 9449) uses a **client-held asymmetric key** and per-request JWT proofs binding `htu`/`htm`/`iat`/`jti`/`ath` plus nonces when required. Clients may store private proof keys in a suitable secure enclave or managed key store, though **per-request signing latency** and portability must be evaluated. Storing the key in KMS/HSM **does not make a proof valid on its own**; AS/RS must still validate bindings and replay defenses.

### 15.4. mTLS certificate private keys

A client or RS may store TLS client certificate private keys in an HSM/KMS/OS key store if the provider supports TLS handshake operations. **Never conflate certificate keys with JWT signing keys.** For certificate-bound access tokens, RS must verify the binding from a trusted TLS peer and the `cnf` claim per profile, never trusting an external caller's self-supplied `X-Client-Cert` header.

### 15.5. Key custody does not replace token theft defenses

A bearer access token can still be exfiltrated via browser XSS, proxy logs, referrers, or SDK debug output. Even with the private signing key safe inside an HSM, a stolen bearer token can be replayed until it expires or is revoked per policy. Compensating controls include short TTLs, minimal scope/audience, sender constraints (mTLS/DPoP), secure storage, log redaction, and timely revocation.

## 16. Availability: when KMS/HSM cannot sign

Remote signing introduces a **runtime dependency** on the token issuance path. If KMS/HSM times out, rate-limits, or is disabled, the AS cannot issue new tokens even while existing tokens continue verifying at RS using cached public JWKS.

### 16.1. Failure classes

| Event | Meaning | Safe response |
| --- | --- | --- |
| KMS 403/access denied | Wrong or revoked workload IAM/key policy | Do not fall back to local signing; raise config/security alert |
| Key disabled/deleting | Signing key unavailable/no longer valid | Stop issuing with that key; check rotation/incident status |
| 429/rate limit | Insufficient signing quota/throughput | Bounded backoff, capacity planning; never downgrade algorithm |
| 5xx/network timeout | Uncertain whether operation reached HSM | Bounded retries consistent with issuance transaction semantics |
| HSM session exhausted | PKCS#11 sessions/driver saturation | Tune pooling/capacity; never switch to plaintext key files |
| JWKS endpoint outage | RS cannot fetch new keys | Trusted cache per policy; unknown keys fail closed |
| Stale old K1 verifier cache | RS still trusts K1 | Execute rotation/emergency invalidation per target SLO |
| Region outage | AS/KMS replicas/paths shift | Fail over only to approved key/profile |

### 16.2. Never fall back to a weak algorithm

```java
// ANTI-PATTERN: Do not use this logic.
try {
    return kmsSigner.signPs256(signingInput);
} catch (Exception unavailable) {
    return localHardcodedHs256Signer.sign(signingInput);
}
```

This silently downgrades from a non-exportable KMS+PS256 private key to a local HMAC secret—a **critical security downgrade**. The correct behavior is to **refuse new token issuance** (or switch to a pre-approved alternate key with published JWKS and compatible clients/RS per runbook) and return an appropriate availability error.

### 16.3. Caching signatures does not solve HA

Never reuse a signature from an older JWS payload to "sign" a new JWT. Signatures bind to the **exact JWS Signing Input**, including header and claims. If an existing access token is still valid, the client may keep using it per policy; that is completely different from the AS **minting new tokens with cached signatures**.

### 16.4. Capacity planning

Measure:

- Token issuances/sec (peak, p95, p99).
- `Sign` RPC latency, error rate, quotas, and KMS rate limits.
- Tokens issued per transaction and token rotation frequency.
- HSM sessions/connections, per-key throttling, and warm-up behavior.
- Multi-region latency, network routing, and retry amplification.
- KMS cost per sign and capacity reserve during login surges.

Never log raw JWTs or signing inputs when measuring latency; metric labels should be **approved key alias/version, algorithm, result code, and workload identity** with bounded cardinality.

## 17. High availability, disaster recovery, and replication

### 17.1. Signing keys must recover alongside trust

If AS Region B issues JWTs using a **distinct key B** from Region A, things still work seamlessly provided JWKS publishes both public keys and every RS holds the updated trust set. If multiple regions share the **same replicated private key**, custody/compromise blast radius widens; evaluate provider mechanics and compliance impact carefully.

```text
Region A AS -> KMS K_A -> JWT kid=A
                         \
Trusted Issuer JWKS ------+--> public A + public B
                         /
Region B AS -> KMS K_B -> JWT kid=B

RS must validate:
  exact issuer + allowed alg + trusted JWKS + aud/claims
```

Not every system needs distinct K_A/K_B; this is an **illustrative topology**. Choose based on key residency, regional policy, availability, token TTL, and JWKS distribution.

### 17.2. DR is not just restoring the private key

A DR plan must preserve:

- Key material/custody or ability to provision an approved replacement key.
- Key ID/alias <-> public JWK mapping to avoid `kid` mismatches.
- AS token/grant state, issuer/client registrations, and client public keys.
- JWT algorithm/claim policies and their versions.
- Revocation stores and refresh token rotation/family state.
- JWKS publishing endpoints, caches, and revalidation paths.
- IAM/service identity of the failover AS, plus post-failover auditing/monitoring.

Restoring an HSM backup containing the private key **without restoring grant/revocation state** can resurrect revoked tokens during introspection or permit improper refresh reissuance.

### 17.3. Key replication must not violate sovereignty

Some organizations require key material to remain within a specific region/country or HSM partition. Multi-region KMS key replication semantics differ across providers. **Never assume "multi-region enabled" permits using private keys in every jurisdiction legally**; verify key residency and compliance terms.

### 17.4. Test failover without touching production keys

Test in an isolated environment:

1. Issue a JWT with K_A; verify at RS.
2. Cut KMS A/network route or disable the test key per scenario.
3. Fail issuance over to K_B with pre-approved policy and JWKS.
4. Verify new JWTs pass validation without carrying stale `kid=A`.
5. Verify older tokens behave per overlap or incident policy.
6. Confirm AS never falls back to a local key and never issues tokens after failed auth/consent.

## 18. Rotation: KMS signer and JWKS verifier move together

### 18.1. Planned rotation timeline

```text
T0:
  AS signs PS256 with K1; JWKS contains public K1.

T1:
  Generate K2 (approved alg, size, purpose) in KMS/HSM.
  Obtain K2 public key; validate and publish K2 to JWKS.

T2:
  Confirm verifiers can see K2 and all AS nodes know kid->K2 mapping.
  AS switches NEW signing to K2.

T3:
  K1 no longer signs; trusted JWKS temporarily retains K1 public.
  RS verifies eligible old K1 JWT until expiry/security window.

T4:
  Past max old token TTL + clock skew + cache/offline bounds,
  retire K1 verifier trust and remove old alg if applicable.

T5:
  Destroy/disable key by approved retention/deletion policy.
```

**Do not treat these milestones as fixed wall-clock schedules.** Timings depend on maximum JWT lifetime, key caching, client/RP/RS interoperability, auth/authorization state, and operational policies.

### 18.2. Algorithm migration (RS256 -> PS256)

Key size and key type alone do not upgrade the protocol. You must verify:

- KMS/HSM actually supports RSA-PSS + SHA-256 matching JOSE `PS256`.
- A new private key `K2` (or approved reuse per policy; **prefer key separation for migrations**).
- Verifiers pin `PS256` to K2 while keeping RS256/K1 strictly within a bounded overlap window.
- Audit all remaining `alg=RS256` tokens without logging raw tokens.
- Remove RS256 from the allowlist once the overlap window closes.
- Run negative tests: `alg=none`, HS<->RSA confusion, wrong key, wrong issuer/audience.

### 18.3. Symmetric HMAC secret rotation

If HS256 is used:

- Secrets must be rotated across **all verifiers** that can verify—and therefore also sign.
- Key registry/`kid` must distinguish old vs new secrets by issuer/profile.
- Never place symmetric secrets in public JWKS; `kty=oct` must never be published as a public verification key.
- Remove old secrets after eligible tokens expire per policy.
- If an HMAC secret leaks, **rotating only the AS signer is useless** if any RS still trusts the old secret.

### 18.4. Encryption key rotation

With KMS KEK rotation, previously encrypted data may still need older key versions to unwrap DEKs. **Rewrapping** encrypted DEKs differs from **re-encrypting** all payload data; choose according to provider, schema, and risk. Never delete an old KEK while recoverable valid ciphertext depends on it, unless an incident or erasure objective explicitly requires accepting loss of decryption capability.

## 19. Emergency key compromise differs from planned rotation

### 19.1. Incident runbook

```text
ALERT: suspected private signing key compromise
  |
  +-- Identify issuer, key ID/version, alg, window, affected regions
  +-- Disable signer K1 + compromised principals
  +-- Stop API routes that can sign arbitrary JWT claims
  +-- Publish/activate K2 through approved trust channel
  +-- Emergency distrust K1 across JWKS/caches/verifiers
  +-- Revoke/reissue affected grants/tokens/sessions as policy requires
  +-- Investigate forged/unauthorized API actions
  +-- Verify time-to-deny of K1 tokens across RS regions
  +-- Fix root cause, rotate credentials, preserve safe audit evidence
```

**Disabling key operations inside KMS is not enough** if an attacker already extracted **K1's private bytes** and RS still caches public K1 from JWKS. The attacker can sign offline outside KMS. You must **purge verifier trust in K1** per your security objective.

### 19.2. When only IAM `Sign` was exposed

If the private key is non-exportable but an attacker obtained workload credentials to call KMS `Sign`:

1. Disable/revoke the compromised principal, key grant, or IAM binding.
2. Audit KMS `Sign` calls against AS issuance records (via safe correlation IDs).
3. Assess whether the attacker signed payloads directly bypassing AS business policy.
4. If narrow scope cannot be proven, **rotate and distrust the signing key**, not just the workload credentials.
5. Lock down any signing oracle paths behind a restricted signer service/policy.

### 19.3. When the trust registry/JWKS was tampered with

Even if the private key inside the HSM never leaked, an attacker may have inserted their own public key into JWKS:

- Restore the issuer JWKS from the source of truth and inspect change provenance.
- Stop trusting the rogue public key and invalidate caches.
- Audit forged JWTs, issued claims, and RS actions.
- Inspect cloud IAM, DNS, TLS, CDN, and CI pipelines publishing JWKS.
- Prevent recurrence via release approvals, integrity checks, and alerts.

### 19.4. Do not turn key rotation into per-token revocation

When a user logs out or disconnects an app, the architecture should revoke the session, grant, access token, or refresh token. **Rotating the KMS signing key for every logout** creates an enormous blast radius and unnecessarily disrupts unrelated tokens. Token revocation mechanisms (RFC 7009/7662, denylists, short-lived JWTs, sender binding) exist for that purpose.

## 20. Decision criteria: HSM, KMS, or both

No product automatically optimizes **security, operations, cost, latency, and compliance** for every system. Build a decision matrix anchored in approved requirements.

### 20.1. Comparison by engineering goal

| Criterion | Managed KMS often excels | Dedicated HSM often excels | What must be proven |
| --- | --- | --- | --- |
| Time-to-market | Integrated API/IAM/auditing | Setup, drivers, and HA take time | End-to-end proof of concept |
| Hardware control | Abstracted away | Greater control over ownership/custody | Model/tier and control contract |
| Hardware isolation | Per provider/tier assurance | Dedicated partition/module by design | Exact cryptographic boundary/certification |
| Sign latency | Remote API/network hops may add overhead | Local HSM can be low; network HSM varies | Benchmark p95/p99 under realistic load |
| Throughput & quota | API rate limits/tier quotas | HSM capacity/connection/session ceilings | Peak TPS + failure headroom |
| IAM | Cloud-native policy/workload identity | Requires PKCS#11 roles/service gateway/IAM integration | Verified least privilege |
| Maintenance | Largely provider-managed | Firmware, patches, cluster/backup run by owner | RTO/RPO, patch cadence |
| Region/sovereignty | Provider region/key residency rules | Physical site/cluster placement control | Contract/compliance review |
| Custom algorithms/providers | Constrained by supported APIs | Customizable per device/firmware | Exact PS256/ES256/EdDSA operations |
| Connectivity outage | Network/API dependency | Network/local driver dependency | Tested fail-closed/failover behavior |
| Cost | Per-key + per-API + data transfer | Appliance/partition + license + staff + HA | 12–36 month TCO |

**Never assume "a dedicated HSM always has lower latency"**: a remote network HSM cluster, saturated sessions, or middleware overhead can be slower than a co-located managed KMS. Benchmark before committing, and cache public JWKS for RS verification rather than calling remote crypto on every API request when verification-only suffices.

### 20.2. Conceptual decision tree

```mermaid
flowchart TD
    A[Define token and key purpose] --> B{Must hardware custody / dedicated isolation be controlled directly?}
    B -->|Yes| C[Evaluate dedicated HSM or approved dedicated KMS/HSM tier]
    B -->|No| D[Evaluate managed KMS with approved key protections]
    C --> E{Exact algorithms, residency, certification and operations supported?}
    D --> E
    E -->|No| F[Revisit provider/profile or requirements; do not downgrade]
    E -->|Yes| G{Throughput, latency, HA and IAM acceptable?}
    G -->|No| H[Capacity/topology redesign or alternative vetted service]
    G -->|Yes| I[Implement with trusted signer interface and key policy]
    I --> J[Validate JWKS, revocation, failure tests and incident runbook]
```

### 20.3. TCO and hidden costs

A budget estimate can consider:

```text
Cost_total =
  key_creation_and_monthly_key_count
  + signing_request_volume
  + region_and_network_cost
  + HSM/appliance/partition/licensing
  + operations, security review, audit and compliance
  + HA/DR testing and capacity reserve
  + incident handling / migration cost
```

This is a **conceptual formula**, not a vendor quote. Derive real numbers from provider contracts and actual traffic models. Never compare only price per 1,000 `Sign` calls while ignoring HSM operational staffing or outage costs when the AS cannot mint tokens.

## 21. Auditing, monitoring, and reconciling signatures with issuance

KMS can log events like "principal P successfully called `Sign` on key K1." However, it **typically does not know** which subject, scope, or audience was signed, let alone whether a grant was approved. The AS needs its own **issuance audit**.

### 21.1. Two layers of telemetry

**KMS/HSM operation-level:**

```json
{
  "event": "kms_sign",
  "workload_ref": "prod-issuer-A",
  "key_ref": "as-ps256-2026-a",
  "operation": "Sign",
  "algorithm": "PS256",
  "result": "success",
  "request_id": "safe-kms-request-123"
}
```

**AS issuance-level:**

```json
{
  "event": "oauth_access_token_issued",
  "issuer_ref": "prod-issuer-A",
  "client_ref": "client-storefront",
  "grant_ref": "grant-safe-opaque-id",
  "resource_ref": "orders-api",
  "scope_category": "read",
  "signing_key_ref": "as-ps256-2026-a",
  "issuance_decision": "approved",
  "correlation_id": "safe-tx-456"
}
```

These are **sample payloads**, not mandatory event schemas. In production, avoid storing unnecessary subjects/PII; standardize key aliases, grant refs, and request IDs with bounded cardinality, restricted access, and retention limits. **Never log raw JWTs, signing inputs, refresh tokens, ID tokens, client secrets, private keys, or decrypted JWEs.**

### 21.2. Reconciliation to detect a signing oracle

A monitoring pipeline can compare:

```text
KMS.Sign successful calls from AS workload
    ↔ authorized AS token issuance records
    ↔ OAuth grant / policy decisions
```

If successful `Sign` operations spike without matching AS issuance records, possible causes include:

- A new signer unexpectedly granted IAM access.
- An attacker abusing a `Sign` credential.
- Broken logging or correlation IDs.
- Unrecorded key reuse by other systems.

**Never declare compromise from a metric mismatch alone**, since retries, batch signing, and audit delivery delays create discrepancies—but always investigate mismatches.

### 21.3. Appropriate metrics

```text
token_sign_requests_total{issuer="A",alg="PS256",result="ok|deny|error"}
token_sign_duration_seconds{issuer="A",alg="PS256"}
kms_key_policy_changes_total{environment="prod",action="grant|revoke"}
jwks_refresh_total{issuer="A",result="success|failure"}
token_verification_failures_total{reason="kid|alg|signature|issuer|audience"}
key_rotation_phase{issuer="A",state="prepublished|active|verify_only"}
key_compromise_distrust_delay_seconds{issuer="A"}
```

Labels are illustrative; in real telemetry, **never use token bytes, untrusted arbitrary `kid`/issuer URLs, or user IDs as metric labels** to prevent leakage and high-cardinality DoS.

## 22. Compliance and assurance: ask for concrete evidence

**FIPS, Common Criteria, PCI, eIDAS, banking regulations, or internal mandates** can shape key service selection, yet you should never claim a vendor or library is **"compliant" solely from marketing claims**.

### 22.1. Details to verify

- Exact **module/product/hardware/firmware/software version** and applicable certification.
- Which components lie inside the evaluated cryptographic boundary?
- Are the exact key algorithm, size, operation, and **approved mode** within certification scope?
- What rules govern key generation, backup, import/export, and zeroization?
- Multi-tenancy/isolation, key residency, and admin controls in the service contract?
- Do KMS audit logs meet compliance policy requirements?
- Shared-responsibility split between cloud operator and customer.

### 22.2. FIPS does not replace business security reviews

A certified module operating in an approved mode may execute RSA-PSS per spec, yet **the AS could still call `Sign` before authentication/MFA finishes** or issue `aud=payments-api` to an unauthorized client. Cryptographic module compliance **never proves end-to-end OAuth authorization correctness**.

### 22.3. Turning assurance claims into testable evidence

```text
Requirement: prod JWT signing key must be non-exportable.
Evidence:
  - approved key origin/attributes/provider configuration
  - IAM denies export/unwrap or unsupported private-key operations
  - operator cannot read private bytes via backup paths
  - test that RS does not receive private key
  - security review of HSM/KMS tier's exact guarantees

Requirement: only AS workload can sign with K1.
Evidence:
  - policy review
  - denial test for RS and CI principal
  - audit event coverage
  - separation-of-duties records
```

Claims like **"cannot be exported"** must be checked against real APIs and hardware configuration, without running destructive experiments on live production keys without change approval.

## 23. Negative security tests before production rollout

Testing only "AS signs JWT, RS returns 200" proves almost nothing about KMS/HSM readiness. You need tests covering **key states, IAM, JOSE serialization, trust, issuance gates, and incident recovery**.

### 23.1. Matrix of 80 scenarios

| # | Test case | Security oracle |
| --- | --- | --- |
| 1 | AS signs PS256 with approved KMS key K1 | JWT verifies with trusted public K1; claims valid |
| 2 | RS calls `Sign` on K1 | Denied by IAM/key policy |
| 3 | CI principal calls `Sign` on production K1 | Denied |
| 4 | OAuth client injects key reference `K2` | AS ignores/rejects outside trusted signer policy |
| 5 | Caller requests `alg=HS256` when signer allows only PS256 | Rejected; no downgrade |
| 6 | Token with `alg=none` | Rejected by RS |
| 7 | RSA public key treated as HMAC secret | Key-type confusion blocked |
| 8 | RSA 1024-bit key in trusted JWKS | Rejected below JWA minimum |
| 9 | RSA 2048 when org policy mandates RSA 3072 | Rejected per org policy |
| 10 | RSA 3072 PS256 with valid PSS parameters | Verification PASS |
| 11 | RSA-PSS salt length diverges from JOSE profile | Verification FAIL |
| 12 | AS treats input as RAW while KMS expects DIGEST | Signature test fails; adapter never bypasses |
| 13 | AS hashes input and KMS hashes again in RAW mode | Double-hash caught by test |
| 14 | ES256 KMS returns ASN.1 DER | Properly converted to JOSE R\|\|S before compact JWT |
| 15 | ES256 DER bytes placed directly in JWT | Verification fails; no fallback |
| 16 | ES256 signed with P-384 key | Reject wrong curve |
| 17 | EdDSA unsupported by provider | Fail closed; no HMAC fallback |
| 18 | KMS alias `current` moves to K2 while `kid` stays K1 | Rejected / deployment guard blocks mismatched issuance |
| 19 | Unknown or attacker-modified `kid` | RS selects only trusted issuer keys |
| 20 | Same `kid` across issuers A and B | JWKS cache isolates issuers; no cross-verification |
| 21 | JWT `jku` points to attacker URL | RS neither fetches nor trusts |
| 22 | JWT `x5u` points to metadata IP | SSRF blocked |
| 23 | Public JWKS exposes RSA private `d` | Security test FAIL / incident |
| 24 | JWKS key `use=enc` used for JWS | Rejected per policy |
| 25 | JWK `kty=oct` supplied for PS256 | Rejected |
| 26 | JWT signed with valid key, wrong `iss` | Rejected |
| 27 | JWT signed with valid key, wrong `aud` | Rejected |
| 28 | JWT signed with valid key, missing expected `typ` | Rejected per access-token profile |
| 29 | Crypto valid JWT, `exp` in the past | Rejected |
| 30 | Crypto valid JWT, `nbf` in the future | Rejected |
| 31 | Crypto valid JWT, missing required scope | 403 / deny business action |
| 32 | Crypto valid JWT, wrong tenant/order ownership | 403 / deny |
| 33 | ID token presented to RS | Rejected for wrong purpose/audience |
| 34 | Refresh token presented to RS | Rejected |
| 35 | Client assertion presented as access token | Rejected |
| 36 | AS receives unauthenticated client grant | No token, no KMS Sign |
| 37 | AS authentication still pending MFA | No token issuance/signing |
| 38 | Consent denied | No grant issuance/signing |
| 39 | Authorization code replay | AS rejects; no unintended double sign |
| 40 | Wrong PKCE verifier | No access token/signing |
| 41 | Refresh token rotated and old token replayed | Family policy/revocation enforced |
| 42 | Access JWT K1 revoked while RS is offline-only | Design gap flagged; enforce target policy |
| 43 | Opaque token `active=false` | RS denies; KMS signing irrelevant |
| 44 | KMS Sign by unauthorized IAM principal | Denied + audit event |
| 45 | Admin alters `Sign` permission without approval | Guard/audit alerts trigger |
| 46 | KMS signing key disabled | AS fails closed on issuance |
| 47 | Key queued for deletion | AS stops signing per policy |
| 48 | KMS 401/403 | No weak local signing fallback |
| 49 | KMS 429 | Bounded backoff/quota handling |
| 50 | KMS timeout | No duplicate unauthorized issuance |
| 51 | HSM sessions exhausted | Fail closed / capacity alarm |
| 52 | HSM PIN expired/incorrect | No silent bypass |
| 53 | KMS logs accidentally capture token/secret | Redaction test FAIL |
| 54 | AS logs raw JWS signing input | Security policy FAIL (possible PII leak) |
| 55 | AS signs after token grant was revoked | Security gate FAIL |
| 56 | AS signer K2 public key not yet in JWKS | Canary/test blocks rollout |
| 57 | K2 public prepublished; AS signs with K2 | RS verifies new tokens |
| 58 | K1 verify-only during planned overlap | Unexpired K1 tokens accepted only while policy permits |
| 59 | Old K1 tokens after retirement | RS rejects |
| 60 | Emergency compromise of K1 | All RS distrust K1 within incident SLO |
| 61 | K1 private leaked while only `Sign` disabled | Test detects RS still trusting K1 |
| 62 | JWKS registry tampered with attacker public key | Trust/config integrity rejects change |
| 63 | JWKS endpoint outage | No skip-signature fallback |
| 64 | Random `kid` flood | Refresh bounded and rate-limited; no DoS amplification |
| 65 | KMS region A down | Only approved failover key/profile used |
| 66 | KMS region B uses wrong issuer key | RS rejects; no cross-tenant trust |
| 67 | AS grant DB lost during DR restore | Issuance/revocation cannot silently rewind |
| 68 | HSM backup restores an old disabled key | Key state/trust policy never resurrected |
| 69 | KMS key origin imported vs generated | Assurance evidence matches claimed custody |
| 70 | HS256 secret uses repeated predictable phrase | Weak entropy policy FAIL |
| 71 | HS256 16-byte secret | Rejected below JWA HS256 minimum |
| 72 | Symmetric secret exposed in public JWKS | Security gate FAIL |
| 73 | JWT signing key reused as DB encryption key | Key separation policy FAIL |
| 74 | Envelope DEK plaintext appears in app memory | Boundary and cleanup controls documented |
| 75 | AES-GCM key+nonce reused | AEAD security test FAIL |
| 76 | AES-GCM ciphertext tag tampered | Reject before using plaintext |
| 77 | Raw refresh token written to world-readable logs | Security gate FAIL |
| 78 | KMS Sign count vastly exceeds approved issuances | Audit reconciliation alarm/investigation |
| 79 | DPoP/mTLS-bound token sent with wrong proof/cert | RS denies despite KMS-issued token |
| 80 | KMS key migration rollback re-enables old weak signer | No-downgrade regression test catches it |

### 23.2. Which tests run where?

- **Unit:** claims policy, JOSE alg/key mapping, issuer/audience checks, safe key selection, signer adapter RAW/DIGEST assumptions.
- **Component:** JCA PKCS#11 `Signature`, KMS SDK adapter, quotas/timeouts, ECDSA DER<->JOSE conversion.
- **Integration:** real or sandbox AS + KMS/HSM test keys; JWKS public extraction/rotation; signed tokens verified by RS.
- **End-to-end:** OAuth grant -> token issuance -> KMS Sign -> RS verification/authorization -> revocation.
- **Resilience:** key disablement, quota limits, HSM session exhaustion, region failover, JWKS outage, stale caches, concurrent rotation.
- **Security:** IAM deny, key substitution, algorithm confusion, arbitrary payload signing, credential leaks, non-exportability assurance.

### 23.3. Tests you must NOT run against production keys

Never intentionally:

- Export private keys, disable/delete active production signing keys, or reset an HSM.
- Abruptly rotate `kid` or wipe active JWKS.
- Trigger unbounded `Sign` floods against shared services.
- Revoke real users/grants just to "test."
- Write raw access/refresh tokens or private keys into test artifacts.

Run destructive tests only against **dedicated test tenants and test key versions**, with change control whenever testing sensitive environments.

## 24. Java/JUnit scenarios: testing signers and verifiers

### 24.1. Testing a PS256-compatible signer

This is an **illustrative test using an in-memory RSA key pair**. It **does not prove a key lives in an HSM**; it only verifies `RSASSA-PSS` API parameter alignment. Real HSM/KMS integration tests must be added separately.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class Ps256PrimitiveCompatibilityTest {
    static PSSParameterSpec params() {
        return new PSSParameterSpec(
            "SHA-256", "MGF1", MGF1ParameterSpec.SHA256, 32, 1
        );
    }

    @Test
    void ps256RoundTripWithApprovedRsaKey() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072);
        KeyPair pair = generator.generateKeyPair();

        // Assumes the signer already received the exact JWS signing input bytes.
        byte[] signingInput =
            "headerBase64Url.payloadBase64Url"
                .getBytes(StandardCharsets.US_ASCII);

        Signature signer = Signature.getInstance("RSASSA-PSS");
        signer.setParameter(params());
        signer.initSign(pair.getPrivate());
        signer.update(signingInput);
        byte[] signatureBytes = signer.sign();

        Signature verifier = Signature.getInstance("RSASSA-PSS");
        verifier.setParameter(params());
        verifier.initVerify(pair.getPublic());
        verifier.update(signingInput);

        assertTrue(verifier.verify(signatureBytes));
    }
}
```

**Do not use** this test as a production key generation procedure: the keypair is generated in memory for testing (not non-exportable), and `signingInput` is dummy bytes rather than a valid JWT. It verifies only one algorithmic slice. Real KMS tests must verify **compact JWS JWTs** via a JOSE library and claims policy, cross-checking `kid` against the trusted issuer's public JWK.

### 24.2. Testing that a principal lacks `Sign`

```java
// DOMAIN PSEUDOCODE; testKms, principals, keys are not a cloud SDK.
@Test
void resourceServerPrincipalCannotSignJwt() {
    var input = fixtures.approvedTestJwsSigningInput();

    assertThrows(PermissionDeniedException.class,
        () -> testKms.as(principals.ordersResourceServer())
            .sign(keys.asPs256SigningKey(), input));
}
```

A unit mock returning `PermissionDenied` **does not prove** real IAM blocks access. You must run an **integration test with a real test principal** inside a provider/HSM sandbox using the exact deployed policy.

### 24.3. Testing signer key/kid consistency

```java
@Test
void signingKeyVersionAndJoseKidMustMatch() {
    var config = fixtures.signerConfig(
        "as-ps256-2026-a", // JOSE kid K1
        "kms-test-key-version-K2" // but actual KMS key is K2
    );

    assertThrows(KeyMappingMismatchException.class,
        () -> signerFactory.createValidatedSigner(config));
}
```

A production implementation must validate against the **key registry/approved mapping** and public-key thumbprint—not just string-match `kid` against a KMS key ID, since those are distinct namespaces. The test verifies **consistent mapping** prior to token issuance.

### 24.4. Testing that AS does not sign while MFA is pending

```java
@Test
void pendingAuthenticationCannotTriggerKmsSigning() {
    var transaction = oauthFixtures.passwordCompletedMfaPending();

    assertThrows(AuthenticationIncompleteException.class,
        () -> authorizationService.issueAccessToken(transaction));

    verifyNoInteractions(kmsSigningGateway);
}
```

Classes and helpers are conceptual. **Having an HSM does not replace authentication/consent policies**; the AS must enforce them before signing.

### 24.5. Testing fail-closed behavior on KMS outage

```java
@Test
void signTimeoutMustNotFallbackToUnsignedJwt() {
    kmsTestAdapter.simulateTimeout();

    assertThrows(TokenIssuanceUnavailableException.class,
        () -> authorizationService.issueAccessToken(
            oauthFixtures.approvedClientCredentialsGrant()));

    assertEquals(0, localFallbackSigner.invocationCount());
}
```

This is a model test, not a framework API. The HTTP error returned from the token endpoint depends on your AS error contract, but **no code path may ever emit unsigned or weakly signed tokens**.

## 25. Operations: layered troubleshooting

| Symptom | Likely root cause | Next diagnostic step |
| --- | --- | --- |
| AS token endpoint timeouts | KMS RPC latency/quotas/HSM session capacity | Trace safe request IDs, p95/p99 sign latency |
| KMS `Sign` returns 403 | Wrong workload identity/key policy, disabled key | Audit policy/principal/key state |
| KMS `Sign` returns signature, RS returns 401 | Wrong `kid`, wrong alg, JWKS unpublished, wrong hash mode/scheme | Locally verify exact JWS input against trusted public key |
| RS 401 only for ES256 | KMS returned ASN.1 DER; JOSE requires raw R\|\|S | Review JOSE adapter encoding |
| RS 401 after planned rotation | Old/new public keys not propagated synchronously | Check JWKS caching and signer key mapping |
| JWT signature OK, RS returns 401 | Wrong issuer/aud/type/expiry | Check claims, validators, and security profile |
| JWT signature OK, RS returns 403 | Missing scope or resource-level policy failure | Check grants and tenant ownership |
| Token revoked, RS still returns 200 | Stateless validation, stale cache, or AS state lag | Check revocation-aware RS architecture |
| HSM key "non-exportable" yet PEM surfaces | Key origin/backup/driver/config diverged from claims | Launch custody/key-policy incident review |
| KMS sign count mismatches AS issuances | Signing oracle, retries, audit gaps | Inspect correlation records and IAM |
| DR restore reactivates old tokens | Grant/refresh/revocation state restored inconsistently | Verify state consistency and immutable versions |
| API gateway trusted headers spoofed | External headers not stripped; misconfigured backend trust | Enforce mTLS/proxy boundaries and ingress policy |

### 25.1. Do not debug by printing tokens or keys

During an incident, never enable indiscriminate HTTP wire dumps capturing:

- `Authorization: Bearer ...` or Basic introspection credentials.
- OAuth authorization codes, PKCE verifiers, or client secrets.
- Raw refresh tokens, raw ID tokens, or JWT signing inputs containing PII.
- HSM PINs, PKCS#11 session secrets, or KMS access keys.
- Private signing material, unwrapped DEKs, or JWE plaintext.

Instead, log **safe correlation IDs**, standardized key IDs, algorithms, HTTP statuses, KMS error categories, signing durations, issuer/client/resource references, and approved redactions.

### 25.2. Performance optimizations must not weaken trust

Safer optimizations:

- Cache **public JWKS** at RS with bounded TTL and invalidation.
- Pre-publish new keys and warm verifier caches prior to rotation.
- Use connection reuse/batching within SDK/HSM limits.
- Eliminate unnecessary token grants and pick sensible token TTLs.
- Perform local RS signature verification rather than remote KMS verification per API call where profile permits.
- Scale KMS quotas/capacity/regions rather than adding a weak fallback signer.

Never optimize by **disabling signature checks, allowing wildcard audiences, copying raw private PEMs into RSs**, or bypassing revocation checks required by security policy.

## 26. Design story: two contrasting architectures

### 26.1. Anti-pattern: every service holds the private key

```mermaid
flowchart TD
    AS[Authorization Server] -->|Copy private JWT key| R1[Orders API]
    AS -->|Copy private JWT key| R2[Payments API]
    AS -->|Copy private JWT key| R3[Profile API]
    OPS[Shared ops folder with PEM backups] --> R1
    OPS --> R2
    OPS --> R3
```

Drawbacks:

1. Compromising one RS can expose the private signing key.
2. Rotation requires synchronizing secrets across every node, encouraging stale key retention.
3. Backups, CI, and logs accumulate plaintext keys in multiple places.
4. No separation between token issuance and token verification privilege.
5. Auditing which service minted a token becomes difficult.

### 26.2. Recommended pattern: only AS signs, RS only verifies

```mermaid
flowchart LR
    C[OAuth Client] --> AS[Authorization Server]
    AS -->|Authenticated authorized Sign| K[KMS/HSM signing key]
    K -->|Signature bytes| AS
    AS -->|JWT bearer token| C
    AS --> JWKS[Trusted issuer public JWKS]
    C --> R1[Orders API]
    C --> R2[Payments API]
    JWKS -->|Public keys only| R1
    JWKS -->|Public keys only| R2
```

Advantages: the AS centralizes issuance policy and `Sign` privileges; RSs hold no private keys; rotation and public trust can be managed cleanly. Still, the design must address:

- Preventing signing oracles.
- KMS/HSM rate limits, latency, and availability.
- JWKS integrity and exact `kid`/algorithm matching.
- Audience, scope, tenant, and resource authorization.
- Revocation state and token theft defenses.
- Cross-region DR and non-exportability assurance.

## 27. Exercises and scenarios

### Exercise A — Distinguishing HSM and KMS

A manager says: "We bought a KMS, so we definitely don't need an HSM and our private keys are always in certified hardware." Analyze **two potentially false assumptions** here and list the evidence you need from the provider and key configuration.

### Exercise B — Abuse of `Sign` permission

Private key K1 sits inside a non-exportable HSM. An attacker compromises a workload credential allowed to call `Sign(K1)`. They cannot export the private key, yet can call the service to sign raw inputs. Is this a serious incident? Design IAM controls, a token-issuance gateway, audit reconciliation, and incident response.

### Exercise C — AS/RS separation

An AS issues PS256 JWTs for three RSs. Someone proposes letting all RSs read the same RSA private PEM to "verify faster." Explain:

1. Why is the public key sufficient to verify?
2. What is the blast radius if one RS is compromised?
3. What boundary does KMS/HSM signing at the AS plus JWKS at RS protect?
4. Why are `iss`/`aud`/scope/resource policies still required?

### Exercise D — Choosing a solution

An organization requires:

```text
JWT signing: 300 token/s peak
New algorithm: PS256 with RSA modulus >= 3072
Private key must not be exported
Regions: 2
RTO: less than 30 minutes
Compliance: named approved crypto boundary (verify exact certification)
Budget: limited operations team
```

Design an **evaluation matrix** comparing managed KMS, dedicated HSM, and hybrid services. Do not pick based on vendor name alone; propose a POC measuring latency, quotas, algorithm/assurance support, failover, IAM, JWKS rotation, and TCO.

### Exercise E — Verifying what gets signed

The AS constructs:

```text
protected_header = Base64URL({"alg":"PS256","kid":"K1","typ":"at+jwt"})
payload = Base64URL({"iss":"https://id.example.test","aud":"orders-api",...})
signing_input = ASCII(protected_header + "." + payload)
```

KMS supports **RAW** mode (provider hashes) and **DIGEST** mode (accepts a SHA-256 digest). Describe both valid ways to produce a PS256 signature without double-hashing, and explain why RSA-PSS parameters must match JWA. Do not switch to `alg=RS256` just to "test."

### Exercise F — ES256 DER vs JOSE

KMS signs with P-256 and returns an ASN.1 DER signature, causing compact JWS ES256 verification at the RS to fail. What conversion is required? Why must you never blindly slice 64 bytes? Write negative tests covering `r`/`s` zero-padding and signature length.

### Exercise G — `kid` mismatch

The AS sets header `kid=K1`, while KMS alias `current` now points to K2. RS only trusts public keys K1 and K2 and verification fails. Design **atomic signer/key mapping**, prepublishing, canary rollouts, and version pinning.

### Exercise H — Planned rotation

Access JWT max TTL is 15 minutes, JWKS cache TTL is 5 minutes across two regions with small permitted clock skew. Map out the sequence **prepublish K2 -> switch signing -> K1/K2 verify overlap -> retire K1** and define tests across every region. Do not assume "waiting exactly 15 minutes is enough" while caches, offline consumers, and clock skew exist.

### Exercise I — Emergency compromise

K1's private bytes leaked; KMS key K1 is disabled, yet RS still caches K1 public. Under what conditions can forged tokens signed by the attacker still pass RS checks? Draft a runbook for emergency distrust, cache invalidation, reissuance/revocation, and monitoring.

### Exercise J — Access vs refresh tokens

An architecture uses an HSM to sign access JWTs while opaque random refresh tokens are stored raw in a database. Identify:

- Risks of raw refresh token storage and logging.
- Token digest/lookup HMAC vs encryption at rest.
- Rotation, family state, and reuse detection.
- Why signing JWTs in an HSM **does not revoke refresh tokens**.

### Exercise K — Envelope encryption

KMS `GenerateDataKey` returns both a plaintext DEK and an encrypted DEK. Diagram the AES-GCM DB encryption flow and explain why the DEK **still enters application memory** despite a non-exportable KEK; specify key/nonce uniqueness, AAD, and data-key lifecycle controls.

### Exercise L — Client assertions

A confidential OAuth client uses `private_key_jwt`, keeping its private key in a client-owned HSM. Does the AS need `Sign` permission on the client's key? Which key does the AS use to verify assertions? How must `iss`/`sub`/`aud`/`exp`/`jti` and the client's registered algorithm be validated?

### Exercise M — DPoP and KMS

A client wants to call a remote KMS on every HTTP request to sign DPoP proofs. Discuss key custody, p95 latency, client attestation, key thumbprint binding, `htu`/`htm`/`ath`/`jti`/nonce/replay defenses, and rotation. Why can a validly signed proof **still be rejected by RS**?

### Exercise N — Compliance verification

A provider advertises "HSM-backed FIPS compliant." List what you must verify: exact module/version/mode, key types/approved operations, tenant isolation, import/export, custody, auditing, region, SLA, and documentary evidence. Why does module certification not prove AS scope/consent policies are enforced?

### Exercise O — Failover race

Region A KMS fails; the AS fails over to K2 in Region B. Node AS-1 updates to `kid=K2`, while node AS-2 still emits `kid=K1` in headers while calling the new signing key. Design integration tests to catch this mismatch, transaction-level signer config pinning, and rollout coordination.

### Exercise P — KMS signing oracle

Successful `KMS.Sign` calls hit 10,000 in an hour while AS issuance audits record only 2,000 approved tokens. Outline an investigation plan **without jumping straight to compromise**: retries/amplification, audit lag, authorized non-token uses, malicious `Sign` principals, duplicate recording, and shared-purpose keys.

### Exercise Q — Classifying API errors

A token validly signed by KMS K1 gets a 403 from the RS. Why shouldn't you blame the HSM? Distinguish **signature/key errors (401)** from **missing scope/tenant policy (403)** and **KMS signing outages at the AS (issuance error)**.

### Exercise R — Production design review

Write a one-page design review covering **issuer, token types, signing algorithm/key size, key origin, IAM, public JWKS, key rotation, revocation architecture, KMS availability, DR, monitoring, security tests, and incident owners**. Define clear PASS criteria for every item.

## 28. Production checklist: HSM/KMS for token security

### 28.1. Scope, key purpose, and threat model

- [ ] Documented **data flows and trust boundaries**: AS -> KMS/HSM -> JWKS -> RS, client -> token endpoint, and refresh/revocation state.
- [ ] Defined which keys serve **JWT JWS signing, JWE decryption, envelope encryption, HMAC lookup, client assertions, and DPoP/mTLS**.
- [ ] HSM and KMS are not treated as mutually exclusive labels; selection matches custody, IAM, availability, and compliance needs.
- [ ] Threat model covers **private-key leaks, `Sign` credential abuse, JWKS key substitution, token theft, and business authorization bypass**.
- [ ] Documented cryptographic strength, key size, and algorithm policy per token profile.
- [ ] No unreviewed key reuse across purposes, and no shared signing keys across dev/test/prod.

### 28.2. Key generation and custody protection

- [ ] Private signing keys are generated inside an **approved KMS/HSM** meeting key origin and non-exportability requirements.
- [ ] Verified actual key properties; never assumed non-exportability from an "HSM-backed" label.
- [ ] No private PEMs, API keys, HSM PINs, refresh tokens, or KMS credentials committed to git or CI.
- [ ] Policies, audits, and approvals exist for backup/restore, key import/export, and deletion windows.
- [ ] RSA modulus / EC curve / HMAC length complies with both JOSE and organizational security policy.
- [ ] Verified that the provider genuinely supports exact algorithms like `PS256`/`ES256` and their output formats.
- [ ] Non-exportable key/object attributes, service permissions, and admin paths passed security review.

### 28.3. IAM and signing operations

- [ ] Only the AS issuer/signer workload may call `Sign` on the **exact approved key version**.
- [ ] RSs, CI pipelines, support accounts, and application developers lack production `Sign` or private-key access.
- [ ] Key policy constrains IAM principals, operations, environments, and tenant/issuer boundaries.
- [ ] Separation of duties and approvals protect key policies, signer grants, alias mappings, and deletion.
- [ ] Signing services do not expose arbitrary-input `Sign` APIs to untrusted callers.
- [ ] AS verifies **client authentication, grant, user/MFA/consent, scope, and audience** prior to signing.
- [ ] User requests cannot select `alg`, KMS resource paths, or JOSE `kid` outside trusted registries.
- [ ] Short-lived workload identities/temporary credentials are used, rotated, and audited.
- [ ] KMS operation audits correlate with AS issuance decisions without exposing raw tokens.

### 28.4. JOSE/JWKS verification

- [ ] JWS Signing Input is generated by a JOSE library with exact byte framing and encoding.
- [ ] KMS RAW vs DIGEST mode is verified; zero double-hashing.
- [ ] RSA-PSS hash/MGF/salt parameters match `PS256`; no RS256/PS256 mixing.
- [ ] ECDSA signatures are converted DER <-> JOSE raw `R||S` when required by the provider.
- [ ] Header `kid` <-> immutable key version <-> public JWK remain consistent.
- [ ] Public JWKS publishes only public keys; zero symmetric secrets or private key parameters.
- [ ] RS fetches JWKS solely from **trusted issuer registrations**, never honoring arbitrary `jku`/`x5u` headers.
- [ ] RS pins allowed `alg`, key type, key usage, key length/curve, and issuer namespace.
- [ ] RS rejects `alg=none`, HS<->RSA confusion, wrong curves, untrusted `kid`s, and unsupported critical headers.
- [ ] RS enforces `iss`/`aud`/`typ`/`exp`/`nbf`, scope, tenant, and resource-level authorization.
- [ ] OIDC ID tokens are not accepted as OAuth access tokens; refresh tokens are never sent to RSs.

### 28.5. Rotation, revocation, storage, and crypto agility

- [ ] K2 public key is **prepublished** before AS switches signing to K2.
- [ ] K1 remains verify-only strictly within a bounded planned rotation overlap, then trust is retired.
- [ ] Emergency compromise runbook can distrust K1 across **all RSs, regions, and caches**.
- [ ] Token revocation (RFC 7009/introspection/denylist) is **never conflated** with key rotation.
- [ ] AS/RS enforce defenses against stale grants and refresh replay per security objectives.
- [ ] Envelope encryption KEK/DEK custody is explicit; plaintext DEK memory exposure is managed if applicable.
- [ ] Opaque/refresh token storage uses high-entropy randomness and purpose-appropriate digest/encryption strategies.
- [ ] Signing keys are never reused as DB KEKs/DEKs or token lookup digest secrets.
- [ ] Old algorithm deprecation windows enforce deadlines and no-downgrade tests.

### 28.6. Availability, resilience, and observability

- [ ] Peak/p95/p99 `Sign` latency, throughput/quotas, network costs, and KMS/HSM capacity are measured.
- [ ] KMS/HSM 403s, 429s, timeouts, outages, and session exhaustion **fail closed**.
- [ ] Zero hardcoded/local insecure signer fallbacks when the key service fails.
- [ ] DR plan covers **signing keys, JWKS mappings, AS grant/revoke state, client registrations, and audits**.
- [ ] Multi-region deployments enforce issuer/key ID consistency and explicit key residency.
- [ ] Canary key rotation, cache refresh, disabled-key handling, and approved failover are tested.
- [ ] Key policy changes, unexpected `Sign` principals, and KMS–issuance audit mismatches are monitored.
- [ ] Logs, APM traces, and CI artifacts exclude raw JWTs, PII-bearing signing inputs, refresh/access tokens, keys, PINs, and secrets.
- [ ] Unit, component, integration, E2E, and security negative tests run using test-only keys.
- [ ] Named owners exist for key lifecycle, rotation approval, emergency disablement, and incident communication.

## 29. Self-check questions

**1. Are HSM and KMS always mutually exclusive technologies?** No. A KMS is a service/policy/API management layer that can use an HSM underneath to protect and execute keys.

**2. What does an HSM guarantee?** Properly configured and operated HSMs provide protected key operations and hardware boundaries, but cannot guarantee correct JWT issuer claims or business authorization.

**3. Is any key inside an HSM automatically non-exportable?** Not by default. You must check key origin, object attributes, export/wrap/backup APIs, and provider assurances.

**4. Does every KMS use an HSM certified to a specific standard?** Never assume so; check exact tiers, modules, modes, and certifications.

**5. Are a KMS `Sign` key ID and a JOSE `kid` identical?** Not necessarily. Maintain a trusted registry mapping `kid` to an exact key version and public JWK.

**6. Why shouldn't an RS have the AS's `Sign` permission?** An RS only needs to verify with the public key; granting signing rights expands blast radius if an RS is compromised.

**7. Does a non-exportable key prevent an attacker from abusing `Sign`?** No. Anyone holding signing credentials can still abuse KMS as a signing oracle.

**8. Does KMS validate whether `scope=orders:read` is authorized?** Not by default. AS/application authorization policy must establish claims prior to calling `Sign`.

**9. Why does a JWT signed with K1 need a public JWKS?** So RSs/RPs can verify signatures using public keys published by a trusted issuer without holding the private key.

**10. Does `kid` alone prove a token was signed by the true issuer?** No. It is only a selector inside a trusted key set; signature, issuer, and audience must still be verified.

**11. Should an RS fetch arbitrary `jku` URLs from unverified JWTs?** No. That introduces key substitution, SSRF, and token exfiltration risks.

**12. What does `PS256` mean?** RSA-PSS using SHA-256 and JWA-specified PSS parameters.

**13. How do KMS RAW and DIGEST modes differ?** In RAW mode the provider hashes the message; in DIGEST mode the caller supplies a precomputed profile-matching digest. Mixing them causes double hashing or mismatches.

**14. Why must a DER-encoded ECDSA signature from KMS be converted to JOSE?** JWS ECDSA specifies fixed-length raw `R||S` encoding rather than standard ASN.1 DER.

**15. Do RSA-2048 and RSA-3072 provide the same classical strength?** No. RSA-2048 corresponds roughly to 112 bits of classical strength, while RSA-3072 corresponds roughly to 128 bits under standard estimates.

**16. Does HMAC HS256 require an HSM?** Hardware/managed symmetric keys can be used per threat model, provided the secret has ≥256 bits of true entropy; remember that any RS holding the secret can also sign.

**17. How can KMS help with opaque tokens?** Protecting token store/lookup HMAC keys, data-encryption keys, and service secrets; asymmetric JWT signing keys are not required for opaque tokens.

**18. Does KMS encryption alone protect refresh tokens from replay?** No. Refresh tokens require rotation, reuse detection, grant/family state, and revocation.

**19. Does envelope encryption guarantee plaintext DEKs never enter RAM?** No. Many APIs return plaintext DEKs to the workload; address that in your threat model and key/memory lifecycle.

**20. Can a KMS KEK and a JWT signing private key be shared?** They should not; key purposes and blast radii are distinct.

**21. If AS key K1 is disabled in KMS, can RS still accept tokens forged with a leaked K1?** Yes, if RS still trusts public K1; you must execute emergency verifier distrust.

**22. What must happen before AS switches signing to K2 in a planned rotation?** Prepublish public K2 to the trusted JWKS and verify verifiers can resolve K2.

**23. Does key rotation replace individual token revocation?** No. Rotation manages key trust; per-token or grant revocation tracks authorization state.

**24. Why can a mutable `current` alias cause bugs?** If the alias shifts to K2 while JWT headers still carry `kid=K1`, signature verification and public key selection diverge.

**25. Should KMS `Sign` timeouts fall back to local HS256?** Not unless explicitly approved by security policy; otherwise it is a cryptographic downgrade.

**26. Does a KMS outage at the AS force RSs to stop verifying existing JWTs?** Not necessarily. RSs can keep verifying with cached trusted public keys, subject to compromise, expiry, and revocation policies.

**27. Why is DR more than recovering the key material?** You must also restore issuer/client registrations, grant/revocation state, refresh families, JWKS mappings, and trust policies.

**28. Does FIPS certification on a crypto module prove an API won't leak another tenant's data?** No. Business authorization and OAuth claims policies live at higher layers.

**29. Can KMS act as a signing oracle without leaking private keys?** Yes, if key policies grant `Sign` too broadly or a signer service signs arbitrary inputs.

**30. Is mocking IAM `Sign` denials in unit tests sufficient?** No. You must run integration tests against real test keys, principals, and deployed sandbox policies.

**31. Why shouldn't JWS Signing Inputs be logged?** They contain the protected header and base64url claims, which may include subjects, tenants, PII, or sensitive context.

**32. May the AS issue a JWT while MFA is still pending just because the HSM signed cleanly?** No. Authentication and authorization assurance gates must pass before issuance.

**33. Can OIDC ID tokens, OAuth access tokens, and client assertions share one key?** Depending on provider/policy, tokens still require purpose, issuer, audience, and claim separation; separate keys when risk warrants.

**34. Is a DPoP proof key the same as an AS token-signing key?** No. DPoP uses a client-held sender key for request binding; AS keys belong to the issuer.

**35. What causes an RS to reject a valid K2 token when it lacks public K2?** A JWKS/rotation propagation gap, not invalid JWT claims.

**36. If RS returns 403 on a valid KMS-signed token, is the HSM broken?** Not necessarily; it typically indicates missing scopes or resource/tenant authorization policy denial.

**37. Why reconcile KMS Sign operations against AS issuance logs?** To spot unauthorized signing outside approved issuance flows, abuse, or audit blind spots.

**38. Beyond security, what must be measured when choosing HSM vs KMS?** Algorithm support, p95/p99 latency, quotas/throughput, HA/DR, operational skills, residency/region, TCO, and compliance.

**39. Does a managed KMS satisfy every data sovereignty requirement?** No. Verify key residency, replication boundaries, service controls, and contractual terms.

**40. What defines success for an HSM/KMS architecture?** Keys are created, held, and used strictly for their intended purposes and roles; only the AS mints valid tokens while RSs verify and authorize properly; and rotation, revocation, outages, and compromises are contained and recovered per policy.

## 30. Standards and reference documentation

These references explain foundational principles, **not a substitute for version-specific guidance from your KMS/HSM provider**:

- **OASIS PKCS #11 Cryptographic Token Interface:** API/object attributes, key operations, sessions, and hardware cryptographic token integration.
- **NIST SP 800-57 Part 1 — Recommendation for Key Management:** key management lifecycle, strength, key usage, recovery, and policy.
- **NIST SP 800-131A — Transitioning the Use of Cryptographic Algorithms and Key Lengths:** algorithm migration and key strength guidance.
- **NIST SP 800-38D — Recommendation for Block Cipher Modes of Operation: GCM and GMAC:** AEAD, IV/nonce uniqueness, and authentication tags.
- **FIPS 140-3 — Security Requirements for Cryptographic Modules:** evaluating module cryptographic boundaries and assurance within certified scope.
- **RFC 7515 — JSON Web Signature (JWS):** protected headers, signing inputs, and signature verification.
- **RFC 7516 — JSON Web Encryption (JWE):** CEKs, content encryption, key management, and compact serialization.
- **RFC 7517 — JSON Web Key (JWK):** JWK/JWKS, `kid`, `kty`, key use, and operations.
- **RFC 7518 — JSON Web Algorithms (JWA):** HS/RS/PS/ES, modulus/key rules, and JOSE signature encoding.
- **RFC 7519 — JSON Web Token (JWT):** token structure and registered claims.
- **RFC 8037 — CFRG Elliptic Curve Algorithms for JOSE:** EdDSA/OKP keys in JOSE.
- **RFC 7638 — JSON Web Key Thumbprint:** deterministic public key identification and key binding uses.
- **RFC 8725 — JWT Best Current Practices:** key trust, algorithm confusion, token typing, and validation practices.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** `at+jwt`, `iss`, `aud`, `scope`, and RS validation.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** grants, token endpoint, client authentication, and scopes.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token theft, refresh rotation, protected grants, and OAuth security guidelines.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking access/refresh tokens and grant semantics at the AS.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` status, caller authentication, and token-state lookup.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** client JWT assertions and registered key trust.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** TLS client identity and sender constraints.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-held signing keys, proof JWTs, and request binding.
- **OpenID Connect Core 1.0 / Discovery 1.0:** ID tokens, issuer/client validation, JWKS/discovery, and OP/RP roles.
- **OWASP Key Management Cheat Sheet:** key generation/storage/distribution/rotation, access controls, and secure operations.
- **OWASP JSON Web Token Cheat Sheet:** JWT signing/verification, storage, key policies, token theft, and algorithm confusion.
- **Spring Security OAuth2 Resource Server documentation:** JWT/opaque introspection, issuer/audience/claims validation, and scope authorization.
- **Spring Authorization Server documentation:** token issuance, authorization persistence, `JWKSource`/token customizers, and extension points.
- **Nimbus JOSE + JWT documentation:** JWS/JWE/JWK/JWKS, key selection, signer/verifier interfaces, and JOSE signature encoding.

**Conclusion:** **HSM and KMS are not a mechanical either-or choice.** An HSM provides a **cryptographic hardware boundary** when properly configured and operated; a KMS provides **key lifecycle management, IAM, APIs, auditing, and availability**, often backed by HSMs underneath. For OAuth 2.0/OIDC, a sound architecture keeps **AS signing via non-exportable private keys in KMS/HSM** while publishing public JWK/JWKS from a trusted issuer so **RSs only verify**. Yet **key custody never replaces claim and authorization policies**: tokens still require validation of `iss`, `aud`, `typ`, `exp`, `scope`, client/tenant/resource checks, sender binding, and revocation where needed. Choose based on your threat model, verify algorithms and assurance, guard `Sign` as a privileged operation, manage aliases/`kid` and rotations cleanly, measure KMS latency and HA, test DR, and maintain an emergency distrust runbook for compromised keys. Done properly, KMS/HSM becomes **one trustworthy control layer across the entire token lifecycle**, rather than a black box expected to solve every security problem on its own.
