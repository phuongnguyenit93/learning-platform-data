# Confused Deputy Caused by Ignoring Audience

## 1. When an API Trusts a Token Not Intended for It

In the **Audience** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, a key rule of the trust model is: **a resource server must only accept access tokens issued for itself**. A resource server can verify the JWT signature, issuer, and scope properly and still harbor a severe vulnerability if it fails to check the `aud` (audience) claim.

Imagine an authorization server (AS) issuing a token for the `reports-api` application:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": ["reports-api"],
  "scope": "data.read",
  "exp": 1795400300
}
~~~

This token may be a validly signed JWT, yet **it is not authorization to call `orders-api`**. If `orders-api` also accepts scope `data.read` and checks only signature, issuer, and scope, a client can take a token meant for `reports-api` and use it to request data from `orders-api`. When `orders-api` uses its own privileges to fetch or return sensitive data, the situation can become a variant of **confused deputy**.

> **Issuer tells who issued the token; audience tells whom the token was issued for.** An API must never infer that a token with a valid issuer and signature works at every API trusting that issuer.

This lesson focuses on confusion between resource servers, how exploits lead to confused deputy, defenses with JWT or opaque tokens, OAuth 2.0/OIDC integration, and testing in Java/Spring Security.

### After This Lesson, You Will Be Able To

1. Explain why omitting `aud` enables out-of-target access token misuse (*cross-resource token substitution*).
2. Distinguish audience errors from scope, issuer, client identity, and token theft/replay issues.
3. Design a resource server that rejects tokens intended for other APIs, even when signature and scope are valid.
4. Use Resource Indicators or token exchange to request target-resource tokens when one service calls another.
5. Write validators and negative tests to detect confused deputy, multi-audience, and multi-tenant bugs.

## 2. What Is a Confused Deputy in OAuth Systems?

A **deputy** is an authorized component or one inherently capable of performing actions another party cannot perform directly. A **confused deputy** occurs when an attacker tricks that component into exercising its authority in the wrong context—for instance, treating a credential meant for system A as sufficient proof of authorization to invoke system B.

In OAuth 2.0, the typical boundary involves three parties:

- **Authorization server (AS)** issues access tokens with source, purpose, expiration, and permission scopes.
- **Client** holds the access token and sends it to a resource server.
- **Resource server (RS)** inspects the token and decides whether to use its own privileges to read/write data or call other backends.

An RS that skips audience validation can accept a token from **the right AS but the wrong resource**. First and foremost, this is an **improper target-token acceptance bug**. When the RS is leveraged to perform actions using higher or different privileges than the attacker was granted, it becomes a concrete **confused deputy** manifestation.

### 2.1. Example of Two APIs Sharing Scope Names

Suppose an organization has:

| Component | Role | Trust Level and Privileges |
| --- | --- | --- |
| `auth.example.test` | Shared AS | Issues tokens for multiple APIs |
| `reports-api` | Lower-sensitivity reporting API | Accepts `data.read` for report data |
| `orders-api` | Higher-sensitivity orders API | Also checks `data.read` yet has its own backend data and privileges |
| `client-demo` | Client permitted to call `reports-api` | Holds permissions granted only for reports |

`client-demo` is issued an access token by the AS with `aud=reports-api` and `scope=data.read`. An attacker controlling this client or obtaining that token calls an endpoint on `orders-api`. If `orders-api` checks only signature and scope `data.read`, it may read order data from its backend and return it to the sender.

The root bug is that **`orders-api` did not verify whether the token was intended for itself**, not that the token was tampered with. The attacker **does not need** to forge the AS signature.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client permitted for reports-api
    participant AS as Authorization Server
    participant R as reports-api
    participant O as orders-api (deputy)
    participant DB as Orders database / backend
    C->>AS: Request token for reports-api, scope=data.read
    AS-->>C: Valid JWT, aud=reports-api
    C->>R: Call reports-api (right audience)
    R-->>C: Return report
    C->>O: Call orders-api with same JWT
    O->>O: Check signature, iss, scope; SKIP aud
    O->>DB: Read orders using orders-api privileges
    DB-->>O: Order data
    O-->>C: Return data outside token intent
~~~

Whether exploitation succeeds also depends on specific policies: the target API must apply token permissions too broadly, hold relevant backend privileges, and lack other business checks blocking access. **Omitting audience is an independent vulnerability that must be fixed even if other checks happen to block the example scenario.**

### 2.2. Why Is This Bug Easily Overlooked?

Many development teams check:

~~~text
validSignature(token)
AND trustedIssuer(token.iss)
AND notExpired(token.exp)
AND token.scope contains "data.read"
~~~

and treat the request as valid. Yet for an API sharing an AS across multiple services, this expression **does not bind the token to the resource receiving the request**. The missing condition is:

~~~text
AND expectedAudience("orders-api") ∈ token.aud
~~~

For complete safety, token profile, tenant policies, and per-object permissions are also required. Still, **audience is the direct barrier preventing tokens meant for other APIs from being reused**.

## 3. Understanding the `aud` Claim Accurately

Under JWT (RFC 7519), the `aud` claim identifies the **recipients** for which the JWT is intended. For a JWT containing `aud`, any processing party must identify itself within the audience value; otherwise it must reject.

`aud` can be represented as:

~~~json
{
  "aud": "orders-api"
}
~~~

or:

~~~json
{
  "aud": ["orders-api", "analytics-api"]
}
~~~

In the OAuth 2.0 JWT access token profile (RFC 9068), audience is a critical part of the token contract. For resource server `orders-api`, the policy is typically **requiring audience to be present and contain the exact configured resource identifier**.

| `aud` Value in Token | API Expecting `orders-api` | Result |
| --- | --- | --- |
| `"orders-api"` | `orders-api` | May pass audience check |
| `["orders-api"]` | `orders-api` | May pass audience check |
| `["orders-api", "analytics-api"]` | `orders-api` | Accepted only if API policy allows multi-audience |
| `"orders"` | `orders-api` | Reject, different string |
| `"orders-api-v2"` | `orders-api` | Reject unless that version is explicitly configured |
| `"https://orders.example.test/"` | `orders-api` | Reject if contract uses `orders-api` |
| Missing `aud` | `orders-api` | Reject per API/OAuth profile policy |
| `{"name": "orders-api"}` | `orders-api` | Reject, wrong data type |

**Exact matching** is essential: do not use `startsWith("orders")`, `contains("orders")`, or strip trailing URL slashes to manufacture a match. Audience is an **identifier per AS–RS contract**, which may be a URI or another string; it is not necessarily the hostname receiving the request. If the resource identifier is a URI, compare against the exact registered URI per policy rather than deriving it from an untrusted `Host` header.

### 3.1. Audience Is Not Issuer, `client_id`, or Scope

| Claim/Attribute | Question It Answers | Why It Cannot Replace `aud` |
| --- | --- | --- |
| `iss` | Who issued the token? | One AS can issue tokens for dozens of APIs |
| `aud` | Which resource/recipient is the token for? | This is the condition binding the token to the receiving API |
| `scope` | What permission types were granted to the token? | Two APIs can name scopes identically or share functional groups |
| `sub` | Who is the subject represented by the token? | Alice may be allowed to call reports yet forbidden from calling orders |
| `client_id` | Which OAuth client received the token? | The same client can receive multiple tokens for different resources |
| `azp` (in profiles using it) | Authorized party of the token per profile semantics | Usually identifies client/party, not target resource |
| `exp`/`nbf` | Is the token temporally valid? | An unexpired token can still be intended for another API |
| `kid`/`alg` | Selects key/algorithm to verify signature | A valid signature does not define which resource is permitted |

A token with `aud=orders-api` also **does not mean** every operation on orders is allowed. Appropriate `scope`, user or machine identity, tenant, record permissions, and business conditions are also needed.

### 3.2. Multi-Audience: Valid Does Not Mean Always Advisable

A JWT with `aud=["orders-api","analytics-api"]` can be valid under JWT. However, issuing a single bearer token usable across **multiple resource servers** widens where the token has value and increases damage if leaked. Services must coordinate policies regarding scope, context, data, and revocation.

Usually safer practice is **each resource receiving an access token with a narrow audience**, especially when resources belong to different trust groups. If multi-audience is unavoidable, the AS must deliberately issue audiences per policy; each API still validates its own audience and corresponding permissions.

Never interpret an array `aud` as "any audience in our system's list suffices." A resource server must have **its own expected audience**, never accepting a token simply because it names another API in the same organization.

## 4. Why Signature, Scope, and Bearer Do Not Solve Audience

### 4.1. Signed JWTs Can Still Be Used at the Wrong Resource

A JWS signature answers **whether the token was signed by a trusted issuer's key and left unmodified**. It does not prove the token was issued to call `orders-api`. In the `reports-api` example, the JWT signature is completely valid because the AS **truly did issue** the token—just for a different resource.

Checking signature and issuer while omitting `aud` can turn "every token issued by the company" into "a token valid for every API in the company." This is **trust-scope confusion**, not a signing-algorithm bug.

### 4.2. Scope Specifies Permission Type, Not Resource Address

Two APIs can both use scopes like `read`, `data.read`, or `orders.read` by their own conventions. Even when scope names do not collide, an API can mistakenly map scopes too broadly or grant equivalent roles. Audience blocks a different attack class: **did the token reach the right destination?**

An access token with `scope=orders.read` yet `aud=billing-api` must be rejected by `orders-api` even if all other claims look valid. Never "patch" `aud` inside a token or use a client-sent URL to decide the expected audience.

### 4.3. Bearer Tokens and Cross-Service Replay

Bearer tokens allow whoever **possesses the token string** to present it during its validity window. If a token works across multiple APIs due to missing audience validation, someone who steals a token from a less sensitive API can try replaying it at a more sensitive API.

Measures such as HTTPS, short token TTLs, avoiding token logging, and sender-constrained tokens like DPoP/mTLS are valuable. Still, **sender-constrained tokens do not replace audience**: a legitimate client holding its private key can prove possession to API B even though the token was issued only for API A. API B must check audience independently.

## 5. Lock In the Trust Source Before Checking Audience

The resource server must determine **which issuers are authorized to issue access tokens for it** before trusting claims. Typical validation chain:

~~~mermaid
flowchart TD
    C["Client sends access token"] --> FORMAT{"Valid access token type and format?"}
    FORMAT -->|"No"| DENY["Reject token"]
    FORMAT -->|"Yes"| TRUST{"Verification source in trust configuration?"}
    TRUST -->|"No"| DENY
    TRUST -->|"Yes"| VALID{"Valid JWT signature or introspection?"}
    VALID -->|"No"| DENY
    VALID -->|"Yes"| ISS{"iss matches expected issuer?"}
    ISS -->|"No"| DENY
    ISS -->|"Yes"| AUD{"aud contains API's expected audience?"}
    AUD -->|"No"| DENY
    AUD -->|"Yes"| TIME{"exp/nbf and profile still valid?"}
    TIME -->|"No"| DENY
    TIME -->|"Yes"| SCOPE{"Sufficient scope for endpoint?"}
    SCOPE -->|"No"| FORBID["Reject 403"]
    SCOPE -->|"Yes"| OWNER{"Authorized for tenant and object?"}
    OWNER -->|"No"| FORBID
    OWNER -->|"Yes"| ALLOW["Allow access"]
~~~

In practice, libraries may verify claims and signatures in a different technical order; what is mandatory is **never granting access before all relevant checks finish**.

### 5.1. JWKS and Issuer

If an API accepts JWT access tokens:

1. Configure accepted issuers, e.g., `https://auth.example.test`.
2. Use verified metadata/JWKS belonging to that issuer; never load keys from arbitrary `jku` or `x5u` headers inside the JWT.
3. Restrict signing algorithms, verify signature and standard claims; use `kid` only to select a public key from the trusted key set.
4. Bind **the API's exact audience** before creating the principal used for authorization.
5. Verify token type (access token rather than ID token, refresh token, or client assertion) per profile, then check permissions.

If there are multiple issuers or tenants, the trust list and **issuer → JWKS → expected audience/tenant** mapping must be governed. A `kid` collision between two issuers must never cause the API to use the wrong key. Never use an unverified `iss` to fetch metadata from a new unapproved issuer.

### 5.2. Opaque Tokens and Introspection

For opaque access tokens, the resource server sends the token to the **configured introspection endpoint** of the authoritative AS, authenticates itself when calling, and checks `active` and constraints.

Illustrative response example:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["reports-api"],
  "scope": "data.read",
  "client_id": "client-demo",
  "exp": 1795400300
}
~~~

`orders-api` must reject this token because `aud=reports-api`, even though `active=true`. Per RFC 7662, only `active` is a core field; remaining fields are optional depending on the AS. If the AS does not return audience, **do not assume** `active=true` means the token is valid for all APIs. The resource server needs a verified contract guaranteeing introspection **binds its exact resource**; lacking such a guarantee, reject tokens missing required info.

Note introspection response caching: caching `active=true` can allow revoked tokens to remain accepted for the cache TTL. Bound caching by `exp` and revocation requirements, and **fail closed** when status cannot be verified.

## 6. AS Issuing Target-Resource Tokens: Resource Indicators

Confused deputy prevention should start at **token issuance**. The authorization server must know which API the client intends to call, then restrict the token to the approved resource. OAuth 2.0 Resource Indicators (RFC 8707) defines the `resource` parameter for clients to specify target resources in flows supported by the AS.

Example: `sales-dashboard` needs to call `orders-api` at resource identifier `https://orders.example.test/`. Illustrative authorization request:

~~~http
GET /authorize?response_type=code&client_id=sales-dashboard&redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback&scope=orders.read&resource=https%3A%2F%2Forders.example.test%2F&state=<random-state>&code_challenge=<pkce-challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

After authentication and authorization per policy, the client exchanges the authorization code for an access token. If the AS supports resource indicators in this flow, the result might be a JWT access token like:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": ["https://orders.example.test/"],
  "scope": "orders.read",
  "client_id": "sales-dashboard",
  "exp": 1795400300
}
~~~

Resource server `orders-api` configured with **expected audience = `https://orders.example.test/`** can pass audience validation. If using another audience identifier like `orders-api`, AS and RS must agree on the mapping; do not assume `resource` in the request always appears verbatim in `aud` across every provider.

### 6.1. The AS Must Not Issue Arbitrary Audiences

The `resource` parameter is also client-supplied input, so the AS must check:

- Is the client allowed to receive tokens for that resource?
- Are requested scopes usable at that resource?
- Does the user or service principal have rights to authorize that resource?
- Is the resource registered and within the AS's trusted list?
- Are consent, tenant policies, or stronger authentication needed?

If a client is only allowed to call `reports-api` yet sends `resource=https://orders.example.test/`, the AS must apply policy to **reject or restrict** permissions; seeing a syntactically valid URI is insufficient grounds to issue that audience.

### 6.2. Separate Tokens per Resource

Instead of one shared token across multiple systems:

~~~text
Token T:
  aud = ["reports-api", "orders-api", "payments-api"]
  scope = ["data.read", "orders.read", "payments.read"]
~~~

one can design:

~~~text
Token T1: aud = reports-api   ; scope = reports.read
Token T2: aud = orders-api    ; scope = orders.read
Token T3: aud = payments-api  ; scope = payments.read
~~~

This is an example of desired policy, not a protocol requirement to have exactly three tokens. Separate tokens reduce **reuse scope** after leakage, support per-API scope controls, and let each resource server check a simple expected audience.

## 7. Service-to-Service: Do Not Forward Tokens Blindly

An error-prone architectural pattern:

~~~text
Browser → API Gateway → orders-service → payments-service
~~~

The browser sends an access token `aud=orders-api` to `orders-service`. When `orders-service` wants to call `payments-service`, copying the raw `Authorization` header to payments is wrong if payments only accepts `aud=payments-api`.

### 7.1. Why Does Forwarding Tokens Create Confused Deputy?

Suppose `payments-service` skips audience and accepts the user token issued for `orders-api`. When payments uses its own backend credentials to process a payment, a wrong-resource token led to a privileged action. `payments-service` has been turned into a deputy performing something unauthorized for its resource.

Conversely, if `orders-service` skips audience, a token issued for another service can also call `orders-service` and borrow orders' backend privileges to fetch data.

**Rule:** Every hop receiving a token must check **the audience intended for that specific hop/resource**. You cannot rely on "the token was already verified by API Gateway" unless the gateway passes verification details and trust context securely, or services apply distinct token policies.

### 7.2. Use Token Exchange When Delegation Is Needed

OAuth 2.0 Token Exchange (RFC 8693) provides a token exchange framework if supported by the AS and parties. When `orders-service` needs to call `payments-service` on behalf of Alice:

1. `orders-service` receives and verifies the token **intended for orders** in its resource server role.
2. `orders-service` authenticates to the AS/STS and requests a new token **intended for payments**, declaring delegation/actor and target resource per policy.
3. The AS decides whether to grant it based on user, client, actor, scope, and resource.
4. `orders-service` uses the new `aud=payments-api` token to call payments.
5. `payments-service` checks issuer, its own audience, scope, actor/subject identity, and relevant business permissions.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice
    participant O as orders-service
    participant AS as AS / STS
    participant P as payments-service
    U->>O: Access token aud=orders-api
    O->>O: Verify audience=orders-api and Alice's permissions
    O->>AS: Token exchange requesting aud=payments-api
    AS->>AS: Verify subject, actor, client, scope, policy
    AS-->>O: New access token aud=payments-api
    O->>P: Call API with new token
    P->>P: Verify aud=payments-api, scope, and business policy
    P-->>O: Permitted result
~~~

Example form request under the token exchange model:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<incoming-access-token>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
resource=https%3A%2F%2Fpayments.example.test%2F&
scope=payments.create
~~~

This is an **illustrative example**: the AS must support this grant, client authentication, and resource indicators per profile. Presenting an input token **does not guarantee** the AS will issue the target token or preserve actor/subject semantics as desired. Contracts must specify delegation, auditing, maximum permissions, and resource mapping.

In particular, never use token exchange to quietly **elevate Alice's privileges** from `orders.read` to `payments.admin`. The AS and services must prove the new token request has valid authorization grounds.

### 7.3. Use Client Credentials When Truly Exercising Service Privileges

If `orders-service` calls payments to perform an independent task belonging to the **service's own privileges** (not Alice's privileges), client credentials or workload identity can be used to obtain an access token for `payments-api`.

However, when the action is triggered by Alice, the backend must preserve and check Alice's permissions at the appropriate boundary; never use powerful service credentials to bypass user authorization checks. Never mix **app-only authorization** with **delegated authorization** merely because both send bearer tokens.

## 8. Java/Spring Security Configuration for Validating Audience

The following example illustrates a Spring Boot/Spring Security API using JWT access tokens from a trusted issuer. Classes/imports must match the deployed Spring Security version. The goal is **blocking tokens with valid signatures yet wrong audiences** before endpoint authorization.

### 8.1. Configuring Only Issuer Is Not Enough

Example configuration file:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

`issuer-uri` helps locate issuer/JWKS and verify certain standard conditions; **do not assume** this setting automatically knows your system's `orders-api` audience identifier. Audience validation must be added per API and token profile.

### 8.2. `JwtDecoder` with an Audience Validator

~~~java
@Configuration
@EnableWebSecurity
public class OrdersApiSecurityConfig {

    private static final String ISSUER =
            "https://auth.example.test";
    private static final String JWKS_URI =
            "https://auth.example.test/oauth2/jwks";
    private static final String EXPECTED_AUDIENCE =
            "orders-api";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withJwkSetUri(JWKS_URI)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> standard =
                JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            if (jwt.getAudience().contains(EXPECTED_AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }
            OAuth2Error error = new OAuth2Error(
                    "invalid_token",
                    "Access token khong danh cho orders-api",
                    null);
            return OAuth2TokenValidatorResult.failure(error);
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        standard, audienceValidator));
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

**How to read the example:**

1. `JWKS_URI` is the public key source configured from the trusted issuer; do not use `jku` supplied by the token itself.
2. Accepts only the RS256 algorithm per the example's assumption; real algorithm policies must match the AS.
3. The standard validator checks issuer and time conditions; `audienceValidator` requires the token to contain `orders-api` using **exact value** matching.
4. Once authentication succeeds, authorization rules require `SCOPE_orders.read` or `SCOPE_orders.write` per endpoint.
5. The domain/service layer must still check user, role, tenant, and access permissions on the **specific order**.

This example does not cover every production setting: token profile checks (`typ: at+jwt` or equivalent convention), format limits, key rotation policies, multi-issuer handling when applicable, and exception mapping are needed. `jwt.getAudience()` is the audience list already parsed by the decoder; the application must never read unverified strings directly to grant access.

### 8.3. Approach Using `issuer-uri` and Audience

Some Spring Boot/Spring Security versions support configuring audience via properties or provide a `JwtAudienceValidator` API. If using a built-in mechanism, check the **actual version's** documentation to ensure it is activated properly; the target conditions remain unchanged:

~~~text
trustedIssuer == token.iss
AND signatureValid
AND "orders-api" is exactly one of token.aud
AND token is a valid access token
AND token is not expired
AND scope and business authorization are sufficient
~~~

Avoid writing a custom filter that simply calls `Base64.decode(payload)` and takes `aud` to construct a principal: unverified payloads can be forged arbitrarily. The audience validator must sit inside the **trusted token verification pipeline**, before authorization.

### 8.4. For Opaque Tokens in Spring Security

A Spring Security resource server can use introspection via an illustrative configuration:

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

`EXTERNAL_SECRET_REFERENCE` is a placeholder and must be replaced with a secret loaded securely from a secret manager/environment variable or appropriate key management mechanism. Introspection configuration **does not by itself prove** the AS bound the token to `orders-api`.

After receiving a trusted introspection response, the API must verify audience/resource binding in the response per AS contract. Pseudocode:

~~~text
attributes = trustedIntrospector.introspect(bearerToken)
if attributes.active is not true:
    reject
if "orders-api" not in strictlyValidatedAudience(attributes):
    reject
if tokenExpiredOrWrongPurpose(attributes):
    reject
principal = createVerifiedPrincipal(attributes)
authorizeScopeAndOrderOwnership(principal, request)
~~~

This is only **policy pseudocode**. The type of `active`, how Spring Security provides `OAuth2AuthenticatedPrincipal`, and extension points for custom `OpaqueTokenIntrospector` vary by version. If the AS does not return `aud`, there must be an equivalent guarantee that introspection is scoped to this resource; never allow solely because `active=true`.

### 8.5. 401 and 403 on Wrong Audience

A token with a valid signature yet mismatched `aud` is an **invalid token for this resource server**, so it typically returns `401 Unauthorized` and `WWW-Authenticate: Bearer error="invalid_token"` per the OAuth 2.0 Bearer contract (RFC 6750).

Conversely, a token with the right audience and valid lifetime lacking `orders.write` typically returns `403 Forbidden` with `error="insufficient_scope"`. Distinguishing the two cases tells clients whether they need to request a **token for another resource** or **different permissions**.

Never include raw tokens, sensitive claims, private key contents, or AS configuration details in error responses/logs.

## 9. Real-World Variants of Confused Deputy

### 9.1. API Gateway Performs Generic Validation, Backend Skips Audience

Architecture:

~~~text
Client → API Gateway → orders-api
                     → billing-api
                     → reports-api
~~~

The gateway uses a shared JWT decoder configuration. It checks only `iss`, signature, and `exp`, then forwards requests to backend APIs. If backends assume every request through the gateway was verified for the right resource, an `aud=reports-api` token can reach `orders-api` with a gateway-confirmed identity **yet wrong purpose**.

There are two valid ways to organize defense:

- **Each resource server checks the access token itself** against its own expected audience, along with issuer, scope, and policy.
- **The gateway enforces per-route audience validation** and passes verified context to backends across a protected boundary, with gateway–backend authentication, anti-spoofing headers, and explicit policies on which services may trust the gateway.

The second option requires tight configuration and end-to-end testing; never simply forward `X-User` or `X-Audience` headers that clients could send themselves. If backends still accept bearer tokens directly, they must still process tokens per their own contracts.

### 9.2. Development and Production Environments Sharing an Issuer

Suppose a test-environment token is issued from a shared AS:

~~~json
{
  "iss": "https://auth.example.test",
  "aud": ["orders-api-dev"],
  "scope": "orders.read"
}
~~~

If production `orders-api` checks only issuer/scope, dev tokens can be used in production. Separate **audience**, client permissions, issuer, or an appropriate combination of boundaries across environments. A production request must accept only the exact production audience, even if a dev token carries a signature from the same AS.

### 9.3. Multiple Tenants Sharing an Audience

Audience `orders-api` identifies only the **receiving service**. If the same API serves `tenant-a` and `tenant-b`, both can receive tokens carrying `aud=orders-api`. Therefore, issuer/tenant, account, and request permissions on the resource must also be verified.

Example token:

~~~json
{
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "sub": "alice",
  "tenant_id": "tenant-a",
  "scope": "orders.read"
}
~~~

is not sufficient to read orders belonging to `tenant-b`. This is **cross-tenant authorization**, a separate layer beyond audience validation. If tenants use different issuers, issuer trust configurations must also be separated to prevent mistakenly trusting another tenant's tokens/keys.

### 9.4. Confusing ID Tokens with Access Tokens

In OIDC, an ID token normally has the **client ID** receiving login results as its `aud`, e.g.:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": ["web-dashboard"],
  "exp": 1795400300
}
~~~

If `orders-api` checks only signature and `sub`, it can accidentally accept an ID token sent by the client. This is **token type confusion**, linked to the same root cause: the API fails to check whether the token was issued **for itself and for access-token purposes**.

To defend, resource servers need both matching `aud` and a valid token profile (e.g., RFC 9068 `typ=at+jwt` when supported/followed by the AS). Never accept ID tokens, refresh tokens, or JWT client assertions in place of access tokens.

### 9.5. One Token with Multiple Audiences Without Separated Scopes

Suppose the AS issues:

~~~json
{
  "aud": ["reports-api", "orders-api"],
  "scope": "data.read"
}
~~~

Both APIs see their own audience and scope `data.read`. If permission semantics differ between the two APIs, the AS and RSs have created ambiguous permissions. Multi-audience can be an intentional design, yet each API must know **which scopes apply to itself**, the AS must restrict granted privileges, and the client must be authorized to call all those resources. For sensitive systems, prefer separate tokens per API to avoid unintended privilege expansion.

## 10. Token Theft, Replay, and Revocation in Audience Bugs

Audience bugs cause the impact of a stolen bearer token to **spread across more APIs** than the original resource. A token `aud=reports-api` leaked from reports logs should only hold value at reports; if orders skips audience checks, whoever holds the token can use it at orders during its validity window.

| Measure | What Does It Prevent? | Limitation |
| --- | --- | --- |
| **Audience validation** | Prevents resource A's token from working at B | Does not stop a leaked token from being used directly at A |
| **Least-privilege scope** | Reduces operations a token can perform | Valid scope still requires object-level authorization |
| **Short TTL** | Shrinks replay window for stolen tokens | Does not stop replay immediately after leak |
| **HTTPS and secret hygiene** | Reduces risk of interception/leakage over unsafe channels | Does not protect if client or logs are already compromised |
| **Introspection / denylist** | Can reject revoked tokens before `exp` | Depends on cache policy, AS and RS capabilities |
| **mTLS certificate-bound / DPoP** | Requires key/certificate proof alongside token | A party with the right key must still be restricted by audience |
| **Tenant/ACL checks** | Blocks unauthorized record and data-domain access | Does not fix resource confusion if another API skips audience |

**Token revocation** and **audience validation** solve two different questions. A revoked JWT may require a denylist or extra state check; an unexpired JWT must still be rejected if its audience is wrong. An opaque token with `active=true` must also pass resource-binding validation.

With DPoP (RFC 9449), proofs bind method/URI and client key, reducing simple token replay. However, a client issued a token for resource A holds a valid private key and can generate proofs to call B. Resource B must therefore **continue verifying audience B**.

## 11. Test Suite to Detect Audience Confusion

Set up a test AS and two APIs `reports-api`, `orders-api`. Generate tokens using **valid test keys** to ensure tests do not fail merely due to signatures; keep issuer, scope, and signature valid when isolating audience checks.

| ID | Token or Scenario | Expectation at `orders-api` |
| --- | --- | --- |
| A01 | Valid `iss`, `aud=orders-api`, sufficient scope, unexpired | Pass audience, continue policy |
| A02 | Valid `iss`, `aud=reports-api`, same scope as orders, unexpired | **Reject** |
| A03 | `aud=billing-api`, valid signature from shared AS | **Reject** |
| A04 | Missing `aud` in JWT access token | **Reject** |
| A05 | `aud=orders`, API expects `orders-api` | **Reject**, no prefix match |
| A06 | `aud=orders-api-v2`, API trusts only `orders-api` | **Reject**, no substring match |
| A07 | `aud=https://orders.example.test/`, expects `orders-api` | **Reject** without allowlist mapping |
| A08 | `aud=["reports-api","orders-api"]` | Pass audience only when policy permits multi-audience |
| A09 | `aud=["reports-api","billing-api"]` | **Reject** |
| A10 | `aud` is number, object, or badly typed array | **Reject** |
| A11 | Wrong `iss`, `aud=orders-api` | **Reject** |
| A12 | Token with altered signature, `aud=orders-api` | **Reject** |
| A13 | ID token `aud=web-dashboard` used to call orders | **Reject** |
| A14 | Token `aud=orders-api` with `exp` in past | **Reject** |
| A15 | Token `aud=orders-api` lacking `orders.read` | **Deny operation** (usually 403) |
| A16 | Right aud/scope yet object belongs to wrong tenant | **Deny per policy** |
| A17 | Token `aud=orders-api-dev` sent to production orders | **Reject** |
| A18 | Token from another issuer/tenant sharing `kid` and `aud` | **Reject** if issuer is unapproved |
| A19 | Opaque token `active=true` yet `aud=reports-api` | **Reject** |
| A20 | Opaque token lacking `aud` and AS does not bind resource | **Reject** |
| A21 | Introspection timeout/TLS error | **Deny access** (fail closed) |
| A22 | Token `aud=orders-api` from trusted AS, valid scope, user in right tenant | **Allow** valid request |
| A23 | Gateway accepts `aud=reports-api` yet routes to orders | **Reject** at route/backend per trust architecture |
| A24 | Valid DPoP/mTLS proof yet `aud=reports-api` | **Reject** at orders despite valid proof |

### 11.1. Meaningful Testing Approach

To prove the **missing-audience bug** has been blocked, place two tokens side by side:

~~~json
{
  "token_for_orders": {
    "iss": "https://auth.example.test",
    "aud": ["orders-api"],
    "scope": "orders.read"
  },
  "token_for_reports": {
    "iss": "https://auth.example.test",
    "aud": ["reports-api"],
    "scope": "orders.read"
  }
}
~~~

Both objects are **test claim descriptions**, not real issued tokens. Create JWTs validly signed with test keys and valid time claims for each case; `token_for_orders` must pass audience validation, while `token_for_reports` must be rejected. If both fail due to an issuer/JWKS configuration error, the test **has not proven** the audience validator works.

Also test side behaviors: rejected requests **must not call privileged databases or backends**, must not log raw bearer tokens, and must not forward tokens to another API on redirect. In multi-service systems, test both gateway paths and direct backend calls if backends are reachable.

### 11.2. Expected Error Responses

Example wrong-audience access token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
~~~

Example right-audience token lacking scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders.write"
Cache-Control: no-store
~~~

Do not expose trusted issuer lists, key structures, or token contents in error messages. For introspection and JWKS incidents preventing API verification, distinguish operational failures from genuinely invalid tokens when picking HTTP status codes; regardless of code, **never permit access when evidence is missing**.

## 12. Design Checklist and Self-Check Questions

Before deploying a resource server, check:

1. **Trust bootstrap:** Does the API have an explicit allowlist of issuers, JWKS, or introspection endpoints, never trusting issuer/key URLs chosen by the token?
2. **Audience:** Is expected audience configured specifically for the API/resource and checked accurately on every request?
3. **Token profile:** Does the API accept only purpose-valid access tokens, rejecting ID tokens, refresh tokens, or assertions?
4. **AS issuance:** Does the AS issue tokens only for client-permitted resources, supporting resource indicators/token exchange if architecture requires?
5. **Scope/permission:** Are per-action scopes and per-record tenant/ACL checks enforced after verifying the token?
6. **Service chain:** Does Service A call B with a token matching B's audience, using controlled delegation or client credentials?
7. **Multi-issuer and multi-audience:** Are allowlist/mapping policies explicit without reusing `kid`/roles/tenants out of context?
8. **Opaque tokens:** Does introspection guarantee the token targets the right resource, rather than returning only `active=true`?
9. **Security operations:** Are TTL limits, token protection, rotation/revocation, and fail-closed behavior on verification failure in place?
10. **Tests:** Are there negative tests with identical issuer/signature/scope yet wrong audience, alongside positive tests so the API does not simply reject all tokens?

### Question 1

**A token has a valid RS256 signature, trusted `iss`, `scope=orders.read`, yet `aud=reports-api`. Should `orders-api` accept it?**

No. The signature only guarantees the issuer signed the token; audience indicates the token is for reports. `orders-api` must reject it.

### Question 2

**If a token has `aud=["reports-api","orders-api"]`, must `orders-api` always accept it?**

No. It can pass audience validation if multi-audience is permitted by AS/RS policy; the API must still verify issuer, signature/status, expiration, token profile, scope, and business permissions. Some APIs may intentionally reject multi-audience tokens under a strict policy.

### Question 3

**Can `orders-service` send the raw `aud=orders-api` token to `payments-service`?**

It should not. `payments-service` must require a token intended for itself; `orders-service` can use token exchange/delegation or obtain a token with the service's own permissions under a controlled design.

### Question 4

**Is an opaque token with `active=true` from a shared AS enough for every API to accept?**

No. There must be explicit audience or resource-binding assurance from AS/introspection, alongside permission and expiration checks.

### Question 5

**If an API already uses mTLS or DPoP, can audience validation be skipped?**

No. Key proof of possession identifies the bound sender, yet does not prove the token was issued for **the resource server receiving the request**.

### Question 6

**What is the difference between token substitution and confused deputy?**

Token substitution is using a token not intended for the current context. It can lead to a confused deputy when an authorized service/RS is tricked into using its privileges to perform actions the attacker was not authorized for. Both require clear audience and authorization boundaries.

## Standards for Further Reading

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): defines `aud`, `iss`, `exp`, and JWT claims.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles of authorization server, client, resource server, and granted permissions.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer access tokens, `invalid_token`/`insufficient_scope` errors.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting tokens intended for specific resources.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): issuing new tokens for target resources and policy-based delegation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile, audience, token type, and claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): preventing cross-JWT confusion and validating token context.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque token status and token metadata.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting OAuth access tokens, audience restriction, and token security controls.
- [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705), [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): distinguishing OIDC client ID tokens from API access tokens.

**Key point to remember:** A resource server must never treat a token with "valid signature, valid issuer, valid scope" as valid **for itself** if the token lacks an audience targeting that resource. Ignoring audience opens the door to cross-resource token substitution and can turn a service into a confused deputy. Complete defense requires **trusted issuer/JWKS or introspection + exact audience validation + right access token type + scope + resource permissions**, while using resource-specific tokens or token exchange when calling between services.
