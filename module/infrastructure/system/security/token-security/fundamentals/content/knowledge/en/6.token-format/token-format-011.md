# Strict parsers and invalid input

## 1. Why is a token parser a security boundary?

An API receiving access tokens from clients over HTTP is ingesting **externally controlled data**. A token may be truncated, malformed, contain ambiguous JSON, declare disallowed algorithms, or attempt to make components interpret it differently. If the parser is permissive, a token rejected by one layer may be accepted by another; worse, the application might authorize requests using unverified claims.

In the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, this lesson belongs to the **Token format** chapter and focuses on the principle:

> **Parse strictly to accept a single unambiguous representation; verify cryptography and trust context before trusting claims; reject on error or ambiguity.**

For example, `orders-api` accepts OAuth 2.0 JWT access tokens signed with RS256 from `https://auth.example.test`, audience `orders-api`. A client sends:

~~~text
Authorization: Bearer eyJhbGciOiJSUzI1NiIsInR5cCI6ImF0K2p3dCJ9.eyJ...<payload>...<signature>
~~~

A string looking like a JWT **does not prove** a valid signature, trusted issuer, valid audience, unexpired lifetime, or sufficient scope. Keep these stages distinct:

| Stage | Question | Action on failure |
| --- | --- | --- |
| **Receive bearer credential** | Is the HTTP header in the right place, using the right scheme, non-duplicated, and within size limits? | Reject ambiguous or malformed request |
| **Structural parse** | Does the token match the agreed format? Are Base64url, UTF-8, JSON, JWS/JWE valid? | Reject malformed token |
| **Key & cryptographic check** | Are issuer, algorithm, and key trusted? Does the signature or authenticated encryption pass? | Reject unauthenticated token |
| **Claims/profile validation** | Do `iss`, `aud`, `exp`, `nbf`, `typ`, data types, and token kind match the contract? | Reject unsuitable token |
| **Authorize request** | Do scope/roles, tenant, and record ownership permit the operation? | Reject unauthorized operation |

**Successful parsing does not mean a valid token; a valid token does not mean the request is authorized.** These are two separate boundaries between authentication and authorization.

### Learning objectives

After this lesson, you can:

1. Identify invalid inputs in HTTP Bearer headers, JWT Compact Serialization, and JSON claims.
2. Distinguish JWT/JWS/JWE verification from opaque-token introspection.
3. Enforce strict rules on size, data types, algorithms, issuer, audience, and key selection.
4. Explain **duplicate claims**, **algorithm confusion**, **token confusion**, **parser differentials**, and **denial of service**.
5. Write negative test suites and configure Java/Spring Security to reject invalid tokens without leaking credentials.

## 2. Define the contract before writing a parser

A safe parser does not guess arbitrary formats. The resource server needs an **explicit input contract** with the authorization server (AS):

| Contract component | Example for `orders-api` | If left unspecified |
| --- | --- | --- |
| Usage mechanism | `Authorization: Bearer <access_token>` | Multiple token sources get mixed |
| Access token format | Compact JWS JWT **or** opaque/introspection, preconfigured | Clients force the API to switch parsers via string shape |
| Trusted issuer | `https://auth.example.test` | Trusts tokens from other AS instances |
| Accepted signing algorithm | RS256 by agreement | Token dictates `alg` dynamically |
| JWKS or introspection | Trusted endpoint from deployment / verified metadata | SSRF, fetching keys from attacker-chosen servers |
| Token kind | OAuth access token, e.g., JWT profile `typ: at+jwt` | ID tokens or client assertions accepted by mistake |
| Audience | `orders-api` | Token issued for `billing-api` replayed here |
| Claims and bounds | String `iss`, NumericDate `exp`, string/array `aud`, `scope` per AS profile | Parser coerces types silently or drops permissions |
| Resource limits | Header/token sizes, JSON depth, key count, and timeouts | Abnormally huge tokens exhaust CPU/RAM |

If an API supports only signed JWTs, five-segment JWE tokens must be rejected unless **explicitly configured** to support JWE. If an API uses opaque tokens, **never split strings on dots to guess JWTs**. An opaque token only has meaning to the agreed AS/introspection endpoint; an opaque string can still contain characters resembling a JWT.

In multi-issuer systems, clients may supply an unverified `iss` as a *hint* to select an entry **from a configured allowlist**. Never turn an untrusted `iss` into an arbitrary URL to call or dynamically construct trust configurations. Once a candidate is chosen, verify signature, issuer, and audience accordingly.

## 3. First boundary: HTTP Authorization

For OAuth 2.0 bearer access tokens, the standard and recommended transport is the header:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

RFC 6750 defines the bearer authorization scheme; tokens in the header use `b64token` syntax, which **does not assert** the content is a Base64-encoded JWT. HTTP parsing should follow the protocol:

1. Accept tokens only from configured channels. Normally accept only `Authorization`, without automatically searching query strings, cookies, or form bodies.
2. If multiple `Authorization` headers, multiple credentials inside one header, or tokens across multiple locations appear, reject for ambiguity. Gateways and applications must handle this consistently.
3. Verify the exact `Bearer` scheme (HTTP schemes are case-insensitive), separator, and token syntax per RFC 6750. Never silently prepend `Bearer` if the client omitted it.
4. Enforce size limits at edge/proxy and application layers before parsing or calling the AS.
5. Never log raw headers on error; never send bearer tokens to client-supplied URLs.

Input examples:

| Input | Issue | Expected outcome |
| --- | --- | --- |
| `Authorization: Bearer abc123` | Valid bearer syntax; actual token still requires verification | Proceed to token verification |
| `Authorization: Basic abc123` | Wrong scheme for bearer API | Do not treat as bearer |
| `Authorization: Bearer` | Missing token | Reject |
| `Authorization: Bearer abc, Bearer xyz` | Multiple credentials crammed into one header | Reject; never pick one arbitrarily |
| Two distinct `Authorization` headers | Divergent interpretation between proxy and backend | Reject at ingestion boundary |
| `GET /orders?access_token=abc` | Query tokens leak easily in URLs | Unsupported unless special contract and risk controls exist |
| Massive header | Consumes memory/CPU or hits infrastructure caps | Block early per configured limits |

HTTP permits certain valid whitespace variations; **strict parsing never means violating specifications**. For example, RFC 6750 specifies one or more spaces (`1*SP`) after the scheme; decoders should use standards-compliant HTTP/OAuth libraries with fixed ambiguity policies rather than custom regexes that diverge from gateways.

### 3.1. Beware request smuggling and inconsistencies

Requests often traverse CDN → reverse proxy → gateway → Java app. If the gateway inspects the first `Authorization` value while the backend consumes the last, the system checks one token yet authorizes under another identity. Every layer must forward headers consistently, strip client-spoofed identity headers, and reject requests with duplicate or malformed credentials.

This problem is never solved by scanning `Authorization`, `X-Auth-Token`, cookies, and query parameters and "picking whichever appears first". **More credential sources increase parser differential exposure.**

## 4. Distinguishing JWT, JWS, JWE, and opaque tokens

A JWT can be protected by a JWS signature/MAC or by JWE authenticated encryption. Standard compact JWS tokens have **three segments** separated by dots:

~~~text
BASE64URL(UTF8(JWS Protected Header))
.
BASE64URL(JWS Payload)
.
BASE64URL(JWS Signature)
~~~

Compact JWE typically has **five segments** (protected header, encrypted key, initialization vector, ciphertext, authentication tag). **Counting segments is merely a syntactic precheck for a known profile**, not proof of trustworthiness. JWS/JWE also define JSON Serialization, and nested JWTs require multi-layer checks; support them only when explicitly specified in the API contract.

~~~mermaid
flowchart TD
    T["Credential extracted from HTTP request"] --> C{"API token contract"}
    C -->|"Compact JWS JWT"| S{"Valid 3 segments / base64url / JSON?"}
    C -->|"Opaque"| I["Send to trusted introspection endpoint"]
    C -->|"Supported compact JWE"| E["Parse 5 segments, authenticate and decrypt JWE"]
    S -->|"No"| REJ["Reject"]
    S -->|"Yes"| SIG["Verify signature with trusted key"]
    E --> NEST["Check nested token/profile if present"]
    SIG --> CLAIMS["Validate claims and context"]
    NEST --> CLAIMS
    I --> ACTIVE["Verify active and policy from AS"]
    CLAIMS --> AUTHZ["Authorize by scope and resource"]
    ACTIVE --> AUTHZ
~~~

**Never fall back silently:** if a JWT fails signature verification, do not retry treating the same string as an opaque token to "rescue" authentication, unless the architecture explicitly binds trust sources and prevents bypasses. When an API supports multiple token profiles, profile selection must be deterministic—never allowing unverified fields to widen algorithms, issuers, or endpoints.

### 4.1. Base64url differs from standard Base64

Compact JWS segments use Base64url (RFC 7515/RFC 4648): characters `A-Z`, `a-z`, `0-9`, `-`, `_`; compact JWS encoding **has no `=` padding**. Never strip invalid characters, swap `+`/`/` to `-`/`_`, or silently trim strings to coerce bad inputs into acceptance.

Examples that should be rejected under standard compact JWS contracts:

~~~text
abc.def                    # Missing signature segment
abc.def.ghi.jkl            # Too many segments
abc.def+.ghi               # Payload contains '+' instead of base64url
abc.def=.ghi               # Padding invalid for compact encoding
abc..ghi                   # Empty payload unsuitable for JWT profile
abc.def.ghi%2F             # Percent-encoding present inside token
~~~

In general JWS, the signature segment can be empty in special cases like unsecured JWS; **signature-protected JWT access tokens must reject `alg: none` and empty signatures**. The checks above are representational preflights, not replacements for JSON and signature verification.

Each decoding layer should run **at most once** per protocol rules. "Decode until it works" creates library discrepancies. For example, `%2E` must not turn into a dot changing JWT segment counts, and invalid Base64 characters must not be stripped away before proceeding.

### 4.2. Preserve signed data verbatim

In JWS, the signature binds to the **exact byte sequence** of the specified signing input, not a "prettified" JSON object. Never parse JSON and re-stringify it, normalize Unicode, sort keys, or alter whitespace prior to verification. Two JSON texts with identical application meaning can have **different bytes**, producing different signatures.

Use a vetted JOSE library to verify the original compact JWS. Applications may decode unverified headers to read `alg`/`kid` for selecting keys inside a trust configuration, yet **must never treat unverified headers or payloads as authorization data**.

### 4.3. Variants not to accept by default

RFC 7797 defines JWS with unencoded payloads (`"b64": false`), yet **JWT prohibits `b64=false`** under that specification. JWT access tokens must reject this option rather than switching to specialized parsers based on `b64`. JWS extension headers listed in `crit` must be understood and processed properly by the library; reject if any critical extension is unsupported.

When a system intentionally supports JWE, verify key management algorithm `alg` and content encryption algorithm `enc` against allowlists, verify authentication tags, and then validate the inner token layer. **Successful decryption does not automatically equal valid access rights.**

## 5. JSON parser: syntactically valid input can still be ambiguous

JWS protected headers and JWT claims are JSON objects. Even with a valid digital signature, parsers can produce inconsistent results if components handle edge cases differently.

### 5.1. Duplicate JSON members and duplicate claims

Consider this payload:

~~~json
{
  "iss": "https://auth.example.test",
  "aud": "orders-api",
  "scope": "orders.read",
  "scope": "orders.admin",
  "exp": 1795400300
}
~~~

This JSON has **duplicate field names**. One parser may retain the first value while another retains the last. RFC 7519 permits JWT parsers to reject duplicate claim names **or** retain the last occurrence per specific JSON parser rules; for systems requiring consistency and security, **rejecting duplicate names completely** is strongly recommended by API policy.

The problem worsens with Unicode-escaped key names:

~~~json
{
  "iss": "https://auth.example.test",
  "\u0069ss": "https://attacker.example.test"
}
~~~

After unescaping, both names resolve to `iss`. Duplicate detection must compare **field names after JSON unescaping**, not raw source bytes. Apply the same policy to both protected headers (such as `alg`/`kid`) and payload claims; if an upstream layer and downstream layer read different values, parser differentials arise.

### 5.2. UTF-8, Unicode, and standard JSON

- JSON in JWT must use **UTF-8** per JOSE/JWT. Reject invalid UTF-8 byte sequences rather than substituting the replacement character (`U+FFFD`) and continuing.
- Do not silently allow JavaScript comments, trailing commas, `NaN`, `Infinity`, single quotes, or JSON5 variants when the profile requires strict standard JSON.
- When processing Unicode escapes, reject unpaired/invalid surrogates and preserve defined semantics.
- Never silently strip control characters, BOMs, or internal whitespace to turn invalid tokens valid; libraries must enforce crisp per-layer contracts.
- Security identifiers like `iss`, `aud`, `sub`, and `client_id` must not be trimmed, lowercased, double-URL-decoded, or arbitrarily Unicode-normalized before matching.

For instance, `https://auth.example.test` and `https://AUTH.example.test/` may look similar to certain URL handlers, yet JWT `iss` checks require matching **the exact configured issuer value** per the token profile's comparison semantics. Never strip trailing `/` or fold case for "approximate matching".

### 5.3. Checking claim data types

JSON can parse cleanly while still **violating the schema** required by the API:

~~~json
{
  "iss": 123,
  "aud": {"value": "orders-api"},
  "scope": ["orders.read"],
  "exp": "1795400300",
  "nbf": true
}
~~~

Under this example contract: `iss` must be a string; `aud` a string or array of strings; `exp`/`nbf` NumericDate JSON numbers; `scope` a space-delimited string per profile. Never coerce `"1795400300"` to a number, `true` to `1`, or objects to strings. If an AS emits array-based `scp`, **configure that profile explicitly** rather than guessing on unknown tokens.

Under the JWT spec, **NumericDate** is seconds since the Unix epoch and is not restricted to integers across all profiles. Validators must handle finite numbers, sensible time bounds, and library overflow limits; if an AS contract mandates integer seconds, that is an **additional profile constraint**, not a claim that JWT forbids fractional seconds everywhere.

Error cases to block: numbers large enough to overflow, anomalous negative timestamps per policy, `exp` in the past, `nbf` far in the future, empty `aud`, wrong `iss`, or wrong `sub` type. Allow only bounded configured clock skew, never an unlimited acceptance window.

### 5.4. Audience, scope, and identity require semantic matching

Checks to enforce:

- `aud` may be a string or array of strings per JWT; require **the API's exact audience value to appear**, never `contains("orders")` or `startsWith`.
- OAuth `scope` is typically a space-delimited string of scopes; split per contract and match **exact complete scopes**. `orders.readonly` is not equivalent to `orders.read`.
- `sub`, `client_id`, and `tenant_id` need consistent types and contracts; never assign a default subject if missing.
- `roles` or `groups`, if used by the AS, are profile-specific authorization data; never assume every JWT carries them.
- Always check permissions on actual resources/tenants; a token with `scope: orders.read` does not grant access to another tenant's orders.

Data types and string matching are part of **security policy**, not merely mapping JSON into Java objects.

## 6. JOSE header: alg, kid, and URLs are untrusted input

An illustrative JWS JWT header:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "key-rotation-2026-11"
}
~~~

Headers assist libraries in locating keys, yet before signature verification succeeds, every field is **untrusted input**.

### 6.1. Algorithm confusion

Never take `alg` from the token and permit arbitrary algorithms. Allow only the list of algorithms configured for the issuer and token profile, e.g., RS256. Reject `alg: none` and prevent HS256 from being verified using bytes that are actually an RSA public key. Never allow symmetric and asymmetric algorithms to share key material.

### 6.2. kid only selects a key in the trust store

`kid` is a **key selection hint**, not a URL, file path, SQL snippet, or proof of trust. A token containing:

~~~json
{
  "alg": "RS256",
  "kid": "../../private/keys/backup.pem",
  "jku": "https://untrusted.example/keys.json"
}
~~~

must never cause the API to read local files, build dynamic SQL queries, or fetch arbitrary JWKS documents. Look up `kid` solely within the approved issuer's trusted key set; bound `kid` size/characters and rate-limit JWKS refreshes on unknown keys.

### 6.3. jku, x5u, x5c, and crit

- `jku`/`x5u` can point to key/certificate URLs. **Never fetch token-supplied URLs**; this invites SSRF, data exfiltration, or trust hijacking. Key sources must come from trusted configuration/metadata.
- `x5c` can carry a certificate chain. Embedded certificates **are not automatically trusted**; if allowed by a profile, validate the full chain against proper trust anchors.
- `crit` lists critical extension headers that must be understood. Reject any unsupported critical extension rather than ignoring it.
- `typ` distinguishes JWT access tokens from ID tokens or other tokens; verify the exact profile agreed by AS and RS rather than treating `"JWT"` alone as sufficient.

**Desired outcome:** even when an attacker controls `kid`, `alg`, `jku`, or `iss` in a token, they cannot introduce new trust anchors or force the resource server to bypass signatures or audience checks.

## 7. Invalid input and Denial-of-Service (DoS) protection

Token parsers sit on the critical path of **every authenticated request**. Malformed tokens may not escalate privileges yet can still degrade service if they force excessive CPU, RAM, network connections, or logging. Enforcing limits before expensive decoding is essential.

| Anomalous input | Risk | Required control |
| --- | --- | --- |
| Multi-MB Bearer header | Large memory allocations, congested request queues | Bound headers at proxy/gateway and application |
| Huge Base64url segment | Oversized decoded output and JSON objects | Check total token and per-segment sizes before decoding |
| Thousands of nested JSON levels | Deep parser recursion, stack overflow / high CPU | Max nesting depth, max document size |
| Abnormally long `aud` or `scope` arrays | Expensive allocation and authorization loops | Cap element counts per contract |
| Continuously changing `kid` values | Repeated JWKS refreshes hammering the AS | Per-issuer caching, refresh rate limits, and proper negative caching |
| `jku` pointing to internal IP/metadata service | SSRF if library auto-fetches | Never fetch token URLs; pin trusted endpoints |
| Huge JSON numbers like `1e999999` | Numeric overflow or slow parsing | Bounded numeric parsing; reject out-of-range values |
| Missing/wrong claim types or duplicates | Cross-tier permission mismatches | Strict JSON parser, schema validation |
| Floods of bad signatures | CPU spent verifying and logging | Rate limiting, aggregated metrics, never log raw tokens |
| Slow or hanging introspection | Thread/connection pool exhaustion | Timeouts, concurrency caps, circuit breakers, fail closed |

Concrete limits are **system-specific decisions**, with no single universal number for every JWT. For APIs using compact JWTs, teams might cap tokens at a few KB or tens of KB matching the real token profile; test the largest valid token before locking caps to avoid breaking legitimate credentials. Enforce consistent caps across gateway and application with proper error responses.

### 7.1. Prevent parsers and verifiers from making arbitrary network calls

A JWT verifier may need to fetch JWKS over HTTPS, yet **the JWKS URL must come from trusted issuer configuration**, never from an attacker-supplied `jku`. If no key matches `kid`:

1. Check the cached JWKS for that specific issuer and matching algorithm/key type.
2. If policy allows, refresh JWKS from the pinned endpoint under rate limits.
3. If the key is still missing or the request fails, reject the token.

Never trigger unbounded JWKS refreshes on every unknown `kid`; attackers can flood requests with random `kid` values. Partition caches by issuer; never share a global `kid` namespace across multiple ASes.

### 7.2. Do not leak data in error reporting

Client-facing messages should state only that credentials are invalid or insufficient. Internal logs can record **generic reason codes** such as `INVALID_BASE64URL`, `UNSUPPORTED_ALG`, or `INVALID_AUDIENCE`, along with request ID, *verified* issuer, endpoint, and timestamp. Never log full JWTs, bearer headers, personal claims, or private keys.

Never expose parser stack traces or raw decoded data to clients. Aside from disclosing internals, verbose errors containing tokens can land in APMs, queues, and log stores with broader access than the API itself.

## 8. Distinguishing strict parser from strict validator

A JWT that is completely valid JSON and JWS may still be barred from accessing the API. Example:

~~~json
{
  "iss": "https://auth.example.test",
  "aud": "billing-api",
  "scope": "orders.read",
  "iat": 1795400000,
  "exp": 1795400300
}
~~~

This token can carry a valid signature from a trusted issuer, yet **its audience is `billing-api`**, so `orders-api` must reject it. Conversely, a payload with `aud: orders-api` yet malformed JSON must also be rejected immediately.

A safe pipeline looks like this:

~~~mermaid
flowchart TD
    A["Request with bearer credential"] --> B{"Single valid credential source?"}
    B -->|"No"| R["Reject"]
    B -->|"Yes"| C{"Size and format limits met?"}
    C -->|"No"| R
    C -->|"Yes"| D{"Select profile from RS config"}
    D --> J["JWT/JWS parser + JOSE verifier"]
    D --> O["Opaque token introspection"]
    J --> E{"Signature, issuer, typ, aud, exp valid?"}
    O --> F{"active, issuer/resource, scope valid?"}
    E -->|"No"| R
    F -->|"No"| R
    E -->|"Yes"| G["Authorize scope/tenant/object"]
    F -->|"Yes"| G
    G -->|"Authorized"| OK["Allow"]
    G -->|"Insufficient"| R
~~~

Key distinctions:

- **Parser** validates the defined wire representation and may produce typed structured data per schema.
- **Cryptographic verifier** checks signature, MAC, or authenticated encryption with trusted keys/algorithms.
- **Claims validator** checks issuer, audience, lifetime, profile, subject, and token-specific rules.
- **Authorization engine** evaluates actual permissions on the endpoint and data.

Applications must never Base64-decode a JWT payload to read `role=admin` and grant access before verification finishes. Even if a library inspects claims early to route issuer/key lookup, they remain **untrusted data** constrained strictly to verification selection.

### 8.1. Do opaque tokens need a JSON parser?

The resource server **neither needs nor should attempt to self-decode opaque tokens**. Instead, it sends the token string to the AS's configured introspection endpoint per RFC 7662. Introspection responses use their own JSON contract: at minimum a boolean `active` field, plus optional claims like `exp`, `aud`, `scope` depending on deployment.

Example:

~~~json
{
  "active": true,
  "client_id": "orders-worker",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "exp": 1795400300
}
~~~

If the response returns `"active": "true"` as a string, validators must not coerce it into a boolean. If the endpoint hits a network error, returns JSON missing required fields, or fails TLS server validation, never treat it as `active: true`. An `active: false` response usually omits detailed claims; never interpret it as a token with empty permissions and let it into the API.

Introspection also requires protection against parser differentials and bounded response size/timeouts. The AS must be authoritative for the token, and audience/resource must be verified; **`active: true` alone is never a final authorization decision**.

### 8.2. Controlling token confusion

The same AS may issue:

| Credential type | Can be JWT? | Typical audience | Directly valid for resource API calls? |
| --- | --- | --- | --- |
| OAuth access token | Yes or opaque | Resource server/API | Yes, when valid and authorized |
| OIDC ID token | Yes | OAuth/OIDC client ID | Never substitutes for access token |
| OAuth refresh token | May be structured/opaque | Token endpoint/AS | No |
| JWT client assertion | Yes | Token endpoint/AS | No |
| Workload/STS assertion | Yes | STS/token exchange endpoint | Only if API explicitly supports a dedicated profile |

If an API checks only "validly signed by AS" without verifying `aud` and **token purpose**, attackers can replay an ID token or client assertion where only access tokens belong. With the RFC 9068 JWT access token profile, `typ: at+jwt` and profile-specific claims help mitigate confusion; however, enforce the validator rather than merely deserializing the header into an object.

## 9. Java and Spring Security example: use a verifier library, bound inputs

The examples below illustrate Spring Boot/Spring Security 6.x patterns; exact classes/imports and profile settings depend on your deployed version. **Never build custom JOSE/JWT parsers out of regexes and Base64 decoders instead of a verifier.** Use a JOSE library enforcing algorithm control, issuer/JWKS configuration, and custom validators.

### 9.1. JWT resource server with pinned issuer and audience

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

Configuring `issuer-uri` identifies the trusted AS. Depending on framework, it may enable JWKS discovery and standard claim checks. **Audience and access token purpose must still be enforced per API policy.**

Example bean configuration pinning JWKS URI from deployment contract, RS256 algorithm, and an audience validator:

~~~java
@Configuration
class TokenSecurityConfig {

    @Bean
    JwtDecoder jwtDecoder() {
        String issuer = "https://auth.example.test";
        String jwksUri = "https://auth.example.test/oauth2/jwks";

        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withJwkSetUri(jwksUri)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> standard =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            if (jwt.getAudience().contains("orders-api")) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                            "invalid_token",
                            "Access token has wrong audience",
                            null));
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(standard, audience));
        return decoder;
    }

    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/orders/**")
                .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll());
        http.oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

The `JwtDecoder` bean must match the exact JWT access token profile issued by the AS. This snippet **does not depict every profile check** such as `typ: at+jwt`, maximum JSON depth, or duplicate-member rejection in the underlying decoder. Choose a secure Nimbus/JOSE version, test tricky inputs, and add token-type, issuer/tenant-scope, and per-object authorization checks as required. By default `SCOPE_orders.read` checks only HTTP-layer scope; the backend must still verify the caller may read **that specific order**.

### 9.2. Pinning the bearer token source

Spring Security provides `DefaultBearerTokenResolver` to extract credentials per configuration. For APIs permitting bearer tokens solely in headers, state the policy explicitly:

~~~java
@Bean
BearerTokenResolver bearerTokenResolver() {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
    resolver.setAllowFormEncodedBodyParameter(false);
    resolver.setAllowUriQueryParameter(false);
    return resolver;
}
~~~

A resolver bean takes effect only when wired into your framework version's resource server configuration, e.g., via `oauth.bearerTokenResolver(bearerTokenResolver())`. Ensure the edge gateway also blocks duplicate Authorization headers and caps header sizes. If a proxy normalizes headers, test the full chain gateway → servlet container → Spring; a strict application parser cannot repair contradictions introduced upstream by a proxy.

### 9.3. Bounding length before entering the decoder

An additional safeguard is enforcing maximum header caps at the reverse proxy in front of the app. If using an application filter, the filter should check only **length and framework-permitted input syntax** prior to expensive parsing; rejections must go through designed 400/401 handlers without logging credentials.

Pseudocode showing control placement:

~~~text
ON REQUEST:
  if HTTP Authorization header count > 1:
      reject ambiguous request
  if Authorization header exceeds configured limit:
      reject oversized input
  token = standards_compliant_bearer_resolver(request)
  if token exists:
      validated = trusted_token_verifier.verify(token)
      principal = strict_claims_validator.check(validated)
      authorize(principal, request.resource, request.action)
  else:
      handle unauthenticated access according to route policy
~~~

Do not treat this pseudocode as a DIY library: JWS/JWE, Base64url, JSON, signatures, and introspection must be handled by vetted libraries. Any custom preflight check must align with RFCs and profiles to avoid rejecting valid inputs or missing ambiguous ones.

## 10. Negative test suite

Testing parsers with malformed inputs verifies **fail closed** behavior and narrows cross-environment discrepancies. Use test JWTs signed by test-environment keys with defined issuer/audience/scope. Never use production keys, and never paste real access tokens into test reports.

| ID | Test input | What to verify | Expected |
| --- | --- | --- | --- |
| N01 | Missing `Authorization` on protected endpoint | Missing credential | Reject unauthenticated request |
| N02 | Two `Authorization` headers | Ambiguous credential | Reject at edge/app |
| N03 | `Bearer` with no token | Bad syntax | Reject |
| N04 | Oversized JWT exceeding limit | DoS resistance | Reject before deep parsing |
| N05 | JWS with missing or extra segments | Invalid compact serialization | Reject |
| N06 | Base64url with `+`/`/`, percent escapes, wrong padding | Strict encoding | Reject per JWS compact profile |
| N07 | Header JSON with duplicate `alg` | Duplicate member | Reject |
| N08 | Payload containing `iss` and `\u0069ss` | Duplicate member after unescaping | Reject |
| N09 | Malformed JSON payload, bad UTF-8, trailing comma | Strict JSON/UTF-8 | Reject |
| N10 | `alg: none` or HS256 on RS256-only API | Algorithm allowlist | Reject |
| N11 | Unknown `kid` or `jku` pointing to internal IP | Source-of-key trust | Never fetch arbitrary URL; reject |
| N12 | Signature altered by one byte | Cryptographic validation | Reject |
| N13 | `iss` outside trusted list | Issuer pinning | Reject |
| N14 | `aud: billing-api` when API requires `orders-api` | Audience | Reject |
| N15 | String `exp`; object `aud`; boolean `nbf` | Strict claim types | Reject |
| N16 | Expired token or before `nbf` | Time validation | Reject |
| N17 | Validly signed ID token used as access token | Token purpose/profile | Reject |
| N18 | Valid token lacking `orders.write` scope | Authorization | Reject write operation |
| N19 | JWT with `b64: false` in JWT access token | Unsupported/forbidden profile | Reject |
| N20 | Five-segment JWE JWT sent to three-segment JWS-only API | Unsupported format | Reject |
| N21 | Introspection returning `"active": "true"` | No wrong type coercion | Reject |
| N22 | Introspection timeout/TLS error | Fail closed | Grant no access |
| N23 | Deeply nested JSON and huge `aud` array | Bound complexity | Reject per limits |
| N24 | Issuer A token using same `kid` as Issuer B | Key namespace | Never mix keys across issuers |

**Add positive tests too:** valid standard token, valid signature, right claims, sufficient scope; string and array `aud` when both are supported by profile; key rotation with old/new JWKS within valid window; valid HTTP whitespace variations. Negative tests without positive tests can "pass" on an API that simply rejects everything.

### 10.1. Assertions beyond HTTP status codes

For each negative test, also verify:

- Zero outbound requests to token-supplied `jku` URLs or untrusted hosts.
- No bearer tokens, secrets, or sensitive claims written to logs/telemetry.
- No business state mutations before authentication and authorization complete.
- Consistent error handling across gateway and app; never accepted at one tier while rejected at another.
- Latency and RAM/CPU stay bounded under oversized or malformed inputs.
- When JWKS/introspection fails, the system never defaults to accepting tokens.

Tests should distinguish **401/403** from operational failures like **503**: missing/invalid tokens normally yield 401 with `WWW-Authenticate` per RFC 6750; valid tokens lacking scope yield 403; AS outages warrant distinct operational handling, yet under no circumstances **allow access** without valid proof.

## 11. Three scenario exercises

### Scenario 1: Duplicate scope across two parsers

The gateway inspects a JSON payload seeing `"scope": "orders.read"` first. The backend's parser picks the last `scope` field `"orders.admin"`. The JWT is signed by a trusted issuer's key (e.g., buggy AS or validly signed test fixture). The backend grants different privileges from the gateway.

**Remediation:** never rely on unverified claims; align JSON parsers and schemas; **reject duplicate names** even when signatures validate. Harden the entire pipeline from gateway to backend.

### Scenario 2: Server loads key from path inside kid

A token carries `kid: ../../keys/test.pem` and `jku` pointing to an internal address. Code uses `kid` to build a filesystem path and fetches `jku` when the key is missing.

**Bug:** attacker turned untrusted metadata into filesystem/network operations. **Remediation:** select keys strictly from the approved issuer's JWKS; `kid` is an identifier inside the trust store, never a path/URL; rate-limit JWKS refreshes and handle unknown-key errors cleanly.

### Scenario 3: ID token accepted as access token

An OIDC client obtains a validly signed ID token with `aud = web-client` and `sub = alice`. The API verifies the signature and non-empty `sub`, then returns Alice's orders.

**Bug:** token confusion. The API ignored token purpose and audience. **Remediation:** accept only access tokens meant for `orders-api`, enforce the matching token profile, scope, and record-level permissions; reject ID tokens even with valid issuer and signature.

## 12. Practical implementation checklist

1. **Input contract:** Are HTTP Bearer channel, token kind, JWS/JWE/opaque, issuer, audience, and supported algorithms explicitly defined?
2. **Structural parser:** Are maintained JOSE/JSON libraries checking Base64url, UTF-8, segment counts, JSON duplicate members, and extension headers?
3. **Keys and trust origin:** Does `kid` select only from trusted issuer JWKS? Are arbitrary `jku`/`x5u`, `alg=none`, and algorithm confusion blocked?
4. **Schema and claims:** Are wrong data types, wrong `aud`, invalid `exp`/`nbf`, off-profile scopes, and wrong-purpose tokens rejected?
5. **Resource limits:** Are header/token sizes, JSON depth, array lengths, introspection timeouts, and JWKS refresh/retries bounded?
6. **HTTP chain:** Do gateway and backend handle duplicate Authorization headers and credential sources uniformly?
7. **Authorization:** Are scope/tenant/resource permissions checked **after** token verification?
8. **Observability and errors:** Do paths fail closed with proper 401/403 responses, safe metrics, and zero tokens in logs?
9. **Testing:** Are both negative and positive suites—plus cross-issuer and token-confusion cases—covered?

### Self-check questions

**Question 1.** Is a JWT with three segments that Base64url-decodes cleanly considered valid?

**Answer:** Not yet. Must validate JSON, JOSE header, signature against trusted keys/issuer, token profile, audience, lifetime, and business permissions.

**Question 2.** A JWT has duplicate `scope` claims; the final parser picks the last value. Should it be accepted?

**Answer:** RFC 7519 notes duplicate-handling possibilities, yet **the recommended strict policy is rejection** to prevent parser differentials; never base security decisions on ambiguous inputs.

**Question 3.** A token has an unknown `kid` and `jku` pointing to another URL. May that URL be fetched to check the signature?

**Answer:** No. Key sources must come from preconfigured/verified issuers; tokens have no authority to establish trust anchors.

**Question 4.** Should an opaque token containing three dots automatically be parsed as a JWT?

**Answer:** No. Format is defined by the AS/RS token contract; never infer trust or format from string characters alone.

**Question 5.** When introspection times out, should access proceed if the token returned `active: true` an hour ago?

**Answer:** No. Honor cached results only within a designed, valid policy TTL; an expired cache entry provides insufficient verification evidence.

## Reference standards

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): HTTP bearer syntax, `WWW-Authenticate`, and token leakage risks.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS serialization, protected headers, and signature validation.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): compact JWE, authenticated encryption, and token structure.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and `kid`.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims, duplicate claims, and NumericDate.
- [RFC 4648 — Base Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64url and encoding rules.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): JSON encoding and duplicate member considerations.
- [RFC 7797 — JWS Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797): `b64` and its usage restriction with JWT.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm confusion, cross-JWT confusion, input validation, and trust boundaries.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token profile and `typ`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque tokens and `active` state.

**Key takeaway:** Strict parsing rejects malformed, ambiguous, or dangerous token representations, yet it is only **the first layer**. A secure resource server must also verify signatures/trusted introspection origins, issuer, audience, lifetime, token profile, scope, and business permissions. Never salvage bad inputs by mutating strings, falling back to other parsers, fetching keys from token-declared URLs, or trusting unverified claims.
