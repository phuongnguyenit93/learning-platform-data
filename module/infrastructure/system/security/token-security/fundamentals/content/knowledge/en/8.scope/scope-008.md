# Scope in Access Tokens

An expense-management app is permitted by a user to **read invoices**, but not to **delete invoices**. When the app calls Invoice API, how does the API distinguish the two operations? In OAuth 2.0, **scope** is a way to express the access boundary an Authorization Server (AS) has granted to an access token. For instance, a token carrying `invoice:read` can be used to **request** reading invoices, yet is not implicitly permitted to delete invoices.

There is an important boundary: **scope is not the entire authorization policy**. A token with `invoice:read` does not mean permission to read **every invoice**. The API must still check principal, client/actor, tenant, per-resource permissions, and business state. Conversely, owning an invoice does not allow a token lacking the mandatory scope to call the endpoint.

In the **Security Token Security Fundamentals** module, this lesson focuses on how **scopes are requested, issued, represented, and verified in access tokens**, placed in the context of JWTs, opaque tokens, OAuth 2.0/OIDC, audience, token lifecycle, and abuse prevention. The goal is properly enforcing the **least privilege** principle: granting and using only necessary permissions, at the right API, within the principal's actual limits.

## 1. What Is Scope and What Is It Not?

**Scope** in OAuth 2.0 consists of access-boundary identifier strings whose interpretation is agreed upon by the **Authorization Server** and **Resource Server**. OAuth does not impose fixed values like `invoice:read` or `payment:create`; those are names designed by the system itself.

Example:

| Illustrative Scope | Meaning per API Contract | Example Operation |
|---|---|---|
| `invoice:read` | May request reading permitted invoices | `GET /api/invoices/{id}` |
| `invoice:create` | May request creating invoices | `POST /api/invoices` |
| `invoice:write` | May request editing certain invoice fields | `PATCH /api/invoices/{id}` |
| `invoice:approve` | May request approving invoices | `POST /api/invoices/{id}/approve` |
| `report:export` | May request exporting reports | `POST /api/reports/export` |

Each scope must be **precisely defined**—for instance, does `invoice:write` include changing approval status, or must approval require a separate scope? Without a contract, two services may interpret the same name in two ways, causing privilege escalation or false denials.

### Distinguishing Related Concepts

| Component | Question Answered | Why It Does Not Replace Scope |
|---|---|---|
| **Issuer — `iss`** | Who issued the token? | A trusted issuer does not mean the token was granted every permission |
| **Audience — `aud`** | Which resource server is the token intended for? | Right recipient does not specify which actions are allowed |
| **Subject — `sub`** | Which principal does the token describe? | Identity does not automatically grant access permissions |
| **Client — `client_id`** | Which client received the token, per token profile? | A registered client does not mean full privileges |
| **Scope — `scope`** | Which access boundary was the token granted? | Does not identify which specific records/tenants are permitted |
| **Role/permission** | Which roles and business permissions does the principal hold? | Roles can change and depend on organization, tenant, and resource |
| **Ownership/relationship** | What relationship does the principal have with a record? | Having a relationship does not make a scope-deficient access token sufficient |

Think of scope as **the capability limit written on a power of attorney**: the document permits only *the category of action*, while the custodian of the resource must verify *the right object and conditions*.

## 2. How Does Scope Flow Through OAuth 2.0?

For user-involved flows, a client may request one or more scopes in the **Authorization Code Flow**. The AS evaluates client permissions, user permissions, policies, and approval where applicable, and then grants the **actual scope**. A client cannot decide on its own which scopes it was granted simply by sending the `scope` parameter.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Mai (resource owner)
    participant C as Expense App (client)
    participant AS as Authorization Server
    participant API as Invoice API (resource server)
    U->>C: Connect account to view invoices
    C->>AS: Authorization request: scope=invoice:read invoice:write, PKCE
    AS->>AS: Check client, permissions, and policy/consent
    U->>AS: Authenticate, confirm permissions if requested
    AS-->>C: Authorization code via redirect
    C->>AS: Exchange code with code_verifier
    AS-->>C: Access token, actual granted scope: invoice:read
    C->>API: GET /invoices/42 + access token
    API->>API: Verify token, aud, scope, and record permissions
    API-->>C: Return permitted invoice or deny
~~~

In the example, the client **requested** `invoice:read invoice:write` yet the AS **granted** only `invoice:read`. The client must never treat its original request as granted permission. The AS can grant a narrower permission set per policy, or reject if conditions are unsuitable.

**OAuth 2.0 (RFC 6749)** uses the `scope` parameter as a space-delimited string of scopes. If the actually granted scope **differs** from the requested scope, the AS must inform the client of the granted scope in the token response per protocol rules; when identical, the response field may be omitted where appropriate. In real applications, follow the AS's profile and verify actual permissions in the access token/context returned by the AS.

An illustrative token response:

~~~json
{
  "access_token": "eyJ...redacted...",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "invoice:read"
}
~~~

The `scope` field in the **token response** informs the client of granted scopes; it is not necessarily the internal structure of the access token. With **opaque access tokens**, clients usually cannot read internal claims. With **JWT access tokens**, the Resource Server can inspect `scope` in the verified payload if the token profile uses that representation.

### Scope Does Not Equal Consent

Scope describes the access boundary granted by the AS. **Consent** is the process by which a principal/administrator permits client access when policy requires; a consent screen is not always shown. The AS must still check whether the client is allowed to use the grant, access scope, and target resource. A client holding `invoice:read` does not automatically gain permission to read every user's invoices.

### Scope in `client_credentials`

When a scheduled service uses the `client_credentials` grant, there is not necessarily an end-user:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-authentication-redacted>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=invoice%3Areconcile
~~~

The AS can grant `invoice:reconcile` to the service per registered permissions. This token describes **service permissions**, not proof that a human user consented for the service to act on their behalf. The API must enforce service policies and never trust a self-declared `X-User-Id` to turn a service token into a user token.

## 3. How Is Scope Represented Inside an Access Token?

OAuth 2.0 **does not require** access tokens to be JWTs. An access token may be a JWT, an opaque token, or any format supported by the AS and resource server. **Token format** and **granted scope** are two independent conceptual dimensions.

### JWT Access Tokens

With the **JWT Profile for OAuth 2.0 Access Tokens (RFC 9068)**, `scope`—when present—is a **JSON string** containing space-separated scopes. Illustrative payload example:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user:mai",
  "aud": "invoice-api",
  "client_id": "expense-web",
  "scope": "invoice:read invoice:create",
  "iat": 1800000000,
  "exp": 1800000900,
  "jti": "token-001"
}
~~~

Interpretation **after the token is verified**:

- `iss`: the AS that issued the token; the Resource Server must trust the issuer per configuration.
- `sub`: the subject described by the token per profile; may be a user or a service.
- `aud`: intended recipient API. `invoice-api` must check it is in the audience.
- `client_id`: client issued the token per profile; does not by itself prove the bearer holder is the legitimate client.
- `scope`: two **distinct** values `invoice:read` and `invoice:create`.
- `exp`: expiration time as NumericDate; check timestamps and status per policy.

**Never use claims from a merely Base64URL-decoded JWT** for authorization. The API must verify signature, trusted algorithm/key, issuer, audience, expiration, token type/profile, and other conditions before using `scope`.

### Opaque Access Tokens

Example client receiving an opaque token:

~~~json
{
  "access_token": "tkn_kX4H...opaque...",
  "token_type": "Bearer",
  "scope": "invoice:read",
  "expires_in": 900
}
~~~

The resource server cannot infer scope from an opaque string. It can use **OAuth 2.0 Token Introspection (RFC 7662)** over a trusted channel:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user:mai",
  "client_id": "expense-web",
  "aud": "invoice-api",
  "scope": "invoice:read",
  "exp": 1800000900
}
~~~

The API must verify `active`, target resource/audience, trusted issuer/context, expiration, and scope per contract. **Introspection does not perform data-level authorization on its own.** If lookup results are cached, revocation or permission-change latency must be considered and an appropriate cache duration set.

### Provider-Defined Alternative Representations

Some issuers use `scp` with an **array** type, or `roles`/`permissions` inside access tokens. These are **provider-specific contracts** and must not be assumed equivalent to RFC 9068's string `scope` claim:

~~~json
{
  "scp": ["invoice:read", "invoice:create"]
}
~~~

Convert `scp` into authorities only after the Resource Server **accepts the corresponding profile** and verifies data type, issuer, audience, and values. Never assume every claim named similarly to scope is a valid permission.

### OIDC Scopes Are Not Direct API Permissions

In OpenID Connect, scopes like `openid`, `profile`, and `email` pertain to requesting OIDC functions/claims per protocol. They **do not automatically grant** clients permission to call business endpoints such as `POST /api/invoices/{id}/approve`. The **ID token** is used for user authentication at the client, not as an access token for resource APIs. APIs must validate an **access token matching audience and purpose**, rather than accepting an ID token simply because `sub` or `email_verified` is present.

## 4. Reading and Matching Scope Safely

**Scope values are case-sensitive** per OAuth 2.0. `invoice:read`, `Invoice:Read`, and `invoice:READ` are distinct values unless the AS and API share a special contract—though silent normalization in the security layer easily introduces ambiguity.

When scope is encoded as an OAuth string, it comprises **multiple space-separated tokens**. Never check via substring:

~~~text
requiredScope = "invoice:read"

granted = "invoice:read invoice:create"
  -> ALLOW at scope layer for read operation

granted = "invoice:read:any"
  -> DENY: different name, not invoice:read

granted = "invoice:read-only"
  -> DENY: different name, despite sharing prefix

granted = "Invoice:Read"
  -> DENY: different casing

granted = "invoice:write"
  -> DENY: write does not imply read
~~~

**Do not assume implicit hierarchy** between scopes. If `invoice:admin` includes reading, writing, and approving, the system must define this explicitly in policy; never infer it just from colons or the word "admin." Overly generic scopes like `read` and `write` can collide across multiple APIs; consider namespacing by resource/action.

### Simple Pseudocode Checker

~~~text
function hasScope(verifiedTokenContext, requiredScope):
    if verifiedTokenContext.invalid:
        return false
    granted = verifiedTokenContext.grantedScopes  // set parsed per profile
    return granted.containsExactly(requiredScope)
~~~

If directly parsing a `scope` claim under a profile requiring a JSON string, the process must:

1. Verify the claim is a **string**, not an array/object/null.
2. Split into individual scope-tokens per profile rules, discarding invalid delimiters or rejecting malformed tokens.
3. Match scope **intact**, without ad hoc string concatenation, prefixes, or regexes.
4. Check token and business permissions **before executing the action**, not only in the UI.

For HTTP bearer tokens, APIs should prefer mature OAuth/resource-server libraries to parse and validate claims instead of writing custom token decoders.

## 5. From Scope to Authorization Decisions at the API

Suppose Mai belongs to tenant A and owns invoice `INV-42`. Binh belongs to tenant B and owns invoice `INV-99`. Expense App holds an access token associated with Mai:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user:mai",
  "aud": "invoice-api",
  "scope": "invoice:read invoice:write",
  "tenant_id": "tenant-a",
  "exp": 1800000900
}
~~~

The API must verify **multiple layers simultaneously**:

| Check | Question | Example Result |
|---|---|---|
| **Token validation** | Does token have right issuer, signature/status, and expiration? | Token valid |
| **Audience** | Does `aud` contain `invoice-api`? | True |
| **Scope** | Does read operation have granted `invoice:read`? | True |
| **Subject/actor** | Who is represented and which client/service is acting? | Mai; Expense App |
| **Tenant/resource policy** | Does invoice belong to the tenant and boundary Mai may view? | `INV-42` yes; `INV-99` no |
| **Business constraints** | Is record locked, awaiting approval, or under other limits? | Depends on operation |

**Result:** Expense App can read invoice `INV-42` if all policies pass, yet cannot read `INV-99` merely because it has `invoice:read`. If the token lacks `invoice:delete`, it cannot delete any invoice, even Mai's own invoice.

### Permission Layers: Functional, Object, and Property

- **Functional authorization:** scope/permission allowing calling a feature, e.g., `invoice:approve` for the approval endpoint.
- **Object-level authorization:** which records may the user/service act upon? Must check owner, tenant, and real access relationships.
- **Property-level authorization:** which fields may be viewed/edited? `invoice:write` does not mean freely editing `approvedBy`, `tenantId`, or `isAdmin`.
- **Contextual constraints:** invoice status, time, separation of duties, authentication freshness for sensitive transactions.

Scope is one part of **policy enforcement**, not a replacement for the remaining layers.

### Illustrative Endpoint Matrix

| Endpoint | Minimum Scope | Mandatory Additional Checks |
|---|---|---|
| `GET /api/invoices/{id}` | `invoice:read` | Right tenant, permission on invoice, filter returned fields |
| `GET /api/invoices` | `invoice:read` | Return only records caller may view; constrain data in query |
| `POST /api/invoices` | `invoice:create` | Reject unauthorized tenant/owner, validate data |
| `PATCH /api/invoices/{id}` | `invoice:write` | Right record, edit only permitted fields, allowed state |
| `POST /api/invoices/{id}/approve` | `invoice:approve` | Approver role, separation of duties, state, step-up if policy requires |
| `DELETE /api/invoices/{id}` | `invoice:delete` | Right principal/tenant, state allows deletion, audit log |

These scope names are only examples. If the policy uses **RBAC/ABAC/ReBAC**, the resource server must combine roles, attributes, and relationships instead of relying solely on scope.

## 6. At Which Boundary Does the Resource Server Enforce Scope?

Clients cannot be trusted to decide whether they hold enough scope. The backend must check before returning data or mutating state.

~~~mermaid
flowchart TD
    A["Client sends access token and request"] --> B{"Token intended for API, still valid?"}
    B -- "No" --> X["401 invalid_token"]
    B -- "Yes" --> C{"Intact scope present for action?"}
    C -- "No" --> Y["403 insufficient_scope"]
    C -- "Yes" --> D["Load/lock resource within permitted scope"]
    D --> E{"Does principal/client have permission on record and tenant?"}
    E -- "No" --> Z["403 or 404 per policy"]
    E -- "Yes" --> F{"Are state and business conditions valid?"}
    F -- "No" --> W["Reject per policy"]
    F -- "Yes" --> G["Execute and write safe audit"]
~~~

An **API gateway** can check tokens or coarse scopes to reject early, yet the **resource server** must still protect every entry path (REST, gRPC, GraphQL, WebSocket, job/queue consumer) per policy. The gateway does not know full invoice ownership; internal calls or background tasks may also bypass the gateway.

### Pseudocode Check Before Reading an Invoice

~~~text
function getInvoice(request, id):
    ctx = validateAccessToken(
        request.bearer,
        issuer = "https://auth.example.test",
        audience = "invoice-api",
        purpose = "access"
    )
    if ctx.invalid:
        return HTTP_401

    if not ctx.grantedScopes.containsExactly("invoice:read"):
        return HTTP_403_insufficient_scope

    invoice = repository.findWithinTenant(id, ctx.verifiedTenant)
    if invoice == null:
        return HTTP_404

    if not policy.canRead(
        subject = ctx.subject,
        clientOrActor = ctx.clientOrActor,
        invoice = invoice
    ):
        return HTTP_403_or_404_by_policy

    return HTTP_200_with_allowed_fields
~~~

Fields such as `verifiedTenant`, `clientOrActor`, and `grantedScopes` are **context constructed by the API from verified token/introspection and trusted permission sources**, not mandatory claims guaranteed in every JWT. If tenant or membership permissions can change, the API can look up **current** permissions rather than relying solely on claims from token issuance time.

## 7. Implementing Scope with Spring Security (Java)

In Spring Security 6.x, a Resource Server using JWTs typically maps scopes into authorities with the `SCOPE_` prefix. For example, a token with `scope: "invoice:read invoice:create"` can produce `SCOPE_invoice:read` and `SCOPE_invoice:create` authorities. This is common behavior and can be customized in `JwtAuthenticationConverter`.

Example endpoint scope configuration:

~~~java
@Configuration
@EnableMethodSecurity
class ApiSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/invoices/**")
                .hasAuthority("SCOPE_invoice:read")
            .requestMatchers(HttpMethod.POST, "/api/invoices")
                .hasAuthority("SCOPE_invoice:create")
            .requestMatchers(HttpMethod.POST, "/api/invoices/*/approve")
                .hasAuthority("SCOPE_invoice:approve")
            .requestMatchers(HttpMethod.PATCH, "/api/invoices/**")
                .hasAuthority("SCOPE_invoice:write")
            .anyRequest().denyAll()
        );
        http.oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

This is an **incomplete illustrative sample**: you must configure a trusted issuer/JWK source, `aud=invoice-api` validator, algorithm/token profile, CSRF/CORS handling depending on architecture, and any remaining routes (such as DELETE). `denyAll` prevents new endpoints from accidentally becoming public.

**Matcher ordering note:** broad rules can shadow specific rules. For instance, placing `POST /api/invoices/**` before `POST /api/invoices/*/approve` can assign the wrong scope to the approval route. Verify rule order and test each real HTTP method/path.

Checking scope with Spring Security is only the **functional permission** layer. The service still needs object-level authorization:

~~~java
@Service
public class InvoiceQueryService {
    private final InvoiceRepository repository;
    private final InvoicePolicy policy;

    public InvoiceDto getInvoice(UUID id, VerifiedPrincipal principal) {
        Invoice invoice = repository
            .findByIdAndTenantId(id, principal.tenantId())
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND));

        if (!policy.canRead(principal.subjectId(), invoice)) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }

        return InvoiceDto.fromAllowedFields(invoice, principal);
    }
}
~~~

`VerifiedPrincipal` and `InvoicePolicy` in the example are **application-defined types** that must come from verified context. Never allow the frontend to pass a body containing `subjectId` or `tenantId` and trust it as authority. Update features must re-check business conditions inside a transaction to avoid race conditions/TOCTOU.

### If the Issuer Uses a Claim Other Than `scope`

When an issuer uses an array-typed `scp` or different syntax, configure a corresponding converter **only when permitted by the token profile**. Do not automatically accept every `roles`, `permissions`, or `scp` claim from any issuer. Keep the trusted issuer set, audience, claim type, and authority mapping explicit in configuration and tests.

## 8. Scope in Multi-API Systems and Token Exchange

Scope must not be evaluated independently of **audience**. A token with `invoice:read` but `aud=report-api` must be **rejected by Invoice API**, because the token is not intended for Invoice API.

~~~text
Token A:
  aud   = report-api
  scope = "invoice:read"

Request to Invoice API:
  -> DENY: wrong audience, despite having invoice:read scope name
~~~

When service A needs to call API B on behalf of a user, never forward the access token with A's audience verbatim to B. If supported by the AS, **OAuth 2.0 Token Exchange (RFC 8693)** can issue a downstream token with audience B and appropriately reduced scope.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Report API
    participant AS as Authorization Server
    participant B as Invoice API
    C->>A: Access token aud=report-api
    A->>A: Verify token and permissions at A
    A->>AS: Token exchange requesting aud=invoice-api, scope=invoice:read
    AS->>AS: Verify grant, actor/client, and delegation limits
    AS-->>A: Downstream access token with appropriate granted scope
    A->>B: Call Invoice API with token meant for B
    B->>B: Verify aud, scope, and record-level permissions
    B-->>A: Permitted data
~~~

Never add `scope`, `sub`, or `aud` to a JWT yourself and treat it as a new token. A downstream token is valid only when confirmed by a trusted AS/issuance mechanism with proper audience, actor, and permission constraints.

### Downscoping

Suppose a client was granted both read and write permissions for invoices, yet Report API only needs read access to compile reports. The token sent to Invoice API **should carry only `invoice:read`**, without `invoice:write`. Reducing permissions at the **point of token issuance** limits consequences if the token leaks.

**Resource Indicators (RFC 8707)** allow clients to specify the target resource when requesting a token under supported AS profiles. Scope answers "what can be done?", while resource/audience answers "where?". If a system allows the same scope name across multiple APIs, the APIs must still distinguish audience and define permissions per their own resource.

## 9. Scope and Token Lifecycle: Refresh, Revocation, Changing Permissions

**An access token holds scopes granted at issuance time.** When a user loses a role or is removed from a tenant, a self-contained token like a JWT may remain valid until `exp` if the RS does not look up fresh permission state. Opaque tokens via introspection can reflect nearer-real-time status, though they still depend on caching and how the AS updates data.

Key principles:

1. **Scopes granted in a token cannot be self-escalated.** A client wanting additional scopes must go through the AS and issuance policy; never edit payloads or spoof roles to elevate rights.
2. **Refresh tokens do not prove new permissions or re-authentication.** Exchanging a refresh token can obtain a new access token within grant/AS limits; the AS decides granted scopes and can deny if grants/permissions changed.
3. **Revoking critical permissions** requires a plan: short token lifetimes, introspection, revocation lists/permission versions, or looking up current entitlements, depending on architecture.
4. **Stolen bearer tokens** can be replayed at the matching API while valid, even with narrow scopes. Use HTTPS/TLS, protect storage, avoid logging tokens, and consider mTLS/DPoP or sender-constrained tokens if supported.
5. **Sensitive actions** may require re-authentication/step-up and transaction confirmation in addition to scope and business permissions.
6. **Audit logging** of subject, client/actor, resource, action, and permission decisions; never log raw bearer/refresh tokens.

Every time an access token is used, the RS must verify **exact issuer, audience, validity, and scope/permissions**. Scope does not replace those steps.

## 10. Common Scope Design Mistakes

| Mistake | Risk | Fix |
|---|---|---|
| Treating **requested** scope as **granted** scope | Client uses permissions not approved by AS | Rely on token/permission context verified by AS |
| Checking `scope.contains("read")` | `invoice:read:any` mistaken for `invoice:read` | Split scopes and compare whole tokens |
| Assuming `invoice:write` implies `invoice:read` | Infers rights beyond contract | Define explicit permission relationships; check exact match |
| Token has right scope yet wrong `aud` | Token from API A used at API B | Check audience of the current resource server |
| Checking only scope, skipping owner/tenant | BOLA/IDOR, reading others' records | Check object-level/tenant and data filters |
| Using overly broad scopes like `admin` across APIs | Leaked token has massive impact | Separate rights by action/resource; downscope on issuance |
| Trusting client-sent `roles`/`scope` in headers | Permission spoofing | Use only context verified from trusted issuer/policy |
| Conflating scope in user tokens and service tokens | Service impersonates users, bypasses policy | Separate grant, subject, client/actor, and business rights |
| API accepts OIDC ID token instead of access token | Confuses token purpose and audience | Accept only access tokens with API-appropriate profile |
| Scope remains in old token after role revocation | Continued access beyond current entitlements | Token TTL policies, entitlement/status/revocation checks |
| Inconsistent scope naming across services | Inconsistent authorization | Maintain a scope catalog with contracts and tests |

**A key part of least privilege is "do not grant scopes unless needed,"** not just "the API checks scopes after already over-granting permissions." Issuance, storage, transport, and enforcement must be designed consistently.

## 11. HTTP Responses When a Token Is Invalid or Lacks Scope

For a Resource Server using OAuth 2.0 Bearer Tokens (RFC 6750), distinguish:

| Scenario | Typical Code | Meaning |
|---|---|---|
| No access token on a private API | **401 Unauthorized** | No valid token provided to verify |
| Invalid signature, expired, wrong issuer/audience/token type | **401 Unauthorized** | `invalid_token` — token is invalid for this API |
| Valid token yet missing required scope | **403 Forbidden** | `insufficient_scope` — insufficient permission scope |
| Right scope yet no permission to view record/tenant | **403** or **404** per policy | Lacks object permission; can hide record existence |

Example HTTP response:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="invoice:approve"
Cache-Control: no-store
~~~

The challenge's `scope` parameter can indicate the needed scope; this is **information about required permissions**, not a permission grant. The client must request re-issuance from the AS if policy permits. Do not return overly detailed info about resources the caller lacks rights to, and never write tokens into responses or logs.

## 12. Testing Scope: Authorized and Unauthorized Cases

An API checks scopes properly only when **valid tokens lacking appropriate permissions are safely rejected**.

| Case | Condition | Expectation at Invoice API |
|---|---|---|
| Token with `invoice:read` | Right issuer/audience; principal owns invoice | Allow read if all other policies pass |
| Token with only `invoice:write` | Calls endpoint requiring `invoice:read` | **403**, unless an explicit permission inclusion rule is defined |
| Token with `invoice:read:any` | Endpoint requires exact `invoice:read` | **403**, no substring matching |
| Token with `Invoice:Read` | Endpoint requires `invoice:read` | **403**, case-sensitive |
| Token missing required scope claim | Valid token yet lacks functional permission | **403** |
| Token with multiple valid scopes | `invoice:read invoice:create` | Allow only operations matching granted scopes |
| Token has right scope yet wrong audience | `aud=report-api` | **401**, token not meant for Invoice API |
| Token has right scope yet wrong tenant | Mai (tenant A) requests tenant B invoice | **403/404**, leak no data |
| Invalid signature or expired token | Payload claims `invoice:approve` | **401**, do not trust claims |
| `client_credentials` token | `sub` is a service, no human user | Allow only service rights per policy |
| User token has approval scope yet role removed | Current entitlement no longer exists | Deny per current-entitlement policy |
| New access token from refresh token | AS grants narrowed scope | Use only **newly granted scopes** |
| Sending OIDC ID token with `openid` | ID token calls invoice endpoint | **401**, wrong purpose |
| Gateway checks scope yet backend called directly | Request bypasses gateway | Backend must still reject if unauthorized |
| Batch containing invoices across tenants | Has `invoice:approve` yet some IDs outside permissions | Do not approve unauthorized IDs; handle atomically/partially per policy |

### Case Exercise

A system has two APIs:

~~~text
Invoice API:
  audience = invoice-api
  read     = invoice:read
  approve  = invoice:approve

Payment API:
  audience = payment-api
  create   = payment:create
~~~

Mai belongs to tenant A and only has permission to view invoice `INV-42`. A client has a verified access token:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user:mai",
  "aud": "invoice-api",
  "scope": "invoice:read payment:create",
  "tenant_id": "tenant-a",
  "exp": 1800000900
}
~~~

Assume the token is unexpired, validly signed, and both scopes were genuinely issued by the AS:

**Question 1: Can invoice `INV-42` be read?**

Possibly, provided the API verifies record permissions, tenant, and business conditions. `invoice:read` is **sufficient regarding scope**, not the whole condition.

**Question 2: Can `INV-42` be approved?**

No, because `invoice:approve` is missing; furthermore, Mai lacks an approver role in this scenario.

**Question 3: Can this token create a payment at Payment API because it has `payment:create`?**

No. `aud=invoice-api`, not `payment-api`. Payment API must reject wrong-audience tokens regardless of payment-related scope names.

**Question 4: What if Mai changes the URL to read invoice `INV-99` belonging to tenant B?**

Invoice API must still reject under object/tenant permissions. Scope does not expand data boundaries.

**Question 5: What if the client edits the token payload to `"scope": "invoice:approve"`?**

Modifying a JWT invalidates the signature (unless the attacker compromised the signing key/trust chain). The API must verify the token before trusting claims and never use client-modified values.

## 13. API Scope Design Checklist

1. **Clear scope definitions:** Does each scope name have unambiguous action/resource semantics, separating high-risk rights?
2. **Least-privilege issuance:** Does the AS check client, user/service, grant, target resource, consent/policy, and grant only permitted scopes?
3. **Requested vs. granted separation:** Does the client use **actually granted** rights rather than parameters it previously requested?
4. **Right representation contract:** Does the API know whether scope is a space-separated string or `scp` per issuer profile, and match full values?
5. **Token and audience verification:** Are JWTs/opaque tokens verified via trusted signature/introspection, with valid `iss`, `aud`, lifetime, and token type?
6. **Resource Server enforcement:** Does every endpoint and sensitive entry point have explicit scope policy, with deny-by-default for new routes?
7. **Data-level permissions:** Are tenant, owner, permission/role, field, and business state checked on the real resource?
8. **Delegation protection:** When service A calls B, does it hold a token matching audience B and downscoped permissions as needed?
9. **Lifecycle management:** How is the impact of revoked permissions, leaked refresh tokens, or stolen access tokens bounded?
10. **Negative testing:** Are there tests for missing scope, case mismatch, similar scope names, wrong audience, forged tokens, wrong tenant, and gateway bypass?

**Key takeaway:** Scope in an access token expresses **the access boundary granted to the token by the Authorization Server**, not a client's self-made claim, nor ownership of every resource. The Resource Server must verify the token's **issuer, audience, purpose, and lifetime**, enforce **scopes per contract**, and continue enforcing **object-level authorization and business conditions**. That is the core of least privilege in OAuth 2.0.

### Reference Standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** `scope` parameter, requested/granted boundaries, grant flows.
- **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage:** `invalid_token`, `insufficient_scope`, and `WWW-Authenticate` responses.
- **RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens:** `scope` claim in JWT access tokens.
- **RFC 7519 — JSON Web Token (JWT):** claims such as `iss`, `aud`, `sub`, `iat`, `exp`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` and `scope` responses from the AS for opaque/reference tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** binding target resources when requesting tokens.
- **RFC 8693 — OAuth 2.0 Token Exchange:** issuing downstream tokens within appropriate boundaries.
- **OpenID Connect Core 1.0:** OIDC scopes/claims and distinguishing ID tokens from API access tokens.
