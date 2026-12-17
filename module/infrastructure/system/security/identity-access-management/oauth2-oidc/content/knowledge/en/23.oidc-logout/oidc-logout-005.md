# Back-Channel Logout and Logout Token Verification

A user may log into multiple applications backed by the same OpenID Provider (OP). When the login session at the OP ends, the applications (Relying Parties - RPs) need to know so they can close their corresponding local sessions. Back-Channel Logout allows the OP to send logout notifications directly to each RP's server-side endpoint without requiring the user's browser to participate.

This notification is carried in a Logout Token, which is a signed JWT. The RP must verify the token according to Back-Channel Logout-specific rules before invalidating sessions. This lesson covers endpoint registration, Logout Token structure, the verification workflow, and mapping notifications to application sessions. This is an OpenID Connect mechanism used for web apps, mobile backends, and services; specific implementations do not depend on a single language or framework.

## 1. Why Is Back-Channel Logout Needed?

In OIDC, the OP authenticates the user and issues an ID Token to the RP. After successful login, the RP usually creates its own local session, such as an application session cookie and a session record in a data store. The RP's session has a lifecycle independent of the session at the OP.

If the user logs out of the OP, merely deleting the OP's cookie does not automatically delete cookies or sessions at the RPs. The user may still be considered logged in at another application until the local session expires or the application re-checks status on its own. Back-Channel Logout adds a notification channel from the OP to the RP so the RP can terminate related sessions.

High-level flow:

```text
User             OP (OpenID Provider)          RP (Application)
  |                    |                           |
  |------ logout ----->|                           |
  |                    |                           |
  |                    |--- POST Logout Token ---->|
  |                    |                           |-- verify JWT
  |                    |                           |-- find session by sid/sub
  |                    |                           |-- invalidate session
  |                    |<----- HTTP response ------|
  |                    |                           |
```

The notification travels directly from the OP server to the RP server. The browser does not need to open each RP's logout page, and the RP cannot rely on browser cookies accompanying the request to identify the session. Therefore, the RP must store the association between the OIDC identity, the OP-provided Session ID, and local sessions right at login time.

Back-Channel Logout is especially useful when users have multiple applications, multiple devices, or when RPs cannot rely on browser redirect flows. This mechanism also enables the OP to notify session termination caused by policy or administrative actions. When a notification is sent depends on the OP's behavior and policies.

## 2. Registering the Logout Endpoint

The RP exposes an endpoint capable of receiving HTTP POST requests from the OP. In the OIDC client registration metadata, the RP declares `backchannel_logout_uri` as the URI receiving notifications. This URI must use HTTPS in production deployments and must route to the exact application receiving the notifications.

The RP may also declare `backchannel_logout_session_required`. This is a boolean value indicating whether the RP requires the OP to include the `sid` claim in the Logout Token to identify a specific OIDC session. If omitted, the default value is `false`. When the RP needs to terminate a specific login session among several sessions of the same user, requiring and storing `sid` enables more accurate mapping.

Illustrative client metadata example:

```json
{
  "client_id": "orders-web",
  "backchannel_logout_uri": "https://orders.example.com/oidc/backchannel-logout",
  "backchannel_logout_session_required": true
}
```

The OP sends notifications only to the registered URI for the respective RP. The RP must protect the endpoint as an interface receiving authentication-state-changing commands: restrict HTTP method, request size, timeout, and processing rate; never allow the endpoint to act as a path executing arbitrary logout actions before verifying the token.

The endpoint must be reachable from the OP's infrastructure. In systems with multiple environments or multiple OPs, each issuer must be bound to its corresponding trusted configuration and client ID. Never take arbitrary issuers, verification keys, or metadata addresses from request data to dynamically configure the endpoint.

## 3. How Does the OP Send the Logout Token?

When a logout notification is needed, the OP creates a Logout Token and sends it to `backchannel_logout_uri` via HTTP POST with `application/x-www-form-urlencoded` content. The form parameter is named `logout_token` and its value is the JWT.

Illustrative request example:

```http
POST /oidc/backchannel-logout HTTP/1.1
Host: orders.example.com
Content-Type: application/x-www-form-urlencoded

logout_token=eyJhbGciOiJSUzI1NiIsImtpZCI6Im9wLWtleS0yMDI2In0...
```

The RP reads the exact `logout_token` parameter, bounds input length, and processes the JWT per the Logout Token profile. Do not treat a POST request hitting the right URL as proof that the OP sent it; any client could attempt to call the endpoint if network access permits.

A Logout Token is a JWT signed by the OP. Per OIDC Back-Channel Logout, the token must be signed with JWS and may be encrypted with JWE. If an implementation uses nested encryption and signing, the RP decrypts the encryption layer per registered configuration and then must still verify the inner JWT's signature. Successful decryption does not replace signature verification.

## 4. Logout Token Structure

A Logout Token shares some claims with an ID Token, though its purpose is different. Required claims include `iss`, `aud`, `iat`, `jti`, and `events`. The token must contain at least one of the `sub` or `sid` claims, and must not contain the `nonce` claim.

The `events` claim must contain a member with the exact URI name `http://schemas.openid.net/event/backchannel-logout`; the value of that member is an empty JSON object. This member identifies the JWT as a Back-Channel Logout notification.

Illustrative payload example:

```json
{
  "iss": "https://login.example.com/",
  "aud": "orders-web",
  "iat": 1796383000,
  "jti": "logout-evt-7d9f2c",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  },
  "sub": "user-8f31a2",
  "sid": "op-session-3c19"
}
```

Meaning of key claims:

| Claim | Role in Logout Token | How the RP Uses It |
|---|---|---|
| `iss` | Identifier of the OP issuing the notification | Exact match against configured trusted issuer |
| `aud` | Client or clients receiving the notification | Confirm the token is intended for this RP |
| `iat` | Token issuance time, as a NumericDate | Check issuance time and limit staleness |
| `jti` | Unique identifier of the Logout Token | Detect and handle duplicate/replayed notifications |
| `events` | Declares the Back-Channel Logout event | Confirm the exact notification type |
| `sub` | User's subject at the issuer | Find the subject's sessions within issuer/RP scope |
| `sid` | Session identifier at the OP | Find local sessions bound to a specific OP session |
| `exp` | Expiration time, if issued | Reject expired tokens |

`sub` and `sid` are not arbitrarily interchangeable. `sub` identifies the subject within the issuer; `sid` identifies an OP session. If the token has `sid`, the RP can terminate the local sessions bound to that OP session. If only `sub` is present, the RP must apply a subject-based logout policy, usually terminating all local sessions of that subject within the respective RP and issuer scope.

Do not use `sub` alone as a global key. The same `sub` string from two different issuers can represent two different users. The identity key should include at least the `(iss, sub)` pair. Similarly, `sid` must be interpreted within the scope of the issuer that generated it.

## 5. Verifying the Logout Token

The RP may modify session state only after the Logout Token passes all mandatory verification steps. The following workflow is a verification chain; missing a critical step can cause the endpoint to accept forged or replayed notifications.

1. **Read the request safely.** Accept only the specified method and content type, extract `logout_token` from the form body, limit size, and reject malformed tokens.
2. **Select the trusted OP configuration.** Determine the expected issuer from RP configuration or client registration. Never use `iss`, `jku`, or URLs inside the token as a source of new trust configuration.
3. **Decrypt if JWE is present.** If the implementation receives encrypted Logout Tokens, decrypt using the RP's private key per allowed algorithms. Then proceed to verify the token's JWS signature.
4. **Verify signature.** Use the public key from the trusted issuer's JWKS, select the key by `kid` from the configured key set, and accept only algorithms in the allowlist. Reject invalid signatures, disallowed algorithms, or mismatched keys.
5. **Check issuer and audience.** `iss` must match the configured issuer exactly. `aud` must contain the current RP's `client_id`. If multiple audiences exist, apply additional `azp` validation rules aligned with OIDC verification rules and client policy.
6. **Check timestamps.** `iat` must be a valid NumericDate, not in the future beyond allowed clock skew, and not too old per the RP's notification acceptance window. If `exp` is present, reject expired tokens.
7. **Check identifiers and events.** `jti` must have a valid type and value; `events` must contain the exact Back-Channel Logout URI with an empty object value; the token must have at least `sub` or `sid`; the token must not contain `nonce`.
8. **Prevent replay.** Track processed `jti` values per issuer scope, with a retention period long enough to cover the window during which the token could be resent. Duplicate processing must be idempotent.
9. **Map sessions.** Use `(iss, sid)` or `(iss, sub)` along with the current client/RP to identify sessions to end. Never use claims before the signature and token checks have succeeded.

The RP must verify the data types of claims, not just the presence of claim names. For example, `iat` is a NumericDate, `events` is an object, and `sub` and `sid` are strings. Tokens missing required claims, containing `nonce`, having the wrong issuer, wrong audience, or wrong event must be rejected without altering user sessions.

Conceptual verification logic example:

```text
function handleBackchannelLogout(form):
    token = requireString(form["logout_token"])
    claims = verifyLogoutJwt(token, trustedIssuerConfig)

    require(claims.iss == configuredIssuer)
    require(configuredClientId in claims.aud)
    require(validIssuedAt(claims.iat))
    require(notExpiredIfPresent(claims.exp))
    require(validJti(claims.jti))
    require(validBackchannelLogoutEvent(claims.events))
    require(notPresent(claims.nonce))
    require(has(claims.sub) or has(claims.sid))

    if alreadyProcessed(claims.iss, claims.jti):
        return success

    invalidateMappedSessions(claims.iss, claims.sub, claims.sid)
    markProcessed(claims.iss, claims.jti)
    return success
```

This pseudocode illustrates order and conditions, not a complete JWT library. In production implementations, `verifyLogoutJwt` must perform signature verification using trusted issuer configuration, checking algorithms, keys, and required JWT/OIDC rules. Marking `jti` and invalidating sessions should be designed atomically or be safely recoverable when a step fails.

## 6. Linking `sid` and `sub` to Local Sessions

To handle Back-Channel Logout, the RP needs to store OIDC session data when the user logs in. At a minimum, the session record should link the issuer, subject, OP session ID if present, client ID, and the application's local session identifier.

Conceptual data structure example:

| Field Stored in RP | Purpose |
|---|---|
| `issuer` | Distinguish different OPs |
| `subject` | Link to the `sub` claim |
| `op_session_id` | Link to the `sid` claim if provided by the OP |
| `client_id` | Scope to the exact RP/client receiving notifications |
| `local_session_id` | Locate the application session to invalidate |
| `created_at` / `expires_at` | Manage lifecycle and clean up session data |

When validating the ID Token during login, the RP should store `sid` if the OP issues this claim. `sid` cannot be inferred from `sub`, because a single user can have multiple OP sessions across multiple browsers or devices. If the RP registers to require the session ID, the login workflow must ensure this value can be received and stored for accurate logout handling.

Common mapping rules:

- If the Logout Token has `sid`, find local sessions for that exact `(iss, sid)` in the current RP and invalidate them. If `sub` is also present, consistency with the stored subject can be checked.
- If the token has no `sid` but has `sub`, find and invalidate all local sessions of `(iss, sub)` belonging to the current RP per logout policy.
- If no matching session is found, treat it as a completed notification with no changes made. This keeps the endpoint safe when receiving duplicate notifications or for already-expired sessions.

A user may have multiple local sessions for a single OP session, such as multiple tabs or multiple device sessions of the application. The RP's session model must be clearly defined so a notification by `sid` closes all local sessions linked to it. Without `sid`, logout by `sub` has a broader scope and may close multiple sessions of the same user.

## 7. Session Invalidation and Impact Scope

Upon receiving a valid Logout Token, the RP should invalidate session state on the server side. Simply deleting a cookie in the browser is insufficient because Back-Channel Logout requests do not run in the browser and cannot directly delete cookies on the user's device.

Local processing steps may include:

1. Mark the session record as terminated or remove it from the active session store.
2. Invalidate local refresh tokens or credentials bound to the session if the RP manages them itself.
3. Clear authentication and authorization caches indexed by session or subject.
4. Ensure subsequent requests using the old session cookie are rejected server-side; at that point, the RP can ask the browser to delete the cookie.
5. Write a minimal audit event containing the issuer, identifier type used, processing timestamp, and outcome, without logging the raw Logout Token.

Back-Channel Logout ends RP sessions mapped to the notification. It does not automatically guarantee that issued access tokens are revoked across all resource servers. If an access token is still valid and an API verifies JWTs locally only, that API may continue accepting the token until expiration unless another revocation or state-check mechanism exists. Therefore, the system must coordinate logout with token revocation, introspection, token TTLs, and session management across related services per security requirements.

For mobile apps, a backend typically manages the app's sessions and tokens. A back-channel notification to the backend can invalidate the server-side session, though it cannot directly erase data or cookies residing on the device. The app must handle the invalidated session state on the next request or via another status synchronization channel.

## 8. Handling Duplicates, Concurrency, and Delivery Failures

Logout notifications may be resent due to timeouts, retries, or network issues. The RP must design the logout operation to be idempotent: processing the same notification multiple times causes no errors or out-of-scope side effects. The `jti` claim helps identify a specific Logout Token, though it is only useful when the RP persists processed state.

The replay store should use a composite key of issuer and `jti` to avoid collisions across OPs. The TTL of the replay record must be long enough to cover the token's acceptance window and notification redelivery window. If the same `jti` has already been processed, the RP can return a success response without re-running side effects.

Session invalidation and `jti` recording must be coordinated to avoid half-completed states. For instance, if the session was invalidated but replay recording failed, a resent request must still process safely. A shared database transaction can be used, or an internal retryable flow that can repeat safely without harmful side effects.

Do not assume notifications arrive in order. If a user logs back in immediately after an old session ends, a delayed old notification must not accidentally invalidate the new session. The safe approach is to map by specific `sid` when available, validate issuer and client, and use separate session identifiers rather than relying solely on `sub` when exact logout scope is required.

The endpoint needs reasonable processing timeouts. If session invalidation cannot complete due to a temporary data store error, the RP should return an appropriate error so the OP or delivery layer can apply its retry policy; do not report success before reaching the required state. If a valid notification arrives and no session is found, that is a case with nothing to invalidate and can be treated as success.

## 9. Protecting the Endpoint and Logout Data

A Logout Token is a message capable of terminating user sessions. The endpoint must verify the message and restrict impact before mutating state.

- **TLS and trusted sources:** Accept requests only over HTTPS; configure issuer, client ID, and JWKS from registered trusted sources. Never trust key addresses or issuers specified by the token itself.
- **Algorithm allowlist:** Accept only configured signing algorithms. Disallow `alg: none`, weak algorithms, or algorithm switching based solely on untrusted headers.
- **Full claim validation:** Verify `iss`, `aud`, `iat`, `jti`, `events`, `sub`/`sid`, `exp` if present, and the absence of `nonce`.
- **Replay protection:** Record processed `jti` values and enforce a time window for old tokens. Server clocks must be synchronized.
- **Impact scoping:** Invalidate only sessions belonging to the verified issuer, client, and identifiers. Never use `sub` or `sid` from an unauthenticated request to drive session deletion queries.
- **Resource limits:** Enforce limits on body size, request rate, verification time, and the number of sessions a single notification can affect.
- **No information leakage:** Responses should not reveal whether a user or session exists. Logs must not record JWTs, secret tokens, or unnecessary profile data.
- **Monitoring:** Track counts of valid notifications, invalid notifications, duplicates, JWKS errors, processing latency, and invalidated sessions using metrics free of sensitive data.

A JWT signature confirms the message was issued by the party holding the corresponding key; it does not by itself prove every request hitting the endpoint is safe. The RP still needs resource abuse protection, correct issuer configuration, and audience checks targeting itself.

## 10. Back-Channel Logout, Front-Channel Logout, and RP-Initiated Logout

OIDC has multiple logout coordination mechanisms. They differ in the initiator and notification channel:

| Mechanism | How It Works | Characteristics |
|---|---|---|
| RP-Initiated Logout | RP redirects or sends a request to the OP to end the OP session | User typically initiates logout from the currently used app |
| Front-Channel Logout | OP uses the user's browser to load or redirect to RPs' logout endpoints | Dependent on browser and browser cookie/tracking policies |
| Back-Channel Logout | OP sends an HTTP POST directly to the RP's server endpoint | No browser involvement required; RP verifies the Logout Token |

Mechanisms can be combined. For example, a user clicks logout at one RP, the RP initiates logout at the OP; the OP then sends Back-Channel Logout to RPs holding related sessions. Each RP verifies the Logout Token and invalidates its local session.

Redirecting the browser to a logout page should not be viewed as proof that all RPs closed their sessions. Similarly, receiving Back-Channel Logout does not mean the OP cleared all tokens or local data on the device. Each component must manage the exact state it owns.

## 11. Scenario Example

An employee logs into an admin portal and a reporting tool via the same OP. Both RPs store `(iss, sub)` and `sid` received from the ID Token. When the employee logs out of the OP, the OP sends a separate Logout Token to each RP's registered endpoint.

At the admin portal, the RP verifies the signature, issuer, audience, timestamps, `jti`, event claim, and absence of `nonce`. It then locates sessions with the matching `sid` and invalidates them. At the reporting tool, the RP follows the same workflow using its own client ID and session store. The two RPs do not share session cookies, yet both can terminate their local sessions based on verified notifications.

If the reporting tool receives the same Logout Token a second time due to a retry, it recognizes `(iss, jti)` was already processed and returns success without repeating side effects. If the session had already expired before the notification arrived, there is no active session to close. If the OP only sends `sub` without `sid`, the RP applies its policy to terminate sessions belonging to that subject within its client scope.

## 12. Implementation Checklist

Before enabling Back-Channel Logout, the development team should confirm:

- [ ] RP registers the exact `backchannel_logout_uri` and configures `sid` requirements appropriately.
- [ ] RP stores `iss`, `sub`, `sid` (if present), client ID, and local session identifier at login.
- [ ] Endpoint accepts HTTP POST with `logout_token` in the form body over HTTPS.
- [ ] Logout Token is decrypted if needed and its signature is always verified using trusted issuer keys.
- [ ] RP checks `iss`, `aud`, `iat`, `jti`, `events`, `sub` or `sid`, `exp` if present, and ensures `nonce` is absent.
- [ ] RP restricts algorithms, validates data types, and never fetches keys from arbitrary URLs in the token.
- [ ] `jti` is used for replay detection; logout processing is idempotent.
- [ ] Sessions are looked up by issuer plus `sid` or `sub` within the RP's scope; notifications cannot delete sessions of other issuers/clients.
- [ ] Local sessions are invalidated on the server side; old cookies are rejected on subsequent requests.
- [ ] Policies cover delayed tokens, duplicate notifications, session store errors, and retries.
- [ ] The team understands that logging out RP sessions does not automatically revoke all issued access tokens.
- [ ] Logs and metrics do not store Logout Tokens or sensitive data; the endpoint has rate limiting and monitoring.

Back-Channel Logout enables RPs to learn that an OIDC session has ended without needing the user's browser. The security value of this mechanism depends on complete Logout Token verification, accurate mapping of `sid`/`sub` to local sessions, and safe handling of duplicate or delayed notifications.
