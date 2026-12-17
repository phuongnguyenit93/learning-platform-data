# Revoking Refresh Tokens and Access Tokens by Provider Capabilities

In OAuth 2.0, an access token allows a client to call a resource server within the granted scope of permissions. A refresh token allows a client to request a new access token at the authorization server without requiring the user to repeat the entire authorization flow. When a user withdraws consent, an administrator disables an application, credentials are leaked, or a device is lost, the system needs a way to terminate the ability to use the related tokens.

Token revocation is the operation of asking the authorization server to invalidate a token. RFC 7009 defines the revocation endpoint for clients to submit the token to revoke. However, actual effectiveness depends on the token type, how the provider manages grants, and how resource servers verify token state. Revoking a refresh token generally prevents obtaining new access tokens; already-issued access tokens may remain usable until expiration if APIs only verify JWT signatures locally.

Therefore, revocation design must consider the authorization server, client, and resource server simultaneously. The client stops using the token and deletes local copies; the provider processes the token/grant per policy; the resource server needs a mechanism to recognize revoked tokens if immediate blocking is required. This content applies to web, mobile, SPA, and service-to-service architectures, independent of Java or Spring Security.

## Two Token Types and Revocation Goals

Access tokens and refresh tokens serve different roles, so their revocation methods and impacts also differ:

| Token | Where Sent | Purpose | Typically Desired Impact on Revocation |
|---|---|---|---|
| Access token | Resource server/API | Access resources according to audience and scope | Prevent the API from accepting the token for subsequent requests |
| Refresh token | Authorization server token endpoint | Obtain new access tokens | Prevent the client from continuing to refresh access tokens from that grant |

Refresh tokens typically have longer lifetimes and can produce many access tokens throughout a grant. Revoking the refresh token is a critical step to stop continued issuance of new tokens. However, revoking a refresh token does not automatically guarantee that all previously issued access tokens immediately lose validity.

Access tokens may be opaque tokens or self-contained JWTs:

- With **opaque tokens**, resource servers typically call an introspection endpoint or use a state mechanism provided by the provider. Once revocation status is updated, the API can reject the token on the next check.
- With **self-contained JWTs**, resource servers may only verify signature, issuer, audience, and expiration. Without online status checks or a revocation list, an issued JWT may remain valid until `exp`.

Do not assume that because a provider supports a revocation endpoint, every API immediately knows a token has been revoked. Explicitly verify provider capabilities and the status-checking mechanism at each resource server.

## Revocation Endpoint per RFC 7009

RFC 7009 defines an endpoint for clients to send tokens to be revoked. Authorization servers typically publish the endpoint address in metadata. In OAuth Authorization Server Metadata, the **revocation_endpoint** field indicates the supported URL. Clients must obtain the endpoint from trusted metadata or issuer configuration—never construct URLs dynamically or take URLs from unverified tokens.

Requests are typically HTTP POST with URL-encoded form content:

~~~http
POST /revoke HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

token=<token-to-revoke>&token_type_hint=refresh_token
~~~

Key parameters:

- **token**: the token to revoke. This parameter is required.
- **token_type_hint**: a hint indicating the token type, such as `refresh_token` or `access_token`. This parameter is optional; the server may ignore it if it cannot determine the token type.

Confidential clients authenticate at the endpoint using their registered method. Public clients lack a trustworthy shared secret; they send identification information according to provider-supported rules. Clients must only send tokens to the revocation endpoint over TLS. Do not place tokens in URLs, query strings, shell arguments, or logs.

Example of revoking an access token:

~~~http
POST /revoke HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

token=<access-token>&token_type_hint=access_token
~~~

This is a structural example. The client must use the exact endpoint, authentication method, and token types supported by the provider. Some providers may not support direct access token revocation or may have specific rules for related tokens under the same grant.

## Interpreting Revocation Responses

According to RFC 7009, if the request is validly processed, the authorization server returns HTTP 200. A successful response does not necessarily indicate whether the token previously existed or was still active. The server may return 200 even when the token is invalid or already revoked, to avoid leaking token state to the caller.

Therefore, clients should interpret a 200 response as confirmation that the revocation request was processed by the endpoint per protocol—not as independent proof that every resource server has blocked the token immediately.

If client authentication fails or the request is invalid, the server may return the corresponding OAuth error. Clients must distinguish client authentication errors, request format errors, and network errors. Do not retry infinitely when credentials are wrong or the endpoint explicitly rejects the request.

After sending a revocation request:

1. Record the processing outcome as an event containing no token value.
2. Immediately stop using that token on the client.
3. Delete the token from local caches/storage after handling according to policy.
4. Stop background tasks that depend on the revoked grant.
5. If immediate access token blocking is required, verify whether the provider offers a mechanism to update state at resource servers.

## Revoking Refresh Tokens and Related Tokens

A refresh token may belong to a grant or token family, especially when the provider applies rotation. When revoking a refresh token, the authorization server may invalidate that token and related tokens per its policy. RFC 7009 permits the server to revoke other tokens based on the same authorization grant, though exact scope depends on the implementation.

Possible provider behaviors:

| Provider Behavior | Operational Meaning |
|---|---|
| Invalidates only the submitted refresh token | Client cannot use that token to refresh; already-issued access tokens may remain valid |
| Invalidates the entire token family | Related refresh tokens in the rotation chain can no longer be used |
| Invalidates the grant or consent | Other tokens issued from the same grant may be affected |
| Also revokes related access tokens | Resource servers must detect the new state via a provider-supported mechanism |
| Revokes by session or account | May affect multiple clients/sessions; confirm scope before operating |

Do not assume all providers behave the same way. Provider documentation must specify how token families, grants, consent, and sessions relate; some providers offer dedicated administrative APIs to revoke grants or all user sessions.

With refresh token rotation, if an old token is reused after being rotated, the authorization server can detect replay and revoke the entire token family. Clients must store new tokens atomically, synchronize refresh operations, and stop using old tokens. If replay is detected, treat it as an indicator that credentials may have been copied.

## Revoking Access Tokens by Resource Server Capability

The impact of revocation on access tokens depends on how the API verifies tokens:

| Resource Server Verification Method | Revocation Awareness Capability |
|---|---|
| Self-verified JWT signature and `exp`, no state check | Typically continues accepting the token until `exp` |
| Opaque token via per-request introspection | Can receive `inactive` status on the next introspection check |
| Cached introspection | Delayed by up to cache TTL or an invalidation mechanism |
| JWT combined with a `jti` denylist | Can reject revoked tokens once the denylist is updated |
| JWT combined with revocation events / grant status | Can update quickly if the event channel is trusted and reaches all nodes |

### Opaque Tokens and Introspection

The resource server sends the token to the introspection endpoint to ask whether it is still active. RFC 7662 defines the introspection response with an **active** claim. Once the provider updates revocation status, introspection can return `active=false` on subsequent checks.

If the resource server caches introspection results, TTL must be bounded by revocation requirements. Longer caches reduce load but extend the window during which a revoked token continues to be accepted. For sensitive APIs, shorter TTLs or online checks for critical operations may be used.

The introspection endpoint is also a sensitive endpoint. Resource servers must authenticate when calling it, protect credentials, send tokens only to the correct issuer, and avoid logging tokens. Do not allow public clients to freely introspect other parties' tokens unless the provider specifically designed it for that purpose.

### Self-Contained JWTs and Denylists

Self-contained JWTs enable local verification but are difficult to revoke immediately if resource servers do not query state. One option is a denylist containing a token identifier such as `jti` or a securely generated fingerprint. When a token is revoked, the system adds its identifier to the denylist; the API checks the denylist after verifying the signature.

Denylists must be distributed consistently to every instance, have a TTL not exceeding the token lifetime, and be protected against unauthorized modification. Do not store raw bearer tokens in the list if `jti` or a fingerprint can be used. If a JWT lacks `jti` and the profile provides no suitable identifier, another identification mechanism must be defined by design; do not invent ad-hoc claims on already-issued tokens.

Another approach is using revocation events or grant versions. Resource servers receive updates from the authorization server and reject tokens tied to invalidated grants. The event channel must be authenticated, tamper-resistant, handle disconnects, and resynchronize state after node restarts.

## Choosing an Appropriate Access Token Lifetime

Short-lived access tokens reduce the usability window after theft or revocation when resource servers have not yet received updated state. However, overly short TTLs increase token request frequency and load on the authorization server.

Choose TTL based on:

- Sensitivity of the resources and API actions.
- Online revocation or state distribution capabilities.
- Latency and availability of the authorization server / introspection endpoint.
- Client ability to cache tokens and refresh safely.
- Risk of token theft in the runtime environment.
- Operational requirements when the provider or network is temporarily unavailable.

Do not use short TTLs as a substitute for all other protections. Tokens still need narrow audience and scope, TLS, secure storage, resource-level authorization controls, and incident response processes.

## Scenarios Requiring Revocation

| Scenario | Client Action | Provider / Resource Server Action to Consider |
|---|---|---|
| User chooses to disconnect the app | Stop background tasks, revoke refresh token/grant if available, delete local credentials | Revoke grant or related tokens per consent scope |
| Device lost | Report lost device, stop using tokens, remote wipe if available | Revoke refresh tokens, sessions, or grants bound to the device |
| Client secret / private key compromised | Stop client or rotate credentials per incident plan | Disable credentials/client, revoke related tokens, and investigate |
| Refresh token replayed | Stop refreshing, do not reuse old token, require re-authentication | Revoke token family/grant per rotation policy |
| Employee leaves organization | Stop tasks using that identity | Revoke grants/sessions and enforce account policy |
| API permissions narrowed | Stop actions no longer allowed | Revoke or replace grant; update policy at resource server |
| Account locked | Stop tasks acting on behalf of the user | Disable sessions/grants and update state at APIs |

Token revocation does not replace deleting data previously downloaded or stored by the client. When a user withdraws consent, the application must also execute data handling procedures according to purpose, retention policy, and applicable obligations.

## End-to-End Revocation Process

A clear operational procedure can include:

1. **Identify scope:** specific token, token family, grant, session, client, or entire account.
2. **Halt client activity:** stop new requests and background tasks relying on the permissions being revoked.
3. **Call revocation endpoint:** send the token over TLS, with `token_type_hint` if known and client authentication when required.
4. **Handle response:** record the result code; do not interpret HTTP 200 as confirmation that every API has blocked the token.
5. **Delete local credentials:** remove access/refresh tokens and related caches from active storage.
6. **Update resource servers:** trigger introspection, denylist, revocation events, or appropriate grant/session policies.
7. **Verify enforcement:** test controlled requests with the revoked token against protected resource servers.
8. **Record audit:** log actor, timestamp, client, scope, and outcome; never log token values or secrets.
9. **Controlled recovery:** if the user wants to continue, perform a new authorization flow and obtain appropriate consent.

~~~mermaid
flowchart TD
    A[Revocation request arises] --> B[Identify token, grant, or session]
    B --> C[Stop tasks and new requests]
    C --> D[Call revocation endpoint]
    D --> E{Provider processed request?}
    E -- No --> F[Bounded retry or administrative procedure]
    E -- Yes --> G[Delete local tokens]
    G --> H[Update resource server state]
    H --> I[Verify token is blocked as required]
    I --> J[Record audit without token]
~~~

If the provider does not support a revocation endpoint, use documented administrative APIs or revocation procedures. Never send tokens to unverified endpoints. If access tokens cannot be revoked immediately, mitigate risk by disabling the grant/credential, shortening TTL on future issuances, updating resource server state, and monitoring old tokens until expiration.

## Differences by Application Type

| Application Type | Where Tokens Are Stored | How Revocation Is Performed |
|---|---|---|
| Web with backend | Backend or server-side credential store | Backend calls revocation endpoint, deletes server-side tokens/sessions, and terminates cookie session |
| SPA | Browser environment or BFF | Clear client state; if using BFF, backend revokes tokens and ends session; avoid leaving tokens in tabs/caches |
| Mobile | Keychain/Keystore or secure storage area | Call revocation while connected, delete local credentials, handle lost devices via admin channel |
| Service-to-service | Secret manager or workload credential cache | Revoke tokens/grants or disable workload credentials; update caches and policies at resource servers |

UI logout and token revocation are related operations but not identical. An application can clear its local session without revoking the grant at the OP. Conversely, revoking a grant at the OP does not automatically delete application cookies or local data. Designs must clearly specify the behavior of logout, disconnect, and revoke operations.

## Pre-Deployment Provider Checks

Revocation capabilities vary across providers. Before releasing the feature, verify:

- Whether metadata publishes `revocation_endpoint`.
- Whether the endpoint supports access tokens, refresh tokens, or both.
- Which client authentication methods are accepted.
- Whether `token_type_hint` is supported and for which token types.
- How revoking one refresh token affects token families, grants, or related access tokens.
- Whether JWT access tokens are blocked immediately at resource servers or only expire at `exp`.
- How quickly opaque token introspection reflects status updates.
- Whether introspection caches can be invalidated and what the maximum TTL is.
- Whether administrative APIs exist to revoke sessions, grants, consent, or all user sessions.
- Whether revocation events/audits exist and how to verify enforcement across resource servers.

Do not rely on endpoint names or behavior observed in a single test environment to conclude that every tenant or region of a provider shares the same policy. Document capabilities and limitations in deployment configuration.

## Mistakes to Avoid

- Assuming revoking a refresh token immediately invalidates all issued access tokens.
- Assuming HTTP 200 from the revocation endpoint proves the token is guaranteed blocked at every API.
- Sending tokens in URLs, query strings, or logs.
- Calling a revocation endpoint not obtained from trusted metadata or issuer configuration.
- Failing to authenticate confidential clients at the endpoint when required by the provider.
- Treating `token_type_hint` as proof of token type; it is only a hint.
- Assuming providers always revoke the entire token family or grant when revoking one token.
- Failing to update introspection caches, denylists, or grant status at resource servers.
- Deleting local tokens while forgetting to stop background tasks continuing to call APIs.
- Assuming UI logout equals revoking consent or grants at the OP.
- Storing raw tokens in audit logs to make investigation "easier".
- Failing to verify revocation enforcement across all relevant resource servers and replicas.

## Self-Check

1. Which endpoint does RFC 7009 define, and what parameters does the client send?
2. Why can the revocation endpoint return HTTP 200 even if the token is already invalid?
3. How does revoking a refresh token differ from revoking an access token in goal and impact?
4. Why can a self-verifying JWT continue to be accepted after the provider revokes the token?
5. How do introspection, denylists, and revocation events help resource servers recognize new state?
6. How do token families and replay detection relate to refresh token rotation?
7. When a provider does not support immediate access token revocation, what measures can mitigate risk?
8. Why must logout, disconnect, revoke token, and local data deletion be described as separate actions?

Learners master this lesson when they can describe revocation endpoint requests/responses, determine revocation scope per provider capabilities, analyze the window during which access tokens remain valid, and design a coordinated workflow across client, authorization server, and resource server.
