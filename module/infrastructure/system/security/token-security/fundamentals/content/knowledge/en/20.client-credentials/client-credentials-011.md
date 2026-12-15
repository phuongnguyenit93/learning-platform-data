# Do not use client credentials to arbitrarily represent users

A service `reporting-worker` needs to read reports from `orders-api`. It authenticates using the OAuth 2.0 **Client Credentials Grant** and receives an access token with `client_id=reporting-worker`, `scope=reports:read`. A developer later tries using that same token to approve a refund "on behalf of a user":

~~~http
POST /users/user-742/refunds/refund-81/approve HTTP/1.1
Host: orders.example.com
Authorization: Bearer <SERVICE_ACCESS_TOKEN>
X-User-Id: user-742
Content-Type: application/json

{"approvedBy":"user-742"}
~~~

If the Resource Server only validates the token signature and trusts `X-User-Id` or `approvedBy` from the request, `reporting-worker` can **impersonate any user**. There is zero proof that `user-742` recently logged in, consented, or executed the approval. This is the flaw of **conflating service identity with user identity**.

**The Client Credentials Grant authenticates an OAuth client and grants permissions to that client per policy; it does not create a user login session.** A service may be authorized by an organization to perform machine-to-machine work, yet must never pick `sub=user-admin` or `act_as=user-742` and treat it as user authorization.

This lesson belongs to the **Client credentials** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It focuses on identity boundaries when issuing and consuming OAuth 2.0/OIDC tokens, the meaning of `sub`/`client_id`, JWT/opaque tokens, audience/scope/tenant, token exchange/delegation, Resource Server authorization, storage, revocation, and preventing token theft/replay.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why the Client Credentials Grant is **service-to-service authorization**, not proof that an end user authenticated.
2. Distinguish **Resource Owner**, OAuth Client, Authorization Server, Resource Server, **service principal**, **user principal**, and **actor** in delegation.
3. Analyze `client_id`, `sub`, `iss`, `aud`, `scope`, `act`, and custom claims without equating an application with a user.
4. Detect impersonation vulnerabilities via `X-User-Id`, `user_id` in bodies/queries, self-declared `sub` in token requests, and flawed role/tenant mappings.
5. Design service authorization using **scope, audience, tenant, resource, operation**, and object-level policies.
6. Choose the right flow when user permissions are genuinely needed: **Authorization Code + PKCE/OIDC** or AS-approved delegation/token exchange.
7. Implement policies, Java/Spring Security examples, actor auditing, and negative tests against impersonation/BOLA/IDOR.
8. Manage access token security, client secrets/private keys, revocation, and credential-exposure incidents.

## 2. Definition and boundaries of the Client Credentials Grant

Per **RFC 6749 §4.4**, the Client Credentials Grant is for a **confidential client** using its own identity to request an access token. It applies when the client acts **on its own behalf** or accesses resources whose authorization has been **pre-arranged** with the Authorization Server and resource owner/authority.

This **does not mean**:

> A service knowing a client secret can pick any arbitrary user ID to exercise that user's permissions.

### 2.1. Machine-to-machine flow

~~~mermaid
sequenceDiagram
    autonumber
    participant S as Reporting Worker / OAuth Client
    participant AS as Authorization Server
    participant RS as Reports Resource Server
    participant DB as Report Data
    S->>AS: POST /token, grant_type=client_credentials, client auth
    AS->>AS: Check client, grant, resource, scope, service policy
    AS-->>S: Access token aud=reports-api, scope=reports:read
    S->>RS: GET /reports/summary, Bearer access token
    RS->>RS: Verify token and service permission/tenant
    RS->>DB: Query permitted reports
    DB-->>RS: Result
    RS-->>S: Response
~~~

**There is no browser user authentication step**. The Authorization Server authenticates the client and evaluates service policy. The Resource Server protects reports without assuming a human user is driving the worker.

### 2.2. Pre-arranged permissions do not justify impersonation

| Scenario | Assessment | Reason |
|---|---|---|
| `reporting-worker` reads aggregate reports under a service grant | Appropriate when permitted | Service acts under its own identity. |
| `backup-agent` backs up resources under an admin-granted tenant grant | Can be appropriate | Permissions belong to service account, with scope/tenant/auditing. |
| Service sends `user_id=admin` so AS mints a token as admin | **No** | Client self-selects a user with zero authentication/delegation proof. |
| Client credentials token treated by RS as any logged-in user | **No** | Bypasses user context and authorization checks. |
| Service calls a policy-approved "system export" endpoint | Can be appropriate | Audit actor is the service, target resource is explicit. |
| Service uses token exchange with a valid subject token and delegation policy | Can be appropriate **via another flow** | AS verifies subject/actor/grant/scope/audience. |

**Never say Client Credentials "never involves a resource owner"**: in enterprises, an authorized party **pre-configures machine-to-machine permissions**. However, those permissions **never let a service arbitrarily impersonate an end user**.

## 3. OAuth roles and principals: applications differ from users

| Concept | Example | Meaning |
|---|---|---|
| **Resource Owner** | Data-managing organization or authorized user | Entity capable of authorizing access to protected resources. |
| **OAuth Client** | `reporting-worker` | Application requesting and consuming tokens. |
| **Service principal** | `SERVICE:reporting-worker` | Service identity recognized by AS/policies. |
| **End-user principal** | `USER:user-742` | User identity backed by proper authentication/authorization sources. |
| **Authorization Server** | `https://login.example.com` | Authenticates clients/grants and issues tokens. |
| **Resource Server** | `orders-api` | Verifies tokens and enforces data permissions. |
| **Record owner** | `order.owner_user_id=user-742` | Data/business relationship, not an OAuth client identity. |
| **Delegated actor** | `support-service` acting within a delegation chain | Executor acting under an attested delegation policy. |

### 3.1. Why are typed principals needed?

`sub=742` is not enough to tell whether `742` is a user or a service. An unambiguous model:

~~~text
Trusted principal:
  issuer = https://login.example.com
  type   = USER | SERVICE
  id     = user-742 | reporting-worker

Protected record:
  tenant_id  = tenant-beta
  owner_type = USER | ORGANIZATION
  owner_id   = user-742 | tenant-beta

Decision:
  principal type + principal id + tenant + action + resource
~~~

`principal_type`, if used, is a **custom claim/internal contract**, not a mandatory standard OAuth claim. A system may instead separate token profiles, audiences, or use AS-verified client/grant mappings. **Never read principal type from `X-Principal-Type` or caller-sent bodies.**

### 3.2. Who configured a job is not who is executing it

Suppose an admin created a cron job the day before:

~~~text
executing_principal = SERVICE:reporting-worker
configured_by_user  = USER:admin-12
operation           = reports:generate
tenant              = tenant-beta
~~~

Never turn this into `executing_principal=USER:admin-12` or `auth_time=now`. Audits must separate **who configured it**, **which service executed it**, and **which objects were affected**. If business logic requires user-delegated permissions still active at run time, design an explicit delegated grant rather than storing a historical user ID.

## 4. `client_id` and `sub` are not aliases for one another

### 4.1. Service JWT access token

Example JWT access token issued by the AS per system profile:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "reporting-worker",
  "aud": "reports-api",
  "client_id": "reporting-worker",
  "scope": "reports:read",
  "iat": 1893452400,
  "nbf": 1893452400,
  "exp": 1893453000,
  "jti": "service-access-31f6"
}
~~~

This is an **unsigned illustrative payload**, not a usable token. In the JWT Profile for OAuth 2.0 Access Tokens (**RFC 9068**), the `sub` field of an access token issued via Client Credentials is typically recommended to match the client identifier, with profile-specific rules.

- `iss`: AS issuing the token.
- `sub`: subject per token profile, here a **service principal**.
- `client_id`: OAuth client receiving the grant, not an arbitrary user.
- `aud`: Resource Server receiving the token (`reports-api`).
- `scope`: AS-granted permission scope, not automatically covering all tenants/records.
- `iat`/`nbf`/`exp`: time constraints; `jti` can identify the token.

**There is no `user-742` claim**, and it must never be inferred from request headers.

### 4.2. User-associated token via Authorization Code flow

A different access token might be issued after `user-742` logs in and consents:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "client_id": "shop-bff",
  "scope": "orders:read",
  "iat": 1893452400,
  "exp": 1893453000,
  "jti": "user-access-91ac"
}
~~~

Here `sub=user-742` per the user-associated grant/profile, while `client_id=shop-bff` remains the application. **Never call a client ID a user ID**, or vice versa. User tokens still require tenant, scope, and per-order permission checks.

### 4.3. Do not classify principals via string equality

~~~java
// WRONG: insufficient to prove the principal is SERVICE.
boolean isService = jwt.getSubject()
    .equals(jwt.getClaimAsString("client_id"));
~~~

`sub == client_id` may fit one profile yet is insufficient for independent security classification. Require **issuer + token profile + client/grant mapping**, and if designed by your system, an AS-issued trusted `principal_type` claim. A user and a service could share an ID string; key identities with **issuer and principal type**.

### 4.4. Opaque tokens face the same issue

A Resource Server using **OAuth Token Introspection (RFC 7662)** might receive:

~~~json
{
  "active": true,
  "iss": "https://login.example.com",
  "sub": "reporting-worker",
  "client_id": "reporting-worker",
  "aud": "reports-api",
  "scope": "reports:read",
  "exp": 1893453000
}
~~~

Beyond `active`, fields depend on the AS and contract. `active=true` **does not authenticate an end user**; the API must still verify audience, scope, tenant, principal type, and resource policies. JWT vs opaque is merely token format; neither replaces authorization.

### 4.5. `act` differs from `sub` and `client_id`

A token issued by the AS in a **delegation/token exchange** model may include an actor:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "payments-api",
  "scope": "payments:read",
  "act": {
    "sub": "support-service"
  }
}
~~~

This example is an **illustrative payload**, not proof of valid delegation. Per RFC 8693, `act` expresses the party **currently acting**, while `sub` is the subject whose permissions are represented. Clients must never construct their own `act` claim expecting AS/RS trust. **`act` is not automatically present in every token exchange**; policy governs delegation, impersonation, and interpretation.

## 5. HTTP Client Credentials Grant with accurate semantics

A confidential client authenticates at the AS/token endpoint and requests an access token:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <ENCODED_REGISTERED_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&
scope=reports%3Aread&
resource=https%3A%2F%2Fapi.example.com%2Freports
~~~

Line breaks in the body are for readability; real requests must be properly form-encoded over HTTPS. `resource` applies per **RFC 8707** only if supported by the AS; the AS decides audience from policy.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "SERVICE_ACCESS_TOKEN_EXAMPLE",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "reports:read"
}
~~~

Notice there are **no standard `user_id`, `username`, or `act_as` fields letting the client pick a user**. The client secret authenticates only the **client**, not every end user.

### 5.1. What the Authorization Server must check

1. Client is registered as **confidential**, active, and permitted `client_credentials`.
2. Client authentication via registered method: `client_secret_basic`, `private_key_jwt`, mTLS, or supported mechanism.
3. Resource/audience and scopes are permitted specifically for that client/service grant.
4. Tenant/organization bindings if the grant spans multi-tenant boundaries.
5. Issued access token matches issuer, audience, scope, TTL, token profile, and sender constraints when applicable.
6. Disabled/revoked clients or changed policies block further out-of-policy issuance.

**Knowing the client secret does not grant every scope**. Each `client_id` holds only the permissions configured on the AS/RS.

### 5.2. Why is there usually no refresh token?

Per **RFC 6749 §4.4.3**, a refresh token **SHOULD NOT** be issued in the Client Credentials Grant. A confidential client can **re-authenticate to the AS** to obtain a new access token when the old one expires. Never treat access token TTL as a "user login session." Any custom profile/provider issuing refresh tokens requires strict scrutiny, not treating it as the grant's default.

### 5.3. Violation: passing a user ID in the token request

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <VALID_SERVICE_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=reports%3Aread&
user_id=user-admin&
tenant_id=tenant-anpha&
act_as=admin
~~~

`user_id`/`act_as` here are **not standard authentication/delegation proofs** in the Client Credentials Grant. The AS must never use them to mint a `sub=user-admin` token. The AS may reject invalid parameters per policy or safely ignore them; **never promote to a user token** based on request parameters alone.

### 5.4. Contrast with a BFF holding a user grant

A confidential BFF can authenticate at the token endpoint with its client secret **during Authorization Code + PKCE** for a user-involved grant. However, the **user identity** comes from the authorization transaction/AS, not from the client secret.

Never turn a Client Credentials flow into a user flow by passing `user=...` and pretending OAuth authenticated the user.

## 6. Impersonation patterns that must be blocked

| Dangerous pattern | Vulnerability | Right approach |
|---|---|---|
| `grant_type=client_credentials&sub=user-742` | Client picks subject itself. | AS assigns service subject per grant. |
| `X-User-Id: user-742` sent with service token | Self-declared header treated as user proof. | If needed, treat strictly as **target user** after service policy checks. |
| JSON `approvedBy=user-742` | Spoofs approver/audit actor. | Server sets actor from verified principal. |
| Query `impersonate=admin` | Impersonation flag lacking authority. | Dedicated impersonation policy with approvals/step-up/audits. |
| Decode `sub` and look up principal by ID name | User/service string collision causes privilege confusion. | Typed principals scoped by issuer/profile. |
| Service token calls user-only endpoint | Service bypasses user-only authorization. | Reject `SERVICE` principal; require user grant when needed. |
| Service self-signs JWT with `act` | Claim not issued by trusted AS. | Token exchange/delegation per AS policy. |
| Token `aud=reports-api` used at `payments-api` | Wrong audience, token substitution. | RS validates audience; client requests resource-specific token. |
| Freely passing `X-Forwarded-User` between microservices | Identity spoofing via trusted-looking header. | Clear trust boundaries, strip unattested headers, use proper delegation context. |

### 6.1. A user ID in a request can still be target data

~~~http
POST /support/tickets/581/assign HTTP/1.1
Host: support.example.com
Authorization: Bearer <SUPPORT_SERVICE_ACCESS_TOKEN>
Content-Type: application/json

{"assigneeUserId":"user-742"}
~~~

`assigneeUserId` is the **ticket assignee**, not the caller. The Resource Server must verify `support-service` holds `support:tickets:assign` permission for that tenant/ticket and that the assignee is valid. Audit:

~~~text
actor_type  = SERVICE
actor_id    = support-service
action      = ticket.assign
target_user = user-742
target_id   = ticket-581
~~~

**Never** log `actor_id=user-742` simply because the JSON contained that value.

### 6.2. Internal network or mTLS does not mean a user authenticated

Kubernetes namespaces, internal IPs, or mTLS client certificates identify the **calling service**, not an end user. An upstream-sent `X-User-Id` header can only be trusted under an **explicit gateway contract and anti-spoofing guarantees**; even then, you must know which flow authenticated the user and whether the service is permitted to act on their behalf.

**Network trust does not replace user authorization.**

## 7. Resource Server enforces typed principals and object-level policies

Every request reaching the Resource Server must pass independent checks:

1. Access token matches **trusted issuer and token purpose/profile**.
2. JWT signature/algorithm verified with trusted keys, or opaque introspection from a trusted AS.
3. `aud` contains the target API's audience; `exp`/`nbf` and required state remain valid.
4. `scope`/permissions suffice for the operation; **principal type** is verified.
5. Service is authorized for the **specific tenant and resource**, not merely generic "read" access.
6. Sender-constrained tokens verify DPoP/mTLS proofs at the RS when applicable.
7. Never trust a request field `userId` to replace the authenticated principal.

### 7.1. `USER` and `SERVICE` have distinct endpoint policies

| Endpoint | `USER` principal | `SERVICE` principal |
|---|---|---|
| `GET /me/orders` | Token user subject; filter by ownership/ACL. | **Reject** because "me" makes no sense for a service. |
| `GET /orders/{id}` | Check user scope, tenant, ACL. | Only for services granted explicit tenant/resource access, never by default. |
| `POST /orders/{id}/cancel` | Check user permission, state, step-up if needed. | Service needs dedicated **system cancel** permission, never borrowing user roles. |
| `POST /batch/reports/generate` | May require admin user. | `reporting-worker` under service grant/tenant. |
| `POST /users/{id}/reset-password` | Self-service per user flow. | Dedicated admin service only under strict policy/audits. |
| `GET /tenants/{tenant}/exports` | Check user membership/role. | Check independent service-tenant grant. |

### 7.2. Tenant boundaries must not be inferred from audience

~~~text
Issuer:             https://login.example.com
Subject:            reporting-worker
Audience:           reports-api
Scope:              reports:read
Allowed tenant:     tenant-beta
Requested resource: /tenants/tenant-anpha/reports
~~~

**Must be rejected** if the service is disallowed from tenant Anpha, even though the JWT passes signature/audience/scope checks. `aud` identifies the target API, not every organization whose data the API stores.

### 7.3. SQL preventing BOLA/IDOR for service principals

**Unsafe** when querying by order ID alone:

~~~sql
SELECT id, total, tenant_id
FROM orders
WHERE id = :orderId;
~~~

A permission-checking model tying the service to its tenant:

~~~sql
SELECT o.id, o.total, o.tenant_id
FROM orders o
JOIN service_tenant_permissions p
  ON p.tenant_id = o.tenant_id
WHERE o.id = :orderId
  AND o.tenant_id = :trustedTargetTenant
  AND p.service_principal_id = :trustedServicePrincipal
  AND p.permission = 'ORDERS_READ'
  AND p.status = 'ACTIVE';
~~~

This is an illustrative schema. `trustedServicePrincipal` must come from verified token/identity mappings; the requested tenant must be checked against real service permissions. Object ACLs, resource state, and RLS may also be needed. **Service scope does not replace tenant/record authorization**.

### 7.4. When principal type cannot be determined, fail closed

If a token lacks trusted proof of its principal type/grant, the RS **must never guess a user** from headers, emails, or client IDs. Reject with appropriate error codes and safe audit metadata. Keeping legacy systems running by assuming "any valid token implies user permissions" only perpetuates vulnerabilities.

## 8. When acting on behalf of a user is needed: use a flow with proof of authorization

A legitimate requirement might be: a user logs in, clicks "Pay," and Orders Service must call Payments API **using permissions delegated by that user**. This requires **user-associated authorization context**, not just Orders Service's client secret.

### 8.1. User present: Authorization Code + PKCE/OIDC

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User user-742
    participant B as Browser
    participant C as Web BFF / OAuth Client
    participant AS as Authorization Server / OP
    participant RS as Orders API
    U->>B: Choose login
    B->>C: Initiate authorization flow
    C-->>B: Redirect with state and PKCE challenge
    B->>AS: Authorization request
    AS->>U: Authenticate and consent as needed
    U-->>AS: Complete authentication/authorization
    AS-->>B: Redirect with authorization code
    B->>C: Callback code + state
    C->>AS: Exchange code + PKCE + client auth if confidential
    AS-->>C: Access token tied to user grant
    C->>RS: Bearer token aud=orders-api
    RS->>RS: Verify token and user/tenant/record policy
    RS-->>C: Permitted orders
~~~

In the Authorization Code flow, user identity comes from the **verified AS and authorization transaction**. The BFF may simultaneously use its client secret to authenticate the **application** at the token endpoint. However, the client secret **does not establish `sub=user-742`**; that subject comes from the user grant.

An OIDC `id_token` lets the OIDC Client verify user authentication; **it is not a Resource Server access token**. Orders API must receive an access token with the right `iss`, `aud`, `scope`, and purpose.

### 8.2. Service calling another API: Token Exchange

~~~text
User token T1:
  sub=user-742
  aud=orders-api
  scope=orders:read

Orders Service needs to call Payments API:
  Do not forward T1 to payments-api if audience mismatches.
  Do not call client_credentials and inject sub=user-742.
~~~

When supported by the AS, **OAuth 2.0 Token Exchange (RFC 8693)** allows a client/service to present a verified **subject token**, optionally plus an **actor token**, to request a new token for a different audience/scope. The AS must verify subject permissions, actor/client permissions, delegation/impersonation policies, and the target resource.

~~~mermaid
sequenceDiagram
    autonumber
    participant O as Orders Service / Actor
    participant AS as Authorization Server
    participant P as Payments Resource Server
    O->>AS: Token exchange, subject_token + client auth
    AS->>AS: Verify subject, actor, grant, scope, audience
    AS-->>O: Delegated token aud=payments-api if permitted
    O->>P: Access token intended for Payments API
    P->>P: Check iss, aud, scope, actor/subject, and permissions
    P-->>O: Allow or deny
~~~

An illustrative request (requires AS support and client exchange permissions):

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <ORDERS_SERVICE_CLIENT_AUTH>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&
subject_token=VALID_USER_ASSOCIATED_ACCESS_TOKEN&
subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&
resource=https%3A%2F%2Fapi.example.com%2Fpayments&
scope=payments%3Aread
~~~

**There is no guarantee the request will succeed.** The AS must verify the subject token, whether the client is permitted to exchange it, the target resource, and permissions. RFC 8693 can express **delegation or impersonation** per explicit policy, never allowing a client credentials token to arbitrarily impersonate any user.

### 8.3. The `act` claim is not an authorization bypass pass

A delegation token might contain:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "payments-api",
  "scope": "payments:read",
  "act": {
    "sub": "orders-service"
  }
}
~~~

- `sub`: token subject per profile.
- `act`: acting party when the profile uses actor claims.
- `client_id`: OAuth client involved in acquiring the token; not automatically identical to `act`.
- `aud`: API permitted to receive the token.

This is an illustrative structure only; **the AS must genuinely verify delegation/actors**. The Resource Server must validate the full token, token purpose, and policy. An API may forbid delegated service actors on sensitive actions even when `sub` is a user.

### 8.4. Scheduled jobs do not need to fake a user

~~~text
actor_type   = SERVICE
actor_id     = reporting-worker
tenant_id    = tenant-beta
action       = reports:generate
grant_source = organization_service_policy
configured_by_user_id = admin-12 (historical metadata)
~~~

`configured_by_user_id` records who **scheduled the job** and must be authorized at configuration time; it does not prove that person is authenticating when the job runs. If business rules require live user-delegated permissions at execution time, use managed, revocable delegated/offline authorization instead of just storing a user ID.

## 9. The AS must never take `subject` from a client credentials request

### 9.1. Trusted data boundary table

| Attribute | Trusted source | Must NEVER do |
|---|---|---|
| Client identity | Client authentication per registration. | Trust self-declared `client_id` like a password. |
| Grant type | `client_credentials` registered for the client. | Use `act_as` to morph the flow into a user grant. |
| Subject | AS's service principal mapping. | Copy `request.user_id`/`request.sub`. |
| Audience | Resource catalog and client grant policy. | Allow arbitrary `request.aud`. |
| Scope | Allowed scopes and service entitlements. | Grant every scope merely because the secret matched. |
| Tenant | Approved service-to-tenant grant. | Trust unverified tenant headers/parameters. |
| Token TTL | AS token policy. | Trust caller-chosen `expires_in`. |
| Sender binding | Verified DPoP/mTLS proof if supported. | Trust `proof_valid=true` headers. |

### 9.2. Token issuer pseudocode

~~~text
function issueClientCredentialsToken(request, tlsContext):
    require HTTPS POST to configured token endpoint
    require request.grant_type == "client_credentials"

    client = authenticateConfidentialClient(request, tlsContext)
    if client inactive or invalid:
        reject invalid_client

    if !client.allowedGrantTypes.contains("client_credentials"):
        reject unauthorized_client

    targetResource = resolveApprovedResource(request.resource)
    if targetResource not permitted for client:
        reject

    requestedScopes = parseAndValidate(request.scope)
    allowedScopes = policy.allowedScopesForService(client, targetResource)
    if requestedScopes exceed allowedScopes:
        reject invalid_scope or narrow according to policy

    servicePrincipal = trustedServiceMapping(client.id)
    if servicePrincipal missing:
        reject

    tenantEntitlements = policy.allowedTenants(client.id)
    if tenant context violates service grant:
        reject

    return issueAccessToken(
        issuer = configuredIssuer,
        subject = servicePrincipal.id,
        principalType = SERVICE,
        clientId = client.id,
        audience = targetResource.canonicalAudience,
        scopes = approvedScopes,
        ttl = policy.accessTokenLifetime
    )
~~~

This is pseudocode, not a mandatory standard algorithm. The `principalType` claim is a **custom profile option** if used. There must never be a **`request.user_id → user subject`** branch inside the Client Credentials Grant.

### 9.3. User/service ID collisions and namespace confusion

Suppose a user `admin` exists and the AS allows registering a client `client_id=admin`. If a Client Credentials access token carries `sub=admin`, a Resource Server checking only `sub` without principal typing could treat the service as the admin user.

Countermeasures:

1. Separate namespaces or use typed principals `(issuer, type, id)`.
2. Restrict registering `client_id` values colliding with sensitive user identifiers.
3. RS validates token profile/principal type using **trusted proof**, not just `sub == client_id`.
4. Separate user-only and service-only permissions or audiences when required by architecture.
5. Never confuse `scope=orders:read` with a user permitted across all orders.

### 9.4. Forbid self-issued "scope = user admin"

A scope like `orders:admin` has meaning only when clearly defined by the AS/RS. If a service holds this scope under service policy, define explicitly which actions and tenants it covers. Never treat it as proof an admin user logged in or approved the action. Never compute the union of permissions between a service and a client-declared user ID.

## 10. Java/Spring Security: separating USER and SERVICE

### 10.1. Verify the JWT before reading claims

In Spring Security Resource Server, a trustworthy `JwtDecoder` must validate signature, issuer, expiration, and **this specific API's audience**. Core validator example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class JwtValidationConfiguration {
    private static final String ISSUER = "https://login.example.com";
    private static final String AUDIENCE = "orders-api";

    @Bean
    NimbusJwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri("https://login.example.com/oauth2/jwks")
            .build();

        OAuth2TokenValidator<Jwt> audienceValidator = token ->
            token.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token",
                        "Audience is not accepted", null)
                );

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(ISSUER),
                audienceValidator
            )
        );
        return decoder;
    }
}
~~~

This snippet illustrates only **issuer + audience** alongside Spring's default validators; production also requires verifying token purpose/profile, allowed algorithms, sender proof if used, scopes, revocation policy, and resource-level authorization. Never assume configuring `issuer-uri` alone checks your API's audience; test your actual validators.

### 10.2. Enforcing principal-type policy

Suppose the Authorization Server issues a **trusted custom claim** `principal_type` as `USER` or `SERVICE` from a verified token profile/grant; the Resource Server validates the token first:

~~~java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.stereotype.Component;

@Component
public final class PrincipalPolicy {

    public String requireUser(Jwt verifiedJwt) {
        String type = verifiedJwt.getClaimAsString("principal_type");
        String subject = verifiedJwt.getSubject();

        if (!"USER".equals(type) ||
                subject == null || subject.isBlank()) {
            throw new AccessDeniedException("USER_PRINCIPAL_REQUIRED");
        }
        return subject;
    }

    public String requireService(Jwt verifiedJwt) {
        String type = verifiedJwt.getClaimAsString("principal_type");
        String clientId = verifiedJwt.getClaimAsString("client_id");

        if (!"SERVICE".equals(type) ||
                clientId == null || clientId.isBlank()) {
            throw new AccessDeniedException("SERVICE_PRINCIPAL_REQUIRED");
        }
        return clientId;
    }
}
~~~

`principal_type` is not a mandatory standard OAuth claim. **The AS must generate this claim from trusted policy/grant**, never copying `request.principal_type` sent by the client. If the issuer omits this claim, use another trusted mapping/profile; **never default to `USER`**.

### 10.3. User-only endpoint rejecting service tokens

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class MyOrdersController {
    private final PrincipalPolicy principals;
    private final OrderService orders;

    public MyOrdersController(PrincipalPolicy principals,
                              OrderService orders) {
        this.principals = principals;
        this.orders = orders;
    }

    @GetMapping("/me/orders")
    public ResponseEntity<?> myOrders(
            @AuthenticationPrincipal Jwt verifiedJwt) {

        String userId = principals.requireUser(verifiedJwt);
        // Business service must also check scope, tenant and ACL.
        return ResponseEntity.ok(orders.listReadableFor(userId));
    }
}
~~~

`OrderService` is an illustrative interface without an implementation. In production, enforce `scope`/authority, tenant membership, and resource policy; `hasAuthority('SCOPE_orders:read')` alone does not prevent BOLA/IDOR if principal type is confused.

### 10.4. Dedicated endpoint for service operations

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ReportController {
    private final PrincipalPolicy principals;
    private final ServiceGrantPolicy grants;
    private final ReportGenerator reports;

    public ReportController(PrincipalPolicy principals,
            ServiceGrantPolicy grants, ReportGenerator reports) {
        this.principals = principals;
        this.grants = grants;
        this.reports = reports;
    }

    @PostMapping("/tenants/{tenantId}/reports/generate")
    public ResponseEntity<?> generate(
            @AuthenticationPrincipal Jwt verifiedJwt,
            @PathVariable String tenantId) {

        String serviceId = principals.requireService(verifiedJwt);
        grants.requirePermission(
            serviceId, tenantId, "REPORTS_GENERATE", verifiedJwt
        );
        return ResponseEntity.accepted()
            .body(reports.scheduleForTenant(tenantId, serviceId));
    }
}
~~~

`ServiceGrantPolicy` and `ReportGenerator` are illustrative service interfaces omitted here. Core takeaway: **`serviceId` comes from the verified token**, and `tenant` is a target validated against policy. Never take an `actingUser` field from the request as the principal.

### 10.5. Spring Authorization Server: registering a client with client credentials only

~~~java
import java.util.UUID;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClient;

public final class ServiceClientRegistration {

    private ServiceClientRegistration() {}

    public static RegisteredClient reportingWorker(
            String encodedClientSecret) {

        return RegisteredClient.withId(UUID.randomUUID().toString())
            .clientId("reporting-worker")
            .clientSecret(encodedClientSecret)
            .clientAuthenticationMethod(
                ClientAuthenticationMethod.CLIENT_SECRET_BASIC
            )
            .authorizationGrantType(
                AuthorizationGrantType.CLIENT_CREDENTIALS
            )
            .scope("reports:read")
            .build();
    }
}
~~~

`encodedClientSecret` must be prepared by the AS using an appropriate password encoder/secret management scheme, never hardcoding raw secrets. This code illustrates registration only; it omits issuer, keys, token endpoints, resource policies, and persistent repositories. `UUID.randomUUID()` illustrates record IDs; production needs **stable registration IDs**. Registering a scope does not grant the service access to all tenants.

If `principal_type=SERVICE` is needed, the AS must emit it via a **token customizer based on the verified grant/client**, never taking `principal_type` from the client form.

## 11. Controlled impersonation is a separate privilege

In customer support systems, support staff sometimes need to view a user's experience to troubleshoot issues. This is a **potentially legitimate requirement**, yet **must never be implemented using `client_credentials` + `user_id`**.

### 11.1. Explicit approval model

A workflow may require:

1. **Support staff logs in under a real user identity**, with MFA/step-up for sensitive privileges.
2. An active ticket/case, explicit purpose, and justification, scoped by tenant and supported user.
3. Staff permission checks, dual-party approval, or risk-matched policies.
4. Authorization service/AS issues a trusted context/token **binding the actor and effective subject** per flow.
5. Token constrained by **audience, scope, TTL, resource**, and sender binding when needed.
6. Resource Server accepts impersonation only at **permitted endpoints**, denying money transfers/password resets if forbidden by policy.
7. Full auditing of real actor, subject/target, ticket, policy decision, and timestamps.
8. Ability to revoke/end impersonation and activity review processes.

Architectures may choose **delegation** (support acts as an actor within user-granted bounds) over **impersonation** (appearing as acting-as subject). Both demand crisp semantics, not merely renamed claims.

### 11.2. Why not let APIs "self-authorize" from a service token?

If `support-service` holds a valid service token and calls `?impersonate=user-742`, the API knows the call came from `support-service`, yet **does not know which specific support agent approved it**. If that bearer token leaks, an attacker can "impersonate" every user simply by changing the parameter.

Service tokens/credentials prove only one boundary. Impersonation requires an **independent authorization decision** over actor, case, target, operation, scope, and duration, backed by trusted proof.

### 11.3. Never erase the real actor's trail

**Wrong:**

~~~json
{
  "event": "refund_approved",
  "approved_by": "user-742",
  "client_id": "support-service"
}
~~~

if the request was actually performed by a support agent or automation while `user-742` never directly approved it.

**Clearer, when legitimate impersonation occurs:**

~~~json
{
  "event": "refund_approved",
  "executing_principal_type": "USER",
  "executing_principal_id": "support-agent-8",
  "effective_subject": "user-742",
  "authorization_mode": "approved_impersonation",
  "approval_reference": "case-918",
  "tenant_id": "tenant-beta",
  "decision": "allowed"
}
~~~

This is an **illustrative audit schema**, not proof that impersonation was valid; the system must validate the approval reference/grant and token. If automation runs without a human actor present, record `executing_principal_type=SERVICE` instead of fabricating a user.

## 12. Auditing: actor, subject, target, and authorizer are distinct

A secure audit record should answer:

| Question | Suggested field | Trusted source |
|---|---|---|
| Who actually called the API? | `actor_type`, `actor_id` | Verified access token/sender identity, never body. |
| Whose permissions were exercised? | `effective_subject` or `delegation_ref` | Token/grant verified by AS/authorization service. |
| Who/what was the target of the operation? | `target_user_id`, `resource_id` | Validated request checked against policy. |
| Who previously scheduled or approved? | `configured_by`, `approved_by` | Attested grant/approval history. |
| Which operation was permitted? | `action`, `policy_decision` | Authorization engine or service policy. |
| How to investigate the event? | `trace_id`, `error_code` | Trusted correlation ID and sanitized metadata. |

Scheduled job example:

~~~json
{
  "event": "monthly_report_generated",
  "actor_type": "SERVICE",
  "actor_id": "reporting-worker",
  "tenant_id": "tenant-beta",
  "report_id": "report-81",
  "configured_by": "admin-12",
  "authorization_mode": "service_grant",
  "decision": "allowed",
  "trace_id": "b7d9f1225a6e4c7ab30d2189444b5f60"
}
~~~

`configured_by` is purely historical metadata verified at setup time. It **does not prove `admin-12` just logged in** or approved this run. User-linked fields require proper RBAC, retention, and audit justification.

### 12.1. Never log bearer tokens or client secrets

Values **that must never appear verbatim** in logs, traces, request dumps, or error reporting:

~~~text
Authorization: Bearer ...
Authorization: Basic ...
client_secret / client_assertion
private_key / PEM / keystore password
access_token / refresh_token / id_token
Cookie / Set-Cookie / session ID
DPoP proof
full JWT or opaque token
token endpoint HTTP body
signed URLs and queries carrying credentials
~~~

A signed token is not safe to log: an unexpired bearer access token can be replayed; a JWT payload can expose identities/scopes/tenants. **Suppress capture at the source**; allowlist safe metadata such as service, route template, HTTP status, error code, and trace ID. A regex catching only three-part JWTs misses opaque tokens and client secrets.

### 12.2. "On behalf of" must never be inferred from field names

An event named `processing_on_behalf_of_user` does not create valid delegation. Store references to the **verified authorization context**, actor identity, and outcome. Without delegation, record "service processed request with target user," not "user executed action."

## 13. Token security: verification, storage, and anti-replay

The Client Credentials Grant commonly uses **bearer access tokens**. Anyone obtaining an unexpired copy can try calling the Resource Server under that service's permissions. Blocking a token from impersonating users **does not eliminate** abuse of the service's own permissions.

### 13.1. JWT access tokens: signatures alone are insufficient

A Resource Server verifying JWTs must check:

- Exact trusted **issuer** and allowlisted keys/algorithms; reject `alg=none` and unverified JWT header key URLs.
- Exact **token type/profile**; reject ID tokens/client assertions/refresh tokens as access tokens.
- Exact **audience** of this API.
- Valid `exp`/`nbf` within bounded clock skew.
- Verified `scope` and **principal type**/service identity.
- Service permissions on the target tenant/resource/operation.
- DPoP/mTLS proof if the token carries sender constraints per profile.
- Additional revocation/state checks if rapid revocation is required.

**A JWT signature cannot prove "a user consented" when the token is Client Credentials.** A signature proves the AS issued the token with those claims; it does not alter the grant's semantics.

### 13.2. Opaque access tokens: introspection alone is insufficient

For opaque tokens, the RS uses OAuth Token Introspection (RFC 7662) or trusted lookups. `active=true` reflects AS token status, not blanket permission for every endpoint. Verify scope/audience/tenant/typed principal just as with JWTs. Introspection caching delays revocation effects, so align TTL/cache policies with risk.

### 13.3. A right-audience access token still has finite permissions

Example:

~~~text
Client:       reporting-worker
Audience:     reports-api
Scope:        reports:read
Tenant grant: tenant-beta

Allowed:
  GET /tenants/tenant-beta/reports/summary

Not automatically allowed:
  GET /tenants/tenant-anpha/reports/summary
  POST /tenants/tenant-beta/payments/refund
  POST /users/user-742/change-password
~~~

If a token holds multiple audiences, its blast radius grows if leaked in one place. The AS should prefer **resource-specific** tokens, minimal scopes, and appropriate TTLs.

### 13.4. Sender-constrained tokens curb replay without granting user rights

**DPoP (RFC 9449)** or **mTLS certificate-bound access tokens (RFC 8705)** make copied access tokens unusable without the matching private key/certificate; however:

- The AS must issue the token properly bound to the sender.
- The RS must verify proof, binding, timestamps/replay policy when applicable.
- If an attacker steals both the token and key or controls the process, sender binding may not suffice.
- Sender binding never turns a `SERVICE` principal into a `USER` principal.

### 13.5. Client secrets and private keys

Confidential clients must protect `client_secret`, `private_key_jwt` keys, or mTLS certificate private keys:

- Store in secret managers/HSMs/KMSs; never hardcode in source/CI logs/container images.
- Restrict RBAC by service/environment; rotate/revoke on compromise.
- Protect token endpoints with TLS and never record Basic headers or JWT assertions/secrets in traces.
- Register specific methods/algorithms/keys at the AS; never downgrade auth on errors.
- With `private_key_jwt`, assertions target the token endpoint audience, client ID as issuer/subject, short expiry, and replay controls per policy; this is **not a user token**.

**A leaked client secret lets an attacker mint new service access tokens**, creating a larger blast radius than leaking a single short-lived access token.

## 14. Revoking service permissions does not equal logging out a user

### 14.1. Four distinct lifecycles

| State | Meaning | Impact |
|---|---|---|
| **Client registration** | `reporting-worker` active/disabled, credentials valid. | AS can refuse new tokens for a disabled client. |
| **Service grant/tenant permission** | Service permitted `reports:read` in Beta. | AS or RS must check current permissions to avoid stale authorization. |
| **Access token** | Has `exp`, `aud`, `scope`, and separate revocation mechanisms. | Old tokens may remain usable until expiry if RS skips state checks. |
| **Browser/OP user session** | A human user's login session. | **Does not necessarily exist** in the Client Credentials Grant. |

Client Credentials normally **needs no refresh token**; after an access token expires, the confidential client requests a new one using its own client authentication. A user logging out of a browser has no direct connection to an independent service grant unless the system explicitly links them by policy.

### 14.2. What if the service grant in tenant Beta is revoked?

Suppose an admin removes the service's `reports:read` right in Beta:

1. Block issuing new tokens carrying Beta access at the AS.
2. Have the Resource Server verify current tenant permissions if instant enforcement is needed, or rely on short AT TTLs/denylists/state.
3. Invalidate relevant service permission caches.
4. Audit the admin revocation event and affected client/service.
5. Assess unexpired access tokens, including offline-validated JWTs.

Never assume **disabling a client** instantly blocks every issued JWT. With opaque introspection, caching can still introduce lag.

### 14.3. When a client secret leaks

Playbook:

1. Stop ongoing leaks in logs/telemetry/source/CI/configs.
2. Rotate/revoke the client secret or private key/cert; temporarily disable the client if risk demands.
3. Inspect unexpired access tokens and apply revocation/denylist/state checks if available.
4. Audit abnormal activity across scopes/audiences/tenants the client held, not just user-facing actions.
5. Re-evaluate least privilege, key management, logs/backups/exports, and network access.
6. Add canary tests and monitor credential issuance/rates/`invalid_client`.

**Never automatically rotate the AS's JWT signing key merely because one client secret leaked** if the AS's signing key remains safe; the two secret types have different blast radii and response procedures.

## 15. Mistake and mitigation matrix

| Bug / threat | Consequence | Mitigation |
|---|---|---|
| Client Credentials token gets `sub=user-admin` from form | User impersonation from a service grant. | AS sets service subject from trusted mapping; never reads user from request. |
| API trusts `X-User-Id` even when caller is a service | Bypasses user authentication. | Typed principals; header is target data only if policy allows. |
| Auditing `approved_by` from request body | Spoofs approval history. | Actor from verified token; separate target/approver. |
| Client ID collides with user ID and RS matches `sub` only | Subject namespace confusion. | Separate namespaces, types, and issuer/profile checks. |
| Service token accepted at `/me` | Service claims user context. | User-only endpoints require trusted `USER` principal. |
| `orders:read` scope treated as all tenants | BOLA/cross-tenant data leak. | Service–tenant entitlements and object-level policy. |
| Client requests arbitrary `aud=payments-api` | Token substitution and privilege expansion. | AS resource grants, RS audience validation. |
| Client self-signs JWT with user `act`/`sub` | Forged delegated token. | Trust AS-issued tokens only; token exchange policies. |
| Forwarding Orders user token to Payments | Audience confusion. | Token exchange/resource-specific tokens when permitted. |
| M2M service uses ID token instead of access token | Token purpose confusion. | RS checks access-token profile/purpose. |
| AS copies custom `principal_type=USER` from request | Client self-promotes to user. | AS emits trusted principal type from grant. |
| JWT decoded without verifying | Attacker tampers with claims. | Signature/algorithm/issuer/time/audience validation. |
| Opaque introspection `active=true` treated as all rights | Skips scope/tenant checks. | Verify permissions and context. |
| Client secret in repo/logs | Unauthorized service token issuance. | Secret manager, rotation, log redaction. |
| Bearer token leaked in APM | Token replay before `exp`. | Suppress capture, sender binding if needed, TTL/revocation. |
| Service grant revoked yet cache stale | Continues granting access. | State checks/cache invalidation per risk. |
| Internal IP treated as user proof | Trust boundary bypassed. | Authenticated identity provenance; never trust arbitrary headers. |
| Impersonation without approval/audit | Zero accountability. | Dedicated tokens/policies, actor/effective subject, timeboxing. |

## 16. Decision table: which token is accepted for which action?

Assume the Resource Server trusts issuer `https://login.example.com`, has a clear token profile, and every request validates issuer, signature/introspection, audience, lifetime, scope, principal type, and resource policy.

| Scenario | Decision | Why |
|---|---|---|
| `reporting-worker` with `reports:read` in Beta reads Beta report | May be allowed | Matches service principal, resource/tenant/scope policy. |
| Same token reads report for ungranted tenant Anpha | **Deny** | Valid audience/scope does not cross tenant boundaries. |
| `reporting-worker` calls `GET /me/orders` | **Deny** | User-only semantics; a service has no user "me." |
| Service token sends `X-User-Id=user-742` to `GET /me/orders` | **Deny** | Caller-supplied header creates no user authentication. |
| Service holds `support:tickets:assign` to assign ticket to `user-742` | May be allowed | User ID is the **target**, while actor remains the service. |
| `user-742` logs in with Auth Code + PKCE and holds `orders:read` token | May be allowed for readable orders | Valid user grant; still requires object-level checks. |
| Orders Service uses `aud=orders-api` token at Payments API | **Deny** | Wrong audience. |
| Orders Service exchanges valid subject token for `aud=payments-api` permitted by AS | May be allowed | Independent delegation/impersonation policy; RS checks new token. |
| Client credential request appends `sub=admin` | **Deny user privilege issuance** | No verified user subject exists. |
| Validly signed access JWT with unclear `principal_type` | **Fail closed** on type-dependent endpoints | Never guess `USER`/`SERVICE`. |
| Opaque token `active=true` lacking endpoint scope | **Deny** | Active does not equal authorized operation. |
| Unexpired service access token while client disabled | Depends on revocation policy and RS state check; not guaranteed instant | Offline JWTs may remain accepted until expiry. |
| Client ID collides with user `admin` and API grants admin role via `sub=admin` | **Flawed design; must reject lacking type** | Namespace/subject confusion. |
| Valid internal mTLS connection yet caller asserts `X-User-Id` | Trust service identity only, not user identity | Machine auth differs from user auth. |
| BFF holds valid user session yet sends client credentials token to user-only endpoint | **Deny** | BFF must use the user-associated grant/context instead of self-asserting sessions. |

### 16.1. Conditions to accept a service action

~~~text
acceptServiceAction(request):
    verifiedAccessToken.issuer is trusted
    AND verifiedAccessToken.audience includes this API
    AND verifiedAccessToken is active / within validity
    AND principal.type == SERVICE
    AND client_id is allowed for this API
    AND scope allows action
    AND serviceGrant permits target tenant
    AND serviceGrant permits target resource and operation
    AND any sender constraint is satisfied
    AND revocation / policy state is acceptable
~~~

**Having "`request.user_id` exists in the database" is never enough to act as that user.** A user existing does not authorize a service to impersonate them.

### 16.2. Choosing a flow by requirement

| Requirement | Recommended flow/mechanism | What NOT to do |
|---|---|---|
| Cron job reading aggregate reports granted to service | Client Credentials + service scopes/tenant policy. | Impersonate the user who configured the cron job. |
| Browser user logs in to view their orders | Authorization Code + PKCE/OIDC, user access token, BFF if fitting. | Client Credentials + `user_id`. |
| Orders API calls Payments on behalf of an authorized user | Token exchange/delegation policy or AS-supported flow. | Forward wrong-`aud` access token or edit `sub`. |
| Back-office support helps user handle a ticket | Dedicated approval/impersonation or delegation, actor audit. | Arbitrary `?impersonate=...` with a service token. |
| Service updates its own job status | Client Credentials, service-only permission. | Fabricate fake user to slip past endpoint checks. |
| Granting access to enterprise data via admin consent | Governed service grant + AS/RS policy. | Turn org permissions into a fake user session. |

## 17. Mandatory security test matrix

Use only **test clients, test users, and dummy tokens in isolated environments** — never production client secrets or bearer tokens.

### 17.1. AS token issuance tests

| Test | Action | Expectation |
|---|---|---|
| Valid Client Credentials | Confidential client with right auth, allowed scope/resource | Access token bound to **service principal**, right `aud`/scope. |
| Wrong client secret | Invalid Basic sent | No token issued, `invalid_client` or matching error. |
| Disabled client | Valid secret yet inactive registration | No new access tokens issued. |
| Client lacks `client_credentials` grant | Requests unauthorized grant | `unauthorized_client`/matching error. |
| Public client attempts Client Credentials | Client lacks confidential authentication | Refused under Client Credentials Grant. |
| Append `user_id=user-admin` | Client credentials request includes self-asserted user ID | Does not mint user token or admin subject. |
| Append `sub=user-742` | Untrusted `sub` in form query | Subject stays service/policy-chosen; never fakes user. |
| Append `principal_type=USER` | Caller tries elevating type | AS ignores/rejects or enforces trusted `SERVICE` type. |
| Scope exceeds grant | Client asks for ungranted `payments:refund` | Excess scope not granted. |
| Audience outside allowlist | Requests unauthorized `resource=payments-api` | No Payments token issued. |
| Tenant outside service grant | Client requests token/access for Anpha | AS restricts/rejects; RS also enforces. |
| Client ID matches user ID | Register client `admin` and request CC token | Mapping/namespace policy prevents service becoming admin user. |
| Rate limits | Flood token requests | AS throttles per policy without leaking secrets in responses. |
| Rotate client secret | Old secret post-overlap | Stops issuing tokens with revoked secret. |

### 17.2. Resource Server authorization tests

| Test | Action | Expectation |
|---|---|---|
| User-only endpoint | Service token calls `/me/orders` | Rejected. |
| Spoofed header | Adds `X-User-Id=user-742` | Does not flip principal to user. |
| Spoofed body actor | `{"approvedBy":"admin"}` | Audit actor stays verified `SERVICE`; policy denies if unauthorized. |
| Valid target user | Service allowed to assign tickets to `user-742` | Allows **target assignment** while actor remains service. |
| Wrong audience | `aud=reports-api` calls `orders-api` | Rejected. |
| Wrong scope | Token lacks operation permission | Rejected. |
| Wrong tenant | Beta service token accesses Anpha | Rejected. |
| BOLA/IDOR | Swaps ID from Beta report to another tenant's report | Rejected. |
| Subject collision | `sub=admin` with `type=SERVICE` | Does not inherit `USER` admin permissions. |
| Missing type | Token lacks trusted type/profile | Fail closed. |
| JWT wrong issuer | Token signed by untrusted issuer | Rejected. |
| Invalid signature | Client modifies `sub` inside JWT | Rejected. |
| Expired JWT | `exp` in the past | Rejected. |
| Opaque `active=true` | Missing required `aud`/scope/user context | Rejected per policy. |
| ID token substitution | OIDC ID token sent as access token | Rejected on token purpose/audience. |
| Invalid DPoP proof | Sender-bound token missing proof | Rejected. |
| Revoked client, unexpired token | Test against real state/revocation policy | Do not assume instant revocation if RS validates offline. |
| Service-to-user escalation | Service token calls `/users/admin/change-password` | Denied by default unless special admin flow/policy applies. |

### 17.3. Delegation/impersonation tests

| Test | Action | Expectation |
|---|---|---|
| Valid token exchange | Trusted user subject token + authorized actor + valid `aud`/scope | AS **may** issue bounded delegated token. |
| Fake subject token | Client crafts JSON with `sub=user-admin` | AS rejects. |
| Client picks arbitrary subject | `requested_user=user-742` lacking authorization proof | No delegated user token issued. |
| Unauthorized actor | Service lacks exchange grant for Payments | Rejected. |
| Forwarding wrong audience | T1 for Orders sent directly to Payments | Payments rejects. |
| Privileged impersonation lacking ticket/approval | Service tries acting as user | Rejected per policy. |
| Revoked delegation | Approval/grant withdrawn | No new tokens issued; RS handles unexpired tokens per state policy. |
| Audit actor mismatch | Body claims `approvedBy=user-742` while actor is service | Audit never falsely logs user as executor. |
| High-risk operation | Read-only delegated token tries issuing refund | Rejected. |

### 17.4. Reusable test pseudocode

~~~text
test "client credentials never chooses arbitrary user subject":
    client = registerConfidentialService(
        clientId = "reporting-worker",
        scopes = {"reports:read"}
    )
    token = tokenEndpoint.clientCredentials(
        client = client,
        extraParams = {
            "sub": "user-admin",
            "user_id": "user-742",
            "principal_type": "USER"
        }
    )
    assert token is rejected
           OR token has verified SERVICE subject and policy
    assert token does NOT grant user-admin privileges

test "service bearer denied on user-only endpoint":
    serviceToken = issueValidServiceAccessToken(aud="orders-api")
    response = GET("/me/orders",
                   bearer=serviceToken,
                   headers={"X-User-Id": "user-742"})
    assert response.status in {403, 401}
    assert no user records are exposed

test "service granted for tenant Beta cannot read Anpha":
    token = issueServiceToken(
        client="reporting-worker", scope="reports:read",
        aud="reports-api"
    )
    grantTenant(token.client, "tenant-beta")
    assert GET("/tenants/tenant-anpha/reports",
               bearer=token) is denied
~~~

This pseudocode is not directly runnable. Mint fresh tokens per test case and verify **end results at both AS and RS**, rather than only checking one component's HTTP code. When policy allows ignoring custom parameters, tests must still prove they **never elevate the token or permissions to a user**.

## 18. Case study exercises with suggested answers

### Exercise 1 — Valid client, wrong purpose

Given:

~~~text
Client: reporting-worker
Grant: client_credentials
Scope: reports:read
Audience: reports-api
Token sub: reporting-worker

API call:
  POST /users/user-742/refunds/refund-81/approve
  X-User-Id: user-742
~~~

**Question:** Does a valid JWT make this request valid?

**Answer:** No. The token belongs to a service, targets only Reports API, and provides no proof a user approved or that the service may approve refunds. Payments/Orders Resource Server must reject due to wrong audience/permission/principal type.

### Exercise 2 — Service handles user ID as target

~~~text
Actor: SERVICE:support-service
Granted scope: support:tickets:assign
Allowed tenant: tenant-beta
Operation: assign ticket-581 to user-742
~~~

**Question:** May the audit record `assigned_by=user-742`?

**Answer:** No, since `user-742` is the target. The service can execute the assignment when policy allows, yet the `assigned_by`/actor audit must reflect the service or authenticated operator. `assignee_user_id=user-742` is a target field.

### Exercise 3 — Orders calling Billing on behalf of a user

~~~text
User token T1: sub=user-742, aud=orders-api, scope=orders:read
Orders service token T2: sub=orders-service, aud=billing-api,
                         scope=billing:read
~~~

**Question:** Can Orders use T2 and send `X-User-Id=user-742` so Billing treats it as `user-742`?

**Answer:** No. T2 expresses service permissions, not delegated user context. If business logic requires acting on behalf of a user, use a valid subject token and AS/RS-supported token exchange/delegation, or an internal delegation mechanism with clear trust boundaries/authorization. T2 suffices only for **service-level billing operations** if aligned with policy, with audits recording the service actor.

### Exercise 4 — Admin consent granted to a SaaS integration

Organization Beta grants `data-exporter` a service grant to read Beta's reports via `reports-api`. No user is logged in when the job runs.

**Question:** Does this violate "do not arbitrarily represent users"?

**Answer:** No, provided the service operates **under dedicated permissions granted by the organization**, strictly within permitted tenants/scopes/resources, and is audited under the service principal. Never claim a specific human approved each run.

### Exercise 5 — Same `sub` string across user and service

The issuer has user `admin`, and a client is registered as `client_id=admin`. A service token with `sub=admin` hits `/admin/users`; the RS looks up the database solely by `sub` and grants admin roles.

**Question:** Where is the bug?

**Answer:** **Principal namespace/subject confusion**. The RS failed to distinguish user and service identities via issuer/token profile. Enforce typed principals and fail-closed policies, and govern client ID namespaces. Never rely on the `sub` string alone to conclude a token represents a user.

### Exercise 6 — Token leaked in traces

An APM logs `reporting-worker`'s `Authorization: Bearer SERVICE_TOKEN`. The token has 10 minutes left and permissions to read many reports.

**Question:** Why is this still severe if the token cannot impersonate a user?

**Answer:** Anyone holding the copy can still **abuse the service's permissions** within the token's audience/scope/tenant; if the client secret also leaked, they can mint fresh tokens. Stop capture immediately, evaluate revocation/state/TTL/sender binding, investigate accesses, and tighten least privilege.

## 19. Design and implementation checklist

- [ ] Clearly define Client Credentials Grant as permissions **of the OAuth client/service**, not proof a user is logged in.
- [ ] Distinguish OAuth Client, Resource Owner, Authorization Server, Resource Server, service principals, and end-user principals.
- [ ] Authenticate confidential clients via registered methods; never treat `client_id` as a secret.
- [ ] AS never reads `sub`, `user_id`, `act_as`, or `principal_type=USER` directly from Client Credentials requests.
- [ ] AS validates client/grant, scope, resource/audience, TTL, client status, and service tenant grants.
- [ ] User and service IDs have distinct namespaces/typing, preventing collisions and token subject confusion.
- [ ] Resource Server checks JWT/opaque access tokens for issuer, audience, expiry, token purpose, scope, and principal type.
- [ ] User-only endpoints reject service tokens, even when `X-User-Id`/body user IDs are present.
- [ ] Service-only endpoints check service permissions and specific tenants/resources/operations, not generic scopes alone.
- [ ] Resource Server prevents BOLA/IDOR by enforcing per-record ownership/ACL/tenant policies.
- [ ] Request user IDs are treated as **target data** when required by business logic, never replacing security principals.
- [ ] User-present requirements use Authorization Code + PKCE/OIDC and right-audience access tokens.
- [ ] Delegation/on-behalf-of uses AS-verified subject tokens/grants/actors, never faking users via client credentials.
- [ ] Privileged impersonation requires approvals, scoping/timeboxing, actor audits, revocation, and step-up when needed.
- [ ] Audits separate actor, effective subject, target user, configured-by, and authorization mode.
- [ ] Client secrets/private keys/certs protected in secret managers/HSMs/KMSs with rotation/revocation and least privilege.
- [ ] Zero raw access/refresh tokens, client secrets, Basic headers, JWT assertions, or DPoP proofs in logs/traces.
- [ ] Access tokens carry minimal TTLs/scopes/audiences; sender binding used when justified by threat model.
- [ ] Strategies exist for revoking client/service grants and JWT/opaque access tokens per AS/RS capabilities.
- [ ] Do not issue refresh tokens by default in Client Credentials Grant; fetch new access tokens via client auth when needed.
- [ ] Negative tests cover spoofed `sub`, `X-User-Id`, wrong principal type, tenant, audience, scope, and object permissions.
- [ ] When authentication/authorization proof is insufficient, the system **fails closed**.

**Key takeaway:** **The Client Credentials Grant proves an OAuth client's identity and grants machine-to-machine permissions**, never representing an arbitrary end user by default. `client_id` or a valid client secret **never confers authority to pick `sub`, impersonate users, or cross tenants**. When a service must legitimately act on a user's behalf, use AS-verified user-associated authorization/delegation; when it simply performs automated work, grant **dedicated service permissions** and audit the exact actor. Resource Servers must check **issuer, audience, scope, principal type, tenant, and per-resource permissions**, never blindly accepting any header/body merely because a valid bearer token was presented.

## 20. Standard references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** `4.4` Client Credentials Grant, confidential clients, access/refresh tokens, and the four OAuth roles.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer credentials and replay risks on exposure.
- **RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens:** `iss`, `sub`, `client_id`, `aud`, `scope` claims; subject semantics under Client Credentials.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, `exp`, `nbf`, and issuer-specific claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** issuer/audience validation, algorithm confusion, token-substitution defenses.
- **RFC 7662 — OAuth 2.0 Token Introspection:** metadata and status of opaque access tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** bounding resource/audience of access tokens.
- **RFC 8693 — OAuth 2.0 Token Exchange:** `subject_token`, `actor_token`, delegation, impersonation, and `act`.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** JWT assertions and client authentication, distinct from self-declared user identity.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protecting authorization codes when a user is present.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens/grants at the Authorization Server.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained access tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client auth/token binding.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** securing OAuth authorization flows, public/confidential clients, and mitigating token misuse.
- **OpenID Connect Core 1.0:** ID tokens and user authentication, not service impersonation.
- **OWASP API Security Top 10:** Broken Object Level Authorization (BOLA), Broken Function Level Authorization, and tenant/resource authorization.
- **OWASP OAuth 2.0 Cheat Sheet / Secrets Management Cheat Sheet:** client secrets, token storage, audience/scope, and logging.
- **Spring Security OAuth2 Resource Server / Spring Authorization Server Reference:** JWT validation, `RegisteredClient`, service client registration, and authorization policy.
