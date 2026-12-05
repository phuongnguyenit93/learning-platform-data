# Evaluating Configuration When Upgrading from a Version Without a Reactive Firewall

## 1. Upgrade Scenario: Why Does a Working WebFlux Application Suddenly Return 400?

A **Spring WebFlux** system using Spring Security has operated for years behind a reverse proxy. The application has endpoint groups:

- `/public/**`: public resources;
- `/api/**`: bearer token or session depending on architecture;
- `/admin/**`: administrative resources;
- `/files/{id}`: user- and tenant-scoped data;
- `/legacy/**`: a few older clients still send URLs with semicolons or encoded slashes.

The operations team plans to upgrade Spring Security and Spring Boot. Before the upgrade, requests like `GET /legacy;client=old/items` were handled in a specific way by the reverse proxy and WebFlux handler. After the upgrade, some requests unexpectedly receive **HTTP 400**, the `TRACE` method gets rejected early, several legacy headers never reach the handler, and a WebFilter mutating headers may error when interacting with a new request wrapper.

A hasty reaction is often trying to "restore the old behavior": adding `setAllowSemicolon(true)`, `setAllowedHeaderValues(v -> true)`, or even replacing the firewall with `INSECURE_NOOP`. Doing so may keep a legacy API working while opening the door to **URL interpretation discrepancies among the gateway, security matchers, and controllers**.

**The goal of this lesson is to evaluate security changes during an upgrade, keep strict defaults whenever possible, diagnose breaking changes accurately, and introduce only minimal exceptions backed by evidence.**

This lesson belongs to the **Firewall on Reactive** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module covers HTTP and browser defense layers in Spring Security — CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection — for both Servlet and Reactive. The document topic is **"Evaluating Configuration When Upgrading from a Version Without a Reactive Firewall"**: establishing an upgrade workflow grounded in **actual versions, security chain configuration, request parsing, proxies, testing, and operations**.

### What Will You Learn?

After this lesson, you will be able to:

1. Distinguish versions **lacking the firewall class**, versions **having the class yet not integrating it or selecting the Bean**, and versions **actively enforcing the strict firewall**.
2. Read the exact version from resolved dependencies and inspect `ServerWebExchangeFirewall`, `StrictServerWebExchangeFirewall`, `WebFilterChainProxy`, and `ServerExchangeRejectedHandler` APIs.
3. Analyze risks when an upgrade alters **where requests are blocked** or **how headers/paths are wrapped**, even when application code did not change.
4. Evaluate existing configurations for methods, semicolons, URL encoding, hostnames, headers, query parameters, and security chain coverage.
5. Author a regression matrix covering valid clients, dangerous requests, CORS/CSRF, sessions, object-level authorization, and proxy normalization.
6. Verify that firewall/rejection handler Beans are **actually used by Spring Security**, not merely present in the ApplicationContext.
7. Design canary, alerting, feature-compatibility, error-handling, and rollback strategies without disabling defenses.
8. Recognize Servlet/Reactive differences, Cloud Gateway interactions with request wrappers, and additional migration requirements.

## 2. First Warning: API History Is Not a Straight Line of "Absent Before 6.4"

Javadoc for the Reactive firewall APIs in modern Spring Security branches commonly specifies **Since: 6.4**. For example, `StrictServerWebExchangeFirewall` and `ServerWebExchangeFirewall` follow that milestone in 6.4+/6.5 documentation. However, **older maintenance branches received backports**: 5.7.x branch Javadoc marks `StrictServerWebExchangeFirewall` since **5.7.13**, while documentation for 6.2.8 and 6.3.4 already lists the Reactive firewall package. Thus, stating "Spring Security 6.3 has no Reactive firewall" is **insufficiently accurate**.

**The right way to verify is inspecting the running artifact and runtime flow, rather than treating `@since` as a simple numeric version threshold.**

| Situation Encountered During Upgrade | Reasonable Conclusion | Action Needed |
| --- | --- | --- |
| Target jar lacks `ServerWebExchangeFirewall` | This API is absent in that artifact | Pick a version migration path; do not copy new API code |
| Class exists in jar yet proxy does not call it | May be a backport/API lacking wiring, or app does not use the expected proxy | Inspect `WebFilterChainProxy` and run real tests |
| Proxy has default strict firewall | New request shapes may be rejected earlier | Evaluate compatibility and negative tests |
| Exposed custom Bean yet behavior unchanged | Bean may not be wired in that version/config | Test with a marker policy and check patch issues/history |
| Already had firewall yet upgrading further | Wrapper/header/matcher behavior can still change | Run regressions; never treat as a "no-impact" upgrade |
| App has both Spring MVC and WebFlux | May be running Servlet security instead of Reactive | Confirm application type, active beans/proxy |

### 2.1. Four-Question Verification Checklist

Before editing configuration:

1. **Does the class exist?** Check the actual `spring-security-web` version.
2. **Does the proxy execute the firewall?** Verify `WebFilterChainProxy.filter(...)` passes through `getFirewalledExchange(...)`.
3. **Is the custom Bean selected by the proxy?** Do not merely assert `@Autowired ServerWebExchangeFirewall` exists.
4. **Which layer blocked the request?** CDN/HTTP parser/firewall/authentication/controller can all return 400 or 4xx.

Only by answering all four questions do you know whether you are introducing **a new defense mechanism** or altering how an existing mechanism executes.

### 2.2. Meaningful Historical Milestones When Reviewing

- `WebFilterChainProxy` is a long-standing Reactive component (`@since 5.0`), yet **the existence of the proxy does not prove every version enforced a strict HTTP firewall**.
- The current Reactive firewall API is clearly documented from 6.4+.
- Some older maintenance branches backported classes/logic, so `StrictServerWebExchangeFirewall` may appear in 5.7.x, 6.2.x, or 6.3.x.
- In October 2024, Spring Security tracked issues where **`ServerWebExchangeFirewall` Beans were not automatically picked up** (#15974) and **`ServerExchangeRejectedHandler` Beans were not used** (#15975); those issues were addressed in project history. When investigating an older version, inspect the actual fix/patch and **test wiring**, rather than copying unverified old workarounds.
- Issues involving header wrappers and Spring Cloud Gateway (`StrictFirewallHttpHeaders`, mutations, and `HttpHeaders.writableHttpHeaders`) demonstrate that upgrades can affect code **mutating request headers**, not just rejected URLs.

Do not claim a given issue affects **every** Spring Boot or Spring Security release. Cross-check the exact patch, shared libraries, BOM, and integration tests.

## 3. Freeze a Baseline Before Changing Versions

A security migration should not begin by adding Beans. First record **versions, security configurations, request patterns, and existing behaviors**.

### 3.1. Baseline Table

| Item | What to Record Before Upgrading | Why It Matters |
| --- | --- | --- |
| Spring Boot/Framework/Security | Exact version of each artifact | BOMs can override and backport |
| Reactive runtime | Reactor Netty or another server adapter | HTTP parsers can reject before the firewall |
| Application type | `REACTIVE` or `SERVLET` | Determines which proxy/filters actually execute |
| Proxy/CDN/WAF | Version, route rewrites, method policies, Host forwarding | Can normalize/return 4xx before origin |
| Security chains | Order, `securityMatcher`, `authorizeExchange`, fallback | Unmatched URLs may go unprotected |
| Authentication | Bearer, session, Basic, OAuth2, mTLS | 401/403/session behavior may change |
| CORS/CSRF | Allowed origins/methods, token flow | Preflight and state-changing requests |
| URL patterns | Semicolons, double slashes, encoded slashes/percents, matrix variables | Strict inputs may be rejected |
| HTTP methods | GET/HEAD/OPTIONS/POST/PUT/PATCH/DELETE and extensions | Strict default set is not "every method" |
| Header/parameter quirks | Legacy User-Agent, duplicate Authorization, repeated query keys | Character validation can cause 400 or downstream errors |
| Response headers/cache | HSTS, CSP, nosniff, no-store, CDN caching | Early rejections may skip chain headers |
| Object authorization | Owner/tenant checks | Firewall does not replace data-level permissions |

### 3.2. Dependency Inspection Commands for Learners' Projects

The examples below are **reference commands** for implementers in their own environments; this article-authoring step **does not run builds** or modify other project files.

With Maven:

```bash
mvn dependency:tree -Dincludes=org.springframework.security

mvn dependency:tree -Dincludes=org.springframework:spring-webflux
```

With Gradle:

```bash
./gradlew dependencyInsight \
  --dependency spring-security-web \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-security-config \
  --configuration runtimeClasspath
```

Also cross-check `spring-web`, `spring-webflux`, Reactor Netty, Spring Cloud Gateway, and Java versions under the BOM. Successful compile-time imports **do not prove** an old jar is absent at runtime due to packaging/container dependency conflicts.

### 3.3. Distinguish "Tests Are Using the New Version" from "Production Is Using the New Version"

When Docker/OCI images, staging clusters, canary deployments, or multiple service instances exist, record:

- versions inside the built artifact;
- runtime versions of each traffic-serving instance;
- feature flags, profiles, and security Beans differing by environment;
- proxy/ingress policies for that environment;
- request IDs or instance IDs to correlate responses with exact versions.

If error logs come from an old instance while the team reads dependencies for the new branch, firewall diagnostics will be wrong.

## 4. Right Mindset: The New Firewall Adds Request Checks Before Security Chains

### 4.1. Flow of Versions Lacking Integrated Firewall Layer

In a Reactive application **truly lacking or not activating the corresponding HTTP firewall**, picture:

```text
Client
  → Gateway / HTTP parser
  → WebFilterChainProxy
  → SecurityWebFilterChain (authentication/authorization/CSRF)
  → WebFlux router
  → Service
```

Never assume that lacking a Reactive firewall meant **every** dangerous input was accepted; the gateway, Netty, or WebFlux parser could still reject early. Lacking this layer only means the same strict checking strategy was absent at that spot.

### 4.2. Flow of Versions with the Strict Firewall

```mermaid
flowchart TD
    A["HTTP client"] --> B["CDN / Reverse proxy"]
    B --> C["Reactor Netty / HTTP parser"]
    C --> D["WebFilterChainProxy"]
    D --> E{"StrictServerWebExchangeFirewall"}
    E -- "ServerExchangeRejectedException" --> F["ServerExchangeRejectedHandler"]
    F --> G["Default 400 response"]
    E -- "Accepted exchange" --> H["Select first matching SecurityWebFilterChain"]
    H --> I["Authentication / authorization / CSRF / headers"]
    I --> J["WebFlux handler"]
    J --> K["Service owner/tenant validation"]
```

`WebFilterChainProxy` invokes `ServerWebExchangeFirewall#getFirewalledExchange(exchange)`; if the publisher emits `ServerExchangeRejectedException`, the proxy calls `ServerExchangeRejectedHandler`. The default handler `HttpStatusExchangeRejectedHandler` sends **HTTP 400**.

Important considerations during upgrades:

- Rejections can occur **before controllers, authn/authz, and chain WebFilters execute**.
- A URL allowed by the firewall is not necessarily authorized for the user.
- A 400 response is not always from the firewall: Netty/proxy/validation can also return 400.
- If no `SecurityWebFilterChain` matches, the proxy may delegate to the original chain without executing configured security filters. Coverage/default-deny is required.

### 4.3. Layer Responsibilities Remain Unchanged

| Layer | Responsibility | What Not to Expect |
| --- | --- | --- |
| Edge/CDN | TLS, WAF/rate limits, routing, parser policies, caching | Does not replace method/resource authorization in services |
| Netty/HTTP parser | Framing, HTTP syntax, header limits | Does not understand full document business logic |
| Reactive firewall | Request shape and URL/header/parameter checks | Does not authorize users by record ID |
| Security chains | Authentication, URL/method authorization, CSRF, CORS | Does not guarantee owner/tenant if rules are too broad |
| WebFlux handler/service | Business input validation and resource permissions | Does not resolve upstream parser differentials |

**The upgrade goal is adding a defense layer, not shifting other layers' responsibilities onto the firewall.**

## 5. Behavioral Changes to Expect

### 5.1. Default HTTP Method Set

`StrictServerWebExchangeFirewall` allows by default:

```text
DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT
```

HTTP methods outside this set, such as `TRACE`, may be rejected. If the application uses an extension protocol like WebDAV `PROPFIND`, evaluate **each specific method** and add it deliberately to the allowlist rather than disabling validation altogether.

**Remember:** Allowing a method at the firewall neither permits routes/handlers to execute nor grants data access permissions.

### 5.2. URL Patterns Whose Outcomes May Change

| Test Input | Concern | Preferred Handling |
| --- | --- | --- |
| `/api/../admin` | Dot segments and security matcher bypass | Normalize at an intentional layer or reject; test admin auth |
| `/api//private` | Double slashes and route selection | Keep URI design simple |
| `/catalog;year=2026/items` | Matrix variables/semicolons | Prefer query parameters; relax only after threat modeling |
| `/files/team%2Ffinance` | Encoded slash | Opaque ID instead of storage path |
| `/files/team%252Ffinance` | Double percent decode | Avoid inconsistent repeated decoding |
| `/api%5Cprivate` | Backslash potentially treated as separator | Keep default rejection |
| `/path%00suffix` | Null/control characters | Keep default rejection |
| `/path%0D%0Asuffix` | CR/LF injection risk | Keep default rejection |

The strict firewall provides individual toggles such as `setAllowSemicolon(boolean)`, `setAllowUrlEncodedSlash(boolean)`, and `setAllowUrlEncodedPercent(boolean)`. However, **there is no safe mechanism to disable all normalization checks**; Javadoc warns that some constraints cannot be turned off.

A payload may be rejected by the HTTP server/proxy **before** the firewall. Tests should identify which layer handled it rather than demanding one fixed status for every raw path.

### 5.3. Header Names/Values and Parameter Names

An upgrade may uncover:

- Header names/values containing invalid code points or control characters.
- Legacy `User-Agent` values decoded differently at the proxy/HTTP server.
- Requests wrapped via `StrictFirewallHttpHeaders` interacting differently with downstream filters mutating headers.
- Query parameter names containing disallowed characters.
- Cloud Gateway/TokenRelay integrations assuming a specific writable `HttpHeaders` implementation.

By default, Spring Security checks characters in **header names, header values, and parameter names**. `setAllowedParameterValues(Predicate<String>)` also exists; **the default predicate for parameter values allows all values**, which does not replace business-layer validation.

### 5.4. Hostnames and Forwarded Headers

`setAllowedHostnames(Predicate<String>)` allows enforcing a host allowlist when needed; the default predicate imposes no enterprise hostname restriction. Yet if origin behind a gateway sees an internal `Host`, a misconfigured host allowlist can block every request.

Verify carefully:

- Which `Host` header origin sees;
- Whether `Forwarded`/`X-Forwarded-Host` are overwritten/sanitized by a **trusted proxy**;
- HTTPS termination/HSTS/redirect policies;
- That `Host` is never used instead of owner/tenant authorization.

## 6. An Often-Overlooked Milestone Difference: Bean Exists Yet Proxy Does Not Use It

Spring Security previously had issue [#15974](https://github.com/spring-projects/spring-security/issues/15974) noting **`ServerWebExchangeFirewall` Beans exposed yet not used by infrastructure**, and [#15975](https://github.com/spring-projects/spring-security/issues/15975) similarly for `ServerExchangeRejectedHandler`. Those issues have patch/branch fix history; therefore, **never equate "Bean in ApplicationContext" with "behavior is active."**

### 6.1. What Must Be Confirmed

1. The runtime Spring Security version provides `WebFilterChainProxy.setFirewall(...)` and the corresponding handler setter.
2. Spring Security WebFlux configuration is loaded into the right application context.
3. `WebFilterChainProxy` is registered in the real WebFilter chain without duplicates or custom overrides.
4. The custom `ServerWebExchangeFirewall` Bean is applied by the proxy per that exact version's mechanism.
5. The custom `ServerExchangeRejectedHandler` Bean is also applied by the proxy.
6. Integration tests demonstrate **behavior distinct from defaults** to prove wiring.

### 6.2. Why Not Copy Old Workarounds?

Some historical issues show using a `BeanPostProcessor` to modify `WebFilterChainProxy` directly, sometimes using `ServerWebExchangeFirewall.INSECURE_NOOP` to diagnose wiring. **That is not a recommended configuration**: `INSECURE_NOOP` skips checks and can remove all protection.

Preferred approaches:

- Upgrade to a patch release that fixed wiring in your branch after verifying compatibility.
- Use official Bean customization when supported by the version.
- If infrastructure forces keeping an older version, evaluate a security-reviewed, tested maintenance approach; **never use no-op**.
- Any custom wiring must test both valid and dangerous requests to avoid duplicate proxies or skipped security chains.

### 6.3. Test Plan to Confirm a Custom Bean

One technique is configuring a **test-only policy** differing from defaults: allow `GET, HEAD, POST, OPTIONS` while **disallowing PUT**. The default strict firewall permits PUT, so a PUT reaching Spring acts as a probe for the custom policy.

However:

- Default `PUT` might return `403` from CSRF or `405` from a handler.
- `400` might come from the parser, so check rejected handler invocation or a test-only marker header.
- If the app uses different routes/chains, choose matching endpoints and authentication fixtures.
- After proving Bean wiring, **never carry test-only restrictions or marker headers into production**.

## 7. Customizing the Firewall via a Bean Using the Right API When Supported

For Spring Security Reactive 6.4+/6.5.x (verify exact patch Javadoc), Bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class ReactiveFirewallConfiguration {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        return new StrictServerWebExchangeFirewall();
    }
}
```

A strict Bean with no setters merely repeats default behavior; if no customization is needed, **do not create a separate Bean**.

### 7.1. Key Signature When Migrating Old Code

`StrictServerWebExchangeFirewall` Javadoc on 6.5.x declares:

```java
void setAllowedHttpMethods(Collection<HttpMethod> allowedHttpMethods)
```

Example custom allowlist only when the API genuinely uses just these methods:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class RestrictMethodsConfiguration {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();

        firewall.setAllowedHttpMethods(List.of(
            HttpMethod.GET,
            HttpMethod.HEAD,
            HttpMethod.POST,
            HttpMethod.OPTIONS));

        return firewall;
    }
}
```

Do not declare `ReactiveFirewallConfiguration` and `RestrictMethodsConfiguration` simultaneously if both create Beans of the same type in one context. Choose **one** reviewed policy.

**Different from Servlet:** Servlet's `StrictHttpFirewall` takes `Collection<String>`; never copy `List.of("GET", "POST")` into Reactive when Javadoc requires `Collection<HttpMethod>`. The Reactive reference page may still show string lists from another version; prioritize the signature from the real jar.

### 7.2. Retain OPTIONS and HEAD

Some teams "reduce surface area" to GET/POST and inadvertently break CORS preflight `OPTIONS` or `HEAD` requests. Inventory actual methods before editing the allowlist; **allowing OPTIONS at the firewall does not configure CORS policy**.

### 7.3. Never Enable Dangerous Switches

```java
// NEVER use to fix compatibility errors in production:
firewall.setUnsafeAllowAnyHttpMethod(true);

// Nor replace with:
ServerWebExchangeFirewall.INSECURE_NOOP
```

Relaxing method validation like this can permit methods that controllers/proxies/security policies have not consistently guarded.

## 8. Legacy Scenarios: Semicolons, Encoded Slashes, and URL Redesign

### 8.1. Matrix Variables / Semicolons

Legacy client:

```text
GET /catalog;color=red/products;year=2026
```

The strict default rejects semicolons, so requests may change from 200/404 before upgrading to 400 afterward.

**Preferred approach:**

```text
GET /catalog/products?color=red&year=2026
```

The handler validates `color/year` per domain rules and the service still verifies permissions/tenants if needed. When clients cannot be upgraded immediately, consider:

```java
firewall.setAllowSemicolon(true);
```

Yet this setter affects **all requests traversing the same `WebFilterChainProxy`**, not just `/catalog/**`. Test `/admin;mode=public/users`, `/api;ignored=1/private`, and proxy normalization before approving the exception.

### 8.2. Encoded Slashes and Storage Keys

A legacy client with key `team/finance/report` sends:

```text
GET /files/team%2Ffinance%2Freport
```

Instead of relaxing `setAllowUrlEncodedSlash(true)`, use an opaque ID:

```text
GET /files/5939f96a-6d96-4a21-94b6-bb1a955c1203
```

The service looks up the internal storage key by ID and checks owner/tenant. Never append raw paths to the filesystem; never assume enabling encoded slashes guarantees security matchers and handlers agree on the route.

### 8.3. If a Transitional Exception Is Unavoidable

Record thoroughly:

- which client, traffic share, and why it cannot be fixed early;
- which setter, and why only that setter;
- security chain coverage and service authorization after relaxation;
- negative tests across URL variants, methods, and tenants;
- direct origin vs. CDN/proxy behavior;
- exception expiration and rollback/revocation conditions.

Never enable semicolons, encoded slashes, encoded percents, encoded periods, backslashes, nulls, and CR/LF **all at once** just to "make tests pass."

## 9. SecurityWebFilterChain: Migration Can Expose Pre-Existing Gaps

A new strict firewall may reject some ambiguous URLs before security chains; however, it must not be treated as a substitute for authorization configuration.

### 9.1. Example Security Chain Covering All URLs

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
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http.authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
```

This is merely an authorization fixture. Applications must configure proper authentication mechanisms, CORS/CSRF/security headers, and method security per use case.

### 9.2. Chain Coverage Issues

When multiple `SecurityWebFilterChain` instances exist:

```text
Chain 1: /api/**  (Bearer auth)
Chain 2: /admin/** (ADMIN)
Chain 3: remainder (public allowlist + denyAll)
```

The firewall runs before chain selection. If **no chain matches** a valid exchange, `WebFilterChainProxy` can delegate to the WebFlux handler without executing security filters from the intended chains. Never confuse "having a strict firewall" with "every route has authn/authz."

Specifically test:

- new `/api/v2/**` routes;
- `/admin;value=1/**` if semicolons are enabled;
- encoded path variants through the proxy;
- health/docs/static resources;
- actuator endpoints if enabled;
- `@Order` and `securityMatcher` ordering rules.

### 9.3. Object-Level Authorization Remains Mandatory

Suppose `GET /api/documents/42` requires `authenticated`. Alice and Bob are both authenticated, yet only Alice owns document 42. Decisions must reside in **service/method/repository**, not just `.authenticated()`:

```text
Valid HTTP method/path
  → Correct security chain selected
  → Principal authenticated
  → Service verifies document.tenantId and ownerId
  → Only then is content read
```

Post-upgrade, abnormal URLs may be rejected earlier; that does not prove documents are protected when requests use completely valid URLs.

## 10. Rejection Handler and Changes in Error Responses

`StrictServerWebExchangeFirewall` emits `ServerExchangeRejectedException`. `WebFilterChainProxy` catches this exception type and uses `ServerExchangeRejectedHandler`, where default `HttpStatusExchangeRejectedHandler` returns **HTTP 400**.

If the API contract requires a different status:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

@Configuration
class RejectionPolicyConfig {

    @Bean
    ServerExchangeRejectedHandler rejectedHandler() {
        return new HttpStatusExchangeRejectedHandler(
            HttpStatus.NOT_FOUND);
    }
}
```

**This configuration changes the response status; it does not make rejected requests valid.** It is an alternative to the default 400 and requires verifying Bean wiring for the exact version.

### 10.1. Statuses Do Not Mean the Same Thing

| Status | Typical Source | Do Not Misattribute |
| --- | --- | --- |
| `400` | Firewall, HTTP parser, gateway, Bean Validation | Does not prove strict firewall rejection on its own |
| `401` | Authentication entry point | Not a default method/path shape error |
| `403` | Authorization or CSRF | Not a default `ServerExchangeRejectedException` |
| `404` | Router miss or custom rejection handler | Do not automatically assume endpoint does not exist |
| `405` | Handler does not support HTTP method | Firewall may have allowed the method through |
| `415` | Unsupported Content-Type | Message reader, not necessarily firewall |
| `502`/`503` | Proxy/upstream | Spring may never have received the request |

### 10.2. Never Reflect Dangerous Requests

A custom JSON rejected handler should return a fixed body:

```json
{"error":"invalid_http_request"}
```

Do not put `exception.getMessage()`, raw URIs, queries, cookies, `Authorization`, or stack traces in responses or routine logs. Firewall 400 responses may be created **before the selected security chain adds security headers**, so check `Content-Type`, `Cache-Control`, `nosniff`, and HSTS/CSP per topology over HTTPS/edge.

## 11. Unexpected Consequence: Request Wrappers and Header Mutations

This is a frequently overlooked part of migrations. The Reactive strict firewall does not merely reject inputs; it can also **wrap `ServerWebExchange`/requests/headers** to control how downstream WebFilters access data.

Historical issues such as [#16002](https://github.com/spring-projects/spring-security/issues/16002) and [#16069](https://github.com/spring-projects/spring-security/issues/16069) documented interactions among `StrictFirewallHttpHeaders`, `HttpHeaders.writableHttpHeaders`, and request mutation operations across certain combinations of Spring Security, Spring Framework, and Spring Cloud Gateway.

### 11.1. Symptoms

A `WebFilter` or Spring Cloud Gateway `TokenRelay` reads wrapped headers and attempts to replace a bearer token:

```text
ServerWebExchange
  → Strict firewall request wrapper
  → WebFilter/Gateway mutates headers
  → UnsupportedOperationException or loss of wrapper validation
```

Depending on version, errors can occur when calling `exchange.mutate()`, `request.mutate().headers(...)`, or when a library attempts to obtain writable headers from a read-only view.

**Do not claim every patch hits this error.** This illustrates why testing path rejections alone is insufficient when upgrading WebFlux infrastructure.

### 11.2. A Safe Integration Test

In tests, create a downstream WebFilter that only adds a **test header** on a mutated request (without touching real credentials):

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.WebFilter;
import reactor.core.publisher.Mono;

@Configuration
class RequestMutationCompatibilityTestConfig {

    @Bean
    WebFilter testRequestMutation() {
        return (exchange, chain) -> {
            var newRequest = exchange.getRequest().mutate()
                .header("X-Compatibility-Probe", "ok")
                .build();

            return chain.filter(exchange.mutate()
                .request(newRequest)
                .build());
        };
    }
}
```

**Use this Bean only in test configurations.** It tests that the mutation API does not throw when the wrapper is active, yet does not fully prove header validation remains intact after mutation. For real cases, also test that invalid headers **still cannot pass through infrastructure** and that security chains apply properly. Note that WebFilter ordering can affect whether the probe runs before or after `WebFilterChainProxy`; check actual position rather than assuming.

### 11.3. Upgrade Patches and Test Integration Before Applying Workarounds

Preferred steps:

1. Record exact versions of Spring Security, Spring Framework, Spring Cloud Gateway, and Reactor Netty.
2. Reproduce with the identical filter/mutation sequence.
3. Cross-check actual issues/fixes/patches.
4. Upgrade to compatible versions and run unit + real-server + gateway tests.
5. If a custom wrapper/interceptor is needed, review its threat model so strict validation is not accidentally bypassed.
6. **Never use `INSECURE_NOOP`** merely to get `TokenRelay` working.

## 12. Inventory Real HTTP Paths and Proxies Before Upgrading

### 12.1. What Often Differs Between Dev and Production

| Component | Direct Dev | Production Through Proxy |
| --- | --- | --- |
| HTTP protocol | Usually HTTP/1.1 | Browser HTTP/2/3, upstream possibly HTTP/1.1 |
| Host | `localhost`/`127.0.0.1` | Public host or internal host after rewrite |
| Path | Raw target nearly as sent by client | May be decoded, normalized, or prefix-stripped |
| TLS | Possibly HTTP | TLS terminated at edge/proxy |
| CORS | Simulated same-origin | True cross-origin |
| Authentication | Test tokens/mocks | Cookies, bearer, OAuth2, mTLS |
| Headers | Minimal middleware | WAF, TokenRelay, tracing, forwarded headers |
| Cache | None | CDN/reverse proxy caching |
| Error source | Origin/test client | Edge, parser, security, router |

If you only test `MockServerWebExchange`, you have not tested the real HTTP server parser, proxy normalization, or real header mutation.

### 12.2. NGINX as a Typical Example

In NGINX, `$request_uri` represents the original request URI (possibly including query), whereas `$uri` is the current normalized URI or one altered by rewrites. `location` is generally matched against the normalized URI, and `proxy_pass` with vs. without a URI part can change the request-target upstream receives.

For example, `/api/../admin` may become `/admin` before Spring. If the rewritten request routes to the admin chain and lacks the ADMIN role, `403` can be a safe outcome; the Spring firewall **may never have seen `..`**.

**Never disable proxy normalization just to "ensure the firewall sees the raw payload."** If the edge actively rejects payloads, that is a valid defense layer; what matters is that edge and origin do not create bypasses.

### 12.3. Safe Proxy Logging

Logs should include a system-controlled request ID, timestamp, edge/upstream status, instance ID, and duration. Avoid logging `$request_uri`, `$args`, `Authorization`, cookies, or exception messages containing raw inputs.

When analyzing raw-vs-normalized paths is necessary, collect them only in isolated staging with dummy data, short retention, and restricted access.

## 13. Building a Compatibility Matrix from Pre-Upgrade Behavior

Do not build a test suite containing only blocked payloads. Record **legitimate clients** to catch breaking changes.

| Use Case | Valid Request | Risk After Enabling Strict | Expectation |
| --- | --- | --- | --- |
| Browser frontend | `OPTIONS` CORS preflight | Custom allowlist drops OPTIONS | Preflight still follows policy |
| Metadata fetch | `HEAD /files/{id}` | Custom allowlist drops HEAD | Still served per permissions |
| Standard CRUD | GET/POST/PUT/PATCH/DELETE | Method allowlist too narrow | API-supported methods keep working |
| Legacy matrix variables | `/catalog;v=1/items` | Strict rejects semicolons | Prefer changing URL; if relaxed, test |
| File ID with slash | `/files/a%2Fb` | Strict rejects encoded slashes | Use opaque IDs or migration plan |
| WebDAV client | `PROPFIND /dav/...` | Method outside defaults | Evaluate each extension method |
| OAuth2 callback | Query state/code and redirect | Header/param/callback flow | Does not break auth flow |
| Gateway TokenRelay | `Authorization` header mutated | Read-only wrapped header behavior | TokenRelay works; validation remains |
| Browser session | Cookie login/logout | CSRF, SameSite, redirects, cache | Session/CSRF still protect |
| Frontend reading 4xx JSON | CORS headers on errors | Rejection before selected chain | API error contract meets policy |
| Admin URL | `/admin/**` | Proxy rewrite/chain matcher | Leaks no unauthorized content |

Classify clearly:

- **Expected and desired differences:** `TRACE` rejected, unnormalized URLs blocked.
- **Regressions breaking legitimate clients:** legitimate extension methods blocked or legacy headers misparsed.
- **Configuration/architecture bugs:** missing security chains, proxy trusting forged forwarded headers, services missing owner checks.
- **Upgrade integration bugs:** Beans not wired or wrapper/TokenRelay mutation broken.

## 14. Designing Tests at Three Levels: Firewall, HTTP Server, and Edge

### 14.1. Level A — Direct Firewall Tests

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.test.StepVerifier;

class StrictFirewallMigrationTest {

    private final StrictServerWebExchangeFirewall firewall =
        new StrictServerWebExchangeFirewall();

    @Test
    void normalGetIsAccepted() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/public/ping").build());

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .expectNextCount(1)
            .verifyComplete();
    }

    @Test
    void traceIsRejected() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest
                .method(HttpMethod.TRACE, "/public/ping")
                .build());

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }
}
```

This test verifies **API/class behavior**; it does not prove the Bean is used by the proxy.

### 14.2. Level B — Real HTTP Server

Use `@SpringBootTest(webEnvironment = RANDOM_PORT)` with `WebTestClient.bindToServer()` or another real HTTP test client. The goal is traversing real Reactor Netty and Spring Security.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.HttpMethod;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "spring.main.web-application-type=reactive")
class ReactiveFirewallUpgradeHttpTest {

    @LocalServerPort
    int port;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToServer()
            .baseUrl("http://127.0.0.1:" + port)
            .build();
    }

    @Test
    void publicGetStillWorks() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void traceIsNotAllowedInNormalDeployment() {
        client.method(HttpMethod.TRACE)
            .uri("/public/ping")
            .exchange()
            .expectStatus().isBadRequest();
    }
}
```

**Assumptions:** The test uses Spring Boot 3.5.x/Java 17+ with a `GET /public/ping` controller fixture, default strict firewall, default 400 handler, and the server forwarding `TRACE` requests to Spring. If Netty/edge rejects `TRACE` first, the status may differ; classify the source. On Spring Boot 4.x, verify package/imports of test annotations.

### 14.3. Level C — End-to-End Through Proxy

In authorized staging:

```bash
# Bash syntax; use curl.exe on PowerShell if needed.
curl --http1.1 -i --path-as-is \
  'http://127.0.0.1:8080/public/ping'

curl --http1.1 -i --path-as-is \
  'http://127.0.0.1:8080/api/../admin/reports'

curl --http1.1 -i --path-as-is \
  'https://staging.example.test/api/../admin/reports'

curl --http1.1 -i --path-as-is \
  'https://staging.example.test/catalog;v=1/items'
```

Never use real bearer tokens/cookies in samples, and never disable TLS certificate validation with `--insecure`. `curl --path-as-is` limits curl's own dot-segment normalization; **proxies/servers can still behave differently**. Compare direct origin and edge with the same test identity, request ID, and version.

### 14.4. Do Not Confuse `bindToApplicationContext` with a Real Server

`WebTestClient.bindToApplicationContext(context)` executes WebFlux processing over mock requests/responses—useful for testing security configuration, yet bypassing HTTP parsers/sockets. `bindToServer()` connects to a real HTTP server. An upgrade altering the Reactor Netty parser is only fully observed in real server tests.

## 15. Testing Whether Beans Take Effect: Using a "Policy Marker" in a Test Profile

A good test does not stop at `@Autowired StrictServerWebExchangeFirewall firewall`, because the Bean might not be selected by `WebFilterChainProxy`.

### 15.1. Using a Test-Only Policy Differing from Defaults

Set a **test-only** firewall allowlist:

```java
import java.util.List;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@TestConfiguration(proxyBeanMethods = false)
class FirewallMarkerTestConfig {

    @Bean
    StrictServerWebExchangeFirewall testFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();

        // PUT is in strict defaults, yet excluded
        // from this test allowlist.
        firewall.setAllowedHttpMethods(List.of(
            HttpMethod.GET,
            HttpMethod.HEAD,
            HttpMethod.POST,
            HttpMethod.OPTIONS));

        return firewall;
    }
}
```

Register with `@Import(FirewallMarkerTestConfig.class)` in an integration test running Spring WebFlux Security.

### 15.2. Marker Rejected Handler in Tests

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

@TestConfiguration(proxyBeanMethods = false)
class RejectionMarkerTestConfig {

    @Bean
    ServerExchangeRejectedHandler rejectedHandler() {
        return (exchange, rejected) -> {
            var response = exchange.getResponse();
            response.setStatusCode(HttpStatus.BAD_REQUEST);
            response.getHeaders().set(
                "X-Test-Rejection-Source",
                "spring-security-firewall");
            return response.setComplete();
        };
    }
}
```

This is a **test-only header**; never ship it to production. If the `PUT` request is rejected by the custom firewall, tests can assert:

```java
client.put().uri("/public/ping")
    .exchange()
    .expectStatus().isBadRequest()
    .expectHeader().valueEquals(
        "X-Test-Rejection-Source",
        "spring-security-firewall");
```

Verify simultaneously:

- Direct `StepVerifier` with the test Bean emits `ServerExchangeRejectedException` for `PUT`.
- The ApplicationContext holds only the intended policy Bean, with no competing Beans.
- The test rejected handler receives that exact exception.
- Integration tests traverse the security proxy and observe the marker.
- Real HTTP clients might not transmit raw URIs accepted by mock tests; respect that boundary.

**Why combine both markers?** If the handler is wired yet the custom firewall Bean **is not wired**, strict defaults let `PUT` proceed deeper to CSRF/handler (likely 403/405) with **no marker**. If the firewall Bean is wired yet the handler is not, `PUT` may return 400 with **no marker**. This check catches both wiring failures that `@Autowired` alone misses.

### 15.3. Never Test No-Op in Production

Historical issues may mention `BeanPostProcessor` or `INSECURE_NOOP` to illustrate wiring checks, yet never deploy a firewall-disabling workaround to production to "see if errors disappear." Use a tighter test policy and internal marker headers as shown above; if wiring needs fixing, upgrade patches or adjust configuration per the current version's contract.

## 16. Adding Regressions for Header Mutation and Gateway TokenRelay

This category of operational errors can occur **after the firewall begins wrapping headers**:

| Test Case | Input / Operation | Expectation |
| --- | --- | --- |
| H01 | Valid request, WebFilter reads `HttpHeaders` | No exception |
| H02 | Downstream `request.mutate().header("X-Test", "ok")` | Does not throw `UnsupportedOperationException` |
| H03 | Gateway TokenRelay replaces bearer token per permissions | Header updated accurately without leaking token |
| H04 | Header with control characters via parser/firewall | Remains safely rejected |
| H05 | Mutated request continues through chain | Validation/authorization not accidentally dropped |
| H06 | Duplicate `Authorization` headers | Does not arbitrarily pick credential by first/last |
| H07 | Valid list-valued `Accept` header | Standard cases not blocked indiscriminately |
| H08 | Non-ASCII/legacy User-Agent encoding issues | Identify parser/client/strict predicate and narrow exception |
| H09 | Host/Forwarded behind proxy | Trust source cannot be spoofed |
| H10 | Framework/Cloud Gateway patch upgrade | All cases above re-run |

If encountering bugs resembling #16002/#16069, **check exact framework versions** and apply the relevant patch/security advisory; never assume `setAllowedHeaderValues(v -> true)` fixes read-only header mutation. Those are two separate issues.

## 17. CORS, CSRF, and Browsers: Upgrading the Firewall Must Not Break Existing Policies

### 17.1. OPTIONS and Preflight

A browser frontend may send:

```http
OPTIONS /api/documents HTTP/1.1
Origin: https://ui.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

`OPTIONS` is in the default strict allowlist. If a custom allowlist excludes `OPTIONS`, preflight can be blocked by the firewall **before CORS is evaluated**. Adding `OPTIONS` only permits the method at the firewall; CORS allowed origins, methods, headers, and credentials are still required.

Never fix this by echoing every Origin alongside credentials.

### 17.2. CSRF and Credentials

With cookies/sessions, state-changing `POST`/`PUT`/`PATCH`/`DELETE` requests generally require CSRF tokens per architecture. A `POST` with valid path/method yet lacking a token can receive `403` from `CsrfWebFilter`; that is not a strict firewall error.

If an API is truly stateless bearer-only, evaluate the CSRF threat model separately; **upgrading the firewall is no reason to disable CSRF automatically**.

### 17.3. Authentication and Authorization

- `GET /api/me` without token: 401/login redirect per entry point.
- `GET /admin/reports` without ADMIN: 403.
- `GET /files/42` as Bob when file belongs to Alice: service-level deny/404 per policy.
- `TRACE /public/ping`: rejected by strict firewall or parser/edge.

These tests must vary identities/permissions, not just paths. If post-upgrade a request reaches a new route due to proxy normalization, **permission invariants must hold**.

## 18. Browser Security Headers, HSTS/CSP, and HTTP Caching

Firewall rejection occurs before the selected `SecurityWebFilterChain` executes. Thus, do not assume firewall 400 responses carry all security headers configured inside the chain.

Verify the final response:

| Header | Requirement | Test Level |
| --- | --- | --- |
| `Cache-Control: no-store` | User data and sensitive error bodies are not cached | Origin and CDN |
| `Content-Type` | Accurate JSON/HTML/file types | HTTP integration |
| `X-Content-Type-Options: nosniff` | Reduce MIME sniffing | Origin/edge |
| `Strict-Transport-Security` | Browser HTTPS policy | TLS terminator/edge |
| `Content-Security-Policy` | Restrict scripts/content on HTML | HTML/error pages over HTTPS |
| `Access-Control-Allow-Origin` | Valid browser CORS response reading | Preflight and actual |
| `Vary: Origin` | When responses depend on Origin | Cache/edge integration |

**Especially with a custom 404 rejected handler:** a CDN may cache negative responses per policy. When returning 404 instead of 400, verify error bodies or route statuses are not mis-cached. Never let raw request paths/credentials leak into error bodies.

Logout/session invalidation must be tested separately: the strict firewall does not purge stale data in browser/CDN caches. `no-store` for sensitive data, session lifecycles, and authn must continue working after the upgrade.

## 19. Layered Regression Matrix and Responses

| ID | Request / Scenario | Expectation Before and After Upgrade |
| --- | --- | --- |
| R01 | GET `/public/ping` | Succeeds per contract |
| R02 | TRACE `/public/ping` | Does not reach handler; rejected at edge/server/firewall |
| R03 | GET `/api/me` anonymous | Leaks no data |
| R04 | GET `/admin/reports` without ADMIN | Leaks no admin data |
| R05 | GET another tenant's file | Deny/404 per service policy |
| R06 | `/api/../admin` | Does not bypass admin matcher |
| R07 | `/api//private` | Does not bypass private matcher |
| R08 | Semicolon path | Rejected by default or safely tested exception |
| R09 | Encoded slash `%2F` | Does not bypass URI authz |
| R10 | Double encoded percent `%252F` | Does not bypass via repeated decoding |
| R11 | Backslash, null, encoded CR/LF | Never reaches sensitive handlers |
| R12 | PUT with custom test firewall excluding PUT | Rejected by firewall + test marker |
| R13 | CORS OPTIONS from allowed origin | Preflight per policy |
| R14 | OPTIONS from untrusted origin | Cannot read responses arbitrarily |
| R15 | Cookie/session POST missing CSRF | Blocked by CSRF per policy |
| R16 | Request with legacy User-Agent | Supported per contract or rejected with reason |
| R17 | Downstream request mutation | No `UnsupportedOperationException`; validation intact |
| R18 | Gateway TokenRelay | Leaks no credentials; logic still runs |
| R19 | Duplicate Authorization | Ambiguous credentials not accepted |
| R20 | Repeated query scalar keys | Proper validation; not assumed firewall |
| R21 | Host outside allowlist (if used) | Blocked per topology |
| R22 | Forwarded host from untrusted client | Cannot alter tenant/auth/redirects |
| R23 | No matching chain | Does not bypass default-deny |
| R24 | Rejection response | Proper status/headers/logs; leaks no raw data |
| R25 | Direct HTTP server vs. proxy | No unauthorized 200 appears via proxy |
| R26 | Logout then accessing old data | Session/cache leaks no data |
| R27 | Runtime patch upgrade | Tests A+B+C all re-run |

Never evaluate a migration solely by a drop in `400` responses. 400s might drop because **the firewall was turned off** — that is a security failure, not an improvement.

## 20. Observing During Canary: More 400s Alone Are Not Enough to Roll Back

Once the strict firewall activates, 400 rates may climb. Break them down by source:

- 400/4xx from **edge/WAF**;
- HTTP parser/Netty rejections before `ServerWebExchange`;
- `ServerExchangeRejectedException` from the Spring firewall;
- authentication/authorization/CSRF;
- controller/business validation.

### 20.1. Creating Useful Metrics

A custom `ServerExchangeRejectedHandler` can count firewall rejections using metrics with fixed labels (`service`, `environment`, `outcome`, `http_status`) and return status per contract. Never use raw URIs, queries, header values, or exception messages as metric labels.

```java
import io.micrometer.core.instrument.MeterRegistry;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

@Configuration
class FirewallMetricsExample {

    @Bean
    ServerExchangeRejectedHandler rejectedHandler(
            MeterRegistry registry) {
        return (exchange, rejected) -> {
            registry.counter(
                "http.firewall.rejected",
                "source", "spring-security",
                "status", "400").increment();

            var response = exchange.getResponse();
            response.setStatusCode(HttpStatus.BAD_REQUEST);
            response.getHeaders().setCacheControl("no-store");
            return response.setComplete();
        };
    }
}
```

This is an **alternative Bean** to the default handler and requires a `MeterRegistry` in context. If an older version has a Bean-wiring bug, the metric might not increment even though the handler Bean exists. **Never draw conclusions solely from a zero counter** without verifying integration and metric export.

### 20.2. Diagnosing Increased 400s

| Symptom | Resolution |
| --- | --- |
| 400s rise on legacy semicolon routes | Inventory clients; migrate URLs or narrow exception |
| 400s rise yet handler metric does not | Edge/Netty may reject before Spring, or handler is unwired |
| CORS failures rise after custom method allowlist | Check if OPTIONS was omitted and verify CORS config |
| 401/403s rise after URL rewrite | Chain/authorization changed; verify exact identity |
| 404/405s rise while 400s drop | Requests reach further into router; not necessarily better |
| Request mutation 500 errors | Check `StrictFirewallHttpHeaders`/Cloud Gateway patch |
| 200s on private URLs through CDN rise | **Priority**: inspect cache/auth/route bypass; halt rollout |
| Load rises from rejection floods | Rate-limit/edge WAF, sample metrics, cut raw logs |

### 20.3. SLIs/SLOs Beyond Error Counts

Useful indicators:

- Success rate of **legitimate clients** by route group.
- Rate of `ServerExchangeRejectedException` per instance/version.
- Authn/authz/CSRF failures (tracked separately).
- Cache hit/miss ratios for sensitive data, with zero shared-cache leaks.
- Proxy/upstream status mismatches.
- 5xx errors tied to request header mutation/TokenRelay.
- Rejection rates by **normalized** route category (no raw paths).

## 21. Multi-Stage Upgrade Plan

### Stage A — Preparation

1. Pin versions/BOMs and read release notes for **the exact branch**.
2. Verify class/API existence and `WebFilterChainProxy` wiring.
3. Record baseline methods, paths, header quirks, and proxy rewrites.
4. Ensure security chain coverage and service-level owner/tenant authorization.
5. Build the positive/negative test matrix per section 19.
6. Identify incompatible clients needing URL/protocol updates.

### Stage B — Testing

1. Direct `StepVerifier` tests for strict firewall and custom setters.
2. Proxy-level tests proving the handler receives rejections.
3. Spring Boot `RANDOM_PORT` tests through Reactor Netty and `WebTestClient.bindToServer()`.
4. Edge E2E tests through staging CDN/NGINX/Ingress.
5. CORS/CSRF/authn/authz/session/logout/cache/security headers regressions.
6. Gateway TokenRelay and request header mutation compatibility.
7. Compare old vs. new version behavior **by security invariants**, not demanding identical status codes everywhere.

### Stage C — Canary

1. Deploy to a managed subset of instances/clusters running the QA-verified version.
2. Observe rejection metrics, 4xx/5xx, legitimate clients, and proxy statuses.
3. Verify authentication/user/tenant flows with synthetic transactions.
4. If legacy traffic is blocked, confirm the rejecting layer before relaxing policy.
5. When an exception is needed, record owner, rationale, expiration, and tests; configure inside a single firewall Bean.
6. Compare canary against baseline across matching routes, identities, upstream paths, and load.

### Stage D — Broad Rollout

Increase traffic only when:

- **No** new unauthorized access exists.
- Critical clients/protocols work or have a clear migration plan.
- Firewall/rejected handler wiring is verified on the exact version.
- No severe header mutation errors occur.
- Proxy normalization creates no bypass.
- Browser security headers/cache/CORS/CSRF adhere to policy.
- Clear rollback/revert steps and post-revert verification exist.

### Stage E — Retiring Exceptions

Once older clients migrate protocols/URLs, remove temporary permissive setters. Never leave `setAllowSemicolon(true)` or `setAllowUrlEncodedSlash(true)` indefinitely merely because "it was once needed."

## 22. Responsible Rollback: Never Turn Rollback into Dropping Defenses

When an upgrade causes incompatibility:

1. **Isolate** the client/route and failing layer.
2. Temporarily reduce canary traffic if critical features fail severely.
3. Prefer fixing clients/proxies or applying an integration-fix patch.
4. For unavoidable exceptions, relax only the necessary setter and verify negative tests.
5. If rolling back versions, pick **a security-reviewed safe release**; do not blindly revert to a vulnerable or firewall-less old version when a patch exists.
6. Keep authn/authz/CSRF, service owner checks, and proxy WAF even during rollback.
7. After rollback, re-test: public success, private deny, `TRACE` rejection if enforced at current layers, HTTP URI ambiguity non-bypass, and cache/session non-leakage.

### 22.1. Scenarios Requiring Immediate Rollout Halt

- An unauthorized user receives **200 + private data** through the proxy while direct origin denies.
- An ambiguous URL wrongly selects a public chain for admin content.
- TokenRelay leaks/misroutes bearer tokens across users.
- Header validation disappears after mutation, enabling a bypass.
- App begins logging raw tokens/cookies into logs or error responses.
- CDN serves Alice's private data to Bob from a shared cache.
- Turning on `INSECURE_NOOP` is the only way the system works post-deploy.

These cases require restoring security invariants first, rather than prioritizing throughput or lowering 400 counts.

## 23. Sample Upgrade Assessment Report

The content template below is **illustrative within this lesson**, not a request to create another file:

```yaml
migration_id: SEC-REACTIVE-FIREWALL-2026
service: SPRING_SECURITY_HTTP_PROTECTION
application_type: reactive
owners:
  engineering: team-api
  security_review: team-appsec

source_runtime:
  spring_security: "confirmed_from_runtime"
  firewall_class_present: "true|false|unknown"
  firewall_active: "true|false|unknown"
  custom_bean_wired: "true|false|unknown"

target_runtime:
  spring_security: "approved-version"
  strict_firewall_active: true
  rejected_handler: "default-400"

risk_inventory:
  - "legacy-semicolon-url"
  - "proxy-url-rewrite"
  - "cloud-gateway-header-mutation"
  - "cors-csrf-and-session"
  - "tenant-object-authorization"

regression:
  direct_firewall: "PASS|FAIL|NOT_RUN"
  real_http_server: "PASS|FAIL|NOT_RUN"
  proxy_end_to_end: "PASS|FAIL|NOT_RUN"
  security_chain_coverage: "PASS|FAIL|NOT_RUN"
  owner_tenant_access: "PASS|FAIL|NOT_RUN"
  browser_headers_cache: "PASS|FAIL|NOT_RUN"

exceptions:
  approved: []
  owner: "team-api"
  review_date: "determined-at-deployment"

rollout:
  canary: "small-controlled-traffic"
  stop_condition: "unauthorized-access-or-sensitive-data-leak"
  rollback: "known-good-patched-version-or-reviewed-policy"
```

What matters in the record is **evidence**, not casually filling in `PASS`. If real proxy behavior or patch-specific Bean wiring has not been verified, record `NOT_RUN`/`UNKNOWN` rather than assuming safety.

## 24. Practice: Upgrading from Legacy Infrastructure to the Strict Reactive Firewall

A records-management service runs Spring Security/WebFlux from an older branch with no runtime evidence of an HTTP firewall. It has:

- public `GET /public/ping`;
- `GET /api/profile` requiring bearer tokens;
- `GET /api/documents/{id}` restricted to owner/tenant;
- `POST /api/documents` using cookies/sessions in a browser flow;
- `/admin/**` for role ADMIN only;
- a legacy client sending `/catalog;locale=vi/items`;
- a frontend sending `OPTIONS` preflight;
- Spring Cloud Gateway with TokenRelay and header-mutating filters;
- a CDN rewriting `/api/../admin` with a 404 caching policy.

After upgrading, new HTTP 400s appear on legacy URLs, some requests in the gateway trigger `UnsupportedOperationException`, tests only verify `@Autowired StrictServerWebExchangeFirewall`, and there is a proposal to use `INSECURE_NOOP` as a temporary fix.

### Tasks

1. Diagram the before/after upgrade flows, showing where `StrictServerWebExchangeFirewall` sits.
2. Explain why one **cannot directly infer** class presence/absence solely from "6.3" and Javadoc `Since 6.4`.
3. Inspect runtime dependencies and `WebFilterChainProxy`, verifying Bean wiring via behavior.
4. Inventory HTTP methods, URL encodings, header quirks, and proxy normalization.
5. Write `StepVerifier` tests: valid `GET` accepted, `TRACE` strictly rejected.
6. Write a test-only method allowlist excluding `PUT` to prove the Bean is used by the proxy.
7. Write a test-only rejected handler marker to distinguish firewall 400s from parser/CSRF/validation 400s.
8. Write `WebTestClient.bindToServer()` tests using a real HTTP server and contrast with mock context.
9. Design NGINX/CDN E2E cases: `/api/../admin`, `/api%2Fprivate`, semicolons, and out-of-allowlist methods.
10. Distinguish CORS `OPTIONS`, CSRF 403, authentication 401, and firewall 400 errors.
11. Cross-check issues #15974/#15975 and header mutation #16002/#16069 against the active patch version; do not assume every release is affected.
12. Propose URL migration for the semicolon client: query parameters or a narrow, timebound exception.
13. Verify Bob/tenant Blue cannot read Alice/tenant Red's document even when the proxy rewrites URLs.
14. Verify `no-store`/CSP/HSTS/`nosniff` response headers and that the CDN never caches private data.
15. Present a canary plan, metrics, alerts, exception expiration, and rollback.
16. Explain why `INSECURE_NOOP` or accept-all header predicates are the wrong fix.

### Answer Guide

- Verify class/API existence and runtime/proxy behavior, not just version milestones.
- Some older branches received backports; Bean integration had historical issues, so test **effective enforcement**.
- When the strict firewall activates, abnormal URL/method/header requests turning into 400 is **expected security behavior**.
- Legitimate clients need URI/protocol fixes or minimal exceptions; never drop application-wide validation.
- Request header wrappers/mutations require dedicated testing with Gateway TokenRelay and the exact patch.
- Test all three levels: direct firewall, real HTTP server, and edge-to-origin.
- Authn/authz/CSRF, object-level service checks, browser headers, and caching remain mandatory.
- Canary may proceed only with zero access-control bypasses and zero data leaks.

## 25. Upgrade Acceptance Checklist

- [ ] Pinned Spring Security/Framework/Boot/Netty/Gateway versions at runtime.
- [ ] Confirmed the app truly runs Reactive Security, not Servlet by accident.
- [ ] Determined whether the Reactive firewall class exists in the artifact.
- [ ] Proved `WebFilterChainProxy` executes the firewall.
- [ ] If using a custom Bean, proved the proxy selects that Bean.
- [ ] If using a custom rejected handler Bean, proved the handler is invoked.
- [ ] Read issues/release notes matching the exact patch; did not copy outdated workarounds.
- [ ] Default methods/URL rules inventoried; `unsafeAllowAny` not enabled.
- [ ] `ServerWebExchangeFirewall.INSECURE_NOOP` is not used.
- [ ] Semicolons/encoded slashes/percents/CRLF/nulls not relaxed in bulk.
- [ ] Legacy clients have a URI/protocol migration plan or an owned, timebound exception.
- [ ] Negative tests exist for `TRACE`, path traversal, double slashes, encodings, and `Host`.
- [ ] Positive tests exist for `GET`/`HEAD`/`OPTIONS` and valid APIs.
- [ ] CORS preflight and actual requests tested separately.
- [ ] CSRF decided by credential model, never disabled automatically due to firewall upgrade.
- [ ] All security chains have coverage/default-deny for sensitive URLs.
- [ ] Owner/tenant/object authorization remains enforced in services.
- [ ] Cloud Gateway/TokenRelay/header mutation compatibility verified without losing validation.
- [ ] `StepVerifier`, real-HTTP-server `WebTestClient`, and proxy E2E tests exist.
- [ ] Telemetry distinguishes edge/parser/firewall/authn/authz/router.
- [ ] Logs/metrics contain no tokens, cookies, raw URLs, or dangerous exception messages.
- [ ] Browser security headers/cache/logout/session remain valid over HTTPS/edge.
- [ ] Canary stop conditions exist for unauthorized access to private data.
- [ ] Rollback uses a reviewed safe version/policy, never disabling the firewall to keep service running.
- [ ] Academic content will undergo separate QA after writing; file/readback checks alone are not complete security QA.

## References

- [Spring Security — Reactive ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html): firewall role, defaults, Bean customization, and rejected handler.
- [Spring Security 6.5 — StrictServerWebExchangeFirewall Javadoc](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html): URL/method rules, `Collection<HttpMethod>`, and predicates.
- [Spring Security 6.4.0 — Reactive firewall package](https://docs.spring.io/spring-security/site/docs/6.4.0/api/org/springframework/security/web/server/firewall/package-summary.html): package API at the 6.4 milestone.
- [Spring Security 5.7.x — StrictServerWebExchangeFirewall Javadoc](https://docs.spring.io/spring-security/site/docs/5.7.x/api/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html): backport example, `Since 5.7.13`.
- [Spring Security 6.2.8 — Reactive firewall package](https://docs.spring.io/spring-security/site/docs/6.2.8/api/org/springframework/security/web/server/firewall/package-summary.html): verifying classes on maintenance branches.
- [Spring Security — WebFilterChainProxy Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/WebFilterChainProxy.html): firewall strategy, rejected handler, and security chains.
- [Spring Security — WebFilterChainProxy source](https://github.com/spring-projects/spring-security/blob/main/web/src/main/java/org/springframework/security/web/server/WebFilterChainProxy.java): checking runtime flow.
- [Spring Security issue #15974 — Support ServerWebExchangeFirewall @Bean](https://github.com/spring-projects/spring-security/issues/15974): historical Bean wiring issue.
- [Spring Security issue #15975 — Support ServerExchangeRejectedHandler @Bean](https://github.com/spring-projects/spring-security/issues/15975): historical handler wiring issue.
- [Spring Security issue #16002 — StrictFirewallHttpHeaders request mutation](https://github.com/spring-projects/spring-security/issues/16002): header wrapper and writable headers.
- [Spring Security issue #16069 — Mutation and header sanitization](https://github.com/spring-projects/spring-security/issues/16069): interaction between mutation and header checks.
- [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): chain matching, authorization/default deny.
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): preflight and origin policy.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CSRF protecting session/cookie flows.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): service/method-level permissions.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `RANDOM_PORT` and testing through an HTTP server.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): mock/context/server modes.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): forwarding/rewrite semantics.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP methods and status semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message framing/parser differences.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): path normalization and percent-encoding.
- [OWASP — HTTP Verb Tampering](https://owasp.org/www-community/attacks/HTTP_Verb_Tampering): risks of opening HTTP methods.
- [OWASP — HTTP Request Smuggling](https://owasp.org/www-community/attacks/HTTP_Request_Smuggling): HTTP parser discrepancies.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): URI normalization risks.
