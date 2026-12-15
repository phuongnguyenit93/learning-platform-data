# Token Revocation Endpoint

## Learning Objectives

In the **Revocation** chapter of the **Token Security Fundamentals** module, the **token revocation endpoint** is an interface of the **Authorization Server (AS)** that allows an OAuth Client to notify it that an access token or refresh token **should no longer be used**. The foundational specification is **RFC 7009 — OAuth 2.0 Token Revocation**.

The hardest part of this topic is not simply sending an HTTP POST. You must distinguish **revoking a token at the AS**, **whether the Resource Server (RS) can observe that state**, **revoking the authorization grant**, **logging out a session**, and **the lifecycle of already issued tokens**. If an API only verifies a JWT signature and the `exp` field, a successful revocation request at the AS **does not automatically** cause that JWT to be rejected immediately at the API.

After this lesson, you will be able to:

1. Describe the role of the **revocation endpoint** and distinguish it from the **token endpoint**, **introspection endpoint**, and **OIDC logout**.
2. Construct an RFC 7009-compliant request using **HTTP POST** with `token` and `token_type_hint`, accompanied by appropriate OAuth Client authentication.
3. Explain why RFC 7009 returns **HTTP 200** for both successfully revoked tokens and invalid/non-existent tokens, once the required checks have passed.
4. Distinguish the scope of impact when revoking a **refresh token**, **access token**, **token family**, or **authorization grant**, or when disabling a **client credential**.
5. Analyze revocation of **opaque tokens** using centralized state/introspection and **JWT access tokens** using TTL, a denylist, or state checks.
6. Design strategies for **caching, propagation, concurrency, retries, refresh rotation, and handling stolen/replayed tokens**.
7. Implement Java/Spring Security examples, test Client authentication failures and wrong owner/tenant/scope cases, and handle logout or application disconnection.

## 1. What Is Token Revocation?

In OAuth 2.0, an **access token** grants a Client permission to access a Resource Server within an approved scope and lifetime. A **refresh token** gives the Client the ability to request a new access token from the Authorization Server if the grant and policy remain valid.

When a user disconnects an application, a device is lost, or a Client wants to relinquish permissions it no longer uses, simply **deleting the token from the Client's memory** is insufficient if a copy of the token is still held elsewhere. Token revocation is the mechanism for **notifying the AS to invalidate a token** under the OAuth contract.

~~~text
User:                user-123
Client:              spend-insights-web
Authorization Server: https://auth.example.test
Resource Server:      orders-api
Grant:                user consents to orders:read

Access token A:       token used to call Orders API, 10-minute TTL
Refresh token R:      credential used to obtain a new access token

User selects "Disconnect":
  -> Client/AS processes revocation of R and the related grant
  -> May need to revoke A or check status at the RS
  -> Client deletes local tokens/session
~~~

**The term "revoked" must always be tied to a specific subject and enforcement level.** Marking token R as revoked at the AS does not by itself prove that every copy of access token A is immediately rejected by all Resource Servers.

### Token Revocation vs. Natural Expiration

| Mechanism | Trigger | Meaning |
|---|---|---|
| **`exp`/TTL expiration** | The clock reaches the token's expiration time. | The token is not accepted after expiration, subject to clock-skew policy. |
| **Token revocation (RFC 7009)** | The Client sends the token to the AS to request invalidation. | The AS invalidates the token/related grant according to its policy and supported capabilities. |
| **Grant revocation** | The user/admin/AS cancels the underlying authorization. | New tokens can no longer be issued based on the canceled grant. |
| **Refresh-token rotation** | Each use of a refresh token issues a new token and invalidates the previous one. | Reduces the abuse window of a copied token; reuse can trigger family revocation. |
| **JWT signing key revocation** | The AS signing key is compromised or distrusted. | Affects all JWTs signed by that key, potentially broader than a single user/Client. |
| **Logout** | Ends the user's session at the Client or OP. | Not automatically equivalent to revoking all OAuth tokens. |

## 2. Who Calls the Endpoint and Who Must Verify?

### Roles

| Role | Example | Responsibility |
|---|---|---|
| **Resource Owner** | `user-123` | May request permission removal through a connected-apps management UI. |
| **OAuth Client** | `spend-insights-web` | Stores tokens securely, calls the revocation endpoint for tokens belonging to the Client, and clears local state. |
| **Authorization Server (AS)** | `auth.example.test` | Authenticates the Client as required, verifies token ownership by the Client, and invalidates the token/grant within the appropriate scope. |
| **Resource Server (RS)** | `orders-api` | Verifies the token on each request and observes revocation state if required by the architecture. |
| **Tenant administrator** | Admin of tenant A | May revoke Clients/grants/sessions according to administrative policy. |

A **Client does not have the right to revoke any other Client's tokens** merely by knowing `client_id`. The AS must verify the credentials of confidential clients where applicable and **bind the token to the Client authorized to request revocation**.

### Typical Flow

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as OAuth Client / BFF
    participant AS as Authorization Server
    participant RS as Orders API
    U->>C: Select Disconnect
    C->>C: Block new token usage in this session
    C->>AS: POST /revoke token=R + client authentication
    AS->>AS: Verify Client, token, and grant relationship
    AS->>AS: Invalidate R; update related tokens per policy
    AS-->>C: HTTP 200 when validly processed
    C->>C: Delete tokens, destroy local authorized-client state/session
    C-->>U: Disconnected status and appropriate guidance
    Note over C,RS: Old JWT access token may remain valid if RS only verifies offline
    C->>RS: If someone uses an unexpired copy of A
    RS->>RS: Verify signature/exp and revocation state if available
    RS-->>C: Outcome depends on how RS receives revocation state
~~~

In a real implementation, the order of **blocking the local session, performing remote revocation, and deleting local data** must be designed so that tokens are not continually used once the user has requested disconnection, while also not losing the ability to handle incidents if remote revocation is currently failing.

## 3. Distinguishing Commonly Confused Endpoints

| Endpoint/Function | Example Request | Primary Result |
|---|---|---|
| **Authorization endpoint** | `GET /authorize` via browser per flow. | User authentication/consent, issuing a code or authorization response. |
| **Token endpoint** | `POST /token` with `authorization_code`/`refresh_token`/`client_credentials`. | Issues an access token and possibly a refresh/ID token. |
| **Revocation endpoint (RFC 7009)** | `POST /revoke`, form `token=...`. | AS invalidates the appropriate token, possibly affecting related grants/tokens. |
| **Introspection endpoint (RFC 7662)** | `POST /introspect` with `token=...`, RS authenticates per policy. | Returns token metadata/status, typically including `active`. |
| **OIDC logout** | RP-initiated, front-/back-channel logout if supported. | Ends/synchronizes authentication sessions; not always OAuth token revocation. |
| **Connected-app management** | Account UI "Revoke app". | Triggers an admin/user-side action to cancel grants and sessions/tokens per AS design. |

**Revocation is an operation that invalidates; introspection is an operation that queries status.** Calling introspection does not itself revoke a token, and sending a revocation request does not return user/scope/audience details like an introspection response.

### Which Function Handles Which Token Type?

~~~text
Client -> AS token endpoint:
  client_credentials / authorization_code / refresh_token
  => request token

Client -> AS revocation endpoint:
  token=<ACCESS_OR_REFRESH_TOKEN>
  => request token invalidation

Resource Server -> AS introspection endpoint:
  token=<OPAQUE_OR_SUPPORTED_TOKEN>
  => verify status and metadata if AS permits
~~~

## 4. Where Is the Revocation Endpoint Discovered?

Clients should not arbitrarily assume every AS uses `/revoke`. In **OAuth 2.0 Authorization Server Metadata (RFC 8414)**, an AS may publish:

~~~json
{
  "issuer": "https://auth.example.test",
  "token_endpoint": "https://auth.example.test/oauth2/token",
  "revocation_endpoint": "https://auth.example.test/oauth2/revoke",
  "revocation_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "private_key_jwt"
  ]
}
~~~

This is **illustrative metadata**, not a specific provider's configuration. Where metadata lives and which fields are present depend on the AS/profile; some environments configure endpoints manually under a trusted contract. Do not take an endpoint URL from an **unverified** JWT `iss` or from a request sent by a browser/other Client to automatically POST sensitive tokens.

### Trust Source Requirements

1. Identify the AS's **trusted issuer** via secure configuration/onboarding.
2. Retrieve the endpoint from **issuer/TLS-verified** metadata or operationally approved configuration.
3. Require HTTPS, verifying the TLS certificate chain and hostname.
4. Do not send tokens/client secrets to an endpoint passed by the user in a query parameter.
5. Do not automatically follow 301/302/307/308 redirects to an unknown host when sending secrets/tokens; the API client should pin the endpoint.
6. Only use a client authentication method matching registration and metadata, without inferring it from the endpoint path string.

**SSRF and credential exfiltration risk:** if an attacker-controlled URL is used as the revocation endpoint, the Client may inadvertently send **valid refresh tokens and client secrets** to the attacker's server.

## 5. Standard RFC 7009 HTTP Request

### Minimum Contents

The Client sends an **HTTP POST** to the revocation endpoint with an **`application/x-www-form-urlencoded`** body containing:

| Parameter | Required? | Meaning |
|---|---|---|
| **`token`** | **Yes**. | The token string the Client requests to revoke; may be a refresh/access token per the AS. |
| **`token_type_hint`** | No. | Hint about the token type, typically `refresh_token` or `access_token`, helping the AS look it up faster. |
| **Client authentication** | Per client type/AS policy. | Confidential Clients authenticate per registration; public Clients do not have a trustworthy shared secret. |

### Refresh Token Revocation Example

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <BASE64_STANDARD_ENCODED_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<URL_FORM_ENCODED_REFRESH_TOKEN>&token_type_hint=refresh_token
~~~

The entire request must run over **HTTPS**. Strings in angle brackets are **placeholders**, not real credentials.

With `client_secret_basic`, HTTP Basic uses **standard Base64** over `client_id:client_secret` after **form-encoding each value per RFC 6749 `2.3.1`**, not Base64URL and not secret encryption. Use a trusted OAuth/HTTP library to avoid encoding mistakes. Never log the `Authorization` header.

### Access Token Revocation Example

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <BASE64_STANDARD_ENCODED_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=<URL_FORM_ENCODED_ACCESS_TOKEN>&token_type_hint=access_token
~~~

Sending an access token to the revocation endpoint **does not guarantee** the server supports access-token revocation; RFC 7009 requires support for refresh token revocation, whereas support for access token revocation is **SHOULD**, and you must check the AS's capabilities.

### Anti-Patterns to Avoid

~~~text
GET /revoke?token=<REFRESH_TOKEN>
GET /revoke?client_secret=<SECRET>&token=<TOKEN>
POST JSON body {"token": "..."} when AS only supports RFC 7009 form encoding
POST token=<TOKEN> to a URL supplied by user/request
Send "Authorization: Bearer <ACCESS_TOKEN>" to RS and treat that as revoke
Store full tokens or Basic headers in audit logs for debugging
~~~

RFC 7009 mentions optional cross-origin/JSONP support in a separate section for legacy environments, but **this should not be used as an excuse to design a GET endpoint containing secrets/tokens**. For modern deployments, prefer **form POST over HTTPS** and never place tokens in URLs.

## 6. The AS Must Verify the Client and Token Ownership

**Client authentication** and **authorization to revoke a token** are two different questions.

### Confidential Client

A BFF or backend confidential client may use:

- `client_secret_basic` per registration.
- `private_key_jwt` when supported by the AS and registered.
- mTLS client authentication or stronger methods per policy.

The AS must verify the **client credential** properly before evaluating the Client's right over the token. A confidential Client whose secret has been disabled must not continue revoking/requesting tokens under its old identity without a valid identification mechanism.

### Public Client

SPAs/native apps normally cannot protect a shared client secret. For a public client, `client_id` is an **identifier**, **not proof of authentication**. The AS must apply token binding/client association rules and corresponding revocation policies; never trust someone to revoke another user's token merely because they know a client ID.

### Token Does Not Belong to the Client

~~~text
Client A: spend-insights-web
Client B: reports-worker

Refresh token Rb was issued by the AS to Client B.
Client A authenticates validly and sends Rb to /revoke.

=> The AS must check which Client owns Rb and prevent A
   from arbitrarily revoking B's token just because A knows a string.
~~~

The exact error response for a mismatched Client depends on security rules and the AS; RFC 7009 requires verifying that the token was issued to the Client requesting revocation. **Do not use error responses to leak token existence** to unauthorized callers.

### Valid Client Authentication Does Not Grant Scope

If a BFF revokes its own token, that action does not grant the BFF access to another tenant's tokens or grant additional `payments:refund` scope. The AS still enforces client registration, grant policy, and tenant boundaries throughout the authorization lifecycle.

## 7. Success Response: Why HTTP 200 Even for Invalid Tokens?

A key characteristic of **RFC 7009** is:

> After required Client/request checks, the AS returns **HTTP 200** if the token was successfully revoked **or** if the presented token is invalid.

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Pragma: no-cache
~~~

A success response **does not need a body containing claims** or token identity. Returning the same result for expired/non-existent tokens helps **reduce information leakage via probing whether a token exists**.

### Different Situations Returning the Same 200

| Situation | Typical Revocation Response |
|---|---|
| Token R is active, request is valid and permitted to revoke | **200 OK** after the AS performs revocation. |
| Token R was already revoked previously | **200 OK** after appropriate processing. |
| Token R is expired/no longer valid | **200 OK** once request/Client checks pass. |
| Token string does not exist in the system | **200 OK** within an authorized request context. |

**Do not interpret 200 as "the token definitely existed previously"**, or "every RS has immediately stopped accepting this access token." 200 describes **the outcome of handling the request at the AS**, not a distributed status report of all systems.

### API-Level Idempotency

A Client may resend a revocation request when the network fails or no response is received. If the token has already been invalidated, processing the request again must not make it valid again.

~~~text
POST revoke(R) -> AS processes it, but response is lost
POST revoke(R) -> token R is already revoked / invalid
HTTP 200        -> Client can complete cleanup
~~~

However, **do not retry infinitely**, and do not use `200 OK` to assume **cross-service side effects** have completed when there is AS/RS propagation delay.

## 8. Errors and `unsupported_token_type`

### Important Errors

| Error/Situation | Protocol/Policy Outcome | Client Action |
|---|---|---|
| Missing `token` or malformed body | OAuth error such as `invalid_request`. | Fix the request; do not retry blindly. |
| Invalid client authentication | `invalid_client` or corresponding auth error. | Check registration, secret/key/certificate; do not drop authentication. |
| Token belongs to another Client | AS rejects per client-token association rules. | Do not attempt to revoke another party's token. |
| Token type unsupported by endpoint | **`unsupported_token_type`** (RFC 7009). | Check AS capabilities/policy; do not assume the access token was revoked. |
| Non-existent/expired/already-revoked token | **200 OK** after appropriate checks. | Finish local cleanup if no other actions remain. |
| Rate limit/AS unavailable | HTTP 429/5xx or timeout depending on implementation. | Bounded retry/backoff; track uncertain status. |

### Example When Token Type Is Unsupported

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "unsupported_token_type"
}
~~~

**`unsupported_token_type` is not triggered solely because the Client sent an unfamiliar `token_type_hint`.** `token_type_hint` is only a **lookup hint**, not an authoritative source for token type. The AS may ignore the hint and determine the actual type based on its token store/issuer.

### A Security Mistake to Avoid

~~~text
WRONG:
  "Token exists and belongs to user-123, but Client lacks permission"
  "This refresh token still has 30 days left"

RIGHT:
  Return an appropriate authentication/authorization error without disclosing
  detailed credential state to an unauthorized caller.
~~~

Error messages should not contain raw tokens, client secrets, token owners, or personal data.

## 9. `token_type_hint` Is a Hint, Not a Source of Truth

RFC 7009 allows the Client to send:

~~~text
token_type_hint=refresh_token
token_type_hint=access_token
~~~

Purpose: to help the AS **select the appropriate store to search first**. When the hint is wrong, the AS **must not treat the hint as authentication proof** and may search other token types according to its implementation/support scope.

### Example

~~~text
Actual token:      refresh token R
Client's hint:     access_token

AS:
  authenticate client
  look up token following safe rules
  determine actual type is refresh
  process revocation according to actual type, if supported and permitted
~~~

| Mistake | Consequence |
|---|---|
| Determining token type solely from the hint | May check the wrong store, apply the wrong policy, or misreport status. |
| Treating `access_token` hint as proof the request may revoke any access token | Bypasses Client/grant association. |
| Printing the hint and raw token into logs | Increases credential leakage risk. |
| Returning detailed internal info on a wrong hint | Gives clues for guessing token type/state. |

### Token Format Is Not Token Purpose

A three-part JWT-like token **does not by itself prove it is an access token**, and an opaque string **is not necessarily a refresh token**. The AS must know the token type based on issuance/state; the RS must only accept **access tokens with the right profile and audience**, never accepting refresh/ID tokens as bearer credentials for an API.

## 10. Revoking a Refresh Token vs. an Access Token Has Different Effects

### Revoking a Refresh Token

A refresh token is a credential used to retain the ability to request new access tokens; therefore revoking R typically:

1. Blocks using **R** at the token endpoint starting from the next refresh attempt.
2. May affect related tokens/grants depending on the AS's mechanisms and policy.
3. If the AS supports access token revocation, **RFC 7009 recommends (`SHOULD`)** that the AS also invalidate access tokens issued under the same authorization grant when a refresh token is revoked.

### Revoking an Access Token

Revoking A aims to stop **token A** from being accepted by RSs according to the AS/RS mechanism. Under RFC 7009, when an access token is revoked, the AS **MAY** revoke the related refresh token.

| Token Sent to /revoke | Expected Impact | What Must Not Be Assumed |
|---|---|---|
| **Refresh token R** | R cannot be exchanged for new tokens once revocation takes effect. | Every already-issued JWT access token immediately dies at offline RSs. |
| **Access token A** | A is invalidated if the AS supports access-token revocation and RSs enforce that state. | Refresh token R and all other tokens are always revoked too. |
| **Already-rotated token R** | Handled according to token family state and reuse policy. | Simply revoking old R guarantees the new R held by an attacker is revoked. |
| **Grant authorizing the Client** | May block the entire family/authorization based on policy. | Client logout or previously downloaded data disappears automatically. |

### Relationship Diagram

~~~mermaid
flowchart TD
    G["Authorization grant for user/client/resource/scope"] --> R["Refresh token R"]
    G --> A1["Access token A1"]
    R --> A2["Access token A2 after refresh"]
    R --> R2["Refresh token R2 after rotation"]
    R2 --> A3["Access token A3"]
    X["Revocation event"] --> P{"AS policy"}
    P -->|Revoke R or token family| R
    P -->|May cascade| A1
    P -->|May cascade| A2
    P -->|May cascade| R2
    P -->|May cascade| A3
~~~

**The exact cascade differs across AS implementations.** When designing disconnection, you must know whether the system revokes **one token**, **a family**, or **a grant**, and how quickly resource servers observe the change.

## 11. Opaque Access Tokens: Revocation and Introspection

With an **opaque access token**, the token string does not carry sufficient self-contained claims for the RS to verify offline. The AS can store issuance and revocation state in a trusted store.

### Introspection Flow

~~~mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>RS: GET /orders, Bearer opaque token A
    RS->>AS: POST /introspect token=A + RS auth
    AS-->>RS: active=true, iss/client/aud/scope/exp per contract
    RS->>RS: Check audience/scope/tenant/owner
    RS-->>C: Return data if permitted
    C->>AS: POST /revoke token=A + client auth
    AS->>AS: Mark A revoked
    C->>RS: Reuse token A
    RS->>AS: POST /introspect token=A if cache does not mask state
    AS-->>RS: active=false
    RS-->>C: Reject request
~~~

### Illustrative Introspection Response

~~~json
{
  "active": false
}
~~~

**`active=false` is an introspection result**, **not the response body of the revocation endpoint**. The AS may withhold token information in introspection if the token is invalid or the caller lacks authorization.

### Cache Impact

If an RS caches `active=true` for 60 seconds, a successful AS revocation at T0 does not guarantee the RS knows the token is revoked immediately at T0. The delay window depends on:

~~~text
revocation propagation latency
  ~= token store update
     + AS/RS replication
     + introspection cache TTL
     + request processing delay
~~~

This is a conceptual model, **not a fixed SLA formula**. For high-risk endpoints, you can shorten the cache TTL, check state directly, or use event-driven invalidation by design.

### Trade-Offs

Introspection makes the RS more dependent on the AS and network. If the AS is temporarily unavailable, the RS needs **explicit rules for availability vs. security**: never automatically bypass token validation or accept all tokens because introspection failed.

## 12. JWT Access Tokens: Why Can a Validly Signed Token Still Be Revoked?

A JWT access token may contain:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "spend-insights-web",
  "scope": "orders:read",
  "jti": "jwt-example-a1",
  "iat": 1893456000,
  "exp": 1893456600
}
~~~

This is an **illustrative** payload, not a real signed JWT. If the RS only verifies **signature, issuer, audience, time, and scope**, the token may still be accepted until `exp` **even after the AS marks the grant revoked**.

### Three Common Designs

| Design | How Revocation Is Handled | Trade-Offs |
|---|---|---|
| **Short-TTL JWT + no state lookup** | Issued tokens expire by `exp`; revocation mainly blocks refresh/new issuance. | Simple, low latency, but leaves a window where old tokens still work. |
| **JWT + denylist/`jti`/token fingerprint** | RS validates the JWT and then checks revocation state of the token/grant. | Faster reaction, at the cost of storage/cache/synchronization. |
| **JWT + introspection/status check** | RS queries the AS or a trusted state source when needed. | Closer to real-time control, adds network cost and requires an availability policy. |

### `jti`-Based Denylist

~~~text
Trusted JWT:
  iss = https://auth.example.test
  aud = orders-api
  jti = a1
  exp = T+600

Revocation store:
  revoked[(issuer, jti)] = expires_at

RS check:
  1. Verify signature, issuer, audience, token type, and exp/nbf
  2. Check revoked[(issuer, jti)]
  3. Check scope, subject, tenant, and object permissions
  4. Deny if revoked or authorization is insufficient
~~~

**Do not take `jti` from an unverified JWT as proof of a real token.** If the token issuer does not guarantee unique/profile-compliant `jti` values, the system can use an **intentional token hash**, grant ID, or token version combined with identity to avoid collisions. The denylist must retain entries long enough until the corresponding token expires, without storing plaintext tokens.

### Grant Version / Subject Version

Another pattern uses a **security version** on the AS/RS side:

~~~text
JWT grant_version = 7
Current grant_version for (user-123, client, tenant, resource) = 8
=> Reject token version 7
~~~

This design requires trusted state lookups and handling concurrency/caching; it is **not built into RFC 7009 by default**. The version must be clearly scoped by grant/client/tenant rather than a global variable that accidentally logs out an entire organization.

## 13. Refresh Token Rotation, Reuse Detection, and Token Family Revocation

**Refresh token rotation** reduces the long-term usability of a copied refresh token:

~~~text
Token R1 active

Legitimate client sends R1 -> AS returns A2 and R2
AS marks R1 consumed/revoked

Attacker resends R1:
  => Reuse or replay detected per AS policy
  => May revoke R2/token family and require user to reconnect
~~~

### Why Revoking Only R1 May Not Be Enough

If an attacker already managed to exchange R1 for R2 before the legitimate Client did, R1 is already invalidated, yet **the new R2 is the dangerous credential**. A revocation request for **the old R1** should not be assumed to invalidate all descendants unless the AS implements a corresponding **token-family lineage/reuse policy**.

### Illustrative State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Active: Refresh token R1 issued
    Active --> Rotated: R1 used; issue R2
    Active --> Revoked: Explicit revocation
    Rotated --> ReuseDetected: R1 presented again
    ReuseDetected --> FamilyRevoked: Policy revokes family/grant
    Revoked --> [*]
    FamilyRevoked --> [*]
~~~

### Conditions to Consider

1. **Atomic rotation:** two concurrent refresh requests must not create two unintended branches of a token family.
2. **Reuse signal:** distinguish network errors/retries from credential theft within policy bounds, without turning legitimate retries into an opportunity for unlimited attacker reuse.
3. **Client binding:** a refresh token must not be usable by another Client.
4. **Sender-constraining:** public clients require refresh token rotation or sender-constraining per applicable BCP/profiles.
5. **Grant revocation:** when a user/admin revokes access, identify and revoke the appropriate credential family, not merely a copy sitting in a single tab.
6. **Audit:** rotation/reuse events include client/grant/token family IDs, **not raw refresh tokens**.

Refresh tokens are especially sensitive because they are used to **obtain new access tokens**. Never send a refresh token to an RS and never store it in logs or URL query strings.

## 14. Logout, Disconnect, Revoke, and Delete Token Are Not the Same

### Four Independent Actions

| What the User/Program Does | Direct Impact | What Must Not Be Assumed |
|---|---|---|
| **Delete local access token** | The Client no longer uses that copy in its current state. | Copies held by an attacker or another browser are automatically invalidated by the AS. |
| **Logout at Client/BFF** | Ends the application session, clearing appropriate cookies/sessions and state. | The refresh token at the AS is automatically revoked. |
| **Logout at OpenID Provider (OIDC)** | Ends the OP login session per the supported flow. | All access tokens across all Clients are automatically revoked. |
| **Revoke token at AS (RFC 7009)** | Invalidates the presented token and related tokens/grants per policy. | All already-issued offline JWTs are immediately rejected. |
| **Disconnect connected app** | Typically cancels the grant and corresponding session resources/refresh tokens. | The Client must delete previously downloaded data if no enforcement mechanism exists. |

### What Should a BFF Logout Perform?

~~~text
User clicks "Disconnect":
  1. Mark the local connection as no longer usable.
  2. Identify refresh/access tokens to revoke from the secure token store.
  3. Send the revocation request to the AS with proper client auth.
  4. Handle the response, timeout, or authentication error.
  5. Delete/destroy local tokens + session/cookie per policy.
  6. If remote revocation outcome is uncertain:
     record incident state safely, perform bounded retry via controlled job,
     do not continue using the token for APIs.
  7. If immediate access-token revocation is required, verify RS state/denylist.
~~~

**Never state "all tokens have been revoked" if only the Client-side cache was cleared.** The UI should distinguish "Disconnected in this application" from "AS confirmed revocation" and communicate any remaining validity bounds if applicable.

## 15. A Revocation Endpoint Is Not a Resource Server Responsibility

A Resource Server should not replace the AS by exposing an endpoint like:

~~~text
POST /orders/revoke?access_token=...
~~~

and calling it RFC 7009 if it does not fulfill the OAuth contract at the AS. An RS may have an **internal API to invalidate tokens/sessions** or receive revocation events, but **the standard revocation endpoint is an AS function**.

### RS Contract for Revoked Tokens

~~~text
Request:
  Authorization: Bearer <ACCESS_TOKEN>

RS:
  -> verify issuer/signature or introspection
  -> verify token type, aud, exp/nbf, scope
  -> verify revocation state if required by design
  -> verify object owner/tenant/action
  -> reject when token inactive/revoked/unauthorized
~~~

For example, a token with `aud=orders-api`, `scope=orders:read`, `sub=user-123` still **does not grant permission to read an order of tenant-b** if the data belongs to a different tenant. Revocation supports credential lifecycle, whereas object-level authorization is a separate RS responsibility.

## 16. Securing the Revocation Endpoint

The revocation endpoint **receives sensitive credentials**. Its security must be commensurate with the token endpoint.

### Transport and HTTP

- Use **HTTPS/TLS** with server certificate verification.
- Use **form POST**; never place tokens/client secrets in query strings, URL paths, or browser history.
- Do not write tokens, Authorization headers, or full request bodies to access logs/tracing/APM.
- Limit request body size, token length, and processing time; protect against request flooding.
- Do not allow the server to **follow arbitrary redirects** when sending tokens/secrets to another host.
- Identify the Client only using a valid registered method; `client_id` is not a secret.
- Use `Cache-Control: no-store` on appropriate responses to avoid unnecessary caching of information.

### CORS and CSRF

RFC 7009 mentions optional support for **cross-origin clients** depending on implementation. However:

- **CORS is not an authentication mechanism** and does not prove the caller is authorized to revoke a token.
- Do not open `Access-Control-Allow-Origin: *` alongside credentialed cookies/headers allowing arbitrary websites to send sensitive requests.
- With a confidential BFF, secrets belong on the backend and the browser calls the **BFF API** within a protected session, never sending client secrets directly from JavaScript.
- An AS endpoint accepting **client authentication/tokens in the body** has a different CSRF threat model than a cookie-based account management page; if browser cookie/session mutations occur, analyze CSRF separately.
- Do not disable CSRF protection on the user's **"Disconnect" UI** just because the remote revocation endpoint uses POST.

### Abuse and Enumeration

~~~text
Attacker goal:
  try millions of token strings and measure:
  - whether the token exists
  - which Client owns the token
  - token type, account, scope, and lifetime

Defenses:
  uniform 200 for invalid tokens per RFC 7009 after appropriate checks
  client authentication/association
  rate limits, length limits, lookup resource caps
  auditing with non-sensitive metadata
  no leaking of token state in error messages
~~~

Processing time can also leak information if branches differ too noticeably; consider lookup design and timing appropriate to the risk, though constant-time across an entire HTTP request is not always required.

## 17. Java: Calling the RFC 7009 Revocation Endpoint Safely

The Java snippet below illustrates a **confidential backend** using the JDK HTTP Client. The secret is **passed from runtime configuration/secret manager**, not hardcoded. The endpoint comes from **trusted issuer configuration**, never from user input.

### Java 17+ Example

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;
import java.util.Objects;

final class OAuthTokenRevoker {
    private final HttpClient httpClient = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

    private final URI revocationEndpoint;
    private final String clientId;
    private final String clientSecret;

    OAuthTokenRevoker(URI trustedEndpoint,
                      String runtimeClientId,
                      String secretFromProtectedRuntime) {
        Objects.requireNonNull(trustedEndpoint);
        if (!"https".equalsIgnoreCase(trustedEndpoint.getScheme())) {
            throw new IllegalArgumentException("HTTPS required");
        }
        revocationEndpoint = trustedEndpoint;
        clientId = Objects.requireNonNull(runtimeClientId);
        clientSecret = Objects.requireNonNull(secretFromProtectedRuntime);
    }

    private static String encode(String s) {
        return URLEncoder.encode(s, StandardCharsets.UTF_8);
    }

    int revoke(String token, String tokenTypeHint)
            throws IOException, InterruptedException {
        Objects.requireNonNull(token);
        if (token.isBlank()) {
            throw new IllegalArgumentException("Missing token");
        }
        if (!"access_token".equals(tokenTypeHint)
                && !"refresh_token".equals(tokenTypeHint)) {
            throw new IllegalArgumentException("Unsupported hint");
        }

        // OAuth 2.0 RFC 6749 2.3.1:
        // form-encode client_id and client_secret independently,
        // then join with ":" and encode using STANDARD Base64.
        String basicInput = encode(clientId) + ":" + encode(clientSecret);
        String basic = Base64.getEncoder().encodeToString(
                basicInput.getBytes(StandardCharsets.US_ASCII));
        String formBody = "token=" + encode(token)
                + "&token_type_hint=" + encode(tokenTypeHint);

        HttpRequest request = HttpRequest.newBuilder(revocationEndpoint)
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Basic " + basic)
                .header("Content-Type",
                        "application/x-www-form-urlencoded")
                .POST(HttpRequest.BodyPublishers.ofString(
                        formBody, StandardCharsets.UTF_8))
                .build();

        // Do not log request, Authorization header, token or response body.
        HttpResponse<Void> response = httpClient.send(
                request, HttpResponse.BodyHandlers.discarding());
        return response.statusCode();
    }
}
~~~

### Calling from the Backend

~~~java
// Values must be provisioned by trusted application configuration.
URI trustedRevocationEndpoint =
        URI.create("https://auth.example.test/oauth2/revoke");
String clientId = runtimeConfig.clientId();
String clientSecret = secretManager.currentClientSecret();
String refreshToken = serverSideTokenStore.loadRefreshToken();

OAuthTokenRevoker revoker = new OAuthTokenRevoker(
        trustedRevocationEndpoint, clientId, clientSecret);

int status = revoker.revoke(refreshToken, "refresh_token");
if (status == 200) {
    serverSideTokenStore.markGrantRevocationRequestAccepted();
} else {
    // Classify 400 unsupported_token_type, 401 invalid_client,
    // 429/5xx and unexpected statuses without printing credentials.
    incidentTracker.recordSafeRevocationFailure(status);
}
~~~

The snippet above is **illustrative code**, assuming `runtimeConfig`, `secretManager`, `serverSideTokenStore`, and `incidentTracker` are provided by the system. The sequence for session/cleanup/remote failure handling must match your application architecture; do not treat this as a complete production service.

### Important Limitations

1. **Never put client secrets/tokens in logs**, including exception contexts or HTTP wire debug output.
2. Client authentication other than `client_secret_basic`, such as `private_key_jwt` or mTLS, may be required; in that case, **do not use Basic**.
3. Secret data in a `String` may remain in memory longer than desired; library/secret manager choices must fit the threat model.
4. The URL must be **allowlisted from trusted issuer metadata/configuration**. Checking `https` alone does not prevent sending tokens to an attacker's HTTPS host.
5. The HTTP client in the example does not follow redirects; a request timeout/IOException leaves **whether the AS revoked the token uncertain**, rather than definitely failed.
6. Checking only `200` does not guarantee every RS has applied revocation; separate observability and propagation policies are needed.
7. In production code, prefer an **OAuth2 client library** that supports revocation and the registered authentication method rather than hand-rolling requests and Basic headers.

## 18. Spring Security: Deleting a Local Authorized Client Is Not Remote Revocation

In Spring Security OAuth2 Client, **`OAuth2AuthorizedClientService`** or a related repository may manage a Client's access/refresh tokens. Deleting a local authorized-client record **does not call the RFC 7009 revocation endpoint**.

### Example of Deleting Local State

~~~java
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;

final class AuthorizedClientCleanup {
    private final OAuth2AuthorizedClientService clients;

    AuthorizedClientCleanup(OAuth2AuthorizedClientService clients) {
        this.clients = clients;
    }

    void removeLocalConnection(String registrationId,
                               String principalName) {
        clients.removeAuthorizedClient(registrationId, principalName);
    }
}
~~~

**`removeAuthorizedClient` only deletes the local record in that service**. If the refresh token remains active at the AS and a copy exists elsewhere, it can still be abused. To disconnect properly:

~~~text
AS remote revocation (RFC 7009) + error/timeout handling
          ↓
local authorized-client/session cleanup
          ↓
notification and token-usage blocking policy
          ↓
RS revocation/TTL enforcement per architecture
~~~

### Spring Resource Server with Opaque Tokens

If the API uses introspection, Spring Boot can be configured as follows (illustrative Spring Security structure):

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspector
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
~~~

`${INTROSPECTION_CLIENT_SECRET}` is only a **placeholder injecting the secret from the environment/secret manager**, not a value to commit. The **introspection client** is a principal authorized by the AS to query token state, not a copy of the OAuth Client using the token.

### If Using a JWT Resource Server

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

Issuer configuration helps the framework verify signatures/issuer; it **does not automatically add a revocation denylist** and cannot infer the right audience for every API without configuring an appropriate validator. With JWTs, actively design `aud`, token type, scope, tenant, and a revocation-state mechanism if rapid revocation is required.

## 19. AS Handling of a Revocation Request: Pseudocode

This is a **high-level algorithmic model** for an Authorization Server, not a complete implementation for building a token system from scratch. Each AS stores tokens, grants, refresh families, and Client permissions differently.

~~~text
revokeToken(request):
    requireHttpsAndValidFormPost(request)

    client = authenticateClientPerRegistrationWhenRequired(request)
    if client authentication failed:
        return appropriateClientAuthError

    presentedToken = requireFormParameter("token")
    hint = optionalFormParameter("token_type_hint")
    if malformed request:
        return invalid_request

    tokenRecord = lookupTokenSafely(presentedToken, hint)
    if tokenRecord not found, expired or alreadyInvalid:
        return HTTP 200

    if tokenRecord.clientId != client.id:
        return accessDeniedOrAppropriateOAuthErrorWithoutDisclosure

    if tokenRecord.type not supported by AS revocation:
        return unsupported_token_type

    grant = lookupTrustedGrant(tokenRecord.grantId)
    if grant requires extra checks and policy denies:
        return appropriateError

    atomicallyMarkTokenRevoked(tokenRecord)
    if tokenRecord.type == refresh_token:
        applyRefreshFamilyAndRelatedAccessRevocationPolicy(grant)
    if tokenRecord.type == access_token:
        applyAccessToRefreshCascadePolicyIfConfigured(grant)

    publishRevocationStateToTrustedConsumersAsConfigured()
    return HTTP 200
~~~

### Common Pitfalls

- The AS must **authenticate and verify client-token association** before disclosing token state.
- `token_type_hint` only suggests how to look up the token; **never allow it to force a token type or bypass policy**.
- **Concurrency** must be handled: revoke and refresh can happen simultaneously; commit ordering/locking/atomic updates must be defined.
- **Do not expand** revocation from one Client to another Client's grant due to matching user or token prefix.
- Avoid storing raw tokens unnecessarily; use a token hash/verifier with separately managed keys.
- A **200** response need not describe whether the token existed/was revoked, preventing enumeration.
- Do not "send a revoke event" and assume every RS has applied it if the event was only queued; manage eventual consistency and failures.

## 20. Race Conditions, Caching, and Propagation

Revocation typically occurs in a distributed system:

~~~text
T0: User chooses disconnect
T1: Client sends POST /revoke(R1)
T2: AS primary store marks R1 revoked
T3: Replicas/edge caches have not yet received the change
T4: A parallel refresh request or API request arrives
T5: All components converge to the revoked state
~~~

### Critical Races

| Race | Risk | Mitigation |
|---|---|---|
| **Refresh vs. revoke** | R1 is used concurrently with revoke, issuing R2 after the user intended to cut off access. | Atomic transaction/locking/version check on the grant/family. |
| **Two revoke requests** | Duplicate processing or mislogging an "already revoked error". | Idempotent state; 200 for invalid tokens. |
| **Opaque introspection cache** | RS uses stale `active=true` after AS revocation. | Small TTL for sensitive data; push invalidation when needed. |
| **JWT offline verification** | RS continues trusting signature/`exp`. | Short TTL or denylist/grant version/state check. |
| **Multiple AS nodes** | Node A revoked, but node B still accepts the refresh token. | Shared authoritative state/consistent updates. |
| **Token store cleanup** | Deleting token rows too early loses lineage/forensic data. | Appropriate retention and tombstones without storing unnecessary plaintext tokens. |
| **Network timeout** | Client does not know whether AS processed the request. | Bounded retries, correlation IDs, never fail-open. |

### "Immediate Revocation" Must Have a Measurable Definition

If the business requires revocation within 5 seconds, specify:

- Start point: user click, Client send, or AS commit?
- End point: AS stops issuing refreshes, all RSs reject the access token, or both?
- Measurement method: synthetic tests across regions/edge caches and safe status logging.
- Exception channels: offline devices, network partitions, self-verifying JWTs, long cache TTLs.

Do not advertise an "instant revocation" SLA if the architecture relies on offline JWTs valid for several minutes.

## 21. Revocation in BFF, SPA, Native, and Client Credentials

### BFF (Backend for Frontend)

A BFF can hold access/refresh tokens **server-side**, while the browser only holds an `HttpOnly; Secure; SameSite` session cookie. When the user disconnects:

1. The BFF receives the user action within an authenticated, CSRF-protected session.
2. The BFF identifies the token/grant belonging to the **correct account, tenant, and Client**.
3. The BFF calls the AS revocation endpoint using appropriate client authentication.
4. The BFF destroys the session/local authorized-client state without sending the refresh token to the browser.
5. The BFF handles remote timeouts/RS propagation per policy.

**HttpOnly does not prevent XSS from making requests within the session**, and SameSite does not replace CSRF protection on the disconnect endpoint.

### SPA / Public Browser Client

An SPA is typically a **public client** and cannot hold a long-lived client secret. If the AS supports revocation from public clients, adhere to policy, CORS, and token association rules. Some architectures route revocation through a BFF/Token Handler to avoid holding refresh tokens in browser JavaScript.

Never embed `client_secret` in a bundle and assume minification/obfuscation protects the credential.

### Mobile / Native Client

A native Client uses platform-backed storage to hold tokens and stops using them immediately upon user logout. If online, it calls the revocation endpoint per registration and deletes local credentials; if offline, note that destroying local tokens **does not guarantee** copies at the AS are invalidated, so a sync plan is needed.

### Client Credentials Grant

In the `client_credentials` grant, the Client normally receives only an access token. **RFC 6749 recommends (`SHOULD NOT`)** not issuing a refresh token for this grant type. To invalidate a service token, revoke the access token **if the AS supports it** and apply policy; to prevent obtaining new tokens, **disable the Client registration/credential or policy**.

**Revoking a single access token does not invalidate the client secret.** A service with valid credentials can request another token within its allowed permissions, so lock the Client/secret if a compromised workload is detected.

## 22. Multi-Tenant and Revocation Permission Boundaries

Suppose an AS manages two tenants:

~~~text
Tenant A:
    user-123
    client = reports-web
    grant = reports:read
    refresh token = RA

Tenant B:
    user-123 (same identifier mapped separately)
    client = reports-web
    grant = reports:export
    refresh token = RB
~~~

### Boundaries to Enforce

1. **User/Client/tenant/grant are distinct dimensions**; do not mistakenly revoke tenant B just because the string `user_id` matches.
2. A tenant A admin does not have permission to terminate tenant B's grants unless policy explicitly grants it.
3. Client A's credentials must not be usable to act on Client B's tokens.
4. The RS checks the **tenant of the actual data**, never trusting a caller-supplied `X-Tenant-Id` header.
5. Token families, denylists, and audits must be namespaced by **trusted issuer, client, subject/tenant, and grant** appropriately.
6. For "revoke all user sessions," clearly define the **scope**: one Client, one tenant, one device, or the entire identity provider.

### Example Authorization Violation at the API

~~~text
Revocation succeeded for grant user-123 / tenant-a.
Another access token for tenant-b is still valid.

The RS must NOT:
  accept tenant-b's token to read tenant-a's data;
  treat user-123 as authorized across all tenants;
  skip object authorization because the token is still active.
~~~

## 23. DPoP, mTLS, and Replay: Revocation Does Not Replace Proof-of-Possession

A copied **bearer access token** can be used by an attacker while it remains valid, has the right audience/scope, and is not rejected by the RS. Revocation reduces the window of abuse **if the RS learns about it early enough**, but it cannot stop replays before the state updates.

### Defense Layers

| Mechanism | Protection Provided | Does Not Solve by Itself |
|---|---|---|
| **Revocation** | Invalidates the token/grant in AS/RS state. | Attacker using the token before revocation propagates. |
| **Short TTL** | Shrinks the bearer replay window. | Immediately revoking an unexpired token. |
| **DPoP (RFC 9449)** | Binds the access token to a proof key and request. | Scripts/malware using the key on a compromised device. |
| **mTLS-bound access token (RFC 8705)** | Binds the token to the Client certificate at the RS. | Compromised private key/certificate or flawed TLS termination. |
| **Scope/audience** | Restricts allowed APIs and actions. | Verifying owner/tenant of individual objects. |
| **Object authorization** | Permissions on records and business context. | Preventing stolen credential use within those rights. |

### Does Token Binding Make Revocation Easier?

Sender-constraining reduces the value of **a stolen token copy without its key**, yet it **does not replace revocation** when a user loses access, a device is lost, a private key is exposed, or a Client is disabled. If an attacker obtains both the token and signing capability, token/grant/key revocation is needed per risk level.

### DPoP Does Not Use `jti` in the Same Sense

A JWT access token may have a `jti` to identify the token. A DPoP proof also has its own `jti` to prevent proof replay. **These two values do not serve the same purpose**; an access token denylist must not be confused with a DPoP proof replay cache.

## 24. Operational Observability and Incident Response

### Recommended Audit Fields

~~~json
{
  "event": "oauth.token_revocation",
  "issuer": "https://auth.example.test",
  "client_id": "spend-insights-web",
  "environment": "production",
  "token_kind": "refresh_token",
  "result": "accepted",
  "grant_reference": "grant-safe-id",
  "tenant": "tenant-a",
  "correlation_id": "revocation-event-42"
}
~~~

This is an **illustrative audit sample**. Never log:

~~~text
access_token=<SECRET>
refresh_token=<SECRET>
Authorization: Basic <CLIENT_CREDENTIALS>
Authorization: Bearer <ACCESS_TOKEN>
raw token hashes that could be used as credentials in weak systems
session cookies, PKCE verifiers, private keys
~~~

A token fingerprint **that cannot be used to authenticate** or an internal grant identifier can support investigations under data protection policies. Do not log raw tokens just for easier lookup.

### Useful Metrics

| Metric/Event | Meaning |
|---|---|
| `revocation_requests_total` by Client/issuer/result | Detects spikes, retry loops, or broken Clients. |
| `revocation_client_auth_failures` | May indicate broken secret rotation or credential probing. |
| `revocation_unsupported_type` | Client sending the wrong token type or AS lacking expected capability. |
| `revocation_processing_latency` | Measures AS response time, not RS propagation latency. |
| `revocation_propagation_delay` | Measures time until RSs begin rejecting the token after commit. |
| `refresh_token_reuse_detected` | Signal that a token family may have been copied/replayed. |
| `introspection_active_after_revoke` | Finds caches/replicas still returning `active=true`. |

### When Token Compromise Is Suspected

1. Identify **what token type** and which Client/grant/tenant/audience/scopes are affected.
2. **Revoke the appropriate credentials**: refresh token/family, access token, or grant; lock Client credentials if the Client is compromised.
3. Check **newly issued tokens** during the period the attacker held the credential.
4. Investigate RS access logs at a safe metadata level without outputting full tokens.
5. If using offline JWTs, activate denylist/TTL/permission checks as planned; do not declare immediate invalidation falsely.
6. If the AS signing key is compromised, this is a **signing key incident**, affecting more than a single token; execute rotation/trust-cache invalidation.
7. Notify appropriate users/admins, fix the leak vector, and verify unauthorized access is gone.

## 25. Revocation Endpoint Test Matrix

Assume Client `spend-insights-web` is a confidential client using `client_secret_basic`, granted `orders:read` for `orders-api`, holding refresh token R and access token A. The AS supports refresh-token revocation, while access-token revocation depends on configuration.

| Scenario | Expected Outcome | What Is Verified |
|---|---|---|
| POST revoke R with valid client auth | **200 OK** and R can no longer refresh. | Standard RFC 7009 flow. |
| POST revoke R a second time | **200 OK** if request is valid. | Idempotent invalid token handling. |
| POST random non-existent token, valid client auth | **200 OK**. | No token enumeration. |
| POST expired token | **200 OK** per invalid-token rules. | No token state leakage. |
| POST missing `token` field | OAuth request error, e.g. `invalid_request`. | Form validation. |
| POST JSON request instead of form | Rejected or handled per AS contract; not accepted by default. | RFC 7009 content type. |
| GET revoke with token in URL | Not implemented as a normal revocation API. | No token leakage via URL. |
| Without HTTPS | Rejected by design/request; Client does not send token. | Transport security. |
| Wrong client secret or revoked credential | AS rejects client authentication. | `invalid_client` handling. |
| Client A attempts to revoke Client B's token | AS rejects per association/authorization policy. | Client-token binding. |
| Public Client sends only `client_id` | AS applies public client policy, never treats ID as secret. | Public-client treatment. |
| Correct `refresh_token` hint for R | AS may use optimized lookup. | Hint performance. |
| Wrong `access_token` hint for R | AS does not treat hint as trusted permission/token type. | Hint robustness. |
| Token type unsupported for revocation by AS | Returns `unsupported_token_type` when appropriate. | Capability negotiation. |
| Revoke access token A when AS supports it | A is marked revoked per backend. | Access token revocation. |
| Revoke access token A when AS does not support it | Appropriate error/capability response; do not report all RSs blocked it. | Honest unsupported handling. |
| Revoke R then Client tries to refresh R | AS rejects refresh, typically `invalid_grant`. | Refresh lifecycle. |
| Simultaneous revoke R and refresh R | Does not issue R2 violating grant state. | Atomic race safety. |
| Refresh token rotation R1 → R2, attacker reuses R1 | AS enforces appropriate reuse/family policy. | Replay detection. |
| Attacker holds R2, only old R1 is revoked | Test verifies whether the family is revoked. | Token lineage. |
| Token R revoked, RS caches `active=true` for A | Evaluate how long A remains accepted. | Cache propagation. |
| Unexpired JWT A, RS only verifies offline | A may still be accepted; test documents the limit. | JWT revocation realism. |
| JWT A has `jti` on denylist | RS rejects despite valid signature/exp. | Revocation state. |
| Token `aud=billing-api` presented to Orders | RS rejects. | Audience validation. |
| Token lacking `orders:read` used to read orders | RS rejects. | Scope authorization. |
| Token has right scope but order belongs to another tenant | RS rejects. | Object/tenant authorization. |
| OIDC ID token sent to /revoke then used as API token | AS/RS handles token types properly; ID token rejected as access token. | Token purpose separation. |
| Client Credentials token A revoked, secret still valid | Client can request a new token per policy. | Revocation differs from client disable. |
| User logs out of Client without remote revoke of R | Do not claim AS revoked R. | Local vs. remote cleanup. |
| User disconnects and remote revoke times out | Stop using token; track uncertain status, bounded retry. | Uncertain result handling. |
| AS 503, Client drops auth to retry revoke | Fail-open not permitted. | Availability vs. security. |
| AS POST responds with redirect to unknown host | Client does not follow while carrying credentials. | Exfiltration prevention. |
| Tracing contains raw `token` or Basic header | Test fails; requires redaction/incident response. | Secret logging. |
| High-rate revoke requests with random tokens | AS rate-limits without leaking token state. | Enumeration/DoS protection. |
| Two tenants share the same subject string | Grants/token families are not mixed across tenants. | Isolation. |
| Admin of tenant A revokes tenant B grant | Blocked if lacking cross-tenant rights. | Admin policy. |
| User revokes entire connected app | Verify scope covers all expected grants/families. | Grant lifecycle. |
| JWT signing key compromised, only one token revoked | Incident persists; key trust response required. | Key compromise scope. |

**An HTTP 200 result from `/revoke` is not sufficient end-to-end proof.** You must verify **the token endpoint blocks refresh**, **RSs reject access tokens within SLA**, **which grant/family is affected**, and **the Client no longer retains credentials**.

## 26. Practice Scenarios

**Scenario A — Token does not exist, yet the endpoint returns 200.** A Client sends a random token and gets HTTP 200. Is it a security bug that the AS did not report "token not found"?

**Explanation:** No. RFC 7009 specifies a uniform success/invalid-token response after appropriate checks to avoid disclosing token existence.

**Scenario B — Valid secret, but another Client's token.** BFF A has a valid client secret and knows B's refresh token. Can it revoke B's R?

**Explanation:** The AS must verify the token belongs to the requesting Client. Knowing a string and authenticating as A does not grant permission to act on B's credentials.

**Scenario C — User logs out, yet the token still works.** The BFF only deleted the session cookie. An attacker still holds the access token. Why does the API still accept it?

**Explanation:** Local logout does not mean revoking tokens at the AS/RS. An unexpired bearer access token can continue to be accepted if the RS lacks revocation state or sender binding.

**Scenario D — JWT still has 8 minutes left.** The AS successfully revokes R; Orders API only verifies signature and `exp` on JWT A. Does A die immediately?

**Explanation:** Not by default. Short JWT TTLs, a denylist/introspection, or RS state checks are needed to block it early; otherwise, A can survive until `exp`.

**Scenario E — Wrong hint.** Refresh token R is sent with `token_type_hint=access_token`. May the AS trust the hint and treat it as an access token instead of determining the real type?

**Explanation:** No. The hint only assists lookup; token type and association must rely on trusted state.

**Scenario F — Unsupported access-token revocation.** The AS supports revoking refresh tokens but not access tokens; the Client sends an access token. What should happen?

**Explanation:** The system must handle capabilities/errors such as `unsupported_token_type`; never claim A was destroyed. If immediate blocking is needed, use other policies/RS mechanisms or choose a supporting architecture.

**Scenario G — R1 was already rotated.** The attacker has R2, and the user only requests revocation of the old R1. How do we ensure the attacker cannot keep refreshing?

**Explanation:** The AS must identify the **grant/token family** and apply appropriate revocation/reuse policies. Revoking only an old token may not affect R2 without lineage tracking.

**Scenario H — HTTP 200, yet introspection still returns active.** User revokes A at T0, while the RS caches `active=true` until T0+60s. What is this issue?

**Explanation:** **Propagation/cache delay**. The system must define TTL/cache invalidation and SLAs; do not use a 200 result to promise immediacy while the RS still caches.

**Scenario I — Client Credentials compromised.** A worker leaked its secret and access token. The team only called `/revoke` on the old access token. Is it safe yet?

**Explanation:** Not yet. A still-valid secret lets the attacker obtain new tokens. You must rotate/disable the client credential and investigate related tokens/grants.

**Scenario J — Token accessing tenant B data.** The RS receives a token with valid issuer/audience/scope, yet the user only has access to tenant A. Does revocation replace object permissions?

**Explanation:** No. The RS must verify tenant/owner and actual data permissions even when the token is not revoked.

**Scenario K — Endpoint taken from a user-supplied URL.** A form lets an admin enter `revocation_endpoint`, and the backend POSTs the refresh token there. What is the risk?

**Explanation:** Credential exfiltration/SSRF. The endpoint must come from verified trusted issuer metadata/configuration; never send secrets/tokens to an untrusted URL.

**Scenario L — Deleting local token before revoking.** The Client permanently deletes R from all storage before calling the AS. What happens if no copy remains?

**Explanation:** The Client may no longer have the value of R to present to the revocation endpoint. Design the processing order so the session is stopped safely right away, and remote revocation/failure is handled without keeping tokens around indefinitely out of control.

**Scenario M — Revoke times out.** The server executed the revocation, but the network dropped the response. Can we retry?

**Explanation:** Bounded retries are safe given RFC invalid-token behavior, while avoiding request storms and always treating the remote outcome as uncertain until confirmed appropriately.

**Scenario N — Does OIDC logout require revocation?** A user logs out of the OP. Are all OAuth access/refresh tokens of all RPs automatically invalidated?

**Explanation:** Not by default. OIDC logout and OAuth token revocation are separate mechanisms; system design determines how they are linked.

## Token Revocation Endpoint Implementation Checklist

1. **Understand the endpoint:** RFC 7009 is a Client-to-AS request to revoke a token, distinct from introspection/token endpoints and logout.
2. **Trusted issuer/endpoint:** Configured or fetched from verified RFC 8414 metadata, HTTPS/TLS, never accepting user-supplied URLs.
3. **Correct request:** POST `application/x-www-form-urlencoded`, `token` required, `token_type_hint` optional.
4. **Client authentication:** Confidential Clients use their registered method; public Clients do not treat `client_id` as a secret; verify token ownership by Client.
5. **Correct response semantics:** HTTP 200 for revoked/invalid tokens after appropriate checks; handle `invalid_client`, `invalid_request`, `unsupported_token_type` properly.
6. **Distinguish token types:** Refresh/access/ID/opaque/JWT; never use refresh tokens directly at RSs and never treat hints as truth.
7. **Define cascades:** Revoke a single token, token family, or grant; refresh → access revocation per capability and policy.
8. **Refresh rotation and reuse:** Manage lineage, atomic state, revoke descendants per policy, and alert on token theft/replay.
9. **Offline JWTs:** Short TTL and denylist/grant version/introspection when early blocking is required; never promise instant revocation if only checking `exp`.
10. **Opaque introspection:** Check `active`, cache TTL, error handling, and RS authorization.
11. **Protect transport/secrets:** Never log requests/Authorization/credentials, never send tokens in URLs, and prevent redirect SSRF/exfiltration.
12. **Manage caching/propagation:** Define SLAs and measure when RSs actually reject tokens; handle concurrency and network partitions.
13. **True logout/disconnect:** Block local session token use, perform remote revocation, clean up, bounded retry if uncertain, and communicate validity limits.
14. **Least privilege/multi-tenant:** Token association, scope/audience, and grants per Client/user/tenant; admins only revoke within their authorized scope.
15. **RS always authorizes:** Trusted issuer, signature/introspection, audience, token type, exp/nbf, scope, sender proof, and object/tenant authorization.
16. **Incident response:** Exposed refresh tokens, bearer tokens, client credentials, and private signing keys carry different blast radii—respond accordingly.
17. **Test failure paths:** Invalid/revoked tokens, wrong Client, wrong hint, unsupported type, 429/503/timeout, rotation races, JWT caches, mixed tenants, and bearer replay.

## Key Takeaways

**The revocation endpoint (RFC 7009)** accepts a **form POST** with `token` and an optional `token_type_hint`, over HTTPS and with policy-compliant **client authentication/association**. The AS responds **200 OK** for revoked or invalid tokens to avoid token enumeration; when a token type is unsupported, it may return **`unsupported_token_type`**. Revoking a **refresh token** primarily blocks requesting new tokens and may cascade to the grant/access tokens depending on AS capability; revoking an **access token** does not by default revoke the refresh token or disable the client secret. **Offline self-verifying JWTs can still be accepted by an RS until `exp` without a denylist/introspection/state check.** Therefore, a secure system must combine **token storage, refresh rotation/reuse detection, issuer/audience/scope validation, an RS revocation-state mechanism, client credential lifecycle management, and object-level authorization**. Logout, disconnect, revocation, and token expiration **are not the same operation**.

### References

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html)
- [OWASP — OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [Spring Security Reference — OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html)
- [Spring Security Reference — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
