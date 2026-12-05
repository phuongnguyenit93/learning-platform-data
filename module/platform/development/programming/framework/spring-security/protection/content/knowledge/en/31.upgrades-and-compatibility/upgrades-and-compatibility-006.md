# Reviewing the Reactive Firewall and New Options

## 1. Why Must the Reactive HTTP Firewall Be Reviewed During an Upgrade?

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners apply multiple HTTP and browser defense layers with Spring Security: **CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection** for both **Servlet** and **Reactive/WebFlux**. The lesson **“Reviewing the Reactive Firewall and New Options”** in the **Upgrades and Compatibility** chapter focuses on a change that can directly affect the **request protection boundary** when upgrading Spring Security versions.

Consider a training platform with these routes:

- `GET /courses/**` and `GET /assets/public/**`: public content.
- `GET /account/**`: learner details, requiring authentication and owner-based authorization.
- `POST /account/email`: mutation using a session cookie, requiring CSRF protection.
- `/admin/**`: accessible only to the ADMIN role.
- `/api/private/**`: bearer-token API for dedicated clients.
- `/legacy/items;lang=vi/42`: legacy client that previously used matrix parameters.
- `OPTIONS /api/public/catalog`: CORS preflight from a cross-origin frontend.
- `/isolated/**`: pages with dedicated browser security headers.

After upgrading, requests that used to reach controllers may now receive **400 Bad Request before authorization**—for example, requests containing `;`, non-normalized paths, encoded slashes `%2F`, or unusual HTTP methods. This may be **correct protective behavior**, not a bug to fix by turning off the firewall.

Conversely, if the firewall is disabled to restore a legacy client, the layers **reverse proxy → parser → matcher → handler** may interpret the same URL differently, creating **path traversal, HTTP verb tampering, or authorization bypass**.

**The goal is not to let every URL pass.** The goal is to define a valid request contract, keep the default firewall if possible, open only evaluated narrow exceptions, and prove **no privilege-escalation path exists** before upgrading production.

### Learning Outcomes

After this lesson, you will be able to:

1. State the differences between Servlet `HttpFirewall` and Reactive `ServerWebExchangeFirewall`.
2. Identify Reactive firewall APIs and options **by exact version**.
3. Explain how `StrictServerWebExchangeFirewall` governs paths, HTTP methods, hosts, headers, and parameters.
4. Configure the firewall via beans and use `ServerExchangeRejectedHandler` when needed without disabling checks globally.
5. Evaluate matrix variables, percent encoding, URL normalization, proxy rewrites, and path matching.
6. Distinguish firewall rejections from **401/403 authorization**, CSRF, CORS, or handler errors.
7. Test both Reactive `WebTestClient`/unit tests and HTTP through a **real server/gateway**, including negative cases and verifying no data leaks.

## 2. Version Milestones: New Features Do Not Mean Every 6.x Release Is Identical

**Key milestone confirmed by Spring Security Javadoc:** the `ServerWebExchangeFirewall` interface and `StrictServerWebExchangeFirewall` class carry **Since: 6.4**. Therefore, a bean configuration or `ServerExchangeRejectedHandler` built on this API **cannot be assumed to copy over into Spring Security 6.0–6.3**.

| Spring Security line | What to verify | Migration action |
| --- | --- | --- |
| **5.x and 6.0–6.3** | The `ServerWebExchangeFirewall`/`StrictServerWebExchangeFirewall` APIs introduced in 6.4 are not part of earlier releases' contracts. | Do not copy 6.4+ firewall code in; inspect existing runtime, proxy, and routing protections; plan an appropriate version upgrade. |
| **6.4.x** | Reactive firewall API introduced per Javadoc. | Verify exact patch, bean discovery, default rejections, and setters in the version-matched Javadoc. |
| **6.5.x** | Reactive `ServerWebExchangeFirewall`, `StrictServerWebExchangeFirewall`, and rejection handler documented in official reference docs. | Use a narrowly configured bean; test default rules and compatibility. |
| **7.x** | API continues to exist; verify method signatures per release, such as `Collection<HttpMethod>` in current Javadoc. | Do not rely on older examples passing string HTTP methods if the compiler expects `HttpMethod` objects. |
| **Future lines/other patches** | Defaults, method names, and integration wiring may evolve. | Rely on resolved dependencies, migration notes, and behavioral tests; never assert solely by major version name. |

**Do not assume WebFlux prior to 6.4 had no protection layer at all.** The WebFlux server, proxy, and Spring Security in those versions still had their own handling; the table specifically marks when **this Reactive firewall API** appeared (6.4).

### Check the Real Version, Not Just the Starter

Example commands in a learner-managed project:

```bash
# Maven
./mvnw dependency:tree -Dincludes=org.springframework.security

# Gradle
./gradlew dependencyInsight \
  --dependency spring-security-web \
  --configuration runtimeClasspath
```

Record Spring Boot, Spring Framework, Spring Security config/web, Reactor Netty/Tomcat Reactive, Java, HTTP reverse proxy, and active profiles. **Never bump a single Security module to a version incompatible with the BOM** just to access a new method.

### Distinguishing the Two Firewall APIs

| Servlet / Spring MVC | Reactive / WebFlux |
| --- | --- |
| `HttpFirewall` | `ServerWebExchangeFirewall` |
| `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| `RequestRejectedException` | `ServerExchangeRejectedException` |
| Servlet `FilterChainProxy` | Reactive `WebFilterChainProxy` |
| `HttpServletRequest` wrapper | `ServerWebExchange` and `Mono<ServerWebExchange>` |
| Servlet rejection handling APIs | `ServerExchangeRejectedHandler` / `HttpStatusExchangeRejectedHandler` |

**Never use Servlet's `StrictHttpFirewall` or `WebSecurityCustomizer` to configure the Reactive firewall.** Even where class names look similar, the interfaces, filter chains, and lifecycles are completely different.

## 3. Position of the Reactive Firewall in the Request Pipeline

Spring WebFlux runs a chain of WebFilters and an HTTP handler, while Spring Security manages multiple `SecurityWebFilterChain` instances. The firewall sits at the `WebFilterChainProxy` layer to inspect the request target and enforce consistency before rules inside the chain run.

```mermaid
flowchart TD
    A["Client / Browser"] --> B["Ingress, CDN, reverse proxy"]
    B --> C["WebFlux HTTP runtime / routing"]
    C --> D["Spring Security WebFilterChainProxy"]
    D --> E{"ServerWebExchangeFirewall<br/>valid request?"}
    E -- "No" --> F["ServerExchangeRejectedException"]
    F --> G["ServerExchangeRejectedHandler<br/>typically returns HTTP 400"]
    E -- "Yes" --> H{"Select SecurityWebFilterChain<br/>by securityMatcher and order"}
    H --> I["CSRF, CORS, authentication,<br/>authorization, headers, session"]
    I --> J["WebFlux handler / service"]
    J --> K["Response + browser policy"]
```

Key takeaways:

- The firewall and `authorizeExchange` answer **two different questions**. The firewall asks: **does the request have a dangerous or invalid representation?** Authorization asks: **does the principal have permission for this resource/operation?**
- A URL rejected by the firewall never reaches controllers or triggers business side effects.
- Once accepted, the request **still must pass authentication, authorization, and CSRF** in the selected chain.
- A path rewritten or normalized by the gateway **before** reaching Spring may no longer present the original representation to the firewall. Testing through ingress is therefore mandatory.
- Never create a `permitAll` fallback chain just to bypass `400`: authorization rules do not sanitize dangerous request targets.

### Requests Worth Inspecting

```text
GET /admin/users
GET /admin/../account
GET /admin//users
GET /admin/%2Fusers
GET /admin;%20mode=read/users
GET /assets/public/%2E%2E/admin/users
TRACE /account
OPTIONS /api/public/catalog
```

These are **test input cases**, not claims that every case always yields the same HTTP status code. Proxies, server runtimes, and Spring Security versions may reject at different layers.

## 4. Threat Model: Where Are Request Canonicalization Mismatches Dangerous?

Suppose a request is interpreted across three layers:

1. **Gateway** receives `/public/%252e%252e/admin/export` and decodes/normalizes once.
2. **Security matcher** inspects one path form and concludes the route belongs to `/public/**`.
3. **Handler** or downstream service decodes/normalizes again and executes an `/admin/**` operation.

If the three layers disagree on slashes, percent-encoding, semicolons, or dot segments, an **authorization mismatch** occurs.

**The firewall is not an arbitrary URL repair tool.** A strict firewall typically **rejects non-normalized requests** rather than “guessing” a canonical URL and letting it through; faulty normalization creates new bypasses.

### Distinguishing Failure Modes

| Issue | Symptom | Layers to inspect |
| --- | --- | --- |
| Path traversal | `/../`, encoded dots, or strange segments can shift routes. | Proxy → WebFlux runtime → firewall → router. |
| Double slash | `//` may be collapsed by one layer and preserved by another. | Proxy rewrites and path matchers. |
| Encoded slash | `%2F` may be decoded before or after security matchers run. | HTTP server, firewall, `PathPattern` parser. |
| Semicolon/matrix | `;` causes routes or matchers to diverge. | Firewall and WebFlux path variables. |
| Verb tampering | `TRACE` or non-allowlisted methods hit unassessed routes. | Firewall method list, method routing. |
| Malformed header/parameter | Control/undefined characters cause header injection or parser divergence. | HTTP parser and firewall predicates. |
| Host header poisoning | Invalid Host/forwarded host corrupts redirects, domains, or link generation. | Trusted proxy, host allowlist, firewall. |
| Session/CSRF mismatch | Accepted request mutates state using ambient credentials without a CSRF token. | Matching security chain, CSRF repository. |

Never treat the firewall as the sole line of defense; **method/service/tenant authorization** must still be enforced in the backend.

## 5. Defaults of `StrictServerWebExchangeFirewall`

Per current Spring Security Reactive firewall documentation, `StrictServerWebExchangeFirewall` is the default implementation. It checks several high-risk input categories:

- **HTTP method allowlist:** defaults to `DELETE`, `GET`, `HEAD`, `OPTIONS`, `PATCH`, `POST`, `PUT`.
- **Non-normalized URLs:** rejects paths with ambiguous structure that could cause matcher/handler divergence.
- **Semicolons/matrix parameters:** `;` is disallowed by default.
- **Encoded slashes/backslashes, percent signs, null bytes, and other special characters:** allow flags exist, many defaulting to `false`.
- **Header names/values and parameter names:** blocks certain control characters or undefined Unicode code points.
- **Hostnames:** supports `setAllowedHostnames(Predicate)`; does not default to a business-specific allowlist.
- **Parameter values:** provides `setAllowedParameterValues(Predicate)`; per Javadoc, the default permits all parameter values, so **never claim the default blocks every control character in parameter values**.

**Do not assume every unusual request is rejected by one specific setter.** The HTTP server or proxy may block it earlier; logs and tests must identify the actual rejecting layer.

### Typical Protection Policy Table

| Input | Default policy or behavioral direction | Reason |
| --- | --- | --- |
| `GET /account` | Method typically allowed; valid URL | Proceeds to authentication/authorization. |
| `TRACE /account` | Outside default allowlist | Reduces Cross-Site Tracing / verb tampering risk. |
| `GET /a//b` | Non-normalized requests may be rejected | Prevents matcher/router divergence. |
| `GET /items;lang=vi/42` | Semicolons rejected by default | Matrix params introduce ambiguities. |
| `GET /files/%2Fsecret` | Encoded slashes typically rejected | Prevents bypassing path-based constraints. |
| `GET /files/%252Fsecret` | Encoded percent signs may be rejected | Prevents multi-pass URL decoding. |
| Header with ISO control chars | Usually rejected | Risk of injection / parser inconsistency. |
| Parameter name with undefined code point | Checked by default predicate | Reduces input ambiguity. |
| Client-supplied Host | Checked against allowlist only if configured | Firewall does not know business hostnames automatically. |

**Malformed requests should not be required to return `403`**: they are request rejections, distinct from authorization failures. Preserving the **“no side effects / no data leak”** contract matters more than forcing one uniform status code across every layer.

## 6. New URL Flags That Require Dedicated Review

`StrictServerWebExchangeFirewall` Javadoc lists options controlling request paths. **Method names below belong to the 6.4+ API and must be verified against your target patch version.**

| Option | What it can allow | Risk if enabled |
| --- | --- | --- |
| `setAllowSemicolon(boolean)` | `;` characters, e.g., matrix variables. | Divergence when parsing/stripping path parameters; URL rule bypass. |
| `setAllowUrlEncodedSlash(boolean)` | `%2F` representing a slash. | One path segment expands into multiple segments after decoding. |
| `setAllowUrlEncodedDoubleSlash(boolean)` | `%2F%2F`. | Double separators / normalization inconsistencies. |
| `setAllowBackSlash(boolean)` | Backslashes or `%5C`. | OS/proxy/parsers may treat backslashes as separators. |
| `setAllowUrlEncodedPercent(boolean)` | `%25` representing a literal percent sign. | Double decoding and bypassing encoded payload filters. |
| `setAllowUrlEncodedPeriod(boolean)` | `%2E` representing a dot. | Encoded dot segments / path traversal ambiguities. |
| `setAllowNull(boolean)` | Null bytes or `%00`. | Truncation / parser inconsistencies. |
| `setAllowUrlEncodedCarriageReturn(boolean)` | `%0D`. | Header splitting / parser inconsistencies. |
| `setAllowUrlEncodedLineFeed(boolean)` | `%0A`. | Header splitting / parser inconsistencies. |
| `setAllowUrlEncodedLineSeparator(boolean)` | Encoded line separator characters. | Layers handle Unicode separators differently. |
| `setAllowUrlEncodedParagraphSeparator(boolean)` | Encoded paragraph separator characters. | Special characters causing parsing ambiguity. |

**Do not flip a batch of flags to `true` just to “support legacy clients”.** Each flag expands the accepted URL grammar; whenever the server accepts more ambiguous inputs, prove `securityMatcher`, `pathMatchers`, handlers, proxies, and downstream services still agree.

### 6.1. Things Without a Safe Off Switch

Javadoc explicitly notes that restrictions such as **non-normalized URLs** and **paths containing non-printable ASCII characters** are critical invariants without standard setters to disable them wholesale. That is intentional, not missing flexibility.

**Do not swap out the entire firewall for a no-op implementation** to work around restrictions. If a client sends malformed URLs, prioritize fixing the client/route or normalizing at a controlled trust boundary with end-to-end tests. Premature or faulty normalization carries its own risks.

### 6.2. Why Not Fix It with `INSECURE_NOOP`?

The `ServerWebExchangeFirewall` interface defines the constant `INSECURE_NOOP`, which Javadoc itself describes as a **no-op, insecure, and unrecommended** implementation. Using it in production to bypass `400`s risks feeding arbitrary malformed URLs straight into matchers.

## 7. HTTP Method Allowlist and CORS Preflight

By default, the firewall permits seven standard HTTP methods:

```text
GET HEAD POST PUT PATCH DELETE OPTIONS
```

`TRACE` is excluded. A method being **accepted by the firewall** does not mean an endpoint permits mutations: authorization and CSRF checks still apply.

### 7.1. Restricting Methods to Application Needs

For example, if an application serves only `GET`, `HEAD`, `POST`, and preflight `OPTIONS`, configure it using the exact version's API:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
public class ReactiveFirewallMethodConfig {

    @Bean
    StrictServerWebExchangeFirewall reactiveFirewall() {
        StrictServerWebExchangeFirewall firewall =
            new StrictServerWebExchangeFirewall();

        // Target version's Javadoc accepts Collection<HttpMethod>.
        firewall.setAllowedHttpMethods(List.of(
            HttpMethod.GET,
            HttpMethod.HEAD,
            HttpMethod.POST,
            HttpMethod.OPTIONS));

        return firewall;
    }
}
```

**Condition:** the application genuinely **does not** serve `PUT/PATCH/DELETE`. If an SPA uses `PATCH` or WebDAV uses other methods, this breaks functionality. Inventory controllers/routers, HTTP gateways, and clients before narrowing.

### 7.2. Why Keep `OPTIONS`?

A CORS preflight typically looks like:

```http
OPTIONS /api/public/catalog HTTP/1.1
Origin: https://dashboard.partner.example
Access-Control-Request-Method: GET
Access-Control-Request-Headers: x-client-version
```

If the firewall blocks `OPTIONS`, the CORS processor never gets a chance to emit `Access-Control-Allow-Origin`/`Access-Control-Allow-Methods`; browsers fail even when CORS policy is valid.

Conversely, **allowing `OPTIONS` through the firewall does not grant CORS to every origin**. The firewall merely validates the method; CORS still enforces origins/methods/headers and withholds unintended credentials.

### 7.3. Never Use `setUnsafeAllowAnyHttpMethod(true)`

The API includes `setUnsafeAllowAnyHttpMethod(boolean)`, named **Unsafe** because setting `true` disables method validation. It is never an appropriate fix for `405` or blocked CORS preflights.

If a specialized method is truly required, update the allowlist **with explicit method names**, check your target's `HttpMethod` API, and test end-to-end. A missing handler for a method is no excuse to allow every method.

## 8. Semicolons and Matrix Variables in WebFlux

A legacy client might call:

```http
GET /catalog/books;lang=vi/42 HTTP/1.1
```

Spring WebFlux path parsing can handle path parameters in certain configurations. However, **the default firewall may block semicolons** before handlers ever see matrix variables.

Spring Security provides an option:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
public class ReactiveMatrixFirewallConfig {

    @Bean
    StrictServerWebExchangeFirewall reactiveFirewall() {
        StrictServerWebExchangeFirewall firewall =
            new StrictServerWebExchangeFirewall();
        firewall.setAllowSemicolon(true);
        return firewall;
    }
}
```

This is an **alternative** to the firewall bean in section 7—never register two beans for the same role and hope the framework picks the right one.

### Prerequisites Before Enabling

1. A genuine business requirement for matrix parameters exists, not merely a buggy client URL.
2. Every route using `;` is cataloged, and URLs never carry secrets or session IDs.
3. Proxies and the WebFlux router agree on how path parameters are parsed/stripped.
4. Security matchers for `/admin/**` and `/account/**` cannot be bypassed using `;`.
5. The HTTP firewall still blocks other dangerous URL representations.
6. Tests run the **same request** through gateway and backend to compare side effects.

### Never Put `JSESSIONID` in URLs

A URL such as `/catalog;jsessionid=...` risks leaking session IDs via browser history, `Referer`, logs, and analytics. **Never use `setAllowSemicolon(true)` to revive URL-based session tracking**; use proper cookie/session management instead.

### Lower-Risk Alternative

Convert matrix variables:

```text
/catalog/books;lang=vi/42
```

to query parameters or clean resource routes:

```text
/catalog/books/42?lang=vi
```

After converting, test `/catalog/books/42` with owner/tenant permissions and methods. Query parameters still need business validation, yet they do not alter path segments.

## 9. Hostname, Header, and Parameter Predicates

Beyond paths and methods, `StrictServerWebExchangeFirewall` provides predicates:

- `setAllowedHostnames(Predicate<String>)`.
- `setAllowedHeaderNames(Predicate<String>)`.
- `setAllowedHeaderValues(Predicate<String>)`.
- `setAllowedParameterNames(Predicate<String>)`.
- `setAllowedParameterValues(Predicate<String>)`.

**The defaults are not all alike:** Javadoc notes that header names/values and parameter names are checked against control/undefined code points, whereas `setAllowedHostnames` does not enforce a product hostname list by default and `setAllowedParameterValues` permits all parameter values by default.

### 9.1. Tighter Hostname Allowlist

If a system serves only a single production hostname, consider:

```java
import java.util.Locale;
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Bean
StrictServerWebExchangeFirewall restrictiveFirewall() {
    StrictServerWebExchangeFirewall firewall =
        new StrictServerWebExchangeFirewall();

    Set<String> hosts = Set.of(
        "learn.example.com", "localhost");

    firewall.setAllowedHostnames(host ->
        host != null &&
        hosts.contains(host.toLowerCase(Locale.ROOT)));

    return firewall;
}
```

This is an **alternative** bean snippet—do not combine with other firewall bean examples. Verify the exact `host` value parsed by the framework over real HTTP; test ports, IDNs, trailing dots, case sensitivity, and proxies.

**A Host allowlist does not replace trusted forwarded headers.** If the backend trusts `X-Forwarded-Host` from internet clients, attackers can still poison redirects and link generation even when the firewall enforces a Host header allowlist. Trust forwarding headers only from controlled proxies.

### 9.2. Avoid Replacing Predicates with `value -> true`

Anti-pattern example:

```java
// Never do this as a blanket Unicode fix:
firewall.setAllowedHeaderNames(name -> true);
firewall.setAllowedHeaderValues(value -> true);
firewall.setAllowedParameterNames(name -> true);
```

This discards the input protections the defaults provide. If a legacy client sends an unusual header, pinpoint the **exact incompatible character**, assess its risk and trusted source, and apply the narrowest possible exception; prefer fixing the client or HTTP gateway first.

### 9.3. Use Default Predicates as a Baseline

For custom rules, the default predicates are exposed in the API as:

```java
StrictServerWebExchangeFirewall.ALLOWED_HEADER_NAMES
StrictServerWebExchangeFirewall.ALLOWED_HEADER_VALUES
StrictServerWebExchangeFirewall.ALLOWED_PARAMETER_NAMES
StrictServerWebExchangeFirewall.ALLOWED_PARAMETER_VALUES
```

These are **API constant names**, not standalone Java statements. When writing stricter predicates, compose onto the matching baseline to **narrow further** rather than widening everything. Test control characters, unusual whitespace, multi-byte/Unicode, and real requests, as servers/containers may parse headers before the firewall sees them.

### 9.4. Parameter Names Differ from Parameter Values

A parameter named `q` with a Vietnamese Unicode string value can be completely valid. Never impose an “ASCII-only for all parameter values” rule when the app needs Unicode, or you risk breaking search, learner names, and user-entered content.

**The firewall checks request syntax and does not replace application-level validation**: length, schema, encoding, SQL safety, HTML escaping, and domain rules are still required in handlers/services.

## 10. A Strict Default Configuration with No Exceptions

When upgrading from a release prior to the Reactive firewall API, you **do not need to enable options upfront**. You can start with an explicit default bean to test behavior:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
public class ReactiveStrictFirewallConfig {

    @Bean
    StrictServerWebExchangeFirewall strictServerFirewall() {
        return new StrictServerWebExchangeFirewall();
    }
}
```

However, on releases with a default Strict implementation and auto-discovery, this bean may be **unnecessary**. Declaring it makes sense when customizing or documenting policy explicitly in reviewed configuration. Do not register it alongside other firewall bean samples in the same app.

### Distinguish the Firewall Bean from the Security Chain

A `StrictServerWebExchangeFirewall` bean configures `WebFilterChainProxy`'s firewall; it **does not create**:
- `SecurityWebFilterChain`.
- Authentication providers / user stores.
- Authorization rules.
- CSRF token repositories.
- CORS configuration.
- Security headers.
- Session fixation / timeout policies.

Each of those must be configured and tested separately.

## 11. Customizing the Response Status When the Firewall Rejects a Request

The Reactive firewall throws `ServerExchangeRejectedException`. Spring Security docs note that **by default** `HttpStatusExchangeRejectedHandler` returns HTTP **400**. An application may prefer **404** to reduce differences between out-of-contract URLs or match API gateway policies.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

@Configuration
public class ReactiveFirewallRejectionConfig {

    @Bean
    ServerExchangeRejectedHandler rejectedHandler() {
        // Changes only the response code; NEVER allows the request to proceed.
        return new HttpStatusExchangeRejectedHandler(
            HttpStatus.NOT_FOUND);
    }
}
```

**Notes**:
- Changing `400` to `404` does not make the request valid or replace authorization.
- `ServerExchangeRejectedHandler` is neither `ServerAccessDeniedHandler` nor `ServerAuthenticationEntryPoint`.
- Never return response bodies containing raw URLs, tokens, cookies, headers, or exception stack traces to clients.
- If using an API error envelope or trace ID, custom handlers must remain **side-effect-free** and fail-closed.
- Do not suppress rejected events in observability; log the error category without sensitive inputs.

### Status Code Differentiation Table

| Status | Possible causes | How to investigate |
| --- | --- | --- |
| **400** | Default firewall, malformed HTTP, or other validation. | Distinguish HTTP server/proxy vs. `ServerExchangeRejectedHandler`. |
| **404** | Missing route, custom 404 firewall handler, or gateway. | Check firewall error classification. |
| **401** | Missing/invalid API authentication or bearer challenge. | Authorization entry point, token decoding. |
| **403** | Authenticated but insufficient permissions, or missing/invalid CSRF. | Authorization/CSRF handler; do not assume firewall. |
| **302** | Login form redirect or proxy redirect. | Session/login entry point, not default firewall. |
| **405** | Handler does not support method, or router; distinct from firewall method rejection. | Confirm whether the method passed the firewall. |

**Never assert every malformed URL must always return `400`** if an upstream proxy or custom rejection handler legitimately returns another code; the invariant is never reaching sensitive business logic.

## 12. The Firewall Does Not Replace `securityMatcher` or `authorizeExchange`

In Reactive, `SecurityWebFilterChain` beans are configured separately:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class ReactiveAppSecurityConfig {

    @Bean
    SecurityWebFilterChain app(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/assets/public/**").permitAll()
                .pathMatchers("/admin", "/admin/**").hasRole("ADMIN")
                .pathMatchers("/account/**").authenticated()
                .anyExchange().authenticated())
            .build();
    }
}
```

This is a **demo security chain**: supply authentication sources and CSRF/CORS/header/session policies per product needs. Because CSRF is not disabled, web session mutations remain subject to the version's default CSRF policy when configured properly.

**Two matcher levels**:
1. `securityMatcher(...)` restricts which requests enter **which chain**.
2. `authorizeExchange(... pathMatchers...)` determines **permissions inside the selected chain**.

A firewall bean blocks malformed requests before security processing, yet never creates `/admin/**.hasRole("ADMIN")` or object/tenant permissions.

### The `permitAll` and Static Resources Trap

Using `permitAll` inside a matching chain for public assets usually lets security headers continue to be written. Never use a config that bypasses all security filters to fix static resource issues, as doing so can drop `nosniff`, cache headers, and other defenses.

### Deny-by-Default When Appropriate

For APIs with an enumerated route list, consider `anyExchange().denyAll()` and explicit permits. For multi-page web apps, `anyExchange().authenticated()` is an illustrative fallback, yet **does not replace object ACLs**. Pick the default policy only after auditing all URLs and side effects.

## 13. Reactive Multi-Chain and Auth Mode Drift After Upgrades

Suppose you have a bearer-only API alongside a session-based web UI. A multi-chain config:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
@EnableWebFluxSecurity
public class ReactiveMultiChainConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain bearer(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/api/private/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain web(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/error").permitAll()
                .pathMatchers("/admin", "/admin/**")
                    .hasRole("ADMIN")
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

**Warning:** disable CSRF on `/api/private/**` only when the API is **strictly bearer-only** and accepts no cookie sessions, HTTP Basic, or ambient credentials. This requires the OAuth2 Resource Server module and a valid JWT decoder, not just one config line.

**Why does this example matter for the firewall?** Encoded requests or slash variations can be rejected by the firewall **or fall through into the fallback chain** if they no longer match the API matcher as expected. If the fallback accepts session cookies, the same resource could be checked under the wrong auth mode.

Test `/api/private`, `/api/private/`, `/api/private/me`, and look-alike paths against a real client/server. Only the **first matching chain** executes; CSRF and header writers never stack across chains.

## 14. Firewall and CORS: What Happens to Preflight?

A CORS request from a cross-origin frontend:

```http
OPTIONS /api/public/catalog HTTP/1.1
Origin: https://dashboard.partner.example
Access-Control-Request-Method: GET
Access-Control-Request-Headers: x-client-version
```

passes through these stages:
1. The HTTP server and Reactive firewall must accept the **`OPTIONS` method** and a valid URL.
2. CORS configuration checks origin/method/headers and responds to preflight.
3. The actual request undergoes authentication/authorization/CSRF as appropriate.
4. The browser decides whether JavaScript may read the response.

If `setAllowedHttpMethods` omits `OPTIONS`, preflight is blocked **before CORS policy checks the origin**. Yet allowing `OPTIONS` still **grants no CORS access** to unknown origins outside the allowlist.

### Stack-Matched CORS Source

In WebFlux, the CORS source/processor lives in `org.springframework.web.cors.reactive`; never copy Servlet's `org.springframework.web.cors.UrlBasedCorsConfigurationSource`. Depending on configurer/version, use `ServerHttpSecurity.cors(...)` or official WebFlux CORS integration.

### Documentation / Threat Model

- `Access-Control-Allow-Origin` is not server authorization.
- CORS does not stop CSRF mutations using cookies.
- When CORS allows credentials, never use wildcard `*` as the origin.
- If preflight returns `302 /login`, inspect CORS integration and chain matching rather than disabling the firewall/CSRF globally.

## 15. Firewall, CSRF, and Sessions: Distinct Check Layers

Example `POST /account/email` using a session cookie:

| Layer | Question |
| --- | --- |
| Firewall | Are method/path/headers structurally acceptable? |
| Security chain matcher | Which web session chain owns this request? |
| CSRF | Does the unsafe request carry a valid token? |
| Authentication | Are the principal and session valid? |
| Authorization | Is the principal allowed to update this object's email? |
| Application validation | Are the email and business data valid? |

**Never assume that because `POST` is on the firewall allowlist, the `POST` is safe.** It merely passed firewall syntax checks. Ambient-cookie mutations still require CSRF per threat model.

### Be Careful with 403 Status Codes

A `403` on `POST` may stem from missing/invalid CSRF or insufficient permissions—**not default `ServerExchangeRejectedException`**. Identify which handler generated the response before changing config.

### Never Disable CSRF to Work Around URL Rejections

A `POST /account;mode=edit/email` rejected by the firewall for `;` must never be “fixed” with `csrf.disable()`. Fix the client URL/path contract or grant a narrow firewall exception after risk review; keep CSRF checks active on mutations once URLs are valid.

## 16. Servlet Firewall vs. Reactive Firewall: Similar Syntax Does Not Mean Identical Components

An application migrating from Spring MVC to WebFlux can easily mistakenly introduce `StrictHttpFirewall` into Reactive config because setters like `setAllowSemicolon` look identical.

| Question | Servlet | Reactive |
| --- | --- | --- |
| Request abstraction | `HttpServletRequest` | `ServerWebExchange` |
| Security pipeline | `FilterChainProxy` | `WebFilterChainProxy` |
| Firewall interface | `HttpFirewall` | `ServerWebExchangeFirewall` |
| Strict implementation | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Rejection exception | `RequestRejectedException` | `ServerExchangeRejectedException` |
| Rejected handler | Servlet mechanism / version-specific | `ServerExchangeRejectedHandler` |
| Firewall return type | Servlet request/response wrappers | `Mono<ServerWebExchange>` |
| Test framework | `MockMvc` or HTTP server | `WebTestClient`, Reactor `StepVerifier`, HTTP server |
| Matchers | `RequestMatcher`/`authorizeHttpRequests` | `ServerWebExchangeMatcher`/`authorizeExchange` |

Never port mechanically:

```java
// This is Servlet—never use it to configure WebFlux:
@Bean
StrictHttpFirewall servletFirewall() {
    return new StrictHttpFirewall();
}
```

into an application using only `ServerHttpSecurity`. It may compile if the class is on the classpath, yet **that does not mean Reactive `WebFilterChainProxy` uses the bean**.

**Right approach:** declare a `StrictServerWebExchangeFirewall`/`ServerWebExchangeFirewall` bean on a supported Reactive API version and verify via integration tests that the firewall actually runs. With multiple Spring `ApplicationContext`s or security chains, confirm the bean is discovered in the right context.

### The “Per-Chain Scope” Trap

Per official documentation, the Reactive firewall is configured as a **bean at the `WebFilterChainProxy` level**. Do not assume you can scope `setAllowSemicolon(true)` to a single `SecurityWebFilterChain` via `securityMatcher`. One shared firewall bean can alter behavior across **multiple routes and chains**.

If only one legacy client requires semicolons, consider:
- Updating the client/route URL.
- Separating infrastructure/applications if parsing needs truly conflict with sensitive admin/session paths.
- Proving semicolons cannot bypass remaining chains.
- Avoiding naive “one rule per path” custom firewalls without verifying canonicalization.

## 17. Reverse Proxies and Request Targets: Inspect the Real Bytes Before Changing the Firewall

Suppose a browser sends the URL:

```text
https://learn.example.com/academy/admin/users
```

The gateway might:
1. Strip the `/academy` prefix and forward `/admin/users` to WebFlux.
2. Normalize `//` before forwarding.
3. Decode `%2F` or pass it intact to Reactor Netty.
4. Block encoded dots, odd headers, or control characters at the edge.
5. Add `Forwarded`/`X-Forwarded-*` headers used for redirect URLs and cookie policies.

The in-app firewall **can only inspect the request it actually receives**—it cannot see raw request targets altered or blocked upstream.

### 17.1. Inspect Three Forms of the Path

```text
Public client URL:
  /academy/admin/users

Gateway upstream path:
  /admin/users

Path Spring WebFlux handler sees:
  /admin/users  (assumed; verify at runtime)
```

Testing `securityMatcher("/academy/admin/**")` inside the app may be dead code if the gateway already stripped `/academy`. A `400` from the proxy does not prove `StrictServerWebExchangeFirewall` returned `400`; a `404` from the gateway does not necessarily come from `ServerExchangeRejectedHandler`.

### 17.2. Trusted Forwarded Headers

`Forwarded`, `X-Forwarded-Proto`, and `X-Forwarded-Host` must only be trusted when controlled by a **trusted proxy**; the backend must reject client-injected values from the internet. If a host parser sees a different hostname than the gateway, Host allowlists and absolute redirects can diverge.

Minimum checks:
- Actual host/port/scheme observed by Spring.
- `X-Forwarded-Proto` set by the proxy, not spoofed by clients.
- HSTS sent only over valid HTTPS per policy.
- Cookie `Secure`/`SameSite`/`Domain` accurate for the public domain.
- Login/OAuth callback redirects immune to host poisoning.
- Gateway normalization creates no new route into `/admin/**`.

### 17.3. Never Normalize Arbitrarily in a Custom `WebFilter`

Adding a `WebFilter` to replace `//` with `/` before security can alter URL meaning, letting an attacker slip past a matcher that sees something different from the handler. Any safe normalization layer must:
1. Define an unambiguous canonical form.
2. Run **once, consistently** at the trust boundary.
3. Never cause security matchers and routers to see two different paths.
4. Never decode a second time accidentally.
5. Have negative tests for traversal and private resources.

The preferred solution remains **rejecting malformed URLs and fixing the client**, not guessing repairs on arbitrary request targets.

## 18. URL/Method Matrix for Pre- and Post-Upgrade Comparison

Do not judge a new firewall “better” or “broken” from a single `400`. Each test case needs: **method, raw request target, proxy path, expected chain, principal, and side effect**.

| ID | Method/path | Test target | Security contract |
| --- | --- | --- | --- |
| F-01 | `GET /courses/intro` | Standard public path | Permitted if public handler; right headers. |
| F-02 | `GET /account/profile` | Web session route | Anonymous gets no data; valid owner accesses. |
| F-03 | `POST /account/email` | Valid unsafe method | Missing/invalid CSRF blocked; no side effects. |
| F-04 | `GET /admin/users` | Role-protected endpoint | Regular user 403, ADMIN allowed. |
| F-05 | `TRACE /account` | Method outside default allowlist | Rejected before side effects; identify layer. |
| F-06 | `OPTIONS /api/public/catalog` | Preflight | Not blocked by firewall if `OPTIONS` allowed; CORS checks origin. |
| F-07 | `GET /admin/../account` | Dot segment traversal | Must not serve admin data; identify rejecting layer. |
| F-08 | `GET /admin//users` | Non-normalized separator | Rejected or safely handled per contract; no bypass. |
| F-09 | `GET /admin/%2Fusers` | Encoded slash | Cannot bypass path matchers. |
| F-10 | `GET /admin/%252Fusers` | Double encoding/percent | Cannot evade normalization. |
| F-11 | `GET /items;lang=vi/42` | Legacy matrix parameter | Rejected by default; open only with approval and tests. |
| F-12 | `GET /admin;role=user/users` | Semicolon on admin path | Cannot bypass role restrictions even if semicolons allowed. |
| F-13 | `GET /admin%5Cusers` | Backslash | No bypass. |
| F-14 | `GET /admin%00/users` | Encoded null | Never treated as a valid route. |
| F-15 | `GET /%0D%0Aadmin` | Encoded CR/LF | Causes no header/path injection. |
| F-16 | `GET /api/private/me` | Bearer chain | Missing bearer → 401, no HTML login redirect. |
| F-17 | `GET /api/private` | Root path | Does not misroute into session fallback. |
| F-18 | `GET /assets/public/a.js` | Public static | Accessible; `nosniff` remains intact. |
| F-19 | `POST /assets/public/a.js` | Overly broad public method | Must not allow mutations via `permitAll`. |
| F-20 | Header with control characters | Header predicate and HTTP parser | Rejected before app consumes it. |
| F-21 | Host `attacker.example` | Host allowlist if enabled | Produces no malicious absolute redirect. |
| F-22 | URL through proxy `/academy/admin/users` | Rewrite | Still enforces admin policy after rewrite. |
| F-23 | `GET /isolated/demo` | Browser headers | Proper COOP/COEP/CSP on response. |
| F-24 | `GET /account/file/other-tenant` | Object-level authorization | User cannot read another tenant's file. |

**Test results must record data and side effects**, not just status codes. For example, `GET /admin//users` returning `404` may be acceptable if it leaks nothing, whereas returning `200` with admin data is a critical regression.

### Caution with Encoded Strings in Tests

Mock HTTP builders, the WebFlux server, and gateways may normalize or reject URLs **before** the firewall sees them. A `%2F` test case is only meaningful if it exercises the real request target at the intended layer; never treat a URI builder that already canonicalized the input as proof of firewall handling.

## 19. Unit-Testing the Reactive Firewall Independently of Controllers

With the 6.4+ API and Reactor Test, you can test `getFirewalledExchange` directly using `MockServerWebExchange` and `StepVerifier`, isolating the firewall from authentication and handlers.

### 19.1. Testing Acceptance of a Standard Request

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.test.StepVerifier;

final class ReactiveFirewallUnitTest {

    @Test
    void acceptsNormalGet() {
        var request = MockServerHttpRequest
            .get("https://learn.example.test/courses/intro")
            .build();
        var exchange = MockServerWebExchange.from(request);

        var firewall = new StrictServerWebExchangeFirewall();

        StepVerifier.create(
                firewall.getFirewalledExchange(exchange))
            .expectNextCount(1)
            .verifyComplete();
    }
}
```

This is a **standalone firewall unit test** with no routes or controllers. If it PASSES, it only proves the request syntax is valid—**it does not prove `/courses/intro` is public or authorization is correct**.

### 19.2. Testing Rejection of Methods Outside the Allowlist

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.test.StepVerifier;

final class ReactiveMethodFirewallTest {

    @Test
    void rejectsTraceMethod() {
        var request = MockServerHttpRequest
            .method(HttpMethod.TRACE,
                    "https://learn.example.test/account")
            .build();

        var exchange = MockServerWebExchange.from(request);

        StepVerifier.create(
                new StrictServerWebExchangeFirewall()
                    .getFirewalledExchange(exchange))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }
}
```

**Verify the `MockServerHttpRequest.method` signature on your actual Spring Framework version.** If the test API differs, use the matching builder/overload; never skip validation because a test helper changed signature.

### 19.3. Testing Semicolons — Verify the URI Builder

```java
@Test
void rejectsSemicolonByDefault() {
    var request = MockServerHttpRequest
        .get("https://learn.example.test/catalog;lang=vi/42")
        .build();
    var exchange = MockServerWebExchange.from(request);

    StepVerifier.create(
            new StrictServerWebExchangeFirewall()
                .getFirewalledExchange(exchange))
        .expectError(ServerExchangeRejectedException.class)
        .verify();
}
```

This is an **additional test body** inside the class with the imports above. The builder may parse the URL per Spring Framework; before trusting the test, verify that the exchange path/raw path still retains `;` as intended. Otherwise, test with real HTTP integration targets or a lower-level framework-compatible mock fixture.

### 19.4. Exceptions Must Include Negative Tests

If policy approves `setAllowSemicolon(true)` for legacy clients:
- `GET /catalog;lang=vi/42` may be accepted **syntactically**.
- `GET /admin;lang=vi/users` must still never bypass ADMIN permissions.
- `POST /account;mode=edit/email` must still enforce CSRF and owner authz.
- `GET /catalog;jsessionid=...` must not turn URL session tracking into an endorsed feature.
- Encoded slashes, double slashes, and encoded percent signs must remain blocked.

**Do not stop at `getFirewalledExchange` tests** for exceptions: authorization and handlers may interpret semicolons differently.

## 20. Integration Testing: `WebTestClient` Does Not Simulate Everything About an HTTP Server

With Spring Boot WebFlux, use `WebTestClient` and `spring-security-test` to verify permissions and CSRF. Example **test body** with handler fixtures serving `/account` and `/admin/users`:

```java
webTestClient.mutateWith(mockUser("learner"))
    .get().uri("/admin/users")
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("admin").roles("ADMIN"))
    .get().uri("/admin/users")
    .exchange()
    .expectStatus().isOk();
```

`mockUser` comes from `SecurityMockServerConfigurers`. This tests authorization—**it does not directly prove the firewall rejects malformed URIs**.

### 20.1. CSRF in WebFlux

```java
webTestClient.mutateWith(mockUser("learner"))
    .post().uri("/account/email")
    .bodyValue("email=new@example.test")
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("learner"))
    .mutateWith(csrf())
    .post().uri("/account/email")
    .bodyValue("email=new@example.test")
    .exchange()
    .expectStatus().is2xxSuccessful();
```

`csrf()` here is the Reactive security test configurer. It requires matching body/content-type and handler fixtures, which may return `200`/`204`/`302` per contract. **Verify side effects**: missing CSRF tokens leave data unchanged; valid tokens without owner permissions are still rejected.

### 20.2. Firewall Integration with `WebTestClient`

For standard URLs, you can verify:

```java
webTestClient.get()
    .uri("/courses/intro")
    .exchange()
    .expectStatus().isOk();
```

For `TRACE`, encoded slashes, `//`, or non-normalized URLs, `WebTestClient`'s URI builders and HTTP connectors may alter representations or reject before the firewall. **Never rely solely on mocked `WebTestClient`** to conclude raw request target bytes were checked.

### 20.3. Testing a Custom Rejected Handler

If you configured `HttpStatusExchangeRejectedHandler(HttpStatus.NOT_FOUND)`, tests must verify:
- A request actually rejected by `ServerWebExchangeFirewall`.
- Spring returns `404`.
- Controllers never execute; no side effects occur.
- Observability records the firewall rejection category without logging tokens.
- Valid routes continue working normally.

If an HTTP gateway returns `404` before WebFlux, the test **does not** prove your custom `ServerExchangeRejectedHandler` works. Use framework-level unit tests or approved instrumentation.

## 21. Testing Against a Real HTTP Server: Encoded URLs and Path Normalization

When issues involve URLs on the wire, test against a **team-controlled staging gateway** rather than relying solely on builders.

Example `curl` commands to inspect responses:

```bash
# Normal request
curl -i 'https://staging.example.test/admin/users'

# Preserve dot segments in the request path so curl does not normalize them
curl -i --path-as-is \
  'https://staging.example.test/admin/../account'

# Encoded slash: observe what gateway and backend receive
curl -i --path-as-is \
  'https://staging.example.test/admin/%2Fusers'

# Double slash
curl -i --path-as-is \
  'https://staging.example.test/admin//users'

# Semicolon/matrix
curl -i --path-as-is \
  'https://staging.example.test/catalog;lang=vi/42'

# Method outside allowlist
curl -i -X TRACE \
  'https://staging.example.test/account'
```

**Test only against authorized environments**, never scan third-party websites. Examples use the placeholder host `staging.example.test`.

### Record the Handling Layer

For each request:
- Which URI did the HTTP client send?
- Did the CDN/WAF/ingress normalize, redirect, or reject it?
- Did Spring's Reactive firewall receive the request?
- If so, which chain was selected and what was the authorization outcome?
- Which layer emitted the response status/body/headers?
- Was any data exposed or side effect triggered?
- Does it differ from the pre-upgrade baseline?

**`curl --path-as-is` does not force proxies or Netty to preserve every encoding**—it only skips part of client-side normalization; final conclusions must come from request targets observed at each trust boundary.

### Avoid Overstating Test Confidence

If a gateway rejects `%2F` with `400`, do not conclude Spring's Strict firewall rejected the encoded slash. Test directly against the application in a controlled environment or use per-layer telemetry.

## 22. Object-Level Authorization Must Remain Independent of URL Paths

Even when `StrictServerWebExchangeFirewall` blocks every suspicious URL, an authenticated user can send a completely normal URL to read another object if the controller skips permission checks.

Example `GET /tenants/{tenantId}/reports/{reportId}`:

```java
// Illustrative service method; requires domain classes and policy implementation.
public Mono<ReportDto> getReport(
        UUID tenantId,
        UUID reportId,
        Authentication principal) {

    return authorizationService
        .requireCanReadReport(principal, tenantId, reportId)
        .then(reportService.findById(tenantId, reportId));
}
```

**Do not treat this snippet as complete code**: service dependencies and `Mono`/domain types must be defined by the application. A `403` from WebFlux service authorization is a **permission failure**, distinct from the firewall's `ServerExchangeRejectedException`.

### Business Tests

1. User in tenant A reads tenant A's report → permitted.
2. User in tenant B reads tenant A's report → denied.
3. ADMIN role under approved policy still enforces tenant context and auditing if required.
4. Swapping `reportId` in the URL leaks no unauthorized objects.
5. Encoded/path variants cannot bypass service checks.
6. Caches never mix user or tenant data.

**An HTTP `200` on a normal URL can still be a severe security regression** even when every firewall test PASSES.

## 23. Impact on CSP, COOP, COEP, CORP, and Static Responses

A firewall or chain-matcher change can divert SPA HTML or static assets into another route/chain, dropping security headers or applying mismatched policies.

| Defense | Which response carries it? | Relation to firewall/matchers |
| --- | --- | --- |
| `X-Content-Type-Options: nosniff` | JS/CSS/appropriate resource responses | If resources bypass the chain or CDN lacks writers, headers may disappear. |
| `X-Frame-Options` | Embedded HTML documents | Wrong matchers can omit XFO or block needed iframes. |
| CSP `frame-ancestors` | Embedded page | Not a firewall URL syntax check. |
| CSP `connect-src` | SPA page issuing `fetch`/WebSockets | Browser may block APIs even when server firewall allows the request. |
| `Cross-Origin-Opener-Policy` | Document opening popups/windows | Can affect OAuth popups; unrelated to URL semicolons. |
| `Cross-Origin-Embedder-Policy` | Document needing cross-origin isolation | `no-cors` CDN assets may need CORP/CORS. |
| `Cross-Origin-Resource-Policy` | Resource/CDN response | Header emitted by the server **serving the resource**. |
| HSTS | HTTPS document/response per host policy | Browsers accept only over valid HTTPS; depends on proxy/TLS. |

**Never fix an OAuth popup bug with `setAllowSemicolon(true)` or `INSECURE_NOOP`.** Browser enforcement is a different layer; inspect headers and Console/Network.

### Static Resources Through the Filter Chain

If `/assets/public/**` bypasses Spring Security entirely, responses may miss `nosniff`/HSTS from Spring. Prefer `permitAll` **inside the chain** for public resources or apply equivalent headers at the CDN. Never add a global firewall exception to fix legacy resource URLs.

## 24. Logging: Knowing Requests Were Rejected Without Printing Dangerous Payloads

When diagnosing `ServerExchangeRejectedException`, you may log:
- Timestamp, service/release, route group.
- Normalized rejection type or category.
- Sanitized request method, approximate request class.
- Response status from the handler.
- Server-generated correlation/trace ID.

**Never log raw URLs/queries** that may hold session IDs/tokens, nor `Authorization`, `Cookie`, `X-XSRF-TOKEN`, OAuth codes/PKCE verifiers, or personal request bodies. Rejected request targets can contain control characters for log injection; sanitize and bound lengths before writing to audit logs.

### Sample Log Schema (Application-Defined)

```text
event=reactive_firewall_rejected
service=SPRING_SECURITY_HTTP_PROTECTION
method=GET
routeGroup=/admin/**
category=INVALID_PATH_ENCODING
status=400
traceId=<server-generated-id>
```

This is **not a default schema emitted by Spring Security**. If `routeGroup` is unknown because the firewall rejected before matchers ran, record `unclassified` instead of guessing.

### Release Signals Worth Monitoring

| Metric | Explanation |
| --- | --- |
| Firewall rejection count by category | Sudden spikes may indicate bot traffic or impacted legacy clients. |
| CORS preflight failure count | Check method allowlist and origins/sources after upgrading. |
| 401/403 rates | Separate authz and CSRF from firewall rejections; avoid lumping into 400. |
| Invalid encoded URL rate | Surfaces ingress rewrites or client URL bugs. |
| Login loops / session failures | Inspect session cookies and `SecurityContext` persistence separately. |
| Browser CSP/COEP violations | Do not misclassify as firewall bugs; diagnose response headers. |

When enabling detailed production logging temporarily, enforce time bounds, sampling, retention, and redaction.

## 25. Performance and Reactor Event-Loop Compatibility

The Reactive firewall runs on an asynchronous request pipeline; **custom validation must never block** the event loop or perform unnecessary external lookups just to decide URL syntax.

### Things to Avoid

- Blocking database calls inside `setAllowedHeaderValues(Predicate)` or hostname predicates.
- Synchronous network calls to check each request's host or headers.
- Regexes vulnerable to catastrophic backtracking on attacker-controlled long headers.
- Heavy object allocations or logging full requests on every rejection.
- Writing custom firewalls using `Mono.block()` inside a Reactor pipeline.

### Good Design Practices

- Keep predicates cheap, deterministic, and input-bounded.
- Maintain clear host/method allowlists and curated canonical routes.
- Enforce business authorization in the service layer without blocking the event loop.
- When reactive I/O is needed for authentication/authorization, run it **after the firewall**, not inside string predicates.
- Benchmark/monitor high rejection rates so exception logging never saturates I/O and degrades legitimate traffic.

**Never remove the firewall for performance without measuring.** Losing a security boundary usually costs far more than the tiny savings of skipping validation; optimize controllers, proxies, and logging first.

## 26. Diagnostic Table When Upgrading to the New Reactive Firewall

When a route “suddenly stops working”, first pinpoint **which layer failed** before considering exceptions.

| Symptom | Likely cause | What to check |
| --- | --- | --- |
| `GET /items;lang=vi/42` returns 400 after upgrade | Strict firewall rejects semicolons by default. | Does the client genuinely need matrix vars? Which proxy/parser/route contract applies? |
| `GET /admin//users` returns 400 | Non-normalized URL. | Fix client URL; do not enable bypass/no-op firewall. |
| `%2F` in path rejected | Encoded slash rule or proxy/container block. | Identify layer; prefer canonical routes. |
| `GET /file/%252F` fails | Encoded percent / double decoding. | Check raw URI at each trust boundary; never relax URL checks globally. |
| `TRACE /account` rejected | Method outside default allowlist. | Usually expected behavior; never enable `setUnsafeAllowAnyHttpMethod(true)`. |
| CORS OPTIONS now returns 400 | Custom allowed-method list omitted `OPTIONS`. | Review method list; preserve CORS Origin allowlist. |
| CORS OPTIONS returns 302 login | Preflight missed CORS layer/chain. | Check Reactive CORS integration rather than blaming the firewall immediately. |
| Bearer API returns 302 instead of 401 | Request fell into form-login fallback chain. | Inspect `securityMatcher`, `@Order`, path parser/root URL. |
| User has token yet POST returns 403 | Missing/stale CSRF or owner/tenant authorization. | Check CSRF repository/handler and business permissions. |
| Valid host rejected on staging | Host allowlist missing staging domain/port convention. | Check parsed hostname and trusted proxy settings. |
| Legacy User-Agent header rejected | Default predicate rejects a code point. | Fix client/parser; narrow exception only if needed. |
| Unicode parameter rejected | Overly strict custom predicate on values vs. names. | Distinguish parameter names from values and domain inputs. |
| Path through proxy differs from local test | Ingress rewrites/decodes/normalizes. | Compare request target across client, proxy, Netty, and WebFlux. |
| API returns 404 instead of 400 | Custom `ServerExchangeRejectedHandler` or route/gateway 404. | Confirm whether the firewall exception actually triggered the handler. |
| CSP blocks SPA `fetch` | `connect-src` missing API origin. | Check DevTools CSP violation; do not loosen firewall. |
| CDN images fail to render | COEP/CORP/CORS, MIME type, or 404 asset. | Check HTML + resource headers and request mode. |
| Headers missing on static assets | Assets skipped chain or CDN owns responses. | `permitAll` through chain or configure CDN headers. |
| Login succeeds yet session is lost | Security context persistence/cookie/repository mismatch. | Check chain sessions, `WebSession`, and cookie flags. |
| Error logs flood when bots send weird URLs | Exception logging lacks sampling/redaction. | Rate-limit/tune observability; never disable the firewall to quiet logs. |

### Ordered Diagnostic Flow

```mermaid
flowchart TD
    A["HTTP error after upgrade"] --> B{"Did request reach Spring app?"}
    B -- "No" --> C["Gateway/WAF/CDN/HTTP runtime"]
    B -- "Yes" --> D{"ServerExchangeRejectedException?"}
    D -- "Yes" --> E["Firewall rules, input, and rejected handler"]
    D -- "No" --> F{"401/302/403 error?"}
    F -- "Yes" --> G["Matching chain, authentication,<br/>CSRF, authorization"]
    F -- "No" --> H{"Handler/browser policy error?"}
    H -- "Yes" --> I["Router, CSP, CORS, COEP,<br/>cookies, downstream"]
    H -- "No" --> J["Inspect business response and data"]
    E --> K["Minimal change and regression tests"]
    G --> K
    I --> K
    J --> K
```

**Never guess the exception type from status codes alone** when proxies, firewalls, CORS, authentication, and handlers can all reject requests.

## 27. Auditable Exception Policy

Whenever a team requests enabling a `setAllow...` flag, record the decision explicitly:

| Review question | Example clear answer |
| --- | --- |
| Why must the legacy URL be supported? | Client A currently sends `/catalog/items;lang=vi/42` and must be supported until migration milestone X. |
| Is there a safer URL replacement? | Move `lang` to a query parameter; deprecation target date approved. |
| Which routes does the flag affect? | Firewall bean spans multiple chains; `/admin/**` and `/account/**` must be audited. |
| Evidence of parser/matcher alignment? | Positive/negative HTTP tests through the same gateway and WebFlux handler. |
| Are CSRF/sessions affected? | Unsafe methods still enforce CSRF, authz, and owner checks. |
| Potential data/side-effect exposure? | Tests verify admin/tenant private data never leaks and unauthorized mutations fail. |
| Observability? | Logs sanitized category and trace ID without secrets. |
| Exception expiry? | Scheduled removal once Client A upgrades. |
| Rollback plan? | Restore strict policy; switch client to canonical URLs. |

### Option Priority Ranking

**Priority 1 — Fix request/route:** clients send canonical URLs, avoiding semicolons and encoded slashes unless strictly needed.

**Priority 2 — Strict firewall with one narrow exception:** only with compatibility evidence across all security paths and threat models.

**Priority 3 — Separate boundary/application:** when a legacy client's path parsing requirements cannot coexist safely with sensitive admin/session paths.

**Unacceptable — `ServerWebExchangeFirewall.INSECURE_NOOP` in production:** removes request-syntax defenses and heightens parsing-mismatch risks.

### Why Not Write an Arbitrary Custom “Allow if `startsWith('/legacy')`”?

A custom firewall doing:

```java
// Anti-pattern in intent; not a complete implementation.
if (rawPath.startsWith("/legacy")) {
    // Skip all checks.
}
```

can fail whenever `rawPath`, decoded path, and handler mapping diverge. If complex custom logic is unavoidable, review the design, test raw and decoded URIs, and never disable all validation. A URL like `/legacy/../admin` is a critical counterexample.

## 28. Step-by-Step Migration Process

1. **Confirm service and stack:** `SPRING_SECURITY_HTTP_PROTECTION` on real WebFlux, not an MVC app that merely includes a WebFlux dependency.
2. **Lock exact versions:** Spring Security/Framework/Boot, Java, Reactor Netty/HTTP server, reverse proxy.
3. **Verify API milestone:** `ServerWebExchangeFirewall`/`StrictServerWebExchangeFirewall` since 6.4; check method signatures in target Javadoc.
4. **Inventory routes/methods:** public, user/account, admin, bearer APIs, OAuth2 Login/callbacks, assets, webhooks, CORS preflight.
5. **Inventory special inputs:** semicolons/matrix params, double slashes, encoded slashes/percent/dots, backslashes, hosts, legacy headers/parameters.
6. **Capture old baseline:** raw requests, response statuses, business side effects, selected chains, security headers, sessions/cookies, proxy behavior.
7. **Test strict defaults on staging first:** do not flip `setAllow...` or change the rejection handler just for one `400`.
8. **Classify failures:** proxy/server/firewall/authorization/CSRF/CORS/controller/browser.
9. **Fix clients/canonical routes where possible:** prefer normalizing at the source over relaxing checks.
10. **If relaxing is mandatory:** choose one specific setter, review app-wide impact, set an expiry date, and write negative tests.
11. **Configure rejection behavior:** default `400` or approved `404`; never return stack traces or unsafe payloads.
12. **Preserve application defenses:** `authorizeExchange`, CSRF on session mutations, CORS allowlists, headers, HSTS, `WebSession`.
13. **Write unit tests:** `StepVerifier` for `getFirewalledExchange`, methods/paths, and exceptions.
14. **Write WebFlux integration tests:** `WebTestClient` authorization/CSRF, handler side effects, real `ServerExchangeRejectedHandler`.
15. **Write HTTP server/gateway tests:** encoded URIs, proxy rewrites, semicolons, Host/forwarding headers, `OPTIONS`.
16. **Run browser tests:** CSP, COOP/COEP/CORP, cookies, OAuth popups, API preflight.
17. **Canary with telemetry:** compare rejection rates, `401/403`, session errors, CSP violations, performance.
18. **Narrow rollback when needed:** revert to approved firewall/route policy without turning off authentication, CSRF, or headers.

### Sample Upgrade Record

```text
Old Spring Security version: <resolved>
Target Spring Security version: <resolved>
Stack: Reactive / WebFlux
HTTP server and reverse proxy: <versions and owners>
Firewall API available: ServerWebExchangeFirewall since 6.4
Firewall bean: <default strict / customized>
Enabled exceptions: <each setter, reason and expiry>
HTTP allowed methods: <explicit list>
Host/header/parameter predicates: <reviewed values>
Rejection status/handler: <400/404/custom>
Security chains: <matchers, @Order, auth modes>
CSRF/CORS/session/header owners: <reviewed>
Positive/negative tests: <IDs and artifacts>
Threat model & approval: <owner>
Canary/rollback: <plan>
```

This record stores metadata only—**never raw bearer tokens, cookies, session IDs, or personal data**.

## 29. Self-Practice Case Studies

**Case A — Version milestone.** A Spring Security 6.2 project cannot find `StrictServerWebExchangeFirewall`. Explain why and describe how to verify dependencies and a valid migration path without arbitrarily bumping one module.

**Case B — Matrix variables.** A client calls `/catalog;lang=vi/items` and gets `400`. Should you turn on `setAllowSemicolon(true)` immediately? Outline the steps to check proxies, WebFlux routing, URL ACLs, and replacement routes.

**Case C — Encoded slashes.** Request `/assets/public/%2F../admin/users` is rejected. The team proposes `setAllowUrlEncodedSlash(true)`. Identify the security matcher/handler inconsistency risks and three required negative tests.

**Case D — HTTP methods.** The team allows only `GET`/`POST` through the firewall, yet the SPA calls `PATCH` and CORS preflight `OPTIONS`. Explain the resulting errors and design an allowlist matching the real API.

**Case E — Error status.** Product asks to return `404` instead of `400` for malformed requests. Write the right `ServerExchangeRejectedHandler` bean and explain why returning `404` does not make a URL valid.

**Case F — Server boundaries.** Local `WebTestClient` accepts a URL that production ingress rejects. What evidence do you gather to distinguish URI builders, Netty, reverse proxies, and the firewall?

**Case G — Unicode headers.** An iOS client sends a `User-Agent` containing a code point rejected by the default predicate. Why is `setAllowedHeaderValues(v -> true)` risky? Propose a vetted exception or normalization.

**Case H — Host allowlist.** The app uses multiple staging/prod domains; `setAllowedHostnames` breaks staging while prod passes. Build a matrix covering Host/port/case/forwarded headers and trust policy.

**Case I — Bearer API.** `/api/private` misses the bearer chain and falls back to session cookies. Why is this a security bug even though the firewall accepted the request? Specify chain/auth-mode tests.

**Case J — CSRF.** `POST /account/email` returns `403` while `getFirewalledExchange` passes. Separate the layers and write negative/positive CSRF tests with side-effect checks.

**Case K — Headers.** CDN images are blocked by COEP after migration; a developer disables the firewall. Specify where CORP/CORS belong and why the firewall is not the cause.

**Case L — Logging.** A raw request containing `%0A` breaks log structure upon rejection. Propose a safe log schema and content-bounding controls.

**Case M — Shared bean.** A semicolon exception was added for the legacy catalog; now admin URLs also accept semicolons. Why didn't `securityMatcher` scope the shared firewall bean? What tests/mitigations are needed?

**Case N — User/tenant.** The strict firewall blocks all path traversal, yet user A still reads report B via a normal URL. Why is object-level authorization needed at the service layer?

**Case O — Rollback.** After canary, `400` rates spike while `401/403` stay flat. Design a plan to identify real legacy clients, classify blocked requests, and perform a controlled rollback.

### Solution Hints

- **A:** Reactive firewall API starts in 6.4; inspect BOM and migration target rather than forcing a single module.
- **B:** convert URLs to query parameters if possible; enable semicolons only with proof and negative tests.
- **C:** encoded slashes risk post-decode mismatches; keep strict or use canonical routes.
- **D:** method list must include real API methods and preflight `OPTIONS`; never allow arbitrary methods.
- **E:** `HttpStatusExchangeRejectedHandler(HttpStatus.NOT_FOUND)`; does not bypass rejection.
- **F:** observe request targets across trust boundaries; test real servers alongside WebFlux unit tests.
- **G:** retain default predicates; fix encoding at client/gateway or apply a narrow exception.
- **H:** hostname parsing and forwarded header trust; test both staging and prod.
- **I:** authentication mode/chain selection is a different layer from the firewall; prevent accidental cookie fallback.
- **J:** firewall acceptance does not imply CSRF/authz acceptance; test missing/invalid/valid tokens.
- **K:** COEP sits on HTML, CORP/CORS on resources; fix the right response owner.
- **L:** sanitize raw inputs, cap lengths, never log credentials.
- **M:** firewall beans can apply across chains; audit app-wide.
- **N:** object/tenant authorization is independent of URL syntax.
- **O:** monitor method/path categories, client versions, legitimate traffic, and fail-closed safety.

## 30. Pre-Merge Acceptance Checklist

| Area | Pass Criteria |
| --- | --- |
| **Version** | Exact Spring Security 6.4+/7.x and Reactive firewall APIs verified in Javadoc. |
| **Scope** | Configuring WebFlux properly without accidentally using Servlet `StrictHttpFirewall`. |
| **Strict defaults** | Normalization, semicolons, encoded slashes/percent, nulls/backslashes tested for target version. |
| **Methods** | Only required methods enabled; `OPTIONS` preflight handled; `TRACE` not unintentionally opened. |
| **URL exceptions** | Every `setAllow...` has a justification, owner, expiry date, and negative tests. |
| **No-op** | `INSECURE_NOOP` is never used in production. |
| **Host/header/parameters** | Predicates intentionally tightened; never returning `true` for arbitrary inputs. |
| **Rejection handling** | Default `400` or custom `404` accurate; no side effects or stack traces. |
| **Chain selection** | Matching chains/`@Order` accurate; no fall-through from bearer to session fallback. |
| **Authorization** | Role, owner, tenant, and method-level permissions tested. |
| **CSRF** | Cookie/session mutations missing tokens blocked; bearer-only exemptions backed by threat model. |
| **CORS** | `OPTIONS` preflight and origin allowlist accurate; no wildcard credentials. |
| **Headers** | HTTPS HSTS, `nosniff`, CSP/XFO, COOP/COEP/CORP on the right responses. |
| **Session** | Login/logout/`WebSession` and cookie flags unaffected unexpectedly. |
| **Proxy/HTTP** | Raw/encoded paths, slashes, semicolons, and Host/forwarded headers tested through gateway. |
| **Reactive tests** | `StepVerifier`, `WebTestClient`, and real HTTP tests all have proper cases. |
| **Operational** | Logs free of secrets; baseline, canary, owner, and rollback ready. |

## 31. Key Principles to Remember

1. **Reactive firewall is not Servlet firewall:** use `ServerWebExchangeFirewall` and Reactive SPIs properly.
2. **6.4 is the API milestone:** never assume the new bean exists in every Spring Security 6.x release.
3. **Strict rejection is intentional defense:** a `400` on malformed URLs is often correct, not a reason to disable the firewall.
4. **Open only the exact exception needed:** matrix semicolons or other `setAllow...` flags require evidence and a threat model.
5. **HTTP methods carry security weight:** never open `TRACE`/unknown methods just to avoid `405`; keep `OPTIONS` when preflight is needed.
6. **Header/hostname predicates must stay safe:** never switch to `v -> true` as a blanket Unicode fix.
7. **Security chains and the firewall are separate:** firewall-accepted requests must still pass CSRF, authentication, authorization, and service ACLs.
8. **Never trust URIs from one layer alone:** proxies, servers, and parsers may interpret paths differently.
9. **404 does not mean bypassing the firewall:** the rejection handler changes only the HTTP status.
10. **Test side effects and data:** not just status codes; a `200` leaking another tenant's report is a major flaw even with valid syntax.
11. **Observe without leaking tokens:** logs must sanitize raw URLs, headers, and cookies.
12. **Keep rollouts rollback-ready:** relaxing the firewall alters a security boundary, not a cosmetic setting.

## 32. Conclusion

**Reviewing the Reactive firewall is mandatory when upgrading Spring Security to versions providing `ServerWebExchangeFirewall` (API since 6.4).** `StrictServerWebExchangeFirewall` blocks request targets likely to cause interpretation discrepancies across proxies, routers, and authorization matchers: non-normalized paths, semicolons/matrix parameters, encoded slashes/percent/backslashes/nulls, anomalous HTTP methods, and malformed header/parameter inputs.

**New options** like `setAllowSemicolon`, `setAllowedHttpMethods`, `setAllowedHostnames`, `setAllowedHeaderNames/Values`, `setAllowedParameterNames/Values`, and `ServerExchangeRejectedHandler` provide configurability, yet **every exception can expand the attack surface**. Strict defaults are usually the right baseline. When supporting legacy clients, prefer fixing URLs or granting one narrow exception backed by positive/negative tests across **all security chains**.

In **SPRING_SECURITY_HTTP_PROTECTION**, the firewall is the **request-syntax defense layer**; it does not replace CSRF for session mutations, CORS allowlists, HTTP security headers, HSTS, session persistence, object/tenant authorization, or browser isolation. Only when all of these layers work together across **WebFlux, reverse proxies, and real browsers** can an upgrade be judged safe.

Recommended workflow: **lock exact versions → measure request/response baseline → enable strict firewall → isolate each failure to its exact layer → fix clients/routes first → consider narrow exceptions only when unavoidable → test Unit/`WebTestClient`/HTTP server/gateway → canary, monitor, and roll back narrowly**.

### Official and Supplementary Reference Documentation

- [Spring Security — Reactive ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html): default policies, `@Bean` customization, and `ServerExchangeRejectedHandler`.
- [Spring Security — StrictServerWebExchangeFirewall API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html): setters, signatures, defaults, and `Since 6.4`.
- [Spring Security 6.5 — ServerWebExchangeFirewall API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/server/firewall/ServerWebExchangeFirewall.html): confirms `Since 6.4`, `getFirewalledExchange`, and `INSECURE_NOOP`.
- [Spring Security — Reactive WebFlux Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain` and `ServerHttpSecurity`.
- [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): `authorizeExchange` and matchers.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CSRF repositories, token handling, and `WebSession`.
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): CORS integration in WebFlux.
- [Spring Security — Reactive HTTP Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): header writers.
- [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html): compare with `HttpFirewall`/`StrictHttpFirewall`; never copy directly to Reactive.
- [Spring Security — Migration](https://docs.spring.io/spring-security/reference/migration/index.html): review changes for your target version.
- [Spring Framework — WebFlux URI Patterns](https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-requestmapping.html): path patterns, matrix variables, and routing.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): canonicalization and traversal risks.
- [OWASP — HTTP Verb Tampering](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/07-Input_Validation_Testing/02-Testing_for_HTTP_Verb_Tampering): HTTP methods and testing.
