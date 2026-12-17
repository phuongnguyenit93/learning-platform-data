# Do Not Send Refresh Tokens to Resource Servers

A refresh token is a credential used by an OAuth client to request a new access token from the Authorization Server. A Resource Server (API) only needs an access token intended for that specific API to verify access rights. Therefore, clients **must not send refresh tokens to Resource Servers**, including in `Authorization` headers, query strings, request bodies, cookies, or API request metadata.

If a refresh token is sent to an API, it may be recorded in access logs, APM, traces, proxies, error reports, or handled by components not responsible for token lifecycle management. A recipient obtaining the refresh token could try exchanging it at the Authorization Server for new access tokens. This widens credential exposure and increases the risk of prolonged unauthorized access. The core principle is strict destination separation: **refresh tokens go only to Authorization Server-designated endpoints; access tokens go to Resource Servers with matching audiences**.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module focuses on distinguishing OAuth 2.0 for authorization from OpenID Connect for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. The content applies at the general protocol and security architecture level, independent of Java, Spring, or any specific framework.

## 1. Distinguishing Access Tokens and Refresh Tokens

The two tokens have different roles, recipients, and lifecycles.

| Attribute | Access Token | Refresh Token |
|---|---|---|
| Purpose | Present access rights when calling a Resource Server/API. | Request a new access token from the Authorization Server. |
| Intended Recipient | Resource Server with matching audience/resource. | Authorization Server at the token endpoint; certain management endpoints like revocation/introspection may also receive it per specification. |
| Who Uses It? | OAuth client sends token with API request; Resource Server verifies it. | OAuth client sends token in a refresh grant. |
| Permission Content | Typically expresses audience/resource, scope, subject/client, and expiration per token profile. | Represents a grant/delegation that may continue being used; may be opaque and contain no readable claims. |
| Lifecycle | Usually shorter; API checks expiration. | Can be longer, governed by absolute lifetime, inactivity lifetime, rotation, and revocation policies. |
| If Compromised | Can be used to call APIs within token scope and lifetime. | Can be exchanged for new access tokens, causing prolonged impact. |
| Sent to API? | Yes, if issued for that API. | No. |

A refresh token is not a long-lived access token. It is a distinct credential type sent to the Authorization Server to execute a refresh grant. Never use a refresh token in place of an access token simply because the API and Authorization Server belong to the same product or domain.

## 2. The Correct Flow: Refresh at the Authorization Server, Call APIs with Access Tokens

After the user completes authorization, the client may receive an access token and a refresh token. When the access token expires or a new token is needed, the client sends the refresh token to the token endpoint. The client then uses the new access token to call the Resource Server.

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization Server / Token endpoint
    participant RS as Resource Server / API
    C->>AS: Refresh grant + refresh_token
    AS->>AS: Validate client, grant, expiry, rotation, and policy
    AS-->>C: New access token (+ new refresh token if rotated)
    C->>RS: API request + Authorization: Bearer access_token
    RS->>RS: Validate access token, audience, expiry, and permissions
    RS-->>C: API response
```

Example refresh request:

```http
POST /token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded
Cache-Control: no-store

grant_type=refresh_token&refresh_token=<refresh_token>
```

Confidential clients must authenticate via their registered method, such as client authentication using a private key or mTLS. Public clients cannot keep a static client secret; the Authorization Server may require sender-constrained tokens or rotation per policy. Clients must send refresh tokens over HTTPS to the official token endpoint obtained from the Authorization Server's trusted configuration/metadata.

After receiving the new access token, the client calls the API:

```http
GET /v1/invoices HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

The API receives only an access token scoped for its resource. The client adds no refresh token to the headers, body, or query string of this request.

## 3. Why Does a Resource Server Not Need a Refresh Token?

A Resource Server's job is to validate the access token and decide whether to permit the API operation. It is not responsible for renewing the client's grant. If an access token expires, the API returns an appropriate authentication error; the client handles it by calling the token endpoint for a new token and retrying the request per policy.

Role separation limits each component's privileges:

- The Authorization Server manages clients, grants, consent, refresh tokens, token issuance, revocation, and policies.
- The Resource Server validates access tokens, audience/resource, scopes/permissions, and data access rights.
- The client holds refresh tokens in protected storage, coordinates refreshes, and sends only access tokens to APIs.

A system might deploy the Authorization Server and Resource Server on the same infrastructure or domain. Even then, endpoint roles remain distinct. Refresh tokens are sent only to the token endpoint or an explicitly designated Authorization Server endpoint; never send them to business API routes.

## 4. Risks of Sending Refresh Tokens to Resource Servers

### Leakage Through Logs and Telemetry

Resource Servers and surrounding infrastructure routinely log request metadata for observability. If a refresh token appears in a URL, header, or body, it can be captured in:

- CDNs, reverse proxies, load balancers, and API gateways.
- Web server access logs, application logs, and exception stack traces.
- APM tools, distributed tracing, crash reports, and session replays.
- SIEMs, centralized log stores, and backups.
- Debugging tools, packet captures, or support bundles.

Purging tokens from logs afterward can be difficult because data has already replicated across systems.

### Expanding Credential Exposure Scope

A Resource Server might be a third-party service, a microservice operated by another team, or an API with its own storage policies. Sending a refresh token there hands over a higher-value credential than the API requires. If the API is compromised, the refresh token can be extracted and used at the token endpoint if the attacker satisfies remaining constraints.

### Token Confusion and API Design Flaws

If an API accepts both access tokens and refresh tokens without clear distinction, endpoints can accidentally accept credentials for unintended purposes. This blurs the boundary between client authentication against the Authorization Server and API request authorization. APIs should accept only access tokens conforming to the profile designed for their resources.

### Harder Revocation and Investigation

A refresh token may belong to a token family or grant used across many requests. If disseminated across multiple services, an organization must locate every copy and component that processed the token to assess an incident. This raises the cost of revocation and investigation.

## 5. Never Place Refresh Tokens Anywhere in API Requests

All of the following locations are improper for sending refresh tokens to Resource Servers:

| Location | Why Unsafe / Improper |
|---|---|
| `Authorization: Bearer <refresh_token>` | API may mistake the token for a bearer access token; refresh tokens are not meant for resources. |
| Query string `?refresh_token=...` | URLs appear in logs, browser history, referrers, caches, and analytics. |
| JSON request body | Middleware, body logging, or error reporting can capture the token. |
| Cookie sent to API | Cookies can be forwarded to domains/routes not needing this credential; easily confused with session cookies. |
| Custom headers like `X-Refresh-Token` | Still a credential inside an API request and can be logged by proxies/APMs. |
| WebSocket URL or handshake query | Token can be saved in handshake logs or telemetry. |
| Header forwarding across microservices | Refresh token propagates across services that have no need for refresh rights. |

No encoding scheme or header renaming makes sending a refresh token to a Resource Server appropriate. If one API needs to call another API, it should receive an appropriate access token or use dedicated token exchange/workload identity mechanisms.

## 6. When an Access Token Expires: How Should the Client Handle It?

An API typically returns `401 Unauthorized` when an access token is expired or invalid. Clients must distinguish token errors from permission errors:

1. If the access token is expired and a valid refresh token exists, the client sends a refresh grant to the token endpoint.
2. If the refresh succeeds, the client saves the new access token and the new refresh token if rotation is enabled.
3. The client retries the API request once with the new access token, if the operation can be safely retried.
4. If the API returns `403 Forbidden` due to missing scope/permissions, a refresh token cannot add permissions; the client needs an appropriate authorization/consent flow.
5. If the token endpoint returns `invalid_grant`, the client stops using that refresh token and prompts the user to re-authorize when needed.
6. On network errors or temporary provider unavailability, the client executes bounded retries with backoff and never sends the refresh token to an API to "try" elsewhere.

```mermaid
flowchart TD
    A[Client calls API with access token] --> B{API response}
    B -- 2xx --> C[Continue]
    B -- 401 expired token --> D[Client calls token endpoint with refresh token]
    D --> E{Refresh succeeded?}
    E -- Yes --> F[Securely save new tokens]
    F --> G[Retry API request per policy]
    E -- invalid_grant --> H[Stop using old token and require re-authorization]
    E -- Transient error --> I[Bounded backoff]
    B -- 403 insufficient permissions --> J[Do not refresh to expand permissions; handle authorization/consent]
```

Never retry infinitely. If an API request has side effects, use an idempotency key or mechanism ensuring the action does not execute twice when the outcome of the prior request is unknown.

## 7. Refresh Token Rotation and Handling Old Tokens

When an Authorization Server enables refresh token rotation, each successful refresh can return a new refresh token and invalidate the old token. The client must atomically replace the old token with the new token in storage.

Example:

```text
Client holds RT-1
    |
    +-- POST /token to Authorization Server
            |
            +-- receives AT-2 and RT-2
                    |
                    +-- stores RT-2, stops using RT-1
```

If a client sends a refresh token to a Resource Server, the API might capture the old token in logs or traces. As the client keeps rotating, copies of old tokens lingering in API infrastructure could trigger reuse events if ever attempted at the token endpoint. Keeping refresh tokens away from APIs therefore also reduces reuse risk from leaked copies.

Clients must avoid concurrent refreshes with the same token unless supported by the provider. Multiple simultaneous requests can cause one request to rotate the token while another sends the old token. Use per-session single-flight/locking, save new tokens securely, and handle network errors per provider policy.

## 8. Revocation and Introspection: Authorization Server Endpoints, Not Business APIs

Certain other OAuth endpoints accept tokens as parameters, but their roles differ from Resource Servers:

- **Token endpoint:** receives refresh tokens in refresh grants to issue new access tokens.
- **Revocation endpoint:** receives tokens to revoke per RFC 7009; clients send tokens to the published Authorization Server/revocation endpoint.
- **Introspection endpoint:** allows authorized callers to inspect token status per RFC 7662; this endpoint belongs to the Authorization Server or an authorized system.
- **Resource Server/API:** receives access tokens to protect resources; does not receive refresh tokens.

Example revocation request:

```http
POST /revoke HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded

token=<refresh_token>&token_type_hint=refresh_token
```

This example sends the refresh token to the Authorization Server's revocation endpoint, not a business API. Clients must authenticate as required by the endpoint, use HTTPS, and never log request bodies. `token_type_hint` is a hint; the Authorization Server still identifies the token per its own rules.

## 9. Storage Architecture by Client Type

### Web Backend or Backend-for-Frontend (BFF)

The backend holds refresh tokens in an access-controlled server-side session store or secret store. The browser typically holds only a `Secure`, `HttpOnly`, and appropriately scoped `SameSite` application session cookie. When calling APIs, the backend retrieves the appropriate access token and sends only the access token to the Resource Server.

Never embed refresh tokens in HTML, JavaScript bundles, browser storage, or cookies readable by JavaScript. Never forward refresh tokens to downstream APIs when those APIs only need access tokens.

### Browser-Based SPAs

SPAs are public clients where protecting long-lived credentials against XSS or malicious extensions is difficult. Evaluate using a BFF to keep refresh tokens server-side. If the provider allows SPAs to use refresh tokens, follow rotation/sender constraint requirements and current storage guidance; never include refresh tokens in API requests.

### Mobile Native

Store refresh tokens in OS-provided secure storage. Only send them to the Authorization Server's token endpoint. When calling APIs, use access tokens. On logout or device unlink, delete local tokens and call the revocation endpoint if supported.

### CLIs and Devices

Store tokens in the OS credential store or an appropriate secret store; avoid plaintext in config files, shell history, and long-lived environment variables. If devices are shared or data extraction is a risk, consider avoiding long-lived refresh token storage.

### Machine-to-Machine

The Client Credentials Grant per RFC 6749 does not use refresh tokens in token responses. Workloads typically re-authenticate with the Authorization Server to get new access tokens. Never fabricate refresh tokens for workloads or send workload credentials to Resource Servers.

## 10. How Should Resource Servers Reject Refresh Tokens?

Resource Servers need an explicit token contract:

1. Accept only access tokens matching configured issuer, audience/resource, and token profile.
2. Verify signature or introspection, expiration, scopes/permissions, and required claims.
3. Never accept ID tokens or refresh tokens as access tokens.
4. For JWTs, use the agreed access token profile; for example, RFC 9068 defines the JWT Profile for Access Tokens with typ `at+jwt`. Do not infer token type merely because a payload is a JWT.
5. For opaque tokens, use introspection or provider-supported verification mechanisms; never attempt to decode opaque token strings.
6. Return appropriate authentication errors when a token has the wrong type, wrong audience, or is expired; never reflect the token in error messages.
7. Ensure gateways and middleware do not automatically forward refresh tokens or unnecessary credentials to downstream services.

OAuth does not mandate that all access tokens be JWTs, and refresh tokens are typically opaque. Thus, APIs should not rely on a simple string heuristic to classify tokens. The safe approach is accepting only tokens issued under the resource's profile and rejecting non-conforming credentials.

## 11. Controlling Logs, Tracing, and Operational Support

Refresh tokens must be excluded from all telemetry. Use an allowlist of logged fields rather than logging entire requests/responses.

Never log:

- `refresh_token` and `access_token`.
- `Authorization` headers, cookies, or client assertions.
- Bodies of token requests, refresh requests, or revocation requests.
- URLs containing tokens in query strings.
- Raw token responses from the Authorization Server.

Safer fields that can be logged include:

```json
{
  "event": "oauth_token_refresh",
  "client_id": "invoice-web",
  "result": "success",
  "provider": "primary-idp",
  "request_id": "req-2c7e91",
  "duration_ms": 84
}
```

Do not log token values or token hashes as default correlation IDs. Use system-generated random request IDs to correlate logs. Audit CDNs, proxies, API gateways, application loggers, APMs, SIEMs, and backup systems.

## 12. Handling Accidental Refresh Token Transmission to a Resource Server

If a refresh token is discovered in API requests, logs, or telemetry:

1. Determine which systems actually received the token, over what timeframe, and whether it was recorded.
2. Determine what level of token rotation, reuse detection, and token/grant/family revocation the provider supports.
3. If exposure is plausible, revoke the refresh token or related grant at the Authorization Server; if needed, terminate sessions and require re-authorization.
4. If rotation is enabled, check for reuse events and handle the possibility that the provider revoked the token family.
5. Purge or restrict access to records containing the token per sensitive data handling procedures; check copies in SIEM, APM, backups, and support bundles.
6. Fix the client so refresh tokens go only to the appropriate token/revocation/introspection endpoints.
7. Fix API gateways and middleware so credentials outside the API contract are never forwarded.
8. Generate a fresh test transaction and verify the token no longer appears in API requests or telemetry.

Never merely delete the token from logs while skipping revocation. If the credential was stored in an out-of-control system, assess access and potential usage before determining incident severity.

## 13. Common Implementation Mistakes

- **Sending all tokens in the same header:** a refresh token is not an access token; APIs accept only access tokens.
- **Putting refresh tokens in query parameters so the API can auto-refresh:** URLs leak into logs, history, referrers, and caches; refreshing must happen at the token endpoint.
- **Sending refresh tokens in API bodies "for convenience":** unnecessarily widens API processing and logging scope.
- **Forwarding refresh tokens across microservices:** increases the number of components able to read or store the credential.
- **Using refresh tokens to call introspection/revocation on business APIs:** these endpoints belong to the Authorization Server or authorized systems, not resource routes.
- **Treating `401` and `403` identically:** `401` may require refresh/re-authentication; `403` typically indicates insufficient permissions and is not solved by refreshing alone.
- **Retrying side-effecting requests infinitely:** can create duplicate operations; requires idempotency and bounded retries.
- **Ignoring rotation during concurrent refreshes:** can trigger reuse detection and revoke the token family.
- **Assuming mTLS on the token endpoint makes refresh tokens safe to send to APIs:** mTLS secures client authentication at the configured endpoint; it does not change the intended destination of refresh tokens.
- **Assuming Client Credentials issues refresh tokens:** per RFC 6749, the Client Credentials Grant does not issue refresh tokens in token responses.

## 14. Testing Matrix

| Test Case | Expected Result |
|---|---|
| Client refreshes token at correct token endpoint | AS validates grant/client and issues new access token if policy allows. |
| Client sends access token to API with matching audience | API validates token and enforces permissions. |
| Client sends refresh token in Authorization header to API | API rejects due to wrong token profile/credential type. |
| Client sends refresh token in API query/body | API does not process it; gateway does not log token and request is rejected. |
| API returns `401` due to expired access token | Client refreshes at AS, then safely retries with new access token. |
| API returns `403` due to missing scope | Client does not refresh to escalate permissions; handles authorization/consent appropriately. |
| Token endpoint returns `invalid_grant` | Client stops using old refresh token and requests new authorization when needed. |
| Refresh rotation returns new token | Client persists new token atomically and stops reusing old token. |
| Token endpoint temporarily unavailable | Client performs bounded retries; never sends refresh token to APIs. |
| Revocation request | Refresh token is sent to the AS revocation endpoint, not to a Resource Server. |
| Logging and APM | No refresh tokens, access tokens, Authorization headers, or raw token bodies appear. |
| M2M Client Credentials | Workload gets new access token via client authentication; no refresh token expected. |

## 15. Summary Takeaways

Refresh tokens are used to request new access tokens at the Authorization Server; access tokens are used to call Resource Servers with matching audiences/resources. Never send refresh tokens to APIs in headers, queries, bodies, cookies, custom headers, or downstream requests. When an access token expires, the client calls the token endpoint with the refresh token, handles rotation and persists new tokens securely, and then calls the API using the access token. Revocation and introspection are also endpoints of the Authorization Server or authorized systems, not business APIs. Resource Servers must validate the exact access-token profile and reject wrong token types. Enforcing destination separation, protecting refresh tokens in storage, scrubbing telemetry, and maintaining a revocation process upon exposure dramatically limit blast radius.

## Reference Standards

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, Section 1.5 Refresh Token, Section 4.1 Authorization Code Grant, Section 4.4 Client Credentials Grant, and Section 6 Refreshing an Access Token.
- RFC 7009 — *OAuth 2.0 Token Revocation*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*.
- RFC 9068 — *JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
