# Resource owner

An order management application allows users to sign in with OpenID Connect (OIDC) and then view orders via an API. When implementing OAuth 2.0, a developer might say: "The signed-in user is the **resource owner**, so their access token can read every order." The first part **may be true in a specific context**; the second part is **false**.

In OAuth 2.0, the **resource owner** is *an entity capable of granting access to a protected resource*. When that entity is a person, the standard typically refers to them as the *end user*. The resource owner can authorize an **OAuth client** to request access; the **Authorization Server (AS)** evaluates and issues tokens; and the **Resource Server (RS)** protects the data and verifies both the token and actual permissions.

There are three points to keep separate:

- **Who has the authority to grant access?** The resource owner or a principal authorized by the organization under the permission model.
- **What does the token allow and where can it be sent?** The Authorization Server determines the scope, audience, and grant constraints.
- **Is an operation permitted on a specific record?** The Resource Server checks policy, tenant, ownership, and business rules at request time.

This lesson belongs to the **OAuth2 roles** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It clarifies the resource owner's place in the trust model and token lifecycle, connecting JWT, opaque tokens, access tokens, refresh tokens, claims, scope, audience, authentication, authorization, OIDC, revocation, and protection against theft/replay.

## 1. Learning objectives

After this lesson, you will be able to:

1. Correctly define **resource owner** according to OAuth 2.0 and explain when it is an end user, an organization, or an authorized principal.
2. Distinguish the resource owner from the **OAuth client**, **Authorization Server**, and **Resource Server**, and identify each party's role in a request.
3. Distinguish **authentication**, **authorization**, **consent**, and **access permissions on a specific resource**.
4. Describe Authorization Code + PKCE/OIDC from the resource owner's perspective without confusing an ID token with an access token.
5. Explain the relationship between `sub`, `scope`, `aud`, `client_id`, tenant, and record owner.
6. Analyze the **client credentials** case without a direct end user, along with the limits of delegation/token exchange.
7. Design and test how the RS enforces the resource owner's permissions without causing IDOR/BOLA, tenant mix-ups, or token substitution.
8. State measures to reduce risk when an access/refresh token or login session is stolen.

## 2. Resource owner as defined by OAuth 2.0

According to **RFC 6749**, a resource owner is an **entity capable of granting access to a protected resource**. When that entity is a person, it is referred to as an **end user**.

In practice, an entity capable of granting access can appear in several forms:

| Context | Who can be the resource owner / authorized principal? | Key consideration |
|---|---|---|
| Personal photo storage account | The user who owns the photo collection | They can consent to a client reading photos within permitted boundaries. |
| Enterprise management SaaS | The enterprise/organization and administrators **authorized** on behalf of the organization | The person clicking consent is not necessarily the legal owner of all data. |
| Healthcare/financial systems | The data subject, representative, or party with authority under applicable business rules and laws | OAuth does not by itself resolve all legal, representation, and data-usage scope requirements. |
| Internal service using service identity | The organization managing resources and policy for the application/service | There does not necessarily need to be an end user present for each token request. |
| Shared document repository | Document owner, group, or workspace with a sharing model | Read/edit permissions may be granted to someone who does not own the record. |

**OAuth does not define who legally owns assets or data in every system.** It defines protocol roles and how a client obtains access from the AS under policy. The organization and application must determine **who actually has the authority to grant permissions**.

### 2.1. The resource owner is not by default the currently signed-in user

An administrator might sign in to approve access to organization-owned data. The signed-in user is **the person performing the authorization action**, but the data may belong to the organization. A user might read a shared document without being the **owner** of that document.

Similarly, if `user-742` signs in to tenant Beta, that does not mean they can access every resource in Beta or in another tenant. **A valid login session is not a certificate of ownership for every record.**

### 2.2. Does the resource owner always appear in an access token?

No. An access token may represent a principal using `sub`, however:

- `sub` is the **subject of the token per the contract with the issuer**, not a standard claim named "resource_owner".
- For a grant representing an end user, `sub` typically refers to the associated user.
- For **client credentials**, `sub` may represent the application/service, depending on the token profile, with no direct end user.
- Record ownership typically resides in the **database or authorization policy** and cannot be inferred from `sub` alone.

The Resource Server must understand the **token type, issuer, and grant/principal model** before interpreting any claim.

## 3. The four OAuth 2.0 roles and trust boundaries

OAuth 2.0 defines four primary roles:

| Role | Question it answers | Example |
|---|---|---|
| **Resource Owner (RO)** | Who has the authority to grant access to the protected resource? | User `user-742` or an organization via an authorized admin. |
| **Client** | Which application wants to access the resource, on behalf of a principal or under its own permissions? | `shop-web`, `analytics-worker`. |
| **Authorization Server (AS)** | Who authenticates, evaluates grants, and issues access tokens? | `https://login.example.com`. |
| **Resource Server (RS)** | Who stores/protects the resource and verifies access tokens? | `orders-api`. |

These roles **may reside within the same product or organization**, but their **security responsibilities** must remain separate. For instance, sharing infrastructure between the AS and RS does not mean the RS can skip access token verification.

### 3.1. Conceptual example

~~~text
Resource owner / user: user-742
OAuth client:           shop-web
Authorization Server:   https://login.example.com
Resource Server:        orders-api
Protected resource:     GET /orders/42
~~~

The `shop-web` application **does not become the resource owner** merely because it displays data. It may be granted permission to request an access token and use that token to call an API according to scope and audience. Nor does an access token **mean the API automatically grants permission on every order**.

### 3.2. Relationship diagram

~~~mermaid
flowchart LR
    RO[Resource Owner / User or authorized principal]
    C[OAuth Client]
    AS[Authorization Server]
    RS[Resource Server]
    D[(Protected Resource)]

    RO -->|Authorizes per protocol and policy| AS
    C -->|Requests authorization / token| AS
    AS -->|Access token issued to client| C
    C -->|Calls API with access token| RS
    RS -->|Verifies token and resource permissions| D
    RS -. Does not implicitly trust client .-> C
~~~

This diagram illustrates the logical flow; in the Authorization Code flow, the resource owner interacts with the AS via the browser, and the client typically receives an **authorization code** before exchanging it for an access token. The diagram should not be interpreted as the AS sending raw access tokens directly to the browser in every flow.

## 4. Resource owner, authenticated user, client, and database record owner

These terms sound similar but can differ completely:

| Concept | Example | Key distinction |
|---|---|---|
| **OAuth Resource Owner** | Person/organization with authority to let an app access data | Role in the OAuth delegation model. |
| **Authenticated user** | `user-742` just signed in at the OP | Authenticated identity; not sufficient permission for every resource. |
| **OAuth client** | `shop-web` | Application requesting tokens; identified by `client_id`. |
| **Token subject** | `sub=user-742` | Token subject per issuer/profile; does not automatically mean legal/data owner. |
| **Database record owner** | `order.owner_user_id=user-742` | Business attribute of a record, representing only one authorization model. |
| **Tenant owner/admin** | `tenant-admin-12` | Authorized administrator of an organization, with specific scope and conditions. |
| **Delegated actor** | `support-agent-8` assisting under delegation | May act on behalf of a principal under controlled policy; does not become owner. |

For example, an order contains:

~~~json
{
  "id": "order-42",
  "tenant_id": "tenant-beta",
  "created_by": "user-742",
  "assigned_to": "support-agent-8",
  "data_owner_org": "tenant-beta"
}
~~~

Who can read or delete this order? **You cannot answer using a single field.** Depending on policy, the creator may read it, the support agent may view but not delete it, an organization admin may approve it, and the data belongs to the organization. The Resource Server must enforce the actual policy rather than treating `created_by` or `sub` as the entirety of authorization.

## 5. A typical flow: Authorization Code + PKCE and OIDC

Suppose `user-742` is permitted to view their own orders in tenant Beta and wants to use `shop-web`. The client uses Authorization Code + PKCE and also requests `openid` when OIDC login is needed.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Resource Owner / End User
    participant B as Browser
    participant C as OAuth/OIDC Client (shop-web)
    participant AS as Authorization Server / OP
    participant API as Orders Resource Server

    U->>B: Chooses to sign in and view orders
    B->>C: GET /login
    C-->>B: Redirects to AS with client_id, state, PKCE
    B->>AS: Authorization request
    AS->>U: Authenticates and prompts consent when required
    U-->>AS: Completes authentication/authorization
    AS-->>B: Redirects with authorization code
    B->>C: Callback code + state
    C->>AS: Exchanges code + code_verifier (+ client authentication if applicable)
    AS-->>C: Access token (+ ID/refresh token if issued)
    C->>C: Verifies ID token per OIDC if received
    C->>API: GET /orders/42 + Bearer access token
    API->>API: Validates token: issuer, audience, expiry, scope
    API->>API: Checks tenant and permission for order-42
    API-->>C: Allows or denies
    C-->>B: Displays result safely
~~~

**Where is the resource owner's role?** The user interacts with the AS to authenticate and perform the access-granting step when required by protocol or policy. In a modern application, the client **should not collect the resource owner's password** to "exchange for a token"; doing so breaks the separation between the client and the authentication system.

### 5.1. Illustrative authorization request

~~~http
GET /authorize?response_type=code&
    client_id=shop-web&
    redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback&
    scope=openid%20orders%3Aread&
    resource=https%3A%2F%2Fapi.example.com%2Forders&
    state=unguessable-state&
    code_challenge=derived-pkce-challenge&
    code_challenge_method=S256
Host: login.example.com
~~~

The request is wrapped onto multiple lines for readability; a real application must construct a valid URL, `state`, and PKCE over HTTPS. The `resource` parameter belongs to **Resource Indicators for OAuth 2.0 (RFC 8707)** when supported by the AS; the AS does not necessarily use the literal `resource` string as `aud`.

### 5.2. The resource owner does not determine the token by modifying the request

The user may consent to `shop-web` reading orders, but if the client adds `payments:refund` or `resource=payments-api` when the client/grant/principal lacks permission, **the AS must not grant that permission**.

At the AS, token issuance conditions may include:

1. The client is registered and the grant is permitted.
2. The requested resource is a valid resource the client is allowed to request.
3. The resource owner/principal has been authenticated or validly represented per the flow.
4. Necessary consent/authorization exists, **without exceeding the principal's permissions**.
5. Granted scopes fall within the limits of the client, resource, grant, and policy.
6. Audience, lifetime, token purpose, and claims are determined by the AS.

The resource owner can deny authorization; the AS must handle that according to the protocol. **Consent does not disable security policy.**

### 5.3. PKCE does not replace consent or permissions

PKCE binds authorization code exchange to the party that initiated the flow and reduces the risk of code interception. It **does not grant permissions** to the user, verify ownership of an order, or make a bearer token replay-proof after issuance.

Similarly, `state` and OIDC `nonce` protect the login flow for distinct purposes; they are neither scopes nor resource-level permissions.

## 6. Authentication, authorization, and consent are not the same

### 6.1. Authentication: who is signing in?

The OP/AS verifies the identity of the resource owner or user using the applicable method: password, passkey, MFA, SSO, or another mechanism. Authentication produces context such as `sub`, `auth_time`, or assurance level.

**Successful login only answers who is authenticated**; it does not prove that the user may view every record or grant every scope to the app.

### 6.2. Authorization: which permissions are allowed?

Authorization concerns whether the client is granted access and subsequently whether a specific request is accepted. There are at least two layers:

- **AS issuance policy:** which permissions are placed into the access token for a client, principal, resource, and grant?
- **RS access policy:** is the principal/client/tenant allowed to perform this operation on this record right now?

These two layers use different data. The AS may know that the user belongs to an organization and consented to a read scope, while only the RS knows whether `order-42` is locked, which tenant it belongs to, and who is currently handling it.

### 6.3. Consent: what did the user agree to let the client do?

**Consent** is approval/agreement within a system-defined context. OAuth authorization may include a consent screen, but **displaying a consent UI on every token issuance is not mandatory**: first-party models, remembered consent, enterprise policy, or machine-to-machine grants may behave differently.

Consent may satisfy one authorization condition, but **never overrides**:

- Client registration and grant restrictions.
- The user's resource/tenant permissions.
- Organizational policies, security conditions, and relevant legal requirements.
- The audience and scopes accepted by the AS.
- Resource-level authorization conditions at the API.

**Do not treat `consent=true` as a claim allowing every API and all data.**

### 6.4. Example where the user consents yet is still denied

Suppose `user-742` consents to `orders:read` for `shop-web`. The token has `scope=orders:read` and `aud=orders-api`. The API still denies `GET /orders/99` because that order belongs to `tenant-anpha`, while the user is only a member of `tenant-beta`. This is **correct** behavior, not a "broken" OAuth flow.

## 7. Scope, audience, and resource owner

**Scope** describes the permission boundary the AS grants to an access token; **audience** describes the intended recipient of the token; and **resource owner** is the entity with authority in the access model.

Example:

~~~text
Resource owner / principal: user-742
OAuth client:                shop-web
Issuer:                      https://login.example.com
Requested scope:             orders:read orders:delete
Granted scope:               orders:read
Access token audience:       orders-api
Target record:               order-42 (tenant-beta)
~~~

There are three separate boundaries:

1. `orders:delete` is not granted if it exceeds policy or authorization.
2. `orders-api` accepts the token, whereas `payments-api` must reject it.
3. `orders:read` does not by default permit reading orders of another tenant.

### 7.1. Requested scope vs. granted scope

~~~text
requestedScopes = {orders:read, orders:delete}
clientAllowed   = {orders:read, orders:create}
grantAuthorized = {orders:read}
policyAllowed   = {orders:read}

possibleGranted = requested ∩ clientAllowed
                  ∩ grantAuthorized ∩ policyAllowed
                = {orders:read}
~~~

Intersection is an **intuitive model**, not the only algorithm used by every AS. Depending on policy, an AS may **reject with `invalid_scope`** rather than silently narrowing scopes. If the actual scope differs from the requested scope, the token response must reflect the granted scope as required by OAuth.

**Do not grant scopes via the union of client and resource owner permissions.** The fact that a client is allowed one scope and the user is entitled to another does not create combined authority to do both.

### 7.2. Audience must target a permitted RS

A token with `scope=orders:read` but `aud=payments-api` **must not** be accepted to read the Orders API. Even if the AS cryptographically signed a valid token, the Resource Server must reject a mismatched audience.

If the client uses `resource` from RFC 8707, that is **the value requested by the client**, whereas the actual `aud` is the result of AS policy evaluation. A client does not unilaterally decide which API can accept a token.

### 7.3. Multi-audience tokens require boundary consideration

If a JWT contains:

~~~json
{
  "aud": ["orders-api", "payments-api"],
  "scope": "orders:read payments:read"
}
~~~

the token can target multiple APIs, increasing the impact if the bearer token leaks in one place. When APIs have distinct trust boundaries, it is usually better to issue **separate per-audience access tokens with minimal scope** rather than treating every resource in the organization as a single shared audience. The AS and each RS must agree on the profile/permissions if multi-audience is genuinely required.

## 8. Access token, ID token, and refresh token from the resource owner's perspective

A single user login/authorization event can produce multiple artifacts/tokens for different purposes:

| Artifact | Who receives/verifies it? | Role | What must not be done |
|---|---|---|---|
| **Authorization code** | Exchanged by the OAuth client at the AS | Intermediate credential in the code flow, bound to client/redirect/PKCE | Sending the code as a bearer token to an API. |
| **Access token** | Resource Server | Granted authority to access an API per audience/scope and lifetime | Using it at another RS or treating it as permission for every record. |
| **Refresh token** | Authorization Server | Requests new access tokens within grant/client/policy limits | Sending the refresh token to an RS or exposing it in logs/browser storage in a BFF. |
| **OIDC ID token** | OIDC Client | Authenticated information about the user per OIDC | Using it as an access token to call an API. |
| **BFF session cookie** | Browser ↔ BFF | Looks up the server-side login session | Passing the session ID as an OAuth access token for an RS. |

### 8.1. Illustrative JWT access token

Example payload of a **JWT access token** (not a usable signed JWT):

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893452400,
  "nbf": 1893452400,
  "exp": 1893453000,
  "jti": "access-942c"
}
~~~

Interpretation:

- `iss` is the AS that issued the token.
- `sub` represents the subject per the token contract; in this example, the user.
- `aud` is the intended Resource Server.
- `client_id` is the OAuth client associated with requesting the token; not the resource owner.
- `scope` is the token-level granted permission.
- `exp`/`nbf` bound temporal validity; `jti` can identify the token.

**No single field proves `user-742` is the owner of every order.** The API must check the database/policy. Signed JWTs (JWS) are normally **not encrypted**; do not place secrets or unnecessary sensitive information inside claims.

### 8.2. Illustrative OIDC ID token

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "shop-web",
  "auth_time": 1893452350,
  "iat": 1893452400,
  "exp": 1893453000
}
~~~

`aud=shop-web` because the ID token is **intended for the OIDC Client**. The `orders-api` Resource Server must not accept this ID token as an access token. The OIDC Client verifies `iss`, `aud`, signature/algorithm, expiry, and flow-specific conditions such as `nonce` when applicable.

**`sub` is a subject identifier**, not a mutable email, display name, or proof of order ownership. Many OIDC Providers use pairwise subject identifiers per client/sector; do not join data across issuers using a bare `sub` string alone. When keying an identity within a trusted source, policy typically evaluates the **`(iss, sub)`** pair.

### 8.3. Illustrative opaque access token

If the AS issues an opaque reference string, the RS cannot decode claims locally. The RS may use **OAuth Token Introspection (RFC 7662)**:

~~~json
{
  "active": true,
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "exp": 1893453000
}
~~~

This response is illustrative; fields beyond `active` depend on the AS and RS contract. **`active=true` is not sufficient** if audience, scope, or permissions do not match. The RS must trust the right introspection endpoint, enforce TLS and RS authentication per policy, and handle caching and revocation.

**The resource owner may be the authorizing principal, yet that does not mean every access token should include their name, email, or full identity claims.** Minimizing claims protects privacy and limits data leakage if a token is copied.

## 9. How the Authorization Server decides the resource owner's permissions

The AS does not only check "has the user logged in?". A token issuance decision may inspect:

| Data source | Example | Question |
|---|---|---|
| Client registration | `shop-web` allows authorization code + PKCE, resource `orders-api` | Is this client allowed to request this resource/grant? |
| Grant/request | `scope=orders:read`, `resource=orders-api` | What is being requested? |
| Authentication context | `sub=user-742`, `auth_time`, assurance | Has the user been authenticated appropriately? |
| Authorization/consent record | Permitted to use `orders:read` for the current client | Does a valid grant exist? |
| Organization/tenant policy | User belongs to Beta, not Anpha | Is there sufficient organizational/resource authority? |
| Resource policy | Orders API accepts read order scope | Is the scope meaningful for this resource? |
| Risk/security state | Account locked, client revoked | Should we deny, step up, or reduce TTL? |
| Token policy | TTL, issuer, profile, audience, signing key | What token type and lifetime should be issued? |

Pseudocode:

~~~text
function approveAccessToken(client, grant, request):
    assert client is registered, active and valid for grant
    assert grant identity/authentication is trustworthy

    resource = resolveRegisteredResource(request.resource)
    if resource not allowed for client or grant:
        reject

    principal = grant.trustedPrincipal
    requested = parseRequestedScopes(request.scope)

    allowed = policy.scopesFor(client, resource, principal, grant)
    if requested exceeds allowed:
        reject or narrow according to protocol and policy

    approved = chooseGrantedScopes(requested, allowed)
    if no valid authorization/consent when required:
        reject or request required interaction

    return issueAccessToken(
        issuer = configuredIssuer,
        subject = principal,
        audience = resource.canonicalAudience,
        scopes = approved,
        expires = policy.maxPermittedExpiry
    )
~~~

This is **pseudocode**; it does not cover every OAuth error code or interaction step. In client credentials, the `principal`/grant is not necessarily an end user, so **service policy** must be applied instead of user consent.

**Do not treat `request.userId` or `request.tenantId` as a verified principal or tenant** simply because the client passed those parameters. Such values must be bound to the trusted grant, authentication session, and policy.

## 10. Resource Server: checking resource permissions, not just scope

The resource owner is often discussed when the AS receives authorization, yet **the RS is where specific records are protected**. For an access token with `scope=orders:read`, the Orders API must verify:

1. The token matches the format/purpose/profile accepted by the API.
2. The issuer is trusted and the signature/key is valid, or introspection succeeds.
3. `aud` contains the Orders API audience; reject ID tokens or tokens for other APIs.
4. `exp`, `nbf`, and required state are still valid.
5. Scopes/permissions are sufficient for the endpoint.
6. The principal/client/tenant has access to the requested order under current policy.

### 10.1. Query example to prevent BOLA/IDOR

**Unsafe:**

~~~sql
SELECT *
FROM orders
WHERE id = :orderId;
~~~

If the controller only checks that "the user is logged in" and the token has `orders:read`, a user can substitute `orderId` to view someone else's order.

**Safer in a tenant + ownership model:**

~~~sql
SELECT o.id, o.total, o.status
FROM orders o
WHERE o.id = :orderId
  AND o.tenant_id = :trustedTenantId
  AND (
      o.owner_user_id = :trustedPrincipalId
      OR EXISTS (
          SELECT 1
          FROM order_acl a
          WHERE a.order_id = o.id
            AND a.principal_id = :trustedPrincipalId
            AND a.permission = 'READ'
      )
  );
~~~

This is an **illustrative policy**, not exhaustive for every authorization model. `trustedPrincipalId` and `trustedTenantId` must come from verified context and membership checks, not directly from untrusted request headers or bodies. Admin/tenant roles, order status, and shared data may require additional policies or RLS.

**Important:** a user who is **not the record owner** may still be allowed to read if they hold valid shared permissions. Do not turn ownership checks into a rigid rule for every application, nor omit resource-level authorization.

### 10.2. Java/Spring Security Resource Server example

This service-level snippet illustrates separating token validation from record-level authorization. It assumes Spring Security has configured a JWT decoder checking issuer, audience, algorithm, expiration, and access token type.

~~~java
import java.util.Arrays;
import org.springframework.security.oauth2.jwt.Jwt;

public final class OrderAccessPolicy {

    private final MembershipRepository memberships;
    private final OrderRepository orders;
    private final OrderAclRepository acl;

    public OrderAccessPolicy(
            MembershipRepository memberships,
            OrderRepository orders,
            OrderAclRepository acl) {
        this.memberships = memberships;
        this.orders = orders;
        this.acl = acl;
    }

    public boolean mayReadOrder(
            Jwt verifiedAccessJwt,
            String targetTenantId,
            String orderId) {

        String subject = verifiedAccessJwt.getSubject();

        // Missing required claims => deny.
        if (subject == null || targetTenantId == null) {
            return false;
        }

        // Scope is only one condition of authorization.
        String scope = verifiedAccessJwt.getClaimAsString("scope");
        if (scope == null ||
                !Arrays.asList(scope.split(" ")).contains("orders:read")) {
            return false;
        }

        if (!memberships.isActiveMember(subject, targetTenantId)) {
            return false;
        }

        return orders.findByIdAndTenantId(orderId, targetTenantId)
                .map(order ->
                    order.ownerUserId().equals(subject) ||
                    acl.mayRead(subject, order.id())
                )
                .orElse(false);
    }
}
~~~

Repository interfaces and the `Order` record are omitted; this code is **illustrative**, not a standalone compilable file. Production code must normalize scopes/authorities per profile, handle null claims, distinguish service principals from end users, optimize queries, and address transaction/race policies, tenant isolation, and auditing.

If you use `@PreAuthorize("hasAuthority('SCOPE_orders:read')")`, that expression checks the mapped scope but **does not automatically check owner, tenant, or record**. Place object-level policies in the service/authorization layer and enforce them consistently across read, update, delete, list, export, download, batch, and async jobs.

## 11. When the resource owner is an organization or authorized principal

In enterprise SaaS, an organization may manage data while only certain employees are permitted to consent to third-party app access. The person operating the consent screen is **not necessarily the owner of each individual record**.

Example:

~~~text
Organization: tenant-beta
Owner/policy authority: tenant-beta
Administrator: admin-12
Analyst: analyst-7
Third-party client: reporting-tool
Protected API: invoices-api
Requested scope: invoices:read
~~~

A policy might allow `admin-12` to approve the `reporting-tool` client to read invoices in tenant Beta, whereas `analyst-7` may use the application but **cannot approve organization-wide access**.

The system must distinguish:

1. **Organizational authority:** the organization controlling data and policy for the tenant.
2. **Delegated administrator:** a person authorized to approve/grant access within a defined scope.
3. **End user:** a person signing in and performing day-to-day work.
4. **OAuth client:** the application approved to access resources under granted permissions.
5. **Resource Server:** the API that must still enforce tenant, role, scope, and record-level permissions upon receiving a request.

### 11.1. User consent does not always substitute for admin consent

An individual user can allow a client to read **personal data within their own permissions**. However, a request such as "read all invoices of the organization" may require **admin consent** or enterprise policy. If a user lacks authority, the AS must not escalate permissions simply because a consent screen has an "Allow" button.

Conversely, admin consent does not mean every end user gains administrative privileges. A client integrated under organization approval may still need subject/grant-scoped access tokens, with the RS enforcing specific permissions.

### 11.2. Tenant boundaries are not audience boundaries

~~~text
Issuer: https://login.example.com
Audience: invoices-api
Tenant: tenant-beta
Subject: analyst-7
Scope: invoices:read
~~~

`aud=invoices-api` only states that the token targets the Billing/Invoices API; it **does not mean the token applies to every tenant**. If the user changes `/tenants/beta` to `/tenants/anpha`, the Resource Server must verify membership and permissions in tenant Anpha or deny the request.

If an issuer serves multiple tenants, two users sharing the same email or `client_id` do not necessarily belong to the same authority. Identity verification must bind issuer, subject, tenant, and the authorization model as designed.

### 11.3. Approving permissions with narrow boundaries

One way to reduce risk:

~~~text
Consent / grant:
  client = reporting-tool
  tenant = tenant-beta
  resource = invoices-api
  scope = invoices:read
  allowed invoice category = monthly_summary
  valid until = policy-defined date
~~~

Scope can describe general permissions, while fine-grained constraints such as invoice category must be known to the AS/RS via **policy or contracted claims**. You do not have to pack every condition into a JWT; for frequently changing permissions, the RS can query current policy.

## 12. Client Credentials: no direct end user

The resource owner is often taught using examples where a user clicks "Allow". However, OAuth 2.0 also includes the **Client Credentials Grant** for a client acting within its own permissions.

For example, `reporting-worker` automatically retrieves aggregated data:

~~~http
POST /token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <illustrative-client-credentials>

grant_type=client_credentials&
scope=reports%3Aread&
resource=https%3A%2F%2Fapi.example.com%2Freports
~~~

The AS authenticates the confidential client, checks grant/resource/scope, and issues a token according to **service policy**.

~~~json
{
  "iss": "https://login.example.com",
  "sub": "reporting-worker",
  "client_id": "reporting-worker",
  "aud": "reports-api",
  "scope": "reports:read",
  "iat": 1893452400,
  "exp": 1893453000
}
~~~

This example uses an illustrative token profile context. In the JWT Profile for OAuth 2.0 Access Tokens, `sub` for client credentials is represented according to profile rules; the system must identify the principal as a **client/service** rather than assuming it is an end user.

**There is no direct end-user resource owner interacting in this client credentials request.** Resources still belong to the organization/authorized entity per the governance model, and the organization has configured an authorization policy for the client. Never pretend that this service just received "user consent" or is allowed to impersonate a user.

### 12.1. Is "the client is the resource owner" accurate?

In some scenarios, a client has authority over resources it controls itself; OAuth 2.0 documentation describes client credentials as being used when a client acts **on its own behalf** or for resources pre-arranged with the AS. However, **never assume every client credentials token represents a specific person or owner**.

For APIs, keep a clear distinction:

~~~text
principal.type = USER
principal.id   = user-742

versus

principal.type = SERVICE
principal.id   = reporting-worker
~~~

A Service Token cannot call an endpoint to "Change password for user-742" just because `sub` happens to match or the client ID runs on an internal network. APIs must enforce service-specific permissions and policies.

### 12.2. Do not use Resource Owner Password Credentials

**Resource Owner Password Credentials (ROPC)** is a legacy grant allowing a client to directly collect the resource owner's username and password. It increases password exposure risk, breaks the separation of client and AS roles, and works poorly with MFA, federation, and passkeys.

**OAuth 2.0 Security Best Current Practice (RFC 9700) specifies not using the ROPC grant.** For modern applications, prefer Authorization Code + PKCE and authentication flows via the AS/OP; for machine-to-machine communication, use client credentials or an appropriate mechanism permitted by the AS.

Do not build a client login screen that collects the resource owner's password and sends it directly to the token endpoint simply because "OAuth has a password grant".

## 13. Delegation, token exchange, and actor differ from resource owner

Multi-microservice architectures may require one service to call another service **on behalf of a user**. This is delegation; it does not turn the intermediary service into the resource owner.

Example:

~~~text
User:           user-742
Frontend:       shop-web
Orders service: orders-api
Billing service: billing-api

Token 1:
  subject = user-742
  audience = orders-api
  scope = orders:read

Orders service needs to call Billing API:
  cannot simply forward Token 1 to billing-api.
~~~

If the AS supports **OAuth 2.0 Token Exchange (RFC 8693)**, the client/service can request a new token targeting the Billing API, with subject/actor/permissions governed by the approved grant and policy.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Shop Client
    participant O as Orders Service
    participant AS as Authorization Server
    participant B as Billing Service

    C->>O: Access token aud=orders-api
    O->>O: Verifies token and user permissions
    O->>AS: Token exchange, requesting billing-api
    AS->>AS: Verifies subject token, actor/client, delegation, and scope
    AS-->>O: Access token aud=billing-api if permitted
    O->>B: Calls with billing-api token
    B->>B: Verifies iss, aud, scope, and resource permissions
    B-->>O: Result or denial
~~~

A delegated token may include the `act` claim per the token exchange profile to describe the actor. **`act` is not synonymous with `sub`, `client_id`, or `azp`**. These fields denote different roles; the RS must verify the delegation/actor chain according to policy.

**Token exchange does not automatically grant broader permissions**: the AS must check the target resource, scope, and permissions of both actor and principal. If insufficient, reject the exchange. Never disable audience validation on Billing to "reuse" an Orders access token.

## 14. When the user withdraws consent or loses permissions

A grant issued yesterday may no longer be valid today. A resource owner or administrator may withdraw permissions; a user may be locked, removed from tenant membership, demoted in role, or have their session revoked.

### 14.1. States to distinguish

| Event | Expected impact | Do not assume |
|---|---|---|
| User **withdraws consent** for client | Prevents or limits new token issuance; may revoke grants/tokens per policy | All issued JWT access tokens vanish immediately at stateless RSs. |
| User **logs out of browser/BFF** | Destroys server-side application session; clears cookies | OP session and every access/refresh token expire instantaneously. |
| AS **revokes refresh token** | Prevents continued use of refresh grant to obtain new access tokens | Old access JWTs at the RS immediately become invalid. |
| RS/AS **revokes access token** | Rejects token per the system's revocation/state mechanism | Introspection caches and local validators have zero latency. |
| User **loses tenant permissions** | Blocks tenant data access under current policy | JWTs with old role/tenant claims update themselves. |
| Admin **disables client** | Stops issuing new grants/tokens and handles existing tokens per policy | Changing client config alone invalidates all existing tokens. |

### 14.2. JWTs, opaque tokens, and changing permissions

- **Self-contained JWT access tokens:** the RS can verify offline. Stale roles/scopes may still be trusted until `exp` unless a denylist, token version, or state check exists.
- **Opaque access tokens:** the RS can introspect to query `active` and current metadata. Revocation detection can be faster depending on the AS, though caching adds latency.
- **Refresh tokens:** typically longer-lived, requiring strict protection, rotation/reuse detection, and grant/client binding per policy.

**Do not treat an unexpired `exp` as proof that current permissions still hold** for high-risk actions. APIs may need to check current membership/permissions at request time.

### 14.3. When the resource owner "removes application access"

Applications should provide a way for users/admins to review and revoke granted client permissions, matching AS/IdP capabilities. The workflow may include:

1. Marking the grant/consent inactive.
2. Blocking new token issuance via that grant.
3. Revoking associated refresh tokens.
4. Revoking/restricting existing access tokens per AS/RS capabilities.
5. Invalidating browser sessions at the BFF when policy requires.
6. Updating authorization caches and audit metadata.

**Do not log raw access/refresh tokens** in audits; record grant/client/issuer identifiers, timestamp, actor, and outcome per privacy policy.

## 15. Security risks related to the Resource Owner

| Mistake / attack pattern | Example | Mitigation |
|---|---|---|
| **Confusing authentication with authorization** | Any logged-in user can view every order | Enforce scope, tenant, and object-level policy at the RS. |
| **BOLA/IDOR** | Changing `/orders/42` to `/orders/99` to view another record | Query scoped by tenant/principal/ACL or equivalent policy. |
| **Client impersonating resource owner** | Client sends `userId=admin` and AS signs `sub=admin` | Subject must come from a trusted grant/authentication. |
| **Consent phishing** | Spoofed client/screen requests broad permissions or deceives user | Register redirect URIs, display clear client/scope info, phishing-resistant login, and risk checks. |
| **Scope escalation** | Client requests `payments:refund` beyond permission | AS checks client/grant/resource/policy; least-privilege scope. |
| **Wrong audience** | Token with `aud=orders-api` used at `payments-api` | RS verifies audience and exact token purpose. |
| **Using ID token as access token** | ID token `aud=shop-web` sent to API | Separate ID token and access token validators. |
| **Confusing service principal with user** | Client credentials token treated as user role | Distinguish grant/principal type and enforce service permissions. |
| **Tenant mix-up** | Tenant A admin exercises privileges in tenant B | Check membership/role for target tenant with dedicated policy. |
| **Stolen/replayed token** | Bearer access token leaks in logs and is replayed | Secure storage/transit, short TTL, DPoP/mTLS when needed, revocation. |
| **Refresh token reuse** | Two parties use a rotated refresh token | Rotation, reuse detection, concurrency handling in client/BFF. |
| **Session fixation/CSRF** | Attacker forces known session or submits cookie-authenticated request | Rotate session ID, CSRF protection, SameSite, and Origin checks. |
| **Unverified claims** | Backend Base64URL-decodes JWT and trusts `sub` directly | Verify signature/issuer/aud/exp and profile before use. |
| **User revoked permissions but stale cache** | ACL/tenant changed, API still allows access | Invalidate caches and perform risk-appropriate state checks. |

### 15.1. Why a bearer token does not prove "the resource owner is present"

If an attacker obtains an unexpired access token belonging to `user-742`, the attacker can send it to the intended Resource Server. The token still carries `sub=user-742`, `aud=orders-api`, and a valid signature. **It does not prove the real user initiated the current request.**

MFA during login does not protect a token stolen afterward. Defense layers include:

- HTTPS and protecting tokens from logs, URLs, analytics, and inappropriate browser storage.
- Short access token TTL, narrow scope/audience, and resource-level authorization.
- Refresh token rotation, client protection, and reuse detection.
- DPoP or mTLS sender-constrained access tokens when required by the threat model; RS must verify proof/binding.
- Reauthentication/step-up before sensitive transactions if session assurance is insufficient.
- Revocation/denylist/introspection and risk monitoring on compromise.

### 15.2. BFF architecture and session cookies

In a web app using **Backend-for-Frontend**, the backend acts as the OAuth Client, keeping access/refresh tokens in a server-side token store; the browser only holds an `HttpOnly` cookie pointing to the session. This limits JavaScript from copying OAuth tokens, though the session cookie remains a bearer secret that can be stolen.

Apply appropriate `Secure`/`HttpOnly`/`SameSite` flags, session fixation protection, idle/absolute expiry, logout invalidation, and CSRF/XSS defenses. The BFF must validate the session before calling APIs; the RS still verifies the access token and record permissions.

### 15.3. Resource owner privacy and data

Tokens or audit logs may contain subject, tenant, scopes, and sensitive information. Issue only claims needed by the audience; avoid placing emails, phone numbers, broad permission lists, or personal business data in JWTs unnecessarily.

Never store raw Authorization headers, ID tokens, or refresh tokens in exceptions or traces. Even an expired access token can expose data; redact at the source.

## 16. Decision matrix for practical scenarios

Assume `orders-api` only accepts access tokens issued by `https://login.example.com`, with `aud=orders-api`, and the read endpoint requires `orders:read`.

| Scenario | Outcome | Why |
|---|---|---|
| `user-742` signs in and views their own order in tenant Beta, valid scope/aud | May allow after full checks | Authentication, token validation, and object-level policy must all pass. |
| `user-742` signs in and tries to view `user-999`'s unshared order | Deny | Login/scope does not grant ownership of other records. |
| User has shared read access to a colleague's order via valid ACL | May allow per ACL/policy | Non-owners can still hold delegated permissions. |
| Admin of tenant Anpha views an order in Beta without membership | Deny | Permissions in tenant Anpha do not apply to Beta. |
| `shop-web` requests `payments:refund` though resource owner only has read order permission | AS denies excess permission | Client request/consent cannot override policy. |
| ID token with `aud=shop-web` sent as bearer to `orders-api` | RS denies | ID token is for the OIDC Client, wrong purpose/audience. |
| Validly signed JWT access token with `aud=payments-api` | RS denies | Audience mismatch. |
| Leaked access token with unchanged `sub=user-742` | Replay risk while bearer remains valid | Token does not prove the current sender is the user. |
| Client credentials token of `reporting-worker` calls user-only endpoint | Deny if service lacks permission | Do not turn a service principal into an end user. |
| Client credentials token with valid resource and service permission | May allow | End-user interaction is not required. |
| User revokes consent while old JWT remains unexpired | Depends on revocation/state design; not auto-invalidated | Requires TTL, RS state check, or denylist per policy. |
| Opaque token introspects `active=true` but lacks scope | RS denies | Active does not equate to endpoint authorization. |
| Access token has `orders:read` but subject was removed from tenant | RS denies under current policy | Do not treat stale role/tenant claims as permanent rights. |
| Request lacks required `sub` or principal type | Fail closed per token profile/policy | Never guess identity or owner from client-supplied headers. |

## 17. Practice exercises

### Exercise 1 — Identify the four roles

System:

~~~text
User:           user-742
Application:    shop-web
Token issuer:   login.example.com
Data API:       orders-api
Order:          order-42
~~~

Answer:

1. **Who is the resource owner?** If the user has authority to let the client access their data, it is `user-742`; if the data is organization-controlled, evaluate the organization's authority and authorized delegates.
2. **Who is the OAuth Client?** `shop-web`.
3. **Who is the Authorization Server?** `login.example.com`.
4. **Who is the Resource Server?** `orders-api`.
5. **Why is the read-order scope insufficient?** Because the RS must still check tenant, ACL, ownership, and the state of `order-42`.

### Exercise 2 — Inspecting claims

Given an illustrative token:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "exp": 1893453000
}
~~~

Questions and suggested answers:

- Is `client_id` the resource owner? **No**, it is the OAuth client ID.
- Is `sub` the legal owner of every order? **No**, it is the token subject; ownership requires separate policy/data checks.
- Who does `aud` denote? **The Resource Server permitted to receive the token**.
- Does `scope` prove permission to read orders of another tenant? **No**.
- What if `sub` is modified in the token and the signature becomes invalid? **The RS must reject it**.
- What if the token is a valid JWT that has expired? **The RS rejects it** regardless of subject or owner.

### Exercise 3 — Negative testing for API and AS

Create test cases:

1. Unknown client claims `client_id=shop-web` without a valid grant.
2. Authorization Code callback has wrong `state` or mismatched PKCE verifier.
3. User lacks resource/tenant permission yet clicks "Allow".
4. Token has valid scope but audience of a different API.
5. ID token is used as an access token.
6. Access token has valid audience/scope, but `order.owner_user_id` is someone else with no ACL.
7. Admin user in tenant A attempts an operation in tenant B.
8. Client credentials token is assigned a nonexistent end-user role.
9. Service actor attempts token exchange to another API without authorization.
10. Access token was revoked before JWT expiry; verify per committed state policy.
11. Browser cookie is stolen and replayed; verify session expiry/revocation/CSRF.
12. Old refresh token is reused after rotation.
13. Resource Server accepts `sub` from a request header instead of verified token/context.
14. Token is valid, but user permissions changed after issuance.

For each case, state **which party must block it**: AS, OIDC Client, BFF, or RS. Do not push every check onto a single party.

### Exercise 4 — Designing authorization for organizational documents

A workspace contains document `doc-73` owned by the organization, created by `author-11`, viewed by `analyst-7`, with admin `admin-12`. Client `reporting-tool` requests `docs:read docs:export`.

Determine:

- Who has authority to **approve the client** for the organization?
- Is user consent, admin consent, or enterprise policy needed?
- Is `docs:export` more sensitive than `docs:read`?
- How must the RS enforce tenant, ACL, and export policy?
- When the admin revokes client permissions, how must access/refresh tokens and caches be handled?
- What should logs/audits record without logging tokens or document contents?

**Hint:** The resource owner in this model may be the organization; the admin is the delegated authority; the document creator does not necessarily decide access for the entire workspace.

## 18. Implementation checklist

- [ ] Defined resource owner as the entity **with authority to grant access**, not assuming it is always an end user.
- [ ] Clearly separated all four OAuth roles: Resource Owner, Client, Authorization Server, and Resource Server.
- [ ] Separated login/authentication, consent, token issuance, and resource-level authorization.
- [ ] AS verifies client registration, grant, principal/authority, resource, scope, and policy before issuing tokens.
- [ ] For OIDC, client verifies ID token issuer, audience, expiry, and flow-specific checks; never sends ID tokens to APIs.
- [ ] Access tokens are only accepted at Resource Servers matching issuer, audience, and token purpose/profile.
- [ ] RS checks scope **and** tenant/ownership/ACL/ABAC/RBAC per resource and action.
- [ ] `sub` is interpreted per issuer/profile and principal type; never assumed to be an email or record owner.
- [ ] Client credentials are treated as service grants without assuming end-user presence or consent.
- [ ] Resource Owner Password Credentials is not used in new flows; Authorization Code + PKCE is preferred per BCP.
- [ ] Admin consent/organizational grants have clear authority and tenant boundaries.
- [ ] Token exchange/delegation checks actor, subject, audience, and scope per policy; never forwarded across mismatched audiences.
- [ ] Mechanisms exist to withdraw consent, revoke grants/tokens, narrow scopes, and handle post-issuance permission changes.
- [ ] Access/refresh tokens, session cookies, and authorization codes are protected against logging, browser leaks, replay, and storage compromise.
- [ ] TTL, refresh token rotation/reuse detection, and sender-constrained tokens are applied where risk requires.
- [ ] Negative tests cover IDOR/BOLA, wrong tenant, client impersonation, token substitution, stale claims, and wrong grants.
- [ ] Permissions are never granted solely because a user signed in, a token has a valid signature, or a consent screen was accepted.
- [ ] When trusted permission information is insufficient, the system **fails closed**.

**Remember:** The **resource owner** in OAuth 2.0 is an entity capable of granting access to a protected resource. The Client requests permission; the Authorization Server checks and issues tokens; the Resource Server verifies tokens **and** enforces record-level access policies. The resource owner may be an end user, an organization, or represented through an authorized delegate depending on the model, but **is not automatically synonymous with `sub`, `client_id`, or record owner**. An access token with valid audience and scope still does not guarantee access to every resource, and a stolen bearer token can still be replayed.

### Standard references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** defines the four roles, grants, clients, Resource Owner, and access/refresh tokens.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** sending access tokens and bearer replay risks.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protecting the authorization code flow.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** requested resource/audience in OAuth.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** access JWT claims and Resource Server validation.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, expiry, and claim structure.
- **RFC 7662 — OAuth 2.0 Token Introspection:** state and metadata for opaque access tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens/grants per AS capabilities.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated actor, subject, and audience of exchanged tokens.
- **RFC 8725 — JSON Web Token Best Current Practices:** validating issuer/audience and preventing token confusion.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting authorization flows and deprecating ROPC.
- **OpenID Connect Core 1.0:** ID tokens, `sub`, `aud`, nonce, and user authentication.
- **OWASP API Security Top 10:** Broken Object Level Authorization (BOLA), Broken Function Level Authorization, and API authorization.
