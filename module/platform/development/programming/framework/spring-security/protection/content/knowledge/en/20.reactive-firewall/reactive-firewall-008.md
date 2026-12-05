# Controlling Necessary Exceptions for Application Protocols

## 1. Problem: A Valid Protocol Request Can Still Be Rejected by the HTTP Firewall

A **Spring WebFlux** application operates a standard REST API alongside a **WebDAV**-style document sync gateway. Most requests use `GET`, `POST`, `PUT`, `PATCH`, or `DELETE`, yet partners also require:

```http
PROPFIND /dav/documents/42 HTTP/1.1
Host: files.example.com
Depth: 0
Authorization: Bearer <test-token>
```

Another legacy client uses matrix parameters:

```http
GET /catalog;language=vi/items;year=2026 HTTP/1.1
Host: files.example.com
```

And a legacy repository identifies documents by keys containing slashes: `team/finance/report`; the client wants to send `/files/team%2Ffinance%2Freport`. Upon enabling **`StrictServerWebExchangeFirewall`**, the operations team starts seeing 400 responses for some requests. The quick fix frequently proposed is "allow all methods, all path characters, and all header values." Yet that is precisely how the defense layer before URL matching gets dismantled.

**The goal of this lesson is not to turn off the firewall, but to distinguish genuinely needed protocol exceptions from suspicious inputs, choose the narrowest opening, and prove the entire system still enforces authorization accurately.**

This lesson belongs to the **Firewall on Reactive** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module's scope covers HTTP and browser defense layers in Spring Security — CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, sessions — for both **Servlet and Reactive**, testing web attack scenarios, and diagnosing deployment conflicts. The specific topic here is **controlling necessary exceptions for application protocols**: HTTP extension methods, matrix variables, URL encoding, hostnames, header/parameter quirks, gateway normalization, and supplementary protections needed for compatibility.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish a **firewall policy exception** from a **Java exception** or ordinary HTTP error.
2. Determine when strict defaults should be preserved and when a justified exception is genuinely required.
3. Configure `StrictServerWebExchangeFirewall` using **a single Bean** with a method allowlist supporting a legitimate extension method.
4. Explain why `setAllowSemicolon(true)` or `setAllowUrlEncodedSlash(true)` has **global** impact rather than opening only for a single endpoint.
5. Distinguish a method permitted by the firewall from a method supported by the router and an operation authorized for a user.
6. Preserve CORS preflight, CSRF, resource-level authorization, and tenant checks when protocol exceptions exist.
7. Write positive/negative tests for direct firewall, `WebTestClient`, and requests traversing a real reverse proxy.
8. Establish change records, monitoring, rollback, and acceptance criteria without resorting to `INSECURE_NOOP` or accept-all predicates.

## 2. What Does "Exception" Mean Here?

The word *exception* in the title refers to **a permitted deviation from the default strict policy due to legitimate protocol/application requirements** (policy exception). It differs from:

- `ServerExchangeRejectedException`: the Java exception/publisher error emitted by the firewall when it **rejects** a request;
- `ServerExchangeRejectedHandler`: the component building the HTTP response for that error;
- controller `ExceptionHandler`: handles application errors, typically after routing;
- `401`/`403`: authentication/authorization denials, not a mechanism for declaring request-shape allowlists.

Concrete example: adding `PROPFIND` to `setAllowedHttpMethods(...)` is an **HTTP method exception**. When a client uses `TRACE` and gets rejected, the firewall can emit `ServerExchangeRejectedException`. The two concepts are not interchangeable.

### 2.1. Why Is Strict the Starting Point?

By default, `StrictServerWebExchangeFirewall` rejects unnormalized URLs, certain dangerous characters/representations, semicolons, encoded slashes, encoded percents, backslashes, and HTTP methods outside the allowlist. It prefers rejecting rather than rewriting paths and letting requests proceed because:

- HTTP servers, reverse proxies, security matchers, and handlers may **decode/normalize differently**;
- the same request could be treated as a public route in one place and a private route in another;
- percent-encoding, double decoding, and matrix variables multiply the ways a single resource can be represented;
- certain risks surface only when multiple `SecurityWebFilterChain` instances or gateway rewrites exist.

This is defense **before URL routing**, not checking whether a user may view a specific document. Authorization must continue in the security chain and services.

## 3. Version Scope and Exact Data Types

Spring Security **6.5.x** and current Javadoc for `StrictServerWebExchangeFirewall` specify `Since: 6.4`. `WebFilterChainProxy` existed earlier, and some older maintenance releases backported certain classes, so for legacy systems check **the exact artifact/version**, not just the Spring Boot name.

| Component | Spring Security Reactive | Servlet Counterpart |
| --- | --- | --- |
| Contract | `ServerWebExchangeFirewall` | `HttpFirewall` |
| Strict implementation | `StrictServerWebExchangeFirewall` | `StrictHttpFirewall` |
| Security proxy | `WebFilterChainProxy` | `FilterChainProxy` |
| Security chain | `SecurityWebFilterChain` | `SecurityFilterChain` |
| DSL | `ServerHttpSecurity` | `HttpSecurity` |
| Rejection | `ServerExchangeRejectedException` | `RequestRejectedException` |
| Rejection handler | `ServerExchangeRejectedHandler` | `RequestRejectedHandler` |

**Do not take Servlet's `StrictHttpFirewall` or `DefaultHttpFirewall` as a Bean for WebFlux.** The two stacks have different HTTP request APIs and filter registration mechanisms.

### 3.1. Method Allowlist Signature

Reactive `StrictServerWebExchangeFirewall` Javadoc on the 6.5.x branch declares:

```java
void setAllowedHttpMethods(Collection<HttpMethod> allowedHttpMethods)
```

where `HttpMethod` is `org.springframework.http.HttpMethod`. Some snippets on the reference page use `List<String>`; **Java code must match the Javadoc/IDE signature of the resolved version**. Spring Framework 6/7 provides:

```java
HttpMethod.GET
HttpMethod.POST
HttpMethod.valueOf("PROPFIND")
```

`HttpMethod.valueOf("PROPFIND")` creates an object for an extension method; it **does not automatically register a route, configure CORS, or authorize that method**.

### 3.2. Important Default Rules

| Category | Key Default / Meaning |
| --- | --- |
| HTTP method | Allows `DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT` |
| Semicolon | **Disallowed** by default; related to matrix variables and path-matching ambiguity |
| Encoded slash `%2F` | Rejected by default; can become a path separator after decoding |
| Encoded percent `%25` | Rejected by default; related to double decoding |
| Backslash `\` and encoded `%5C` | Rejected by default |
| Unnormalized URL | Rejected; strict policy has no master disable toggle |
| URL with non-printable chars | Rejected; not treated as a normal exception |
| Header names and values | Blocks control characters/undefined code points per default predicates |
| Parameter names | Blocks control characters/undefined code points |
| Parameter values | **Default predicate allows all values**; business validation is separate |
| Hostnames | Default predicate does not restrict hostnames; allowlist configurable per topology |

A payload may be **rejected earlier by Netty, a CDN, or a proxy** and never be seen by the strict firewall. The input examples below must be tested along the application's real path.

## 4. The "Narrow Acceptance, Enforced Authorization" Model

Designing an exception requires evaluating at least three independent decisions:

```mermaid
flowchart TD
    A["Client + permitted protocol"] --> B["CDN / reverse proxy / HTTP server"]
    B --> C{"StrictServerWebExchangeFirewall"}
    C -- "Invalid request" --> D["RejectedHandler: typically HTTP 400"]
    C -- "Valid request shape" --> E["Select SecurityWebFilterChain"]
    E --> F{"Authentication + authorization"}
    F -- "Unauthorized" --> G["401/403 or contract response"]
    F -- "Authorized" --> H["WebFlux router/handler"]
    H --> I{"Validation + owner/tenant checks"}
    I -- "Failed" --> J["Business 4xx, no data leak"]
    I -- "Passed" --> K["Valid protocol outcome"]
```

**A firewall exception changes only the condition at step C.** It does not unlock steps F and I; nor does it force the WebFlux router at step H to understand an unmapped method.

### 4.1. Layer-by-Layer Decisions

| Layer | Question | Example When Adding PROPFIND |
| --- | --- | --- |
| Reverse proxy | Does it forward this extension method? | Do not block or unintentionally alter the method |
| HTTP server | Does the parser accept the valid method? | Do not rely on method override |
| Reactive firewall | Is the method in the allowlist? | Add only `HttpMethod.valueOf("PROPFIND")` |
| Security chain | Is the user permitted to read document metadata? | Scope/authority/role or method security |
| Router | Does a handler actually support PROPFIND? | Functional route with method predicate |
| Service | Is the user allowed to view metadata for document ID? | Verify principal/tenant/owner |
| Response | Are XML/status and cache policy correct? | Control sensitive metadata and caching |

Changing the firewall without checking the other layers often turns 400s into 403/404/405s rather than achieving full compatibility.

## 5. Approval Process for a Protocol Exception

Do not relax rules merely because one client receives `400`. Every proposal requires a minimal *exception record*:

| Question | Sufficiently Specific Example Answer |
| --- | --- |
| Who requested it? | Document sync partner using WebDAV |
| Where is the traffic? | `/dav/**` via gateway `files.example.com` |
| What is strictly required? | `PROPFIND` metadata reads only, `Depth: 0` |
| Which strict rule blocks it? | `PROPFIND` method outside default allowlist |
| Can protocol/URI be changed? | Not during transition; roadmap replaces client |
| Actual scope of relaxation? | One method across proxy; endpoint enforces paths/permissions |
| Invariants kept unchanged | Continue blocking `TRACE`, semicolons, encoded slashes, traversal |
| Who approves and monitors? | System owner and security reviewer |
| Positive/negative tests? | Authorized PROPFIND passes; TRACE, anonymous, wrong tenant fail |
| When is it revoked? | When client migrates to new API or exception expires |

**Defaulting to "no exception" is a valid outcome.** If a partner can change how document IDs are structured or use query/body parameters instead of encoded slashes, that is usually far less risky than relaxing path validation across the entire application.

### 5.1. Risk Classification

| Exception | Relative Risk | Preferred Decision |
| --- | --- | --- |
| Keeping `OPTIONS` for CORS | Typically required compatibility within defaults | No custom needed since OPTIONS is already allowed |
| Adding a single protocol-mandated extension method | Requires route/permission and infra review | Can be considered with tests |
| Allowing matrix parameters via `setAllowSemicolon(true)` | Higher due to URL-matching ambiguity | Prefer changing URL; relax only after testing |
| Allowing `%2F`/`%25` to carry paths in IDs | High due to decode/routing mismatch | Prefer opaque IDs |
| Exception for a legacy header value | Depends on encoding and predicate scope | Fix client/proxy first |
| Host allowlist for trusted topology | Usually a **tightening**, not a relaxation | Can apply with proxy tests |
| `setUnsafeAllowAnyHttpMethod(true)` | Very high; disables method validation | Never use for routine compatibility |
| `ServerWebExchangeFirewall.INSECURE_NOOP` | Very high; disables inspection | Never use in production |

Risk depends not just on a single setter; **combining multiple exceptions** can create parsing paths never evaluated in isolation.

## 6. Main Example: Adding PROPFIND While Keeping Other Defaults

### 6.1. Minimal Configuration Design

An application supports a WebDAV subset: clients may only request metadata via `PROPFIND`. It does **not** implement `COPY`, `MOVE`, `LOCK`, `UNLOCK`, `PROPPATCH`, or `MKCOL`.

You can define the Bean:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class ProtocolAwareReactiveFirewallConfiguration {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();

        // Keep standard methods already in defaults, plus exactly
        // the one extension method the application protocol needs.
        firewall.setAllowedHttpMethods(List.of(
            HttpMethod.DELETE,
            HttpMethod.GET,
            HttpMethod.HEAD,
            HttpMethod.OPTIONS,
            HttpMethod.PATCH,
            HttpMethod.POST,
            HttpMethod.PUT,
            HttpMethod.valueOf("PROPFIND")
        ));

        // Do not relax semicolons, encoded slashes, encoded percents,
        // backslashes, nulls, CR/LF, or abnormal URLs.
        return firewall;
    }
}
```

**Assumption:** Spring Security 6.4+/6.5.x with method signature `Collection<HttpMethod>`. If your dependency has a different signature, do not force casts or copy snippets across versions; verify the exact Javadoc of your jar.

This configuration opens only **one additional HTTP method** at the firewall level. Because the Bean applies before `SecurityWebFilterChain` selection, a well-formed `PROPFIND` could reach **any URL** unless blocked by routing/authorization. That is why **deny by default** in the security chain is mandatory, opening `PROPFIND` only on `/dav/**`.

### 6.2. Security Chain: Never `permitAll` Just Because a Method Was Allowlisted

A WebFlux example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ProtocolAwareReactiveSecurityConfiguration {

    private static final HttpMethod PROPFIND =
        HttpMethod.valueOf("PROPFIND");

    @Bean
    SecurityWebFilterChain securityChain(ServerHttpSecurity http) {
        return http.authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/public/ping")
                    .permitAll()
                .pathMatchers(PROPFIND, "/dav/**")
                    .hasAuthority("SCOPE_dav.metadata.read")
                .pathMatchers("/dav/**")
                    .denyAll()
                .anyExchange()
                    .denyAll())
            .build();
    }
}
```

Points to understand:

- `hasAuthority("SCOPE_dav.metadata.read")` is an illustrative policy; a real app must have an authentication mechanism producing that authority.
- Only `PROPFIND /dav/**` passes **method + route authorization**; the same method on `/admin/**` or `/public/**` is denied by `anyExchange().denyAll()`.
- `/dav/**` with `COPY`, `MOVE`, or other methods—even if accepted by the firewall/parser—is still denied by authorization; methods outside the firewall allowlist are rejected earlier.
- If `GET`/`HEAD`/`OPTIONS` are needed on `/dav/**`, add justified rules rather than opening everything with `permitAll`.
- `@EnableWebFluxSecurity` does not automatically configure bearer/JWT validation; configure resource server/form login or the project's auth mechanism per contract.
- The service must still verify **the user is authorized to view metadata for that specific document/tenant**, not just hold the read-metadata scope.

**Note on CSRF:** For custom protocols operating with cookies/sessions, determine whether operations mutate state and configure CSRF accordingly. Never assume an extension method is safe merely because its name sounds like a query.

### 6.3. The Router Must Support the Extension Method

An *illustrative* route using a Spring WebFlux functional endpoint:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.server.RouterFunction;
import org.springframework.web.reactive.function.server.RouterFunctions;
import org.springframework.web.reactive.function.server.RequestPredicates;
import org.springframework.web.reactive.function.server.ServerResponse;

@Configuration
class DavReadOnlyRoutes {

    @Bean
    RouterFunction<ServerResponse> davMetadataRoute() {
        return RouterFunctions.route(
            RequestPredicates.method(HttpMethod.valueOf("PROPFIND"))
                .and(RequestPredicates.path("/dav/documents/{id}")),
            request -> {
                String id = request.pathVariable("id");

                // ILLUSTRATIVE ONLY: replace with a real service verifying
                // metadata read permissions by principal/tenant and id.
                // Never return real metadata before checking permissions.
                return ServerResponse
                    .status(501)
                    .contentType(MediaType.TEXT_PLAIN)
                    .bodyValue("WebDAV metadata service not implemented");
            });
    }
}
```

Here `501` intentionally indicates **an unimplemented business handler**; the snippet shows a route can accept the extension method, **not a complete WebDAV implementation**. Production requires:

1. Validating `Depth` per the protocol subset;
2. Authenticating the principal;
3. Verifying owner/tenant before reading metadata;
4. Returning proper XML/WebDAV responses, such as `207 Multi-Status` when applicable;
5. Never exposing internal paths, unauthorized document listings, or tokens in responses;
6. Setting cache policies suited for private metadata.

**The firewall allowing `PROPFIND` does not create a router**, and a router having a handler does not mean clients are authorized.

### 6.4. Why Not Use `HttpMethod.TRACE` for Debugging?

`TRACE` is an HTTP method with a history of Cross-Site Tracing risks. Use logs, tracing, and protected health endpoints for diagnostics. Never set `setUnsafeAllowAnyHttpMethod(true)` or open `TRACE` to "make WebDAV work."

## 7. Extension Method Limits: Method Tokens, Router, and HTTP Server

A `PROPFIND` request traverses multiple components. Each may maintain its own allowlist:

| Layer | Symptom When Unsupported | What Needs Adjustment? |
| --- | --- | --- |
| CDN/WAF | `403`/`405` or blocked edge event | Policy permitting that exact named method, not all methods |
| Reverse proxy | Method blocked or misrouted | Forward method verbatim to the proper target |
| Reactor Netty/HTTP parser | Fails to construct request/exchange | Check parsing capability and server/version config |
| `StrictServerWebExchangeFirewall` | `ServerExchangeRejectedException` | Firewall Bean method allowlist |
| `SecurityWebFilterChain` | `401`/`403` or denyAll | Scope/authority/route matcher |
| WebFlux Router | `404`/`405`/`501` | Method-specific route and business handler |
| Service | Business `403`/`404` | Owner/tenant authorization and data visibility |
| Client | Fails to parse XML/status headers | Proper response contract and WebDAV semantics |

Do not apply an `X-HTTP-Method-Override` workaround simply because a proxy forbids extension methods. Changing the method after the firewall or security matcher has evaluated the request can create policy-versus-handler mismatches. If method tunneling is genuinely used, define the transformation order and **test end-to-end**, though supporting the real method at each layer or changing protocols is usually better.

### 7.1. Pick a WebDAV Subset Instead of Opening Everything

| Method | Common Business Use | Specific Risks |
| --- | --- | --- |
| `PROPFIND` | Retrieve resource properties | Metadata enumeration or excessive depth |
| `PROPPATCH` | Update properties | Data mutation; needs write permission/CSRF per architecture |
| `MKCOL` | Create collection | Creation/scope permissions and naming limits |
| `COPY` | Copy resources | Authorization on both source and destination |
| `MOVE` | Move resources | Write/delete authorization on both sides |
| `LOCK`/`UNLOCK` | Lock control | Lock lifetime and owner bounds |
| `REPORT` | Protocol-specific extension queries | Schema, query scope, and resource limits |

Do not open all the methods above simply because "WebDAV" is used as a broad label. Each added method expands code paths, permission policies, and test cases. For `PROPFIND`, limit `Depth` and result counts to prevent directory tree enumeration or resource exhaustion.

### 7.2. `Depth` and Protocol Headers Do Not Necessarily Need Firewall Exceptions

WebDAV uses headers like `Depth`, `Destination`, `Overwrite`, `If`, and `Lock-Token`. The strict firewall **does not enforce a fixed WebDAV header-name allowlist**; valid header names and values under default predicates normally pass, so **`setAllowedHeaderNames(x -> true)` is not automatically needed**.

However, the app must validate semantics:

- `Depth` restricted to `0`/`1` per capability; `infinity` can amplify load and needs an explicit policy;
- `Destination` must not arbitrarily move resources to unauthorized external hosts;
- `If`/`Lock-Token` must be parsed and checked against owner/lock status;
- Duplicate conflicting headers and raw framing require dedicated parser/gateway policies, not merely `setAllowedHeaderValues(...)`.

## 8. Protocols Using Matrix Variables: Allow Semicolons or Change the URL?

A legacy application has URIs:

```text
GET /catalog;color=red/products;year=2026
GET /warehouse;site=hcm/items;version=2
```

`StrictServerWebExchangeFirewall` rejects semicolons by default. Javadoc emphasizes this is a source of URL-matching ambiguity and can relate to bypasses/reflected file downloads; enabling `setAllowSemicolon(true)` **is not a harmless tweak**.

### 8.1. Option A — Migrate to Validated Query Parameters

```text
GET /catalog/products?color=red&year=2026
GET /warehouse/items?site=hcm&version=2
```

Advantage: less ambiguous route templates and less reliance on proxy path-parameter handling. Yet query values still require validation and authorization: `site=hcm` must not let clients pick arbitrary tenants.

### 8.2. Option B — Temporary Semicolon Exception

If changing the client is not yet feasible, Bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class LegacyMatrixParameterFirewallConfig {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();

        // EVALUATED EXCEPTION: applies globally to all
        // exchanges passing through the same WebFilterChainProxy.
        firewall.setAllowSemicolon(true);

        return firewall;
    }
}
```

This is an **alternative configuration** to the `PROPFIND` Bean in section 6. If both exceptions are required, configure them **on the same instance**; never declare two Beans assuming Spring merges policies automatically.

**Enabling semicolons is global**, not "only for `/catalog/**`." Therefore, test:

```text
/public;role=admin/info
/admin;mode=public/users
/api;ignored=1/private/me
/catalog;color=red/products
/catalog%3Bcolor=red/products
/a;b=1/../admin
```

The expectation is not that every request returns 200, but that **no request reaches a higher-privilege handler or different resource than allowed by security policy**. Many requests may still be blocked by the HTTP server/strict normalization for independent reasons.

### 8.3. Never Put Session IDs in URLs

`/private;jsessionid=...` exposes session identifiers in logs, history, shared links, and referrers. If semicolons were only allowed for session tracking, migrate to **secure cookies** and proper session management rather than opening the firewall.

## 9. Protocols with Slashes in Identifiers: Do Not Hastily Relax Encoded Slashes

An object key might be `team/finance/q4`; putting it directly into the path yields:

```text
GET /files/team%2Ffinance%2Fq4
```

`%2F` may be decoded into `/` **before or after** security route matching. When layers disagree, a key seen as *one segment* by one layer becomes *three segments* in another.

### 9.1. Preferred Solution: Opaque IDs

```text
GET /files/70b6d213-8fb3-47d2-b356-273869fbfd42
```

The service maps the ID to an internal storage key and checks owner/tenant:

```text
opaqueId -> metadata row -> authorized principal/tenant
         -> safe internal storage key
         -> actual object
```

Never concatenate client-supplied file paths directly onto storage directories. Validate storage keys even when using opaque IDs.

### 9.2. If You Are Forced to Test Relaxing `%2F`

The API provides:

```java
firewall.setAllowUrlEncodedSlash(true);
```

Yet **this setter does not guarantee end-to-end safety** nor does it guarantee all `%2F` paths are accepted: parsers, decoded URL blocklists, and other normalization checks may still reject. Consider it only when you have:

- A path/proxy preserving raw targets without double-decoding;
- Security matchers and routers seeing the exact same route/ID;
- Permissions enforced by principal/tenant in the service;
- Negative tests with `%2f`, `%2F`, `%252F`, `%2e`, semicolons, and dot segments;
- A clear rollback plan.

**Do not also enable `setAllowUrlEncodedPercent(true)`, `setAllowBackSlash(true)`, and `setAllowUrlEncodedPeriod(true)` just to make one test pass**, because combining multiple relaxations can open new bypass paths.

### 9.3. Some Rules Have No Disable Toggle

The strict firewall is designed not to allow casually disabling URL normalization and non-printable URL character checks because the risk is high. If a protocol demands an unsafe request-target, **redesign the protocol or controlled gateway normalization** rather than building a custom firewall that passes inputs unchecked.

**Never use `ServerWebExchangeFirewall.INSECURE_NOOP` in production.** Doing so removes an entire protection layer for every request passing through the proxy.

## 10. Topology-Induced Hostname and Header Exceptions

### 10.1. Host Allowlists Usually Tighten Policy

An application runs on `api.example.com` and `files.example.com`. You can use:

```java
import java.util.Locale;
import java.util.Set;

Set<String> allowedHosts =
    Set.of("api.example.com", "files.example.com");

firewall.setAllowedHostnames(host ->
    host != null
    && allowedHosts.contains(
        host.toLowerCase(Locale.ROOT)));
```

This is a snippet **inside a Bean that already has `firewall`**, not a second Bean. Behind a reverse proxy, the `Host` seen by WebFlux may be an internal hostname. Verify the topology and trust policy for `Forwarded`/`X-Forwarded-Host`; never trust those headers directly from Internet clients without passing through a trusted proxy.

A valid hostname **does not prove** the tenant has permission to access a document; services still require principal-based authorization.

### 10.2. Legacy Clients with Rejected Header Values

Spring Security's default predicates for header names/values and parameter names avoid control characters and undefined Unicode code points. A legacy device may send a `User-Agent` that fails this check after decoding.

Instead of:

```java
// NOT RECOMMENDED: disables almost all validation.
firewall.setAllowedHeaderNames(v -> true);
firewall.setAllowedHeaderValues(v -> true);
firewall.setAllowedParameterNames(v -> true);
```

do the following:

1. Compare raw bytes on client/proxy with the string decoded by the HTTP server.
2. Identify the exact field/value and number of affected clients.
3. Fix encoding per protocol; do not blindly convert all headers to UTF-8 if the contract/HTTP stack does not support it.
4. While unpatched, define a **value-specific** exception and keep blocking control characters.
5. Add negative tests, a timebox, and metrics to remove the exception after client upgrades.

### 10.3. Why Isn't the Predicate Per Header Name?

`setAllowedHeaderValues(Predicate<String>)` receives **only the String value**, not the header name alongside it. A rule like "allow value X only in the User-Agent header" **cannot be safely expressed with this predicate alone**. Allowing value X opens it character-wise on other headers too. The primary fix is updating the client/proxy; if header-name-aware policies are required, add supplementary validation with full request context rather than misusing this setter.

### 10.4. Composing with the Baseline When Tightening Further

When enforcing a general header value length limit, retain the default:

```java
var baseline =
    StrictServerWebExchangeFirewall.ALLOWED_HEADER_VALUES;

firewall.setAllowedHeaderValues(value ->
    value != null
    && baseline.test(value)
    && value.length() <= 8192);
```

This is a **tightening**, not a compatibility relaxation. Length here counts UTF-16 code units; HTTP byte limits for header sections/bodies belong in Netty/proxy. Do not mechanically apply `8192` if real JWTs/cookies/trace metadata exceed it.

## 11. Parameter Values: Firewall Exceptions Do Not Replace Business Validation

Per Javadoc, `ALLOWED_PARAMETER_VALUES` allows all values by default. Therefore, when a client sends:

```text
/api/search?q=unicode%20text
/api/search?limit=not-a-number
/api/search?limit=10&limit=1000
/api/documents?tenant=red&tenant=blue
```

Do not claim the strict firewall automatically rejects `limit=not-a-number` or duplicate tenant keys. Those are **business validation** and **HTTP parameter pollution** issues that must be handled in endpoints/guards.

### 11.1. When a Global Parameter Predicate Is Truly Needed

You can enforce a general constraint:

```java
firewall.setAllowedParameterValues(value ->
    value != null
    && value.length() <= 2048
    && value.chars().noneMatch(
        ch -> ch == 0 || ch == '\r' || ch == '\n'));
```

Use this only if the whole application contract agrees to this limit; it affects full-text search, callback URIs, and every route sharing the firewall. Rules for individual keys like `limit`, `tenant`, or `redirect_uri` usually belong in context-aware handlers/WebFilters with validation.

### 11.2. Duplicate Headers/Parameters Are More Than Valid Characters

A repeated `Authorization` header can create credential ambiguity; two `Accept` headers can be valid under HTTP list syntax. Never treat "all header names are valid" as proof of "no duplicates." Per RFC 9110, header names are case-insensitive and duplicate fields depend on field-specific semantics.

More importantly, `Content-Length` and `Transfer-Encoding` framing must be handled consistently by parsers/proxies per RFC 9112; **a post-parse WebFilter cannot recover raw HTTP framing**. Firewall exceptions cannot fix infrastructure-level request smuggling.

## 12. Browser Protocols: OPTIONS, HEAD, WebSocket, and CORS

Not every valid request encountering trouble needs a firewall exception.

### 12.1. OPTIONS Is Allowed by Default

CORS preflight may send:

```http
OPTIONS /dav/documents HTTP/1.1
Origin: https://frontend.example.com
Access-Control-Request-Method: PROPFIND
Access-Control-Request-Headers: authorization,depth
```

`OPTIONS` is in the default allowlist. When browsers need to send cross-origin `PROPFIND`, you must simultaneously:

1. Let `OPTIONS` through the firewall;
2. Let `PROPFIND` through the firewall if the protocol supports it;
3. Configure CORS allowed origins, allowed methods, and allowed headers properly;
4. Select the right security chain/authorization;
5. Verify the gateway forwards preflights properly.

**Allowing a method in the firewall does not permit CORS origins**, and returning `200` to every preflight is unsafe when credentials/sensitive routes are involved.

### 12.2. HEAD Can Matter for Files and Metadata

`HEAD` is in the default allowlist. A files API may use `HEAD` to fetch metadata or check existence; **enforce the same permissions as GET** on private resources. Do not drop `HEAD` from a custom allowlist merely because there is no `@HeadMapping` controller. Spring WebFlux can handle `HEAD` mapped to `GET`; verify actual behavior.

### 12.3. WebSocket Handshake and Upgrade

WebSockets typically start with an HTTP `GET` carrying `Upgrade`/`Connection`. The `GET` method is already accepted by the strict firewall by default; you do not need to open all header values or disable CSRF just to "support WebSocket."

Verify:

- Whether the proxy forwards HTTP upgrades properly;
- Which security chain covers the handshake path;
- Where sessions/cookies or tokens are authenticated;
- That `Origin` is validated per WebSocket policy;
- Authorization on WebSocket messages after handshake.

If a protocol does not pass through Spring WebFlux HTTP `WebFilterChainProxy` (e.g., a separate server transport), the Reactive firewall Bean **does not automatically protect that transport**.

## 13. Protocols with Custom HTTP Bodies: Do Not Relax the Firewall to Fix Parsers

Some clients send custom `Content-Type` values, XML, multipart, JSON Patch, or binary bodies. `StrictServerWebExchangeFirewall` **is not a body schema validator**. It does not replace:

- `HttpMessageReader` or WebFlux codecs;
- XML parsers configured to restrict entity expansion and external entities;
- JSON schema/Bean Validation;
- Multipart/file upload size limits;
- Server/body size limits and rate limiting;
- File path protection in services;
- Authentication and operational permissions.

For instance, `PROPFIND` may carry an XML body, yet that is no reason for `setAllowedHeaderValues(v -> true)` or `setAllowUrlEncodedSlash(true)`. If HTTP 415 occurs due to an unsupported `Content-Type`, inspect content negotiation/body reader settings; **it is not a `ServerExchangeRejectedException` by default**.

### 13.1. XML in WebDAV and Private Data

If the protocol requires XML:

- Prevent the XML parser from fetching arbitrary external entities/resources from the Internet or filesystem (prevent XXE/SSRF);
- Limit payload size and nesting depth;
- Authenticate before returning metadata;
- Escape data before emitting XML;
- Set accurate `Content-Type` and avoid storing sensitive metadata in shared caches.

**Passing the firewall does not mean "safe XML."** The two layers have distinct responsibilities.

## 14. Configuring One Bean for Multiple Exceptions: Global Impact

Suppose an application during migration needs **both** `PROPFIND` **and** matrix variables. You can combine them:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class TransitionalFirewallConfiguration {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();

        firewall.setAllowedHttpMethods(List.of(
            HttpMethod.DELETE,
            HttpMethod.GET,
            HttpMethod.HEAD,
            HttpMethod.OPTIONS,
            HttpMethod.PATCH,
            HttpMethod.POST,
            HttpMethod.PUT,
            HttpMethod.valueOf("PROPFIND")
        ));

        // Enable only with threat model / tests / retirement deadline.
        firewall.setAllowSemicolon(true);

        return firewall;
    }
}
```

**This is an alternative configuration**; do not declare it concurrently with the Beans in sections 6 or 8. Every Bean must have a clear rationale. Because `ServerWebExchangeFirewall` runs **before** security chain selection, both relaxations can affect every route passing through the proxy.

### 14.1. Why Can't Setters Create "Per-URL Only" Exceptions?

`setAllowSemicolon(boolean)`, `setAllowUrlEncodedSlash(boolean)`, and `setAllowedHttpMethods(...)` are attached to **the same firewall instance** and do not take `ServerWebExchange` or a route matcher as configuration arguments. They cannot express "only for `/dav/**` and only for user A."

To bound scope:

- In security chains, **allow the method only on the required route** and deny other routes;
- In handlers/services, validate business inputs, principals, and owner/tenant;
- At the edge, block/restrict methods per virtual host/route before reaching origin;
- If the risk of a global path exception cannot be accepted, **architecturally separate applications/routes behind the proxy** rather than loosening the system-wide strict firewall;
- Never write a custom firewall inspecting potentially ambiguously encoded raw paths to decide per-route exceptions; that can recreate the very URL-mismatch vulnerability the firewall prevents.

### 14.2. Multiple SecurityWebFilterChain Beans Do Not Isolate the Firewall

```text
                  StrictServerWebExchangeFirewall
                             |
             +---------------+---------------+
             |               |               |
         API chain       DAV chain       Catch-all chain
          /api/**          /dav/**          other URLs
```

The firewall runs before all three chains. If the proxy finds no matching chain, a syntactically valid request can **delegate to the original chain** missing the expected security filters. Always maintain explicit coverage/default-deny and test sensitive paths outside API/DAV.

## 15. Diagnosing Before Creating an Exception

When receiving HTTP 400/403/404/405, gather controlled evidence:

1. **Version:** Spring Security/WebFlux/Netty and application runtime type;
2. **Actual input:** method, request-target, and headers on the test client (using no real credentials);
3. **Gateway:** did it rewrite, normalize, or filter the HTTP method?
4. **Netty:** did the parser accept the request?
5. **Firewall:** did `ServerExchangeRejectedException` occur?
6. **Security chain:** if the firewall passed, which chain/matcher was selected?
7. **Router:** does a method-specific endpoint exist?
8. **Service:** is the user authorized for that exact document/tenant?

| Status / Symptom | Possible Cause | What Not to Do Hastily |
| --- | --- | --- |
| `400` for `PROPFIND` | Firewall method allowlist or parser | Allow all methods before identifying the layer |
| `405` for `PROPFIND` | Router/controller does not support method | Change firewall instead of adding route |
| `401` for `PROPFIND` | Missing valid credentials | Remove authentication to "let the protocol run" |
| `403` for `PROPFIND` | Missing authority/CSRF/CORS policy | Change route to `permitAll` |
| `400` for semicolon | Strict default rejection or server parsing | Enable all encoded-path setters |
| `400` for `%2F` | Strict firewall or proxy/Netty | Disable URL normalization |
| Browser reports CORS error | Preflight/CORS response policy | Enable `unsafeAllowAnyHttpMethod` |
| `404` after custom rejected handler | Firewall rejection status changed or no route match | Assume controller does not exist |
| `400` due to HTTP framing | HTTP server/proxy rejected before app | Use WebFilter to fix `Content-Length`/TE |
| `200` with another tenant's data | Missing resource authorization | Assume firewall pass proves safety |

### 15.1. Status Codes Are Not Proof of Error Source

The default `ServerExchangeRejectedHandler` returns 400, yet the gateway/Netty can also return 400. A custom handler can return 404, making firewall rejections resemble route-not-found. Knowing for sure requires **firewall/proxy-level traces** or direct API tests, not just status codes.

## 16. Direct Testing of HTTP Method Exceptions with StepVerifier

To isolate the firewall from routers/proxies, use Spring Security APIs, `spring-test`, JUnit 5, and `reactor-test`. The following test deliberately mirrors the Bean policy from section 6.

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.test.StepVerifier;

class ProtocolMethodFirewallTest {

    private StrictServerWebExchangeFirewall configured() {
        var firewall = new StrictServerWebExchangeFirewall();
        firewall.setAllowedHttpMethods(List.of(
            HttpMethod.DELETE,
            HttpMethod.GET,
            HttpMethod.HEAD,
            HttpMethod.OPTIONS,
            HttpMethod.PATCH,
            HttpMethod.POST,
            HttpMethod.PUT,
            HttpMethod.valueOf("PROPFIND")));
        return firewall;
    }

    @Test
    void propfindIsAllowedByFirewall() {
        var request = MockServerHttpRequest
            .method(HttpMethod.valueOf("PROPFIND"),
                    "/dav/documents/42")
            .header("Depth", "0")
            .build();

        StepVerifier.create(configured().getFirewalledExchange(
                MockServerWebExchange.from(request)))
            .expectNextCount(1)
            .verifyComplete();
    }

    @Test
    void traceIsStillRejected() {
        var request = MockServerHttpRequest
            .method(HttpMethod.TRACE, "/dav/documents/42")
            .build();

        StepVerifier.create(configured().getFirewalledExchange(
                MockServerWebExchange.from(request)))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }

    @Test
    void normalGetAndOptionsRemainAllowed() {
        for (HttpMethod method :
                List.of(HttpMethod.GET, HttpMethod.OPTIONS)) {

            var request = MockServerHttpRequest
                .method(method, "/public/ping")
                .build();

            StepVerifier.create(configured().getFirewalledExchange(
                    MockServerWebExchange.from(request)))
                .expectNextCount(1)
                .verifyComplete();
        }
    }
}
```

**This test proves only the behavior of the firewall instance**; it does not prove Spring Boot wired the official Bean into `WebFilterChainProxy` or that Netty/proxy permits `PROPFIND`.

### 16.1. Testing Semicolons When Default vs. Relaxed

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.test.StepVerifier;

class MatrixPathFirewallTest {

    private MockServerWebExchange matrixRequest() {
        return MockServerWebExchange.from(
            MockServerHttpRequest
                .get("/catalog;color=red/products")
                .build());
    }

    @Test
    void defaultRejectsSemicolon() {
        var strict = new StrictServerWebExchangeFirewall();
        StepVerifier.create(
            strict.getFirewalledExchange(matrixRequest()))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }

    @Test
    void explicitSemicolonExceptionIsEvaluated() {
        var custom = new StrictServerWebExchangeFirewall();
        custom.setAllowSemicolon(true);

        StepVerifier.create(
            custom.getFirewalledExchange(matrixRequest()))
            .expectNextCount(1)
            .verifyComplete();
    }
}
```

If the mock/parser or version normalized the URI before the firewall saw it, results may differ. **Never conclude from a single mock test that raw URLs through a proxy are safe.**

### 16.2. Mandatory Negative Cases After Relaxing Semicolons

Another test suite must verify:

```text
/admin;role=guest/users          → does not leak admin data
/public;ignored=1/../admin      → cannot access unauthorized paths
/api%2Fprivate/me                → still cannot bypass private routes
/api%252Fprivate/me              → creates no double-decode bypass
/catalog;color=red/products     → passes only if accepted by policy
TRACE /catalog;color=red        → still rejected
```

Specific statuses may be 400, 403, 404, or a proxy status; the key invariant is **never selecting the wrong route/permissions** and identifying the rejecting layer.

## 17. WebTestClient: Proving the Bean Is Wired into WebFlux Security

A simple endpoint:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class PublicProbeController {

    @GetMapping("/public/ping")
    Mono<String> ping() {
        return Mono.just("pong");
    }
}
```

Integration test with the application context containing the `PROPFIND` Bean from section 6:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpMethod;
import org.springframework.test.web.reactive.server.WebTestClient;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@SpringBootTest
@AutoConfigureWebTestClient
class ProtocolCompatibilityIntegrationTest {

    @Autowired
    WebTestClient client;

    @Test
    void normalGetWorks() {
        client.get()
            .uri("/public/ping")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void propfindOnPublicRouteIsNotAutomaticallyAuthorized() {
        client.mutateWith(mockUser("authenticated-but-not-authorized"))
            .method(HttpMethod.valueOf("PROPFIND"))
            .uri("/public/ping")
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

The snippet above assumes a **catch-all `denyAll` chain** as in section 6.2, the `spring-security-test` dependency, and `WebTestClient` running through Spring Security. `mockUser` establishes an authenticated principal to test the **`denyAll`** rule cleanly instead of confusing it with anonymous authentication failure. If a real handler, entry point, CSRF, or gateway returns a different status, **assert against the actual contract** rather than trying to force `403` by relaxing the firewall or disabling auth.

Even better, verify with a **test-scoped authorized principal** that:

- `PROPFIND /dav/documents/42` with the proper authority reaches the handler yet **reads only metadata permitted by the service**;
- anonymous requests are denied access;
- a principal from tenant Blue cannot read tenant Red documents;
- `PROPFIND /admin/users` remains denied;
- `TRACE` is rejected by the firewall before the handler.

For this lesson, a real WebDAV service is not implemented; `501` in the sample router merely proves the route can be selected. Business tests require real application fixtures/handlers.

## 18. Testing Through Netty and Reverse Proxy: Path Must Match Production

`MockServerWebExchange` tests do not prove servers/gateways preserve raw HTTP requests. Use an authorized staging environment without real credentials:

```bash
# Compatible request must be forwarded with exact method:
curl -i -X PROPFIND \
  -H 'Depth: 0' \
  'http://localhost:8080/dav/documents/42'

# Test method still rejected by strict firewall:
curl -i -X TRACE \
  'http://localhost:8080/dav/documents/42'

# Test matrix variables (only when required by app):
curl -i --path-as-is \
  'http://localhost:8080/catalog;color=red/products'

# Test parser/proxy consistency with tricky URLs:
curl -i --path-as-is \
  'http://localhost:8080/api/../admin'
curl -i --path-as-is \
  'http://localhost:8080/api%2Fprivate/me'
curl -i --path-as-is \
  'http://localhost:8080/api%252Fprivate/me'
```

`--path-as-is` prevents curl from collapsing dot-segments; it **does not force Netty/CDN to keep raw paths**. If a request never reaches Spring, a gateway/server response status cannot be used to conclude the firewall Bean rejected it.

### 18.1. Inspect at Every Hop

| Hop | What to Know |
| --- | --- |
| Client | Exact method/URL/headers sent |
| CDN/WAF | Does it enforce a method allowlist, rewrite, or reject? |
| Reverse proxy | Does it strip prefixes, normalize slashes, or change `Host`? |
| HTTP server | Did it accept the request before WebFlux? |
| WebFilterChainProxy | Did the firewall reject or accept? |
| SecurityWebFilterChain | Which chain matched and what permissions applied? |
| WebFlux Router | Is there a specific `PROPFIND` route, and what status? |
| Service | Were principal/tenant/owner verified? |
| Response/edge | Do XML/status/headers/cache match protocol? |

If the gateway always rewrites `PROPFIND` to `GET`, opening `PROPFIND` in the firewall will not fix the root cause; moreover, inconsistent method rewriting can cause bypasses. Avoid "fixing" this with late method-rewriting filters.

### 18.2. Check WebSocket and CORS Along with Other Protocols

A global method exception can impact browser frontends. Re-run CORS preflights, GET/HEAD, WebSocket handshakes, cookie/bearer authentication, and CSRF per architecture. A narrow exception must not drop `OPTIONS` or security response headers on rejected errors.

## 19. Rejection Handling: Rejected Requests Must Still Be Easy to Diagnose

A request outside the policy accepted by the firewall can emit `ServerExchangeRejectedException`. `WebFilterChainProxy` uses `ServerExchangeRejectedHandler` to respond; the default handler is `HttpStatusExchangeRejectedHandler`, returning **HTTP 400 Bad Request**.

You can declare:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

@Configuration
class RejectionPolicyConfiguration {

    @Bean
    ServerExchangeRejectedHandler rejectedHandler() {
        return new HttpStatusExchangeRejectedHandler(
            HttpStatus.BAD_REQUEST);
    }
}
```

This Bean repeats the default 400 to illustrate the API; normally it is **unnecessary** if keeping defaults. Do not switch all 400s to 404 without evaluating API semantics/caching/monitoring; 404s may be cached by CDNs under a different policy.

**Never reflect exception messages, raw paths/headers, bearer tokens, or sensitive queries into error JSON.** CORS/CSRF/401/403 retain their own handlers/handling scopes.

### 19.1. Valid Method Without Authorization

`PROPFIND` is added to the allowlist, yet an anonymous client is still denied by the authentication entry point. The outcome may be 401 or a login redirect depending on configuration. This is **correct behavior**; it does not mean the firewall "has not opened the exception."

### 19.2. Valid Method Without a Handler

If the firewall permits `PROPFIND` yet WebFlux has no supporting route, handler mapping may return 404/405, or another configured status. Nor is this evidence to relax path/header rules further.

### 19.3. Errors Occurring Before Spring

Netty/proxy may return 400/405 upon seeing an unsupported method or URL, even before `WebFilterChainProxy`. Use trace IDs and compare direct unit tests, application integration tests, and real network paths.

## 20. Testing CORS/CSRF and Authorization After Exceptions

A complete compatibility policy requires testing in two directions:

**Acceptance direction:** Valid protocol clients perform permitted operations with proper credentials/headers.

**Rejection direction:** Out-of-scope inputs or callers still cannot reach resources or unauthorized actions.

| Case | Request | Expectation |
| --- | --- | --- |
| C01 | `PROPFIND /dav/documents/42` with valid scope and owner | Firewall passes, service returns only authorized metadata |
| C02 | `PROPFIND /dav/documents/42` without token | Denied by authentication |
| C03 | `PROPFIND` with read scope but wrong tenant | Denied by service/method authorization |
| C04 | `PROPFIND /admin/users` | Denied by route authorization |
| C05 | `TRACE /dav/documents/42` | Blocked by strict firewall or lower layer |
| C06 | Unsupported `COPY`/`MOVE` | Never executed |
| C07 | `OPTIONS` preflight for PROPFIND from allowed origin | Passes CORS policy properly |
| C08 | `OPTIONS` preflight from disallowed origin | CORS denies; never echoes Origin arbitrarily |
| C09 | Cookie-based `POST` missing CSRF token | Blocked by CSRF per policy |
| C10 | `HEAD` to private metadata | Leaks no info when anonymous |
| C11 | `Depth: infinity` or invalid depth | Rejected/bounded by application validation |
| C12 | `Destination` pointing to disallowed host | Rejected by business policy; no SSRF |
| C13 | `/catalog;color=red/products` when approved | Only intended route allowed |
| C14 | `/admin;role=user/users` after relaxing semicolons | Leaks no admin data |
| C15 | `%2F`/`%252F` after other rule relaxations | Does not bypass matchers |
| C16 | Gateway method/path rewrite | Security layer and router remain aligned |
| C17 | No matching security chain | Catch-all deny; leaves no sensitive route exposed |
| C18 | Logout/stale session calling PROPFIND | Does not restore private access |
| C19 | Error response from firewall | Leaks no tokens/exception messages |
| C20 | Upgrading Netty/Spring Security/gateway | Regressions pass with same invariants |

**Never treat `status != 200` as sufficient proof**: you must prove sensitive handlers are not called, permissions are not bypassed, valid requests are not broken, and the blocking layer is accurately identified.

## 21. Operations and Rollback of Exceptions

A firewall change has **proxy-wide scope** and requires a rollout plan like any security change:

### 21.1. Baseline

Before changing, measure:

- rate of rejected requests by status/source;
- number of clients depending on extension methods or matrix variables;
- success rate of legitimate requests;
- number of API routes and security chains;
- differences between direct origin and proxy paths;
- frequency of requests with semicolons, encoded slashes, or unusual methods (without logging raw values).

Never use exception messages as metric labels, as they contain client-controlled input, easily leak data, and inflate cardinality.

### 21.2. Canary and Boundaries

When possible, deploy first to staging or a controlled subset of traffic/clients. Re-verify:

1. Required protocol functionality works;
2. `TRACE` and out-of-policy methods remain rejected;
3. Multiple security chains/catch-all deny preserve behavior;
4. Tenant/owner authorization is unchanged;
5. CORS/CSRF, security headers, caching, and sessions remain intact;
6. Proxy did not unexpectedly open additional HTTP methods across the whole domain.

A feature enabled on the **Bean** generally cannot apply to only one endpoint. If an organization requires vastly different risk profiles, consider splitting into a separate WebFlux application/virtual host with an independent security boundary.

### 21.3. Rollback

- Remove `PROPFIND` from the allowlist once clients migrate to the new protocol or if anomalies occur;
- Disable `setAllowSemicolon(true)` once dependent clients are gone;
- Restore strict defaults; never substitute `INSECURE_NOOP`;
- Synchronize rollback at the gateway/HTTP server so the edge does not continue accepting dangerous requests after the app closes them;
- Re-run negative tests after rollback to prove the exception is truly gone.

### 21.4. Brief Decision Record

```yaml
# Example template recorded in documentation; not a config file to create.
exception_id: DAV-PROPFIND-001
owner: team-document-api
reason: "Partner needs WebDAV metadata reads during transition period"
scope: "HTTP PROPFIND in firewall, /dav/** in security chain"
alternatives_considered:
  - "Migrate partner to REST API"
  - "Gateway adapter to internal service"
allowed_behavior: "Metadata of authorized documents"
still_denied:
  - "TRACE"
  - "COPY/MOVE/LOCK/UNLOCK"
  - "Cross-tenant/non-owner access"
  - "Encoded slashes and path traversal"
tests:
  - "StepVerifier direct firewall"
  - "WebTestClient integration"
  - "Proxy/curl end-to-end"
rollback: "Remove PROPFIND from allowlist and edge policy"
review_date: "Defined by owner prior to deployment"
```

This record ensures an exception has **an owner, rationale, end date, and evidence**, rather than becoming a permanent permissive configuration.

## 22. Anti-Patterns to Avoid

| Anti-Pattern | Why Dangerous | Alternative |
| --- | --- | --- |
| `setUnsafeAllowAnyHttpMethod(true)` just to support PROPFIND | Disables validation for all methods | Allowlist containing defaults + PROPFIND |
| `INSECURE_NOOP` | Disables all firewall checks | Keep strict |
| Enabling semicolons and encoded slashes together to "make all URIs work" | Increases parsing ambiguity | Fix URLs/opaque IDs or one tested exception |
| Manually double-decoding URLs in a WebFilter before authorization | Matchers/routers may diverge | Align parsing, prefer rejecting ambiguous URLs |
| Using `setAllowedHeaderValues(v -> true)` | Removes default character validation | Fix client encoding, extremely narrow exception |
| Testing only that PROPFIND returns HTTP 200 | May miss authz/owner checks | Test same resource with different-tenant principal |
| Making `/dav/**` `permitAll` | Leaks metadata/assets | Method-specific routes and service authz |
| Opening all WebDAV methods just because of the protocol name | Write/delete/move resource risks | Approve per method/capability |
| Assuming firewall Bean scopes only to `/dav/**` | Setters have proxy-wide scope | Add authorization/route controls; split boundaries if needed |
| Dropping `OPTIONS` from custom allowlist | Breaks CORS preflight | Inventory methods, keep OPTIONS when used |
| Using GET + method-override header for everything | Risk of semantic mismatch across layers | Support proper methods/explicit adapter |
| Treating every 400 as the firewall | May come from Netty/proxy/parser | Per-layer tracing and unit tests |
| Allowing unbounded XML because method was allowlisted | DoS/XXE/metadata leak | Separate XML parser, limits, and owner checks |
| Omitting catch-all security chain | Valid routes may bypass authn/authz | Default-deny coverage |
| Logging raw URI/tokens to debug | Log injection/sensitive data leak | Log stable metadata/tags, masking |
| Never setting an exception review date | Dangerous config persists indefinitely | Ownership/review/rollback plan |

## 23. Comprehensive Practice Exercise

A document management platform with a WebFlux API uses Spring Security 6.5+, running on `files.example.com` behind a CDN and reverse proxy. It has:

- public `GET /public/ping`;
- `GET /api/documents/{id}` requiring read scope and owner permissions;
- `PROPFIND /dav/documents/{id}` serving a legacy WebDAV client;
- `/admin/**` for ADMIN only;
- CORS preflight `OPTIONS` from a frontend on an allowed origin;
- some clients sending matrix variables `;year=2026`;
- filenames in storage containing slashes, with a proposal to use `%2F`;
- an API security chain and a DAV chain, yet no catch-all chain.

When enabling the strict firewall, partners sending `PROPFIND` receive 400; the operations team proposes allowing all methods, encoded slashes, semicolons, and all header values to fix everything at once.

### Tasks

1. Identify the Reactive firewall API and version to verify; explain differences from Servlet.
2. Classify `PROPFIND`, matrix variables, and encoded slashes by feasibility of fixing client/URL and risk level.
3. Write a `StrictServerWebExchangeFirewall` Bean opening only `PROPFIND` while retaining default methods and path rules.
4. Write a `SecurityWebFilterChain` permitting `PROPFIND` only on `/dav/**` with an appropriate scope, adding catch-all deny.
5. Explain why a proxy-wide method allowlist is not per-route authorization.
6. Create a functional route/handler stub for `PROPFIND` without assuming the firewall implements WebDAV itself.
7. Specify checks for `Depth`, XML body, owner/tenant, metadata visibility, and caching.
8. Propose how to convert storage keys containing slashes into opaque IDs.
9. For matrix variables, write an option using query parameters and an option temporarily enabling `setAllowSemicolon(true)`; list additional tests needed.
10. Use `StepVerifier` to test `PROPFIND` pass, `GET`/`OPTIONS` pass, and `TRACE` fail.
11. Use `WebTestClient` to test that `PROPFIND` on a public path is not automatically authorized and wrong tenants are denied.
12. Use `curl`/HTTP clients via origin and gateway to distinguish firewall 400s from router/proxy 405s.
13. Verify CORS preflight, cookies/CSRF if applicable, and WebSocket/HEAD if used by the application.
14. Write an exception record covering owner, rationale, scope, tests, review date, and rollback.
15. Prove `ServerExchangeRejectedHandler` returns no raw exception messages or credentials.

### Answer Guide

- The most justified exception is **PROPFIND** because a real client protocol needs it; routes must still be protected at web/service layers.
- Do not open encoded slashes if they can be replaced with opaque IDs; matrix variables should migrate to query parameters if the client can be changed.
- `setAllowedHttpMethods` in Reactive on 6.5.x takes `Collection<HttpMethod>`; `HttpMethod.valueOf("PROPFIND")` handles extension methods.
- `OPTIONS` is already allowed by default in the strict firewall, yet CORS policy still requires valid configuration.
- Keep `TRACE` blocked, and disallow out-of-scope `COPY`/`MOVE`/`LOCK`.
- When relaxing semicolons, security matchers and routers may interpret paths differently through proxies; negative tests must prove no bypass.
- A user holding `SCOPE_dav.metadata.read` must still be denied when the document belongs to another tenant.
- Separate tests: **firewall → WebFilterChainProxy/ApplicationContext → reverse proxy/end-to-end**.
- Every exception needs an owner, review deadline, metrics, and rollback; never use no-op or accept-all.

## 24. Acceptance Checklist

- [ ] Verified Spring Security version/API and confirmed the application truly runs WebFlux Security.
- [ ] Documented explanation of **why** the client/protocol requires the exception.
- [ ] Attempted URI/client/gateway fixes before relaxing path rules.
- [ ] Only a single `StrictServerWebExchangeFirewall` Bean is picked up by the infrastructure.
- [ ] Method allowlist adds only necessary extension methods.
- [ ] `TRACE` and other out-of-policy methods remain blocked.
- [ ] Neither `setUnsafeAllowAnyHttpMethod(true)` nor `INSECURE_NOOP` is enabled.
- [ ] Semicolons, encoded slashes/percents, backslashes, and nulls are not enabled in bulk.
- [ ] If matrix variables are allowed, tests protect public/private/admin matchers.
- [ ] Host/forwarded headers match topology; client-supplied headers are not trusted blindly.
- [ ] Baseline header validation preserved; any encoding exception is reviewed/tested.
- [ ] Parameter values/duplicate fields are validated at the proper layer.
- [ ] Security chains have coverage/default-deny; extension methods are allowed only on required routes.
- [ ] Authentication and method/service authorization check owner/tenant.
- [ ] Dedicated validation and resource limits exist for XML, bodies, `Depth`, metadata, and responses.
- [ ] CORS OPTIONS/CSRF/session/HEAD and security headers regressed after changes.
- [ ] `StepVerifier`, `WebTestClient`, and proxy E2E tests executed in authorized environments.
- [ ] No credentials/raw inputs leaked via rejection responses/logs/metrics.
- [ ] Clear owner, review date, exception expiration, and rollback steps established.

## References

- [Spring Security — Reactive ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html): strict defaults, Bean customization, semicolons, and HTTP methods.
- [Spring Security 6.5 Javadoc — StrictServerWebExchangeFirewall](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html): setter signatures, URL rules, predicates, and default methods.
- [Spring Security — Javadoc ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerWebExchangeFirewall.html): request filtering contract.
- [Spring Security — Javadoc WebFilterChainProxy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/WebFilterChainProxy.html): firewall position before security chains.
- [Spring Framework — HttpMethod Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/HttpMethod.html): `HttpMethod.valueOf(String)` and method constants.
- [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): method/path authorization and deny by default.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): service-layer authorization.
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): preflight and allowed methods.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): protecting cookie/session operations.
- [Spring Framework — Functional WebFlux Endpoints](https://docs.spring.io/spring-framework/reference/web/webflux-functional.html): method and request-predicate routing.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): WebFlux integration testing.
- [RFC 4918 — HTTP Extensions for Web Distributed Authoring and Versioning (WebDAV)](https://www.rfc-editor.org/rfc/rfc4918.html): PROPFIND, Depth, WebDAV methods, and responses.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP methods, field semantics, and status codes.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message framing at proxies/servers.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): percent-encoding, path segments, and dot segments.
- [OWASP — HTTP Verb Tampering](https://owasp.org/www-community/attacks/HTTP_Verb_Tampering): inconsistent method handling risks.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): URL/path normalization risks.
