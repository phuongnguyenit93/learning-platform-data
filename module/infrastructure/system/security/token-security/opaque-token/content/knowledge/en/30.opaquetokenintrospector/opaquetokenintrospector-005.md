# Parsing Introspection Responses

## 1. From Opaque Tokens to Authentication Decisions

In OAuth 2.0, an **opaque access token** is a value whose internal structure the client does not need to know; the Resource Server (RS) usually cannot extract the token's permissions and status on its own by decoding the string. When receiving a **Bearer** token, the RS sends a request to the **Authorization Server (AS)** according to **RFC 7662 — OAuth 2.0 Token Introspection**. The AS returns JSON indicating whether the token is active and, if appropriate, the metadata allowed to be provided to the RS.

With **Spring Security**, `OpaqueTokenIntrospector` is the interface at the boundary that turns an **incoming opaque token** into a **verified `OAuth2AuthenticatedPrincipal`**. This lesson focuses on how to **read, interpret, validate, and use an introspection response**, not just how to configure the URL.

Example response from the AS:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read orders.write",
  "exp": 1893456000,
  "iat": 1893455100,
  "token_type": "Bearer"
}
~~~

Reading a response properly must answer **two separate groups of questions**:

1. **Authentication/token validity:** Has the AS authenticated the RS caller's permission? Is the response valid? Is `active` strictly Boolean `true`? Does the token have the right issuer/audience, is it unexpired, unrevoked, and compliant with the system's binding policy?
2. **Authorization:** Which scopes, subject, and original client does the token have? Does the current request have sufficient API permissions and permissions on the right record/resource/tenant?

**Do not conflate them:** `HTTP 200` only proves that the AS processed the introspection request successfully at the protocol layer; `active:true` indicates that the AS evaluates the token as active in its context; **neither automatically guarantees that every endpoint of every RS is allowed to use the token** if the AS–RS does not yet have an appropriate issuer/audience/authorization contract.

This lesson belongs to the **OpaqueTokenIntrospector** chapter in the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The topic connects opaque tokens with JWTs, introspection, scope, audience, expiration, revocation, caching, and fault tolerance according to the module's description.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish **HTTP status**, the `active` state, and metadata content in RFC 7662.
2. Correctly read the `scope`, `aud`, `iss`, `exp`, `iat`, `nbf`, `sub`, `client_id`, and `token_type` fields.
3. Explain how Spring Security uses `OpaqueTokenIntrospector` to create `OAuth2AuthenticatedPrincipal` and `BearerTokenAuthentication`.
4. Create an introspector wrapper to **validate issuer, audience, token expiration, and metadata contracts** without granting default permissions.
5. Classify inactive tokens, caller-auth failures, JSON errors, AS timeouts, and policy denies.
6. Design safe testing, logging, cache/revocation, and error handling for multi-RS systems.

## 2. Spring Security Architecture: Which Layers Does the Response Pass Through?

Spring Security Resource Server on the **Servlet stack** typically follows this flow:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant Z as Authorization Manager / Business ACL
    C->>F: HTTP Authorization: Bearer T1
    F->>P: BearerTokenAuthenticationToken(T1)
    P->>I: introspect(T1)
    I->>AS: HTTPS POST introspection + RS credentials
    AS-->>I: JSON active, scope, aud, exp, ...
    I-->>P: OAuth2AuthenticatedPrincipal hoặc exception
    P-->>F: BearerTokenAuthentication đã xác minh
    F->>Z: SecurityContext có Authentication
    Z-->>C: Allow hoặc deny dựa trên scope/ACL
~~~

Meaning of each layer:

| Component | Function | Not Responsible For by Default |
| --- | --- | --- |
| `BearerTokenAuthenticationFilter` | Receives the Bearer credential from the request, initiates the authentication flow | Does not know on its own whether the opaque token is still valid |
| `OpaqueTokenAuthenticationProvider` | Uses the introspector to authenticate, creates Authentication | Does not know order ACLs on its own |
| **`OpaqueTokenIntrospector`** | Introspects and verifies the token, returns a trusted principal or an error | Does not grant all business permissions on its own |
| `OAuth2AuthenticatedPrincipal` | Holds the name, attributes, and authorities related to the token | Not guaranteed to preserve raw JSON types |
| `BearerTokenAuthentication` | The Authentication placed by Spring into the SecurityContext | Does not allow every endpoint just because it is authenticated |
| Authorization rules/service layer | Checks scope, route, tenant, ownership, business conditions | Must not bypass authentication |

In current Spring Security Servlet documentation, a successful opaque Bearer authentication creates a `BearerTokenAuthentication` whose principal is an `OAuth2AuthenticatedPrincipal`; depending on the version, the framework may add an authority representing the Bearer factor alongside scope authorities. **Do not assume all authorities consist only of `SCOPE_*` when writing code that checks the exact count.**

### 2.1. Interface Contract

At the Java level:

~~~java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

The snippet above illustrates the **core signature of the interface**, not a redefinition of the class in a project. Import the real interface from Spring Security.

A very important convention: **returning `OAuth2AuthenticatedPrincipal` signifies that the token has been verified**. An inactive token or a response that fails policy **must not return an "empty" principal for Spring to guess**; the implementation must throw an appropriate authentication exception.

### 2.2. Distinguishing Between the OAuth Client and the RS Caller

~~~text
OAuth client gốc của T1: shop-web
Chủ thể của T1: user-42
Audience của T1: Orders API
RS caller khi introspect T1: orders-api-introspector
~~~

If the response has `"client_id": "shop-web"`, this is usually metadata of the **OAuth client that was issued the token**, **not** the ID/secret that the Orders RS uses to authenticate when querying the AS. A common bug is comparing `response.client_id == rs.introspection_client_id` and rejecting valid tokens.

## 3. HTTP Request and Three Results to Separate

The introspection endpoint receives the client's token in the form body; the RS authenticates itself to the AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <encoded-orders-rs-id-and-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
~~~

**Two different credentials**:

- `Authorization: Basic ...`: the RS proves its **permission to call introspection**.
- `token=<opaque-access-token>`: the credential presented by the OAuth client to the RS and currently being verified.

Basic only uses Base64 encoding for credentials, **not encryption**. The flow must use TLS, verify certificates/hostnames, and not log raw headers/bodies.

### 3.1. Response A — Valid Caller, Active Token

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893456000
}
~~~

The AS states that the token is active **according to its semantics/contract**. The RS must still enforce scope, audience, time, and ACL according to context; if a required field in the contract is missing, **do not auto-fill default permissions**.

### 3.2. Response B — Valid Caller, Inactive Token

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

The token may be unknown, expired, revoked, in the wrong context, or a token that the RS caller is not allowed to know about. **The exact cause cannot be reliably distinguished from `active:false` alone**.

RFC 7662 specifies that a properly authenticated/authorized query for an inactive token **is not an HTTP error**; the AS returns `active:false`. The AS **SHOULD NOT** disclose additional information about an inactive token to reduce leakage of internal state. **Do not create a principal**.

### 3.3. Response C — Invalid Introspection Request or AS Error

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error": "invalid_client"}
~~~

This example shows that **the RS's credential for calling the AS is invalid**, not proof that the user's token was revoked. Depending on the AS/auth method, caller authorization may encounter 401/403; network/TLS/timeout/429/5xx indicates a **verification service error**.

**Do not lump all three cases into the same "token invalid" conclusion in audit/metrics**. To the API client, the RS must still **fail closed**, but it should distinguish verification/infrastructure errors (which may return 503 per contract) from invalid tokens (usually 401 Bearer).

### 3.4. Initial Decision Table

| AS result | Can a principal be created? | Meaning |
| --- | --- | --- |
| HTTP 200, Boolean `active:true`, contract/policy satisfied | **Yes**, after full validation | Token is verified for this RS |
| HTTP 200, Boolean `active:false` | **No** | Token is inactive/not allowed to be known |
| HTTP 200, missing `active` | **No** | Response does not conform to schema |
| HTTP 200, `active:null` | **No** | No evidence of active state |
| HTTP 200, `active:"true"` | **No under strict contract** | Wrong Boolean type per RFC; do not coerce types in business validator |
| HTTP 200, `active:1` | **No** | Not a Boolean |
| HTTP 401/403 from introspection | **No** | RS caller authentication/authorization failure |
| HTTP 429/5xx/timeout/TLS error | **No**, unless a cache is still valid per policy | Cannot obtain fresh verification result |
| HTTP 200, corrupted JSON | **No** | Cannot read trustworthy metadata |

A Spring implementation may apply some type conversions for AS compatibility; **do not interpret that as a license for the AS to return `"true"` instead of a Boolean**. You should check the behavior of the actual version and have **strict contract tests** if the system requires RFC-conformant inputs.

## 4. Fields in RFC 7662: What to Read and Where to Use Them?

In a successful introspection response, **`active` is the required field**; the following fields are optional per the RFC, though an AS–RS contract may require them for safe verification.

| Field | Standard Expected Form | Meaning | How the RS Should Handle It |
| --- | --- | --- | --- |
| **`active`** | JSON Boolean | AS evaluates the token as active | Authenticate only if strictly `true` and other conditions pass |
| `scope` | Space-delimited string of scopes | Permissions granted to the token | Map to authorities, match against routes |
| `client_id` | String | OAuth client to which the token was issued | Original client policy if needed; do not compare by default against RS caller ID |
| `username` | String | Human-readable user identifier, AS-dependent | Do not use as a durable identity key if the name can change |
| `token_type` | String, usually `Bearer` | Token type | Check against contract/transport; do not infer proof-of-possession from the name |
| `exp` | Number (NumericDate) | Token expiration time, **Unix seconds** | Reject when the current time has reached/passed expiration |
| `iat` | Number (NumericDate) | Time of issuance | Check consistency if needed; does not imply expiration |
| `nbf` | Number (NumericDate) | Time before which it must not be used | Reject when the valid time has not yet arrived |
| `sub` | String | Subject of the token according to the issuer | Use together with issuer/tenant for business identification |
| `aud` | String or list of strings | API/resource for which the token is intended | Must contain the expected audience per contract |
| `iss` | String | Authorization Server that issued the token | Only trust configured/allowed issuers |
| `jti` | String | Token identifier if provided | Do not assume by default that it is anti-replay proof |
| `cnf` | Extension/profile object | Binding to DPoP/mTLS key/certificate | RS needs a sender-constraint verifier if the token is bound |
| Custom claims | Per registered AS profile | Tenant, roles, organization, resource context... | Only use when there is a contract, type/issuer/authorization checks |

### 4.1. Do Not Turn Optional Fields into Arbitrary Permissions

For example, Orders RS requires explicit `aud=Orders` and `exp`, but the AS returns:

~~~json
{
  "active": true,
  "scope": "orders.read"
}
~~~

Without an **equivalent trustworthy guarantee** (for example, the AS already scoped/audienced according to the caller and only returns `active:true` for the right RS per contract), the RS **must not infer** that the token works on every API or never expires.

### 4.2. Separating the Active Token Conclusion from Business Decisions

~~~text
AS: active=true
RS: audience=Orders PASS
RS: scope=orders.read PASS
RS: user-42 có sở hữu order-123 không? NO

=> HTTP 403 hoặc 404 theo policy, dù authentication hợp lệ.
~~~

An `OpaqueTokenIntrospector` can handle token-level constraints; whereas **permissions on individual orders/tenants** usually must be checked in the service/authorization layer, without turning `active:true` into permission to access every record.

## 5. Reading `active` Safely: A Simple Field That Is Easy to Get Wrong

### 5.1. What Meaning Does RFC 7662 Give to `active`?

The AS decides the exact meaning of "active", typically that the token was issued by the AS itself, is unexpired, has not been revoked, and is valid in the context of the protected resource calling introspection.

Example:

~~~json
{"active": true}
~~~

**Do not oversimplify as:**

~~~text
active = token_row_exists_in_database
~~~

A token that exists in the database but whose `exp` has passed, whose grant was revoked, whose resource is not allowed, or whose client is disabled may be **inactive**.

### 5.2. Inactive Responses Do Not Leak Details

~~~json
{"active": false}
~~~

The AS may avoid revealing whether the token was revoked, does not exist, expired, or was denied because the RS lacked permission. This **reduces the risk of the introspection endpoint becoming a token-probing oracle**. Detailed reasons, if needed internally, belong in a **separate access-controlled security audit**, not stuffed into every inactive response.

### 5.3. Why Not Use `Boolean.parseBoolean(String.valueOf(value))` Arbitrarily?

A code snippet:

~~~java
boolean active = Boolean.parseBoolean(String.valueOf(json.get("active")));
~~~

treats the string `"true"` as equivalent to Boolean `true`. However, the RFC contract requires a **JSON Boolean**, not a JSON String. A Spring library layer may normalize for compatibility; in a custom parser/validator, you should **check the type strictly**:

~~~java
Object active = response.get("active");
if (!Boolean.TRUE.equals(active)) {
    throw new IllegalArgumentException("Token is not active");
}
~~~

This is an **example of response validation at the application's parser boundary**. In a custom `OpaqueTokenIntrospector`, you should throw an appropriate Spring authentication error (for example, `BadOpaqueTokenException` for an invalid token) rather than using `IllegalArgumentException` to represent every cause.

### 5.4. Only Read Fields After Evidence of a Trustworthy Response

Valid JSON is not enough:

~~~text
JSON hợp lệ nhưng nguồn không được xác thực -> KHÔNG TIN
AS HTTP 200 nhưng caller không được phép -> KHÔNG TIN
Response proxy HTTP cache sai tenant -> KHÔNG TIN
AS trả active=true, audience Payments tại Orders -> KHÔNG CHO PHÉP
~~~

The AS endpoint must belong to a **trusted configuration**, the TLS connection must be verified, the RS must be authenticated/authorized by the AS, the response must not suffer context swapping, and all token/authorization validation steps must pass.

## 6. Reading `scope` and Mapping to `GrantedAuthority`

In RFC 7662, `scope` is usually **a space-delimited string of scope values**. Example:

~~~json
{
  "active": true,
  "scope": "orders.read orders.write"
}
~~~

Standard Spring Security opaque-token support will create authorities:

~~~text
SCOPE_orders.read
SCOPE_orders.write
~~~

Therefore, an endpoint can use:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

This snippet illustrates a **Servlet SecurityFilterChain**; corresponding imports and Spring Boot dependencies are needed. Route-level scope configuration does not replace ACL/ownership.

### 6.1. Mapping Happens After the Response Is Verified

~~~text
JSON scope: "orders.read orders.write"
          |
          v
Spring introspection response conversion
          |
          v
OAuth2AuthenticatedPrincipal.getAuthorities()
          |
          +-- SCOPE_orders.read
          +-- SCOPE_orders.write
          |
          v
AuthorizationManager.hasAuthority(...)
~~~

**Do not automatically prepend `ROLE_` to scopes** unless there is an explicit role mapping policy. In Spring, `hasRole("ADMIN")` usually has semantics corresponding to authority `ROLE_ADMIN`, whereas access token scopes normally become `SCOPE_...`. The wrong prefix can cause 403 errors or mistakenly grant privileges if code mixes roles and scopes.

### 6.2. `scope` in JSON and Attribute in Java Are Not Necessarily the Same Type

At the RFC boundary:

~~~json
{"active": true, "scope": "orders.read orders.write"}
~~~

However, a Spring Security implementation may **normalize** `scope` into a `Collection<String>` in `OAuth2AuthenticatedPrincipal.getAttributes()`, rather than keeping the raw JSON string. Therefore:

~~~java
// SAI nếu bạn giả định attribute luôn là raw String JSON.
String scope = (String) principal.getAttribute("scope");
~~~

may cause a `ClassCastException`. In code, using `getAuthorities()` to check scope-based privileges is usually safer than manually re-parsing the string:

~~~java
boolean canReadOrders = principal.getAuthorities().stream()
    .anyMatch(a -> "SCOPE_orders.read".equals(a.getAuthority()));
~~~

If you need to read raw/normalized attributes, **verify the contract of the Spring Security version in use** and validate the type instead of casting blindly. You can use dedicated classes/helpers from the framework according to the version.

### 6.3. `scope` May Be Missing

An active token for a public endpoint or a token whose permissions are expressed via a separate mechanism may lack `scope`. A missing scope **does not mean "all permissions"**.

~~~text
Endpoint yêu cầu orders.write
Response active=true nhưng thiếu scope
=> Không có SCOPE_orders.write
=> DENY, trừ khi có chính sách quyền tương đương đã được phê duyệt.
~~~

### 6.4. Custom Mapping When the AS Has a Role Claim

An AS may return:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "roles": ["ORDER_MANAGER"],
  "aud": ["https://api.example.com/orders"]
}
~~~

`roles` **is not a required field in RFC 7662**. Do not blindly trust `roles=["ADMIN"]` if it comes from an unvalidated token or client header. If the AS and RS have a clear contract on role names/tenants, a custom introspector can map validated roles into `ROLE_ORDER_MANAGER` or a separately namespaced authority.

**Do not map any arbitrary string into a high-privilege role**. Use an allowlist, issuer/tenant validation, and test unexpected role cases.

## 7. Reading `exp`, `iat`, and `nbf`: NumericDate and Clocks

According to the NumericDate definition of JWT/RFC 7519 referenced by RFC 7662, timestamps such as `exp`/`iat`/`nbf` represent time in **Unix seconds**, not milliseconds.

Example:

~~~json
{
  "active": true,
  "iat": 1893455100,
  "nbf": 1893455100,
  "exp": 1893456000
}
~~~

### 7.1. Numbers and Converted Timestamps

~~~text
JSON exp: 1893456000                  # NumericDate (seconds)
Java Instant: Instant.ofEpochSecond(1893456000L)

SAI:
Instant.ofEpochMilli(1893456000L)
~~~

A mistake using `ofEpochMilli` instead of `ofEpochSecond` can turn the checked year/month into a completely different point in time, causing unexpected 401s or serious validation bugs.

### 7.2. Spring May Convert Timestamps into `Instant`

In the `SpringOpaqueTokenIntrospector` implementation, standard claims may be **normalized into convenient Java types**, for example `exp`/`iat`/`nbf` into `Instant`, `aud` into a collection, and `scope` into a collection.

Therefore, do not write:

~~~java
long expSeconds = (Long) principal.getAttribute("exp");
~~~

as an assumption for every version/AS. You may receive an `Instant` after normalization, or another type if using a custom introspector. The validation layer should have a **clear type contract**.

### 7.3. Checking Token Expiration

Pseudocode:

~~~text
now = trusted_clock_utc()

if exp is required:
    require exp is valid NumericDate/Instant
    require now < exp

if nbf is provided:
    require now >= nbf, subject to bounded clock-skew policy

if iat is provided:
    reject implausible future-issued tokens if contract requires
~~~

Notes:

- `exp` is an **absolute timestamp**, not remaining TTL. Cache TTL must be computed from `exp - now`.
- `iat` only indicates the time of issuance; it does **not** prove the token is still valid.
- `nbf` prevents use before the allowed time.
- An AS may already factor `exp`/`nbf` into `active`; the RS still needs a contract for handling metadata and caching to avoid discrepancies.
- Clock skew margin must be **bounded** according to the threat model; do not arbitrarily add several minutes just to reduce 401s.

### 7.4. When `exp` Is Absent

Per RFC 7662, `exp` is **optional**. Whether the RS requires it depends on the AS–RS contract.

If hard expiry is required at the RS/caching layer, you can:

1. Require the AS to return `exp` for this token type.
2. Rely on the AS to guarantee liveness/expiry on every introspection request and **do not cache** if `exp` is absent.
3. Apply a cache policy based on a specific, proven maximum lifetime contract, rather than inventing one from the token prefix.

**Do not infer that a token without `exp` means a permanent token.**

### 7.5. Time Data Errors

| Value | Risk | Recommended Policy |
| --- | --- | --- |
| `"exp": 1893456000` | Valid as a Number | Convert to Instant and compare times |
| `"exp": "1893456000"` | Wrong type compared to standard NumericDate | Reject per strict contract or normalize in a controlled manner |
| `"exp": null` | Missing useful expiry | Apply missing-field policy |
| `"exp": -999999999999999999999` | Out-of-range/overflow | Reject safely, do not crash the entire RS |
| `"exp": 1893456000000` | Could be mistaken for milliseconds | Do not auto-divide by 1000 if the AS contract requires seconds |
| `"nbf" > "exp"` | Token not yet allowed yet already expired | Reject per consistency policy |
| `"iat" > "exp"` | Abnormal metadata | Reject/alert per contract |

A custom implementation should check finite/representable Number ranges, JSON types, and overflow. Do not let malformed metadata from the AS or a proxy break request processing without safe logging.

## 8. Reading `aud` and `iss`: Authorizing the Right Resource Server

These two fields help answer:

- **`iss`:** Which AS does the token belong to?
- **`aud`:** Which API/resource was the token issued for?

Orders RS example:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read"
}
~~~

### 8.1. Checking the Issuer

~~~text
configured_issuer = "https://auth.example.com"
response.iss       = "https://auth.example.com"
=> PASS nếu đúng trusted issuer contract
~~~

**Do not take the expected issuer from the response itself** and compare against it — that check is meaningless. The expected issuer must come from **trusted configuration**, an issuer registry, or a context verified by the AS/RS.

Do not accidentally treat `https://auth.example.com` and `https://auth.example.com.evil.test` as identical by comparing with `startsWith`. Compare the **canonical identifier agreed in the contract**, avoiding arbitrary normalization that alters the meaning of the issuer.

### 8.2. Checking Audience with String or List

RFC 7662 uses JWT conventions. The AS may return:

~~~json
{"active": true, "aud": "https://api.example.com/orders"}
~~~

or:

~~~json
{
  "active": true,
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/orders-admin"
  ]
}
~~~

At the Java layer, an implementation may normalize a String into a collection. The validator should accept **the agreed-upon types**, and audience elements must be strings/URIs with a trustworthy format:

~~~text
require expected_audience in validated_audience_set
~~~

Do not use:

~~~text
if response.aud.contains("orders"):
    allow()
~~~

because it may accept an unintended audience such as `https://api.example.com/orders-evil`.

### 8.3. `active:true` Does Not Mean Suitable for Every Audience

The AS may return `active:true` for a token that is valid **at the issuer/grant level**, but the RS must know whether the token is intended for the current API.

~~~text
Orders token T1:
  active=true
  aud=Orders

Payments RS:
  introspection may still return active=true at some AS
  but Payments MUST NOT authorize from that alone.
~~~

Some ASes have caller-scoped introspection and return `active:false` for unauthorized callers; **this is a specific contract/policy that must be verified**, not a default of every implementation.

### 8.4. Partitioning Cache by Issuer, Caller, and Audience

If the AS filters scopes/aud by RS caller, a cached `active:true` result for Orders cannot be used directly for Payments.

Suggested cache key:

~~~text
cache_key = (
    trusted_issuer,
    authenticated_rs_introspection_client_id,
    expected_resource_audience,
    HMAC_SHA256(local_cache_secret, raw_opaque_token)
)
~~~

This is an architectural pattern, not a mandatory structure in Spring Security. Do not use the raw token as a metric label/log cache key; TTL must not exceed `exp` and must tolerate revocation.

## 9. `sub`, `client_id`, `username`, and `jti`: Four Different Types of Identifiers

Example:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "username": "lan.nguyen",
  "jti": "tok-7d2",
  "scope": "orders.read"
}
~~~

| Claim | Who/What Is Identified? | What Must Not Be Inferred |
| --- | --- | --- |
| `client_id` | OAuth client issued the token by the AS | Not necessarily a user, not the RS introspection caller |
| `sub` | Subject of the token per issuer/profile | Not globally unique by default across different issuers/tenants |
| `username` | Human-readable username | Not stable; can be changed/reused, do not use as default ACL key |
| `jti` | Token identifier if provided by the AS | Does not by itself prove a DPoP proof has not been replayed |

### 9.1. Authorizing by Subject, Not Display Username

If a controller checks:

~~~text
order.owner_username == principal.username
~~~

and usernames are allowed to be renamed/reused, the ACL can break. You should usually use a **stable subject ID within the issuer/tenant scope** or a trusted internal mapping. Do not assume that `sub` and `username` are always equal.

### 9.2. Client Credentials Grant

A service token:

~~~json
{
  "active": true,
  "client_id": "warehouse-worker",
  "scope": "inventory.read",
  "aud": ["https://api.example.com/inventory"]
}
~~~

may **lack `username`** and, depending on the AS/profile, may lack `sub` or have `sub` represent the client identity. Do not require `username` to exist for every token; policy must distinguish human-user tokens from machine/service tokens.

### 9.3. Token ID and Proof ID Are Different

If the access token response has `jti`, that is usually the ID of the **access token**. With **DPoP**, the proof JWT of **each request** also has its own `jti` for freshness/replay checks.

~~~text
Access token T1: token_jti = tok-7d2
Request 1 DPoP proof: proof_jti = proof-a10
Request 2 DPoP proof: proof_jti = proof-b11
~~~

Do not use `token_jti` as the replay uniqueness key for every DPoP request; an access token can be used validly many times, while the proof for each request must satisfy freshness/replay policy.

## 10. Reading `cnf`: Sender-Constrained Metadata

The AS can issue **sender-constrained access tokens**: only the party proving possession of the corresponding key/certificate may use the token. Binding metadata may take the form of `cnf` according to relevant profiles, such as DPoP (RFC 9449) and mTLS certificate-bound access tokens (RFC 8705).

### 10.1. DPoP Key Thumbprint

~~~json
{
  "active": true,
  "token_type": "DPoP",
  "cnf": {
    "jkt": "example-public-jwk-thumbprint"
  }
}
~~~

The RS must verify the **DPoP proof for the request** (valid signature, `htm`, `htu`, `iat`/nonce, `ath`, `jti` replay) and match the proof's key thumbprint against `cnf.jkt` from the AS.

**Merely seeing `cnf.jkt` in the introspection response is not proof that the client presented a proof.** If the RS skips DPoP header/validation, a bound token can be used like a normal Bearer token, losing sender-constraining.

### 10.2. mTLS Certificate Thumbprint

~~~json
{
  "active": true,
  "cnf": {
    "x5t#S256": "example-cert-sha256-thumbprint"
  }
}
~~~

The RS needs to match the thumbprint against the **actual client certificate authenticated** at the TLS trust boundary. If TLS terminates at a gateway, the RS must have a **protected** internal assertion or validate at the gateway per contract; do not trust a self-sent `X-Client-Cert` from the caller.

### 10.3. What If a Token Requires Binding but `cnf` Is Absent?

~~~text
Endpoint Payments requires DPoP-bound token
AS response: active=true, scope=payments.charge
AS response: cnf missing

=> Không cho phép dùng như Bearer chỉ vì thiếu binding metadata.
~~~

A secure policy must require **binding metadata or an equivalent verified guarantee** before granting permissions. The default `OpaqueTokenIntrospector` for opaque Bearer tokens does not automatically replace DPoP/mTLS request-level proof validation; the integration must properly support the scheme and trust boundary.

### 10.4. Privacy of Metadata

`sub`, `client_id`, `aud`, `username`, certificate IDs, or key thumbprints can reveal user/organization-related information. The AS should **only return fields the RS caller needs**; the RS must not log the entire response as a debugging habit.

## 11. Configuring Spring Boot to Read Introspection Responses

Example of an RS named **Orders API**, where the AS issues opaque tokens:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

These are properties for the **RS calling introspection**. The secret is retrieved from a secret manager or runtime environment; do not put production values into the repository.

Example dependencies using **Gradle Groovy DSL** and Spring Boot dependency management:

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
~~~

With proper configuration, Spring Boot can auto-configure the resource server to use introspection. It is not necessary to manually send HTTP POST via `RestClient` for each controller.

### 11.1. Default Flow in Spring

~~~text
Incoming request:
  Authorization: Bearer ot_7e...example

Spring:
  1. Extracts Bearer token.
  2. Calls configured OpaqueTokenIntrospector.
  3. Introspector talks to AS and validates response.
  4. Builds OAuth2AuthenticatedPrincipal with attributes/authorities.
  5. Builds BearerTokenAuthentication.
  6. Places Authentication in SecurityContext.
  7. Runs route/method/business authorization checks.
~~~

**Do not write the token value in logs** at any step. Using request ID, AS result category, route template, and duration is sufficient for most incidents.

### 11.2. Initializing an Introspector Intentionally

In Spring Security versions that support the `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` builder, you can configure an explicit bean:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector introspector() {
        return SpringOpaqueTokenIntrospector
            .withIntrospectionUri("https://auth.example.com/oauth2/introspect")
            .clientId("orders-rs-introspection")
            .clientSecret(System.getenv("ORDERS_RS_INTROSPECTION_SECRET"))
            .build();
    }
}
~~~

**API illustration for versions with the builder (for example Spring Security 6.5+/7.x)**. For projects using another version or an AS authentication method other than Basic, use the appropriate API/HTTP client. The `System.getenv(...)` value illustrates a secret source, not advice to store unprotected secrets in environment variables.

When creating a custom `OpaqueTokenIntrospector` bean, it may **replace the default bean** created by Boot; make sure multiple introspector beans do not exist without explicit selection in the same SecurityFilterChain.

## 12. `OpaqueTokenIntrospector` Wrapper: Validating Required Claims

When the AS–RS contract states that Orders tokens **must have a specific issuer, audience, and expiry**, you can wrap the default introspector to validate after the delegate completes introspection.

### 12.1. Java Example Focused on Checking Token-Level Policy

~~~java
import java.net.URI;
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.Map;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersTokenPolicyIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final URI expectedIssuer;
    private final String expectedAudience;
    private final Clock clock;

    public OrdersTokenPolicyIntrospector(
            OpaqueTokenIntrospector delegate,
            URI expectedIssuer,
            String expectedAudience,
            Clock clock) {
        this.delegate = delegate;
        this.expectedIssuer = expectedIssuer;
        this.expectedAudience = expectedAudience;
        this.clock = clock;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate phải xác minh active và bảo vệ AS request.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Map<String, Object> attributes = principal.getAttributes();

        if (!matchesIssuer(attributes.get("iss"), expectedIssuer)) {
            throw new BadOpaqueTokenException("Token policy validation failed");
        }

        if (!containsAudience(attributes.get("aud"), expectedAudience)) {
            throw new BadOpaqueTokenException("Token policy validation failed");
        }

        Object exp = attributes.get("exp");
        // Contract ví dụ: delegate chuẩn hóa exp thành Instant.
        if (!(exp instanceof Instant expiration)
                || !clock.instant().isBefore(expiration)) {
            throw new BadOpaqueTokenException("Token policy validation failed");
        }

        Object nbf = attributes.get("nbf");
        if (nbf != null) {
            if (!(nbf instanceof Instant notBefore)
                    || clock.instant().isBefore(notBefore)) {
                throw new BadOpaqueTokenException("Token policy validation failed");
            }
        }

        // Để nguyên authorities mà delegate đã tạo.
        return principal;
    }

    private static boolean matchesIssuer(Object value, URI expected) {
        if (value instanceof URI uri) {
            return expected.equals(uri);
        }
        if (value instanceof String text) {
            return expected.toString().equals(text);
        }
        return false;
    }

    private static boolean containsAudience(Object value, String expected) {
        if (value instanceof String audience) {
            return expected.equals(audience);
        }
        if (value instanceof Collection<?> audiences) {
            return audiences.stream().allMatch(String.class::isInstance)
                && audiences.contains(expected);
        }
        return false;
    }
}
~~~

**Read the code's assumptions carefully:** the delegate is a trusted implementation that has already checked `active`, the response, and AS details; `exp`/`nbf` are normalized into `Instant`. If using a custom delegate that does not perform this normalization, **do not blindly accept an unchecked Number**; replace the code with a converter that checks NumericDate, range, and errors.

### 12.2. What the Example Does

1. Does not parse the opaque token itself.
2. Delegates to a trusted Spring introspection implementation.
3. Only accepts the configured issuer.
4. Only accepts the exact Orders audience.
5. Requires the response to have `exp` as an `Instant` and not be expired.
6. If `nbf` is present, the token must have reached the time when it may be used.
7. Does not auto-promote scopes to `ROLE_ADMIN` or bypass token-type binding.
8. Uses a token authentication error rather than creating a "guest" principal when policy fails.

### 12.3. What the Example Intentionally Leaves Unsolved

- **Scope**: checked by the delegate/`SecurityFilterChain` and business layer; if custom-mapped, separate validation is required.
- **ACL/tenant ownership**: usually needs order business data, so it belongs in the service layer.
- **DPoP proof/mTLS certificate binding**: requires request data or TLS peer and a verifier outside token metadata.
- **`client_id` allowlist**: only add if the AS/RS contract requires the original client.
- **Cache/revocation events**: the example does not build a cache itself.
- **Multi-issuer token routing**: the example trusts only `https://auth.example.com`.
- **Infrastructure errors**: introspection errors thrown by the delegate must be preserved as a verification-unavailable error; do not coerce them into `BadOpaqueTokenException` to mark the token as revoked.

### 12.4. Wiring the Custom Introspector into Spring Boot

~~~java
import java.net.URI;
import java.time.Clock;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class TokenValidationConfiguration {

    @Bean
    OpaqueTokenIntrospector introspector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {

        OpaqueTokenIntrospector remote =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(introspectionUri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new OrdersTokenPolicyIntrospector(
            remote,
            URI.create("https://auth.example.com"),
            "https://api.example.com/orders",
            Clock.systemUTC());
    }
}
~~~

The code operates according to the **delegate's attribute type contract** and a version with the builder API. In practice, externalize the expected issuer/audience to managed configuration rather than hardcoding constants across multi-environment setups. To avoid leaking secrets, do not log `clientSecret` arguments or the raw `token`.

### 12.5. When Do You Need a Custom `OpaqueTokenIntrospector`?

| Requirement | Recommended Place to Handle |
| --- | --- |
| Only introspect active and map standard scopes | Built-in introspector |
| Enforce issuer/audience/expiry at the token level | Wrapper introspector as in the example |
| Map verified roles/tenant claims | Custom introspector or authentication converter depending on version |
| Need to distinguish user tokens and service tokens | Policy based on token metadata/AS contract |
| Need to decide permission to view a specific order | Service-level ACL, method authorization |
| Need anti-replay DPoP proof | DPoP-aware authentication/request validator + replay store |
| Need to check mTLS-bound token | TLS client identity + token `cnf` binding validator |
| Need to cache verification results | Caching wrapper with hard TTL/revocation semantics |

**Be careful with the wrapper's role:** if the introspector returns a principal and Spring considers Authentication successful, important token-level checks **must not be skipped** in a filter whose ordering is not guaranteed.

## 13. Custom Authorities: Preserving Scope Semantics

Spring usually maps `scope` to `SCOPE_*`. However, an AS may use an extension claim `permissions` or `roles`. If you want to add authorities:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "permissions": ["ORDER_EXPORT"],
  "aud": ["https://api.example.com/orders"]
}
~~~

You can write a decorator:

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersAuthoritiesIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    public OrdersAuthoritiesIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        List<GrantedAuthority> authorities =
            new ArrayList<>(principal.getAuthorities());

        Object permissions = principal.getAttribute("permissions");
        if (permissions instanceof Collection<?> values) {
            for (Object value : values) {
                if ("ORDER_EXPORT".equals(value)) {
                    authorities.add(
                        new SimpleGrantedAuthority("PERMISSION_ORDER_EXPORT"));
                }
            }
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            principal.getName(),
            principal.getAttributes(),
            authorities
        );
    }
}
~~~

**Important condition:** the `delegate` in the example must be an **introspector that has already validated issuer/audience/expiry**, or this wrapper must be placed **after** the token policy layer. If using an AS that does not authenticate properly or a token with the wrong audience, you must not map `permissions` into an authority just because the field is present in the JSON.

Do not map any unknown role string into admin; use an **allowlist** and policy per issuer/resource/tenant. An application may need a `ROLE_*` namespace for standard roles or `PERMISSION_*` for business permissions; do not equate either with OAuth-issued scopes.

### 13.1. Ordering of Decorators

~~~text
Trusted remote AS introspector
      -> validates active, parses claims
      -> token policy (issuer, aud, exp, bindings)
      -> optional minimal/allowlisted authorities mapping
      -> OAuth2AuthenticatedPrincipal
      -> Authentication
      -> request/record authorization
~~~

**This order is a recommended architecture.** Layers may be combined within a single custom implementation, but you must ensure **token-level validation before granting privileged authorities**, avoiding a mapper that turns untrusted JSON into permissions.

### 13.2. Do Not Lose Authorities When Creating a New Principal

Anti-pattern:

~~~java
return new DefaultOAuth2AuthenticatedPrincipal(
    principal.getName(),
    principal.getAttributes(),
    List.of()    // vô tình bỏ mọi SCOPE_... authorities
);
~~~

If you want to add permissions, **preserve** valid authorities from the delegate and supplement within an allowlist. If you want to **remove** inappropriate permissions, apply an intentional policy and test the routes.

## 14. Reading Attributes in Controllers and Services Without Exposing the Token

After authentication succeeds, Spring can expose `BearerTokenAuthentication` and `OAuth2AuthenticatedPrincipal`:

~~~java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderIdentityController {

    @GetMapping("/api/me")
    public String currentSubject(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {

        // Chỉ là ví dụ hiển thị tên subject; production cần privacy policy.
        String subject = principal.getAttribute("sub");
        return subject == null ? "unknown" : subject;
    }
}
~~~

This snippet illustrates accessing the principal. In production, you should not return the subject ID unnecessarily; if `sub` is missing when an API requires user identity, **do not treat the caller as a generic user named "unknown"** and allow reading data. Instead, use contract validation or reject operations requiring a user subject.

### 14.1. Reading Token Attributes from `BearerTokenAuthentication`

~~~java
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;

@GetMapping("/api/identity-info")
public Map<String, Object> identity(BearerTokenAuthentication auth) {
    // Chỉ minh họa API getTokenAttributes(); tránh trả toàn bộ map.
    Object clientId = auth.getTokenAttributes().get("client_id");
    return Map.of("client", clientId == null ? "unspecified" : clientId);
}
~~~

In a real application, **do not expose the full `getTokenAttributes()`** to callers: it may contain `sub`, scopes, issuer, device metadata, key IDs, and internal claims. The example needs a `Map` import and only runs on authenticated routes; an approved response DTO can be applied.

### 14.2. Do Not Use `getName()` as a Global User Identity

Spring usually uses `sub` as the name when present; however, `sub` must be understood **within the scope of the issuer and tenant/profile**. Two different issuers both having `sub=user-42` are not necessarily the same person.

The identity key can be:

~~~text
(trusted_issuer, tenant_or_realm, subject_id)
~~~

according to the system's contract. Do not use a display `username` to decide order permissions if it can be renamed.

### 14.3. Do Not Log Principal Attributes Verbatim

~~~java
// Không phù hợp: có thể ghi PII và metadata nhạy cảm.
logger.info("principal={}", principal.getAttributes());

// Phù hợp hơn khi policy cho phép:
logger.info("auth success route={} result={} requestId={}",
    routeTemplate, "ACCEPTED", requestId);
~~~

If security audit needs user/client IDs, log to a separate pipeline with **verified identifiers, minimum fields, access controls, and retention**, rather than dumping every introspection response into access logs/APM.

## 15. Spring Security Servlet vs. Reactive WebFlux

This is a common architectural mistake when copying code:

| Servlet Spring MVC | Reactive Spring WebFlux |
| --- | --- |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `OAuth2AuthenticatedPrincipal introspect(String)` | `Mono<OAuth2AuthenticatedPrincipal> introspect(String)` |
| `HttpSecurity`/`SecurityFilterChain` | `ServerHttpSecurity`/`SecurityWebFilterChain` |
| `SpringOpaqueTokenIntrospector` | `SpringReactiveOpaqueTokenIntrospector` |

In WebFlux, do not call a blocking HTTP client inside a reactive chain in a way that starves the event-loop. Use a reactive implementation or an intentional scheduler/adapter, and evaluate latency/backpressure.

Example core signature:

~~~java
import reactor.core.publisher.Mono;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;

public final class MyReactiveIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;

    public MyReactiveIntrospector(ReactiveOpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return delegate.introspect(token)
            .map(principal -> {
                // Áp policy đồng bộ, không được bỏ validation.
                return principal;
            });
    }
}
~~~

This example only illustrates the **reactive API and extension point**, without yet validating token-level policy. For error mapping, `Mono.error(...)` must be handled by the security/error pipeline without turning an AS outage error into an inactive token.

## 16. Exception Classification: `BadOpaqueTokenException` and Introspection Errors

Spring Security has exceptions related to introspection, for example:

- `BadOpaqueTokenException`: the opaque token is invalid according to the introspector's semantics.
- `OAuth2IntrospectionException`: the base error type for introspection processing.

Specific exceptions and how they map to HTTP responses may vary by version/authentication entry point configuration. However, one architectural requirement does not change:

**An inactive token, a caller request rejected by the AS, and an unavailable AS are three different situations.**

### 16.1. Error Classification Table

| Source and Result | Technical Reason | Handling Approach |
| --- | --- | --- |
| HTTP 200, `active:false` | Token inactive/AS does not disclose | Reject token; standard Bearer 401 |
| HTTP 200, `active:true` but wrong `aud`/`iss` | Token does not satisfy RS policy | Reject authentication at the token boundary |
| HTTP 200, `active:true` but missing required `scope` | Token may be authenticated but lacks sufficient authority | 403 `insufficient_scope` if authentication is valid |
| AS HTTP 401 | RS caller credential is wrong/invalid | Fail closed, report integration error, do not conclude token is revoked |
| AS HTTP 403 | Caller is not permitted to introspect the target/context | Fail closed, check AS registration/permissions |
| AS HTTP 429 | AS rate-limited | Bounded backoff/circuit breaker, do not grant default permissions |
| AS HTTP 5xx | AS cannot verify | Fail closed, handle availability |
| DNS/TLS timeout/cert mismatch | RS→AS trust path failed | Fail closed, do not disable TLS verification |
| Malformed JSON/wrong field type | No trustworthy response per contract | Reject/verification failure, alert AS integration |
| Token-level business ACL failed | Authentication may be valid, but data does not belong to the caller | 403/404 per business policy |

### 16.2. Why Not Wrap Every Error as `BadOpaqueTokenException`?

Anti-pattern:

~~~java
try {
    return delegate.introspect(token);
} catch (RuntimeException ex) {
    throw new BadOpaqueTokenException("Invalid token");
}
~~~

This snippet **hides AS outages, TLS issues, credential rotation failures, and programming bugs** under the same "invalid token" label. Clients may keep refreshing access tokens continuously while the real error is that the RS cannot log in to the AS. SREs do not know whether to fix the network or the secret.

For a policy-checking wrapper, only create a token-invalid exception when **there is a verified result that fails token conditions**. For AS transport/authorization errors, preserve the error type or wrap it in a **dependency verification unavailable** exception suitable for the application's error pipeline; **do not fail open**.

### 16.3. HTTP API Responses for Clients

Truly invalid token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Missing scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
~~~

Unable to introspect due to AS outage:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
~~~

**503 is an illustrative choice at the API layer**, not a code automatically guaranteed by Spring Security when the AS times out. You must configure/test exception translation at the security filter chain and reverse proxy if you want this contract.

### 16.4. Do Not Leak AS Details in Public Messages

Do not return verbatim:

~~~json
{
  "error": "introspection failed with Basic secret super-secret",
  "token": "ot_real_token",
  "as_response": {"sub": "user-42", "scope": "payments.charge"}
}
~~~

Instead, use a generic error code for the client, while scrubbed internal logs contain request ID, service, upstream status, reason code, and duration. The AS introspection response may contain user data; do not dump it in exceptions.

## 17. Caching After Introspection: A Response Already Read Can Become Stale

Introspection provides the state **at the time the AS processes the request**. If the RS caches an `active:true` result, it reduces AS load but may miss a revocation that happens afterward.

### 17.1. Revocation and Positive Cache Example

~~~text
10:00:00 Orders RS introspect T1 -> active=true.
         Cache positive metadata trong 20 giây.

10:00:05 AS revoke T1.
10:00:06 AS introspection mới -> active=false.

10:00:10 RS vẫn còn cached active=true.
         Nếu policy chấp nhận positive cache, request có thể qua.

10:00:20 Cache TTL hết; RS gọi AS -> active=false.
         Request bị từ chối.
~~~

**Revocation at the AS does not mean every RS stops accepting immediately** if caches exist. This window must stay within the accepted revocation propagation SLO.

### 17.2. Cache TTL Bounding Formula

An illustrative policy:

\[
TTL=\max\left(0,\min(TTL_{\text{policy}},exp-now-\delta)\right)
\]

Where `δ` is a reasonable clock safety margin.

~~~text
max_positive_ttl = 15 s
exp - now = 7 s
safety_margin = 2 s

cache_ttl = max(0, min(15, 7-2)) = 5 s
~~~

If the token only has 7 seconds left until `exp`, do not cache `active:true` for 15 seconds.

### 17.3. Things to Know About Caching in Spring

Simply configuring:

~~~yaml
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri: https://auth.example.com/oauth2/introspect
~~~

**does not automatically guarantee** that you have a positive TTL cache as desired. Check the framework/version and any actual custom wrappers, gateways/proxies, or service caches.

If writing a caching `OpaqueTokenIntrospector` yourself, you need to:

- Cache **only results verified by the AS/validator**.
- Keep `OAuth2AuthenticatedPrincipal` with its corresponding attributes/authorities while minimizing data.
- Include issuer/RS caller/audience/tenant in the context key if responses can differ by caller.
- Enforce a hard TTL not exceeding `exp`; do not sliding-extend `active:true` on cache hits.
- Invalidate upon AS revocation if the system requires fast propagation.
- Do not cache AS 401/500/timeout as `active:false`.
- Do not store raw tokens in observable logs/metrics/cache names.

### 17.4. Caching Wrapper Pseudocode

~~~text
function introspect_cached(raw_token, trusted_context):
    cache_key = keyed_fingerprint(
        trusted_issuer, rs_identity, expected_audience, raw_token
    )

    entry = cache.get(cache_key)
    if entry is valid and entry.hard_expiry > trusted_clock_now():
        return entry.verified_principal

    principal = validating_introspector.introspect(raw_token)
    expiry = verified_token_expiry(principal)
    cache_ttl = bounded_positive_ttl(expiry, policy, clock_margin)

    if cache_ttl > 0:
        cache.put(cache_key, principal, ttl=cache_ttl)
    return principal
~~~

**Do not treat this as ready-to-run Java code.** You must handle races, eviction, cache serialization/cross-version compatibility, revocation invalidation, and availability. If RS policy requires querying fresh state every time, **do not use positive caching** just to increase throughput.

### 17.5. `active:false` Responses and Negative Caching

Negative caching can help reduce load from fake tokens, but it needs a short TTL, quotas, and guarantees not to confuse timeouts/AS 500s with inactive tokens. In addition, multi-region AS replication can cause a newly issued token to not yet appear on a replica; caching negative results for too long can cause valid clients to be rejected.

**Only cache `active:false` results when they are valid answers from the AS**, with accepted TTL and trade-offs.

## 18. Performance and Fault Tolerance When Reading Responses

An opaque token usually requires a network round-trip to the AS, unless a cache or another trusted state-lookup mechanism is used.

### 18.1. Illustrative Latency Budget

Suppose in a test environment:

| Component | Assumed Latency |
| --- | ---: |
| Parse Bearer header | 0.2 ms |
| HTTP RS→AS + AS token lookup | 18 ms |
| JSON parse + principal/authority mapping | 0.8 ms |
| Check issuer/aud/exp | 0.2 ms |
| Route/ACL check | 1.5 ms |
| **Authz/verification-related portion** | **20.7 ms** |

These numbers are **only to illustrate the measurement methodology**, not an official benchmark. Production also depends on network RTT, the AS database, TLS connections, cache hits, JVM GC, and load.

### 18.2. Timeouts Must Be Finite

Do not let:

~~~text
HTTP introspection call hangs indefinitely
    -> servlet threads exhausted
    -> all protected endpoints degraded
~~~

You should configure connection/read timeouts appropriate to the SLO, manage connection pools, bounded retries, and circuit breakers. Specific configuration APIs vary by Spring/HTTP client version; do not rely on unverified default timeouts in production.

### 18.3. Retries Are Not Free

When the AS times out:

- Retrying immediately and repeatedly can overload the AS.
- An AS 401 due to a wrong RS client secret **cannot be fixed by retrying**; it only causes a 401 storm.
- Backoff/jitter should only apply to potentially recoverable errors, with a total time bound.
- Do not send the raw token to **another untrusted AS endpoint** just to "try it out".

### 18.4. Cache Provides Limited Availability

During an AS outage:

~~~text
Case A: cache positive còn hạn + same issuer/caller/audience
        -> có thể dùng theo policy nếu được cho phép.

Case B: không cache hoặc cache hết hard TTL
        -> fail closed, không cấp Authentication.

Case C: only stale result expired 5 minutes ago
        -> không dùng để vượt qua outage.
~~~

**Fail closed** means denying access when required verification evidence is missing; it does not necessarily mean "returning 401 invalid token for every incident". Infrastructure errors must be distinguished so clients and SREs react properly.

### 18.5. HA and the RS→AS Dependency

Analyze:

- Does the AS have multiple instances/regions and what is the consistency of token state?
- Have replicas seen revocations yet?
- Are introspection caller credentials provisioned across all AS replicas?
- Could a load balancer route to an AS of a different issuer/tenant against policy?
- Do rate limits/circuit breakers protect the AS from traffic bursts?
- Does the cache TTL violate the revocation SLO?
- Could a backup restore reactivate revoked tokens?

**Reading the response correctly is a necessary condition, but the state the response describes must be maintained consistently by the AS** if the system wants reliable authorization across regions.

## 19. Observability and Privacy When Introspecting Opaque Tokens

An introspection response may carry **sensitive** metadata: subject, client ID, audience, scope, and key/cert bindings. If the full response is printed to APM, security audits, or logs, operations teams could accidentally create a repository of user behavior history.

### 19.1. Controlled Log Sample

~~~json
{
  "event": "opaque.introspection.completed",
  "resource_server": "orders-api",
  "trusted_issuer_id": "commerce-as",
  "result": "active",
  "response_validation": "pass",
  "http_status": 200,
  "duration_ms": 19,
  "request_id": "req-901"
}
~~~

No raw `Authorization`, Basic secret, form `token`, raw response, subject email, or DPoP proof.

### 19.2. Error Log with the Right Category

~~~json
{
  "event": "opaque.introspection.failed",
  "resource_server": "orders-api",
  "as": "commerce-as",
  "failure_class": "UPSTREAM_AUTHENTICATION",
  "upstream_status": 401,
  "duration_ms": 28,
  "trace_id": "t-75a"
}
~~~

**Do not log token prefixes/suffixes, plain token SHA-256 hashes, or full `principal.getAttributes()` by default**. If correlating events by token is needed, use an internal token ID or a keyed HMAC fingerprint with separate retention, considering privacy.

### 19.3. Suggested Metrics

| Metric | Purpose |
| --- | --- |
| `introspection_result_total{result}` | Active/inactive, without lumping in AS errors |
| `introspection_http_status_total{status}` | Detect AS 401/429/5xx |
| `introspection_latency_seconds` | Track p95/p99 and SLO |
| `introspection_cache_hit_ratio` | Evaluate cache policy |
| `introspection_policy_reject_total{reason}` | Wrong issuer/audience/exp/binding |
| `as_caller_auth_error_total` | Wrong/expired RS client credentials |
| `revocation_visibility_lag_seconds` | Measure propagation to each RS |

The names are **design suggestions**, not mandatory Spring metrics. Labels should be approved categories/IDs; never use raw tokens, emails, subject IDs, or full introspection JSON as metric labels.

### 19.4. Error Responses Do Not Expose Internal AS Reasons

If the AS returns `active:false`, the client has no default right to know whether the token is unknown, revoked due to suspected fraud, the user is locked, or the RS caller lacks permission to view it. The API should return a minimal error per Bearer semantics; internal security handles reason codes from a separate AS audit if truly needed.

### 19.5. Avoiding Unnecessary Introspection on Public Endpoints

A request to `/health` or a static/public route should not automatically send a Bearer token to the AS if unnecessary. SecurityFilterChain and route policies must be clearly defined; if a client accidentally sends a credential to a public endpoint, the system must still protect logs/transport and not echo the token.

Do not optimize by disabling authentication entirely when there is an AS error; only truly public routes with a transparent policy may be bypassed.

## 20. Case Study: Orders, Payments, and Easily Misunderstood Responses

### 20.1. Context

Suppose:

- AS: `https://auth.example.com` issues opaque access tokens.
- Orders RS: audience `https://api.example.com/orders`.
- Payments RS: audience `https://api.example.com/payments`.
- OAuth client `shop-web`: logs in via Authorization Code + PKCE.
- OAuth client `warehouse-worker`: uses Client Credentials.
- Orders RS introspection caller: `orders-rs-introspection`.
- Payments RS introspection caller: `payments-rs-introspection`.
- Both RSes use Spring Security and have issuer/audience/expiry/ACL policies.

The token values, user IDs, and timestamps below are all **illustrative dummy data**.

### Case A — Valid User Token at Orders

Client sends:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer T-orders
~~~

AS returns to Orders:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

With request time before `exp`:

1. The introspector verifies the AS response and token-level policy.
2. The framework maps `scope=orders.read` to authority `SCOPE_orders.read`.
3. The GET rule requires `SCOPE_orders.read`, so the scope check passes.
4. `OrderService` checks whether `user-42` is permitted to view **order 123**.

**Conclusion:** the request is only allowed after both authentication and business authorization. `active:true` does not bypass ACLs.

### Case B — Revoked Token, AS Still Returns HTTP 200

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

If a developer only checks the HTTP status:

~~~text
if response.status == 200:
    authenticated = true
~~~

it is **dangerous**. A proper Spring introspector must treat `active:false` as an invalid token and not create a principal. There is no need for the AS to disclose the revocation reason to the RS in an inactive response.

### Case C — Orders Uses an Expired Introspection Credential

AS returns:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error": "invalid_client"}
~~~

This may mean the secret of `orders-rs-introspection` was rotated or the registration was disabled. **Do not conclude that T-orders was revoked** and do not let Orders try to validate the token by the `T-` prefix. The RS fails closed, reports the correct infrastructure/caller-authentication error class, and operations fixes the secret.

### Case D — Token Intended for Payments Called at Orders

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/payments"],
  "scope": "payments.charge",
  "exp": 1893456000
}
~~~

The AS may consider the token active within the issuer. **Orders RS must reject it** because `aud` does not contain Orders. If checking only `active` and client ID `shop-web`, Orders might mistakenly accept a token intended for another API.

### Case E — Similarly Named Scope

~~~json
{
  "active": true,
  "scope": "orders.readonly",
  "aud": ["https://api.example.com/orders"]
}
~~~

The endpoint requires `SCOPE_orders.read`. Do not use:

~~~text
if scopeString.contains("orders.read"):
    allow
~~~

because `orders.readonly` **contains the substring** but is not the same scope. Spring authorities mapping needs to compare **exact scope values**.

### Case F — Timestamp Mistaken for Milliseconds

A test client crafts a response:

~~~json
{"active": true, "exp": 1893456000000}
~~~

If the AS contract requires NumericDate, this is a suspicious value due to using milliseconds. A lenient validator might accept a token lasting tens of thousands of years. **Do not automatically interpret every large number as a valid timestamp**; check range, `iat/nbf/exp` ordering, the AS schema, and expiry policy.

### Case G — Service Token Missing `username`

AS issues a token to `warehouse-worker`:

~~~json
{
  "active": true,
  "client_id": "warehouse-worker",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.write",
  "exp": 1893456000
}
~~~

The token may lack `username` and `sub` per the AS contract. Do not force a human username to exist when the grant is Client Credentials. If Orders needs service authorization, it must have a trustworthy client/service identity policy.

### Case H — DPoP Metadata Present Without a Proof

AS returns:

~~~json
{
  "active": true,
  "scope": "payments.charge",
  "cnf": {"jkt": "thumbprint-K1"}
}
~~~

If the Payments endpoint requires DPoP but the client only sends:

~~~http
Authorization: Bearer T-bound
~~~

then it **must not be accepted** by merely reading `active:true` and scope. Request proof JWT, binding to K1, and replay protection per RFC 9449 are required.

### Case I — Positive Cache Still Valid After Revocation

Orders cached `active:true` for T-orders for 20 seconds. The AS revokes at second 5. At second 10, if the cache is still valid, the RS may temporarily accept per the cache policy.

The design must:

- Measure revocation propagation.
- Have a hard TTL not exceeding `exp`.
- Prevent stale responses from reviving the cache after revocation invalidation.
- Choose TTL/invalidation appropriate to the risk level.

### Case J — `sub=user-42` Across Two Issuers

AS Commerce and AS Partner both return `sub="user-42"`. This is **not automatically the same person**. Identity in the application may need issuer/realm/tenant context. If the RS uses bare `sub` as a global owner key, data may be mismatched.

### Case K — Original Client ID Confused with RS Caller ID

~~~text
RS introspection credential: orders-rs-introspection
Response client_id: shop-web

Đúng: token được cấp cho shop-web; caller là Orders RS.
Sai: từ chối vì hai tên không bằng nhau, hoặc sửa RS để dùng secret shop-web.
~~~

This is a common mistake when reading a response without understanding **who is talking about whom**.

### Case L — AS Timeout and No Trusted Cache

The RS calls the AS but the connection times out. There is no fresh verified `OAuth2AuthenticatedPrincipal`. It cannot be allowed through just because:

~~~text
token startsWith("ot_") == true
~~~

An opaque token has no structure that the RS can use for verification. It is necessary to fail closed and classify availability errors properly for clients/SREs.

### 20.2. Consolidated Lessons

| Phenomenon | Layer That Must Decide |
| --- | --- |
| HTTP 200 + `active:false` | Introspection validity, do not create principal |
| AS 401 from RS caller | Credential/transport integration |
| Wrong `aud` | Token-level policy |
| `scope` mismatch | Route/method authorization |
| User does not own order | Business ACL |
| DPoP `cnf` present but proof missing | Sender-constrained request authentication |
| Stale positive cache | Revocation/availability design |
| Missing `username` on machine token | Client grant/identity contract |

**No single JSON field replaces all the remaining security layers.**

## 21. Unit Tests for a Custom `OpaqueTokenIntrospector`

For the wrapper checking issuer/audience/expiry in section 12, it can be tested **without calling a real AS** by creating a fake delegate that returns a verified principal.

### 21.1. Test Helper Mocking the Principal

Example using JUnit 5, Java 17+, and the corresponding Spring Security classes:

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.net.URI;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class OrdersTokenPolicyIntrospectorTest {

    private static final String ORDERS =
        "https://api.example.com/orders";

    private static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    private final Clock clock =
        Clock.fixed(NOW, ZoneOffset.UTC);

    private OpaqueTokenIntrospector wrap(Map<String, Object> claims) {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                claims,
                List.of(new SimpleGrantedAuthority("SCOPE_orders.read"))
            );

        return new OrdersTokenPolicyIntrospector(
            delegate,
            URI.create("https://auth.example.com"),
            ORDERS,
            clock
        );
    }

    @Test
    void acceptsExpectedIssuerAudienceAndFutureExpiration() {
        OpaqueTokenIntrospector introspector = wrap(Map.of(
            "iss", URI.create("https://auth.example.com"),
            "aud", List.of(ORDERS),
            "exp", NOW.plusSeconds(60)
        ));

        OAuth2AuthenticatedPrincipal principal =
            introspector.introspect("fake-test-token");

        assertNotNull(principal);
    }

    @Test
    void rejectsWrongAudience() {
        OpaqueTokenIntrospector introspector = wrap(Map.of(
            "iss", URI.create("https://auth.example.com"),
            "aud", List.of("https://api.example.com/payments"),
            "exp", NOW.plusSeconds(60)
        ));

        assertThrows(BadOpaqueTokenException.class,
            () -> introspector.introspect("fake-test-token"));
    }

    @Test
    void rejectsExpiredToken() {
        OpaqueTokenIntrospector introspector = wrap(Map.of(
            "iss", URI.create("https://auth.example.com"),
            "aud", List.of(ORDERS),
            "exp", NOW.minusSeconds(1)
        ));

        assertThrows(BadOpaqueTokenException.class,
            () -> introspector.introspect("fake-test-token"));
    }
}
~~~

**Test limitation:** the fake delegate above **does not check `active` and does not call the AS**. The goal is only to unit-test the policy wrapper, not to prove the Spring HTTP introspection integration is safe. This test requires the `OrdersTokenPolicyIntrospector` class from section 12 in the same test module/classpath.

### 21.2. Testing a Throwing Delegate

An additional test should verify that the wrapper **does not turn an AS outage into "invalid token"**:

~~~java
OpaqueTokenIntrospector failingDelegate = token -> {
    throw new OAuth2IntrospectionException("AS unavailable");
};

OpaqueTokenIntrospector introspector =
    new OrdersTokenPolicyIntrospector(
        failingDelegate,
        URI.create("https://auth.example.com"),
        "https://api.example.com/orders",
        Clock.systemUTC()
    );

assertThrows(OAuth2IntrospectionException.class,
    () -> introspector.introspect("fake-test-token"));
~~~

The example needs imports for `OAuth2IntrospectionException` and JUnit assertions, and only tests the wrapper's **exception propagation**. To test HTTP mapping, an integration test of the SecurityFilterChain/entry point is needed.

### 21.3. Testing with a Mock AS Endpoint

An integration test:

~~~text
Given:
  Orders RS uses client-id=orders-rs-introspection-test
  Mock AS registered caller=test ID + test secret

When:
  Send GET /api/orders/123 with Bearer fake-T1

Then:
  Mock AS receives HTTPS/HTTP test transport POST /introspect
  Request has caller credential correct for the mock AS
  Form contains token=fake-T1
  Response active=true, aud=Orders, scope=orders.read
  Orders endpoint proceeds to business ACL.
~~~

In tests, a mock server/isolated HTTP client can be used; **do not write Basic credentials or fake tokens as raw HTTP dumps into CI logs**. For production, proper TLS is required; local mock HTTP in tests is only acceptable when isolated and without real credentials.

## 22. Response Testing Matrix per RFC 7662 and Spring Security

| Test | Introspection Response/Scenario | Expected Outcome |
| --- | --- | --- |
| Properly typed active | `{"active":true}` and matching contract | Principal can be created |
| Inactive | `{"active":false}` | Do not create Authentication |
| String active | `{"active":"true"}` | Strict-contract test detects wrong type |
| Numeric active | `{"active":1}` | Do not authenticate |
| Null active | `{"active":null}` | Do not authenticate |
| Missing active | `{"scope":"orders.read"}` | Do not authenticate |
| Malformed JSON | Invalid JSON body | Fail closed |
| HTTP 200 but HTML | Wrong content contract | Do not create principal |
| AS 401 | Wrong RS credential | Do not treat token as revoked; report integration error |
| AS 403 | Caller not permitted to introspect | Fail closed |
| AS 429 | Rate limited | Bounded retry/backoff; do not grant permissions |
| AS 5xx | Outage | Fail closed per cache policy |
| Wrong TLS certificate | SSL verification fail | Do not disable certificate verification |
| AS redirect to foreign host | 302 different origin | Do not send token/Basic secret to untrusted origin |
| Unknown opaque token | AS returns inactive | Do not use token prefix as validation |
| Token revoked | AS returns inactive | Reject |
| Token expired yet AS returns active | `exp<=now` when contract requires it | Wrapper must reject |
| Missing exp | No `exp` | Per required-field policy; do not cache indefinitely |
| String exp | `"exp":"1893456000"` | Contracted normalization or reject |
| Milliseconds exp | 13-digit number instead of seconds | Do not auto-accept unrealistic lifetime |
| Exp overflow | NumericDate out of range | Do not crash, reject safely |
| Future nbf | `nbf>now` | Reject per policy |
| Future iat | `iat>now+skew` | Check consistency per contract |
| Single string audience | `aud="Orders"` | Normalize/check exactly |
| String array audience | `aud=["Orders","OrdersAdmin"]` | Accept Orders if matching expected |
| Wrong audience | `aud=["Payments"]` | Reject at Orders |
| Audience substring collision | `aud=["OrdersEvil"]` | Do not match with contains |
| Missing audience | No `aud` | Dedicated contract, do not default to all |
| Valid issuer | `iss=trusted` | May proceed with policy |
| Wrong issuer | `iss=attacker-AS` | Reject |
| Issuer prefix collision | `https://auth.example.com.evil` | Reject |
| Missing issuer when required | No `iss` | Reject per contract |
| Valid scope | `scope="orders.read"` | Has `SCOPE_orders.read` |
| Multi-value scope | `scope="orders.read orders.write"` | Map each authority accurately |
| Similar scope | `scope="orders.readonly"` | Does not have `SCOPE_orders.read` |
| Missing scope | No `scope` field | Do not auto-grant permissions |
| Normalized scope attribute | Collection instead of raw String | Code does not blindly cast `(String)` |
| Original token client_id differs from RS caller | `shop-web` vs `orders-rs-introspection` | Do not treat as an error |
| Client_credentials missing username | No `username` | Service-type token handled per policy |
| Duplicate sub across issuers | `user-42` at AS-A and AS-B | Identity includes issuer/tenant |
| Unknown custom role | `roles=["SUPERUSER"]` | Do not auto-grant admin permissions |
| Allowlisted custom role | `permissions=["ORDER_EXPORT"]` | Map approved permission |
| DPoP cnf present, proof missing | `cnf.jkt` but plain Bearer request | Reject if binding is required |
| DPoP key mismatch | Proof K2, token bound to K1 | Reject |
| mTLS cert mismatch | `cnf.x5t#S256` does not match peer | Reject |
| Revocation cache TTL | AS revoked, positive cache still has TTL | Measure propagation and do not exceed SLO |
| Cache beyond exp | Entry TTL > token expiry | Do not accept |
| Cross-audience cache | Orders result reused at Payments | Do not accept |
| Stale cache after revoke event | Old response arrives after invalidation | Do not re-cache old active state |
| Async/timeout | AS does not respond in time | Fail closed, bounded timeout |
| HTTP error translation | AS outage | Do not report invalid token semantically wrongly |
| Raw token in logs | HTTP/exception/trace captures | Do not log token/Basic secret/response |
| Unauthorized RS caller | Wrong introspection credential | AS does not leak metadata |
| ACL failed after authentication | User does not own order | Deny 403/404 per policy |
| Servlet/Reactive mismatch | WebFlux uses blocking introspector | Test detects blocking/event-loop problem |

**Test priorities:** inactive responses, issuer/audience, exp, scope mapping, caller-auth failures, cache revocation, malformed JSON, and sender-constrained bindings. These cases catch "JSON parsed successfully yet still authenticated wrongly" bugs.

## 23. Troubleshooting: Symptoms, Causes, and How to Verify

### 23.1. Every Token Returns 401 After Deployment

Do not immediately conclude that all access tokens have expired.

**Check in order:**

1. Is the AS returning HTTP 401/403 **when the RS calls introspection**?
2. Does `introspection-uri` belong to the right AS/environment?
3. Are the RS's `client-id`/`client-secret` still valid per AS registration?
4. Do the TLS truststore/SNI/hostname match?
5. Does the AS response truly have `active:false` or another HTTP error?
6. Does the token being tested have the right issuer/audience/scope for the RS?
7. Is a custom wrapper expecting `exp` as `Long` while the delegate returns `Instant`?
8. Is an instance/region running stale configuration after rotation?

**Do not enable HTTP wire logging that prints Basic secrets/tokens** in production to diagnose. Use sanitized status/reason codes and fake test tokens in an isolated environment.

### 23.2. HTTP 200 from AS Yet Spring Still Returns 401

Valid causes:

- `active:false` in JSON.
- `active` missing or malformed JSON.
- Custom issuer/audience/expiry validator rejected it.
- AS returned `active:true` but time data violated contract.
- Bound token missing request-level proof/cert when required by policy.
- Framework converter/exception encountered a data type error.

**Looking at HTTP status alone is not enough.** Check scrubbed results and contract field types without writing raw tokens to logs.

### 23.3. Spring Returns 403 Even Though the Token Is Active

Possibilities:

- Missing `SCOPE_orders.read`, scope string has different characters or wrong prefix.
- `hasRole(...)` was used when the token only has `SCOPE_*` authorities.
- Business ACL denied the user/tenant/record.
- Method Security differs from route-level rules.
- Custom authority mapper accidentally dropped scopes or attached the wrong prefix.

**403 is not necessarily an introspection failure.** Verify that Authentication was created and which condition the route/business policy is enforcing; log reason codes without dumping the full principal.

### 23.4. `ClassCastException` on `getAttribute("exp")`

Spring may normalize `exp` into `Instant`, while the code wrote:

~~~java
Long exp = principal.getAttribute("exp");
~~~

This is unsafe if the runtime attribute is `Instant`. Use accessors/types according to the version, or a tested converter. **Do not "fix" it by calling `toString()` and parsing unconditionally**, as malformed claims can cause errors or falsely pass.

### 23.5. Scope Response Is a String, Principal Attribute Is a List

If the AS response is:

~~~json
{"active": true, "scope": "orders.read orders.write"}
~~~

but `principal.getAttribute("scope")` returns `List<String>`, that may be **intentional normalization** by Spring, not the AS returning wrong JSON.

Downstream intent is usually to check `principal.getAuthorities()` or type-aware attributes. Do not tie code to the **raw wire JSON structure** when the interface returns a **normalized domain object**.

### 23.6. A Revocation Still Allows a Few 200 Requests

Check:

- Does the RS have a positive introspection cache?
- Does the gateway/service mesh have an authentication cache?
- Did the hard TTL exceed `exp` or did sliding extension occur?
- Have invalidation events reached all pods/regions?
- Does an AS replica have stale token state or a restore rollback?

Do not merely speed up `OpaqueTokenIntrospector` to fix revocation lag; the issue is usually **cache state propagation**.

### 23.7. AS `active=true` Yet Missing `aud`

If the API requires audience checking, inspect the **AS–RS contract**. An AS may perform caller-aware filtering and guarantee `active:true` only when the token belongs to the RS caller, but if that is **not proven**, the RS must require `aud` metadata or reject.

**Do not assume every token from the same issuer can be used at every RS.**

### 23.8. Is Introspecting a JWT Different from an Opaque Token?

RFC 7662 **can introspect structured tokens such as JWTs as well**, not just opaque strings. However:

- If the RS only uses introspection, the AS remains the source of state/token metadata in this flow.
- If the RS both verifies JWT signatures/claims locally and introspects, you must define **rules for merging results**, issuer/audience consistency, and revocation behavior.
- Do not parse a JWT payload from an opaque token just because it has dots or a familiar prefix.
- Do not replace caller authentication/AS authorization with an unverified JWT header/payload.

**Token format** and **how the RS verifies a token** are two related choices, not identical ones.

### 23.9. Troubleshooting Summary by Layer

| Symptom | Layer to Investigate First |
| --- | --- |
| AS HTTP 401/403 | RS introspection client authentication/authorization |
| AS HTTP 200 + inactive | Token state/AS policy |
| AS HTTP 200 + active yet RS 401 | Claims conversion/token-level policy |
| RS 403 with authenticated principal | Scope/method/ACL policy |
| AS timeout/TLS | Network/AS availability, truststore |
| Runtime type error | Spring version/claim normalization |
| Stale cache after revoke | TTL/invalidation/replication |
| DPoP-bound token accepted as Bearer | Binding validation integration |

## 24. Production Checklist: Reading Introspection Responses Correctly and Safely

### 24.1. RS–AS Connection and Response Contract

1. **AS trust:** Is `introspection-uri` taken from trusted configuration, not from input/token prefixes?
2. **Caller authentication:** Does the RS have a client ID and secret/cert/key matching the method supported by the AS?
3. **Caller authorization:** Does the AS restrict introspection by issuer/audience/tenant or appropriate resource policy?
4. **TLS:** Does the connection use TLS, verify hostname/certificate, and avoid forwarding secrets across unexpected redirects?
5. **POST form:** Is the token sent per the RFC 7662 contract, without putting secrets in the URL?
6. **HTTP status:** Does it distinguish AS HTTP 200 from HTTP 401/403/429/5xx and timeouts?
7. **Boolean active:** Is Authentication granted only on trustworthy `active:true`, not based on HTTP 200?
8. **Inactive privacy:** Does the AS avoid returning excess metadata when `active:false`?
9. **Malformed response:** Is invalid JSON/wrong types/missing required claims prevented from being silently accepted?
10. **Contract:** Is it clearly documented which claims are required for this RS even if RFC 7662 marks them optional?

### 24.2. Claims and Authorities

11. **Issuer:** Is `iss` compared against expected issuer from configuration, not domain `startsWith`?
12. **Audience:** Does `aud` contain the exact expected resource, matched on full values rather than substrings?
13. **Time:** Are `exp/iat/nbf` properly understood as NumericDate seconds and type-converted to `Instant`?
14. **Expiry:** Are tokens with `now >= exp` rejected even if the response/cached data is still true?
15. **Scope mapping:** Is `scope` mapped accurately to `SCOPE_*` authorities, without misusing `ROLE_*`?
16. **Scope missing:** Are permissions withheld rather than auto-granted when required scopes are missing?
17. **Custom claims:** Are roles/permissions allowlisted and taken only from a verified principal?
18. **Principal identity:** Is `sub` interpreted within issuer/tenant context, without using username as a permanent key?
19. **Client identity:** Is the token's `client_id` kept distinct from the RS's ID when calling introspection?
20. **Machine tokens:** Are `username`/human `sub` not required for every service token unless required by contract?
21. **Token type/binding:** Do DPoP/mTLS sender constraints have separate request-level validation, rather than treating `cnf` as sufficient?
22. **Business authorization:** Are ACL/tenant/owner checked beyond `active` and scope?

### 24.3. Spring Security Integration

23. **Interface:** Does the custom class implement `OpaqueTokenIntrospector` or its reactive counterpart for the stack?
24. **Delegate:** Does it use an AS-backed introspector or verified token store as the source of trust?
25. **Contract of return:** Must invalid tokens throw an error rather than returning an anonymous principal to "salvage" a request?
26. **Auto-config:** Is the custom bean prevented from being accidentally bypassed by another bean/filter chain?
27. **Normalization:** Does code avoid assuming raw JSON types for `scope, exp, aud, iss` when reading principal attributes?
28. **Authorities:** Does a custom mapper preserve/narrow permissions intentionally without granting arbitrary roles?
29. **SecurityContext:** Do controllers only read the verified principal on protected routes?
30. **Servlet/Reactive:** Is a blocking introspector avoided on the WebFlux event-loop?
31. **Version:** Have builder/converter/exception mapping APIs been checked against the deployed Spring Security version?

### 24.4. Cache, Errors, Privacy, and Operations

32. **Positive cache:** Is the hard TTL valid, not exceeding `exp`, and not extended indefinitely during an AS outage?
33. **Caller context:** Is the cache partitioned by issuer/RS/audience/tenant if required by policy?
34. **Revocation:** Is visibility lag from AS to RS/caches measured and meeting the SLO?
35. **Negative cache:** Are AS 401/500/timeouts prevented from being recorded as `active:false` with a long TTL?
36. **Fail closed:** When no trustworthy verification result is available, is Authentication denied?
37. **Error mapping:** Can clients distinguish invalid tokens from verification service unavailability per contract?
38. **Timeout/retry:** Does AS introspection have a deadline, bounded retries, and error-appropriate circuit breakers?
39. **Monitoring:** Are AS HTTP status, active/inactive, policy rejects, cache hits, and latency measured separately?
40. **Logging:** Are raw tokens, Basic secrets, form bodies, raw introspection responses, and full principal attributes kept out of logs?
41. **PII minimization:** Are `sub/username/aud/scope` and private data retained only when truly necessary?
42. **Testing:** Are there wrapper unit tests, mock AS integration tests, and negative tests matching production paths?
43. **Incident:** When a secret/opaque token leaks, are revocation/rotation and RS cache propagation checks in place?
44. **Ownership:** Are there owners for the AS contract, Spring config, credential rotation, mappers, and cache policy?

## 25. Conclusion

**Parsing an introspection response** is not just parsing JSON and setting `authenticated=true`. It is turning **an AS-authenticated and authorized result** into a principal/authorities that can be used **with the right semantics** at the Resource Server.

Key principles:

- **HTTP 200 ≠ valid token.** Only `active:true` from a trusted source can be the first step of authentication; `active:false`, even with HTTP 200, must still reject the token.
- **`OpaqueTokenIntrospector` returns `OAuth2AuthenticatedPrincipal` once the token is verified**. In Spring, `scope` is usually mapped to `SCOPE_*` authorities and principal attributes may be type-normalized.
- **`aud`, `iss`, `exp`, and binding metadata** must be verified per the AS–RS contract when required; an RFC optional field is not a license to leave trust boundaries empty.
- **Authentication differs from authorization.** An active token with scopes does not allow a user to read/modify another tenant's records; business ACLs are required.
- **AS 401/timeout ≠ `active:false`**. A caller credential or network error must fail closed and be diagnosed as a verification error, not misreported as token revoked.
- **Caching does not extend token lifetime**. Hard TTL must not exceed `exp`, with a revocation/invalidation strategy and without using one RS's result to authorize another RS.
- **Do not log tokens and metadata indiscriminately**. Use event categories, request IDs, latency, verified outcomes, and bounded retention.

A correct implementation can be described by the chain:

~~~text
Trusted AS response
    -> active=true và claim types hợp lệ
    -> issuer/audience/time/binding đúng
    -> principal + authorities đã được xác minh
    -> route/method scopes đúng
    -> ACL cho đối tượng/tenant cụ thể
    -> allow/deny với audit tối thiểu
~~~

This is the foundation for using opaque access tokens **safely, revocably, observably, and with appropriate fault tolerance** in Spring Boot applications.

## Standards and References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): request/response, `active`, optional claims, caller errors, and caching.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization grants, client authentication, access/refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer transport, `invalid_token`, `insufficient_scope`, and HTTP challenges.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): NumericDate, `aud`/`iss`/`sub`/`exp` to understand claim conventions.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens and effect.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound `cnf.x5t#S256` and how to verify.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`/proof binding/replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): security guidance, token theft/revocation/grant handling.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, default behavior, scope mapping, customizing authorities.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): `introspect(String)` interface and principal return contract.
- [Spring Security — Reactive OAuth 2.0 Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector` and WebFlux.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): properties, YAML, environment variables, and secure environment-specific configuration.
