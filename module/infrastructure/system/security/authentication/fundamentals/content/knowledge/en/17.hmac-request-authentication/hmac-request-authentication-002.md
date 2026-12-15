# Shared secret — Shared secrets in HMAC request authentication

> **Chapter:** HMAC request authentication  
> **Topic:** Shared secret

A **shared secret** is a confidential value shared in advance between the party creating a request and the party verifying it. In **HMAC (Hash-based Message Authentication Code)** request authentication, both parties use the same secret key to generate or verify an authentication code for a message. If the signature is valid, the receiver has evidence that the request was created by a principal controlling the corresponding key and that the signed content was not altered in transit.

A shared secret is not a user password, an API key used purely as an identifier, or a secret string placed in source code and shipped to every client. It is a **cryptographic key with a lifecycle**: it must be generated with sufficient randomness, distributed over a trusted channel, stored with access controls, bound to the right client/scope, rotated, and revoked when needed. If multiple clients share one secret, the receiver has difficulty distinguishing which client created a request, and one compromised client can affect all of them.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module and focuses on how to manage shared secrets for secure request authentication. Learners need to distinguish message integrity/authentication from encryption, authorization, replay protection, and session management; and understand trust boundaries among the client, gateway, API, and key management system.

## 1. Learning outcomes

After this lesson, learners can:

1. Explain shared secrets and how HMAC uses a symmetric key to authenticate messages.
2. Distinguish secrets, key IDs, API keys, passwords, plain hashes, and HMAC.
3. Design secret generation, distribution, storage, scoping, rotation, and revocation.
4. Describe what request data must be signed and how to construct a stable canonical representation.
5. Prevent content tampering, replay, client impersonation, secret leakage, and proxy misconfigurations.
6. Design HMAC verification with constant-time comparison, nonces, timestamps, and concurrent request handling.
7. Build a test plan and threat model for service-to-service integrations using HMAC.

## 2. What are shared secrets and HMAC?

HMAC is a mechanism for creating a message authentication code based on a cryptographic hash function and a secret key. With HMAC-SHA-256, both sides use the same secret key and the same message to compute the authentication tag. The receiver recomputes the tag and compares it with the tag sent with the request.

Conceptually:

~~~text
message = canonical_request(request)
tag = HMAC-SHA-256(shared_secret, message)

Client sends:
  key_id
  timestamp
  nonce
  signature = tag

Server:
  look up secret by key_id
  canonicalize the request itself
  compute HMAC with the corresponding secret
  securely compare against the received signature
~~~

HMAC is not simply SHA-256 of the secret concatenated with the content. Do not invent formulas like hash(secret + message) or hash(message + secret); use your platform's standard HMAC library.

### 2.1. What does HMAC provide?

When implemented properly, HMAC can provide:

- **Message integrity:** detects modifications to signed content;
- **Message authentication:** confirms the creator of the tag had the ability to use the corresponding secret key;
- **Keyed verification:** anyone without the secret cannot easily forge a valid tag for a new request.

HMAC does not automatically provide:

- **Confidentiality:** request content is not encrypted by HMAC; TLS is still required;
- **Authorization:** a valid signature does not mean the client is permitted to call every API;
- **Replay protection:** a valid signature can be resent if the protocol does not bind time/nonces and store anti-replay state;
- **Non-repudiation:** because multiple parties hold the same key, the verifier is also capable of generating the signature; HMAC does not prove a specific party signed in the sense of asymmetric digital signatures.

### 2.2. How do shared secrets differ from other credentials?

| Component | Characteristics | Is it an HMAC shared secret? |
| --- | --- | --- |
| **Password** | User-memorized secret, usually low entropy, verified via password hashing | No |
| **Bearer API key** | String that anyone possessing it can use for access within granted scope | Not necessarily; may not sign request content |
| **HMAC key** | Random key used by two parties to generate/verify MACs | Yes |
| **Public key** | Publicly shared key used to verify asymmetric signatures | No |
| **Private key** | Private key belonging exclusively to one principal for signing | Not a shared secret; verifier uses public key |
| **Plain hash** | Digest of content without a secret key | No |
| **Session token** | Value representing a session, typically acting as a bearer credential | No, unless defined otherwise by a specific protocol |

An API key may serve as a **key ID** to look up a secret, but the API key itself should not be assumed to be the HMAC key. Public identifiers should be separated from secret signing keys.

## 3. How does HMAC request authentication work?

Client and server must agree on a protocol: which requests are signed, how requests are represented, algorithm, key ID, timestamp, nonce, signature format, and replay policy. Both parties must compute HMAC over the **exact same byte string**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant K as Secret store / KMS
    participant S as API server
    participant R as Replay store
    C->>K: Retrieve or use secret provisioned for client
    K-->>C: Secret within protected scope
    C->>C: Canonicalize request
    C->>C: Compute HMAC(secret, canonical request)
    C->>S: Request + key_id + timestamp + nonce + signature
    S->>K: Look up secret by key_id
    K-->>S: Verification secret/handle
    S->>S: Canonicalize with exact same rules, compute HMAC
    S->>S: Compare tags in constant-time
    S->>R: Check and consume nonce atomically
    R-->>S: Fresh and valid nonce
    S->>S: Authenticate principal and check authorization
    S-->>C: Response
~~~

The diagram illustrates logical responsibilities; in practice client and server may use KMS/HSM, a secret manager, or runtime crypto libraries. It is not always necessary to export the secret out of KMS if the service supports HMAC operations directly.

### 3.1. Server-side verification sequence

1. Validate request structure, method, size limits, and required headers.
2. Read the key ID from the specified field; identify the client/principal and secret status.
3. Check that the timestamp falls within the acceptance window.
4. Construct the canonical request from the data the server actually received.
5. Compute HMAC with the corresponding secret.
6. Compare the signature in constant time, avoiding ordinary string comparisons that may leak timing.
7. Only after the signature is valid, check the nonce and consume it once atomically.
8. Map the key ID to a principal and apply authorization by action/resource/tenant.
9. Write a secret-redacted audit event and execute the request.

The checking order can be optimized for load and DoS risk, but **never execute business logic before authenticating the request**. Never update nonce state or resources based on an unverified request.

## 4. Generating sufficiently strong shared secrets

Shared secrets must be generated using a **cryptographically secure random number generator (CSPRNG)**. Do not use service names, emails, timestamps, UUIDs of unclear entropy origin, human passwords, or self-invented strings as HMAC keys.

For HMAC-SHA-256, a 256-bit (32-byte) random key is a common practical choice. The HMAC algorithm allows keys of other lengths, but the key must have sufficiently high entropy and comply with policy. Do not hash a password yourself to turn it into an HMAC key; passwords can be guessed and require dedicated password KDF mechanisms.

### 4.1. Key generation principles

- Generate keys using the platform's CSPRNG API or KMS/HSM.
- Use high entropy; avoid predictable strings or patterns derived from organizational info.
- Store keys as raw bytes or an agreed canonical encoding; do not accidentally change encoding when computing HMAC.
- Create a dedicated secret per client/integration and environment whenever possible.
- Never reuse the same secret across multiple customers merely for configuration convenience.
- Never put secrets in logs, tickets, source control, onboarding docs, or broadly dumped environment variables.

Example representation of a random secret in Base64 or Base64url:

~~~text
key_id: client-school-a-v3
secret_encoding: base64url
secret: [random value provisioned via secure channel]
algorithm: HMAC-SHA-256
~~~

This is illustrative metadata, not a real secret. **Key IDs do not need to be secret**, though they should not contain sensitive info; secrets must be protected separately.

### 4.2. Key and tag lengths

HMAC-SHA-256 normally produces a 256-bit tag. Keeping the full tag is the simplest and safest option. If a protocol requires truncating tags, evaluate guessing probability, brute-force limits, and specify an appropriate minimum length; do not arbitrarily truncate to a few bytes to save header space. Do not use HMAC-MD5 or HMAC-SHA-1 for new designs when modern alternatives are available.

## 5. Distributing secrets between two parties

A key is only useful when both client and server receive the exact same value, yet distribution is precisely when secrets are most prone to exposure. Trusted provisioning channels, partner identity verification, and access controls over who can read the key are required.

### 5.1. Provisioning channels

Common options:

- Secret manager/KMS integrated with workload identity to grant read or signing access;
- Authenticated admin portal displaying the secret only once upon creation;
- Verified out-of-band exchange channel for B2B integrations;
- Credential issuance workflow with approval, audit logging, expiration, and receipt confirmation.

Never send secrets over plain email/chat, issue trackers, query strings, public QR codes, or shared documents. If transferring once to a partner, use an encrypted channel and verify the recipient through an independent channel. After exchange, restrict re-viewing the secret and record the issuance timestamp.

### 5.2. Environment separation

Development, staging, and production must have separate keys. Never use production keys in examples, test fixtures, CI logs, or local environments. When one environment is compromised, the blast radius must be contained within that environment.

### 5.3. Least-privilege access

A service should only read or use the secrets needed for its job. Separate permissions:

- Who can create secrets?
- Who can view a secret once?
- Which runtimes can use the secret to sign?
- Which servers can verify using the secret?
- Who can rotate/revoke?
- Who has permission to audit metadata?

Do not grant read access to the entire secret store to an application just because it needs one HMAC key. Scope permissions by secret ID, namespace, workload identity, and environment.

## 6. Storing and using secrets securely

Shared secrets are high-value authentication material. Storing them in databases, config files, or environment variables must be evaluated against the real threat model.

### 6.1. Secret managers and KMS/HSM

Prefer:

- Dedicated secret managers with access policies, auditing, and rotation;
- KMS/HSM capable of computing HMAC without exporting keys to the application;
- Workload identity so runtimes obtain scoped permission to use keys;
- Encrypting backups and restricting who can restore them;
- Separating non-secret metadata (key ID, status, expiry) from secret material.

If an application must load a secret into memory, minimize its lifetime and avoid unnecessary copies. Avoid putting secrets into command-line arguments, crash dumps, debug traces, or CI output.

### 6.2. Are environment variables always safe?

Environment variables are convenient for configuration, but can leak via process inspection, crash dumps, diagnostic endpoints, startup logs, or deployment systems. Do not treat environment variables as a secret manager. If used, restrict process read permissions, avoid printing configuration, and have a rotation plan. For sensitive systems, prefer KMS/secret managers and short-lived access.

### 6.3. Do not reuse one secret for all purposes

Do not share an HMAC key across:

- API request authentication;
- Signing tokens or cookies;
- Data encryption;
- Generating reset tokens;
- Signing webhooks for unrelated partners.

Each purpose should have its own key or a key derived via a standard mechanism with context separation, such as HKDF when architecture truly requires derivation. Never concatenate a purpose name to a secret and hash it ad hoc to make keys.

## 7. Each client should have its own secret

If multiple clients share one shared secret, every party holding the key can produce valid HMACs for one another's requests. The server cannot reliably identify the specific source, and revoking one client may force key changes for all.

~~~mermaid
flowchart TD
    A["API verifier"] --> K[("Key registry / KMS")]
    K --> S1["Dedicated secret: client A"]
    K --> S2["Dedicated secret: client B"]
    K --> S3["Dedicated secret: client C"]
    S1 --> P1["Principal A"]
    S2 --> P2["Principal B"]
    S3 --> P3["Principal C"]
~~~

### 7.1. Benefits of per-client keys

- Identify the principal via key ID;
- Revoke one client without disrupting other clients;
- Limit blast radius when one secret is exposed;
- Enforce permissions, quotas, rate limits, and auditing per client;
- Rotate keys independently based on schedule and risk.

### 7.2. Key ID is not a secret

Requests typically carry a key ID so the server knows which key to look up. The key ID is only a **selector**, not authentication proof. An attacker may know the key ID; the server must still verify the HMAC with the secret and check key status.

Do not allow clients to arbitrarily select a tenant or principal from the key ID without server-side mapping. The key registry must bind the key ID to principal, tenant, scope, status, and allowed algorithms.

## 8. Signing requests: why canonicalization matters

HMAC authenticates an **exact byte string**. Yet an HTTP request has many components and can be represented differently while carrying the same meaning. Client and server must define the exact same normalization (*canonicalization*) rules.

A canonical request may include:

1. HTTP method, formatted according to defined rules;
2. Authority/host or API audience;
3. Path normalized according to exact rules;
4. Query parameters in specified order/encoding;
5. Selected headers and normalized values;
6. Content digest of the body;
7. Timestamp;
8. Nonce or request ID;
9. Key ID/algorithm if the protocol requires them in the signing string.

Illustrative signing string example:

~~~text
POST
api.example.org
/v1/payments
amount=250000&currency=VND
content-type:application/json
content-digest:sha-256=:BASE64_DIGEST:
created:1790000000
nonce:random-unique-value
~~~

This is merely an illustrative format, not a complete HTTP signature standard. Client and server must follow an agreed specification; whenever possible, prefer evaluated standards rather than inventing an ambiguous canonical format.

### 8.1. Common canonicalization mistakes

- Client sorts query parameters while server preserves order, or vice versa;
- One side decodes percent-encoding before signing while the other signs the encoded string;
- Paths with repeated slashes, dot segments, or Unicode characters are normalized differently;
- Duplicate headers appear multiple times and both sides join values differently;
- Header whitespace, casing, or commas are handled inconsistently;
- A proxy alters host, path, content encoding, or query before the verifier checks it;
- The body is parsed and re-serialized, changing whitespace, field order, or number representation;
- One side signs an empty body while the other does not distinguish no body from a 0-byte body.

### 8.2. Sign raw body or digest?

The raw body can be placed directly into the canonical string, but large or streaming request bodies make this harder to process. A common approach is to compute a **digest** of the body and sign that digest. The server must recompute the digest from the received body and match it; never trust a client-supplied digest unless the digest itself is included in the HMAC string.

If the body is decompressed, transformed, or normalized by a proxy, both sides must agree on **which body** is signed: bytes received at the edge, bytes forwarded to the backend, or another representation. Never let HMAC verify one body while business logic processes a different body.

### 8.3. Host, path, and audience

Signing host/authority or audience helps prevent a request signed for one API from being redirected to another API. Signing method and path helps prevent switching GET to POST or routing a request to a more sensitive endpoint. If the system uses a reverse proxy, specify which values represent the original authority/path and which proxies are authorized to set them.

## 9. Replay protection using timestamps and nonces

A valid HMAC can be captured and resent. HMAC proves the request creator controlled the secret, but does not prove the request is being sent for the first time.

### 9.1. Timestamp

The client sends the request creation time. The server accepts requests only within a configured time window, accounting for clock skew. Timestamps limit how long an old signature can remain acceptable.

Timestamps alone are not sufficient to stop replay within the acceptance window. An attacker can resend the exact same request multiple times during that interval.

### 9.2. Nonce

A nonce is a random or unique value per request. The server stores/marks used nonces scoped to key/principal and time window; duplicate requests are rejected.

Requirements:

- Nonces are sufficiently unpredictable and never reused within the key scope;
- Nonces are included in the canonical request so the signature protects them;
- The server retains state for a TTL covering the timestamp window;
- Checking and consuming the nonce must be **atomic** so two concurrent requests cannot both be accepted;
- The nonce cache is distributed/consistent enough across all API instances receiving requests;
- Retry and timeout responses have clear semantics so clients do not inadvertently create duplicate transactions.

### 9.3. Idempotency key vs. nonce

Nonces prevent reusing the same signed request; **idempotency keys** help the application handle retries of the same business operation without executing it twice. The two concepts can coexist but do not replace each other.

For example, a client sends a payment creation command, the server processes it, but the response is lost. The client needs to retry safely using the idempotency key; if the protocol requires a single-use nonce, the retry may need a new request with a fresh nonce but the same idempotency key. The server must ensure it does not create a second payment.

## 10. Comparing HMAC securely

After computing the expected tag, the server must compare it with the received tag using a **constant-time comparison** function provided by a standard library, within valid length bounds. Never use ordinary string comparison that can exit early at the first differing byte.

Pseudocode:

~~~text
expected_tag = HMAC_SHA256(secret_for_key_id, canonical_request)

if not constant_time_equal(expected_tag, supplied_tag):
    reject_request()
~~~

Before comparing, check tag encoding and length per the protocol. Do not pad malformed tags to try to make them valid. Public error responses should be generic; internal logs may record secret-redacted reason categories.

### 10.1. Do not compare via plain hashes

HMAC already produces a keyed tag. There is no need to take SHA-256 of the tag or compare hashes of two strings with an unsuitable function. Use the HMAC API and constant-time compare API provided by the platform.

### 10.2. Check ordering and DoS prevention

The server can quickly check formatting, key ID, size, timestamp, and quotas before performing resource-intensive HMAC computations. However, do not reveal excessive key registry details via granular errors. Do not run business logic before verifying the signature and preventing replay. Rate limiting by key ID, source, and service-wide helps reduce junk requests.

## 11. Authorization after HMAC

A valid HMAC authenticates the request against a registered key. The server must map the key ID to a **principal**, then enforce permissions on action, resource, and tenant.

~~~text
verified_key:
  key_id = client-school-a-v3
  principal = integration_school_a
  tenant = school-a
  scopes = [attendance:write]

request:
  method = POST
  path = /v1/attendance
  resource_tenant = school-a
  action = attendance:write

decision:
  PERMIT only if signature, replay policy, account status,
  tenant binding, scope and resource policy all pass
~~~

A request validly signed with school A's secret must not be permitted to write school B's data if the principal lacks that permission. Never treat a role, tenant, or scope sent by the client in the body as authoritative. Permissions must come from server-side mapping/policy.

### 11.1. Separating authentication and authorization

| Check | Question |
| --- | --- |
| HMAC | Was the request created by a party controlling the matching secret and is the signed content intact? |
| Replay protection | Is this request fresh and not yet consumed? |
| Principal mapping | Which client/service does this secret belong to? |
| Authorization | Is the principal allowed to invoke this action on this resource/tenant? |
| Business validation | Is the data valid according to business rules? |

A request can pass HMAC yet fail authorization or validation. This is correct behavior, not an authentication bug.

## 12. TLS is still required

HMAC does not encrypt requests or responses. Network observers can read bodies, metadata, and tags if the connection is unprotected. TLS also authenticates the server, protects content, and reduces the risk of secrets/requests being harvested in transit.

Use HTTPS with proper certificate and hostname verification. Never disable TLS verification to work around environment issues. If TLS terminates at a gateway, protect the gateway-to-backend connection and specify precisely at which layer HMAC verifies request bytes.

### 12.1. HMAC does not conceal data

If the body contains personal info, grades, or payment details, HMAC only protects the integrity/authentication of signed parts; it does not keep content confidential. TLS, access control, encryption at rest, and data minimization remain necessary.

### 12.2. TLS and HMAC have different roles

- TLS protects the client-server channel and typically authenticates the server.
- HMAC can authenticate requests at the application layer, even across certain intermediaries if canonicalization and trust boundaries are designed properly.
- mTLS authenticates clients using certificates and proof of possession of a private key.
- OAuth access tokens convey delegated permissions within an appropriate audience and scope.

Do not add HMAC simply to "have an extra security layer" without identifying the threat. For service-to-service communication, mTLS or sender-constrained tokens may be a better fit depending on infrastructure and operational capability.

## 13. Shared secret risks and blast radius

### 13.1. Secret exposure

When an attacker obtains a secret, they can craft valid HMAC requests within that key's scope until the key is revoked or replaced. Timestamps and nonces do not stop someone controlling the secret from generating fresh requests.

Required response:

1. Identify the key ID, principal, tenant, environment, and systems using the secret;
2. Disable or revoke the exposed key through a controlled procedure;
3. Provision a new secret over a trusted channel and update client and server;
4. Audit anomalous requests, read/modified data, and any resulting tokens/sessions;
5. Revoke related credentials/permissions if necessary;
6. Purge the secret from source, artifacts, logs, and backups per policy, while assessing exposure scope;
7. Perform root-cause review and retest.

### 13.2. One secret shared across many clients

If 50 partners share the same secret, compromising just one partner enables forging requests for all remaining partners. Nor can the server accurately attribute responsibility based on that signature. Use per-client keys to limit blast radius and support independent revocation.

### 13.3. Public clients cannot keep static secrets

A secret embedded in browser-executed JavaScript, reverse-engineerable mobile apps, or widely distributed desktop clients **cannot be considered a long-term secret**. Users can extract it from bundles, binaries, memory, or runtime. If every app installation shares the same secret, analyzing one installation exposes the key for all.

For browser/mobile public clients, consider:

- Using a backend-for-frontend to keep secrets server-side;
- Using OAuth/OIDC with Authorization Code + PKCE for user authentication;
- Using mTLS/workload identity for managed services;
- Using an appropriate proof-of-possession mechanism like DPoP in supporting OAuth architectures;
- Provisioning individual time/context-scoped credentials per client when genuine protection mechanisms exist.

Never call an embedded app key a "secure secret" merely because it was obfuscated or encrypted with another key sitting in the same binary.

## 14. Rotation and key lifecycle management

Secrets must have explicit states and lifecycles. A key registry may store:

| Metadata | Meaning |
| --- | --- |
| **key_id** | Public identifier of the key |
| **principal/tenant** | Bound client and scope |
| **algorithm** | Permitted HMAC algorithm |
| **created_at / expires_at** | Issuance timestamp and expiration if applicable |
| **status** | pending, active, retiring, revoked |
| **secret reference** | Reference to KMS/secret manager, not plaintext secret |
| **scopes/policy** | Request permissions the principal may exercise |
| **rotation metadata** | New/old keys, overlap, and end timestamp |

### 14.1. Zero-downtime rotation

A controlled rotation workflow:

1. Create a new secret with a new key ID for the same principal.
2. Distribute the new secret to the client over a secure channel.
3. Allow the server to verify both old and new keys during a brief overlap window with an end date.
4. Client switches to signing with the new key; monitor requests by key ID to confirm cutover.
5. Stop accepting the old key and revoke the old secret.
6. Delete or disable old material from storage per retention policy; update inventory/audit.

Never let overlap drag on indefinitely. If the old secret is exposed, do not wait for the normal rotation schedule to end; revoke quickly and accept controlled disruption if needed.

### 14.2. Revocation and key status

The server must check key ID status before accepting requests. Revoked/expired/disabled keys must never be accepted just because the HMAC is valid. Key status caches need TTLs and invalidation mechanisms so revocations take effect promptly as required.

If a key is revoked while an already-verified request is in flight, define the policy for in-progress transactions. For sensitive/financial operations, it may be necessary to re-check principal status before committing.

### 14.3. Backup and recovery

The HMAC verifier needs the original secret to compute tags; losing keys can lock out clients. Backups must be protected at a level equivalent to production secrets, with restricted recovery permissions and auditing. Never export all secrets into an unencrypted backup file "just in case."

## 15. Canonicalization across proxies and multi-tier services

In architectures with CDNs, WAFs, load balancers, API gateways, and backends, requests can change before the HMAC verifier sees them.

Examples:

- Gateway replaces Host with an internal name;
- Path prefix is added/stripped;
- Query parameters are sorted or decoded;
- Hop-by-hop headers are stripped;
- Body is decompressed or re-encoded;
- Repeated headers with the same name are merged;
- Gateway translates requests between HTTP/2 and HTTP/1.1.

### 15.1. Choosing the verification point

Two common approaches:

**Verify at the edge/gateway:** the gateway receives the original request, creates the canonical representation per contract, and verifies the HMAC. The backend receives a gateway-protected principal context. Ensure the backend trusts only the gateway and has no bypass path.

**Verify at the backend:** the gateway forwards the request without altering signed components, or provides original metadata under a protected contract. The backend must have enough data to recreate the exact canonical request the client signed.

Never let the gateway verify HMAC on request A while the backend processes a transformed request B. If transformations occur, define which data is authenticated and which data is processed.

### 15.2. Forwarded headers are not proof on their own

A header like X-Authenticated-Client is only trustworthy if created by a gateway that verified the HMAC, client-sent headers were stripped, and the backend authenticates the gateway over a trusted network/channel. The backend must never trust same-named headers coming from the Internet.

## 16. Example design of an HMAC-signed request

Suppose a school system allows integration servers to submit attendance records to an API. Each school has its own key ID and secret.

### 16.1. Illustrative request

~~~http
POST /v1/attendance HTTP/1.1
Host: api.learning.example
Content-Type: application/json
X-Key-Id: school-a-prod-v2
X-Request-Timestamp: 1790000000
X-Request-Nonce: 7Qv3k9xP2mN8rT4w
X-Content-SHA256: BASE64URL_BODY_DIGEST
X-Signature: BASE64URL_HMAC_TAG

{"course_id":"course-101","student_id":"student-417","present":true}
~~~

Key ID, timestamp, nonce, and signature values are illustrative dummy data only. The secret is never sent in headers or the body. The server uses key ID to look up the secret and recompute the digest and HMAC per the defined canonical format.

### 16.2. Illustrative canonical request

~~~text
HMAC-REQUEST-V1
POST
api.learning.example
/v1/attendance
content-type:application/json
content-sha256:BASE64URL_BODY_DIGEST
timestamp:1790000000
nonce:7Qv3k9xP2mN8rT4w
key-id:school-a-prod-v2
~~~

Client and server must agree on encoding, newlines, casing, field order, query handling, and duplicate headers. A version prefix helps upgrade the format in a controlled manner; the server accepts only configured versions.

### 16.3. Client-side pseudocode

~~~text
sign_request(request, key_id, secret):
    timestamp = current_unix_time()
    nonce = secure_random_unique_value()
    body_digest = SHA256(exact_bytes_sent_as_body)

    canonical = build_canonical_request(
        protocol_version,
        method,
        authority,
        path_and_query,
        selected_headers,
        body_digest,
        timestamp,
        nonce,
        key_id
    )

    signature = HMAC_SHA256(secret, UTF8(canonical))
    send_request_with(key_id, timestamp, nonce, body_digest, signature)
~~~

### 16.4. Server-side pseudocode

~~~text
verify_request(request):
    validate_format_and_size(request)
    key = lookup_active_key(request.key_id)
    if key is missing or key.status is not ACTIVE:
        reject()

    if timestamp_outside_allowed_window(request.timestamp):
        reject()

    actual_digest = SHA256(exact_received_body_bytes)
    if not constant_time_equal(actual_digest, request.body_digest):
        reject()

    canonical = build_canonical_request_using_server_received_values(request)
    expected = HMAC_SHA256(key.secret, UTF8(canonical))
    if not constant_time_equal(expected, decode_signature(request.signature)):
        reject()

    if not atomically_consume_nonce(key.id, request.nonce, request.timestamp):
        reject_replay()

    principal = key.principal
    authorize(principal, request.method, request.resource, request.tenant)
    process_business_request()
~~~

Pseudocode is only a conceptual outline. In production, handle key rotation, status caching, distributed nonces, clock skew, idempotency, provider/KMS errors, request limits, and canonicalization exactly per the chosen specification.

## 17. Testing HMAC request authentication

Test in authorized environments using dedicated keys for each test client. Never place production secrets in fixtures or logs.

| Category | Scenario | Expected outcome |
| --- | --- | --- |
| Signature | Valid signature with intact request | Authenticated if key is active and policy passes |
| Tampering | Modify body after signing | HMAC/digest mismatch, rejected |
| Method/path | Change POST to GET or change path | Invalid signature |
| Query | Modify, add, or change query encoding | Result matches canonicalization; out-of-contract changes detected |
| Header | Modify content type or signed header | Rejected |
| Body | Empty body, large body, different encoding, or chunked | Handled per protocol with zero byte mismatch |
| Key ID | Nonexistent or revoked key ID | Rejected without disclosing secrets |
| Wrong secret | Use another client's secret | Rejected |
| Replay | Resend same nonce/request | Second request rejected |
| Concurrent replay | Two requests with same nonce hit two instances | Only one request accepted |
| Timestamp | Timestamp too old or too far in the future | Rejected per window |
| Clock skew | Client clock skewed within tolerance | Handled per policy; never open infinite window |
| Constant-time | Tag wrong at first/last byte | Use constant-time API; no custom comparison branches |
| Tenant | Tenant A secret signs request for tenant B resource | Authentication may succeed, authorization must deny |
| Rotation | Client switches from old key to new key | Bounded overlap; old key rejected after cutover |
| Proxy | Gateway alters path/host or client sends forged headers | Behavior matches contract; backend distrusts external headers |
| Logging | Enable debug, tracing, and error capture | No secrets, sensitive tags, or unnecessary auth data appear |
| Client exposure | Inspect embedded secret in web/mobile bundle | Design does not rely on public static secrets |

### 17.1. Checking security invariants

- No request undergoes business processing before HMAC is valid;
- Requests altered after signing are always rejected;
- A nonce is accepted only once within the defined scope;
- Revoked keys are never accepted even if the signature is valid;
- One client's key cannot authenticate another principal;
- A valid signature does not bypass authorization or tenant isolation;
- Secrets never appear in logs, responses, URLs, source control, or artifacts;
- Rotation does not inadvertently keep old keys active indefinitely.

## 18. Common implementation mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Using password as HMAC key | Low entropy, easy offline guessing | Generate random keys via CSPRNG |
| Sharing one secret across all clients | One client compromise affects entire system | Dedicated keys per client/principal |
| Sending secret in every request | Direct credential exposure | Send only key ID and HMAC tag |
| Signing only body, omitting method/path | Request can be redirected to another endpoint or action | Sign method, authority, path/query, and body digest |
| Not signing timestamp/nonce | Valid request can be replayed | Timestamp + nonce and replay store |
| Using hash(secret + message) | Custom formula is not HMAC | Use standard HMAC API |
| Ordinary tag comparison | Can create timing side channel | Constant-time compare |
| Inconsistent canonicalization | False rejects or different requests accepted | Versioned spec and shared test vectors |
| Trusting client-claimed key ID as principal | Tenant/identity confusion | Server-side key registry |
| Treating valid HMAC as permission for all actions | Authentication confused with authorization | Policy by action/resource/tenant |
| Embedding secret in browser/mobile | Extractable from public clients | BFF, OAuth/PKCE, mTLS, or appropriate mechanism |
| Rotation without overlap or end date | Outage or old key remains valid too long | Time-bounded rotation process and auditing |
| Trusting client-sent headers behind proxy | Principal spoofing | Gateway strips headers, backend authenticates gateway |
| No TLS protection | Request content and metadata exposed | HTTPS with proper server verification |

## 19. Shared secret operations checklist

1. **Purpose:** What request authentication is the secret used for? Is it shared across tokens, encryption, or webhooks?
2. **Key quality:** Generated via CSPRNG, sufficient entropy, correct encoding, and algorithm?
3. **Scope:** Dedicated key per client? Is key ID mapped server-side to principal/tenant/scope?
4. **Provisioning:** Distributed over trusted channel, with recipient verification and audit logging?
5. **Storage:** Secret manager/KMS/HSM used; read/use access restricted by workload?
6. **Request format:** Are method, authority, path, query, headers, body digest, timestamp, and nonce canonicalized consistently?
7. **Verification:** Standard HMAC API and constant-time compare used; key ID/state handled properly?
8. **Replay:** Timestamp windowed, nonce has TTL and atomic consumption; idempotency handled separately?
9. **TLS:** Request content protected; hostname/server certificate verified properly?
10. **Proxy:** Gateway and backend agree on request bytes/identity; client-sent headers stripped and backend trusts only gateway?
11. **Authorization:** Principal follows least privilege; tenant/resource enforced server-side?
12. **Rotation/revocation:** Key versioning, bounded overlap, cutover, emergency revoke, and cache invalidation in place?
13. **Incident response:** Can compromised client/key be identified, secret replaced, and related requests/sessions/tokens audited?
14. **Testing:** Tested for tampering, replay, concurrency, canonicalization, key rotation, and logging?

## 20. Scenario exercise

A learning platform integrates with 30 schools. The development team creates a static secret string and embeds it into the admin portal's JavaScript. All schools share this secret. The client computes HMAC only over the JSON body, omitting HTTP method, path, timestamp, or nonce. The gateway logs request bodies on errors. The backend accepts any request with a valid HMAC and reads tenant_id from the body to select data. When one school ends its partnership, operations does not know which secret to revoke.

**Requirements:**

1. Identify at least **eight risks** across secret exposure, identity, integrity, replay, authorization, and operations.
2. Redesign the key registry model with key ID, principal, tenant, scope, and status.
3. Propose an architecture to replace browser-embedded shared secrets.
4. Define the canonical request to sign and rules for handling body/query/headers across the gateway.
5. Design timestamp, nonce, replay store, and idempotency for requests creating attendance records.
6. Propose a rotation and revocation workflow when a school's key is exposed or its partnership ends.
7. Write tests proving a valid request from school A cannot access tenant B and a signed request cannot be replayed.

**Reference guide:** public secrets in JavaScript cannot remain confidential; each school needs its own credential; key ID is only a selector; HMAC neither encrypts nor grants permissions; must sign full request context, timestamps/nonces, use TLS, constant-time compare, server-side tenant mapping, and key management lifecycle.

## 21. Takeaway

- A **shared secret** is a confidential key held by two parties; with HMAC, it is used to generate and verify message authentication codes.
- HMAC provides **message integrity and authentication**, not automatic encryption, authorization, or replay protection.
- Secrets must be randomly generated, distributed over trusted channels, stored in an appropriate secret manager/KMS, and **separated per client/purpose**.
- Client and server must sign the exact same canonical request; method, path, query, headers, and body digest require explicit rules.
- Timestamps limit request age; nonces and replay stores prevent reuse; idempotency handles business retries.
- The server uses standard HMAC, constant-time comparison, maps key ID to principal, and checks authorization separately.
- Secrets embedded in browser/mobile public clients cannot be treated as long-term secrets; choose BFF, OAuth/PKCE, mTLS, or appropriate mechanisms.
- Rotation, revocation, auditing, and incident response are mandatory parts of the shared secret lifecycle.

A secure HMAC request authentication design does more than produce a matching signature. It must establish **who holds the key, which request is signed, what data is protected, whether the request is fresh, what the principal is allowed to do, and how the secret will be rotated or revoked**.
