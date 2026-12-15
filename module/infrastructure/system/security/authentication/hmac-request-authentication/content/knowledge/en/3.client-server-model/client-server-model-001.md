# Client Identity in the Client–Server Model Using HMAC

## Learning Objectives

In the **Client–Server Model** chapter, the **Client Identity** lesson explains how to identify an application or service calling an HTTP API using **HMAC request authentication**. This is part of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: the client and server use a **shared secret** to sign/verify a **canonical request** containing the method, URI, headers, and/or body according to the signing contract. To reliably identify the client, the system must also prevent replay using timestamps/nonces, support key rotation, verify proxy/gateway behavior, and separate authentication from authorization.

After this lesson, learners can:

- Explain the differences between `clientId`, `keyId`, shared secret, and **authenticated client principal**.
- Design the registration, identification, verification, and revocation workflow for a client in a multi-client system.
- Create an authenticated identity **only after** the HMAC signature and replay checks succeed.
- Bind the authenticated client identity to permissions, tenants, and target APIs without trusting self-asserted request fields.
- Test scenarios involving client ID spoofing, replay, key rotation, and gateway request modification.

## 1. Whose Identity Is Client Identity?

In **machine-to-machine (M2M)** integrations, a *client* is typically an application, service, job, or partner system calling an API, rather than necessarily an end user. For example, `checkout-service` sends a payment creation request to `billing-api`.

Two identity layers often exist simultaneously:

1. **API-calling application identity (client identity):** `checkout-service-prod`, representing a workload or partner registered with the receiving system.
2. **End-user identity (if present):** the account operating on the checkout application. This user may be authenticated via session, OAuth/OIDC, or another mechanism.

**HMAC request authentication can authenticate the client that holds the registered shared secret**. It does not by itself prove which end user performed the action, nor does it grant access to all resources.

For example: `checkout-service-prod` properly signs a `POST /v1/payments` request. The server can confirm the request matches this client's key. However, if the request claims `userId=alice`, that value still requires a separate trusted source to verify that Alice actually initiated the operation, if business logic requires it. Similarly, a valid signature does not allow the client to operate on another partner's tenant.

### 1.1. Concepts That Must Not Be Conflated

| Concept | Example | Meaning and Limitations |
| --- | --- | --- |
| **Client ID** (`clientId`) | `checkout-service-prod` | Public, stable identifier of a registered application. Can be sent in a header so the server can look up the client record. By itself, it is **not authentication proof**. |
| **Key ID** (`keyId`) | `hmac-key-2026-11` | Specifies the credential version so the server selects the appropriate key; may change during rotation. Neither the client identity nor the secret. |
| **Shared secret** | 32 random bytes | Secret material held by both client and server, used to compute the HMAC. **Do not send the secret** with the HTTP request. |
| **Signature/MAC** | Base64URL of HMAC-SHA256 | Proof that the request was signed by a party knowing the secret and that signed fields were not altered according to the contract. Trusted only after verification using the server-registered key. |
| **Authenticated client principal** | `ClientPrincipal(clientId, scopes, tenants)` | Identity **created by the server after** verifying the signature, key validity, and replay protection. Used as input for authorization. |
| **Tenant/organization** | `merchant-42` | Organizational or data scope. A client may be granted one or more tenants, but must not escalate privileges by sending an arbitrary tenant ID. |
| **Target audience/API** | `billing-api-prod` | The service where the credential is valid. Helps prevent using a signature against the wrong service or environment. |
| **End-user identity** | `user-123` | The end user may be passed in the payload/context; requires corresponding proof and authentication/authorization mechanisms if used by the application. |

Core rule: **the client ID is a claim used for lookup; the client principal is the server-verified result**. Never construct a principal directly from a header sent by the client.

## 2. Identity Bound to Client Registration and Credentials

The server needs a **registry** to manage registered clients. A simple model:

```text
ClientRegistration
  clientId: checkout-service-prod
  displayName: Checkout Production Service
  status: ACTIVE
  owner: checkout-platform-team
  allowedAudiences: [billing-api-prod]
  allowedTenants: [merchant-42]
  scopes: [payments:create, payments:read]
  credentials:
    - keyId: hmac-key-2026-09
      status: RETIRING
      secretRef: secrets/checkout/hmac-2026-09
    - keyId: hmac-key-2026-11
      status: ACTIVE
      secretRef: secrets/checkout/hmac-2026-11
```

This is an **illustrative model**, not a mandatory configuration file format. `secretRef` is only a reference to the secret store; the actual secret must be stored and retrieved using a secure secrets management mechanism.

The server uses the **pair** `(clientId, keyId)` to locate the right credential. The key ID name only needs to be unique within the client scope if the registry defines it that way; in another model, the key ID may be globally unique. In both cases, the server **must verify that the key ID belongs to the claimed client ID**.

### 2.1. Why Separate Client ID and Key ID?

A client has a stable identity while secrets change periodically or need revocation. If the key ID were used as the identity and a new principal were created after every rotation, permissions, auditing, and tenant policies would break down.

For example:

| Time | Client ID | Key ID Used to Sign | Expected Outcome |
| --- | --- | --- | --- |
| Before rotation | `checkout-service-prod` | `hmac-key-2026-09` | The client still has one stable identity. |
| During transition | `checkout-service-prod` | Old key **or** new active key | Server verifies using the declared key ID, then produces the **same client principal**. |
| After transition | `checkout-service-prod` | `hmac-key-2026-11` | Old key is revoked; identity, scopes, and tenants are preserved under current policy. |

Do not share a single shared secret across multiple clients or across prod/staging environments. If a shared key is compromised, the server cannot easily determine which client sent a request and cannot revoke one client without affecting others.

### 2.2. Attributes That Must Be Server-Managed

Attributes such as `ACTIVE/SUSPENDED/REVOKED`, `allowedAudiences`, `allowedTenants`, `scopes`, key expiration, and rate-limit policies **are determined by the server or identity management system**. Do not infer them from self-declared headers.

A client may send `X-Tenant-Id` to *select* a tenant for the request, but the server must check that this value is within the set of tenants granted to the **authenticated principal**. Similarly, a client-sent `X-Scope: admin` does not grant any additional permissions.

## 3. Flow of Identifying a Client from Request to Principal

The following diagram distinguishes between the **declared identifier**, **HMAC proof**, and **constructed authenticated identity**:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client (holds secret)
    participant G as Gateway / ingress point
    participant A as Authentication service
    participant R as Client + Key Registry
    participant N as Shared nonce store
    participant Z as Authorization
    C->>G: HTTP request + clientId, keyId, timestamp, nonce, signature
    G->>A: Forward signed bytes/fields unmodified
    A->>A: Validate syntax, timestamp, canonical request
    A->>R: Lookup (clientId, keyId), audience, status
    R-->>A: Registered credential + policies
    A->>A: Recompute HMAC and compare MAC
    alt Invalid MAC or invalid credential
        A-->>C: 401 Unauthorized
    else Valid MAC
        A->>N: Atomically claim nonce per client/key
        alt Nonce already used
            N-->>A: Reject replay
            A-->>C: 401 Unauthorized
        else Fresh nonce
            N-->>A: Recorded
            A->>A: Create AuthenticatedClientPrincipal
            A->>Z: Principal + resource + action + tenant
            alt Authorized
                Z-->>C: Process and return response
            else Not authorized
                Z-->>C: 403 Forbidden
            end
        end
    end
```

The **trust transition point** occurs after MAC verification and replay protection: only from **unauthenticated** values (`X-Client-Id`, `X-Key-Id`) does the server produce a principal.

A useful execution order:

1. **Receive the request and parse fields at the HTTP boundary.** Validate method, URI, headers, body size, and duplicate/invalid fields. Capture the exact raw target and body bytes according to the signing contract. Maintain HTTPS up to the appropriate trust boundary.
2. **Validate timestamp and nonce syntax.** Timestamps that are too old or too far in the future are rejected; it cannot yet be treated as trusted time proof until the MAC is valid.
3. **Look up the credential.** Look up the key by `(clientId, keyId)`; verify that the client/key is active and permitted for the current audience/API. Limit detailed error responses to avoid leaking whether a client/key exists.
4. **Verify the signature.** Reconstruct the canonical request **from the actually received request** and published rules, compute the HMAC using the secret retrieved from the registry, and compare against the received MAC byte-for-byte.
5. **Prevent replay.** After a valid MAC, perform an atomic *nonce claim* on the shared store. A nonce already used within the allowed window must be rejected.
6. **Build the principal** from the registered record: `clientId`, allowed audiences/scopes/tenants, and key metadata for auditing. Do not copy `X-Scope` or `X-Role` headers into the principal as verified permissions.
7. **Check permissions at the API.** Decide whether the client is permitted to invoke the operation on the specific resource, tenant, and business object.

The server must never take `X-Client-Id` and look up permissions directly before verifying the HMAC proof. If the signature is invalid even though headers are syntactically valid, the request remains unauthenticated.

## 4. Example Signing Contract Bound to Client Identity

**There is no universal canonical request format for all HMAC systems.** Both parties must agree on the algorithm, version, field order, URI/header/body handling, and encoding. The following `v1` contract is for learning and testing only, not a standard compatible with every API.

Example client call:

```http
POST /v1/payments?merchant=merchant-42 HTTP/1.1
Host: billing.example.test
Content-Type: application/json
X-Client-Id: checkout-service-prod
X-Key-Id: hmac-key-2026-11
X-Timestamp: 1795800000
X-Nonce: WtKLd7FxTEYYGl8u6w-AaQ
X-Content-SHA256: <base64url-sha256-body>
X-Signature: <base64url-hmac>

{"amount":120000,"currency":"VND"}
```

In this example:

- `X-Client-Id` and `X-Key-Id` serve only as **registry lookup keys** before verification, and both are included in the signed data to prevent tampering.
- `Host` is not included in the canonical request; instead, server and client agree on a signed **fixed audience** `billing-api-prod`. The server takes the expected audience from service configuration and does not trust an arbitrary `X-Audience`.
- `X-Content-SHA256` is the SHA-256 over **all body bytes**, encoded as unpadded Base64URL; `X-Signature` is the HMAC-SHA256 using the secret corresponding to `hmac-key-2026-11`, with the same Base64URL rule.
- Strings in `<...>` brackets are placeholders that must be properly computed before sending the request. The timestamp is a fixed example; real requests must use the current time.

The canonical request has **11 lines**, UTF-8 encoded, separated strictly by LF (`\n`), with no trailing LF:

```text
HMAC-SHA256
v1
billing-api-prod
checkout-service-prod
hmac-key-2026-11
POST
/v1/payments?merchant=merchant-42
application/json
<base64url-sha256-body>
1795800000
WtKLd7FxTEYYGl8u6w-AaQ
```

The format consists of exactly 11 fields in order: algorithm, version, audience, client ID, key ID, method, raw target, Content-Type, body hash, timestamp, nonce. Both sides must use the same order and the same byte representation rules.

Canonicalization conventions of the sample contract:

- Method in uppercase ASCII (`POST`). Raw target is the path with query **as received at the verification boundary**, starting with `/`; preserve parameter order, percent-encoding, and distinguish `%2F` from `/` or `+` from `%20`.
- `Content-Type` only trims ASCII spaces/tabs at both ends; if absent, use the empty string. Do not allow signature-related headers to appear multiple times with ambiguous interpretation.
- Body hash uses the raw payload bytes before JSON parsing or re-serialization; this contract rejects `Content-Encoding` other than `identity`, preventing proxies from decompressing and altering signed bytes.
- Textual fields must have syntax and length limits, forbidding CR/LF characters. Nonce uses at least 128 random bits; timestamp is Unix epoch **seconds** in decimal digits. `X-Signature` must not sign itself in the canonical request.
- Clients must only send requests over HTTPS; the signed endpoint must be preserved through proxies/gateways, or verification must occur **before** the gateway rewrites signature-related content.

When implementing, define the canonical request as follows:

```text
join("\n", [
  "HMAC-SHA256", "v1",
  audience, clientId, keyId, method, rawTarget,
  normalizedContentType, base64urlSha256(bodyBytes),
  timestampSeconds, nonce
])
```

If an attacker only changes `X-Client-Id` to `another-client` while keeping the old signature, the HMAC will not match because the client ID is part of the canonical request. If they forward the entire signed request to a service with a different audience, the signature will also fail to match the canonical request built by the new service. Both guarantees also depend on the server using a **key bound to the right client/audience** and keeping the secret secure.

## 5. Java Model: Creating a Principal from Verified Data

A Java system can separate `ClientRegistry`, `HmacVerifier`, `ReplayStore`, and `AuthorizationService`. The following example is **Java pseudocode for the authentication flow**, where interfaces depend on the application's HTTP framework, secret manager, and nonce store:

```java
record ClientRegistration(
    String clientId,
    boolean active,
    Set<String> allowedAudiences,
    Set<String> scopes,
    Set<String> allowedTenants
) {}

record HmacCredential(
    String clientId,
    String keyId,
    byte[] secret,
    boolean active,
    Instant validFrom,
    Instant validUntil
) {}

record AuthenticatedClient(
    String clientId,
    String authenticatedWithKeyId,
    Set<String> scopes,
    Set<String> allowedTenants
) {}

// Dependent classes are abstractions provided by the application.
AuthenticatedClient authenticate(HttpRequest request) {
    HmacHeaders h = parseAndValidateUniqueHeaders(request);
    // HmacHeaders has clientId, keyId, timestamp, nonce,
    // contentSha256, and signature; none are trusted yet.

    long now = clock.instant().getEpochSecond();
    long timestamp = parseEpochSeconds(h.timestamp());
    if (timestamp < now - 300 || timestamp > now + 300) {
        throw new UnauthorizedException();
    }

    ClientRegistration client = registry
        .findClient(h.clientId())
        .orElseThrow(UnauthorizedException::new);
    HmacCredential key = registry
        .findCredential(h.clientId(), h.keyId())
        .orElseThrow(UnauthorizedException::new);

    if (!client.active() || !key.active()) {
        throw new UnauthorizedException();
    }
    if (!key.clientId().equals(client.clientId())) {
        throw new UnauthorizedException();
    }
    if (!client.allowedAudiences().contains(EXPECTED_AUDIENCE)) {
        throw new UnauthorizedException();
    }
    if (clock.instant().isBefore(key.validFrom())
            || !clock.instant().isBefore(key.validUntil())) {
        throw new UnauthorizedException();
    }

    // verify must check body hash and compute HMAC over
    // method, raw target, audience, clientId, keyId, timestamp,
    // nonce, Content-Type, body hash; compare MAC byte-for-byte.
    if (!hmacVerifier.verify(request, h, EXPECTED_AUDIENCE, key.secret())) {
        throw new UnauthorizedException();
    }

    // Atomically claim (clientId, keyId, nonce) in the shared store.
    // TTL must cover the entire window during which the request remains valid.
    if (!replayStore.claimOnce(
            client.clientId(), key.keyId(), h.nonce(), 610)) {
        throw new UnauthorizedException();
    }

    return new AuthenticatedClient(
        client.clientId(),
        key.keyId(),
        Set.copyOf(client.scopes()),
        Set.copyOf(client.allowedTenants()));
}
```

This snippet illustrates **trust decisions**, not a class you can immediately copy, compile, and deploy: interfaces, types, dependencies, and resource limit handling are not defined. Production code must explicitly address the following:

- **Proper HMAC verification:** use `Mac.getInstance("HmacSHA256")` and `SecretKeySpec` from the server-managed shared secret; use `MessageDigest.isEqual(expectedMac, suppliedMac)` to compare **MAC bytes** instead of early-exit string comparison. Validate signature format, length, and Base64URL encoding before decoding.
- **Never trust unverified data:** `clientId` and `keyId` initially serve only for lookup; the principal derives scopes/tenants from the server-managed registry after verification.
- **Key state at verification time:** the key belongs to the right client, matches the allowed audience per policy, and is within its validity period. Usage of a revoked key must be rejected, even if the HMAC signature cryptographically matches.
- **Nonce and timestamp:** the timestamp is **signed with** the request; the nonce must be fresh, sufficiently random, and stored atomically. With a policy allowing `±300` seconds skew, the lifetime of a nonce record from receipt should cover up to roughly 600 seconds; for example, a 610-second TTL provides a safety margin. Do not use a per-node local nonce cache.
- **Minimize error leakage:** responses for nonexistent credentials, bad MAC, or revoked keys are usually uniform `401` responses without internal details; controlled logs help operators diagnose issues. Rate-limit invalid requests.

### 5.1. Where Is the Authentication Context Used?

In Java Spring Security, after successful verification, the authentication filter can construct an `Authentication` with `principal` set to the immutable record from the registry and the corresponding `GrantedAuthority` instances. The filter must place the principal into the appropriate `SecurityContext` **only when verification has succeeded**. If a gateway is used for centralized verification, the backend must only trust an internal context created by the gateway over a protected channel; all principal headers sent by external internet clients must be stripped or rejected.

Do not confuse `Authentication.isAuthenticated() == true` in the framework with the HTTP library automatically protecting requests: the application must still actually verify the HMAC, credential state, audience, and replay before creating the authentication context.

## 6. Client Identity and Authorization: Two Different Questions

**Authentication:** “Does this request carry valid proof for the client identity `checkout-service-prod`?”

**Authorization:** “Is this authenticated client permitted to perform `payments:create` for `merchant-42` in the current billing environment?”

Suppose the registry has:

```text
clientId       = checkout-service-prod
allowedTenants = {merchant-42}
scopes         = {payments:create, payments:read}
```

The following requests lead to different decisions:

| Request | HMAC Signature | Registry Permissions | Outcome |
| --- | --- | --- | --- |
| Create payment for `merchant-42` | Valid | Has `payments:create`, correct tenant | Allowed if other business rules also pass. |
| Create payment for `merchant-99` | Valid | Not granted this tenant | `403 Forbidden`. |
| Delete all transactions of `merchant-42` | Valid | Does not have `payments:delete` | `403 Forbidden`. |
| Create payment for `merchant-42` with wrong HMAC | Invalid | Not evaluated | `401 Unauthorized`. |
| Replay identical signed request and already-used nonce | MAC proof still matches | Blocked at replay check | `401 Unauthorized` per sample policy. |

A client may be granted scopes at the registry level and still be further restricted by runtime data: resource owner, order status, quotas, anti-fraud policies, or end-user permissions. HMAC is only one authentication layer in the decision chain.

Note on the **on-behalf-of** model: if `checkout-service` calls `billing-api` on behalf of a user, the MAC only authenticates `checkout-service`. For billing to authenticate or trust a specific user, a separate mechanism to forward and verify user context must be designed (for example, a valid delegation token), avoiding treating a `userId` field inside JSON signed with the client's key as proof that the user logged in.

## 7. Preventing Identity Confusion Attacks

| Risk | Manifestation | Mitigation |
| --- | --- | --- |
| **Client ID spoofing** | Sending `X-Client-Id: admin-service` to gain higher privileges. | Only derive the principal from HMAC verification using the key belonging to that exact client ID. |
| **Swapping key IDs across clients** | Using B's key ID with A's client ID. | Registry looks up the `(clientId, keyId)` pair; HMAC signs both identifiers. |
| **Confused deputy / cross-tenant** | A valid client requests another tenant's resources. | Authorize against registered principal, resource, scope, and tenant. |
| **Cross-service replay** | Reusing a request meant for API A against API B. | Sign the audience; keys and policies bind strictly to the intended service/environment. |
| **Replay within timestamp window** | Resending an old request while the timestamp has not expired. | Random nonce, atomic storage, signed timestamp check. |
| **Shared secret compromise** | Attacker can sign new requests as a valid client. | Secret manager, least privilege, rotate/revoke; never log secrets. |
| **Shared secret reuse** | Multiple clients or environments share one key, preventing individual attribution. | Dedicated secrets per client/environment, separate key IDs and permissions. |
| **Spoofed principal headers from client** | Internet client sends `X-Authenticated-Client`. | Edge strips internal headers; backend trusts only the gateway over an identity-protected channel. |
| **Request modification via gateway** | Gateway alters URI or body after signing. | Verify at the trust boundary matching the contract; test raw target/body end-to-end. |
| **Multi-node clock skew** | Valid requests may be rejected or the replay window extended. | Clock synchronization, clear time window, and shared nonce store. |

A note on the trust model: because HMAC uses a **symmetric key**, both client and server know the secret. HMAC proof tells us “a party holding this key generated the signature” assuming the key is secure; it does not provide *non-repudiation* like a properly managed asymmetric digital signature. Attributing actions to individual humans requires other data and authentication mechanisms.

### 7.1. What Are Proxies/Gateways Allowed to Do?

Suppose the client signs:

```text
POST /public/v1/payments?merchant=merchant-42
```

The gateway rewrites it to:

```text
POST /internal/payments?merchant=merchant-42
```

If the backend builds the canonical request from the path **after** the rewrite, the signature will fail. There are two valid approaches if designed consistently:

1. **Verify HMAC at the gateway before rewriting.** The gateway passes the authenticated client principal to the backend over a channel with protected identity and integrity. The backend must not trust principal headers sent by external clients.
2. **Verify at the backend using original data preserved by a trusted gateway.** The contract must specify how to preserve the original raw request-target, prevent clients from spoofing internal headers, and handle unmodified body bytes.

Using `X-Forwarded-For` or source IP as client identity is the wrong goal: IPs can change due to NAT/proxies, and forwarded headers can be spoofed without a clear trust boundary. Using mTLS between the gateway and backend authenticates the **gateway**, but does not by itself prove external client identity if the gateway has not verified and securely forwarded the context.

## 8. Client Identity Lifecycle and Key Rotation

A typical operational lifecycle:

1. **Registration:** identify the system owning the client, the `dev/staging/prod` environment, audience, scopes, tenants, and point of contact. Generate a unique client ID and a **high-entropy random secret**, such as 256 bits for HMAC-SHA256.
2. **Secure provisioning:** deliver the secret over a secure provisioning channel; the client stores it in a secret manager or equivalent secrets management system. Never record secrets in repos, logs, tickets, or widely shared documents.
3. **Operation:** the client selects an active credential and signs requests per contract; the server verifies and builds the principal. Monitor signature errors, replays, expired credentials, and error rates by client ID/key ID without exposing secrets.
4. **Rotation:** issue a new `keyId` for the **same client ID**; the server temporarily allows both keys for a controlled period, the client switches signing to the new key; monitor remaining traffic on the old key and then disable the old key.
5. **Suspension/revocation:** if a client is compromised or no longer permitted to call the API, transition the client status to `SUSPENDED` or revoke credentials. Signatures using a revoked key must be rejected even if the HMAC is technically valid.
6. **Deregistration:** end the integration, remove permissions and keys once required retention periods expire; retain audit logs per policy without keeping unnecessary secrets.

Key takeaway: **rotation changes the credential, not the client identity**. Client permissions can be changed independently of rotation. If an application has two distinct security roles, such as a reconciliation service and a payout service, consider creating two separate client identities/credentials rather than giving one ID overly broad permissions.

## 9. Multi-Layer Testing of Client Identity

Each test case should record the **final principal** or confirm no principal was created; checking HTTP status codes alone is not enough.

| Test Case | Action | Expected Result |
| --- | --- | --- |
| Valid client, valid key, intact request, fresh nonce | Sign properly with `clientId` and `keyId`. | Server builds principal with the right `clientId` and permissions from the registry. |
| Swap `X-Client-Id` after signing | Replace `checkout-service-prod` with `admin-service`. | Rejected; no `admin-service` principal is created. |
| Use client A's key with client B's ID | Wrong key–client relationship lookup. | Rejected; never fall back to any arbitrary secret. |
| Change `X-Key-Id` after signing | Alter key-identifying metadata. | Rejected because key ID is signed. |
| Replay request from `billing-api-prod` to another audience | Change target server while keeping the signature. | Rejected because audience in canonical request differs. |
| Modify body or URI after signing | Alter `merchant`, path, or JSON body. | Rejected because MAC does not match. |
| Send same timestamp, nonce, and signature concurrently twice | Replay race across two instances. | Only one request successfully claims the nonce. |
| Perform rotation | Use old and new keys during overlap window. | Both map to the **same client ID** while valid. |
| Revoke old key | Reuse revoked key. | Rejected before creating a principal. |
| Valid signature, ungranted tenant | Request another tenant's data. | Principal is correct, but authorization returns `403`. |
| Spoofed `X-Authenticated-Client` header from the internet | Bypass HMAC or escalate privileges through gateway. | Header stripped/rejected; never replaces HMAC verification. |
| Proxy normalizes URI or body | Sign `%2F`, request arrives as `/`. | Signature mismatch detected or verification runs where original data is preserved. |

Also test duplicate `Content-Type` headers, missing signature headers, malformed Base64URL, overly short nonces, non-numeric timestamps, clock-skewed timestamps, abnormally large request bodies, nonce cache failures, and client lockouts between two requests.

## 10. Hands-on Exercise: Two Clients and One Payment API

Build a `POST /v1/payments` API with two pre-registered clients:

```text
checkout-service-prod
  audiences: [billing-api-prod]
  tenants:   [merchant-42]
  scopes:    [payments:create]
  keys:      [key-checkout-01]

reporting-service-prod
  audiences: [billing-api-prod]
  tenants:   [merchant-42]
  scopes:    [payments:read]
  keys:      [key-report-01]
```

Implementation requirements:

1. Provision **two distinct shared secrets**, stored in a secret store or secure configuration for the lab environment. Build requests with `clientId`, `keyId`, timestamp, nonce, and HMAC signature from the agreed canonical request.
2. Implement `ClientIdentityAuthenticator` that queries the registry by `(clientId, keyId)`; return `AuthenticatedClient` only when key, audience, MAC, and nonce are all valid.
3. Send a payment creation request using `checkout-service-prod` and confirm it has `payments:create`. Use `reporting-service-prod` to sign a similar request and verify it is rejected with **403**, even though the signature is valid.
4. Try swapping reporting's `X-Client-Id` header to checkout **without re-signing** and confirm the server rejects with **401**, never inferring identity from the header.
5. Add `key-checkout-02` and perform key rotation. Observe that `clientId` on the authentication context remains unchanged; after revoking `key-checkout-01`, all requests signed with that key are rejected.
6. Configure a gateway to rewrite `/public/v1/payments` to `/v1/payments`; determine where request verification should happen so raw target and body bytes are used consistently; also test sending the same nonce concurrently across two instances.

**Self-assessment questions:** If the HMAC is valid but the registry marks the client `SUSPENDED`, should a principal be created? If two clients share one secret, how can you revoke just one client? Why should client ID and key ID be signed in the canonical request? If `X-User-Id` appears in a signed body, is HMAC sufficient to authenticate that user? When a new key is issued for the same application, how should identity and scopes change?

Implementation mindset must stay consistent: **request claims identity → server selects registered credential → verify HMAC and prevent replay → build trusted principal → authorize by resource and tenant**. Designing this boundary cleanly allows an HMAC-based client–server model to both identify API callers and operate safely with multiple clients, multiple keys, and proxy/gateway layers.
