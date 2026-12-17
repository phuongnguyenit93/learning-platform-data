# Revocation by Session, Grant, or Token Family

In OAuth 2.0 and OpenID Connect (OIDC), logout and permission revocation can occur at multiple scopes. A single access token can be revoked individually; an entire authorization grant of a client can be invalidated; a token family can be terminated when refresh token reuse is detected; or a user's login session at an application/OpenID Provider can be ended. These scopes are related but not identical.

A **Token** is a credential used to access resources or continue an authorization session. A **Grant** is the authorization issued by the authorization server to a client within a user/client/resource/scope context. A **Token family** is a group of refresh tokens linked by inheritance across rotation. A **Session** is a user's interactive login state at an application or OpenID Provider. Choosing the right revocation scope blocks compromised credentials without unintentionally disrupting other applications or sessions.

In module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, this lesson focuses on access lifecycle governance, from a single token to grants, token families, and sessions. The principles apply to web, mobile, CLI, workloads, and services in general, independent of Java, Spring, or Spring Security.

## Four Scopes to Distinguish

A system may store multiple access tokens and refresh tokens for the same user, client, or resource. Before revoking, determine which credentials are affected and how they relate to each other.

| Scope | Revoked Object | Example | Expected Impact |
| --- | --- | --- | --- |
| Single token | A specific access token or refresh token. | Revoking a copied refresh token. | The specified credential is no longer accepted; related tokens may be affected per server policy. |
| Authorization grant | Granted authorization bound to an approval/delegation for a client. | User disconnects the Calendar X app. | Prevents issuing new tokens from that grant; the server may revoke tokens based on the grant. |
| Token family | Chain of refresh tokens created through rotation from one root/family. | Detecting an old refresh token reused after rotation. | Terminates the family and descendant refresh tokens; related access tokens must be handled per policy. |
| Session | Interactive login session at an application or OP. | User logs out of an account on a lost device. | Ends the interactive session; does not automatically guarantee all issued grants/tokens are revoked. |

One session can create multiple grants for multiple clients; one grant can issue multiple access tokens per resource or multiple refresh token families depending on design; one token family can span many generations of refresh tokens while having only one current generation when rotation works properly. Therefore, revocation scope cannot be inferred solely from a user clicking a Logout button.

## Single Token: Revoking a Specific Credential

Single-token revocation is appropriate when invalidating a specific credential without necessarily terminating all permissions of the client. For example, a refresh token on an old computer is leaked, yet the user still wants the mobile app on their phone to stay active. The authorization server can revoke the affected token by its identifier.

OAuth Token Revocation is described in RFC 7009. The client sends the token to the revocation endpoint over HTTPS. The request typically contains:

- **token:** the token value to revoke.
- **token_type_hint:** hint for the token type, such as `refresh_token` or `access_token`.
- Client authentication credentials if required by the registration method.

Example:

~~~http
POST /revoke HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_AUTHENTICATION

token=REFRESH_TOKEN_VALUE&token_type_hint=refresh_token
~~~

Tokens are sensitive data. Never put tokens in URLs, query strings, logs, telemetry, or error messages. Clients must call the endpoint over TLS and authenticate properly per client registration. Public clients do not have a shared client secret; confidential clients must use registered authentication methods such as `private_key_jwt`, mTLS, or another suitable method.

### Revocation Endpoint Response

According to RFC 7009, the authorization server normally returns HTTP 200 when the token has been successfully revoked or when the submitted token is already invalid/unrecognized. This uniform response prevents clients from probing token status via the revocation endpoint. If the server cannot process the request due to a transient error, it may return a service error such as HTTP 503.

Thus, HTTP 200 means the request was processed by the endpoint per protocol; it does not prove the token was definitely active before the request, nor does it prove all issued access tokens immediately lost validity. Clients should not display overstated messages like "all sessions across all devices have been terminated" based solely on a 200 response.

`token_type_hint` is only a hint. The authorization server must still determine the actual token per its implementation and must not trust the hint as proof of token type.

### Revoking a Refresh Token Can Affect Other Tokens

RFC 7009 allows the authorization server to revoke other tokens associated with the same authorization grant. When the revoked token is a refresh token, the authorization server SHOULD revoke access tokens based on the same grant if possible. Exact behavior depends on server capabilities and policy.

A refresh token can generally mint new access tokens; therefore, revoking only the current access token may be insufficient if the refresh token remains valid. When the goal is to block new token issuance, prioritize revoking the corresponding refresh token or grant.

## Authorization Grant: The Unit of Granted Permission

An authorization grant represents the authorization granted by the authorization server to a client within a specific context. Depending on the grant type and provider, that context may bind to:

- The authenticated user or subject.
- Client ID and client type.
- Permitted resources/audiences.
- Approved scopes or permissions.
- Tenant/organization.
- Authentication method, issuance time, and applicable policies.
- Grant status and expiration if supported by the provider.

For example, user A approves the Calendar X app to read calendars in tenant T. The authorization server may manage a grant corresponding to subject A, client X, resource Calendar API, and scope `calendar.read`. If the user disconnects Calendar X, revoking the grant is the explicit way to indicate that app X can no longer obtain tokens based on that approval.

A grant is not a single specific access token. One grant can serve as the basis for many access tokens, such as new tokens after refreshes, tokens for multiple resources, or tokens with varying lifetimes. Revoking a single token does not necessarily revoke the grant; revoking a grant generally has a broader scope and prevents subsequent token issuances based on that grant.

### When Should a Grant Be Revoked?

Situations that typically require revoking a grant:

- User selects Disconnect/Remove access for an application.
- Administrator revokes a client's permissions in a tenant.
- Application is removed from the organization or no longer complies with security policy.
- User changes password or authentication method and policy requires revoking related grants.
- Client compromise or out-of-scope access behavior is detected.
- Granted permissions are no longer needed or consent has expired.
- Organization terminates a contract or changes integration policy.

Accurately identify which grant is affected. If a user belongs to multiple tenants, do not revoke grants in tenant A when they only disconnect the app in tenant B. If the same client holds grants for two resources with independent policies, revoke both or only one grant depending on requirements and storage model.

### Impact of Grant Revocation

When a grant is revoked, the authorization server must prevent new token issuances based on that grant. Already-issued refresh tokens and access tokens can be handled in one of the following ways:

- Immediately revoke all related tokens at the authorization server and at resource servers capable of checking status.
- Revoke refresh tokens while letting access tokens expire naturally within a short TTL.
- Emit revocation events so resource servers purge caches or update denylists.
- Use introspection so resource servers verify whether tokens remain active.
- Mark the grant revoked and reject subsequent refresh or token exchange requests.

Not every JWT access token can be invalidated immediately simply by marking the grant at the authorization server. If resource servers only verify signatures and claims offline, they may keep accepting JWTs until `exp`. The architecture must state the maximum acceptable revocation latency.

## Token Family and Refresh Token Rotation

A refresh token family is a group of refresh tokens linked by inheritance across a rotation chain. When a client uses the current refresh token to request a new token, the authorization server can issue a new refresh token and invalidate the old one. The new token belongs to the same family as the previous token.

Example:

~~~text
Family F-123:
RT-1  --refresh-->  RT-2  --refresh-->  RT-3
(revoked)           (revoked)            (current)
~~~

When rotation is enforced, only the latest refresh token is accepted. If an old, invalidated token reappears, the authorization server can treat it as evidence that credentials were copied and replayed. Because the server cannot always tell which request is the legitimate owner, it can revoke the entire token family to block both the attacker and any client holding inconsistent state.

RFC 9700 (OAuth 2.0 Security Best Current Practice) recommends refresh token rotation or sender-constrained refresh tokens for public clients to detect or mitigate replay risk, depending on implementation capabilities. Details of family management, reuse detection, and grace windows are authorization server decisions; there is no single mandatory token-family schema across all providers.

### Detecting Refresh Token Reuse

An illustrative sequence of events:

1. The client receives RT-1.
2. The client uses RT-1 to refresh; the server issues RT-2 and marks RT-1 as used/inactive.
3. An attacker or an old process resubmits RT-1.
4. The server detects that the token was reused.
5. The server identifies RT-1's family and applies policy, usually revoking the family.
6. The legitimate client must re-authenticate and obtain a new grant/token per procedure.
7. The reuse event is audited and may trigger alerts.

~~~mermaid
sequenceDiagram
    participant C as Legitimate Client
    participant AS as Authorization Server
    participant A as Process/Attacker with Old Token
    C->>AS: Refresh with RT-1
    AS->>AS: Mark RT-1 as used
    AS-->>C: New access token + RT-2
    A->>AS: Resubmit RT-1
    AS->>AS: Detect reuse in family F
    AS->>AS: Revoke family F per policy
    AS-->>A: Reject refresh
    C->>AS: Attempt refresh with RT-2
    AS-->>C: Reject because family is revoked
~~~

When reuse detection occurs, do not merely reject the old token while continuing to accept the new token in the same family without risk assessment. If an attacker obtained an old token, the server cannot know whether they also hold the current token. Revoking the entire family blocks the chain of related credentials; the legitimate client will need to sign in again.

### Handling Race Conditions During Concurrent Refreshes

An application can have multiple processes sharing a refresh token: CLI commands, background tasks, browser tabs, or multiple service instances. If two requests submit the same RT-1 nearly simultaneously, one request can succeed while the other is flagged as reuse. If the client blindly retries, it can trigger family revocation.

Clients must coordinate refreshes:

- Allow only one refresh request per account/client/resource or token family at a time (single-flight).
- Store the new refresh token atomically before allowing other processes to read it.
- Upon successful refresh, delete the old token from all client-controlled caches.
- If a request times out and it is unknown whether the server processed it, do not automatically resend the old token repeatedly.
- Handle reuse errors per provider policy; this may require re-authentication and notifying the user that the session was revoked.
- Do not share the same refresh token across independent workloads if the architecture lacks explicit coordination and family management.

Authorization servers must also update token state atomically or via an equivalent mechanism. Checking "token unused" and writing "used" in two non-atomic operations can allow two concurrent requests to both succeed.

## Session Revocation: Ending Login Sessions

A session is the user's login state at an application or OpenID Provider. A session may hold cookies, a session ID, SSO state, or references to grants. A session is neither an access token nor an authorization grant.

For example, a user logs into an OP through a browser, then opens two OIDC applications. The two applications can maintain separate local sessions, while the OP maintains a shared SSO session. Logging out of app A may only delete A's session; the user stays logged in at app B and the OP. Conversely, ending the SSO session at the OP can affect future authentications without necessarily clearing token caches in A and B.

### Ways to End a Session

- **Local application logout:** the application clears its own session cookie/record and stops using local tokens.
- **OIDC RP-Initiated Logout:** the client redirects the user to the OP's `end_session_endpoint` per configuration and registered URIs to request ending the OP session.
- **OIDC Back-Channel Logout:** the OP sends a logout token to the RP over a backend channel to notify it that the session should end, if both sides support it.
- **Session administration:** administrators or the identity system can terminate sessions by account/device/risk policy.
- **Token/grant revocation:** a separate operation to block credentials or granted permissions; must be combined with session logout when the goal is terminating both.

Ending a session does not automatically revoke all grants or tokens. Likewise, revoking a grant does not necessarily delete the user's SSO cookie at the OP. If the security requirement is "the user lost a device and must no longer have access," the workflow must address sessions, grants, token families, and credentials stored on the device.

## Relationship Between Session, Grant, Family, and Token

A reference model:

~~~mermaid
flowchart TD
    S[SSO session at OP] --> G1[Grant: Calendar X]
    S --> G2[Grant: Mail Y]
    G1 --> F1[Refresh token family F1]
    G1 --> A1[Access token for Calendar API]
    F1 --> R1[RT-1]
    F1 --> R2[RT-2]
    F1 --> R3[RT-3 current]
    G2 --> F2[Refresh token family F2]
    F2 --> R4[RT-1 of Mail Y]
    G2 --> A2[Access token for Mail API]
~~~

This diagram illustrates one possible organization. Providers may have multiple families per grant, one grant across multiple resources, or different session/grant relationships. What matters is storing enough links to execute revocation at the defined scope.

| Event | Primary Target | Objects Potentially Affected |
| --- | --- | --- |
| Revoke access token | Specific token | Token cache/state at resource servers; may not affect refresh tokens. |
| Revoke refresh token | Specific refresh token | May affect access tokens under the same grant per policy / RFC 7009. |
| Revoke grant | Authorization grant | Refresh tokens and access tokens derived from the grant; related families per policy. |
| Revoke token family | Refresh token family | All refresh token generations in the family and future refresh rights; access tokens must be handled separately per policy. |
| End app session | Session at a client | Application cookies/sessions; existing grants/tokens may still persist. |
| End OP SSO session | Login session at OP | Subsequent authentication/SSO flows; existing tokens/grants are not necessarily revoked automatically. |
| Revoke entire account | Multiple grants/sessions/families of a subject | Can affect multiple clients, devices, and resources; verify scope and audit carefully. |

## Data Design for Properly Scoped Revocation

The authorization server needs a data model or state mechanism capable of finding related credentials. This is a reference model, not a standard OAuth schema.

| Record | Suggested Attributes | Purpose |
| --- | --- | --- |
| Session | `session_id`, `subject_id`, `issuer`, `client_id`, `device_id`, `created_at`, `last_seen_at`, `status` | End login sessions by device/client or by account. |
| Grant | `grant_id`, `subject_id`, `client_id`, `tenant_id`, `resources`, `scopes`, `created_at`, `status`, `revoked_at` | Revoke all permissions granted to a client in a context. |
| Token | `token_id/hash`, `grant_id`, `family_id`, `token_type`, `issued_at`, `expires_at`, `status` | Track specific tokens and their relationship to grants/families. |
| Token family | `family_id`, `grant_id`, `current_token_id`, `generation`, `status`, `reuse_detected_at` | Detect reuse of old tokens and terminate the family. |
| Audit event | `event_id`, `actor`, `subject_id`, `client_id`, `grant_id`, `family_id`, `action`, `reason`, `timestamp`, `correlation_id` | Investigate and prove who revoked which object. |

Do not store raw refresh tokens in state tables if a hash or internal identifier can be used. When tokens must be matched, use a secure hash per design and protect any secret/pepper if applied. Do not write access tokens, refresh tokens, ID tokens, or logout tokens into audit events.

Every revocation operation must identify actor and scope: user self-revocation, tenant administrator, risk-detection system, or decommission workflow. A "revoke all" action must clearly specify whether it applies to all sessions, grants, families, or tokens of the subject within a specific issuer/tenant.

## Propagating Revocation State to Resource Servers

Revocation at the authorization server is only practically effective when resource servers know a token is no longer accepted. Multiple approaches exist, each with trade-offs.

| Mechanism | How It Works | Latency / Trade-off |
| --- | --- | --- |
| Short-lived JWT | Resource server verifies signature/claims offline; tokens expire quickly. | Simple with low network dependency, but tokens remain usable until `exp`. |
| Introspection (RFC 7662) | Resource server asks authorization server if the token is active. | Faster revocation; adds latency and availability dependency; caching increases revocation latency. |
| Denylist | Resource server checks revoked token ID/hash or grant/family. | Can block quickly; requires synchronization and storage/TTL management. |
| Revocation event | Authorization server emits grant/family/session revoked events; resource server updates cache. | Fast if events are reliably delivered; must handle lost events, ordering, and replay. |
| Version/epoch | Token carries or references a version; resource server compares against current subject/grant/client version. | Supports group revocation; requires consistent state store or cache. |
| Sender-constrained token | Token is bound to a client key or certificate, e.g., DPoP/mTLS. | Reduces usability of stolen tokens; does not fully replace revocation. |

### JWTs and Immediate Revocation Limits

JWT access tokens are typically verified offline. If a resource server only checks signature, `iss`, `aud`, `exp`, and `scope`, it does not know a grant was just revoked unless it performs an additional state check. Therefore:

- Set access token TTL appropriate to risk level.
- Use introspection or a denylist for sensitive resources needing fast revocation.
- Emit revocation events to APIs and purge related caches.
- Define the maximum duration a token can still be accepted after revocation.
- Also test scenarios where resource servers lose connectivity to the authorization server or event bus.

Never claim "instant revocation" if resource servers can still accept JWTs until expiration. State a clear SLA instead, such as maximum propagation time or maximum access token TTL, reflecting actual system design.

## Revocation Workflows by Scenario

### User Disconnects an Application

1. Identify the exact subject, client ID, tenant, and grant to disconnect.
2. Display the affected application, permissions, and resources for user confirmation.
3. Mark the grant revoked at the authorization server.
4. Revoke related refresh tokens/families and prevent new refreshes/token exchanges.
5. Emit revocation events or update introspection/denylists so resource servers stop accepting related tokens within SLA.
6. End the application's local session if required by the product.
7. Record audit and display outcome; do not claim other clients were logged out if outside scope.

### Administrator Revokes Permissions in a Tenant

1. Authenticate the administrator's role and tenant context.
2. Identify affected clients, application/delegated permissions, and resources.
3. Assess impact on running workloads and member applications.
4. Mark the organizational grant or tenant permission revoked.
5. Terminate refresh token families and related tokens per policy.
6. Sync changes to API gateways and resource servers.
7. Record approver, reason, timestamp, and scope; notify per organizational process.

### Refresh Token Reuse Detected

1. Verify the old token actually belongs to a rotated family; do not act solely on an unverified token string.
2. Flag the reuse event and identify the family/grant/client/subject.
3. Immediately revoke the family per policy, blocking all descendant refresh tokens.
4. Handle access tokens already issued from the family via existing state mechanisms.
5. Notify the legitimate client that re-authentication is needed; do not send tokens or sensitive details in the notice.
6. Record audit, trigger alerts, and investigate the anomalous request source.
7. Check whether concurrent client refreshes, stale caches, or automatic retries caused a false positive.

### Revoking All Sessions/Account Access

Full-account revocation has a very wide blast radius. Clearly determine whether it covers all issuers, tenants, clients, sessions, grants, families, and tokens or only a single organization. For a compromised account, the workflow may combine:

- Terminating active sessions.
- Revoking grants per policy.
- Revoking all token families and refresh tokens.
- Blocking existing access tokens via introspection, denylists, or short TTLs.
- Revoking or rotating workload credentials if there are signs of compromise.
- Forcing the user to re-authenticate and re-verifying authentication methods.
- Auditing and notifying relevant parties.

Do not delete credentials of shared services or unrelated workloads merely because a user logged out, unless those credentials are genuinely within the compromised scope or required by policy.

## Synchronization and Consistency in Distributed Systems

A multi-region or multi-resource-server system may receive revocation events late or out of order. For instance, a `grant_revoked` event arrives before a delayed `token_issued` event; if a consumer processes events strictly in arrival order, the cache might mistakenly mark the new token active after the grant was already revoked.

Countermeasures include:

- Attach monotonically increasing versions or reliable timestamps to grant/family state.
- Consumers must process idempotently; receiving the same event multiple times must not produce invalid state.
- Reject events older than the state already applied.
- Provide a replay/reconciliation mechanism from the authoritative state store if events are lost.
- Set cache TTLs aligned with the revocation SLA.
- When grant/family state cannot be determined for sensitive resources, choose fail-closed behavior or require introspection.
- Do not treat an event bus as the sole source of truth without durable storage and replay capability.

Example internal event:

~~~json
{
  "event_type": "grant.revoked",
  "event_id": "evt-7a12",
  "grant_id": "grant-42",
  "subject_id": "user-17",
  "client_id": "calendar-app",
  "tenant_id": "tenant-a",
  "version": 8,
  "occurred_at": "2026-12-04T10:30:00Z",
  "reason": "user_disconnected_application"
}
~~~

This is an illustrative internal event, not a standard OAuth/OIDC message format. Never include access tokens, refresh tokens, or secrets in event payloads. Resource servers can use `grant_id`, `family_id`, token ID/hash, or `subject`/`client`/`version` to update state according to the agreed contract.

## Handling Retries, Timeouts, and Uncertain Outcomes

When a client sends a revocation request and times out, it cannot know whether the server processed the request before the connection dropped. RFC 7009 is designed so revocation requests can be safely retried at the protocol level: an already-invalid token can still receive a generic success response. Still, clients must avoid logging tokens and keep retries bounded.

| Scenario | Handling |
| --- | --- |
| Revocation endpoint returns 200 | Record that the endpoint responded; do not infer the token was previously active or that all related tokens are immediately blocked. |
| Timeout / connection lost | Remote state is unknown; may retry with backoff per policy; do not display "definitely revoked". |
| HTTP 503 | Treat as transient failure; retry with bounds and jitter, or fall back to administrative process. |
| Token invalid / already revoked | Generic response may still be 200; proceed to clean up local credentials. |
| Grant revoked but client still refreshes | Authorization server rejects refresh based on the revoked grant. |
| Resource server has not received event | Enforce via introspection/TTL/denylist per SLA; do not claim instant revocation before propagation. |
| Two concurrent revoke operations | Execute idempotently and preserve revoked state; never restore active state due to a late request. |

Do not retry infinitely or use an old refresh token to "probe" state. A refresh request could mint a new token or trigger reuse detection. Use appropriate endpoints and state checks for verification.

## Audit and Revocation Evidence

Revocation is a critical governance and security event. Audits must show who acted, which objects were affected, and how far the system propagated the state.

Recommended fields to log:

- Actor: user, administrator, risk-detection system, or service operator.
- Subject, client ID, tenant, issuer, and resource within necessary scope.
- Object type: token, grant, token family, app session, or OP session.
- Internal ID or safe hash/identifier—never log raw tokens.
- Reason: user disconnect, admin policy, suspected compromise, device lost, or decommission.
- Request time, authorization server confirmation time, and resource server enforcement time.
- Per-component result: completed, pending, failed, unknown.
- Correlation ID, policy version, and state version.

Audits must not contain tokens, cookies, authorization codes, client secrets, private keys, or logout tokens. When events need to be linked to a token, use an internal identifier or properly designed hash—never store raw credentials.

## Combined Example: Revoking Calendar X Without Logging Out Mail Y

User A is signed into the OP and has connected two apps: Calendar X and Mail Y. The two apps have separate grants; Calendar X has refresh token family F-C, while Mail Y has family F-M.

1. The user chooses Disconnect Calendar X.
2. The authorization server identifies Calendar X's grant for subject A in tenant T.
3. The server marks Calendar X's grant as revoked.
4. The server revokes family F-C and blocks new refreshes from that grant.
5. A revocation event is sent to the Calendar API to block related access tokens via the designed mechanism.
6. The Calendar X app clears its token cache and local session.
7. Mail Y's grant and family F-M remain active because they are outside the request scope.
8. The SSO session at the OP may remain; the user stays logged into Mail Y and can continue using it.

If the user chooses "Sign out all sessions and revoke all access", the scope must be broader: terminate sessions, revoke related grants/families, and handle issued access tokens per policy. The UI must clearly state the impact before executing.

## Implementation Checklist

| Group | Questions to Confirm |
| --- | --- |
| Scope | Does the operation target a token, grant, token family, session, or entire account? |
| Linkage | Can all tokens/families in a grant and all grants in a session/subject be located? |
| Client/tenant | Are issuer, client ID, subject, resource, and tenant strictly bound? |
| Refresh rotation | Are old tokens invalidated after refresh? Does reuse detection revoke the proper family? |
| Race condition | Are concurrent refreshes handled with single-flight / atomic updates? |
| Revocation endpoint | Are HTTPS, client authentication, and exclusion of tokens from URLs/logs enforced? |
| Access tokens | Are JWTs/opaque tokens blocked after revocation via TTL, introspection, denylist, or events? |
| Sessions | Are local logout, OP logout, and token revocation specified separately? |
| Propagation | Is there a revocation propagation SLA across all resource servers/regions? |
| Consistency | Do events carry versions, idempotency, replay, and reconciliation? |
| Retries | Do timeouts/503s use backoff and explicit unknown state handling? |
| Audit | Are actor, reason, scope, timestamps, and outcomes logged without raw tokens? |
| User experience | Does the UI explain which apps/devices/sessions are affected? |
| Recovery | Can legitimate users re-authenticate and safely establish a new grant/family? |

## Common Design Mistakes

- **Treating logout as revoking all tokens.** Local logout only ends application state; explicitly determine which grants, families, and sessions need revocation.
- **Revoking an access token while leaving the refresh token active.** When the goal is preventing new token issuance, revoke the refresh token or corresponding grant.
- **Revoking a grant while ignoring already-issued access tokens.** Design introspection, denylists, events, or TTLs so resource servers stop accepting tokens within SLA.
- **Treating token family as a mandatory OAuth format/term.** Family is a refresh token management model commonly implemented by providers; verify provider semantics.
- **Only rejecting the old refresh token upon reuse detection.** Assess risk and generally revoke the entire family to block descendant tokens.
- **Failing to handle refresh races.** Use single-flight, write new tokens atomically, and avoid blind retries.
- **Revoking a session and assuming grants are gone.** Sessions and grants are independent; handle both if security requirements demand it.
- **Revoking all grants when the user only disconnects one client.** Scope by client, tenant, resource, and subject to avoid breaking unrelated apps.
- **Treating HTTP 200 as proof that all tokens are instantly invalidated.** RFC 7009 uses a generic response; evaluate resource server state separately.
- **Failing to synchronize revocation events.** Use versioning, idempotency, replay, and reconciliation to keep caches from restoring stale active state.
- **Logging raw tokens in audits.** Store only safe IDs/hashes and necessary metadata.
- **Omitting a revocation SLA.** Clearly state the maximum time a token may continue to be accepted after revocation.

Effective revocation begins by selecting the right scope. Single tokens target one credential; grants revoke permissions granted to a client in a context; token families halt a chain of related refresh tokens upon reuse or compromise; session logout ends interactive login state. These layers must be linked without being conflated. When the authorization server updates state, resource servers must learn about the change through designed introspection, denylists, events, or TTLs. This allows the system to block compromised credentials, preserve unrelated applications, and provide clear evidence of revocation outcomes.
