# Scope Represents Granted Permissions

In OAuth 2.0, a **scope** is a way to describe the **access boundaries** that an authorization server grants to a client through an access token. For example, a token carrying the `orders:read` scope can be used to request **reading** order resources within the API for which the token was issued. This scope does **not automatically** allow modifying orders, reading invoices in another API, or viewing orders belonging to another user.

The most important point of this lesson: **a scope appearing in a trusted access token is a permission that has been granted according to the authorization server's policy; a scope requested by the client is only a proposal**. After verifying the token, the resource server must still check whether the scope matches the operation, whether the audience matches the right API, and whether policy allows access to the specific resource.

This lesson belongs to the **Scope** chapter in the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module: understanding the trust model and secure token lifecycle; distinguishing JWT, opaque token, access token, and refresh token in authentication, authorization, and OAuth 2.0/OIDC; and understanding how to issue, validate claims, check audience, store, revoke, and prevent token theft or replay. The content focuses on the meaning of scope and how it is granted, transported, and enforced securely.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **requested scope**, **granted scope**, and **required scope** at the API.
2. Explain who has the authority to decide on scope issuance and why a client cannot escalate privileges by declaring scopes itself.
3. Read scopes from a **verified access token** or trusted introspection result, while also checking issuer, audience, and expiration.
4. Understand that scope supports authorization but **does not replace** ownership, tenant, role, or business policy checks.
5. Design scopes according to the principle of least privilege, with clear actions and resources.
6. Apply scope checks in Spring Security and supplement them with service-layer policies.
7. Write tests to prevent scope escalation, token confusion, wrong-audience access, and BOLA/IDOR.
8. Handle permission changes, token refresh, and revocation without relying on stale claims.

## 2. Where Does Scope Sit in the Trust Model?

In an OAuth 2.0 system, the roles typically include:

- **Resource owner**: the entity with authority over the data, usually a user.
- **Client**: the application that wants to call an API on behalf of the user or using the client's own permissions.
- **Authorization server (AS)**: the component that evaluates authorization requests and issues access tokens.
- **Resource server (RS)**: the API protecting the data, which verifies access tokens and decides whether to execute an operation.

The client can **request** a set of scopes. The AS decides whether to grant all, part, or none of them based on the client, subject, policy, grant type, and relevant conditions. When the RS receives an access token, it checks the scopes actually **granted**, rather than relying on the scopes the client originally requested.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AS as Authorization Server
    participant API as Orders API
    C->>AS: Request orders:read + orders:write
    AS->>U: Authenticate and ask consent if needed
    U-->>AS: Approve read permission
    AS->>AS: Evaluate policy, grant only orders:read
    AS-->>C: Access token with granted scope = orders:read
    C->>API: GET /orders/123 and access token
    API->>API: Verify token, aud, scope, order policy
    API-->>C: Return data only if all conditions are met
```

The diagram illustrates one scenario; **not every OAuth flow requires a consent screen**. For example, Client Credentials can issue scopes to a service not tied to a user; consent may already be stored or not applicable.

### 2.1. Requested, Granted, and Required Scope

| Concept | Who defines it? | Example | Meaning |
| --- | --- | --- | --- |
| **Requested scope** | Client sends to AS | `orders:read orders:write` | The permissions the client wants |
| **Granted scope** | AS decides after evaluating policy | `orders:read` | The scope actually granted to the access token |
| **Required scope** | API/policy per action | `orders:write` for updating an order | The condition that must be met to perform the action |
| **Effective permission** | RS combines token, policy, and resource context | Only edit orders in the right tenant whose state permits editing | The actual permission for a specific request |

These sets are **not necessarily equal**. The AS may restrict permissions below what was requested; the API may require a permission the token lacks; and even if the token has sufficient scope, the object-level policy may still deny access.

Conceptually:

```text
RequestedScopes = permissions proposed by the client
GrantedScopes   = what the AS decides to grant in the token
RequiredScopes  = action policy at the Resource Server

To allow:
  token must be valid and match the audience/token type
  AND the action's scope policy is satisfied by GrantedScopes
  AND conditions on user/client/resource/tenant/state are true
```

**The absence of a corresponding scope is not an implicit permission.** For endpoints requiring permissions, missing scopes or policy failures must result in denial under the *default deny* principle.

### 2.2. Scope Is Not Synonymous with Login

**Authentication** answers who is logged in or which client is authenticated; **authorization** answers what they are allowed to do. An access token with `sub=user-42` and `scope=orders:read` is not sufficient to prove that `user-42` owns the order being queried. Similarly, a validly signed JWT only indicates that the claims came from a trusted issuer and have not been tampered with; it does not guarantee that every business permission is still in effect.

## 3. Representing Scope in OAuth 2.0

### 3.1. Scope Is a String of Scope Tokens

In OAuth 2.0, the `scope` parameter typically takes the form of a **space-delimited list of scope tokens**:

```text
scope=orders:read orders:write
```

Common examples:

- `orders:read` — read order data.
- `orders:create` — create an order.
- `orders:cancel` — request order cancellation.
- `reports:export` — export reports.

Scope names here are a **system convention**. OAuth 2.0 does not predefine which HTTP methods `orders:write` must allow or what `admin` means. The issuing system and the resource server must agree on the exact permission contract for each scope.

According to OAuth 2.0, scope names are case-sensitive; **`orders:read` is different from `Orders:Read`**. The colon in the examples is a common naming convention, not a mandatory structure of the standard.

### 3.2. Exact Matching, Not Substring Matching

The following check is **unsafe**:

```java
// WRONG: if scope is "orders:read:any", this statement still returns true.
boolean allowed = scopeString.contains("orders:read");
```

Scopes must be treated as **distinct tokens** and checked for exact membership:

```java
Set<String> granted = Arrays.stream(scopeString.trim().split("\\s+"))
    .filter(s -> !s.isEmpty())
    .collect(Collectors.toSet());

boolean allowed = granted.contains("orders:read");
```

This illustrates processing a string extracted from a **verified token** or trusted introspection. Do not read `scope` from a caller-supplied query parameter and treat it as a permission. For APIs using a framework, prefer a properly configured and tested authority/claim converter.

If an endpoint needs **all** of the scopes `orders:read` and `reports:export`, the policy needs an explicit AND. If it accepts **one of** the scopes, the policy needs an explicit OR. Do not infer AND/OR from naming conventions or the order of scopes in the string.

### 3.3. Order and Representation Carry No Priority

For example:

```text
orders:read orders:create
orders:create orders:read
```

These two strings represent the same set of scopes unless a special profile rule applies. **Scope order does not represent priority** and must not be used for ambiguous matching such as `startsWith`.

If a provider uses an array-typed `scp` claim (some ecosystems implement it this way), the API must process it according to the **issuer's contract**. Do not assume every access token has a string `scope` field, and do not coerce a token from another issuer into a guessed format.

## 4. How Is Scope Granted?

### 4.1. Authorization Code + PKCE Flow

An application with an interactive user typically requests permissions via Authorization Code + PKCE. Example abbreviated authorization request:

```http
GET /authorize?response_type=code&client_id=storefront
    &redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback
    &scope=orders%3Aread%20orders%3Awrite
    &state=opaque-csrf-state
    &code_challenge=example-s256-challenge
    &code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

Lines are wrapped for readability; when actually sent, the query string must be a valid URL, with `state` and the PKCE challenge randomly generated according to the rules. For OIDC sign-in, the application usually includes `openid` in the request and applies the corresponding OIDC checks.

The authorization server evaluates **whether the client is allowed to request those scopes**, what permissions the user or organization has, consent where applicable, and resource policies. After the client exchanges the authorization code for a token, the token response can reflect the **granted** scope:

```json
{
  "access_token": "EXAMPLE_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

According to OAuth 2.0, the token response must provide `scope` when the granted scope **differs** from the scope the client requested; when both are identical, this field may be omitted. The client must follow the protocol properly and not assume every requested permission was granted.

A key design principle: **a client cannot grant permissions to itself**. A client sending `orders:write` does not cause that permission to appear validly in the token if the AS does not approve it.

### 4.2. Client Credentials Does Not Necessarily Have a User

In OAuth 2.0 Client Credentials, a service can request an access token to call an API using the **client's** permissions, without representing a signed-in human user:

```text
Client: nightly-report-job
Grant: client_credentials
Requested scope: reports:generate
AS policy: this client is only allowed reports:generate
Granted access token audience: reports-api
```

The resource server should not assume every token has a `userId` or a human owner. Policies can check client identity, service role, and the authorized data scope. Using a machine access token to perform actions "on behalf of user A" requires an explicit delegation model; do not arbitrarily assign user permissions to a client token.

### 4.3. The AS Must Enforce Issuance Limits

Suppose a client is registered with a maximum scope list of `orders:read` and `orders:create`. The user only has read permission. When the client requests `orders:cancel`:

- The AS must not grant this scope just because the client sent the request.
- The AS can reject the request with an appropriate error (such as `invalid_scope` depending on context) or grant a restricted set according to protocol and policy.
- The RS evaluates only the **granted and verified permissions**, without treating the requested scope as authoritative.

In multi-organization systems, the AS may have to bind permissions to tenant, client, audience, and login session. Scope issuance resolves only **part** of the decision; record-level permissions at the API still must be evaluated when the request occurs.

## 5. Scope in JWT and Opaque Access Tokens

### 5.1. JWT Access Tokens

A self-contained access token might carry claims such as the following (**illustrative payload**, not a signed token):

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "client_id": "storefront",
  "iat": 1800000000,
  "exp": 1800000900,
  "jti": "token-example-7",
  "scope": "orders:read orders:create"
}
```

The API must not Base64URL-decode the payload and immediately trust it. For a signed JWT (JWS), the resource server must verify the **signature** with a trusted key, and check `iss`, `aud`, expiration, token type/profile, and required claims. A JWS JWT typically **does not encrypt the payload**; do not put passwords, hashes, or other secrets into the token.

After passing the verification layer, the API can compare the **granted** scope set against the endpoint's requirements. However, the API must still check owner/tenant policies and resource state. The scope granted at issuance time is **potentially stale information** if business permissions change afterward.

### 5.2. Opaque Access Tokens and Introspection

An opaque token is typically a string whose contents the API cannot decode on its own. The resource server can call **OAuth 2.0 Token Introspection** over a trusted channel to check validity and metadata:

```json
{
  "active": true,
  "client_id": "storefront",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1800000900
}
```

This is an example response, not output from a real introspection endpoint. The resource server must authenticate to the introspection endpoint according to the deployment mechanism, and check `active` and required attributes; **trust metadata only from an authenticated response**.

An opaque access token can also carry granted scopes. The main difference lies in **how the API receives and verifies the information**, not in the fundamental meaning of scope. Introspection caching must have an appropriate TTL to limit the delay when permissions are revoked or token state changes.

### 5.3. Audience and Scope Answer Two Different Questions

| Attribute | Question | Example |
| --- | --- | --- |
| `aud` | **Which API/recipient is the token intended for?** | `orders-api` |
| `scope` | **Which operations can the token propose to perform?** | `orders:read` |
| `sub` / client identity | **Which user or client is the contextual principal?** | `user-42` / `storefront` |
| Resource policy | **Does this principal have permission on that specific resource?** | Only orders of `user-42` in tenant A |

A token with `scope=orders:read` but `aud=billing-api` **cannot be used** to call `orders-api`: wrong audience. A token with the right audience but missing the scope for the action is also rejected. A token with both the right audience and scope can still be rejected if ownership does not match.

In large systems, **resource indicators** or token exchange per OAuth 2.0 design can be used to request tokens for the appropriate API. Access tokens with a broad audience shared across all services should not be issued unless there is a genuine need and commensurate protection policies.

## 6. OIDC Scopes Differ from API Business Permission Scopes

OpenID Connect (OIDC) builds on OAuth 2.0 to authenticate users. Some familiar OIDC scopes:

| Scope | Meaning under OIDC | Does it automatically grant permission to call business APIs? |
| --- | --- | --- |
| `openid` | Requests an OIDC flow so the client receives authentication information | **No** |
| `profile` | Requests access to standard profile information per OIDC and authorization context | **No** |
| `email` | Requests standard email information per OIDC | **No** |
| `address` | Requests address information per OIDC | **No** |
| `phone` | Requests phone number information per OIDC | **No** |
| `offline_access` | Requests offline access per OIDC mechanisms/policies, typically associated with refresh tokens | **No** |

OIDC scopes relate to authentication/claims requests and permission to use identity information under the specification; they are **not equivalent** to business API scopes like `orders:read` or `payments:approve`. When a client requests `openid profile email`, one cannot infer that it has permission to read all user data across the system.

An **ID token** is a JWT that provides authentication information to the OIDC client. An **access token** is used with a resource server according to the API's audience and scopes. Do not put an ID token into the `Authorization: Bearer` header to call a business API merely because the ID token has a valid signature and a `sub` claim.

A **refresh token** is used to request a new access token at the token endpoint. It may be bound to the granted scope set and AS policy; the client does not send the refresh token to business APIs. Upon refresh, the AS can continue to constrain scopes to the originally granted scope and applicable policy. Refreshing does not implicitly allow **privilege expansion**.

## 7. Scope Is a Necessary Condition, Not the Final Authorization Decision

### 7.1. Three Independent Check Layers

When an API receives a request, secure authorization typically occurs across three layers:

1. **Token verification:** JWT signature or introspection; valid issuer, audience, expiry, and token type/profile.
2. **Coarse-grained permission check:** the access token's scopes satisfy the endpoint/action requirements.
3. **Specific resource permission check:** owner, tenant, state, role, and business rules.

```mermaid
flowchart TD
    A[Request + access token] --> B{Valid token, right issuer/audience/type?}
    B -->|No| X[401: invalid authentication]
    B -->|Yes| C{Granted scope satisfies action policy?}
    C -->|No| Y[403: insufficient permissions]
    C -->|Yes| D{Allowed to access this resource/tenant?}
    D -->|No| Y
    D -->|Yes| E[Allow operation]
```

**Scope does not prevent BOLA/IDOR** (Broken Object Level Authorization / Insecure Direct Object Reference) if the API only checks scope and then returns any resource by the ID supplied by the client.

### 7.2. Scenario: Order Belonging to Another User

Token of user A:

```text
sub   = user-A
aud   = orders-api
scope = orders:read
```

Resources:

```text
order 100: owner=user-A, tenant=tenant-1
order 200: owner=user-B, tenant=tenant-1
order 300: owner=user-A, tenant=tenant-2
```

Suppose the policy only allows a user to read their own orders **within an authorized tenant**:

| Request | Has `orders:read` scope? | Passes ownership/tenant policy? | Result |
| --- | --- | --- | --- |
| A reads order 100 in tenant-1 | Yes | Yes | Allow |
| A reads B's order 200 | Yes | No | Deny |
| A reads order 300 in tenant-2 where A has no access | Yes | No | Deny |
| A cancels order 100, requiring `orders:cancel` | No | No need to evaluate further to allow | Deny |

Especially for tenants, **do not trust a `tenantId` self-reported by the user** in the body or query just because it matches the path. The verified identity context must be checked against resource data from an authoritative source.

### 7.3. Scope, Role, and Permission Are Different

| Concept | Represents | Example | Where typically checked |
| --- | --- | --- | --- |
| **Scope** | Permission boundary of an access token granted by the AS | `orders:read` | Resource server per API/action |
| **Role** | Role of the principal in the organization/system | `support-agent`, `finance-approver` | Internal policy/RBAC |
| **Permission** | Specific permission on an action or resource | Approve invoice belonging to team X | Policy engine/ABAC/RBAC |
| **Audience** | Where the token is allowed to be used | `billing-api` | Token verification layer |

A role may be used by the AS to decide **which scopes to grant**, or the RS may combine roles and scopes in its policy. However, do not create a default one-to-one relationship between "role=admin" and "scope=*". Two systems can use the same role name with different meanings.

## 8. Designing Scopes According to Least Privilege

### 8.1. Naming by Resource and Action

A common pattern is `resource:action`:

```text
orders:read
orders:create
orders:cancel
payments:read
payments:refund
reports:export
```

However, this is only a **convention**. You must clearly define which endpoints/actions each scope allows, which audience it applies to, which business conditions **must always be additionally checked**, and who is authorized to request the scope.

Example scope contract table:

| Scope | Audience | API Action | Conditions Outside Scope |
| --- | --- | --- | --- |
| `orders:read` | `orders-api` | `GET /orders/{id}` | Correct owner/tenant; returned fields per policy |
| `orders:create` | `orders-api` | `POST /orders` | Active tenant, valid quota and input |
| `orders:cancel` | `orders-api` | `POST /orders/{id}/cancel` | Permission on the order, state allows cancellation |
| `payments:refund` | `payments-api` | `POST /payments/{id}/refund` | Refund permission, amount limits, approval controls |
| `reports:export` | `reports-api` | `POST /reports/export` | Authorized data only, export limits |

**Avoid overly broad scopes** like `all`, `root`, `admin:*`, or `read:everything` if they can be granted to regular clients. If the business strictly requires broad privileges, they must be explicitly defined and evaluated with auditing, expiration, authentication factors, or additional approvals.

### 8.2. Designing Scopes Along API Boundaries

A long list of scopes shared across all resource servers increases risk:

- A client carries a token for API A to API B and API B ignores `aud`.
- Scopes share the same name across services but have different meanings.
- A single leaked token allows access to more APIs than necessary.

Access tokens should be bound to a **narrow audience** and scopes appropriate to each API. In addition, avoid stuffing thousands of record IDs into a scope string; per-record permissions usually need to be handled by policies and business data, not massive dynamically generated scope names.

### 8.3. Do Not Trust Client-Provided Permissions in Tokens

Wrong design:

```text
Client sends: desiredScopes = ["orders:read", "payments:refund"]
AS creates an access token with the same list without evaluating policy
```

Correct design:

```text
requested = parseClientScopeRequest()
allowedByClientRegistration = configuredScopesForClient()
allowedBySubjectOrGrant = evaluateSubjectAndGrantPolicy()
allowedByAudience = allowedScopesForTargetResource()

granted = serverDecides(
    requested,
    allowedByClientRegistration,
    allowedBySubjectOrGrant,
    allowedByAudience,
    otherPolicyContext
)

issueAccessToken(granted, trustedIssuer, targetAudience, limitedLifetime)
```

The snippet above is **pseudocode**; handling unauthorized scope requests must comply with the grant/protocol and AS policy. The core principle is that only the AS has the authority to decide the **granted scope**.

## 9. Enforcing Scope in a Java API with Spring Security

### 9.1. Checking Scope at the HTTP Layer

Spring Security Resource Server can map the `scope` or `scp` claim from a verified JWT into authorities prefixed with `SCOPE_` under an appropriate default configuration. For example, `orders:read` usually becomes the `SCOPE_orders:read` authority.

```java
@Configuration
@EnableMethodSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/{orderId}")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders:create")
                .requestMatchers(
                    HttpMethod.POST,
                    "/api/orders/{orderId}/cancel"
                ).hasAuthority("SCOPE_orders:cancel")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

In a real application, a trusted `JwtDecoder` must be configured to verify signature, issuer, audience, expiration, and access-token profile; the example above only illustrates **scope-checking rules** at the HTTP layer. If the issuer uses a special `scp` structure or non-default authorities, configure a converter and test it explicitly.

Ending with `anyRequest().denyAll()` ensures new routes are **not automatically opened** before a rule exists. Be cautious with catch-all rules like `anyRequest().authenticated()`: being logged in alone is insufficient to determine authorization for every business action.

### 9.2. Checking Ownership at the Service Layer

Assuming the `SCOPE_orders:read` rule is already applied at the HTTP layer, we still need to verify order ownership:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{orderId}")
    @PreAuthorize("@orderPolicy.canRead(authentication, #orderId)")
    OrderDto get(@PathVariable Long orderId) {
        return orderService.getOrder(orderId);
    }
}
```

Policy example:

```java
@Component("orderPolicy")
class OrderPolicy {
    private final OrderRepository orders;

    OrderPolicy(OrderRepository orders) {
        this.orders = orders;
    }

    public boolean canRead(Authentication auth, Long orderId) {
        if (!(auth instanceof JwtAuthenticationToken jwtAuth)
                || !auth.isAuthenticated()
                || orderId == null) {
            return false;
        }

        boolean hasScope = auth.getAuthorities().stream()
            .anyMatch(a -> "SCOPE_orders:read".equals(a.getAuthority()));
        if (!hasScope) {
            return false;
        }

        Jwt jwt = jwtAuth.getToken(); // Already passed through trusted JwtDecoder.
        String ownerId = jwt.getSubject();
        String tenantId = jwt.getClaimAsString("tenant_id");
        if (ownerId == null || tenantId == null) {
            return false;
        }

        return orders.existsByIdAndOwnerIdAndTenantId(
            orderId, ownerId, tenantId
        );
    }
}
```

Classes/beans/repositories in the example must be defined according to the project. This is an **illustration of where to apply policy**, not standalone runnable code. If the application also supports opaque tokens, the policy should rely on an authenticated identity abstraction and normalized attributes rather than coupling tightly to `JwtAuthenticationToken`.

For sensitive write operations, it may be necessary to check conditions within the same transaction or perform conditional database updates to prevent state/permission information from changing between the **check** and **execution** steps.

### 9.3. Do Not Construct Scopes from Client-Declared Headers

Unsafe example:

```java
// WRONG: X-Scope is a header that the client can arbitrarily populate.
String scope = request.getHeader("X-Scope");
if (scope.contains("orders:read")) {
    return orderRepository.findAll();
}
```

Instead, obtain the authorities built by the framework **after the JWT/introspection has been verified**, then evaluate resource permissions and the returned result. A scope name from an untrusted token cannot turn itself into a permission.

## 10. Distinguishing Authentication Errors, Missing Scope, and Missing Resource Permission

Different scenarios can lead to different HTTP status codes:

| Scenario | Typically Appropriate Response | Meaning |
| --- | --- | --- |
| No access token on an endpoint requiring authentication | `401 Unauthorized` | Missing authentication credentials |
| Token has invalid signature, is expired, or has wrong issuer/audience | `401 Unauthorized` | Invalid token |
| Token is valid but lacks the action's required scope | `403 Forbidden` | Insufficient permission scope |
| Token has sufficient scope but the resource belongs to someone else | `403 Forbidden` or `404` to avoid leaking existence | Data policy denied |
| Policy system cannot evaluate due to an error | Block the operation; may return `503` depending on API contract | Must not fail open |

Following OAuth 2.0 Bearer token handling, when permissions are insufficient, you can return:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:cancel"
```

This header is a valid example of hinting at the required scope; the server should limit disclosed information based on risk and not return sensitive policy details. For invalid tokens, an `invalid_token` notice usually accompanies a 401 response. **Returning 403 does not protect the resource on its own** if the application already executed side effects or returned data beforehand.

Another mistake is treating "scope absent from JWT" by default as equivalent to "full access". For endpoints requiring permissions, missing scopes must be rejected or interpreted strictly according to the defined token profile, **never inferring extra permissions**.

## 11. Scope Changes Across the Token Lifecycle

### 11.1. Scope in an Issued Access Token

Suppose the AS issues an access token at 09:00:

```text
aud   = payments-api
scope = payments:refund
exp   = 09:15
```

At 09:05, an administrator revokes the employee's refund permission. If `payments-api` only checks the JWT signature, `exp`, and scope, the old token can still be accepted until it expires. **A granted scope is point-in-time information from issuance; it does not automatically update when database permissions change.**

Optional mitigations depending on requirements:

- **Short TTL** for access tokens to limit the window during which stale permissions persist.
- **Current policy/permission lookup** at the API for high-risk operations.
- **`jti`-based denylist**, session version, or stateful token invalidation mechanism.
- **Introspection** or a controlled decision source to check token/session contextually.
- **Sender-constrained tokens** such as mTLS/DPoP when needed to reduce the risk of others replaying a stolen bearer token.

When caching permission or introspection results, define the TTL, invalidation strategy, and **maximum acceptable revocation latency**. Never return Permit when a mandatory authorization verification service fails without a trusted basis.

### 11.2. Refresh Tokens Do Not Allow Self-Expanding Scopes

A refresh token is issued by the AS per policy and may be bound to the initial scope set. When requesting a new access token, the client cannot add `payments:refund` if that permission was not previously granted. Under OAuth 2.0, the scope of a refresh request (if sent) **must not include any scope not originally granted**; the AS must still enforce policy.

Refresh token rotation can reduce the risk of a refresh token being reused after theft, but **it does not automatically revoke old JWT access tokens**. Separate policies must govern refresh tokens, access tokens, and sessions.

### 11.3. Logout, Role Changes, and Revocation

The following three actions have different effects:

1. **Logout**: ends the session at the client/AS according to design.
2. **Revoking the refresh token**: blocks the client from obtaining additional access tokens using that refresh token.
3. **Invalidating existing access tokens**: requires a separate mechanism if early blocking before `exp` is desired.

Especially for administrative privileges or financial actions, do not rely solely on a scope issued many minutes earlier. Checking current permissions may be mandatory at the time of the operation.

## 12. Scope and Stolen or Replayed Tokens

Scope helps **limit the impact** if an access token is leaked: a token should carry only enough scopes for the current task, the right audience, and a short lifetime. However, with a bearer access token, anyone holding the token can attempt to use it while it remains valid, even if they are not the original user.

| Risk | Mitigation via Scope | Additional Measures Needed |
| --- | --- | --- |
| Token only needs read but was granted write | Grant `orders:read` instead of `orders:write` | Least-privilege issuance policy, auditing |
| Token meant for one API is sent to another API | Not solved if the API ignores `aud` | Strict audience verification |
| Order-reading token is used to view another user's order | `orders:read` scope is insufficient | Owner/tenant checks at the RS |
| Token is copied and replayed | Limits the actions an attacker can perform | TLS, storage protection, TTL, revocation, DPoP/mTLS where appropriate |
| Scope is revoked while JWT is still valid | Scope in JWT may be stale | Dynamic permission check/denylist/introspection |
| Refresh token is leaked | Scope can limit new tokens issued by AS | Rotation, reuse detection, refresh token revocation |

Reduce exposure risk by not sending tokens in URLs, not logging raw tokens, protecting token storage on client/backend, using HTTPS/TLS, and properly mitigating XSS/CSRF according to the architecture. Signed JWTs do not encrypt claims; the token payload can be read if someone obtains the string.

## 13. Common Scope Design Mistakes

| Mistake | Why It Is Dangerous | How to Fix It |
| --- | --- | --- |
| Treating requested scope as granted scope | Client escalates privileges via request parameters | Trust only the AS and verified access tokens |
| Using `contains("read")` to check scope | Matches unrelated scopes | Parse into individual tokens and match exactly |
| Skipping `aud` check | Token from another API is misused | Bind audience to the RS |
| Treating `openid` as an API permission | Confuses OIDC authentication with business authorization | Separate access token with API scopes |
| Using an ID token to call a resource server | Token confusion; wrong recipient | API only accepts the proper access token profile |
| Broadly granting `admin`/`*` scopes | Increases damage when a token is leaked | Least privilege, narrow grant per action/AS policy |
| Assuming scope suffices and skipping owner/tenant | BOLA/IDOR | Enforce resource-level policies |
| Automatically allowing when scope claim is missing | Opens access on misconfiguration | Default deny for endpoints requiring permissions |
| Using internal roles instead of scope without a contract | Parties interpret permission names differently | Define role → scope → permission mapping |
| Not controlling TTL/revocation | Old permissions continue to persist | Design revocation and current permission checks |
| Logging raw JWTs or refresh tokens | Token theft and replay | Redaction, audit with minimal metadata |
| Combining scopes of multiple APIs into one token | Leaked token has a wide blast radius | Narrow audience, separate tokens per resource |

### 13.1. What Does "Granting Extra Scopes for Convenience" Cause?

A client reading orders to display a UI only needs `orders:read`. If the AS also grants `orders:cancel` and `payments:refund` "because it might be needed later," a token leaked on the order list page can lead to far more dangerous actions. Permissions should be granted **at the right time, for the right audience, for the right need**; sensitive functions may require incremental authorization flows and re-authentication per policy.

### 13.2. "Having Permission in Scope" Does Not Mean Having Real-World Permission

An employee has a `reports:export` token but was just transferred out of the finance department. If the policy does not look up current permissions and only trusts the stale claim, they can still export reports while the token remains valid. Scope reflects **authorization at issuance time**, whereas operational policies may require conditions to be true **at execution time**.

## 14. Testing Scope and Access Control

### 14.1. Minimum Test Matrix

| Case | Token / Policy | Expected Result |
| --- | --- | --- |
| Valid order read | Correct issuer/audience, `orders:read`, right owner/tenant | Allow |
| Missing token | Endpoint requires access token | 401 |
| Invalid JWT signature | Correct `scope` but bad signature | 401, do not trust claims |
| Wrong audience | Token `aud=billing-api` calls `orders-api` | 401 or appropriate authentication rejection |
| Wrong token type | ID token sent to API | Reject |
| Expired token | `exp` is past due | 401 |
| Missing scope | Has `orders:create`, calls GET needing `orders:read` | 403 |
| Similar scope | Has `orders:read:any` but `orders:read` is required | 403 |
| Wrong scope casing | Has `Orders:Read` | 403 |
| Different scope order | `orders:create orders:read` | Not rejected solely due to order if the permission set matches |
| Sufficient scope but wrong owner | User A queries user B's order | 403/404, return no data |
| Sufficient scope but wrong tenant | Tenant A token queries tenant B | Reject |
| Requested but not granted | Client asks for `orders:cancel`, AS grants only `orders:read` | API disallows cancel |
| Inactive opaque token | Introspection `active: false` | 401/reject |
| AS/PDP failure | Unable to verify mandatory permissions | Fail closed |
| Revoked scope | JWT token still valid but current permission revoked | Follow chosen early-blocking policy |

### 14.2. Spring MockMvc Testing (Illustrative)

Example if the application uses Spring Security Test:

```java
@Test
void readRequiresExactScope() throws Exception {
    mockMvc.perform(get("/api/orders/100")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:create"))))
        .andExpect(status().isForbidden());
}

@Test
void similarScopeMustNotMatch() throws Exception {
    mockMvc.perform(get("/api/orders/100")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read:any"))))
        .andExpect(status().isForbidden());
}
```

These tests only verify the **authorization layer** when injecting a mocked authentication into Spring Security; the `jwt()` test helper **does not prove** that production JWT signatures are verified. Integration tests with test-signed JWTs / opaque introspection and a real `JwtDecoder` are needed to verify issuer, audience, timestamps, profile, and scope mapping.

Beyond the HTTP status, verify that **services/repositories do not execute forbidden operations**. A controller might return 403 after having already invoked a service that caused a side effect; that is still an authorization bug.

### 14.3. Testing Issuance at the Authorization Server

Test the AS side too, not just the API:

1. Client registered only for read scope requests refund scope → do not grant refund permission.
2. User lacks authority to grant a scope → AS rejects or narrows per contract.
3. Token response reflects granted scope per OAuth rules.
4. Refresh request asks for a scope outside the granted set → do not expand permissions.
5. Client Credentials has no user → token and policy do not assume user permissions.
6. Token intended for audience A → API B rejects it.
7. When permission is revoked → new tokens do not carry the old scope; still-valid access tokens are handled per published policy.

## 15. Comprehensive Practice Exercises

### Exercise A — Distinguishing Requested vs. Granted Permissions

Client requests:

```text
orders:read orders:create orders:cancel
```

AS grants only:

```text
orders:read orders:create
```

Determine the outcomes when the client calls `GET /orders/100`, `POST /orders`, and `POST /orders/100/cancel`; also specify the owner/tenant conditions for each operation.

**Guidance:** GET and POST can only pass their respective scope checks; policy must still be evaluated. Canceling the order is disallowed due to missing `orders:cancel` even though the client originally requested it.

### Exercise B — Valid JWT Signature but Wrong Audience

Token has:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1800000900
}
```

The client sends the token to `billing-api`. Why must `billing-api` reject it despite the same issuer and a valid scope? Identify which token needs to be issued to read invoices and which token fields should not be used as a substitute for audience.

**Guidance:** Audience is an independent condition from scope. An access token for billing with appropriate billing permissions is needed; do not forward an orders-intended token to another API.

### Exercise C — Scope and BOLA

User A has `orders:read`. They change `/orders/100` to `/orders/200` to access B's order. Design the policy and data query so the API does not return B's order. Also simulate a request that changes the tenant ID in the query and explain why that parameter must not be trusted.

**Guidance:** Verify subject/tenant from a trusted context and check owner/tenant against the data store; scope is only a necessary condition. Do not rely on client-sent IDs to make allow decisions.

### Exercise D — Permission Revoked While Token Is Still Valid

An administrator removes an employee's `payments:refund` permission at 10:00, while their access token remains valid until 10:20. Business requirement: no refunds may occur after revocation.

Choose among a denylist, dynamic policy check, introspection, or permission versioning; determine the maximum cache latency and write tests for **just before revocation**, **just after revocation**, and **when the permission service fails**.

**Guidance:** Checking only `exp` and scope in the JWT does not meet the immediate-blocking requirement. The chosen design must block the operation when mandatory conditions cannot be verified.

## 16. Production Scope Design Checklist

- [ ] The scope list has **clear names and semantics**; corresponding API/audience and actions are identified.
- [ ] Only the AS has the authority to evaluate and issue granted scopes; clients never self-escalate from requested scopes.
- [ ] Granted permissions comply with client registration, grant, user/client policy, and audience.
- [ ] The resource server reads scopes only from **verified** JWTs or trusted introspection.
- [ ] Issuer, audience, expiration, token type, and required claims/profile are verified **before** allowing based on scope.
- [ ] Scope matching is **exact and case-sensitive**; no substrings or reliance on order.
- [ ] Endpoints deny by default when required policies/scopes are absent; public endpoints are explicitly declared.
- [ ] Ownership, tenant, state, and business rules are checked even when scope is sufficient.
- [ ] OAuth API scopes are distinguished from OIDC `openid`/`profile`/`email` and ID tokens.
- [ ] Each access token is bound to an appropriate audience; scopes are granted under **least privilege**.
- [ ] Policies exist for TTL, refresh, revocation, current permission checks, and cache latency for sensitive operations.
- [ ] Tokens, especially bearer tokens, are protected in transit/storage; never appear in raw form in URLs/logs.
- [ ] Tests cover invalid signature/audience/token type, missing scope, similar scope, BOLA/tenant, and revoked permissions.
- [ ] Logs/audits record reason code, route/action, policy version, and relevant metadata without exposing tokens/credentials.

## 17. Self-Check Questions

**1. If a client requests `payments:refund`, has that scope been granted?** No. The AS must evaluate policy and decide whether to grant it. Requested scope is not granted scope.

**2. Does the `orders:read` scope guarantee reading all orders?** No. The API must still verify permissions on the specific order and tenant boundaries.

**3. Should a JWT with a valid signature and right scope but wrong `aud` be accepted?** No. The token must be intended for the resource server handling the request.

**4. Is `openid profile` permission to call `orders-api`?** No. These are OIDC scopes for authentication/claims and do not grant order business permissions.

**5. How do access tokens and refresh tokens use scopes differently?** An access token represents granted permissions to call APIs; a refresh token is used at the token endpoint to obtain new tokens within allowed limits. Never send a refresh token directly to business APIs.

**6. Why shouldn't `scopeString.contains("orders:read")` be used?** Because it can falsely match `orders:read:any` or another scope. Split into scope tokens and perform exact matching.

**7. If the `scope` field is absent on a token, can the API allow access by default?** No. For endpoints requiring scopes, missing verified permissions must be rejected, unless a clearly defined profile specifies an equivalent permission mechanism.

**8. Are role and scope the same?** No. Role is the principal's role, while scope is the token's permission boundary granted by the AS. They may relate through policy but are not automatically identical.

**9. Does changing a user's role automatically modify the scope of an already issued JWT?** No. An issued JWT contains claims from issuance time; TTL strategies, dynamic permission lookups, or early revocation are needed to enforce changes.

**10. Can scope stop a stolen bearer token?** Scope limits the actions a leaked token can perform, but it does not prove the holder is the original client. Token protection, limited lifetime, and sender-constrained mechanisms where appropriate are needed.

## 18. Standards for Further Study

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** scope concepts, requested vs. granted permissions, how scopes are described in requests/token responses.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** carrying bearer access tokens and `insufficient_scope` responses.
- **RFC 7662 — OAuth 2.0 Token Introspection:** status/metadata responses, including scope for opaque tokens where applicable.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** mechanism for specifying target resource servers and helping constrain token scope.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile and relevant claims.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** modern OAuth security recommendations regarding permissions, tokens, and grants.
- **OpenID Connect Core 1.0:** standard OIDC scopes and the role of the ID token.

**Key takeaway:** scope is **the permission boundary granted by an authorization server to an access token**, not a self-made assertion by the client, nor an unlimited access pass. An API should only allow an action when **the token is valid, has the right audience and type, has sufficient scope, and satisfies policies on the specific resource being acted upon**.
