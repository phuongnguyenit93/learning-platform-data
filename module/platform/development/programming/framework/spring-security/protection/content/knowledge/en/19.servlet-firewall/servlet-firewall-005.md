# Semicolons, Path Parameters, and Matrix Variables

## 1. Problem to solve: a semicolon in a URL is more than just a character

In the **Servlet Firewall** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, we study how Spring Security protects HTTP requests before executing authentication, authorization, CSRF, CORS, and other defense layers. Security headers, CSP, HSTS, and session protection further complete the defense mechanism once a request has been properly accepted.

A URL like the following looks at first glance like a simple product URL variant:

```http
GET /catalog/shoes;color=red/items/42 HTTP/1.1
Host: app.example.test
```

The `;` character can denote a **path parameter** inside a **path segment**; Spring MVC calls data used this way **matrix variables**. This is an intentional syntax in certain API designs, yet it also introduces risk: the Servlet container, reverse proxy, Spring Security matcher, and controller may **not interpret** the `;color=red` portion identically.

For example, one component might treat `/admin;mode=edit/reports` as a different path string from `/admin/reports`, while another strips the path parameter and routes to the very same `/admin/reports` handler. If Spring Security picks a policy based on the first view while the handler executes under the second view, a request can receive the **wrong protection rule**.

To reduce this risk, Servlet `StrictHttpFirewall` **rejects semicolons by default** in many modern Spring Security versions. Nevertheless, Spring MVC still provides the `@MatrixVariable` API to support URL designs with matrix parameters when the system **deliberately** allows them. These two facts do not conflict:

- **The framework is capable of parsing matrix variables** at the MVC layer.
- **The security firewall has the authority to reject requests carrying semicolons before they reach MVC**.

### Learning Outcomes

After this lesson, you can:

1. Distinguish semicolons in paths, path parameters, matrix variables, query parameters, and `;jsessionid`.
2. Explain why Spring Security rejects semicolons by default and why `permitAll` does not resolve a `RequestRejectedException`.
3. Describe how the Servlet container, `HttpFirewall`, matchers, and Spring MVC process requests containing semicolons.
4. Use `@MatrixVariable`, `@PathVariable`, and `pathVar` properly when a feature has a real requirement.
5. Weigh `StrictHttpFirewall#setAllowSemicolon(true)` alongside URL-based authorization, caching, and proxy risks.
6. Write unit tests, MockMvc tests, and HTTP client verifications through a Servlet container/gateway.
7. Know when to choose query parameters, a request body, or opaque IDs instead of matrix variables.
8. Distinguish Servlet APIs from the corresponding firewall mechanism in Reactive/WebFlux.

## 2. Syntax: semicolons inside path segments

Let's break down the URL:

```text
https://app.example.test/cars;color=red;year=2026/42;view=full?lang=vi
                         ^^^^^^^^^^^^^^^^^^^    ^^^^^^^^^^  ^^^^^^^
                         parameters segment 1   segment 2   query string
```

A path segment is delimited by `/`. In matrix variable designs, each segment can carry name/value pairs appended after `;`.

Examples:

```text
/cars;color=red;year=2026
/cars;color=red,blue
/cars;color=red;color=blue
/owners/42;q=11/pets/21;q=22
```

Spring MVC supports one or more matrix variables within a path segment, including multi-value representations defined by the API contract.

### 2.1. Matrix variables vs. query parameters

| URL form | Data location | Typical reading mechanism |
| --- | --- | --- |
| `/cars;color=red` | Parameter attached to segment `cars` | `@MatrixVariable` if path mapping fits. |
| `/cars/42;color=red` | Parameter attached to segment `42` | `@MatrixVariable`, optionally specifying `pathVar`. |
| `/cars/42?color=red` | Query string after `?` | `@RequestParam`. |
| `/cars/42?color=red&color=blue` | Two query parameters sharing a name | `@RequestParam List<String>` or MultiValueMap per contract. |
| `/cars/42;view=full?color=red` | Matrix in path and separate query | Two distinct parsing mechanisms. |

**Do not conflate them:** a `;` appearing inside a query value **does not automatically turn that query into a matrix variable**. `StrictHttpFirewall` focuses on the HTTP request properties it inspects, particularly the URL path; do not assume every semicolon string in any position is the same case.

At the same time, some legacy query-string parsers may treat `;` as a parameter separator. Avoid relying on underspecified behavior; use `&` for ordinary query parameters.

### 2.2. Matrix variables attached to a specific segment

Consider:

```text
/owners/42;q=11/pets/21;q=22
```

There are two values with the same name `q`:

- `q=11` attached to the segment for `ownerId=42`.
- `q=22` attached to the segment for `petId=21`.

If a controller only declares `@MatrixVariable("q")` without specifying the location, the framework may not know which value is wanted or may bind a multi-value structure. When the same name appears across multiple path variables, **use `pathVar` to pinpoint the exact segment**.

### 2.3. Matrix parameters and path parameters

In URL/Servlet documentation, name-value pairs after a semicolon may be called **path parameters**; Spring MVC uses the name **matrix variables** for the corresponding binding mechanism.

Do not confuse `@PathVariable` with `@MatrixVariable`:

- `@PathVariable` extracts the value of a **segment placeholder** in the pattern, such as `{petId}`.
- `@MatrixVariable` extracts values attached to a segment via `;name=value`.
- `@RequestParam` extracts query or request parameter data per Spring MVC semantics.

A request `/pets/42;q=11` can yield `petId=42` and `q=11` when the MVC mapping and firewall permit it.

## 3. Actual request path: the firewall sits before Spring MVC

```mermaid
flowchart TD
    A["Client: /catalog/shoes;color=red/items/42"] --> B["Gateway/CDN: may rewrite, cache, reject"]
    B --> C["Servlet container: parses URI, servletPath, pathInfo"]
    C --> D["DelegatingFilterProxy → FilterChainProxy"]
    D --> E["HttpFirewall: StrictHttpFirewall"]
    E --> F{"Semicolon allowed?"}
    F -->|No| G["RequestRejectedException"]
    F -->|Yes| H["FirewalledRequest"]
    H --> I["Select SecurityFilterChain via RequestMatcher"]
    I --> J["CSRF/auth/authorization/security headers"]
    J --> K["Spring MVC DispatcherServlet"]
    K --> L["@GetMapping + @PathVariable + @MatrixVariable"]
    G --> M["RequestRejectedHandler/error response"]
    L --> N["HTTP response"]
    M --> N
```

**Security-relevant positioning:** `FilterChainProxy` calls `HttpFirewall` to inspect/wrap the request **before** selecting `SecurityFilterChain`. If `StrictHttpFirewall` rejects semicolons, the request may not have passed through authentication, authorization, CSRF, or `HeaderWriterFilter`.

This explains why:

- Adding `requestMatchers("/catalog/**").permitAll()` does not automatically make semicolons accepted.
- An MVC endpoint supporting `@MatrixVariable` can still error out before the controller runs.
- An early rejection response may lack CSP/HSTS/XFO that normal `200` responses have.
- `RequestRejectedException` is not equivalent to a `403` from a missing CSRF token or access permission.

### 3.1. Layers that can interpret semicolons differently

| Layer | What can be affected | What must be verified |
| --- | --- | --- |
| HTTP client | Encoding/normalization before sending | Actual request-target sent. |
| Reverse proxy/ingress | Path rewrite, percent decoding, routing/cache key | Does the upstream path retain `;...`? |
| Servlet container | `requestURI`, `servletPath`, `pathInfo`, connector compliance | Does the request reach Spring Security? |
| `StrictHttpFirewall` | Accept/reject semicolons; path validation | What is `setAllowSemicolon` set to? |
| `RequestMatcher` | Which chain is selected for the inspected path? | Are path parameters included or stripped during matching? |
| Spring MVC | `@GetMapping`, `PathPatternParser`/legacy matcher, `@MatrixVariable` | Are path placeholders and matrix values parsed properly? |
| Service/authorization | Actual resource selected and access rights | Is server-side resource ID/tenant checked? |

Behavior observed on localhost **cannot automatically be inferred** for environments with a gateway or a different Servlet container.

## 4. Why does `StrictHttpFirewall` reject semicolons by default?

According to Spring Security documentation, semicolons are a source of **path parameter ambiguity** across Servlet containers. Historically, many security vulnerabilities stemmed from URL security rules and server-side routing not interpreting the exact same string. The `StrictHttpFirewall#setAllowSemicolon` API also warns of risks from **URL-based security constraint bypasses** and **Reflected File Download**.

### 4.1. Discrepancies in URL-based security matching

Suppose:

```text
/admin/**    -> ROLE_ADMIN
/public/**   -> permitAll
```

If one layer sees `/admin;test=1/reports` as not matching `/admin/**`, while another layer treats it as `/admin/reports`, chain selection/authorization may fail to protect the intended resource.

Distinguish a **risk model** from **claiming a specific exploit exists**. Allowing semicolons does not automatically create a bypass on every system. Risk rises when multiple layers interpret differently and the application depends on an imprecise matcher/prefix for authorization.

### 4.2. `Reflected File Download` and path parameters

Some historical vulnerabilities involved untrusted data reflected in download responses, combining URL/filename handling across browsers and servers. Semicolons played a role in certain attack techniques. Yet you should not lump every issue into a conclusion like "semicolon always equals RFD".

Complete protection also requires:

- Defining safe filenames and `Content-Disposition`.
- Never reflecting unvalidated user values into filenames/responses.
- Returning the right `Content-Type`; keeping `X-Content-Type-Options: nosniff` when appropriate.
- Never letting query/matrix parameters arbitrarily choose file paths or sensitive resources.
- Enforcing permissions on the selected resource at the service layer.

### 4.3. Reject-by-default principle

In many Spring Security 6.x/7.x versions:

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// Default: semicolons are not allowed in the URL path.
// No need to call the setter if using standard strict configuration.
```

A test sending a request path containing `;` typically triggers `RequestRejectedException` at the firewall layer, or HTTP `400` if the rejection handler converts the exception to that status. However, a proxy/container may reject **before** the firewall, so do not claim every public test yields the same exception/status.

## 5. Which path data is used to select the security chain?

The Servlet API provides components such as:

- `getRequestURI()` — URI path seen by the container, excluding query.
- `getContextPath()` — context root where the application is mounted.
- `getServletPath()` — portion related to servlet mapping.
- `getPathInfo()` — remaining path portion per servlet mapping, may be `null`.
- `getQueryString()` — separate query portion.

A request `/portal/catalog/shoes;color=red/items/42` can be represented by the container in multiple ways depending on servlet mapping and normalization.

### 5.1. Example with DispatcherServlet mapped to `/`

Suppose:

```text
requestURI  = /portal/catalog/shoes;color=red/items/42
contextPath = /portal
servletPath = /catalog/shoes;color=red/items/42
pathInfo    = null
```

This is an **illustrative example**, not mandatory data across every Servlet container. If a container strips or separates path parameters when computing `servletPath`, that field can differ. Spring Security focuses on the in-application path when matching, so many path matchers **do not prepend context path** to patterns.

### 5.2. Prefix mapping example `/api/*`

Suppose servlet mapping `/api/*`:

```text
requestURI  = /portal/api/products/42;color=red
contextPath = /portal
servletPath = /api
pathInfo    = /products/42;color=red
```

In this situation, a matcher comparing only `servletPath` misses the `/products/42` part. With historical matchers, `AntPathRequestMatcher` typically uses `servletPath + pathInfo` to build the path to match.

**Note:** not every newer-version matcher shares the Ant contract. `PathPatternRequestMatcher`/`MvcRequestMatcher` have their own handling. Test against the actual runtime matcher rather than assuming string concatenation rules.

### 5.3. Path parameters and security matching

In firewall mechanisms described in Spring Security documentation, path parameters can be stripped from the view used for matching to limit ambiguity. However, default `StrictHttpFirewall` typically **rejects semicolons before reaching that step**.

When intentionally enabling `setAllowSemicolon(true)`, do not assume:

- Every `RequestMatcher` automatically sees the exact same string `@MatrixVariable` sees.
- Stripping semicolon content for matching means matrix data has been validated.
- A `/admin/**` policy surely protects the right resource if the controller decodes/routes differently.
- Firewall configuration can be scoped per `SecurityFilterChain` with a single setter.

You must verify **the chain: request path → firewall → chain matcher → MVC handler → authorization** in the target environment.

## 6. How does Spring MVC process `@MatrixVariable`?

Spring MVC supports `@MatrixVariable` on the Servlet stack. When designing a controller with matrix variables, the route pattern should use a **URI template placeholder** for the segment carrying matrix data, instead of hardcoding a semicolon portion directly in the pattern.

### 6.1. One matrix variable on an ID segment

Example:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.MatrixVariable;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PetController {

    @GetMapping("/pets/{petId}")
    String findPet(
            @PathVariable("petId") long petId,
            @MatrixVariable(name = "q", required = false,
                            defaultValue = "1") int q) {
        return "petId=" + petId + ", q=" + q;
    }
}
```

Request:

```http
GET /pets/42;q=11;r=22 HTTP/1.1
Host: app.example.test
```

Expectation **when the firewall permits and the MVC path parser is configured to support it**: `petId=42`, `q=11`. Field `r` is not read by the controller in the example, which does not mean it has been validated against business policy.

If GET `/pets/42` omits `q`, the method uses `defaultValue="1"`.

### 6.2. Matrix variables with the same name in multiple segments

Example:

```http
GET /owners/42;q=11/pets/21;q=22 HTTP/1.1
Host: app.example.test
```

Controller:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.MatrixVariable;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OwnerPetController {

    @GetMapping("/owners/{ownerId}/pets/{petId}")
    String find(
            @PathVariable("ownerId") long ownerId,
            @PathVariable("petId") long petId,
            @MatrixVariable(name = "q", pathVar = "ownerId") int ownerQ,
            @MatrixVariable(name = "q", pathVar = "petId") int petQ) {

        return ownerId + ":" + ownerQ + " / " + petId + ":" + petQ;
    }
}
```

Here `pathVar="ownerId"` and `pathVar="petId"` avoid mixing up the two `q` values. Expected output: `42:11 / 21:22`.

### 6.3. Multiple values and repeated values

Valid URLs under a matrix contract can include:

```text
/cars;color=red,green;year=2026
/cars;color=red;color=green
```

Spring MVC supports these multi-value forms, yet you must define how the application consumes them. If a product filter needs multiple colors, `List<String>` or `MultiValueMap<String,String>` can fit. Never just call `getFirst("color")` and assume multi-value cases are handled.

In particular, **never use a matrix value to elevate roles or switch tenants** merely because the user put `;role=ADMIN` or `;tenant=other` in the URL. Those values are purely **client-controlled input**, which must be validated and checked against the principal/resource.

### 6.4. Route structure should preserve segment semantics

Pattern:

```java
@GetMapping("/catalog/{category}/items/{itemId}")
```

is usually far better than hardcoding:

```java
// Do not use this rigid pattern as a general matrix API.
@GetMapping("/catalog/shoes;color=red/items/42")
```

URI variables let Spring MVC identify segments that may contain matrix data and extract them via the mapping mechanism. Yet even with a valid route mapping, the request can still be rejected earlier by `StrictHttpFirewall`.

## 7. `PathPatternParser`, legacy Ant matching, and enabling matrix parsing

**These are two independent configuration decisions:**

1. Does Spring Security allow semicolons **past the firewall**?
2. Does Spring MVC parse/retain matrix parameters for controllers under the actual **path matching strategy**?

An application may open the firewall yet `@MatrixVariable` still receives nothing due to an incompatible MVC path parser/config.

### 7.1. Modern Spring MVC uses parsed path patterns

In Spring Framework 6.x, Spring MVC typically uses `PathPatternParser` by default. Parsed patterns **ignore semicolon content when matching path segments**, while still retaining path parameters for `@MatrixVariable` access.

For example, route `/pets/{petId}` can match `/pets/42;q=11`, while the controller receives `petId=42` and matrix variable `q=11`.

**Do not treat this as a rule supported by every library**, because the Servlet container and Spring Security firewall still must let the request reach MVC.

### 7.2. Legacy applications using string-based `AntPathMatcher`

In some older projects using string-based path matching, `UrlPathHelper` has a `removeSemicolonContent` setting. If the configuration strips semicolon content **before MVC processes matrix data**, controllers may fail to receive matrix variables as intended.

Illustrative Java configuration **only for legacy string matching**:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.PathMatchConfigurer;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;
import org.springframework.web.util.UrlPathHelper;

@Configuration
class LegacyMvcMatrixPathConfig implements WebMvcConfigurer {

    @Override
    public void configurePathMatch(PathMatchConfigurer configurer) {
        // Consider only if the project genuinely uses legacy string path matching.
        UrlPathHelper helper = new UrlPathHelper();
        helper.setRemoveSemicolonContent(false);
        configurer.setUrlPathHelper(helper);
    }
}
```

This snippet **does not switch PathPatternParser to AntPathMatcher** and is not configuration to add to an MVC 6.x application using parsed patterns. Some `UrlPathHelper` settings have no effect once parsed patterns are enabled. Verify the active strategy and Spring Framework version.

### 7.3. Do not copy old configurations into modern MVC without verification

| Environment | What to verify | Avoid |
| --- | --- | --- |
| Spring MVC using parsed patterns | `@MatrixVariable` receives values when requests pass firewall; proper mapping. | Adding legacy `UrlPathHelper` believing it changes parsed path behavior. |
| Spring MVC using string/Ant matching | Is semicolon content stripped before controller? | Disabling remove-semicolon without checking security matchers. |
| Servlet mapped `/api/*` instead of `/` | `servletPath`/`pathInfo`, MVC registration, and chain matcher. | Assuming every route lives inside full `servletPath`. |
| Proxy rewrites public prefix | Actual request-target reaching backend and cache key. | Testing only localhost URLs and concluding public behaves identically. |

## 8. When matrix variables are truly required: configuring `StrictHttpFirewall`

Spring Security supports configuring a firewall that allows semicolons. **This is a broad-impact security exception**, not a default trick to fix 400 errors across every project.

Example suitable for Spring Security Servlet 6.x/7.x using Java configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class MatrixFirewallConfig {

    @Bean
    StrictHttpFirewall httpFirewall() {
        StrictHttpFirewall firewall = new StrictHttpFirewall();

        // Intentional decision: allow URLs containing semicolons.
        firewall.setAllowSemicolon(true);

        // Preserve other strict rules.
        return firewall;
    }
}
```

Spring Security Reference describes exporting `StrictHttpFirewall` as a bean for this configuration to take effect. Depending on application architecture, a `WebSecurityCustomizer` can also set the firewall on `WebSecurity`; do not create two competing definitions. Confirm the bean is loaded at runtime and `FilterChainProxy` actually uses that policy.

### 8.1. Why must this be weighed very carefully?

`setAllowSemicolon(true)` is not a per-controller property. Because the firewall runs **before security chain selection**, the exception can affect other URLs within the same `FilterChainProxy` scope.

For instance, you may only want matrix variables on `/catalog/**`, yet opening semicolons at the firewall allows many other routes to be evaluated with semicolons too. Consequently, paths for `/admin/**`, `/api/**`, and legacy servlets must also be tested.

If only one API needs matrix data, the preferred solution is **moving data to query parameters or request body** instead of relaxing application-wide rules. If unavoidable, consider isolating deployments/applications or designing infrastructure boundaries to limit exposure, without inventing overly complex firewall rules lacking a threat model.

### 8.2. Do not open multiple dangerous rules simultaneously

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// DO NOT enable in bulk just to make abnormal URLs return 200.
// firewall.setAllowSemicolon(true);
// firewall.setAllowUrlEncodedSlash(true);
// firewall.setAllowBackSlash(true);
// firewall.setAllowUrlEncodedPercent(true);
// firewall.setUnsafeAllowAnyHttpMethod(true);
```

A matrix variables feature does not require allowing encoded slashes, backslashes, double encoding, or all HTTP methods. Each setter introduces a separate trust boundary and must be evaluated independently.

### 8.3. Do not abuse `permitAll` to fix firewall errors

```java
// Cannot fix RequestRejectedException caused by semicolons:
http.authorizeHttpRequests(auth ->
    auth.requestMatchers("/catalog/**").permitAll());
```

`permitAll` runs at the **authorization step after the request has been accepted by the firewall and a chain selected**. If the firewall has not allowed semicolons through, the rule above cannot change that decision.

## 9. Complete Servlet example for a catalog API using matrix variables

This example is for a **learning/staging environment** with a genuine matrix variables requirement. Do not treat it as a recommendation for all applications.

### 9.1. Controller

```java
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.MatrixVariable;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CatalogMatrixController {

    @GetMapping("/catalog/{category}/items/{itemId}")
    Map<String, Object> item(
            @PathVariable("category") String category,
            @PathVariable("itemId") long itemId,
            @MatrixVariable(name = "color", pathVar = "category",
                            defaultValue = "all") String color,
            @MatrixVariable(name = "rev", pathVar = "itemId",
                            defaultValue = "latest") String rev) {

        return Map.of(
            "category", category,
            "itemId", itemId,
            "color", color,
            "rev", rev
        );
    }
}
```

Example request:

```http
GET /catalog/shoes;color=red/items/42;rev=v2 HTTP/1.1
Host: app.example.test
```

Expected JSON response when the MVC parser, firewall, and security chain all align:

```json
{
  "category": "shoes",
  "itemId": 42,
  "color": "red",
  "rev": "v2"
}
```

If calling `GET /catalog/shoes/items/42`, the controller uses default values `color="all"` and `rev="latest"`. This example returns data to study binding, **not to model complete permission checks for real products**.

### 9.2. Security chain keeping other defense layers intact

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class CatalogSecurityConfig {

    @Bean
    SecurityFilterChain securityChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/catalog/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());

        // CSRF, security headers, and other settings remain per policy.
        return http.build();
    }
}
```

The goal is illustrating a **conservative fallback**. In an application with login, POSTs, API tokens, CORS, CSRF, or sessions, integrate these rules into the existing chain rather than replacing the full production configuration.

### 9.3. Why not let `;role=ADMIN` decide permissions?

Suppose a client requests:

```text
/catalog/shoes;role=ADMIN/items/42
```

`role=ADMIN` is simply a client-controlled string. Never use it to grant access privileges or replace the authenticated principal. Similarly, `;tenant=acme`, `;owner=other`, or `;internal=true` is not proof that the account may access the corresponding resource.

If matrix variables influence a resource ID, the service must resolve the real resource, verify tenant/owner, and decide authorization on server-side data.

## 10. Alternatives: query parameters or request body

Spring Security Javadoc recommends considering **HTTP parameters** instead of matrix variables in many cases, because semicolons are a source of security matching risk.

### 10.1. Filtering products with query parameters

Instead of:

```http
GET /catalog/shoes;color=red/items/42;rev=v2 HTTP/1.1
```

you can use:

```http
GET /catalog/shoes/items/42?color=red&rev=v2 HTTP/1.1
```

Alternative controller — **do not register simultaneously on the exact same route as the previous example**:

```java
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CatalogQueryController {

    @GetMapping("/catalog/{category}/items/{itemId}")
    Map<String, Object> item(
            @PathVariable String category,
            @PathVariable long itemId,
            @RequestParam(defaultValue = "all") String color,
            @RequestParam(defaultValue = "latest") String rev) {
        return Map.of(
            "category", category, "itemId", itemId,
            "color", color, "rev", rev);
    }
}
```

**Advantages:** no need to enable `setAllowSemicolon(true)` just to pass filters. Query parameters are handled with familiar framework APIs, and clients/CDNs usually have clearer query cache-key management.

**Yet queries are not automatically safe.** They remain client input, can affect resource identity/caching, and must be validated/authorized. For sensitive information, query URLs are also unsuitable because they can appear in logs, browser history, and `Referer` headers.

### 10.2. Request body for complex operations

A search with complex structure, multiple filter conditions, or data updates can use a JSON body with explicit schema validation on an appropriate HTTP method.

```json
{
  "category": "shoes",
  "filters": {
    "colors": ["red", "blue"],
    "minPrice": 100
  }
}
```

Do not turn a GET request into POST merely to dodge URL syntax without weighing caching, idempotence, CSRF, and HTTP semantics. Choose the protocol aligned with business semantics; prefer a contract that is easy to validate and independent of ambiguous URL decoding.

### 10.3. Comparison table

| Need | Matrix variables | Query parameters | Body |
| --- | --- | --- | --- |
| Attach attributes to a specific path segment | Expressible directly | Must pass segment identifier if needed | Can model explicitly |
| Supported by default without relaxing Servlet firewall | Typically no with default `StrictHttpFirewall` | Yes | Yes |
| Easy CDN cache-key control | Must check URI normalization at edge | Usually has explicit query-key settings | Body-based caching requires custom design |
| Complex data/many fields | Quickly becomes hard to read | Suitable for moderate complexity | Better suited |
| Sensitive data | Should not be placed in URL | Should not be placed in URL | Body avoids URL exposure; still needs HTTPS/safe logging |
| Risk of `servletPath`/`pathInfo` divergence | Requires thorough evaluation | Minimally tied to path segments | Does not use path matrix syntax |

## 11. `;jsessionid=...` and Servlet session URL rewriting

A very important historical semicolon case:

```text
/cart;jsessionid=EXAMPLE_SESSION_ID
```

Servlet URL rewriting can embed a session identifier into the URL when session cookies do not work and the application uses `response.encodeURL(...)` or equivalent mechanisms.

This is **not a business matrix variable**. `jsessionid` relates to session tracking. Allowing it also opens risks of exposing session IDs via:

- Browser history, bookmarks, or copied URLs.
- Proxy/HTTP server access logs.
- Analytics or monitoring recording raw URLs.
- Certain referrer and link-sharing scenarios.
- Links sent by a user to someone else.

### 11.1. Prefer session IDs in cookies

A modern application should normally use session cookies with `Secure`, `HttpOnly`, and `SameSite` as needed, combined with HTTPS, session fixation protection, logout, and session timeouts.

Without a need for URL rewriting, you can mandate cookie-only session tracking in a Servlet application. Spring Boot Servlet 3.x+ example:

```java
import java.util.EnumSet;

import jakarta.servlet.SessionTrackingMode;
import org.springframework.boot.web.servlet.ServletContextInitializer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CookieOnlySessionConfig {

    @Bean
    ServletContextInitializer cookieOnlySessionTracking() {
        return context -> context.setSessionTrackingModes(
            EnumSet.of(SessionTrackingMode.COOKIE));
    }
}
```

This example is for the Servlet stack; verify `SessionTrackingMode` with your container/framework and system compatibility requirements. Cookie-only session tracking **does not replace** `Secure`, `HttpOnly`, `SameSite`, CSRF policies, or session fixation management.

### 11.2. Do not enable semicolons just to revive `;jsessionid`

If a legacy application fails to log in when a browser disables cookies and the team considers enabling `setAllowSemicolon(true)` to accept `;jsessionid`, revisit the requirement. **Allowing session IDs to appear in URLs is generally an unwarranted security trade-off** for modern web applications.

Spring Security Javadoc also advises against placing session IDs or sensitive data in URLs; instead, use proper cookies and clarify browser support policies.

## 12. Authorization: semicolons must not alter protected resources

Consider these rules:

```text
/admin/**     → ROLE_ADMIN
/catalog/**   → permitAll
/other/**     → authenticated
fallback      → denyAll
```

A URL with matrix parameters raises two independent questions:

1. **Which rule applies to the path understood by the firewall/matcher?**
2. **Which resource does the final handler select, and is the principal permitted to operate on that resource?**

Failing question 1 can lead to the wrong security chain. Failing question 2 can create an object-level authorization flaw even when the chain is right.

### 12.1. An easily mistaken case

```text
/admin;view=summary/reports
```

Do not assume `/admin;view=summary/reports` is guaranteed to be understood by a specific matcher as `/admin/reports`. Handling depends on the firewall, servlet mapping, and matcher implementation/version.

When enabling semicolons, **write integration tests** for protected routes like `/admin/**`, including:

- Unauthenticated users.
- Authenticated users without the ADMIN role.
- Users with the ADMIN role.
- Semicolon parameters on the first segment, last segment, or multiple segments.
- URLs with a gateway prefix or context path.
- Encoded semicolon forms if the policy/system may encounter them.

Do not treat a `200` for an ADMIN user as enough; include **negative tests** proving USER/anonymous cannot slip through.

### 12.2. Even more care is needed with multiple security chains

```mermaid
flowchart TD
    A[Request after HttpFirewall] --> B{securityMatcher /admin/** matches?}
    B -->|Yes| C[ADMIN chain: ADMIN role]
    B -->|No| D{securityMatcher /catalog/** matches?}
    D -->|Yes| E[CATALOG chain: public policy]
    D -->|No| F[Fallback chain: denyAll]
```

If an application has multiple chains, verify ordering, each chain's matcher, and the fallback policy. Never let a malformed-path request enter a `permitAll` fallback chain just because an admin pattern missed semicolons.

### 12.3. Method-level and resource-level authorization

URL rules are one defense layer, not everything. For example, a service reading a report by ID must still check ownership and actual roles:

```java
// Business pseudocode, not a complete Spring Security API.
Report report = repository.findById(reportId)
    .orElseThrow(NotFoundException::new);

if (!reportAccessPolicy.canRead(authentication, report)) {
    throw new AccessDeniedException("Not allowed");
}

return report;
```

Even if a matrix parameter `;tenant=acme` is parsed accurately, permissions must still derive from the authenticated principal and real server-side resource. With Spring Security you can combine method security, policy services, or an appropriate authorization manager.

## 13. Proxy/CDN and cache keys: matrix parameters affect consistency

Not every request goes directly from the browser to Spring Security. In practice it is usually:

```text
Browser -- HTTPS --> CDN / WAF / Ingress -- HTTP(S) --> Servlet container
                                                |
                                                v
                                     Spring Security + MVC
```

Layers can:

- Strip/preserve `;name=value` per URL policy.
- Normalize paths, decode percent encoding, or change public prefixes.
- Construct cache keys with or without matrix parameters.
- Perform canonical URL redirects.
- Return `404`/`400` or cache-hits **without calling the backend**.

### 13.1. Cache-key collision

If:

```text
/catalog/shoes;color=red/items
/catalog/shoes;color=blue/items
```

actually return different content, yet the CDN strips `;color=...` when building the cache key, both URLs may **collapse into the same cache entry**. That can serve users the wrong data; if matrix parameters influence tenant or personal data, consequences are severe.

Do not fix only the Spring MVC parser while ignoring CDN cache keys. Explicitly specify URL variants, caching policy, `Cache-Control`, and resource scope. `Vary` governs request header dimensions and **does not automatically ensure a CDN separates two URI paths it normalizes to the same cache key**.

### 13.2. Gateway rewrites and path parameters

Example:

```text
Public URL:  /portal/catalog/shoes;color=red/items/42
Upstream:    /catalog/shoes;color=red/items/42
```

Or the gateway might wrongly rewrite to:

```text
Upstream:    /catalog/shoes/items/42
```

In the second case, the backend cannot parse `color=red` even though `StrictHttpFirewall` allowed semicolons. When troubleshooting errors, distinguish **URL did not reach backend intact** from **MVC failed to parse matrix variable**.

### 13.3. Do not claim all proxies behave identically

Tomcat, Jetty, Undertow, NGINX, ingress controllers, and CDNs vary by version and settings. Even within the same container type, different deployments may handle semicolons differently due to config or connectors.

Do not rely on claims like "Tomcat always strips matrix params" or "CDNs always preserve semicolons". Evidence must come from the **exact request and network path** in an authorized test environment.

## 14. Unit testing: proving default rejection and the semicolon exception

Spring Security `StrictHttpFirewall` unit tests help answer: **does the firewall policy accept this semicolon-containing request object?**. They do not prove the public Servlet container processes that URL identically.

### 14.1. Testing default and permissive configuration

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.FirewalledRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

class SemicolonFirewallUnitTest {

    private static MockHttpServletRequest request(String uri) {
        var mock = new MockHttpServletRequest("GET", uri);
        mock.setServletPath(uri);
        return mock;
    }

    @Test
    void strictFirewallRejectsSemicolonByDefault() {
        var firewall = new StrictHttpFirewall();

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(
                request("/catalog/shoes;color=red/items/42")));
    }

    @Test
    void explicitAllowSemicolonChangesOnlyThatPolicy() {
        var firewall = new StrictHttpFirewall();
        firewall.setAllowSemicolon(true);

        FirewalledRequest safe = assertDoesNotThrow(
            () -> firewall.getFirewalledRequest(
                request("/catalog/shoes;color=red/items/42")));

        safe.reset();
    }
}
```

These tests assume `StrictHttpFirewall` behavior in versions supporting `setAllowSemicolon`. Use `MockHttpServletRequest("GET", uri)` to prevent an empty HTTP method from being rejected before testing the path. `reset()` is called per the `FirewalledRequest` contract when using the wrapper directly.

### 14.2. Allowing semicolons does not permit every other URI

```java
@Test
void allowingSemicolonDoesNotPermitEncodedSlash() {
    var firewall = new StrictHttpFirewall();
    firewall.setAllowSemicolon(true);

    assertThrows(RequestRejectedException.class,
        () -> firewall.getFirewalledRequest(
            request("/catalog/shoes%2Fmen/items/42")));
}
```

This test verifies that relaxing **one condition** does not open all encoded separators under common default policies. With a real container, an encoded-slash request may be rejected by the HTTP parser before reaching the firewall; unit tests only evaluate the constructed mock object.

### 14.3. Testing path parameters on multiple segments

```java
@Test
void semicolonInMoreThanOneSegmentCanBeAcceptedWhenEnabled() {
    var firewall = new StrictHttpFirewall();
    firewall.setAllowSemicolon(true);

    FirewalledRequest safe = firewall.getFirewalledRequest(
        request("/catalog/shoes;color=red/items/42;rev=v2"));

    safe.reset();
}
```

The test above **does not confirm MVC binding works**. It only shows the firewall layer does not reject semicolons for the illustrative input. The next steps are MockMvc and real HTTP server integration tests.

### 14.4. Do not hardcode every rejection as HTTP 400 in unit tests

`RequestRejectedException` is a Java exception. When a request passes through `FilterChainProxy`, a `RequestRejectedHandler` may turn it into an error status like `400`; another configuration may handle it differently. The Servlet container or reverse proxy can also reject before Spring Security.

Therefore:

- `assertThrows(RequestRejectedException.class, ...)` tests the **firewall contract**.
- MockMvc tests **security chain + MVC in the test context**.
- An HTTP client tests the **actual response the client receives**.

## 15. MockMvc: verifying matrix binding after firewall configuration

Suppose `MatrixFirewallConfig`, `CatalogSecurityConfig`, and `CatalogMatrixController` from earlier sections are loaded into **a sample Servlet application** using compatible MVC parsed patterns.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class MatrixVariablesMvcIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void matrixValuesAreBoundToCorrectSegments() throws Exception {
        mvc.perform(get("/catalog/shoes;color=red/items/42;rev=v2"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.category").value("shoes"))
            .andExpect(jsonPath("$.itemId").value(42))
            .andExpect(jsonPath("$.color").value("red"))
            .andExpect(jsonPath("$.rev").value("v2"))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void omittedMatrixValuesUseDefaults() throws Exception {
        mvc.perform(get("/catalog/shoes/items/42"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.color").value("all"))
            .andExpect(jsonPath("$.rev").value("latest"));
    }
}
```

This test checks more than a firewall unit test:

1. Semicolon configuration is loaded and the request traverses the security chain.
2. Controller mapping for `/catalog/{category}/items/{itemId}` matches.
3. `@PathVariable` and `@MatrixVariable` separate cleanly.
4. Default security header `nosniff` remains present in the response under the active chain.

**Limitation:** MockMvc does not simulate Tomcat/Jetty's HTTP parser, gateway path rewrites, or CDN caching. The test only passes with matching configurations/dependencies in the test context. If using Spring Boot 4.x or another test version, auto-config test packages may have changed; adjust imports according to your dependencies.

### 15.1. Keep default-firewall tests separate

Do not put two conflicting `StrictHttpFirewall` beans in the same Spring context and guess which one wins. Create a separate test context for the default strict configuration, or unit test the firewall directly as in section 14 to verify the rejection branch.

If a default security chain test throws `RequestRejectedException` instead of an HTTP status, do not change the firewall to make `status().isBadRequest()` pass. First identify the rejection handler used by your version.

### 15.2. One 200 test does not prove safety

After `/catalog/shoes;color=red/items/42` returns `200`, still test:

- Semicolon paths on `/admin/**` routes **do not bypass the ADMIN role**.
- Matrix variables do not self-grant roles/tenants or swap unauthorized resources.
- Query parameters and matrix parameters sharing names have clear business precedence.
- POST/PUT/DELETE preserve CSRF and authorization matching the authentication type.
- Cache/redirect behavior remains consistent behind the gateway.
- No CSP/CORS or other security header was disabled to make the endpoint work.

## 16. Testing authorization and multiple security chains

A system may use an API chain and a WEB chain with different matchers. Once semicolons are allowed at the firewall, prove **no route falls into a looser chain** due to path parsing differences.

### 16.1. Mandatory test matrix if semicolons are opened

| Request | Principal | Protection expectation |
| --- | --- | --- |
| `GET /catalog/shoes;color=red/items/42` | Anonymous if catalog is public | `200` with proper matrix binding. |
| `GET /catalog/shoes/items/42` | Anonymous | `200` with default values. |
| `GET /admin/reports` | USER without ADMIN | `403` or corresponding auth policy response. |
| `GET /admin;mode=summary/reports` | USER without ADMIN | Must not leak report; status per matching/firewall, never unauthorized `200`. |
| `GET /admin/reports;format=pdf` | ADMIN | May work if route supported; still needs resource authorization. |
| `GET /api/orders;tenant=other` | USER of current tenant | Must not access another tenant's resource via matrix data. |
| `OPTIONS /api/orders` | Browser CORS preflight | Must not be confused with semicolon issues; check CORS policy. |
| `POST /cart;channel=web` | Session-cookie user | CSRF token must still be valid. |
| `GET /catalog/shoes%2Fmen/items/42` | Any | Follows encoded slash policy; do not relax further for semicolons. |
| `GET /catalog/shoes;color=red;role=ADMIN/items/42` | Anonymous | No privilege gained from `role=ADMIN`. |

This is a **target matrix**, not a claim that every semicolon URL is supported by controllers. If a route is not designed, returning `404` or rejecting safely is normal.

### 16.2. When matchers use a different path than the MVC router

In some versions, security matchers rely on `PathPattern`; an older app might still use `AntPathRequestMatcher` or `MvcRequestMatcher`. Implementations do not share one universal contract across all odd URL forms.

A safe approach:

1. Identify the actual matcher at runtime.
2. Test with real HTTP requests through the container.
3. Verify which chain/matcher matched, not only the status.
4. Verify which controller received the request.
5. Verify the principal has permission on the **actual resource**.
6. Configure a conservative authorization fallback, avoiding `anyRequest().permitAll()`.
7. Maintain tests when upgrading Spring Security or changing MVC matching strategies.

### 16.3. Avoid hand-written string-prefix pattern checks

```java
// Do not use to grant access to sensitive resources.
boolean apparentlyPublic =
    request.getRequestURI().startsWith("/public/");
```

This code ignores `contextPath`, semicolons, `pathInfo`, proxy prefixes, encoded segments, and normalization differences. Use framework matchers with exact semantics, and add method/resource-level authorization.

## 17. Cases confused with CORS, CSRF, and response security headers

### 17.1. CORS preflight

Browsers can send `OPTIONS` for cross-origin APIs. A CORS failure can stem from an `Origin` outside the allowlist, credentials, method, request headers, or preflight mishandled by authentication.

A semicolon request rejected by `StrictHttpFirewall` **before** the CORS processor is a separate issue. Never add `Access-Control-Allow-Origin: *` to bypass a firewall, especially when requests carry credentials.

### 17.2. CSRF on requests using cookie sessions

If POST `/cart;channel=web` passes the firewall yet lacks a CSRF token, Spring Security may return `403`. This may be the **correct** behavior of `CsrfFilter`.

Do not disable CSRF just to prove matrix variables bind. Test with a valid token, for instance using `csrf()` from `spring-security-test` in MockMvc, and also test the missing-token case.

### 17.3. CSP/HSTS/XFO do not replace URL authorization

CSP, `X-Frame-Options`, HSTS, and `X-Content-Type-Options` are **response-side defenses**. They do not prevent an ambiguous URL from selecting the wrong chain or reading the wrong resource. A response with complete security headers can still leak data if authorization is wrong.

Conversely, a request rejected very early by the firewall may not pass through `HeaderWriterFilter`, so a `400` response may lack certain default headers. To evaluate browser protection on public error pages, identify the **response-emitting layer** and the proxy/container policy.

## 18. Observing real requests through a Servlet container and proxy

### 18.1. A simple HTTP check

On staging you are authorized to test:

```bash
# Canonical URL, without matrix data:
curl -sS -D - -o /dev/null \
  'https://staging.example.test/catalog/shoes/items/42'

# URL with matrix variables, only when authorized to test:
curl -sS -D - -o /dev/null \
  'https://staging.example.test/catalog/shoes;color=red/items/42;rev=v2'
```

On PowerShell, use `curl.exe` and `-o NUL` instead of `/dev/null`. Never put production accounts/cookies/tokens into commands used to share results.

Tests must be run **in a controlled manner**, without sending large batches of abnormal URLs to third-party systems or production without authorization.

### 18.2. Comparing public vs. direct backend

```bash
# Public HTTPS through gateway/CDN:
curl -sS -D - -o /dev/null \
  'https://staging.example.test/catalog/shoes;color=red/items/42'

# Direct backend if permitted and route matches:
curl -sS -D - -o /dev/null \
  'http://127.0.0.1:8080/catalog/shoes;color=red/items/42'
```

When comparing, keep the same method/path, hostname/context path, deploy version, and authentication. If the gateway strips a prefix, a backend path differing from the public path may be **by design**; compare against actual mappings.

If direct backend returns JSON with `color=red` while public returns default `all`, focus on gateway rewrites or cache behavior before modifying `@MatrixVariable`.

### 18.3. Distinguishing 400, 403, and 404

| Status/symptom | Cause to distinguish |
| --- | --- |
| `RequestRejectedException` in backend log | Spring Security firewall rejected; semicolons may be disallowed. |
| Public `400` without backend log | Gateway/Servlet connector may have rejected before the firewall. |
| `404` | Handler mapping mismatch, stripped path parameter, or wrong route rewrite. |
| `401` | Authentication entry point; not firewall by default. |
| `403` | Authorization or CSRF, possibly correct policy enforcement. |
| `200` yet matrix value lost | MVC path parser, proxy rewrite, or controller mapping behaved unexpectedly. |
| `200` with another account's data | Resource authorization or cache key; treat immediately as a security bug. |
| `502/503` | Edge/upstream error, not directly tied to matrix parsing. |

### 18.4. Logging and traces

When debugging, record request ID, escaped path across hops, servlet container version, selected security chain, parser strategy, and HTTP status. Avoid logging raw session IDs, `Authorization`, Cookies, or sensitive queries.

A test endpoint displaying `getRequestURI()`, `getServletPath()`, and `getPathInfo()` can help on staging, yet never expose it publicly if URIs may carry sensitive data.

## 19. Reactive/WebFlux: has an equivalent firewall, yet is not Servlet `HttpFirewall`

The **SPRING_SECURITY_HTTP_PROTECTION** module teaches both Servlet and Reactive. Although this lesson focuses on Servlet, note that WebFlux **has its own firewall mechanism** in modern Spring Security.

| Component | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Request | `HttpServletRequest` | `ServerWebExchange` / `ServerHttpRequest` |
| Chain manager | `FilterChainProxy` | `WebFilterChainProxy` |
| Firewall API | `HttpFirewall` | `ServerWebExchangeFirewall` |
| Strict implementation | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Rejection exception | `RequestRejectedException` | `ServerExchangeRejectedException` |
| Chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Header writer | `HeaderWriter` | `ServerHttpHeadersWriter` |
| Testing | MockMvc, Servlet container | WebTestClient, Reactive HTTP server |

Do not register Servlet `StrictHttpFirewall` expecting it to protect Reactive `ServerWebExchangeMatcher`. For WebFlux, the Spring Security Reference documents `StrictServerWebExchangeFirewall#setAllowSemicolon(true)` as the corresponding exception **if matrix variables are genuinely needed**. However, Reactive configuration and WebFlux testing must be done separately, following the same threat modeling principles and avoiding indiscriminate rule relaxation.

Reactive conceptual example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class ReactiveMatrixFirewallConfig {

    @Bean
    StrictServerWebExchangeFirewall reactiveFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();
        // Consider only after a security review of the Reactive service.
        firewall.setAllowSemicolon(true);
        return firewall;
    }
}
```

Never place both Servlet and Reactive configs in one application context for "double protection". For WebFlux, test route matching on WebTestClient and a real Reactive server.

## 20. Quick diagnostic table

| Symptom | Possible cause | Next step |
| --- | --- | --- |
| `@MatrixVariable` is on controller yet `;` request errors | Default `StrictHttpFirewall` rejects | Consider changing API to query/body; open semicolons only after review. |
| Adding `permitAll` still causes `RequestRejectedException` | Firewall runs before security chain | Do not edit authorization to fix rejections. |
| MockMvc passes, staging returns `400` | Container/gateway rejects path | Compare HTTP parser, proxy URI, and firewall logs. |
| Firewall allows, controller returns `404` | MVC parser/mapping does not support that URL | Check `PathPatternParser` and route URI template. |
| Controller returns `200` yet `@MatrixVariable` is null/default | Semicolon stripped or mapping did not bind | Compare raw URI, servlet path, MVC strategy, and pathVar. |
| Two segments with `q` mix up values | Missing `pathVar` disambiguation | Specify which segment holds each matrix variable. |
| After enabling semicolons, admin route accessed wrongly | Path interpretation mismatch or overly broad auth fallback | Inspect chain/matcher, authorization, and resource-level security. |
| `;jsessionid` appears in URLs | URL-based session tracking | Switch to cookie-only unless there is a valid requirement. |
| CDN serves wrong color's data | CDN cache key strips/normalizes matrix params | Design cache keys, invalidation, and public/private caching. |
| URL with `%3B` is still rejected | Encoded semicolon handled differently or strict policy differs | Check connector/proxy and version; do not blindly open more encodings. |
| JSON has `color=red` yet app opens wrong product | Resource selection/authorization not based on canonical ID | Validate resource ID, tenant, and permissions in service. |
| POST with matrix parameter returns `403` | CSRF token or authorization | Test csrf/auth; do not disable CSRF. |
| Browser reports CORS error on semicolon URL | Preflight or rejected request | Inspect OPTIONS and actual response; identify the blocking layer. |
| HSTS/CSP missing only on gateway `400` | Edge emitted error before backend | Ensure error response policy at the layer capable of generating errors. |
| Legacy MVC `UrlPathHelper` shows no effect | Parsed patterns are enabled | Identify MVC matching strategy and version. |
| WebFlux `StrictHttpFirewall` bean has no effect | Wrong stack | Use `StrictServerWebExchangeFirewall`/appropriate Reactive config. |

### Seven-step resolution process

1. **Describe the URL and business case:** are semicolons truly needed to represent data?
2. **Identify the rejecting layer:** gateway, Servlet connector, `StrictHttpFirewall`, or MVC handler.
3. **Identify the actual URIs:** public URL, upstream path, `requestURI`, `servletPath`, and `pathInfo` in test environment.
4. **Identify MVC parser and binding:** `PathPatternParser`, legacy matcher, URI template, `@MatrixVariable(pathVar=...)`.
5. **Identify security matcher/chain:** selected chain, fallback, CSRF/auth/authorization, and resource identity.
6. **Pick the lowest-risk solution:** query/body/opaque ID first, firewall exception only after review.
7. **Run regressions from unit → MockMvc/WebTestClient → HTTP server → public edge**, including negative tests and caching.

## 21. Practice exercises

### Exercise A — Matrix variables rejected at the firewall

The application has `@GetMapping("/pets/{petId}")` and `@MatrixVariable("q")`; client sends `/pets/42;q=11`; logs show `RequestRejectedException`.

**Guided answer:** a controller being able to read matrix variables does not mean the firewall allows requests through to the controller. Keep strict if `q` can move to query; if matrix is mandatory, run a review, configure `setAllowSemicolon(true)`, and test end-to-end.

### Exercise B — Two values with the same name

`GET /owners/42;q=11/pets/21;q=22`, controller only declares `@MatrixVariable int q`.

**Answer:** when a name appears in multiple segments, use `@MatrixVariable(name="q", pathVar="ownerId")` and `pathVar="petId"` to select the right source.

### Exercise C — Semicolon inside the query

Client sends `GET /cars/42?sort=name;desc`. Team wants to enable firewall `setAllowSemicolon(true)`.

**Answer:** inspect the `;` position and query parser; this is not a matrix parameter in a path segment. Prefer clean query syntax instead of relaxing unrelated path policies.

### Exercise D — Session ID in the URL

A legacy app uses `/cart;jsessionid=...` and does not support cookie sessions.

**Answer:** avoid putting session IDs in URLs because they leak via logs/history/sharing. Consider cookie-only session tracking with appropriate security attributes; do not relax semicolons by default just to keep URL rewriting alive.

### Exercise E — Cache key fails to distinguish colors

Two requests `/catalog/shoes;color=red` and `/catalog/shoes;color=blue` return different results yet the CDN generates the same cache key.

**Answer:** the bug is at the cache normalization layer; fix cache keys/headers, not just the controller. If data is user/tenant-specific, prevent wrong shared caching.

### Exercise F — Enabling semicolons changes the admin chain

After relaxing the firewall, `/admin;v=1/reports` is no longer rejected yet enters a broadly permissive fallback chain.

**Answer:** this is a severe risk. Identify the runtime matcher and actual path values, design deny-by-default, and test USER/anonymous across all variants; never treat `200` as success.

### Exercise G — MVC uses legacy string matching

The firewall already permits semicolons, yet `@MatrixVariable` has no value in an older app using Ant-based path mapping.

**Answer:** check the MVC parser; with legacy matching you may need to adjust `UrlPathHelper.removeSemicolonContent` per the exact version's docs. Do not apply that config blindly to PathPattern parsed matching.

### Exercise H — `%2F` and `;` appear together

A URL `/files/a%2Fb;color=red` is still rejected when `setAllowSemicolon(true)` is enabled.

**Answer:** encoded slash is a separate rule; a semicolon exception does not make encoded slashes valid. Prefer redesigning the resource ID rather than enabling multiple setters via trial-and-error.

### Exercise I — CSRF and matrix variable

`POST /cart;channel=web` is accepted by the firewall yet returns `403` when using a cookie session.

**Answer:** the request passed the firewall yet still needs a CSRF token/authorization. Test with a valid token rather than disabling CSRF to "fix" matrix errors.

### Exercise J — WebFlux needs matrix variables

A WebFlux app registers a Servlet `StrictHttpFirewall` bean yet requests are still rejected by the Reactive firewall.

**Answer:** WebFlux uses `ServerWebExchangeFirewall`/`StrictServerWebExchangeFirewall`; configure the right stack and enable semicolons only after a security review.

## 22. Production checklist

1. **Know whether semicolons are in a path segment or query.** Do not confuse `@MatrixVariable` with `@RequestParam`.
2. **Keep `StrictHttpFirewall` at defaults when matrix variables are not truly needed.**
3. **Prefer query/body or IDs free of special path syntax** instead of relaxing the entire firewall.
4. **If matrix is needed, design an explicit URL grammar** and choose `@GetMapping` with URI placeholders.
5. **Use `pathVar` when a matrix variable name appears in multiple segments.**
6. **Check the MVC parsing strategy**: `PathPatternParser` differs from legacy string/`UrlPathHelper`.
7. **Understand `setAllowSemicolon(true)` can affect multiple routes/chains**, not just one controller.
8. **Do not also enable encoded slash/backslash/percent or unsafe methods** just to make a URL work.
9. **Write negative tests for admin/API/tenant boundaries** with semicolons across segments.
10. **Keep fallback authorization conservative**, never using `anyRequest().permitAll()` to mask mismatched matchers.
11. **Enforce resource-level authorization**: matrix values are not proof of role, tenant, or ownership.
12. **Audit session tracking** and avoid `;jsessionid` in URLs; use proper cookie sessions whenever possible.
13. **Test through gateway/container/CDN**, especially path rewrites and cache keys.
14. **Do not confuse pre-chain rejections with CSRF/CORS/authorization**; inspect the source of `400`/`403`.
15. **Preserve security headers/CSP/HSTS/sessions**, never disabling them while tuning path parsing.
16. **Use stack-appropriate APIs**: Servlet `StrictHttpFirewall`, Reactive `StrictServerWebExchangeFirewall`.
17. **Document version, owner, threat model, rollback plan, and regression tests** for every semicolon exception.

### References

- [Spring Security Reference — Servlet HttpFirewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security Javadoc — StrictHttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/StrictHttpFirewall.html)
- [Spring Security Javadoc — HttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/HttpFirewall.html)
- [Spring Security Javadoc — RequestRejectedException](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/RequestRejectedException.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Framework Reference — MVC Matrix Variables](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/matrix-variables.html)
- [Spring Framework Javadoc — MatrixVariable](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/bind/annotation/MatrixVariable.html)
- [Spring Framework Javadoc — RequestMappingHandlerMapping](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/servlet/mvc/method/annotation/RequestMappingHandlerMapping.html)
- [Spring Security Reference — Reactive ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/)
- [RFC 3986 — Uniform Resource Identifier Syntax](https://www.rfc-editor.org/rfc/rfc3986)
- [Spring Framework Reference — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
