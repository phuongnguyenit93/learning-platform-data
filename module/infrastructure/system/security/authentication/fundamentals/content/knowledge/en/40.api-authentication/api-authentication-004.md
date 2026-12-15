# Request signing — Signing requests to authenticate the sender and protect API integrity

> **Chapter:** API Authentication  
> **Topic:** Request signing  
> **Scope:** Lesson in the SECURITY_AUTHENTICATION_FUNDAMENTALS module covering identity verification principles from credentials, passwords, MFA, passkeys, and certificates through tokens, sessions, identity federation, and account recovery. This lesson presents how to sign HTTP requests using HMAC or asymmetric signatures to verify the sender and detect tampering; it also explains canonicalization, body digests, timestamps, nonces, replay protection, key management, and the boundary between authentication and authorization.

## 1. What is request signing?

**Request signing** is a mechanism that uses cryptographic keys to generate proof bound to the contents of a request. The server verifies the signature to check that the request was created by a party controlling the corresponding key and that the signed components were not altered in transit.

For example, an order service needs to send an order status update command to a fulfillment API. The client signs the method, path, critical headers, body digest, and timestamp/nonce metadata. The server reconstructs the exact agreed representation and verifies the signature. If the body or path was altered after signing, the signature no longer matches.

Request signing is commonly used in:
- service-to-service or workload APIs;
- webhooks sent from providers to internal systems;
- financial APIs or systems requiring request integrity protection;
- devices or agents transmitting data to backends;
- integration protocols needing sender verification beyond TLS.

Signing a request does not encrypt its contents. Nor does it grant permission for every action. Even after a valid signature is verified, the server must still identify the principal, check key/client status, enforce authorization, verify tenant boundaries, and apply business rules.

### Learning objectives

After this lesson, learners will be able to:

1. Explain the goals and limitations of request signing.
2. Distinguish HMAC from asymmetric digital signatures.
3. Identify which HTTP components need to be signed.
4. Design a canonical request with a consistent byte representation.
5. Bind the body using a digest and protect critical headers.
6. Prevent replay using timestamps, nonces, and consumed-state storage.
7. Manage key IDs, secrets, public keys, rotation, and revocation.
8. Handle proxies, duplicate headers, URL normalization, and body transformations.
9. Distinguish request authentication from authorization, TLS, and OAuth.
10. Test request signing against tampering, replay, and canonicalization bugs.

## 2. What problems does request signing solve?

TLS protects the connection between two TLS endpoints, but a request may traverse multiple proxies, gateways, queues, or intermediaries. Some APIs need cryptographic proof attached directly to the request to:
- verify the client controls a registered key;
- detect modifications to method, URI, headers, or body;
- identify which key/client a request belongs to;
- detect replayed older requests;
- verify webhooks without relying on source IP addresses;
- protect messages transported through intermediate infrastructure per protocol.

For instance, a webhook provider sends an event to a merchant. The merchant should not trust the request merely because it arrived from a known IP or carries a header named `X-Provider`. The provider can sign the body and timestamp with a shared secret. The merchant verifies the signature over the raw body according to the provider's published specification.

Request signing is particularly useful when client and server need application-layer integrity verification. However, it protects only the components actually included in the signature input. If a client signs the body without signing path or method, an attacker could attempt to replay the signed request against a different endpoint unless additional server checks exist.

## 3. Authentication, integrity, and authorization

Three goals must remain distinct:

| Goal | Question | Mechanism |
| --- | --- | --- |
| **Authentication** | Who sent the request or controls the key? | Valid HMAC or digital signature bound to a registered key |
| **Integrity** | Was the signed content modified? | Verifying MAC/signature over the canonical request |
| **Authorization** | Is the principal permitted to perform the action on this resource? | Scope, role, policy, tenant, and business rules |

A valid signature does not mean the request is permitted. A client may hold a valid key authorized only to read inventory; a signed request to delete inventory must still be rejected by authorization.

Similarly, a signature does not prove the request is valid under business logic. The server must still validate amounts, order states, ownership, and domain constraints.

## 4. HMAC and asymmetric signatures

Two main families of mechanisms exist.

| Mechanism | Signing key | Verification key | Characteristics |
| --- | --- | --- | --- |
| **HMAC** | Shared secret | Same shared secret | Both parties can both create and verify MACs |
| **Digital signature** | Private key | Public key | Only the private-key holder signs; multiple verifiers can verify using the public key |

### HMAC

HMAC combines a secret key with a hash function to produce a message authentication code. Example:

~~~text
signature = HMAC-SHA-256(secretKey, canonicalRequest)
~~~

The server recomputes the HMAC using the same secret and compares it via an appropriate constant-time comparison. Never use a raw hash such as `SHA-256(secret || message)` in place of HMAC; HMAC is specifically constructed for message authentication.

Strengths:
- fast and straightforward to implement;
- fits two systems with a secure secret distribution channel;
- avoids per-client PKI or certificates.

Limitations:
- both signer and verifier hold the secret capable of producing signatures;
- if multiple services share a secret, you cannot distinguish which service produced a MAC;
- secret leakage allows request forgery until the key is revoked/rotated.

### Asymmetric signatures

The client signs with a private key; the server verifies with a public key. For example, Ed25519 or another signature algorithm approved by the system and standards may be used.

Strengths:
- verifiers do not need to hold private signing keys;
- public keys can be distributed to multiple resource servers;
- cleanly separates issuing/signing and verifying roles.

Limitations:
- requires managing private keys, public keys, algorithms, and key rotation;
- computational cost and signature size may be higher than HMAC;
- a valid signature still does not prove the private key has not been misused by malware inside the workload.

Choose algorithms according to supported profiles and vetted libraries. Never allow the client to arbitrarily select the algorithm per request.

## 5. Choosing a key model based on trust boundaries

HMAC fits when both parties can protect a shared secret and mutual signing capability is acceptable. Asymmetric signatures fit when multiple servers must verify requests without having the ability to forge signatures.

Examples:

| Model | Recommendation |
| --- | --- |
| Single client calling an internal API | HMAC with a per-client secret, if secret storage is protected |
| Multiple API gateways verifying the same signer | Asymmetric signatures can reduce private key distribution |
| Webhook provider delivering events | Follow provider's official signing mechanism; typically HMAC or public-key signature |
| Multiple independent tenants/clients | Dedicated key per client/tenant, explicitly mapped in a registry |
| Cloud workloads | Consider workload identity and short-lived keys instead of static secrets |

Never share a single HMAC secret across all clients. If a shared key is used, compromising one client enables signing requests as another client unless the server enforces separate bindings.

## 6. Defining signature inputs

A signature protects only the elements included in the signed data. A request signing contract must explicitly define:
- HTTP method;
- authority/host;
- path and query;
- body digest;
- security- or business-relevant headers;
- creation timestamp and expiration time;
- nonce or request identifier;
- key identifier;
- configured algorithm/profile.

You do not need to sign every header. Select the components that affect how the server routes, interprets, or executes the request. Critical components such as method, target URI, and body normally must be bound.

For instance, if the signature covers only the body, an attacker can try sending that body to another endpoint. If only the path is signed without the query, filter, tenant, or transaction parameters can be altered. If `Content-Type` is unsigned, the same bytes may be interpreted differently by middleware.

## 7. Canonical request: a single representation to sign

A **canonical request** is the normalized representation of request components that both client and server use to generate and verify signatures. Both sides must produce the exact same byte sequence for any valid request.

Conceptual structure example:

~~~text
HTTP-METHOD
CANONICAL-AUTHORITY
CANONICAL-PATH
CANONICAL-QUERY
CONTENT-DIGEST
CONTENT-TYPE
SIGNED-HEADERS
CREATED
EXPIRES
NONCE
KEY-ID
~~~

A canonicalization contract must specify:
- character encoding, typically UTF-8 for text fields;
- method casing;
- authority/port parsing and normalization;
- how percent-encoding in paths is handled;
- whether query parameters are sorted or order-preserved;
- whether duplicate parameters/headers are rejected or merged by explicit rule;
- how whitespace is normalized;
- whether header names are lowercased;
- which bytes the body digest is computed over;
- newlines and delimiters;
- how empty values and missing fields are represented.

Never invent custom canonicalization rules ad hoc. If client and server process URIs differently, identical requests can produce different canonical strings, or attackers can exploit parser discrepancies.

## 8. Method, authority, path, and query

### Method

The HTTP method must be signed because GET, POST, PUT, PATCH, and DELETE carry different semantics. Do not let proxies or middleware alter the method after signature verification without preserving the binding.

### Authority/Host

Signing the authority binds the request to the intended host/resource server. You must define whether authority comes from the request line, HTTP/2 `:authority`, the `Host` header, or an external host configured behind proxies. Clients must not be allowed to self-assert a value that the server trusts unchecked.

### Path and query

Paths and queries can be transformed by:
- percent-encoding;
- repeated slashes;
- dot segments;
- Unicode;
- duplicate query parameters;
- parameter ordering;
- `+` vs. `%20`;
- proxy rewrites;
- trailing slashes.

The contract must pick a single representation. A safe approach is to use a standardized URL parser and canonicalization rules, reject ambiguous forms, and verify against the same representation that the router actually executes.

## 9. Signing the body with a content digest

The body may carry decisive data such as monetary amounts, recipients, order states, or webhook payloads. If the body is unbound, an attacker can alter payload data after the client signs the headers.

A common approach computes a digest over the raw body bytes:

~~~text
contentDigest = SHA-256(rawBodyBytes)
~~~

The digest is included in the canonical request or signed as a separate component. The server recomputes the digest from the received body and compares.

You must specify:
- whether the digest is computed before or after content decoding;
- whether compressed bytes or the decoded representation is signed;
- charset and serialization;
- how streaming/chunked requests are handled;
- how an empty body is represented;
- size limits and handling of oversized requests.

If a proxy decompresses or transforms the body before the verifier runs, the digest will fail to match. Place verification at the appropriate boundary or design the contract so both parties operate on identical bytes.

## 10. Signing critical headers

Certain headers influence how a request is processed:
- `Content-Type`;
- `Content-Digest`;
- `Idempotency-Key`;
- `X-Tenant-ID` if used in routing and authorization;
- version headers or transaction identifiers;
- security-significant application headers.

Do not sign a header merely because it is present. Choose components per threat model and ensure the server uses the exact signed values during execution.

If tenant is taken from a header, that header must be signed and still checked against membership/resource ownership. A signature proves only that the client sent that value; it does not prove the client is authorized to access that tenant.

### Duplicate headers

HTTP servers and proxies handle duplicate headers in varying ways. If the signer signs one value while the gateway merges them or the backend selects another, signature verification and business logic see different inputs.

For sensitive headers:
- reject duplicates if the contract does not define handling rules;
- normalize once at ingress;
- feed the same representation to both verifier and application;
- test across the full proxy chain.

## 11. Timestamps and request age limits

Timestamps limit how long a signature may be replayed. The client signs the creation time; the server checks that the request falls within the permitted time window.

Examples:
- `created`: time when the request was generated;
- `expires`: time when the request signature expires;
- `max age`: server-configured maximum lifetime.

The server must:
- use a synchronized clock with bounded clock skew;
- reject overly old timestamps;
- reject expired timestamps;
- cap maximum lifetime;
- ignore client-supplied times outside policy bounds;
- log clock drift for operations.

Timestamps alone do not prevent replay. An attacker can replay the same request multiple times within the valid timestamp window. You still need nonces or duplicate-execution defenses.

## 12. Nonces and replay protection

A **replay attack** occurs when an attacker re-sends an already validly signed request. Because the content is unchanged, the signature remains mathematically valid; therefore, the verifier must track whether the request was already accepted.

A nonce is a unique value per request or signing attempt. The client generates a sufficiently random nonce or unique request identifier per protocol and includes it in the signature input.

The server:
1. verifies the signature;
2. checks timestamp/expiry;
3. checks that the nonce has not been used;
4. records the nonce via an atomic operation;
5. continues processing only if the nonce was consumed successfully.

The nonce store needs a TTL covering the request acceptance window. In multi-instance systems, the store must be shared or use distributed replay protection. If each instance maintains only a local cache, an attacker can replay the same request to two different instances.

Do not persist nonces before verifying the signature if doing so allows attackers to flood the cache or pre-claim valid nonces with forged requests. However, the consume step must be atomic so two concurrent requests cannot both succeed.

## 13. Nonce, idempotency key, and request ID are different

| Value | Purpose | Behavior on retry |
| --- | --- | --- |
| **Nonce** | Prevents replay of the same signed request | Previously used nonce is rejected |
| **Idempotency key** | Identifies the same business operation on client retry | May return the stored result |
| **Request ID** | Correlation/tracing for a single transmission | Used for logging; does not prevent replay |
| **Transaction ID** | Identifies a business entity | May be long-lived with multiple valid requests |

A valid retry may require a fresh nonce while keeping the same idempotency key. The server accepts the new nonce, verifies the signature, and then uses the idempotency key to return the stored business result instead of executing side effects a second time.

Do not substitute an idempotency key for a nonce if the protocol requires each request signature to be accepted only once. Nor should a timestamp be used as a request ID.

## 14. HMAC request signing flow

Conceptual HMAC flow:

~~~mermaid
sequenceDiagram
    participant C as API Client
    participant S as API Server
    participant K as Key Registry
    participant N as Nonce Store
    C->>C: Build canonical request
    C->>C: HMAC-SHA-256(secret, canonical request)
    C->>S: HTTP request + keyId + timestamp + nonce + signature
    S->>K: Resolve active key by keyId
    K-->>S: Client identity + secret reference + policy
    S->>S: Rebuild canonical request and body digest
    S->>S: Verify HMAC using constant-time comparison
    S->>S: Check timestamp and expiry
    S->>N: Atomically consume nonce
    N-->>S: First use
    S->>S: Authorize principal, action, resource and tenant
    S-->>C: API response
~~~

Client and server must share the exact canonicalization contract, key version, hash algorithm, and encoding. The server must retrieve keys from its registry by key ID; never let the client send an arbitrary secret or public key and have the verifier trust it.

## 15. Illustrative signing headers

A custom protocol might carry signing metadata as follows:

~~~http
POST /v1/orders/ord-42/confirm?source=mobile HTTP/1.1
Host: api.example.internal
Content-Type: application/json
Content-Digest: sha-256=:<base64-digest>:
X-Key-Id: order-service-prod-v3
X-Created: 1795340400
X-Expires: 1795340460
X-Nonce: 8f1a2c...unique...
X-Signature: <base64url-signature>

{"orderId":"ord-42","decision":"confirm"}
~~~

This illustrates a custom protocol structure, not a mandatory standard syntax. The contract must specify precisely:
- which fields are signed;
- how `Content-Digest` is computed;
- canonical request bytes;
- algorithm and key ID;
- timestamp window;
- nonce store and replay behavior;
- response/error semantics;
- key rotation and revocation.

Simply adding an `X-Signature` header does not make a request secure. Without a complete specification shared by verifier and client, implementations will diverge.

## 16. HTTP Message Signatures and protocol standardization

When interoperable HTTP signing is needed, consider using **HTTP Message Signatures (RFC 9421)** with a suitable library. This standard defines how to select and represent signed message components alongside signature parameters such as key identifier, creation/expiry times, and nonce.

Body digests can be represented using the corresponding digest specification; verify your deployed profile and processing order. Never assume signing a handful of headers automatically protects the body.

Benefits of a standard:
- reduces canonicalization discrepancies between client and server;
- provides an explicit component/parameter model;
- improves interoperability across implementations;
- establishes a solid baseline for review and testing.

Even when adopting a standard, implementations must select the right components, manage keys, prevent replay, and enforce identity verification and authorization. Signature standardization does not replace threat modeling.

## 17. Secure HMAC verification

When the server verifies an HMAC:
- resolve the key ID from a trusted registry;
- verify the key is active, matches the client, and matches the environment;
- construct the canonical request from the actual received request;
- recompute the body digest;
- compute the HMAC using the configured algorithm;
- compare using constant-time comparison;
- verify timestamp, expiry, and nonce;
- only then bind the request to the principal and execute authorization.

Never use standard string equality if it can leak timing information about the MAC. Use constant-time comparison primitives from your cryptography library.

Never accept a request-declared algorithm without checking an allowlist. Key ID is merely a selector, not authentication proof; the server must map it to a registered key and policy.

## 18. Asymmetric signatures and public-key verification

For digital signatures:
- client constructs the canonical request;
- signs using its private key;
- sends key ID and signature;
- server fetches the public key from a trusted registry/JWKS/PKI;
- verifies the signature and request constraints.

Public keys need not be confidential, yet their source and mapping must be trusted. Never download public keys from URLs supplied by the request. During key rotation, the server can accept the old public key across a brief overlap window to avoid disrupting valid requests, then retire it on schedule.

Asymmetric signatures prevent verifiers from forging client signatures. However, if a server modifies the request prior to verification or the application acts on different values than those signed, integrity is still broken at the processing layer.

## 19. Key ID, key registry, and key lifecycle

A key ID is a public identifier used to locate a key record. It is not a secret.

A key registry should store:
- key ID and client/principal;
- key type (HMAC, public key, certificate);
- permitted algorithms;
- environment, tenant, and associated audience/scopes;
- creation, activation, expiration, and revocation timestamps;
- status (active/disabled/compromised);
- owner and contact;
- version and rotation metadata.

Key lifecycle:
1. generate key via CSPRNG or key management system;
2. register public key or distribute secret via a secure channel;
3. verify client possession at enrollment if required;
4. activate after approval;
5. monitor usage and expiration;
6. rotate on schedule or upon signs of compromise;
7. revoke old keys;
8. retain audit metadata per retention policy without logging plaintext secrets.

Each client should have its own key. Never reuse one key across tenants, services, or environments with distinct trust boundaries.

## 20. Secret storage and private-key protection

For HMAC:
- store secrets in a secret manager, HSM, or appropriate secret system;
- grant read access only to workloads that require it;
- never bake secrets into images, source code, CI logs, or public configs;
- never pass secrets in query strings;
- limit memory lifetime and access;
- maintain planned rotation and revocation.

For private keys:
- prefer HSM, KMS, or access-controlled key stores;
- use non-exportable keys where possible;
- separate signing permissions from key administration permissions;
- audit signing operations;
- protect backups and recovery procedures;
- rotate if key exposure is suspected.

If an attacker compromises a process authorized to call the HSM/KMS, they can request signatures even if the private key is non-exportable. Non-exportable keys mitigate certain risks but do not replace workload security.

## 21. Rotation, overlap, and revocation

Key rotation must avoid both service disruption and overly long old-key acceptance windows.

Procedure:
1. create a new key version;
2. register the new key with the verifier;
3. distribute/enable the new key on the signer;
4. confirm new requests succeed using the new key;
5. monitor whether any traffic still uses the old key;
6. stop the signer from using the old key;
7. revoke the old key after the overlap window;
8. account for caches and replicas;
9. audit the outcome.

If a key is compromised, do not necessarily wait out the overlap window. Execute emergency revocation, reject new requests using that key, identify requests signed during the exposure window, and rotate dependent credentials.

Servers must check key status against an authoritative source or a cache with tight freshness bounds. If a key is revoked while another instance holds a long-lived active cache, an attacker can still sign requests against that instance.

## 22. Proxies, gateways, and canonicalization boundaries

Requests frequently pass through CDNs, load balancers, API gateways, service meshes, or reverse proxies. Intermediaries may:
- rewrite paths;
- alter Host/authority;
- add or merge headers;
- decompress bodies;
- normalize queries;
- translate HTTP/2 to HTTP/1.1;
- strip unrecognized headers.

You must decide where to verify:
- **At the edge:** the verifier sees the request closest to what the client sent, but you must trust ingress and propagate verified identity downstream.
- **At the application:** the app inspects exact business inputs, but must account for how proxies transformed the request.
- **At both:** the edge verifies the signature; the app receives a protected internal assertion and still enforces authorization.

Never let a gateway verify a canonical request under one representation while the backend executes another. That is a root cause of signature bypass and request smuggling/canonicalization mismatches.

### Forwarded headers

Trust `Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto`, or client certificate metadata only from explicitly trusted proxies. The proxy must strip client-sent values before injecting its own. Otherwise, an attacker can manipulate the authority or external URI that the server incorporates into the canonical request.

## 23. Replay, duplicate delivery, and business processing

A valid signature can be replayed if an attacker captures the request before expiration. Beyond timestamps/nonces, operations with side effects require idempotency and state transition checks.

Example:
- nonce N1 is used on the first transmission;
- the server verifies and consumes N1;
- the response is lost;
- the client retries the same business operation with a new nonce N2 and the same idempotency key K;
- the server verifies N2 and returns the stored outcome for K without charging twice.

For read-only requests without side effects, replay can still leak data or exhaust resources; timestamps/nonces and authorization remain necessary.

Nonce consumption and idempotency records must be atomic or backed by reconciliation workflows. If two instances receive the same nonce simultaneously, only one may accept it. If idempotency keys span multiple endpoints or principals, scope the key by principal, operation, and resource.

## 24. Request signing does not replace TLS, OAuth, or mTLS

| Mechanism | Primary protection | Limitations |
| --- | --- | --- |
| TLS | Connection confidentiality and integrity; server authentication | Does not bind application requests to a client key across all hops |
| mTLS | Peer authentication via certificate in TLS | Does not describe action/resource permissions |
| OAuth access token | Permissions granted by AS to client/user and resource | Bearer tokens can be replayed if stolen |
| HMAC request signing | Verifies holder of shared secret and integrity of signed components | Verifier can also sign; does not encrypt; requires replay protection |
| Asymmetric request signature | Verifies signer via public key and integrity of signed components | Requires private key management, freshness, and authorization |

They can be combined:
- TLS to protect the transport channel;
- OAuth to convey scopes/audiences;
- request signing to bind request contents;
- mTLS to authenticate workload peers;
- resource-server authorization to check actions/resources.

Avoid stacking mechanisms without clear responsibilities. Each layer needs a defined threat model and failure behavior.

## 25. Webhook signing

Webhooks are a widespread request-signing use case. The provider sends HTTP requests to a subscriber endpoint when events occur.

Subscribers should:
- capture the exact raw body bytes as signed by the provider;
- verify the signature per the provider's documentation;
- verify timestamps and replay windows where supported by the provider;
- track processed event IDs to prevent duplicate handling;
- verify event type and account/tenant bindings;
- process events asynchronously after verification;
- never trust payloads solely because TLS succeeded or the source IP matched.

Never parse JSON and re-serialize it before verifying if the provider signs raw body bytes. Whitespace, field order, and encoding can change even when JSON semantics remain identical.

Webhook deliveries often retry. A legitimate event may arrive multiple times; subscribers need idempotent processing. Replay protection at the signature layer and business-level deduplication are distinct concerns.

## 26. Pseudocode for creating and verifying HMAC signatures

Client pseudocode:

~~~java
SignedRequest sign(
        HttpMethod method,
        CanonicalTarget target,
        byte[] rawBody,
        SigningKey key,
        Instant now,
        String nonce) {

    byte[] bodyDigest = sha256(rawBody);

    CanonicalRequest canonical = canonicalizer.build(
        method,
        target,
        bodyDigest,
        now,
        now.plusSeconds(60),
        nonce,
        key.keyId());

    byte[] mac = hmacSha256(key.secret(), canonical.bytes());

    return SignedRequest.withHeaders(
        method, target, rawBody,
        key.keyId(), now, now.plusSeconds(60),
        nonce, base64Url(mac));
}
~~~

Server pseudocode:

~~~java
VerifiedRequest verify(HttpRequest request) {
    KeyRecord key = keyRegistry.requireActive(request.keyId());

    require(key.allowedAlgorithm() == HMAC_SHA_256);
    require(clockPolicy.isWithinWindow(
        request.createdAt(), request.expiresAt()));

    byte[] rawBody = request.rawBodyBytes();
    byte[] bodyDigest = sha256(rawBody);

    CanonicalRequest canonical = canonicalizer.buildFromReceived(
        request, bodyDigest, key.keyId());

    byte[] expected = hmacSha256(key.secret(), canonical.bytes());
    byte[] supplied = base64UrlDecode(request.signature());

    require(constantTimeEquals(expected, supplied));
    nonceStore.consumeAtomically(
        key.keyId(), request.nonce(), request.expiresAt());

    return VerifiedRequest.forPrincipal(
        key.clientIdentity(), request);
}
~~~

This is conceptual pseudocode, not a production library. Verification order, exception handling, body streaming, nonce atomicity, algorithm/key binding, and authorization must be designed per protocol. After verification, the server must still verify resource/action permissions.

## 27. Common implementation mistakes

| Mistake | Consequence | Control |
| --- | --- | --- |
| Signing body only | Request can be redirected to another method/path | Sign method, target, and body digest |
| Omitting query from signature | Tenant/filter/transaction parameters modified | Canonicalize and sign query per contract |
| Omitting Content-Type | Same body interpreted differently | Sign Content-Type when it affects semantics |
| Divergent canonicalization | Client signs one representation, server verifies another | Shared specification and test vectors |
| Hashing re-serialized JSON | Digest breaks due to whitespace/order/encoding | Sign raw bytes or specified canonical payload |
| Timestamp without nonce | Request can be replayed inside timestamp window | Nonce store or replay-resistant protocol |
| Per-instance local nonce cache | Replays to another instance succeed | Shared atomic nonce store |
| Non-constant-time MAC comparison | Can leak MAC information via timing | Constant-time comparison |
| Client chooses algorithm | Algorithm confusion/downgrade | Algorithm allowlist bound to key record |
| Shared key across clients | Compromise spreads across identities | Separate keys per client/tenant |
| Treating Key ID as secret | Flawed design and unnecessary metadata leakage | Key ID is only a selector; protect secrets/keys |
| Proxy rewrites after verify | Backend executes a different request than signed | Verify at proper boundary or preserve signed representation |
| Unhandled duplicate headers | Gateway and backend read different values | Reject ambiguity and test proxy chain |
| Ignoring key status | Revoked keys accepted by stale caches | Authoritative status/freshness SLA |
| Treating valid signature as authorization | Client can sign unauthorized actions | PDP/PEP checks scopes and resources |
| Missing idempotency | Retries cause duplicate side effects | Idempotency key and durable result storage |

## 28. Logging, monitoring, and incident response

What to log:
- key ID and client identity reference;
- algorithm/profile;
- signature verification outcome;
- timestamp age and clock skew;
- replay/nonce rejections;
- body digest mismatches;
- canonicalization failure reasons;
- request/correlation ID;
- resource/action/tenant and authorization result;
- key rotation/revocation events.

Never log:
- HMAC secrets;
- private keys;
- raw bearer tokens;
- raw signed requests containing sensitive data;
- secrets inside headers/bodies;
- full signatures unnecessarily where they create correlation risk.

Metrics:
- valid/invalid signatures;
- unknown/revoked keys;
- expired/future timestamps;
- nonce replays;
- body digest mismatches;
- per-client request rates;
- key rotation lag;
- verification latency;
- authorization denials following valid signatures.

When key compromise is suspected:
1. disable/revoke the key;
2. ensure verifiers do not cache the old key beyond SLA;
3. issue a new key over a secure channel;
4. identify requests signed during the compromise window;
5. inspect actions/resources and side effects;
6. revoke related sessions/tokens if any;
7. notify owners and preserve evidence;
8. audit secret managers, CI/CD, logs, and workload runtimes.

Never rotate a key without investigating the scope of access performed with the old key.

## 29. Testing request signing

| Test case | Expected result |
| --- | --- |
| Request with valid method/path/body/key | Valid signature; proceed to authorization. |
| Method altered after signing | Rejected. |
| Path altered | Rejected. |
| Query parameter altered | Rejected when query is in signature input. |
| Authority/host altered | Rejected per contract. |
| Single byte modified in body | Digest/signature mismatch. |
| Content-Type altered | Rejected if header is signed. |
| Tenant or idempotency header altered | Rejected if component is signed. |
| Tampered signature | Rejected. |
| Nonexistent Key ID | Rejected. |
| Revoked key | Rejected across all instances within SLA. |
| Algorithm outside allowlist | Rejected. |
| Timestamp too old | Rejected. |
| Timestamp in future beyond skew | Rejected. |
| Expired signature or excessive lifetime | Rejected. |
| Already-used nonce | Replay rejected. |
| Two requests with same nonce sent to two instances | Only one request accepted. |
| Business retry with new nonce and old idempotency key | Returns stored result; no duplicate side effects. |
| Raw body differs by whitespace | Handled per defined raw-bytes/canonical-payload contract. |
| Duplicate security header | Rejected if disallowed by protocol. |
| Proxy rewrites path/host | Does not cause verifier and backend to see different requests. |
| HTTP/2 translated to HTTP/1.1 | Canonicalization stays consistent per contract. |
| Compressed body | Digest computed on the specified representation. |
| HMAC comparison | Uses constant-time primitive. |
| Client holds valid key but lacks scope | Signature passes, authorization denies. |
| Valid token with invalid request signature | Rejected when endpoint requires both. |
| Duplicate webhook delivery | Signature valid, business processing idempotent. |
| Log review | No secrets, private keys, tokens, or unnecessary sensitive data. |

## 30. Case study exercise

A partner sends a `POST` request to confirm a payment. The client computes an HMAC over the JSON body without signing the method, path, query, or timestamp. The API gateway verifies the HMAC and forwards the request to the backend. A middleware component may rewrite the path based on an `X-Original-URL` header. Nonces are not stored; on request timeouts, the client resends the exact same request. The HMAC secret is shared between staging and production.

**Analysis questions:**

1. Which components can be modified while the signature remains valid?
2. Why is signing the body alone insufficient to bind a request?
3. Which components should be included in the canonical request?
4. How do timestamps and nonces prevent replay?
5. How can valid retries be handled without charging twice?
6. Why is sharing secrets between staging and production dangerous?
7. How must gateway and backend align their request representations?
8. Does a valid signature mean the payment is authorized?
9. If the secret leaks, what must be revoked and investigated?

**Analysis guide:** Body-only HMAC does not bind method, target URI, authority, or influential headers. Sign method, authority, path/query, content digest, content type, timestamp, expiry, nonce, and critical business components. Nonces must be consumed atomically in a shared store. Retries use a fresh nonce with a stable idempotency key; the backend returns the stored outcome. Separate keys by environment and client. Gateway and backend must operate on the same canonical representation without post-verification rewrites altering the executed request. After signature verification, still check principal, tenant, scope, payment state, and business rules. Upon key compromise, revoke, rotate, audit requests/side effects, and retain logs.

## 31. Review checklist

- [ ] Request signing has a clear threat model and goal: authentication, integrity, or both.
- [ ] HMAC vs. asymmetric signatures chosen according to trust boundaries.
- [ ] Separate keys per client, tenant, and environment.
- [ ] Key ID is only a selector; key material is protected separately.
- [ ] Signature input includes method, authority/target, path/query, and appropriate body digest.
- [ ] Security/business-relevant headers are signed and consumed using the exact signed values.
- [ ] Canonicalization specification defines encoding, delimiters, ordering, and duplicate handling.
- [ ] Body digest is computed over the exact agreed byte representation.
- [ ] Timestamp, expiry, and maximum lifetime are enforced.
- [ ] Nonces are atomically consumed and shared across verifiers.
- [ ] Idempotency is separated from nonce/replay protection.
- [ ] HMAC uses standard HMAC construction, never ad-hoc secret-concatenated hashes.
- [ ] MAC comparisons use constant-time primitives.
- [ ] Algorithms are allowlisted and bound to key records.
- [ ] Key storage, rotation, overlap, and revocation procedures exist.
- [ ] Proxies/gateways introduce no discrepancy between the signed request and executed request.
- [ ] Duplicate headers, path/query normalization, and HTTP version translation are tested.
- [ ] TLS remains enforced to protect confidentiality and transport.
- [ ] Authorization verifies principal, scope, tenant, resource, and business rules after signature verification.
- [ ] Duplicate webhook deliveries are processed idempotently.
- [ ] Logs/metrics contain no secrets, private keys, or tokens.
- [ ] Tests cover tampered method/path/query/body/headers, replay, race conditions, key revocation, and proxy mismatches.

## 32. Key takeaways

**Request signing creates cryptographic proof bound to the signed HTTP components, enabling the server to verify the key-holding sender and detect request tampering.** HMAC uses a shared secret; asymmetric signatures use a private key for signing and a public key for verification. Secure design requires consistent canonical requests, body digests, key IDs and lifecycles, timestamps/expiries, replay-preventing nonces, constant-time verification, and consistent proxy handling.

A valid signature does not automatically encrypt requests, prevent replay without freshness/nonces, or authorize actions. After verifying a signature, the server must still enforce authorization across principal, tenant, resource, and business rules.

When reviewing, ask: **Which exact method, target, headers, and body did the client sign? Does the server reconstruct the identical byte representation? Can old requests be replayed? Which client owns the key and has it been revoked? Could a proxy alter the request after verification? Is a valid signature being mistaken for business authorization?**
