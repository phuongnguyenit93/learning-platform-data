# Secret keys in HMAC request authentication

## Lesson objectives

In the **HMAC** chapter, the *secret key* (or *shared secret*) is the foundation of HTTP request authentication with HMAC. The client uses the key to compute a message authentication code from the **canonical request**; the server uses the corresponding key to recompute and verify it. If the key is compromised, a third party can forge valid signatures and impersonate the client, even when the HMAC-SHA256 algorithm is implemented correctly.

This lesson belongs to module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, where learners design a signing contract covering the method, URI, headers, and/or body; practice signature verification, replay protection with timestamps/nonces, key rotation, and testing through a proxy/gateway. This lesson focuses specifically on the **lifecycle, trust boundaries, and proper handling of the secret key**.

After this lesson, you will be able to:

- Distinguish `clientId`, `keyId`, shared secret, HMAC signature, and authenticated client identity.
- Generate high-entropy keys using a cryptographic random generator; identify encoding, storage, and provisioning mistakes.
- Design server-side key selection for an incoming request, even with multiple clients and multiple key versions.
- Rotate/revoke keys through a clear procedure without disrupting the entire integration.
- Explain why having the right key is still insufficient to prevent replay attacks or grant access permissions.

## 1. What does the secret key do in HMAC?

**HMAC** (*Hash-based Message Authentication Code*) is an algorithm that uses a symmetric key and a cryptographic hash function. With HMAC-SHA256:

```text
signatureBytes = HMAC-SHA256(secretKeyBytes, UTF8(canonicalRequest))
signatureHeader = Base64URL_NoPadding(signatureBytes)
```

Where:

- `secretKeyBytes` is the **secret byte sequence** provisioned to the client and securely held or retrieved by the server.
- `canonicalRequest` is the string constructed by both client and server under the same **signing contract**: typically including method, raw URI/path + query, protected headers, hash of body bytes, timestamp, nonce, and key identifier.
- `signatureBytes` is a 32-byte MAC when using HMAC-SHA256; encoded as unpadded Base64URL, it is typically **43 characters** placed in a header.
- The server does not receive the secret in each request; it looks up the secret from a trusted credential record and computes the MAC independently.

### 1.1. How does a secret key differ from a password, signature, and API key?

| Component | Role | Sent with every HTTP request? |
| --- | --- | --- |
| `clientId` | Public identifier of an integration for server registry lookup. | May appear in a header. Only an **unverified claim** until the HMAC validates. |
| `keyId` | Specifies which credential version is in use. | Typically included; does not need to be kept secret. |
| **HMAC secret key** | Symmetric secret used to compute/verify the MAC. | **Never** sent directly. |
| **HMAC signature** | Output of computing the MAC over the canonical request. | Typically sent in the `X-Signature` header. |
| **Bearer API key** | Secret string sent directly; whoever holds it can use it per bearer semantics. | Present in the request under bearer design; distinct from HMAC request auth. |
| **Human password** | Memorable user string, typically low entropy and needing specialized protection. | Not used directly as an HMAC secret in M2M designs. |

**A signature is not a secret key.** A MAC may appear in HTTP logs for troubleshooting, but you must not assume outsiders can recover the secret from a MAC. Nevertheless, the MAC of a still-valid request **can be replayed** if the system does not enforce timestamp and nonce checks.

**HMAC does not encrypt content.** The body remains readable to anyone able to inspect plaintext HTTP. Use HTTPS/TLS for transport confidentiality. HMAC protects the integrity of **signed fields** and proves the sender knows the shared secret, within the limits of the trust model.

### 1.2. HMAC is a symmetric-key mechanism

Both the client and server can compute a valid MAC because both know the key. This suits machine-to-machine communication between registered parties, yet entails three limitations:

1. **Key compromise on either side is dangerous.** HMAC cryptography cannot distinguish a request created by the legitimate client from one created by an attacker knowing the same secret.
2. **The server can also generate the MAC.** HMAC does not provide *non-repudiation* in the sense of asymmetric digital signatures.
3. **The authenticated identity is the registered client, not automatically an end user.** If a request acts on behalf of a user, user identity and authorization must be verified by additional mechanisms.

## 2. Generating high-entropy secret keys

Resistance to forgery depends directly on how unpredictable the secret is. In HMAC-SHA256 integrations, the practical choice is a **32-byte key generated by a CSPRNG** (*cryptographically secure pseudorandom number generator*), equivalent to 256 bits of random data.

Do not derive keys from application names, emails, dates, arbitrarily concatenated `UUID.randomUUID()`, `Random`, short passwords, or self-invented strings. Visible string length **does not** guarantee entropy: `"aaaaaaaa..."` is long yet trivial to guess.

### 2.1. Java example: generating a key properly

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class GenerateHmacKey {
    private GenerateHmacKey() {}

    public static byte[] generateKey() {
        byte[] secret = new byte[32]; // 256 random bits
        new SecureRandom().nextBytes(secret);
        return secret;
    }

    public static String encodeForSecureProvisioning(byte[] secret) {
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(secret);
    }

    // Transfer the secret only through a secure provisioning workflow.
    // Do not print to terminal/logs or commit to a repository.
}
```

**Base64URL only transforms byte representation**; it is not security encryption. A 32-byte key encoded in unpadded Base64URL becomes a 43-character string; when used, it must be **decoded back to the exact original 32 bytes**:

```text
32 random bytes --Base64URL encode--> 43 chars for provisioning/storage
43 chars        --Base64URL decode--> 32 random bytes to initialize Mac
```

Do not replace decoding with `encodedSecret.getBytes(UTF_8)`; that uses the **bytes of the Base64 string**, producing a different key. If a system uses hex instead of Base64URL, it must likewise decode hex to bytes before computing HMAC. Both sides must agree on the provisioned credential format.

### 2.2. Why choose 32 bytes for HMAC-SHA256?

SHA-256 produces a 256-bit output; a 256-bit random key provides a solid security margin for HMAC-SHA256. While the HMAC standard allows varying key lengths and internally hashes keys longer than the hash block size, there is **no practical benefit to inventing long keys with low entropy**. Using exactly 32 CSPRNG-generated random bytes is a simple, easily testable implementation rule.

Do not take a user password and directly set it as an HMAC secret. If you need to derive keys from an input secret, you must use a dedicated KDF design, evaluate entropy, and separate usage purposes; for ordinary M2M secrets, **random generation and dedicated provisioning** are preferable.

## 3. Binding secrets to client ID, key ID, and audience

In a multi-client system, the server needs to know **which key to use to verify a request** without requiring the client to send the key. A registry may store:

```text
ClientRegistration
  clientId: warehouse-sync-prod
  status: ACTIVE
  allowedAudiences: [inventory-api-prod]
  allowedScopes: [stock:update]
  allowedTenants: [merchant-42]
  credentials:
    - keyId: hmac-2026-08
      status: RETIRING
      secretRef: secret-manager/warehouse-sync/2026-08
    - keyId: hmac-2026-11
      status: ACTIVE
      secretRef: secret-manager/warehouse-sync/2026-11
```

The `secretRef` entries are **references** to where secrets are managed, not actual secret values. This is an illustrative data model; a specific system may organize storage differently.

To select a key:

```text
request.X-Client-Id = warehouse-sync-prod
request.X-Key-Id    = hmac-2026-11

registration = registry.findClient(clientId)
credential   = registry.findCredential(clientId, keyId)
secretBytes  = secretStore.read(credential.secretRef)
```

At the time of lookup, headers from the request are still **untrusted**. Only after the server verifies the HMAC using the right registered credential, checks validity, audience, and replay does `clientId` become an **authenticated client principal**.

Important principles:

- **Client ID is the stable identity** of an integration; **key ID is the credential version** and can change during rotation.
- `keyId` is not secret, yet it must be **signed inside the canonical request** alongside `clientId` to prevent metadata swapping.
- The server must accept only a credential **belonging to the right registered `clientId`**, currently valid, and authorized for the current API/audience. Never try an unbounded loop of other clients' keys hoping one accidentally matches.
- A dedicated secret per client, environment, and/or audience limits blast radius. Never reuse a secret between staging and production.
- Permissions (scopes, tenants, resources) come from the managed registry, **not** from self-asserted headers like `X-Role: admin`.

### 3.1. Should `clientId` and `keyId` be signed?

**Yes**, in the illustrative contract. If client ID or key ID is used only for lookup without being included in the signed data, an attacker can cause identity/credential confusion in registry designs lacking strict bindings. When they are signed, modifying `X-Client-Id` or `X-Key-Id` after signing alters the canonical request and invalidates the signature.

Even when signed, the server **must still enforce** the `(clientId, keyId)` relationship in the registry; a valid MAC for credential A must never be used to grant client B's permissions.

## 4. Provisioning, storing, and accessing secret keys

A secret typically has two logical copies: one on the client to sign and one on the server to verify. Depending on the architecture, the server may store secret bytes encrypted at rest, retrieve them from a secret manager, or call a service capable of computing/verifying HMAC without exporting the raw key into the application process. The client still needs the ability to perform the corresponding HMAC operation.

### 4.1. Provisioning workflow

1. **Register client:** specify the owning system, environment, audience, scopes, tenant, operational contact, and credential expiration.
2. **Generate key:** use a CSPRNG to create an independent secret, e.g., 32 bytes for HMAC-SHA256; assign a non-secret `keyId`.
3. **Deliver:** provision the secret once over a secure channel verifying the identity of the receiving person/application. Never put secrets in plain email, public chat, tickets, or files under source control.
4. **Store and use:** the client uses an appropriate secret manager/credential store. The server restricts secret access by service account, environment, and purpose, and audits read/update operations.
5. **Confirm operation:** run a signed test request in the integration environment; log only status, client/key ID, and generic errors—**never** log the secret or canonical requests containing sensitive data.
6. **Rotate and revoke:** replace credentials per client without altering the overall identity or permissions.

### 4.2. Classification of storage locations

| Location / technique | Assessment |
| --- | --- |
| Secret manager/Vault with RBAC, auditing, and encryption at rest | **Preferred** for production apps; grant read access only to workloads that need it. |
| KMS/HSM with suitable HMAC APIs | Server can request MAC computation/verification without exporting raw keys into the process **if** capabilities and client provisioning workflows align. |
| Environment variables injected by platform from a secret store | Usable where policy permits, noting secrets can still leak via environment inspection, crash dumps, diagnostics, or deployment configs. |
| Local config file with restricted permissions | Suitable only in permitted environments; must protect file, backups, read permissions, and avoid committing to repos. |
| `application.yml`, repos, test fixtures with production secrets | **Unacceptable**: easily leaked through commits, CI, artifacts, and Git history. |
| Mobile apps, browser JavaScript, public frontends | Cannot durably hold a shared secret against someone controlling the client device/code; place signing on a trusted backend or use a more suitable auth model. |
| Logs, traces, exceptions, dashboards, telemetry | Never store secrets, secret-bearing headers, memory dumps, or sensitive request payloads. |

When using a secret manager, enforce **least privilege**, separating create/rotate/revoke permissions from read-only permissions where possible. Avoid "one admin credential shared across the whole cluster" and ensure backups receive the same protection as primary copies.

In Java, secrets may exist as `byte[]`. Avoid unnecessary copies or converting them to `String`; you can clear the array with `Arrays.fill` when no longer needed, but **do not treat that as guaranteed erasure** since the JVM, crypto providers, or internal buffers may retain copies elsewhere. Process permissions, heap dump controls, in-memory lifetimes, and revocation capabilities matter far more.

### 4.3. Protecting secrets in transit

HTTPS protects HTTP requests in transit between TLS endpoints, but does not replace protecting keys at both ends. When TLS terminates at a gateway, clarify whether the gateway is permitted to read the request, headers, or secrets; **a shared secret should never appear as an HTTP header sent to the API**. If an internal header carries an authenticated principal after gateway verification, strip forged headers from the internet and protect the gateway–backend connection (e.g., via mTLS).

## 5. How is the secret used to sign a request?

There is no single universal HMAC canonical request format for every API. Both sides must sign the **exact same bytes**, using the same algorithm, and the same handling of method, raw URI/path+query, headers/body, and encoding.

The example `v1` contract below uses:

- Algorithm: `HMAC-SHA256` over the UTF-8 encoding of the canonical request.
- **11 lines**: algorithm, version, audience, client ID, key ID, method, raw target, Content-Type, body hash, timestamp, nonce.
- Lines separated by a **single** LF character (`\n`), with no trailing LF; fields must not contain CR/LF.
- Uppercase HTTP method; raw target consists of the **raw path and raw query** agreed upon at the verification point. Do not auto-sort query parameters, percent-decode/re-encode, or modify slashes.
- Trim leading/trailing spaces and tabs from Content-Type; body hash is the SHA-256 of the **actual body bytes**, encoded as unpadded Base64URL. Do not parse and re-serialize JSON to compute the hash.
- Timestamp is UTC epoch seconds; nonce contains at least 128 random bits. Audience is the target API identifier configured from a trusted source.
- Signature and secret are **not included** in the canonical request. Signing-related headers must each have exactly one value and pass syntax/length validation.
- In the sample contract, only an absent `Content-Encoding` or `identity` is accepted to avoid byte ambiguity when proxies decompress payloads.

HTTP example:

```http
POST /v1/stock?warehouse=central HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: warehouse-sync-prod
X-Key-Id: hmac-2026-11
X-Timestamp: 1795800000
X-Nonce: J1ngj12Ar6DCmm9IFgI1Rw
X-Content-SHA256: <base64url-sha256-body>
X-Signature: <base64url-hmac>

{"sku":"A-123","quantity":120}
```

Corresponding canonical request:

```text
HMAC-SHA256
v1
inventory-api-prod
warehouse-sync-prod
hmac-2026-11
POST
/v1/stock?warehouse=central
application/json
<base64url-sha256-body>
1795800000
J1ngj12Ar6DCmm9IFgI1Rw
```

The `<...>` strings are placeholders, not real signatures. The timestamp above is only illustrative: real requests must use the current time, as the server rejects timestamps too old or too far in the future. The client fetches the secret for `hmac-2026-11` and computes the MAC; the server looks up **that exact key**, builds the same canonical request from received data, and compares.

### 5.1. What causes a signature failure even when the secret is right?

- Client signs `/v1/stock?b=2&a=1`, while server verifies `/v1/stock?a=1&b=2`.
- JSON is parsed and re-serialized, altering whitespace, key order, or character escaping.
- Proxy rewrites `/public/v1/stock` to `/v1/stock` before the backend reads the raw target.
- One side uses unpadded Base64URL while the other uses hex for the body hash or decodes the secret incorrectly.
- Framework appends `charset=UTF-8` to the `Content-Type` header after signing.
- Both sides differ on line endings (`CRLF` vs. `LF`), UTF-8 encoding, or a trailing LF.

These are **signing contract errors** and cannot be fixed by increasing key length. End-to-end testing across the client library, proxy/gateway, and HTTP server is essential.

## 6. Java example: one secret, both sides using the same key bytes

This is a **self-contained** JDK 17+ example covering key provisioning, Base64URL representation, signing, and MAC verification. It illustrates the cryptographic part of HMAC; a production HTTP adapter must add header validation, raw target handling, timestamps, nonces, registry lookups, request size limits, and authorization.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSecretKeyDemo {
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder B64_DECODER =
            Base64.getUrlDecoder();

    private HmacSecretKeyDemo() {}

    static byte[] randomBytes(int size) {
        byte[] result = new byte[size];
        new SecureRandom().nextBytes(result);
        return result;
    }

    static String encodeKey(byte[] key) {
        return B64.encodeToString(key);
    }

    static byte[] decodeKey(String encoded) {
        // Key provisioning rule for the example: exact 32 bytes / 43 Base64URL chars.
        if (encoded == null || !encoded.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Invalid key format");
        }
        byte[] key = B64_DECODER.decode(encoded);
        if (key.length != 32 || !encodeKey(key).equals(encoded)) {
            throw new IllegalArgumentException("Non-canonical key encoding");
        }
        return key;
    }

    static byte[] sha256(byte[] input) {
        try {
            return MessageDigest.getInstance("SHA-256").digest(input);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
    }

    static byte[] mac(byte[] secret, String canonicalRequest) {
        try {
            Mac hmac = Mac.getInstance("HmacSHA256");
            hmac.init(new SecretKeySpec(secret, "HmacSHA256"));
            return hmac.doFinal(
                    canonicalRequest.getBytes(StandardCharsets.UTF_8));
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(ex);
        }
    }

    static boolean verify(
            byte[] secret, String canonicalRequest, String receivedSignature) {
        if (receivedSignature == null
                || !receivedSignature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }
        byte[] supplied;
        try {
            supplied = B64_DECODER.decode(receivedSignature);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        byte[] expected = mac(secret, canonicalRequest);
        // Compare MAC bytes to reduce timing leaks from early-exit comparison.
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args) {
        // Simulates a secure provisioning step. Never log keyEncoded!
        String keyEncoded = encodeKey(randomBytes(32));
        byte[] clientSecret = decodeKey(keyEncoded);
        byte[] serverSecret = decodeKey(keyEncoded);

        byte[] body = "{\"sku\":\"A-123\",\"quantity\":120}"
                .getBytes(StandardCharsets.UTF_8);
        String bodyHash = B64.encodeToString(sha256(body));
        String timestamp = Long.toString(Instant.now().getEpochSecond());
        String nonce = B64.encodeToString(randomBytes(16)); // 128 bits

        String canonical = String.join("\n",
                "HMAC-SHA256", "v1",
                "inventory-api-prod", "warehouse-sync-prod", "hmac-2026-11",
                "POST", "/v1/stock?warehouse=central", "application/json",
                bodyHash, timestamp, nonce);

        String signature = B64.encodeToString(mac(clientSecret, canonical));
        System.out.println("Valid signature: "
                + verify(serverSecret, canonical, signature));

        // Changing signed data must cause a MAC mismatch.
        String tampered = canonical.replace("warehouse=central",
                                            "warehouse=other");
        System.out.println("Tampered request accepted: "
                + verify(serverSecret, tampered, signature));

        // Best-effort clearing of controllable arrays; the JVM may retain copies.
        Arrays.fill(clientSecret, (byte) 0);
        Arrays.fill(serverSecret, (byte) 0);
    }
}
```

Expected output:

```text
Valid signature: true
Tampered request accepted: false
```

In real applications, the client and server run in separate places. The `keyEncoded` variable merely simulates **a secret provisioned over a secure channel**; never transfer secrets via logs, stdout, HTTP, or source code. Never share HTTP request data between client and server in the same variable as in the demo: the server must independently construct the canonical request from the **actual received request**.

When verifying, the server must retrieve the secret from the registry by `(clientId, keyId)`, validate client/key/audience status, verify HMAC and replay, and **only then** attach the principal to the security context. A claimed `X-Client-Id` is never enough to prove identity.

## 7. Key rotation: changing credentials while keeping client identity

A shared secret should never live indefinitely or wait until an incident occurs before you are able to replace it. With HMAC, the client needs to know which key to sign with; the server must be able to **verify the exact key ID**, including during a transition period.

### 7.1. Key-version-based rotation workflow

Suppose client `warehouse-sync-prod` is currently using `hmac-2026-08`:

1. **Create new key:** the server generates a separate random secret, creates `hmac-2026-11`, registers its status as `ACTIVE`, and securely provisions it to the client.
2. **Allow finite overlap:** the server accepts MACs using both the old key (`RETIRING`) and the new key (`ACTIVE`) for their respective key IDs. Do not overwrite the old version's key bytes with the new key bytes.
3. **Cut over on the client:** the client configures the new key for subsequent signed requests; each request carries the corresponding `X-Key-Id`.
4. **Observe usage:** monitor traffic still using the old key by key ID, without logging secrets or full signatures.
5. **Revoke old key:** once the client has migrated and the transition window expires, move `hmac-2026-08` to `REVOKED`; any request signed with it is rejected, even if the MAC matches.
6. **Clean up secret store:** revoke read access and delete expired secrets according to retention policy; handle key cache TTLs properly so revocation takes effect promptly.

| Status | May client use to sign new requests? | May server verify? |
| --- | --- | --- |
| `PENDING` | Not yet. | Not yet, until activated per policy. |
| `ACTIVE` | Yes. | Yes, if valid and matching the audience. |
| `RETIRING` | Should migrate off this status. | Temporarily, within a finite migration window. |
| `REVOKED` | No. | No, even if the HMAC math succeeds. |
| `EXPIRED` | No. | No, per configured expiration. |

**Rotation does not by itself remediate a secret compromise.** When compromise is identified, revoke the exposed key as soon as appropriate per incident response plans; do not maintain a lengthy overlap period by default. The new key must consist of **fresh random bytes**, never derived by changing a few characters of the old key.

### 7.2. Multiple active keys and consistency

The server should look up keys by `(clientId, keyId)` and check the server-enforced algorithm, status, and expiration. Do not rely on a client-chosen `algorithm` field to switch to a weak algorithm. When caching credentials, provide invalidation or short TTLs so newly revoked keys are not accepted for too long.

There is no need to create a new client ID on every secret change: permissions, tenants, and audit trails bind to the **client principal**; only the credential changes. If you want to separate two workloads with different permissions, create **two client identities** by design rather than sharing a secret.

## 8. A valid secret is still not enough for replay protection or authorization

An HMAC signature remains valid when an attacker **replays the exact signed request**, since they do not need to know the secret to replay it. Therefore, the signing contract must include a MAC-protected timestamp and nonce.

A verification flow should execute:

1. Read, validate syntax, and enforce size limits on the request; extract raw target and body bytes at the right trust boundary.
2. Check the timestamp against server clock, e.g., skew within **±300 seconds**; use a synchronized clock. Do not trust the timestamp until the HMAC validates.
3. Look up the credential by `(clientId, keyId)`; verify status, expiration, audience, and client.
4. Verify the body hash and HMAC with the corresponding secret. Compare **MAC bytes** using a suitable mechanism such as `MessageDigest.isEqual`.
5. After a valid MAC, record the nonce keyed by `(audience, clientId, keyId, nonce)` using an **atomic put-if-absent** operation in storage shared across nodes.
6. Accept only the first request that claims the nonce; reject replays within the window. If the nonce store fails, do not bypass the check as a default fallback.
7. Build the authenticated principal from the registry and enforce authorization on the actual API, tenant, scope, and resource.

Pseudocode example:

```text
if abs(nowSeconds - timestampSeconds) > 300: reject 401
credential = registry.get(clientId, keyId, expectedAudience)
if credential not active: reject 401
if not hmacVerify(credential.secret, canonicalRequest, signature): reject 401
if not replayStore.claimOnce(audience, clientId, keyId, nonce, ttl=610s): reject 401
principal = buildAuthenticatedPrincipal(registry.getClient(clientId))
if not authorize(principal, action, resource, tenant): reject 403
executeOperation()
```

With timestamp skew allowed within ±300 seconds, a nonce may need to be retained for **at least 600 seconds from when the request is accepted** to cover requests sent near the future timestamp boundary; a 610-second TTL is an example with margin. A distributed system needs a shared nonce store and atomic operations (e.g., Redis `SET ... NX EX`); do not use separate `GET` then `SET` calls or an in-memory map local to each instance.

Anti-replay nonces **do not replace idempotency**. If a client resends a payment operation with a fresh nonce after losing a response, the HMAC can still be valid and the transaction could execute twice; a business-level idempotency mechanism is still required.

### 8.1. Authentication vs. authorization

For example, client `warehouse-sync-prod` has a valid shared secret and scope `stock:update` for tenant `merchant-42`. A valid request attempts to update inventory for `merchant-99`:

- **Authentication:** valid HMAC, fresh nonce, valid credential ⇒ authenticates client `warehouse-sync-prod`.
- **Authorization:** client lacks permission on `merchant-99` ⇒ API returns `403 Forbidden`.
- A request with an invalid signature or revoked key is rejected during authentication (typically `401 Unauthorized`) before permissions are evaluated.

Never grant permissions based on self-asserted `X-Scope` or `X-Tenant-Id` headers without checking server-stored permissions. Signing a client-supplied value only proves **the client signed that value**, not that the system granted it.

## 9. Common risks and mitigations

| Risk | Symptom | Mitigation |
| --- | --- | --- |
| Weak or predictable keys | Keys can be guessed from common lists. | 32-byte CSPRNG; audit key generation and entropy. |
| Using Base64 text as raw bytes | Client/server compute different MACs despite the "key string" looking identical. | Decode Base64URL/hex to exact raw bytes; shared test vectors. |
| Secret exposed in repo/logs/CI | Anyone reading the records can sign new requests. | Secret manager, masking, redaction, job controls, and revocation workflows. |
| Sharing one key across all clients | One leaked key impacts every integration; cannot revoke individually. | Distinct secret per client/environment/audience. |
| Selecting key by key ID without checking client ID | Confusion between two clients; risk of assigning the wrong principal. | Look up the `(clientId, keyId)` pair and sign both values. |
| Stateless rotation | Clients on the old key break abruptly or revoked keys stay alive. | ACTIVE/RETIRING/REVOKED states, transition windows, and cache invalidation. |
| Missing audience binding | Valid request forwarded to another service or environment. | Sign audience and bind credential to the target API. |
| Replay while timestamp is still valid | One signed request accepted multiple times. | Signed timestamp + nonce, atomic nonce storage. |
| Gateway rewrites method/URI/body | Unexplained signature failures; or verification layer sees different data than handler. | Choose verification trust boundary; test raw request-target and body bytes across hops. |
| Using browser/mobile app to hold long-lived secrets | Device users can extract the key or signing code. | Sign in a controlled backend or use an identity model suited for untrusted clients. |
| Trusting principal headers from the internet | Client bypasses HMAC and impersonates a privileged service. | Strip/block internal headers at edge; verify HMAC before building context. |
| Treating a valid signature as full authorization | Valid client reads/modifies another tenant's data. | Independent authorization by scope, tenant, and resource. |

### 9.1. When a secret is suspected compromised

Minimum response procedure:

1. Identify the affected `clientId`, `keyId`, systems, and audiences; preserve incident evidence **without leaking the secret further**.
2. Urgently revoke or disable the suspected credential; cut off anomalous secret access paths.
3. Generate an **independent new key**, deliver it to the client over a trusted channel, and update status/verify revocation caches.
4. Inspect anomalous requests, traffic with valid MACs outside expected scope, nonce/replay events, and business impact; scrub exposed secrets from artifacts, logs, backups, or repos per remediation policy.
5. Review root cause: secrets printed in CI, overly broad secret manager permissions, request logs, public config files, or frontend code.

Changing only `keyId` while keeping **the same secret bytes** is **not cryptographic rotation**. Anyone knowing the old secret can still forge requests under the new key if they know or guess the corresponding metadata.

## 10. Testing secret keys and HMAC systems

Tests must use **dummy test secrets**, never production keys. For each test vector, record the test key bytes, UTF-8 canonical string, body hash, and expected MAC in a controlled fixture. Run the same vectors across Java/Node.js/Go client SDKs if available.

| Test case | Expected result |
| --- | --- |
| Client and server use same raw key bytes and canonical request | Valid signature; server builds the right principal. |
| One side uses UTF-8 bytes of the Base64 string instead of decoding the secret | Invalid signature, identifying a key-format bug. |
| Change one byte in the secret | Invalid signature. |
| Different method, URI, query order, Content-Type, or body bytes after signing | Invalid signature; every signed field must be protected. |
| Swap `clientId` or `keyId` after signing | Verification fails. |
| Use client A's key while claiming client B | Rejected; no fallback to other keys. |
| Use a request for prod audience to call staging | Rejected if audience differs per contract. |
| Use a `REVOKED` key | Rejected even though HMAC computed with that key would mathematically match. |
| Switch from old key to new key during overlap | Both valid within expiration; principal retains the same client ID. |
| Replay same nonce inside window; two concurrent requests to two nodes | Only one request successfully claims the nonce. |
| Timestamp too old or too far in the future | Rejected. |
| Valid signature but insufficient scope or wrong tenant | Authentication succeeds; authorization returns 403. |
| Gateway alters raw path or body bytes before verification | Test detects canonical mismatch; verify at the appropriate point per contract. |
| Secret manager temporarily unresponsive or key cache revoked | System fails closed per policy; never defaults to an unknown key or skips authentication. |

Beyond logic tests, check monitoring configs: logs should record error codes and `clientId/keyId` at an appropriate level, but never secrets, sensitive bodies, or full canonical requests containing private data. Also audit access controls on logs, backups, and CI/CD artifacts.

## 11. Practice exercise

Build client `warehouse-sync-prod` calling API `POST /v1/stock` with HMAC-SHA256:

1. Generate **32 CSPRNG bytes** in Java and securely provision them to both sides. Have each side decode back to raw bytes and verify the MAC on a shared test vector; never print real secrets to logs.
2. Implement a registry storing `clientId`, `keyId`, `secretRef`, status, audience, and scopes. Client sends client ID/key ID; server uses them only to select the credential, then verifies the MAC.
3. Define a canonical request signing method, raw target, Content-Type, body hash, audience, client ID, key ID, timestamp, and nonce. Send a valid request and alter body, path, or key ID one by one to observe failures.
4. Add a nonce store with atomic operations, replay two identical requests across two instances, and confirm only one is accepted.
5. Provision `hmac-2026-12` and rotate from `hmac-2026-11`, then revoke the old key. Verify the principal stays unchanged while the revoked key is rejected.
6. Configure a gateway rewriting `/external/v1/stock` to `/v1/stock` and test verification before/after rewrite; ensure the path used in the MAC matches the client's contract.
7. Send a validly signed request targeting an unauthorized tenant and verify the API rejects it at the **authorization** layer rather than equating a valid signature with permission to act.

**Self-check questions:** Why can `keyId` be public while the secret must stay confidential? When converting a secret from Base64URL to bytes, why should you not call `getBytes(UTF_8)` on the Base64 string? If two clients share one secret, what is the consequence if one client is compromised? Why must rotation generate a completely new secret? If a request has a valid MAC but was sent previously, what does the server rely on to reject it? If a valid request attempts to modify another tenant's data, which component decides to reject it?

A reliable HMAC request auth design begins with a **strong, securely managed secret key**, yet is complete only when combined with a consistent canonical request contract, proper credential verification, replay protection, gateway testing, and independent authorization over actual resources.
