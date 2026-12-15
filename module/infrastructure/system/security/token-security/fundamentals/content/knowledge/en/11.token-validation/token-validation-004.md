# Audience Validation During Token Verification

In OAuth 2.0/OIDC systems, the same authorization server can issue tokens for many different clients and APIs. As a result, a token with a **valid signature**, issued by a **trusted issuer**, and **not yet expired** may still **not be permitted at the current API**. The question to answer is: **was this token actually issued for the recipient currently validating it?**

That is the job of **audience validation**. In the **Token validation** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this step sits alongside verifying the issuer, signature or opaque token status, validity window, scope, and resource permissions. Proper audience validation blocks **token substitution**, using ID tokens in place of access tokens, forwarding tokens to wrong targets across microservices, and certain paths of stolen-token abuse.

**Core rule:** a resource server only accepts access tokens intended for **that specific resource server** per its contract with the authorization server. Audience cannot be inferred from issuer, signature, scope, or client ID.

## 1. What is audience and why is checking it mandatory?

In a JWT, the `aud` (*audience*) claim identifies the recipients the JWT is intended for. Per RFC 7519, the value may be:

- A string: `"aud": "orders-api"`.
- An array of strings: `"aud": ["orders-api", "reports-api"]`.

An audience identifier may be a logical name, URI, or other value agreed upon by issuer and recipient. **There is no universal rule forcing `aud` to be the hostname, the called URL, or `client_id`.**

Frequently confused claims:

| Claim/concept | Question it answers | Example | Can it replace `aud`? |
| --- | --- | --- | --- |
| `iss` | **Who issued** the token? | `https://auth.example.test` | **No** |
| `aud` | **Which recipient** is the token for? | `orders-api` | This is the field to validate |
| `sub` | **Which subject** does the token represent? | `user-123` | No |
| `client_id` | Which OAuth client is associated with the token? | `shop-web` | No; the client is not automatically the target API |
| `scope` | What permission scope was granted? | `orders:read` | No; scope does not specify which resource server receives the token |
| `exp` | When does the token expire? | `1893456900` | No; an unexpired token can still have the wrong audience |
| `jti` | Identifier of a specific token | `token-id-123` | No; may support tracing or replay protection by design |

### Example: one issuer, two APIs

Suppose `orders-api` and `payments-api` both trust `https://auth.example.test`. Client `shop-web` is issued an access token intended for `orders-api`:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893456000,
  "exp": 1893456900
}
```

This is only an **illustrative payload**, not a signed JWT. If `payments-api` receives this token, it must **reject** it, even when:

- The signature is valid.
- `iss` matches the authorization server that `payments-api` trusts.
- The token is not expired.
- `sub` is an existing user account in the system.
- The token carries a seemingly relevant scope.

Reason: **`aud=orders-api` does not allow `payments-api` to accept this token**. Checking `iss` verifies the *origin*, while checking `aud` verifies the *destination*.

## 2. Where does audience validation sit in the token validation pipeline?

An access token verification flow at a resource server should include these layers:

1. **Receive token via permitted channel:** typically the `Authorization: Bearer ...` header over HTTPS; enforce length limits and input formatting.
2. **Select validator from trusted configuration:** the API knows allowed issuers, token profile, algorithms/keys, or introspection endpoints beforehand. Never pick an arbitrary issuer merely because the payload declares it.
3. **Authenticate the token:** the JWT must have a valid signature per config, or the opaque token must be looked up/introspected over a trusted channel.
4. **Verify token identity constraints:** correct `iss`, correct **`aud`**, correct access token type/profile; check `exp`, `nbf`, and mandatory claims.
5. **Verify sender constraints if applicable:** e.g., DPoP proof or mTLS certificate matching a sender-constrained token.
6. **Authorization:** scope, principal, tenant, owner, resource state, and business conditions.
7. **Only after all steps pass** execute the operation on the resource.

With a JWT library, signature, issuer, audience, and expiry checks can be configured as **a composite validator**; they do not have to run in the exact line order above. What is mandatory is **never using unverified claims to grant access** and **never skipping audience**.

```mermaid
flowchart TD
    A["API receives access token"] --> B{"Supported token format/profile?"}
    B -->|No| DENY["Reject: invalid_token"]
    B -->|Yes| C["Verify JWT or opaque introspection"]
    C --> D{"Signature/status and issuer valid?"}
    D -->|No| DENY
    D -->|Yes| E{"Audience contains this API's identifier?"}
    E -->|No| DENY
    E -->|Yes| F{"Token type, exp, nbf, and bindings valid?"}
    F -->|No| DENY
    F -->|Yes| G{"Sufficient scope and resource permissions?"}
    G -->|No| FORBID["Deny: insufficient permissions"]
    G -->|Yes| OK["Allow processing"]
```

**Note:** a token with the wrong audience should be treated as **invalid for the current RS**, not as a valid token to be "patched" by checking another role, scope, or endpoint.

## 3. Exact `aud` matching rules

### 3.1. Member matching, not substring matching

Suppose the current API configures:

```text
expectedAudience = "orders-api"
```

Cases:

| Verified `aud` claim | Match? | Explanation |
| --- | --- | --- |
| `"orders-api"` | Yes | Exact string match |
| `["orders-api"]` | Yes | Array contains expected audience |
| `["orders-api", "reports-api"]` | Yes **if policy permits multi-audience** | Has an exact matching member |
| `"orders-api-admin"` | **No** | Prefix match is not audience match |
| `"Orders-API"` | **No** | Do not ignore case differences |
| `"https://api.example.test/orders"` | **No**, if not configured as a valid audience | A URL resembling the resource is not an automatic valid alias |
| `["payments-api", "reports-api"]` | **No** | Array does not contain the current API |
| `null` or missing `aud` | **No** when profile requires audience | Cannot infer from issuer/client ID |
| `123` or `{"service":"orders-api"}` | **No** | Invalid type per JWT/profile |

Two common mistakes:

```java
// WRONG: substring match, can accept "orders-api-admin".
if (audience.toString().contains("orders-api")) {
    authorize();
}

// WRONG: assumes every JWT has a string aud.
String aud = (String) jwtClaims.get("aud");
```

Instead, use a library with an RFC 7519/profile-compliant `aud` validator, **validate types**, and compare exact strings against the configured audience set.

### 3.2. Strings, arrays, and StringOrURI identifiers

Per RFC 7519, `aud` contains `StringOrURI`. If a value contains a colon and takes URI form, string comparison must still follow the agreed identifier; do not arbitrarily:

- Strip trailing `/`.
- Switch `http` to `https`.
- Drop port numbers or replace hostnames with aliases.
- Ignore case across the entire URI.
- Use wildcard matching like `https://api.example.test/*` when the contract only recognizes specific audiences.

"Convenience normalization" can cause a token meant for one resource to be accepted at another. If changing audience from `orders-api` to `https://api.example.test/orders`, maintain an **explicit list of valid audiences and a migration window**.

### 3.3. Should multiple audiences be allowed?

A JWT can be intended for multiple resource servers, but this must be a **deliberate choice**. Multi-audience tokens increase blast radius if stolen: a bearer token from API A can be tried against API B if both appear in `aud`.

Two strategies:

- **Single audience:** each access token is issued for one API or logical resource. Easier to control usage scope, permissions, and revocation.
- **Controlled multi-audience:** accepted only if the AS and all involved RSs share a contract covering scopes, token types, lifetimes, and policies. Each RS validates **its own audience** in the array.

If `orders-api` policy allows only single-audience access tokens, `["orders-api", "payments-api"]` may be rejected **even though it includes `orders-api`**. This is an **additional application rule** to reduce cross-service token reuse; not all `aud` arrays are forbidden by JWT itself.

## 4. Audience must be bound to issuer and token profile

An API should not validate `aud` in isolation. Trust configuration should bind:

```text
AcceptedTokenPolicy {
    issuer: "https://auth.example.test",
    audience: "orders-api",
    token_type: "oauth_access_token",
    allowed_signature_algorithms: [per trusted configuration],
    trust_keys: JWKS of verified issuer,
    required_scopes_by_action: {...}
}
```

A multi-tenant API may trust multiple issuers, but each issuer must have its own key, audience, and schema/profile configuration where needed. Do not "try every public JWKS on the Internet" until some key verifies the signature. Even if two issuers issue `aud=orders-api`, tokens from an untrusted issuer must still be rejected.

### 4.1. `kid`, `alg`, `typ` do not replace audience

In the JOSE header:

| Header | Meaning | Common mistake |
| --- | --- | --- |
| `kid` | Key hint within a trusted key set | Treating `kid` as a resource identifier or fetching keys from a token-specified URL |
| `alg` | Algorithm protecting the JWT | Accepting any algorithm declared by the token, even outside the allowlist |
| `typ` | JWT type/profile | Checking `typ` while skipping `aud`, or failing to separate ID tokens and access tokens |

JWT access tokens per **RFC 9068** use an explicit type such as `at+jwt` and claim rules including `aud`. The resource server must use a validator matching the registered profile. Any random JWT with a valid signature is not automatically a valid access token.

### 4.2. Never let the token pick the expected audience

Wrong example:

```java
// WRONG: expectedAudience taken from the very token being verified.
String expectedAudience = decodeWithoutVerification(rawToken).getAudience();
validator.setExpectedAudience(expectedAudience);
```

Similarly, taking `expectedAudience` from `X-Audience`, request body, query string, or a client-controlled hostname is dangerous. It allows the caller to **define the criterion their own token must pass**. Expected audience must come from backend configuration per protected resource/route and the AS contract.

## 5. Java example: writing an audience validator in a resource server

The example below uses **Spring Security Resource Server** to illustrate explicit audience configuration for `orders-api`. The code assumes the app has Spring Security OAuth2 Resource Server/Jose dependencies and the environment's issuer is verified/configured. Verify framework versions and token profiles during real integration.

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class AccessTokenValidationConfig {
    private static final String ISSUER = "https://auth.example.test";
    private static final String AUDIENCE = "orders-api";

    @Bean
    JwtDecoder jwtDecoder() {
        // Issuer source is fixed in config, not read from input token.
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(ISSUER).build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            List<String> audiences = jwt.getAudience();
            if (audiences != null && audiences.contains(AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }
            OAuth2Error error = new OAuth2Error(
                "invalid_token",
                "Access token is not intended for orders-api",
                null
            );
            return OAuth2TokenValidatorResult.failure(error);
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuerAndTime,
                audienceValidator
            )
        );
        return decoder;
    }
}
```

**Scope of example:** this snippet demonstrates combining an **issuer/time** validator with **audience**. For systems using RFC 9068, you must additionally configure/check **token type, allowed algorithms, mandatory claims, scope permissions, and sender binding if present** per profile; do not assume this snippet validates the entire standard by itself. Some Spring Security versions provide direct audience configuration; the goal here is to show the verification criteria clearly.

API execution still requires business authorization:

```java
// Pseudocode after JWT has been verified by the filter/resource server.
Response getOrder(VerifiedAccessToken token, String orderId) {
    if (!token.scopes().contains("orders:read")) {
        return forbidden("insufficient_scope");
    }
    Order order = ordersRepository.findById(orderId);
    if (order == null) {
        return notFound();
    }
    if (!token.tenantId().equals(order.tenantId())) {
        return forbidden("cross_tenant");
    }
    if (!authorization.canReadOrder(token.subject(), order)) {
        return forbidden("object_access_denied");
    }
    return ok(order);
}
```

**Valid scope and right audience are still not enough** if the request targets someone else's order or an unauthorized tenant. Audience limits *where the token is accepted*, while resource authorization decides *which actions are allowed*.

### 5.1. Multiple APIs in the same application

If a single backend hosts both `/orders/**` and `/payments/**`, avoid using a single overly broad audience merely for configuration convenience. You can:

- Split resource servers/logical APIs with corresponding audiences; or
- Configure security filter chains per route, each branch enforcing its own expected audience; or
- Use a shared audience **only when it truly is one unified resource**, with clear scopes/policies and designed as such by the AS.

Never take the API name from a client-supplied URL and automatically treat it as a valid audience. Route → audience rules must be server-governed and immune to forged requests.

## 6. OIDC ID token and OAuth access token: audience checks serve different purposes

In **OIDC**, an **ID token** is issued to a **Relying Party (RP)/client** to represent an authentication event. An ID token's audience must include the **RP's `client_id`**. An API resource server requires an **access token with the right audience**, not an ID token.

Example RP `shop-web` receiving two tokens:

| Token | `iss` claim | `aud` claim | Consumer |
| --- | --- | --- | --- |
| **ID token** | `https://auth.example.test` | `shop-web` | **RP/client** verifying login outcome |
| **Access token** | `https://auth.example.test` | `orders-api` | **orders-api** verifying before granting access |
| **Refresh token** | Per AS design, usually opaque | Do not assume readable `aud` | **AS/token endpoint** accepting for renewal |

If `orders-api` checks only signature and issuer, it can mistakenly accept `shop-web`'s ID token. This is **cross-JWT confusion**: sharing the same issuer and signing algorithm does not make two JWT types interchangeable.

Example ID token payload:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "shop-web",
  "iat": 1893456000,
  "exp": 1893456900,
  "nonce": "random-value-bound-to-login-request"
}
```

**`orders-api` must reject** because the audience targets `shop-web` and the token type is not an API access token.

### 6.1. Can `azp` replace `aud`?

In an OIDC ID token, `azp` (*authorized party*) may appear when distinguishing the authorized party, especially with multiple audiences. The RP must still verify that `aud` contains **its own `client_id`**, and validate `azp` per OIDC rules. **`azp` never allows skipping `aud`**.

For access tokens, `client_id` helps identify the associated OAuth client, but it is also **not the audience**. `client_id=shop-web` only shows which client requested the token, not that the token was issued for `orders-api`.

## 7. Audience validation with opaque access tokens

An **opaque** access token is a value the resource server cannot parse directly into JWT claims. To verify it, the RS can call **OAuth 2.0 Token Introspection** (RFC 7662) over a protected TLS channel with proper authentication.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as orders-api
    participant AS as Authorization Server

    C->>O: Bearer opaque-access-token
    O->>AS: Introspect (authenticated RS)
    AS-->>O: active, aud, scope, exp... per contract
    O->>O: Check active + audience + permissions
    alt Token active, intended for orders-api, sufficient permissions
        O-->>C: 200 OK
    else Wrong audience / inactive / insufficient evidence
        O-->>C: Deny
    end
```

Illustrative introspection response:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "exp": 1893456900
}
```

The `aud` field may appear in the introspection response, though **not every AS provides all optional fields**. The RS has two safe design options:

1. **AS returns audience/resource metadata:** the RS matches the value against its own audience.
2. **AS binds introspection to RS identity:** if the AS contract **guarantees** that the RS will never receive `active=true` for a token meant for another resource, the RS can rely on that equivalent guarantee.

If the response has only `active=true` with **no `aud`, resource binding, or equivalent protection guarantee**, the RS lacks sufficient proof the token is for its API. **Do not substitute `active` or `iss` for audience.**

Introspection caches must bound age by token lifetime, revocation needs, and risk; long-cached responses delay token status changes. Audience guarantees must hold across all checks, including cached entries.

## 8. How do clients request tokens for the right resource?

OAuth 2.0 **Resource Indicators** (RFC 8707) allow a client to specify the target resource via the `resource` parameter if supported by the AS. Example:

```text
resource=https://api.example.test/orders
scope=orders:read
```

The AS decides whether to issue a token for that resource based on client registration, grant, scope, consent, and policy. The issued access token may carry:

```json
{
  "iss": "https://auth.example.test",
  "aud": "orders-api",
  "scope": "orders:read"
}
```

This is a simplified illustrative payload; **the `resource` string in the request does not necessarily match the token's `aud` string verbatim**, because the AS and RS may agree on mapping a resource URI to a logical audience. Never normalize or guess mappings on the RS side without a contract.

```mermaid
sequenceDiagram
    participant Client as OAuth Client
    participant AS as Authorization Server
    participant Orders as orders-api
    participant Payments as payments-api

    Client->>AS: Request token for resource=orders
    AS->>AS: Verify client's permission to request token
    AS-->>Client: Access token aud=orders-api
    Client->>Orders: Call API with access token
    Orders->>Orders: Verify iss, aud, type, scope
    Orders-->>Client: Allow if policy passes
    Client->>Payments: Resend same access token
    Payments->>Payments: expectedAud=payments-api; token aud=orders-api
    Payments-->>Client: Reject for wrong audience
```

Even if the client sends `resource=payments-api` in a request to `payments-api`, it **cannot alter the audience of an already issued access token**. The client must obtain an appropriate token through an AS-permitted flow.

## 9. Microservices: never forward wrong-audience tokens

Suppose a client receives a token with `aud=checkout-api` to place an order. `checkout-api` needs to call `inventory-api` to reserve stock. If it forwards the same token down to `inventory-api`, the latter must reject it because it is **not in the token's audience**.

Architectural approaches:

- **Service-to-service:** `checkout-api` obtains an access token meant for `inventory-api` using an appropriate grant, such as `client_credentials`, with the service principal's scope and permissions.
- **On behalf of a user:** use AS-supported delegation/token exchange (e.g., RFC 8693), issuing a new token with audience `inventory-api` and permissions not exceeding the delegation terms.
- **Internal tokens:** a gateway or backend issues internal proof within a managed trust boundary, with appropriate issuer/audience/lifetime and bindings; services never trust self-asserted headers from the Internet.

```text
Client token:      aud = checkout-api
    |
    v
checkout-api  --(obtain appropriate token from AS)-->  new token
                                                      aud = inventory-api
                                                          |
                                                          v
                                                    inventory-api
```

**Do not solve this by letting `inventory-api` skip audience checking.** That turns misrouted calls into an expanded token-usage path.

### 9.1. Can an API gateway validate audience on behalf of services?

A gateway can act as a **Policy Enforcement Point** and validate tokens per the downstream endpoint's audience, provided the design is explicit:

1. The gateway knows the target route/RS and expected audience from **trusted configuration**.
2. Identity/permission headers forwarded by the gateway **cannot be spoofed by Internet clients**; the gateway must strip/overwrite external headers and block unauthorized direct access.
3. Backends trust gateway results only over appropriately authenticated/protected channels.
4. Backends still enforce **resource permissions**, tenant, owner, and business state.

If a gateway checks only a shared `iss` across all routes and forwards bearer tokens to multiple APIs, the cross-resource flaw persists.

## 10. Audience validation design mistakes

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Checking only signature, `iss`, `exp` | Tokens for other APIs are accepted | Enforce distinct expected audience per RS |
| Using `iss` as expected `aud` | Confuses issuer with recipient | Configure audience per AS–RS contract |
| Comparing `aud` using string `contains()` | Matches prefixes or substrings mistakenly | Use exact string membership on JWT audience |
| Arbitrary URI normalization, case-insensitivity | Distinct audiences treated as equal | Match registered identifiers exactly |
| Reading expected audience from client payload/header/query | Caller sets validation criteria | Use internal resource server/route config |
| Accepting missing `aud` because issuer matched | Token lacks proof it belongs to RS | Fail closed per profile/contract |
| Ignoring token type | ID tokens or other JWTs used as API tokens | Separate validators for ID/access tokens; check profile |
| Treating `client_id` or `azp` as audience | Confuses OAuth client with RS | Verify `aud` matches intended recipient |
| Trusting introspection `active=true` regardless of resource | Opaque tokens for other systems accepted | Verify `aud`/resource binding or RS-scoped introspection guarantee |
| Using wildcard `aud=*` to ease integration | Any token from AS becomes universally valid | Separate audiences and issue resource-scoped tokens |
| Letting RS B accept RS A's token in microservices | Token moves laterally across trust boundaries | Token exchange/delegation or audience-scoped service tokens |
| Multi-audience without clear policy | Token leaked at API A works at API B | Restrict audiences, scopes, lifetimes, sender constraints |
| Relying on audience while skipping scope/owner | Allows unauthorized actions or objects | Run authorization checks after token validation |
| Using `jti` or DPoP instead of audience | Replay/binding checks do not prove target recipient | Verify audience and sender binding independently |

### 10.1. Does audience stop stolen tokens?

**Only partially.** Audience limits how many resource servers will accept a token, but **a stolen bearer token can still be used at the intended audience** before expiry. Additional measures include HTTPS, secure storage, appropriate lifetimes, revocation/introspection, behavioral monitoring, and **sender-constrained tokens** like DPoP or mTLS when required.

Similarly, refresh token rotation and reuse detection manage **refresh token lifecycles at the AS**; they do not replace access token audience checks at the RS.

## 11. HTTP responses for invalid audience

Under OAuth bearer token usage (RFC 6750), resource servers typically respond with:

- **401 Unauthorized** with `WWW-Authenticate: Bearer` and appropriate `invalid_token` details when the token cannot be accepted, including wrong audience for the current API.
- **403 Forbidden** with `insufficient_scope` when the token is verified valid but lacks the scope needed for the action.
- **403** or optionally **404** by policy for object/tenant permissions, even when token and scope are valid.

General example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Avoid exposing internal issuer, audience, or scope configuration details to clients. Server-side audits can record `audience_mismatch` along with request/route IDs, while **never logging raw access tokens, refresh tokens, or ID tokens**.

## 12. Audience validation test matrix

| Test case | Input | Expected at `orders-api` |
| --- | --- | --- |
| Valid issuer/audience | Trusted `iss`, `aud="orders-api"`, valid signature/expiry | Passes audience; still check scope/owner |
| Single-element array audience | `aud=["orders-api"]` | Passes audience |
| Multi-element array audience | `aud=["orders-api", "reports-api"]` | Passes if policy allows multi-audience |
| Wrong audience | `aud="payments-api"` | Reject |
| Untrusted issuer, matching audience | Untrusted `iss`, `aud="orders-api"` | Reject |
| Similar-prefix audience | `aud="orders-api-admin"` | Reject, no substring match |
| Case mismatch | `aud="Orders-API"` | Reject unless explicitly configured |
| URI instead of logical audience | `aud="https://api.example.test/orders"` | Reject when contract expects `orders-api` |
| Missing `aud` | JWT lacks audience claim | Reject under mandatory profile |
| Mistyped `aud` | Number, object, `null`, array with non-string element | Reject |
| Tampered JWT signature | Payload has right `aud` but bad signature | Reject |
| Expired token | `exp <= now` | Reject |
| Not-yet-valid token | `nbf > now` beyond allowed skew | Reject |
| RP ID token | `aud="shop-web"`, valid issuer | Reject for wrong type/audience |
| Wrong `typ` JWT | Token does not match required access token profile | Reject |
| Token with `client_id="shop-web"` and wrong `aud` | Right client ID, wrong audience | Reject |
| Right scope but wrong `aud` | `scope="orders:read"`, `aud="payments-api"` | Reject |
| Right audience but missing scope | `aud="orders-api"`, insufficient scope | Deny authorization |
| Right audience/scope but wrong tenant | Resource belongs to another tenant | Deny object access |
| Opaque introspection reports `active=false` | Inactive token | Reject |
| Opaque `active=true` with wrong `aud` | Token for another API | Reject |
| Opaque `active=true`, no resource binding | Insufficient proof token belongs to RS | Reject per safe contract |
| Client sends `X-Audience: orders-api` | Actual token has different audience | Reject; ignore self-asserted header |
| Cross-service token forwarding | `checkout-api` token calling `inventory-api` | Target service rejects |
| Multi-issuer | Right audience but signed by issuer disallowed on this route | Reject |
| Replayed token at right audience | Bearer token replayed before expiry | Audience still matches; replay needs independent defense |

**Tests must run through the real validator**, using validly signed test tokens and improperly signed tokens—not merely parsing JSON and comparing one field. For opaque tokens, mock/test introspection and AS–RS binding; for microservices, run integration tests across hops.

## 13. Implementation checklist

1. **Resource identity:** does the API have an explicit expected audience per the AS contract, without inferring from issuer or client input?
2. **Trust source:** are JWT issuers/keys/algorithms pinned in configuration; is opaque introspection authenticated over a protected channel?
3. **Audience:** does the validator accept `aud` as string or array per profile, perform **exact** matching, and reject missing/mistyped values?
4. **Type and purpose:** does the RP verify ID token audience against client ID; does the RS accept only access tokens meant for the API, rejecting ID/refresh tokens?
5. **Multi-audience:** is acceptance explicitly defined, without implicitly accepting any token containing the API name anywhere?
6. **Resource indicators:** if using RFC 8707, does the AS maintain controlled mapping from `resource` to `aud`?
7. **Microservices:** do hops use properly audience-scoped tokens or token exchange/service tokens when needed?
8. **Permissions:** after audience, are scope, subject, client, owner, tenant, state, and business policy checked?
9. **Lifecycle:** are `exp`/`nbf`, revocation/introspection, sender binding, and storage protection enforced independently of audience?
10. **Testing and observability:** test wrong audience, missing audience, misclassified ID tokens, spoofed headers, multi-issuer/multi-audience; log errors safely without recording raw tokens?

## Summary

**Audience validation verifies that a token was issued for the intended recipient.** `iss` identifies **who issued it**, while `aud` identifies **who may receive it**; both must be checked against trusted configuration and the right token profile. For JWTs, the resource server must verify the signature and match `aud` (string or array) **exactly**, without inferring from issuer, client ID, or scope. For opaque tokens, introspection and equivalent resource-binding proof are required. A matching audience alone is not sufficient authorization: the API must still validate expiration, token type, scope, and resource permissions, while protecting access tokens against theft and replay.

**References:** RFC 7519 (JSON Web Token, `aud`); RFC 8725 (JWT Best Current Practices, audience and token substitution); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 7662 (OAuth 2.0 Token Introspection); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 8693 (OAuth 2.0 Token Exchange); RFC 6750 (Bearer Token Usage); RFC 9700 (OAuth 2.0 Security Best Current Practice); OpenID Connect Core 1.0.
