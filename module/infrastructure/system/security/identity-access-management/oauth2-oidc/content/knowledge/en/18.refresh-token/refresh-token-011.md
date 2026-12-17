# Revocation, Withdrawn Consent, and Impact on Application Sessions

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Refresh token** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh, revocation, and defense against attacks across web, mobile, and service applications.

This is protocol-level security knowledge applicable across multiple platforms. The content does not depend on Java, Spring, or Spring Security.

A refresh token lets a client continue requesting access tokens under an issued authorization grant. When a user withdraws consent, a grant expires, an account is locked, or credential compromise is detected, the Authorization Server must be able to revoke token usage rights. The application also needs to handle the resulting impact on its own local session.

Three actions are frequently confused:

- **Token revocation**: asking the Authorization Server to invalidate a token and potentially related tokens within the same grant.
- **Consent withdrawal**: the user revoking permissions previously granted to an application; the OP/Authorization Server applies policy to revoke the corresponding grant or permissions.
- **Application logout**: the RP ending its local session, clearing cookies/sessions and credentials stored at the client. This does not automatically mean tokens have been revoked or that the SSO session at the OP has ended.

These actions can be coordinated, yet they do not replace one another. After this lesson, learners can:

- Properly send a refresh token revocation request to the Revocation Endpoint.
- Explain token revocation scope and its effect on other tokens in the same grant.
- Distinguish consent withdrawal, refresh token revocation, RP logout, and OP logout.
- Predict the impact on already issued access tokens and application sessions.
- Handle refresh errors after a grant is revoked without infinitely retrying.
- Design logout, token deletion, propagation, and post-revocation checks appropriate for web, mobile, and services.

## Revocation Endpoint and RFC 7009

OAuth 2.0 Token Revocation per RFC 7009 defines an endpoint for clients to ask the Authorization Server to revoke tokens. When supported, the endpoint is advertised in Authorization Server Metadata, typically via the `revocation_endpoint` field. Clients should obtain the endpoint from trusted issuer metadata or managed configuration rather than guessing the URL from the Token Endpoint.

The client sends the token to revoke over HTTPS via POST with `application/x-www-form-urlencoded`. If the client is confidential, it authenticates using its registered client authentication method. Public clients send `client_id` as required by the server and do not use fake secrets.

Example refresh token revocation request:

```http
POST /revoke HTTP/1.1
Host: identity.example
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=rt_opaque_value&token_type_hint=refresh_token
```

`token` is the actual refresh token value; the example uses a placeholder. `token_type_hint` helps the Authorization Server identify what type of token the client is submitting. It is a hint, not proof allowing the server to skip token identification.

Example success response:

```http
HTTP/1.1 200 OK
Content-Length: 0
```

Per RFC 7009, if the token was already revoked or is invalid, the endpoint still typically returns HTTP 200 to avoid leaking token state. Thus, HTTP 200 means the request was processed per protocol; the client cannot infer that the token was valid prior to the request.

### Token Revocation Scope

When a refresh token is revoked, the Authorization Server must prevent that token from being used to obtain new access tokens. RFC 7009 also recommends that the Authorization Server invalidate access tokens issued from the same authorization grant when revoking a refresh token, if supported by the server. Similarly, when an access token is revoked, the server should revoke related refresh tokens in the same grant.

The scope and speed of invalidation depend on implementation. Clients should not assume every already issued access token is instantly invalidated across all resource servers. Consider how APIs validate tokens, caching, and revocation state propagation mechanisms.

## Consent Withdrawal Differs from Logout

Consent is the decision allowing a client to access data or perform actions within a defined scope. When a user withdraws consent, the OP/Authorization Server may revoke the grant or tokens tied to that consent. However, RP session state and OP session state remain separate states.

| Action | What Changes | What Is Not Automatically Guaranteed |
|---|---|---|
| Refresh token revocation | That token can no longer be used to refresh | Cookie sessions at the RP do not necessarily vanish automatically. |
| Consent withdrawal at OP | Permissions/grant issued by the user can be revoked per policy | Not all already issued access tokens are instantly blocked at APIs doing local JWT verification. |
| RP logout | Application's local session ends | Grants, refresh tokens, and SSO sessions at the OP are not automatically revoked. |
| OP logout | SSO session at OP ends via OIDC logout mechanisms | RP sessions across all applications do not automatically close without coordinated logout mechanisms. |

Users can withdraw consent in the OP's application management page without reopening the RP. In many setups, the RP does not receive an immediate callback. Applications must handle refresh rejections, supported logout/revocation events, or grant status checks per system mechanisms.

### When Consent Is Withdrawn

An appropriate sequence of behaviors is typically:

1. The OP records the user's consent withdrawal and applies the corresponding grant/token revocation policy.
2. Subsequent refreshes are rejected, typically with `invalid_grant` or an appropriate protocol/provider error.
3. The RP marks the authorization grant unusable, stops background tasks, and deletes associated refresh tokens.
4. The RP decides per policy whether to end the local application session or only disable features requiring that consent.
5. If the user wants to use the feature again, the RP initiates a new authorization flow to request permissions and consent anew.

Never silently continue accessing resources with old tokens after learning consent was withdrawn. Conversely, do not interpret a transient network error as consent withdrawal; classify errors before changing account state.

## Impact on Already Issued Access Tokens

Revoking a refresh token definitively stops that revoked refresh token from refreshing at the Authorization Server. The impact on access tokens depends on how the resource server validates tokens.

| How API Validates Access Tokens | Possible Impact After Grant Revocation |
|---|---|
| Self-contained JWT verifying signature and claims offline | JWT may continue being accepted until `exp` unless the API performs additional revocation state checks. |
| Opaque token via introspection | Authorization Server can return `active=false` once revoked; latency depends on caching and introspection frequency. |
| JWT combined with denylist or principal/grant status | API can reject the token prior to `exp` if revocation updates are propagated and checked in time. |
| Sender-constrained token | API also checks proof of key/certificate possession; this mitigates replay but does not replace grant/revocation checks. |

Thus, Authorization Server revocation and resource server token blocking are two parts of the same design. High-risk systems can use short-lived access tokens, introspection, denylists, event propagation, or grant status checks. Caches must use TTLs aligned with the maximum revocation latency acceptable to the business.

## RP Sessions, OP Sessions, and Tokens Have Independent Lifecycles

In OIDC, the RP creates an application session after verifying the ID Token. The OP may maintain a separate SSO session using cookies on the OP domain. Access tokens and refresh tokens have their own lifecycles managed by the Authorization Server.

```mermaid
flowchart TD
    A[OP authenticates End-User] --> B[RP verifies ID Token]
    B --> C[RP creates application session]
    A --> D[OP maintains SSO session]
    B --> E[Authorization Server issues access/refresh tokens]
    C --> F[RP cookie/session]
    D --> G[OP cookie/session]
    E --> H[Token grant]
    I[User withdraws consent] --> J[OP revokes grant/token per policy]
    J --> H
    J --> K[Refresh rejected]
    K --> L[RP stops tasks and handles local session]
    F -. does not auto-expire .-> L
    G -. does not auto-end .-> J
```

Key consequences:

- RP logout can clear application cookies while the OP still retains its SSO session. The next login might not require re-entering credentials.
- Revoking a refresh token blocks minting new access tokens, yet the RP cookie remains until the application ends its session.
- Consent withdrawal may not send a direct notification to the RP; the RP might only discover it when a refresh or API call fails.
- OP logout can be coordinated via RP-Initiated Logout, Front-Channel Logout, or Back-Channel Logout when supported and properly registered by the parties.
- Logout protocols do not by themselves replace token revocation; if API access must cease, appropriate grant/token revocation mechanisms must also be applied.

## Designing RP Logout When Token Revocation Is Needed

When a user chooses to log out, the RP must define its policy: terminate only the local session, revoke the refresh token, or also request OP logout. For applications storing refresh tokens, a safe workflow generally includes:

1. Mark the session as terminating so no parallel refresh requests are started.
2. Retrieve the refresh token from server-side storage or appropriate secure storage.
3. Send a request to the Revocation Endpoint over HTTPS, authenticating the client if required.
4. Delete the refresh token and access token from storage after handling the request per policy; do not retain tokens for arbitrary retries.
5. Destroy the RP session, rotate/invalidate the session identifier, and clear cookies using appropriate attributes (`Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain` per design).
6. If OP logout is required, redirect to the End Session Endpoint per OIDC RP-Initiated Logout and validate registered redirect URIs.
7. Display a clear logout status; never claim all OP sessions or all access tokens have disappeared without corresponding guarantees.

If the revocation request fails due to a network error, the RP should still terminate the local session per policy and record the pending state. Never leave the user's session active merely because the OP is temporarily unreachable. Credentials must be deleted/marked unusable on the client; a backend can queue bounded revocation retries if it temporarily retains the token under a security process.

## Handling Refresh Errors After Revocation

When a refresh request returns an error, the client must distinguish deterministic errors from transient errors:

| Error/Scenario | Handling |
|---|---|
| `invalid_grant` | Refresh token is no longer valid, expired, revoked, mismatched with grant/client, or reused. Stop using that token, delete/mark grant invalid, and require new authorization when needed. |
| `invalid_client` | Client authentication failed. Check registration/credentials; never fall back to weaker authentication methods. |
| `invalid_scope` | Requested scope is invalid or exceeds granted permissions. Do not retry the same request; request new authorization if additional permissions are needed. |
| `temporarily_unavailable`, timeout, or network error | May retry with backoff and jitter if the request can be processed safely; watch out for ambiguous responses under rotation. |
| `interaction_required` or provider re-login requirement | Transition to an appropriate interactive authorization flow; do not loop refreshes infinitely. |

If refresh tokens are rotated, a successful response may already have invalidated the old token. If connectivity drops after the Authorization Server processed the request but before the client received the new token, the client does not know which token remains valid. Avoid repeatedly resending the old token, as doing so can trigger reuse detection and revoke the entire token family. Design ambiguous-state handling per provider policy, such as forcing re-authorization when safe recovery is not possible.

## Synchronizing Multiple Requests and Multiple Devices

An application may send multiple concurrent requests when an access token is nearing expiration. If each request uses a rotated refresh token, a race condition can occur:

1. Requests A and B both read refresh token R1.
2. A refreshes successfully and receives R2; the Authorization Server invalidates R1.
3. B submits R1 next and is flagged as replay/reuse.
4. Under reuse detection policy, the Authorization Server may revoke the token family or grant.

To mitigate this risk:

- Use single-flight/refresh locking per session or grant so only one request refreshes at a time.
- Atomically persist new tokens and grant state before letting other requests proceed.
- Use versioning/compare-and-swap or transactions to prevent overwriting newer tokens with stale data.
- Isolate refresh tokens per device or session if supported by the provider; do not share one rotated token across independent devices.
- If a refresh response outcome is ambiguous, do not infinitely resend the old token; execute recovery per policy.

Depending on the provider, each device may have its own consent/session or share one grant. When a user withdraws app-wide consent, the corresponding scope must be revoked across all devices; when a user logs out of one device only, other sessions do not necessarily have to be revoked unless required by policy.

## Restoring Permissions After Consent Withdrawal

After consent is withdrawn, the RP must not fabricate a new grant or silently re-request permissions in the background. If the user actively re-enables the feature:

1. Explain what data and actions the application needs to access.
2. Initiate a new authorization request with minimal scopes.
3. Use fresh `state`, `nonce`, and PKCE transaction values.
4. Let the OP process authentication/consent per policy.
5. Store new tokens only after authorization completes and token validation succeeds.
6. Record the new grant as a new authorization lifecycle; never reuse the old refresh token.

If the user declines, the application must keep the feature restricted or clearly notify the user that it cannot operate. Never continue calling APIs with old access tokens once permissions are known to be revoked.

## Comprehensive Example

A document storage application has background file read and sync permissions granted via user consent. The application uses Authorization Code Flow and receives an access token and refresh token.

1. The user visits the OP's account management page and revokes permissions for the storage application.
2. The OP records consent withdrawal and revokes the grant/refresh token per policy.
3. The RP cookie session remains active because the RP has not received a logout event. The user may still see the app UI, though sync permissions are gone.
4. When a background job attempts to refresh the token, the Token Endpoint returns `invalid_grant`. The RP stops the job, deletes the refresh token, marks the OP connection revoked, and does not retry the old token.
5. The RP halts API requests relying on the revoked grant. If the resource server still accepts old JWT access tokens until `exp`, the system needs short token lifetimes or introspection/denylist/event mechanisms to meet desired revocation latency.
6. The app notifies the user that access was revoked and prompts them to reconnect if they wish to use the feature. Reconnecting initiates a new authorization transaction and grant.
7. If the user chooses RP logout, the app ends its local session; if OP SSO also needs to end, it additionally executes OIDC logout per configuration.

This example shows that consent withdrawal, token revocation, and RP logout are related yet distinct states that must be explicitly coordinated.

## Common Mistakes and Defenses

| Mistake | Consequence | Defense |
|---|---|---|
| Thinking HTTP 200 from revocation proves the token was previously valid | Misinterpreting endpoint output | Understand 200 means the request was processed; RFC 7009 does not reveal prior token status. |
| Thinking revoking a refresh token always invalidates JWT access tokens instantly | APIs may keep accepting old tokens | Design access token lifetimes, introspection, denylists/caches, or event propagation. |
| Treating RP logout as token revocation | Refresh token remains usable if unrevoked | Revoke tokens explicitly and clear RP session per policy. |
| Treating consent withdrawal as OP logout | SSO session at the OP may still remain active | Coordinate grant revocation and OIDC logout if needed. |
| Failing to handle `invalid_grant` on refresh | Client keeps retrying a revoked credential | Stop refreshing, mark grant revoked, and require new authorization. |
| Retrying old token after rotation when response is lost | Can trigger reuse detection and revoke token family | Single-flight, atomic persistence, and safe recovery for ambiguous outcomes. |
| Clearing cookies while retaining refresh tokens | Tokens can still mint new access tokens | Delete/revoke tokens and terminate sessions in one unified workflow. |
| Assuming every RP receives instant consent withdrawal events | Sessions or background jobs keep running until the next check | Design handling for refresh/API rejections; use events/introspection when supported. |

## Key Principles to Remember

- The Revocation Endpoint per RFC 7009 receives tokens via HTTPS POST; client authentication applies per registration and `token_type_hint` is only a hint.
- HTTP 200 does not reveal whether a token was originally valid or already revoked.
- Revoking a refresh token prevents refreshing with that token; related access tokens may require introspection, denylists, events, or short lifetimes to be blocked early.
- Consent withdrawal, RP logout, and OP logout are three distinct actions; coordinate them according to security and UX goals.
- When refresh returns `invalid_grant`, stop using the token, delete/mark the grant invalid, and request new authorization when needed.
- With rotation, synchronize refreshes with single-flight/locking and persist new tokens atomically; avoid concurrently sending the same old token.
- When a user re-grants consent, initiate a new authorization transaction and grant; never reuse a revoked refresh token.
