# Opaque Tokens and Self-Contained Tokens Such as JWT

OAuth 2.0 defines how a client receives and uses access tokens, but does not require access tokens to have a single format. An Authorization Server can issue **opaque tokens** (reference tokens whose contents carry no meaning to the recipient) or **self-contained tokens** such as JSON Web Tokens (JWTs), in which the token carries claims that a resource server can verify. These two representations lead to differences in token validation, permission revocation, caching, key operations, and system scaling.

For identity and access management systems, the choice should be based on real requirements: do APIs need to verify tokens locally or query the Authorization Server for the latest state? Do permissions change frequently? Does the system require near-instant revocation? Are APIs distributed across multiple services and network regions? Both opaque tokens and JWTs can protect APIs if properly issued, transmitted, verified, and managed.

## 1. How Do Reference Tokens and Self-Contained Tokens Differ?

An **opaque token** is a character string designed so that clients and resource servers cannot infer contents or permissions from the string itself. The Authorization Server holds the corresponding state server-side, such as which client was issued the token, which subject was authorized, which scopes were granted, when the token expires, and whether it remains active or has been revoked. When needing to know the status, the resource server typically calls an introspection endpoint.

A **JWT (JSON Web Token)** is a format for representing claims. A JWT access token self-contains information such as issuer, audience, expiration, client or subject, and granted permissions. If the token is signed according to an appropriate profile, the resource server can verify the signature using a trusted verification key per profile (typically a public key for asymmetric signatures) and check claims without calling the Authorization Server on every request.

| Criterion | Opaque token (reference token) | Self-contained JWT |
|---|---|---|
| Contents | Reference string; does not self-carry API-interpretable claims. | Carries header and payload containing claims; can be signed or encrypted. |
| Where state lives | Primarily at the Authorization Server or server-side data store. | Claims are packaged inside the token; revocation status may require additional mechanisms. |
| Common API verification method | Call introspection endpoint or look up state via an internal mechanism. | Verify signature and claims locally using trusted keys. |
| Revocation | Can take effect quickly when the API queries fresh state; caching can introduce delay. | Issued tokens typically remain verifiable until `exp`, unless a blocklist, introspection, or additional state check exists. |
| Network dependency | APIs often depend on connectivity to the introspection/state service. | Can verify locally once keys are cached; requires updating keys and policies. |
| Data exposed if token is read | The token string does not directly reveal claims. | Standard signed JWT payloads are readable; signing does not hide data. |

Opaque does not mean the token is encrypted. It simply means the recipient must not rely on the contents of the token string to interpret permissions. Nor is JWT synonymous with access token: JWT is a format usable for many purposes. OAuth 2.0 does not require every access token to be a JWT. Conversely, OIDC specifies that ID tokens are JWTs; the access token in an OIDC flow can still be opaque or JWT depending on the Authorization Server and profile used.

An access token sent as a bearer credential can be used by another party if stolen, whether it is an opaque token or a JWT. Being unreadable does not automatically make a token safer against replay. Both must be transmitted over TLS, protected at rest, scoped and time-limited, and kept out of URLs or logs.

## 2. How Do Opaque Tokens Work?

When a client exchanges an authorization code or uses another valid grant, the Authorization Server issues a token string. The server stores a mapping from the token to its state and granted permissions. The resource server receives the token in an API request and then sends the token to the introspection endpoint to query the Authorization Server.

A common flow:

1. The client receives an opaque access token from the token endpoint.
2. The client sends the access token to the API in the `Authorization: Bearer` header over TLS.
3. The resource server authenticates itself to the introspection endpoint per its authorized configuration.
4. The Authorization Server looks up the token and returns the result, typically containing an `active` field indicating whether the token is currently considered valid.
5. The resource server checks returned attributes such as issuer, audience, expiration, scopes, and subject per the system contract.
6. Only if the token is valid and holds appropriate permissions for the operation does the API process the request.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>AS: Exchange code / valid grant
    AS-->>C: Opaque access token
    C->>API: API request + Bearer token
    API->>AS: Introspection(token)
    AS-->>API: active + scope + aud + exp + subject...
    API->>API: Check status and permissions
    API-->>C: Allowed or denied result
```

Introspection is standardized in RFC 7662. A resource server must be authorized by the Authorization Server to call this endpoint; the endpoint should not be publicly open for anyone to probe tokens. Introspection requests are typically authenticated using the resource server's credentials. Responses may include `active`, `scope`, `client_id`, `username`, `sub`, `aud`, `iss`, `exp`, `iat`, `jti`, or other attributes depending on profile and policy.

The `active` field is a status signal determined by the Authorization Server. When `active` is `false`, the API must reject the token. When `active` is `true`, the API still needs to check audience, scope, subject, expiration, and resource-specific conditions. An active token does not mean the token has permission to call every endpoint.

### Advantages of Opaque Tokens

- The Authorization Server retains centralized control over state. When a token is revoked, subsequent introspection can return `active: false`.
- Claims and permission details are not directly embedded in the token string held by the client, reducing data exposure if the token is read.
- Server-side status or permission details can be updated without always reissuing a token carrying stale claims, depending on system design.
- Resource servers do not need to manage the issuer's token-signing key set if all state decisions go through introspection.

### Costs and Limitations

- Introspection adds a network round-trip and latency to the API processing path unless caching or an internal state mechanism is used.
- Resource servers depend on the availability, capacity, and connectivity of the Authorization Server/introspection service.
- If `active: true` results are cached too long, the API may continue accepting a token after it has been revoked.
- The introspection system must be scaled, monitored, and protected because it sits on the critical path of many API requests.

Opaque tokens are often suitable when centralized state control and rapid revocation are critical requirements, or when an organization wants to keep claim structures server-side. However, rapid revocation benefits are only realized when APIs check status frequently enough and caching is appropriately bounded.

## 3. How Do Self-Contained JWTs Work?

JWT is a JSON-based token format. In the common compact form, a JWS-signed JWT has three dot-separated parts: header, payload, and signature. The header and payload are Base64URL-encoded for data representation, not for secrecy.

Abbreviated structure example of a signed JWT (illustrative representation, not a real token):

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

The header may contain:

- `alg`: algorithm used to generate the signature.
- `kid`: key identifier so the verifier can locate the matching key in a trusted JWKS.
- `typ`: token type or profile if specified, such as `at+jwt` in the JWT Access Token Profile.

The payload contains claims. Common claims include:

| Claim | Meaning | Verification Notes |
|---|---|---|
| `iss` | Issuer that issued the token. | Must match the configured trusted issuer. |
| `sub` | Subject to which the token refers. | Can be a user or another subject depending on profile; do not infer solely from the claim name. |
| `aud` | Intended recipient of the token. | Must include the current API/resource server being called. |
| `exp` | Expiration timestamp of the token. | Reject expired tokens; a small clock skew may be permitted per policy. |
| `iat` | Timestamp when the token was issued. | Check reasonableness per profile and policy. |
| `nbf` | Timestamp before which the token is not yet valid. | Reject if the current time has not reached `nbf`. |
| `jti` | Token identifier. | Can be used for auditing or blocklists if implemented by the system. |
| `client_id` | Identifier of the client that requested the token in relevant access token profiles. | Used to enforce client policy when specified by the profile. |
| `scope` | Granted permission scopes. | API checks required scopes for the operation per issuer convention. |

A JWT with a valid signature allows the recipient to verify that contents were not modified since signing and were signed by the party holding the corresponding key. It does not by itself prove the holder is the logged-in user, does not automatically bind the token to a device, and does not make the token replay-resistant. If the token is a bearer token, anyone holding it can still attempt to use it within its lifetime and granted permissions.

### Signing vs. Encryption

JWS provides a signature or MAC to protect integrity and authenticate the source using a trusted key. With a JWS-signed JWT, anyone holding the token can usually Base64URL-decode and read the payload. Do not place passwords, client secrets, refresh tokens, or sensitive personal data into claims under the assumption that signing keeps them confidential.

JWE provides content encryption so that only a party with the matching key can read it. A system may use JWE directly or combine signing and encryption per profile. Even when using JWE, the recipient must still verify conditions regarding source, intended recipient, lifetime, and purpose according to the protocol. Encryption does not replace permission checks.

Compact signed JWTs typically have three parts; compact encrypted JWTs typically have five parts. Never count dots alone to decide whether a token is trustworthy. You must know the accepted profile and use an appropriate verification library.

## 4. Verifying JWT Access Tokens at the Resource Server

The resource server must know clearly which issuer issues tokens, which APIs are allowed to receive them, and which token profile is accepted. Merely decoding the payload and reading `sub` or `scope` is not verification. A baseline workflow includes:

1. **Select the accepted token profile.** Define under which contract the API accepts JWT access tokens; do not accept arbitrary JWTs.
2. **Fetch keys from a trusted source.** Use `jwks_uri` from the verified issuer's metadata. Do not fetch keys from arbitrary URLs in the JWT header such as `jku` or `x5u`.
3. **Check the algorithm.** Enforce an algorithm allowlist per configuration and profile; reject unexpected, weak, or unsupported algorithms. Do not let the token header dictate verification policy.
4. **Verify the signature.** Select the key matching `kid`, key type, key use, and algorithm; verify the signature over the exact token contents.
5. **Check issuer and audience.** `iss` must be a trusted issuer; `aud` must target the resource server/API processing the request.
6. **Check timestamps.** Verify `exp`, `nbf` if present, and `iat` per profile. Allow only small clock skew within defined limits.
7. **Check token type and permission claims.** Use `typ` or profile indicators when required; check required scopes, roles, or permissions for the operation.
8. **Apply additional policies.** Check account status, tenant, operation sensitivity, sender constraints, or revocation status if required by the architecture.

RFC 9068 describes the JWT profile for OAuth 2.0 access tokens, including the use of token type `at+jwt` and associated claims. Not every JWT issued across all systems follows RFC 9068; the API must know the profile committed to by the Authorization Server and verify according to that exact profile.

Do not use an OIDC ID token to call an API just because an ID token is also a JWT with a valid signature. ID tokens are issued for OIDC clients; access tokens are issued for resource servers. APIs must check audience and purpose to reject tokens meant for login clients.

## 5. Introspection vs. Local JWT Verification

Opaque tokens typically need introspection for the API to know their status; JWT access tokens can be verified locally if the API has trusted keys and a clear profile. This is a difference in how decisions are made, not a rule that JWTs can never be introspected or opaque tokens cannot have internal lookup mechanisms.

| Aspect | Introspection (common with opaque tokens) | Local JWT verification |
|---|---|---|
| Token status | Queries Authorization Server; can reflect latest revocation. | Based on signature and claims at verification time; does not automatically know newer revocation status. |
| Latency | Adds network overhead if uncached. | Typically low once keys are available. |
| Resilience during AS outage | May be impacted if the API has no valid cached result. | Can continue verifying with cached keys until key updates or other state checks are needed. |
| Permission changes | Can reflect changes on the next introspection. | Claims in an already-issued token do not change; a new token or additional state check is needed to reflect changes. |
| Key operations | API does not need to verify opaque token signatures itself. | Requires JWKS management, caching, and safe key rotation. |
| Risk points | Overly long caching delays revocation effect; endpoint is critical infrastructure requiring protection. | Tokens may remain valid until `exp`; verification or key-management bugs can impact multiple APIs. |

A system may also introspect JWT access tokens if it wants centralized status checks or revocation enforcement. Conversely, opaque tokens can be checked against an internal data store instead of calling a separate HTTP endpoint. What decides is the contract between the Authorization Server and resource server, not the token label.

### Caching Introspection Results

To reduce latency, resource servers may cache introspection results. Caches need short TTLs aligned with the API's risk level. For sensitive operations, fresher status checks or bypassing the cache may be needed. When the Authorization Server revokes a token, the API only learns of it on the next introspection after the cache expires or is invalidated.

If caching `active: false` results, an appropriate TTL is also needed to avoid retaining a denial state too long after an incident or mistake. Cache keys must be protected; never log raw tokens into logs or observability systems. Resource servers should use secure connections and dedicated authentication when calling the introspection endpoint.

## 6. Token Revocation and Permission Changes

### Opaque Tokens

The Authorization Server can mark a token as no longer valid in its state store. A resource server querying introspection will receive `active: false` once the change takes effect. This is an advantage when centralized revocation is needed, though when the API actually stops accepting the token still depends on caching, synchronization latency, and state service reachability.

### Self-Contained JWTs

A signed JWT cannot have its claims modified after issuance while keeping a valid signature. If a user is locked, scopes are reduced, or a session is revoked, APIs performing local signature verification can still accept the JWT until it expires unless the architecture includes an additional state check.

Ways to narrow this window include:

- Issuing short-lived access tokens and using refresh tokens to obtain new tokens while the session remains valid.
- Maintaining a denylist by `jti` or token identifier for cases needing early blocking; resource servers must check this list.
- Checking session, account, or permission-version state in a centralized store for sensitive operations.
- Using introspection or a revocation event/sync mechanism across resource servers when fast revocation is required.
- Rotating or revoking keys during a key compromise incident under an emergency procedure; this can affect many tokens and requires operational coordination.

Never revoke an entire signing key merely to log out a single normal user. Signing keys are typically shared across many tokens and sessions; key replacement is a broad-impact operation. Design revocation mechanisms per token, session, or subject, reserving key revocation for appropriate key-management or compromise scenarios.

RFC 7009 describes OAuth 2.0 Token Revocation. A client sends a token to the published revocation endpoint according to server authentication and rules. The endpoint acknowledging a revocation request does not mean every resource server has immediately stopped accepting the token; actual effect depends on token type and the API's state-checking mechanism.

### Refresh Tokens Are Not Access Tokens

Refresh tokens are sent by the client to the token endpoint to request new access tokens. Resource servers do not use refresh tokens for API calls and should not accept refresh tokens as bearer access tokens. A refresh token may be an opaque string or a provider-internal format; clients should treat it as a secret and use it strictly according to the contract with the Authorization Server.

For public clients, refresh token rotation or reuse detection reduces risk when a refresh token is copied. When a refresh token is revoked, the client can no longer refresh access tokens with it. Already-issued access tokens may still be accepted until expiration if the API lacks additional state checks.

## 7. Protecting Tokens Against Leakage and Replay

Both opaque tokens and JWTs can be bearer tokens. An attacker who obtains a token can use it within its permitted scope and lifetime. Key protections include:

- Transmit tokens only over TLS; never place access tokens, refresh tokens, or authorization codes in URLs, query strings, or loggable fragments.
- Never write full tokens into logs, traces, analytics, error reports, or support tickets. If correlation is needed, use a redacted digest or non-reusable identifier.
- Store tokens according to the application model: backends keep tokens server-side; mobile apps use OS secure storage; browsers consider BFFs and appropriate `Secure`, `HttpOnly`, `SameSite` cookies.
- Restrict scopes, audiences, and lifetimes; do not issue broader permissions than needed for the task.
- Protect refresh tokens even more strictly since they can mint new access tokens; apply rotation and revocation when compromise is suspected.
- For high-assurance systems, consider sender-constrained tokens such as mTLS or DPoP if supported by client, Authorization Server, and API.
- Validate tokens by exact type and purpose; do not accept ID tokens in place of access tokens.

### Common JWT Verification Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Decoding payload only without signature verification | Claims can be forged or tampered tokens accepted. | Use a trusted JWT library and verify the signature before using claims. |
| Accepting arbitrary algorithms from the token header | Can lead to weak algorithms or key/algorithm confusion. | Configure an allowlist of algorithms and key types on the API side. |
| Not checking `iss` | Accepts tokens from another issuer or tenant. | Match issuer exactly against trusted configuration. |
| Not checking `aud` | Tokens meant for another API or client are accepted in the wrong place. | Require audience to contain the current API identifier. |
| Ignoring `exp`/`nbf` | Expired or not-yet-valid tokens are accepted. | Validate timestamp claims and bound clock skew. |
| Fetching keys from token-specified `jku`/`x5u` | Attackers can point the API to keys they control or trigger SSRF. | Only fetch keys from trusted JWKS URIs in issuer metadata. |
| Treating every JWT as an access token | ID tokens or JWTs for other purposes can be used to call APIs. | Check profile, `typ`, audience, and purpose per contract. |
| Putting sensitive data in signed payloads | Anyone holding the token can read claims even without modifying them. | Include only necessary claims; use JWE if content confidentiality is truly needed and supported by the profile. |

## 8. Choosing Opaque Tokens or JWTs for a System

Neither format is superior in all cases. Choose based on how the system needs to control state, API scale, and operational requirements.

| Requirement | Opaque tokens often fit when | Self-contained JWTs often fit when |
|---|---|---|
| Early revocation | APIs can introspect frequently or use centralized state. | Paired with a denylist, introspection, or session check; otherwise, a window until expiration must be accepted. |
| Many distributed APIs | A high-availability introspection service exists and lookup latency is acceptable. | APIs need local verification across regions and public keys can be distributed securely. |
| Frequently changing permissions | The server can reflect updated permissions via introspection. | Old tokens retain old claims; short-lived tokens or supplementary state are required. |
| Minimizing claim exposure in tokens | Reference tokens do not directly expose claims to clients. | Claims must be minimized and signed payloads understood to be readable; encryption can be used if profile allows. |
| Availability during AS outages | Dependent on cache and introspection service. | Can continue verifying with cached keys within policy limits. |
| Key management | Resource servers do not need to verify opaque token signatures themselves. | Requires JWKS, caching, rotation, and key compromise procedures. |

Some architectures use opaque access tokens for external APIs to maintain centralized control, while using internal JWTs between trusted services. This combination is only safe when there are clear issuance boundaries, separate audiences, permission mapping policies, and independent verification workflows. Never turn a public API token into an internal token merely by forwarding it through an intermediary service.

### Selection Examples

**Payment service needing rapid permission revocation:** if a token is suspected of leaking, the system wants to block it immediately upon revocation. Opaque tokens combined with uncached or very short-cached introspection may fit. The resource server needs reliable connectivity to the introspection service and a contingency plan if that service is disrupted.

**Multiple APIs across network regions:** APIs need low-latency token verification and do not want to call the Authorization Server on every request. Short-lived JWT access tokens with distinct audiences, cached JWKS, and a rotation workflow may fit. If immediate revocation is required, add state checks or a revocation synchronization mechanism.

**User-facing web/mobile apps:** the client receives an access token per the OP/AS contract. The client should not depend on the access token's internal structure to make authorization decisions; the API/resource server verifies the token and enforces authorization. OIDC ID tokens are verified by the client to establish user identity, not used in place of access tokens.

## 9. Example Verification Flows for Both Token Types

Suppose a profile management app receives an access token from the Authorization Server. The profile API accepts only tokens intended for audience `https://api.example.net/profiles` with `profiles.read` permission.

If the token is opaque, the API sends the token to the introspection endpoint using the resource server's identity. The Authorization Server returns `active: true`, along with the matching audience and scope. The API additionally checks expiration and resource policies before returning the profile. If the token has been revoked, introspection returns `active: false` and the API rejects it.

If the token is a JWT access token, the API retrieves JWKS from the configured issuer, verifies the signature with the right key, and checks `iss`, `aud`, `exp`, token type, and scope. Only when all conditions pass does the API process the request. If the token still has a valid signature but the user's permissions were just revoked, the API only knows if the architecture has a denylist, introspection, session check, or other state-update mechanism; otherwise, the token may remain valid until `exp`.

Both cases require permission checks at the API. The difference is that opaque tokens typically query current status from the Authorization Server, while self-contained JWTs allow checking most information directly at the API using trusted keys and claims.

## 10. Principles to Remember

1. OAuth 2.0 does not require access tokens to be in JWT format; tokens can be opaque or self-contained.
2. An opaque token is a reference to server-side state; a JWT is a format carrying claims that can be verified using trusted signatures/keys.
3. Signed JWTs do not hide payloads. Base64URL is not encryption; do not place secrets or sensitive data in claims unprotected by appropriate encryption.
4. Introspection reports token status according to the Authorization Server; the API must still check audience, scope, and operation permissions.
5. JWT verification must check signature, algorithm, issuer, audience, expiration, token type, and permission claims per the agreed profile.
6. Self-contained JWTs do not revoke instantly on their own; short lifetimes or supplementary state mechanisms are required if early blocking is needed.
7. Opaque tokens can be revoked centrally, but overly long introspection caching also delays revocation effect.
8. Access tokens are for resource servers; ID tokens are for OIDC clients; refresh tokens are used only at the token endpoint.
9. Both opaque tokens and JWTs must be protected as bearer credentials unless sender-constraint mechanisms are in place.

When choosing a token format, determine who verifies the token, how fresh status checks must be, how often permissions change, whether the system is better equipped to operate introspection or key distribution, and how long a token may remain accepted after revocation. Those answers lead to the right decision between reference tokens, self-contained JWTs, or a hybrid architecture.
