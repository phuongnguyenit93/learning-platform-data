# Keys Used for Encryption

Suppose an Authorization Server (AS) issues an **access token** for Payroll API. The token contains `sub`, `aud`, `scope`, `exp`, and internal details that the enterprise does not want appearing in plaintext across intermediate systems. One solution is **encrypting the token** before sending it to the Resource Server (RS). Yet a more important question than "AES or RSA?" is: **who holds which key, what is each key used for, who can decrypt, what happens to old tokens when keys change, and is encryption enough to prove the issuer?**

That is the subject of **"Keys Used for Encryption"** in the **Token encryption** chapter of module **Security Token Security Fundamentals**. The lesson focuses on **encryption keys in the OAuth 2.0/OIDC token lifecycle**, specifically **JSON Web Encryption (JWE)**, managing **Content Encryption Keys (CEK)** and **Key Encryption Keys (KEK)**, the AS–client–RS trust model, KMS/HSM, key rotation, decryption boundaries, preventing key leakage, token theft, and replay.

**Overarching principle:** *Encryption keys protect confidentiality of token contents; signing keys protect authenticity and integrity tied to the signer's identity. Both objectives are related yet never substitute for one another.* Even when a token is encrypted, the RS must still validate **issuer, audience, expiry, scope, and data-access permissions**, as well as design **revocation and sender-binding** when the threat model demands it.

## 1. Starting from the Need: What Does Token Encryption Protect?

JWTs are commonly used as **JWS (JSON Web Signature)**. A JWS payload is **Base64URL-encoded**, *not secretly encrypted*. Anyone holding the token can read the payload, even though they cannot modify it and keep a valid signature.

~~~text
JWS compact (typically 3 parts):
  BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)

Payload contents are readable after Base64URL decode.
Signature checks integrity and issuer key, NOT hiding contents.
~~~

**JWE (JSON Web Encryption)** is used to **encrypt contents** so that one or more authorized recipients can decrypt according to the appropriate algorithm/key management. A JWE in compact serialization typically has **5 parts**:

~~~text
BASE64URL(protected-header).
BASE64URL(encrypted-key).
BASE64URL(initialization-vector).
BASE64URL(ciphertext).
BASE64URL(authentication-tag)
~~~

In some algorithms (such as `alg=dir`), the `encrypted-key` field in compact JWE **can be empty** because the CEK is supplied directly. **Never conclude a JWE is corrupted just because that segment is empty**; the decryptor must validate the permitted `alg`/`enc`.

### When Is Encrypting an Access Token Useful?

| Situation | Primary Risk | What Encryption Helps With | What Encryption Does Not Solve |
|---|---|---|---|
| Token passes through proxies/gateways that may log headers | Sensitive claims read from token | Hides payload if proxy lacks decryption key | Proxy can still steal the **bearer token string** and reuse it |
| Client receives token while only target API needs to read claims | Client should not inspect RS-private data | AS encrypts for RS; client holds an opaque-to-itself token | Client can still forward/replay the token if Bearer |
| Multi-tenant service | Tenant claims leak if trust boundaries blur | Key separation narrows exposure scope | Does not solve tenant/object authorization |
| Token stored in storage/backups | Someone reading storage copies inspects contents | Encryption at rest/JWE aids confidentiality | Does not replace access control, TTL, revocation, backup retention |
| Token issued on internal TLS network | Read in transit | TLS protects the channel; JWE hides contents at intermediaries | JWE does not replace TLS authentication/transport |

**Do not assume every access token must be JWE.** An AS-issued **opaque token** also hides claims from clients while RS uses introspection; a short **JWS** with minimal claims over TLS can also suffice for certain threat models. Choose token format based on **who needs to read what, authority to validate tokens, and revocation timelines**, not "the more encryption the better."

## 2. Distinguishing Signing Key, Encryption Key, CEK, and KEK

This is the area most prone to confusion when operating an Authorization Server.

| Key / Artifact | Primary Role | Who Needs It? | Should It Be Shared Broadly? |
|---|---|---|---|
| **Signing private key** | Sign JWS so receivers verify origin and integrity | Kept secret by AS/issuer | **No**; RS needs only public verification key |
| **Verification public key** | Verify JWS signature | RS/RP can fetch from trusted JWKS | **Can be public** by design |
| **CEK — Content Encryption Key** | Encrypt **plaintext of one JWE** using `enc` algorithm | Party performing content encryption and recipient after recovering CEK | **No**; typically generated fresh per JWE |
| **KEK — Key Encryption Key** | Wrap/unwrap CEK via key wrap or key management | AS/RS or KMS/HSM depending on topology | Strictly protected via key handles/policies |
| **Recipient public encryption key** | Used by AS to encrypt/wrap CEK sent to RS | AS needs trusted public key | **Can be public**, yet origin and purpose must be verified |
| **Recipient private decryption key** | RS decrypts CEK/JWE | Authorized RS or KMS/HSM | **Never** distribute to clients/gateways not meant to decrypt |
| **Direct symmetric encryption key** | With `alg=dir`, same key serves as CEK to encrypt and decrypt | Authorized AS and RS | **Very restricted**: anyone holding the key can decrypt and forge authenticated ciphertexts |
| **Token storage encryption key** | Encrypts refresh/access tokens persisted in client/BFF DB | Client/BFF or KMS | Distinct from protocol-level JWE encryption keys |

**CEK differs from KEK:** CEK is used for **content encryption** (e.g., AES-256-GCM); KEK is used to **protect the transport/storage of the CEK** (e.g., RSA-OAEP-256 or AES Key Wrap). This is the **envelope encryption** pattern.

### Why Not Use the Same Key for Everything?

One key used simultaneously to:

- Sign access tokens.
- Encrypt refresh tokens in the database.
- Decrypt JWE access tokens.
- Encrypt logs, cookies, or emails.

...greatly expands the blast radius of a single key compromise, complicates rotation, and invites **key/algorithm confusion** bugs. Partition keys by **purpose, issuer, recipient, environment, tenant (if needed), and cryptoperiod**.

**Example key naming convention (administrative labels only, not secrets):**

~~~text
as-prod / access-token-signing / sig-v4
rs-payroll-prod / access-token-decryption / enc-v3
bff-payroll-prod / refresh-token-at-rest / store-v2
rs-invoice-prod / access-token-decryption / enc-v6
~~~

Never treat a key name as security evidence. **KMS/HSM permissions** determine which workload can invoke `Encrypt`, `Decrypt`, `WrapKey`, `UnwrapKey`, or signing.

## 3. JWE Has Two Algorithm Groups: `alg` and `enc`

A JWE protected header typically has two distinct parameters:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "payroll-enc-2026-11",
  "typ": "at+jwt",
  "cty": "JWT"
}
~~~

This is an **illustrative protected header** for a **nested JWS-in-JWE access token** in a matching profile. A non-nested token has different requirements; `cty=JWT` is used when the inner payload is another JWT. `typ=at+jwt` can express the access token profile when applying **RFC 9068**, yet must match the profile agreed by AS/RS.

| Header | Role | Notes |
|---|---|---|
| **`alg`** | How CEK is managed/transported: direct, key wrapping, key agreement... | Not the payload encryption algorithm |
| **`enc`** | Authenticated encryption algorithm for JWE **content** | Selected from approved allowlist, e.g., `A256GCM` |
| `kid` | Key hint for resolver to locate right key version | **Not authentication**: attacker can edit header before verification |
| `typ` | Token/protocol profile type | Do not rely on `typ` name alone to deem a token valid |
| `cty` | Payload content type; `JWT` for nested JWT | For nested JWT, verify exact layers per profile |

### Common `alg` Algorithms

| `alg` | Mechanism | Who Holds Keys and Design Impact |
|---|---|---|
| **`dir`** | CEK is a pre-shared symmetric key used directly | AS and RS must hold the exact-size shared secret; tight rotation/permissions needed |
| **`A256KW`** | AES Key Wrap with symmetric KEK wrapping CEK | Keep KEK secret; content uses separate CEK |
| **`RSA-OAEP-256`** | RSA-OAEP with SHA-256 encrypting/wrapping CEK | AS uses RS public key; RS holds private key |
| **`ECDH-ES`** | ECDH key agreement deriving CEK directly per spec | AS creates ephemeral key; RS needs recipient private key |
| **`ECDH-ES+A256KW`** | ECDH derives key-wrapping key then wraps CEK | Supports key agreement and content key separation |

**Avoid `RSA1_5`** (RSAES-PKCS1-v1_5) in new JWE designs due to padding-oracle risks; do not widen allowlists to accept deprecated algorithms merely because legacy tokens have not migrated. Older SHA-1 `RSA-OAEP` may violate modern security policies; prefer modern agreed suites supported by libraries.

### Common `enc` Algorithms

| `enc` | Meaning | Operational Requirements |
|---|---|---|
| **`A128GCM`** | AES-128-GCM authenticated encryption | 128-bit CEK, unique nonce/IV per key |
| **`A256GCM`** | AES-256-GCM authenticated encryption | 256-bit CEK, typically 96-bit IV, 128-bit auth tag per JWE profile |
| **`A128CBC-HS256` / `A256CBC-HS512`** | Combined AES-CBC and HMAC per JWE specification | Must use safe JOSE library; never hand-assemble CBC + HMAC |

For new deployments, **AES-GCM via a vetted JOSE/JCA library** is usually a sound choice when policy and compatibility allow. **Never invent custom encryption schemes** from AES-CBC, ad-hoc tag concatenation, or unverified tags.

### `alg` Cannot Replace `enc`

~~~text
Header: alg = RSA-OAEP-256
        enc = A256GCM

Meaning:
  AS generates CEK suitable for A256GCM.
  AS uses RSA-OAEP-256 with recipient public key to wrap CEK.
  AS encrypts JWT content with CEK using A256GCM.
  RS uses private key to unwrap CEK, then AEAD-decrypts content.
~~~

Do not call `RSA-OAEP-256` "the algorithm encrypting the entire JWT payload." In standard JWE, RSA **protects the CEK**; bulk content is encrypted with **symmetric authenticated encryption**.

## 4. How CEK and KEK Flow Through a JWE Lifecycle

~~~mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant KMS as Key Service / KMS
    participant Client as OAuth Client
    participant RS as Payroll API
    AS->>AS: Build access-token claims and apply profile
    AS->>AS: Sign JWT with signing key (if nested JWS)
    AS->>AS: Generate random CEK for JWE
    AS->>KMS: Wrap CEK with recipient management key
    KMS-->>AS: Encrypted CEK / key-agreement output
    AS->>AS: AEAD encrypt payload with CEK, IV, and protected AAD
    AS-->>Client: Compact JWE (5 segments)
    Client->>RS: Authorization: Bearer <encrypted-access-token>
    RS->>RS: Check JOSE protected header and key policy
    RS->>KMS: Unwrap/decrypt CEK with private/KEK key
    KMS-->>RS: CEK or plaintext per KMS design
    RS->>RS: AEAD decrypt + verify authentication tag
    RS->>RS: Verify nested signature if profile requires
    RS->>RS: Check iss, aud, exp, nbf, scope, and business permissions
    RS-->>Client: Return result if all checks pass
~~~

The diagram shows the **envelope encryption model** without requiring KMS to export raw CEKs into the application: KMS/HSM can **execute cryptographic operations and return handles/plaintext per the product's security boundary**. If a CEK must reside in RAM, bound its lifetime, never log it, and avoid unnecessary copies.

### Technical Steps with `RSA-OAEP-256` + `A256GCM`

1. RS generates an encryption key pair, keeping the **private key** inside a protected KMS/HSM/keystore.
2. RS/tenant publishes its **public encryption key** via a channel trusted by AS, mapped cleanly to issuer, recipient, and `kid`.
3. AS generates a **random 256-bit CEK** for content cipher `A256GCM`.
4. AS wraps the CEK using **RS's public key** via `RSA-OAEP-256`.
5. AS generates a profile-compliant **IV/nonce**, encrypts content with CEK/AES-GCM, and binds the **protected header as AAD**.
6. AS returns the JWE to the client; lacking the private key, the client **cannot read claims**.
7. RS uses its private key to unwrap the CEK, verifies the **authentication tag**, decodes claims, validates inner JWT/JWS if present, and enforces full security policy.

**Never decrypt JWE at an API gateway and forward raw claims via unprotected headers**, unless the architecture has clear trust boundaries, mTLS between gateway and backend, header stripping/rewriting, and authorization/integrity policies. Otherwise, an attacker could inject `X-User-Role: admin` straight into the backend.

## 5. Direct Symmetric Key (`alg=dir`): Simple yet Broad Trust Scope

With `alg=dir`, AS and RS share a pre-shared symmetric key directly as the CEK. For `enc=A256GCM`, the key must be **256 bits (32 bytes)**.

~~~json
{
  "alg": "dir",
  "enc": "A256GCM",
  "kid": "shared-as-payroll-v3"
}
~~~

Pros:

- No per-token RSA/ECDH key management overhead.
- Fast encryption/decryption and easy coordination in tightly controlled environments.
- No wrapped-CEK size overhead.

Major cons:

- **Every entity holding the shared secret can decrypt tokens.** With direct AEAD, any party holding the same key can also **forge valid ciphertexts/tags**; hence encryption cannot replace **AS signatures** as issuer proof.
- Sharing secrets across many RSs/tenants increases blast radius and blurs privilege separation.
- Rotation requires coordinating both AS and RS; if one RS is compromised, the shared secret can expose other RSs.
- The key cannot be published in a public JWKS. `kty=oct` carries secret material and must never be exposed on public endpoints.

### When Is `dir` Reasonable?

A small internal system with **one AS and one RS**, strict secret distribution, key versioning, a sound AEAD library, and a threat model accepting the shared-secret boundary. Even then, if proving only the AS issued the access token is needed, an **inner JWS inside JWE** or explicit origin authentication may be necessary.

### When Should Shared-Secret Be Avoided?

- Multiple organizations/tenants not sharing a trust boundary.
- An RS must not be able to forge tokens appearing to come from the AS.
- Need to publish encryption keys to AS while keeping decryption private keys exclusively at RS.
- Need independent per-recipient rotation with security teams gating KMS/HSM permissions per workload.

In these cases, **public-key encryption/key agreement** per recipient provides cleaner trust boundaries.

## 6. Asymmetric Recipient Keys: Public to Encrypt, Private to Decrypt

With `RSA-OAEP-256` or an appropriate ECDH-ES scheme, the **recipient RS** holds the private key, and **AS uses a verified public key** to encrypt/wrap the CEK.

~~~text
AS:
  trusted recipient public encryption key (RS Payroll)
  AS signing private key (signing only)

Client:
  encrypted access token (Bearer)
  NO Payroll private decryption key

Payroll RS:
  Payroll private decryption key / KMS decrypt permission
  AS public verification key (if signed JWT nested)
~~~

### Two Public Keys That Are Not Interchangeable

| Public Key | Used For | Where Does the Matching Private Key Live? |
|---|---|---|
| **AS signing public key** | RS verifies **AS signature** on JWS | **AS** keeps signing private key |
| **RS encryption public key** | AS **encrypts CEK for RS** | **RS/KMS** keeps decryption private key |

A JWKS may list multiple JWKs for distinct purposes, yet **`kid` and `use`/`key_ops` cannot substitute for trust relationships and algorithm allowlists**. RS/AS must select keys by **issuer, recipient, purpose, alg, and registration**, never "any key matching `kid`."

### Key Pairs and KMS Permissions

Ideally, RS holds **Decrypt/Unwrap** access via a key handle without **ExportPrivateKey** permission. AS obtains the recipient public key via trusted distribution and cannot read RS's private key. End clients need no private keys.

An attacker compromising the client can steal the bearer token string, yet **cannot decrypt its contents** without the recipient key. Even so, the attacker can still **replay the token** against Payroll API if RS accepts Bearer and the token remains unexpired. Confidentiality encryption **is not sender-constraining**.

## 7. Protected Headers, `kid`, and Key Confusion Risks

To decrypt a JWE, the library normally inspects the header to select a key. This is an attacker-controlled input **before the authenticated encryption tag is verified**.

### `kid` Is a Lookup Hint, Not Authority

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "payroll-key-v3"
}
~~~

An RS should:

1. Select keys only from a **preconfigured key ring** for Payroll RS/issuer/profile.
2. Compare `alg`/`enc` against an **allowlist**, rejecting unsupported algorithms even if requested by the header.
3. Bound `kid` length/format and prevent path traversal, SQL injection, or remote URL injection if resolvers look it up.
4. Never use `jku`/`x5u`/`jwk` inside tokens to auto-fetch or trust new public keys absent trust policy.
5. Verify the **AEAD tag** and, for nested JWTs, signature/issuer/audience before trusting any claim.

### Illustrative Key Substitution Attack

~~~text
Attacker supplies JWE header:
  kid = https://attacker.invalid/my-key.json

UNSAFE decryptor:
  downloads key from arbitrary kid URL
  picks algorithm from header without allowlist
  trusts claims once decryption succeeds

SAFER decryptor:
  kid indexes only internal key ring for trusted recipient
  alg/enc pinned by registration/policy
  unknown key -> reject, no remote fetch
~~~

**Successful decryption is not enough to conclude "token was validly issued by AS,"** especially if a content encryption key is shared across parties. If the token profile requires issuer authentication, verify the **inner JWS signature inside JWE** or an equivalent cryptographic origin guarantee.

### Public JWKS Must Never Contain Symmetric Secrets

~~~json
{
  "kty": "RSA",
  "kid": "payroll-enc-public-v3",
  "use": "enc",
  "alg": "RSA-OAEP-256",
  "n": "<public-modulus-redacted>",
  "e": "AQAB"
}
~~~

This is an **illustrative public key JWK**. It omits `d`/`p`/`q` private RSA parameters. For symmetric JWKs `{"kty":"oct","k":"..."}`, field `k` is **secret key material** and **must never** be published on an unprotected JWKS.

### Key Rotation and `kid`

`kid` must distinguish **key versions** that are active, decrypt-only, or retired; never treat it as a secret. When a new key is published, AS begins using the new `kid`, while RS may need to keep the old private key temporarily **to decrypt unexpired JWEs**. Retention sizing is examined in the rotation section.

## 8. AES-GCM: Nonce, Authentication Tag, and Key Reuse

**AES-GCM** is an **Authenticated Encryption with Associated Data (AEAD)** mode. It protects both:

1. **Confidentiality:** parties without the CEK cannot read plaintext.
2. **Symmetric-key integrity/authenticity:** parties without the CEK cannot forge valid ciphertexts/tags with practical probability when properly implemented.

However, **GCM does not prove AS identity** if multiple entities know the CEK. "Capable of producing valid ciphertext" and "AS is the RS's trusted issuer" are separate concepts.

### Nonce/IV Must Be Unique per CEK

In the JWE `A256GCM` profile, the IV is typically **96 bits (12 bytes)** and the authentication tag **128 bits (16 bytes)** per JOSE definitions. **Reusing the same IV under the same key in GCM is a critical flaw** that can break confidentiality and integrity.

~~~text
CEK = random 256-bit key K1

JWE #1:
  IV = N1
  Ciphertext, tag = AES-GCM(K1, N1, payload1, AAD1)

JWE #2:
  IV = N2, with N2 != N1 under K1
  Ciphertext, tag = AES-GCM(K1, N2, payload2, AAD2)

NEVER:
  reuse K1 + N1 for two different encryption operations
~~~

### Does Random IV Generation Guarantee 100% Uniqueness?

No. A 96-bit IV generated by a **CSPRNG** makes collision probability tiny at modest volume, yet does not mathematically guarantee uniqueness. With huge encryption counts **under the same key**, birthday collision risk rises. Policies must bound operations per key per standard/library/security-team guidance; under high throughput, use properly designed nonce allocation/counter schemes or a **fresh CEK per token** in envelope encryption to avoid IV reuse on the same key.

**Never use timestamps, user IDs, self-declared request IDs, or a constant like `000000000000` as IV** unless uniqueness is rigorously enforced. Timestamps easily collide across concurrent token-issuing workers.

### The Authentication Tag Is Mandatory

RS must **reject ciphertext if the tag is invalid**. Never return partially decrypted plaintext, never "try ignoring GCM errors," and never handle exceptions in a way that leaks plaintext bytes.

~~~text
Authenticated Decryption:
  parse JOSE header
  choose trusted key by policy
  recover CEK
  verify AES-GCM tag and protected AAD
  only if authenticated -> release plaintext to JWT parser
~~~

The JOSE protected header enters **Additional Authenticated Data (AAD)**, enabling detection of header tampering after encryption. Yet before tag verification, **never make authorization decisions from header values**; resolvers may consult headers only to locate keys inside a bounded allowlist.

### Encryption Does Not Replace TLS

JWE hides claims from certain intermediaries, yet **TLS remains mandatory** to protect bearer tokens in transit, stop MITM, authenticate server endpoints, and guard other credentials. An attacker unable to read a JWE payload can still **copy the raw JWE and replay it** if RS accepts Bearer.

## 9. Nested JWS-in-JWE: Authenticate Origin and Hide Claims

With **signed then encrypted**, AS:

1. Builds JSON JWT claims (issuer, subject, audience, scope, expiration...).
2. Signs JWT into a **compact JWS** using the **AS signing key**.
3. Places the compact JWS as the JWE payload and sets `cty=JWT` per nested JWT profile.
4. Encrypts JWE for recipient via **recipient encryption key/CEK–KEK flow**.
5. RS decrypts JWE, then **verifies the inner JWS signature** with the trusted AS verification key.
6. RS checks token profile and authorization.

~~~mermaid
flowchart TD
    Claims["AS: JWT claims iss/aud/sub/scope/exp"] --> Sign["AS sign -> JWS (signature)"]
    Sign --> Enc["AS encrypt JWS payload -> JWE (confidentiality)"]
    Enc --> Send["Client carries encrypted access token"]
    Send --> Dec["RS decrypt JWE with recipient key"]
    Dec --> Verify["RS verify inner JWS with AS signing public key"]
    Verify --> Policy["RS check iss/aud/exp/scope, sender binding and data permissions"]
    Policy --> Result["Allow or deny API request"]
~~~

### Why Doesn't Successful Decryption Prove the Issuer?

Suppose AS and RS share a **direct symmetric key**. RS can produce valid ciphertexts/tags because it holds the same key. Without a signature or separate issuer authentication, any compromised component holding that key could mint tokens accepted by another RS. Signing a JWS with an **AS-only signing key** establishes an independent origin proof.

Still, nested signing must be wired safely: **verify JWS using the key and algorithm pinned to the issuer**, not a key specified inside plaintext or JWE headers; verify `iss`, `aud`, `typ`/profile, `exp`, `nbf`, and any extra constraints.

### When Could Encryption Alone Suffice?

In a dedicated protocol with a **single key-ownership boundary** and strong integrity/authentication contracts, AEAD may participate in sender authentication. Yet **never apply this assumption by default to OAuth/OIDC JWT access tokens**: follow the token profile agreed by AS/RS. For **RFC 9068 JWT access tokens**, the profile's signing/validation rules still apply; encryption adds confidentiality without removing profile requirements.

### Signs of Token Substitution

~~~text
Attack:
  AS signed ID token (aud = client-web)
  Attacker presents it as API access token

Even if JWE decrypts and inner JWS verifies:
  RS MUST reject wrong token type/purpose/audience.

Other attack:
  JWE encrypted for Invoice API forwarded to Payroll API

Payroll:
  should not have Invoice recipient key;
  reject if unexpected key, issuer, audience or profile.
~~~

**Targeted encryption aids audience isolation**, yet **never replaces checking `aud`**. An RS may hold multiple keys operationally, and tokens can carry multiple recipients in JWE JSON serialization; authorization policy still decides whether the token targets that API.

## 10. Key Distribution: JWKS, KMS, HSM, and Secret Managers

A key is not safe just because it "lives in production." You must define **key-material paths, permitted operations per caller, auditing, and rotation**.

### Four Storage/Management Models

| Model | Suitable For | Risks / Controls Needed |
|---|---|---|
| **Environment variable / plain config secret** | Demos/labs or constrained environments | Leaks via process dumps, debug output, deployment manifests, CI logs; avoid hardcoding |
| **Secret manager** | Controlled distribution of symmetric keys/credentials | IAM/ACLs, versioning, lease/rotation, audit, app memory exposure |
| **KMS** | Encrypt/decrypt/wrap/unwrap via key handles and IAM | Service permissions, quota/latency, key policies, outages, ciphertext/key version semantics |
| **HSM** | Private keys/KEKs requiring hardware export restrictions and crypto ops | Algorithm support, throughput, HA clustering, key recovery, audit |

Public encryption keys can be published via **trusted JWKS, pinned certificates, or registration metadata**, yet systems must check **origin, trust anchor, and key purpose/algorithm**. An attacker-supplied public key is **not** a trusted recipient key merely because it is valid RSA JWK JSON.

### Separating Permissions by Service Principal

~~~text
AS service account:
  can read verified RS public encryption keys
  can sign with AS access-token signing handle
  can encrypt/wrap CEK to approved recipients
  cannot export RS private decryption key

Payroll RS service account:
  can unwrap/decrypt for Payroll encryption key
  can read AS public signing keys
  cannot sign token as AS
  cannot decrypt Invoice-only tokens

Invoice RS service account:
  can decrypt Invoice encryption key
  cannot decrypt Payroll-only tokens
~~~

Apply **least privilege and separation of duties** so one compromise does not disclose every token's contents.

### KMS Key Alias Differs from Key Version

Example:

~~~text
Alias:     payroll-jwe-decrypt-current
Version:   key-2026-10
New:       key-2026-11

AS encrypts new JWE to key-2026-11.
RS keeps key-2026-10 in decrypt-only state
until all valid JWE referencing it have expired.
~~~

An alias points to the current key, yet **older tokens were encrypted to a specific key version**. If an alias is repointed and the old version deleted immediately, RS cannot decrypt unexpired tokens. Maintain a **versioned keyring** and retirement schedule.

### Backup and Disaster Recovery

If a private encryption key is permanently lost, **existing JWEs encrypted to it cannot be decrypted**, absent another recipient or approved key backup. To recover:

- Use **KMS/HSM HA and governed backup/recovery** aligned with key-export policies.
- Drill DR decryption of older tokens and cross-region rotation.
- Never export plaintext private keys just for "easy backups."
- Maintain procedures to revoke/reissue valid tokens when a key must be dropped after an incident.

Avoid creating a single point of failure with a lone `private.pem` file on one pod.

## 11. Key Separation by Issuer, Resource, Tenant, and Environment

To scope keys cleanly, trace the trust model:

~~~text
Issuer (AS) -> token class -> recipient (RS) -> environment
               -> tenant/policy boundary (when needed) -> key version
~~~

| Partition Dimension | Why It Matters | Example |
|---|---|---|
| **Environment** | Prevent test/staging from decrypting production tokens | `payroll-prod-v3` separate from `payroll-test-v2` |
| **Recipient/RS** | Only target API reads claims | Payroll key separate from Invoice key |
| **Issuer/trust domain** | Avoid mixing keys from two OPs/ASs | AS-A token not automatically trusted by AS-B RS |
| **Token purpose** | Do not reuse refresh-token key as access-token JWE key | At-rest refresh key distinct from JWE access token |
| **Tenant** | Contain blast radius in high-isolation environments | Tenant A key distinct from Tenant B when policy requires |
| **Key version** | Rotate while still decrypting unexpired tokens | `enc-v3` active, `enc-v2` decrypt-only |
| **Algorithm use** | Avoid key confusion and cross-primitive reuse | Signing key distinct from encryption key |

**Not every user needs a dedicated key.** Per-user keys introduce disproportionate complexity in distribution, rotation, and availability. Choose granularity from **asset sensitivity, trust boundaries, compliance, and blast-radius SLOs**.

### Per-Audience JWE

If Invoice API and Payroll API use **separate private decryption keys**, AS can encrypt for each intended recipient; this narrows reading rights across unrelated APIs. Yet if a token issued with `aud=payroll-api` is mistakenly encrypted for Invoice API due to a mapping bug, successful decryption at Invoice **does not permit** ignoring the audience claim. Always check **`aud` exact match** for that RS.

### Does a Token Without a User Use Different Keys?

A `client_credentials` grant yields a service identity; access tokens may lack an end-user `sub`. Base encryption key selection on **recipient trust boundary and token profile**, not whether an end-user `sub` is present. Never share a single key across every microservice merely because tokens are M2M.

## 12. Key Lifecycle: From Creation and Activation to Safe Destruction

An encryption key has its own governance lifecycle, not just a `kid` string.

~~~mermaid
stateDiagram-v2
    [*] --> GENERATED: CSPRNG/KMS creates key
    GENERATED --> REGISTERED: Public key / trust metadata registered
    REGISTERED --> ACTIVE: AS begins encrypting with new key version
    ACTIVE --> DECRYPT_ONLY: Stop issuing new JWEs with this key
    DECRYPT_ONLY --> RETIRED: No valid tokens / decryption need remaining
    RETIRED --> DESTROYED: Deleted per policy and approval
    ACTIVE --> COMPROMISED: Suspected leak/breach detected
    DECRYPT_ONLY --> COMPROMISED: Leak detected
    COMPROMISED --> QUARANTINED: Disable usage, rotate key, investigate
    QUARANTINED --> DESTROYED: Per incident/retention policy
    DESTROYED --> [*]
~~~

This is an **illustrative operational model**, not a mandatory JWE state machine. Not every KMS natively exposes a `DECRYPT_ONLY` state; it can be implemented via AS/RS policies and key aliases/permissions.

### Ordered Rotation Sequence

1. **Generate new key version** via strong KMS/HSM/CSPRNG.
2. **Register and distribute public/recipient key** to AS over a trusted channel; for symmetric keys, distribute secret via secure IAM/secret manager.
3. **Deploy new decryption capability at RS** before or alongside AS switching encryption; verify with test vectors.
4. **Switch AS to encrypt with new key** (new `kid`); stop minting tokens with old key.
5. **Hold old key in decrypt-only state** until all associated valid tokens (accounting for expiry/grace/clock skew) have lapsed and operational needs are cleared.
6. **Remove public/active routing and retire old key**, purge cached key material, restrict legacy decrypt permissions.
7. **Audit/verify** no tokens are still issued with the old key, notify consumers, and complete destruction per policy.

### Estimating Old-Key Retention

Suppose:

~~~text
T_rotate = 12:00
Max access-token remaining lifetime at rotation = 15 minutes
Clock skew + propagation + processing budget = 2 minutes

Keep decrypt-only old key until at least 12:17
if token policy and service recovery contracts allow.
~~~

The 17-minute figure is an **example**, not a universal default. If **refresh tokens encrypted under that same key, long-lived tokens, encrypted backups, or queued messages** exist, retention may differ drastically; **avoid reusing the same key** so one key is not kept alive for months for unrelated uses.

### Rotation Is Not Revocation

Switching AS to a new encryption key **does not expire or revoke tokens already issued under the old key**. While RS keeps the old key, old tokens remain decryptable; dropping the old key prematurely causes tokens to fail **decryption** even before `exp`. That is a **key decommissioning policy**, not AS/RS enforcing OAuth token revocation.

To revoke stolen tokens, add **revocation state/introspection/denylist/sender constraints** per policy; key rotation can be part of incident response, never a substitute for revocation.

## 13. If an Encryption Key Leaks: What Is Actually Affected?

**Not every key leak has identical consequences.** Distinguish which key leaked and who has permission to use it.

| Incident | What Can the Attacker Do? | What Cannot Be Automatically Concluded? |
|---|---|---|
| **RS private decryption key leaked** | Decrypt captured JWEs encrypted to that key, within algorithm/trust contract | Does not obtain AS signing private key; cannot forge valid JWSs |
| **Direct symmetric key (`dir`) leaked** | Decrypt and potentially craft valid ciphertexts/tags under that key | If nested JWS is required, still cannot forge valid AS JWS |
| **AS signing private key leaked** | Forge JWS signatures matching that key/alg | Does not obtain recipient private decryption key to read arbitrary JWEs |
| **RS public encryption key leaked** | Others can encrypt data addressed to RS | Cannot decrypt JWEs while private key stays secret |
| **One JWE's CEK leaked** | Decrypt that specific JWE; craft valid AEAD content with that key | Cannot decrypt other JWEs using independent CEKs |
| **Shared KEK leaked** | Unwrap captured CEKs protected by that key | Does not bypass issuer signature/authorization if RS checks properly |
| **Access token ciphertext leaked, key intact** | Can **replay Bearer token** if RS accepts | Cannot necessarily read internal claims |
| **KMS decrypt permission abused** | Can call decrypt API for permitted ciphertexts even if key is non-exportable | Never assume "non-exportable key" eliminates all risk |

### Incident Severity Classification

**Confidentiality incident:** A leaked key lets an attacker read historical tokens in logs, queues, backups, or packet captures that were previously unreadable. Encryption **cannot restore secrecy to previously collected ciphertexts** once the private key/KEK leaks.

**Forgery/integrity incident:** With a shared direct AEAD key or misused key, an attacker can craft valid ciphertexts. When contents must also carry a **valid AS JWS signature**, claim forgery is constrained by the attacker **lacking** the AS signing private key.

**Availability incident:** If KMS disables/deletes a key at the wrong moment, RS cannot decrypt valid tokens, causing a broad outage. Incident response must balance containment with **token reissuance and restoring legitimate sessions**.

### Response Plan

1. **Quarantine key usage**: lock down IAM principals, rotate credentials, block decrypt/wrap as needed.
2. Identify **key version, issuer, recipients, token classes, timeframe**, and places where ciphertexts/backups reside.
3. Generate a new key version in KMS/HSM and **roll out in order** so AS encrypts under the new key and RS can decrypt.
4. If a signing key leaked, handle as an **issuer compromise**: rotate signing key, update RS trust/revocation/denylist, review issued tokens.
5. If an encryption key leaked, assess **historical claim confidentiality**; rotation protects only future ciphertexts and **does not recall secrecy of old data**.
6. Coordinate **OAuth grant/token revocation** if access/refresh tokens were stolen, replayed, or sessions must terminate.
7. Audit KMS operations, token issuance, RS acceptance, and log leakage; never paste raw keys/tokens into tickets.
8. Measure revocation propagation, key propagation, and affected sessions; review backup/DR policies.

## 14. Java 17: AES-GCM with JCA to Understand CEK and IV

The snippet below **illustrates authenticated encryption of a byte array payload only**; it does not produce a JWE compact token and does not replace JOSE/JWT implementations. It clarifies the roles of CEK, IV, ciphertext, and tag.

~~~java
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;

final class AesGcmExample {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int IV_BYTES = 12;       // 96-bit IV
    private static final int TAG_BITS = 128;      // 128-bit tag

    record Sealed(byte[] iv, byte[] ciphertextAndTag) {}

    static SecretKey newAes256Key() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static Sealed encrypt(
            SecretKey key,
            byte[] plaintext,
            byte[] associatedData) throws Exception {

        byte[] iv = new byte[IV_BYTES];
        RNG.nextBytes(iv);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE, key,
            new GCMParameterSpec(TAG_BITS, iv));
        cipher.updateAAD(associatedData);

        // In JCA, doFinal returns ciphertext || tag.
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new Sealed(iv, ciphertextAndTag);
    }

    static byte[] decrypt(
            SecretKey key,
            Sealed sealed,
            byte[] associatedData) throws Exception {

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE, key,
            new GCMParameterSpec(TAG_BITS, sealed.iv()));
        cipher.updateAAD(associatedData);

        // Wrong key, IV, AAD, ciphertext, or tag must fail.
        return cipher.doFinal(sealed.ciphertextAndTag());
    }

    public static void main(String[] args) throws Exception {
        SecretKey cek = newAes256Key();
        byte[] payload =
            "training-only-sensitive-claims".getBytes(
                StandardCharsets.UTF_8);
        byte[] aad =
            "trusted-context:payroll-api".getBytes(
                StandardCharsets.UTF_8);

        Sealed message = encrypt(cek, payload, aad);
        byte[] decrypted = decrypt(cek, message, aad);

        if (!Arrays.equals(payload, decrypted)) {
            throw new IllegalStateException("Unexpected result");
        }
        Arrays.fill(decrypted, (byte) 0);
        Arrays.fill(payload, (byte) 0);
    }

    private AesGcmExample() {}
}
~~~

### What Must Change for Production Implementations?

- **Never build a custom JWE by concatenating IV/ciphertext/tag manually.** JWE specifies protected headers, `alg`, `enc`, key management, Base64URL, and AAD semantics. Use **Nimbus JOSE+JWT/jose4j** or a maintained JOSE library instead of using a JCA sample as an OAuth token parser.
- `newAes256Key()` generates an **in-memory CEK** for demonstration; production should manage encryption/wrapping via KMS/HSM and proper entropy. Never keep raw keys in source or console output.
- A randomly generated 12-byte IV has tiny collision probability at moderate usage, yet **does not guarantee absolute uniqueness**. Under high throughput with key reuse, implement proper key-lifetime/nonce management.
- `cipher.updateAAD` binds auxiliary data; AAD **must not be trusted if caller-supplied**. In JWE, the JOSE library enforces protected-header AAD rules.
- `record Sealed` holds mutable `byte[]`; the example skips secure memory/defensive copying. In production, avoid exposing raw keys/secrets across layers or copying unnecessarily.
- On decryption, **treat AEAD tag failure as rejection** and release no plaintext. Never log exceptions containing sensitive keys/ciphertexts/claims.
- `Arrays.fill` shortens the lifetime of some byte arrays yet **does not guarantee scrubbing every copy across JVM/JCA/GC**, especially with immutable `String`s/key handles.

### Tamper Detection Checks

~~~text
Encrypt(P, CEK, IV, AAD) -> C || TAG

Attempt A: Decrypt(C, CEK, same IV, same AAD) -> P
Attempt B: Decrypt(C modified, CEK, IV, AAD) -> FAIL
Attempt C: Decrypt(C, wrong CEK, IV, AAD) -> FAIL
Attempt D: Decrypt(C, CEK, wrong IV, AAD) -> FAIL
Attempt E: Decrypt(C, CEK, IV, wrong AAD) -> FAIL
~~~

If the application ignores errors on any of attempts B–E and uses plaintext, it violates authenticated encryption requirements.

## 15. Java/Nimbus JOSE: Illustrating JWE RSA-OAEP-256 + A256GCM

A closer-to-real JWE example uses **Nimbus JOSE+JWT**. The code below assumes:

- `recipientPublicKey` is the **RS's verified RSA public key** from registration, never from an HTTP request.
- `recipientPrivateKey` is the matching private key from a trusted keystore or KMS integration. In a non-exportable HSM setup, replace `RSADecrypter` with an appropriate crypto adapter so the private key is never exported.
- `signedJwtCompact` is a **valid AS-signed JWS** per the dedicated token profile.
- `expectedKid`, issuer, recipient, and algorithms are preconfigured, never read arbitrarily from tokens.

~~~java
import com.nimbusds.jose.EncryptionMethod;
import com.nimbusds.jose.JWEAlgorithm;
import com.nimbusds.jose.JWEHeader;
import com.nimbusds.jose.JWEObject;
import com.nimbusds.jose.Payload;
import com.nimbusds.jose.crypto.RSADecrypter;
import com.nimbusds.jose.crypto.RSAEncrypter;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

final class PayrollJweCodec {
    static String encryptForPayroll(
            String signedJwtCompact,
            RSAPublicKey recipientPublicKey,
            String trustedRecipientKid) throws Exception {

        JWEHeader header = new JWEHeader.Builder(
                JWEAlgorithm.RSA_OAEP_256,
                EncryptionMethod.A256GCM)
            .keyID(trustedRecipientKid)
            .contentType("JWT")
            .build();

        JWEObject jwe = new JWEObject(
            header, new Payload(signedJwtCompact));

        jwe.encrypt(new RSAEncrypter(recipientPublicKey));
        return jwe.serialize();
    }

    static String decryptForPayroll(
            String compactJwe,
            RSAPrivateKey recipientPrivateKey,
            String expectedKid) throws Exception {

        JWEObject jwe = JWEObject.parse(compactJwe);
        JWEHeader header = jwe.getHeader();

        // Header is NOT authenticated at this point:
        // use it only to BLOCK disallowed configs and
        // select a trusted local key.
        if (!JWEAlgorithm.RSA_OAEP_256.equals(header.getAlgorithm()) ||
            !EncryptionMethod.A256GCM.equals(
                header.getEncryptionMethod()) ||
            !expectedKid.equals(header.getKeyID()) ||
            !"JWT".equals(header.getContentType())) {
            throw new SecurityException("Unexpected JWE profile");
        }

        jwe.decrypt(new RSADecrypter(recipientPrivateKey));
        // AEAD tag must have been verified before returning plaintext.
        return jwe.getPayload().toString();
    }

    private PayrollJweCodec() {}
}
~~~

**Important:** `decryptForPayroll()` returns only the **inner JWS string**. The caller must still:

1. Parse JWS with a trusted library.
2. **Verify JWS signature/algorithm** using the right issuer's AS signing key, never using header `kid` to auto-fetch remote keys.
3. Validate profile/token purpose, `iss`, `aud=payroll-api`, `exp`, `nbf`, `scope`, `client_id/sub`, and business authorization.
4. If the token is **DPoP/mTLS-bound**, check the caller's proof/certificate independently on the request.
5. Check revocation/introspection/denylist if required by policy; encryption does not replace revocation.

**This code is for learning the protocol**, not a production implementation: it lacks a trust store, key lifecycle, protected `typ`, strict parser limits, timeouts, caching, KMS adapters, error masking, or secure auditing. Never instantiate `RSAPrivateKey` from raw bytes in code when KMS/HSM supports non-exportable decryption.

### Why Can't RS Trust Arbitrary `kid`s?

An attacker can alter header `kid` and cause RS to try a different key. Decryption will fail when keys do not match, yet if the `kid` resolver chooses a **URL, filesystem path, algorithm, or tenant** from unverified input, SSRF/confusion can happen before AEAD verification. Therefore, the resolver must map **(trusted issuer, recipient, profile, kid)** exclusively into a **local allowed keyring**, then verify tag/signature and claims.

### Compact JWE and Multiple Recipients

JWE **Compact Serialization** represents **one recipient**. JWE **JSON Serialization** can support multiple recipients with per-recipient key management data and shared encrypted content. That **does not automatically** make a token "usable at every API"; each RS must still be an intended recipient and validate `aud`/scope. Never use multi-recipient JWE to let unrelated microservices read claims meant for a single API.

## 16. Post-Decryption Token: Issuer, Audience, Scope, and Data Rights

Suppose Payroll RS decrypts JWE, verifies JWS, and gets payload:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user:an",
  "aud": "payroll-api",
  "client_id": "payroll-web",
  "scope": "payslip:read",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000900,
  "jti": "payslip-token-illustrative-001"
}
~~~

These are **illustrative claims**, not a signed JWT.

| Check Needed | Example | Why JWE Cannot Replace the Check |
|---|---|---|
| **`iss`** | `https://auth.example.test` | Encryption key may be known to multiple parties; issuer must be proven per token profile |
| **`aud`** | `payroll-api` | Token may decrypt yet belong to another API if key mapping errs |
| **`exp`/`nbf`** | Token within valid lifetime | Ciphertext remains decryptable after JWT expiration |
| **`scope`** | `payslip:read` | Encryption grants no extra permissions |
| **`sub`/`client_id`** | User or service identity per grant | Do not assume `client_credentials` represents an end user |
| **`jti`/grant status** | Token/grant ID | May require denylist/introspection per revocation policy |
| **Object-level authorization** | Exact user/tenant payroll record | Valid token still does not grant access to every record |

### Authorization Mistakes After Decryption

~~~text
BAD:
  if decryptSucceeded:
      return allPayrollRecords()

CORRECT:
  if decryptSucceeded AND innerSignatureVerified
     AND iss/aud/exp/scope/purpose valid
     AND user/service has access to requested payroll object:
      return only permitted data
~~~

With an **opaque access token**, RS normally uses **RFC 7662 introspection** instead of decrypting claims locally. Never attempt to decrypt an opaque reference token lacking JWE format; the two profiles have different architectures.

### ID Tokens, Access Tokens, and Refresh Tokens Have Different Key Requirements

- **ID token** is for the RP/client to verify authentication; if encrypted per OIDC registration, recipient and key choices belong to the RP profile, **never forwarded as an RS token**.
- **Access token** is for one or more authorized RSs; AS and RS agree on format, recipient public key, signed/encrypted layers, and audience validation.
- **Refresh token** is a credential between client and AS. Normally stored **encrypted at rest** and used only at the token endpoint; never assume every refresh token uses JWE format.

Never reuse the same RSA private key or symmetric secret across all token classes because they have different **authorities, lifecycles, and risks**.

## 17. Encrypting Tokens at Rest: A Different Key Problem

**Encryption of the token value at rest** and **encrypting token payload into JWE** are two distinct layers:

~~~text
JWE encryption:
  AS protects claims for intended RS/RP recipient.
  Recipient needs decryption key.

Token-at-rest encryption:
  BFF/mobile/backend encrypts stored raw access/refresh token.
  Store needs ciphertext, key version, and protected key handling.
  Runtime decrypts token value before using it at AS/RS.
~~~

### BFF Storing Refresh Tokens

A BFF can use **envelope encryption**:

1. Generate a random DEK/CEK per record or per policy.
2. Use AEAD to encrypt the refresh token, binding **AAD** to trusted record metadata such as client registration, tenant, and record ID.
3. Wrap the DEK with a KMS KEK and store **encryptedDEK + IV + ciphertext + tag + keyVersion**.
4. BFF with appropriate IAM calls KMS Unwrap/Decrypt and presents the refresh token at the token endpoint over TLS.
5. On user logout/revocation, delete the token reference, revoke the token/grant at AS per policy, and govern backup retention.

**KMS encryption at rest does not replace refresh token rotation/reuse detection**, nor does it keep credentials safe if an attacker holds both **database read + KMS decrypt permission**. Protect secrets, IAM, workload identities, network, and audits together.

### Why Never Store Plaintext CEKs in the Same Database?

~~~text
WRONG:
  db.refresh_token_ciphertext = AES-GCM(key=K, token)
  db.encryption_key_plaintext  = K

Threat:
  DB dump gives both ciphertext AND encryption key.
~~~

With envelope encryption, the **wrapped CEK** may sit beside ciphertext while the **KEK/root key** stays protected by a separate KMS/HSM/IAM boundary. That limits the damage of a **DB-only compromise**, yet **does not defend against compromise of a workload authorized to decrypt**.

### Runtime Memory and Key Caches

- Limit lifetime of plaintext tokens/keys in RAM; keep out of logs/crash dumps whenever unnecessary.
- If caching CEKs/plaintext tokens to cut KMS latency, apply TTL/capacity bounds, memory protection, and auditing; never build unbounded caches.
- Never pass raw symmetric keys across message queues or unprotected Redis.
- On mobile apps, Secure Enclave/Keystore/Keychain helps yet **does not mean an app can keep a confidential client secret as safely as a backend**.
- Never use user passwords directly as AES keys; if password-based encryption is required by profile, use a reviewed standard KDF and understand offline guessing risks.

### Encrypting Tokens Is Not Token Hashing

When storing a **reference token identifier for lookup** where the server never needs to recover the plaintext token, hash/HMAC may fit per threat model. When a client needs to **recover the exact refresh token** to send to the token endpoint, one-way hashing **cannot replace encryption at rest**. Choose based on whether the service must recover the secret or merely match it.

## 18. KMS Outages, Latency, and Observability for Encryption Keys

Sound encryption that stops working during a transient KMS outage is still a major issue. However, **never work around outages by skipping decryption/tag/signature validation**.

### Availability Scenarios

| Incident | Consequence | Safe Response |
|---|---|---|
| **KMS cannot unwrap CEK** | RS cannot decrypt JWEs | Fail closed; return appropriate service error, never trust unverified claims |
| **KMS quota/429** | Latency spikes, token validation queue backs up | Rate limiting, backoff/jitter, connection pooling, capacity planning |
| **KMS IAM misconfigured** | Workload loses decrypt rights or gets overprivileged | Roll back IAM via audited process; never hardcode admin credentials |
| **Key version disabled early** | Older unexpired tokens fail decryption | Retention/version policy, staged rotation, designed rollback |
| **RS public key not yet distributed** | AS encrypts JWEs with stale/wrong key | Trusted key registry, coordinated rollout, health checks |
| **AS changes `alg` unexpectedly** | RS lacks support or policy rejects | Contract/algorithm allowlist, explicit migration |
| **RS key cache expires while KMS down** | Cannot decrypt new tokens | Cache valid key handles/CEKs **if permitted**; never extend TTL past security policy |
| **Multi-region KMS lacks key replica** | Region B cannot decrypt Region A JWEs | Verify replicas/DR and recipient topology; never export keys ad hoc |
| **Active key compromised** | Confidentiality lost or ciphertext forgery risk | Incident response, key rotation, token revocation when needed |

### Should Decryption Results Be Cached?

Some RSs consider caching **token verification results** to lower decrypt/JWS overhead. Keep in mind:

- The cache may contain **sensitive claims in plaintext**, even though tokens on the wire are JWE.
- Cache keys must partition by **trusted issuer, recipient, policy version, and token identity**, never using raw token strings as metric labels.
- **A decrypted result does not stay valid forever**: check `exp`/`nbf`, revocation state, scope/authorization, and sender proof on API calls.
- If revocation policy requires checking introspection/denylist every request or short TTL, a long-lived validation cache can violate the SLO.
- If decryption succeeds yet nested JWS signature fails, **never cache claims** or populate a security context.

### Safe Metrics

| Metric | Meaning | Do Not Do |
|---|---|---|
| `jwe_decrypt_success_total` | Count of tokens decrypted cleanly per profile | Never log plaintext token |
| `jwe_decrypt_failure_total` | Wrong key/alg/IV/tag, malformed JWE | Never return granular padding-oracle errors |
| `jwe_key_version_in_use` | Rollout/rotation key coverage | Never use raw secrets or unbounded `kid` as labels |
| `jwe_unsupported_algorithm_total` | Tokens sending `alg`/`enc` outside allowlist | Never auto-downgrade algorithms |
| `kms_unwrap_duration_seconds` | Unwrap/decrypt latency | Never put key material in traces |
| `kms_permission_denied_total` | IAM mismatch or attack | Audit authorized principals/operations |
| `jwe_old_key_decrypt_total` | JWEs still using decrypt-only keys | Use to plan retirement; never kill keys prematurely by guesswork |
| `token_validation_failure_by_reason` | Wrong issuer/aud/scope/exp/signature | Avoid token ID/subject PII as labels |
| `key_rotation_rollback_total` | Key-change issues | Never keep using compromised old keys indefinitely |

### Error Masking and Crypto Oracles

An RS **should never respond to callers with**:

~~~text
RSA private key matched but OAEP padding invalid!
AES-GCM tag failed at byte 13!
Unknown key 'payroll-enc-v2' still exists in KMS!
Nested JWS signature failed but subject was admin!
~~~

Overly specific messages create an **oracle** revealing key state, algorithms, or plaintext while exposing internal infrastructure. To callers, prefer a uniform invalid-token error matching the profile; keep detailed analysis in **secure audits** and sanitized metrics.

## 19. Encryption Key and JWE Access Token Test Matrix

Assumed setup:

~~~text
Authorization Server issuer: https://auth.example.test
Payroll Resource Server:     payroll-api
Invoice Resource Server:     invoice-api

Nested token:
  inner JWS: AS signing key sig-v4
  outer JWE: RSA-OAEP-256 + A256GCM
  recipient key: payroll-enc-v3
  token aud: payroll-api
  token scope: payslip:read
  token exp: issued_at + 900 seconds

Keyring:
  payroll-enc-v3 ACTIVE
  payroll-enc-v2 DECRYPT_ONLY
  invoice-enc-v5 separate recipient
~~~

| Test Case | Setup / Input | Expected Result |
|---|---|---|
| **Valid JWE** | Token uses supported `alg`/`enc`, right key, tag, and inner JWS | RS decrypts then verifies all claims and permissions |
| **Plain JWS** | 3 compact segments, not JWE | Do not force JWE decrypt; use right token parser/profile |
| **Valid compact JWE** | 5 segments, `RSA-OAEP-256` + `A256GCM` | Parses per JWE standard |
| **JWE `dir`** | Empty encrypted-key segment per profile | Parses `alg=dir` cleanly when permitted; do not mark broken |
| **JWE wrong segment count** | 4 or 6 segments | Reject |
| **Invalid header** | Malformed JSON / duplicate critical fields | Reject per parser policy |
| **`alg` outside allowlist** | `RSA1_5` or unexpected algorithm | Reject; do not fall back |
| **`enc` outside allowlist** | Weak/unsupported algorithm | Reject |
| **`alg=none`** | Attacker puts signing algorithm name in JWE | Reject; never treat as JWE encryption |
| **`kid` missing from keyring** | Unknown Key ID | Reject; no remote fetch |
| **`kid` contains URL** | `https://attacker.invalid/key` | No HTTP fetch/SSRF; trusted map lookup only |
| **Attacker-supplied `jku`/`x5u`** | Header points to attacker key store | Never use as trust source |
| **Wrong recipient key** | Payroll token encrypted to Invoice key | Payroll cannot decrypt / must not use cross-service key |
| **Wrong recipient audience** | JWE decrypts yet `aud=invoice-api` | Payroll rejects |
| **Wrong issuer** | JWS signed by another issuer / wrong `iss` | Payroll rejects |
| **Wrong token type** | Encrypted ID token sent to Payroll RS | Reject; do not confuse ID/access tokens |
| **Valid AEAD, invalid JWS** | JWE decrypts cleanly, inner signature fails | Reject |
| **Missing inner signature** | Profile requires nested JWS, plaintext is bare claims | Reject |
| **Ciphertext tampered** | Flip one byte of ciphertext | AEAD tag fails; no plaintext leaked |
| **Tag tampered** | Alter authentication tag | Reject |
| **IV tampered** | Alter IV | Reject |
| **AAD/header tampered** | Alter protected header `kid`/`enc` | Fails authenticated encryption check |
| **Wrong CEK** | Unwrap wrong key or mismatched ciphertext | Reject; no blind retries |
| **AES-GCM IV reused** | Two encryptions of different plaintext under same K/IV in test harness | Security test fails; enforce fresh generation/rotation |
| **Wrong CEK size** | 128-bit key for `A256GCM` | Reject/throw; never pad/truncate keys |
| **Weak RSA key** | Public key fails key-size/security policy | Reject before issuing tokens |
| **Wrong RSA OAEP policy** | AS/RS use mismatched hash/profile | Reject; never fall back to RSA1_5 |
| **Asymmetric public key substituted** | AS uses key not belonging to RS registration | Block issuance; verify key provenance |
| **Symmetric secret leaked** | Attacker holds `dir` key, crafts forged AEAD ciphertext | Inner JWS verification still blocks forged issuer |
| **Signing key leaked** | Attacker signs valid inner JWT | Incident response rotates keys/RS trust/revokes; do not rely on encryption alone |
| **Public key readable** | RSA encryption public JWK read | Normal; does not yield private key |
| **Symmetric JWK made public** | `kty=oct` with secret `k` in public JWKS | Security violation; rotate/contain |
| **Private RSA parameter exposed** | JWK contains `d`/`p`/`q` | Critical incident; remove/rotate and investigate |
| **Signature/encryption key confusion** | Same key used for wrong purpose | Reject per `use`/`key_ops`/alg/trust |
| **Tenant key mix-up** | Tenant A token decrypted with tenant B key | Reject; never fall back across all tenant keys |
| **Staging key in prod** | Token encrypted with test key | Prod rejects |
| **Rotation: old decrypt-only** | Unexpired valid token using `enc-v2` | RS decrypts within retention window |
| **Rotation: new active** | AS starts `enc-v3` | RS decrypts immediately after rollout |
| **Rotation: old retired** | Old token expired | RS stops accepting token; key retires per policy |
| **Key disabled early** | `enc-v2` deleted while tokens remain valid | Availability test catches failure; roll back / reissue tokens |
| **Encryption key compromised** | KMS key leaked, attacker has captured JWEs | Assess historical confidentiality; rotation does not undo past leak |
| **Token expired** | JWE tag/JWS valid yet `exp` passed | Reject |
| **Token not-before** | `nbf` in future | Reject per clock policy |
| **Insufficient scope** | `scope=payslip:read` when `payroll:approve` required | Deny permission; encryption grants no scope |
| **Cross-tenant record** | Valid token requesting another user's payslip | Deny per object-level policy |
| **Bearer token replay** | Attacker copies JWE ciphertext string | RS remains exposed unless revoked/sender-bound |
| **Missing DPoP proof** | Bound token without proof on request | Reject even though JWE decrypts cleanly |
| **Wrong mTLS cert** | Token bound to a different certificate | Reject |
| **Revoked JWT before `exp`** | RS checks JWT offline only | Measure risk/SLO; add revocation check if early cutoff needed |
| **Opaque token** | Token lacks JWE structure | Do not try to decrypt; introspect per contract |
| **KMS outage** | Cannot unwrap CEK, no approved cache | Fail closed; never read forged claims |
| **KMS permission denied** | Workload lacks decrypt privilege | Alert/IAM fix; never hardcode admin key |
| **KMS high latency** | Key service throttling | Backoff, capacity planning; never skip crypto |
| **HTTP/log token leak** | Raw JWE/refresh token in traces | Log redaction test fails despite encrypted payload |
| **DB ciphertext + wrapped CEK** | Breach exposes database dump only | Attacker lacking KEK/KMS decrypt permission cannot recover plaintext |
| **DB ciphertext + plaintext key** | Storage holds both together | Security test fails; enforce envelope/key isolation |
| **Backup restore** | RS/KMS restored after disaster | Can decrypt valid tokens per policy without reckless private key export |
| **Stale validation cache** | RS caches decrypted claims past expiry/revocation | Disallow; enforce TTL/revocation policy |

### Key Rotation Tests Must Span Multiple Versions

~~~text
Phase A:
  AS encrypts with enc-v2
  RS decrypts enc-v2

Phase B (prepare):
  RS accepts enc-v2 and enc-v3
  AS still encrypts enc-v2

Phase C (cutover):
  AS encrypts enc-v3 only
  RS accepts enc-v2 for existing valid tokens, and enc-v3

Phase D (retirement):
  No valid enc-v2 tokens remain per policy
  RS removes enc-v2 decrypt permission

Assertions:
  No valid token is unintentionally rejected during Phase C.
  No new token is produced with enc-v2 after cutover.
  Compromised key triggers security incident path, not ordinary rollout.
~~~

### Key ID Race Testing Across Multiple Replicas

~~~text
AS-1 starts using kid=enc-v3.
RS-1 already has enc-v3 public/private key metadata.
RS-2 still only has enc-v2.

Outcome:
  RS-2 rejects otherwise-valid JWE; production outage.

Mitigation:
  Roll out RS decrypt capability to ALL required regions/replicas first,
  verify readiness, then switch AS issuance.
~~~

A rollout that is **green** on latency yet **red** on token decryption failures is still not a success. Use canaries and key-version-specific metrics without putting token secrets into metrics.

## 20. Practical Scenario: Payroll API and Invoice API

A system has:

~~~text
Authorization Server:
  issuer=https://auth.example.test
  signing key = as-sig-v4 (AS-only private key)

Payroll Resource Server:
  audience=payroll-api
  encryption key = payroll-enc-v3 (RS private, AS public)
  required scope for payslip GET = payslip:read

Invoice Resource Server:
  audience=invoice-api
  encryption key = invoice-enc-v5 (RS private, AS public)

Client:
  payroll-web receives encrypted Bearer token.
  Token payload is JWS signed by AS, then encrypted as JWE.
~~~

**Q1. Can Payroll Client read `sub`/`scope` directly from the JWE access token?**

No, if the client lacks the recipient private key/CEK. The client can **use the token as an opaque bearer string** to call Payroll API. Claims are decrypted at the RS per trust contract.

**Q2. Why does AS use Payroll's public key rather than AS's public signing key to encrypt?**

Because **recipient Payroll RS** must hold the private decryption key. The **AS signing public key** allows RS to verify JWSs signed by AS, not act as a recipient encryption key; using the wrong purpose causes key confusion.

**Q3. If the token is encrypted with `RSA-OAEP-256` and `A256GCM`, which algorithm directly encrypts the claims?**

`A256GCM` performs content encryption with the CEK. `RSA-OAEP-256` protects/transports the CEK using the recipient public key.

**Q4. Payroll API decrypts the JWE cleanly, yet the inner JWS has an invalid signature. Should access be allowed?**

**No.** A valid GCM tag protects contents under the encryption key only; the token profile requires verifying the **issuer signature** and claims. Successful decryption alone is insufficient.

**Q5. Payroll API decrypts the token and finds `aud=invoice-api`. Should access be allowed?**

**No.** Audience designates the target resource; never skip the check just because RS has the decryption private key.

**Q6. If an attacker copies the raw JWE ciphertext and sends it straight to Payroll API, does encryption stop them?**

**Not necessarily.** A copied bearer token can be accepted by RS within its lifetime and scopes. Constrain TTL/audience/scope, support revocation, and add sender-constraining via DPoP/mTLS if the threat model calls for it.

**Q7. AS rotates to `payroll-enc-v4`; can private key v3 be deleted immediately?**

**Not advisable** while unexpired JWEs still reference v3. RS keeps v3 in a **decrypt-only retention window** per expiry/grace/DR policy, while issuing no new JWEs with v3.

**Q8. Private encryption key v3 leaks; does rotating to v4 make v3 JWEs stored in logs secret again?**

**No.** An attacker holding ciphertext + key v3 can decrypt historical data. Rotation protects **new** data, while old exposure requires data assessment, log retention review, revocation, and legal/compliance actions as applicable.

**Q9. Can a `kty=oct` JWK containing field `k` be published on a public JWKS?**

**No.** `k` is a symmetric secret. A public JWKS may expose only publicly permitted key components (e.g., RSA public `n`/`e`), never private or symmetric material.

**Q10. If KMS goes down, can decryption be skipped temporarily and JWT payloads sent by the client in a separate header be trusted?**

**No.** Client-controlled claims are untrusted and cannot replace authenticated decryption/JWS verification. Return service unavailable or rely on valid cached decisions per security policy, never fail open.

**Q11. Refresh tokens at the BFF are encrypted with KMS at rest, while access token JWEs use Payroll's key. Must they be the same key?**

**No, and they should not share by default.** The token-at-rest key protects BFF storage; the recipient JWE key protects access token payloads destined for Payroll RS. They have different owners, purposes, IAM, expiry, and rotation.

**Q12. Why are both `exp` and a key retirement policy needed?**

`exp` limits how long RS accepts a token **after decryption/verification**; key retirement governs whether RS **remains able to decrypt historical ciphertexts**. Both rules must be coordinated yet are not identical.

## 21. Production Checklist for Token Encryption Keys

1. **Define the threat model:** Who must claims be hidden from (browser/client, proxies, logs, storage, other RSs), and does encryption actually mitigate that risk?
2. **Right token format:** Distinguish JWE, JWS, opaque tokens, and encrypted-at-rest tokens; never mistake Base64URL or a JWS signature for encryption?
3. **Right key purpose:** Separate signing private keys, CEKs, KEKs, recipient public/private keys, and storage encryption keys?
4. **Key length/algorithm policy:** Allowlist JWE `alg`/`enc` per profile; prefer modern schemes and avoid downgrading to RSA1_5/weak algs?
5. **Sufficient CEK entropy:** Randomly generate CEKs of exact required size and avoid unauthorized reuse?
6. **Safe AES-GCM IVs:** Provision IVs/nonces per profile, never reuse with the same CEK, and always verify authentication tags?
7. **Header trust:** `kid` looks up trusted keyrings only; never auto-fetch remote URLs from `jku`/`x5u` or trust unverified headers?
8. **AS signing vs RS encryption:** Never confuse AS's public signing key with RS's public encryption key?
9. **Nested JWT where required:** When the profile demands signed origin, RS verifies inner JWS after AEAD decryption rather than trusting bare plaintext?
10. **Right issuer/audience:** RS enforces `iss`, `aud`, token class/purpose, and profile, never treating successful decryption as sufficient?
11. **Independent authorization:** RS checks `scope`, `exp`/`nbf`, `sub`/`client_id`, tenant, owner/object, roles, and business logic?
12. **Sender-binding per threat model:** Bearer JWE remains replayable; when using DPoP/mTLS, verify proof/certificate on every request?
13. **Proper KMS/HSM/secret manager:** Never hardcode key material; keep private keys non-exportable where possible with tight IAM operations, auditing, and quotas?
14. **Safe public/private JWKs:** Never expose symmetric `k` or RSA private `d`/`p`/`q`; align `use`/`key_ops` metadata with purpose?
15. **Sound key separation:** Separate environments, recipients, issuers, token purposes, and tenants (when needed), avoiding one secret everywhere?
16. **Staged rotation:** RS supports decrypting the new key before AS switches issuance; old keys move to decrypt-only without early deletion?
17. **Token-lifetime-backed retention:** Keep old keys across `exp`/clock skew/DR; keep refresh/storage key lifecycles independent?
18. **Incident response:** Encryption-key leaks risk historical confidentiality; key replacement does not undo exposed plaintext?
19. **Do not confuse with revocation:** Key rotation/disabling differs from OAuth token/grant revocation; RS still needs introspection/denylist for early cutoff?
20. **Cryptographic errors fail closed:** Unsupported alg, wrong `kid`, unwrap/tag/JWS failures, and KMS outages never yield allow?
21. **No crypto oracles:** Never return OAEP/tag/key-lookup details to callers; safeguard internal audit logs?
22. **Bounded key/cache/storage TTLs:** Keep raw keys/CEKs, decrypted claims, and access/refresh tokens no longer than necessary, unlogged and unshared?
23. **Tested availability/DR:** Multi-region KMS, replica rollouts, key recovery, backups, and disaster recovery are verified to decrypt per policy?
24. **Complete negative testing:** Tampered ciphertext/header/IV/tag, weak algs, wrong issuer/aud, expired tokens, replay, cross-tenant, key compromise, and rollout races?

**Remember:** **Encryption keys restrict who can read token contents; signing keys verify who issued the token per profile.** In JWE, **`alg` manages the CEK** while **`enc` encrypts the content**; `RSA-OAEP-256`/`ECDH-ES`/`dir` establish distinct trust boundaries. CEKs/KEKs need clear KMS/HSM permissions and lifecycles, AEAD must verify tags without reusing IVs on the same key, and `kid` is not proof of trust. After decrypting, RS must still validate **signatures if required by profile, issuer, audience, scope, lifetime, data permissions, and revocation state**. Encryption protects confidentiality, **not against bearer token theft/replay**.

### Standards and References

- **RFC 7516 — JSON Web Encryption (JWE):** JWE Protected Header, Compact/JSON Serialization, encrypted key, IV, ciphertext, authentication tag, and AAD contents.
- **RFC 7518 — JSON Web Algorithms (JWA):** `alg` key management (e.g., `dir`, `RSA-OAEP-256`, `ECDH-ES`) and `enc` content encryption (e.g., `A256GCM`).
- **RFC 7517 — JSON Web Key (JWK):** key types, `kid`, `use`, `key_ops`, public/private/symmetric key material, and JWKS.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `aud`, `sub`, `exp`, `nbf`, `iat`, nested JWTs, and token validation.
- **RFC 7515 — JSON Web Signature (JWS):** issuer signatures, protected headers, and JOSE signature verification.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm allowlisting, key confusion, token substitution, and JWT validation.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** access token type, signing/validation profile, and encryption per contract.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access/refresh token purposes, client/AS/RS roles, and trust boundaries.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer token theft/replay and authorization header transport.
- **RFC 7662 — OAuth 2.0 Token Introspection:** opaque token validation, `active`, and revocation propagation.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token/grant revocation, independent of encryption key changes.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting OAuth tokens, refresh tokens, replay, and client/resource boundaries.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained access tokens beyond encryption.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client authentication and certificate-bound tokens.
- **OpenID Connect Core 1.0:** encrypted ID tokens, signing/encryption registration context, and distinguishing ID tokens from access tokens.
- **NIST SP 800-38D:** Galois/Counter Mode (GCM), authenticated encryption, IV uniqueness, and operational limits.
- **NIST SP 800-57 Part 1:** key management lifecycle, rotation, cryptoperiod, and key protection principles.
- **OWASP Cryptographic Storage Cheat Sheet, Key Management Cheat Sheet, and OAuth 2.0 Cheat Sheet:** key custody, separation, secrets storage, token handling, and crypto misuse prevention.
