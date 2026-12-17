# Token and Client Assertion Replay

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Threat Modeling** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, covering authorization codes, PKCE, scopes, access tokens and ID tokens, token validation, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This is protocol-level security knowledge applicable across multiple platforms. The content does not depend on Java, Spring, or Spring Security.

A replay attack occurs when an attacker intercepts a valid message or authentication proof and resends it to reuse already-granted privileges. In OAuth/OIDC, replay can target bearer access tokens, JWT client assertions, DPoP proofs, authorization responses, or impactful business requests such as payments and order creation.

Not every repeated use of an access token is a replay attack. Bearer tokens are intentionally designed for clients to send across multiple requests to a resource server during their validity window. The problem arises when an unauthorized party steals and uses a token, proof, or assertion—or when an impactful operation is unintentionally executed multiple times.

After this lesson, learners will be able to:

- Distinguish between bearer token replay, HTTP operation replay, and JWT client assertion replay.
- Identify assets, trust boundaries, attacker capabilities, and impacts for each replay type.
- Explain the limitations of bearer access tokens and how to shrink the exploitation window.
- Describe sender-constrained tokens using DPoP or mTLS.
- Validate JWT client assertions and prevent reuse using `jti`, `exp`, `aud`, and a replay cache.
- Design duplicate-execution prevention for business operations using idempotency keys and transaction deduplication.
- Build tests and incident response procedures when replay is detected.

## What Is a Replay Attack?

A valid message can be replayed if the system fails to bind it to single use, a specific client, a specific device/key, a point in time, or a specific transaction. An attacker does not necessarily need to decrypt or tamper with the content; merely copying and resending an acceptable message suffices.

General illustration:

```mermaid
sequenceDiagram
    participant C as Legitimate Client
    participant S as Server
    participant A as Attacker
    C->>S: Send valid credential/token
    S-->>C: Accept request
    Note over A,C: Attacker obtains a copy of token/proof/request
    A->>S: Replay copied message
    S-->>A: May be accepted if no anti-replay binding exists
```

Replay differs from token tampering. An attacker can replay verbatim a validly signed JWT, an unexpired assertion, or a previously sent request. The signature remains valid because the payload is unchanged; the system must additionally verify freshness, usage state, sender binding, or operation idempotency.

## Distinguishing Three Common Replay Types

| Type | Replayed Object | Primary Impact | Core Controls |
|---|---|---|---|
| Bearer access-token replay | Stolen access token | Attacker uses the token's privileges to call APIs until expiry/blocking | TLS, token protection, short lifetime, revocation, DPoP or mTLS sender constraint |
| JWT client assertion replay | Assertion JWT used to authenticate the client at the Token Endpoint | Attacker resends a leaked assertion to impersonate the client or obtain tokens | Unique `jti`, short `exp`, exact `aud`, replay cache, and signature verification |
| API operation/request replay | Previously sent business request | Repeated execution of payments, order creation, state transitions, or non-idempotent operations | Idempotency key, transaction ID, nonce, deduplication, and state controls |

Controls are not interchangeable. PKCE protects authorization codes; it does not prevent bearer access tokens from being replayed after issuance. Idempotency keys prevent duplicate operations; they do not prove the caller is authorized. `jti` inside a client assertion does not prevent repeated API requests.

## Threat Model: Assets, Actors, and Trust Boundaries

### Assets to Protect

- Access tokens, refresh tokens, and API access rights.
- Client assertions and private keys/secrets used to authenticate clients.
- DPoP private keys or mTLS certificates bound to sender-constrained tokens.
- Authorization grants, sessions, consents, and subject/actor identities.
- Business transactions: payments, orders, approvals, and account detail changes.
- Audit logs and replay caches used to detect/reject duplicate messages.

### Actors and Attacker Capabilities

| Actor | Potential Capabilities | Goal |
|---|---|---|
| Token thief | Extracts bearer tokens from logs, browser storage, memory, proxies, or devices | Use the token before expiry/revocation. |
| Eavesdropper or channel interceptor | Captures messages when TLS is misconfigured or an endpoint is compromised | Replay tokens/assertions/requests. |
| Malware on device | Reads tokens or invokes apps/keys using compromised privileges | Impersonate the legitimate client or craft new requests. |
| Insider or compromised service | Reads logs/secrets or calls APIs from a privileged trust boundary | Abuse permissions and obscure request origin. |
| Attacker holding client credentials | Uses leaked private keys/secrets or assertions | Authenticate as the client and request new tokens. |

The threat model must state explicitly what the attacker obtained. If the attacker possesses only the bearer token, sender constraints can block usage from another device. If the attacker controls both the device and the corresponding private key, DPoP/mTLS no longer offers the same guarantee as when the key remains protected.

### Trust Boundaries

```mermaid
flowchart LR
    subgraph Device[Device / Browser / Workload]
      C[OAuth Client]
      K[Tokens and private keys]
    end
    subgraph ASZone[Authorization Server]
      T[Token Endpoint]
      R[Replay cache / Grant state]
    end
    subgraph APIZone[Resource Server]
      V[Token + sender proof validation]
      I[Idempotency store]
      B[Business operation]
    end
    C -->|TLS: assertion or token request| T
    T <--> R
    T -->|Access token| C
    C -->|HTTPS: access token + proof if applicable| V
    V <--> R
    V --> I
    I --> B
```

Key boundaries include device/client to Authorization Server, client to resource server, TLS termination proxy to backend, and services to logging/caching systems. Tokens can leak at any link in the chain; transport encryption does not protect a token once an endpoint has received it.

## Bearer Access Tokens and Replay Risk

With a bearer token, any party holding the token can use it without proving possession of a corresponding private key. This makes bearer credentials convenient, yet makes token theft dangerous.

Example request:

```http
GET /api/invoices/INV-2048 HTTP/1.1
Host: api.example
Authorization: Bearer <access-token>
```

If an attacker obtains the token value, they can send an identical request from another machine. The resource server may accept it if the token is unexpired, matches issuer/audience, holds the required scope, and has not been revoked.

### Reducing Bearer-Token Replay Risk

- Enforce TLS across the entire transport path; never let tokens traverse unencrypted HTTP.
- Never place access tokens in URLs/query strings since URLs frequently appear in history, proxy logs, and `Referer`.
- Redact `Authorization` headers in application logs, tracing, APM, and error reports.
- Store tokens in protected areas; avoid storing long-lived credentials where untrusted JavaScript can read them.
- Keep access token lifetimes short commensurate with risk and granted privileges.
- Revoke grants/tokens upon suspected leakage; resource servers need introspection, denylists, or stateful mechanisms if blocking prior to `exp` is required.
- Narrow audiences, scopes, and per-resource permissions; a leaked token should never carry system-wide access.
- Consider DPoP or mTLS sender-constrained access tokens for high-assurance environments.

Seeing the same bearer token multiple times must not automatically be treated as proof of replay: legitimate clients reuse the same access token across normal API requests. Additional context—such as sender binding, geographic/device anomalies, velocity, targeted resources, and signs of credential leakage—is required.

## Sender-Constrained Access Tokens

Sender-constrained tokens bind token usage to a proof the client must possess, typically a private key or certificate. An attacker who steals only the token cannot easily use it from another client without the corresponding key/certificate.

Two common OAuth mechanisms are:

| Mechanism | Binds Token To | Proof on Request |
|---|---|---|
| DPoP (RFC 9449) | Public key represented by a thumbprint inside the token | Separate DPoP proof JWT per HTTP request, signed with the matching private key |
| mTLS certificate-bound access token (RFC 8705) | Client certificate used in TLS | Client proves possession of the certificate's private key during the TLS handshake |

Sender constraints do not neutralize attacks if the adversary steals both the token and the key/certificate. They mitigate replay of a copied token alone, while still requiring key protection and binding enforcement at the resource server.

## DPoP: Per-HTTP-Request Proof

Demonstrating Proof of Possession (DPoP) attaches a JWT proof to OAuth requests. The client signs the proof using its private key; the proof describes the HTTP method, target URI, and creation timestamp. When calling a resource server, the client sends both the access token and the DPoP proof.

A DPoP proof JWT typically contains:

- Header `typ: dpop+jwt`.
- Header `alg` set to an allowed asymmetric signing algorithm; never `none`.
- Header `jwk` containing the corresponding public key, never the private key.
- Claim `jti`: unique identifier for the proof.
- Claim `htm`: HTTP method.
- Claim `htu`: HTTP target URI per DPoP rules.
- Claim `iat`: proof creation timestamp.
- Claim `ath`: hash of the access token when the proof accompanies an access token to a resource server.
- Claim `nonce`: when the server requires a nonce to bind the proof to a recent challenge.

Conceptual header/payload example:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "...",
    "y": "..."
  }
}
```

```json
{
  "jti": "proof-91b7",
  "htm": "GET",
  "htu": "https://api.example/api/invoices/INV-2048",
  "iat": 1893452700,
  "ath": "base64url-sha256-of-access-token"
}
```

The example illustrates fields only; actual tokens must follow the structure, algorithms, and URI canonicalization rules in RFC 9449.

### DPoP Request to a Resource Server

```http
GET /api/invoices/INV-2048 HTTP/1.1
Host: api.example
Authorization: DPoP <access-token>
DPoP: <signed-dpop-proof-jwt>
```

When issuing a DPoP-bound access token, the Authorization Server binds the token to the public key, typically via the `cnf.jkt` claim. The resource server checks that the thumbprint of the key in the proof matches the token's binding.

### Resource Server Verification of DPoP Proofs

1. Validate the access token per profile: signature/introspection, issuer, audience, expiration, and status.
2. Verify the DPoP proof is a validly signed JWT; the algorithm is in the allowlist.
3. Verify `typ`, the public JWK, and that its thumbprint matches `cnf.jkt` in the access token.
4. Compare `htm` with the actual HTTP method.
5. Compare `htu` with the target URI per RFC 9449 rules; handle proxies/reverse proxies consistently to avoid URI mismatches.
6. Check `iat` falls within the acceptable time window.
7. Check `jti` has not already been accepted within the replay detection window.
8. Check `ath` binds the proof to the submitted access token.
9. If the server requires a nonce, verify the nonce is valid and not used out of context.
10. Proceed to API authorization policy only after all checks pass.

### Preventing DPoP Proof Replay

`jti` identifies the proof. The resource server can store a key pair consisting of the thumbprint and `jti` in a replay cache for as long as the proof could remain acceptable. If the exact same proof is resubmitted, the server rejects it.

Server-issued nonces can force clients to mint fresh proofs tied to a recent challenge. Nonces do not replace signature, `htm`, `htu`, `iat`, `jti`, or `ath` validation.

DPoP proofs are designed per request. Clients should not create one proof and reuse it across multiple requests or methods. If a proxy rewrites the URI/method before reaching the RS, components must agree on how the external URI is determined; never disable `htu` verification just to work around proxy mismatches.

### Limitations of DPoP

- If an attacker steals both the access token and the private key, they can sign fresh proofs.
- If the private key is stored where malware can invoke it, sender constraints may not block attacker actions on a compromised device.
- Replay caches must be adequately shared/synchronized across replicas; if each node maintains an isolated cache, the same proof could be accepted by another node.
- DPoP does not prevent duplicate business requests if a client signs two valid proofs for the same operation. API-level idempotency/transaction controls are still needed.

## mTLS and Certificate-Bound Access Tokens

Mutual TLS (mTLS) authenticates both server and client during the TLS handshake. OAuth mTLS per RFC 8705 can bind an access token to a client certificate. The Authorization Server issues a token containing a confirmation claim—typically `cnf` holding a certificate thumbprint such as `x5t#S256`.

The resource server checks:

1. The TLS client certificate is verified against the trust store/policy.
2. The connection's certificate matches the thumbprint bound in the access token.
3. The token is valid for issuer, audience, expiration, and status.
4. Scopes/permissions authorize the action on the resource.

If an attacker copies only the access token without the certificate's private key, they cannot complete a valid mTLS handshake. However, if the private key leaks or a TLS termination proxy forwards certificate identity insecurely, the binding can be broken.

### TLS Termination and Proxies

In architectures where a load balancer/API gateway terminates TLS, the backend RS does not directly observe the original client certificate. A trusted mechanism is needed to propagate certificate identity from the proxy to the backend:

- Trust only internal headers overwritten by an authenticated proxy; strip any same-named headers sent by clients.
- Protect proxy-to-backend connections with mTLS or controlled internal networking.
- Block callers from reaching backends directly to spoof certificate headers.
- Verify the thumbprint against the token binding, not merely the presence of a certificate header.

If the TLS termination chain cannot be secured, do not claim tokens are mTLS sender-constrained at the backend layer.

## JWT Client Assertion Replay

A client assertion is a JWT used by a confidential client to authenticate to the Authorization Server—for example, `private_key_jwt` at the Token Endpoint. An assertion is neither an access token nor an ID Token. It is short-lived proof that the client generated an authentication request.

A JWT client assertion typically includes these claims:

| Claim | Meaning | Authorization Server Check |
|---|---|---|
| `iss` | Issuer of the assertion; in client authentication, typically `client_id` | Must identify a registered client. |
| `sub` | Subject of the assertion; in client authentication, typically `client_id` | Must match the authenticating client per profile. |
| `aud` | Target Authorization Server/issuer receiving the assertion | Must match the server's published/configured audience per profile; reject arbitrary audiences. |
| `exp` | Expiration timestamp of the assertion | Must remain valid and within policy lifetime limits. |
| `iat` | Issuance timestamp of the assertion | Used to bound assertion age and enforce clock skew. |
| `jti` | Unique ID of the assertion | Used to detect already-used assertions. |

Illustrative payload example:

```json
{
  "iss": "orders-service-client",
  "sub": "orders-service-client",
  "aud": "https://identity.example",
  "iat": 1893452700,
  "exp": 1893452760,
  "jti": "assertion-3f9d8c"
}
```

The client signs the assertion with the private key matching its registered public key. The Authorization Server verifies the signature using trusted keys, checks client, audience, expiration, and replay status. `aud` must follow the Authorization Server's profile and metadata; never accept a broad audience or a different endpoint merely because it shares a domain.

### Why Doesn't an Assertion Signature Prevent Replay?

A signature proves the assertion was signed by the matching key and has not been altered. It does not prove the assertion has never been used before. If an attacker captures a signed, unexpired assertion, they can resend that assertion.

Accordingly, the Authorization Server must:

- Keep `exp` short—just long enough for a single client authentication attempt.
- Verify `iat` and bound clock skew.
- Require a unique `jti` per client/issuer within the validity window.
- Store accepted `jti` values into a replay cache atomically.
- Reject assertions whose `jti` has already been used.
- Bind the assertion to the exact client, audience, and endpoint.
- Protect private keys and maintain rotation/revocation procedures.

### Replay Cache for Client Assertions

A cache key can be constructed from the client ID and `jti`:

```text
replay_key = issuer_or_client_id + ":" + jti
```

Upon receiving an assertion:

1. Verify the signature and basic claims.
2. Check client/issuer/audience/`exp`/`iat`.
3. Perform an atomic insert-if-absent operation for the replay key with a TTL extending past `exp` plus accepted clock skew.
4. If the key already exists, reject the assertion as a replay.
5. If insertion succeeds, proceed with client authentication.

Cache writes must be atomic. If two concurrent requests arrive and both check "not exists" before writing, both could be accepted. An atomic insert-if-absent/unique-constraint primitive or equivalent is required.

Distributed replay caches must be shared across all Token Endpoint instances. If each instance uses an isolated cache, an attacker can replay the same assertion against another instance. When the cache/backend fails, the Authorization Server must fail closed for assertion authentication if replay protection cannot be guaranteed.

## Replaying HTTP Requests and Business Transactions

Even when tokens and assertions are well protected against replay, an API can still receive two valid requests for the same operation. For example, a client submits a payment command, times out before receiving the response, and retries.

This is not necessarily an attack: it may be a legitimate retry after a dropped response. However, if the API executes the action twice, the user can be double-charged or receive duplicate orders.

### Idempotency Keys

The client generates a unique idempotency key for a logical operation and resends that same key on retries. The server stores the key alongside the principal, endpoint/operation, payload hash, and outcome. Repeated requests with the same key and same payload return the stored result instead of executing again.

Example:

```http
POST /payments HTTP/1.1
Host: api.example
Authorization: Bearer <access-token>
Idempotency-Key: pay-2026-000184
Content-Type: application/json

{
  "account": "acct-72",
  "amount": 125000,
  "currency": "VND"
}
```

The server should bind the idempotency key to principal/client, operation, and payload hash. If the same key is reused with a different payload, return an error rather than treating it as the same transaction. Recording the key and executing business logic need proper transactions/locking so concurrent requests cannot simultaneously trigger side effects.

An idempotency key is not a credential and does not replace an access token. An attacker holding a valid token can still generate a new key to perform a different transaction if authorization policy permits. APIs still require authentication, authorization, rate limiting, and business state checks.

### Nonces, Timestamps, and Sequence Numbers

Depending on the business protocol, you can also use:

- Server-issued nonces accepted only once.
- Timestamps with narrow windows to reject overly stale requests.
- Monotonically increasing sequence numbers per device/session.
- Unique transaction IDs and valid state-machine transitions.

A timestamp alone does not stop replay within the allowed window; an attacker can resend requests inside that interval. Nonces/sequences require persisted used-state updated atomically. Clock skew, retries, and multi-node deployments must be accounted for.

## Combining Controls by Message Type

| Component | Controls | What to Verify |
|---|---|---|
| Authorization code | Short lifetime, single-use, PKCE, redirect URI binding | Code unused; client/redirect/verifier match transaction. |
| Bearer access token | TLS, storage protection, short lifetime, revocation | Token valid, audience/scopes match; token not revoked. |
| DPoP proof | Signature, `htm`, `htu`, `iat`, `jti`, `ath`, nonce | Proof bound to request/token/key and not replayed. |
| mTLS-bound token | TLS client certificate and `cnf` binding | Present certificate matches token thumbprint. |
| JWT client assertion | `iss`, `sub`, `aud`, `exp`, `iat`, `jti`, replay cache | Assertion matches client/AS, unexpired, and never previously used. |
| API operation | Idempotency key, transaction ID, nonce, state machine | Logical operation not yet completed, or return stored outcome. |

Never use a single global `jti` space across all object types without namespacing by issuer, client, key, or proof type. Replay stores must separate tokens, assertions, and proofs to prevent collisions and avoid retaining records longer than needed.

## Request Verification Flow at the Resource Server

For bearer tokens:

1. Extract the access token from the `Authorization` header over TLS.
2. Validate the token per profile: signature/introspection, issuer, audience, expiration, and token type.
3. Check revocation status if the architecture requires blocking prior to `exp`.
4. Evaluate scopes/roles and permissions on the target resource.
5. Execute the operation; for side-effecting operations, apply idempotency/deduplication.
6. Audit principal, action, resource, and decision; never log raw tokens.

For DPoP-bound tokens, add proof and token-binding verification before authorization. For mTLS-bound tokens, verify the certificate at the TLS boundary and check the token binding. Never accept a self-asserted DPoP header or certificate identity from a caller without cryptographic verification.

## Responding When Replay Is Detected

When evidence shows a token, assertion, or proof was replayed:

1. Identify the affected credential type, issuer, client, subject/actor, and resource servers.
2. Revoke tokens/grants or disable client credentials/private keys/certificates according to scope of impact.
3. If a private key leaked, rotate/revoke keys at the Authorization Server and update JWKS/trust stores; never merely delete one access token.
4. Block affected `jti`/fingerprints or grants in replay/revocation stores.
5. Inspect audits, token issuance logs, introspection logs, DPoP proofs, mTLS certificates, and request traces to determine timing and targets.
6. Check business side effects: duplicate payments, data modifications, orders, or privilege grants.
7. Reverse or reconcile duplicate transactions per business workflow; never delete audit evidence logs.
8. Identify the leakage source: browser storage, logs, proxies, devices, secret managers, CI/CD, or operations staff.
9. Recover with fresh credentials, run replay tests, and monitor post-incident.

Never rely solely on the number of times a token appears to draw conclusions. Cross-reference sender proofs, IP/device signals, request fingerprints, timestamps, resources, and business outcomes.

## End-to-End Example

A payment service uses `private_key_jwt` to authenticate with the Authorization Server and obtains a DPoP-bound access token. The service submits a create-payment command to the Payment API.

1. The client builds a JWT assertion with `iss`/`sub` set to the client ID, `aud` targeting the Authorization Server, a short `exp`, and a unique `jti`.
2. The Authorization Server verifies the signature, client, audience, expiration, and uses an atomic replay cache to reject already-used assertions.
3. The client receives a DPoP-bound access token. The token is bound to the client's public-key thumbprint.
4. When calling the Payment API, the client mints a fresh DPoP proof for the current method/URI containing `jti`, `iat`, and `ath`, and sends both token and proof.
5. The Payment API verifies the token, `cnf.jkt`, proof signature, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce if required.
6. The API checks payment permissions, account access, and limits. The request carries an idempotency key so a timeout retry never creates a second payment.
7. If an attacker copies only the access token without the private key, DPoP validation rejects the request. If the attacker copies a used assertion, the replay cache rejects the duplicate `jti`.
8. If an attacker compromises both the workload and its private key, the system treats the key as compromised, revokes/rotates keys, revokes grants, and investigates transactions.

This example shows how each layer mitigates a distinct replay vector: assertion replay at the Token Endpoint, token/proof replay at the Resource Server, and operation replay at the business layer.

## Common Mistakes and Mitigations

| Mistake | Consequence | Mitigation |
|---|---|---|
| Assuming a valid JWT signature prevents replay | Signed assertions/tokens can still be resent while unexpired | Use `jti`, short lifetimes, sender constraints, and used-state tracking. |
| Reusing bearer tokens across multiple APIs without audience checks | Stolen tokens can be used at multiple resource servers | Separate audiences/resources, minimal scopes, and token exchange as needed. |
| Checking only `exp` on client assertions | Unexpired assertions can be replayed repeatedly | Atomic replay cache keyed by client and `jti`; cap assertion age. |
| Keeping the replay cache only in a single node's memory | Attacker replays against a different node | Use a shared/consistent store or guaranteed routing; test multi-instance setups. |
| Including `jti` without persisting state | Cannot detect already-used assertions/proofs | Atomic insert-if-absent with appropriate TTL. |
| Reusing one DPoP proof across multiple requests | Proof can be replayed or fail method/URI checks | Generate a fresh proof per request; enforce `htm`, `htu`, `iat`, `jti`, `ath`. |
| Thinking DPoP protects when the private key is compromised | Attacker can mint new proofs | Protect keys, use hardware-backed storage where suitable, detect device compromise, and revoke bindings. |
| Trusting client-supplied certificate headers through a proxy | Attackers spoof identities if backends are directly reachable | Proxy overwrites headers, protect proxy-backend links, and verify thumbprints. |
| Using nonces/timestamps without storing used state | Requests can still be replayed inside the acceptance window | Replay cache/sequence tracking with atomic checks. |
| Treating idempotency keys as authentication | Unauthorized callers can submit fresh requests | Enforce authentication and authorization independently; keys prevent duplicate side effects only. |
| Blocking all repeated tokens | Legitimate clients fail since tokens are reused across API calls | Distinguish normal token reuse from proof/assertion/request replay; use supporting signals. |

## Testing Replay Defenses

A test plan should include:

- Resubmitting the same JWT client assertion with the same `jti`; the second request must be rejected.
- Sending two identical assertions concurrently to two Token Endpoint instances; only one request is accepted.
- Sending expired assertions, overly stale `iat`, or wrong `aud`; server rejects.
- Sending the same DPoP proof twice to the same RS and across two replicas; the replay is rejected.
- Changing HTTP method or URI while keeping the same DPoP proof; RS rejects on `htm`/`htu` mismatch.
- Swapping the access token while keeping the old proof; RS rejects on `ath` mismatch.
- Submitting a stolen bearer token without its matching DPoP key or mTLS certificate; RS rejects when sender-constrained.
- Resending a payment request with the same idempotency key; server executes only one transaction and returns a consistent response.
- Sending the same idempotency key with a modified payload; server rejects the conflict.
- Simulating replay store unavailability; system fails closed per policy.
- Inspecting logs/traces to confirm zero raw tokens, assertions, proofs, or private credentials appear.

Measure both false positives and false negatives. Too short a replay cache TTL allows replay after cache eviction; too long a TTL increases memory overhead and collision risk if IDs are reused. Tune TTLs to message lifetime, clock skew, and operational requirements.

## Key Principles to Remember

- Replay is reusing a valid message outside its intended context/single use; a valid signature alone does not prevent replay.
- Bearer access tokens may legitimately be used multiple times; repeated token appearances alone do not prove an attack.
- DPoP binds tokens to keys and per-request proofs; verify `cnf.jkt`, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce when required.
- mTLS-bound tokens bind to client certificates; preserve binding across TLS termination/proxies.
- JWT client assertions require profile-compliant `iss`, `sub`, `aud`, `exp`, `iat`, and `jti`; Authorization Servers use atomic replay caches to detect reused `jti` values.
- Replay caches must be shared or consistent across all instances handling the same message type; fail closed per policy when state cannot be verified.
- Idempotency keys and transaction deduplication prevent duplicate side effects; they do not replace authentication/authorization.
- Anti-replay requires protecting tokens, keys, channels, used-state tracking, and business logic; incident response must include revocation/rotation and side-effect auditing.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html)
- [RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523.html)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
