# Validating Duplicate Header Names and Parameter Values

## 1. Context: One Header Name Can Carry Multiple Values

A Spring WebFlux API handles:

```http
GET /api/reports?tenant=red&report=42 HTTP/1.1
Host: api.example.com
Authorization: Bearer token-test-A
Accept: application/json
```

The Spring Security filter authenticates the bearer token, then the service verifies that the caller is permitted to view report 42 in tenant Red. But what happens when a client sends **two headers with the same name**, or **two query parameters with the same name**?

```http
GET /api/reports?tenant=red&tenant=blue&report=42 HTTP/1.1
Host: api.example.com
Authorization: Bearer token-test-A
authorization: Bearer token-test-B
Accept: application/json
```

If the API gateway picks the last value, a WebFilter picks the first value, and the service picks another variant, layers can make inconsistent decisions. Some headers allow multiple values by syntax; others **do not**. A `@RequestParam String tenant` often cannot adequately express the ambiguity when a query contains two `tenant` entries, whereas `MultiValueMap<String, String>` retains multiple values.

This lesson belongs to the **Firewall on Reactive** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, where learners implement HTTP and browser defenses in Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection across both Servlet and Reactive. The focus here is **validating duplicate header names, header names/values, and parameter values**, especially what `StrictServerWebExchangeFirewall` protects automatically and what rules **the application/HTTP server/proxy must actively add**.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **duplicate header names**, **invalid header names**, **invalid header values**, and **repeated query parameters**.
2. Explain why HTTP header names are **case-insensitive**, whereas multi-value semantics depend on each field's definition.
3. State the exact defaults of `StrictServerWebExchangeFirewall` for header names/values, parameter names, and **parameter values**.
4. Configure firewall predicates without disabling all default checks.
5. Add a WebFilter to enforce single-valued business fields such as bearer `Authorization` and query `tenant` when required by the architecture.
6. Identify WebFilter limitations regarding `Content-Length`/`Transfer-Encoding`, HTTP request smuggling risks, and the role of the proxy/HTTP server.
7. Test Servlet/Reactive, mock HTTP exchanges, and reverse proxy paths, distinguishing results caused by the firewall, authn/authz, parser, or gateway.

## 2. Distinguishing Four Issue Categories

The same phrase "invalid header" may refer to four different issues:

| Category | Example | Where Should It Be Controlled? |
| --- | --- | --- |
| **Invalid header name** | Name contains whitespace or control characters | HTTP parser and `setAllowedHeaderNames(...)` per API/path |
| **Invalid header value** | Value contains CR/LF, control chars, or undefined code points | HTTP parser and `setAllowedHeaderValues(...)` |
| **Duplicate header name** | Two differing `Authorization` lines or `authorization` with different casing | HTTP field rules, parser, edge, and field-specific semantic checks |
| **Duplicate parameter name / invalid value** | `?tenant=red&tenant=blue` or `?limit=abc` | Query parser, `setAllowedParameterValues(...)`, and validation in handler/service |

**There is no equivalence:** A header name having valid characters **does not mean** that field is allowed to appear twice; conversely, a valid multi-valued header such as `Accept` is not automatically an attack.

### 2.1. HTTP Field Names Are Case-Insensitive

According to RFC 9110, `Authorization`, `authorization`, and `AUTHORIZATION` are **the same field name** semantically:

```http
Authorization: Bearer token-A
authorization: Bearer token-B
```

These are not two independent headers for the application to choose between based on capitalization. Spring's `HttpHeaders` supports case-insensitive lookups, while **iterating field lines** and how adapters/libraries preserve values must be verified per version.

Do not write:

```java
// Dangerous design: treating letter casing as creating distinct identities.
String tokenA = rawMap.get("Authorization");
String tokenB = rawMap.get("authorization");
```

and do not build auth logic by iterating a raw map that depends on how the HTTP server preserves casing.

### 2.2. Duplicate Header Names Can Be Valid or Invalid

RFC 9110 allows combining multiple field lines with the same name into a comma-separated list **if that field's definition permits list syntax**. Value order must be preserved when combining. `Set-Cookie` in a **response** is a special case: it frequently appears on multiple lines and cannot be folded into an ordinary comma-list.

For example, `Accept` can express multiple choices:

```http
Accept: application/json
Accept: text/plain
```

An intermediary may present it as:

```http
Accept: application/json, text/plain
```

According to `Accept` semantics, this is normally a valid list. **Do not apply a "every header name may appear only once" rule to all requests** if you want HTTP compliance and support for valid clients.

Conversely, for an API accepting only one bearer credential, two `Authorization` headers must be treated as **ambiguous** per application policy. A control rule at the gateway/application must handle this explicitly rather than arbitrarily taking first/last. `StrictServerWebExchangeFirewall` checks name/value validity, yet **must not be treated as a detector for all duplicate fields**.

### 2.3. Duplicate Query Parameters Differ from Duplicate HTTP Headers

`GET /api/reports?tenant=red&tenant=blue` does not contain two HTTP headers; it contains **two query values** for the `tenant` key. An API may intentionally support multiple values for certain keys, such as `?tag=java&tag=spring`, whereas for keys with "exactly one value" semantics like `tenant`, `paymentId`, `redirect_uri`, or `limit`, repetition can cause **HTTP parameter pollution** or business scope errors.

## 3. Request Map in WebFlux

```mermaid
flowchart TD
    A["HTTP client sends raw header lines and query string"] --> B["CDN / reverse proxy"]
    B --> C["HTTP server parses framing + headers"]
    C --> D["WebFilterChainProxy"]
    D --> E["StrictServerWebExchangeFirewall"]
    E -->|Rejected| F["ServerExchangeRejectedHandler, typically HTTP 400"]
    E -->|Accepted| G["SecurityWebFilterChain / Business WebFilter"]
    G --> H["Authentication and authorization"]
    H --> I["Handler + parameter validation"]
    I --> J["Service: check tenant/owner"]
```

Each layer has a distinct scope:

- **HTTP server and proxy** must parse message framing, limit header sections, handle `Content-Length`/`Transfer-Encoding`, and avoid ambiguous request boundary interpretation.
- **Strict firewall** checks suspicious request conditions supported by the API: method, path, hostname, header names/values, parameter names/values.
- **Additional WebFilter** can enforce *exactly-one-value* business rules for security keys; however, it only sees the representation already accepted by the HTTP parser.
- **Authentication** identifies the principal using credentials per contract, never arbitrarily picking one of several conflicting credentials.
- **Authorization and service** enforce tenant/document permissions; even with completely valid headers, a user might still try to read another user's document.

A request blocked by the HTTP server before `WebFilterChainProxy` can return `400` **without** emitting `ServerExchangeRejectedException` from Spring; identifying the rejecting layer requires tracing and negative tests.

## 4. How Does StrictServerWebExchangeFirewall Validate Headers and Parameters?

### 4.1. API and Version Milestone

In Spring Security Reactive, the `ServerWebExchangeFirewall` interface and `StrictServerWebExchangeFirewall` carry Javadoc **`Since 6.4`**. `WebFilterChainProxy` invokes the firewall before selecting a `SecurityWebFilterChain`. Do not copy these examples to Spring Security 5.x or 6.0–6.3 without verifying actual dependencies.

Primary customization points:

```java
void setAllowedHeaderNames(Predicate<String> allowedHeaderNames);
void setAllowedHeaderValues(Predicate<String> allowedHeaderValues);
void setAllowedParameterNames(Predicate<String> allowedParameterNames);
void setAllowedParameterValues(Predicate<String> allowedParameterValues);
```

Javadoc provides the predicate constants:

```java
StrictServerWebExchangeFirewall.ALLOWED_HEADER_NAMES
StrictServerWebExchangeFirewall.ALLOWED_HEADER_VALUES
StrictServerWebExchangeFirewall.ALLOWED_PARAMETER_NAMES
StrictServerWebExchangeFirewall.ALLOWED_PARAMETER_VALUES
```

**These are predicates on individual name/value strings**, not an API receiving `HeaderName + full List<String>` to decide whether a field may repeat. Avoid misinterpreting `setAllowedHeaderNames` as "forbidding multiple headers with the same name."

### 4.2. Defaults: Three Character-Checking Groups, One Value-Allowing Group

| Component | Default per Spring Security Javadoc 6.5.x | Meaning |
| --- | --- | --- |
| Header **name** | Rejects ISO control characters and undefined code points | Names must not contain characters deemed invalid by strict policy |
| Header **value** | Rejects ISO control characters and undefined code points | Reduces handling of values containing control/abnormal characters |
| Parameter **name** | Rejects ISO control characters and undefined code points | Prevents abnormal query keys |
| Parameter **value** | **Allows all values by default** via this predicate | Application adds validation as needed |
| Hostname | Not restricted by hostname predicate by default | Can be restricted via `setAllowedHostnames` if topology fits |

The most easily overlooked point is that **parameter values are not restricted by default by a predicate blocking control/undefined characters like header values are**. This does **not** mean a raw request containing arbitrary bytes reaches the controller: the parser, URL/path rules, server, and other layers may reject earlier. Still, applications must not rely on the firewall default as sufficient validation for `?limit=...`, `?tenant=...`, or `?redirect=...`.

### 4.3. Code Points, ISO Controls, and Business Syntax Checks Are Three Different Things

A value may contain valid Unicode code points yet still **violate the business contract**. For instance, `limit=thirty` consists of normal letters and passes the default firewall, while the backend requires an integer within an allowed range.

Similarly, `tenant=red,blue` is an ordinary string but not a valid tenant ID if the API specifies exactly one tenant per request. `user=admin` in a query must never override the principal identity simply because the input is valid.

### 4.4. Unicode Header Values and Legacy Clients

The Spring Security documentation notes examples where certain `User-Agent` headers on legacy devices contain characters outside ISO-8859-1 that the server decodes as abnormal code points. Instead of opening all header values with an always-`true` predicate, the safe approach is:

1. Identify the **exact header/value** being falsely rejected, using authorized test data.
2. Compare Netty/HTTP server/proxy versions and decoding behavior.
3. Prefer fixing encoding at the client/gateway for consistency.
4. If an exception is truly needed, use a narrow predicate and retain control-character checks.
5. Test both valid cases and values containing CR/LF/null/undefined characters to verify none slip through unintentionally.

Do not assume "every emoji or Vietnamese character in a header must be blocked"; examine actual HTTP field syntax and how your stack's parser handles encoding. Unicode encoding differs across URLs, JSON bodies, and headers.

## 5. RFC 9110: Handling Duplicate Header Names Without Losing Semantics

### 5.1. List-Valued Fields: Do Not Block Arbitrarily

`Accept`, `Accept-Encoding`, and fields defined using list syntax may appear as multiple field lines or as a single comma-separated value according to each field's rules.

```http
GET /public/report HTTP/1.1
Accept: application/json
Accept: text/csv
```

For such fields, allow client/server representation negotiation per HTTP semantics. A blanket filter saying "if any header has `values.size() > 1`, return 400" can break valid requests.

Furthermore, response `Set-Cookie` cannot be treated as an ordinary comma-separated list. Do not combine all `Set-Cookie` headers into a single comma-delimited string when returning responses.

### 5.2. Single-Valued Fields: Validate Strictly

For sensitive headers or those disallowing multiple field lines by API policy, inspect carefully:

| Header | Condition to Watch | Defensive Approach |
| --- | --- | --- |
| `Authorization` | Bearer-only APIs normally expect exactly one credential | Never arbitrarily take first/last when multiple values appear |
| `Host` | Used for host routing; HTTP/1.1 has strict mandatory rules | HTTP server/proxy must validate Host and target alignment |
| `Content-Length` | Determines message body length; extremely sensitive to duplicates | Validate framing at server/proxy per RFC 9112 |
| `Transfer-Encoding` | Determines chunked framing and intermediaries | Do not allow parser disagreement with Content-Length |
| `X-Tenant` or custom routing header | If used as a tenant hint | Never trust for authorization; accept only per contract and verify against token |
| `Origin` | Involved in CORS/CSRF and security decisions | Validate per standard/stack; do not concatenate multiple origins |
| `X-Forwarded-Host`/`Forwarded` | Supplied by trusted proxy in a configured topology | Do not trust from Internet clients unless sanitized |

**Authorization:** Upon receiving two `Authorization` lines, do not assume the strict firewall automatically rejects all cases due to **duplicate names**. Add an API guard or edge policy if framework authentication does not already enforce the desired rule.

### 5.3. Casing and Iterating HttpHeaders

Spring's `HttpHeaders` provides `getFirst(name)`, `get(name)`, and `getOrEmpty(name)`. Basic semantics:

```java
String first = headers.getFirst("Authorization");
List<String> all = headers.getOrEmpty("Authorization");
```

- `getFirst` **returns only one value**, which can mask remaining values when a request is ambiguous.
- `getOrEmpty` returns the list of values supplied by the current adapter; it is more suitable for checking multiple field values.
- Header names are queried case-insensitively per the API, though **iterating the entire map** has had differences across backing implementations and framework versions.

When iterating all header name/value entries is required, Spring Framework provides `HttpHeaders.headerSet()` in supported versions (e.g., Spring 6.1.15+), avoiding duplicate keys differing only in casing on some native adapters. **Do not use the size of `keySet()`/`entrySet()` as definitive proof of no duplicate raw header lines**, because the parser may already have merged or normalized them.

## 6. Request Smuggling: Why a WebFilter Cannot Fix All Duplicate Headers

A malformed or framing-ambiguous HTTP/1.1 request may contain:

```http
POST /api/orders HTTP/1.1
Host: api.example.com
Content-Length: 20
Transfer-Encoding: chunked
```

This example merely illustrates a **dangerous framing combination**; it is not an executable payload. HTTP/1.1 defines very specific handling rules in RFC 9112. When a proxy and backend disagree on where a request ends, trailing bytes may be interpreted by one layer as the next request. This is a branch of **HTTP request smuggling**.

### 6.1. Role of RFC 9112

For HTTP/1.1:

- A sender **must not** send `Content-Length` in a message containing `Transfer-Encoding`.
- A server receiving a request with both may reject it or process it per `Transfer-Encoding` under standard conditions; the RFC requires closing the connection afterward to prevent attacks caused by inconsistent parsing.
- Invalid or unresolvable `Content-Length` is a message framing error, not ordinary query validation.
- Duplicate `Content-Length` has strict parsing/recovery rules; never simply merge or pick an arbitrary value.

**Safe deployment principle:** enforce strict policies and parser alignment at the **CDN/reverse proxy/HTTP server**. A `WebFilter` running after Netty has already parsed the request **cannot reconstruct the raw message framing bytes** and is not the sole appropriate place to prevent CL/TE ambiguity.

### 6.2. Where to Test Framing?

| Layer | Responsibility |
| --- | --- |
| Edge/CDN | Limit header sizes, forbid invalid request framing, do not forward ambiguities |
| Reverse proxy | Parse HTTP/1.1 consistently, handle CL/TE per RFC, never ignore attack indicators |
| HTTP server | Reject/close connections per framing requirements |
| Spring WebFlux firewall | Validate parsed exchange: header names/values and input policy |
| Authentication/authorization | Distrust ambiguous credential/tenant headers |
| Application metrics | Record blocked counts/error sources safely without logging raw secrets |

Do not perform live request smuggling tests on unauthorized systems; framing tests belong in approved infrastructure test plans, as they can affect other requests on shared connections.

## 7. Parameter Values: Why Default Is Not Validation

Suppose an API allows:

```http
GET /api/reports?limit=20&tenant=red HTTP/1.1
```

Several inputs pass the firewall's **default parameter value predicate** yet remain invalid:

```text
/api/reports?limit=not-a-number
/api/reports?limit=-100
/api/reports?limit=99999999999999
/api/reports?tenant=red&tenant=blue
/api/reports?sort=unknown-field
/api/reports?redirect=https%3A%2F%2Fevil.example
```

Classification:

- `limit` requires an integer type and min/max bounds to prevent resource exhaustion.
- `tenant` requires **exactly one value** if the API contract states so; never treat query tenant as the source of truth to bypass principal claims.
- `sort` requires an allowlist of valid columns; never concatenate raw values into SQL/HQL queries.
- `redirect` requires an allowlist of safe destinations; never expose open redirect/SSRF simply because a string parses as a URL.
- Inputs carrying encoded characters may already be decoded by the URI parser; do not manually decode them again and alter their meaning.

### 7.1. Query, Form Data, and JSON Body Are Not the Same

`ServerHttpRequest.getQueryParams()` reflects query parameters on the URI. `ServerWebExchange.getFormData()` is for form bodies, `getMultipartData()` is for multipart. JSON bodies use their own parsers/DTOs. **A firewall `setAllowedParameterValues` rule does not replace JSON schema validation, form upload validation, multipart file validation, or business DTO validation.**

In Spring WebFlux, use Bean Validation (`@Valid`/`@Validated`), typed request models, service-level authorization, and request/body size limits. In particular, avoid overly strict global predicates on all query values if the application needs Unicode or full-text search.

### 7.2. "Scalar" Rules Differ from "List" Rules

| Query Key | Contract | Valid Example | Invalid Example |
| --- | --- | --- | --- |
| `limit` | Exactly one integer within range | `limit=20` | `limit=10&limit=500` |
| `tenant` | If used, exactly one key and must be verified against principal | `tenant=red` | `tenant=red&tenant=blue` |
| `sort` | One value from allowlist | `sort=createdAt` | `sort=unknownField` |
| `tag` | May support multiple values per contract | `tag=java&tag=spring` | Invalid only if app does not support lists |
| `redirect_uri` | One registered URI with valid protocol | `redirect_uri=...` matching contract | Multiple URIs or unregistered URI |
| `page` | One non-negative integer | `page=1` | `page=-999999` |

**Do not forbid all duplicate query keys** simply because a few keys are sensitive. If the product supports multi-tag filtering, multiple `tag` parameters are valid and must remain supported.

## 8. Configuring StrictServerWebExchangeFirewall Safely

### 8.1. Keep Defaults First, Add Only Necessary Rules

A typical Spring WebFlux configuration may only need a security chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain chain(ServerHttpSecurity http) {
        return http.authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
```

If no exceptions are needed, **do not declare a strict firewall Bean just to repeat defaults**. Spring Security Reactive uses `StrictServerWebExchangeFirewall` inside `WebFilterChainProxy` in versions supporting the API.

If using multiple `SecurityWebFilterChain` beans with `securityMatcher(...)`, ensure every sensitive URL is covered by an appropriate chain; a request accepted by the firewall that matches no security chain may proceed to a handler without the expected filters.

### 8.2. An Example Global Parameter-Value Restriction

If the product contract guarantees **every query value is short and contains no control characters**, you can configure:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class ReactiveFirewallConfig {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();

        // Additional policy suitable only when all query values
        // in the application satisfy these limits.
        firewall.setAllowedParameterValues(value ->
            value != null
            && value.length() <= 2048
            && value.chars().noneMatch(ch ->
                ch == '\r' || ch == '\n' || ch == 0));

        // Keep default predicates for header name/value
        // and parameter name; do not set to always-true.
        return firewall;
    }
}
```

This is merely **an illustrative policy**, not a good fit for every application:

- `setAllowedParameterValues` applies to **parameter values**, not specifically `tenant` or `limit`.
- `String.length()` measures UTF-16 code units, **not** HTTP byte size. Raw URI/header/body limits must still reside at the server/gateway.
- If Unicode or long full-text queries exist, the policy must be redesigned.
- It does not forbid duplicate keys, nor validate numeric types or ownership.
- An input may be rejected by the parser before the predicate is invoked.
- Never relax `setAllowedHeaderValues(...)`/`setAllowedHeaderNames(...)` with `value -> true` just to fix one legacy client.

### 8.3. Customizing a Header Predicate While Keeping the Baseline

If you need an extra constraint across **all** header values, compose it with the default predicate instead of replacing it outright:

```java
import java.util.function.Predicate;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

var firewall = new StrictServerWebExchangeFirewall();

Predicate<String> baseline =
    StrictServerWebExchangeFirewall.ALLOWED_HEADER_VALUES;

// Example only when confirmed all header values <= 8192 characters.
// For legitimately large headers like Cookie, a different limit or
// byte-level limit at the HTTP server/gateway may be required.
firewall.setAllowedHeaderValues(value ->
    baseline.test(value) && value.length() <= 8192);
```

This is a **Bean configuration snippet**; do not define multiple firewall Beans simultaneously because the framework does not merge instances automatically.

**Note:** Limits of this sort can break the application if a `Cookie`, trace context, JWT, or legitimate integration header exceeds the policy; measure sizes in infrastructure and design limits accordingly. This does not replace **max header size** configuration in Netty/proxy.

### 8.4. Exception for a Legacy Client

Spring Security documentation describes special `User-Agent` cases containing characters decoded unexpectedly. If relaxation is required:

1. Identify the encoding root cause for the specific client and HTTP server.
2. Keep the baseline rejecting control/undefined characters for most values.
3. Add a narrowly scoped, reviewed, and tested exception pattern.
4. Test the production proxy route with the same parse/normalize behavior.
5. Prefer fixing the client/proxy to reduce the need to relax global predicates.

Do not copy a `header -> true` example from a reference while ignoring the warning: **disabling header value validation** widens a dangerous attack surface.

## 9. Checking Duplicate Authorization and Scalar Query Keys in a WebFilter

Because default firewall predicates do not equate to duplicate detection, an application can add a **business WebFilter** for fields requiring uniqueness. The following example assumes an API **accepting only a single bearer credential**, scalar query keys `tenant` and `limit`, and placement inside a security chain covering `/api/**`.

### 9.1. WebFilter for Ambiguous Inputs

```java
import java.util.List;
import java.util.Set;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.util.MultiValueMap;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

final class AmbiguousRequestWebFilter implements WebFilter {

    private static final Set<String> SCALAR_QUERY_KEYS =
        Set.of("tenant", "limit");

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange, WebFilterChain chain) {

        HttpHeaders headers = exchange.getRequest().getHeaders();
        List<String> authorization =
            headers.getOrEmpty(HttpHeaders.AUTHORIZATION);

        // Policy for this API: only one Bearer credential supported.
        // Some adapters/proxies may fold multiple header lines into
        // a comma-separated value; Bearer tokens do not accept commas.
        if (authorization.size() > 1
                || (authorization.size() == 1
                    && authorization.get(0).contains(","))) {
            return badRequest(exchange);
        }

        MultiValueMap<String, String> query =
            exchange.getRequest().getQueryParams();

        for (String key : SCALAR_QUERY_KEYS) {
            List<String> values = query.get(key);
            if (values != null && values.size() != 1) {
                return badRequest(exchange);
            }
        }

        return chain.filter(exchange);
    }

    private Mono<Void> badRequest(ServerWebExchange exchange) {
        exchange.getResponse().setStatusCode(HttpStatus.BAD_REQUEST);
        return exchange.getResponse().setComplete();
    }
}
```

This is an **application rule**, not Spring Security's default behavior. Understand its limitations:

- Blocking commas in `Authorization` makes sense for a **Bearer-only** endpoint; **do not** blindly reuse it in a system also supporting Digest authentication (whose syntax contains commas).
- The proxy/parser layer may already have normalized or dropped one header line before the WebFilter; raw duplicate line handling cannot be proven solely with an already parsed request.
- This code only catches duplication in **query parameters**. Form bodies/JSON/multipart require separate validation.
- Even a single `tenant` is **not** trustworthy: identity/tenant must be confirmed from the principal and service policies.
- Even a single `limit` still requires numeric parsing, min/max bounds, and overload protection.
- `Content-Length`/`Transfer-Encoding` headers must be handled at the HTTP server/proxy; never use this filter as a substitute.
- Different versions/frameworks may interpret multiple values differently; test against the exact deployed stack.

### 9.2. Placing the WebFilter in SecurityWebFilterChain

If you want the guard to run **after the firewall but before authentication filters** in the chain, register it in `ServerHttpSecurity` with `SecurityWebFiltersOrder.FIRST`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.config.web.server.SecurityWebFiltersOrder;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ApiSecurityWithInputGuard {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .addFilterAt(
                new AmbiguousRequestWebFilter(),
                SecurityWebFiltersOrder.FIRST)
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
```

This is an **alternative configuration** to the security chain in section 8; do not register overlapping chains for the same URLs. In Spring Security 6.4+, `WebFilterChainProxy` applies the firewall before executing the selected chain's security filters.

**Attention:** A `WebFilter` added via `ServerHttpSecurity.addFilterAt(...)` runs only if the request selects **the security chain containing it**. With multiple chains, ensure protected routes match the appropriate chain; a global `@Component` WebFilter has a different lifecycle/order and must be checked for when it runs relative to `WebFilterChainProxy`. Do not assume any arbitrary WebFilter Bean always runs after the strict firewall.

### 9.3. Do Not Confuse the Guard with Authorization

This filter rejects ambiguous inputs; it **does not decide** who is authorized to access a tenant. For example, both:

```text
GET /api/reports?tenant=red
Authorization: Bearer bob-token
```

and:

```text
GET /api/reports?tenant=blue
Authorization: Bearer bob-token
```

satisfy the rule that each key appears once. The service must still verify whether Bob has permissions for tenant Red/Blue and the respective report ID. A simpler option is **not accepting tenant from the query** if the tenant already resides in the token/session or trusted routing domain.

## 10. Controller/Service Validation: Type and Range Rules

Example WebFlux endpoint `GET /api/reports` requiring an integer `limit` between 1 and 100:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReportController {

    private final ReportService service;

    ReportController(ReportService service) {
        this.service = service;
    }

    @GetMapping(
        path = "/api/reports",
        produces = MediaType.APPLICATION_JSON_VALUE)
    Mono<ResponseEntity<ReportPage>> list(
            @RequestParam(defaultValue = "20") int limit) {

        if (limit < 1 || limit > 100) {
            return Mono.error(
                new org.springframework.web.server.ResponseStatusException(
                    org.springframework.http.HttpStatus.BAD_REQUEST,
                    "limit must be in [1,100]"));
        }

        // Service must determine the real principal/tenant via the
        // authenticated context, never trusting arbitrary client tenant params.
        return service.listAuthorized(limit)
            .map(page -> ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_JSON)
                .cacheControl(CacheControl.noStore())
                .body(page));
    }
}
```

`ReportService` and `ReportPage` are illustrative types to be defined by the application. Validating `limit` **does not** replace the duplicate guard for `?limit=1&limit=100` if the API requires exactly one value; each layer must have a clear responsibility.

For DTOs, add Bean Validation or custom validators as required. If returned data is account-specific, use `Cache-Control: no-store` and bypass shared caches so tenant results are not shared by a CDN. This connects the firewall topic to HTTP headers/session and the Caching and MIME chapter in the module.

## 11. Direct Strict Firewall Testing with JUnit/StepVerifier

The sample below tests a custom parameter-value policy. Because default `ALLOWED_PARAMETER_VALUES` permits every value, **a new predicate must be configured before testing negative cases**.

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import reactor.test.StepVerifier;

class ReactiveParameterFirewallTest {

    @Test
    void shortParameterValueIsAccepted() {
        var firewall = new StrictServerWebExchangeFirewall();
        firewall.setAllowedParameterValues(v -> v != null && v.length() <= 5);

        var request = MockServerHttpRequest
            .get("/public/search?q=abc")
            .build();

        StepVerifier.create(firewall.getFirewalledExchange(
                MockServerWebExchange.from(request)))
            .expectNextCount(1)
            .verifyComplete();
    }

    @Test
    void longParameterValueIsRejectedByCustomPolicy() {
        var firewall = new StrictServerWebExchangeFirewall();
        firewall.setAllowedParameterValues(v -> v != null && v.length() <= 5);

        var request = MockServerHttpRequest
            .get("/public/search?q=abcdef")
            .build();

        StepVerifier.create(firewall.getFirewalledExchange(
                MockServerWebExchange.from(request)))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }
}
```

**Limitation:** This test assumes the running version/mock stack passes `getQueryParams()` to the firewall along the expected path. If a mock/request decorator in your version defers a validation step, verify evaluation timing or use `WebTestClient` with a real security chain. Do not conclude "the default firewall rejects long strings" — this test **replaced the predicate**.

### 11.1. Testing the Default Predicates

An additional test suite should verify:

- Normal header names and header values are accepted.
- Headers containing CR/LF/null are rejected by **the HTTP parser or firewall**; in unit mocks, invalid input may be blocked during request construction.
- Normal parameter names are accepted.
- Default parameter **values** do not automatically enforce business length limits.
- When a custom predicate is applied, values outside the policy are rejected.

Do not send raw CR/LF through a real production client or attempt HTTP request splitting outside authorized environments. Framework mocks may disallow creating malformed headers; that does not prove all network layers are safe.

## 12. Independent Unit Testing of the Duplicate-Values WebFilter

Example testing `AmbiguousRequestWebFilter` from section 9 using `MockServerWebExchange`. Because the WebFilter is independent of `SecurityWebFilterChain`, this test proves **the application's duplicate rule**, not that the strict firewall blocks duplicates on its own:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class AmbiguousRequestWebFilterTest {

    final AmbiguousRequestWebFilter guard =
        new AmbiguousRequestWebFilter();

    @Test
    void duplicateAuthorizationIsRejected() {
        var request = MockServerHttpRequest.get("/api/reports")
            .header("Authorization", "Bearer token-A", "Bearer token-B")
            .build();
        var exchange = MockServerWebExchange.from(request);

        AtomicBoolean downstreamCalled = new AtomicBoolean(false);
        WebFilterChain next = ex -> {
            downstreamCalled.set(true);
            return Mono.empty();
        };

        StepVerifier.create(guard.filter(exchange, next))
            .verifyComplete();

        assertEquals(HttpStatus.BAD_REQUEST,
            exchange.getResponse().getStatusCode());
        assertFalse(downstreamCalled.get());
    }

    @Test
    void duplicateTenantQueryIsRejected() {
        var request = MockServerHttpRequest
            .get("/api/reports?tenant=red&tenant=blue")
            .build();
        var exchange = MockServerWebExchange.from(request);

        StepVerifier.create(guard.filter(exchange, ex -> Mono.empty()))
            .verifyComplete();

        assertEquals(HttpStatus.BAD_REQUEST,
            exchange.getResponse().getStatusCode());
    }

    @Test
    void repeatedTagIsNotRejectedByThisGuard() {
        var request = MockServerHttpRequest
            .get("/api/reports?tag=java&tag=spring")
            .build();
        var exchange = MockServerWebExchange.from(request);

        AtomicBoolean downstreamCalled = new AtomicBoolean(false);

        StepVerifier.create(guard.filter(exchange, ex -> {
            downstreamCalled.set(true);
            return Mono.empty();
        })).verifyComplete();

        assertEquals(true, downstreamCalled.get());
    }
}
```

**Do not claim this is a test of raw duplicate HTTP/1.1 lines.** Mock APIs may aggregate header values from an in-memory list; the test only confirms the guard handles the value list received by WebFlux. Testing raw duplicate headers must go through the actual server/proxy in an authorized environment.

### 12.1. Avoid Using `getFirst` in the Guard

Given input:

```http
Authorization: Bearer token-A
Authorization: Bearer token-B
```

`getFirst("Authorization")` may return only `token-A`. If another system selects `token-B`, the two layers can produce different security decisions. The guard must inspect **the value count**, and under a bearer-only contract must detect comma-combined values if an adapter behaves that way.

## 13. WebFlux Integration Testing with WebTestClient

To prove the guard is actually added to the security chain, use `WebTestClient` with the application:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveHeaderIntegrationTest {

    @Autowired WebTestClient client;

    @Test
    void duplicateTenantReturnsBadRequest() {
        client.get()
            .uri("/api/reports?tenant=red&tenant=blue")
            .exchange()
            .expectStatus().isBadRequest();
    }

    @Test
    void duplicateAuthorizationReturnsBadRequest() {
        client.get()
            .uri("/api/reports")
            .header("Authorization",
                "Bearer token-A", "Bearer token-B")
            .exchange()
            .expectStatus().isBadRequest();
    }
}
```

Here, `400` is the expectation **when the Bean/chain uses `AmbiguousRequestWebFilter`** from section 9. If the application only enables the default `StrictServerWebExchangeFirewall` **without the guard**, do not use this test to claim the firewall must return 400 for repeated headers.

Also confirm `WebTestClient` actually passes through the Spring Security chain. If the app runs behind a gateway or has multiple `SecurityWebFilterChain` beans, an ApplicationContext-bound test may bypass the network tier or a route might not select the chain containing the guard.

### 13.1. Testing Authorization Alongside Data

Add tests verifying:

- Alice and Bob hold valid tokens, both send `tenant=red` **once**; only Alice can view her authorized data.
- Anonymous requests do not gain access merely because headers/parameters are syntactically valid.
- For cookie-login APIs, state-changing operations require a CSRF token per contract.
- APIs returning private data include `Cache-Control: no-store`.
- A multi-valued `tag` key is still handled by the handler according to order/contract.

Input guards only prevent ambiguity; **authorization remains the deciding layer** for which report/tenant can be viewed.

## 14. Testing Through a Real Reverse Proxy and HTTP Server

An end-to-end test must observe the full path **raw headers → proxy → Netty/WebFlux → security filters**. Test examples in authorized staging:

```bash
# Use dummy tokens and data in a test environment only.
curl -i \
  -H 'Authorization: Bearer token-A' \
  -H 'Authorization: Bearer token-B' \
  'https://staging.example.com/api/reports'

curl -i \
  -H 'Authorization: Bearer token-A' \
  'https://staging.example.com/api/reports?tenant=red&tenant=blue'

curl -i \
  -H 'Accept: application/json' \
  -H 'Accept: text/plain' \
  'https://staging.example.com/public/help'
```

Purpose:

- First test: determine how the proxy/HTTP server/guard handles multiple `Authorization` values.
- Second test: verify the duplicate scalar query key reaches WebFlux and is rejected by the guard.
- Third test: **do not automatically treat two `Accept` values as an error**; check content negotiation and actual contract.

These are not CL/TE request smuggling tests; never send framing payloads to unauthorized shared systems. If the proxy merges or rejects one of these fields before origin, **the status may originate from the proxy**, not the Spring firewall.

### 14.1. Minimal Trace to Distinguish Layers

| Checkpoint | What to Confirm |
| --- | --- |
| Client | Raw header lines/casing and URL sent using an authorized tool |
| CDN/proxy | Which headers were preserved, folded, or stripped before forwarding |
| HTTP server | Whether the parser rejected the request and how header/body limits apply |
| Strict firewall | Whether `ServerExchangeRejectedException` occurred |
| Guard/chain | Whether multiple values were observed and 400 returned per policy |
| Authentication | Which credential was chosen, or whether ambiguous credentials were rejected |
| Handler/service | Whether valid resource, tenant, and owner checks ran |

**Safe logging:** Log only field names, value counts, validation failure type, request ID, and rejecting layer. Never log bearer tokens, cookies, passwords, raw PII, or headers containing control characters. Raw data is restricted to approved, secured forensics.

## 15. Related CORS, CSRF, Session, and Security Headers

The following concerns are independent of duplicate/parameter validation:

| Layer | What Does It Solve? | What It Cannot Replace |
| --- | --- | --- |
| **Strict firewall** | Header/parameter characters and abnormal requests | Duplicate semantics, ownership |
| **Custom duplicate guard** | Exactly-one rules for Bearer/scalar query keys | HTTP framing and authorization |
| **CORS** | Which cross-origin JS may read responses | Header parser, object-level authorization |
| **CSRF** | Mitigating unintended state-changing requests via cookies/sessions | Checking duplicate tenant keys |
| **Security response headers** | CSP, nosniff, HSTS, cache policies, and browser defenses | Parsing duplicate request header names |
| **Session/token authentication** | Identifying a valid caller | Guaranteeing query tenant is trustworthy |
| **Method security** | Permission to invoke methods or access objects | Handling CL/TE framing |
| **Rate limit/size limits** | Bounding header counts, body sizes, and request rates | Resolving all parser differentials |

Some CORS preflight requests include `Access-Control-Request-Headers: authorization,content-type`. This is **not** two `Authorization` headers; it is one header listing the request header names the browser intends to send. Ensure duplicate guards do not misread this field.

When forwarding JWTs/cookies through a proxy, ensure the gateway does not merge `Authorization` or strip authentication headers under unclear policies; both edge and app must consistently reject ambiguous fields.

## 16. Comparing Servlet and Reactive

| Characteristic | Reactive / Spring WebFlux | Servlet / Spring MVC |
| --- | --- | --- |
| Firewall API | `ServerWebExchangeFirewall`, `StrictServerWebExchangeFirewall` since 6.4 | `HttpFirewall`, `StrictHttpFirewall` |
| Security proxy | `WebFilterChainProxy` | `FilterChainProxy` |
| Request headers | `ServerHttpRequest.getHeaders()` | `HttpServletRequest.getHeader(s)` and container adapter |
| Query values | `ServerHttpRequest.getQueryParams()` / `MultiValueMap` | `getParameterValues(...)` / MVC binding |
| Security chain | `SecurityWebFilterChain` | `SecurityFilterChain` |
| Custom interception | `WebFilter`, `ServerHttpSecurity.addFilterAt(...)` | Servlet `Filter`, `OncePerRequestFilter`, or Spring Security filter |
| Rejection | `ServerExchangeRejectedException` | `RequestRejectedException` |
| HTTP server framing | Reactor Netty or Reactive runtime | Servlet container (Tomcat/Jetty/...) |
| Duplicate header issues | Depends on HTTP field semantics and adapter | Depends on HTTP field semantics and container |

For instance, Servlet code can call `request.getHeaders("Authorization")` to inspect multiple values, yet it still sees a request **already parsed by the container**, not raw HTTP bytes. A Servlet filter does not replace anti-request-smuggling configuration in Tomcat/Jetty/reverse proxies, mirroring the WebFilter limitation in Reactive.

## 17. Test and Diagnostics Matrix

| ID | Request / Scenario | Expectation / What to Verify |
| --- | --- | --- |
| H01 | Single valid `Authorization: Bearer ...` | Authentication processes per contract |
| H02 | Two `Authorization` headers with different values | Guard/edge rejects if API requires one credential |
| H03 | `Authorization` + `authorization` | Duplicate field name regardless of casing |
| H04 | Two valid `Accept` headers | Not blocked merely for having multiple values |
| H05 | Header name containing control char | Rejected by HTTP parser/firewall |
| H06 | Header value containing CR/LF | Rejected by HTTP parser/firewall; no response splitting |
| H07 | Legacy User-Agent with differing encoding | Find root cause and narrow exception; do not enable always-true |
| H08 | Conflicting `Content-Length` or simultaneous CL/TE | Test parser/proxy per RFC 9112, not just WebFilter |
| P01 | `?limit=20` | Single value, valid type/bounds |
| P02 | `?limit=20&limit=200` | Guard rejects if limit is scalar |
| P03 | `?tag=java&tag=spring` | Valid if API supports multiple tags |
| P04 | `?tenant=red&tenant=blue` | Reject ambiguity |
| P05 | `?limit=not-a-number` | Handler validation returns appropriate error |
| P06 | `?tenant=red` with Bob lacking Red access | Authz denies even with a single query value |
| P07 | Parameter value exceeding custom policy length | Firewall rejects if predicate is configured and applied |
| P08 | JSON body with two identically named properties | Separate validation/parser; query predicate does not substitute |
| I01 | Mock default firewall | Distinguish header names/values from parameter values |
| I02 | Mock duplicate guard | Rejects multiple Authorization and scalar query keys |
| I03 | WebTestClient through security chain | Guard properly wired, not skipped |
| I04 | Direct origin vs through proxy | Consistent security decision; identify rejecting layer |
| I05 | Multiple security chains | No sensitive route bypasses guard/authorization |
| I06 | After Spring/Netty/gateway upgrade | Run regressions since parsing/normalization may change |

### 17.1. Troubleshooting by Symptom

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Second bearer token ignored | Code uses `getFirst`, proxy collapsed it, or auth filter reads one value | Enforce an exactly-one policy and test raw requests via proxy |
| Same URL has two tenant values | Handler binds scalar from multi-value query | Check count before binding; verify principal/tenant in service |
| `400` when User-Agent has Unicode | Parser/strict header value predicate | Identify encoding, upgrade/fix client, narrow exception |
| `400` due to long query | Custom `setAllowedParameterValues` too strict | Tune policy per contract; do not remove all validation |
| `Accept` appearing twice is rejected | Blanket "forbid all duplicates" guard violates RFC semantics | Block only genuinely single-valued keys |
| Invalid `Content-Length` unseen by WebFilter | Parser/gateway handled it earlier | Evaluate HTTP framing at proxy/Netty |
| Mock tests PASS but edge FAILS | Differences in HTTP adapter, casing, header folding/merging | Run E2E tests and inspect forwarding policy |
| `401` instead of `400` on multiple Authorization | Guard did not run/wrong order or token processed earlier | Check `SecurityWebFiltersOrder` and chain coverage |
| An API route outside the chain still accepts ambiguous headers | Did not match the security chain with the guard | Add catch-all/coverage or inspect global filter order |
| API uses query `tenant` to grant access | Client-controlled tenant | Derive tenant from principal; check owner/tenant server-side |
| Frontend CORS errors | Preflight/headers policy, unrelated to duplicate credentials | Inspect CORS/filter order; do not relax firewall blindly |
| Private file download cached publicly | Incorrect Cache-Control/CDN policy | Set `no-store` and bypass shared caches on private routes |

## 18. Comprehensive Exercise

A Spring WebFlux reporting application running Spring Security 6.5+ has:

- `GET /api/reports?tenant=...&limit=...` returning authorized data;
- `GET /public/help` allowing content negotiation `Accept: text/html` or `application/json`;
- bearer tokens for authentication;
- a gateway receiving HTTP/1.1 from the Internet and forwarding HTTP/2 to origin;
- two security chains: API and public;
- a legacy client sending a `User-Agent` containing an abnormal code point after proxy decoding.

One day, the gateway and backend react differently to two `Authorization` headers, two `tenant` parameters, and an abnormal `Content-Length`. A colleague proposes `setAllowedHeaderValues(value -> true)` and claims the firewall will "check all duplicate header names."

**Requirements:**

1. Distinguish **valid header names**, **valid header values**, **duplicate header names**, and **duplicate parameters**.
2. State the defaults of the four predicates in `StrictServerWebExchangeFirewall`, especially `ALLOWED_PARAMETER_VALUES`.
3. Explain why duplicate `Authorization` headers must not be handled by `getFirst` arbitrarily; propose a bearer-only guard.
4. Explain why multi-valued `Accept` must not be blocked simply for having multiple header lines.
5. Write a WebFilter rejecting `tenant=red&tenant=blue` while accepting `tag=java&tag=spring` when the contract permits lists.
6. Register the guard in `ServerHttpSecurity` after the firewall and before auth, checking multi-chain coverage.
7. Write an additional predicate for `setAllowedParameterValues` with an explicit policy, without disabling header validation.
8. Design `StepVerifier` tests for the custom parameter predicate and `WebTestClient` tests for the duplicate guard.
9. Explain why CL/TE framing must be validated at the gateway/server per RFC 9112 rather than relying solely on a WebFilter.
10. Describe how to test the legacy User-Agent through the proxy and how to design a narrow exception.
11. Write a test where Bob passes `tenant=red` without Red permissions, ensuring the server denies it even without duplicate inputs.
12. Build a pass/fail report that logs no tokens, cookies, or real personal data.

### Solution Guide

- **Strict firewall** enforces header/parameter character rules and must not be treated as an automatic solution for all duplicate headers.
- Header names are case-insensitive; duplicate fields are valid only according to **field-specific semantics**. `Accept` can be a list, while bearer-only `Authorization` requires exactly one credential.
- Default `setAllowedParameterValues` allows any value; business validation for `limit`, `tenant`, and `redirect` must be implemented separately.
- Use `MultiValueMap` to inspect scalar query keys and `HttpHeaders.getOrEmpty` to inspect all values, not just `getFirst`.
- In bearer-only APIs, reject multiple `Authorization` values and comma-combined forms invalid for Bearer.
- For CL/TE, RFC 9112 and the HTTP parser/proxy matter most; a WebFilter cannot reconstruct raw framing.
- Retain baseline predicates and relax only genuinely needed legacy cases after verifying encoding.
- Combine unit, integration, and proxy end-to-end tests; services must still check owner/tenant.

## References

- [Spring Security — Reactive ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html): strict firewall, header/parameter validation, and customization.
- [Spring Security 6.5 Javadoc — StrictServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html): four predicates and default parameter values.
- [Spring Security Javadoc — ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerWebExchangeFirewall.html): `getFirewalledExchange` and API milestone.
- [Spring Security Javadoc — ServerHttpSecurity](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/web/server/ServerHttpSecurity.html): `addFilterAt` and Reactive security chains.
- [Spring Framework Javadoc — HttpHeaders](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/HttpHeaders.html): `getFirst`, `get`, `getOrEmpty`, casing, and iteration.
- [Spring Framework — WebFlux Annotated Controllers](https://docs.spring.io/spring-framework/reference/web/webflux/controller.html): query binding, WebFlux handlers, and validation.
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): integration with WebTestClient and security test support.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): header field names, field order, and duplicate field lines.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message framing, `Content-Length`, `Transfer-Encoding`, and request smuggling risks.
- [RFC 8941 — Structured Field Values for HTTP](https://www.rfc-editor.org/rfc/rfc8941.html): syntax of certain HTTP structured fields, distinct from arbitrary header folding.
- [OWASP — HTTP Parameter Pollution](https://owasp.org/www-community/attacks/HTTP_Parameter_Pollution): impact of multiple parameters.
- [OWASP — HTTP Request Smuggling](https://owasp.org/www-community/attacks/HTTP_Request_Smuggling): parser discrepancies at proxy/backend.
