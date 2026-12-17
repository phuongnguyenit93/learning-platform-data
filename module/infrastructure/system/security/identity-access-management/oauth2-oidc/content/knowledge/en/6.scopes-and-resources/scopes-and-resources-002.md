# Requested Permissions Differ from Actually Granted Permissions

In OAuth 2.0, the client sends a request for the permissions it wants, typically represented by the `scope` parameter. This request is only a proposal for the authorization server to evaluate. The authorization server may grant all of it, grant part of it, apply default scopes, or reject the request based on policy, client configuration, user identity, and consent. Therefore, **a scope requested by the client does not automatically become a granted permission**.

Even when an access token contains a granted scope, that still does not mean the caller is allowed to operate on every resource. The resource server must also check whether the token is intended for that API, whether the permissions include the requested action, and whether the subject is permitted to act on the specific object under business policies. A scope such as `orders.read` may allow reading orders in general, but does not necessarily allow user A to read user B's private order.

To design secure authorization, four layers must be distinguished: **permissions requested by the client**, **permissions approved by the authorization server**, **permissions represented in the token**, and **the API's decision to allow an action on a specific resource**. These layers work together, yet cannot replace one another.

## Scope Is a Request for Access Boundaries

Scopes are permission boundary identifier strings sent by the client in an authorization request or token request. OAuth 2.0 does not mandate a universal catalog of business scopes for all APIs. The authorization server and resource server agree on the meaning of scopes within a specific system.

For example, an order management application might request:

```http
GET /authorize?response_type=code
    &client_id=order-portal
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
    &scope=openid%20profile%20orders.read%20orders.write
    &state=... 
```

The values can be understood as follows:

| Scope | Example meaning |
| --- | --- |
| `openid` | Requests authentication under OpenID Connect and an ID token. |
| `profile` | Requests certain user profile claims under OIDC. |
| `orders.read` | Requests the ability to read order data per the API contract. |
| `orders.write` | Requests the ability to create or update orders per the API contract. |

`openid`, `profile`, `email`, `address`, and `phone` are scopes defined by OIDC. Names like `orders.read`, `payments.refund`, or `calendar.events` are examples of scopes defined by a system/API. A client should not assume that two providers using the same scope name necessarily share the same semantics.

Scopes are typically sent as a space-delimited list of strings. Scope values are case-sensitive under OAuth. Clients should treat business scopes as opaque values: send and read them according to the provider's contract, without interpreting scope names by splitting strings or inferring permissions from suffixes unless specified.

A scope can represent broad or narrow permissions depending on design. `orders.read` might apply to all orders the subject is allowed to access; `orders.read.own` might be a separate scope solely for the subject's own orders. However, one should not rely on naming conventions to guarantee data boundaries. The resource server must still enforce permission checks on each resource.

## Four Layers from Request to Enforced Permission

The authorization process can be viewed as four sequential layers:

1. **The client requests scopes.** The application proposes permissions needed for the current feature. A client may send more scopes than necessary due to poor design or optional features.
2. **The authorization server decides the grant.** The server evaluates the client type, grant type, policies, user permissions, consent, administrator approval, and resource constraints. The server may deny or approve only a subset.
3. **The token represents granted permissions.** An access token is issued according to the approved grant. Depending on format and profile, permissions may reside in a `scope` field, an equivalent claim, or be looked up via introspection. Not every access token is a JWT or has the same claim structure.
4. **The resource server decides the action.** The API verifies the token, audience, expiration, and required scope/entitlement, then checks permissions on the record, tenant, and business context before executing.

```mermaid
flowchart TD
    A[Client proposes scopes] --> B[Authorization server evaluates policy]
    B --> C{Permissions approved?}
    C -- Denied --> D[Do not issue token or return error]
    C -- Partially/fully granted --> E[Issue access token per grant]
    E --> F[Client sends token to target API]
    F --> G[Resource server verifies token and audience]
    G --> H{Token has matching scope/entitlement?}
    H -- No --> I[Deny action]
    H -- Yes --> J[Check permissions on resource and context]
    J --> K{Business policy allows?}
    K -- No --> L[Deny access to object]
    K -- Yes --> M[Execute action]
```

For example, a client requests `orders.read orders.write`, but the user is only approved for `orders.read`. The authorization server issues an access token with read permission. If the client still attempts to call the order update API, the resource server must reject it because the token lacks write permission. Even if the token has `orders.read`, the API must still verify whether the order belongs to the tenant or data scope the user is permitted to view.

## The Authorization Server Decides Granted Permissions

The authorization server does not merely copy verbatim the scopes sent by the client into the token. It applies relevant constraints and policies:

- **Client registration:** whether the client is permitted to use the requested grant type, resource, scope, and authentication method.
- **Resource and API:** whether the scope exists and is allowed to be granted to the client on the target resource.
- **User identity:** whether the user has a valid account, belongs to the required organization/tenant, and holds the corresponding entitlement.
- **Consent:** whether the user or administrator has approved the required permissions, or whether policy allows skipping the consent screen in first-party/pre-approved cases.
- **Organizational policy:** whether roles, groups, account status, device, location, authentication level, or risk conditions restrict granting permissions.
- **Existing grant constraints:** which permissions were granted to the refresh token or initial authorization grant.

Consequently, two users can log in to the same client and send the same scope request yet receive different permissions. A support agent might be granted `tickets.read`, while an administrator might additionally be granted `tickets.assign`. A locked account or one that has not completed verification may not be granted sensitive scopes.

The authorization server may also apply default scopes when the client omits the `scope` parameter, if policy and specification allow. Omitting scope should not be treated as requesting minimal permissions or requesting zero permissions. Clients need to understand the provider's default behavior clearly and not rely on assumptions.

### Consent Is One Input to the Grant Decision

Consent expresses the user's or administrator's approval for the permissions an application wants to use. It may be expressed via a permission screen, an admin consent policy, or pre-approval configuration. Some internal applications may use administrator-approved consent; some third-party applications must display permission details to each user.

Consent is not an access token, nor does it replace the authorization server's decision. A user may approve a request yet the server still restricts scopes due to policy, or rejects it because the account does not qualify. Conversely, some scopes may be granted by policy without showing a separate consent screen. The client must rely on protocol results and the issued token rather than inferring permissions from the user clicking an approve button.

Consent interfaces should describe tasks in understandable language. For example, "view orders" and "change order status" are easier to evaluate than a list of unexplained technical names. Request the minimum necessary permissions and explain why if the application needs sensitive permissions.

## How to Identify the Actually Granted Scopes

In OAuth 2.0, the access token response may contain a `scope` parameter. According to RFC 6749, if the granted scope is identical to the scope requested by the client, the server may omit this field in the response; if the granted scope differs from the requested scope, the response must state the actual granted scope. When the client omits scope, the server may apply default values per policy.

For example, a client requests `orders.read orders.write`, but the server only grants `orders.read`. The token response might be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "eyJ...example",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

The client must use the actual scope result to adjust the UI and features. If the application needs write permission to complete a task, it can explain this to the user and initiate a flow to request additional permissions per policy. The client must not assume `orders.write` was granted simply because it appeared in the authorization request.

If the granted scope matches the requested scope completely, the response may omit the `scope` field; in that case, the client can understand per OAuth rules that the scope is unchanged. However, when integrating with a specific provider, the client must follow the provider's profile and documentation, and handle default scopes if the request did not specify any scope.

Scopes in a token may be represented differently depending on token type and profile. A JWT access token may have a `scope` claim containing a space-delimited scope string. An introspection response may return a `scope` field. An opaque token cannot be read directly by the client; only the resource server can look up its status and attributes via introspection or an internal mechanism. Clients should not decode opaque tokens or rely on JWT format unless specified by the contract.

## Distinguishing Permissions in ID Tokens and Access Tokens

OIDC defines scopes for authentication and retrieving user claims. `openid` requests OIDC; `profile`, `email`, `address`, and `phone` request the corresponding claim groups. These scopes do not implicitly grant permission to call business APIs.

| Component | Purpose | Used to decide API permissions? |
| --- | --- | --- |
| ID token | Tells the OIDC client which subject the issuer authenticated and related authentication info. | No. An ID token is intended for the client; audience is typically `client_id`. |
| Access token | Allows the client to call the resource server within the granted token scope. | Yes, together with checking audience and the API's business policies. |
| UserInfo response | Provides user claims via the UserInfo endpoint using an access token with appropriate permissions. | Does not independently grant business permissions; returned data is identity/profile info. |
| Consent record | Records the approval decision under provider policy. | Is one input to the grant decision, not proof replacing an access token. |

A client must not send an ID token to an API instead of an access token. Nor should an API accept an ID token just because its signature is valid; the audience and purpose of an ID token differ from an access token. If an API needs user identity, it must use an access token with an appropriate profile and the resource server's own validation rules.

## Resource, Audience, and Scope Work Together

Scope describes the type of action requested or granted; resource/audience identifies where the token is used. These two concepts complement each other.

For example, a platform has two APIs:

| Resource | Scope | Example action |
| --- | --- | --- |
| `https://api.example.com/orders` | `orders.read` | Read orders allowed to be accessed. |
| `https://api.example.com/orders` | `orders.write` | Create or update orders per policy. |
| `https://api.example.com/payments` | `payments.read` | View payment status. |
| `https://api.example.com/payments` | `payments.refund` | Refund payment when business conditions are met. |

A token with scope `payments.refund` but an audience intended for the orders API should not be accepted by the payments API. Similarly, a token with the correct audience but missing the required scope must also be rejected. The API should check both.

RFC 8707 defines Resource Indicators so that clients explicitly indicate the target resource using the `resource` parameter in authorization or token requests per the applicable profile. Some providers use a dedicated audience parameter or resource configuration on the client. One should not assume all providers support the same parameter. Regardless of the mechanism used, the resource server must verify that the token was issued for its own resource.

When a client calls multiple APIs, separate tokens should be issued per resource/audience if the provider's architecture supports it. This limits the impact if a token is leaked: a token intended for the orders API cannot be reused at the payments API. Avoid creating a token with an overly broad audience just to reduce the number of token requests.

## Scope Does Not Replace Per-Resource Permission Checks

Scope generally represents permissions at the API or action-group level. The final access decision also depends on data and context. The resource server may need to check:

- **Subject:** which user or workload is represented in the access token.
- **Tenant/organization:** whether the subject belongs to the organization owning the resource.
- **Ownership:** whether the subject owns the record or has shared access rights.
- **Role/entitlement:** whether the subject holds an internal business role or granted entitlement.
- **Resource state:** whether the object is currently in a state permitting the operation, e.g., only an incomplete order can be canceled.
- **Context:** whether the action meets conditions on time, authentication level, device, risk, or approval workflow.

For example, an API receives `GET /orders/4821`. A valid access token has the orders audience and `orders.read` scope. The API still queries ownership or sharing relationships of the subject with order 4821. If the order belongs to another tenant and there is no cross-organization access right, the API must reject it. Having the right scope does not waive tenant isolation checks.

For sensitive operations such as refunds, it may require the `payments.refund` scope, the `finance-approver` role, an amount limit, and an additional approval step. Scope indicates the client may invoke the capability; business policy determines whether the caller is allowed to execute the specific transaction.

## Delegated Permissions and Application Permissions

Not every access token represents the same type of subject. In delegated flows such as Authorization Code, the client calls the API on behalf of a user; the token is usually bound to the user subject along with the client and granted permissions. In Client Credentials, the client calls the API using the identity of the workload/application itself, with no logged-in user.

| Permission type | Represented subject | Example |
| --- | --- | --- |
| Delegated permission | User through the client | An application reading the signed-in user's calendar. |
| Application permission | The application/workload itself | A sync service reading a shared catalog under server-granted permissions. |

Scope names may look similar, yet their semantics and grant conditions differ by grant type. The API needs to distinguish tokens with a user subject from workload tokens based on defined and verified claims/profiles. A Client Credentials token should not be treated as a user token just because it has a client identifier claim.

For application permissions, consent or approval may be performed by an organization administrator instead of individual users. Workload permissions should be tightly scoped, bound to required resources, and controlled using workload identity, keys/certificates, or protected credentials.

## Permissions in Refresh Tokens and Grant Lifecycle

A refresh token allows a client to request a new access token under an already granted authorization grant. It is not a way for the client to escalate permissions on its own. Under OAuth 2.0, the scope in a refresh request must not exceed the originally granted scope; the client may request a narrower scope. If the client omits scope in a refresh request, the server typically retains the scope associated with the refresh token per applicable rules.

For example, the client was initially granted `orders.read orders.write`. Later, the client can request a new token with only `orders.read` if the authorization server supports downscoping. The client cannot send `payments.refund` in a refresh request to expand permissions if the original grant did not include that permission.

When user permissions change, consent is revoked, or the client is disabled, the authorization server can revoke the grant/refresh token per policy. The resource server also needs to understand the limits of issued access tokens: a self-contained JWT access token may remain valid until its expiration time if the API lacks a revocation status check mechanism. Short token lifetimes, introspection, denylists, or revocation event synchronization mechanisms can be used as required.

The client needs to handle refresh failure scenarios such as `invalid_grant`, revoked tokens, invalidated consent, or expired login sessions. When new permissions are needed, execute an authorization request via the appropriate flow for the user/administrator to review again; do not repeatedly retry refresh tokens with broader scopes.

## Requesting Least Privilege and Incremental Authorization

Clients should ask for the exact permissions needed for the current task. Asking for every scope at the first login can confuse users, lower consent rates, and increase impact if a token is stolen. One approach is **incremental authorization**: start with basic permissions, then request additional permissions only when the user enables a feature that requires them.

Example of a calendar application:

1. Upon sign-in, the application requests only `openid profile` to authenticate and display the user's name.
2. When the user enables calendar sync, the application requests `calendar.read` and explains what data will be read.
3. If the user enables event creation, the application additionally requests `calendar.write`.
4. If the user declines write permission, the application can still let them use read-only features.

Not every provider supports incremental authorization in the same way. Some providers require interactive re-consent, while others use custom parameters or policies. The client needs to handle cases where a new scope is not granted and keep the feature in an appropriate state. Do not break the entire login session just because an optional permission is declined.

The resource server should also apply least privilege: separate read and write scopes, avoid overly broad administrative scopes, restrict tokens by audience, lifetime, and subject, and check permissions at the record level. When a feature no longer needs a permission, the application should stop using that scope and follow revocation or narrower token re-issuance flows if supported by the system.

## Error Codes and Responses When Permissions Are Insufficient

OAuth defines several errors at the authorization/token endpoints, such as `invalid_scope` when the requested scope is invalid or unacceptable. The resource server may return `401 Unauthorized` when a token is missing, malformed, expired, or invalid; for bearer tokens, the response may use `WWW-Authenticate` and error codes per RFC 6750. When a token is valid but lacks sufficient permissions, the API typically returns `403 Forbidden` or a corresponding business error code per contract.

The client needs to distinguish:

| Scenario | Interpretation and handling |
| --- | --- |
| Authorization server returns `invalid_scope` | The requested scope is unsupported/invalid per policy. Check configuration and documentation; do not automatically try broader scopes. |
| Token response grants fewer scopes than requested | Features requiring missing scopes must be hidden/disabled or request additional permissions per workflow. |
| API returns `401` due to invalid token | Obtain a new token or require re-authentication as appropriate; do not loop infinitely with the same token. |
| API returns `403` due to missing scope | Display that the account/client has not been granted the required permission; only request additional permissions if there is business justification. |
| Token has scope but API denies the record | This may be a correct decision due to tenant, ownership, or resource state; do not treat it as a scope-granting bug. |

Do not include access tokens, refresh tokens, authorization codes, or sensitive personal data in error messages/logs. Logs should contain a correlation ID, error type, and non-sensitive context sufficient for investigation.

## Comprehensive Scenario: Reading and Updating Orders

A web application allows staff to view and update orders. Employee A only has read permission; employee B has permission to update orders within their branch.

1. The client sends an OIDC Authorization Code + PKCE request with `openid profile orders.read orders.write`.
2. The authorization server authenticates the user, checks the client and policies. For employee A, the server grants only `openid profile orders.read`; for employee B, the server may grant both scopes if consent/policy allows.
3. The token response reflects the granted scopes. The client stores permission state to adjust the UI, but does not use UI state as a security mechanism.
4. When calling the API, the client sends the access token to the orders API audience. The API verifies signature or introspection, issuer, audience, expiration, and scope.
5. For read requests, the API checks whether the employee has permission to view orders belonging to their branch. For update requests, the API additionally requires `orders.write`, an appropriate role, and an order state allowing modification.
6. If employee A calls the update endpoint, the API rejects it because the token lacks the write scope. If employee B has the write scope but tries to update an order from another branch, the API still rejects it due to data policy.

```mermaid
sequenceDiagram
    actor U as Employee
    participant C as Web client
    participant AS as Authorization server
    participant API as Orders API
    U->>C: Sign in and open orders feature
    C->>AS: Request openid, orders.read, orders.write
    AS->>AS: Authenticate, check policy and consent
    AS-->>C: Token with actually granted scopes
    C->>API: GET /orders/4821 with access token
    API->>API: Check token, audience, scope, and order permissions
    API-->>C: Data if policy allows
    C->>API: PATCH /orders/4821 with access token
    API->>API: Check orders.write and update policy
    API-->>C: Allow or deny
```

The scenario demonstrates that scope is one layer in the access decision. The client proposes permissions; the authorization server decides the grant; the access token carries granted permissions; the resource server decides the action on the resource according to its policies.

## Common Design Mistakes

- **Treating scope requests as granted permissions.** Always read token/authorization results per the specification and handle cases where scopes are narrowed or denied.
- **Treating consent as a guarantee the API will allow access.** Consent is only one input into the grant process; the API still checks the token and policies.
- **Using an ID token to call an API.** ID tokens are for the OIDC client; APIs require an access token with an audience intended for the resource server.
- **Treating scope as per-record permission checks.** The API must check ownership, tenant, roles, and resource state.
- **Using one overly broad scope for all actions.** Separate read, write, admin, and sensitive operations; grant only what is needed.
- **Treating `scopes_supported` as the list of scopes granted to the client.** Metadata only describes server capabilities; client registration and policies still apply limits.
- **Self-escalating permissions during refresh.** Refresh tokens do not allow exceeding the original grant; new permissions require the corresponding authorization flow and policies.
- **Not distinguishing delegated and application permissions.** The API must know whether a token represents a user or a workload to apply the right policy.
- **Assuming a token with the right scope works at every API.** Check audience/resource and only accept tokens intended for the current API.

When designing an OAuth/OIDC flow, document which scopes the client is allowed to request, which policies govern the grant, how actual scopes are identified in the token, and how the resource server checks data permissions. Separating these steps ensures the UI reflects granted permissions accurately, the API does not rely on client assumptions, and the system maintains least privilege across both tokens and resources.
