# How Do 401 and 403 Differ?

In APIs protected by **OAuth 2.0 access tokens**, the two HTTP status codes most frequently confused are **`401 Unauthorized`** and **`403 Forbidden`**. The name "Unauthorized" in 401 makes many people think it always refers to **lacking permissions**, yet in HTTP semantics 401 primarily concerns **missing or invalid authentication credentials for the target resource**. Meanwhile, 403 means the server **understood the request but refuses to authorize it**; with OAuth Bearer tokens, a classic case is a **valid token that lacks the required scope**.

This lesson **"How Do 401 and 403 Differ?"** belongs to the **Resource server** chapter of **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**. It connects trust models and token lifecycles, JWT/opaque tokens, access/refresh/ID tokens, claims, scope, audience, OAuth 2.0/OIDC authentication and authorization, revocation, and preventing token theft or replay.

> **Quick rule of thumb:** **401**: "This request has not been authenticated with credentials acceptable to the Resource Server"; **403**: "This request is refused, typically because the authenticated principal/token lacks sufficient permissions." This is a **practical model**, not an absolute equivalence: RFC 9110 allows 403 for many reasons beyond missing scope; Authorization Server dependency failures must be distinguished and **must not automatically be turned into user 401 errors**.

## 1. Root Rules in HTTP

**RFC 9110** specifies:

- **`401 Unauthorized`:** the request **has not been applied** because it lacks **valid authentication credentials** for the target resource. A server generating a 401 response **MUST** send at least one `WWW-Authenticate` challenge applicable to the target resource.
- **`403 Forbidden`:** the server understood the request but **refuses to authorize it**. If authentication credentials were provided, the server considers them **insufficient to grant access**; the client should not repeat the request with **the same credentials** expecting a different outcome. A server may use 403 for reasons beyond merely lacking a role.
- **`404 Not Found`:** under certain information-protection policies, a server **MAY** use 404 instead of 403 to **conceal the existence of a forbidden resource**.

The name `401 Unauthorized` is a historical HTTP status name; do not interpret it as "authorization determined the user lacks permissions." Understand `401` in the context of an **authentication challenge**, and `403` in the context of **refusal/authorization policy**.

| Scenario | Usually correct HTTP status | Meaning at the API |
|---|---:|---|
| No access token sent to an endpoint requiring Bearer | **401** | Lacks credentials satisfying the requirement |
| Broken signature, expired, revoked, wrong issuer/audience | **401** | Credential rejected by RS |
| Valid access token lacking `orders:write` | **403** | Insufficient scope for the operation |
| Right scope, but user does not own the order | **403** or **404** per policy | Object-level authorization denies access |
| API blocked by WAF/IP/geo/legal policy | **403** or other status per policy | Not necessarily an OAuth token error |
| AS introspection timeout/503 | **No token verdict** | Fail closed; typically a dependency/503 error |
| Request uses an unsupported HTTP method | **405** if method not supported | Do not misclassify as an auth error |
| Malformed Bearer request, multiple token transports | **400** usually appropriate per RFC 6750 | `invalid_request`, not "insufficient permission" |

**Never rely on "401 = not logged in, 403 = logged in" as your sole rule.** Someone **already logged in on the UI** can still send an **expired access token** and receive 401 from the API.

## 2. Authorization Server and Resource Server Have Distinct Responsibilities

In OAuth 2.0:

- **Authorization Server (AS):** authenticates/authorizes principals in the flow, issues access tokens, manages grants/refresh tokens/revocation, and may provide introspection.
- **Client:** application presenting access tokens when calling the API.
- **Resource Server (RS):** API receiving tokens, verifying validity **for this API**, and making permission decisions on specific endpoints and resources.
- **Resource owner / subject:** user or principal whose permissions are represented in the token, depending on grant/profile.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant DB as Order authorization/data

    C->>RS: GET /orders/123 + Bearer token
    RS->>RS: Parse credential/transport
    opt Opaque token or status check needed
        RS->>AS: Introspection over authenticated HTTPS
        AS-->>RS: active=true/false or dependency error
    end
    RS->>RS: Verify issuer, audience, purpose, exp, binding
    alt Token missing/invalid/inactive
        RS-->>C: HTTP 401 + WWW-Authenticate: Bearer
    else Token valid, missing scope
        RS-->>C: HTTP 403 insufficient_scope
    else Token valid, sufficient scope
        RS->>DB: Check order ownership/tenant/policy
        alt Forbidden object
            RS-->>C: HTTP 403 or intentional 404
        else Authorized
            RS-->>C: HTTP 200 data
        end
    end
~~~

**Two separate checks**: first **is the token a valid credential for this RS**, and second **is this specific request authorized**. `active:true` or a valid JWT signature **does not automatically** permit reading or modifying every order.

## 3. How Do Authentication and Authorization Differ?

**Authentication (AuthN)** asks: "Do the presented credentials prove an identity or authority source accepted by this API?" For an OAuth RS, this includes **verifying the access token** and its constraints.

**Authorization (AuthZ)** asks: "Is the authenticated principal/client allowed to perform **this action on this resource right now**?"

Example:

~~~text
Request:
    DELETE /orders/123
    Authorization: Bearer <ACCESS_TOKEN>

Token verification:
    signature          OK
    iss                trusted AS
    aud                orders-api
    exp                future
    token purpose      access_token
    scope              orders:read

Decision:
    token authentication succeeded
    requested DELETE requires orders:delete
    => 403 Forbidden (insufficient_scope)
~~~

Second example:

~~~text
Request:
    GET /orders/123
    Authorization: Bearer <EXPIRED_ACCESS_TOKEN>

Token verification:
    exp <= now
    => credential invalid for RS
    => 401 Unauthorized, Bearer invalid_token
~~~

**Practical point:** a request can have both an invalid token and insufficient permissions. The RS should **reject invalid credentials first**, never parsing scopes from an unverified token just to return 403.

## 4. RFC 6750: `WWW-Authenticate` on a Bearer Resource Server

**RFC 6750** defines how to present **OAuth 2.0 Bearer access tokens** to an RS and how to return Bearer challenges. When a request lacks sufficient authentication credentials, the RS responds with 401 and a `WWW-Authenticate` header using the `Bearer` scheme.

### 4.1. Missing Access Token

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Accept: application/json
~~~

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
Content-Type: application/json

{"message":"Authentication required"}
~~~

**`realm`** provides realm scope for interpreting the challenge at the RS; **it is not automatically an issuer URL or audience**. When a request carries **no authentication information at all**, RFC 6750 recommends **omitting `error`/`error_description`**, since there is no specific token error to explain yet.

### 4.2. Invalid or Expired Token

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <EXPIRED_ACCESS_TOKEN>
~~~

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{"message":"Access token is not valid"}
~~~

`invalid_token` covers **expired, revoked, malformed, or otherwise invalid credentials**. Avoid disclosing which user owned the token, when it was revoked, or internal verifier rejection details.

### 4.3. Valid Token Lacking Scope

~~~http
POST /orders/123/cancel HTTP/1.1
Host: api.example.test
Authorization: Bearer <VALID_ORDERS_READ_TOKEN>
Content-Type: application/json

{"reason":"user-request"}
~~~

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
Content-Type: application/json

{"message":"Insufficient permission"}
~~~

`scope` in the challenge indicates **the required scope** that the RS may advertise per policy, **not a permission automatically granted** to the client. If advertising required scopes could reveal internal endpoints or sensitive logic, consider omitting scope details in public responses.

**Do not collapse `HTTP status` and `OAuth error code` into a single concept.** `401`/`403` are HTTP status codes; `invalid_token`/`insufficient_scope` are parameter values in the **Bearer challenge**, not standalone status codes.

## 5. Three Standard RFC 6750 Bearer Errors

| Bearer `error` | Meaning in OAuth Bearer | Recommended HTTP status |
|---|---|---|
| **`invalid_request`** | Malformed syntax/request, token sent via multiple methods, unsupported parameters, etc. | **400 Bad Request** |
| **`invalid_token`** | Token expired, revoked, malformed, or invalid for other reasons | **401 Unauthorized** |
| **`insufficient_scope`** | Request requires higher privileges than provided by the access token | **403 Forbidden** |

RFC 6750 uses **SHOULD** for HTTP statuses across many of these scenarios; do not interpret the table as "every implementation must return one rigid code with zero exceptions." **HTTP semantics, security policies, and provider profiles** still apply.

### Non-Bearer Tokens?

If the RS supports **DPoP** or another sender-constrained token mechanism, errors/challenges may follow the **DPoP/mTLS profile** with additional requirements. Never use a `Bearer` challenge in a way that accidentally bypasses proof-of-possession. This lesson's main examples use Bearer to illustrate `401/403`; for DPoP, consult RFC 9449.

## 6. 401 When No Token Is Sent at All

An endpoint accepting only Bearer access tokens may receive:

~~~http
GET /api/me HTTP/1.1
Host: api.example.test
~~~

If no other authentication method is supported, the RS **cannot authenticate the request**. Returning `401` with a Bearer challenge is appropriate.

**Avoid:**

- Returning `403 insufficient_scope` when no token was even sent to inspect scopes.
- Returning a body containing internal user or session lists.
- Redirecting a JSON API with `302` to an HTML login page just because a browser called the endpoint; for an OAuth RS, a 401/Bearer challenge is clearer and standard.
- Attempting to grab a frontend **ID token** from a cookie and treating it as an API access token outside contract.

An SPA/BFF can redirect users to login **at the application tier**, while the **RS API** communicates authentication errors per its chosen protocol.

## 7. 401 When Access Token Fails Signature, Issuer, or Algorithm Checks

For JWT access tokens, the RS must trust claims **only after proper cryptographic and profile verification**:

| Check | Failure example | RS outcome |
|---|---|---|
| **JWS signature** | Modified signature or unknown key | **401** |
| **Allowed `alg`** | `alg=none` in a JWS-required profile | **401** |
| **Trusted `iss`** | Token from another issuer/tenant | **401** |
| **`aud`** | Token issued for Billing, sent to Orders | **401** |
| **`typ`/purpose** | ID token used as API access token | **401** |
| **`exp`/`nbf`** | Token expired / not yet valid | **401** |
| **Revocation/`jti`** | Token revoked per policy | **401** |
| **Sender proof** | DPoP/mTLS binding/proof fails | Reject per token/profile; do not grant access |

A JWT **validly signed by the AS** with `aud=billing-api` is **not a valid credential for Orders API**. Therefore, an audience error is appropriately **401 `invalid_token`**; **do not** treat it as 403 missing scope on Orders.

**A matching `client_id` or `sub` does not replace `aud`.** A token meant for another RS must never run authorization rules on the current RS.

## 8. 401 When a Token Is Expired, Revoked, or Inactive

An access token can be invalid even if it was previously valid:

- **`exp` has been reached/passed**; reject whenever `now >= exp`.
- **`nbf` is in the future**, so the token is not yet valid.
- Token was **revoked** by the AS/incident handler and the RS has visibility into revocation.
- **Opaque token introspection** returns `{"active":false}`.
- Token has a valid signature, yet its **token family/grant/session version** was invalidated by policy and the RS enforces version checks.
- Sender-constrained token lacks valid proof per profile.

~~~json
{
  "active": false
}
~~~

That is a valid AS introspection verdict, typically causing the RS to reject the token and return 401 to the client on Bearer-protected endpoints. However, **`active:false` does not necessarily mean expired**; the AS may return false when the token does not exist, was revoked, or the RS is not authorized to view the token's state.

### Revocation Lag

If the RS verifies **JWTs offline** without checking a denylist or epoch, revoking a refresh-token family at the AS **does not automatically stop already-issued JWT access tokens** before `exp`. If the RS caches introspection `active:true` results, a **stale-token window** exists until TTL/invalidation takes effect.

Once a token is determined to be invalid, the RS returns 401. Yet **never claim all refresh/access tokens stop working immediately** unless your distributed architecture guarantees propagation.

## 9. 403 When a Token Is Valid but Lacks Scope

Suppose the AS issues a token for Orders API:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders-api.example.test",
  "scope": "orders:read profile",
  "client_id": "orders-web",
  "exp": 1800003600
}
~~~

*JSON is an illustrative payload only, not a real signed JWT; timestamps are compared against request-time clocks.*

| Request | Required scope | Decision if token is valid |
|---|---|---|
| `GET /orders/123` | `orders:read` | Passes scope check; **still requires object ACL** |
| `POST /orders` | `orders:write` | **403 `insufficient_scope`** |
| `POST /orders/123/cancel` | `orders:cancel` | **403 `insufficient_scope`** |
| `GET /account/profile` | `profile` and right audience/API | May pass scope if audience/policy match |
| `GET /admin/orders` | Dedicated admin policy | Must not be inferred from `orders:read` |

**Scope by itself is not complete authorization.** It typically represents permissions granted to the client/token by the AS; the API must still check **tenant, ownership, roles, and dynamic ABAC/policies**.

### Exact Scope Matching

~~~java
// WRONG: "orders:read:any" contains "orders:read".
boolean allowed = scopeText.contains("orders:read");
~~~

Split scopes into **space-delimited** tokens per contract, then perform **exact matching**. Spring Security typically maps `scope`/`scp` to authorities like `SCOPE_orders:read`; verify how your AS emits claims and how your application converter maps them.

## 10. 403 When Object-Level Authorization Denies Access

An access token with `scope=orders:read` and `aud=orders-api` still does not authorize reading **every order**.

~~~text
Authenticated subject: user-42
Token audience:       orders-api
Token scope:          orders:read
Request:              GET /orders/987
Order 987 owner:      user-99
------------------------------------------------
Token valid?          YES
Scope valid?          YES
Object authorized?    NO
Result:               403 or 404 based on privacy policy
~~~

Skipping **ownership/tenant/relationship** checks after validating scope creates **Broken Object Level Authorization (BOLA/IDOR)**.

**Layered check pattern:**

1. Is the token valid for this RS? If not → 401.
2. Is the scope sufficient for the API operation? If not → 403 `insufficient_scope`.
3. Is the principal authorized for the **queried object**? If not → defined 403 or 404.
4. Does the resource state permit the operation (locked order, archived, conflict)? Another status like 409 may apply.
5. If all pass → execute and return a success response.

**Never conflate an object-ACL 403 with OAuth `insufficient_scope`.** When a token already has the right scope yet the owner differs, `WWW-Authenticate: Bearer error="insufficient_scope"` misleads clients into requesting extra scopes when the real issue is **object policy**.

## 11. When to Return 404 Instead of 403?

RFC 9110 allows a server to return **404 Not Found** to **conceal the existence of a forbidden resource**. For example:

- User A requests `GET /private-documents/doc-of-user-B`.
- Returning 403 for existing documents and 404 for nonexistent ones lets an attacker **enumerate valid IDs**.
- The API may return **404 for both nonexistent documents and documents A is not permitted to know about**.

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json
Cache-Control: no-store

{"message":"Resource not found"}
~~~

**This is a privacy-policy choice, not a rule that "every permission denial returns 404."**

- On admin endpoints, 403 can help administrators understand missing privileges.
- On confidential resources, 404 prevents disclosing resource existence.
- The policy must be consistent across **status codes, messages, timing, and metadata** so it does not introduce side-channel leaks.
- 404 only hides existence; **it does not replace access control** or allow skipping authentication checks.
- For requests without a token, the RS may need to issue a 401 challenge before evaluating authorization; concealment design must account for endpoint and security requirements.

## 12. Distinguishing 400, 401, 403, 404, 405, 429, and 503

| Status | Common description | Example in an OAuth RS |
|---|---|---|
| **400 Bad Request** | Request violates syntax/contract | Bearer token sent in both header and query; `invalid_request` |
| **401 Unauthorized** | Authentication credentials missing/rejected | Missing, invalid, expired, or wrong-audience token |
| **403 Forbidden** | Request understood and refused | Valid token missing scope; object ACL deny; business access policy |
| **404 Not Found** | Resource does not exist or existence is concealed | Document belonging to another tenant hidden |
| **405 Method Not Allowed** | HTTP method unsupported | POST on a GET-only endpoint, with `Allow` header per HTTP |
| **409 Conflict** | Resource state conflicts with request | Order already cancelled; cannot transition again |
| **429 Too Many Requests** | Rate-limited | Client/API exceeded quota; usually includes retry policy |
| **500 Internal Server Error** | Unexpected server failure | Unhandled exception in policy service |
| **503 Service Unavailable** | Service/dependency temporarily unavailable | AS introspection unreachable per policy |

**Never force every API failure into 401/403.** An AS outage does not prove the user's token is invalid; a database bug does not mean the user lacks scope. Accurate classification avoids **hiding security or operational incidents**.

### AS HTTP Status Is Not the Client's Status

If the RS calls the introspection endpoint and the AS returns **401 because the RS's credentials are wrong**, that is an **authentication failure between the RS and the AS**. The RS must not forward that as "user credentials invalid" and force users to log in again. It is an **integration/dependency failure** that should fail closed, log safely, and respond per availability policy.

## 13. Opaque Tokens and RFC 7662: Active Is Different from Authorization

For **opaque tokens**, instead of reading a JWT payload locally, the RS may call the AS via **RFC 7662 Token Introspection**.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

**AS returns 200 inactive:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
~~~

The RS treats the token as inactive and, on Bearer-protected endpoints, returns **401** to the client.

**AS returns 200 active:**

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": "https://orders-api.example.test",
  "scope": "orders:read",
  "token_type": "Bearer",
  "exp": 1800003600,
  "client_id": "orders-web",
  "sub": "user-42"
}
~~~

The RS must verify token purpose, issuer, audience, expiry, scope/claims, and object permissions. **`active:true` alone** is never enough to allow access.

### Introspection Failure Is Not an Inactive Token

| Response from AS | What the RS knows | Handling |
|---|---|---|
| HTTP 200 + `{"active":false}` | AS states token is inactive / RS not permitted to know | Deny token; 401 typically appropriate |
| HTTP 200 + `{"active":true,...}` | AS states active in context | Continue policy checks; may still yield 403 |
| HTTP 401 from AS | RS credentials invalid/missing | Fail closed; **dependency failure**; do not mark user token invalid |
| HTTP 500/503, timeout/TLS error | **No verdict** | Fail closed; usually RS 503/500 |
| HTTP 200 missing `active` or string type | Invalid response | Fail closed; protocol error; never coerce to boolean |

**`token_type_hint=access_token` is only a lookup hint**; it does not prove the credential is an access token. The RS needs an AS contract on token purpose (never accepting refresh/ID tokens at the API).

## 14. JWT Access Tokens: Minimum Verification Before Returning 403

For a JWT access token—for example under the **RFC 9068** profile—before inspecting scopes to decide insufficient permissions, the RS must verify:

1. **Header `typ`** matches the supported access-token profile; never accept ID tokens or refresh tokens as API ATs.
2. **`alg`** is in the allowed list, rejecting `none` and algorithm confusion.
3. **Signature** matches a key from the **trusted issuer's** JWKS; never fetch `jku`/`x5u` from untrusted JWTs.
4. **`iss`** matches the configured issuer; key JWKS caches by issuer and tenant rather than `kid` alone.
5. **`aud`** contains **the current Resource Server's audience** as an exact string.
6. **`exp`**, `nbf`, and timing rules per profile; check exact bounds.
7. **`sub`**, `client_id`, `iat`, `jti`, and mandatory claims per profile / AS–RS contract.
8. **Revocation/epoch** when early invalidation before `exp` is required.
9. **`cnf`/DPoP/mTLS proof** if the token is sender-constrained.
10. **Scope/authorization details** and object/tenant policy for the specific request.

~~~mermaid
flowchart TD
    A["HTTP request to Orders API"] --> B{"Bearer credential present & syntactically valid?"}
    B -->|"No"| U["401 + Bearer challenge"]
    B -->|"Yes"| C{"JWT verify / opaque introspect succeeds?"}
    C -->|"No: invalid token"| U
    C -->|"No: AS dependency/timeout"| S["Fail closed: 503/500 per policy"]
    C -->|"Yes"| D{"iss, aud, token use, exp/nbf, binding pass?"}
    D -->|"No"| U
    D -->|"Yes"| E{"Scope/route permission sufficient?"}
    E -->|"No"| F["403 insufficient_scope"]
    E -->|"Yes"| G{"Tenant/object ACL permits?"}
    G -->|"No"| H["403 or 404 conceal"]
    G -->|"Yes"| OK["2xx / proceed with business processing"]
~~~

**Important:** a validly signed JWT with the **wrong audience** must never be "treated as authenticated" and returned 403 for lacking scope; that token is **not a valid credential for this RS**.

## 15. Access Tokens, ID Tokens, Refresh Tokens, and Token Purpose Confusion

A mistake that causes misclassified statuses is trying to authorize with a **wrong-purpose token**.

| Credential sent to Orders API | Actual meaning | Handling |
|---|---|---|
| Access token intended for Orders | Valid API credential **if all other checks pass** | 200/403 depending on authorization |
| Access token intended for Billing | Credential meant for another Resource Server | **401 `invalid_token`** |
| OIDC ID token `aud=orders-web` | Authenticates user to OIDC client/RP, **not** for calling APIs | **401 `invalid_token`** |
| Refresh token | Used at AS `/token` to get new ATs | **401 `invalid_token`** |
| Authorization code / device code | Used at OAuth grant endpoints | **401 `invalid_token`** |
| JWT with altered header/payload | Integrity/signature broken | **401 `invalid_token`** |
| Active token for right RS lacking scope | Valid principal/token, insufficient operation right | **403 `insufficient_scope`** |

**`token_type=Bearer` in an OAuth token response does not prove a credential is an access token for the right RS.** Opaque introspection returning `active:true` on a live refresh token also does not permit using a refresh token to call an API.

## 16. DPoP/mTLS: Statuses Must Reflect Both Credential and Proof

With **sender-constrained access tokens**:

- **DPoP (RFC 9449):** client sends a proof JWT alongside the token; the RS checks binding/`ath`, `htu`, `htm`, timestamps, `jti`, and profile rules. Invalid proof → invalid credential presentation; return challenges/errors per DPoP profile.
- **mTLS-bound AT (RFC 8705):** RS checks certificate binding against the token; the bearer string alone is insufficient without the matching certificate.
- **Audience and scope still apply**; a valid proof does not turn a Billing token into an Orders token.

~~~text
Token:
    aud = billing-api
    cnf = thumbprint of client's public key

Request to Orders:
    DPoP proof cryptographically valid for HTTP target
    BUT aud != orders-api

Result:
    deny invalid token for this RS;
    valid proof does not grant cross-resource access.
~~~

Never blindly emit `WWW-Authenticate: Bearer` on all DPoP responses. For PoP, the resource server must follow the agreed profile, nonce, and challenge rules without allowing a downgrade fallback to plain Bearer.

## 17. Scope, Role, Policy, and Object ACL Are Not the Same Thing

**Scope** typically reflects permissions granted to the **client/token** by the AS. **Role** can be a user or service attribute. **Object-level ACL/ABAC** is the RS's decision on a specific resource.

| Layer | Question | Example |
|---|---|---|
| Token validation | Is credential valid for this RS? | `aud=orders-api` |
| Scope enforcement | Which API actions may this token perform? | `orders:read` |
| Role/RBAC | Does the principal hold the required role? | `ROLE_SUPPORT` |
| Tenant context | Does token/subject belong to the target tenant? | `tenant=shop-42` |
| Object ACL/ABAC | Is access permitted on this specific object? | User owns order 123 |
| Business state | Does resource state allow the action right now? | Order already shipped, cannot cancel |

A token with the right scope for a different owner is still **403/404**, not 401. A user with an admin role presenting a **wrong-audience token** is still **401**.

**Never trust `roles`/`scope` from an unverified JWT payload.** Never use `contains("orders:read")` on a scope string instead of splitting exact tokens. Never treat every `403` as a prompt to ask for more OAuth scopes: object/tenant policies will not change even if more scopes are granted.

## 18. Spring Security 6: Configuring JWT and Scope on a Resource Server

Spring Security separates **authentication failures** from **authorization failures**. Example for an Orders API using **JWT Bearer**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableMethodSecurity
public class OrdersApiSecurity {
    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http)
            throws Exception {
        http
            // SEPARATE filter chain for Bearer-token-only APIs;
            // does NOT authenticate requests via cookie sessions.
            .securityMatcher("/orders/**")
            .csrf(csrf -> csrf.disable())
            .cors(withDefaults())
            .authorizeHttpRequests(auth -> auth
                // CORS preflight does not carry a Bearer token.
                .requestMatchers(HttpMethod.OPTIONS, "/orders/**")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth
                .jwt(withDefaults())
            );

        return http.build();
    }
}
~~~

**Assumptions:** this is a **dedicated filter chain for `/orders/**` that accepts only Bearer tokens in the `Authorization` header and does not support cookie-authenticated requests**. Therefore, CSRF is disabled only within this chain; **never disable CSRF application-wide if session cookies or browser endpoints exist**. CORS configuration for allowed origins, methods, and headers must be set separately; `permitAll` on `OPTIONS` does not mean accepting arbitrary origins. URLs outside `/orders/**` need their own chains/policies. The app must also have a trusted `JwtDecoder` (issuer, audience, key/alg/profile); Spring maps AS `scope` values to `SCOPE_orders:read`/`SCOPE_orders:write` via an appropriate converter.

### Expected Behavior

- **Missing/invalid token:** Spring Resource Server uses the **Bearer authentication entry point**, returning **401** with a challenge.
- **Valid token missing authority:** **access denied**, usually **403**, and in Bearer flows may include `insufficient_scope`.
- **Valid token, right scope, order owned by another user:** application/method authorization **denies** with 403 or 404 per policy.

**The framework behaves securely only when validation is configured properly.** A decoder checking only signature, issuer, and time without validating audience leaves a cross-resource vulnerability even if 401/403 codes look right on the surface.

## 19. Spring Security: Validating Issuer, Audience, and Time

Spring Security 6.x example using `NimbusJwtDecoder` and `OAuth2TokenValidator` to validate audience:

~~~java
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
public class OrdersJwtDecoderConfig {
    private static final String ISSUER =
            "https://auth.example.test";
    private static final String AUDIENCE =
            "https://orders-api.example.test";

    @Bean
    JwtDecoder ordersJwtDecoder() {
        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withIssuerLocation(ISSUER).build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
                jwt.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                        new OAuth2Error(
                                "invalid_token",
                                "Token audience mismatch",
                                null
                        )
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

**Example boundaries:**

1. The decoder must **verify the signature with a trusted issuer's key**, allow only permitted algorithms/key types, and support key rotation.
2. `createDefaultWithIssuer` retains framework checks; when adding custom validators, **never drop** issuer or expiry verification.
3. **Validate token purpose/`typ`** (e.g., `at+jwt` per RFC 9068) using the appropriate API for your library version and AS profile. This snippet does not automatically add all such checks.
4. `aud` must identify **Orders API**, not an OAuth `client_id` or frontend origin. With multiple issuers, pin the issuer–audience relationship.
5. Never take the issuer or JWKS URL from an untrusted token, header, or query string.
6. This code **does not check scope, role, or object permissions**; those reside in filter/method security as shown earlier.

**Never fix an audience error by disabling audience validation**; fix the **AS-issued audience, resource registration, or trusted RS configuration**.

## 20. Spring Security: Object-Level Authorization in Services

URL-level scope enforcement is only one layer. Endpoints can use method security:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrdersController {
    private final OrderService orderService;

    public OrdersController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') and " +
        "@orderAccess.canRead(authentication, #orderId)"
    )
    @GetMapping("/{orderId}")
    public OrderView getOrder(@PathVariable String orderId) {
        return orderService.findView(orderId);
    }
}
~~~

**Assumes** `@EnableMethodSecurity` is enabled and `orderAccess` is a trusted bean looking up object/tenant/ACL from server-managed data rather than reading a caller-supplied `ownerId`. `OrderService` and `OrderView` are illustrative application types, **not built-in Spring classes**.

**Never disguise a 403 as a 401:** when `@orderAccess.canRead` returns false because the user lacks access to the order, that is an **authorization denial**, not a cryptographic token error. To prevent enumeration, the service/controller may apply 404 per policy instead of default 403.

**Never rely on `/orders/**` URL rules as proof all paths are covered**: inspect method endpoints, internal routes, GraphQL resolvers, batch operations, and admin APIs. Deny-by-default at the application layer remains critical.

## 21. Spring Security Opaque Tokens: Introspection and Policy

For opaque access tokens, Spring Resource Server can be configured (depending on Spring Boot version) in `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspector
          client-secret: "INJECT_FROM_SECRET_MANAGER"
~~~

**Placeholders are not real secrets.** Manage RS credentials via a secret manager or secure environment injection; never commit them to repositories.

### Processing Flow

- AS returns `active:false` → introspector rejects token → RS **401**.
- AS returns `active:true`, yet token lacks `SCOPE_orders:write` → authorization filter → **403**.
- AS returns `active:true`, yet `aud` is wrong or token purpose is refresh/ID → adapter/validator must reject as invalid token → **401**.
- AS introspection returns 401 due to wrong **RS** credentials, or TLS times out → connectivity/authentication failure between RS and AS; must **fail closed** for operations to investigate; **never declare the user's token invalid**.

**Spring's default introspection does not automatically know all product audience/purpose policies.** Add validator/introspector wrappers per contract to check issuer, audience, usage, `exp`, and required metadata, or ensure equivalent enforcement via resource-specific introspection at the AS.

## 22. Java 17: Decision Table as a Pure Function

To keep authentication and authorization cleanly separated, decouple the **token trust** verdict from **scope/object policy**. This Java 17 snippet uses `Clock` and immutable records as an illustrative **decision model**; it does not verify JWTs or call introspection itself.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class ResourceServerDecision {
    public enum TokenVerdict {
        MISSING, INVALID, ACTIVE, DEPENDENCY_UNAVAILABLE
    }

    public enum ApiDecision {
        UNAUTHORIZED_401,
        FORBIDDEN_403_SCOPE,
        FORBIDDEN_403_OBJECT,
        SERVICE_UNAVAILABLE_503,
        ALLOW
    }

    public record VerifiedToken(
            String issuer,
            Set<String> audiences,
            Set<String> scopes,
            Instant expiresAt,
            String purpose
    ) {}

    public record Input(
            TokenVerdict verdict,
            VerifiedToken token,
            String expectedIssuer,
            String expectedAudience,
            String requiredScope,
            boolean objectPermissionGranted
    ) {
        public Input {
            Objects.requireNonNull(verdict);
            Objects.requireNonNull(expectedIssuer);
            Objects.requireNonNull(expectedAudience);
            Objects.requireNonNull(requiredScope);
        }
    }

    public static ApiDecision decide(Input in, Clock clock) {
        if (in.verdict() == TokenVerdict.DEPENDENCY_UNAVAILABLE) {
            return ApiDecision.SERVICE_UNAVAILABLE_503;
        }
        if (in.verdict() != TokenVerdict.ACTIVE) {
            return ApiDecision.UNAUTHORIZED_401;
        }

        VerifiedToken t = in.token();
        if (t == null
                || !in.expectedIssuer().equals(t.issuer())
                || t.audiences() == null
                || !t.audiences().contains(in.expectedAudience())
                || !"access_token".equals(t.purpose())
                || t.expiresAt() == null
                || !clock.instant().isBefore(t.expiresAt())) {
            return ApiDecision.UNAUTHORIZED_401;
        }

        if (t.scopes() == null
                || !t.scopes().contains(in.requiredScope())) {
            return ApiDecision.FORBIDDEN_403_SCOPE;
        }

        if (!in.objectPermissionGranted()) {
            return ApiDecision.FORBIDDEN_403_OBJECT;
        }
        return ApiDecision.ALLOW;
    }

    public static void main(String[] args) {
        Clock now = Clock.fixed(
                Instant.parse("2026-11-23T10:00:00Z"),
                java.time.ZoneOffset.UTC
        );
        VerifiedToken readOnly = new VerifiedToken(
                "https://auth.example.test",
                Set.of("https://orders-api.example.test"),
                Set.of("orders:read"),
                Instant.parse("2026-11-23T10:15:00Z"),
                "access_token"
        );

        Input input = new Input(
                TokenVerdict.ACTIVE,
                readOnly,
                "https://auth.example.test",
                "https://orders-api.example.test",
                "orders:write",
                true
        );

        System.out.println(decide(input, now));
        // FORBIDDEN_403_SCOPE
    }

    private ResourceServerDecision() {}
}
~~~

### Do Not Mistake the Decision Model for an Authentication Library

- `VerifiedToken` **must only be built by a trusted adapter** after JWT signature/profile validation or authenticated introspection. Building it straight from a client-supplied JSON body provides **zero security**.
- `purpose="access_token"` is a **trusted classification result**, not a browser-supplied claim.
- The snippet omits `nbf`, `iat`, sender proof, signature, revocation, tenant identity, network errors, and scope mapping; those belong in the verifier/adapter.
- `objectPermissionGranted` must come from **RS policy/DB**, never from the HTTP request payload.
- `DEPENDENCY_UNAVAILABLE` illustrates fail-closed 503; not every framework always maps network outages to 503.
- `403_SCOPE` is separated from `403_OBJECT` so **Bearer `insufficient_scope`** is emitted only when appropriate, avoiding internal ACL leakage.

## 23. How Should an SPA/BFF Frontend React to 401 and 403?

Clients need distinct handling per status:

| Status | Client interpretation | Appropriate action |
|---|---|---|
| **401** | Missing/expired/rejected access token | May attempt a **single refresh** if an RT/session and flow permit; if still 401 → re-authenticate |
| **403** | Request denied by authorization policy | Do not retry with the same access token endlessly; show insufficient permission / access denied |
| **404** | Resource not found or concealed | Show a generic message; do not guess permissions |
| **429** | Quota/rate limit | Back off per policy / `Retry-After` if present |
| **503** | API/auth dependency temporarily unavailable | Bounded retry where appropriate; do not wipe user credentials needlessly |

### JavaScript Fetch Example

~~~javascript
async function fetchOrder(orderId, accessToken, refreshOnce) {
  const url = "/api/orders/" + encodeURIComponent(orderId);

  const request = (token) => fetch(url, {
    method: "GET",
    headers: { Authorization: "Bearer " + token }
  });

  let response = await request(accessToken);

  if (response.status === 401) {
    // Refresh only when the client/session actually has a valid flow.
    // refreshOnce must be single-flight to avoid RT reuse races.
    const freshToken = await refreshOnce();
    if (freshToken) {
      response = await request(freshToken);
    }
    if (response.status === 401) {
      throw new Error("Please authenticate again");
    }
  }

  if (response.status === 403) {
    throw new Error("You do not have permission");
  }
  if (response.status === 404) {
    throw new Error("Order not found");
  }
  if (response.status === 503) {
    throw new Error("Service temporarily unavailable");
  }
  if (!response.ok) {
    throw new Error("Request failed");
  }
  return response.json();
}
~~~

**Example limitations:** does not cover full refresh failures, retries, rate limits, cancellation, or body cloning. `refreshOnce` must be managed by a trusted **auth/session module**, without exposing raw refresh tokens to the frontend when using a BFF architecture.

### Never Auto-Refresh Infinitely

If 401 resulted from **wrong issuer/audience**, refreshing against the same misconfigured resource yields a new token that is **still wrong**; fix the AS/client configuration. If 401 resulted from revocation/compromise, refresh may return `invalid_grant`; the client must **re-authenticate** rather than looping endlessly. A 403 from missing scope may require **new consent, step-up, or a privilege-request workflow**, not repeating the same refresh call.

## 24. OAuth Token Endpoint `invalid_grant` Differs from 401 at the Resource Server

Three places are commonly confused:

| Location | Request | Typical outcome |
|---|---|---|
| **AS authorization endpoint** | Browser login/consent | Redirects, user interaction, OAuth errors |
| **AS token endpoint** | `grant_type=refresh_token` with expired RT | Usually **400** + JSON `invalid_grant` |
| **AS introspection endpoint** | RS authenticating with wrong credentials | **401** from AS to **RS**, not the user API |
| **Resource Server API** | Expired/invalid Bearer AT | **401** + Bearer `invalid_token` |
| **Resource Server API** | Valid Bearer AT missing scope | **403** + Bearer `insufficient_scope` |

Example token-endpoint failure not to be confused with a Bearer challenge:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
~~~

`invalid_grant` at the AS indicates an invalid, expired, or policy-revoked refresh/authorization grant. It **does not replace** `WWW-Authenticate: Bearer` at the RS.

## 25. Browser Cookies, CORS, CSRF, and Unclear Status Causes

An app using **session cookies** instead of Bearer access tokens can produce 401/403 via different mechanisms:

- Missing/expired session cookie → web backend may return 401 or redirect to login (depending on browser UI/API contract).
- Valid session lacking permission → 403/404.
- **Missing or invalid CSRF token** → Spring Security normally returns **403**, even when the user holds a valid session. That is not OAuth `insufficient_scope`.
- **Blocked CORS preflight** → the browser may surface only a **CORS error**, and JavaScript cannot always inspect the response status/body; do not jump to concluding the access token is invalid.
- Browser sends cross-origin fetch forgetting `credentials:"include"` → session cookie is omitted, leading to 401.
- `SameSite=Lax/Strict` cookie withheld on cross-site fetch/POST → browser omits cookie; API sees an anonymous request and returns 401.

### `OPTIONS` Preflight Is Not a Bearer-Protected Business Request

For CORS-enabled APIs, `OPTIONS` preflight requests normally **do not carry the actual request's Bearer token**. Gateways and security filters must handle preflight per CORS policy rather than **accidentally requiring an access token on every `OPTIONS`**, which breaks legitimate browser calls before authentication.

**CSRF 403 and OAuth scope 403 must be distinguished in telemetry and exception handlers.** Never return `WWW-Authenticate: Bearer error="insufficient_scope"` when the real cause is a missing CSRF token.

## 26. API Gateway, Service Mesh, and Status Mapping

In a microservices architecture:

~~~text
Browser/App
   |
   v
API Gateway (JWT check, route policy)
   |
   +--> Orders API (object authorization)
   |
   +--> Billing API (separate resource)
   |
   +--> Admin API (role/tenant policy)
~~~

The gateway may return:

- **401** when the Bearer token is missing, fails signature/issuer/route-audience checks, or is expired.
- **403** when the route requires a scope the client lacks.
- **403** on WAF/IP blocks, **unrelated to OAuth scope**.
- **503/502/504** on backend/auth dependency failures per infrastructure; never convert these into `invalid_token` without evidence.

Downstream services may still return **403/404** for object ACLs even after the gateway has verified the JWT.

### Mapping Mistakes to Avoid

1. Gateway verifies signatures but **forgets per-route audience**; Billing tokens leak into Orders.
2. Gateway converts every downstream `403` into `401`, triggering pointless frontend token refreshes.
3. Backend returns 401 because a proxy stripped trusted auth headers, and the UI thinks "the user logged out."
4. Gateway attaches `WWW-Authenticate` to all 403 responses regardless of whether the cause was WAF or business ACL.
5. Browsers can call the backend directly bypassing the gateway, while the backend fails to enforce its own trust boundary.
6. Nodes cache JWKS keyed only by `kid` without issuer/tenant.

**Make invalid-token decisions at the verification boundary** and authorization decisions at the RS/service; pass protected internal **reason categories** without exposing raw claims or credentials externally.

## 27. Security Information Disclosure: Informative Enough, Never Leaking Secrets

401/403 errors form part of your **API contract and attack surface**:

- Never return raw access tokens, refresh tokens, session cookies, `Authorization` headers, full JWT payloads, sensitive `jti` values, or PII.
- Never reveal whether user B owns an order through enumerable differences in error messages or status codes.
- Never expose overly detailed internal policy names, such as "user 42 is not in group fraud-investigation-vip."
- When including `scope` in `insufficient_scope`, expose only scopes the client is permitted to know rather than high-privilege internal permission names.
- Use generic messages and credential-free correlation IDs.

### Must 401 Always Include `WWW-Authenticate`?

**Per RFC 9110, a server sending 401 MUST include at least one applicable challenge.** In a Bearer RS, that is normally `WWW-Authenticate: Bearer ...`. When a 401 originates from a reverse proxy or framework, inspect the **actual response headers** to verify the proxy did not strip or overwrite the challenge.

### Does 403 Need `WWW-Authenticate`?

Not **every 403** needs a Bearer challenge. For **`insufficient_scope` per RFC 6750**, including a challenge with `error="insufficient_scope"` is often helpful; for object/tenant ACL denials or WAF blocks, a generic 403 response is usually better.

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "detail": "You cannot access this resource."
}
~~~

**`application/problem+json`** is the Problem Details format from **RFC 9457**, not a mandatory requirement of RFC 6750. Regardless of body format, status codes and Bearer challenges must adhere to the contract.

## 28. Case Study: Four Requests to Orders API

Assumptions:

- Trusted issuer: `https://auth.example.test`.
- Expected audience: `https://orders-api.example.test`.
- Read scope: `orders:read`; cancel scope: `orders:cancel`.
- User `U42` is permitted to read Order `123` but not Order `987` belonging to another user.

### Case A — Missing Token

~~~http
GET /orders/123 HTTP/1.1
Host: orders-api.example.test
~~~

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
~~~

No credentials present. Do not attach `insufficient_scope`.

### Case B — Expired Token

~~~json
{
  "iss": "https://auth.example.test",
  "aud": "https://orders-api.example.test",
  "sub": "U42",
  "scope": "orders:read",
  "exp": 1800000000
}
~~~

Suppose `now=1800000001`, so the token is expired. RS returns **401 `invalid_token`**, even though scope and audience match. Never return 403 simply because the endpoint also requires permissions.

### Case C — Valid Token Lacking Scope

~~~json
{
  "iss": "https://auth.example.test",
  "aud": "https://orders-api.example.test",
  "sub": "U42",
  "scope": "orders:read",
  "exp": 1800003600
}
~~~

Suppose `now=1800000100` and the request is `POST /orders/123/cancel`. The token is valid, yet lacks `orders:cancel` → **403 `insufficient_scope`**.

### Case D — Valid Token, Right Scope, Wrong Owner

With the same token from Case C, request `GET /orders/987`:

~~~text
Access token valid                 YES
Audience orders-api               YES
Scope orders:read                 YES
Order 987 belongs to U42          NO
Result                            403 or 404 based on privacy policy
~~~

Do not return `insufficient_scope`, because the token already carries `orders:read`. **The reason is object-level permission.**

### Case E — Billing Token Sent to Orders

~~~json
{
  "iss": "https://auth.example.test",
  "aud": "https://billing-api.example.test",
  "sub": "U42",
  "scope": "orders:read",
  "exp": 1800003600
}
~~~

The AS signature may be valid and scope may appear adequate, yet the audience **is not Orders RS** → **401 `invalid_token`**.

### Case F — AS Outage During Introspection

An unverified opaque token arrives at the RS. The RS calls introspection and the AS times out. That means **no verdict**, not `active:false`. The RS **must not grant access**, usually returning **503** per availability policy and alerting operations. Clients should not wipe entire user sessions solely over a transient outage.

**Case takeaway:** verification order matters: **credential validity → scope → object authorization → business operation**. Status codes guide proper client behavior, not as a substitute for security checks.

## 29. Observability: Tracking Exact Internal Causes

Avoid logging every rejected request under a single generic `AUTH_FAILED` event.

| Internal event category | Typical HTTP status | Operational meaning |
|---|---|---|
| `AUTH_MISSING_CREDENTIAL` | 401 | Anonymous request to a protected route |
| `AUTH_INVALID_SIGNATURE` | 401 | Corrupted token or wrong key/issuer |
| `AUTH_EXPIRED_TOKEN` | 401 | TTL elapsed; client refresh issue |
| `AUTH_WRONG_AUDIENCE` | 401 | Token for another API; possible token substitution |
| `AUTH_REVOKED_TOKEN` | 401 | Observed grant/session/token revocation |
| `AUTH_TOKEN_PURPOSE_MISMATCH` | 401 | Misused ID/refresh token |
| `AUTH_INSUFFICIENT_SCOPE` | 403 | Client/token lacks endpoint scope |
| `AUTH_OBJECT_FORBIDDEN` | 403/404 | Tenant/ownership/ABAC denial |
| `AUTH_CSRF_REJECTED` | 403 | Browser cookie-auth request failed CSRF |
| `AUTH_INTROSPECTION_UNAVAILABLE` | 503/5xx | AS dependency failed |
| `AUTH_RS_CREDENTIAL_INVALID` | 503/5xx | Misconfigured RS→AS authentication |
| `AUTH_GATEWAY_POLICY_BLOCK` | 403/429/... | WAF, quota, or network policy |

Example audit JSON **without tokens**:

~~~json
{
  "event_type": "resource.authorization.denied",
  "occurred_at": "2026-11-23T10:15:00Z",
  "resource_server": "orders-api",
  "issuer": "https://auth.example.test",
  "request_route": "POST /orders/{id}/cancel",
  "http_status": 403,
  "reason_category": "AUTH_INSUFFICIENT_SCOPE",
  "client_id": "orders-web",
  "token_ref": "hmac-pseudonym-not-raw-token",
  "raw_token_logged": false,
  "correlation_ref": "req-pseudo-42"
}
~~~

`raw_token_logged=false` is an expectation; verify reverse proxies, gateways, APM, tracing, exception logs, and support screenshots.

### Metrics to Monitor

- 401/403/404/503 broken down by **route, client, issuer, region, and deployment version**.
- Ratios of `invalid_token` vs. `insufficient_scope` vs. object ACL denials.
- Unexpected spikes in **wrong audience** after AS/gateway deployments or token substitution.
- Introspection timeouts/failures and RS credential rotation issues.
- Refresh retries or login loops triggered after 401s.
- CSRF 403s vs. scope 403s so browser bugs are not confused with missing OAuth grants.
- Revocation propagation lag across JWT denylists and introspection caches.

**Never log raw Bearer tokens to debug 401s.** When correlation is needed, use an internal HMAC fingerprint with key rotation and retention controls instead of dumping raw JWTs into logs.

## 30. Common Misconceptions

**"401 means not logged in."** Incomplete. An authenticated user can still send an expired, wrong-audience, or revoked token and get 401.

**"403 means the account does not exist."** False. 403 is a policy refusal; existence can be hidden with 404.

**"A token validly signed by the AS can never return 401."** False. Wrong `aud`/`iss`/`typ`/`exp` still makes the token invalid for that RS.

**"Tokens missing a scope should return 401 so the client logs in again."** Incorrect for Bearer `insufficient_scope`: a valid token lacking a scope is typically **403**; the client may need new consent or permissions.

**"403 always means OAuth `insufficient_scope`."** False. 403 can also stem from object ACLs, tenants, CSRF, WAF, or other policies.

**"Any 401/403 can be fixed by refreshing the token."** False. ACL/scope 403s usually remain unchanged after refreshing the same grant, and wrong-audience 401s cannot be fixed by infinite refreshes.

**"An introspection 401 always means the user must log in again."** False. An introspection 401 can mean **the RS's own client credentials** to the AS are wrong—a service error.

**"Omitting `WWW-Authenticate` on a Bearer 401 is fine."** Per HTTP RFC 9110, 401 **must** include an appropriate challenge; RFC 6750 specifies the Bearer challenge.

**"Return 403 when no token is present to avoid exposing endpoints."** No universal rule works that way: protected RS endpoints requiring authentication normally return a 401 challenge; 404 concealment applies to specific resource-hiding policies.

**"A 401 from the backend means CORS is broken."** Not always. Browsers can surface CORS failures while hiding responses from JS; separate network, cookie, preflight, and authorization causes.

**"If the user is an admin, a wrong-audience token should still work."** False. Admin roles do not compensate for a token issued for another API.

**"403 means the frontend can add the missing scope to the token."** False. Scopes are granted by the AS under valid grants/consent, and the RS trusts only verified tokens/metadata.

**"A 403 on `GET` for another user's order means the token expired."** False. That is object-level authorization, which may be masked with 404.

**"During key-rotation errors, tokens should be accepted temporarily."** False. When JWKS retrieval fails and a new token cannot be verified, **fail closed**; distinguish invalid tokens from dependency outages.

## 31. 401/403 Test Matrix for a Resource Server

| Test | Input/behavior | Expected outcome |
|---|---|---|
| **T1 — Missing token** | GET protected endpoint without Authorization | **401** with `WWW-Authenticate: Bearer` |
| **T2 — Empty bearer** | Empty `Authorization: Bearer` | Reject authentication; grant no access |
| **T3 — Malformed header** | Invalid Authorization syntax | 400/401 per error profile; do not allow |
| **T4 — Multiple token transports** | Token in both header and query | `invalid_request`, usually **400** |
| **T5 — Invalid signature** | Tampered JWT payload | **401 `invalid_token`** |
| **T6 — `alg` none** | Unsigned JWT where JWS is required | **401** |
| **T7 — Unknown `kid`** | No matching trusted key | Fail closed; never fetch attacker URL |
| **T8 — Wrong issuer** | Same-format token from another tenant/issuer | **401** |
| **T9 — Wrong audience** | Billing AT sent to Orders | **401 `invalid_token`** |
| **T10 — Missing audience** | RFC 9068 JWT without `aud` | **401** |
| **T11 — ID token** | `aud=client_id` used to call API | **401** |
| **T12 — Refresh token** | Refresh token sent as Bearer to RS | **401** |
| **T13 — Auth code** | Authorization code sent as access token | **401** |
| **T14 — Expired AT** | `now >= exp` | **401 `invalid_token`** |
| **T15 — Future `nbf`** | Token not yet valid | **401** |
| **T16 — Revoked AT** | Introspection `active:false` | **401** |
| **T17 — Revoked-grant JWT** | RS enforces denylist/epoch | **401** once revocation is visible |
| **T18 — Offline JWT** | AS revokes RT while JWT AT is unexpired | Observe RS may still accept until `exp` without revocation check |
| **T19 — Active introspection** | `active:true`, yet missing scope | **403** after token validation |
| **T20 — Introspection missing `active`** | Malformed JSON / `"active":"true"` | Fail closed; protocol failure |
| **T21 — Introspection RS auth fails** | AS HTTP 401 for wrong RS credentials | Dependency error; do not force user login |
| **T22 — Introspection AS timeout** | AS unresponsive | Fail closed, typically 503/5xx |
| **T23 — Valid scope** | Orders token has `orders:read` | Passes scope; must still check object |
| **T24 — Insufficient scope** | GET needs `orders:read`, token lacks it | **403 `insufficient_scope`** |
| **T25 — Write requires scope** | POST needs `orders:write`, token has read only | **403 `insufficient_scope`** |
| **T26 — Substring scope** | Token `orders:read:any` vs. `orders:read` | **403**; no substring match |
| **T27 — Exact multi-scope** | `orders:read profile` | Exact check on each scope |
| **T28 — Scope challenge privacy** | 403 with sensitive required scope | Avoid over-exposing internal scopes |
| **T29 — Object owner mismatch** | User A reads B's order | **403/404** per privacy policy |
| **T30 — Cross-tenant object** | Valid scope, wrong tenant | **403/404** |
| **T31 — Object not found** | Nonexistent ID | **404** |
| **T32 — Hidden resource** | Document exists yet private | Consistent 404 concealment |
| **T33 — Role mismatch** | Valid token lacking admin role | **403** |
| **T34 — ABAC policy** | Right user role, invalid business rule | **403** or appropriate status |
| **T35 — Resource state conflict** | Order already cancelled, cancel requested again | **409** when true business conflict |
| **T36 — Unsupported HTTP method** | DELETE on GET-only endpoint | **405**, `Allow` header |
| **T37 — Rate limit** | Quota exceeded | **429**; never mark token invalid |
| **T38 — WAF forbidden** | Blocked IP | 403 WAF; do not label `insufficient_scope` |
| **T39 — DPoP missing proof** | DPoP-bound access token lacking proof | Reject per RFC 9449 |
| **T40 — DPoP wrong proof** | Proof signed with key not matching binding | Reject; no Bearer fallback |
| **T41 — mTLS binding** | Certificate does not match `cnf` | Reject |
| **T42 — Valid gateway** | Gateway/RS both verify right `aud` and scope | No cross-RS token leakage |
| **T43 — Gateway wrong `aud`** | Billing token routed to Orders | **401** at gateway or RS |
| **T44 — Downstream ACL** | Gateway token PASS, backend owner FAIL | **403/404**; never convert to 401 |
| **T45 — API missing WWW challenge** | Bearer 401 missing header | Test fails per HTTP/Bearer contract |
| **T46 — `invalid_token` header** | Expired JWT | Challenge `error="invalid_token"` valid |
| **T47 — `insufficient_scope` header** | Missing scope | `403`, scope challenge only if policy permits |
| **T48 — No-token error detail** | No Authorization header | Do not emit `invalid_token` arbitrarily |
| **T49 — Browser CSRF** | Cookie-auth POST missing CSRF | **403** CSRF, not OAuth scope |
| **T50 — Browser CORS preflight** | OPTIONS from trusted origin | Proper CORS policy; do not require Bearer on preflight |
| **T51 — Cross-origin missing credentials** | Fetch omitted cookies | Browser backend may 401; cookie issue, not scope |
| **T52 — SPA single refresh** | Initial AT expiration | Single-flight refresh bounded by policy |
| **T53 — No infinite refresh** | Consecutive 401s after refresh | Route to login/error, no loop |
| **T54 — No refresh on 403 ACL** | User does not own order | No refresh/token spam |
| **T55 — OAuth token endpoint grant error** | Invalid RT at AS | `400 invalid_grant`, distinct from RS 401 |
| **T56 — AS JWKS retrieval down** | RS lacks trusted key to verify | Fail closed, dependency handling |
| **T57 — Double denial** | Expired JWT and missing scope | Return 401 invalid token before evaluating scopes |
| **T58 — PII logging** | Canary token sent through gateway/APM | Zero raw AT/RT/JWT/cookies logged |
| **T59 — Problem details** | Object ACL 403 with RFC 9457 body | Generic body; never leak object existence |
| **T60 — Metrics categories** | Spike of wrong-audience 401s after release | Separate issuer, audience, scope, and AS outages |
| **T61 — All JWT checks pass** | Right issuer/aud/type/exp/scope, owner OK | **2xx** business response |
| **T62 — Concurrent revoked token** | Token revoked while cache active | Observe revocation SLA; never promise instant if unguaranteed |

**Test using mock/staging AS instances and canary tokens, never real production credentials.** A test using only a bad-signature token fails to verify audience validation; include a **validly signed JWT with the wrong `aud`** to catch token substitution. Likewise, testing only with a valid token on user A's object fails to catch BOLA; test a **same-scope token accessing user B's object**.

## 32. Implementation Checklist and Standards

### Resource Server Checklist

1. **Separate authentication and authorization:** missing/invalid token → typically 401; valid token lacking scope/permission → typically 403.
2. On 401, return an appropriate **`WWW-Authenticate` challenge** per RFC 9110/6750.
3. When no Bearer credentials were sent, **do not include unnecessary error details**.
4. For invalid/expired/revoked/wrong-audience/wrong-issuer tokens, return **401 `invalid_token`** per Bearer contract.
5. For valid tokens lacking scope, return **403 `insufficient_scope`** and expose required scopes only when appropriate.
6. For object/tenant ACL denials, return **403** or **404 conceal** per privacy policy; never label it `insufficient_scope`.
7. **Verify JWS/JWT per profile**, allowed algorithms, trusted keys, issuer, audience, token purpose/`typ`, `exp`/`nbf`, and required claims.
8. For opaque tokens, **introspect over authenticated HTTPS**, validating boolean `active` and the AS–RS metadata contract.
9. **Never treat introspection network or RS-credential errors as invalid user tokens**; fail closed and report dependency failure.
10. **Never accept ID, refresh, authorization, or device tokens as API access tokens**.
11. **Match scopes exactly**—never substrings—and enforce endpoint plus object-level policies.
12. When using DPoP/mTLS, **verify sender proof/binding** in addition to token validity without unauthorized Bearer fallbacks.
13. **Configure audience per RS/gateway route**; never use `client_id` as an RS audience.
14. **Separate AuthN/AuthZ in Spring Security**; never override exception handlers to collapse every failure into one status.
15. **Enable method/object-level authorization** for tenant/owner/admin to prevent BOLA/IDOR.
16. **Never mutate state on GET**; distinguish CSRF 403 from `insufficient_scope` 403.
17. **Handle CORS `OPTIONS` preflight** per browser contract without requiring tokens on Bearer-less preflights.
18. **Never turn all 403s into 401s** at gateways/BFFs/frontends, avoiding refresh loops.
19. **Design client handling:** 401 may refresh once per flow; 403 signals permission denial; 503 signals availability.
20. **Never expose tokens/PII** in `error_description`, bodies, URLs, logs, APM, or audits.
21. **Classify internal events** across missing, expired, wrong audience, scope, object ACL, CSRF, and AS outages.
22. **Test real statuses and challenge headers** with integration tests through proxies/gateways, not only service unit tests.
23. **Measure revocation visibility SLA** across offline JWTs and introspection caches/denylists; never promise instant revocation unless architected.
24. **Test valid-signature wrong-audience, valid-token missing-scope, and valid-token wrong-object** cases to prove all three decision layers.
25. **Enforce deny-by-default** for unknown routes, ambiguous token types, invalid metadata, and policy errors.

### Standards and References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `401`/`403`/`404`, `WWW-Authenticate`, and HTTP response semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer challenges, `invalid_request`, `invalid_token`, `insufficient_scope`.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS roles, token endpoint, and `invalid_grant`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active:true/false` and protecting introspection.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): token type, issuer/audience/claims validation at the RS.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token misuse/replay, AS/RS security, and OAuth hardening.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithms, cross-JWT confusion, and validation.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained proof/challenges.
- [RFC 8705 — OAuth mTLS](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): `application/problem+json` for standardized error bodies.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): issuer/audience JWT validation and Spring.
- [Spring Security — OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and resource servers.
- [Spring Security — Authorization HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): route authorities and authorization.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize` and object-level authorization.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): object/tenant access denial.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): protecting tokens and OAuth flows.

**Conclusion:** At an **OAuth 2.0 Resource Server**, **401** generally means **credentials are missing or invalid for this specific API** and requires a Bearer challenge; **403** generally means **the request is refused despite an authenticated token**, such as lacking a scope, role, or object-level permission. **404** can conceal forbidden resources, while **503** may apply when the RS cannot verify tokens due to an AS outage. A secure implementation goes beyond picking neat HTTP status codes: it must **verify token issuer, audience, purpose, signature/active state, and expiry**, enforce scopes and object policies, handle introspection/PoP per profile, limit information disclosure, and help clients respond differently to **401 and 403** without causing refresh loops or security bypasses.
