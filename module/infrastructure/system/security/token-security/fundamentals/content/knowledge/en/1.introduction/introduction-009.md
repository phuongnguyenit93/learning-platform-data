# How Tokens Help Reduce Server-Side State

In a system with login, **server-side state** is the data the server must maintain to know who a request belongs to and whether that login session is still valid. Under traditional session management, the client sends a `session_id`; the server must look up the corresponding session record to identify the user. As the number of users and application servers grows, the system must maintain or share these records.

**Self-contained, digitally signed access tokens** can reduce the state needed *for authentication*: the token carries the necessary information and each API can verify the signature and validity conditions without looking up a separate session for every request. This is a conditional architectural choice, not an inherent property of every token. In particular, using JWTs does not eliminate business state, the need to check current permissions, or the token revocation problem.

After this lesson, you should be able to distinguish login session state from business state, explain why certain access tokens can be verified locally, and choose among JWTs, opaque tokens, and sessions based on actual security requirements.

## 1. Where Does Login Session State Live?

Suppose a user logs into a sales application. In a **server-side session** model:

1. The server authenticates the account and generates an unpredictable session ID, such as `sid_a7f...`.
2. The server stores a record mapping `session_id -> user_id, expiry, status, ...` in memory or a shared store like Redis.
3. The browser holds `session_id`, typically in a securely configured cookie.
4. On every API call, the server looks up the session record, checks its status, and identifies the user.

```text
Client                            API                           Session store
  |--- Cookie: session_id -------->|                                  |
  |                                |--- look up session_id ---------->|
  |                                |<-- user_id, status --------------|
  |<--- result --------------------|                                  |
```

This is a valid model and is often very convenient when immediate session invalidation is needed. However, the API needs access to the session manager (or an equivalent cache). If sessions reside only in a single instance's memory, requests may fail when routed to another instance; using a shared session store solves consistency at the cost of an operational dependency.

Understand the term **state** accurately: the orders database, account balances, transaction statuses, or authorization policies are business state and still exist regardless of whether the system uses sessions or tokens. Here, what can be reduced is *the session record the API must query to authenticate each request*.

## 2. How Do Self-Contained Tokens Reduce Session Lookups?

Consider a system with an **Authorization Server** issuing access tokens and multiple **Resource Servers** serving APIs. After the user is authenticated, the Authorization Server issues a JWT access token signed with a trusted key.

A standard JWT consists of three Base64url-encoded parts `header.payload.signature` separated by dots. The payload may contain **claims** such as:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1760000000,
  "exp": 1760000300
}
```

This is only a payload example, **not a usable token**. `iss` is the issuer, `sub` is the subject, `aud` is the API permitted to accept the token, `scope` describes granted permission scope, and `iat` and `exp` are issuance and expiration times (Unix timestamps, in seconds). A `jti` claim may be added as a token identifier when individual tracking or revocation is needed.

With asymmetric signing, the Authorization Server keeps the **private key** to sign; Resource Servers use the exact issuer's **public key** to verify. Consequently, Resource Servers do not need to store a separate record for every issued access token. Public keys and trust configuration still must be managed, typically via cached JWKS and key rotation mechanisms.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Authorization Server
    participant R as Orders API
    C->>A: Login / complete OAuth flow
    A-->>C: Signed, short-lived access token
    C->>R: GET /orders + Bearer access_token
    Note over R: Verify signature, iss, aud, exp, scope
    R-->>C: Authorized data
```

Upon receiving each request, the Orders API can validate the token **locally**: verify the signature under an allowed algorithm and trusted issuer's key; verify `iss`, `aud`, `exp`, and `nbf` if present; then enforce endpoint policies with the appropriate `scope`/claims. If all conditions pass, the API has basic identity info without calling back to the Authorization Server or querying a session on each request.

Example request sent to the API:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
```

This flow reduces lookups *for token authentication* only. If the API must verify which orders a user still owns, which specific resources they may act upon, or whether the account was locked right now, it may still need to query current data.

## 3. Not Every Token Makes an API Stateless

**Token** is a credential carried by a client; **JWT** is a token format; **access token** and **refresh token** refer to intended purpose. These concepts are not interchangeable.

| Mechanism | What does the client carry? | How does the API typically verify it? | State and revocation capability |
|---|---|---|---|
| Server-side session | Session ID containing no user data | Look up session record | Requires session state; easy to invalidate record immediately |
| Self-contained, signed JWT access token | Claims and signature | Verify signature, expiry, issuer, audience, and permissions locally | No per-token record needed for authentication; hard to revoke individual tokens early without extra mechanisms |
| Reference-style opaque access token | String whose content cannot be inferred | Check status at the Authorization Server via introspection or a trusted token store | Usually requires state/lookup; better suited for centralized control and revocation |
| Refresh token | Credential allowing requests for new access tokens | Authorization Server checks upon token exchange | Usually requires state to manage lifecycle, rotation, and reuse detection; never sent to business APIs |

An opaque string **does not prove validity on its own** simply because it is called a token. In the standard model, the Resource Server needs introspection or an equivalent lookup mechanism. Caching introspection results can cut network calls, yet introduces a delay when a token has been revoked. Conversely, JWTs can also be checked against a revocation list or database; using JWTs does not by itself guarantee a completely stateless system.

In OAuth 2.0, the Authorization Server issues access tokens for clients to call Resource Servers; **the access token format is chosen by the system**, not required to be JWT by default. In OpenID Connect (OIDC), the **ID token** proves identity authentication results to the client as the proper recipient; ID tokens should not be substituted for access tokens to call APIs. Resource Servers must accept only tokens intended for them, especially via the `aud` claim when the token is a JWT.

## 4. When Are State-Reduction Benefits Truly Significant?

Consider a service with many API instances behind a load balancer. If every request had to fetch a session from a shared store, the system would have to manage lookup traffic and that store's availability. With valid, self-contained JWT access tokens, each instance can verify locally using trusted, cached public keys; there is no need to pin users to one instance or read a session on every call.

Benefits are typically clear when these conditions hold:

- **Multiple APIs or instances must authenticate independently:** Resource Servers trust the same issuer and have a secure way to update verification keys.
- **Short-lived access tokens:** the system accepts that permission info inside a token may be slightly stale during the token's lifetime.
- **Immediate revocation of every access token is not mandatory:** short lifetimes and refresh token controls meet the chosen risk tolerance.
- **Minimal and stable claims:** the API can make basic authorization decisions from verified `sub`, `aud`, `scope`, or claims without reconstructing a login session.

For example, the Authorization Server issues a token for `orders-api` with `scope=orders:read` and a 5-minute lifetime. During those 5 minutes, multiple Orders API instances can verify the token independently. The 5-minute figure here is only **a configuration example**, not a mandatory lifetime for every system; lifetimes must reflect risk, user experience, and token renewal mechanisms.

The trade-off is that if an administrator revokes a user's permissions after 2 minutes, an API verifying JWTs solely locally may keep accepting the old claims until the token expires. If business requirements demand permission changes take effect immediately, the API must add a current-state check or adopt a centralized control mechanism.

## 5. Trade-Offs Between System Scaling and Session Control

### 5.1. Revocation Before Expiration

With sessions, the server can delete or invalidate the session record. With opaque tokens introspected on every call, the Authorization Server can report the token is no longer `active`. With locally verified JWTs, a signed token can continue validating successfully until `exp`, even after the user clicks logout on the client.

Approaches depending on requirements:

1. **Short-lived access tokens:** limits how long an attacker can use a leaked access token, though it does not immediately revoke an already-issued token.
2. **Revoking refresh tokens and using refresh token rotation:** stops issuing future access tokens; the Authorization Server maintains necessary state to invalidate the refresh token chain or detect reuse of old tokens.
3. **Denylist by `jti` or token/user version:** Resource Server performs an extra status check before accepting; trades away part of the stateless benefit.
4. **Introspection or current-permission checks for sensitive actions:** accepts lookup cost to obtain near-real-time state; requires defining cache policy and revocation latency.

Rotating out a signing key can invalidate an entire group of tokens, yet carries a wide blast radius and is unsuitable for logging out individual users.

### 5.2. Stolen or Replayed Tokens

A **Bearer** access token means anyone holding a valid token can use it within its permission scope and lifetime. A signature protects against content tampering, **not against token copying**. `jti` also does not block replay on its own; it only helps when the system has a mechanism to recognize and reject repeat uses.

Foundational controls are using HTTPS, restricting audience/scope, shortening access token lifetimes, protecting token storage locations, avoiding putting tokens in logs or URLs, and revoking/rotating refresh tokens. In higher-assurance systems, sender-constrained tokens such as DPoP or mTLS can be used to reduce reuse of leaked tokens, though they require proper protocol implementation and verification.

For browsers, evaluate the specific client model. `HttpOnly; Secure; SameSite` cookies can reduce the risk of JavaScript reading tokens, though if cookies are automatically sent in requests, proper CSRF protection must still be designed. Storing access tokens in JavaScript (especially persistent storage like `localStorage`) increases the impact if the app suffers XSS. No single token storage location is optimal for all architectures; **refresh tokens** require stricter protection because they can mint new access tokens.

### 5.3. Checking Trust Boundaries Properly

Never trust a payload simply because it is readable or looks like JSON. Standard JWTs are **signed, not encrypted**; anyone holding the token can usually read claims. Avoid placing passwords, secrets, or unnecessary personal data in the payload.

At a minimum, the Resource Server must:

- Verify the signature using a key tied to a **trusted issuer**; restrict accepted algorithms via server configuration rather than taking the token's `alg` value as sole authority.
- Check exact `iss`, `aud`, `exp`, and `nbf` if used; handle clock skew within small, deliberate bounds.
- Match granted `scope` or permissions to the actual operation and check permissions on **specific resources** when needed. `orders:read` does not automatically allow reading someone else's orders.
- Reject wrong-type, wrong-audience, expired, invalid-signature, or revoked tokens according to designed policy.

Conceptual logic example—use maintained, properly configured JWT/OAuth libraries instead of implementing cryptographic algorithms yourself:

```text
receive Bearer access_token
→ verify signature using trusted configured key/algorithm
→ check iss == expected issuer
→ check aud includes orders-api
→ check time validity (exp, nbf if present)
→ check endpoint scope, e.g., orders:read
→ check user has permission for the requested order
→ allow or deny
```

## 6. Example of a Token Lifecycle in a Real-World System

Suppose an ordering app has an Authorization Server, an Orders API, and a user browser:

1. The user completes login/OAuth flow. The client receives an access token **targeted at `orders-api`** and, if client/flow permits, a refresh token per security policy.
2. The client calls `GET /orders` with the access token. The Orders API verifies the signature and claims, then checks permission to view the order list. No separate login session lookup is needed on each request.
3. The access token expires. The client executes the refresh token exchange at the Authorization Server; the server checks refresh token status and may issue a new refresh token while invalidating the old one via rotation.
4. The user logs out. The client clears its local credentials and the app revokes the associated refresh token/session. **Already-issued JWT access tokens may remain valid until `exp`**, unless the system implements additional revocation checks.
5. If reuse of an old refresh token is detected, the Authorization Server may treat this as a sign of exposure and invalidate the associated token family per policy.

This example shows a design that can maintain **less state at the Resource Server** while still keeping **state at the Authorization Server** to manage refresh tokens, login sessions, or revocation. This is a common blend of scalability and risk control.

## 7. Choosing a Mechanism Based on Requirements

| Design question | Consideration direction |
|---|---|
| Does each API need to operate independently at high instance counts, tolerating briefly stale permissions? | Self-contained, short-lived, signed JWT access tokens with strict claim verification can reduce authentication lookups. |
| Must a session/token be blocked immediately when an account is locked or permissions are revoked? | Centralized sessions, introspected opaque tokens, or JWTs paired with revocation status checks. |
| Do multiple APIs receive tokens with different permissions? | Issue tokens with exact `aud` and `scope`; each Resource Server must independently check audience and permissions. |
| Need long login durability while keeping access tokens short-lived? | Use refresh tokens appropriately with protection/rotation/revocation at the Authorization Server. |
| Just swapping a session ID for an opaque token and still querying the database every time? | You do not meaningfully reduce authentication state simply by renaming the credential. |

**Conclusion:** Tokens reduce server-side state most clearly when **self-contained access tokens can be verified locally**, allowing multiple Resource Servers to handle requests without a per-token session record. JWTs, opaque tokens, access tokens, and refresh tokens must be distinguished by **format, purpose, and verification method**. Choosing a mechanism must align with requirements for revocation, permission updates, stolen-token defense, and the OAuth 2.0/OIDC trust model.
