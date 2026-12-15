# Scope by Read, Write, or Admin Operation

## Learning Objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, access tokens carry authorization information from the Authorization Server to the Resource Server. **Scope** is a way to express granted permission limits in OAuth 2.0. Proper scope design ensures applications receive only the permissions needed to **read**, **write**, or perform **administrative** operations on protected resources.

After this lesson, you will be able to:

- Explain `scope` in OAuth 2.0 and how it is represented in token requests, token responses, JWTs, and introspection results.
- Design read/write/admin scope sets aligned with API boundaries, avoiding overly privileged tokens.
- Distinguish **scope** from role, permission, audience, issuer, and access rights on a specific object/tenant.
- Map scopes to endpoints and business operations; understand why HTTP methods alone do not determine permissions.
- Describe how the Authorization Server issues scopes and how the Resource Server verifies tokens, scopes, and data policies.
- Prevent privilege escalation, abuse of stolen or replayed tokens, and risks from administrative scopes.

## 1. Scope Is the Operation Limit Granted to an Access Token

In OAuth 2.0, `scope` describes **the access boundary an access token is allowed to represent**. A client may *request* certain scopes, but **the Authorization Server (AS) decides** what is granted based on client registration, the user (if any), consent, and policies. The **Resource Server (RS)** must verify that boundary before executing an action.

For example, an Orders API system defines three scopes by convention:

```text
orders:read    -> view orders per user/client policy
orders:write   -> create and update permitted orders
orders:admin   -> controlled order administration operations
```

The strings `orders:read`, `orders:write`, and `orders:admin` are **illustrative system-specific conventions**, not predefined OAuth 2.0 permissions. OAuth does not assume `write` includes `read`, or that `admin` includes everything; **the AS and API must agree on the semantics** of each scope.

An access token with only `orders:read` can invoke read features allowed by the API, but must not implicitly create, delete, or administer orders. More importantly, it **also cannot implicitly read every order**: permissions on individual orders, tenants, owners, or authorization relationships must still be evaluated by the API.

### Where Does Scope Fit in the Trust Model?

| Component | Question Answered | Example | Responsibility |
| --- | --- | --- | --- |
| `iss` (issuer) | Who issued the access token? | `https://identity.example.com` | RS trusts only configured issuers whose origin is verified. |
| `aud` (audience) | Which API was the token issued for? | `api://orders` | RS rejects tokens meant for other APIs. |
| `sub` / `client_id` | Who are the relevant principal and client? | `user-42`, `sales-portal` | Used for identification and contextual permission evaluation. |
| `scope` | Which **operation categories** was the token granted? | `orders:read` | AS restricts at issuance; RS checks at the endpoint. |
| Role/permission | Which roles/permissions is the principal granted under the app model? | `sales-agent` or `approve_order` | Authorization source and API interpret per policy. |
| Object/tenant policy | Is access permitted on this **specific order**? | Read `order-101` of `tenant-a` | RS/PDP or data layer evaluates against the current object. |

**A token with the right scope can still be rejected** for wrong issuer, wrong audience, expiration, wrong token type, or lack of permission on the specific resource.

## 2. Distinguishing Read, Write, and Admin Scopes

A system should start from **actual business actions**, then group them into scopes matching risk levels and client needs.

| Category | Illustrative Scope | Operations Allowed per Contract | Additional Conditions |
| --- | --- | --- | --- |
| **Read** | `orders:read` | View order lists or details. | Check order/tenant/authorized viewers; hide sensitive fields. |
| **Write** | `orders:create` | Create a new order. | Check tenant, input data, and quotas. |
| **Write** | `orders:update` | Edit an order currently eligible for update. | Check owner/assignee, state, and business rules. |
| **Sensitive write** | `orders:delete` | Delete/cancel an order per policy. | May require higher privileges, audit, or explicit confirmation. |
| **Approval** | `orders:approve` | Approve or reject financially significant orders. | Check approval authority, monetary limits, separation of duties. |
| **Admin** | `orders:admin` | Manage configuration/workflows of the Orders module. | Check properly scoped admin role, tenant, and privileged policies. |
| **Identity admin** | `users:roles:manage` | Modify user role assignments. | Identity boundary differs from Orders; requires strict controls and auditing. |

In a simple API, `orders:write` may be defined to cover *create* and *update*. As risk rises, separate `delete`, `approve`, or `admin` into distinct scopes. Splitting scopes does not mean an application should request all of them: clients should request only the permissions serving the task.

**Administrative scopes should not become an unbounded "super permission."** An administrator of tenant A does not necessarily have administrative rights over tenant B or the global identity system. Whenever possible, use resource-bounded scopes and check specific administrative roles/permissions on the Resource Server.

### 2.1. Do Not Infer Scope Solely from HTTP Method

Mapping by HTTP method is a starting point, but insufficient for all business operations:

| Request | Actual Task | Suggested Scope |
| --- | --- | --- |
| `GET /orders/101` | View an order. | `orders:read` |
| `POST /orders` | Create an order. | `orders:create` or `orders:write` per contract. |
| `PATCH /orders/101` | Edit an order. | `orders:update` or `orders:write`. |
| `DELETE /orders/101` | Delete an order. | `orders:delete`; never allow merely due to having `orders:write`. |
| `POST /orders/101/approve` | Approve an order. | `orders:approve` and approval policy. |
| `POST /reports/search` | Query a report, even though it is HTTP POST. | May only need `reports:read`. |
| `GET /admin/export-accounts` | Export sensitive data, even though it is GET. | Separate scope like `accounts:export` with sensitive-data policy. |

Therefore, do not write a blanket rule like "GET = read, all POST/PUT/PATCH/DELETE = write." Route names and HTTP verbs do not fully describe the sensitivity or consequences of a business operation.

### 2.2. Coarse-Grained vs. Fine-Grained Scopes

Two common strategies:

- **Coarse-grained scopes** like `orders:read`, `orders:write`: fewer names, easier client administration, but each scope can cover many endpoints and increase the impact if a token leaks.
- **Action-specific scopes** like `orders:create`, `orders:update`, `orders:cancel`: more precise, but require maintaining a clear scope catalog and policies.

No single naming scheme is mandatory for every system. The goal is that **each scope has clearly documented semantics, an owner, a target resource, and consistent enforcement**. If permissions are granular down to individual records, consider combining scopes with ABAC/ReBAC/ACL instead of creating millions of per-object-ID scopes.

## 3. Scope in the OAuth 2.0 Protocol

Per **RFC 6749 Section 3.3**, scope is a space-delimited list of **scope-tokens**; scope names are defined by the Authorization Server and are **case-sensitive**. OAuth does not automatically interpret colons in `orders:read` or the word `admin` in `orders:admin`.

A client may request:

```text
scope=orders:read orders:update
```

In `application/x-www-form-urlencoded`, spaces and special characters must be encoded properly. Example token request in the **Client Credentials** flow (client authentication shown without a real secret):

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread%20orders%3Aupdate
```

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

Here the client **requested** two scopes but was **granted** only `orders:read`. If AS policy allows issuing a narrower scope, the client must rely on the **actually granted** scope and adjust behavior; if the request cannot be satisfied, the AS may return an error such as `invalid_scope`. Per RFC 6749, when the granted scope differs from the requested scope, the `scope` field in the token response is required; if identical, it may be omitted. **Never infer permissions solely from the scopes the client requested.**

**Note:** this is illustrative OAuth communication over HTTPS; an IAM product may have its own endpoints, resource/audience parameters, and policies. `client_credentials` creates tokens based on the permissions of the **application/service principal**, not the default permissions of an end-user. An Authorization Code flow involving a user and consent yields a granted permission set governed by different policies.

### 3.1. Easily Overlooked Characteristics

| Property | Implementation Consequence |
| --- | --- |
| Scope is a **space-separated set of tokens** in OAuth `scope`. | `orders:read orders:update` is two scopes, not one compound name. |
| Scope names are case-sensitive. | `orders:read` and `Orders:Read` can be two distinct scopes. |
| OAuth defines no scope hierarchy. | `orders:admin` does **not implicitly** equal `orders:read + orders:write`. |
| Client request does not equal AS issuance. | Client must handle `invalid_scope`, missing scopes, or restricted scope sets. |
| Scope takes effect per **resource and API contract**. | Having the same name `read` in two APIs does not mean the same permission or cross-token usability. |
| Scope order should carry no business meaning. | Do not compare raw strings verbatim to conclude whether a scope set has sufficient permission. |

To check `orders:read`, split the scope field per OAuth rules and match the **full scope name**. Avoid substring checks like `scope.contains("read")`, because `orders:read-all`, `reports:read`, or an invalid string could all produce false positives.

## 4. Where Does Scope Live in JWT and Opaque Access Tokens?

### 4.1. JWT Access Tokens

A signed JWT access token per contract might contain an illustrative payload:

```json
{
  "iss": "https://identity.example.com/realms/retail",
  "sub": "user-42",
  "client_id": "sales-portal",
  "aud": "api://orders",
  "scope": "orders:read orders:update",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000900
}
```

This is an **illustrative payload**, not a complete JWT; in the JWT access token profile **RFC 9068**, the `scope` claim is represented per profile along with specific claim/header requirements (e.g., distinguishing token kind with `typ = "at+jwt"`). Other providers may use `scp`, `roles`, or custom mappings. The Resource Server must rely on the **issuer–API contract**, not guesswork.

Anyone can Base64url-decode the three-part `header.payload.signature` JWT string to read the payload. **Merely seeing `scope` does not prove permission was granted.** The API must verify the signature/MAC using keys bound to a trusted issuer and check `iss`, `aud`, expiration, token type, and scope before using it.

### 4.2. Opaque Access Tokens

An opaque token may simply be an uninterpretable string:

```text
Authorization: Bearer eyT9...reference-value...
```

The Resource Server must not assume this is a JWT or parse `scope` from the string itself. Instead, it uses a **trusted introspection endpoint** (RFC 7662) per its contract with the AS. Illustrative response:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-42",
  "aud": "api://orders",
  "scope": "orders:read",
  "exp": 1800000900
}
```

In RFC 7662, `scope` is a field of the introspection response **when applicable**; not every AS returns all claims in every scenario. `active = true` **does not mean** the token has admin permissions or is meant for any arbitrary API. The API needs sufficient evidence of audience, scope, client/subject, status, and required policies; if required data is missing, reject per contract or fix the introspection configuration.

### 4.3. Refresh Tokens and ID Tokens

- **Refresh token** is a credential for the client to obtain a new access token at the AS; it is typically opaque and **must not be used as an access token** when calling a Resource Server. On refresh, the new scope must not expand beyond the previously granted scope under RFC 6749 conditions and AS policy; obtaining new permissions requires the appropriate authorization mechanism.
- **OIDC ID Token** is proof of user authentication intended for the OIDC client, **not an API access token**. OIDC scopes such as `openid`, `profile`, `email` are protocol signals requesting OIDC/claims; `openid` does not mean "allowed to read all data across APIs."
- **Client assertions** such as `private_key_jwt` authenticate an OAuth client at the token endpoint; they do not replace an access token with the Resource Server's appropriate scopes.

## 5. Who Decides the Granted Scope?

The **Authorization Server** holds authority to issue access tokens. Depending on the flow, it must consider:

1. **Client identity** and appropriate client authentication method. Is this client allowed to use the requested grant type?
2. **Registered client permissions**. The client may request only scopes/resources permitted by the system, never self-escalating by adding `admin` to the request.
3. **User/delegation** when present. In the Authorization Code flow, the user may lack sufficient permissions or may not have consented to a scope even if the client requested it.
4. **Target resource/audience**. Scopes must be meaningful for the API receiving the token; resource indicators (RFC 8707) can support requesting a token for a specific resource if implemented by the AS.
5. **Contextual policy**. Environment, tenant, risk level, step-up authentication requirements, account status, or quotas can narrow the permission set.
6. **Token lifetime and protection attributes**. High-privilege tokens may require short TTLs, sender binding, or different revocation mechanisms.

```mermaid
flowchart TD
    A["Client requests scope<br/>+ target resource"] --> B["AS authenticates client<br/>and checks grant"]
    B --> C["Determine user/service context<br/>and baseline permissions"]
    C --> D["Apply resource, consent,<br/>tenant, and risk policies"]
    D --> E{"Are requested scopes<br/>permitted to be granted?"}
    E -- No --> F["Reject or grant a narrower<br/>scope set per policy"]
    E -- Yes --> G["Issue access token with<br/>appropriate scope/audience/lifetime"]
```

In a typical design, permissions granted to an access token are the **intersection of relevant constraints**: what the client may request, subject permissions, resource, and AS policies. However, the specific intersection differs between **delegated user** permissions and **application** permissions; with Client Credentials there is no end-user to intersect with "user permissions."

### 5.1. Examples of Two Client Types

| Client and Flow | Request | Potentially Correct Decision |
| --- | --- | --- |
| `sales-portal` using Authorization Code with a sales rep. | `orders:read orders:update` | If the rep only has view rights, the AS may grant only `orders:read` or re-evaluate authorization per policy; the API still checks the specific order. |
| `report-job` using Client Credentials. | `orders:read orders:admin` | If the job is only registered to read reports, the AS rejects `orders:admin` and grants only scopes per policy. |
| `tenant-admin-console` with an admin user of tenant A. | `orders:admin` | The AS may grant the scope per policy; Orders API must still check **which tenant they are admin of** and the specific operation. |

**MFA or successful login does not automatically create admin permissions.** Stronger authentication helps protect privileged sessions, but the principal must hold **valid administrative authorization**. Similarly, when a service presents the right `client_secret`, that proves only client identity; it does not grant scopes outside registration.

## 6. Resource Server Must Check Multiple Layers

Suppose Orders API protects these endpoints:

```text
GET    /orders/{id}            -> orders:read
PATCH  /orders/{id}            -> orders:update
DELETE /orders/{id}            -> orders:delete
POST   /orders/{id}/approve    -> orders:approve
POST   /admin/orders/settings  -> orders:admin
```

Once a client has an access token, the API must not check only the scope name:

```mermaid
flowchart TD
    A["Request + access token"] --> B{"Valid token?<br/>iss, signature/status,<br/>exp/nbf, token kind"}
    B -- No --> X["401 / Reject"]
    B -- Yes --> C{"Does audience include<br/>target API?"}
    C -- No --> X
    C -- Yes --> D{"Is scope sufficient for<br/>current operation?"}
    D -- No --> Y["403 / Reject"]
    D -- Yes --> E{"Does user/client have permission on<br/>tenant, object, and state?"}
    E -- No --> Y
    E -- Yes --> F["Execute and write audit<br/>per policy"]
```

**Note:** HTTP codes in the diagram are illustrative conventions. Under OAuth Bearer (RFC 6750), missing/malformed tokens typically yield `401 Unauthorized`, while insufficient scope typically yields `403 Forbidden` and may include `WWW-Authenticate` with the `insufficient_scope` error. For sensitive objects, an API may use `404 Not Found` per policy to avoid disclosing existence.

### 6.1. Java API Check Example

The pseudocode below illustrates the necessary conditions, **not a real library API**:

```java
Order updateOrder(String orderId, UpdateOrderCommand command, HttpRequest request) {
    // Middleware has verified JWT or introspected opaque token via a trusted source.
    VerifiedAccessToken token = resourceServer.authenticate(request);

    requireIssuer(token, configuredIssuer);
    requireAudience(token, "api://orders");
    requireAccessTokenKind(token);
    requireScope(token.scopes(), "orders:update"); // exact scope-token check

    Order order = orderRepository.findById(orderId)
        .orElseThrow(NotFoundException::new);

    // Check resource permissions from an authoritative data source.
    requireCanUpdateOrder(
        token.subject(),
        token.clientId(),
        order.tenantId(),
        order.ownerId(),
        order.status()
    );

    validateBusinessTransition(order, command);
    return orderService.applyUpdateWithAuthorization(order, command);
}
```

`resourceServer.authenticate` must **thoroughly verify** JWT signatures/algorithms/claims or invoke trusted introspection for opaque tokens; this snippet does not attempt to reimplement cryptography. Permission checks and data updates must be designed to avoid *time-of-check/time-of-use* bugs, especially when resource state can change concurrently.

**Incorrect** snippet:

```java
// WRONG: both trusts unverified scope and ignores permissions on the specific orderId.
String scope = decodeJwtPayloadWithoutVerification(token).get("scope");
if (scope.contains("write")) {
    return orderRepository.updateAnyOrder(request.orderId(), request.body());
}
```

The bugs here include: (1) reading a claim without verifying the token, (2) matching a substring instead of an exact scope-token, and (3) allowing updates to any order without checking tenant/owner or state.

### 6.2. Spring Security and Scope Mapping

In typical Spring Security Resource Server configurations, JWT scopes or `scope`/`scp` are converted by the framework into **GrantedAuthority** entries shaped `SCOPE_<scope-name>` per the default converter and active configuration. For example:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderView getOrder(String orderId) {
    return orderService.getAuthorizedOrder(orderId);
}
```

The annotation condition is a **method-level scope check**; `getAuthorizedOrder` must still evaluate the caller's permissions on `orderId`. In a real project, verify the converter/mapping for the issuer in use, JWT/opaque introspection configuration, issuer/audience handling, and how method security is enabled. Never assume every provider uses `scope` or constructs authorities by the same convention.

### 6.3. Scope Does Not Replace Object Checks

Suppose there are two orders:

```text
order-101 -> tenant-a, owner=user-42
order-202 -> tenant-b, owner=user-77
```

User `user-42` has a valid access token with `aud=api://orders` and `scope=orders:read`. If they change the URL from `/orders/order-101` to `/orders/order-202`, Orders API must **deny access to order-202** unless permitted by policy. This is **Broken Object Level Authorization (BOLA/IDOR)**; a token carrying a read scope is not a license to read every record.

Checks on **tenant**, **owner**, group permissions, order state, and ABAC/ReBAC conditions should rely on server-side authoritative data. Client-supplied `tenantId` or `ownerId` in query/body parameters must never be used to self-grant permissions.

## 7. Designing Controlled Administrative Scopes

Administrative scopes typically allow high-impact operations: changing policies, configuration, exporting data, managing accounts, or changing roles. Due to high risk, **functional administration** should be clearly separated from **system-wide administration**.

| Scenario | Appropriate Design | What to Avoid |
| --- | --- | --- |
| Administering tenant A's Orders module. | `orders:admin` + tenant admin role/claim + tenant A check. | Accepting `orders:admin` to edit any tenant. |
| Deleting/canceling financial transactions. | Separate `orders:delete` or `orders:cancel` scope, plus approval policy. | Folding all sensitive operations into `orders:write`. |
| Changing user roles in IAM. | Scope like `users:roles:manage` at IAM API, checking identity admin authority. | Giving an Orders API token account-management permissions. |
| Broad data export. | Separate export scope, dataset limits, and auditing; may require step-up authentication. | Treating `read` as unrestricted permission to export all customer data. |

Controls to consider:

1. **Issue only when needed** (just-in-time or short sessions if supported by the AS); avoid keeping admin-scoped tokens in jobs or browsers for long periods.
2. **Separate identities and credentials** for administrative workloads from routine read workloads; restrict where tokens are used.
3. **Step-up authentication and approval** for high-risk operations, depending on policy; having an admin scope does not prove specific approval conditions were met.
4. **Audit logging** of which user/app performed what, on which resource, and when; never log raw tokens or client secrets.
5. **Fast permission revocation** when an account loses its admin role; consider short-lived tokens, dynamic permission lookups/introspection, denylists, or session controls.
6. **Audience constraints** so an admin token for API A cannot be used at API B.

A scope like `admin` should not default to **global** effect. When multiple APIs share one issuer, accepting colliding role/scope names without verifying audience and resource context can lead to **privilege confusion**.

## 8. Scope vs. Role, Permission, and RBAC/ABAC/ReBAC

Scope is usually **a permission boundary placed in an access token for a client to use with an API**, while roles and permissions express the system's **authorization structure**:

| Mechanism | Example | Interpretation Scope |
| --- | --- | --- |
| **Scope** | `orders:update` | Token is permitted to request Orders API update operations per policy. |
| **Role (RBAC)** | `sales-manager` | The user's role in the organization or tenant. |
| **Permission** | `APPROVE_ORDER` | Specific business permission, granted via role or policy. |
| **ABAC** | Edit only orders whose `tenantId` is in assigned set and state is `DRAFT`. | Decision based on subject, resource, and environment attributes. |
| **ReBAC** | Edit order only when owner or member of the assigned handling group. | Decision based on subject–object relationships. |

For example, an employee has the `sales-manager` role, yet the active token carries only `orders:read`. The API **must not bypass scope** to allow updates just because of the manager role. Conversely, a token with `orders:update` is also **insufficient** if the user has no relationship permitting edits to that order.

A useful decision model:

```text
allow(request) =
    validAccessToken
    AND trustedIssuer
    AND expectedAudience
    AND requiredScopePresent
    AND principalHasBusinessPermission
    AND resourceBelongsToAllowedTenant
    AND currentResourceStateAllowsAction
```

These conditions can be evaluated across middleware, method authorization, a policy engine, and the data layer, yet **no single condition replaces the others**. If business permissions change rapidly, a sufficiently fresh state-checking policy is needed rather than trusting roles embedded in an old JWT.

## 9. Audience and Resource Indicators: Issuing Scopes for the Right API

Scope cannot be understood in isolation from **the API receiving the token**. Suppose an organization has:

```text
Orders API:  aud=api://orders;  scopes=orders:read, orders:update
Billing API: aud=api://billing; scopes=billing:read, billing:approve
IAM API:     aud=api://identity; scopes=users:roles:manage
```

An access token with `scope=billing:approve` but `aud=api://orders` **must not be accepted by Billing API** simply because the scope name contains `billing`. Audience answers "which API was the token issued **for**," while scope answers "which **operations** can be performed there." Both must be valid simultaneously.

If the AS supports **Resource Indicators** (RFC 8707), the client can specify the target resource in the request:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.com%2Forders
```

`resource` is a client **request**, not permission for the client to pick any arbitrary audience. The AS verifies whether the client is permitted to access that resource and scope, then issues a token with an audience per contract (possibly mapping `resource` to `api://orders`). The RS must verify the actual audience published in the token/introspection.

### 9.1. Intermediary Services and Downscoping

When Orders API calls Billing API to read an invoice for an order, **do not forward the incoming access token intended only for Orders to Billing**. If policy permits, the service can use a token-issuance method for Billing or **Token Exchange** (RFC 8693) to receive a new token with a narrow audience and scope while preserving the right authorization context:

```mermaid
sequenceDiagram
    autonumber
    participant P as Portal
    participant O as Orders API
    participant AS as Authorization Server
    participant B as Billing API
    P->>O: Token A (aud=orders, orders:read)
    O->>O: Verify token A, order permissions
    O->>AS: Request token for Billing per policy
    AS->>AS: Authenticate caller + exchange/resource permissions
    AS-->>O: Token B (aud=billing, billing:read)
    O->>B: Token B + valid request
    B->>B: Verify issuer, audience, scope, object
    B-->>O: Permitted Billing data
```

**Token Exchange is not automatically supported or allowed by every AS.** The AS must verify actor identity, delegation permissions, and limits on the new token. Moving to a token with higher privileges than the user or service is allowed is a **confused deputy/privilege escalation** vulnerability, even when all token signatures are valid.

## 10. Scope Lifecycle During Re-Issuance, Revocation, and Token Compromise

Scopes can become **stale** when a user changes roles, a client is disabled, or an administrator revokes permissions:

- **Self-contained JWT access token:** the signature may remain valid until `exp` even after underlying permissions are removed, unless the API checks fresh state. Appropriate TTLs, dynamic policies/ACLs, or additional revocation mechanisms are required.
- **Opaque access token:** introspection can reflect updated status/permission limits depending on the AS and the Resource Server's cache TTL. `active=true` must still accompany audience/scope/policy checks.
- **Refresh token:** used to request a new access token; the AS must bind it to the client and authorized scope while checking revocation and current policies. Refreshing is not a way to self-grant extra `admin` privileges.
- **Leaked bearer token:** anyone holding the token can attempt to use it while valid. Restricting audience, scope, and TTL reduces the blast radius, but does not prevent replay on its own.
- **Sender-constrained tokens:** mTLS certificate-bound access tokens (RFC 8705) or DPoP (RFC 9449) can reduce the usability of copied tokens if the AS and RS properly verify proof of key possession.

For sensitive scopes, designing **effective revocation** and **request-time permission checks** is just as important as naming. Rotating a `client_secret` after an incident does not mean all old access tokens have been invalidated.

### 10.1. Unauthorized Scope Escalation Scenario

An attacker holds a valid token with `orders:read`, edits the payload to `orders:read orders:admin`, and re-encodes it. If the token is a JWS JWT, **the signature will no longer be valid**; a properly verifying Resource Server must reject it.

However, if the AS **actually** issues a token containing `orders:admin` to a regular client by mistake, the signature remains valid. This must be blocked at both **the AS scope-issuance policy** and **the RS's granular permission checks**. Cryptography alone does not know whether a person is authorized to administer a tenant.

## 11. Common Scope Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Granting `admin` to every client to avoid `403` errors. | A single leaked token can cause widespread damage. | Grant least privilege per client, task, and resource. |
| Assuming `orders:write` implicitly allows deleting, approving, and changing roles. | High-risk operations are bundled into routine privileges. | Define clear actions; separate scopes for sensitive actions. |
| Checking `scope.contains("read")`. | Similar scope names can be falsely matched. | Parse into exact scope-tokens and match full names. |
| Treating the `ADMIN` role in a JWT as global privilege. | Tenant A's admin can access tenant B. | Scope roles/permissions by resource/tenant and use dynamic policy. |
| Ignoring `aud` when the token has a matching scope. | Tokens meant for another API can be misused. | Verify the Resource Server's own audience. |
| Only decoding JWT and reading scope. | Attackers can fabricate scopes in the payload. | Verify signature/MAC with trusted issuer keys before trusting. |
| Letting clients pick any high scope at the token endpoint. | Privilege escalation from token issuance. | AS enforces registration, grant, user/consent, and resource policies. |
| Using read scope to return every data field. | Leaking PII, sensitive data, or other tenants' records. | Enforce object/field-level authorization and filter responses. |
| Using Client Credentials tokens as user-permission tokens. | High-privilege service executes actions disallowed for the user. | Separate application permissions from delegated user permissions. |
| Rotating client secret and thinking issued tokens are invalidated. | Unexpired JWTs can still be accepted by APIs. | Handle revocation, TTL, token status, and RS policies. |
| Treating `openid` as an API admin scope. | Confuses OIDC authentication with Resource Server authorization. | Separate OIDC scopes/ID Tokens from API access scopes. |

## 12. Practice Scenario

A store operates an Orders API with these scopes:

```text
orders:read     View authorized orders
orders:update   Edit authorized orders in DRAFT state
orders:approve  Approve orders within the user's limit
orders:admin    Configure the Orders module within the administered tenant
```

Employee `u-17` is permitted to read and edit draft orders in tenant A but has no approval rights. Client `sales-portal` requests a token for `aud=api://orders` with `scope=orders:read orders:update orders:approve`. The AS issues a token with only `orders:read orders:update`.

| Request | Decision | Explanation |
| --- | --- | --- |
| `GET /orders/A-101`; order belongs to tenant A and user is allowed to view. | **Allow** if token is valid. | Correct audience, scope, and object policy. |
| `PATCH /orders/A-101`; order is `DRAFT` and user is allowed to edit. | **Allow** if token is valid. | Matches `orders:update` and business rules. |
| `POST /orders/A-101/approve`. | **Deny**. | AS did not grant `orders:approve`; user also lacks approval permission. |
| `GET /orders/B-202`; order belongs to tenant B. | **Deny**. | Has `orders:read` but lacks permission on the object. |
| `DELETE /orders/A-101`; token has `orders:update`. | **Deny** if separate delete permission is required. | `update` does not implicitly include `delete`. |
| `POST /admin/orders/settings`; user is not tenant A admin. | **Deny**. | Lacks `orders:admin` and administrative policy. |
| Using the Orders token to call Billing API with `aud=api://billing`. | **Deny at Billing**. | Access token is not intended for Billing API. |
| Expired token despite having `orders:read`. | **Deny**. | Token is no longer valid. |

**Self-check questions**

1. Why does `scope=orders:read` not automatically allow reading every order in the system?
2. Does `orders:admin` automatically include `orders:update`? Who decides?
3. Why might an HTTP `POST` require only a read scope?
4. Client requests `orders:approve` but the AS grants only `orders:read`. Which scope set should the client trust?
5. Why might a validly signed token with `orders:approve` still be rejected when approving an order?
6. When should `orders:write` be split into `orders:create`, `orders:update`, and `orders:delete`?
7. After an account loses an admin role, why can an old JWT still be accepted and how can risk be reduced?

**Suggested answers:** (1) Scope permits the category of operation, while tenant/owner/object permissions are checked by the API. (2) Not by default; AS/API define semantics and policy. (3) HTTP methods do not fully reflect business semantics, e.g., POST for report search. (4) The actually granted scope in the token/response, not the request. (5) Valid issuer/audience/expiration, token type, approval limits, and resource state are still required. (6) When operations carry different risks and authorized principals. (7) Signature remains valid until `exp`; shorten TTL, enforce dynamic policy checks, and use introspection/revocation when needed.

## 13. Design and Implementation Checklist

- [ ] Clearly define the meaning of each read, write, approve, delete, and admin scope; specify whether scopes subsume one another.
- [ ] Bind scopes to **resource/audience**; avoid overly generic strings like `read`, `write`, or `admin` lacking API context.
- [ ] Register requestable scopes per client; AS checks grant type, user/consent, tenant, and resource policies before issuing.
- [ ] Clients use **granted scopes** and handle missing scope/`invalid_scope`; never self-escalate based on outgoing requests.
- [ ] Resource Server verifies issuer, signature or introspection, audience, expiration, token type, and scope before processing.
- [ ] Match scope-tokens by **full name**, without substrings or inferring permissions from HTTP methods alone.
- [ ] Additionally enforce authorization by tenant, owner, ACL/ABAC/ReBAC, and resource state.
- [ ] Separate sensitive actions like approve, delete, export, and role management from routine write scopes.
- [ ] For administrative tokens, restrict TTL, audience, storage, auditing, revocation, and step-up authentication when needed.
- [ ] Distinguish client credentials permissions from delegated user access; never use ID Tokens/refresh tokens as API access tokens.
- [ ] Test wrong audience, wrong issuer, expired tokens, missing scopes, similar scope names, wrong tenant, and revoked permissions.

## Foundational Documents

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** Section `3.3` (Access Token Scope), token issuance, scope responses, and Client Credentials grant.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** carrying bearer tokens and the `insufficient_scope` error.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` status and scope in introspection responses.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** target resources and requesting tokens for specific APIs.
- **RFC 8693 — OAuth 2.0 Token Exchange:** token exchange and permission constraints per AS policy.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token claims representation and validation at the Resource Server.
- **OpenID Connect Core 1.0:** `openid`, `profile`, `email`, ID Token, and OIDC scope boundaries.
- **RFC 8705 / RFC 9449:** mTLS sender-constrained tokens and DPoP to reduce reuse risk of stolen tokens.

**Key takeaway:** **Scope limits the operation category**, **audience limits which API receives the token**, and **object and tenant permissions** are enforced by the Resource Server. Scopes like `read`, `write`, or `admin` only have meaning under actual contracts and policies; even a properly issued access token never becomes a pass to access all resources. Issue **only the least privilege needed**, separate sensitive operations, and enforce multiple verification layers throughout the token lifecycle.
