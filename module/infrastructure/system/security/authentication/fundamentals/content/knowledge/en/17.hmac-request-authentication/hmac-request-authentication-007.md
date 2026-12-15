# Signature verification — Verifying HMAC request signatures

In HMAC request authentication, the client and server share a secret key. The client computes a **Message Authentication Code (MAC)** over the request content according to an agreed normalization rule and sends the MAC with the request. The server reconstructs the exact signed message, computes the HMAC using the corresponding key, and compares it against the received signature. If the MAC matches, the server has evidence that the request was created by a party knowing the secret key and that the signed components were not altered in transit.

For example, the `inventory-agent` service calls the `warehouse` API to update stock counts. The request carries a `POST` method, path, query, timestamp, nonce, and body. If only the body is signed, an attacker could change the path from `/inventory/read` to `/inventory/delete` while the signature stays valid. If the full request is signed without replay protection, a valid request can be resent multiple times. Therefore, signature verification must check **the right key, the right canonical request, the right context, freshness, and credential status**.

Within the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, this lesson connects HMAC request authentication to credentials, workload/client identities, tokens, sessions, and trust boundaries. Learners need to know how to verify signatures, avoid canonicalization bugs, prevent replay, protect keys, rotate and revoke credentials, and distinguish request authentication from business authorization.

## 1. What does HMAC prove?

**HMAC (Hash-based Message Authentication Code)** is a mechanism for generating a MAC based on a cryptographic hash function and a secret key. With HMAC-SHA-256, two parties sharing key `K` can compute:

\[
\operatorname{MAC} = \operatorname{HMAC\text{-}SHA256}(K, M)
\]

Where `M` is the signed message, typically the canonical representation of the request. The server recomputes the MAC and compares it against the client-supplied value.

| Property | Provided by HMAC? | Explanation |
| --- | --- | --- |
| Authenticate party knowing shared secret | Yes, within key management scope | A valid request indicates the MAC creator could access the provisioned key |
| Integrity of signed message | Yes | Modifying a single byte in the signed message causes MAC mismatch with overwhelming probability |
| Content encryption | No | Observers can still read requests if the channel is unencrypted; TLS is required |
| Automatic replay protection | No | Identical request and key yield identical MAC; requires timestamp, nonce, and anti-use state |
| Proof of human legal identity | No | HMAC verifies key possession, not the real human behind the request |
| Non-repudiation | No | Both client and server hold the shared secret and both can generate the MAC |
| Action authorization | No | Server must still verify what actions/resources the principal is allowed to perform |

HMAC suits service-to-service, webhooks, API clients, or devices capable of protecting shared secrets. If the verifier needs to check signatures without holding the ability to produce them, consider asymmetric signatures such as Ed25519 or ECDSA using appropriate standards and libraries. With HMAC, every party holding the same secret can generate the MAC.

### Parties in the flow

- **Client/signer:** holds the secret and generates the MAC for requests.
- **Server/verifier:** looks up the key by `keyId`, checks status and scope, reconstructs the canonical request, computes MAC, and compares.
- **Key manager:** issues, stores, distributes, rotates, and revokes secrets.
- **Replay store:** stores used nonces or request identifiers during the acceptance window.
- **Authorization layer:** decides whether the authenticated principal is permitted to call the specific API.

## 2. Signature verification flow

```mermaid
sequenceDiagram
    participant C as API client
    participant V as HMAC verifier
    participant K as Key registry / KMS
    participant R as Replay store
    participant P as Authorization policy
    C->>C: Canonicalize request per protocol
    C->>C: Compute body digest and HMAC
    C->>V: Request + keyId + timestamp + nonce + signature
    V->>K: Lookup secret, subject, scope, and key status
    K-->>V: Key record if permitted for use
    V->>V: Check timestamp, format, and canonical request
    V->>V: Compute HMAC and compare in constant-time
    V->>R: Mark nonce used atomically
    R-->>V: Unused / already exists
    V->>P: Authenticated principal + request context
    P->>P: Check action and resource permissions
    P-->>V: Allow / deny
    V-->>C: API result
```

A secure verifier executes checks in a sensible order:

1. Check size limits, syntax, and required fields before expensive processing.
2. Look up `keyId` in the registry; accept only active keys matching tenant/environment and intended purpose.
3. Check that the timestamp lies within the allowed time window and the nonce matches format rules.
4. Construct the canonical request from the request data the server actually received, per protocol.
5. Compute HMAC with the server-side secret and compare MACs in a manner resistant to timing side-channels.
6. Only after the MAC is valid, check/mark the nonce used via an atomic operation to prevent replay.
7. Construct the principal from the verified key record and run authorization for action/resource.

Checking timestamps before HMAC helps shed obviously expired or malformed requests early; timestamps themselves are not authentication proof. The server must never establish a principal or execute business logic before MAC and replay checks pass.

## 3. Canonical request: the most critical part of the protocol

HMAC verifies only the exact bytes that were signed. Client and server must produce **the exact same single byte representation** for a request. If each side normalizes URLs, queries, or headers differently, valid requests can be rejected; more seriously, omitting an important field lets an attacker alter that field while the MAC still matches.

There is no single HTTP canonicalization applicable to every API. Client and server must define an explicit protocol with versioning, byte-level rules, and test vectors. The example below is an illustrative design.

### 3.1. Fields to bind

| Component | Why it must be signed | Rules to align |
| --- | --- | --- |
| Protocol version | Prevents diverging interpretations across canonicalization versions | E.g., `HMAC-SHA256-V1` |
| `keyId` | Binds MAC to the looked-up credential | Use non-secret ID, normalize exact representation |
| HTTP method | Prevents switching `GET` to `DELETE` or another method | Mandate ASCII uppercase, reject disallowed methods |
| Authority/host | Prevents redirecting request to another host/service | Use server-determined authority from trusted proxy-processed request |
| Path | Prevents changing endpoint | Define percent-encoding, slashes, dot segments, and Unicode handling |
| Query string | Prevents changing parameters, values, or semantic ordering | Specify duplicate parameters, sorting/order, encoding, and empty values |
| Selected headers | Binds content type, content encoding, or idempotency key | Header allowlist, lowercased names, explicit trim/duplicate rules |
| Timestamp | Limits request age | Consistent format and unit, e.g., Unix epoch seconds |
| Nonce/request ID | Prevents reusing requests inside validity window | Randomly generated, unique per key, and stored for replay protection |
| Body digest | Protects full body processed by server | Hash over defined exact byte representation |

Example canonical string:

```text
HMAC-SHA256-V1
key-7f21
POST
api.example.com
/v1/inventory/items
location=HCM&sku=SKU-100
content-type:application/json
content-encoding:identity
1700000123
3J8f5vQn4P2r6dXw
sha256=4f8c...64-hex-characters...
```

This is a structural illustration, not a cryptographic test vector. The protocol must define exact line endings, UTF-8 encoding, newline handling in headers, empty fields, trailing bytes, and digest formatting. Ideally use an unambiguous delimited serialization (or length-prefixing per field) so field values containing newlines cannot alter message structure.

### 3.2. Path and query string

Paths/queries are frequent sources of canonicalization bugs:

- `%2F` and `/` can carry distinct meanings depending on server/router; never arbitrarily decode and re-encode.
- `%2e`, `..`, repeated slashes, and dot segments may be interpreted differently by proxies and applications.
- `+` in queries may mean a literal plus or a space depending on parser/encoding.
- Queries can include repeated keys like `role=user&role=admin`; different frameworks pick the first value, last value, or list.
- Query order may not matter to business logic yet matters to signed bytes unless sorted by protocol.
- Unicode can have multiple normalization forms; never normalize on one side without doing the exact same on the other.

Pick a single rule. One safe option is signing the **raw request target** byte-for-byte as received by the verifier after a defined ingress layer, while rejecting ambiguous path/query forms that routers could interpret differently. If semantically canonicalizing queries, specify parsing, duplicate keys, sorting, and re-encoding unambiguously. Proxy, gateway, and application router must agree on the canonicalization point.

### 3.3. Headers

Do not sign arbitrary sets of headers. Pick a small allowlist, e.g., `content-type`, `content-encoding`, `idempotency-key`. For each header:

- Convert header names to ASCII lowercase.
- Define optional whitespace trimming and internal whitespace handling.
- Reject CR/LF and malformed header values to prevent header injection.
- Define duplicate header handling: reject or join per standard rules; never let proxies and frameworks disagree.
- Sign only headers controlled by the server and meaningful to the action. Never trust `X-Forwarded-Host` or identity headers unless the proxy is authenticated and strictly configured.

When requests traverse reverse proxies, the server must establish which headers/hosts are trusted origins. Attackers can spoof `X-Forwarded-Host`, `X-Original-URL`, or similar headers if ingress fails to strip and overwrite them. Canonicalization based on client-forged headers can sign a context different from the executed endpoint.

### 3.4. Body digest

A common approach is computing SHA-256 over the body bytes and placing the digest into the canonical string:

\[
H = \operatorname{SHA256}(\text{body bytes})
\]

This allows the MAC to cover the body without embedding the entire payload in the canonical string. The server must hash the exact byte representation the application processes. If a proxy decompresses, recompresses, or transforms the body, both sides must hash at the exact same boundary. For requests without a body, the protocol must define the digest of the empty byte sequence.

Never parse JSON and re-serialize by default for hashing, because field order, whitespace, numbers, Unicode, and escaping can change. To sign JSON semantics, adopt an agreed canonical JSON standard; otherwise, hash the raw bytes of the transmitted body.

## 4. Key ID, identity, and key scope

The client sends `keyId` so the server knows which secret to look up. `keyId` is not a secret and must not be treated as proof of authentication. Only after the HMAC validates should the server bind the request to the principal in the key registry.

A key record should contain fields such as:

| Field | Purpose |
| --- | --- |
| `keyId` | Credential identifier, not a secret |
| `subjectId` / `clientId` | Principal represented by the key |
| `tenantId` / `environment` | Organizational and environment scope |
| `secretReference` | Reference to secret in KMS/secret manager; no plaintext needed in registry |
| `state` | `ACTIVE`, `SUSPENDED`, `REVOKED`, `EXPIRED` |
| `createdAt`, `expiresAt`, `lastUsedAt` | Lifecycle and observability |
| `scopes` / allowed operations | Action scope the key may request |
| `allowedAudiences` / service | Services or APIs authorized to receive requests |
| `rotationVersion` / owner | Tracks changes and accountable owner |

**A dedicated key per client/service/environment** allows selective revocation and limits damage. Never share one secret between staging and production or across workloads with separate lifecycles. If a secret is exposed, the key registry pinpoints the principal, scope, usage sites, and version needing revocation.

HMAC verifies the request creator knows the shared secret. If multiple applications share that secret, the server cannot tell which of them generated the MAC. To separate identities, issue separate keys or use asymmetric signatures.

## 5. Replay protection: timestamp, nonce, and idempotency

A valid HMAC request can be copied and replayed by an attacker. MACs carry no intrinsic "used" state. **Timestamp** and **nonce** must be combined.

### 5.1. Timestamp

The client signs a timestamp, commonly Unix epoch seconds. The server accepts requests only within a tight window, e.g., ±5 minutes depending on clock drift and system latency. Both sides must synchronize clocks; the server must reject timestamps too far in the future or too stale.

Timestamps shrink the attacker's replay window but do not block replays within the valid window. An intercepted request can be resent multiple times over a few minutes without nonce tracking.

### 5.2. Nonce

A nonce is a unique random value per request generated via CSPRNG. The server records used nonces scoped by `keyId` for a duration covering the timestamp window. After MAC validation, the server performs an atomic **insert-if-absent**:

- If the nonce does not exist, record it and continue processing.
- If the nonce already exists, reject the request as a replay.
- If two requests carrying the same nonce arrive concurrently, only one wins the atomic insert.

Never mark a nonce used before verifying the MAC, or an attacker can send forged requests carrying someone else's nonces to exhaust/poison the replay store. Nor execute business logic before the nonce succeeds in being persisted.

### 5.3. Retries and idempotency keys

Replay protection can cause legitimate retries to be rejected. For example, a client never receives a response after server execution and resends the same request. Distinguish:

- **Nonce:** guarantees a signed request transmission is accepted at most once.
- **Idempotency key:** lets the API return the result of the same business operation when a client retries under a defined contract.

When supporting retries, the client sends a newly signed request with a fresh nonce/timestamp but the same `Idempotency-Key`. The server stores business outcomes by principal and idempotency key, checks matching body/action, and returns the stored result instead of executing the task a second time. Idempotency does not replace HMAC or replay protection.

## 6. Computing HMAC and comparing signatures safely

With HMAC-SHA-256, the output MAC is 32 bytes. It can be transmitted in unpadded Base64url or hex; the protocol must choose one unambiguous form and reject invalid encodings or non-canonical variants. Never truncate MACs to overly short lengths. Use high-entropy random keys, e.g., 32 bytes, generated via CSPRNG.

**Never construct a MAC via `SHA256(secret || message)` or `SHA256(message || secret)`.** Use standard HMAC (`HmacSHA256` in Java JCA or equivalent libraries). HMAC defines the secure construction combining key and hash function.

### Java example: MAC generation and constant-time comparison

```java
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import java.security.MessageDigest;
import java.util.Base64;

static byte[] hmacSha256(SecretKey key, byte[] canonicalRequest)
        throws Exception {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(key);
    return mac.doFinal(canonicalRequest);
}

static String encodeSignature(byte[] mac) {
    return Base64.getUrlEncoder().withoutPadding().encodeToString(mac);
}

static boolean verifySignature(
        SecretKey key,
        byte[] canonicalRequest,
        String suppliedSignature) throws Exception {

    final byte[] supplied;
    try {
        supplied = Base64.getUrlDecoder().decode(suppliedSignature);
    } catch (IllegalArgumentException invalidEncoding) {
        return false;
    }

    byte[] expected = hmacSha256(key, canonicalRequest);
    if (supplied.length != expected.length) return false;

    // Avoid byte comparison loops that exit on the first differing byte.
    return MessageDigest.isEqual(expected, supplied);
}
```

This snippet illustrates only MAC computation and comparison. Real systems must validate input length/encoding, handle errors, load keys from a secret manager, implement exact canonicalization, and enforce replay protection. `Mac` instances must not be shared across threads; instantiate per computation or ensure proper thread safety. Never write keys or intact request signatures to logs.

### 6.1. Canonical request example in Java

A simple canonicalization can use controlled fields and UTF-8 byte encoding. This is **illustrative pseudocode**, as raw path/query/header extraction depends on the framework and reverse proxy:

```java
static byte[] canonicalize(RequestData r) {
    // Each field is already validated and normalized per protocol V1.
    // Never take host/path from untrusted client headers.
    String text = String.join("\n",
        "HMAC-SHA256-V1",
        r.keyId(),
        r.methodUpperAscii(),
        r.trustedAuthority(),
        r.canonicalRawPath(),
        r.canonicalQuery(),
        "content-type:" + r.canonicalContentType(),
        "content-encoding:" + r.canonicalContentEncoding(),
        r.timestampEpochSeconds(),
        r.nonce(),
        "sha256=" + r.bodySha256Hex()
    );
    return text.getBytes(java.nio.charset.StandardCharsets.UTF_8);
}
```

Do not use `String.join` directly if any field can contain newlines or delimiters. Production protocols should reject illegal characters, safely encode individual fields, or use versioned length-prefixed/binary serialization. Create fixed test vectors so client and server emit identical canonical bytes and MACs.

## 7. More complete verifier pseudocode

```java
VerificationResult verifyRequest(HttpRequest request) {
    // 1. Validate syntax and input bounds.
    ParsedSignature headers = parseHmacHeaders(request);
    if (headers == null || request.bodyTooLarge()) return DENY;

    // 2. Look up key and validate status/scope before using secret.
    KeyRecord key = keyRegistry.find(headers.keyId());
    if (key == null || key.state() != ACTIVE) return DENY;
    if (key.isExpired(clock.instant())) return DENY;
    if (!key.allowsAudience(request.expectedService())) return DENY;

    // 3. Check timestamp and nonce format validity.
    Instant signedAt = parseEpochSeconds(headers.timestamp());
    if (signedAt == null || outsideAllowedWindow(signedAt, clock.instant())) {
        return DENY;
    }
    if (!isValidRandomNonce(headers.nonce())) return DENY;

    // 4. Construct canonical bytes from exact request the application processes.
    byte[] body = readBoundedBodyBytes(request);
    byte[] bodyHash = sha256(body);
    byte[] canonical = canonicalizeTrustedRequest(
        request, key.id(), headers.timestamp(), headers.nonce(), bodyHash
    );

    // 5. Compute and compare MAC.
    byte[] expected = hmacSha256(key.secret(), canonical);
    byte[] supplied = decodeExpectedSignature(headers.signature());
    if (supplied == null || supplied.length != expected.length
            || !MessageDigest.isEqual(expected, supplied)) {
        return DENY;
    }

    // 6. Consume nonce only after valid MAC; atomic operation.
    boolean firstUse = replayStore.putIfAbsent(
        key.id(), headers.nonce(), replayExpiry(signedAt)
    );
    if (!firstUse) return REPLAY_REJECTED;

    // 7. Build principal from key record; authorization is a separate step.
    AuthenticatedPrincipal principal = new AuthenticatedPrincipal(
        key.subjectId(), key.tenantId(), key.scopes()
    );
    if (!authorization.allows(principal, request.action(), request.resource())) {
        return FORBIDDEN;
    }

    return VERIFIED(principal);
}
```

This models check ordering, not a complete implementation. Ensure `readBoundedBodyBytes` does not cause the business handler to read a different body from what was hashed; middleware/filters can hash the exact byte stream and buffer within bounds. The replay store needs TTLs and atomic inserts across distributed infrastructure. If the replay store fails, sensitive APIs should reject or follow an explicit fail-closed policy—never silently skip replay checks.

## 8. Common signature and canonicalization mistakes

| Mistake | Consequence | Control |
| --- | --- | --- |
| Signing only the body | Attacker alters method, path, host, or query | Sign all components affecting routing and semantics |
| Client/server normalize URLs differently | False rejects or requests interpreted differently than signed | Versioned canonicalization, test vectors, reject ambiguous inputs |
| Dropping duplicate query parameters | Router selects a value different from canonicalizer | Define duplicate rules; usually reject or canonicalize under one strict rule |
| Omitting `Host`/authority | MAC usable on another service if keys are shared | Bind trusted authority/audience and key scope |
| Hashing parsed JSON on one side, raw bytes on the other | MAC mismatch or divergent data interpretation | Hash exact byte stream or use standard canonical JSON |
| Ignoring `Content-Encoding` | Body compressed/decompressed differently across tiers | Sign content encoding and define hash boundary in pipeline |
| Comparing MACs with `String.equals`/early-exit loop | Potential timing signal leakage | Fixed-length constant-time comparison |
| Using `SHA256(secret + message)` | Wrong primitive, potential cryptographic flaws | Use standard library HMAC |
| Weak keys or one secret shared across clients | Brute force/compromise of one client affects multiple systems | Strong random secrets, per-client/environment keys |
| Missing timestamp/nonce | Signed requests can be replayed | Tight-window timestamp and atomic one-time nonce |
| Marking nonce used before MAC verification | Attacker can exhaust/poison nonce store | Consume nonce only after valid MAC |
| Unsynchronized replay store nodes | Same request passes two replicas | Shared atomic store or uniqueness-guaranteeing partitioning |
| Revoked keys still served from cache | Requests continue authenticating | Cache TTL/invalidation and bounded-latency status checks |
| Treating `keyId` as authenticated identity | Attacker claims arbitrary key ID | Establish principal only after MAC passes |
| Treating valid MAC as full permission | Client calls out-of-scope APIs | Separate authorization by action/resource/tenant |

### Reverse proxies and request smuggling

If a proxy and application server interpret request framing differently, request smuggling or mismatches between signed and executed content can occur. For instance, `Content-Length`, `Transfer-Encoding`, duplicate headers, or path rewrites can cause proxy and backend to process different bytes. HMAC cannot fix parser differentials on its own.

Ingress layers must align HTTP parsing, reject ambiguous requests, bound body size, strip dangerous headers, and clearly define which request target/body bytes the verifier signs. Ideally verify signatures at a layer controlling the exact representation handed to business handlers; if a gateway transforms requests, the protocol must define canonicalization at that boundary.

## 9. Keys, rotation, and revocation

HMAC is only secure when shared secrets are properly managed. Keys should be generated via CSPRNG with high entropy (e.g., 256 bits), never derived from passwords, emails, timestamps, or UUIDs not designed as secrets. Store keys in KMS/HSM/secret managers; restrict which people and processes can read them. Never commit keys into source code, images, config repos, or logs.

### Planned rotation

1. Create a new `keyId` and new secret for the same client/subject.
2. Distribute the new secret over a secure channel; deploy signers capable of using the new key.
3. Have the server temporarily accept both old and new keys during a brief transition window with an end date.
4. Monitor requests by `keyId`, confirming traffic migrated to the new key.
5. Revoke the old key, purge from caches and secret stores per policy; verify requests using the old key are rejected.

### When a key is exposed

If key exposure is suspected, do not keep a long overlap merely to avoid disruption. Revoke the key, block verifiers from accepting it, issue a new key via a verified provisioning flow, audit logs and signed requests, identify affected scope, and update the client. If the secret was shared across multiple services, treat all of them as within the incident scope.

### Key and purpose separation

Never use the same HMAC key for request signing, webhook signing, password reset tokens, or another protocol. Use dedicated keys or a standardized key derivation scheme with domain separation. If one secret serves multiple purposes, a flaw or compromise in one protocol can undermine the others.

## 10. HMAC and TLS complement each other

HMAC request signing and TLS protect different layers:

| Property | TLS | HMAC request signature |
| --- | --- | --- |
| Encrypts connection content | Yes | No |
| Data integrity on connection | Yes | Yes for signed components |
| Server authentication | Yes, via certificates and hostname | Does not authenticate server itself |
| Client/workload authentication | Possible via mTLS | Possible via shared key |
| Protects multi-hop requests | Per individual TLS connection | Can protect signed components if hops preserve representation |
| Application-layer replay protection | TLS protects record/connection; does not replace business replay protection | Requires timestamp/nonce/idempotency per protocol |
| Identity revocation | Certificate/session/token lifecycle | Key registry and key revocation |

Always use HTTPS/TLS even when requests carry HMACs. TLS protects confidentiality and the transport channel; HMAC provides application-layer request authentication, especially when requests traverse multiple components or need signature checks at gateways. HMAC does not conceal payloads, key IDs, timestamps, nonces, or metadata.

## 11. Verifier testing and operations

### Test vectors

Client and server should share a fixed suite of test vectors containing:

- Non-production test secrets.
- Specific method, authority, raw path, query, and headers.
- Exact body bytes and expected SHA-256 digest.
- Timestamp, nonce, and canonical byte sequence.
- Expected HMAC output in agreed raw bytes, hex, or Base64url.
- Negative/edge inputs: invalid encoding, duplicate headers, duplicate queries, newlines, empty body, percent-encoded paths, and skewed timestamps.

A test vector must produce identical canonical bytes and MACs across all client/server languages. Test single-bit MAC flips, nonexistent key IDs, revoked keys, repeated nonces, and requests traversing proxy rewrites.

### Test matrix

| Scenario | Expected outcome |
| --- | --- |
| Request with valid key, canonicalization, timestamp, and fresh nonce | Valid MAC; proceed to authorization |
| Single byte modified in body | MAC mismatch |
| Method or path altered after signing | MAC mismatch |
| Host/authority or audience changed | Rejected |
| Query value modified or ambiguous duplicate parameter | Rejected or handled strictly per defined canonicalization rule |
| Signed header modified or duplicate added | Rejected per protocol |
| Signature has invalid encoding or length | Rejected before comparison |
| Invalid MAC | Nonce not consumed and business logic not run |
| Timestamp too stale or too far in future | Rejected |
| Nonce already used | Replay rejected |
| Two concurrent requests with same nonce hitting two replicas | At most one request accepted |
| Replay store unavailable | Fail-closed policy enforced for sensitive endpoints |
| `REVOKED` key even with matching secret | Rejected |
| Valid key but scope forbids action | Authentication may succeed, authorization denies |
| Body transformed by proxy after signing | Verifier detects mismatch or protocol defines exact hash boundary |
| Retry with same idempotency key and fresh nonce | Returns stored result if body/action match; never executes twice |
| Old key after rotation cutover | Rejected once overlap ends |
| Logs and tracing | Contain no secrets; avoid logging intact sensitive signatures/requests |

### Monitoring

Track counts of MAC failures, unknown key IDs, expired/revoked keys, out-of-window timestamps, nonce replays, canonicalization errors, replay-store latency, key rotation status, and authorization denials. Distinguish client clock skew issues from attack indicators; never infinitely widen time windows to work around unsynchronized client clocks.

Logs should record `keyId`, authenticated internal subject, timestamp, endpoint, request correlation ID, and error category as needed. Never log raw secrets. Avoid logging full signatures or canonical requests if they could be replayed within the validity window or contain sensitive data.

## 12. Practice scenario

A webhook receiver uses HMAC-SHA-256. The client signs the JSON body and sends `X-Key-Id` and `X-Signature`. The server looks up the secret, computes HMAC over the body, and compares. Next, the server executes `POST /payments/refund`. There is no timestamp, nonce, or method/path in the signature; all clients share one secret. A reverse proxy normalizes paths before forwarding to the application.

**Prompt:** identify the vulnerabilities and propose a safer request verification design.

**Solution guide:**

1. Signing only the body lets attackers alter method/path/query or transplant signatures to another endpoint accepting similar bodies. Sign method, trusted authority, path, query, selected headers, timestamp, nonce, and body digest.
2. Missing timestamps/nonces let valid requests be replayed. Add a tight-window timestamp and CSPRNG nonce stored atomically per key ID.
3. Use separate keys per client and environment; the key registry maps to subject, tenant, scope, status, and expiry.
4. Establish canonicalization at the proxy/application boundary. If the proxy rewrites paths, client and verifier must sign the same representation, or the gateway verifies prior to rewriting and passes the principal over a trusted internal channel.
5. Compare MACs in constant time, check length/encoding, bound body sizes, and never execute business logic before verify + replay protection succeed.
6. Use TLS to protect content and authenticate endpoints; HMAC does not encrypt bodies.
7. Separate authentication from authorization: a valid key does not entitle arbitrary refunds; check scope, account, transaction, and client permissions.
8. Add idempotency keys to handle business retries rather than reusing signed nonces.
9. Establish rotation/revocation processes, key ID monitoring, and compromise response procedures.

## 13. Self-check questions

1. **What does a valid HMAC prove?** The request matches a MAC created by a party knowing the shared secret and the signed bytes were unaltered; it neither proves a real-world person nor grants business permissions.
2. **Why is a canonical request needed?** So client and server compute MACs over the exact same byte representation while covering the method, endpoint, query, headers, and body requiring protection.
3. **Why not sign only the body?** Because an attacker can swap method/path/host/query while leaving the body intact, causing the signature to apply in another context.
4. **Is a timestamp alone enough against replay?** No. It only limits the time window; atomically stored and consumed nonces block reuse within that window.
5. **Why must MAC comparison be constant-time?** To reduce information leakage via processing timing on invalid signatures; also check length and encoding upfront.
6. **Does HMAC replace TLS?** No. HMAC does not encrypt or authenticate the server; TLS still protects the channel and hostname.
7. **Is a Key ID an authenticated identity?** No. It is only a key lookup index; only after the MAC validates is the principal attached from the key registry.
8. **What changes during HMAC rotation?** Provision a new key ID/secret, switch the signer, use a short overlap if the old key remains safe, monitor, and revoke the old key; on compromise, cut off the old key immediately.

**Takeaway:** Verifying an HMAC request signature is more than recomputing a digest. A verifier must use **the right secret and key status, canonicalize the request accurately, compare MACs in constant time, prevent replay via timestamps/nonces, and only then resolve the principal and enforce authorization**. TLS protects the channel; key lifecycle, canonicalization, and replay stores protect request identity at the application layer.
