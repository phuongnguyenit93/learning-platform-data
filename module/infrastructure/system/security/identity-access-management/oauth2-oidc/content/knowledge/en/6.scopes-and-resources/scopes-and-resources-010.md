# Handling Missing Scopes and Permissions Changing Over Time

In OAuth 2.0, `scope` describes the permission boundary that a client requests and the Authorization Server can grant to an access token. However, effective access also depends on the specific resource, the subject performing the operation, organizational policies, and the current state of data. An access token that was once valid may no longer hold sufficient permissions after a user changes roles, has consent revoked, loses access to a project, or has their account locked.

Therefore, applications must handle two scenarios across the access lifecycle: the current token lacks a required scope, and granted permissions change over time. Clients need to guide users through an appropriate flow to obtain additional permissions; resource servers must check permissions on every request; and Authorization Servers must apply current status and policies when issuing or refreshing tokens. No single login or access token guarantees permissions will remain unchanged forever.

## 1. What Is Scope and How Far Does It Reach?

Scope is a permission identifier string defined by convention between the Authorization Server or API system. The client includes scopes in authorization requests to state clearly what the application wants to perform. Example:

```text
scope=projects.read projects.write files.read
```

In this example, the client requests permission to read projects, edit projects, and read files. Scope names have no universal meaning: `projects.read` in one system may differ from a scope of the same name at another provider. Client and API must share the exact scope contract defined by the provider.

Scope values are case-sensitive and separated by spaces in the `scope` parameter. The `openid` scope has special meaning in OIDC: it requests the identity authentication layer and an ID token. It does not by itself grant read or write permissions on a business API. Scopes such as `profile` or `email` typically request groups of user claims per OIDC; API permissions are still defined by the resource system.

Scope helps constrain delegated permissions at the feature or action-group level. It does not necessarily determine whether the user is allowed to act on every object in that group. For example, `projects.read` may allow calling the project-reading function, yet the API must still check whether the user belongs to the specific project team or has had that project shared with them.

| Concept | Question answered | Example |
|---|---|---|
| Scope | Which group of actions is the client requesting to perform? | `projects.read`, `projects.write`. |
| Resource indicator | Which resource is the client requesting a token to access? | Parameter `resource=https://api.example.net/projects` per RFC 8707. |
| Audience (`aud`) | Which recipient was the token issued for? | `https://api.example.net/projects` if the AS uses this identifier as audience. |
| Subject / principal | Who or which workload is being represented? | User with `sub` or a background service. |
| Object-level permission | Does the subject have permission to act on this specific record? | User can view project `P-42` because they are a project member. |
| Current policy | Is the operation permitted right now under current rules? | Project is locked, so edits are no longer allowed. |

Scope is also not synonymous with role. A role such as `project-admin` is typically a business role in the system; a scope such as `projects.write` is a permission delegated to the client to call an API. A system can map roles to scopes when issuing tokens, yet the API still needs to enforce object policies and current state. One should not place an entire list of business roles into a token and assume they always remain valid.

### Requested Scope and Granted Scope

A client may request many scopes, yet the Authorization Server decides the actual scopes based on client registration, grant, consent, user status, organizational policies, and target resource. The server may grant fewer permissions than requested.

For example, a client requests `projects.read projects.write`, yet the user approves only read access. The issued access token may contain only `projects.read`. The client must use the actual granted permission set and must not assume every requested scope appears in the token.

Under OAuth 2.0, if the granted scope differs from the requested scope, the token response must state the `scope` field so the client knows the granted permission set. If the granted scope is identical to the requested scope, this field may be omitted. When processing the response, the client needs to apply protocol rules and the Authorization Server's contract accurately.

## 2. Scope, Resource, and Audience Work Together

Scope describes permissions; resource indicator lets the client state the resource the access token is requested to use; audience identifies the token's recipient. These three elements complement each other.

Suppose an application works with two APIs:

- Projects API: `https://api.example.net/projects`.
- Files API: `https://api.example.net/files`.

The application can request a token for the Projects API with scope `projects.read`, and a separate token for the Files API with scope `files.read`. A token intended for the Projects API should not be accepted by the Files API merely because its signature is valid.

OAuth 2.0 Resource Indicators (RFC 8707) defines the `resource` parameter for clients to explicitly specify the intended resource to access in token issuance requests. The Authorization Server can use this information to issue a token restricted to the appropriate audience, depending on provider support and policy.

Illustrative authorization request example:

```text
GET /authorize?response_type=code&client_id=work-app&redirect_uri=https%3A%2F%2Fapp.example.net%2Fcallback&scope=openid%20projects.read&resource=https%3A%2F%2Fapi.example.net%2Fprojects&state=...&code_challenge=...&code_challenge_method=S256
```

This is an abbreviated example; real values must be URL-encoded and requests must include necessary security parameters. `resource` does not replace `scope`, and the client cannot decide the granted audience on its own. The Authorization Server must verify whether the resource is supported and whether the client is permitted to request tokens for that resource.

A resource server needs to verify at minimum:

1. The token was issued by a trusted issuer.
2. The token's audience includes the current API.
3. The token is still valid and is a token type accepted by the API.
4. Scopes or equivalent permissions are sufficient for the requested action.
5. The subject has permission on the specific resource under current policies.

Having the right scope with the wrong audience must still be rejected. Similarly, having the right audience yet missing scope is insufficient to call the API.

## 3. Why Might a Client Be Missing Scopes?

An API request can lack permissions for several reasons:

- The client initially requested only minimal scopes for basic features, yet the user moved to a feature requiring higher permissions.
- The Authorization Server granted only partial scopes because consent, organizational policy, or user permissions did not permit granting all of them.
- The user revoked consent or an administrator changed grant policies.
- The access token was issued before the user was granted new permissions, so the token does not yet reflect the new scope.
- The client requested a token for the wrong resource or the API received a token with a different audience.
- The application used the wrong token, such as sending an ID token instead of an access token, or sending a token from another session/account.
- The API changed its permission contract or introduced a new scope for a more sensitive operation.

Not every access error is a missing scope. Expired tokens, invalid signatures, untrusted issuers, or wrong audiences are different errors and must be handled according to their root cause. Clients should not automatically ask for more scopes when the API is actually rejecting because the token has the wrong issuer or wrong audience.

## 4. How the Resource Server Responds to Missing Scopes

When an access token is valid yet lacks the required permission, the Resource Server usually returns HTTP `403 Forbidden`. For Bearer Tokens, RFC 6750 defines the `insufficient_scope` error and how to convey details via the `WWW-Authenticate` header.

Example:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="projects.write"
Content-Type: application/json

{
  "error": "insufficient_scope",
  "message": "The token does not grant permission to update this project."
}
```

The header may state the required scope so the client understands the permission requirement. The JSON body in the example is an API convention; exact response formats may vary.

Distinguish several common scenarios:

| Scenario | Common response | Appropriate action |
|---|---|---|
| Missing or invalid token | `401 Unauthorized`, possibly with `error="invalid_token"`. | Client checks session/token and performs authentication or token refresh per workflow. |
| Token valid yet missing scope | `403 Forbidden`, possibly with `error="insufficient_scope"` and required scope. | Client considers requesting additional scopes via the Authorization Server. |
| Token has right scope yet user lacks permission on specific record | `403 Forbidden` or `404 Not Found` per anti-enumeration policy. | Do not ask for more generic scopes; display appropriate result or require resource-level permission grant workflow. |
| Token intended for another API | Usually rejected as an invalid token by the resource server. | Obtain a new token for the right resource/audience. |
| Resource is locked or current policy forbids action | Usually `403 Forbidden` or dedicated business error code. | Inform status; do not repeat token requests if scope is not the cause. |

APIs should return enough information for the client to handle, without leaking internal data, anti-fraud rules, or information about resources the caller is not permitted to know. Full role lists, other users, or detailed internal security reasons should not be returned to untrusted parties.

## 5. How Does the Client Handle Missing Scopes?

The client needs to classify the error before taking the next step. If the access token is expired, the client can use a refresh token at the token endpoint. If the token is valid yet lacks a scope, a standard refresh token does not expand granted permissions on its own. The client needs to request additional permissions through an appropriate authorization and consent flow.

A sensible workflow:

1. Receive the API response and determine whether the error is `insufficient_scope`.
2. Check the required scope, resource/audience, and the token's actual scope set if observable by the client per contract.
3. Determine whether the feature genuinely needs the additional permission or can continue in a limited mode.
4. If additional permission is needed, initiate the Authorization Code Flow with the required scope and exact resource, using `state`, PKCE, and `nonce` when using OIDC.
5. The Authorization Server evaluates policies and displays consent if needed. The user may approve all, approve part, or decline.
6. The client verifies the response, stores the new token securely, and proceeds only when the token holds actual permissions meeting the requirement.
7. If the user declines or the server does not grant the scope, the client keeps the feature in a limited state and explains that the action cannot be performed yet.

The client should not infinitely loop API calls and re-request tokens after every error. A consent denial or policy block must end in a clear state. Never automatically ask for all scopes simply because an API returned a missing-permission error.

### Incremental Authorization

Incremental authorization is the approach of requesting extra permissions right when the user needs a specific feature. An application may ask only for `projects.read` when the user views the project list. When the user chooses to edit a project, the application then requests `projects.write` if not yet granted.

This practice minimizes permissions held by the application most of the time and helps users understand why the app needs the new permission. However, the client must maintain session and login transaction state properly, handle partial grants from the provider, and avoid losing existing permissions when replacing tokens. How old and new tokens combine depends on the Authorization Server's policy; the client must not self-merge claims or assume the new token always contains all old scopes.

### Do Not Use Refresh Tokens to Bypass Consent

A refresh token lets a client request a new access token under already granted permissions and current policies. It is not a license for the client to expand scopes on its own. If the client wants new permissions, it must use an appropriate authorization flow; the Authorization Server decides whether new consent is needed.

The client may send a narrower scope during refresh if the Authorization Server supports downscoping. Requesting a broader scope via a refresh token is not treated as a new permission-granting mechanism unless explicitly defined by the provider and an extension standard. Clients must adhere to the AS contract and not rely on one provider's proprietary behavior as a universal OAuth guarantee.

## 6. Permissions Changing Over Time

Access permissions do not remain fixed throughout a token's lifetime. Common changes include:

- A user leaves a team or changes roles in the organization.
- An administrator revokes consent or disables a client.
- An account is locked, logged out globally, or flagged as risky.
- A user is removed from a project, record ownership is transferred, or a document's classification changes.
- Organizational policies change, e.g., requiring MFA for sensitive operations or prohibiting external data downloads.
- A background service has its permissions narrowed after a task finishes or when a workload is compromised.

The Authorization Server can update status and policies immediately, yet already-issued access tokens do not always update automatically in sync. In particular, self-contained JWTs can continue to have valid signatures and remain unexpired even after the subject's role or consent has changed.

### A Token Is a Snapshot of Permissions at Issuance Time

Permission claims in an access token can be viewed as a snapshot of state at issuance time. If an API only verifies signatures and claims locally, it knows the token was issued by a trusted issuer and claims were not tampered with, yet does not automatically know every recent change in the user or resource database.

For example, at 09:00 a user is a project member and receives a JWT with scope `projects.read`. At 09:30 an administrator removes the user from the project. At 09:31 the JWT still has a valid signature and has not expired. If the API relies solely on the scope in the token, it may continue allowing project reads. For permission changes to take effect sooner, the API needs to check project membership or current session/policy status at request time.

This also applies to opaque tokens if the API caches introspection results for too long. A token may have a revoked status at the Authorization Server while the API still uses a stale `active: true` result during the cache window.

## 7. Ways to Make New Permissions Take Effect

No single mechanism fits every system. Multiple approaches can be combined based on resource sensitivity and desired revocation latency.

| Mechanism | How it works | Trade-off |
|---|---|---|
| Short-lived access tokens | Old tokens expire faster; client requests new tokens reflecting current state. | Increases refresh frequency and AS dependency. |
| Introspection | API queries AS for near-real-time token status. | Adds latency and dependency on introspection service; caching can delay revocation. |
| Resource-level permission checks | API queries current membership, ownership, or policy before acting. | Adds data/policy queries; requires performance and consistency design. |
| Denylist / token revocation state | API checks whether token or `jti` is on a blocked list. | Requires storage, distribution, and cleanup; can add per-request overhead. |
| Permission version or account state | Token carries a version; API compares against current subject/tenant version. | Requires version synchronization and defining invalidation scope. |
| Revocation events / state distribution | AS or IAM system emits events for APIs/gateways to update caches or block tokens. | Requires delivery guarantees, ordering, replayability, and handling missed events. |
| Token exchange / downscoping | Intermediary service requests a narrower token for the target API. | Requires managing authorization chains and checking actor/subject accurately. |

### Short-Lived Access Tokens

Short lifetimes reduce the window during which an old token remains accepted after permissions change. However, short lifetimes do not revoke tokens instantaneously on their own. Systems must balance risk level, user experience, token endpoint load, and refresh capabilities.

### Introspection and Revocation

With opaque tokens, the Authorization Server can mark a token inactive. Resource servers calling introspection will receive `active: false`. With JWTs, resource servers can also use introspection or supplementary status checks if supported by the provider; a valid signature does not compel the API to accept a token if current policy rejects it.

Caching of introspection results needs an appropriate TTL. If revocation is required within seconds, TTL cannot exceed that target plus synchronization delay. Sensitive APIs may skip caching or check dedicated status for high-impact operations.

### Checking Permissions at the Resource

Scope is usually an API- or feature-group-level permission. Permissions on a specific object must be evaluated using current data and policies. For example, `documents.read` only indicates the token has permission to invoke the document-reading function; the API still checks whether the user has permission to read document `D-17`.

An access decision can combine:

- **Subject:** user or workload making the request.
- **Client:** application representing the subject.
- **Action:** action such as read, update, delete, or share.
- **Resource:** specific object and its attributes.
- **Context:** time, device, network location, authentication level, risk state, or organizational rules.

This is policy/attribute-based thinking (ABAC/PBAC). Scope can be one condition in the decision, yet should not replace full object-level permission checks.

## 8. Consent, User Permissions, and Client Permissions

Consent is the approval for a client to access certain data or perform certain actions on behalf of a user. Consent may be granted per scope, resource, or provider policy. Organization administrators can also apply consent on behalf of the organization or restrict allowed applications.

Consent does not mean the user has permissions on every resource. For example, a user may agree to let an app read the project list, yet can only view projects of which they are a member. The Authorization Server can grant scope `projects.read`, while the API checks membership of each project.

When consent is revoked, the Authorization Server needs to apply policies to related refresh tokens and access tokens. The client may have to re-request authorization. Resource servers need a mechanism to recognize invalidated tokens if early revocation is required. Deleting consent in a management UI does not automatically guarantee every API validating JWTs locally sees the change instantaneously.

A client can also have permissions narrowed due to an administrator changing its registration configuration, even if the user has not revoked consent. Therefore, granted permissions need to be evaluated from multiple sources: client registration, consent, organizational policies, user status, and resource permissions.

## 9. Downscoping and Tokens for Intermediary Services

In multi-service architectures, a client may receive a token with broader permissions than an intermediary service needs to call the next API. Downscoping is the process of creating a new token with a narrower permission set or clearer resource limits.

For example, a backend application has a token for `projects.read projects.write files.read`. When calling a file preview service, the backend can request a token with only `files.read` and intended solely for the files API. The preview service does not need to receive project editing permissions.

OAuth 2.0 Token Exchange (RFC 8693) can be used in some architectures to exchange an incoming token for a new token with appropriate subject, actor, audience, or scopes. This mechanism requires configuration and support at the Authorization Server; not every provider implements it identically. Intermediary services must preserve the exact relationship between the user (subject) and the acting service (actor), avoiding turning one service's token into a token falsely impersonating a user.

Downscoping reduces impact if an intermediary service's token is leaked. It does not replace permission checks at the target API and does not allow a service to self-escalate beyond initially delegated permissions.

## 10. Applying by Application Type

| Application type | How to handle missing scopes and changing permissions |
|---|---|
| Web app with backend | Backend holds tokens; requests scopes per feature; on missing scope, re-initiates Authorization Code Flow and handles consent. API still checks current membership and policies. |
| SPA | Uses Authorization Code with PKCE; requests only needed scopes; avoids storing long-lived tokens where XSS can read them. Can use BFF to keep tokens in backend. |
| Mobile | Uses system browser and PKCE; requests extra scopes when user picks features needing them; protects refresh tokens with OS secure storage. |
| Service-to-service | Uses Client Credentials or workload identity with limited scope/audience; updates workload permissions and revokes tokens when service duties change or compromise occurs. |
| API gateway and microservices | Verifies audience/scope at the edge; when forwarding internally, uses token exchange or dedicated narrow credentials; never assumes every service trusts the same token. |

For user-facing applications, requesting extra scopes should be tied to a concrete action so the user understands why. For background services, scopes should be granted per workload function and never artificially bound to a user merely to leverage user permissions. For APIs, token verification must accompany checks on resource permissions and current state.

## 11. Example: Read Permission Available, Edit Permission Granted Later

A project management application initially requests only `projects.read`. The user can view the project list and details of projects where they are a member. When the user clicks the "Update description" button, the client calls the update API with the current access token.

The API verifies the signature/opaque token, issuer, audience, and expiration. The token has `projects.read` yet lacks `projects.write`, so the API returns `403 Forbidden` with `insufficient_scope` error and the required scope info. The client understands this is missing feature-level permission, not an expired token.

The client initiates an OIDC Authorization Code Flow with PKCE, requesting `openid projects.read projects.write` and the exact Projects API resource. The Authorization Server checks client registration, consent, and policies. If the user approves, the server issues a new token with the actually granted permissions. The client verifies the response and uses the new access token to call the API.

The API still checks whether the user has permission to edit that specific project. If the user is no longer a project member, the API rejects even if the token has `projects.write`. If an administrator revokes edit permission after the token is issued, the system needs introspection, current policy checks, session state, or revocation mechanisms for the change to take effect within the target timeframe.

In this example, the additional scope lets the client invoke the update function; permissions on the specific project are still decided by the API. Issuing a new token does not automatically grant project membership to the user and does not disable other policies.

## 12. Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Asking for every scope at sign-in | Users grant broader permissions than needed and struggle to understand purpose. | Use least privilege and incremental authorization. |
| Assuming scope equals permission on every record | Users can read/edit others' data. | Check object-level and tenant permissions at the API. |
| Confusing missing scope with expired token | Client keeps refreshing tokens yet gains no new permissions. | Distinguish `invalid_token` and `insufficient_scope`. |
| Automatically requesting extra scopes after every 403 | Can create consent loops or pressure unnecessary permission prompts. | Classify errors, request exact scopes when features genuinely need them, and handle denials cleanly. |
| Assuming refresh tokens self-expand permissions | Client may rely on unstandardized behavior or bypass consent. | Use authorization flows to request new permissions; follow AS policies on refresh/downscoping. |
| Only verifying JWT signatures | Changed permissions can remain accepted until token expiration. | Combine short-lived tokens with introspection or current policy/state checks when needed. |
| Caching introspection for too long | Revoked consent or tokens do not take effect promptly at APIs. | Set TTL according to revocation targets and risk level. |
| Ignoring audience/resource | Tokens intended for other APIs are accepted. | Check `aud` and resource per contract. |
| Putting all roles into tokens and assuming always valid | Old roles persist after user changes teams or is locked. | Include only needed claims; check current permission state for sensitive operations. |
| Using user permissions for background workloads | Audits misattribute subjects and grants overly broad permissions to services. | Use dedicated workload identity and task-scoped permissions. |

## 13. Principles to Remember

1. Scope represents requested/granted permission boundaries for the client; it does not decide permissions on individual data objects on its own.
2. Resource/audience identifies which API a token is for; scope identifies which group of actions is allowed to be requested.
3. The Authorization Server may grant fewer scopes than requested; the client must use actually granted permissions.
4. `insufficient_scope` typically leads to `403 Forbidden`; `invalid_token` typically leads to `401 Unauthorized` and must be handled by root cause.
5. When missing scopes, the client requests additional permissions only through an appropriate authorization flow and must handle cases where the user declines.
6. Refresh tokens are not a mechanism to automatically bypass consent or escalate permissions; new permissions must be granted by the Authorization Server per policy.
7. Permissions change over time; issued JWTs may retain stale claims, while introspection caching can delay revocation.
8. Use short-lived tokens, introspection, revocation status, policy checks, and resource-level permissions according to risk level.
9. Grant minimal scopes per application/workload and clearly log subject, client, resource, and action for auditing.

When designing permissions for an API, specify scopes needed for features, token resource/audience, permissions on specific objects, and how the system responds when consent, roles, or resource state change. That way, access permissions are sufficient for current work and can be narrowed when context changes.
