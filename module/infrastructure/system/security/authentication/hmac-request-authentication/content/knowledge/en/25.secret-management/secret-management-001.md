# Storing Shared Secrets

## 1. Why Does How You Store a Shared Secret Determine HMAC Security?

In HTTP request authentication using **HMAC**, the client and server share a secret key — a **shared secret**. The client uses the secret to compute the HMAC over the **canonical request**; the server retrieves the secret corresponding to the client and key ID, recomputes the HMAC, and compares it against the received signature. A valid signature is proof that the signer **has the ability to use a valid secret**, provided canonicalization and verification are implemented correctly.

For example:

```text
HTTP sender                             HMAC verifier
-----------                            -------------
shared secret K                         shared secret K
canonical request C                    reconstruct C from actual received HTTP
HMAC-SHA-256(K, C) = tag               HMAC-SHA-256(K, C) = expected
send tag + metadata             --->   compare tag/expected, replay protection
```

If the secret is leaked, an attacker no longer needs to steal an old request: they can **create a new request with a new timestamp/nonce, compute a valid HMAC, and impersonate a client** within the scope of that secret. Therefore, storing a shared secret is not merely choosing a place to put configuration; it is designing **trust boundaries, access permissions, key lifecycle, and revocation capability**.

The lesson **“Storing Shared Secrets”** belongs to the **Secret management** chapter of the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module. The module focuses on designing HTTP request authentication using HMAC with a shared secret and a canonical request containing method, URI, headers, or body; practicing signature verification, replay protection using timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

**Learning objectives:**

- Explain **where the HMAC key must be kept secret and who is allowed to access it**.
- Distinguish **random key bytes**, Base64/hex representations, encryption at rest, and HSM/KMS MAC invocation permissions.
- Compare secret managers, HSM/KMS, secret files, environment variables, Kubernetes Secrets, and encrypted databases.
- Design a **`(clientId, keyId) → key metadata + secret reference`** catalog following the principle of least privilege.
- Perform **provisioning, rotation, revocation, cache invalidation, auditing, and incident response**.
- Use Java 17 to fetch a secret from a trusted source without hardcoding, check encoding, and create a `Mac` per request.
- Write test vectors, negative tests, and operational checklists to detect misconfigured or leaked keys.

**Key takeaway:** where a shared secret is stored must be designed together with **the capability to use the secret**, not just with “whether it is encrypted or not.” A key encrypted in a database that every service account can read and decrypt is still a poor access-control design.

## 2. Threat Model When Storing HMAC Secrets

We must ask: what does the attacker want, what parts can they access, and what are the consequences?

| Scenario | How can the secret be leaked? | Consequence |
| --- | --- | --- |
| Secret hardcoded in repository | Source, Git history, package, decompilation | Anyone with a copy can sign forged requests |
| Secret in config file committed to Git | CI logs, code review, repo clones | Secret spreads to many copies, hard to revoke |
| Secret in environment variable | Crash dump, debug endpoint, logs, OS-level process inspection | Key can be copied even though it is not in code |
| Container image contains `.env` or secret file | Image registry, layer cache, host node | One compromised image leaks secrets across environments |
| Shared secret sent over HTTP/plaintext | Network interceptor | Attacker signs new requests or captures request copies |
| One shared secret for all clients | Just one client compromised | Can impersonate many clients, large blast radius |
| Service account has permission to read all secrets | Compromised pod/service | Reads secrets of unrelated tenants |
| Logging raw request/secret during debugging | Log/trace vendor, support artifacts | Expands scope of secret exposure |
| Unencrypted plaintext backups | Backup, snapshot, DB export | Secret can persist long after deletion from primary |
| Old key not revoked | Retired secret still verifies | Attacker keeps forging HMACs using old key |
| Multi-node cache does not receive revocation | One node still holds revoked key | Revocation policy does not take effect cluster-wide |

**Desired protection:** the secret reaches **only the right signer and the right verifier** within the necessary scope, over a protected channel, for the required duration, with appropriate logging/backup/incident controls.

### 2.1. How Shared Secrets Differ from Passwords, Tokens, and Public Keys

- **HMAC shared secret**: both the signer and verifier need **the ability to use the same key**. You cannot replace the actual secret with a one-way hash in the database and then use that hash to compute **HMAC with the original secret**.
- **User passwords**: should generally store the result of appropriate password hashing/KDF rather than plaintext. Password hashing rules **do not directly replace** the storage model for random HMAC keys.
- **Bearer tokens**: whoever possesses the token can typically use it to authenticate; a token hash may be stored depending on the protocol. An HMAC key is instead used to generate a MAC **bound to each individual request**.
- **Public/private key pair**: an asymmetric signature verifier may hold only the public key; HMAC is **symmetric**, so the verifier has the ability to generate valid MACs if it knows the key.

If the goal is that **the verifier is strictly incapable of impersonating the client**, an HMAC shared secret may not fit that threat model; consider **asymmetric signatures** with the private key kept only on the sender side.

### 2.2. Should a Shared Secret Be Transmitted with the Request?

**No.** Requests should only carry metadata such as `clientId`, `keyId`, timestamp, nonce, and the MAC tag — **never the raw shared secret**. For example:

```http
POST /v1/orders HTTP/1.1
X-Client-Id: client-42
X-Key-Id: k-2026-11
X-Timestamp: <unix-seconds>
X-Nonce: <fresh-random-nonce>
X-Signature: <base64-hmac>
```

The secret is **pre-provisioned over a trusted channel** to both sides. If the server accepts an `X-Secret` from the request and uses it to verify the HMAC, an attacker can choose their own key and signature; that is **not** authenticating the caller with a registered secret.

## 3. Generating HMAC Secrets: Entropy, Length, and Randomness Source

An HMAC key is a **byte sequence**, not a memorable English string. For `HmacSHA256`, a common practical choice is **32 bytes generated from a CSPRNG**, i.e., **256 random bits**.

```text
SecureRandom
     |
     v
32 random bytes  ----------------->  HMAC-SHA-256 key bytes
     |
     +-- optional Base64URL encoding --> string for provisioning/storage
```

Do not generate an HMAC key using:

```java
String weakKey = "my-company-secret";            // guessable
String weakKey2 = "password123";                  // dictionary word
long weakKey3 = System.currentTimeMillis();       // low entropy
double weakKey4 = Math.random();                  // not a CSPRNG
```

Do not use key ID, client ID, merchant code, or timestamp as the secret. They are **identifiers/metadata**, usually public and predictable.

### 3.1. Tag Length Is Not Secret Length

`HmacSHA256` produces a **full 32-byte tag** whether the secret is 20, 32, or 64 bytes. Do not use `secret.length` as the expected MAC length; the algorithm and truncation policy determine the tag byte count.

A **short but truly random** secret is not the same as a long, low-entropy password. However, since new systems can choose the key size, **32 CSPRNG bytes** is a simple baseline well suited to SHA-256.

### 3.2. Generate Keys During Provisioning, Not on Every Service Startup

The secret must be **consistent between sender and verifier** within a key version. If an API generates a new random secret every time a container starts without provisioning it to the client, the client's signatures will stop matching.

Correct:

```text
Key provisioning:
  generate 32 random bytes -> store in secret manager
  -> deliver to registered client over protected channel
  -> bind to clientId + keyId

Runtime:
  verifier looks up key material for clientId + keyId
  -> compute HMAC, do not generate a different secret
```

When a key needs to be replaced, perform **deliberate key rotation** with a new key ID and clear validity states.

## 4. Choosing Storage: Comparing Common Approaches

There is no single answer for every system; the choice depends on architecture and assurance level.

| Storage approach | Suitable when | Risks and additional requirements |
| --- | --- | --- |
| **Managed secret manager/Vault** | Production with multiple services, needing IAM/audit/rotation | Least privilege, network policy, cache TTL/revocation, secret retrieval |
| **KMS/HSM supporting HMAC** | Wanting to protect key material with a cryptographic boundary and MAC API | Must consider how to provision the shared key to the sender; quota/latency/algorithms, key lifecycle |
| **Database with envelope encryption** | Needing per-client/tenant secrets across very many clients | App must have decrypt permission; DEK/KEK management, audit, migration |
| **Mounted secret file with strict permissions** | Containers/VMs receiving secrets via agent/secret volume | File permissions, tmpfs, refresh/atomic replacement, backups, and host compromise |
| **Environment variable** | Small setups, bootstrap secrets, or dev | Exposed via process inspect/dumps/logging, inherited by child processes; key rotation is hard to control |
| **Kubernetes Secret object** | Kubernetes deployments that already have RBAC and secret delivery | Base64 in manifests **is not encryption**; must protect etcd, RBAC, mounts/secret sync |
| **Plaintext config file in repo** | **Not suitable for production** | Leaked via Git/history/artifacts |
| **Source code/hardcoded** | May only contain **public test keys** | Must not contain production keys |

**Design recommendation:** production should prefer a secret manager or an equivalent key protection solution with fine-grained IAM, auditing, and rotation. Files/env vars can act as a **delivery mechanism from the secret manager into the process**, not by default as a secret store with full lifecycle and audit capabilities.

### 4.1. Why `.env` Is Not Automatically Safe

Putting a secret in `.env` avoids hardcoding it into Java code, but **does not by itself solve**:

- Whether the file gets committed to Git, baked into an image, or included in backups.
- Who has permission to read the file on the host.
- Whether CI prints environment variables into logs or artifacts.
- Whether child processes inherit the secret in their environment.
- How to revoke and change versions when hundreds of pods are running.
- Whether crash dumps, diagnostic endpoints, or support packages include the value.

In dev, a separate uncommitted file may be acceptable per policy. Production requires **managing the provenance, access, and lifecycle** of secrets.

### 4.2. Kubernetes Secret: Base64 Is Not Encryption

Example content of a Secret manifest:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: hmac-client-example
type: Opaque
data:
  hmac-key: <base64-content>
```

`data` in a Kubernetes Secret is Base64-encoded for transport over YAML/JSON APIs, which **does not guarantee encryption at rest**. You must verify:

- Encryption at rest of Kubernetes storage/etcd according to the deployment configuration.
- RBAC: which service accounts can read or mount the Secret.
- Namespace isolation, admission/policy, node compromise.
- File mount vs. env, update propagation, and restart behavior.
- Never commit manifests containing raw encoded production keys to public Git.

If using an external secrets operator, you must also protect **permissions from the cluster to the secret manager** and avoid syncing secrets into unnecessary namespaces.

## 5. Storage Architecture: Separating the Key Catalog from Secret Material

A multi-partner system must look up **the right secret by client and key version**. You should separate:

1. **Key metadata/catalog**: client ID, key ID, state, validity window, principal, secret locator.
2. **Secret material store**: protected raw key bytes, accessed only by an authorized service identity.
3. **HMAC verifier**: retrieves the key per policy and computes the MAC over the actual canonical request received.

```mermaid
flowchart LR
    A[HTTP request clientId/keyId] --> B[Input validation]
    B --> C[Key catalog metadata lookup]
    C --> D{Key belongs to client and is verify-allowed?}
    D -- No --> X[Reject]
    D -- Yes --> E[Secret manager / HSM / KMS]
    E --> F[Get secret bytes or Compute/Verify MAC]
    F --> G[HMAC canonical request]
    G --> H[Compare full tag]
    H --> I[Timestamp + nonce + authorization]
```

The catalog can store an illustrative record:

| Field | Example value | Is it a secret? |
| --- | --- | --- |
| `principalId` | `partner-42` | Not a secret, but security-sensitive data to manage |
| `clientId` | `client-42` | No |
| `keyId` | `k-2026-11` | No |
| `state` | `SIGN_AND_VERIFY` | No |
| `verifyFrom` | `2026-11-01T00:00:00Z` | No |
| `verifyUntil` | `2026-12-15T00:00:00Z` | No |
| `secretLocator` | `secret://hmac/partner-42/k-2026-11` | Reference, not the raw key |
| `secretBytes` | **Only in protected store** | **Yes** |

Do not rely solely on a global `keyId` string if multiple tenants might use the same key ID; lookups should be scoped by **client/principal** and policy.

### 5.1. Client ID and Key ID Are Unauthenticated Before HMAC

A request may send:

```http
X-Client-Id: client-42
X-Key-Id: k-2026-11
```

These are **untrusted lookup hints** before the signature matches. The verifier must:

1. Validate the syntax and length limits of both IDs.
2. Look up **the key record belonging to the right client** and version.
3. Check the key lifecycle (active/verify-only/revoked/expired).
4. Fetch the candidate secret from a trusted source.
5. Compute the HMAC and compare the exact 32-byte raw tag.
6. **Only after the MAC matches**, establish the authenticated principal from verified metadata.

Do not trust a self-asserted `X-Authenticated-Client` header from the Internet, and do not establish a principal merely because a key ID “exists.”

### 5.2. Separating Key Signing and Key Verification

A key can be in the following states:

```text
CREATED / PENDING
      |
      v
SIGN_AND_VERIFY  -->  VERIFY_ONLY  -->  REVOKED / DISABLED
                         |
                         +--> verifyUntil expired
```

- **PENDING**: provisioned, not yet permitted for client use (per policy).
- **SIGN_AND_VERIFY**: the client may use it to sign new requests; the server verifies.
- **VERIFY_ONLY**: used during transition; the server still accepts requests signed with the old key during a grace period, while the sender should stop signing new requests with that key.
- **REVOKED/DISABLED**: must be rejected immediately per policy, not accepted solely because a timestamp appears within window.

**VERIFY_ONLY cannot technically prevent a client from signing with the old key** if the client still holds the secret; it is a **policy/lifecycle state**. The server can only enforce whether that key remains within the permitted verification scope.

## 6. Storing Raw Key Bytes and Understanding Base64/Hex

An HMAC secret is **bytes**. Base64 or hex is merely **a text representation of bytes** for transport/storage in text-oriented systems; they **do not encrypt the secret**.

Example **public test key** (32 bytes):

```text
Raw hex:
00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff

Base64URL, without padding:
ABEiM0RVZneImaq7zN3u_wARIjNEVWZ3iJmqu8zd7v8
```

These are **the exact same byte sequence** in two representations. The Base64URL string has **43 characters** for 32 unpadded bytes. It is not a production secret and must not be reused in real requests.

**Dangerous interoperability bug:**

```java
String encoded = "ABEiM0RVZneImaq7zN3u_wARIjNEVWZ3iJmqu8zd7v8";

// WRONG if the profile specifies the secret is Base64URL-encoded raw bytes:
byte[] wrongKey = encoded.getBytes(StandardCharsets.UTF_8);

// CORRECT: decode the encoding back to the original 32 bytes:
byte[] actualKey = Base64.getUrlDecoder().decode(encoded);
```

With `wrongKey`, HMAC uses **43 ASCII text bytes** instead of **32 key bytes**. A client using the raw key and a server using the Base64 text bytes will compute **different HMACs** despite displaying the same configuration string.

### 6.1. Do Not Use an Auto-Guessing Encoding Function

Avoid fallbacks like:

```text
try Base64 Basic
catch -> try Base64URL
catch -> assume UTF-8 plaintext
catch -> try hex
```

This makes the key format ambiguous and hard to control. Explicitly define **`secretFormat=BASE64URL_NOPAD_256`** for a key version or provisioning source, and **reject** malformed strings.

### 6.2. UTF-8, Unicode, and Password-Like Secrets

If someone configures `secret = "mật-khẩu-bí-mật"`, you would have to specify text-to-bytes encoding, normalization, and entropy. However, **you should not use a human-memorable password as an HMAC key**. For machine-to-machine APIs, prefer **random bytes** and canonical transport encoding.

If a legacy system forces a passphrase, that is **a different protocol requiring a KDF/key-derivation and separate policy**, not taking `passphrase.getBytes` and treating it as a 256-bit key.

## 7. Generating, Provisioning, and Storing Secrets Over a Protected Channel

A key lifecycle starts with **generation**, followed by **registration, delivery, activation, rotation, and revocation**. It is not just picking a value in config.

```mermaid
sequenceDiagram
    autonumber
    participant K as Key provisioning service
    participant S as Secret manager
    participant C as Client/backend sender
    participant V as HMAC verifier
    K->>K: Generate 32 random bytes via CSPRNG
    K->>S: Write secret bytes with keyId and ACL
    K->>C: Deliver secret via protected onboarding channel
    K->>V: Update clientId/keyId metadata + state
    C->>C: Store secret in client's secret manager
    Note over C,V: Once active, client can create HMAC signatures
    C->>V: HTTP signed request + keyId
    V->>S: Read authorized secret / call MAC API
    V->>V: Verify HMAC, timestamp, nonce
```

The **provisioning channel** must protect **confidentiality and integrity**: mutual identity authentication, TLS, minimal read access, and never placing secrets in public chat/email, URL queries, bug reports, or ticket logs.

### 7.1. Who Generates the Key?

Either a server-side onboarding service generates the key and hands it off to the client once, or both parties agree on a valid import/provisioning process. HMAC requires both parties to have **the ability to use the same key material**, so the workflow must ensure the client actually received the exact key without accidentally creating two different copies.

If using a **non-exportable** HSM/KMS, you must clearly explain **how the client obtains the same secret**. You might import a key provisioned to the client into the server's HSM service, or use another provider-supported mechanism; you cannot both have “the server generates a key that is never exported” and expect an external client to know that secret value on its own.

### 7.2. One Secret Per Client or One Shared System-Wide?

Normally, **each client should have its own keyset**:

```text
client-42: k-A, k-B
client-99: k-C
client-100: k-D, k-E
```

When `client-42`'s secret is leaked, the server can revoke that keyset without breaking requests from all other clients. Using a single system-wide secret increases the **blast radius**, complicates auditing, and makes per-partner rotation difficult.

You can have distinct keys per **environment** (dev/staging/production), region, or use case, but key IDs, scopes, and policies must be kept distinct; **never share production secrets with test**.

## 8. Encryption at Rest, Envelope Encryption, KMS, and HSM

**Encrypting secrets at rest** is an important layer of defense, but is only effective when **decryption keys and usage permissions** are managed separately.

### 8.1. Envelope Encryption in a Database

One possible design is:

```text
32-byte HMAC secret
       |
       v
Encrypt with per-record Data Encryption Key (DEK)
       |
       +--> encrypted HMAC secret stored in DB
       |
       +--> DEK wrapped by Key Encryption Key (KEK) in KMS

Runtime verifier:
  authenticate as workload identity
  -> load encrypted record / wrapped DEK
  -> KMS unwrap/decrypt per IAM policy
  -> keep HMAC key material in memory only as needed
  -> compute/verify HMAC
```

Advantage: a database snapshot only contains ciphertext if the keystore is protected separately. However, if an attacker obtains both **the database and the service's KMS decrypt permission**, they can still recover the secret; you need IAM, auditing, rate limiting, network boundaries, incident response, and revocation capability.

### 8.2. When KMS/HSM Computes HMAC Directly

Some key services support **computing/verifying MACs inside the key protection boundary** without returning raw key bytes to the JVM:

```text
verifier -> KMS/HSM VerifyMac(keyId, canonicalBytes, suppliedTag)
          or GenerateMac(keyId, canonicalBytes) then compare tag
```

**Benefit:** reduces secret material present in application memory. **Trade-offs:** latency, quota, availability, cost, supported algorithms, payload size limits, and how the same secret is provisioned to the client.

**Not every KMS supports HMAC MAC operations with arbitrary keys**, and providers/APIs may dictate specific import/provisioning mechanisms. Check the service contract before designing. If the KMS only supports encrypt/decrypt and not HMAC, the application still must **load the plaintext key into memory** to call Java `Mac`.

### 8.3. A Key Encryption Key Is Not an HMAC Shared Secret

A **KEK** is used to encrypt/decrypt key material in storage; an **HMAC secret** is used to sign HTTP requests. Do not use a KMS KEK as the HMAC secret sent to clients, and do not store a raw KEK copy in the database.

Purpose separation (*key separation*) limits the impact when one mechanism is compromised and clarifies lifecycles/permissions.

## 9. Managing Secret Read Access with Workload Identity

A good secret manager is not enough if every service has permission to retrieve every key.

### 9.1. Least-Privilege Rules

- **Verifier service** only has permission to **read/use** keys needed for verification per tenant/namespace.
- **Provisioning service** has permission to **create/rotate**, and does not necessarily serve HTTP traffic.
- **Client backend** only receives the secret of the specific registered client.
- **Support/UI/analytics** have no permission to export raw key material; if metadata is needed, use a metadata API.
- **CI runner** must not use production keys when running unit tests; use public test keys.
- **Operators** have incident-handling access under RBAC and auditing, avoiding shared admin accounts.
- Access permissions must be **audited**, and alerts should trigger on anomalous key queries.

If an application calls the secret manager using **a static credential hardcoded in config**, you have merely shifted the root secret to another bootstrap secret. Prefer **workload identity** or short-lived tokens issued by the platform based on runtime identity.

### 9.2. Workload Identity Differs from Partner Key ID

`X-Key-Id` in an HTTP request is a key version **declared by the client** to help the server look up the secret. The **service account/pod/instance** identity used to call the secret manager is verified by the infrastructure, **not taken from a request header**.

```text
Internet client header:
  clientId / keyId  -> untrusted lookup hints

Server workload identity:
  verifier-service -> permission to read/verify secret granted by IAM
```

Never concatenate user input directly into a secret manager path while bypassing allowlists, tenant boundaries, and canonicalization. For instance, `secret://clients/../../admin/root` must not become a valid locator just because `keyId` contains a matching string.

### 9.3. Looking Up Secrets via Allowlisted Metadata, Not User-Supplied Paths

Pseudocode:

```text
(clientId, keyId) = validateStrict(rawHeaders)
descriptor = catalog.findByClientAndKeyId(clientId, keyId)

if descriptor missing / revoked / not yet valid / expired:
    deny

locator = descriptor.secretLocator   // from trusted catalog
secret = secretManager.read(locator) // using workload identity
verify full HMAC on actual canonical request
```

Do not let an `X-Secret-Path` header or `secretPath` query parameter control secret manager reads. An attacker could use the application as a **confused deputy** to access unrelated secrets.

## 10. Java 17: Encoding/Decoding 32-Byte Key Material Properly

The utility below illustrates **a fixed secret storage/provisioning format**: 32 raw bytes encoded in **Base64URL without padding, 43 ASCII chars**. It performs no network I/O, reads no files/env vars, and prints no keys.

```java
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import java.util.regex.Pattern;

public final class SharedSecretCodecV1 {
    private static final int RAW_BYTES = 32;
    private static final int TEXT_CHARS = 43;
    private static final SecureRandom RANDOM = new SecureRandom();

    private static final Pattern ALPHABET =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    private SharedSecretCodecV1() {}

    // Use only during provisioning over a protected channel.
    public static String generateForProvisioning() {
        byte[] raw = new byte[RAW_BYTES];
        try {
            RANDOM.nextBytes(raw);
            return Base64.getUrlEncoder()
                    .withoutPadding()
                    .encodeToString(raw);
        } finally {
            Arrays.fill(raw, (byte) 0);
        }
    }

    public static byte[] decode32(String encoded) {
        if (encoded == null
                || encoded.length() != TEXT_CHARS
                || !ALPHABET.matcher(encoded).matches()) {
            throw new IllegalArgumentException(
                    "Invalid key encoding");
        }

        byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException(
                    "Invalid key encoding", invalid);
        }

        if (raw.length != RAW_BYTES
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(raw).equals(encoded)) {
            Arrays.fill(raw, (byte) 0);
            throw new IllegalArgumentException(
                    "Noncanonical key material");
        }
        return raw;
    }
}
```

**Explanation:**

- `SecureRandom` is Java's CSPRNG; do not use `Random`/`ThreadLocalRandom` for HMAC secrets.
- `generateForProvisioning()` returns a **String containing the secret**, so the caller must pass it directly to a **protected storage/provisioning channel** and never log it or include it in exceptions. `String` in the JVM is immutable and has no zeroization guarantee.
- `decode32` rejects empty inputs, invalid alphabet characters, missing/extra padding, and noncanonical Base64URL. Base64 does not protect confidentiality.
- `decode32` returns **raw bytes**; the caller **owns the byte array** and should minimize its lifetime and clear temporary arrays when appropriate.
- Zeroizing with `Arrays.fill` is only **best effort** in the JVM; internal copies, provider/JIT behavior, heap snapshots, swap, or crash dumps may still retain copies.
- The 32-byte policy is the V1 baseline. If a key provider specifies a different key size or HMAC profile, design a separate version and run interoperability tests.

### 10.1. Two Common Key Encoding Bugs

**Double encoding:**

```java
// WRONG if alreadyEncoded is already the Base64URL string of the raw key.
String wrong = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(
            alreadyEncoded.getBytes(
                java.nio.charset.StandardCharsets.UTF_8));
```

**Using literal Base64 text as key:**

```java
// WRONG under profile BASE64URL_NOPAD_256:
SecretKeySpec wrongKey = new SecretKeySpec(
        storedBase64.getBytes(
            java.nio.charset.StandardCharsets.UTF_8),
        "HmacSHA256");

// CORRECT:
byte[] keyBytes = SharedSecretCodecV1.decode32(storedBase64);
try {
    SecretKeySpec key = new SecretKeySpec(
            keyBytes, "HmacSHA256");
    // Mac.init(key) ...; do not log secret/key.
} finally {
    java.util.Arrays.fill(keyBytes, (byte) 0);
}
```

JCA `SecretKeySpec` and crypto providers may retain **copies of key material** in memory. Filling the initial array does not prove every copy in the JVM has been completely erased.

## 11. Java 17: Resolving Secrets by Client/Key ID and Key Lifecycle

This is a **Java 17 example using interfaces** for a catalog and secret backend. It illustrates storage security principles: tuple-based key lookup, not trusting headers as principals, fetching the secret only when metadata is valid, keeping bytes short-lived, and **not failing open** when the backend cannot be read.

```java
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.time.Instant;
import java.util.Arrays;
import java.util.Objects;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ManagedHmacKeysV1 {
    private ManagedHmacKeysV1() {}

    public enum State {
        SIGN_AND_VERIFY, VERIFY_ONLY, REVOKED
    }

    public record KeyVersion(
            String principalId,
            String clientId,
            String keyId,
            String secretLocator,
            State state,
            Instant verifyFrom,
            Instant verifyUntil) {

        public KeyVersion {
            Objects.requireNonNull(principalId);
            Objects.requireNonNull(clientId);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(secretLocator);
            Objects.requireNonNull(state);
            Objects.requireNonNull(verifyFrom);
            Objects.requireNonNull(verifyUntil);
            if (!verifyFrom.isBefore(verifyUntil)) {
                throw new IllegalArgumentException(
                        "Invalid key verification interval");
            }
        }
    }

    @FunctionalInterface
    public interface KeyCatalog {
        // Does not return raw secret; returns only trusted metadata.
        Optional<KeyVersion> find(String clientId, String keyId);
    }

    @FunctionalInterface
    public interface SecretStore {
        // Returns a NEW byte[32] owned by caller so it can zeroize.
        // Vault/KMS failures must throw an exception, never return
        // a default key.
        byte[] readOwnedBytes(String trustedLocator);
    }

    public static final class KeyLease implements AutoCloseable {
        private final String principalId;
        private byte[] keyMaterial;

        private KeyLease(String principalId, byte[] source) {
            this.principalId = principalId;
            this.keyMaterial = source.clone();
        }

        public String principalId() {
            return principalId;
        }

        public synchronized byte[] hmacSha256(byte[] canonicalBytes)
                throws GeneralSecurityException {
            Objects.requireNonNull(canonicalBytes);
            if (keyMaterial == null) {
                throw new IllegalStateException(
                        "Key lease is closed");
            }

            // Local Mac per call; do not share mutable Mac.
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(
                    keyMaterial, "HmacSHA256"));
            return mac.doFinal(canonicalBytes);
        }

        @Override
        public synchronized void close() {
            if (keyMaterial != null) {
                Arrays.fill(keyMaterial, (byte) 0);
                keyMaterial = null;
            }
        }
    }

    public static Optional<KeyLease> resolveForVerification(
            String clientId,
            String keyId,
            Clock clock,
            KeyCatalog catalog,
            SecretStore store) {

        Objects.requireNonNull(clock);
        Objects.requireNonNull(catalog);
        Objects.requireNonNull(store);

        // Do not let unauthenticated input control arbitrary paths.
        if (clientId == null || keyId == null
                || !clientId.matches("[A-Za-z0-9._-]{1,80}")
                || !keyId.matches("[A-Za-z0-9._-]{1,80}")) {
            return Optional.empty();
        }

        var recordOpt = catalog.find(clientId, keyId);
        if (recordOpt.isEmpty()) {
            return Optional.empty();
        }

        var record = recordOpt.get();
        Instant now = Instant.now(clock);

        // Defense in depth: metadata must belong to exact lookup tuple.
        if (!clientId.equals(record.clientId())
                || !keyId.equals(record.keyId())
                || record.principalId().isBlank()
                || record.state() == State.REVOKED
                || now.isBefore(record.verifyFrom())
                || !now.isBefore(record.verifyUntil())) {
            return Optional.empty();
        }

        // Locator comes only from trusted catalog, never from raw header.
        byte[] raw = store.readOwnedBytes(
                record.secretLocator());

        if (raw == null) {
            throw new IllegalStateException(
                    "Secret backend returned no key material");
        }

        try {
            if (raw.length != 32) {
                throw new IllegalStateException(
                        "Invalid stored HMAC key length");
            }
            return Optional.of(
                    new KeyLease(record.principalId(), raw));
        } finally {
            // Wipe the copy handed over by SecretStore. KeyLease holds
            // its own copy for the lifetime of the operation.
            Arrays.fill(raw, (byte) 0);
        }
    }
}
```

### 11.1. Using the Lease in the Verifier

After parsing the request and building canonical bytes from **method, raw URI, signed headers, timestamp/nonce, and actual received body bytes**, you can use:

```java
var maybeLease = ManagedHmacKeysV1.resolveForVerification(
        clientId, keyId, clock, keyCatalog, secretStore);

if (maybeLease.isEmpty()) {
    rejectAuthentication();
} else {
    try (var lease = maybeLease.orElseThrow()) {
        byte[] expected = lease.hmacSha256(canonicalBytes);

        // suppliedTag has been decoded/canonical-validated
        // and required to be 32 bytes at the HTTP adapter.
        boolean validMac = expected.length == 32
                && suppliedTag.length == 32
                && java.security.MessageDigest.isEqual(
                        expected, suppliedTag);

        if (!validMac) {
            rejectAuthentication();
        } else {
            // Only AFTER MAC matches:
            // 1. check timestamp window per policy;
            // 2. atomically reserve nonce in replay store;
            // 3. authorize using lease.principalId().
            continueAfterAuthentication(lease.principalId());
        }
    }
}
```

**Integration pseudocode** here uses undefined functions `rejectAuthentication` and `continueAfterAuthentication`; that is adapter/framework logic, **not a standalone runnable Java class**. Never return success when `store.readOwnedBytes` times out or key metadata is not found.

In a real system, timestamp format may be **pre-checked before MAC** to reduce cost, but metadata headers must never be treated as a trusted principal, nor may a nonce be recorded or business side effects executed **before a valid MAC**.

### 11.2. Cache State and KeyLease

`KeyLease` only illustrates **holding the secret for the scope of a single verify operation**. In a high-load system, calling the secret manager on **every HTTP request** may be impractical due to latency and quotas.

You can design a key material cache under strict policies:

- Maximum number of keys and TTL in the JVM.
- Cache scoped by `(clientId, keyId, key version)`, never using raw user input as a path.
- Revalidate revoked/expired status; require **fast cache invalidation** in emergencies.
- Restrict memory dump/diagnostic access and harden the process.
- Never persist cached secrets to disk/logs/snapshots outside policy.
- On a cache miss while the secret manager is unavailable, enforce **fail closed** or an approved fallback mechanism — never generate a new key on the fly.

A secret kept in memory for only a few milliseconds reduces the exposure window, but **does not eliminate** compromise if the application is compromised while using the key. Combine isolation with least privilege.

## 12. Golden Vector: Same Raw Key and Same Bytes Must Produce the Same HMAC

To avoid secret storage/decoding bugs, use a test vector computed from **a public raw key dedicated to unit tests**. Never use that key in production.

Key material:

```text
32 raw bytes, HEX:
00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff

Base64URL without padding:
ABEiM0RVZneImaq7zN3u_wARIjNEVWZ3iJmqu8zd7v8
```

Canonical message for storage tests — **not a full production HTTP request** — contains **5 LF-delimited lines**, with no trailing newline:

```text
HMAC-STORAGE-V1
client:client-42
key-id:k-demo-01
GET
/v1/status
```

The message is **64 UTF-8 bytes** long. With `HmacSHA256` and the raw key above:

```text
Expected tag, 32-byte lowercase HEX:
b26d5da4d81d65a288552cc9975043a49280e49eded9e9f8a8ed65ac1f984ed6

Expected tag, Base64 Basic padded:
sm1dpNgdZaKIVSzJl1BDpJKA5J7e2en4qO1lrB+YTtY=
```

These values were **independently computed** as a fixture. If the server accidentally uses the 43 bytes of Base64URL text as the key instead of decoding to 32 raw bytes, the MAC will **not** match the expected tag.

### 12.1. JUnit 5 Verifying Base64URL and HMAC Key Bytes

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class SharedSecretCodecV1Test {
    static final String TEST_KEY =
            "ABEiM0RVZneImaq7zN3u_wARIjNEVWZ3iJmqu8zd7v8";

    @Test
    void parses32RawBytesFromCanonicalBase64Url() {
        byte[] key = SharedSecretCodecV1.decode32(TEST_KEY);
        try {
            assertEquals(32, key.length);
            assertEquals(
                    "00112233445566778899aabbccddeeff"
                  + "00112233445566778899aabbccddeeff",
                    HexFormat.of().formatHex(key));
        } finally {
            Arrays.fill(key, (byte) 0);
        }
    }

    @Test
    void hmacMatchesIndependentGoldenVector() throws Exception {
        byte[] key = SharedSecretCodecV1.decode32(TEST_KEY);
        byte[] canonical = String.join("\n",
                "HMAC-STORAGE-V1",
                "client:client-42",
                "key-id:k-demo-01",
                "GET",
                "/v1/status")
                .getBytes(StandardCharsets.UTF_8);

        try {
            assertEquals(64, canonical.length);

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(key, "HmacSHA256"));
            byte[] tag = mac.doFinal(canonical);

            assertEquals(
                    "b26d5da4d81d65a288552cc9975043a49280e49eded9e9f8a8ed65ac1f984ed6",
                    HexFormat.of().formatHex(tag));
            assertEquals(
                    "sm1dpNgdZaKIVSzJl1BDpJKA5J7e2en4qO1lrB+YTtY=",
                    Base64.getEncoder().encodeToString(tag));
        } finally {
            Arrays.fill(key, (byte) 0);
        }
    }
}
```

**Note:** `TEST_KEY` in source is only permitted because it is **fixed, public test data** with no production privileges. Never copy that value into `application.yml`, a real secret manager, or production CI.

### 12.2. Negative Tests for Key Encoding

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SharedSecretCodecV1NegativeTest {

    @Test
    void rejectsMalformedSecretEncoding() {
        String[] invalid = {
                null,
                "",
                "short",
                "ABEiM0RVZneImaq7zN3u_wARIjNEVWZ3iJmqu8zd7v8=",
                "ABEiM0RVZneImaq7zN3u_wARIjNEVWZ3iJmqu8zd7v8 ",
                "ABEiM0RVZneImaq7zN3u/wARIjNEVWZ3iJmqu8zd7v8",
                "ABEiM0RVZneImaq7zN3u+wARIjNEVWZ3iJmqu8zd7v8",
                "A".repeat(1_000)
        };
        for (String value : invalid) {
            assertThrows(IllegalArgumentException.class,
                    () -> SharedSecretCodecV1.decode32(value));
        }
    }

    @Test
    void generatorReturnsCanonical256BitKey() {
        String generated =
                SharedSecretCodecV1.generateForProvisioning();

        assertEquals(43, generated.length);
        byte[] raw = SharedSecretCodecV1.decode32(generated);
        try {
            assertEquals(32, raw.length);
        } finally {
            java.util.Arrays.fill(raw, (byte) 0);
        }
    }
}
```

The test above only verifies **format and size**; it cannot prove from **a single observed secret** that entropy is truly 256 bits. Randomness source reliability is ensured by choosing `SecureRandom`, platform configuration, and provisioning procedures.

## 13. JUnit 5: Testing the Key Resolver, State, and Tenant Isolation

To prevent one client from looking up another client's secret, test the resolver with a **mock catalog/secret store**, without putting production secrets into unit tests.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ManagedHmacKeysV1Test {
    private static final String TEST_KEY =
            "ABEiM0RVZneImaq7zN3u_wARIjNEVWZ3iJmqu8zd7v8";

    private static final Clock FIXED = Clock.fixed(
            Instant.parse("2026-11-28T00:00:00Z"), ZoneOffset.UTC);

    private static ManagedHmacKeysV1.KeyVersion record(
            ManagedHmacKeysV1.State state) {
        return new ManagedHmacKeysV1.KeyVersion(
                "partner-42", "client-42", "k-demo-01",
                "vault://test-only/client-42/k-demo-01",
                state,
                Instant.parse("2026-11-01T00:00:00Z"),
                Instant.parse("2026-12-15T00:00:00Z"));
    }

    @Test
    void activeKeyResolvesForCorrectClientOnly() throws Exception {
        ManagedHmacKeysV1.KeyCatalog catalog = (client, key) ->
                "client-42".equals(client)
                    && "k-demo-01".equals(key)
                    ? Optional.of(record(
                        ManagedHmacKeysV1.State.SIGN_AND_VERIFY))
                    : Optional.empty();

        AtomicInteger reads = new AtomicInteger();
        ManagedHmacKeysV1.SecretStore store = locator -> {
            reads.incrementAndGet();
            return SharedSecretCodecV1.decode32(TEST_KEY);
        };

        var found = ManagedHmacKeysV1.resolveForVerification(
                "client-42", "k-demo-01", FIXED, catalog, store);
        assertTrue(found.isPresent());
        try (var lease = found.orElseThrow()) {
            assertEquals("partner-42", lease.principalId());
            assertEquals(32, lease.hmacSha256(
                    new byte[] { 1, 2, 3 }).length);
        }
        assertEquals(1, reads.get());

        assertTrue(ManagedHmacKeysV1.resolveForVerification(
                "client-99", "k-demo-01", FIXED,
                catalog, store).isEmpty());
        assertEquals(1, reads.get(),
                "Cross-tenant lookup must not read client-42 secret");
    }

    @Test
    void revokedKeyIsRejectedBeforeReadingMaterial() {
        ManagedHmacKeysV1.KeyCatalog catalog = (c, k) ->
                Optional.of(record(
                    ManagedHmacKeysV1.State.REVOKED));

        AtomicInteger reads = new AtomicInteger();
        ManagedHmacKeysV1.SecretStore store = locator -> {
            reads.incrementAndGet();
            return SharedSecretCodecV1.decode32(TEST_KEY);
        };

        assertTrue(ManagedHmacKeysV1.resolveForVerification(
                "client-42", "k-demo-01", FIXED,
                catalog, store).isEmpty());
        assertEquals(0, reads.get());
    }

    @Test
    void wrongMetadataTupleIsRejectedBeforeSecretRead() {
        ManagedHmacKeysV1.KeyCatalog catalog = (c, k) ->
                Optional.of(new ManagedHmacKeysV1.KeyVersion(
                        "partner-99", "client-99", "k-demo-01",
                        "vault://wrong-tenant",
                        ManagedHmacKeysV1.State.SIGN_AND_VERIFY,
                        Instant.parse("2026-11-01T00:00:00Z"),
                        Instant.parse("2026-12-15T00:00:00Z")));

        ManagedHmacKeysV1.SecretStore store = locator -> {
            fail("Must not read another tenant's secret");
            return null;
        };

        assertTrue(ManagedHmacKeysV1.resolveForVerification(
                "client-42", "k-demo-01", FIXED,
                catalog, store).isEmpty());
    }
}
```

These tests verify **isolation logic and lifecycle**, not that production Vault/KMS/secret manager IAM is configured properly. To prove real access controls, run integration tests against actual service identities and policies.

### 13.1. Testing Expiration/Revocation with `Clock.fixed`

With `verifyFrom=2026-11-01T00:00:00Z` and `verifyUntil=2026-12-15T00:00:00Z`, the contract uses **inclusive start / exclusive end**:

```text
now < verifyFrom       -> reject
now == verifyFrom      -> allow if state is verify-allowed
verifyFrom < now < end -> allow
now == verifyUntil     -> reject
state REVOKED          -> reject even if time is within validity window
```

Do not use the request's signed `X-Timestamp` to decide whether “an old key is still valid.” A client signing a request before revocation **does not automatically allow** the server to verify it after revocation if policy requires revocation to take effect immediately.

## 14. Zero-Downtime Rotation: Create New, Shift Traffic, Revoke Old

A **controlled key rotation plan** should have a timeline and a rollback plan for failures.

```mermaid
flowchart LR
    A[Provision key B in PENDING state] --> B[Register key B and distribute securely]
    B --> C[Allow verifying A and B during transition]
    C --> D[Client switches signing from A to B]
    D --> E[Monitor requests still using A]
    E --> F[Change A to VERIFY_ONLY with grace deadline]
    F --> G[Revoke/expire A and delete material per retention]
```

**Hypothetical** timeline example:

| Phase | `k-old` | `k-new` | Direction |
| --- | --- | --- | --- |
| Before rotation | SIGN_AND_VERIFY | PENDING | Use only old key |
| Preparation | SIGN_AND_VERIFY | SIGN_AND_VERIFY | Server knows new key, client allowed to switch |
| Traffic migration | VERIFY_ONLY | SIGN_AND_VERIFY | Client signs new requests with new key |
| End of grace period | REVOKED | SIGN_AND_VERIFY | Server no longer verifies old key |
| Emergency compromise | **REVOKED immediately** | SIGN_AND_VERIFY or replace again | Prioritize preventing forgery over continuity |

### 14.1. Why Not Overwrite Secret Contents Under the Same Key ID?

If you replace the `secret material` of `k-old` in place while **keeping the same key ID**, un-updated clients will sign with the old secret while the server uses the new secret. HMAC mismatches will spike and become hard to distinguish from an attack.

Use a **new key ID/version** so both sides clearly agree on the transition phase. Record versioned state and timestamp metadata so key cache A is never confused with B.

### 14.2. Anti-Replay Window and Rotation

When a client switches from key A to B, **already-used nonces** should remain blocked within the replay scope of the authenticated principal, not scoped per key ID if policy requires a nonce to be **single-use across the entire client**.

Similarly, an idempotency key for **the same business intent** must not change just because the HMAC key rotated. These are two different things:

```text
HMAC key ID:       changes per rotation
HMAC signature:    recomputed with new key
Timestamp/nonce:   changes for every HTTP attempt
Idempotency-Key:   kept stable for the same business intent
```

### 14.3. Emergency Revoke and Cache Invalidation

If secret A is known to be leaked:

1. Mark A **REVOKED** per policy and propagate the revocation across the entire verifier fleet.
2. Invalidate or shrink cache TTLs holding key A; prevent any node from continuing to verify using stale metadata.
3. Restrict/analyze requests signed with A, signs of abuse, and business side effects.
4. Provision a new key over a protected channel; coordinate client update.
5. Review audit logs, backups, CI, image artifacts, and anywhere secrets were replicated.
6. Have a recovery/rollback plan, but **never re-enable a confirmed compromised key** just to restore availability.

A compromise incident must be distinguished from **routine key rotation**; a grace period appropriate for normal rotation is **not appropriate** for a compromised key.

## 15. Secret Caching: Performance Must Be Paired with Revocation Policy

Calling the secret manager on every request at high QPS can increase latency and consume quota. Caching is reasonable, but it increases **the lifetime of key material in memory** and risks retaining stale revoked states.

### 15.1. Cache Review Questions

| Decision | Question to answer |
| --- | --- |
| Cache key | Does it include `clientId`, `keyId`, and version? Are cross-tenant collisions possible? |
| TTL | How long? What is the fastest time revocation takes effect? |
| Max size | Is there a bound on key count, memory, and tenant-driven cache flooding? |
| Eviction | On eviction, are key bytes best-effort cleared? Do other copies remain alive? |
| Concurrent loads | Do two threads fetching the same secret amplify Vault/KMS load? |
| Rotation | How is key B updated without accidentally overwriting A's value under the same ID? |
| Key state | Are metadata state and verifyUntil checked **every time** or via a proven cache policy? |
| Outage | How long is stale cache allowed? Is policy leaked when the secret store fails? |
| Revocation | Is there push invalidation, short TTL, or an emergency path to cut off A? |
| Monitoring | Are there metrics for cache hit/miss/age, revoked-key attempts, and secret-store failures? |

### 15.2. When the Secret Store Is Down

Failure outcomes must be defined:

- **Key missing from cache** and secret manager unavailable: **do not accept the request** or generate a default key.
- Cache holds an active key: whether to keep using it is a **policy decision trading availability vs. revocation staleness**; sensitive operations may require failing closed when fresh key status cannot be verified.
- Cache holds a revoked key: must be **evicted/rejected**, never “fall back due to service outage.”
- If HSM/KMS computes the MAC: an outage may prevent the verifier from computing the MAC; **do not skip comparison**.

Explicitly specify the maximum time a revocation is allowed to propagate to every node. Do not advertise “instant revocation” if there is a 30-minute cache without invalidation.

## 16. Secrets in Build Pipelines, Containers, and Runtime Diagnostics

A production secret can leak before the HTTP verifier ever runs: via CI/CD, logs, or image artifacts.

### 16.1. Do Not Hardcode or Commit to Source

**Wrong** examples:

```java
public class HardcodedKeys {
    // DO NOT do this in production.
    private static final String SECRET =
            "actual-production-secret-here";
}
```

```yaml
# Wrong: application.yml committed with a real secret.
hmac:
  shared-secret: actual-production-secret-here
```

Even if the secret is later deleted from the file, **Git history, caches, packages, or clones** may still retain it. You must revoke/rotate the leaked secret and handle the record per security policy; simply deleting the config line **is not enough**.

### 16.2. Do Not Put Secrets on Command Lines or in URLs

These often leak data via process lists, shell history, shell logs, or proxy logs:

```text
# DO NOT use production secrets like this:
java -Dhmac.secret=THE_REAL_SECRET -jar app.jar
curl 'https://api.example.test/provision?secret=THE_REAL_SECRET'
```

If bootstrapping a secret is needed, prefer **identity-based retrieval** via a secret manager, or a protected file mount with clear permissions and cleanup. If using environment variables, apply process/diagnostics protection policies and avoid printing the entire environment.

### 16.3. CI/CD Must Not “Test with Production Secrets”

Unit tests need **public test vectors**. Integration tests against a secret manager can use **a separate namespace/tenant** and short-lived credentials. Never print secrets as build parameters, test failure messages, snapshots, or “debug dumps.”

Controls:

- Log masking/redaction **is not the sole guarantee**, because a secret has multiple representations (raw/base64/hex).
- Build agents have least privilege and isolation.
- Artifacts, caches, heap dumps, and support bundles contain no keys.
- Secret scanning on source, Git history, and build outputs.
- Credentials have expiration and are revoked when leaks are detected.

### 16.4. RAM, Heap Dumps, Swap, and Crash Reports

Java provides no guarantee of erasing every copy of key material from memory. `byte[]` can be best-effort zeroized, but:

- `SecretKeySpec` or crypto providers may copy bytes.
- A `String` containing a Base64 secret is immutable.
- GC may relocate objects before collection.
- Heap dumps/crash dumps can snapshot key material.
- Swap, core dumps, and debug agents can expand the access surface.

Protect the runtime via **OS permissions, container isolation, hardened diagnostics, restricted heap dumps, encrypted swap/storage where appropriate, and debugger-attach controls**. Do not claim `Arrays.fill` is “absolute secure erasure” of secrets in Java.

## 17. Operating and Observing Without Exposing Secrets

A secret storage system must prove who used a key, yet **audit records never need the raw key**.

### 17.1. What Should Logs/Metrics Contain?

Record metadata at a level aligned with privacy policy:

- `key_id`, `client_id`, or hashed/opaque identifiers that reduce disclosure risk.
- Outcomes: `key_not_found`, `key_revoked`, `key_expired`, `secret_store_unavailable`.
- Secret lookup / HSM MAC latency and cache hit/miss.
- Counts of active, verify-only, and revoked keys per environment.
- Rates of invalid HMAC, expired timestamp, and nonce replay by region.
- Provisioning, rotation, revocation, access, and IAM change events.

**Never log:** raw shared secret, Base64/hex secret, decrypted bytes, secret manager access tokens, expected HMAC bytes, or full signed requests that could still be replayed.

### 17.2. A Base64 Secret String Is Still a Secret

If the store holds a 32-byte key as:

```text
ABEiM0RVZneImaq7zN3u_wARIjNEVWZ3iJmqu8zd7v8
```

then **anyone who reads this string knows the entire raw key bytes** after decoding. The value here is only a **public test key**. For production values, Base64 encoding must never be treated as “protected” or “hashed.”

### 17.3. Backups and Key Deletion

Check:

- Do backups/encrypted snapshots retain secrets after production has rotated/revoked them?
- Who has permission to restore backups and use revoked keys?
- Does the retention policy comply with product/legal obligations?
- Could a restore test accidentally re-introduce a revoked key into the active key catalog?
- Is there a cryptographic erasure plan if using envelope encryption?

Key revocation in verifier policy **must hold even if the raw secret still exists in backups**. Do not rely solely on physically deleting the single key copy in place of **revocation state**.

## 18. Assessing Security When a Key Is Leaked

Not every incident requires the exact same workflow. Classify them:

| Event | Priority action |
| --- | --- |
| Production key appears in Git | Revoke/rotate, assess who had history access, purge copies |
| Secret manager IAM over-privileged | Narrow policy, audit access, assess read keys, rotate if needed |
| A verifier pod is compromised | Isolate pod, check key cache, rotate potentially exposed keys, investigate logs |
| Partner client reports secret leak | Revoke client's key, issue new one via onboarding, analyze forged requests |
| Old key still verifies after revoke | Check multi-node cache invalidation, close old verification path |
| HSM/KMS outage | Fail closed per policy, handle availability; never bypass HMAC |
| Backup containing encrypted keys leaked | Assess decrypt permissions, KMS audit, revocation/rotation capability |
| Abnormally high key lookup queries | Rate limit, investigate IAM, prevent enumeration, check alert thresholds |

### 18.1. Can All Forgeries Be Detected After a Secret Leak?

**No.** An attacker who knows the secret can create a **valid HMAC** with a fresh timestamp and unused nonce. The replay store will treat it as a new submission. The server cannot distinguish solely via HMAC whether the MAC was computed by the legitimate client or an attacker with the secret.

You must combine **revocation/rotation, rate limits, principal/scope authorization, auditing, anomaly detection, and business-operation confirmation**. Consider mTLS or asymmetric signatures if the threat model requires stronger binding to device identity/private keys.

### 18.2. Key Compromise Differs from Replay Attacks

| Scenario | What does the attacker have? | How does the nonce store help? |
| --- | --- | --- |
| Replay of a request with valid MAC | Old copy of request | Blocks already-used nonce after first time |
| Key compromise | Raw shared secret or key usage permission | Cannot block **new** requests with fresh nonces |
| Client permissions revoked | May still hold unrevoked key | Must revoke key **and** update authorization policy |

Never write “we have nonces so a leaked secret is still safe” in documentation or PRs.

## 19. Test Matrix for Storing Shared Secrets

Testing is needed at multiple levels: Java unit tests, secret manager integration, IAM policy tests, and chaos/incident drills.

### 19.1. Unit Tests — Representation and Key Resolution

| ID | Scenario | Expected |
| --- | --- | --- |
| K01 | Valid 43-char Base64URL secret | Decodes to exact 32 raw bytes |
| K02 | Base64URL with extra padding | Rejected per V1 |
| K03 | Basic `+`/`/` used instead of URL-safe | Rejected |
| K04 | Unicode/whitespace/CRLF in key text | Rejected |
| K05 | Key decodes to 16/31/33 bytes | Rejected |
| K06 | Re-encode does not equal input | Rejects noncanonical pad bits |
| K07 | Same raw key and canonical bytes | HMAC matches golden vector |
| K08 | Base64 text used directly as raw key | HMAC does not match golden vector |
| K09 | Valid catalog lookup for client-42/key-01 | Returns metadata with correct principal |
| K10 | Another client tries the same key ID | Does not return the other tenant's key |
| K11 | Key state REVOKED | Does not read material/does not verify |
| K12 | Key before verifyFrom | Rejected |
| K13 | Key exactly at verifyFrom | Allowed per inclusive start |
| K14 | Key exactly at verifyUntil | Rejected per exclusive end |
| K15 | Metadata tuple mismatches lookup | Rejected before secret read |
| K16 | Secret store returns 0/16 bytes | Configuration error, fail closed |
| K17 | Secret store times out/throws | Fail closed; no default key |
| K18 | Cached lease already closed | Disallows reusing bytes via lease |
| K19 | Select new key after rotation | Different HMAC when secret differs |
| K20 | Generate 32 bytes via CSPRNG | 43-char key encoding; test checks format only |

### 19.2. Integration/Security Tests — Permissions and Lifecycle

| ID | Scenario | Expected |
| --- | --- | --- |
| I01 | Verifier workload permitted to read key A | Read/use succeeds per IAM |
| I02 | Analytics workload attempts to read key A | IAM denies |
| I03 | One tenant requests another tenant's secret locator | User input cannot bypass catalog |
| I04 | Secret manager unavailable on cache miss | Fail closed |
| I05 | Cache contains revoked key | Invalidated within revocation SLA |
| I06 | Rotation A→B across multiple API nodes | Correct key per key ID, no accidental downtime |
| I07 | Key A past grace period | Requests signed with A rejected |
| I08 | Revoked key still in backup | Cannot be re-activated due to restore policy |
| I09 | Access log/trace on lookup failure | Contains no raw/encoded key |
| I10 | CI job tries to read production key | Permission denied |
| I11 | Production key accidentally committed to repo | Secret scanner detects, forces rotation |
| I12 | Kubernetes Secret mount has overly broad permissions | Policy/RBAC test fails |
| I13 | One client's key leaked | Cannot be used to impersonate other clients |
| I14 | Valid HMAC but replayed nonce | Replay store rejects |
| I15 | Valid HMAC, key revoked | Resolver rejects |
| I16 | Valid HMAC but principal lacks permission | Authorization denies |
| I17 | Proxy rewrites signed request | MAC mismatch if contract forbids rewrite |
| I18 | Gateway verified, backend trusts client-claimed header | Trust boundary test rejects spoofed principal |
| I19 | Revocation propagates slowly across regions | Measure and alert on revocation SLA violation |
| I20 | HSM/KMS quota/latency spikes | System sheds load and fails closed when unable to verify |

**Never run unit tests against real production secrets**. IAM/rotation/failover tests should use **dedicated tenants and keys** with production-like policies, auditing, and outputs free of raw keys.

## 20. Code Review and Production Deployment Checklist

Reviewers can use this checklist whenever a PR adds or modifies HMAC shared secret management.

- [ ] Key material is **32 random bytes** from a CSPRNG or a proven appropriate profile, not a password or client ID.
- [ ] Secrets are **not** in source, Git, images, logs, URLs, JVM command lines, or test snapshots.
- [ ] Base64/hex is **encoding, not encryption**; decoders accept only the version's canonical format.
- [ ] Sender and verifier use **the exact same raw key bytes**, verified by a golden test vector.
- [ ] Production keys are never placed in unit tests; tests use separate public fixtures.
- [ ] Each client/tenant has its own keyset, or a threat model justifies key sharing.
- [ ] `clientId`/`keyId` are only lookup hints before HMAC; key resolver checks owner/principal.
- [ ] Secret locator comes from a **trusted catalog**, never directly from a request header.
- [ ] Secret manager/HSM/KMS enforces least-privilege IAM and auditing, and workload identity is protected.
- [ ] Storage-at-rest, backups, encryption, network transport, and restore permissions are verified.
- [ ] Lifecycle policies `PENDING / SIGN_AND_VERIFY / VERIFY_ONLY / REVOKED` and validity windows are clear.
- [ ] Rotation uses a **new key ID**, never overwriting a secret under the same key ID.
- [ ] Revocation has an SLA and cache invalidation strategy across all verifier nodes.
- [ ] When secret backend/KMS is unavailable, never skip MAC checks or fall back to a default key.
- [ ] Never share mutable `Mac` instances across requests; compare raw HMAC tags using `MessageDigest.isEqual` over exact 32 bytes.
- [ ] Timestamp/nonce are **signed**, nonces reserved atomically after MAC; key rotation does not bypass replay scope.
- [ ] Authorization is separate from HMAC; unauthorized principals cannot access resources.
- [ ] Gateway/proxy does not corrupt canonical method/URI/headers/body or pass unprotected identity assertions.
- [ ] Tests cover wrong key, wrong tenant, revoked key, expired key, secret-store outage, rotation, and replay.
- [ ] Logging/metrics and incident playbooks enable investigating incidents **without exposing raw secrets**.
- [ ] A plan exists to revoke any leaked production secret, including copies in Git/backups/CI artifacts.

## 21. Hands-On Exercise: Designing Storage for 100 Partners

A payments API has **100 partners**, each signing `POST /v1/payments` with `HmacSHA256`. The system runs across multiple pods and two regions, using a secret manager, key catalog, and shared replay store. Partners can rotate keys.

**Questions:**

1. How does an HMAC shared secret differ from a user password? Why not just store a hash of the secret in the database?
2. Why should each client have its own keyset instead of one secret for all?
3. How do you generate a 256-bit secret in Java 17? Why not use `Math.random()`?
4. If a secret is stored as unpadded Base64URL, how many characters do 32 raw bytes produce?
5. A developer uses `storedBase64.getBytes(UTF_8)` as `SecretKeySpec`. What is wrong with this?
6. `SecretKeySpec` takes raw bytes; does `Arrays.fill` erase every copy in the JVM?
7. Why is storing a secret as Base64 in a Kubernetes Secret **not** automatically encryption?
8. In a key catalog, what metadata should be separated from the raw secret material?
9. Why are `clientId`/`keyId` from HTTP headers insufficient to establish an authenticated principal?
10. If an attacker sends `X-Secret-Path: secret://other-tenant`, how should the server handle it?
11. How do you use workload identity/least privilege so the verifier reads keys while the analytics service cannot?
12. An HSM stores non-exportable keys, yet external clients also need to HMAC with the same secret. What must be considered during provisioning?
13. Propose a rotation A→B with a verify-only phase.
14. If A is compromised, should you keep a long grace period to support legacy clients?
15. An HMAC key is revoked, yet remains cached on one node for 20 minutes. What can happen?
16. Secret manager outage: may the server accept signatures unconditionally to avoid downtime?
17. Why doesn't a replay store stop an attacker who knows the shared secret from creating new requests?
18. If key rotation changes the key ID, should the replay nonce key be bound to the key ID or the authenticated principal under a one-nonce-per-client policy?
19. Design a test confirming `client-42` cannot use `client-99`'s key record/secret.
20. After a production secret is accidentally committed to Git and removed in the next commit, what else must be done?
21. How do you test a valid HMAC request where the principal lacks permission for another merchant?
22. If an external KMS supports only encrypt/decrypt and not HMAC, can the Java verifier avoid having raw key bytes in its process?
23. Compare the risks of a 1-minute vs. 30-minute key material cache against emergency revocation requirements.
24. Which tests are unit tests; which must run against real IAM/secret manager/deployment?
25. Which fields should **never** appear in logs/traces when investigating an HMAC failure?

### Suggested Answers

1. The verifier needs the **same key bytes** to compute the HMAC; password hashing cannot replace the secret.
2. Reduces blast radius, simplifies per-client revocation and auditing.
3. `SecureRandom.nextBytes(new byte[32])`; `Math.random` is not a CSPRNG.
4. **43 characters** of unpadded Base64URL.
5. Used the bytes of the **text encoding** instead of decoding the raw key bytes.
6. Not guaranteed; the JVM/provider may retain multiple copies.
7. Base64 is encoding; you must check encryption-at-rest/RBAC/etcd.
8. Client, key ID, principal, status, verify windows, and secret locator separated from raw bytes.
9. They are lookup hints that do not prove the sender possesses the secret.
10. Do not let the user control the locator; use only the trusted catalog.
11. Role/scope-scoped IAM identity-based policies, auditing, and environment isolation.
12. The same key must be validly provisioned to the sender; a non-exportable server-generated key will not magically appear on the client.
13. Provision B, verify A+B, switch client to sign with B, set A to verify-only, then revoke A.
14. No if A is leaked and policy requires stopping forgery immediately; emergency revocation is required.
15. That node keeps accepting signatures signed with the leaked key, violating the revocation SLA.
16. No; **fail closed** if unable to verify.
17. An attacker with the key can sign new requests with new timestamps/nonces.
18. By **authenticated principal** if nonces are single-use per client across rotation.
19. Unit test resolver tuple + integration test IAM/tenant isolation.
20. Revoke/rotate, investigate Git history/artifacts/CI/logs and access scope.
21. Independent authorization by principal/merchant, not just HMAC.
22. If the KMS only decrypts, the verifier ultimately has to use the plaintext key in memory unless using another HMAC service design.
23. Longer caches reduce backend calls but extend exposure and revocation staleness.
24. Encoding, key resolution, and golden HMAC are unit tests; IAM, multi-node rotation, cache revocation, and failover are integration tests.
25. Raw secret, encoded secret, secret manager access token, full expected MAC, full sensitive signed request.

## 22. Summary

**Storing a shared secret means protecting the capability to create HMAC signatures**, not just putting a string in a config file. Secrets should be **random key bytes** generated by a CSPRNG, not guessable passwords; Base64/hex is only a storage/transport representation, not encryption. In the illustrative profile, **32 raw bytes** are Base64URL-encoded into **43 unpadded characters** and decoded back into **exactly 32 bytes** before computing the HMAC.

In production, separate **key catalog metadata** from **secret material**, use an appropriate secret manager/HSM/KMS or protected storage, enforce **least-privilege workload identity**, auditing, backup protection, and secure provisioning channels. Key IDs in HTTP are only lookup hints; principal authentication completes only after HMAC verification succeeds with a **currently valid key belonging to the right client**.

**Key rotation, revocation, and cache invalidation** must be designed as a testable lifecycle. Do not share one key across all partners when per-client isolation is possible, never fail open on secret-store errors, never keep revoked keys in cache, and never rely on `Arrays.fill` as a promise that every key copy in the JVM is erased.

Finally, secret management must go hand in hand with **byte-exact canonical requests, timestamp/nonce replay protection, key rotation, gateway trust boundaries, authorization, and idempotency**. A valid HMAC delivers security value only when both **secret storage and the verification pipeline** are protected and verified.
