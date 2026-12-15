# Relationship between roles and trust boundaries

## Learning objectives

After this lesson, you will be able to:

- Distinguish the **four OAuth 2.0 roles** (Resource Owner, Client, Authorization Server, Resource Server) from **RBAC roles** such as admin, editor, and viewer.
- Explain a **trust boundary** as the border where data, credentials, or identity assertions cross from one zone/entity with a different trust level to another.
- Identify who is authorized to **request access, issue tokens, verify tokens, and enforce resource-level authorization decisions**, rather than placing excessive trust in a single component.
- Design verification steps for **issuer, audience, token type, scope, subject, client identity, tenant, and permissions** at the proper trust boundaries.
- Identify flaws such as **confused deputy, token substitution, trusting frontend-asserted roles, confusing service principals with user principals, cross-tenant access**, and blindly trusting gateway headers.
- Use flow diagrams, responsibility matrices, pseudocode, and negative tests to review OAuth 2.0/OIDC architectures.

## 1. Two distinct meanings of the word "role"

When discussing token security, the word **role** is often applied to two completely different layers.

**First layer: protocol role — a role in the OAuth 2.0 protocol.** RFC 6749 defines participants based on **responsibilities within the authorization flow**:

- **Resource Owner:** entity capable of granting access to a protected resource.
- **Client:** application requesting access to resources; may act on behalf of the resource owner or under its own permissions.
- **Authorization Server (AS):** party verifying grants/clients, processing authorization, and issuing access tokens.
- **Resource Server (RS):** party storing/protecting resources, receiving access tokens, and evaluating access requests.

**Second layer: authorization role — a business permission role, typically in RBAC.** These are roles like:

~~~text
order_viewer
order_manager
payment_approver
tenant_admin
~~~

These names **are not the four standard OAuth roles**; they are application data/policies used to decide what a principal may perform.

| Question | OAuth 2.0 protocol role | Business role (RBAC) |
| --- | --- | --- |
| What is it describing? | Which component participates in a protocol and what duties it holds. | Which business permission set a principal holds. |
| Example | Client, Authorization Server, Resource Server. | `order_viewer`, `tenant_admin`. |
| Where defined? | OAuth 2.0 framework and related profiles. | Organization/application authorization model. |
| Does the role decide order-approval permission? | **Not directly.** | Can contribute, alongside policy and record data. |
| Can roles be replaced with scopes? | No: protocol roles differ from token scopes. | No: OAuth scopes and RBAC roles solve different layers. |

A developer might say "the AS's role is issuing tokens" and "Alice has the admin role". Both statements can be true, yet **you must never deduce that Alice is the Authorization Server or that Alice's access token has rights across every API**.

## 2. What is a trust boundary?

A **trust boundary** is the border between two contexts with **different control, trust roots, or threat models**. Whenever data crosses this boundary, the receiving side must verify assumptions not previously guaranteed.

Example:

~~~text
User-controlled browser
    | [trust boundary A]
    v
Application backend
    | [trust boundary B]
    v
Authorization Server
    | [trust boundary C]
    v
Resource Server / Business API
    | [trust boundary D]
    v
Resource database and policies
~~~

This is a conceptual diagram; in practice, browsers may contact the AS/RS directly, a BFF may hold tokens, a gateway may terminate TLS, and AS/RS may share one product.

A trust boundary **does not necessarily coincide with IP addresses, containers, VPCs, or server rooms**. Even two services running in the same cluster have different trust boundaries if they carry distinct permissions, credentials, and responsibilities.

### Three questions at every boundary

When a value crosses a boundary, ask:

1. **Who created or asserted that value?** User, JavaScript, client, AS, gateway, or business database?
2. **What proof does the recipient need to trust it?** TLS/hostname, signature, introspection, client authentication, sender proof, policy lookup, or session binding?
3. **To what extent is it trusted?** Trusting a token was validly issued differs from trusting the principal may modify every resource.

**A piece of data may be trustworthy for one purpose yet untrustworthy for another.** For instance, the `sub` claim in a verified access token identifies the principal, yet does not by itself prove the principal holds refund permission in the current tenant.

## 3. The four OAuth roles and authority across trust boundaries

| Party | Permitted per its responsibility | Must not be trusted to do |
| --- | --- | --- |
| **Resource Owner** | Grant/revoke authorization within its authority under the system model. | Self-grant scopes exceeding organizational policy or forge AS tokens. |
| **Client** | Request grants/scopes, hold and present tokens per profile, prove client identity when appropriate. | Self-declare roles, `sub`, audience, or expiry and expect the RS to accept them. |
| **Authorization Server** | Verify/bind grants, enforce issuance policies, issue tokens, manage RTs and revocation when supported. | Automatically decide all dynamic per-resource business rules lacking relevant data/policies. |
| **Resource Server** | Verify token issuer/audience/scope/status and authorize requests on specific data. | Trust arbitrary client-sent headers/claims, accept ID tokens/RTs as access tokens, or authorize purely on signature. |

### One role does not require one dedicated server

One product can run an **Authorization Server** and also expose a **Resource Server**. Co-location does not remove the need to separate responsibilities.

Likewise, a single application can be:

- **Client** when calling an external API.
- **Resource Server** when receiving API requests from other apps.
- **Confidential client** when its backend calls the token endpoint.
- **Public client** for its SPA/mobile components unable to keep secrets.

Thus, saying "this service is trusted" is too vague. Specify **in which role the service is trusted, with which credentials, and for which decisions**.

## 4. Mapping boundaries in the Authorization Code + PKCE flow

Consider a dashboard application accessing the Orders API on behalf of a user.

~~~mermaid
sequenceDiagram
    participant U as Browser / Resource Owner
    participant C as Dashboard Client
    participant AS as Authorization Server
    participant RS as Orders Resource Server
    participant P as Policy / Orders DB

    C->>C: Generates state and PKCE verifier/challenge
    C->>U: Redirects to authorization URL
    U->>AS: HTTPS /authorize
    AS->>AS: Authenticates user, checks client/redirect/scope and consent/policy
    AS-->>U: Redirects code + state to registered callback
    U->>C: Code + state
    C->>C: Validates state and session binding
    C->>AS: HTTPS POST /token, code + verifier + client auth if needed
    AS->>AS: Verifies grant, PKCE, client, and authorized scope
    AS-->>C: Access token; RT/ID token when profile permits
    C->>RS: HTTPS Authorization: Bearer AT
    RS->>RS: Checks issuer, signature/active, type, audience, exp, scope
    RS->>P: Queries current user/tenant/order permissions
    P-->>RS: Policy decision and relevant data
    RS-->>C: Permitted data or denial
~~~

Core trust boundaries here:

**Boundary 1 — Browser/Resource Owner → Authorization Server.** The AS never trusts that the client authenticated the user solely because the client passed a username. The AS checks sessions, authentication methods, redirect requests, and applicable policies.

**Boundary 2 — Browser redirect → Client.** The client never treats an authorization code/state from the URL as completed login proof. The client checks **`state`**, ensuring the code belongs to the right transaction, and then exchanges it at the token endpoint.

**Boundary 3 — Client → Authorization Server at the token endpoint.** The AS never issues tokens simply because it received a code, `client_id`, or `grant_type` string. The AS verifies **single-use code**, client binding, redirect URI, **PKCE `code_verifier`**, client authentication, and authorization.

**Boundary 4 — Client → Resource Server.** The RS never trusts roles sent by the frontend. The RS demands a **proper-type access token**, verifies issuer and audience, and checks scope and state.

**Boundary 5 — Resource Server → business data/policies.** A matching scope only opens the door to evaluating the request; the RS must check the user has rights on the **exact order and tenant** at processing time.

A secure flow never skips Boundary 5 simply because earlier boundaries succeeded.

## 5. Trust relationship between Authorization Server and Resource Server

The RS can trust the AS as the **token issuer**, yet that trust must be explicitly configured and bounded.

For **JWT access tokens**, the RS must normally:

1. Accept only configured **trusted issuers**.
2. Verify signatures with keys matching the issuer and profile-permitted algorithms.
3. Never accept arbitrary algorithms or JWKS URLs from tokens as new trust roots.
4. Verify **audience** includes the exact target API.
5. Verify **token type**, mandatory claim structure, `exp`/`nbf`, and profile constraints.
6. Verify specific scopes and current resource policies.

For **opaque access tokens**, the RS normally queries an **introspection endpoint** or trusted verification service per its contract with the AS. The RS must authenticate itself to the endpoint if required, enforce TLS, and validate **`active`**, audience, scope, type, and returned context.

| Situation | What the RS can trust after proper validation | What the RS cannot conclude yet |
| --- | --- | --- |
| Valid JWT signature | Token was signed by the configured issuer and unmodified. | User may edit all records; token was definitely not revoked early. |
| JWT carries `orders:write` scope | Token received the corresponding OAuth scope per issuer contract. | User has write permission in every tenant. |
| Introspection `active=true` | AS considers the token active in its state at lookup time. | Token targets this API if `aud` was not checked; business rights remain unchecked. |
| AT carries `sub=user-42` | Issuer asserts the subject per verified token profile. | `sub` is globally unique across all issuers or maps to a local user with that exact string. |
| Token carries `client_id=dashboard` | Token is tied to a client verified by the issuer per profile. | Dashboard is completely secure or holds admin permissions. |

**Trusting an AS to issue valid tokens does not hand over all business authorization decisions to the token.**

## 6. Scope, permission, RBAC role, and policy: what question does each layer answer?

In an Orders API application:

- **OAuth scopes** might be **`orders:read`**, **`orders:write`**, or **`orders:approve`**.
- **RBAC roles** might be **`order_viewer`**, **`order_manager`**, or **`tenant_admin`**.
- **Permissions** might be **`order:update`**, **`order:approve`**.
- **Policy** might forbid approving an order you created yourself, limit edits to the current tenant, and permit changes only while order status allows.

These layers do not automatically imply one another.

| Layer | Example | Trusted source | Enforcer |
| --- | --- | --- | --- |
| **Token scope** | `orders:approve` | AS issuance/introspection under verified grant. | RS checks scope per endpoint contract. |
| **Principal identity** | `issuer + sub`, or service principal | Verified token and server identity mapping. | RS/identity middleware. |
| **RBAC role** | `order_manager` in `tenant-blue` | Trusted directory/policy store, or valid claim with defined semantics/freshness. | RS/authorization service. |
| **Permission** | `order:approve` | Policy engine / live role-permission mapping. | RS. |
| **Resource relationship** | Order creator cannot self-approve | Orders DB and trusted business rules. | RS/business layer. |
| **Business state** | Closed order forbids updates | Database/transaction state. | RS. |

A decision can be written as:

~~~text
ALLOW_APPROVE(order, request) =
    trusted_access_token
    AND correct_audience("orders-api")
    AND exact_scope("orders:approve")
    AND principal_is_active
    AND permission("order:approve", order.tenantId)
    AND principal_is_not_order_creator
    AND order_status_allows_approval
~~~

Checking only roles inside a JWT while skipping record policies opens **IDOR/BOLA**: callers with valid tokens access resources they have no right to touch.

### Are role claims in JWTs an OAuth standard?

OAuth 2.0 **does not mandate a single role claim with uniform RBAC semantics across all systems**. An issuer may add **`roles`**, **`groups`**, **`permissions`**, or namespaced claims by contract. Field names alone are not proof; you must know:

- Which issuer emitted them, and does the RS trust it?
- Is this token an **RS access token** or a client ID token?
- Does the role describe the **user or client**?
- Which **tenant/resource** does the role scope to?
- How fresh is the role, and how are revocations handled when permissions change?
- How does that role map to permissions inside the RS?

Receiving a JWT containing the string **`admin`** never means every service in the company must treat the principal as an administrator.

## 7. Differences between user roles and client roles

Real systems have at least two easily confused principal types:

1. **End-User principal:** user verified through an authorized delegation flow.
2. **Client/workload principal:** application or service requesting access tokens under its own permissions, e.g., **`client_credentials`**.

Example:

~~~text
User grant:
    issuer = https://identity.example.test
    sub = user-42
    client_id = dashboard-web
    scope = orders:read

Service grant:
    issuer = https://identity.example.test
    sub = reports-worker  // depends on token profile
    client_id = reports-worker
    scope = reports:generate
~~~

Never interpret a service token's **`sub`** as a user the way you read an End-User token. Depending on issuer/profile, `sub` on a `client_credentials` token may denote the client or a service principal.

### Principal confusion flaw

Suppose an API implements:

~~~text
if token.sub is not empty:
    user = findUserById(token.sub)
    allowUserAction(user)
~~~

If a service token's **`sub`** collides with a user ID or the API ignores token profiles, it leads to **identity confusion**.

Safer direction:

~~~text
principal = resolvePrincipal(
    trustedIssuer,
    validatedTokenProfile,
    validatedSubject,
    validatedClientIdentity,
    grantContextWhenAvailable
)

if principal.type == USER:
    applyUserAuthorization(principal, resource)
else if principal.type == SERVICE:
    applyServiceAuthorization(principal, resource)
else:
    deny
~~~

The RS needs an explicit identity model rather than assuming every token represents an end user or every client may act like a logged-in user.

### Client identity is not proof of permissions

**`client_id`** can confirm a token was issued to a specific client per profile, yet client names carry no intrinsic rights. For confidential clients, the AS may authenticate clients via **`client_secret_basic`**, **`private_key_jwt`**, or **`mTLS`** per configuration. Still, **successful authentication does not grant arbitrary scopes**.

A public `client_id` is not a secret either; anyone can learn a public app's ID. The AS must still check grant, PKCE, redirect, and policy.

## 8. Audience is the fence stopping tokens from crossing boundaries

Audience answers: **Which Resource Server was this access token issued for?**

Suppose the AS issues a token intended for Reports API:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": "reports-api",
  "client_id": "dashboard-web",
  "scope": "reports:read",
  "exp": 1730000900
}
~~~

This is an **illustrative JWT payload**, unsigned. If Orders API receives this token, it must reject it when the token's audience **excludes Orders API** per profile—even if the signature is valid and the user holds a manager role.

**Token substitution** occurs when a party presents a credential valid **for another context** to an API that accepts the wrong token type or wrong audience.

Cases:

- Presenting an **OIDC ID token** with client audience to call a data API.
- Presenting a **Reports API access token** to the Payments API.
- Presenting a **refresh token** at a Resource Server instead of the AS token endpoint.
- Presenting a token from **another issuer** where the API only checks for a three-part JWT string.
- Presenting a client credentials token to an endpoint restricted to user delegation.

When forwarding a request from service A to service B, **never forward the original access token if it was not issued for service B**. Acquire a new token with the target audience or use an AS-supported token exchange/delegation mechanism bounded by policy.

### Narrow scope with wrong audience remains dangerous

A token with scope **`orders:read`** must not automatically be accepted by any API exposing an endpoint named "orders". The RS must check **`aud`** against configured identifiers rather than guessing from scopes or similar hostnames.

If the AS supports **Resource Indicators for OAuth 2.0 (RFC 8707)**, the client can request an access token for a target resource. The AS enforces policy and the RS still verifies audience; the client sending **`resource`** never automatically entitles it to receive tokens.

## 9. Boundaries as tokens cross API Gateways and microservices

Architectures often span multiple hops:

~~~mermaid
flowchart LR
    B["Browser / Client"] -->|"HTTPS + AT"| G["API Gateway"]
    G -->|"mTLS + authenticated context or AT"| O["Orders Service"]
    O -->|"mTLS / separate token"| P["Payments Service"]
    O -->|"Trusted data access"| DB[("Orders DB")]
    G -.->|"Trusted JWKS / introspection"| AS["Authorization Server"]
    O -.->|"Policy / identity lookup"| Q["Authorization Policy Service"]
~~~

**A gateway is a trust boundary, not a machine that turns every request trustworthy.**

Two common patterns:

**Option A — each Resource Server validates the access token itself.** The gateway handles routing and rate limiting; each service checks issuer, audience, scope, and permissions. Prevent configuration drift across services.

**Option B — the gateway validates tokens and propagates authenticated context over a trusted channel.** Backends then require:

- Accepting requests solely from authenticated/identified gateways; blocking direct bypass traffic if backends rely on the gateway.
- Gateway **strips and overwrites** headers Internet clients could spoof.
- Protecting the gateway → backend channel, typically via TLS/mTLS per threat model.
- Clear contract on gateway-forwarded context: identity, issuer, audience, scope, tenant, and lifetime.
- Backend still enforces live resource permissions rather than authorizing solely from an unsourced role header.

Dangerous header example:

~~~http
GET /orders/123 HTTP/1.1
Host: orders.internal.example.test
X-Authenticated-User: admin
X-User-Roles: super-admin
X-Tenant-Id: tenant-blue
~~~

If a service trusts those headers while reachable directly from the Internet, attackers can **self-assert admin privileges**.

**Never treat `X-Forwarded-Proto`, `X-Authenticated-User`, or `X-User-Roles` as independent proof.** They are trustworthy only when coming from a trusted proxy, sanitized at ingress, and transported over a protected channel with explicit controls.

### Is mTLS enough to skip role checks?

No. **mTLS** authenticates the caller's workload/certificate on a connection. It does not prove the user is authorized to approve Order #123. Service identity and end-user authorization are distinct axes.

Service A may be allowed to connect to Orders Service via mTLS yet only permitted to call statistics endpoints, not approve payments.

## 10. Confused deputy: whose permissions, at which boundary?

A **confused deputy** happens when a privileged component is tricked by a less-privileged party into misusing its authority.

Example:

~~~text
Frontend user may only read reports.
Backend holds a service token with scope payments:refund.
Frontend sends "refund order 123" request to backend.
Backend trusts role in JSON body and uses service token to call Payments API.
~~~

Here, the backend holds refund authority and becomes a **deputy** executing an unauthorized caller's request.

Mitigations:

1. Backend verifies the user/session/token of the incoming request.
2. Verifies the action is allowed on Order #123 per tenant and business policy.
3. Never uses privileged service tokens to "elevate privileges for" arbitrary users.
4. Separates **service authority** from **delegated user authority**.
5. When calling another API, propagates verified delegation context via a trusted protocol/contract, downscoping and bounding audience.
6. Target API still enforces its own checks rather than assuming "the upstream backend already checked".

### On-behalf-of and token exchange

An architecture may require service A to call service B **on behalf of a user** with a distinct audience/token. **OAuth 2.0 Token Exchange (RFC 8693)** defines a token-exchange mechanism under AS-supported profiles.

Points to maintain:

- The client/service requesting exchange must be authorized.
- The AS validates the input token, actor, and permitted delegation context.
- The output token must carry **audience and scope bounded to service B**, never escalating rights.
- The target RS verifies the output token per profile and resource permissions.
- **`actor`**, **`subject`**, or delegation chain fields must follow contract semantics, never fabricated from HTTP headers.

Token exchange **is not automatically safe** if the AS accepts arbitrary self-declared subjects or services and emits high-privilege tokens. It remains a controlled trust boundary.

## 11. Multi-tenant: roles are typically scoped, not global

A user may be a manager in tenant A and a viewer in tenant B:

~~~text
Principal: issuer-1 / user-42

tenant-blue:
    role = order_manager

tenant-green:
    role = order_viewer
~~~

If an access token only carries:

~~~json
{
  "sub": "user-42",
  "roles": ["order_manager"]
}
~~~

the RS **cannot assume** this role applies globally unless the issuer and claim contract explicitly define scope and freshness guarantees.

A proper check must:

- Retrieve the **resource's tenant from trusted server data**, never relying solely on a client-chosen URL/header `tenant_id`.
- Map principals from **`issuer + subject`** or a contracted stable identity key.
- Verify the principal's membership and permissions **in the target tenant**.
- Verify the role/permission remains valid and the account is active, not locked.
- Enforce record relationships (ownership, organization, order status) and separation of duties if required.
- Ensure a service token authorized for tenant A cannot be used in tenant B.

### Why does `issuer + sub` matter?

**`sub`** only has guaranteed semantics within a verified issuer/profile. Two different issuers can assign the same `sub` **`user-42`** to two different individuals.

~~~text
Unsafe key in a multi-issuer system:
    principalKey = sub

Better context-aware key:
    principalKey = (trustedIssuer, validatedSubject)
~~~

If using pairwise subjects in OIDC or account-linking mappings, apply formal identity mapping rules—never merge users simply because emails or display names match.

## 12. RBAC roles can change while an access token remains unexpired

A JWT access token can snapshot roles at issuance time:

~~~text
10:00  AS issues JWT: role=order_manager, exp=10:15.
10:03  Admin revokes the user's role.
10:04  User continues calling the API with the unexpired JWT.
~~~

The signed JWT may still pass **signature and `exp` checks**. If the RS blindly trusts in-token roles without a freshness mechanism, the user keeps stale privileges until expiry.

Strategies by requirement:

| Strategy | Benefit | Trade-off |
| --- | --- | --- |
| **Short-lived AT** | Shrinks stale-role window. | Does not guarantee instant revocation; increases refresh frequency. |
| **Opaque token + introspection** | AS can reflect current state when queried by RS. | Active caching still introduces lag; depends on AS availability. |
| **JWT + live permission lookup** | RS evaluates current roles/permissions per request. | Adds dependency/latency; requires proper caching and fallback. |
| **JWT + denylist/session version** | Can reject revoked tokens/sessions. | Requires syncing state across RS instances. |
| **In-token permissions with explicit freshness policy** | Reduces lookups for certain APIs. | Must accept and document stale-permission latency. |

No single option fits every API. High-sensitivity permissions such as issuing refunds or altering roles normally require stricter **policy freshness and revocation** than low-risk reads.

**A role claim is a snapshot of a verification/issuance context**, not a certificate that live permissions never change.

## 13. ID token, access token, and refresh token across trust boundaries

Three token types are commonly confused because all three may appear in an AS/OP response.

| Token type | Proper recipient / purpose | Usage boundary | Mistake to avoid |
| --- | --- | --- | --- |
| **Access token** | Presented by client to RS with matching audience. | Client → Resource Server. | API accepting wrong audience/scope/type. |
| **Refresh token** | Sent by client to AS token endpoint. | Client → Authorization Server. | Sending RT to Orders API as a bearer access token. |
| **ID token (OIDC)** | Relying Party/client verifying authentication details. | OpenID Provider → Client. | RS accepting ID token as access token just for sharing an issuer. |

A common mistake:

~~~text
Dashboard receives ID token with aud="dashboard-web".
Dashboard calls Orders API with Authorization: Bearer <ID_TOKEN>.
Orders API checks only signature and exp.
~~~

Even with a valid signature, Orders API must reject it because the token **lacks API access-token purpose and audience**. JWT verification libraries must be configured per profile rather than using one generic `isValidJwt()` across every token type.

OIDC **`openid`** and **`profile`** are scopes meaningful within OIDC, never becoming permission to mutate business records.

## 14. Embedding roles in tokens: when useful, when risky?

Some systems place **`roles`** or **`permissions`** inside JWT access tokens to reduce RS directory lookups.

Example under an internal contract:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "tenant_roles": {
    "tenant-blue": ["order_viewer"]
  },
  "iat": 1730000000,
  "exp": 1730000900
}
~~~

**`tenant_roles`** and the structure above are an **illustrative extension**. JWT/OAuth do not define their meaning automatically.

Benefits:

- The RS can make simple decisions without calling a directory on every request.
- Easy to audit which permission claims the AS placed in the token at issuance.
- Helpful in systems with short TTLs and stable permissions.

Risks:

- Roles change while older JWTs stay unexpired.
- A role from one tenant gets applied wrongly to another tenant.
- Tokens grow bloated, carrying excessive personal data or sensitive permission structures.
- Different RSs interpret the same claim inconsistently.
- Clients or gateways try adding/editing claims outside trusted sources.
- A generic **`admin`** role gets treated as system-wide root across every service.

If you adopt role claims, enforce an **explicit contract on issuer/audience/semantics, tenant scoping, TTL, revocation policy, and token-confusion tests**. Sensitive endpoints may still need live checks at the source of truth.

## 15. Protecting boundaries when tokens are stolen or replayed

A **bearer access token** stolen from logs or client memory can be replayed by another party, even though it was legitimately issued via OAuth.

**TLS** protects tokens **in transit** when properly configured, yet does not stop token theft at endpoints after TLS terminates. **JWT signatures** neither hide token contents nor prevent copying the raw token string.

Defense-in-depth layers:

1. **Least-privilege scopes:** grant only minimal scopes needed for the task.
2. **Specific audience:** tokens fail at other RSs when APIs verify `aud` properly.
3. **Appropriate TTL:** validate `exp`/`nbf` with small risk-appropriate leeway.
4. **Secure storage:** keep ATs/RTs out of URLs, logs, analytics, and unnecessary JS storage.
5. **Revocation and state checks:** enforce revoked permissions before `exp` per business SLA.
6. **Sender-constraining where appropriate:** DPoP or mTLS-bound access tokens require matching proof/keys per profile.
7. **Refresh token rotation/sender-constraining:** curb ongoing token minting if an RT is copied.
8. **Per-resource permissions:** unexpired, rightly scoped tokens still cannot bypass live roles/tenants.
9. **Business replay prevention:** use idempotency/nonces where operations must block duplicate transaction execution.

### Do sender-constrained tokens eliminate all risk?

No. DPoP (RFC 9449) or mTLS-bound access tokens (RFC 8705) prevent using a **copied token string alone** when attackers lack the matching key or certificate.

However, if the client/workload holding the key is compromised and an attacker can invoke signing/proof attachment within that valid context, sender-constraining does not replace authorization or malware defense. Neither mechanism **replaces TLS**.

## 16. Pseudocode: authorization decisions after crossing trust boundaries

The pseudocode below illustrates an order-update endpoint. It **does not implement a JWT verifier**, assuming a properly configured library validates the access token and bindings.

~~~text
function updateOrder(request, orderId, proposedChange):
    token = extractAccessTokenFromExpectedTransport(request)

    verified = validateByTrustedProfile(
        token,
        allowedIssuers = configuredIssuers,
        expectedAudience = "orders-api",
        expectedTokenUse = ACCESS_TOKEN,
        algorithmsAndKeys = trustedIssuerConfig,
        requiredSenderProof = profileRequirement
    )

    if verified.invalidOrExpired:
        return HTTP_401

    if not verified.scopes.hasExactValue("orders:write"):
        return HTTP_403

    principal = resolvePrincipal(
        issuer = verified.issuer,
        subject = verified.subject,
        clientId = verified.clientId,
        tokenProfile = verified.profile
    )
    if principal == null or not principal.active:
        return HTTP_403

    order = ordersRepository.find(orderId)
    if order == null:
        return HTTP_404

    trustedTenant = order.tenantId

    if not policyEngine.allows(
        principal = principal,
        client = verified.clientId,
        action = "order:update",
        tenant = trustedTenant,
        resource = order,
        currentState = order.status,
        requestedChange = proposedChange
    ):
        return HTTP_403

    return ordersRepository.updateWithBusinessChecks(order, proposedChange)
~~~

Key takeaways:

- **`verified.scopes`** must come from a verified token or trusted introspection, never from a client-supplied JSON field.
- **`order.tenantId`** must come from trusted server resource data, never an unverified `X-Tenant-Id`.
- **`resolvePrincipal`** must distinguish users from service clients and avoid colliding identical `sub` values across issuers.
- **Roles/permissions** must be evaluated under freshness policies rather than assuming all JWT claims are permanently current.
- **`updateWithBusinessChecks`** must protect business invariants and transaction races; authorization is not just a single controller `if`.
- When the policy store is unavailable, high-risk operations must never default to **allow all**.

A valid token lacking scope/permission typically yields **403 Forbidden**; an invalid token or missing credential typically yields **401 Unauthorized** per the HTTP Bearer profile (RFC 6750), depending on context and disclosure constraints.

## 17. Trust-boundary review across every data path

Before letting any field influence authorization, identify its **origin, transit path, and verification step**.

| Data crossing boundary | Who can create/send it? | Verification at recipient |
| --- | --- | --- |
| **`client_id`** in authorization request | OAuth client, including public clients. | AS looks up client registration; never treats `client_id` as a secret. |
| **`redirect_uri`** | Requesting client. | AS matches registered URIs and flow rules. |
| **authorization code** | Issued by AS, delivered to client via user agent. | Token endpoint verifies single-use code, client, redirect URI, PKCE. |
| **`code_verifier`** | Held by client and sent during exchange. | AS checks against grant-bound `code_challenge`. |
| **access token** | Issued by AS, held by client, presented to RS. | RS checks issuer, signature/introspection, audience, type, `exp`, scope. |
| **refresh token** | Issued by AS to client when permitted. | AS checks client binding, grant, rotation, lifetime, and policy. |
| **ID token** | Issued by OIDC OpenID Provider to client. | Client verifies per OIDC; RS rejects as AT. |
| **role claim** | Issued by AS if defined by profile; clients may also fake roles in separate bodies. | Consume only verified claims with exact semantics/tenant; ignore body-asserted roles. |
| **`X-Authenticated-User`** | Proxy/gateway, or spoofed by client if ingress fails to strip. | Trust only across authenticated proxy/channels that strip/overwrite external headers. |
| **`tenant_id` in URL** | Client. | Cross-check against actual resource tenant and principal permissions. |
| **`order.owner_id`** | Business database. | Fetch via trusted query/transaction; never let clients tamper arbitrarily. |
| **permission cache** | Directory/policy service, local cache. | Define TTL, invalidation, versioning, and revocation SLA. |

### Risk when the same data is verified inconsistently across layers

If a gateway validates JWTs while a backend reads roles from another header, the system can lose a **consistent source of truth**. Explicitly define the contract:

- Who verifies the cryptographic token?
- Who maps the subject to a principal?
- Who holds current permissions/roles?
- Who enforces per-resource permissions?
- Which fields may cross boundaries, and which must be re-verified?

**Security comes not from arbitrary redundant checks, but from every boundary having an unbypassable verification contract and clear ownership.**

## 18. Threat modeling: role-related attack paths

### 18.1 Frontend self-asserting roles

~~~json
{
  "orderId": "order-123",
  "role": "admin",
  "tenant": "tenant-blue",
  "action": "approve"
}
~~~

Clients can edit JSON freely. If the RS relies directly on the body's `role` to approve, any user can escalate privileges with a crafted request.

**Control:** Verify principal from token/session, fetch roles from trusted sources, and check tenant/order server-side.

### 18.2 Confusing OIDC ID tokens with access tokens

The client receives an ID token with audience **`dashboard-web`** and sends it to Orders API. The API checks only the JWT signature.

**Control:** RS validates exact token use/type and its own audience, avoiding a single generic **`isValidJwt()`** function for all token types.

### 18.3 Cross-tenant access

A user is manager in `tenant-blue` yet sends an `orderId` belonging to `tenant-green`. The API checks only `role=order_manager`.

**Control:** Fetch the order's tenant from the DB and verify tenant-scoped permissions and resource relations; never treat roles as global.

### 18.4 Forwarding tokens across services with wrong audiences

Service A receives an access token for **`service-a`** and forwards it verbatim to Service B, which skips audience validation.

**Control:** Service B rejects it; use a new token targeting Service B or valid token exchange/downscoping if delegation is designed.

### 18.5 Spoofing gateway context

An attacker calls the backend directly, injecting `X-Authenticated-User: admin` and arbitrary `X-Tenant-Id`.

**Control:** Block direct bypass paths, authenticate proxies/hops, strip inbound headers, and enforce resource policy.

### 18.6 Client credentials treated as user tokens

A batch worker holds a service principal AT and sends it to a user-only endpoint to approve transactions.

**Control:** Separate token/profile/principal types, constrain grants and service permissions, and never map service `sub` blindly to local users.

### 18.7 Stale roles after privilege revocation

The AS issues a high-privilege JWT; an admin revokes the role, yet the RS trusts the claim until `exp`.

**Control:** Short TTL, live permission lookups, session status, introspection/denylists, or revocation-SLA mechanisms matched to risk.

## 19. Negative testing per boundary

Testing only "valid user reads data" is never enough. Prove that unauthorized requests **are rejected**.

| Test | Context | Expected outcome |
| --- | --- | --- |
| Frontend self-asserted role | Body contains `role=admin` while principal lacks role. | RS denies; ignores client role. |
| Wrong scope | Token has `orders:read`, calls `orders:write` endpoint. | 403 or appropriate error; never elevates scope from role. |
| Wrong audience | Token for `reports-api` sent to Orders API. | RS rejects. |
| Wrong issuer | JWT with same `sub` from non-allowlisted issuer. | RS rejects. |
| ID token substitution | OIDC ID token sent as Bearer AT. | RS rejects wrong type/audience. |
| Refresh token substitution | RT sent to Resource Server. | RS rejects without introspecting as AT unless explicitly allowed by profile. |
| Expired token | Valid JWT signature yet past `exp`. | 401 per profile. |
| Subject collision | Two issuers share `sub=user-42`. | Never merged into one principal without trusted mapping. |
| Service-user confusion | `client_credentials` token used as End-User. | Rejected on user-delegation endpoints. |
| Tenant crossing | Role in `tenant-blue`, order in `tenant-green`. | Denied. |
| Stale role | Role revoked before token `exp`. | Behavior satisfies published freshness/revocation SLA. |
| Header spoofing | Client sends `X-Authenticated-User=admin`. | Gateway strips/overwrites; backend ignores client input. |
| Direct backend bypass | Request bypasses gateway carrying internal headers. | Blocked or independently verified. |
| Confused deputy | Low-privilege frontend calls backend holding privileged service credentials. | Backend verifies user action and scope/permission; denies unauthorized actions. |
| Wrong sender proof | DPoP/mTLS-bound AT used with different key/certificate. | RS rejects per profile. |
| Stale introspection cache | AS revokes token while cache holds active. | Lag verified and bounded within acceptable SLA. |
| Policy service outage | Permission store times out on sensitive transaction. | Fail-safe; never defaults to open access. |
| Token exchange abuse | Client requests token for another API with broader scope than grant. | AS denies or narrows per policy; RS still checks. |
| Resource state changed | Order locked after initial read. | Condition checked inside transaction, never authorized from stale state. |

### Testing boundaries rather than just endpoints

A strong integration suite varies **one trust variable at a time**:

~~~text
Given:
  Valid user access token
  Correct issuer
  Audience orders-api
  Scope orders:write
  Principal holds order_manager role in tenant-blue

Test 1:
  Order resides in tenant-green
  -> DENY

Test 2:
  Order in tenant-blue, yet principal's permission was revoked
  -> DENY per freshness policy

Test 3:
  Same token sent to payments-api
  -> DENY on audience

Test 4:
  Client adds JSON "role": "super-admin"
  -> Does not alter authorization decision

Test 5:
  Gateway trust header spoofed from the Internet
  -> Spoofed context stripped; DENY
~~~

This suite tests the **assurance chain across boundaries**, not merely whether JWT parsing returned success.

## 20. Practice scenario: three services and two principal types

Consider a system with:

~~~text
Authorization Server:
    identity.example.test

OAuth Clients:
    dashboard-web
    reconciliation-worker

Resource Servers:
    orders-api
    payments-api

Tenants:
    tenant-blue
    tenant-green
~~~

**Alice** is `order_manager` in `tenant-blue` and only `viewer` in `tenant-green`. **`reconciliation-worker`** is a service principal permitted to fetch reconciliation reports from Payments API, without permission to approve refunds.

### Scenario A — Valid user delegation

Dashboard receives an AT:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "alice-user",
  "aud": "orders-api",
  "client_id": "dashboard-web",
  "scope": "orders:read orders:write",
  "exp": 1730000900
}
~~~

Alice edits an order in `tenant-blue`.

**Evaluation:** The RS verifies token and scope, maps Alice via `issuer + sub`, and checks role/permissions in `tenant-blue` plus order conditions. Only when every check passes is the edit applied.

### Scenario B — Same token, `tenant-green` order

Alice submits an `orderId` belonging to `tenant-green`, where Alice holds only `viewer`.

**Evaluation:** Scope `orders:write` grants no rights in `tenant-green`. The RS must deny because policy forbids Alice from editing orders in that tenant.

### Scenario C — Worker uses service authority

`reconciliation-worker` obtains a `client_credentials` token with audience `payments-api` and scope `reports:reconcile`. The worker tries calling `refunds:approve`.

**Evaluation:** The RS verifies token profile/service principal, scope, and service permissions. Never infer from the worker's Payments API access that it can approve refunds.

### Scenario D — Backend calls Payments API on behalf of Alice

Dashboard asks the backend to create a refund. The backend holds a high-privilege confidential service credential.

**Evaluation:** The backend must verify Alice is authorized to request a refund for that specific transaction. If service delegation is needed, the AS/token exchange must properly bound actor/subject/scope/audience. Never use service credentials to bypass user policies.

### Scenario E — Role changes between two requests

An admin revokes Alice's `order_manager` permission after the first request while the JWT remains unexpired.

**Evaluation:** The RS must enforce its **authorization freshness** policy, such as live permission lookup or state checks. Never claim a token signature automatically reflects updated roles.

## 21. Role and trust-boundary architecture checklist

Before deploying OAuth 2.0/OIDC across a multi-service system:

1. **Define roles:** Clearly separated OAuth protocol roles from user/client RBAC roles?
2. **Enumerate boundaries:** Mapped every browser/client/AS/RS/gateway/policy-store hop and identified each hop's trust roots?
3. **Client registration:** Does the AS verify client type, grants, redirect URIs, PKCE, client authentication, and allowed scopes/resources?
4. **Authorization flow:** Does the client verify `state`, and does the AS enforce single-use codes and `code_verifier`/redirect binding?
5. **Issuer:** Does the RS trust only configured issuers and keys/endpoints, rejecting arbitrary `jwks_uri`/`kid` values?
6. **Audience:** Does each RS verify the access token truly targets itself, rejecting tokens meant for other APIs?
7. **Token type:** Does the RS distinguish access tokens, ID tokens, and refresh tokens per profile?
8. **Scope:** Does the AS apply least privilege, and does the RS match endpoint scopes exactly rather than turning `role=admin` into unlimited scopes?
9. **Principal type:** Does the system distinguish user principals, client/workload principals, and delegation actors?
10. **Identity key:** Using `issuer + subject` or verified identity mappings to avoid account collisions?
11. **Tenant:** Are roles/permissions scoped to specific tenants, resource owners, and data policies?
12. **Dynamic permissions:** Are mechanisms in place for live permission policies and role/token revocation SLAs?
13. **Gateway:** Do proxies strip/overwrite spoofed headers, backends block direct bypasses, and internal channels enforce trust contracts?
14. **Downstream delegation:** Do services avoid forwarding wrong-audience tokens, gating token exchange strictly by policy?
15. **Credential theft:** Are ATs/RTs protected via TLS, storage, and logs, with sender-constraining/revocation where appropriate?
16. **Policy failure:** Never failing open when KMS, AS introspection, or permission stores fail?
17. **Transaction checks:** Are business rules and role constraints checked within appropriate transaction boundaries?
18. **Negative tests:** Covered wrong issuer/audience/type, service-user confusion, header spoofing, IDOR/BOLA, and stale roles?
19. **Observability:** Auditing authorization decisions with minimal metadata without logging bearer/refresh tokens?
20. **Responsibility review:** Does every "who may do what" rule have clear ownership in the AS, RS, or policy engine?

## Conclusion

**Roles and trust boundaries are complementary lenses when designing token security.** The four OAuth 2.0 roles define **who participates and holds which duties** in the authorization flow; RBAC roles describe a **principal's business permission sets**. Trust boundaries define **which proofs must be verified whenever identities, credentials, and requests cross from one side to another**.

The Authorization Server holds authority to issue tokens within permitted grants and policies, yet **the Resource Server must never treat a signed token as blanket permission for every record**. The RS must check issuer, audience, token type, timestamps, scope, subject/client identity, tenant, and live permissions. Whenever gateways, service-to-service delegation, or multi-tenancy are present, each new boundary requires authenticating its data source and bounding privileges accordingly.

The core of a resilient trust model is: **no party may assert privileges for itself without verified proof and policy enforcement at the receiving boundary**. Clearly dividing duties among AS, client, RS, and resource policies curbs token substitution, confused deputy, cross-tenant access, and the impact of stolen or replayed tokens.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Section 1.1: Roles](https://www.rfc-editor.org/rfc/rfc6749#section-1.1)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)
