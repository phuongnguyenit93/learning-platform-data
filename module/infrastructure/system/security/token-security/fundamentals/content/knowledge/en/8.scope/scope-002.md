# Scope Consent and Scope Policy

## 1. Does a Requested Scope Equal a Granted Permission?

In OAuth 2.0, a **scope** is an identifier string for an access boundary that a client requests or is granted by an authorization server (AS) on an access token. For example, the `sales-dashboard` application needs to read orders via `orders-api`:

~~~text
scope = orders.read
~~~

However, a client sending `scope=orders.read` **does not mean** the AS must grant that permission. Even when a user clicks "Allow", the application can still be blocked by organizational policy. And if the resulting access token has `orders.read`, `orders-api` still needs to check whether the user has permission to read the *specific order*.

The lesson **Scope Consent and Scope Policy** in the **Scope** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module explains three independent decision layers:

1. **Requested scope** – which permissions does the client want to request?
2. **Consent and authorization-server policy** – does the resource owner/organization approve, and which permissions is the AS **allowed to grant**?
3. **Resource-server policy** – is the issued token valid, and is the principal **allowed to perform** this action on this resource?

> **Consent does not replace policy. A granted scope does not replace business authorization.**

Running example:

- **Client:** `sales-dashboard`, an order-viewing interface.
- **Resource owner:** Alice, a sales representative.
- **Authorization server:** `https://auth.example.test`.
- **Resource server:** `orders-api`.
- **Defined scopes:** `orders.read` (read), `orders.write` (modify).
- **Policy:** Alice may only read orders belonging to tenant `shop-a`; the dashboard may only use `orders.read`.

If the dashboard requests both `orders.read orders.write`, Alice might approve, yet the AS still **must not grant** `orders.write` to this client. If a valid access token has `orders.read`, the API must still deny access to orders in tenant `shop-b`.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **scope request**, **user/admin consent**, **scope policy**, and **resource authorization**.
- Describe how the AS decides which scopes are actually granted and how the client observes the result.
- Explain the role of consent in OAuth 2.0/OIDC, including login, incremental authorization, and machine-to-machine flows.
- Design checks for `scope`, `aud`, `iss`, expiration, and resource-level permissions in JWT or opaque access tokens.
- Identify over-scoping, consent phishing, cross-tenant access bugs, and the limits of consent revocation.

## 2. Concepts That Must Be Separated

| Concept | Who primarily decides? | Purpose | What it does NOT mean |
| --- | --- | --- | --- |
| **Scope definition** | API/AS owner | Defines what `orders.read`, `orders.write` mean | A scope automatically becomes a system-wide privilege |
| **Requested scope** | OAuth client | Proposes to the AS the set of scopes needed for a feature | The client is allowed to hold every requested scope |
| **User consent** | User/resource owner, when required by the mechanism | Approves client access within the displayed boundaries | Bypassing permissions, roles, or organizational policies |
| **Admin consent / pre-authorization** | Administrator or organizational policy mechanism | Allows a client to access a permission set per system rules | Every user has access to every resource |
| **AS scope policy** | Authorization server/IAM | Restricts scopes by client registration, grant type, user, tenant, risk, session conditions | The API must trust any scope self-declared by the client |
| **Granted scope** | AS after evaluating conditions | The actual set of scopes granted to the access token | Object-level authorization is complete |
| **Resource-server authorization** | API/resource server and domain policy | Decides whether to allow a request to a specific record/action | Verifying the JWT signature alone is enough |
| **Audience / resource binding** | Issued by AS; verified by API | Identifies which API the token is intended for | Same-named scopes allow calling every API |

**Scope is a way to represent delegated permissions at one level of abstraction.** The `orders.read` scope usually describes a category of operation, without listing individual orders. The AS may know what roles a user is assigned, whereas the API usually owns the data and detailed business rules.

### 2.1. How Is Scope Represented?

In OAuth 2.0 (RFC 6749), the `scope` parameter is a **space-delimited** list of scope tokens, while the meaning of each scope is defined by the AS/resource server:

~~~text
scope=orders.read orders.write
~~~

When placed in URL form encoding, spaces typically become `%20` or `+` according to the applicable encoding rules:

~~~text
scope=orders.read%20orders.write
~~~

Scope tokens are **case-sensitive**. `orders.read` differs from `Orders.Read`; `orders.readonly` is not automatically equivalent to `orders.read`. Permissions should not be checked using substring searches such as `scope.contains("orders.read")`.

Some providers use an array-typed `scp` claim or permissions in `roles`. That is a **provider-specific profile contract**; do not treat `roles`, `scp`, and `scope` strings as synonymous and automatically merge them to grant privileges.

### 2.2. Scope, Permission, Role, and Policy

Consider an employee with the `SALESPERSON` role and an access token containing the `orders.read` scope. The role describes the employee's permission group in the system, while the scope limits the operations the client is delegated via the token. The final rule might be:

~~~text
ALLOW reading order IF
    access token is valid for orders-api
    AND has scope "orders.read"
    AND user is active
    AND user belongs to the order's tenant
    AND business role/ACL permits reading that order.
~~~

Do not rely solely on `roles = ["ADMIN"]` in an access token to allow every API call; roles must be interpreted within the right issuer, audience, application, and tenant. Scope is part of the **authorization** mechanism, but it does not replace RBAC/ABAC models or ownership checks.

## 3. Scope Issuance Flow: Request, Consent, Policy, Issuance

Example OAuth 2.0 **Authorization Code + PKCE** flow for a user signing in and consenting for the dashboard to read orders:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice (resource owner)
    participant C as sales-dashboard (OAuth client)
    participant AS as Authorization Server
    participant RS as orders-api (resource server)
    U->>C: Select "View orders"
    C->>AS: Authorization request: orders.read orders.write
    AS->>AS: Verify client, redirect_uri, PKCE, tenant, policy
    AS->>U: Display approvable permissions (if needed)
    U-->>AS: Approve read permission
    AS->>AS: Decide granted scope per consent and policy
    AS-->>C: Authorization code
    C->>AS: Exchange code + PKCE verifier for token
    AS-->>C: Access token with only orders.read, aud=orders-api
    C->>RS: GET /orders/123 with Bearer access token
    RS->>RS: Verify token + scope + permission on order 123
    RS-->>C: 200 or 401/403
~~~

In a real flow, the AS may require login/MFA, enforce conditional access policies, or **skip displaying a consent screen** if valid prior consent already exists. OAuth 2.0 does not require a consent screen to appear every time a token is issued.

### 3.1. The AS Decision Can Be Visualized as an Intersection of Conditions

For a simple system, the granted scope can be viewed as:

\[
S_{\mathrm{granted}} \subseteq
S_{\mathrm{requested}}
\cap S_{\mathrm{client\ allowed}}
\cap S_{\mathrm{owner\ authorized}}
\cap S_{\mathrm{consented}}
\cap S_{\mathrm{policy\ allowed}}
\]

This is a **mental model**, not a mandatory OAuth 2.0 algorithm. Some grants have no end-user/consent; systems may apply default scopes when the client omits `scope`; context-dependent permissions may not be expressible as simple sets. What **never changes** is that the AS only grants permissions within valid issuance policies, and the client **does not decide** the outcome.

In our example:

~~~text
Requested:         {orders.read, orders.write}
Client allowed:    {orders.read}
User consented:    {orders.read}
AS policy allowed: {orders.read}
Granted:           {orders.read}
~~~

When a scope request fails policy, the AS may grant **fewer scopes** if the flow/policy allows it, or return an `invalid_scope`/`access_denied` error depending on the cause and stage. Do not assume every AS always downscopes automatically instead of rejecting.

### 3.2. Where Does the Authoritative Answer Come From?

Example OAuth 2.0 token response:

~~~json
{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
~~~

When the granted scope differs from what the client requested, RFC 6749 requires the AS to return `scope` in the token response. If it matches the requested scope, this field may be omitted. The client must rely on the grant result and API policy, **not** assume it has `orders.write` just because it sent a request containing that scope.

If the token is a JWT whose profile includes `scope`, the resource server trusts the claim value **only after** verifying the issuer, signature, audience, and expiration. If the token is opaque, the resource server obtains the scope and status from a **trusted introspection endpoint**. The token response read by the client does not substitute for the API verifying the credential it actually receives.

## 4. What Is User Consent and What Is It Not?

**Consent** is the approval by an authorized party for a specific client and access scope during authorization. In user-facing OAuth/OIDC systems, the AS might display:

> The application **Sales Dashboard** wants to **read your orders**. Do you allow this?

Clearly displaying the application name, publisher, purpose, data types, and validity period helps users understand the permissions they are granting. Consent may be recorded to avoid prompting again while the same client/scope remains valid, or managed by organizational policy.

### 4.1. Consent Has Finite Authority

When Alice approves the dashboard to read orders:

- Alice **cannot** grant permission to read orders of tenant `shop-b` if Alice does not already hold that permission.
- Alice **cannot** override an AS/organizational block on an application or scope.
- Consent for `orders.read` **does not include** `orders.write` unless policy explicitly defines it and that permission is properly granted.
- Consent does not necessarily mean an indefinite token; the token still has `exp` and can be revoked.
- The API must still check identity, scope, tenant, and record-level ACLs.

Consent is an **input to the issuance decision**, not a message from the user sent straight to the API to bypass authorization.

### 4.2. The Consent Screen Must Match Actual Permissions

Good design uses clear scope names and understandable descriptions:

| Scope | Description on Consent UI | What the API Allows |
| --- | --- | --- |
| `orders.read` | View orders you are permitted to access | GET and read tasks within valid tenant/permissions |
| `orders.write` | Create or edit permitted orders | Data writes, still checking state/owner/tenant |
| `orders.export` | Export permitted order data | Exporting datasets subject to policy and quotas |

If the UI merely says "Access your data" while granting `orders.export` and `orders.write`, users can hardly assess the true scope. Trickery via a spoofed app name, obscure scope names, or a mismatched consent screen is a form of **consent phishing/social engineering**.

### 4.3. First-Time Consent, Incremental Consent, and Re-Consent

**Incremental authorization** means the client requests only the scopes needed for the feature currently in use, and requests additional scopes when the user triggers a new feature.

For example:

1. Alice opens the list page → dashboard requests `orders.read`.
2. Alice selects "Edit order" → client can initiate a new authorization request asking for `orders.write`.
3. The AS re-evaluates policy, permissions, and consent under current policy.
4. Only after the appropriate scope is granted does the client call the write API.

Do not request `orders.write orders.export customers.delete` upfront just because the app **might** use them later. Requesting minimal permissions initially limits damage if a token is stolen and makes consent prompts clearer.

### 4.4. OIDC Consent and Special Scopes

OpenID Connect (OIDC) builds on OAuth 2.0 and uses the `openid` scope to indicate an OIDC authentication request. OIDC scopes such as `profile` and `email` apply to requesting **claims about the end-user**, and do not automatically turn an ID token into an access token for every API.

`offline_access` is an OIDC scope related to requesting access when the end-user is not present, typically tied to issuing a refresh token depending on AS policy. OIDC has specific consent requirements for offline access and standard-conditioned exceptions; **do not assume** that simply sending `offline_access` forces the AS to issue a refresh token. `prompt=consent` is an OIDC parameter that can request displaying consent where appropriate; it **does not force** the AS to bypass policy.

Business data access permissions like `orders.read` should be designed according to the API/authorization model rather than treating `openid profile email` as equivalent to permission to read the orders database.

## 5. Scope Policy at the Authorization Server

The authorization server can enforce policies before issuing a token, including:

| Policy Type | Question the AS Needs to Resolve | Example |
| --- | --- | --- |
| **Client registration/allowlist** | Which scopes is this client registered for? | `sales-dashboard` only has `orders.read` |
| **Grant type** | Is this scope valid for `authorization_code`, `client_credentials`, or token exchange? | A machine job cannot request user-only permissions |
| **Resource owner** | Is the current principal authorized to delegate this operation? | Alice cannot grant admin permissions she does not hold |
| **Tenant/organization** | Does the organization block the scope or client? | Tenant `shop-a` forbids third-party apps from exporting data |
| **Consent / prior grant** | Has an authorized party approved the right client/scope? | Dashboard lacks consent for `orders.write` |
| **Authentication strength** | Does the operation require MFA/step-up? | Large data exports require strong authentication |
| **Risk/context** | Do device, location, session assurance, and app state meet requirements? | Deny sensitive tokens from non-compliant devices |
| **Audience/resource** | Which API is the token issued for? | `aud=orders-api`, unusable at `billing-api` |
| **TTL/refresh policy** | How long does the token live, and is a refresh token issued? | `orders.export` has a short TTL and restricted refresh |

Some conditions are specific to particular AS/IAM capabilities and are **not mandated as required configurations by the OAuth 2.0 standard**. The architecture must clearly document where enforcement happens so no one mistakenly assumes the AS checked a condition that only the API knows.

### 5.1. Resource Indicators and Audience Constraints

A client might request `orders.read`, but if the token is issued for `payments-api`, `orders-api` must still reject it. In systems supporting Resource Indicators (RFC 8707), the client can explicitly specify the target resource:

~~~text
scope=orders.read
resource=https://orders.example.test/
~~~

The AS can use this information to issue an access token with the corresponding audience. How `resource` and `aud` are interpreted depends on the AS/token profile; the resource server must validate audience **strictly per contract**. Do not use the fact that two APIs share a scope name as a reason to share an access token everywhere.

### 5.2. Scope Policy and Scope Naming

Names like `orders.read`/`orders.write` are **application conventions**, not a mandatory standard OAuth scope catalog. You need clear semantic documentation, versioning, and to avoid overly generic names:

- An unnamespaced `admin` scope is easily interpreted differently across APIs.
- A `read` scope can be too broad if tokens are used across multiple resources.
- Wildcard scopes like `orders.*`, if supported, need an explicit contract; do not assume wildcards are a default OAuth feature.
- Use scope names for API action permissions, and enforce constraints by user, tenant, record, time, or transaction state in granular policies.

If a client omits `scope`, the AS may grant default scopes or handle it according to its policy. The client and API must have a consistent contract; never treat "missing scope" as "all permissions."

## 6. Resource-Server Policy: Having the Right Scope Still Does Not Guarantee Access

Once the AS issues an access token, the **resource server (RS)** is responsible for validating the token and specific permissions. This is where **consent** and **authorization** are most often confused: a user consenting for an app to "read orders" does not mean the app may read **everyone's orders**.

Suppose a token was issued for Alice:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "tenant_id": "shop-a",
  "iat": 1795400000,
  "exp": 1795400300
}
~~~

This is an **illustrative payload**, not a complete JWT. The API must extract claims from a **verified** token or authenticated introspection, not from JSON attached to the request by the client.

For `GET /v1/orders/123`, `orders-api` must check:

1. **Token validation:** token is valid and from a trusted issuer; JWT has a valid signature or opaque token is `active: true` at an authoritative AS.
2. **Audience:** `aud` contains the `orders-api` identifier; tokens issued for other APIs are rejected.
3. **Scope:** the token was granted `orders.read`, sufficient for a read operation; `orders.write` is reserved for write operations per policy.
4. **Principal/tenant:** `sub`, `client_id`, or actor is interpreted properly for the grant type/token profile; `tenant_id` matches the tenant being processed.
5. **Object-level authorization:** order 123 belongs to `shop-a` and Alice is genuinely permitted to read this order under business rules.
6. **Contextual conditions:** account is active, order is not locked, step-up authentication is satisfied if required, or other organizational rules.

Scope checks at the route layer and object-level policies at the domain/service layer complement each other.

~~~mermaid
flowchart TD
    R["Request + access token"] --> T{"Valid token and intended for orders-api?"}
    T -->|"No"| N1["Reject 401 / verification error"]
    T -->|"Yes"| S{"Has required scope?"}
    S -->|"No"| N2["Reject 403 insufficient_scope"]
    S -->|"Yes"| P{"Principal/tenant permitted for this order?"}
    P -->|"No"| N3["Reject 403 or 404 per security policy"]
    P -->|"Yes"| A["Allow action"]
~~~

Exact error codes depend on the reason and API contract. Under OAuth 2.0 Bearer Token Usage (RFC 6750), missing/invalid tokens typically lead to `401` with an appropriate `WWW-Authenticate` header; missing scope typically uses `403` and `error="insufficient_scope"`. A 403 should not be used to confirm the existence of a confidential resource if policy chooses to return 404 to limit information disclosure.

### 6.1. Scope Does Not Replace Record-Level Access Control

| Request | Valid scope? | Business permission? | Result |
| --- | --- | --- | --- |
| Alice reads an order in `shop-a` | Has `orders.read` | Alice is allowed to view orders | Allow |
| Alice reads an order in `shop-b` | Has `orders.read` | Wrong tenant | Deny |
| Alice edits an order in `shop-a` | Only `orders.read` | Even though Alice is the owner | Deny due to missing `orders.write` |
| Dashboard with `orders.write` edits a locked order | Yes | Business policy forbids editing locked orders | Deny |
| Valid issuer token but `aud=billing-api` | Has `orders.read` string | Not evaluated further | Deny due to audience |

For APIs handling multi-tenant data, **do not trust a tenant ID from the URL or client headers** without checking it against the principal/permissions and resource. If impersonation or delegation between services is required, the design must explicitly state actor/subject and trust boundaries.

### 6.2. Permissions Changing After Token Issuance

Suppose Alice loses permission to read orders after the AS issues a JWT with `orders.read` and 5 minutes remaining before `exp`. An API performing only offline JWT validation may continue accepting the **scope in the token** until expiration. If the business requires immediate revocation, add API-side account/ACL status checks, introspection, or an appropriate revocation/denylist mechanism.

This underscores: **scope in an access token describes permissions at issuance time per contract**, not a default real-time business permission check.

## 7. Delegated Scope, Application Scope, and Machine-to-Machine

Not every token with a scope originates from end-user consent. Authorization contexts must be distinguished:

| Context | Interactive user? | Source of scope issuance decision | What to check at the API |
| --- | --- | --- | --- |
| **Delegated access** via authorization code | Usually yes | Resource owner permissions, consent if needed, client/tenant policy | Both scope and user's permissions on the resource |
| **Machine-to-machine** via client credentials | No end-user needed | Client registration, admin/service policy, and AS | Client/service identity, scope, audience, tenant, business ACL |
| **On-behalf-of / token exchange** | User may be the original subject | AS evaluates delegation permissions of actor, subject, resource, and policy | Correct actor/subject, audience, and delegated permissions |
| **Refresh access token** | Usually no UI each time | Grant/refresh-token policy and still-valid allowed permissions | New token has appropriate permissions and is still accepted |

In OAuth 2.0 `client_credentials`, the client uses **its own** permissions or pre-agreed permissions. There is no Alice consent screen because Alice is not part of the grant. An administrator may pre-approve `reporting-job`'s permissions, but that is **admin authorization/policy**, not "user consent" for all end-users.

### 7.1. Service Account Permission Example

Suppose `inventory-sync` needs to read product listings:

~~~text
client_id: inventory-sync-prod
grant_type: client_credentials
requested_scope: inventory.read inventory.write
client_policy_allowed: inventory.read
audience: inventory-api
~~~

The AS should grant only `inventory.read` per policy or reject the over-privileged request. The resource server authorizes based on the service identity and corresponding tenant; never set `sub=alice` simply because a prior user HTTP request triggered the job.

Client credentials typically **do not need a refresh token**: the client can re-authenticate with the AS to get a new access token via the supported mechanism. Per RFC 6749, a refresh token **SHOULD NOT** be issued for the client credentials grant.

### 7.2. Backend Calling on Behalf of Alice

Suppose the frontend calls `orders-service` with Alice's user-delegated token; `orders-service` needs to call `shipping-service`. Do not blindly forward the `orders-api` token to `shipping-api`: the token may have the wrong audience. One approach is using token exchange/delegation supported by the AS and both APIs, preserving Alice's appropriate permissions and actor identity as needed.

If `orders-service` uses a higher-privileged service token, it must still check Alice's permissions at the trusted boundary; otherwise, this can cause a **confused deputy** vulnerability: a high-privilege service performing an action the original user was not permitted to perform.

## 8. Scope Consent in OAuth/OIDC: Request and Issuance Examples

An illustrative authorization request for a registered application using Authorization Code + PKCE:

~~~http
GET /authorize?response_type=code&client_id=sales-dashboard&redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback&scope=openid%20orders.read&state=<random-state>&code_challenge=<base64url-sha256>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

`state` must be generated and verified by the client to bind the authorization response to the request session, preventing CSRF/mix-up per design; `code_challenge` must correspond to the PKCE `code_verifier` when exchanging the authorization code. This is an illustrative request, not live runnable values. The AS must strictly verify `client_id`, `redirect_uri`, and grant conditions.

After the AS completes authentication, policy, and consent per context, the client exchanges the code for a token:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization-code>&redirect_uri=<registered-redirect-uri>&client_id=sales-dashboard&code_verifier=<original-code-verifier>
~~~

Note: client authentication at the token endpoint depends on client type and AS registration; a confidential client must also authenticate via its allowed method. The example above illustrates PKCE flow parameters and does not replace confidential client authentication requirements.

The token response may return:

~~~json
{
  "access_token": "<access-token-for-orders-api>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
~~~

If the authorization request also included `openid`, an OIDC response may include an `id_token` depending on the flow and standard conditions. The **ID token** serves the OIDC client in authenticating the end-user; `orders-api` should accept only an **access token** intended for the API, not an ID token instead.

When the user triggers a new feature, the client must request new permissions through an AS-supported flow; never edit the JWT `scope` payload, never send extra scopes via an HTTP header to the resource server, and never alter an opaque access token string.

## 9. Java/Spring Security: Scope Policy at the API

The following example uses Spring Boot/Spring Security 6.x with JWT access tokens from a configured issuer. Goal of the example: **reject tokens with the wrong issuer/audience and verify the exact scope per route**, then check order-level permissions in the service layer.

### 9.1. Resource Server Configuration

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

`issuer-uri` selects the trusted issuer, helps the framework locate JWKS via metadata, and applies standard validators depending on version. **An audience validator must be added** for `orders-api`; a token with a valid signature/issuer meant for another API cannot be accepted.

Example `JwtDecoder` verifying issuer and audience:

~~~java
@Configuration
@EnableMethodSecurity
class OrdersSecurityConfiguration {

    @Bean
    JwtDecoder jwtDecoder() {
        String trustedIssuer = "https://auth.example.test";
        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withIssuerLocation(trustedIssuer).build();

        OAuth2TokenValidator<Jwt> standard =
                JwtValidators.createDefaultWithIssuer(trustedIssuer);

        OAuth2TokenValidator<Jwt> correctAudience = jwt -> {
            if (jwt.getAudience().contains("orders-api")) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                            "invalid_token", "Wrong audience", null));
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        standard, correctAudience));
        return decoder;
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll());

        http.oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

This example assumes the framework uses the default `JwtGrantedAuthoritiesConverter` to convert `scope`/`scp` claims into `SCOPE_...` authorities. If the AS uses a different format, configure an explicit converter and **do not blindly turn every unfamiliar role/claim into an authority**. Additional token profile checks such as `typ` when required by the AS contract, algorithm/key constraints, and version-specific library validation rules should be added.

### 9.2. Object-Level Policy in the Service

To prevent cross-tenant reads, the service method can require both scope and domain policy:

~~~java
@Service
class OrdersService {
    private final OrdersRepository orders;

    OrdersService(OrdersRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.read') " +
        "and @orderPolicy.canRead(authentication, #orderId)")
    public OrderView getOrder(String orderId) {
        return orders.findOrderViewById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}

@Component("orderPolicy")
class OrderPolicy {
    private final OrdersRepository orders;

    OrderPolicy(OrdersRepository orders) {
        this.orders = orders;
    }

    public boolean canRead(Authentication auth, String orderId) {
        if (!(auth instanceof JwtAuthenticationToken jwtAuth)) {
            return false;
        }

        String tenantId =
                jwtAuth.getToken().getClaimAsString("tenant_id");
        String subject = jwtAuth.getToken().getSubject();

        if (tenantId == null || subject == null) {
            return false;
        }
        return orders.findById(orderId)
                .map(order -> tenantId.equals(order.getTenantId())
                        && order.canBeReadBy(subject))
                .orElse(false);
    }
}
~~~

This is a structural example: types `OrdersRepository`, `OrderView`, `OrderNotFoundException`, and `order.canBeReadBy` belong to the application domain. Spring Security classes must be imported and `#orderId` must be resolvable by SpEL (e.g., retaining parameter names in the build or using `@P` where needed).

**Key point:** `@PreAuthorize` runs **after** Spring Security has verified the bearer access token. The domain policy reads claims from the authenticated principal and real order data. For opaque tokens, principal/token attributes and the `Authentication` type may differ; use a consistent profile-based adapter rather than casting every request to `JwtAuthenticationToken`.

The application also needs policies for PUT/PATCH/DELETE, operation restrictions, and endpoints not shown in the example; default deny is set to avoid accidentally leaving routes exposed. These checks do not perform consent UI: **consent lives at the AS**, while the API enforces authorization.

### 9.3. Introspection for Opaque Tokens

For opaque access tokens, the application can be configured as:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: EXTERNAL_SECRET_REFERENCE
~~~

`EXTERNAL_SECRET_REFERENCE` is only a placeholder; real credentials must come from a secret manager/appropriate secure mechanism. The API trusts only the designated introspection endpoint, authenticates when calling it, verifies `active` and binds to the right resource/audience, and then evaluates scope/tenant/domain policy based on the AS response. `active: true` **does not automatically** allow every action; if introspection fails or cannot be verified, fail closed.

## 10. Lifecycle of Consent, Scope, and Tokens

Consent and access tokens have **different lifecycles**. An application may retain a consent record so it does not prompt again next time, while an access token lives only a few minutes. Conversely, removing consent at the AS does not guarantee every already-issued JWT is immediately invalidated at the resource server.

~~~mermaid
flowchart TD
    C["Client requests scope"] --> P["AS checks consent + policy"]
    P --> G{"Granted?"}
    G -->|"No"| D["Deny or require valid authorization"]
    G -->|"Yes"| T["Issue access token with aud/scope/TTL"]
    T --> A["RS verifies token and authorizes"]
    A --> V{"Consent/role/policy changed?"}
    V -->|"Not yet"| A
    V -->|"Yes"| R["AS updates grant/state or denies next issuance"]
    R --> X["RS checks state/ACL or waits for token expiry per policy"]
~~~

| Event | Potential Impact | Must Be Explicitly Designed |
| --- | --- | --- |
| User denies consent | No grant created for the unapproved scope | Application must handle missing permission without looping |
| User revokes consent | AS stops/revokes grant or tokens per implementation | Are already-issued JWTs and refresh tokens revoked? |
| Admin blocks app or scope | AS can refuse issuing new tokens | Do still-valid tokens need immediate blocking at the RS? |
| User demoted/removed from tenant | Domain policy no longer allows access | Does the API check current ACL or trust token snapshot? |
| Access token hits `exp` | RS rejects expired token | Client requests a new access token through a valid flow |
| Refresh token revoked/rotation fails | Cannot obtain new tokens with that refresh token | Handle re-authentication and stolen-token incidents |
| Client credential compromised | Others can request tokens within client permissions | Rotate credentials, audit tokens, incident revocation plan |

RFC 7009 defines the token revocation endpoint in OAuth 2.0, but whether revocation **takes immediate effect** across every RS still depends on token format and status-checking design. Locally verified JWTs may remain usable until `exp` without a denylist/introspection/additional controls. Opaque tokens can reflect `active: false` via introspection, though caching `active: true` responses still introduces revocation latency.

### 10.1. When a Refresh Token Requests New Scopes

Under OAuth 2.0, scopes requested when using a refresh token **must not expand** beyond what the resource owner originally granted; if the client requests fewer, it may downscope depending on AS capability. Requesting additional permissions must go through a valid authorization flow and policy, rather than turning a refresh token into administrative privilege. When the AS handles renewals or a grant is revoked, the client must accept being unable to obtain new tokens.

**Do not conflate three separate things**: deleting UI consent/grant, revoking a refresh token, and invalidating already-issued access tokens. They may require distinct APIs/operational actions and revocation SLA testing.

## 11. Scope and Consent Design Risks

| Risk | Scenario | Control |
| --- | --- | --- |
| **Over-scoping** | Client only needs read but requests `orders.*` or `orders.admin` | Least privilege; per-client scope allowlist |
| **Consent phishing** | Adversary creates an app resembling an internal app, requesting `orders.export` | Client/publisher verification, clear consent UI, and admin policy |
| **Client-side scope escalation** | Client sends `scope=orders.write` in token request | AS validates grant and policy, never trusts request blindly |
| **Cross-resource confusion** | Validly signed token has `scope=orders.read` but `aud=billing-api` | RS verifies appropriate audience |
| **Cross-tenant access** | Alice has read scope but queries another tenant's order | Verify tenant/ownership against actual data |
| **Token theft/replay** | Broad-scoped JWT leaked via logs | Short TTL, narrow scope/audience, strip tokens from logs, mTLS/DPoP where appropriate |
| **Stale consent/role** | Admin revokes permission while old token is still valid | State revocation/updates and real-time domain authorization |
| **Wrong string matching** | `orders.readonly` bypasses `contains("orders.read")` check | Exact scope token matching per profile |
| **Token type confusion** | API accepts an ID token with permission-looking claims | Accept only access tokens of the right type/audience/profile |
| **Scope name collision** | Two APIs both use `read` and share tokens | Scope namespacing, aud/resource binding, issuer policy |

### 11.1. How Does Consent Phishing Happen in Practice?

An untrusted app impersonates `Sales Dashboard Pro` and requests `orders.read orders.export`. Users recognize the familiar name and click approve. The AS might issue a token if the organization allows that app to request scopes and the user has permissions. The attacker uses the token within its granted scope to export data.

The issue here is not necessarily an invalid JWT signature: the token **can be completely valid**. Controls are needed at client registration, publisher identity verification, approved app allowlists, scope policies, consent UX, and grant/token revocation capabilities. The AS and RS should audit permission grants and access trails without logging raw bearer tokens.

### 11.2. Overly Broad Scopes and Stolen Tokens

If a token with `orders.read orders.write orders.export` is leaked, anyone holding the token can replay it across those permissions until expiration or invalidation, unless **sender-constrained tokens** are used and the API verifies the binding. DPoP (RFC 9449) or mTLS certificate-bound access tokens (RFC 8705) help reduce bearer token copying risks when properly supported; they do not replace scope, tenant, and resource policy checks.

Narrowing scope and audience **reduces the blast radius** of a leaked token; short TTL **reduces the duration of exposure**. No single control replaces sound token issuance, storage, revocation, and monitoring processes.

## 12. Three Case Exercises

### Case A: User Approves Higher Permissions Than Client Is Allowed

`sales-dashboard` is only registered for `orders.read` yet requests `orders.read orders.write`. Alice clicks approve on both on a self-created screen shown by the app.

**Question:** Can the AS grant `orders.write` based on that "Allow" button?

**Answer:** It must not exceed client/AS policy. Only consent trusted and verified by the AS in a valid grant is meaningful; all scopes must still remain within client and resource-owner permissions per policy. The AS can reject the request or issue a narrower set per contract.

### Case B: Valid Token but Customer Is in Another Tenant

Alice's token has a valid signature, `aud=orders-api`, `scope=orders.read`, `tenant_id=shop-a`. Alice calls `GET /orders/999`, but order 999 belongs to `shop-b`.

**Question:** Are scope and consent enough to return the data?

**Answer:** No. The RS must verify the actual resource and tenant, then deny. If the API only checks `orders.read`, a broken object-level authorization vulnerability exists.

### Case C: Admin Revokes Consent While JWT Is Still Valid

An admin revokes the dashboard's grant at 10:00. A JWT with `orders.read` was issued at 09:59 with `exp` at 10:04. `orders-api` validates JWTs completely offline.

**Question:** Is the token immediately invalidated at 10:00?

**Answer:** That cannot be assumed by default. The API may continue accepting the token until `exp` unless it checks additional state or domain policy. The design must define the revocation mechanism and acceptable latency.

## 13. Checklist and Self-Check Questions

Before deploying a scope and consent system:

1. **Scope taxonomy:** Does each scope have a clear name, purpose, target API, and permissions? Are any scopes too broad?
2. **Client policy:** Which scopes is the client allowed to request by grant type, tenant, and registration?
3. **User/admin consent:** Does the consent screen accurately describe permissions, client origin, and revocation? Are there pre-approval policies and permission limits?
4. **AS issuance:** Are actually granted scopes within policy? When scopes are reduced, does the token response reflect the result? Is there aud/resource binding?
5. **Token validation:** Does the RS check issuer, JWT signature or opaque introspection, audience, expiration, and proper access token type?
6. **Authorization:** Does the RS check exact scopes and record/tenant permissions for the verified principal?
7. **Lifecycle:** When consent is withdrawn, a user changes roles, or refresh/access tokens expire or are revoked, when does it take effect?
8. **Threat defense:** Are tokens protected in transit/storage, excluded from bearer logs, and monitored for consent phishing, over-scoping, and token replay?
9. **Tests:** Do tests cover wrong-audience tokens, missing scopes, cross-tenant access, withdrawn consent, AS timeouts, role changes, and still-valid tokens?

**Question 1:** Client requests `orders.read orders.write`, AS returns only `scope=orders.read`. Can the client call POST to edit orders?

**Answer:** No. The actual granted permission is only `orders.read`. POST requests requiring write scope must be rejected.

**Question 2:** Alice approves `orders.read`. Does that allow the dashboard to read all company orders?

**Answer:** No. The API must still check Alice's permissions by tenant, record, account state, and business policy.

**Question 3:** Does a job using client credentials always have to show a user consent screen?

**Answer:** No. Client credentials do not involve an interactive end-user; permissions are granted per client registration and AS/admin policy.

**Question 4:** Can an access token with `scope=orders.read` and `aud=payments-api` be used at `orders-api`?

**Answer:** No. Audience and intended token purpose are mandatory checks independent of scope.

**Question 5:** Does revoking consent at the AS guarantee already-issued JWTs expire immediately?

**Answer:** Not necessarily. It depends on the revocation mechanism and how the RS validates tokens; TTL, denylist, introspection, or domain-state checks are needed depending on requirements.

**Question 6:** Is `openid email profile` equivalent to the `orders.read` scope?

**Answer:** No. OIDC scopes pertain to authentication and user claims; order-reading permissions belong to separate API/business policies.

## Reference Standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): `scope`, authorization grant, consent/authorization, token response, and refresh token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token, `401/403`, and `insufficient_scope`.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `openid`, `profile`, `email`, `offline_access` scopes and consent in OIDC.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting the authorization code flow.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): constraining tokens by resource/audience.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `scope`, `aud`, `iss` claims and token profile requirements.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): metadata and status of opaque tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegation across services/actors under supported models.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security best practices.
- [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705) and [RFC 9449 — DPoP](https://www.rfc-editor.org/rfc/rfc9449): limiting the use of stolen tokens.

**Key point to remember:** Scope describes the access permissions that the client **requests** or the AS **grants**, consent is approval from an authorized party in applicable flows, and **scope policy** constrains granted permissions by client/user/tenant/resource and organizational policy. The resource server must still verify the token, audience, scope, and permissions on each resource. Neither clicking "Allow" nor a valid `scope` claim automatically permits access beyond policy.
