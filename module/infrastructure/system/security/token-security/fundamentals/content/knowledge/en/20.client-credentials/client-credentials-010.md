# Audience restriction

## Learning objectives

After this lesson, you will be able to:

- Explain **audience restriction** in OAuth 2.0: an access token should only be accepted by the **Resource Server (RS)** for which the Authorization Server (AS) intended it.
- Understand why audience is especially critical in the **client_credentials grant**, where tokens typically represent a **client/workload** rather than an End-User by default.
- Distinguish audience (`aud`), scope, issuer (`iss`), subject (`sub`), `client_id`, token type, and business permissions.
- Design the AS to constrain **(client, resource, scope)** based on client registration and policy; use **RFC 8707 resource indicators** when appropriate.
- Verify audience at the RS for both **JWT access tokens** and **opaque tokens via introspection**, rather than checking only signatures or the `active` field.
- Handle multi-API tokens, audience-keyed caching, service-to-service delegation, **token exchange**, and **confused deputy** risks.
- Combine audience restriction with TTLs, token storage, sender-constraining, revocation, and resource/tenant permission checks.
- Read HTTP, Java/Spring Security, and Mermaid examples and test wrong-audience failure scenarios yourself.

## 1. What is audience restriction?

**Audience** is the **intended recipient of a token**. In OAuth 2.0 systems, **audience restriction** is the principle that an access token is issued for **a specific Resource Server or authorized set of Resource Servers**, and any API outside that audience must reject the token.

Example:

~~~text
Authorization Server: https://identity.example.test
Client: reporting-worker
Resource Server: Orders API
Audience: https://orders.example.test/api
Scope: orders:read
~~~

Once the AS issues an access token for the Orders API:

- **Orders API** may accept the token if issuer, signature/status, audience, lifetime, scope, and policy are all valid.
- **Payments API** must reject that exact token because it was **not issued for Payments API**, even though both APIs trust the same AS.
- **Client** must never modify the token's `aud` claim to turn an Orders token into a Payments token.

~~~text
Token-Orders:
    aud = orders-api
    scope = orders:read

Token-Payments:
    aud = payments-api
    scope = payments:reconcile
~~~

**Audience answers "where can this token be used?", while scope answers "what actions is this token allowed to perform?".** An access token is safe only when both **recipient** limits and **action** permissions are properly enforced.

### Audience restriction is not token encryption

A JWT carrying an `aud` claim usually remains readable when formatted as a JWS. The AS's signature protects integrity yet **does not make the token uncopyable**. Audience restriction only works when the **RS verifies the audience issued by the AS**, instead of checking signatures alone.

## 2. Why is it especially critical in client_credentials?

OAuth 2.0's **Client Credentials Grant** lets a **confidential client** authenticate to the AS using its own credentials to request an access token under the client's granted permissions.

Example:

~~~text
Machine client:
    nightly-report-worker

Grant type:
    client_credentials

Client authentication:
    private_key_jwt / mTLS / client_secret_basic per registration

Target Resource:
    Orders API

Requested Scope:
    orders:read
~~~

Unlike Authorization Code with an interactive End-User, `client_credentials` **does not require an end user logging into a browser** on every token issuance. The AS determines permissions from **client registration, workload identity, and policy**.

The AS must answer:

1. Is the client registered and permitted to use **client_credentials**?
2. Was the credential or client assertion authenticated using the registered method?
3. Is the client allowed to receive a token for **Orders API**?
4. Is the client granted **orders:read**, or only a narrower scope?
5. Does the token have appropriate TTL, audience, token type, and sender binding?

**An authenticated client is not automatically permitted to request tokens for every API.** For instance, `reporting-worker` allowed to read Orders must not automatically be able to request an access token with `aud=Payments` and `scope=payments:refund`.

### The token subject is typically a workload

With `client_credentials`, the token typically represents a **service/client principal**, not an action delegated by an End-User in a browser session. Depending on the token profile, the `sub` claim may express the client's identity; never map a service principal automatically to an admin user role.

Audience restriction shrinks the **blast radius** of workload credentials and access tokens: a token for API A must never work at API B.

## 3. OAuth roles and trust boundaries

| Party | Audience-related responsibility | What must NOT be assumed |
| --- | --- | --- |
| **Client/workload** | Authenticates to AS, requests right resource/scope, uses token at granted RS. | Having a valid client secret permits calling every RS. |
| **Authorization Server** | Checks client/grant, applies resource allowlist, decides audience/scope, issues token. | Client-supplied resource URIs are always trustworthy. |
| **Resource Server** | Verifies token issued by trusted issuer **for this RS**, then checks scope/permissions. | Any validly signed JWT works across all APIs. |
| **Resource Owner** | In `client_credentials`, client permissions follow a machine-to-machine model. | Every access token belongs to an End-User with personal permissions. |

~~~mermaid
sequenceDiagram
    participant W as reporting-worker
    participant AS as Authorization Server
    participant O as Orders API
    participant P as Payments API

    W->>AS: HTTPS /token client_credentials resource=Orders
    AS->>AS: Authenticate client; check resource and scope
    AS-->>W: Access token aud=Orders
    W->>O: Bearer token aud=Orders
    O->>O: Check iss, signature/active, aud, exp, scope
    O-->>W: Permitted data
    W->>P: Try using same token aud=Orders
    P->>P: Audience mismatch
    P-->>W: 401 invalid_token
~~~

The critical trust boundary here is **Client → Resource Server**: the RS must not accept a token merely because the client obtained it from the AS. The RS must verify specifically **whether the token is meant for this RS**.

## 4. How audience differs from scope, issuer, client_id, and permissions

| Attribute | Meaning | Example | Decision |
| --- | --- | --- | --- |
| **iss** | Who issued the token? | `https://identity.example.test` | RS trusts only configured issuers. |
| **aud** | Who is the intended recipient? | `https://orders.example.test/api` | RS verifies the token is meant for itself. |
| **scope** | Granted OAuth action scope. | `orders:read` | RS checks endpoint permissions. |
| **client_id** | Which client received the token per profile. | `reporting-worker` | AS authenticates client; RS may enforce per-client policy. |
| **sub** | Token subject per profile. | `reporting-worker` | RS distinguishes services and users. |
| **exp/nbf/iat** | Token timestamps. | NumericDate | RS validates time and bounded clock skew. |
| **permission/role** | Actual business permissions. | Permitted to read orders in `tenant-blue` | RS/policy engine enforces per resource. |

Common confusions:

**Audience is not issuer.** A single issuer can mint tokens for many RSs. Two APIs trusting the same AS signature still need distinct `aud` values.

**Audience is not `client_id`.** The client is the application requesting the token; the audience is the API permitted to accept it.

**Audience is not scope.** Scopes like **read** or **orders:read** do not prove the token was issued for the Orders API; `aud` must still be checked.

**Audience is not tenant.** A token with `aud=orders-api` must still be rejected if the client lacks permission to read orders in the requested tenant.

**Audience does not necessarily equal the called request URL.** It is the **resource identifier agreed upon by the AS and RS**, which may be a URI or logical identifier per profile. Never read a user-supplied `Host` header to determine the expected audience.

## 5. Why checking signature/issuer/expiry alone is insufficient

Suppose both Orders API and Payments API trust the same Authorization Server.

~~~text
Token A:
    valid signature
    iss = identity.example.test
    exp = unexpired
    aud = orders-api
    scope = read
~~~

If Payments API only checks:

~~~text
verifySignature(token)
verifyIssuer(token)
verifyExpiration(token)
verifyScope(token, "read")
~~~

then a token validly issued **for Orders** can be misused at **Payments**, particularly when both APIs use similar scope names.

This is a form of **cross-resource token substitution**. When a token leaks from client logs or memory, an attacker can try presenting it across other APIs sharing the same issuer.

You must also check:

~~~text
verifyAudience(token, "payments-api")
~~~

If `aud=orders-api`, Payments API **must reject it**, regardless of the valid signature.

### Role of audience in limiting fallout

Audience restriction narrows **where a copied token can be used**. However, it **does not stop an attacker from using a stolen token at its valid audience**. Short TTLs, least-privilege scopes, sender-constraining, revocation, and business permissions remain essential.

## 6. AS must enforce authorization per (client, resource, scope) tuple

It is not enough for the AS to merely configure:

~~~text
client.allowedGrants = ["client_credentials"]
client.allowedScopes = ["orders:read", "payments:reconcile"]
~~~

and issue tokens for whatever audience the client asks for. A scope valid for **one resource** is not automatically valid for **another resource**.

A sounder policy:

| Client | Resource | Permitted scope | Example request | Outcome |
| --- | --- | --- | --- | --- |
| `reporting-worker` | Orders API | `orders:read` | Orders + `orders:read` | Allowed. |
| `reporting-worker` | Payments API | None | Payments + `payments:refund` | Denied. |
| `settlement-worker` | Payments API | `payments:reconcile` | Payments + `payments:reconcile` | Allowed. |
| `settlement-worker` | Orders API | None | Orders + `orders:write` | Denied. |
| `metrics-worker` | Metrics API | `metrics:read` | Metrics + `metrics:read` | Allowed per policy. |

Steps the AS must apply:

1. **Client registration:** client exists, is active, and is allowed `client_credentials`.
2. **Client authentication:** secret, `private_key_jwt`, or mTLS verified per registration.
3. **Resource resolution:** resource is a registered, trusted resource.
4. **Resource authorization:** client is permitted to obtain tokens for that resource.
5. **Scope authorization:** granted scopes are the intersection of the request, grant, and resource policy.
6. **Token issuance:** `aud`, `iss`, TTL, type, and binding chosen per profile.
7. **Audit:** record necessary metadata without logging plaintext credentials/tokens.

**Client authentication verifies who is requesting a token, whereas resource/scope policy determines what that client may request.** Never merge these two decisions.

## 7. RFC 8707 Resource Indicators

**RFC 8707 — Resource Indicators for OAuth 2.0** lets clients specify the target resource via the **resource** parameter.

In a `client_credentials` token request:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Authorization: Basic EXAMPLE_CLIENT_AUTH
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Forders.example.test%2Fapi
~~~

This is an illustrative request. In production, send over **HTTPS**, authenticate the client using its registered method, and keep secrets out of logs. Base64 in HTTP Basic **is not security encryption**.

Here the resource is the URI:

~~~text
https://orders.example.test/api
~~~

The AS must verify whether that URI exists in the resource registry and whether the client is authorized to obtain a token for it.

### The `resource` parameter is not automatically the `aud` claim

**`resource`** is a parameter sent by the client to the AS. **`aud`** is the audience claim inside the token or token metadata consumed by the RS.

One AS may map directly:

~~~text
resource request:
    https://orders.example.test/api

aud in access token:
    https://orders.example.test/api
~~~

Another AS may use a different contract:

~~~text
resource request:
    https://orders.example.test/api

aud in access token:
    orders-service-prod
~~~

What matters is that **the AS and RS share a consistent, trusted identifier contract**. Never assume every deployment copies the `resource` string verbatim into `aud`.

### Validating the resource URI

Per RFC 8707, the `resource` parameter uses an **absolute URI** without fragments. Syntactic validity alone is insufficient for issuance.

The AS must:

- Strictly parse URIs and enforce the profile.
- Reject resources outside the registry/allowlist.
- Check **client → resource → scope** policies.
- Handle mapping/canonicalization per formal rules.
- Never let a client-supplied `resource` trigger outbound server HTTP calls to arbitrary URLs.
- Never use prefix/substring checks that match lookalike domains.
- Define handling for multiple resource indicators if supported by the AS.

**A resource indicator is a request for a token, not permission to self-register a new Resource Server.**

### Client omits `resource`

If the client omits `resource`, the AS can apply a **safely configured default resource**. If no appropriate audience can be determined, reject or require explicit resource specification per contract — **never issue a token valid across all APIs**.

## 8. Complete HTTP flow: a worker requests an Orders API token

Assumptions:

~~~text
AS:
    https://identity.example.test

Confidential Client:
    nightly-report-worker

Target Resource:
    https://orders.example.test/api

Requested Scope:
    orders:read
~~~

### 8.1 Token request

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Authorization: Basic EXAMPLE_ENCODED_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&resource=https%3A%2F%2Forders.example.test%2Fapi&scope=orders%3Aread
~~~

The AS authenticates the client and checks grant registration, resource allowlist, and scopes.

### 8.2 Token response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "EXAMPLE_ORDERS_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

**`expires_in=600`** is an illustrative value only, not a default or mandatory TTL for `client_credentials`.

### 8.3 Client calls Orders API

~~~http
GET /api/orders?status=OPEN HTTP/1.1
Host: orders.example.test
Authorization: Bearer EXAMPLE_ORDERS_ACCESS_TOKEN
~~~

Orders API must verify the token, audience, and matching permissions before returning data.

### 8.4 Client tries calling Payments with the Orders token

~~~http
POST /api/refunds HTTP/1.1
Host: payments.example.test
Authorization: Bearer EXAMPLE_ORDERS_ACCESS_TOKEN
Content-Type: application/json

{"orderId":"order-123","reason":"EXAMPLE"}
~~~

Payments API **must reject** because the token is not intended for Payments.

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
~~~

When a **token has the right audience yet lacks scope**, return **403 Forbidden** with Bearer error **insufficient_scope** per RFC 6750. Never confuse wrong `aud` with insufficient scope.

## 9. Audience in JWT access tokens

In JWT, **aud** is a registered claim name identifying intended recipients. RFC 7519 allows `aud` to be **a string or an array of strings**. RFC 9068 further profiles **OAuth 2.0 JWT access tokens**.

Illustrative header example:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "example-key-1"
}
~~~

Illustrative payload:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "nightly-report-worker",
  "client_id": "nightly-report-worker",
  "aud": "https://orders.example.test/api",
  "scope": "orders:read",
  "iat": 1730000000,
  "nbf": 1730000000,
  "exp": 1730000600,
  "jti": "example-token-123"
}
~~~

This is **not a complete JWT**; it has no signature and timestamps are dummy data.

### Array audiences

A JWT can contain:

~~~json
{
  "aud": [
    "https://orders.example.test/api",
    "https://reports.example.test/api"
  ]
}
~~~

This syntax is valid, yet **does not mean the AS should issue multi-audience tokens by default**. Every added recipient widens where a copied token will be accepted.

### Mistakes when reading JWTs

The RS must never merely Base64URL-decode the payload and trust `aud`. It must **cryptographically verify the token** using trusted configured keys/issuer/algorithms; self-asserted JWT headers must never dictate JWKS sources.

Conversely, a validly signed JWT with the **wrong `aud`** is still invalid for that RS. Signature and audience are **two independent checks**.

### Token type matters

Under the RFC 9068 profile, JWT access tokens specify **typ=at+jwt** (and corresponding allowed variants). The RS must accept only the **access-token profile** configured for the API, never treating a validly signed OIDC ID token from the same issuer as a valid Bearer AT.

## 10. Opaque tokens and introspection

An opaque access token is a string the Resource Server does not self-decode like a JWT. The RS can call the AS's **introspection endpoint** per RFC 7662 or use an agreed verification mechanism.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: identity.example.test
Authorization: Basic EXAMPLE_RS_AUTH
Content-Type: application/x-www-form-urlencoded

token=EXAMPLE_OPAQUE_ACCESS_TOKEN
~~~

Illustrative response:

~~~json
{
  "active": true,
  "client_id": "nightly-report-worker",
  "token_type": "Bearer",
  "scope": "orders:read",
  "aud": "https://orders.example.test/api",
  "iss": "https://identity.example.test",
  "exp": 1730000600
}
~~~

**`active=true` does not mean every request is permitted**. The RS must still verify `aud`, token type, scope, subject/client, business permissions, and state per profile.

### What if introspection does not return `aud`?

If the RS requires audience restriction yet the response lacks trusted audience metadata, the RS **must not accept the token based solely on `active=true`**. AS and RS must agree on returning required metadata or an equivalent verification mechanism.

### Protecting the introspection endpoint

The AS should authenticate/authorize introspecting callers and restrict returned details. Never turn the endpoint into a public oracle for probing tokens or harvesting claims. TLS is foundational.

### Caching introspection

`active=true` responses can be cached briefly to reduce load, subject to **TTL and revocation policies**. An AS revoking a token while the RS holds a cached `active=true` introduces an acceptance window. The RS must always match `aud` against the **exact token's introspection result**.

## 11. Where does the Resource Server verify audience?

A token verification flow at the Orders API:

~~~mermaid
flowchart TD
    A["Receive Bearer access token"] --> B{"Valid credential transport?"}
    B -->|No| X["401 Unauthorized"]
    B -->|Yes| C["Verify JWT or trusted introspection"]
    C --> D{"Issuer, type, signature/active, expiry valid?"}
    D -->|No| X
    D -->|Yes| E{"aud matches Orders API?"}
    E -->|No| X
    E -->|Yes| F{"Sufficient scope?"}
    F -->|No| Y["403 Forbidden"]
    F -->|Yes| G{"Sufficient tenant/resource permission?"}
    G -->|No| Y
    G -->|Yes| H["Execute business logic"]
~~~

Ordering inside frameworks may vary, yet every mandatory check must finish **before executing the protected action**.

### Exact identifier matching

Example RS configuration:

~~~text
EXPECTED_AUDIENCE = "https://orders.example.test/api"
~~~

Proper check:

~~~text
if EXPECTED_AUDIENCE not in verifiedToken.audiences:
    DENY
~~~

Unsafe checks:

~~~text
token.aud contains "orders"         // substring, easily confused
token.aud startsWith "https://orders"
token.aud endsWith ".example.test"
token.scope includes "orders:read"   // scope does not replace aud
token.iss == trustedIssuer          // issuer does not replace aud
request.Host == token.aud           // client Host does not establish trust config
~~~

**Expected audience must come from trusted server configuration**, independent of `Host` or `X-Forwarded-Host` controllable from the Internet.

### Missing, wrong, or multi-element `aud`

- **Missing `aud`** when required by token profile: reject.
- **Wrong `aud`:** reject even with a valid signature.
- **Multi-element `aud`:** if profile/policy allows, the RS may check membership; if the system mandates single-audience tokens, the RS must reject multi-`aud` tokens.
- **Inconsistent identifiers:** standardize a canonical form; never implicitly accept prefixes, trailing slashes, or lookalike domains.
- **Untrusted data:** never treat an unverified JWT payload as authorization input.

### TLS does not automatically solve `aud`

TLS protects the client–RS connection; it does not prove the AS issued the access token for that RS. A client can transmit a wrong-audience token over a completely valid TLS session. The RS must still verify `aud`.

## 12. Java/Spring Security: checking `aud` in a JWT Resource Server

This snippet illustrates adding an **audience validator** for the Orders API using Spring Security components. It enforces **one exact audience** and uses a configured JWKS URI from a trusted issuer.

~~~java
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
public class OrdersAudienceValidation {

    private static final String ISSUER =
            "https://identity.example.test";

    private static final String JWKS_URI =
            "https://identity.example.test/.well-known/jwks.json";

    private static final String EXPECTED_AUDIENCE =
            "https://orders.example.test/api";

    @Bean
    JwtDecoder jwtDecoder() {
        // Never obtain JWKS URI from claims inside the JWT itself.
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withJwkSetUri(JWKS_URI)
                .build();

        OAuth2TokenValidator<Jwt> base =
                JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            List<String> aud = jwt.getAudience();

            // Example policy: require strictly a single audience.
            boolean allowed = aud != null
                    && aud.size() == 1
                    && EXPECTED_AUDIENCE.equals(aud.get(0));

            if (allowed) {
                return OAuth2TokenValidatorResult.success();
            }

            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Audience is not Orders API",
                    null
                )
            );
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                base, audienceValidator
            )
        );
        return decoder;
    }
}
~~~

### What this illustrative code does NOT yet do

- **`SecurityFilterChain`:** you must still configure protected routes, integrate JWT Resource Server, check scopes/authorities, and enforce business authorization.
- **Token type/profile:** ensure only profile-compliant JWT access tokens (e.g., RFC 9068) are accepted, rejecting validly signed ID tokens.
- **Signing algorithms and keys:** accept only allowlisted algorithms and manage trusted JWKS/key rotation.
- **Multi-audience:** the example deliberately requires `aud` to have **one value**. If the AS permits multi-audience tokens, replace with an explicitly reviewed policy; never relax casually.
- **Client principal:** `client_credentials` tokens must not be interpreted as End-User tokens by default.
- **Tenant permission:** matching `aud` is only step one; record/tenant permissions remain required.
- **Revocation and logs:** account for token state/TTL and never log JWTs, client secrets, or private keys.

**Run audience validation against cryptographically verified tokens or trusted introspection**, never against arbitrary JSON decoding.

## 13. Authorization Server pseudocode

The AS must decide resource and audience **before issuing the token**.

~~~text
function issueTokenForClientCredentials(request):
    requireHttps()
    requirePostAndValidFormEncoding(request)
    require request.grant_type == "client_credentials"

    client = authenticateConfidentialClient(
        request,
        registeredAuthMethod
    )

    if client not authenticated:
        return invalid_client

    if not client.grantAllowlist.contains("client_credentials"):
        return unauthorized_client

    resource = parseResourceIndicator(request.resource)

    if resource absent:
        resource = safeConfiguredDefaultResource(client)

    if resource absent:
        return resourcePolicyError

    target = resourceRegistry.resolve(resource)
    if target absent or not client.allowedResources.contains(target.id):
        return resourcePolicyError

    requestedScopes = parseScopes(request.scope)
    grantedScopes = authorizeScopesForResource(
        client,
        target,
        requestedScopes
    )

    if grantedScopes invalid under grant policy:
        return invalid_scope

    token = issueAccessToken(
        issuer = trustedConfiguredIssuer,
        subject = trustedClientPrincipal(client),
        clientId = client.id,
        audience = target.expectedAudience,
        scopes = grantedScopes,
        expiry = policyLifetime(client, target),
        senderBinding = configuredBinding(client, target)
    )

    return noStoreTokenResponse(token)
~~~

This is **security-responsibility pseudocode**, not a production AS implementation. Specific OAuth error codes for resource indicators depend on the profile/standard and implementation; never expose sensitive resource registry details.

### Why not copy `request.resource` directly into `aud`?

Unsafe approach:

~~~text
aud = request.resource
signJwt(aud, allRequestedScopes)
~~~

This hands audience and scope selection to the client. The AS must look up the **resource registry/allowlist**, check client authorization, and issue tokens solely per governed policy.

### Default audience

When a request omits `resource`, the AS can use a per-client configured safe default resource. However, **never default to `aud=all-apis`**. When a safe recipient cannot be determined, rejecting is better than issuing an ambiguous credential.

## 14. One multi-audience token or multiple separate tokens?

**Single-audience tokens** are the clear choice for systems with multiple independent RSs:

~~~text
Orders Token:
    aud = orders-api
    scope = orders:read

Payments Token:
    aud = payments-api
    scope = payments:reconcile
~~~

Advantages:

- Shrinks where a copied token can be used.
- Binds scopes cleanly to the right resource.
- Simplifies caching and testing against misrouted tokens.
- Allows per-API TTL/risk policies.
- Reduces token-forwarding and confused-deputy risks.

**Multi-audience tokens** can be valid under certain token profiles, yet require explicit policy. They increase the number of RSs accepting the same credential and complicate permissions and revocation.

| Design | Benefit | Risk/trade-off |
| --- | --- | --- |
| **One token per RS** | Clear least privilege, simple caching and auditing. | Client manages multiple tokens. |
| **One multi-audience token** | Fewer token requests in some architectures. | Widens abuse surface; scope/policy confusion more likely. |
| **One logical RS at gateway** | Multiple routes can share an audience per contract. | Must explicitly define gateway/backend trust boundaries. |
| **Token exchange/downscoping** | Swaps tokens downstream per policy. | Requires AS support and strict delegation checks. |

**Never use `aud=*` or `aud=all-apis` to avoid resource governance**. If a specific profile permits multiple recipients, AS/RS must validate each recipient per contract rather than interpreting wildcards arbitrarily.

## 15. Downstream services and token-forwarding risks

A microservice call chain:

~~~text
reporting-worker
     |
     | Token aud=orders-api
     v
Orders Service
     |
     | Needs to call Payments Service
     v
Payments Service
~~~

**Orders Service must not forward the `aud=orders-api` token verbatim to Payments Service.** Payments must reject the mismatched-audience token.

### Option 1: Service acquires its own token via `client_credentials`

Orders Service can act as its own confidential client:

~~~text
Orders Service -> AS:
    grant_type = client_credentials
    client_id = orders-service
    resource = payments-api
    scope = payments:status.read

AS -> Orders Service:
    AT aud=payments-api, scope=payments:status.read

Orders Service -> Payments:
    Bearer AT intended for Payments
~~~

This carries **the service's own permissions**, not automatically the original user/caller's authorization. Orders Service must verify the incoming request's policy before exercising its own privileged credentials.

### Option 2: OAuth Token Exchange

If the architecture needs downstream calls **on behalf of the original principal or client**, use **RFC 8693 OAuth 2.0 Token Exchange** when supported by the AS.

~~~text
Incoming token:
    aud = orders-api
    scope = orders:read

AS checks token, actor, subject, and delegation policy.

Outgoing token:
    aud = payments-api
    scope = payments:status.read
    actor/subject context per profile
~~~

Token exchange **does not permit privilege escalation**. The AS must restrict scope/audience based on client, actor, and grant. Payments API must still validate the output token and its own permissions.

### Confused deputy

A service holding strong payment permissions can be tricked by a low-privilege caller into issuing refunds if the backend merely trusts "the request came through the gateway" without verifying caller/context.

**Audience bounds where a token is accepted**, yet does not replace business authorization, delegation policies, or per-hop principal verification.

## 16. Token caches must partition by audience

`client_credentials` clients commonly cache tokens to reduce AS calls. A cache key using only `client_id` causes collisions:

~~~text
cache key = reporting-worker

1. Acquire token aud=orders-api -> cache.
2. Need to call payments-api -> fetch same cached token.
3. Send Orders token to Payments -> must be rejected.
~~~

Severe vulnerabilities occur when Payments API also **lacks audience validation** and mistakenly accepts the token.

### Elements to consider in cache keys

~~~text
issuer
client registration / credential identity
resource or expected audience
scope set
token profile
sender-binding key/certificate if applicable
tenant/environment context if required by policy
~~~

Not every cache needs every field, yet **never share tokens across two distinct targets or permission sets**.

### TTL and safety margin

- Never use an access token past **exp**.
- Include a pre-`exp` margin so tokens don't expire in flight.
- Never confuse NumericDate seconds with milliseconds.
- Never treat cached tokens as valid forever if the AS revokes permissions.
- Avoid logging tokens in cache debuggers, metrics, and distributed traces.

### Concurrent requests

Use **per-cache-key single-flight** so concurrent requests for the same audience await one token acquisition. Never use a single global lock that hands Resource A's token to Resource B.

Per RFC 6749, the AS **SHOULD NOT** issue refresh tokens in `client_credentials`. Workers typically obtain fresh access tokens via the client's own credentials instead of relying on long-lived personal RTs.

## 17. Audience and scope must be checked together

Orders API:

~~~text
GET /orders              requires scope orders:read
POST /orders             requires scope orders:write
POST /orders/123/approve requires orders:approve and business permission
~~~

A token with **aud=orders-api** cannot automatically POST or approve if scopes are lacking.

Conversely, a token with **aud=payments-api** carrying scope **orders:read** still cannot GET Orders.

Logical policy:

~~~text
ALLOW_REQUEST =
    valid_access_token
    AND trusted_issuer
    AND expected_audience_present
    AND token_not_expired_or_revoked_per_policy
    AND required_scope_present
    AND client_or_principal_has_permission
    AND resource_state_allows_action
~~~

### Overlapping scope names

Two APIs can both use a scope named **`read`**. If an RS checks only `scope=read`, tokens from the other API can be confused.

Audience is an independent protection layer; **never try to replace it simply by using extra-long scope names**.

## 18. Audience is not tenant authorization

Suppose a client is only permitted to read `tenant-blue` data:

~~~text
client_id = reporting-worker
aud = orders-api
scope = orders:read
allowed tenant = tenant-blue
~~~

It attempts calling:

~~~http
GET /api/tenants/tenant-green/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer EXAMPLE_ORDERS_AT
~~~

A valid token audience **does not mean the worker can read `tenant-green`**.

The RS must verify the resource's tenant from a trusted source alongside the client/service principal and active permissions:

~~~text
ALLOW =
    token.valid
    AND token.aud == orders-api
    AND token.scope includes orders:read
    AND principal.active
    AND policy.allows(principal, actualResourceTenant, "orders:read")
~~~

**`actualResourceTenant`** must not come solely from an arbitrary client-sent `X-Tenant-Id` or path parameter. Resolving the real tenant from stored resource relationships prevents **BOLA/IDOR**.

## 19. Revocation and post-issuance permission changes

Audience restriction bounds **recipients**, without automatically revoking tokens or updating permissions.

### Offline-verified JWT access tokens

If a JWT is unexpired and the RS checks JWTs strictly offline, disabling the client on the AS may not make the RS reject that token immediately. Choose appropriate controls:

- Short AT TTLs.
- Denylists/session versions or revocation checks when required by business risk.
- Introspection or live permission lookups.
- Caches with TTLs/invalidations meeting SLAs.
- Incident playbooks when client secrets/private keys leak.

### Opaque tokens and introspection

The AS can return **active=false** if a token is revoked. However, caching `active=true` on the RS delays revocation enforcement. Audience must still be validated in trusted introspection responses, never skipped when caching.

### Key rotation does not change `aud`

Rotating signing keys/JWKS is cryptographic lifecycle management; it does not turn an Orders token into a Payments token. If a signing key is compromised, broader incident response beyond normal rotation may be needed, while preserving all audience checks.

## 20. Sender-constraining and audience restriction

Two mechanisms answer two distinct questions:

| Mechanism | What does it restrict? | What does it NOT solve? |
| --- | --- | --- |
| **audience restriction** | Which RS may accept the token. | Copied token replayed at the right RS. |
| **scope/permission** | Which actions and resources are allowed. | Token stolen and replayed. |
| **DPoP** | Proof-of-possession per RFC 9449. | Wrong permissions or compromised client runtime. |
| **mTLS-bound access token** | Binds token to client certificate per RFC 8705. | Wrong `aud`/permissions or weak key management. |
| **TLS** | Protects data in transit. | Tokens leaked in logs/storage. |

A token might carry:

~~~text
aud = payments-api
scope = payments:reconcile
cnf = sender binding per profile
exp = short lifetime
~~~

Payments API must check both **aud** and the **sender proof** if required by profile. Never disable `aud` validation simply because mTLS/DPoP is enabled.

**Bearer tokens can be replayed at their valid audience** if stolen while unexpired. Short TTLs, secure storage, sender binding, revocation, and resource authorization remain mandatory.

## 21. Gateways, service meshes, and audience

Many systems deploy an API Gateway:

~~~mermaid
flowchart LR
    C["Machine Client"] -->|"AT aud=orders-api"| G["API Gateway"]
    G -->|"Trusted context/hop"| O["Orders Service"]
    G -->|"Other route"| P["Payments Service"]
    G -.->|"Trusted JWKS / introspection"| AS["Authorization Server"]
    O --> DB[("Orders DB")]
~~~

Two patterns:

**A. Each RS verifies tokens independently.** The gateway handles routing and rate limits; Orders/Payments check issuer, `aud`, type, scope, and permissions on their own.

**B. The gateway verifies tokens and forwards verified context.** Backends can rely on that context only if **the gateway cannot be bypassed**, internal traffic is authenticated/protected, and external clients cannot spoof internal headers.

Examples of headers untrustworthy from the Internet:

~~~http
X-Audience: orders-api
X-Authenticated-Client: trusted-worker
X-Authorized-Scope: orders:read
~~~

The gateway must **strip/overwrite** trusted headers from external callers, and backends need an explicit trust contract. **mTLS on the gateway→service hop does not replace audience validation at ingress**.

### Is the gateway the RS, or are the backends the RSs?

Depending on architecture, the gateway may act as **one logical RS** or each backend may be an **RS with its own audience**. Never infer audience universally from the gateway hostname. Explicitly define resource identifiers and verification responsibilities at every boundary, never dropping `aud` when routes change.

## 22. Common misconfigurations

| Mistake | Consequence | Fix |
| --- | --- | --- |
| AS issues access tokens **lacking `aud`** when required by profile. | RS cannot verify intended recipient. | Select audience from resource policy before signing. |
| AS copies arbitrary **`resource`** directly into `aud`. | Client mints tokens for unauthorized APIs. | Resource registry/allowlist and client-resource-scope checks. |
| RS checks only **signature + issuer + `exp`**. | Tokens meant for other APIs accepted. | Mandatory audience validation. |
| RS checks `aud` via **prefix/substring**. | Confuses lookalike resource names. | Exact identifier from server config. |
| RS takes expected `aud` from **`Host` header**. | Client can influence policy. | Expected audience from trusted server config. |
| RS accepts **ID tokens** as ATs. | Token substitution. | Validate token type/profile and audience. |
| RS accepts **RTs** at business APIs. | Wrong purpose, exposes long-lived credentials. | Accept only compliant access tokens. |
| Client caches tokens **by `client_id` only**. | Sends wrong token across APIs. | Partition cache by resource/audience/scope. |
| Worker relies on **`scope=read`** instead of `aud` check. | Cross-API scope confusion. | Verify `aud` and scope independently. |
| AS issues **`aud=all-apis`**. | Expands abuse surface. | Prefer per-resource tokens. |
| Microservice **forwards wrong-`aud` token**. | Downstream receives wrong credential. | Dedicated tokens or policy-governed token exchange. |
| AS treats authenticated client as **system-wide admin**. | Client auth mistaken for authorization. | Explicit grant/resource/scope policies. |
| Introspection returns **`active=true`**, RS skips `aud`. | Opaque tokens misused across APIs. | Validate `aud` in trusted metadata. |
| Introspection cached too long. | Slow revocation propagation. | Appropriate TTL/SLA. |
| RS `aud` matches yet **skips tenant check**. | BOLA/IDOR. | Enforce current business data policies. |
| `aud`-checking middleware **fails open** on error. | Permits unverified requests. | Fail closed. |

## 23. Incident scenario: Orders token accepted at Payments

An organization discovers `reporting-worker`, authorized only to read Orders, can call Payments endpoints.

Configuration:

~~~text
Token:
    iss = identity.example.test
    aud = orders-api
    scope = read
    signature valid

Payments API:
    verify signature
    verify expiration
    verify scope == read
    // Missing audience check
~~~

**Root cause:** Payments API omitted audience restriction. The AS issued a policy-compliant token, yet the RS accepted a token meant for a different recipient.

Remediation steps:

1. Add **expected `aud=payments-api`** validation on verified tokens.
2. Audit other RSs/gateways/middlewares for missing `aud` checks.
3. Verify token type, issuer, key/algorithm allowlists, and scope policies.
4. Review the AS's client/resource/scope issuance matrix.
5. Investigate whether tokens or client credentials leaked or were abused; revoke/rotate per scope.
6. Fix cache keys so mismatched-audience tokens are never returned.
7. Add a regression test proving Orders tokens → Payments are rejected.
8. Audit **audience mismatch** events with safe metadata, without logging raw ATs.

**Lesson:** AS issuing accurate tokens is not enough if an RS fails to reject tokens meant for someone else.

## 24. Negative tests

| Test | Scenario | Expectation |
| --- | --- | --- |
| **Valid client/resource/scope** | `reporting-worker` requests Orders + `orders:read`. | AS issues token per policy. |
| **Resource outside allowlist** | `reporting-worker` requests Payments. | AS rejects. |
| **Scope outside permissions** | `reporting-worker` requests `orders:approve`. | Does not grant excess scope. |
| **Malformed resource URI** | Non-absolute URI or contains fragment per RFC 8707. | AS rejects per profile. |
| **Lookalike host** | `orders.example.test.attacker.test`. | Not treated as Orders API. |
| **Missing resource** | No safe default resource configured. | AS does not arbitrarily issue multi-API token. |
| **Multiple resources** | Requests Orders + Payments against policy. | Rejected or handled strictly per contract. |
| **Invalid client auth** | Wrong private key/secret/cert. | No token issued. |
| **Disallowed grant** | Client lacks `client_credentials` registration. | Rejects `unauthorized_client`. |
| **JWT valid `aud`** | Valid Orders AT sent to Orders. | Proceeds to scope/permission checks. |
| **JWT wrong `aud`** | Orders AT sent to Payments. | **401 `invalid_token`** per Bearer profile. |
| **JWT missing `aud`** | Token profile mandates `aud`. | Rejected. |
| **Prefix `aud`** | `aud=orders-api-backup` at Orders. | Rejected. |
| **Non-canonical `aud`** | URI differs from registered identifier. | Rejected without trusted mapping. |
| **`aud` array with single-`aud` policy** | Token lists Orders and Payments. | RS rejects per policy. |
| **Allowed multi-`aud`** | Exact RS in `aud` plus valid scope. | Proceeds to remaining authz checks. |
| **Wrong issuer** | Token has right `aud` yet unknown issuer. | Rejected. |
| **Invalid signature** | Client alters `aud` in JWT payload. | Signature rejected. |
| **Expired token** | Past `exp`, even with right `aud`. | Rejected. |
| **ID token instead of AT** | ID token sent as Bearer AT. | Rejected on token type/audience. |
| **Opaque `active=true`, wrong `aud`** | Introspection returns Payments for Orders call. | Orders rejects. |
| **Opaque missing `aud`** | Profile requires it yet audience metadata missing. | Not accepted. |
| **Introspection failure** | AS unavailable or caller unauthorized. | Fail-safe; never defaults to active. |
| **Cache mixing resources** | Worker calls Orders then Payments. | Cache does not hand Orders token to Payments. |
| **Forwarding wrong `aud`** | Orders forwards Orders token to Payments. | Payments rejects. |
| **Service-user confusion** | `client_credentials` token calls End-User-only endpoint. | Rejected per principal type/policy. |
| **Cross-tenant** | AT `aud`/scope valid, resource belongs to another tenant. | RS rejects per resource policy. |
| **Invalid sender proof** | DPoP/mTLS-bound token lacks matching proof. | Rejected per profile. |
| **Client grant revoked** | AS stops allowing client to call Payments. | No new token issued; RS follows revocation SLA. |
| **Spoofed header** | Client sends `X-Audience=orders-api`. | Does not alter token verification result. |

### Cross-test across two Resource Servers

~~~text
TokenOrders:
    aud = orders-api
    scope = orders:read

TokenPayments:
    aud = payments-api
    scope = payments:reconcile

A. TokenOrders -> Orders API      => may proceed to authz
B. TokenOrders -> Payments API    => DENY
C. TokenPayments -> Payments API  => may proceed to authz
D. TokenPayments -> Orders API    => DENY
~~~

Cases marked **may proceed to authz** do not automatically return HTTP 200. The RS still verifies scope/permissions and real data access.

## 25. Pre-production review checklist

1. **Resource identifiers:** Does every RS have a canonical audience identifier agreed upon by AS and RS?
2. **Client registration:** Grant allowlists, client auth methods, resource allowlists, and per-resource scopes configured?
3. **Client authentication:** Does the AS actually authenticate confidential clients via registered methods?
4. **Resource indicators:** If using RFC 8707, does the AS parse resources, reject non-absolute/fragment URIs, and map per profile?
5. **Default audience:** When omitting `resource`, does the AS enforce a safe specific default or reject?
6. **Issuance policy:** Enforces **client + resource + scope**, never letting clients pick arbitrary `aud`?
7. **Token format:** Chosen JWT or opaque per state/revocation requirements?
8. **JWT validation:** Checks issuer, signature, trusted keys/algorithms, `exp`, type, and audience?
9. **Opaque validation:** Protected introspection, RS checks `active` and exact audience?
10. **Type isolation:** ID tokens and refresh tokens blocked from substituting for access tokens?
11. **Exact `aud`:** RS avoids prefixes, substrings, scopes, or `Host` headers as expected audience?
12. **Single/multi `aud`:** Explicit policy for audience arrays, never implicitly trusting multi-API tokens?
13. **Scope:** Does the RS check exact endpoint scopes after audience checks?
14. **Service identity:** Are `client_credentials` tokens prevented from impersonating End-User sessions?
15. **Tenant/resource permissions:** Does the RS authorize actual records beyond `aud`/scope?
16. **Downstream:** Do services avoid forwarding wrong-audience tokens, using dedicated tokens or policy-compliant exchanges instead?
17. **Cache:** Does the token cache distinguish issuer/client/resource/scope and honor expiration?
18. **TTL/revocation:** Bounded token lifetimes, client revocation SLAs, and cache invalidation plans in place?
19. **Sender binding:** DPoP/mTLS verified properly when used without replacing audience validation?
20. **TLS:** Client–AS/RS and RS–introspection over HTTPS with certificate/hostname verification?
21. **Gateway:** Cannot bypass audience checks via routes/headers; internal hops have explicit trust contracts?
22. **Observability:** Audits `aud` mismatches and policy decisions without logging raw tokens/secrets?
23. **Negative tests:** Tested Orders/Payments cross-calls, wrong `aud`, missing `aud`, wrong scope, multi-`aud`, cache collisions, and cross-tenant?

## Conclusion

**Audience restriction ensures an access token can only be used at the Resource Server for which the Authorization Server issued it.** In **`client_credentials`**, authenticating a workload does not entitle it to call every API: the AS must constrain **resources and scopes per client registration/policy**, and each RS must validate audience **independently of signatures, issuers, and scopes**.

**RFC 8707 resource indicators** allow clients to specify target resources, yet remain **requests subject to AS approval**, not self-granted recipient choices. Tokens for the Orders API must be rejected by the Payments API. When calling downstream services, acquire tokens with the right audience or use valid token exchange rather than turning off audience checks.

Audience restriction is a vital defense layer, yet does not replace TLS, token lifetimes, credential protection, sender-constraining, revocation, or tenant/resource authorization. In any design review, the key question is: **"Which API did the AS issue this token for, and does every other API genuinely reject tokens meant elsewhere?"**

### References

- [RFC 6749 — OAuth 2.0 Authorization Framework, Section 4.4: Client Credentials](https://www.rfc-editor.org/rfc/rfc6749#section-4.4)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JSON Web Token Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
