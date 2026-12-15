# Never Embed Secrets in Key IDs in HMAC Request Authentication

## Learning Objectives

In the **Key identifier** chapter, the lesson **Never embed secrets in key IDs** explains a seemingly small credential design principle that defines the security boundary of HTTP APIs: **`keyId` is solely an identifier for locating a key; it must never contain, re-encode, or leak any part of the shared secret**.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The system authenticates HTTP requests using **HMAC with a shared secret** over a **canonical request** covering HTTP method, URI, headers, and/or body per signing contract. After verifying the MAC, the system must also enforce **timestamp/nonce replay protection**, **key rotation**, **proxy/gateway** rules, and separate **authorization**.

After this lesson, learners will be able to:

- Distinguish `keyId` (*key identifier*), `clientId`, raw shared secret, **secret reference**, signature, nonce, and Idempotency-Key.
- Explain why `Base64(secret)`, `hex(secret)`, a `secret-prefix`, a hash of the secret, or a decryptable token encoding the secret must never become `keyId`.
- Identify ID exposure paths across HTTP headers, gateways, access logs, APM, metrics, support tickets, and database indexes, and understand the severe consequences when IDs contain secrets.
- Generate **opaque key IDs independent** of raw secrets using `SecureRandom` and store the `(audience, clientId, keyId) → secretReference` mapping in a protected credential registry.
- Include the **parsed `keyId` value** in the canonical HMAC, look up the exact key record, and block aliasing/key-substitution, revoked keys, and algorithm downgrades.
- Practice Java 17: generate key ID and secret via **two independent random generations**, sign HMAC-SHA256, verify against a key registry, and test ID tampering, revocation/rotation, timestamps, nonces, and authorization.
- Design tests and operational checklists ensuring **zero data flow from secrets into public IDs**.

## 1. The Invariant: Public ID, Secret Strictly Inside Protected Boundary

### 1.1. Four Distinct Entities

Suppose a payment application has client `payout-worker-prod`. The registry stores a record:

```text
Audience          : payments-api-prod
Client ID         : payout-worker-prod
Key ID            : kid_q0Wj7T1vJmVopTZ-8P5RXA
Secret reference  : secret-manager://payments/prod/client-42/v7
Raw shared secret : [32 random bytes - DO NOT DISPLAY]
Status            : ACTIVE
Scopes            : payouts:create within granted tenant
```

Here `kid_q0Wj7T1vJmVopTZ-8P5RXA` is merely an **illustrative ID string**; it contains no real secret and need not match production characters.

| Component | Who uses it? | Must it stay secret? | Role |
| --- | --- | --- | --- |
| **`clientId`** | Sent by client; server looks up identity. | Usually an identifier that may appear in requests; protect metadata per policy. | Identifies which client claims to be signing. |
| **`keyId`** | Sent by client; verifier uses it to locate record. | **Must not be designed as a secret.** | Specifies which key/credential version to verify against. |
| **`secretReference`** | Registry/secret manager/backend. | Internal metadata; restrict access. | Points to where the secret is stored, not the raw secret itself. |
| **Raw shared secret** | Authorized signer and verifier/crypto service. | **Strictly must stay secret.** | Acts as HMAC key; anyone holding it can forge valid MACs within credential scope. |
| **HMAC signature** | Sent by client, verified by server. | Not the shared secret; still replay-sensitive within window. | Proves request bytes match the credential. |

**`keyId` is not a password, API key, bearer token, or HMAC secret.** Merely observing the ID must never enable an outsider to compute the HMAC of a new request.

### 1.2. A Testable Design Definition

Stated clearly:

> Information published in `keyId` **must never contain a copy of the raw secret, bytes of the secret, or any representation from which the secret can be recovered**. Key IDs should be generated from an independent source and mapped to secrets through a registry.

In this illustrative model:

```text
Generate key ID:
    keyId = "kid_" + Base64URL_NoPadding(CSPRNG(16 bytes))

Generate raw HMAC secret:
    secretBytes = CSPRNG(32 bytes)       # 256 bits, SEPARATE

Store securely:
    (audience, clientId, keyId) -> secretReference -> secretBytes

Sign:
    signature = Base64URL_NoPadding(
        HMAC-SHA256(secretBytes, UTF8(canonicalRequestIncludingKeyId))
    )
```

Here the ID has **128 independent random bits** and the secret has **256 independent random bits**. The `kid_` prefix is solely a **public** format label providing no cryptographic strength. Never take the first 16 bytes of the secret to serve as the ID, even though those 16 bytes look random.

### 1.3. Key ID Need Not Be Secret for HMAC Security

Many designs want unpredictable key IDs to curb enumeration, yet **must never rely on ID secrecy for authentication**. Someone obtaining a valid ID still needs the raw shared secret to compute a valid MAC; the verifier must also validate key status, audience, client, timestamp, nonce, and policy.

Random/opaque IDs help because they:

- Carry no unnecessary data about secrets, internal tenants, or business accounts.
- Reduce risks of guessing sequential key ID patterns and scanning the registry.
- Cleanly decouple ID lifecycles from secret rotation and storage layouts.
- Can appear in access-controlled audits/logs without accidentally recording secrets.

However, **key ID entropy does not substitute for shared secret entropy**. A system with a pretty 128-bit ID and `"password123"` as its secret remains critically weak.

## 2. Forms of "Secret Embedding" to Avoid

### 2.1. Exposing the Full Secret as an ID

The following representations **do not protect secrets**:

```text
keyId = secretBytes interpreted as text
keyId = Base64URL(secretBytes)
keyId = Hex(secretBytes)
keyId = URL-encode(Base64(secretBytes))
keyId = JSON {"kid": "...", "secret": "..."}
keyId = "kid_" + Base64URL(secretBytes)
```

Base64, hex, URL-encoding, and JSON are merely **reversible encodings**; anyone reading the ID recovers the exact input bytes. Once a request carries `keyId` over the network, its value spreads across observability tiers and gets copied into logs and support tickets.

Broken Java example:

```java
// DO NOT USE: the key name IS the Base64URL-encoded raw secret.
String keyId = "kid_" + java.util.Base64.getUrlEncoder()
        .withoutPadding().encodeToString(rawSecretBytes);
```

If an attacker observes `keyId`, stripping `kid_` and decoding Base64URL immediately yields the raw key to forge HMACs—no need to break SHA-256 or exploit side channels.

### 2.2. IDs Containing a Prefix or Suffix of the Secret

```text
keyId = "kid_" + HEX(secretBytes[0..7])
keyId = "rotated-" + HEX(lastFourBytesOfSecret)
keyId = clientId + "-" + Base64URL(secretBytes[0..15])
```

Even revealing **part** of the secret leaks key material needlessly:

- For weak or poorly generated secrets, leaking bytes shrinks the search space.
- Prefixes/suffixes correlate records sharing key material or reused secrets.
- Adversaries can use known bytes to validate guesses against other provisioning/extraction flaws.
- Operational systems may store the value long-term outside secret-grade controls.

With a true 256-bit secret and only a few exposed bits, an attacker cannot necessarily recover the full key in practice. **Do not exaggerate**; yet because partial exposure yields **zero authentication benefit** while creating dangerous coupling, the right policy is **never using any byte of the secret in the ID**.

### 2.3. Hashing the Secret and Using the Digest as the ID

A subtler anti-pattern:

```java
byte[] digest = MessageDigest.getInstance("SHA-256")
        .digest(rawSecretBytes);
String keyId = HexFormat.of().formatHex(digest); // Not recommended.
```

SHA-256 is not easily inverted for a genuinely strong CSPRNG secret (e.g., 256 bits), so **do not claim** publishing a SHA-256 digest of a 256-bit secret immediately leaks the secret. Nevertheless, this remains an unsuitable Key ID design for **shared-secret HMAC credentials**:

- The ID depends **directly** on the secret rather than being an independent opaque label.
- If the secret is weak, the digest becomes an **offline verifier**: guess candidate secrets, hash, and compare against the public key ID.
- Two services sharing a secret get identical digests, exposing **key linkage/reuse** across environments.
- Rotating a secret forces an ID change even when registry or client lifecycles dictate separate rules.
- It encourages treating key-material fingerprints as public credential names, often degrading into prefix/key samples.

**Distinction:** In asymmetric cryptography, a **public key** fingerprint can be a valid key identifier (such as a public JWK thumbprint), because public keys are meant to be public. This lesson covers **shared-secret HMAC**: never turn a digest of a **symmetric secret** into a public identifier.

### 2.4. Using Encryption Instead of an Independent ID

```text
keyId = Encrypt(masterKey, rawSecretBytes)
keyId = JWT/JWE carrying symmetric HMAC key bytes
keyId = encryptedSecret + "." + serialNumber
```

Even when encrypted, these values **still transport the secret** across surfaces with broader access scopes. Strong ciphertext does not make this a sound design:

- Compromise of the wrapping key decrypts every captured key ID at once.
- Bugs in decryption services or policies turn into secret-extraction paths.
- Every tool storing IDs now retains **encrypted copies of secrets**, complicating retention and rotation.
- There is no need to ship secrets inside requests to look up records when a registry exists.

If a protocol **genuinely** uses key-wrapping, encrypted key blobs, or key-carrying tokens, that is a completely different protocol requiring its own threat model, cryptographic review, and key management. **Never call secret-bearing ciphertext a "harmless key ID."**

### 2.5. Secrets Inside Structured Identifiers

Strings like these also leak sensitive data:

```text
kid_{tenantName}_{apiPassword}
kid_{rawAccessToken}
kid_{secretManagerPrivatePayload}
kid_{customerAccount}_{lastNBytesOfSharedSecret}
```

Tenant or client names are not always secrets, yet can be **sensitive metadata**. Never embed PII, credentials, passwords, full tokens, or key material inside key IDs just for debugging convenience. If observability is needed, use opaque IDs paired with access-controlled internal mappings.

## 3. Why Are Key IDs Often Visible Across Many Systems?

In HTTP request authentication, the client must tell the verifier **which key record** to use. Thus the ID is routinely carried in:

```http
Authorization: HMAC-SHA256 clientId="payout-worker-prod", keyId="kid_q0Wj7T1vJmVopTZ-8P5RXA", timestamp="<epoch-seconds>", nonce="<nonce>", signature="<mac>"
```

This scheme is an **illustrative custom contract**, not a universal HMAC standard. Another API might send `X-Key-Id` or a `kid` field. Either way, **IDs are request metadata** commonly copied into:

| Surface | Why risky if ID contains a secret? | Control |
| --- | --- | --- |
| Gateway/reverse proxy | Auth middleware may parse, trace, or log headers. | Redact `Authorization`; never embed secrets in IDs. |
| Access logs | Often record headers, URLs, or auth attributes with long retention. | Never log raw headers/key material; use correlation IDs. |
| APM/tracing | Key ID can become tag/span attributes or exception messages. | Allowlist attributes, redact, and restrict access. |
| Metric labels | High-cardinality data spreads across dashboards. | Never use full keyIds as public labels; aggregate/mask. |
| Support tickets/chat | Staff frequently paste raw requests when debugging. | Use redacted debug templates showing non-secret references only. |
| Database audits/indexes | Identifiers are backed up and replicated widely. | Access control, retention, and opaque IDs. |
| Client SDK/mobile/CI | IDs may live in config, repos, or build outputs. | ID is non-secret; shared secret must remain in a separate store. |
| Redirects/cross-origin routing | Misconfigured proxies may forward headers to untrusted hosts. | Validate audience; never forward credentials to foreign hosts. |

**Consequence:** if a raw secret is turned into an ID, every system authorized to "just read IDs" suddenly becomes a leak path for **HMAC signing keys**. Such a leak enables attackers to sign brand-new requests with valid timestamps and nonces, not merely replay old ones.

### 3.1. Concrete Attack Scenario

```mermaid
sequenceDiagram
    participant C as Client holding secret S
    participant G as Gateway / Logging
    participant A as Actor with log read access
    participant V as HMAC Verifier
    C->>G: Authorization keyId=Base64URL(S), signature=M1
    G->>G: Logs keyId as "non-sensitive" metadata
    A->>G: Reads log/keyId
    A->>A: Decodes -> recovers secret S
    A->>A: Crafts new request, timestamp T2, nonce N2, HMAC(S)
    A->>V: Forged request with valid MAC
    V->>V: HMAC matches while key remains unrevoked
```

This is **not a simple replay attack**. Once an attacker recovers the secret, they can sign **arbitrarily many new messages**, picking methods, URIs, and bodies within the algorithm and credential's scope. Timestamps and nonces cannot stop someone possessing the secret, because they can generate fresh valid timestamps and nonces.

Even then, a valid credential **still does not grant unlimited permissions**: authorization must restrict principal, scope, tenant, and resource. If secret compromise is suspected, **revoke/rotate the key** and investigate side effects—never merely scrub logs or rename the key ID.

### 3.2. Public IDs Do Not Mean Unrestricted Broadcast

When IDs contain no secrets, leaking an ID **does not directly allow MAC computation**. Still, it can facilitate:

- Enumerating/probing existing credentials if error responses reveal too much detail.
- Correlating clients, environments, or rotation cycles.
- Guessing internal architecture if IDs include internal prefixes.
- DoS via lookups for floods of non-existent key IDs.

Therefore still enforce intentional logging, ID length caps, rate limits, appropriate error responses, and metadata protections. **Do not design IDs to be secrets**, yet never treat ID metadata as wholly harmless to privacy or operations.

## 4. Proper Design: Opaque Key ID and Independent Secret Registry

### 4.1. Two Independent Random Draws

For a new credential:

```java
SecureRandom rng = new SecureRandom();

byte[] idBytes = new byte[16];
rng.nextBytes(idBytes);
String keyId = "kid_" + Base64.getUrlEncoder()
        .withoutPadding().encodeToString(idBytes);

byte[] secretBytes = new byte[32];
rng.nextBytes(secretBytes); // NEVER derived from idBytes.
```

Calling **one `SecureRandom` instance** twice sequentially yields independent outputs with distinct data—proper independent CSPRNG generation. You do not need two PRNG types or two machines just to separate IDs from secrets. Ensure the entropy source and CSPRNG are securely configured for your platform.

Another option is generating a **random UUID v4** for the ID and a separate 256-bit raw secret; if you use ULID/KSUID, note they **can leak creation timestamps**. Never set `keyId = trunc(secret)` to save one random call.

### 4.2. The Registry Holds Mappings and Policies

```text
Credential registry (internal, access-controlled)
└── (audience, clientId, keyId)
    ├── principalId
    ├── secretReference -> raw HMAC secret bytes
    ├── algorithm = HmacSHA256
    ├── canonicalVersion = keyid-separated-v1
    ├── status = ACTIVE / RETIRING / REVOKED
    ├── notBefore, notAfter (if applicable)
    ├── scopes, allowedTenants
    └── createdAt, rotatedAt, revokedAt
```

A suitable lookup identifier is typically:

```text
lookupKey = (expectedAudience, claimedClientId, claimedKeyId)
```

- `expectedAudience` comes from **trusted verifier configuration**, never chosen freely by the client.
- `claimedClientId`/`claimedKeyId` remain **unverified hints** until MAC verification.
- The registry returns **one unique** key record; the verifier checks algorithm/version, status, and raw secret.
- Only after a valid MAC do we bind the authenticated principal/scopes from the **verified record**.
- Never treat self-asserted scopes in `Authorization` as permissions, even when signed; enforce real policies.

`keyId` may collide across two clients or two audiences if the namespace permits, as long as the composite key separates them cleanly. Avoid looking up by `keyId` alone and accidentally picking another tenant's secret.

### 4.3. Collisions, Formatting, Provisioning, and Durable Storage

A 16-byte CSPRNG token has **128 bits**, making random collisions negligible at typical scale, though **not strictly zero**. The registry must enforce a **unique constraint or atomic create-if-absent** on namespace:

```text
(audience, clientId, keyId)
```

On collision, **generate a new ID** and retry insertion. Never overwrite an existing ID's secret to "resolve a collision," and never allow unconditional upserts to clobber existing credentials.

A clean public grammar:

```text
^kid_[A-Za-z0-9_-]{22}$
```

After matching 22 Base64URL characters, strictly decode to **16 bytes** and re-encode verbatim to reject noncanonical pad bits. This format needs no spaces, colons, Unicode, or user-controlled text. The `kid_` prefix is a **public label**, never an encoding of the secret.

### 4.4. Secret Reference Is Not a Secret-Derived Key ID

A secret manager may use a vault path, key name, or version:

```text
secret-manager://payments/prod/worker-42/v7
```

This is an **internal locator**, not HMAC key bytes. Keep the mapping from opaque `keyId` to locator inside the registry; the verifier/crypto service uses dedicated permissions to read the raw secret. Putting the raw locator into the public ID **does not necessarily leak the raw secret**, yet reveals infrastructure structure, tenant names, and environment names. Prefer opaque public IDs.

Never rely on secret-at-rest encryption to justify shipping key material (plaintext or decodable) inside `keyId`.

## 5. Binding the Selected Key ID in the Canonical HMAC

### 5.1. Non-Secret ID Must Still Be Signed

A common mistake is treating `keyId` as metadata needing no integrity protection, letting gateways or clients alter it post-signing:

```text
canonical = method + "\n" + rawTarget + "\n" + bodyHash
Authorization: HMAC-SHA256 keyId=K1, signature=MAC(secretK1, canonical)
```

If `keyId` is missing from the canonical input, multiple key records sharing a secret (from aliases, migrations, or provisioning bugs) make **key substitution** indistinguishable. Furthermore, audits and credential selection lose cryptographic binding to the request.

The contract should **sign both `clientId` and `keyId`**:

```text
canonical = join(LF, [
  "HMAC-SHA256", contractVersion, audience, clientId, keyId,
  method, rawTarget, contentType, bodyHash,
  idempotencyKey, timestamp, nonce
])
rawMac = HMAC-SHA256(rawSecretBytes, UTF8(canonical))
```

If an attacker changes `keyId` from K1 to K2 while keeping the old raw MAC, the server computes the expected MAC over a canonical string **containing K2** and rejects—even if both IDs mistakenly point to **the same secret**.

**Never include `signature` itself in the signed data**, as the signature is the output of HMAC. When using custom `Authorization`, parse into named fields and insert the `keyId`/`clientId` **values** into the canonical string per contract—never signing the raw header containing the signature.

### 5.2. Example Request and Canonical Contract `keyid-separated-v1`

Illustrative request:

```http
POST /v1/payouts?tenant=merchant-42 HTTP/1.1
Host: payments.example.test
Content-Type: application/json
Authorization: HMAC-SHA256 clientId="payout-worker-prod", keyId="kid_q0Wj7T1vJmVopTZ-8P5RXA", timestamp="1700000000", nonce="<nonce>", signature="<mac>"
Idempotency-Key: <operation-token>
X-Content-SHA256: <body-hash>

{"amount":120000,"currency":"VND"}
```

`<...>` strings are placeholders, and timestamp `1700000000` is an old fixture **no longer fresh for live traffic**. `Authorization: HMAC-SHA256 ...` is a **custom teaching scheme** not automatically recognized by every HTTP server; client and server must implement the same grammar.

Canonical `keyid-separated-v1` consists of **12 UTF-8 lines**, joined by LF, **no trailing LF**:

```text
HMAC-SHA256
keyid-separated-v1
payments-api-prod
payout-worker-prod
kid_q0Wj7T1vJmVopTZ-8P5RXA
POST
/v1/payouts?tenant=merchant-42
application/json
<body-sha256-base64url>
<idempotency-key>
1700000000
<nonce-base64url>
```

| Line | Data | Principle |
| --- | --- | --- |
| 1–2 | Algorithm + version | Pins HMAC-SHA256 algorithm and contract. |
| 3 | Audience | `payments-api-prod`, set by trusted verifier config. |
| 4 | Client ID | Parsed value; must match credential registry. |
| **5** | **Key ID** | **Independent opaque ID**, signed verbatim, contains no secret. |
| 6–7 | HTTP method/raw request-target | Binds signature to operation and tenant. |
| 8–9 | Content-Type/body SHA-256 | Protects semantics and exact body bytes. |
| 10 | Idempotency-Key | Kept across retries of same operation to avoid duplicate business work. |
| 11–12 | Timestamp/nonce | Fresh per signed attempt; prevents replay. |

The illustrative contract specifies:

- Method `POST`; raw URI matching `/v1/payouts?tenant=[A-Za-z0-9_-]{1,64}`; exact Content-Type `application/json`; `Content-Encoding` absent or `identity`.
- `clientId` matches `[A-Za-z0-9_-]{1,64}`; `keyId` is `kid_` + 22 canonical Base64URL chars; `nonce` and `Idempotency-Key` are 22 Base64URL chars (16 bytes).
- Timestamp is **canonical decimal Unix epoch seconds**, no whitespace, no milliseconds, e.g., 300-second past and 60-second future window.
- Body hash and HMAC-SHA256 are **raw 32 bytes** encoded as 43 unpadded Base64URL chars, strictly decoded before MAC comparison.
- Server must catch duplicate headers, framing/`Content-Encoding` mismatches, parser ambiguities, and oversized bodies before business handling.
- If `Idempotency-Key` affects side effects, sign it (as in line 10) and store it in a **dedicated business idempotency store**.

### 5.3. Recognizing the Proper Request Trust Boundary

```mermaid
sequenceDiagram
    autonumber
    participant C as Client signer
    participant G as Gateway / Proxy
    participant V as HMAC verifier
    participant R as Credential registry / secret manager
    participant N as Shared nonce store
    participant B as Business service
    C->>C: Generate opaque ID and separate secret at provisioning
    C->>C: Pick keyId; sign canonical including keyId
    C->>G: Authorization keyId + signature, method/URI/body
    G->>V: Signed request data at trust boundary
    V->>V: Parse keyId; treat as untrusted lookup hint
    V->>R: Lookup (audience, clientId, keyId)
    R-->>V: Secret/key status/policy of exact record
    V->>V: Rebuild canonical; HMAC verify
    alt Invalid MAC or revoked key
        V-->>C: Reject authentication
    else Valid MAC and fresh timestamp
        V->>N: Atomic claim nonce
        N-->>V: CLAIMED or REPLAYED
        V->>B: Authenticated principal and validated operation
        B->>B: Authorization + business idempotency
    end
```

If a gateway **rewrites URIs, normalizes queries, mutates bodies, or strips `Authorization`** before the verifier builds the canonical string, MAC fails even with a valid key ID. The fix is verifying at the proper boundary and preserving signed bytes/trusted metadata—**never dropping `keyId`/URI/body from signing to hide mismatches**.

## 6. Credential Lifecycle: Provisioning, Rotation, and Revocation

### 6.1. Issuing a New Key

A credential provisioning workflow can include:

1. Identify the organization-authorized `audience` and `clientId`/principal.
2. Generate an independent **opaque `keyId`**, enforcing uniqueness via atomic insert.
3. Generate an independent strong **raw secret**, e.g., 32 CSPRNG bytes for HMAC-SHA256.
4. Store the secret in a secret manager/KMS or protected vault; registry holds `secretReference` and policy metadata.
5. Deliver the secret to the client over a secure provisioning channel, avoiding logs or repeated exposure; consider one-time reveal.
6. Mark the key `ACTIVE` once all infrastructure is ready; client stores the `(keyId, secret)` pair, never an ID embedding the secret.
7. Test signing with the new key and target audience before production traffic cutover.

An observable Key ID is not a secret transport channel. Never use emails, error responses, or routine HTTP request headers to "remind" someone of raw key bytes.

### 6.2. Rotating Keys

```text
Before:
  clientId=C, keyId=K_old, secret=S_old, ACTIVE

Transition:
  K_old / S_old -> RETIRING (until permitted deadline)
  K_new / S_new -> ACTIVE   (new ID, new independent secret)

After:
  K_old / S_old -> REVOKED
  K_new / S_new -> ACTIVE
```

Never rename `K_old` to `K_new` while keeping `S_old` and call it rotation. If the raw secret leaked, **revoke the compromised key material**, not just the ID. Anyone holding the old secret can keep forging MACs if the server still honors it.

An API can allow `RETIRING` keys during a bounded overlap; `REVOKED` must be rejected **even when the MAC is mathematically valid**. Never fall back to trying every key/algorithm when a signature fails to match the declared key ID.

### 6.3. Selecting Keys on Retries and Avoiding Idempotency Confusion

For a business operation with `Idempotency-Key=OP`, attempt 1 and attempt 2 may use different credentials due to rotation:

```text
Attempt 1: (keyId=K_old, secret=S_old), timestamp=T1, nonce=N1
Attempt 2: (keyId=K_new, secret=S_new), timestamp=T2, nonce=N2

Same authenticated client principal, same OP, same method/URI/body.
```

The system must:

- Re-sign **keyId, timestamp, and nonce** for the new attempt with its matching secret.
- Scope nonces by `(audience, authenticatedPrincipal, nonce)` so rotating key IDs never grants a fresh replay namespace for old nonces.
- Scope business idempotency by **principal/audience/OP and a stable request fingerprint**, not merely by key ID, preventing duplicate payouts.
- Re-authenticate and re-authorize **each attempt**, even when OP's result is already stored.
- Never auto-retry payout-creating POSTs without reliable idempotency/reconciliation.

### 6.4. When a Secret Was Embedded in an ID or Leaked via Logs

This is a **credential exposure incident**, not just a naming bug. Appropriate response steps per organizational policy:

- **Stop generating IDs from secrets**, blocking code/config that emits secret-in-ID.
- **Revoke and rotate the actual raw secrets** at risk of exposure; issue new independent opaque `keyId`s.
- Restrict access to logs, traces, support tickets, and exports/backups containing old IDs; apply sensitive-data and retention policies.
- Investigate forged requests, anomalous key lookups, accessed tenants/actions, and signs of replay or side effects.
- Update SDKs/gateways/registries with an explicit migration rollout deadline.
- Never declare the incident resolved merely by **stripping a prefix**, **hashing the old key ID**, or **rotating the name** while keeping the exposed secret.

**Never paste suspected-compromised secrets into incident reports to prove the bug.** Reference incident IDs, redacted key record IDs, and privileged audit channels.

## 7. Java 17: Issuing Independent Key ID and HMAC Secret, Verifying via Registry

The `KeyIdNoSecretDemo.java` program below uses **JDK 17+ only**. It generates **each key ID and raw secret via two independent CSPRNG calls**, stores registry records, signs requests per `keyid-separated-v1`, and verifies using **the secret looked up by ID**—never extracting secrets from ID contents.

Scenarios:

1. Issue `ACTIVE` credential: `kid_<22 Base64URL chars>` from 16 random bytes, **separate 32-byte secret**.
2. Create operation `POST /v1/payouts?tenant=merchant-42` with an Idempotency-Key and body snapshot.
3. Client signs with secret; server looks up `(audience, clientId, keyId)`, computes body SHA-256 and HMAC, and compares raw MAC bytes.
4. Replaying the exact signed attempt is blocked by the simulated nonce store.
5. **Altering key ID post-sign** while keeping the old MAC: signature mismatches.
6. Issue new key with new ID/new secret and re-sign a new attempt; verifier authenticates it.
7. Revoke old key; requests validly signed with the old secret are rejected per **key status**.
8. Two clients can hold **the same key ID text** with different secrets/namespaces; changing `clientId` in the request does not make the old signature pass.
9. Valid MAC targeting an unauthorized tenant is rejected by **authorization**.

**Limitations:** This is a single-JVM simulation, not an HTTP server or payment system. Registry and nonce store live in RAM without TTLs, cross-node atomicity, persistence, a real key manager, a duplicate HTTP header parser, business transactions, or an Idempotency-Key result store. **Never deploy demo code directly into production.**

### 7.1. Complete Source Code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Base64;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class KeyIdNoSecretDemo {
    private static final String AUDIENCE = "payments-api-prod";
    private static final String CLIENT = "payout-worker-prod";
    private static final long PAST = 300;
    private static final long FUTURE = 60;

    private static final Pattern CLIENT_ID = Pattern.compile(
            "[A-Za-z0-9_-]{1,64}");
    private static final Pattern KEY_ID = Pattern.compile(
            "kid_[A-Za-z0-9_-]{22}");
    private static final Pattern TARGET = Pattern.compile(
            "/v1/payouts\\?tenant=[A-Za-z0-9_-]{1,64}");
    private static final Pattern EPOCH_SECONDS = Pattern.compile(
            "[1-9][0-9]{0,11}");

    private static final Base64.Encoder ENCODE =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DECODE =
            Base64.getUrlDecoder();

    private KeyIdNoSecretDemo() {}

    enum Status { ACTIVE, REVOKED }

    record KeyRef(String audience, String clientId, String keyId) {}

    record Credential(
            String audience, String clientId, String keyId,
            byte[] rawSecret, Status status) {
        Credential {
            rawSecret = Objects.requireNonNull(rawSecret).clone();
        }

        @Override public byte[] rawSecret() {
            return rawSecret.clone();
        }
    }

    record Operation(
            String clientId, String keyId, String method,
            String rawTarget, String contentType, byte[] body,
            String idempotencyKey) {
        Operation {
            body = Objects.requireNonNull(body).clone();
        }

        @Override public byte[] body() {
            return body.clone();
        }
    }

    record SignedAttempt(
            Operation operation, String timestamp, String nonce,
            String bodyHash, String signature) {}

    enum Verdict {
        ACCEPTED, INVALID_INPUT, INVALID_CREDENTIAL,
        OUTSIDE_WINDOW, BAD_MAC, REPLAYED, FORBIDDEN
    }

    // In-JVM simulated registry only; not a real secret manager.
    static final class Registry {
        private final ConcurrentMap<KeyRef, Credential> credentials =
                new ConcurrentHashMap<>();

        Credential issue(String audience, String clientId,
                         SecureRandom rng) {
            if (!CLIENT_ID.matcher(clientId).matches()) {
                throw new IllegalArgumentException("Invalid clientId");
            }
            for (int tryNumber = 0; tryNumber < 10; tryNumber++) {
                byte[] idBytes = new byte[16];
                byte[] secretBytes = new byte[32];

                // TWO independent random buffers.
                rng.nextBytes(idBytes);
                rng.nextBytes(secretBytes);

                String keyId = "kid_" + ENCODE.encodeToString(idBytes);
                Credential credential = new Credential(
                        audience, clientId, keyId, secretBytes,
                        Status.ACTIVE);
                KeyRef ref = new KeyRef(audience, clientId, keyId);

                // Forbid overwriting credential if ID unexpectedly collides.
                Credential previous =
                        credentials.putIfAbsent(ref, credential);

                Arrays.fill(idBytes, (byte) 0);
                Arrays.fill(secretBytes, (byte) 0);

                if (previous == null) {
                    // In real apps, provision secret over a protected
                    // channel and store only a ref in the registry.
                    return credential;
                }
            }
            throw new IllegalStateException("Could not allocate key ID");
        }

        Credential lookup(KeyRef ref) {
            return credentials.get(ref);
        }

        void registerForTest(Credential credential) {
            KeyRef ref = new KeyRef(
                    credential.audience(), credential.clientId(),
                    credential.keyId());
            if (credentials.putIfAbsent(ref, credential) != null) {
                throw new IllegalArgumentException("Duplicate key record");
            }
        }

        void revoke(KeyRef ref) {
            credentials.computeIfPresent(ref, (ignored, old) ->
                    new Credential(old.audience(), old.clientId(),
                            old.keyId(), old.rawSecret(),
                            Status.REVOKED));
        }
    }

    // Simulates single-JVM claim only: no TTL, failover, or multi-node.
    static final class DemoNonceStore {
        private final Set<String> used =
                ConcurrentHashMap.newKeySet();

        boolean claim(String principal, String nonce) {
            return used.add(AUDIENCE + "|" + principal + "|" + nonce);
        }
    }

    static byte[] strictBase64Url(
            String text, int textLength, int bytesLength) {
        if (text == null || text.length() != textLength
                || !text.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid Base64URL syntax");
        }
        byte[] bytes = DECODE.decode(text);
        if (bytes.length != bytesLength
                || !ENCODE.encodeToString(bytes).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return bytes;
    }

    static String newToken(SecureRandom rng) {
        byte[] bytes = new byte[16];
        rng.nextBytes(bytes);
        String value = ENCODE.encodeToString(bytes);
        Arrays.fill(bytes, (byte) 0);
        return value;
    }

    static void validateOperation(Operation op) {
        if (op == null || op.clientId() == null
                || !CLIENT_ID.matcher(op.clientId()).matches()
                || op.keyId() == null
                || !KEY_ID.matcher(op.keyId()).matches()) {
            throw new IllegalArgumentException("Bad client/key ID");
        }
        strictBase64Url(op.keyId().substring(4), 22, 16);
        if (!"POST".equals(op.method())
                || op.rawTarget() == null
                || !TARGET.matcher(op.rawTarget()).matches()
                || !"application/json".equals(op.contentType())) {
            throw new IllegalArgumentException("Bad request target/type");
        }
        if (op.body().length == 0 || op.body().length > 1_048_576) {
            throw new IllegalArgumentException("Invalid body size");
        }
        strictBase64Url(op.idempotencyKey(), 22, 16);
    }

    static void validateAttempt(SignedAttempt a) {
        if (a == null) {
            throw new IllegalArgumentException("Missing attempt");
        }
        validateOperation(a.operation());
        if (a.timestamp() == null
                || !EPOCH_SECONDS.matcher(a.timestamp()).matches()) {
            throw new IllegalArgumentException("Invalid epoch seconds");
        }
        strictBase64Url(a.nonce(), 22, 16);
    }

    static byte[] sha256(byte[] bytes)
            throws GeneralSecurityException {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    }

    static String canonical(SignedAttempt a, String bodyHash) {
        validateAttempt(a);
        strictBase64Url(bodyHash, 43, 32);
        Operation op = a.operation();

        return String.join("\n",
                "HMAC-SHA256",
                "keyid-separated-v1",
                AUDIENCE,
                op.clientId(),
                op.keyId(), // Exact ID; contains no rawSecret.
                op.method(),
                op.rawTarget(),
                op.contentType(),
                bodyHash,
                op.idempotencyKey(),
                a.timestamp(),
                a.nonce());
        // 12 UTF-8 lines, LF-delimited, no trailing LF.
    }

    static byte[] hmac(byte[] rawSecret, String canonicalText)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(rawSecret, "HmacSHA256"));
        return mac.doFinal(
                canonicalText.getBytes(StandardCharsets.UTF_8));
    }

    static SignedAttempt sign(
            Operation op, Credential credential,
            Clock clock, SecureRandom rng)
            throws GeneralSecurityException {
        validateOperation(op);
        if (!op.clientId().equals(credential.clientId())
                || !op.keyId().equals(credential.keyId())
                || !AUDIENCE.equals(credential.audience())) {
            throw new IllegalArgumentException("Credential mismatch");
        }

        String timestamp =
                Long.toString(Instant.now(clock).getEpochSecond());
        String nonce = newToken(rng);
        String bodyHash = ENCODE.encodeToString(sha256(op.body()));
        SignedAttempt unsigned = new SignedAttempt(
                op, timestamp, nonce, bodyHash, "");
        String signature = ENCODE.encodeToString(
                hmac(credential.rawSecret(), canonical(unsigned, bodyHash)));
        return new SignedAttempt(
                op, timestamp, nonce, bodyHash, signature);
    }

    static Verdict verify(
            SignedAttempt received, Registry registry,
            Clock serverClock, DemoNonceStore nonceStore)
            throws GeneralSecurityException {
        try {
            validateAttempt(received);
            Operation op = received.operation();

            // clientId/keyId are UNTRUSTED LOOKUP HINTS until MAC passes.
            KeyRef ref = new KeyRef(AUDIENCE, op.clientId(), op.keyId());
            Credential registered = registry.lookup(ref);
            if (registered == null
                    || registered.status() != Status.ACTIVE) {
                return Verdict.INVALID_CREDENTIAL;
            }

            long now = Instant.now(serverClock).getEpochSecond();
            long signedTime = Long.parseLong(received.timestamp());
            if (signedTime < Math.subtractExact(now, PAST)
                    || signedTime > Math.addExact(now, FUTURE)) {
                return Verdict.OUTSIDE_WINDOW;
            }

            byte[] actualDigest = sha256(op.body());
            byte[] headerDigest =
                    strictBase64Url(received.bodyHash(), 43, 32);
            if (!MessageDigest.isEqual(actualDigest, headerDigest)) {
                return Verdict.BAD_MAC;
            }

            byte[] supplied =
                    strictBase64Url(received.signature(), 43, 32);
            byte[] expected = hmac(
                    registered.rawSecret(),
                    canonical(received, ENCODE.encodeToString(actualDigest)));
            if (!MessageDigest.isEqual(expected, supplied)) {
                return Verdict.BAD_MAC;
            }

            // Nonce scoped by authenticated principal, NOT solely keyId.
            if (!nonceStore.claim(
                    registered.clientId(), received.nonce())) {
                return Verdict.REPLAYED;
            }

            // Simulated authorization: allowed only for tenant merchant-42.
            if (!"/v1/payouts?tenant=merchant-42"
                    .equals(op.rawTarget())) {
                return Verdict.FORBIDDEN;
            }
            return Verdict.ACCEPTED;
        } catch (IllegalArgumentException | ArithmeticException ex) {
            return Verdict.INVALID_INPUT;
        }
    }

    static Operation withCredential(
            Operation op, String clientId, String keyId) {
        return new Operation(
                clientId, keyId, op.method(), op.rawTarget(),
                op.contentType(), op.body(), op.idempotencyKey());
    }

    static Operation withTarget(Operation op, String target) {
        return new Operation(
                op.clientId(), op.keyId(), op.method(), target,
                op.contentType(), op.body(), op.idempotencyKey());
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        SecureRandom random = new SecureRandom();
        Clock clock = Clock.fixed(
                Instant.ofEpochSecond(1_700_000_000L), ZoneOffset.UTC);
        Registry registry = new Registry();
        DemoNonceStore nonceStore = new DemoNonceStore();

        Credential first = registry.issue(AUDIENCE, CLIENT, random);
        Credential rotated = registry.issue(AUDIENCE, CLIENT, random);

        // Print ONLY PUBLIC ID; never print/encode secret in logs.
        System.out.println("Opaque ID syntax valid: "
                + KEY_ID.matcher(first.keyId()).matches());

        Operation op = new Operation(
                CLIENT, first.keyId(), "POST",
                "/v1/payouts?tenant=merchant-42",
                "application/json",
                "{\"amount\":120000,\"currency\":\"VND\"}"
                        .getBytes(StandardCharsets.UTF_8),
                newToken(random));

        SignedAttempt attempt1 = sign(op, first, clock, random);
        System.out.println("Valid signed request: "
                + verify(attempt1, registry, clock, nonceStore));
        System.out.println("Same signed attempt replay: "
                + verify(attempt1, registry, clock, nonceStore));

        // Alter ID while keeping old body/nonce/timestamp/MAC.
        Operation replacedKey =
                withCredential(op, CLIENT, rotated.keyId());
        SignedAttempt tampered = new SignedAttempt(
                replacedKey, attempt1.timestamp(), attempt1.nonce(),
                attempt1.bodyHash(), attempt1.signature());
        System.out.println("Changed keyId, old MAC: "
                + verify(tampered, registry, clock, nonceStore));

        // Re-sign using NEW secret and NEW keyId.
        Operation rotatedOp =
                withCredential(op, CLIENT, rotated.keyId());
        SignedAttempt attempt2 =
                sign(rotatedOp, rotated, clock, random);
        System.out.println("Valid rotated credential: "
                + verify(attempt2, registry, clock, nonceStore));
        System.out.println("Same operation key after rotation: "
                + op.idempotencyKey()
                    .equals(rotatedOp.idempotencyKey()));

        // Client can still compute valid math MAC with old secret,
        // yet REVOKED credential must be rejected.
        registry.revoke(new KeyRef(AUDIENCE, CLIENT, first.keyId()));
        SignedAttempt afterRevocation =
                sign(op, first, clock, random);
        System.out.println("Revoked key rejected: "
                + verify(afterRevocation, registry, clock, nonceStore));

        // Simulate two clients sharing the same keyId TEXT yet distinct secrets.
        byte[] otherSecret = new byte[32];
        random.nextBytes(otherSecret);
        registry.registerForTest(new Credential(
                AUDIENCE, "other-worker-prod", first.keyId(),
                otherSecret, Status.ACTIVE));
        Arrays.fill(otherSecret, (byte) 0);

        Operation wrongClient = withCredential(
                op, "other-worker-prod", first.keyId());
        SignedAttempt alteredClient = new SignedAttempt(
                wrongClient, attempt1.timestamp(), attempt1.nonce(),
                attempt1.bodyHash(), attempt1.signature());
        System.out.println("Changed clientId, old MAC: "
                + verify(alteredClient, registry, clock, nonceStore));

        // MAC may be valid yet authenticated principal lacks permission
        // to act on a different tenant.
        Operation forbidden = withTarget(
                rotatedOp, "/v1/payouts?tenant=merchant-99");
        SignedAttempt signedForbidden =
                sign(forbidden, rotated, clock, random);
        System.out.println("Valid MAC, unauthorized tenant: "
                + verify(signedForbidden, registry, clock, nonceStore));
    }
}
```

Expected output (specific key IDs and signatures differ on each run):

```text
Opaque ID syntax valid: true
Valid signed request: ACCEPTED
Same signed attempt replay: REPLAYED
Changed keyId, old MAC: BAD_MAC
Valid rotated credential: ACCEPTED
Same operation key after rotation: true
Revoked key rejected: INVALID_CREDENTIAL
Changed clientId, old MAC: BAD_MAC
Valid MAC, unauthorized tenant: FORBIDDEN
```

### 7.2. Why Can This Example **Never** Accidentally Derive Key ID from Secret?

In `Registry.issue`, the two outputs are generated separately:

```java
byte[] idBytes = new byte[16];
byte[] secretBytes = new byte[32];

rng.nextBytes(idBytes);
rng.nextBytes(secretBytes);

String keyId = "kid_" + ENCODE.encodeToString(idBytes);
Credential credential = new Credential(
        audience, clientId, keyId, secretBytes, Status.ACTIVE);
```

**No expression reads `secretBytes` to compute `keyId`.** `keyId` depends solely on `idBytes`, while `rawSecret` is used solely for HMAC computation. The registry is the sole bridge between the two values—never a public cryptographic transform of the secret.

`putIfAbsent` prevents two credentials sharing a composite key from overwriting each other in a single-JVM simulation. On collision, the example generates a new ID/secret and retries. Production must enforce uniqueness in storage with appropriate consistency.

### 7.3. Swapping Key ID Must Fail MAC, Even If the Key Exists

`tampered` swaps **`keyId` to another ACTIVE credential** while retaining the previous attempt's signature. The verifier:

1. Looks up **a different secret** via the new ID.
2. Rebuilds the canonical string containing the **new ID**.
3. Computes HMAC and compares raw MACs via `MessageDigest.isEqual`.
4. Returns `BAD_MAC`, claims no nonce, and executes no business effect.

In practice, you can add a **non-production test fixture** where two IDs intentionally point to the **same raw secret** to verify binding: after swapping IDs while keeping the old MAC, the signature **must still fail** because the canonical string changed. That test catches "forgot to sign keyId" bugs without justifying shared secrets across real keys.

### 7.4. Cloning Secrets Does Not Mean Complete Zeroization

`Credential` clones `rawSecret[]` at construction and returns a copy in its getter to stop callers from mutating the underlying array. `Registry.issue` zeroes **temporary buffers** after copying into the record. That reduces stray copies, yet **does not guarantee** secret bytes vanish from the JVM heap, GC, crash dumps, or JCA provider internals.

Real applications must minimize secret lifetime, restrict read permissions, manage keys through an appropriate secret manager/KMS, avoid logging/serializing debug objects containing key bytes, and maintain a revocation plan. Never print `credential.toString()` if a record holds a secret field.

### 7.5. Intentional Limitations

`DemoNonceStore` is merely `ConcurrentHashMap.newKeySet()`, **lacking TTLs and distributed consistency**. Production needs atomic claims (e.g., a shared store with TTLs covering the full timestamp window), fail-closed store error handling, and failover/multi-region analysis.

`validateOperation` checks already-extracted Java fields and is **not an HTTP parser**. Real APIs must block duplicate `Authorization` or `X-Key-Id` headers, header smuggling, invalid framing, unsupported `Content-Encoding`, and proxy rewrites, accepting only method/URI/body bytes agreed upon at the trust boundary.

The example includes `Idempotency-Key` in the MAC, yet implements **no idempotency store or transaction**. `ACCEPTED` is merely the result of the illustrative authentication/replay/authorization checks; it **does not** prove a payout was created exactly once. Never auto-retry payout-creating POSTs without an idempotency/reconciliation contract.

## 8. When an SDK or Gateway Self-Generates Key IDs Improperly

### 8.1. Review Provisioning Data Flows, Not Only Outputs

A static check like `keyId.length() == 26` **cannot** prove the ID is independent of the secret. If an SDK creates a key ID by taking the first 16 bytes of the secret and Base64URL-encoding them, the output **still has 22 characters** and looks completely random.

Therefore, inspect the **data origin**:

```text
Right:
  CSPRNG --(16 bytes)--> idBytes --------> public keyId
     |
     +----(32 bytes)--> secretBytes ------> protected secret store

Wrong:
  CSPRNG --(32 bytes)--> secretBytes --+--> HMAC key
                                      +--> first16/hex/base64/hash --> keyId
```

Inspect code across all layers:

- Credential-issuing services, provisioning scripts, and import/migration jobs.
- SDKs generating key IDs at bootstrap (including mobile, agents, and CI).
- Key managers deriving `kid` from another object, such as an access token or secret manager payload.
- Gateways/plugins deriving an identifier from the secret to "avoid storing a mapping."
- Configuration templates, IaC, and demo/test environments copied into production.

An architectural verification requirement: **zero data flow from raw secret into the public `keyId` field**, whether via `Base64`, substrings, hashes, secret-derived UUIDs, encryption, or a "fingerprint" helper. Only an **internal lookup mapping** from ID to secret reference is allowed.

### 8.2. When Key IDs Are Structured Strings

Some organizations want key IDs carrying prefixes like `kid_live_`, `kid_test_`, or region codes. That **does not constitute secret embedding** if the prefix is non-sensitive public metadata and the remainder is an independent ID:

```text
Acceptable per policy:
  kid_live_<opaque-random-id>
  kid_test_<opaque-random-id>

Unacceptable:
  kid_live_<raw-secret>
  kid_live_<base64-secret>
  kid_live_<first-8-secret-bytes>
```

However, encoding region/client/tenant in the ID leaks metadata, creates coupling, and forces ID churn during infrastructure migrations. In this lesson, a plain `kid_` prefix is preferred while audience/client/status reside in the registry.

**A format check never guarantees secrecy:** a well-formed `kid_live_...` string could still encode a secret in its suffix. Review the **generation pipeline**, not just the regex.

### 8.3. IDs Originating from Vendors or Secret Managers

A cloud KMS/secret manager may provide a **key resource ID, ARN, version ID, or handle**. While these are typically **not raw key material**, they are not automatically suitable for public headers:

- They can reveal cloud account IDs, regions, project/tenant names, and internal layouts.
- They could be abused to call key management APIs if another identity/permission is misconfigured.
- Semantics can change across provider, account, or version migrations.
- Some products pair an "access key ID" with a "secret access key"; these are **two distinct values** and must never be conflated.

Good design issues an **application-level public opaque `keyId`** mapped internally to the cloud locator, while the key manager guards secrets/cryptographic operations under tight permissions. If you do expose a vendor handle as a public ID, review metadata disclosure and integration contracts, and **never embed secret bytes in the handle**.

### 8.4. Wrong Responses Upon Discovering the Issue

| Wrong response | Why unsafe? | Right response |
| --- | --- | --- |
| Rename the ID while keeping the secret that appeared in logs | Anyone who saw the raw secret can still sign. | Revoke/rotate the actual secret; issue a new independent ID. |
| Hash the old ID (which was Base64 secret) and call it fixed | The new ID omits the raw secret, yet **the old secret was already exposed**. | Replace key material and triage exposed data. |
| Delete one dashboard while ignoring log backups | Existing copies remain readable. | Scope exposure, tighten access control, retention, and audits. |
| Narrow the key's permissions without revoking | Holders of the secret can still sign within remaining scope. | Revoke if credential was exposed; reissue least privilege. |
| Wrap the ID in TLS and treat it as secret | TLS only protects transit, not server/telemetry storage of IDs. | Never embed secrets; redact across processing paths. |
| Change `clientId` while retaining the old credential | May still verify MACs if registry allows alias. | Revoke old mapping/key cleanly; add negative tests. |

## 9. Integrating Key ID with Rotation, Replay Protection, and Authorization

### 9.1. HMAC Authentication Boundary

A production verification pipeline typically follows:

```text
HTTP input / Authorization header
    |
    v
Parse and enforce size, duplicate header, grammar, scheme
    |
    v
Lookup (expectedAudience, clientId, keyId) by public ID
    |
    v
Credential policy: status, notBefore/notAfter, algorithm, version
    |
    v
SHA-256(exact body bytes) + reconstruct canonical containing keyId
    |
    v
HMAC(raw secret from protected store, canonical bytes)
    |
    v
MessageDigest.isEqual(expectedRawMac, receivedRawMac)
    |
    v
Timestamp freshness + atomic nonce claim (shared store)
    |
    v
Authenticated principal from credential record
    |
    v
Authorization (tenant, resource, action, scope)
    |
    v
Business idempotency/transaction if endpoint has side effects
```

**At no step does the system "decode `keyId` to get the secret."** Any design needing to decode a public key ID into a raw secret for signing or verification violates this lesson's core principle.

### 9.2. Timing and Oracles When Looking Up Key ID

When a key ID does not exist, lookup may return faster than when it exists. On specialized systems, response times or error codes can let attackers guess valid key IDs. Threat-model-dependent mitigations:

- Enforce rate limits/quotas and ID length caps; forbid wildcard/substring searches.
- Return consistent public authentication errors per contract, avoiding distinguishing "ID exists with wrong MAC" from "ID does not exist" unnecessarily.
- Monitor lookup failures from suspicious sources without logging secrets or expected MACs.
- Protect the registry from full scans or unbounded queries.
- Never rely on arbitrary sleeps as an endpoint-wide constant-time guarantee.

Regardless of key-lookup timing differences, MAC comparison itself must use an appropriate primitive like `MessageDigest.isEqual` over raw MAC bytes rather than `String.equals` leaking MAC prefixes.

### 9.3. Proxies/Gateways Must Not Turn IDs into Secret File Paths

A dangerous backend anti-pattern:

```text
raw input: keyId = "../../../../prod/secret"
openFile("/secrets/" + keyId)
```

Even when `keyId` **contains no secret**, it remains **untrusted input** pre-authentication. Never feed unvalidated IDs into paths, SQL, shell commands, URLs, or key-management APIs enabling path traversal or injection. Enforce an allowlist grammar, parameterized/composite lookups, and protected storage APIs.

In the `kid_[A-Za-z0-9_-]{22}` example, `/` and `.` are rejected, stopping simple path traversal; still, **input validation never replaces secret-store access controls**.

### 9.4. Key ID Never Replaces Authorization

Suppose a key record for principal `payout-worker-prod` is authorized to create payouts for `merchant-42`. A client holding the valid secret can still sign:

```http
POST /v1/payouts?tenant=merchant-99 HTTP/1.1
Authorization: HMAC-SHA256 clientId="payout-worker-prod", keyId="<valid-id>", timestamp="<fresh>", nonce="<new>", signature="<valid-mac>"
```

Even if the verifier authenticates the request, the principal **lacks authority** for tenant `merchant-99`. Policy must inspect the effective operation and server-side scopes/tenants—never inferring permission from `keyId` or from a valid MAC.

When returning a stored result for an `Idempotency-Key`, the system must still authenticate and authorize **the current attempt**, never treating knowledge of an operation key or key ID as sufficient to read sensitive records.

## 10. Test Matrix: Secrets Cannot Flow into Key IDs

Tests must cover **generation**, **formatting**, **credential resolution**, **HMAC binding**, and **exposure paths**. A unit test asserting `ID != secret` is insufficient: Base64 or a hash of the secret already differs from the raw secret text.

| Test case | How to check | Expectation |
| --- | --- | --- |
| Generate ID from separate CSPRNG call | Review `issue`/provisioning data flow | ID uses `idBytes`; secret uses independent `secretBytes`. |
| ID as `Base64(secret)` | Run broken generator against test/migration scanner | Detected and rejected by ID-generation policy. |
| ID as `hex(secret)` | Review generator | Disallow IDs containing reversible key material. |
| ID contains first 4/8/16 bytes of secret | Inspect ID origin | Disallow leaking any secret prefix/suffix. |
| ID as `SHA-256(secret)` | Static review, especially with weak secrets | Disallow symmetric secret digests as public IDs. |
| ID as ciphertext carrying secret | Review protocol/data flow | Never treat encrypted key blobs as routine public IDs. |
| Valid ID | `kid_` + 22 Base64URL chars, canonical decode | Parses 16-byte identifier with zero secret data. |
| ID with `/`, `.`, whitespace, Unicode | Send out-of-allowlist input | Reject before lookup/path/SQL usage. |
| ID with noncanonical pad bits | Decode/re-encode ID suffix | Reject; disallow multiple texts for one ID. |
| Empty/oversized ID | Missing, max-size, regex | Reject; never fall back to default key. |
| Composite lookup | Two clients share the same keyId text | Look up two **distinct** records/secrets. |
| Staging/prod sharing keyId | Different audiences | Zero cross-environment access. |
| Non-existent ID | Simulated valid HMAC with secret outside registry | Reject; never try arbitrary fallback keys. |
| ID altered post-sign | Change `keyId`, keep old signature | `BAD_MAC` or credential reject; halt processing. |
| Two IDs pointing to same secret via test bug | Swap ID while keeping MAC | MAC still fails because `keyId` **is signed**. |
| Change `clientId` post-sign | Look up another client's record | Reject; never use original client's secret. |
| `REVOKED` key | Sign with old secret while registry revoked | Reject despite fresh timestamp and valid math MAC. |
| `RETIRING` key past deadline | Overlap expired | Reject per key policy. |
| Proper rotation | New ID + new independent secret | Sign/verify with new record; no fallback. |
| Timestamp outside window | MAC may be valid | Reject freshness. |
| Replay signed attempt | Same claimed nonce | Reject via shared nonce store. |
| Nonce store unavailable | Cannot verify claim | Fail closed; execute no business logic. |
| Retry with new `keyId` | Same operation/Idempotency-Key, new nonce/MAC | Authenticate new credential; deduplicate business side effects per principal. |
| Unauthorized tenant | Valid MAC | Authorization denies per policy. |
| Gateway alters URI/body | Signed bytes differ | MAC fails or verify at proper trust boundary. |
| Gateway modifies `Authorization` | Scheme/ID/signature stripped or altered | Reject or apply explicit designed delegation. |
| Logs/APM capture raw `Authorization` | Scan/test telemetry | No header/secret leaks; enforce redaction. |
| Secret in error/debug output | Inspect exceptions, `record.toString()`, JSON serializers | Never serialize raw key material. |
| Multi-node credential registry | Same ID has differing status across nodes | Test rollout/invalidation; never accept revoked records. |
| Database collision during provisioning | Concurrent issuance in same namespace | Unique constraint/atomic create prevents overwrite. |

### 10.1. Cross-SDK HMAC Test Vectors

So Java, Go, Node.js, or an independent gateway can verify identical contracts, publish **fixtures with fake secrets**:

- **Independent opaque** `audience`, `clientId`, and `keyId` unrelated to the fake secret.
- Raw test secret (hex/Base64URL) **strictly for test vectors**; never use production secrets.
- Method, raw request-target, Content-Type, and exact body bytes.
- Idempotency-Key, timestamp, nonce, and body SHA-256.
- Canonical request of **12 UTF-8 lines**, LF-delimited with no trailing LF.
- Raw 32-byte HMAC-SHA256 and 43-char unpadded Base64URL signature.
- Negative vectors: swapped `keyId`, swapped `clientId`, wrong audience, revoked key, altered URI/body, replayed nonce, and idempotency conflict.

Debug mismatches in order: **exact record raw secret → canonical bytes → body hash → algorithm → signature encoding → HTTP gateway/transport**. Never take a "matching-looking" key ID as proof the raw secret matches.

## 11. Hands-On Exercise

Design a credential-issuing service and HMAC verifier for endpoint `POST /v1/payouts?tenant={tenantId}`:

1. **Define the invariant:** public key ID is independent of the shared secret—never derived from raw secret, encoded secret, symmetric secret hash, prefix/suffix, or secret-bearing token.
2. **Write generator:** generate a 16-byte ID and 32-byte raw secret via two separate `SecureRandom.nextBytes` calls; build `kid_` + Base64URL ID; never derive ID from secret.
3. **Write registry:** store `(audience, clientId, keyId)` → secret reference/status/scopes with unique constraint and atomic create-if-absent. Each record belongs to exactly one principal/audience.
4. **Provision client:** deliver key ID and secret over a secure channel, placing the ID in identity config and the secret in a secret store; never put secrets in URLs/headers/IDs.
5. **Write canonical request:** 12-line `keyid-separated-v1` covering algorithm/version/audience/client/keyId/method/raw target/Content-Type/body hash/Idempotency-Key/timestamp/nonce.
6. **Write signer:** compute SHA-256 over exact body bytes and HMAC-SHA256 over raw secret bytes, producing a 43-char unpadded Base64URL signature.
7. **Write verifier:** strictly parse Authorization headers/values, query the composite registry key, verify key status and freshness window, reconstruct canonical from the actual request, and compare raw MACs with `MessageDigest.isEqual`.
8. **Test key ID tampering:** change header `keyId` to another ACTIVE ID while keeping the old signature; request must fail. Also test a fixture where two IDs intentionally share a secret to prove `keyId` is inside the MAC.
9. **Test multi-client/audience:** let two clients share the same keyId text; confirm lookups never cross principals or prod/staging.
10. **Test rotation/revocation:** issue an independent new ID + raw secret, transition the old key to RETIRING/REVOKED on deadline; post-revocation, HMACs with the old secret must fail.
11. **Add anti-replay:** Unix epoch seconds timestamp, 16-byte nonce per attempt, atomic claim in shared store; set TTL ≥ `past + future + margin`, failing closed on store errors.
12. **Add idempotency:** for payouts, sign and keep Idempotency-Key across retries; store identifies the same logical operation and blocks duplicate business commits.
13. **Test gateway:** header stripping, duplicate Authorization, path/query rewrites, JSON body reserialization; confirm the verifier sees identical canonical fields and registry records.
14. **Audit leak paths:** use test secrets and test telemetry to confirm key IDs contain no secrets and errors/logs/APM never emit Authorization or raw secrets.
15. **Incident drill:** discover a legacy record `keyId = Base64(secret)`; plan revocation, independent secret/ID reissuance, and triage of exposed logs per procedure.

**Self-assessment questions:**

- If `keyId=Base64URL(secret)`, why can an observer seeing the ID sign a brand-new request rather than only replaying an old one?
- Why does using `SHA-256(secret)` as an ID not immediately expose a 256-bit secret yet still remain unsuitable for symmetric HMAC credentials?
- What harm comes from taking the first 16 bytes of a 32-byte secret as the ID, even if brute-forcing the remaining bytes is infeasible?
- Why do `keyId` values typically appear in far more logs and services with broader read permissions than secret managers?
- Does drawing a 16-byte ID and 32-byte secret from the same `SecureRandom` in **two separate calls** violate secret independence?
- Why must `keyId` be included in the canonical request even when the registry maps each key ID to a different secret?
- Why must the server never treat `keyId` as a scope/role or an unvalidated file path?
- If an old key leaked via a legacy ID, does renaming the key ID while keeping the old raw secret prevent HMAC forgery?
- Why must key rotation still key idempotency scopes by authenticated principal instead of key ID?
- If HMAC passes with a valid key and fresh nonce, is the client automatically allowed to create payouts for any tenant?

## 12. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** foundations of keyed hashing and the role of the raw secret.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA Algorithms:** vectors for verifying HMAC-SHA256 independently of HTTP.
- **RFC 9110 — HTTP Semantics:** `Authorization`, HTTP field semantics, authentication/authorization, method/URI, and status codes.
- **RFC 4648 — The Base16, Base32, and Base64 Data Encodings:** Base64URL is a binary-to-text encoding, **not security encryption**.
- **RFC 9421 — HTTP Message Signatures:** standard protocol distinct from the example's custom `keyid-separated-v1`; follow the full RFC contract if implementing it.
- **Java SE 17 API — `java.security.SecureRandom`, `java.security.MessageDigest`, `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.util.Base64`:** entropy, SHA-256, HMAC, and encoding.
- **OWASP Secrets Management Cheat Sheet and Logging Cheat Sheet:** secret management, minimizing credential exposure surfaces, and logging rules.
- **Documentation for your deployed secret manager/KMS and API gateway:** ID lookup, secret-reference permissions, key statuses, header forwarding, failover, and logging differ across platforms.

## 13. Conclusion

**Never embedding secrets in key IDs** is far more than a naming convention. It enforces **two independent security boundaries**: **`keyId` is a credential locator identifier** free to travel in HTTP requests, audits, and telemetry, whereas **the raw shared secret is protected key material** used solely to compute and verify HMACs.

Generate opaque IDs and secrets **independently**, store mappings in a credential registry, look up by `(audience, clientId, keyId)`, sign **the `keyId` value itself** in the canonical request, and enforce rotation/revocation statuses strictly. If raw secrets, encoded secrets, prefixes, or secret-derived digests ever leaked into IDs, **investigate the exposure and rotate the actual secret**, never merely rename the label. Finally, a valid HMAC still relies on timestamp/nonce anti-replay, gateway trust boundaries, retry idempotency, and business authorization—none of which can be replaced by a key ID alone.
