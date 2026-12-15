# Request signature

## 1. What is a request signature?

A **request signature** is a cryptographic signature attached to an HTTP request so the receiver can verify whether the request was created by a party holding the corresponding key and whether the signed content was modified. With **HMAC request authentication**, the client and server share a secret key. The client computes a Message Authentication Code (MAC) over an agreed representation of the request; the server recomputes it with the corresponding secret and compares securely.

A request with a valid signature provides evidence that the sender knows the secret and that signed components remain intact. It **does not encrypt content**, does not prevent replay on its own, does not prove the legal identity of a human operator, and does not automatically grant access to resources.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, HMAC request authentication complements the perspective on credentials and trust boundaries: alongside passwords, passkeys, certificates, or bearer tokens, a service can authenticate individual requests via signatures over HTTP messages. Learners need to know how to design canonical requests, protect secrets, prevent replay, validate content accurately, and map key identities to principals.

After this lesson, learners can:

- Explain HMAC and the role of request signatures.
- Describe why a request must be normalized into a single canonical signing string.
- Identify components to sign: method, authority, path, query, headers, body digest, timestamp, and nonce.
- Design a verifier checking signature, expiration, replay, and permissions in the proper order.
- Manage key IDs, provisioning, rotation, revocation, and secret exposure response.
- Recognize when HMAC is appropriate versus when to use mTLS or asymmetric signatures.

## 2. How does HMAC work?

**HMAC (Hash-based Message Authentication Code)** combines a cryptographic hash function with a secret key to produce an authentication code. With HMAC-SHA-256, both parties use the same secret and the same message bytes to compute the output:

~~~text
mac = HMAC-SHA-256(secretKey, messageBytes)
signature = Base64url(mac)
~~~

HMAC uses two passes of hashing with internal padding values to avoid issues that arise from simply prepending or appending a secret to a plain hash. Never replace HMAC with SHA-256(secret || message) or SHA-256(message || secret); that is not a generally secure MAC construction.

Key properties:

- **Integrity:** if signed content is modified, the recomputed MAC will normally differ.
- **Authentication of key possession:** a valid signature indicates the MAC creator knew the corresponding secret, assuming secure algorithm and key.
- **Shared-key model:** both the signing client and verifying server know the secret; thus both are capable of producing the MAC.
- **No confidentiality:** the request remains readable without TLS or another encryption layer.
- **No automatic replay protection:** a signed request can be resent unless the system binds time, nonces, or usage state.

HMAC is a MAC, not an asymmetric digital signature. It does not provide non-repudiation: the verifying server also holds the secret, so cryptographically the server could produce the exact same MAC as the client.

## 3. When to use HMAC request authentication?

HMAC is generally suitable when two systems have a trust relationship and can manage secrets securely, for example:

- An internal service calling another service's API.
- Partner server-to-server integration with an API.
- Managed devices or agents with dedicated per-device key storage.
- A webhook provider signing payloads so receivers verify source and integrity.
- An API requiring every request to be bound to method, URI, time, and content.

HMAC is generally **unsuitable for embedding a shared secret in browser JavaScript or public mobile apps**. Users can download code, analyze binaries, hook runtimes, or extract secrets from client environments. If every app instance uses the same secret, extracting it from a single instance lets an attacker impersonate all clients.

For public clients, consider Authorization Code + PKCE, passkeys/WebAuthn for users, DPoP or asymmetric signatures when proof-of-possession is required, and mTLS for suitable workloads. Never pick HMAC merely because it takes only a few lines of code.

## 4. Canonical request: both sides must sign the same message

HTTP requests have many equivalent or near-equivalent representations: header casing can vary, query parameters can be reordered, whitespace can change, and proxies may normalize paths or decompress bodies. If client and server interpret these differently, verification fails—or worse, both sides sign/verify different content.

A **canonical request** is the single byte/string representation agreed upon by both sides for signing and verification. An illustrative profile may contain:

1. Uppercase HTTP method.
2. Authority/host normalized per fixed rules.
3. Path following exact percent-encoding and normalization rules.
4. Query parameters encoded and sorted deterministically.
5. List of headers to sign, normalized header names, and whitespace-normalized values.
6. Digest of the exact body byte sequence defined.
7. Timestamp, nonce, key ID, and other security metadata.

Illustrative signing string example:

~~~text
HMAC-REQUEST-V1
POST
api.example.test
/v1/transfers
amount=250000&currency=VND
content-type:application/json
content-digest:sha-256=:BASE64_DIGEST:
x-request-timestamp:2026-11-22T05:00:00Z
x-request-nonce:random-unique-value
~~~

This is an **application-defined example format**, not standard HTTP Signature syntax. What matters is that both sides use the same profile version, encoding, and normalization rules. When interoperability across vendors or large-scale deployment is needed, prefer established standards and libraries such as HTTP Message Signatures rather than inventing a custom format.

### 4.1. Method and authority

Method must be unambiguously normalized, usually uppercase such as GET, POST, PUT, DELETE. Never allow one side to sign `post` while the other verifies `POST` without a shared rule.

Authority includes host and port per the profile. Clearly specify:

- Whether hostnames are lowercased.
- Whether default HTTPS ports are stripped.
- How IPv6 literals are formatted.
- How IDN hostnames are converted.
- Whether proxies alter authority.

Never take an arbitrary Host header from the client as a trusted identity; the server must determine the actual authority from ingress/proxy configuration and the agreed profile.

### 4.2. Path and percent-encoding

Paths are prone to discrepancies across proxies, frameworks, and applications. Percent-encoding variants, repeated slashes, dot segments, or Unicode characters may be normalized at one tier yet preserved at another.

Principles:

- Define clearly whether the path is signed before or after normalization.
- Avoid decoding and re-encoding differently with separate libraries on each side.
- Handle trailing slashes, duplicate slashes, and dot segments consistently.
- Never allow a proxy to verify one path while the backend executes a different path.
- If paths are rewritten, sign/verify at the same boundary or pass a protected, well-defined representation.

A valid signature on `/users/a` must never accidentally be accepted for `/users/b` because one tier normalized incorrectly.

### 4.3. Query parameters

Queries can contain repeated parameters of the same name, empty values, encoded characters, or varying order. The profile must define:

- Whether duplicate parameters are kept; if kept, how their order is handled.
- Rules for encoding names and values.
- Whether parameter `a` is distinguished from parameter `a` with an empty value.
- Whether parameters are sorted by bytes, name then value, or kept in original order.
- Whether `+` represents a space or a literal plus per the parser.

Never strip duplicate parameters at one tier while the backend takes the last value at another tier. That creates a semantic mismatch: the verifier sees one request while the application executes another.

### 4.4. Headers

Sign only necessary headers, but sign enough to protect request semantics. Commonly considered:

- Host or authority.
- Content-Type.
- Content-Digest or equivalent digest field.
- Timestamp and nonce.
- Tenant/resource/action headers if they influence how the backend interprets the request.
- Idempotency header if transaction policy depends on it.

Header names are case-insensitive in HTTP; the profile should lowercase header names and define whitespace rules. For duplicate headers, define rules for combining or rejecting them. Avoid signing a header while allowing the backend to read a different value from a duplicate header.

Do not sign hop-by-hop headers or proxy-modified headers unless the profile handles them explicitly. Identify precisely which headers originate from the client, gateway, or backend.

## 5. Body digest: protecting request content

If only method, path, and timestamp are signed without the body, an attacker can alter business payload data while the signature remains valid. Therefore, for requests with a body, a digest of the body is typically computed and included in the canonical request.

~~~text
bodyDigest = SHA-256(exactBodyBytes)
contentDigest = Base64(bodyDigest)
canonicalRequest includes contentDigest
signature = HMAC-SHA-256(secretKey, canonicalRequest)
~~~

Crucially, **exactBodyBytes** must be well defined: which bytes are sent, which bytes the verifier hashes, and what proxies might transform.

### 5.1. JSON and property ordering

Two JSON documents can carry equivalent meaning while having different bytes:

~~~json
{"amount":100,"currency":"VND"}
~~~

~~~json
{
  "currency": "VND",
  "amount": 100
}
~~~

When signing raw bodies, these two representations produce different digests. That is expected: the client signs the exact bytes it sends. The server must compute the digest on the same received bytes before a parser transforms the content.

To sign JSON semantics instead of raw bytes, an agreed canonical JSON standard is required, clearly handling Unicode, number representation, duplicate keys, and property ordering. Never parse and stringify with two different JSON libraries assuming identical output.

### 5.2. Content-Encoding and proxies

Gzip, Brotli, or middleware can compress/decompress bodies. If the client signs compressed bytes while the verifier hashes decompressed bytes, digests will not match. If the gateway alters the body before backend verification, specify whether signing applies before or after transformation.

Architectural options:

- Verify at ingress before middleware transforms the body.
- Sign a digest defined over a specific representation and preserve that representation to the verifier.
- Use a message signature/digest standard with explicit rules for content and intermediaries.

Never drop the body from the signature just to bypass encoding mismatches; fix the canonicalization boundary instead.

## 6. Timestamp and nonce: preventing replay

HMAC alone does not prevent replay. If an adversary captures a valid request, they can resend the exact bytes and MAC while the secret remains uncompromised.

To mitigate replay, requests typically carry:

- **Timestamp:** time of signing, included in the canonical request.
- **Nonce:** a unique random value per request, also signed.
- **Replay store:** server stores accepted nonces for the allowed duration and rejects reuse.
- **Idempotency key:** for operations with side effects, a logical key to handle retries without executing the transaction multiple times.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as API Server
    participant R as Replay Store
    C->>C: Generate timestamp + nonce + canonical request
    C->>C: Compute HMAC
    C->>S: Request + keyId + timestamp + nonce + signature
    S->>S: Look up key and verify HMAC
    S->>S: Check timestamp within allowed window
    S->>R: Consume nonce atomically
    R-->>S: Fresh nonce or already exists
    S->>S: Authorization and process request
    S-->>C: Response
~~~

### 6.1. Timestamps alone are not enough

Timestamps bound the replay window, but do not stop resending the request multiple times within that window. If the acceptance window is several minutes, an intercepted request can be replayed repeatedly during that interval.

Nonces must be stored within an appropriate scope, e.g., key ID + nonce, using an **atomic check-and-insert** operation. If two copies arrive concurrently, only one request succeeds in consuming the nonce. Replay store TTL must cover the entire timestamp window plus allowed clock skew.

### 6.2. Clock skew and clocks

Client and server clocks can drift. Policy must specify an acceptance window before/after current time and reliable clock synchronization. Too wide a window increases replay opportunity; too narrow causes valid clients to fail under network delay or clock drift.

The timestamp must be inside the signed portion. If the server checks a timestamp header not included in the canonical request, an attacker can alter the timestamp while the MAC remains valid.

### 6.3. Nonce and idempotency key are different

A nonce prevents **the exact same signed request** from being accepted multiple times. An idempotency key handles retries of the same business operation consistently.

For example, a client sends a POST to create a payment but never receives a response due to network dropout. When resending with a fresh nonce, the server can verify the new request yet still needs to recognize it represents the same payment intent. The idempotency key is signed and stored per principal/operation to return the prior result or prevent creating a duplicate transaction.

Never use a static idempotency key in place of an anti-replay nonce; nor assume a fresh nonce suffices to prevent duplicate business operations.

## 7. Key ID and identity mapping

Requests normally carry a **key ID** so the server knows which secret to use. Key ID is a lookup identifier—not a secret and not proof of authentication.

An illustrative request:

~~~http
POST /v1/transfers?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-042
X-Request-Timestamp: 2026-11-22T05:00:00Z
X-Request-Nonce: 7F2b9Kq8mX4p
Content-Digest: SHA-256=:BASE64_DIGEST:
Authorization: HMAC-SHA256 Signature=:BASE64_SIGNATURE:

{"amount":250000,"destination":"acct-1008"}
~~~

This is an **illustrative header profile**, not a standard wire format. The server uses key ID to retrieve the active secret before verifying the MAC. Once the MAC is valid, key ID maps to a registered principal or partner identity.

Controls required:

- Does the key ID exist, is it active, and is it permitted to call this endpoint?
- Which principal/tenant is the secret bound to?
- Which scopes, resources, and environments is the key permitted for?
- Is the key expired, revoked, or in rotation?
- Are there IP/network restrictions or additional mTLS requirements per policy?

Never use key ID to resolve a principal upfront and grant permissions while skipping MAC checks. The principal is considered authenticated only after the signature is valid and all other request checks pass.

## 8. Server-side verification workflow

A verifier should follow an explicit order of checks to avoid side effects before the request is authenticated.

1. Parse the request using a consistent HTTP parser and ingress policy; reject ambiguous requests or disallowed duplicate headers.
2. Check size, method, endpoint, and preliminary rate limits.
3. Read key ID; look up key record in secret management store, checking status and expected scope.
4. Check algorithm against a server-side allowlist. Never let the client choose weak algorithms or swap algorithms.
5. Build the canonical request according to the exact profile version and actual received bytes.
6. Compute HMAC with the corresponding secret.
7. Decode signature per specified encoding, check length, and compare using a constant-time function.
8. Check timestamp and clock skew window.
9. Atomically consume nonce to prevent replay.
10. Map key to authenticated principal.
11. Run authorization for principal, resource, action, tenant, and business rules.
12. Only after all checks pass, execute side effects; write audit logs free of secrets/sensitive MACs.

~~~mermaid
flowchart TD
    A[Receive HTTP request] --> B[Strict parse and size limits]
    B --> C[Lookup keyId and key status]
    C --> D[Build canonical request]
    D --> E[Compute expected HMAC]
    E --> F{MAC valid?}
    F -- No --> X[Reject and audit safely]
    F -- Yes --> G[Check timestamp]
    G --> H{Within window?}
    H -- No --> X
    H -- Yes --> I[Consume nonce atomically]
    I --> J{Fresh nonce?}
    J -- No --> X
    J -- Yes --> K[Resolve principal]
    K --> L[Authorization]
    L --> M{Allowed?}
    M -- No --> N[Deny]
    M -- Yes --> O[Execute request]
~~~

The exact order may be tuned to mitigate DoS or protect resources, but **never execute side effects before MAC, freshness, replay, and authorization have been checked**. Some metadata like timestamp can be pre-checked before HMAC to drop obviously expired requests, but never trust that value until it has been verified as part of the signed message.

### 8.1. Constant-time comparison

When comparing MACs, do not use standard string comparisons that short-circuit at the first differing byte. Use a constant-time compare function from a trusted cryptographic library after validating encoding and length.

Constant-time comparison does not fix every side channel across an endpoint, but eliminates a major source of timing leakage during MAC comparison. Do not hand-roll a byte-comparison loop when the runtime or library already provides a safe function.

### 8.2. Do not try multiple algorithms per client request

The server must configure an allowlist of algorithms and profile versions. Never accept an arbitrary algorithm header and run whatever the client asks for. If multiple versions are supported, key records must bind keys to specific algorithms/profiles and have a deprecation plan for older versions.

## 9. Signature generation pseudocode example

Conceptual example:

~~~text
function signRequest(request, keyRecord):
    timestamp = currentTime()
    nonce = secureRandomUniqueValue()

    bodyDigest = SHA256(request.exactBodyBytes)

    canonical = buildCanonicalRequest(
        version = "HMAC-REQUEST-V1",
        method = request.method,
        authority = request.authority,
        path = request.canonicalPath,
        query = request.canonicalQuery,
        signedHeaders = normalizeSignedHeaders(request.headers),
        contentDigest = base64(bodyDigest),
        timestamp = timestamp,
        nonce = nonce
    )

    mac = HMAC_SHA256(keyRecord.secret, UTF8(canonical))

    return attachSignatureHeaders(
        keyId = keyRecord.keyId,
        timestamp = timestamp,
        nonce = nonce,
        signature = base64url(mac)
    )
~~~

Verifier pseudocode:

~~~text
function verifyRequest(request):
    parsed = strictParse(request)
    keyRecord = keyStore.find(parsed.keyId)

    if keyRecord is missing or not keyRecord.active:
        reject()

    if not serverPolicy.allowsAlgorithm(keyRecord.algorithm):
        reject()

    canonical = buildCanonicalRequestFromReceivedBytes(parsed, keyRecord.profile)
    expected = HMAC_SHA256(keyRecord.secret, UTF8(canonical))
    supplied = decodeSignature(parsed.signature)

    if not constantTimeEqual(expected, supplied):
        reject()

    if not timestampWithinWindow(parsed.timestamp):
        reject()

    if not replayStore.consumeOnce(keyRecord.keyId, parsed.nonce):
        reject()

    principal = keyRecord.principal
    authorize(principal, parsed.resource, parsed.action)
    execute(parsed)
~~~

This is pseudocode to explain responsibilities, not a production HMAC library. Real implementations must handle parser ambiguities, encoding, secret retrieval, concurrency, error mapping, body streaming, proxy rewriting, key versioning, and auditing.

## 10. Secret management and key lifecycle

Secure HMAC depends directly on the secret. If a secret is exposed, an attacker can craft valid request signatures within that key's scope.

### 10.1. Provisioning and storage

- Generate secrets using a CSPRNG at a length appropriate for the algorithm and policy.
- Use dedicated keys per client/partner or trust domain; avoid a single master secret shared across all integrations.
- Distribute secrets via authenticated bootstrap channels; never send in URLs, tickets, chat logs, or source control.
- Store secrets in a secret manager/KMS/HSM or encrypted store with restricted access.
- Never log secrets, raw Authorization headers, signature bases with sensitive data, or confidential request bodies.
- Maintain an inventory: key ID, owner, principal, scope, issue date, expiry, status, algorithm version, and revocation procedure.
- Separate keys across development, staging, and production.

An HMAC verifier needs the secret to recompute the MAC. If multiple independent verifiers know the secret, each of them can forge signatures. When only one party should sign while multiple parties verify, asymmetric signatures are generally more suitable.

### 10.2. Zero-downtime rotation

A rotation strategy typically includes:

1. Create a new key with a new key ID.
2. Configure the server to accept both new and old keys during a bounded transition period.
3. Deliver the new secret to the client via a secure channel.
4. Switch the client to sign with the new key.
5. Monitor old-key requests and confirm client migration.
6. Stop accepting the old key, revoke it, and delete the secret per policy.
7. Audit and confirm no legitimate clients still depend on the old key.

Never use the same key ID for two secrets simultaneously if doing so prevents the verifier from unambiguously identifying the version. If an old key is compromised, do not wait for the normal transition period to end: revoke urgently, assess forged requests, and rotate related keys.

### 10.3. Key partitioning and derivation

Never reuse the same secret across unrelated protocols or purposes. If subkeys must be derived, use a KDF designed for it (such as HKDF) with separated contexts/labels. Never construct subkeys via ad hoc string concatenation followed by hashing.

## 11. HMAC does not replace TLS, authentication context, or authorization

HMAC and TLS solve different problems:

| Mechanism | Primary guarantee | What it does not guarantee on its own |
| --- | --- | --- |
| **TLS/HTTPS** | Channel protection and PKI server authentication | That a request came from a specific client without client authentication |
| **HMAC request signature** | Integrity and proof of shared-secret possession over signed components | Confidentiality, replay prevention without state, human identity, access rights |
| **mTLS** | Peer authentication via certificates and proof of private-key possession in TLS | Peer business permissions |
| **OAuth access token** | Transmitting granted authorization to a resource server per token profile | Body integrity without separate signing mechanism; theft resistance of bearer tokens |
| **Authorization policy** | Deciding what a principal may do on a resource | Authentication proof if principal is unverified |

Even when signing requests with HMAC, continue using TLS to protect bodies, headers, and metadata against eavesdropping and in-transit tampering. HMAC does not encrypt requests; eavesdroppers can read non-sensitive info and attempt replay if the server lacks controls.

A request with a valid MAC only authenticates the key holder per mapping. The server must still check whether that principal is permitted to perform the action.

## 12. HMAC for webhooks and partner APIs

Webhooks are a common case: a provider delivers events to a customer's endpoint. The provider signs the body and metadata; the receiver verifies before processing the event.

A webhook profile may sign:

- HTTP method and endpoint/path.
- Event ID.
- Timestamp.
- Digest of raw request body.
- Key ID or secret version per profile.

The receiver should:

1. Preserve exact raw body bytes before JSON parsers alter them.
2. Recompute digest and canonical request per the exact profile.
3. Verify HMAC using the registered provider's secret.
4. Check timestamp and event ID/nonce to prevent replay.
5. Persist event ID atomically to prevent duplicate processing.
6. Map provider identity to the specific tenant/integration.
7. Check event type and business authorization before updating data.

Do not merely verify HMAC and blindly execute every event. A provider key may be issued across multiple webhook types; the application must verify the event belongs to the current integration and business state.

### 12.1. Webhook retries

Providers may redeliver events when a receiver times out or returns errors. Idempotency policies must define how valid retries are handled. Signatures can be verified on every delivery while processing the business event only once based on the verified event ID.

If the same event ID arrives with a different body, do not treat it as a normal retry; reject it and flag the anomaly. Never trust an event ID before the signature is verified.

## 13. Canonicalization and proxies: dangerous mistakes

HMAC commonly fails because two sides normalize differently. More serious bugs can cause the verifier to sign one content while the backend executes another.

| Mistake | Example | Mitigation |
| --- | --- | --- |
| Path rewrite after verify | Gateway verifies /v1/a, backend receives /admin/a | Verify at boundary with matching executed request-target, or sign protected rewrite info |
| Query duplicate | Verifier reads first value, backend reads last value | Reject duplicates or define a single handling rule |
| Header duplicate | Two Content-Length/Host or identity headers | Parser/ingress rejects ambiguity; normalize consistently |
| Body transform | Middleware decompresses or alters JSON before verify | Hash raw bytes at right boundary, or define canonical representation |
| Unsigned header | Backend relies on unsigned tenant header | Sign all decision-affecting components or derive from trusted internal context |
| Unsigned timestamp | Adversary replaces timestamp while MAC stays valid | Include timestamp in canonical request |
| Client-chosen algorithm | Client asks verifier to use weak algorithm | Allowlist algorithms and bind profile to key record |
| Non-constant-time MAC comparison | Response timing varies by mismatched byte | Use library constant-time function |
| Non-atomic nonce | Two copies pass check concurrently and both run | Atomic consume-once or unique constraint |
| System-wide shared key | One partner compromise exposes all integrations | Per-client/trust-domain keys with least-privilege scope |

### 13.1. Verification and execution boundaries

A critical question: **which component verifies the signature and which executes the request?** If a gateway verifies but the backend re-parses the request under different rules, discrepancies arise.

Options include:

- Verify at the final backend over the exact bytes/representation the backend processes.
- Have the gateway verify and forward a signed internal assertion binding method, path, body digest, principal, audience, and expiry; the backend accepts assertions only from authenticated gateways.
- Use a message signature standard and proxy/intermediary architecture with explicit rules for covered components.

Never let the backend trust identity headers or signature-status headers sent directly by clients.

## 14. Error responses and auditing

Do not reveal details helping attackers enumerate which key IDs exist, which byte of a MAC failed, or which nonces a partner used. External responses can return generic errors like unauthorized/invalid signature, while internal audits record specific reason codes.

Useful audit events:

- request_signature.accepted / request_signature.rejected.
- request_signature.key_unknown or key_revoked.
- request_signature.timestamp_out_of_window.
- request_signature.replay_detected.
- request_signature.key_rotated / request_signature.key_revoked.
- request_signature.authorization_denied.

Log key ID, internal principal once authenticated, endpoint, method, timestamp, correlation ID, and controlled reason codes. Never log secrets, raw signature headers, full sensitive bodies, or unnecessary personal data.

When detecting spikes in replays or MAC failures, check clock drift, deployment mismatches, key rotation, proxy rewriting, request smuggling, and potential secret compromise. Never automatically disable signature verification to restore service; use fallbacks only when designed by policy with strict bounds.

## 15. Choosing HMAC or asymmetric signatures?

HMAC is simple and efficient when participating parties can guard secrets and trust one another. However, the shared-secret model has a limit: every verifier knowing the secret is also capable of signing.

| Need | Typically suitable choice | Reason |
| --- | --- | --- |
| Two backends operated by same organization | HMAC with dedicated secret or mTLS | Centralized trust domain and rotation management |
| Partner server-to-server | Dedicated per-partner HMAC key or mTLS | Can issue/revoke credentials per integration |
| Multiple verifiers, single signer | Asymmetric signature | Verifiers only need public key and cannot sign |
| Browser/mobile public client | OAuth/OIDC with PKCE, passkeys, or appropriate proof-of-possession | Cannot hold a static shared secret in widely distributed clients |
| Workload identity in mesh | mTLS or short-lived workload credentials | Provides peer identity and key lifecycle management |
| Webhook provider signing events | HMAC or asymmetric signature per provider standard | Receiver verifies event, timestamp, and replay |
| Non-forgery across independent organizations | Asymmetric signatures may fit better | Avoids sharing verification secrets |

If using HMAC, define clearly who holds secrets, who may sign, which principal each key binds to, and the impact if one party is compromised. If you need proof that verifiers cannot themselves fabricate, use asymmetric signatures.

## 16. Prefer standards over custom protocols

A custom HMAC profile may suit simple systems, but as clients, proxies, and integrators grow, canonicalization risks escalate. When interoperability is required, consider:

- **HTTP Message Signatures (RFC 9421):** standardizes creating and verifying signatures over HTTP message components, including covered components and signature parameters.
- **Content-Digest (RFC 9530):** standardizes HTTP content digest representation when protecting content.
- **AWS Signature Version 4:** example of a request-signing profile featuring canonical requests, credential scope, timestamps, and key derivation in the AWS ecosystem; use only strictly per the respective service specification.
- **OAuth 2.0 DPoP:** proof-of-possession mechanism for tokens in certain OAuth architectures; not synonymous with arbitrary HMAC request signing.

Never mix formats or cherry-pick partial rules from multiple standards and claim compatibility. Choose one specific profile, verify versions, and use maintained libraries. If custom, version the canonicalization and build shared client/server test vectors.

## 17. HMAC request authentication review checklist

| Question | Signs of good design |
| --- | --- |
| Which trust relationship is HMAC used for? | Explicit inventory of clients, principals, owners, and scope |
| Is the algorithm fixed? | Server-side allowlist; never trust request-chosen algorithms |
| Are secrets random and isolated? | Per-client/trust-domain keys, never hardcoded in public apps |
| Is the canonical request precisely specified? | Consistent method, authority, path, query, headers, and encoding |
| Is the body protected? | Digest of exact bytes or defined canonical representation |
| Are timestamp and nonce signed? | Included in canonical request with TTL/window |
| Is the replay store atomic? | Single-use check-and-consume, TTL covering acceptance window |
| Do retries have idempotency? | Separate idempotency key, signed and business-bound |
| Are MACs compared safely? | Decode/length check and constant-time comparison |
| Does key ID map to the right principal? | Active key, scope, tenant, expiry, and revocation checked |
| Do proxies modify requests? | Clear verification boundary and executed representation |
| Is authorization separated? | Valid MAC only authenticates key holder; policy checks resource/action |
| Is TLS still used? | HTTPS protects confidentiality and transport |
| Are rotation/revocation operational? | Time-bounded overlap, key versions, emergency revoke |
| Is auditing secret-free? | Reason codes, key ID, and correlation; no secrets/MACs/sensitive bodies logged |
| Are test vectors and negative tests present? | Client/server share canonicalization vectors, test replay and tampering |

### Self-check scenarios

**Scenario 1:** A request has a valid HMAC, but the timestamp is not part of the signed data. Can the timestamp be trusted to prevent replay?

**Answer:** No. An adversary can replace the timestamp while the MAC remains valid. Timestamp must be part of the canonical request.

**Scenario 2:** The server checks nonces using a separate read followed by a write. Could two concurrent duplicate requests both be accepted?

**Answer:** Yes. Check-and-consume must be atomic, such as a unique constraint or atomic operation in the replay store.

**Scenario 3:** A valid HMAC for a payment creation request is re-sent with a new nonce. Is the nonce enough to prevent duplicate payment?

**Answer:** No. Nonces prevent replaying the same signed request; an idempotency key and business state are needed to prevent executing one payment intent twice.

**Scenario 4:** A browser app shares a single HMAC secret embedded in JavaScript. Can requests be considered securely authenticated?

**Answer:** No. Secrets can be extracted from widely distributed clients. Use public-client-appropriate mechanisms such as OAuth/PKCE, passkeys, or securely managed asymmetric signatures.

**Scenario 5:** The MAC is valid and the certificate/secret belongs to partner A. Should partner A be allowed to call every endpoint?

**Answer:** No. Key identity only identifies the partner; authorization still enforces scope, resource, action, tenant, and business rules.

## 18. Takeaway

**Request signatures** use HMAC to bind an HTTP request to a client's secret and protect the integrity of signed components. A trustworthy design requires consistent canonical requests, exact-byte body digests, signed timestamps and nonces, an atomic replay store, constant-time comparison, and lifecycle-managed keys.

HMAC does not encrypt requests, does not prevent replay on its own, and does not grant permissions. Always use TLS, map key IDs to principals after MAC validation, enforce authorization separately, and keep secrets out of public clients. When deploying across proxies or partners, prefer message signature standards with clear test vectors; if using a custom profile, version it and test all canonicalization edge cases before production.
