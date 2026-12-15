# HMAC authentication — Request authentication with HMAC

An API receives requests from a partner service and needs to know whether a request was created by a registered client, whether the data was altered in transit, and whether an old request is being replayed. A common approach is to use **HMAC (Hash-based Message Authentication Code)**: the client and server share a secret, the client generates an authentication code for the request content, and the server uses the corresponding secret to verify it.

HMAC can help authenticate the sender under a **shared secret** model and protect message integrity. However, HMAC does not encrypt content, does not prevent replay on its own, does not prove a human identity, and does not decide which resources the client is allowed to access. Those parts require TLS, timestamps/nonces, key management, identity authentication, and appropriate authorization.

This lesson belongs to the **HMAC request authentication** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The content connects HMAC with credentials, tokens, sessions, certificates, and authentication flows; learners will learn to model trust boundaries and prevent spoofing, replay, and API abuse.

## 1. Learning outcomes

After this lesson, learners can:

- Explain HMAC and distinguish message authentication from plain hashes, digital signatures, and encryption.
- Describe the client/server shared secret model and how HMAC verifies integrity and that a message was created by a party knowing the key.
- Design a canonical request structure with method, path, query, headers, timestamp, nonce, and body digest.
- Verify HMAC securely using standard algorithms, constant-time comparison, and request constraint checks.
- Prevent replay using timestamps, nonces, and single-use state storage.
- Manage key IDs, provisioning, storage, rotation, revocation, and per-client permission scoping.
- Distinguish HMAC request authentication from user authentication, OAuth access tokens, mTLS, and authorization.
- Write acceptance criteria for invalid signatures, tampered requests, replay, key rotation, and canonicalization.

## 2. What is HMAC?

HMAC is a mechanism for generating a **message authentication code (MAC)** based on a cryptographic hash function and a secret key. Both parties must know the same secret key (or corresponding keys derived according to a secure rule):

- The sender takes the message and secret key to compute the MAC.
- The receiver recomputes the MAC on the received message using the client's secret key.
- If the MACs match under a secure comparison, the receiver has evidence that the message was not modified and was created by a party knowing the key, assuming the algorithm and key remain secure.

A conceptual representation:

```text
message = canonical_request
tag = HMAC-SHA-256(secret_key, message)

Client sends:
    key_id
    signature_version
    timestamp
    nonce
    signature = tag
    request (method, path, headers, body...)

Server:
    look up key by key_id
    check timestamp/nonce
    reconstruct canonical_request from received request
    expected = HMAC-SHA-256(secret_key, canonical_request)
    compare expected with signature in constant-time
```

HMAC is commonly used with hash functions such as SHA-256. The name **HMAC-SHA-256** specifies the HMAC construction combined with SHA-256; it is not simply computing SHA-256 of the concatenated secret and message.

### 2.1. How HMAC differs from plain hashing

A cryptographic hash like SHA-256 can produce a fingerprint of data without requiring a secret. Anyone who knows the message can compute that hash. HMAC uses a secret key, so a party without the key cannot easily produce a valid tag for a new message.

| Mechanism | Uses secret key? | Primary goal | Important limitation |
| --- | --- | --- | --- |
| Hash (e.g. SHA-256) | No | Fingerprint/integrity when another trusted channel exists | Does not prove who created the message |
| HMAC | Yes, shared key | Message authentication and integrity | Both parties knowing the key can generate tags; no non-repudiation |
| Digital signature | Private key on signing side; public key on verifying side | Verify signature using public key | Requires PKI/key lifecycle; does not encrypt content itself |
| Encryption | Encryption/decryption key or session key | Confidentiality of content | Encryption alone does not always provide message authentication |

### 2.2. HMAC is not encryption

HMAC does not conceal content. If a request contains an email, order ID, or sensitive data, an observer can still read it if there is no transport encryption layer. Therefore, **use HTTPS/TLS for HMAC APIs**; HMAC adds authentication and integrity, and does not replace TLS.

## 3. Shared secret model

In a simple model, each client is issued a pair of identifiers:

- **Key ID:** a public identifier for the server to look up the configuration/key; not a secret.
- **Secret key:** a high-entropy random secret held only by the provisioned client and the server authorized to verify it.

Example:

```text
Client partner-42
    key_id: partner-42-prod-2026-01
    secret: [high-entropy secret stored securely]

Server API
    key_id -> client identity -> secret reference -> policy
```

Secrets must be generated using a CSPRNG, have high entropy, and be sufficiently long per the algorithm profile. Do not use user passwords, emails, API endpoints, timestamps, or guessable strings as HMAC keys. Do not convert a password into an HMAC key with a single fast hash; if the system needs to derive keys from a root secret, use an appropriate KDF such as HKDF in a context where the input key material has sufficient entropy and clear management procedures.

### 3.1. What does HMAC prove?

When the server successfully verifies an HMAC, it has evidence that the request creator knows the corresponding shared secret. This can authenticate the **client/integration** in the registered model. HMAC does not prove which end user is sitting in front of the client, nor does it prove that a specific employee approved the action.

Because both the client and server know the secret, both are capable of generating the tag. HMAC therefore does not provide non-repudiation like a digital signature with a private key controlled solely by the signer.

### 3.2. Do not place shared secrets in public applications

A web application running in a browser (SPA) or widely distributed client code cannot keep a static secret safe: users can inspect the code, memory, or installation package. If an HMAC secret is placed in JavaScript, an app binary, or a mobile package, an attacker can extract it and impersonate the client.

HMAC shared secrets are better suited for server-to-server communication, workloads, or environments where secrets can be kept in a secret manager, HSM/KMS, or equivalent protected boundary. For public clients, consider OAuth/OIDC with PKCE, backend-for-frontend, sender-constrained tokens, or an appropriate asymmetric key mechanism.

## 4. Canonical request: both sides must sign the same message

A common implementation mistake is when the client signs one string while the server constructs a slightly different string due to differences in query ordering, percent-encoding, headers, newlines, or the body. HMAC then fails even when the secret is correct; worse, inconsistent canonicalization can create authentication vulnerabilities or allow requests to be interpreted differently by proxies and applications.

An illustrative canonical request might include:

```text
HTTP_METHOD
CANONICAL_PATH
CANONICAL_QUERY
KEY_ID
SIGNATURE_VERSION
CANONICAL_HEADERS
SIGNED_HEADER_NAMES
BODY_DIGEST
TIMESTAMP
NONCE
```

Example request data:

```http
POST /v1/transfers?currency=VND&reference=INV-42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Key-Id: partner-42-prod-2026-01
X-Signature-Version: hmac-sha256-v1
X-Request-Timestamp: 2026-11-22T05:00:00Z
X-Request-Nonce: 6qN7mY8p2A
X-Content-SHA256: <hex-body-digest>
X-Request-Signature: <base64url-hmac>

{"amount":250000,"currency":"VND","recipient":"acct-73"}
```

This is an illustrative format, not a universal HTTP or HMAC standard. If designing a custom protocol, specify canonicalization precisely and provide test vectors for every case. When possible, use an established standard/request-signing profile rather than inventing a new protocol.

### 4.1. Method and path

- Normalize the method in a single consistent way, usually uppercase.
- The path must be normalized according to defined rules; handle percent-encoding, slashes, dot segments, and Unicode consistently.
- The proxy, gateway, and backend must agree on the same path; if the proxy decodes or rewrites the path after signing, determine precisely which component is the canonical source.
- Never sign one path while letting the backend route based on a different path.

### 4.2. Query parameters

Clearly specify:

- Whether parameters are sorted by name and value or preserve order.
- How repeated parameters such as `tag=a&tag=b` are handled.
- How whitespace, `+` signs, percent-encoding, and valueless parameters are represented.
- Whether empty parameters or unsigned parameters are omitted.

The client and server must follow the exact same rules. Do not use different parsers at the gateway and application if they can interpret the same URL differently.

### 4.3. Headers

Sign only headers with security significance or request semantics, and define the list explicitly. Commonly considered are host, content-type, timestamp, nonce, body digest, and headers affecting routing or semantics. Normalize header names, whitespace, and values according to a unified profile.

Do not allow critical headers to be modified by a proxy after verification. Avoid signing unstable headers such as hop-by-hop headers or proxy-injected headers if they are not controlled.

### 4.4. Body digest

For requests with a body, the client can compute SHA-256 over the **exact byte sequence** to be sent and include the digest in the canonical request. The server must recompute it over the exact byte sequence received. Determine whether the request is decompressed, transcoded, or JSON-normalized before or after verification. If middleware parses and re-serializes JSON, the byte sequence may differ even if the logical data is equivalent.

The body digest only protects the body if it is actually bound into the HMAC. Failing to sign the body while allowing the client to send sensitive unauthenticated data is a design flaw.

## 5. Creating an HMAC request signature

A client creates a signature through these steps:

1. Retrieve the key ID and secret key provisioned for the environment.
2. Generate a fresh timestamp and nonce for the request.
3. Serialize the body to the exact byte sequence to be sent.
4. Compute the body digest.
5. Build the canonical request according to the profile.
6. Compute HMAC-SHA-256 over the canonical bytes.
7. Encode the tag (e.g., Base64url) and send it along with the key ID, timestamp, nonce, digest, and signature over HTTPS.

Pseudocode:

```ts
function signRequest(request, credentials) {
  const timestamp = currentUtcTimestamp();
  const nonce = secureRandomBase64Url(24);
  const bodyBytes = serializeBodyExactlyOnce(request.body);
  const bodyDigest = sha256Hex(bodyBytes);

  const canonical = buildCanonicalRequest({
    method: request.method,
    path: request.path,
    query: request.query,
    keyId: credentials.keyId,
    signatureVersion: "hmac-sha256-v1",
    headers: selectAndNormalizeSignedHeaders(request.headers),
    signedHeaders: ["host", "content-type"],
    bodyDigest,
    timestamp,
    nonce
  });

  const tag = hmacSha256(credentials.secretKey, utf8(canonical));
  return {
    bodyBytes,
    headers: {
      "X-Client-Key-Id": credentials.keyId,
      "X-Signature-Version": "hmac-sha256-v1",
      "X-Request-Timestamp": timestamp,
      "X-Request-Nonce": nonce,
      "X-Content-SHA256": bodyDigest,
      "X-Request-Signature": base64url(tag)
    }
  };
}
```

This is conceptual pseudocode, not an interoperable standard across vendors. The `buildCanonicalRequest` function must have a shared specification and test vectors for client and server. The secret key must be retrieved from a secure secret store, not hardcoded in source code or printed to logs.

## 6. Server-side request verification

The server needs to perform checks in a sensible order to avoid wasting resources or creating side channels:

1. Validate the TLS connection and enforce request size limits.
2. Read the key ID in the allowed format; look up the active client configuration.
3. Check that the timestamp falls within the allowed time window and the nonce has a valid format/length.
4. Compute the body digest from the received byte sequence; compare with the declared digest in constant time if comparing secret-derived values.
5. Build the canonical request from the data the server will actually process.
6. Compute HMAC using the client's secret key and compare the signature using a constant-time function.
7. Only after the signature is valid, record the nonce atomically to prevent duplicate requests; replay checks must be designed in alignment with business execution.
8. Map the key ID to a principal/client and apply authorization: endpoint, scope, tenant, quotas, and operation permissions.
9. Write an audit event that contains no secrets or signatures needing confidentiality; proceed with processing the request.

Pseudocode example:

```ts
async function verifySignedRequest(req) {
  const keyId = req.headers["x-client-key-id"];
  const signatureVersion = req.headers["x-signature-version"];
  if (signatureVersion !== "hmac-sha256-v1") return reject401();
  const client = await clientKeyStore.findActive(keyId);
  if (!client) return reject401();

  const timestamp = parseTimestamp(req.headers["x-request-timestamp"]);
  const nonce = parseNonce(req.headers["x-request-nonce"]);
  if (!timestamp || !nonce || !withinAllowedSkew(timestamp)) {
    return reject401();
  }

  const actualDigest = sha256Hex(req.rawBodyBytes);
  if (!constantTimeEqual(
    hexToBytes(actualDigest),
    hexToBytes(req.headers["x-content-sha256"])
  )) {
    return reject401();
  }

  const canonical = buildCanonicalRequestFromReceivedRequest(req, {
    keyId,
    signatureVersion,
    bodyDigest: actualDigest
  });
  const expected = hmacSha256(client.secretKey, utf8(canonical));
  const supplied = decodeBase64Url(req.headers["x-request-signature"]);
  if (!supplied || !constantTimeEqual(expected, supplied)) {
    return reject401();
  }

  // Atomic uniqueness: client + nonce; retain until timestamp window expires.
  const fresh = await replayStore.insertIfAbsent(client.id, nonce, timestamp);
  if (!fresh) return rejectReplay();

  if (!authorizationPolicy.allows(client.principal, req)) {
    return reject403();
  }
  return acceptAs(client.principal);
}
```

These functions are illustrative. In a real system:

- Use trusted HMAC libraries and constant-time functions; do not write your own byte comparison loop that stops at the first differing byte.
- Validate length, encoding, and format before decoding; reject signatures with wrong length or invalid encoding.
- Do not return overly detailed error messages distinguishing nonexistent key IDs, invalid signatures, or disabled clients if doing so enables enumeration.
- Prevent race conditions when storing nonces and executing business logic. If a request transfers funds or creates orders, a separate idempotency key and transaction semantics are required; an HMAC nonce only prevents replay per policy and does not automatically guarantee exactly-once business execution.
- Enforce authorization after client authentication; a valid HMAC does not mean the client is allowed to call every endpoint.

## 7. Preventing replay with timestamps and nonces

HMAC on a request does not automatically prevent replay. If an attacker captures a valid request along with its signature, they can resend that exact request; the tag remains valid because the message and secret have not changed.

### 7.1. Timestamp

The timestamp embeds the request creation time into the canonical message. The server accepts requests only within a small time window, such as a few minutes depending on clocks, network latency, and business requirements.

Timestamps limit the replay window but do not prevent multiple resends within that window. Client and server clocks must be synchronized; clock skew must be monitored. Reject timestamps too far in the past or future.

### 7.2. Nonce

A nonce is a random single-use value per request. The server stores accepted nonces for a duration covering at least the timestamp window and rejects if a nonce from the same client reappears.

The unique key is typically `(client_id, nonce)` or `(key_id, nonce)`, depending on policy. Recording the nonce must be atomic across the entire server cluster; per-instance local caches are insufficient if requests can hit other instances. Replay records can expire once the request would no longer be accepted by timestamp.

### 7.3. Idempotency for business actions

A nonce prevents the same signed request from being accepted multiple times if the replay store works properly. However, a client can create a new request with a new nonce and the same fund-transfer payload. If the business operation must not repeat, add an idempotency key or unique transaction ID checked at the business layer.

Example:

```text
Request signature nonce: prevents replaying the same signed message
Idempotency key: prevents repeated execution of the same business operation
Timestamp: limits the age of the request
```

These three mechanisms solve different problems and may need to be combined.

## 8. Managing HMAC secrets

HMAC security depends directly on the secrecy and lifecycle of the key.

### 8.1. Provisioning and storage

- Generate secrets with a CSPRNG at a length and entropy matching the profile.
- Provision separate secrets per client, environment, and purpose; do not share a single system-wide key.
- Display the secret only during provisioning through a secure workflow; never send via unprotected chat, tickets, or email.
- Store server-side secrets in a secret manager/KMS or access-controlled secret store.
- On the client side, store secrets in an appropriate secret store/keystore; never put them in source code, images, frontend bundles, or logs.
- Restrict who can read secrets versus who can only ask a service to use them.
- Audit secret reads, modifications, exports, disabling, and rotations.

### 8.2. Key ID and rotation

Key IDs allow the server to pick the right secret without trying every key. A key ID does not need to be secret, but it must never be used as the sole basis for authorization.

Typical rotation process:

1. Generate a new secret and assign a new key ID.
2. Deliver the new secret to the client over a secure channel.
3. Have the server temporarily accept both the old and new key IDs during a controlled transition window.
4. Monitor that the client has switched to the new key.
5. Stop accepting the old key and revoke it.
6. Verify that requests signed with the old key are rejected; delete or revoke old secret copies per policy.

Do not let the dual-key window remain open indefinitely. If a secret is compromised, skip the graceful transition when necessary: disable/revoke the old key immediately, reissue after inspecting the client, and assess forged requests.

### 8.3. Key separation by purpose

Never reuse the same secret for HMAC request signing, password resets, session signing, and data encryption. Key separation limits blast radius and prevents one protocol from producing valid tags for another. If multiple keys must be derived from a key-encryption/root key, use a KDF with domain separation, context, and explicit versioning.

## 9. HMAC and authorization

After a valid HMAC, the server knows the request was created by a client holding the secret. The server must still decide what that client is permitted to do.

Example:

| Client | Can authenticate with HMAC | Permissions that may be granted |
| --- | --- | --- |
| `warehouse-sync` | Dedicated warehouse workload secret | Read inventory and send updates only within assigned warehouses |
| `billing-partner` | Dedicated payment partner secret | Create/query transactions only for registered merchants |
| `report-exporter` | Dedicated reporting job secret | Read only approved report datasets |

Do not allow `billing-partner` to call administrative endpoints merely because the signature is valid. Permissions must be checked against principal, method, path, scope, tenant, target object, and client status.

HMAC also does not inherently carry end-user identity. If an API requires both client identity and user identity, HMAC client authentication can be combined with a verified access token/user context, but the two identities must be bound and confused deputy issues avoided. Never trust a `user_id` supplied by the client in the body without corresponding proof or delegation.

## 10. Comparing HMAC with OAuth bearer tokens and mTLS

| Criterion | HMAC request authentication | OAuth bearer access token | mTLS |
| --- | --- | --- | --- |
| Authentication material | Shared secret | Token issued by authorization server | Private key and certificate |
| Proof | Generating tag for canonical request | Possessing a valid token | Controlling private key in TLS handshake |
| Request integrity protection | Yes, if canonicalization covers all data needing protection | Does not sign full request body by default | TLS protects data on the channel |
| Replay protection | Requires timestamp/nonce and replay store | Requires appropriate token/session mechanisms; bearer tokens can be replayed | TLS prevents channel-level replay per protocol; business requests still need idempotency |
| Credential management | Distributing secrets to both parties | Issuer, client, token, refresh/revoke | CA, certificate, private key, rotation/revocation |
| Best suited for | Server-to-server/integrations with shared secrets | API delegation, users, and clients | Workload/device identity, mutually authenticated TLS channels |
| Limitations | Every holder of the secret can sign; hard to distribute secrets to public clients | Stolen bearer tokens can be reused; permissions depend on token profile | PKI operations and private key protection are complex |

No mechanism replaces all others. Choose based on client model, credential management capability, replay requirements, permissions, and operations. TLS can be combined with HMAC; OAuth tokens can be bound with mTLS/DPoP; however, be explicit about what each layer protects.

## 11. Trust boundaries and threat model

```mermaid
flowchart LR
    C[Client workload] -->|Request + key ID + timestamp + nonce + MAC| G[API gateway]
    G -->|Canonical request / verify| V[HMAC verifier]
    V --> K[(Secret manager / key store)]
    V --> R[(Replay nonce store)]
    V --> P[Client principal]
    P --> Z[Authorization policy]
    Z --> API[Business API]
    API --> DB[(Business data)]
```

Boundaries to consider:

- The client may be compromised; secrets in memory or on the filesystem may be extracted.
- The API gateway may modify paths/headers/bodies; the verifier and backend must agree on the signed data.
- The secret manager may be abused via overly broad IAM policies.
- The replay store may fall out of sync across nodes or lose data.
- Logs/observability may expose signatures, request bodies, or key IDs; never log secrets.
- The business API may verify HMAC correctly while enforcing authorization incorrectly.

### Threat and control table

| Threat | Impact | Control |
| --- | --- | --- |
| Secret theft | Attacker impersonates requests as the client | Secret manager, least privilege, rotate/revoke, key separation |
| Request tampering | Modifying method/path/body/headers after signing | Canonical request covering critical data; verify before processing |
| Replay | Resending a validly signed request | Timestamp, nonce, atomic replay store, and idempotency |
| Canonicalization mismatch | Client and server sign/verify different messages | Standard spec, test vectors, proxy/parser checks |
| Timing side channel | Tag comparison leaks differing byte position | Constant-time comparison and generic error messages |
| Key confusion | Using another client's or purpose's key | Key ID, key scope, key separation, and principal binding |
| Public-client secret extraction | Extracting secret from frontend/mobile package | Never embed shared secrets in public clients; use appropriate mechanisms |
| Authorization bypass | Valid client calls unauthorized endpoints | Separate authorization by principal/resource/tenant |
| Clock manipulation/skew | Old requests accepted or valid requests rejected | Time synchronization, reasonable window, skew monitoring |
| DoS via nonce store | High traffic bloats replay cache | Rate limits, TTL, quotas, capacity planning, and validate before writing |

## 12. Real-world scenario: partner webhooks

A payment partner sends webhooks notifying transaction status to a merchant's platform. The merchant issues a dedicated secret to the partner. Each webhook includes a timestamp, event ID, and HMAC signature.

### Proper flow

1. The partner creates a JSON payload and serializes it to an exact byte sequence.
2. The partner generates a timestamp and a random/unique event ID.
3. The partner builds a canonical message from method, path, timestamp, event ID, and body digest.
4. The partner computes HMAC-SHA-256 and sends the request over HTTPS.
5. The merchant looks up the secret by key ID, checks the timestamp, body digest, signature in constant time, and verifies the event ID has not been processed.
6. The merchant maps the key ID to the specific partner/merchant and verifies the event type is allowed.
7. The merchant records the event ID and updates the transaction using database transactions/idempotency so redelivered webhooks do not double-credit payments.

### Failure modes

- Checking only HMAC without checking timestamp/event ID allows an attacker to replay old webhooks.
- Signing only the body without binding HTTP method/path allows the signature to be used against another endpoint in the same system.
- Allowing key ID to arbitrarily select any merchant lets valid requests from partner A be attributed to tenant B.
- Sharing one secret across all merchants means compromising one partner impacts the entire system.
- Updating the transaction before atomically storing the event ID allows two concurrent webhooks to be processed twice.

## 13. Testing and acceptance criteria

| Scenario | Expected outcome |
| --- | --- |
| Request with valid key, canonical message, and signature | Authenticated as the corresponding client principal |
| Single byte in body modified after signing | HMAC mismatch, request rejected |
| Method or path changed | Signature mismatch |
| Query param modified, added, or repeated in a non-canonicalized way | Request rejected or handled strictly per specified rules; no differential interpretation between gateway and backend |
| Signed header modified | Request rejected |
| Signature has invalid length or malformed encoding | Rejected safely without crashing or leaking internal details |
| Timestamp outside allowed window | Request rejected |
| Nonce already used for the same client | Replay rejected across all nodes |
| Two concurrent requests with the same nonce | At most one request accepted |
| Revoked secret/key ID | New requests signed with old key rejected |
| Key rotation with transition period | New key works; old key accepted only within defined window |
| Valid HMAC but client lacks endpoint/tenant permission | Rejected by authorization |
| Request not using TLS | Rejected per transport policy |
| Client secret found in frontend bundle/logs | Security test fails; must remove and rotate secret |
| Valid webhook redelivered with old event ID | Business side effect is not repeated |

### Test vectors and interoperability

Client and server need to share a set of test vectors for:

- Sample canonical strings and byte encodings.
- Sample HMAC-SHA-256 outputs.
- Empty bodies, Unicode bodies, newlines, JSON whitespace, and content encodings.
- Query parameters with different ordering, repeated values, and percent-encoding.
- Header casing, whitespace, and missing headers.
- Valid, expired, and duplicate timestamps/nonces.

Test vectors help catch mismatches across languages/libraries before live integration. Never choose an implicit canonicalization rule without documenting it in the protocol.

## 14. Operations and secret compromise response

When an HMAC secret is suspected to be compromised:

1. Identify the key ID, client, environment, endpoints, and permission scope of the secret.
2. Inspect request logs, usage timestamps, IP/network details, nonces, and business actions to assess the scope of spoofing.
3. Disable/revoke the exposed key; if a parallel rotation is underway, ensure the old key is no longer accepted.
4. Provision a new secret over a secure channel and update the client; do not resend the old secret.
5. Audit requests accepted during the compromise window and reverse/reconcile transactions if needed.
6. Check everywhere the secret was stored: source code, CI, images, logs, backups, workstations, and secret managers.
7. Narrow scope, separate keys per client/environment, and add anomaly detection if overly broad permissions contributed.
8. Document the incident and test that the old secret is genuinely rejected.

Do not change the secret only on the server and forget to update the client; likewise, do not leave both old and new secrets valid indefinitely. Have a rotation process tested before an incident occurs.

## 15. Self-check exercise

A logistics system has an API that receives delivery status updates from multiple partners. Each partner is issued an HMAC secret. The API exposes `POST /shipments/{id}/status` and `GET /shipments/{id}`.

Design:

1. The canonical request structure to sign and the rationale for each field.
2. How the server maps a key ID to a partner and restricts partners to updating only shipments within their scope.
3. How to use timestamps, nonces, and idempotency keys to prevent replay and duplicate updates.
4. Where secrets are stored on client/server sides and the rotation procedure.
5. Test cases for modified body, altered query/path, duplicate nonce, stale timestamp, and revoked key.
6. An explanation of why a shared secret cannot be placed in frontend JavaScript and why HMAC does not replace TLS.

**Evaluation guide:** a strong solution must distinguish client authentication from authorization, describe consistent canonicalization, use constant-time MAC comparison, store nonces atomically, and define a key lifecycle process. It should clearly state that HMAC does not encrypt data and does not prove end-user identity.

---

**Takeaway:** HMAC authenticates messages using a shared secret and protects the integrity of signed data. To be secure in practice, you must **sign the right canonical request, keep secrets confidential, verify in constant time, prevent replay with timestamps/nonces, use TLS, manage the key lifecycle, and enforce authorization separately**. A valid HMAC only proves the sender knows the corresponding key; it neither grants access rights nor confirms the human behind the request.
