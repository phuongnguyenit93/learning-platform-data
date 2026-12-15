# Audience and Resource Server

Suppose a user named An logs into a sales application and the app receives a JWT access token with a valid signature. The token was issued for the **Profile API** to view personal profiles. If the application uses that token to call the **Payment API**, should the Payment API accept it simply because the signature is valid and it has not expired?

**No.** An access token must be issued **for the exact resource server** receiving the request. In a JWT, the **`aud` (audience)** claim identifies the recipients the issuer intended the token for. If the Payment API is not within the allowed audience, the API must reject the request, even if `iss` is valid, `sub` is An, and the token carries a seemingly plausible scope.

This is a core trust boundary in the **Claims** chapter of the **Security Token Security Fundamentals** module: an OAuth 2.0/OIDC system must distinguish **who issued the token**, **which service the token is intended for**, **what permissions the token grants**, and **who is allowed to access a specific resource**. Understanding audience properly prevents a token valid at one service from becoming a "master pass" at another service.

**After this lesson, you will be able to:**

- Explain the roles of the **authorization server** and **resource server**, as well as what `aud` expresses in a JWT.
- Distinguish `aud` from `iss`, `sub`, `client_id`, `scope`, and the audience of an **OIDC ID token**.
- Validate audience for JWT access tokens and opaque access tokens via introspection.
- Design audience in multi-API/microservice architectures; understand **resource indicators** and token exchange.
- Identify **token substitution** and **confused deputy** flaws, and test APIs under fail-closed (default-deny) principles.

## 1. Who Are the Authorization Server, Client, and Resource Server?

In OAuth 2.0, the following roles commonly appear:

| Role | Responsibility | Example |
|---|---|---|
| **Resource owner** | Entity with authority over the protected resource; typically a human user | An owns her profile and invoices |
| **Client** | Application requesting a token and using it to call APIs | Sales management application |
| **Authorization Server (AS)** | Authenticates and evaluates grants/policies, issues tokens | `https://login.example.test` |
| **Resource Server (RS)** | API storing/controlling resources; verifies tokens and authorizes requests | Profile API, Invoice API, Payment API |

A system may run the AS and RS within the same product, yet **their protocol roles remain distinct**. Multiple microservices may share one AS while each service has its own audience.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as An
    participant C as Sales App (OAuth client)
    participant AS as Authorization Server
    participant P as Profile API (resource server)
    participant B as Billing API (resource server)
    U->>C: Log in and request to view profile
    C->>AS: Request access token for Profile API
    AS-->>C: Access token aud=profile-api
    C->>P: GET /me + access token
    P->>P: Check issuer, audience, timestamps, and permissions
    P-->>C: Return allowed profile
    C->>B: GET /invoices + same token
    B->>B: aud=profile-api, not billing-api
    B-->>C: Reject token with wrong audience
~~~

**Key point:** The fact that user An has an account at both services does not mean an access token issued for the Profile API is automatically valid at the Billing API.

## 2. What Does `aud` Express?

In JSON Web Tokens (RFC 7519), the **`aud`** (*audience*) claim identifies the recipients that the JWT is intended for. A party processing the JWT must verify that it is one of the allowed intended recipients. In a resource API using **JWT access tokens**, the audience typically represents the **resource server/API** authorized by the AS to accept that token.

Example JWT access token for the **Invoice API**:

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user:an",
  "aud": "invoice-api",
  "client_id": "sales-web",
  "scope": "invoice:read",
  "iat": 1800000000,
  "exp": 1800000900,
  "jti": "token-abc123"
}
~~~

| Claim | Question | Value in Example |
|---|---|---|
| `iss` | **Who issued** the token? | AS at `https://login.example.test` |
| `sub` | Which **subject** does the token describe? | User An, per issuer's contract |
| `aud` | Which **API is intended to receive** the token? | `invoice-api` |
| `client_id` | Which **client** was issued the token by the AS? | `sales-web` |
| `scope` | What **permission scope** was granted to the token? | `invoice:read` |
| `iat`, `exp` | When was the token issued and when does it expire? | NumericDate, in seconds since the Unix epoch |
| `jti` | What is the token identifier, if provided by the profile? | `token-abc123` |

The ID values in this example are illustrative. `client_id`, `scope`, and the detailed semantics of `sub` must be interpreted according to the **access-token profile** agreed upon by the AS and API; not every JWT contains all of these claims.

### Audience Is Not Every Endpoint's URL

An audience may be an identifier such as `invoice-api` or a URI such as `https://api.example.test/invoices`, depending on the AS and resource server configuration. It is **not required** to be the exact HTTP request URL, nor does it necessarily change per path.

For example, the Invoice API has endpoints:

~~~text
GET  https://api.example.test/invoices/42
POST https://api.example.test/invoices
GET  https://api.example.test/invoices/42/items
~~~

All three can share the audience `invoice-api`. Each endpoint still needs **its own scope and permissions**. Conversely, merely having an audience that is a URI with a similar hostname does not permit an API to match by URL prefix.

**Rule:** A resource server must compare `aud` against **its own configured audience identifier**, never using fuzzy matching, hostname guessing, or blindly accepting any string starting with a prefix.

## 3. Data Types of `aud` and How to Validate Properly

Per RFC 7519, `aud` can be:

- **A JSON string** if there is a single audience.
- **A JSON array of strings** if there are multiple audiences.

Both of the following payloads can be valid JWT representations:

~~~json
{
  "aud": "invoice-api"
}
~~~

~~~json
{
  "aud": ["invoice-api", "reporting-api"]
}
~~~

An API with audience `invoice-api` may accept both **from an audience perspective**, if the deployment profile permits it and all other checks pass. The `payment-api` API must not accept this token.

### Do Not Use `substring`, `startsWith`, or Similar-Name Matching

~~~text
expectedAudience = "invoice-api"

aud = "invoice-api"                       -> MATCH
aud = ["profile-api", "invoice-api"]      -> MATCH
aud = "invoice-api-v2"                    -> NO MATCH
aud = "other-invoice-api"                 -> NO MATCH
aud = "https://api.example.test/invoices" -> NO MATCH
    (unless this exact URI is the configured audience)
aud = 123                                 -> INVALID TYPE
aud = ["invoice-api", 123]                -> INVALID TYPE
aud = null                                -> INVALID/MISSING
~~~

Depending on the library, a JWT with `aud` as a string or array may be normalized into a list of strings after parsing. **Only consume the library's output after the JWT has been validated**; never search raw JSON strings with `contains("invoice-api")`.

### When Must a Missing `aud` Be Rejected?

General JWTs treat several registered claims as optional; however, **an API using JWT access tokens under a profile requiring audience** must treat a valid `aud` as mandatory. Without an audience, the API has no proof the token is meant for it and must **fail closed**. When designing an OAuth profile for resource servers, mandate audience rather than letting "missing `aud`" pass through.

### A Multi-Audience Token: Valid Type Doesn't Mean You Should Use It

An AS can issue a token for multiple resource servers when policy and token profile allow, yet doing so increases where a leaked token can be used:

~~~json
{
  "aud": ["invoice-api", "payment-api"],
  "scope": "invoice:read payment:write"
}
~~~

If the Billing UI only needs to read invoices, issuing a token that also carries payment write permissions widens the blast radius of token theft. **Prefer narrowly scoped audiences** aligned with resource server boundaries and grant least privilege. Allowing multi-audience tokens is an AS/resource-server architectural decision for a specific system, not a default benefit.

## 4. How Does `aud` Differ from `scope` and Object Permissions?

These are three separate layers of questions:

1. **Audience:** *Is this token allowed to be sent to this API?*
2. **Scope/functional permission:** *Is this token allowed to request this type of action?*
3. **Object permissions and business conditions:** *Is the subject authorized to perform that action on this specific record?*

Example of An calling `GET /invoices/42`:

| Condition | Token or Data | Outcome |
|---|---|---|
| Wrong audience | `aud=profile-api` | **Reject token** immediately, even with `invoice:read` |
| Right audience, missing scope | `aud=invoice-api`, `scope=invoice:write` | **Deny** read permission |
| Right audience and scope, wrong tenant | `aud=invoice-api`, `scope=invoice:read`, invoice 42 belongs to another tenant | **Deny** per tenant policy |
| Right audience, scope, and data permission | An is authorized to view invoice 42 | **May allow**, if the token and all other conditions are valid |

Note: `scope` can use a space-delimited string of values under the OAuth 2.0 JWT access token profile; scope names like `invoice:read` are business conventions, not mandatory values defined by OAuth. Having a scope **does not by itself prove** the user owns the invoice.

An API must never authorize via the rule "if `aud` matches, allow all endpoints." `aud` identifies the **target recipient**, not the full capabilities of the subject or client.

## 5. OIDC ID Token `aud` Differs from Access Token Audience

In OpenID Connect, an **ID token** is intended for the **client (relying party)** so the client can verify the user's authentication event. Typically, the audience in an ID token contains the application's **OAuth `client_id`**:

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user:an",
  "aud": "sales-web",
  "auth_time": 1799999900,
  "iat": 1800000000,
  "exp": 1800000900
}
~~~

Meanwhile, an access token intended for the Invoice API may have:

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user:an",
  "aud": "invoice-api",
  "scope": "invoice:read",
  "iat": 1800000000,
  "exp": 1800000900
}
~~~

**Never forward an ID token to the Invoice API and treat it as an access token.** Even though both may be JWTs signed by the same issuer's key, their purpose, audience, and validation rules differ. An API must never accept a token merely on the condition "valid signature + `sub` exists."

In token profiles that define `typ` in the JOSE header (such as `at+jwt` for JWT access tokens per RFC 9068), the API must also check the appropriate **token type/profile**. Never rely solely on `typ` while skipping issuer, audience, signature, expiration, or authorization policies.

A **refresh token** is used to request new access tokens at the authorization server; it is not a direct pass to a resource server. Never use refresh tokens or ID tokens as authorization credentials for an API.

## 6. How Does the Authorization Server Choose the Audience?

The audience should never be written into a JWT by the client and sent to an API. The **Authorization Server** decides which resources a token is issued for, based on client registration, grant, scope, policy, and resource requests.

A standard way for a client to express its target resource server is **OAuth 2.0 Resource Indicators (RFC 8707)**. The client can send a `resource` parameter when interacting with the AS to specify the resource it intends to access. This value is a URI identifying the resource per the specification; the specific URI/resource indicator must be accepted and governed by the AS.

Illustrative example of a token request:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication-redacted>

grant_type=client_credentials&
scope=invoice%3Aread&
resource=https%3A%2F%2Fapi.example.test%2Finvoices
~~~

In this `client_credentials` example, a service requests read access to the Invoice API **under the service's own authority**; no end user is required. The AS must authenticate the client appropriately, check whether the service is permitted to request that resource and scope, and then decide whether to issue or deny the token. The example above only illustrates the HTTP shape; actual requests also depend on endpoint configuration and client authentication.

For user-facing applications, the `resource` parameter can also be used in authorization requests and/or token requests depending on the flow and AS support. When using the Authorization Code Flow, the client must adhere to flow controls such as **PKCE**, redirect URIs, and code binding; never skip these controls because `resource` is present.

### Must `resource` and `aud` Always Be Identical?

Not necessarily as **literal strings**. `resource` is a **request parameter** used to indicate the target resource server; `aud` is a **claim issued by the AS** inside a JWT or equivalent AS metadata. How the AS maps a resource URI to an audience identifier depends on the profile and configuration.

Example:

~~~text
Client requested resource:
  https://api.example.test/invoices

AS configured audience for Invoice API:
  invoice-api

JWT access token:
  "aud": "invoice-api"
~~~

This mapping model is only valid if **agreed upon by both the AS and API** under the applicable profile. If the system follows a profile requiring the audience to be the resource URI, follow that profile instead of arbitrarily substituting an alias.

**Never** let a client arbitrarily pick `aud=admin-api` via a parameter and have the AS mint a token exceeding its registered permissions. The AS must verify both which resources the client is allowed to access and which scopes are granted at each resource.

## 7. Audience Validation at the Resource Server: JWT and Opaque Tokens

### JWT Access Tokens

For JWT access tokens, the resource server must:

1. **Identify the accepted token type/profile** to avoid accepting ID tokens or JWTs meant for other purposes.
2. **Verify the signature** using trusted configured keys and algorithms for the issuer; never fetch key URLs from arbitrary headers declared in the token.
3. **Check the issuer** (`iss`) matches the configured allowed issuing authority.
4. **Check the audience** (`aud`) contains the exact identifier of this resource server.
5. **Check timestamps** (`exp`, `nbf` if present, and other profile conditions), plus status/revocation if required by the architecture.
6. **Check scope and resource permissions** before executing the operation.

~~~mermaid
flowchart TD
    A["Receive access token"] --> B{"Right token type?"}
    B -- "No" --> X["Reject 401"]
    B -- "Yes" --> C["Verify signature/issuer or introspection"]
    C --> D{"Trusted source and valid lifetime?"}
    D -- "No" --> X
    D -- "Yes" --> E{"Is resource server in aud?"}
    E -- "No" --> X
    E -- "Yes" --> F{"Valid scope and business permissions?"}
    F -- "No" --> Y["Reject 403 or 404 per policy"]
    F -- "Yes" --> Z["Execute permitted action"]
~~~

The diagram describes **conditions that must be verified**. In practice, a library may parse header/payload before checking the signature, yet **unverified claims must never be treated as a trusted basis for security decisions**.

Pseudocode:

~~~text
function getInvoice(request, invoiceId):
    ctx = validateAccessToken(
        request.bearer,
        allowedIssuer = "https://login.example.test",
        expectedAudience = "invoice-api",
        expectedTokenType = "access"
    )
    if ctx.invalid:
        return HTTP_401

    if not ctx.scopes.containsExactly("invoice:read"):
        return HTTP_403

    invoice = repository.findWithinTenant(invoiceId, ctx.verifiedTenant)
    if invoice == null:
        return HTTP_404

    if not policy.canReadInvoice(ctx.subject, ctx.clientId, invoice):
        return HTTP_403_or_404_by_policy

    return HTTP_200_with_allowed_invoice_fields
~~~

Fields like `verifiedTenant` and `clientId` here represent **context derived from the token contract and trusted data**, not mandatory standard claims every token must carry. If a token does not carry tenant info, the API can look up membership from an authoritative internal source. `validateAccessToken` is pseudocode, not a standard API.

### Opaque Access Tokens

An opaque token may be a random string like `m3J...`, from which `aud` cannot be parsed locally. The resource server typically calls **OAuth 2.0 Token Introspection (RFC 7662)** or a trusted token validation service.

Illustrative introspection response:

~~~json
{
  "active": true,
  "iss": "https://login.example.test",
  "sub": "user:an",
  "aud": ["invoice-api"],
  "client_id": "sales-web",
  "scope": "invoice:read",
  "exp": 1800000900
}
~~~

The resource server must check **`active`** and **audience/purpose/status** per its contract with the AS, then evaluate business permissions. Introspection does not eliminate the need to **validate audience**. An AS may scope returned metadata to the introspecting resource server, yet the RS must still enforce the system's defined policy.

If an introspection response lacks `aud` or an equivalent field, accept it only under an **explicitly designed contract** that genuinely binds the token to the resource server. If the API cannot determine that the token was issued for it, **fail closed (deny by default)**. Introspection caches must have an appropriate time limit; a token could be revoked while a cached result is still valid.

## 8. Spring Security Configuration Example for Audience Validation

In Spring Security 6.x, when using a JWT Resource Server, configuring a trusted issuer **does not mean every setup automatically validates the API's audience**. Attach an audience validator matching the Invoice API's contract.

Illustrative configuration example:

~~~java
@Configuration
@EnableWebSecurity
public class InvoiceApiSecurityConfig {
    @Bean
    JwtDecoder jwtDecoder(
            @Value("${security.oauth2.issuer}") String issuer,
            @Value("${security.oauth2.jwks-uri}") String trustedJwksUri) {

        // JWK Set URI must come from trusted system configuration.
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(trustedJwksUri)
            .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> invoiceAudience = jwt ->
            jwt.getAudience().contains("invoice-api")
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(new OAuth2Error(
                    "invalid_token", "Audience is not invoice-api", null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuerAndTime, invoiceAudience));

        return decoder;
    }

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/invoices/**")
                .hasAuthority("SCOPE_invoice:read")
            .anyRequest().denyAll()
        );
        http.oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

This is an **illustrative snippet**; imports/dependencies, exact JWK/issuer/allowed-algorithm configuration, token type/profile checks, business authorization, and other HTTP protections are required before production use. Never accept `trustedJwksUri` from a token or request; `SCOPE_invoice:read` assumes Spring's converter maps the `scope` claim to authorities per the contract. Different Spring Security versions may offer different validator configuration APIs.

**What this Spring filter does not do yet:** Verify whether invoice 42 belongs to an authorized tenant/user. That must be enforced in the service/policy layer when fetching actual data. In systems with token exchange, you may also need to check actor/client and delegation constraints.

## 9. Microservices, Token Forwarding, and Token Exchange

A common architectural bug is **forwarding API A's access token to API B**. Suppose:

~~~text
Browser --> Report API (aud = report-api)
Report API --> Invoice API (??? same bearer token ???)
~~~

If the Report API receives a token with `aud=report-api` and forwards the exact same token to the Invoice API, the Invoice API must **reject it due to wrong audience**. Two services running in the same Kubernetes cluster or the same enterprise does not permit ignoring `aud`.

One architectural pattern is **token exchange** (RFC 8693), when supported by the AS:

~~~mermaid
sequenceDiagram
    actor U as An
    participant C as Sales App
    participant A as Report API
    participant AS as Authorization Server
    participant B as Invoice API
    U->>C: Request invoice report
    C->>A: Bearer token aud=report-api
    A->>A: Verify token and A's policy
    A->>AS: Request downstream token for Invoice API
    AS->>AS: Validate client, source token, and delegation
    AS-->>A: New access token, aud=invoice-api
    A->>B: Call Invoice API with new token
    B->>B: Check aud=invoice-api and invoice permissions
    B-->>A: Return only authorized data
~~~

In a delegation system, the new token may retain An's `sub` while representing an actor such as Report API per the AS's profile. **Never manually insert `act`, `sub`, or `aud` into a payload and treat it as AS-authorized.**

If the Report API uses `client_credentials` to call the Invoice API under service authority, the downstream token represents the **service**, not user An. In that case, the Invoice API's policy must reflect service permissions rather than assuming the service carries all of An's privileges.

### Audience at Gateways and Multi-Service Systems

There are two main architectural patterns:

| Pattern | How Audience Is Issued | Risks and Responsibilities |
|---|---|---|
| **Shared audience for an API group managed as one resource server** | Endpoints share a logical identifier, e.g., `sales-api` | Simpler operations, but widens token usability; services must still enforce scope, tenant, and per-resource permissions |
| **Per-API audience** | `report-api`, `invoice-api`, `payment-api` | Tighter boundaries; requires obtaining/exchanging tokens on cross-API calls; B always checks B's audience |

No single model fits every product. What matters is that **audience reflects defined resource boundaries**, is agreed upon by both AS and RS, and is never bypassed simply because traffic arrives from a gateway or internal network.

## 10. Which Attacks Does Audience Prevent — and What Does It Not Prevent?

### Token Substitution / Token Confusion

An attacker obtains a valid JWT access token for the **Profile API**. If the **Admin API** only verifies the signature against the same AS JWK and skips checking `aud`, the Profile API token can be misused to call the Admin API. This is a form of **token substitution/confusion**: a credential issued for party A is accepted at party B.

**Defense:** Verify issuer, signature/token type, timestamps, and **exact audience** before checking scopes/permissions.

### Confused Deputy

A highly privileged service is tricked by a low-privilege client into performing actions on resources the client is not authorized to access. Wrong audience or loose delegation policies can blur who is actually authorized. **Defense:** Validate audience at each resource server, verify request origin/actor, scope, and object-level policies.

### Stolen or Replayed Tokens

A narrow audience makes a stolen token **harder to use at other APIs**; it **does not prevent** an attacker from reusing a bearer token **at the exact API listed in the audience** while the token remains valid. Additional defenses are required:

- HTTPS/TLS, secure token storage, never logging bearer/refresh tokens or placing them in URLs.
- Short-lived access tokens, minimal scopes, appropriate revocation/introspection mechanisms.
- Sender-constrained tokens such as **mTLS or DPoP** if supported by the architecture and the RS genuinely verifies proof of possession.
- Reauthentication/step-up for sensitive actions, data-level authorization, and transaction confirmation for high-value operations.
- Monitoring anomalous access patterns and dedicated anti-replay protections for one-time operations.

**Security conclusion:** Audience is a **necessary condition to route tokens to the right destination**, not a substitute for authorization or full token lifecycle protection.

## 11. Choosing HTTP Status Codes and Error Handling

| Scenario | Typical Response | Cause |
|---|---|---|
| Missing access token on a private API | **401 Unauthorized** | No acceptable credential provided |
| Wrong signature, issuer, timestamp, token type, or audience | **401 Unauthorized**, optionally with `invalid_token` | Token is invalid for this API |
| Valid token with right audience but missing scope | **403 Forbidden**, optionally with `insufficient_scope` | Token lacks functional permission |
| Right audience/scope but lacking record-level permission | **403** or **404** per policy | Not authorized on the specific resource |
| Public API with rule allowing anonymous access | Functional success | Token not required per declared policy |

Example response for an invalid bearer token at the Invoice API:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

Avoid returning raw tokens, secret claims, signing key details, or other tenants' resource information in error responses. Internal logs should record **error codes and a safe correlation ID** for diagnostics instead of logging bearer tokens.

## 12. Testing: Do Not Only Test Valid Tokens

A thorough test suite must include tokens that are **cryptographically valid in signature yet not intended for the API**. Those exact tokens reveal whether the system actually checks audience or merely checks signatures.

| Test Scenario | Condition | Expected Outcome at Invoice API |
|---|---|---|
| Token for the right API | `aud=invoice-api`, valid issuer/time/permissions | May allow per object policy |
| Token intended for Profile API | `aud=profile-api`, signature still valid | **401**, reject wrong audience |
| Similar-looking audience name | `aud=invoice-api-v2` | **401**, no startsWith/substring matching |
| Audience array containing Invoice API | `aud=["profile-api","invoice-api"]` | Acceptable on audience if profile allows; still check permissions |
| Audience array lacking Invoice API | `aud=["profile-api","payment-api"]` | **401** |
| Missing or wrong-type audience | No `aud`, or `aud=123` | **401** for access token profile requiring audience |
| Client's OIDC ID token | `aud=sales-web`, same issuer and signing key | **401**, never treat ID token as access token |
| Expired token | `exp` in the past | **401**, even with valid `aud` |
| Token missing scope | `aud=invoice-api` without `invoice:read` | **403** or appropriate denial |
| Invoice belongs to another tenant | Valid token, right `aud`, resource in wrong tenant | **403/404**, no data leakage |
| Opaque token introspection returns `active=false` | Token string no longer active | **401** |
| Active opaque token meant for another API | Introspection active, wrong resource/audience | **401** |
| Report API forwards its own token to Invoice API | `aud=report-api` at B | **401**, use appropriate downstream token |
| JWT signed with untrusted key | Payload `aud=invoice-api` with forged signature | **401**, never trust unverified claims |

### Self-Evaluation Scenario

A company has three resource servers sharing one AS:

~~~text
User API      audience = user-api
Invoice API   audience = invoice-api
Payment API   audience = payment-api
~~~

The frontend receives two tokens:

~~~json
{
  "token_A": {
    "iss": "https://login.example.test",
    "sub": "user:an",
    "aud": "invoice-api",
    "scope": "invoice:read"
  },
  "token_B": {
    "iss": "https://login.example.test",
    "sub": "user:an",
    "aud": "payment-api",
    "scope": "payment:create"
  }
}
~~~

Assume both are valid access tokens, unexpired, with valid signatures. Answer:

1. **Can token A be used to call the Payment API?** No. `aud` is only for the Invoice API; an invoice read scope does not replace audience.
2. **Can token B be used to call the Invoice API?** No. Token B is only for the Payment API.
3. **What if token A also has `payment:create`, yet `aud` remains `invoice-api`?** The Payment API **still rejects it** due to wrong audience.
4. **If token A has `aud=["invoice-api","payment-api"]`, can it create a payment?** Not enough to conclude. You must verify that the token profile/AS permits multi-audience, the token has the required payment scope/permissions, the subject/client is authorized on the resource, and business policies are met.
5. **What if the Invoice API accepts token A to view someone else's invoice?** Correct audience is insufficient; the API must enforce object-level and tenant permissions.

## 13. API Audience Design Checklist

1. **Name resource servers clearly:** Is there an audience identifier agreed upon by the AS and API? Is the choice between URI and alias clearly defined?
2. **Require access tokens matching the profile:** Does the API reject ID tokens, refresh tokens, and JWTs not meant for API access?
3. **Verify before trusting claims:** Are issuer, signature/trusted key or introspection, expiration, and status checked?
4. **Validate audience strictly:** Are both string and array forms handled per profile, with no fuzzy matching and no accepting missing audiences?
5. **Constrain permissions:** Are scopes, roles, subject/client/actor, and object-level permissions checked instead of checking `aud` alone?
6. **Follow proper issuance flows:** Does the AS validate client, resource indicator, and scope limits without letting clients request arbitrary stronger audiences?
7. **Control downstream calls:** When API A calls B, does it use a token specifically for B or a trusted delegation mechanism?
8. **Assess multi-audience exposure:** If allowed, has the impact of token theft been evaluated?
9. **Manage lifecycle:** Are expiration, revocation, introspection caching, token protection, and sender-constraining in place when needed?
10. **Run negative tests:** Are tokens with valid signatures but wrong audience, ID tokens, wrong claim types, revoked tokens, and cross-tenant data tested?

**Key takeaway:** `iss` answers **"who issued it?"**, `aud` answers **"which API was it issued for?"**, `scope` answers **"what capabilities were granted?"**, and **specific resource permission checks** answer **"is the subject allowed to do this on this data?"** A secure resource server must check all four rather than blindly trusting any valid JWT.

### Reference Standards

- **RFC 7519 — JSON Web Token (JWT):** defines `aud` and string/array representation.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** client, authorization server, resource server, and scope roles.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** `resource` parameter to target access tokens to intended resources.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile, audience validation, and token type in OAuth contexts.
- **RFC 7662 — OAuth 2.0 Token Introspection:** verifying token state and metadata for opaque/reference tokens.
- **RFC 8693 — OAuth 2.0 Token Exchange:** mechanism to obtain downstream tokens with a different audience in multi-service architectures.
- **OpenID Connect Core 1.0:** ID tokens intended for clients, distinct from access tokens intended for resource servers.
