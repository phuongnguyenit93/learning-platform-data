# StrictHttpFirewall and the Principle of Rejecting Abnormal Requests

## 1. Introduction: why might a "readable" request still have to be rejected?

In the **Servlet Firewall** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, a core responsibility is protecting the boundary between **how an HTTP request is represented** and **how Spring Security selects a protection policy**. The module also covers CSRF, CORS, security headers, CSP, HSTS, and session protection; those mechanisms can only function properly when requests are processed along trustworthy paths.

Suppose an application has two URL groups:

```text
/public/**  -> public content
/admin/**   -> requires ADMIN role
```

A normal request `GET /admin/report` has an unambiguous path. However, if a client sends a variant with a semicolon, encoded slash, repeated slash, backslash, or another non-standard representation, the **gateway**, **Servlet container**, **request matcher**, and **controller** layers may not understand the path identically. In that case, the matcher risks applying a policy for **one URL** while the application executes an action for **a different URL**.

`StrictHttpFirewall` is Spring Security Servlet's `HttpFirewall` class designed around the principle of **not accepting HTTP request forms considered unsafe or overly ambiguous**, rather than trying to fix them into a "seemingly valid" URL. It helps reduce the risk that differing path/HTTP request interpretations lead to selecting the wrong security chain.

Illustrative example:

```http
GET /admin;mode=edit/report HTTP/1.1
Host: app.example.test
```

An application may not intentionally support the `;mode=edit` path parameter. If components handle `;` inconsistently, this URL should not be allowed by default just because some handler eventually returns `200`. `StrictHttpFirewall` rejects semicolons in URLs by default in many modern Spring Security versions, requiring developers to actively evaluate before allowing them.

**Key thesis:** a request rejected by the firewall **is not an error to "patch" with `permitAll`, disabling CSRF, or changing authorization rules**. First investigate the validity of the request and the consistency of the layers interpreting it.

### Learning Outcomes

After this lesson, you can:

1. Explain the **reject-by-default principle for abnormal request characteristics** in `StrictHttpFirewall`.
2. Distinguish unnormalized paths, encoded separators, semicolons, HTTP methods outside the allowlist, invalid headers/parameters, and unaccepted hostnames.
3. Know where `StrictHttpFirewall` sits inside `FilterChainProxy` and how it differs from authentication, authorization, gateway HTTP firewalls, and the Servlet container.
4. Analyze the consequences of using `setAllow...`, `setAllowedHttpMethods(...)`, or hostname/header predicate checks.
5. Write unit tests with `MockHttpServletRequest`, test chains with MockMvc, and verify through an HTTP server/proxy in an authorized environment.
6. Diagnose `RequestRejectedException`, HTTP `400`, and superficially similar errors such as `401`, `403`, `404`, or CORS preflight failures.
7. Keep CSRF, CORS, security headers/CSP/HSTS, and session defenses functioning properly without unnecessarily relaxing the firewall.

## 2. Position of `StrictHttpFirewall` in the Servlet architecture

`StrictHttpFirewall` implements the `HttpFirewall` interface. It is not merely a `Filter` inserted at the end of a `SecurityFilterChain`. `FilterChainProxy` uses the firewall **before selecting** the matching security chain for a request.

```mermaid
flowchart TD
    A[Client request] --> B[Gateway / reverse proxy if present]
    B --> C[Servlet container]
    C --> D[DelegatingFilterProxy]
    D --> E[FilterChainProxy]
    E --> F[StrictHttpFirewall inspects request]
    F --> G{Request accepted?}
    G -->|No| R[RequestRejectedException]
    G -->|Yes| H[FirewalledRequest]
    H --> I[SecurityFilterChain matcher]
    I --> J[Security filters: auth, CSRF, headers, authorization]
    J --> K[Controller / resource handler]
    R --> L[RequestRejectedHandler or other error handling]
    K --> M[HTTP response]
    L --> M
```

Key points to remember:

- **The Servlet container can reject earlier:** if the HTTP parser rejects the request syntax, `StrictHttpFirewall` never sees that request.
- **The firewall stands before chain matchers:** `SecurityFilterChain` has not been selected at the time the firewall inspects.
- **Firewall acceptance does not mean authorization is granted:** the request must still pass authentication, CSRF, authorization, and other filters.
- **Firewall rejection can bypass header writers:** the error response does not necessarily receive CSP/HSTS/XFO like a controller-generated response after the security chain.
- **A proxy can rewrite the request:** the path at the client is not necessarily identical to the path the servlet container passes to Spring Security.

### 2.1. Roles of related layers

| Component | Question it answers | Should not be used to replace |
| --- | --- | --- |
| `StrictHttpFirewall` | Are the request's shape and representation accepted by policy? | User permissions, CSRF tokens, CORS policy. |
| `SecurityFilterChain` matcher | Which chain is selected for a request that passed the firewall? | Checking all HTTP request variants before matching. |
| Authentication | By what mechanism has the client proven identity? | Checking whether the URI has safe normalization. |
| Authorization | Which actions is the current identity allowed to perform? | Parsing abnormal request paths. |
| `CsrfFilter` | Does a state-changing request carry the required CSRF token? | HTTP method allowlist and normalization. |
| CORS processing | Under what conditions may a browser from another origin call/read the response? | Verifying application permissions or filtering ambiguous URLs. |
| Header writer/CSP/HSTS | What response policies does the browser enforce? | Controlling dangerous incoming requests. |
| HTTP server/gateway/WAF | Is the request valid per parser, routing, traffic policy, size, and edge rules? | All security matching inside the backend. |

The **defense in depth** principle here is that each layer fulfills its own responsibility, without taking a `403` from CSRF as proof that the firewall rejected an encoded slash.

## 3. Which request groups does `StrictHttpFirewall` reject?

A practical way to understand `StrictHttpFirewall` is grouping risks by **source of ambiguity**. Detailed conditions and configuration APIs can change across Spring Security versions; the table below describes behaviors commonly encountered in Servlet 6.x releases, not an immutable list for every version.

| Group | Example representation | Risk | Strict approach |
| --- | --- | --- | --- |
| Unnormalized path | `/admin/../public`, `/admin//report` | Matcher and container may view them differently. | Reject or let an upstream layer reject per policy. |
| Semicolon / path parameters | `/admin;v=1/report` | Some layers strip `;...`, others keep it intact. | Disallow by default without a design need. |
| Encoded slash | `/files/a%2Fb` | Proxy, container, and framework decode at different times. | Do not allow dangerous encoded slashes by default. |
| Double slash and encoded double slash | `/admin//report`, encoded variants | Separators may be collapsed inconsistently. | Use canonical URLs; verify with a real container. |
| Backslash | `/admin\report`, `%5C` | Some components treat `\` as a separator. | Avoid allowing when unnecessary. |
| Encoded percent / double encoding | `%25`, doubly encoded strings | One layer decodes once, another decodes again. | Do not relax just to "let encoded strings pass". |
| Encoded dot / dot segments | `%2e`, `..` | Can create traversal or normalization discrepancies. | Reject abnormal representations per policy/version. |
| NUL/control/encoded CRLF characters | Invalid representations | Parser/log divergence, unsafe string reflection. | Reject rather than trying arbitrary replace fixes. |
| HTTP method outside allowlist | `TRACE`, custom methods | Unnecessary HTTP surface or lacking matching rules. | Accept only approved methods. |
| Invalid header/parameter | Names or values with disallowed characters | Untrusted parsing, matching, and input handling. | Apply name/value checks per version. |
| Disallowed hostname | Host outside the system's accepted list | Host-header routing/injection, wrong absolute URL construction. | Can use hostname predicate, combined with edge allowlist. |

**Not every example string reaches `StrictHttpFirewall`:** NGINX, Tomcat, or the HTTP server may reject/normalize it beforehand. To confirm which component rejected a specific URL, measure at **each hop**.

### 3.1. Why is "reject instead of silently normalize" a conservative choice?

An error-prone approach is receiving `/public/../admin/report` and letting it pass hoping all layers will rewrite it to `/admin/report` before authorization. Yet if the gateway and application normalize differently, that very assumption creates a route classification vulnerability.

The mindset of a strict firewall is: **when a request has an ambiguous representation outside the system's URL contract, stop processing rather than guessing client intent**. The goal is not turning an abnormal URL into a pretty path, but avoiding misapplied policies.

## 4. URL normalization and three views of the path

For Servlets, there are multiple path values code can read, such as:

- `HttpServletRequest.getRequestURI()`: the request URI path provided by the container, typically preserving certain encoded representations per Servlet semantics.
- `getContextPath()`: the application/context path portion.
- `getServletPath()` and `getPathInfo()`: parts related to servlet mapping, which may be processed/decoded by the container according to its rules.

A request may look the same in logs at one layer yet differ across those APIs. `StrictHttpFirewall` inspects the HTTP/Servlet information it receives to reject representations that fail policy, reducing the chance of disagreement between matchers and handlers.

### 4.1. Distinguishing the URL on the public edge from the URL the application receives

Example:

```text
Public:  https://app.example.test/portal/reports/2026
Gateway rewrite:
Backend: http://127.0.0.1:8080/reports/2026
```

The backend matcher might check `/reports/**`, not `/portal/reports/**`. If the gateway also decodes encoded slashes before forwarding, the request the backend receives can **differ from the raw URL string** sent by the client.

What must be checked:

1. Gateway path rewrite and normalization rules.
2. Container handling for encoded slash, backslash, semicolon, and dot characters.
3. Spring Security firewall settings.
4. How the `SecurityFilterChain` matcher reads the path.
5. Downstream handler mapping and authorization.

Do not relax `StrictHttpFirewall` before identifying at which step the request was altered.

### 4.2. Some illustrative URL strings for analysis

```text
/reports/list
/reports;v=1/list
/reports//list
/reports/%2Flist
/reports/%2e%2e/admin
/reports/a%252Fb
/reports\list
```

The strings above are for **study and testing in authorized systems**. Do not assume all strings are blocked identically across every Servlet container, and do not use them as an attack list to send arbitrarily to third-party systems.

### 4.3. Why is encoded slash a difficult case?

Suppose an API wants to pass an ID of `a/b` in a path variable. The client sends `a%2Fb`. One proxy might preserve `%2F`, a container might decode it to `/`, while another matcher might read request URI and servlet path in two different states.

The outcome is not just a confusing `404`. If authorization relies on path prefixes, decoding at different stages can cause the request to match **an unintended rule**.

Preferred design solutions:

- Use **IDs that do not contain path separators**.
- Use a validated request body or query parameter if the data inherently contains slashes.
- If a protocol requires a specific encoding, define end-to-end semantics clearly and test across gateway/container/framework, accompanied by a security review.

**Enabling `setAllowUrlEncodedSlash(true)` does not force the gateway/container to handle `%2F` consistently.**

## 5. Semicolons and matrix variables: why evaluate before relaxing?

The `;` character can appear in matrix variables/path parameters, for example:

```text
/products;color=red/42
```

However, the presence of `;` can also cause the URL to be interpreted differently by containers, frameworks, reverse proxies, or matchers. Therefore, in modern Spring Security versions, `StrictHttpFirewall` typically **disallows semicolons by default**.

### 5.1. A configuration change that looks small yet has big impact

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// POLICY RELAXATION — consider only after a security review:
// firewall.setAllowSemicolon(true);
```

Enabling this option can allow requests with semicolons deeper into the security chain. It **does not guarantee** that the framework/controller ultimately handles matrix variables properly or that matchers identify the right route.

Before considering a change:

1. Does the feature truly require matrix variables?
2. Do all services/ingresses/containers understand path parameters consistently?
3. Are `/admin/**` and `/public/**` rules affected by `;...`?
4. How are URLs with semicolons logged, used as cache keys, and path-rewritten?
5. Is authorization based on canonical resource IDs rather than raw path strings?
6. Are there negative tests for disallowed representations and positive tests for valid requests?

If it is only to fix a client sending `;` accidentally, **fixing the URL on the client side** is usually safer.

### 5.2. When should the strict default be kept?

If the application does not use matrix variables and has no URL contract involving semicolons, keep the rejection policy. When a change is necessary, make it at the **service design and security architecture** level, not just in a single setter line.

## 6. HTTP method allowlist: defending before checking controller mappings

An HTTP request has a **method** independent of its URL. `StrictHttpFirewall` has a mechanism to permit a defined set of methods.

In many Spring Security Servlet 6.x versions, the method set typically includes:

```text
GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS
```

Do not treat this list as a permanent guarantee across all versions; check the Javadoc and actual dependency. For instance, `TRACE` may be rejected before the security chain selection step, even if no controller defines a TRACE route.

### 6.1. Customizing the method list intentionally

```java
import java.util.List;
import org.springframework.security.web.firewall.StrictHttpFirewall;

StrictHttpFirewall firewall = new StrictHttpFirewall();
firewall.setAllowedHttpMethods(
    List.of("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"));
```

The snippet above only declares the common allowlist, which is **not strictly needed** if the default already fits. If an organization plans to remove `PUT` and `DELETE` because the application only uses GET/POST, all real clients and upstream layers must be tested.

**Important note on CORS:** preflight uses `OPTIONS`. If you narrow allowed methods and forget `OPTIONS`, browsers can be blocked **before the CORS processor runs**, creating hard-to-diagnose CORS errors. Do not fix that by adding a static `Access-Control-Allow-Origin: *` or disabling CSRF.

### 6.2. Distinguishing three different questions

| Question | Related component |
| --- | --- |
| Is this HTTP method allowed to enter security matching? | `StrictHttpFirewall` method allowlist. |
| Does this method/path have a controller mapping? | Spring MVC/Servlet handler mapping; may return `405`. |
| Does the user have permission to perform this action? | Authorization, and CSRF if applicable. |

For example, `DELETE /admin/users/123` may pass the firewall because `DELETE` is on the allowlist, yet still be denied if the user lacks permissions. **"Firewall accepts" is not "DELETE permission granted".**

### 6.3. Avoiding the option that opens all HTTP methods

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// ANTI-PATTERN if used solely to make legacy tests/clients work:
// firewall.setUnsafeAllowAnyHttpMethod(true);
```

This relaxation option should only be considered when there is a special approved architecture and threat model. Allowing every method diminishes the value of the allowlist and can send unexpected methods deep into components not designed to handle them.

## 7. Hostnames, HTTP headers, and parameters: trusted data boundaries

Beyond path and method, `StrictHttpFirewall` versions may provide predicate mechanisms for hostnames, header names/values, and parameter names/values. Specific methods and defaults must be verified **per version**. They help reduce unwanted request characteristics, but do not replace business-layer validation.

### 7.1. Hostname allowlist

Example when a backend only serves `app.example.test` and `localhost` in a learning environment:

```java
import java.util.Set;
import org.springframework.security.web.firewall.StrictHttpFirewall;

StrictHttpFirewall firewall = new StrictHttpFirewall();

Set<String> allowedHosts = Set.of("app.example.test", "localhost");

firewall.setAllowedHostnames(host ->
    host != null && allowedHosts.contains(
        host.toLowerCase(java.util.Locale.ROOT)));
```

This is an **illustrative predicate**, not accounting for all IDN/IPv6 variants, actual proxy hostnames, ports, multiple environments, or hosts verified by trusted servers. In production, normalize domain names and define the **Host header trust boundary** at the gateway/Servlet container. Never blindly assemble client-controlled `X-Forwarded-Host` or `Host` headers to build authorization decisions or redirects.

If an ingress uses an internal upstream hostname, an overly narrow host allowlist can cause legitimate requests to be rejected. Check `getServerName()` actually seen by the backend rather than only looking at the address the user types in the browser.

### 7.2. Header and parameter validation

Some requests may contain header or parameter names that fail valid character policies. `StrictHttpFirewall` provides customizable predicate APIs in supported versions, such as `setAllowedHeaderNames(...)`, `setAllowedHeaderValues(...)`, `setAllowedParameterNames(...)`, or `setAllowedParameterValues(...)`.

**Do not create a blanket "allow only alphanumeric ASCII" rule for all header values:** `Authorization`, `Content-Type`, `Accept-Language`, and other valid header values contain delimiter characters per their syntax. Overly strict rules cause hard-to-explain failures.

If a business restriction is needed, such as only accepting a custom header `X-Client-Mode` in `{read, write}`, perform **dedicated validation at the application layer**. Do not use a global firewall predicate to implicitly redefine the grammar of all HTTP headers.

### 7.3. Control characters and URL-encoded CRLF

Representations such as NUL characters, carriage returns, or encoded line feeds can confuse parsers, loggers, and routing. A strict firewall can reject forms listed in the active configuration.

Do not arbitrarily enable `setAllow...` options related to control characters just because a client uses a "special" encoded string. If data may contain newline characters, pass it in a **properly formatted and validated body** instead of stuffing it into the path or header and relaxing rules.

### 7.4. The firewall alone does not solve HTTP request smuggling

`StrictHttpFirewall` does not replace properly configuring HTTP parsers, reverse proxies, and backend servers for issues like **HTTP request smuggling**, `Content-Length`/`Transfer-Encoding` discrepancies, header/body size limits, or routing across proxies. Many issues happen before a complete `HttpServletRequest` exists for Spring Security to inspect.

Address those risks in the appropriate **proxy/HTTP server infrastructure and framework version**, combined with logging and authorized testing.

## 8. Servlet configuration: keep strict defaults or narrow customizations

Usually you do not need to instantiate `StrictHttpFirewall` yourself: Spring Security already provides a default firewall choice. Configure one explicitly only when you have an approved requirement, and verify the Spring Security version in use.

An illustrative example showing where to register a clear policy:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class FirewallPolicyConfiguration {

    @Bean
    WebSecurityCustomizer webSecurityCustomizer() {
        return web -> {
            StrictHttpFirewall firewall = new StrictHttpFirewall();

            // Only methods confirmed to be supported by the service.
            firewall.setAllowedHttpMethods(List.of(
                "GET", "HEAD", "POST", "PUT",
                "PATCH", "DELETE", "OPTIONS"));

            // Do not proactively relax semicolon, encoded slash, backslash...
            web.httpFirewall(firewall);
        };
    }
}
```

**Why use `WebSecurityCustomizer`?** `HttpFirewall` belongs to `FilterChainProxy`'s request processing **before** selecting `SecurityFilterChain`. If you insert a Servlet filter via `HttpSecurity.addFilterBefore(...)` inside a selected chain, it cannot take the pre-matcher position of `HttpFirewall`.

Do not create multiple competing firewall beans/configurations and guess which one is used. For projects that already have a `WebSecurityCustomizer` or custom `FilterChainProxy`, merge into the existing configuration cleanly.

### 8.1. Keep authorization/CSRF/CORS as normal

An illustrative `SecurityFilterChain` for an application with an API:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApplicationSecurityConfiguration {

    @Bean
    SecurityFilterChain appChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
```

This is a **standalone illustrative** config and should not be copied to replace production configurations with dedicated session/CORS/CSRF settings. If `GET /admin;mode=edit/report` is rejected by the firewall, adding `requestMatchers("/admin/**").permitAll()` will not cure the rejection — because the matcher has not been invoked.

If `POST /admin/report` passes the firewall but lacks a CSRF token, `CsrfFilter` may return `403`. Do not relax `StrictHttpFirewall` to fix CSRF errors.

## 9. Request rejection: `RequestRejectedException` and observed responses

When `StrictHttpFirewall` receives a request violating the rules it enforces, it can throw `RequestRejectedException`. That request is blocked **before selecting a security filter chain**.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as FilterChainProxy
    participant F as StrictHttpFirewall
    participant M as Chain matcher
    participant A as Authorization/CSRF
    C->>P: Request
    P->>F: Inspect and obtain FirewalledRequest
    alt Abnormal request
        F--xP: RequestRejectedException
        Note over M,A: Matcher and filters not called yet
        P-->>C: Response depending on rejection handler / container
    else Accepted request
        F-->>P: FirewalledRequest
        P->>M: Select SecurityFilterChain
        M->>A: Security filters
        A-->>C: Response per auth, CSRF, and handler
    end
```

### 9.1. Does it always return HTTP 400?

**Do not hardcode that conclusion across all versions and environments.** One `RequestRejectedHandler` may turn the rejection into an HTTP status like `400 Bad Request`; another configuration may rethrow the exception. In addition, the Servlet container or proxy may return `400` **before** the request reaches Java.

To diagnose, distinguish:

| Result | Usually involved source | Verification direction |
| --- | --- | --- |
| `RequestRejectedException` in logs/tests | `HttpFirewall` inspected the request. | Check which condition was rejected and the configured handler. |
| `400` without backend logs | Proxy or Servlet HTTP parser. | Compare the request at gateway and direct backend if permitted. |
| `401` | Authentication entry point. | Inspect HTTP Basic/Bearer/form login. |
| `403` | CSRF or authorization, sometimes another layer. | Check token/permissions; do not assume firewall. |
| `404` | Routing/handler mapping or gateway. | Check path after rewrite and controller mappings. |
| `405` | Method unsupported by handler, though it may have passed firewall. | Distinguish firewall allowlist from @RequestMapping. |
| `502/503` | Gateway/CDN/upstream. | Did the backend receive the request? |

### 9.2. Why might a rejected response lack security headers?

`HeaderWriterFilter` typically lives **inside** `SecurityFilterChain`. Requests rejected before chain selection produce error responses that **do not necessarily** contain `X-Frame-Options`, CSP, or HSTS from Spring Security.

When baseline security headers are required on **all public responses**, including errors generated by the proxy/container, design ownership at the layer emitting those error responses. Be careful to avoid having both backend and gateway emit two conflicting CSP/HSTS/XFO headers.

### 9.3. What to log and what not to log?

You can record rejection type statistics, suitably normalized endpoint, method, request ID, version/firewall policy, and response-emitting layer. Do not log raw:

- `Authorization` bearer tokens or passwords.
- Session/CSRF cookies.
- Query contents containing secrets or personal information.
- User-controlled headers/fields with unescaped control characters.

A small volume of rejected requests can happen from misconfigured clients or scanners. However, a sudden spike after deployment may indicate the application just changed routing/encoding or a proxy is rewriting inconsistently.

## 10. Do not relax the firewall by "enabling everything to see if errors go away"

An anti-pattern:

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// DO NOT apply as a blanket solution for 400 errors:
// firewall.setAllowSemicolon(true);
// firewall.setAllowUrlEncodedSlash(true);
// firewall.setAllowUrlEncodedDoubleSlash(true);
// firewall.setAllowBackSlash(true);
// firewall.setAllowUrlEncodedPercent(true);
// firewall.setAllowUrlEncodedPeriod(true);
// firewall.setUnsafeAllowAnyHttpMethod(true);
```

The setter list only identifies decisions that can **expand accepted requests** in supported versions; it is not a checklist to turn on. Some methods may differ or not exist in your version, so check the exact Javadoc.

### 10.1. Process before considering an exception

1. **Reproduce on staging:** capture the valid request the client intends to send and the actual response.
2. **Identify the rejecting layer:** HTTP parser, proxy, Servlet container, or `StrictHttpFirewall`.
3. **Review URL design:** can semicolons/encoded slashes/dot segments be eliminated?
4. **Evaluate cross-layer interpretation:** how is that URL viewed by the gateway, container, security matcher, and handler?
5. **Assess impact on defenses:** are chain order, authorization, CSRF, CORS, sessions, and caching affected?
6. **Pick the narrowest change:** fixing the URL/client/proxy is usually better than enabling unnecessary setters.
7. **Write positive and negative tests:** valid URLs must work; ambiguous/disallowed URLs must remain blocked.
8. **Document the decision:** threat model, framework version, and responsible approver.

### 10.2. Relaxing for compatibility does not mean the request is safe

Suppose you enable semicolons to use matrix variables. One new route working properly is not enough to prove all `/admin/**` and `/public/**` rules still protect accurately. You must test **semicolon variants across every sensitive route**, including when the gateway caches or rewrites URIs.

Similarly, enabling encoded slashes to support a path variable does not prove the proxy does not double-decode or that the controller does not resolve the wrong resource ID.

## 11. Unit testing `StrictHttpFirewall`: testing the contract directly

Because the firewall operates before reaching controllers, **unit testing `getFirewalledRequest(...)` directly** is often clearer than only asserting HTTP status `400` through a complex stack.

The following examples follow Spring Security Servlet 6.x and `spring-test`, using `MockHttpServletRequest`. Place the code in a JUnit 5 test module with the appropriate `spring-security-web` and `spring-test` dependencies.

### 11.1. Valid request is accepted

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.FirewalledRequest;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertEquals;

class StrictHttpFirewallPolicyTest {

    private final StrictHttpFirewall firewall = new StrictHttpFirewall();

    @Test
    void ordinaryGetIsAccepted() {
        var request = new MockHttpServletRequest("GET", "/reports/list");
        request.setServletPath("/reports/list");

        FirewalledRequest safe = firewall.getFirewalledRequest(request);

        assertEquals("/reports/list", safe.getServletPath());
        safe.reset();
    }
}
```

This test proves a normal mock request is accepted. It **does not prove** every real URI over HTTP/2, Tomcat, or NGINX will be passed into Java by the container under that exact mock representation.

### 11.2. Semicolon is rejected under strict defaults

```java
import org.springframework.security.web.firewall.RequestRejectedException;
import static org.junit.jupiter.api.Assertions.assertThrows;

// Add to StrictHttpFirewallPolicyTest class:
@Test
void semicolonIsRejectedByDefault() {
    var request = new MockHttpServletRequest(
        "GET", "/reports;v=1/list");
    request.setServletPath("/reports;v=1/list");

    assertThrows(RequestRejectedException.class,
        () -> firewall.getFirewalledRequest(request));
}
```

This expectation assumes an **uncustomized** strict firewall. If the project has set `setAllowSemicolon(true)` for an approved need, the test should verify **the new policy itself**; do not treat a failing default test as a reason to automatically disable testing.

### 11.3. Method outside the allowlist is rejected

```java
@Test
void traceMethodIsRejected() {
    var request = new MockHttpServletRequest("TRACE", "/reports/list");
    request.setServletPath("/reports/list");

    assertThrows(RequestRejectedException.class,
        () -> firewall.getFirewalledRequest(request));
}
```

A Servlet container may block TRACE at the HTTP layer before Java. Unit tests verify the firewall policy independently, while end-to-end tests show what a real client receives.

### 11.4. Testing both branches of a custom method allowlist

```java
import java.util.List;

@Test
void onlyApprovedMethodsCanPass() {
    var restrictedFirewall = new StrictHttpFirewall();
    restrictedFirewall.setAllowedHttpMethods(
        List.of("GET", "HEAD", "OPTIONS"));

    var get = new MockHttpServletRequest("GET", "/health");
    get.setServletPath("/health");
    var safe = restrictedFirewall.getFirewalledRequest(get);
    safe.reset();

    var post = new MockHttpServletRequest("POST", "/health");
    post.setServletPath("/health");

    assertThrows(RequestRejectedException.class,
        () -> restrictedFirewall.getFirewalledRequest(post));
}
```

This example tests an illustrative **read-only** policy, **not** a general recommendation for applications with form POSTs, logins, or data-modifying APIs. If the real service supports POST, do not deploy this allowlist.

### 11.5. Normalization tests should not rely on mocks alone

You can construct mocks containing `%2F`, `//`, `%5C`, or dot segments, but the outcome on a **real** Servlet container also depends on whether the URI is decoded/transformed before reaching the request object. For such cases, unit tests must be supplemented by **integration tests through the actual Tomcat/Jetty/ingress** to prove the real path.

Do not use mock unit tests to conclude a path confusion vulnerability has been fixed end-to-end.

## 12. Integration testing: firewall before chain, authorization after chain

A meaningful test suite should verify both that **valid requests are routed to the right chain** and that **abnormal requests are rejected before the chain**.

### 12.1. Two-chain configuration for observation

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
class FirewallChainDemoConfig {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/health").permitAll()
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .headers(headers -> headers.addHeaderWriter(
                new StaticHeadersWriter("X-Test-Chain", "api")));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated())
            .headers(headers -> headers.addHeaderWriter(
                new StaticHeadersWriter("X-Test-Chain", "web")));

        return http.build();
    }
}
```

`X-Test-Chain` is a debug marker for the lesson, not a standard security header; remove it after diagnosis. Production must maintain required authentication/CSRF/CORS/session policies; do not create a new overlapping chain just to add a marker.

### 12.2. Test controller

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class FirewallDemoController {

    @GetMapping("/api/health")
    String apiHealth() {
        return "api-ok";
    }

    @GetMapping("/public/info")
    String publicInfo() {
        return "public-ok";
    }
}
```

### 12.3. MockMvc verifying valid requests

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class FirewallChainIntegrationTest {

    @Autowired MockMvc mvc;

    @Test
    void apiHealthIsSelectedIntoApiChain() throws Exception {
        mvc.perform(get("/api/health"))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Test-Chain", "api"))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void publicInfoIsSelectedIntoWebChain() throws Exception {
        mvc.perform(get("/public/info"))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Test-Chain", "web"));
    }
}
```

This proves that valid routes hit the intended filter chain **in the test context**. Do not use the marker as evidence that a user has permission to access admin resources or that CSRF is protected.

### 12.4. Be careful when asserting HTTP 400 for rejected requests

A test like:

```java
// Illustrative only, DOES NOT mean every version/test context returns 400.
// mvc.perform(get("/api;v=1/health"))
//     .andExpect(status().isBadRequest());
```

may fail because `RequestRejectedException` may be thrown rather than converted into an HTTP status by the test setup. `RequestRejectedHandler` and the container's error path can differ in production.

Choose **two independent tests**:

- Firewall unit test verifying `RequestRejectedException` on controlled inputs.
- End-to-end test on a real server verifying status, headers, and logging matching the **deployed rejection handler**.

Do not modify the firewall to force a status assertion to pass when the real cause is that the test does not simulate the error handler properly.

## 13. An HTTP 400 response is not necessarily produced by the firewall

For an abnormal request, several outcomes are possible:

```mermaid
flowchart TD
    A[Client sends abnormal URL or method] --> B{Gateway accepts?}
    B -->|No| G[Gateway returns 4xx]
    B -->|Yes| C{HTTP parser/container accepts?}
    C -->|No| H[Container returns 4xx]
    C -->|Yes| D{StrictHttpFirewall accepts?}
    D -->|No| I[RequestRejectedException / handler]
    D -->|Yes| E[Select SecurityFilterChain]
    E --> F[CSRF / auth / authorization / handler]
    G --> J[Client observes status & headers]
    H --> J
    I --> J
    F --> J
```

A `400` response can come from the gateway, Tomcat, a Servlet filter outside Spring Security, or `RequestRejectedHandler`. That explains why you may see no Spring Security logs, no CSP, or different responses between local and staging.

### 13.1. Comparing across multiple checkpoints

| Evidence | What can be concluded? | What cannot yet be concluded? |
| --- | --- | --- |
| `assertThrows(RequestRejectedException>` in unit test | The specific firewall policy rejected the mock request. | What status the real gateway/container returns. |
| MockMvc sees the right chain marker | Valid request enters the right chain in test context. | That the HTTP parser/public ingress handles it the same way. |
| Backend HTTP returns 400 | Backend or container rejected at some layer. | Whether it was definitely `StrictHttpFirewall`. |
| Public HTTPS returns 400, direct backend returns 200 | There is a difference before or at backend per request/context. | That gateway is the sole source if request headers/paths differ. |
| Log from `RequestRejectedException` | Evidence that the firewall received an abnormal request. | Whether client received 400 or which security headers. |
| Browser reports CORS error | Preflight did not pass browser policy. | That firewall is the cause without inspecting `OPTIONS` status. |

**Note:** A CORS failure can appear because preflight was rejected by the firewall if you removed `OPTIONS` from the allowlist; however, a CORS error can also stem from credentials, origin, request headers, or auth filters. Always inspect the actual response.

## 14. Proxy, container, and HTTP client: where to safely reproduce issues

### 14.1. Common deployment diagram

```text
Browser --HTTPS--> CDN/NGINX --HTTP or internal HTTPS--> Tomcat/Jetty
                                                        |
                                                        v
                                      DelegatingFilterProxy
                                                        |
                                                        v
                                       FilterChainProxy
                                                        |
                                                        v
                                       StrictHttpFirewall
```

An encoded separator may already have been processed by the gateway or container before reaching Java. Consequently, a `setAllowUrlEncodedSlash(true)` change may **have no effect** if an earlier layer already rejected the request.

### 14.2. Observing real responses on staging

```bash
# Valid path: verify the request hits the right chain and receives baseline headers.
curl -sS -D - -o /dev/null https://staging.example.test/api/health

# Only when authorized to access the corresponding backend.
curl -sS -D - -o /dev/null http://127.0.0.1:8080/api/health
```

On Windows PowerShell, you can use `curl.exe` and `-o NUL`. Ensure you have staging access permission, valid TLS certificates, and do not paste production tokens/cookies into shared commands.

When testing abnormal URIs, use **approved request cases** in limited numbers; an HTTP client may normalize URLs itself before sending. For example, `curl` has a `--path-as-is` option to preserve certain dot segments; this is only for observing behavior in an **authorized test environment**, and is insufficient on its own to prove all proxy or Servlet container behaviors.

### 14.3. Properties to record

Record at each hop:

- The raw URL or representation that layer **actually received** (logged/escaped safely).
- HTTP method, host, and scheme.
- Status and name of the response-emitting layer.
- Is there a `RequestRejectedException` log?
- Which matcher/chain was selected if the request was accepted?
- Do final headers include CSP, `nosniff`, HSTS, or CORS responses as required?
- Were there proxy rewrites, CDN caching, or redirects?

Do not log raw `Authorization`, `Cookie`, CSRF tokens, or queries containing secrets. If a request is rejected due to control characters, the logging system must escape them to avoid log injection.

### 14.4. Do not send malformed requests indiscriminately to production

Tests for encoded slashes, semicolons, double decoding, or unusual methods should run in a planned staging environment, or in unit/integration tests. Do not cause request flooding, exceed header/body limits, or fire malformed payloads at systems without testing authorization. The goal is verifying **the application's defense policy**, not introducing operational risk.

## 15. Regression testing strategy after firewall changes

A minimal test suite should cover both **allowed inputs** and **inputs that must be rejected**, along with security chain behavior after passing the firewall.

| Case | Expected firewall-level outcome | Additional checks |
| --- | --- | --- |
| Valid `GET /public/info` | Accept | WEB chain, status/public access, security headers. |
| Valid `GET /api/health` | Accept | API chain, marker/debug or real config. |
| `POST /settings` with valid URL/method | May accept | CSRF token and authorization decide next. |
| Valid `OPTIONS /api/orders` preflight | Accept if OPTIONS permitted | CORS origin/method/headers/credentials. |
| `TRACE /api/health` | Reject under typical strict allowlist | RequestRejectedException or earlier layer rejects. |
| `/reports;v=1/list` | Reject if semicolons disallowed | Ensure routes cannot silently alter authorization. |
| `/files/a%2Fb` | Verify encoded slash policy | Compare raw URL across gateway/container. |
| `/admin//report` | Verify normalized-path policy | No chain/matcher bypass. |
| `/public/../admin` | Verify normalization and routing | Do not treat as public if normalized to admin. |
| Host outside allowlist if configured | Reject at appropriate layer | Do not use untrusted Host to build redirects. |
| Oversized/malformed request rejected by container | May not reach firewall | Error policy at container/edge. |
| `401` or `403` after firewall | Firewall accepted input | Auth/CSRF/authorization working properly. |

### 15.1. Tests that add security value

- **Cross-layer consistency:** is the same URL understood as the same resource by the gateway, container, chain matcher, and handler?
- **Negative security assertions:** ambiguous URLs must not accidentally fall into a `permitAll` rule.
- **CORS regression:** `OPTIONS` preflight still works per allowlist; do not open methods beyond need.
- **CSRF regression:** POST with cookie session still requires a CSRF token per policy.
- **Headers regression:** successful responses continue carrying appropriate `nosniff`/CSP/HSTS; very early errors may need an edge baseline.
- **Session regression:** `Secure`, `HttpOnly`, `SameSite` cookies and auth state are unchanged by firewall config.
- **Deployment:** when upgrading Spring Security/Tomcat/NGINX, re-test encoded separators, semicolons, and routing with approved cases.

## 16. How does Servlet differ from Reactive/WebFlux?

The **SPRING_SECURITY_HTTP_PROTECTION** service teaches both stacks, but this lesson focuses on **Spring Security Servlet's `StrictHttpFirewall`**. Do not assume WebFlux has an equivalent `StrictHttpFirewall` with the same setters.

| Aspect | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Request object | `HttpServletRequest` | `ServerWebExchange` / `ServerHttpRequest` |
| Spring Security chain entry point | `FilterChainProxy` | `WebFilterChainProxy` |
| Firewall under review | `StrictHttpFirewall` / `HttpFirewall` | Not the same Servlet `StrictHttpFirewall` API |
| Chain and matcher | `SecurityFilterChain` / `RequestMatcher` | `SecurityWebFilterChain` / `ServerWebExchangeMatcher` |
| Servlet path, context path | `getServletPath()`, `getPathInfo()` APIs | WebFlux has its own path abstraction |
| Security response header writing | `HeaderWriterFilter` / `HeaderWriter` | `HttpHeaderWriterWebFilter` / `ServerHttpHeadersWriter` |
| Primary tests | `MockHttpServletRequest`, MockMvc, real Servlet server | WebTestClient, Reactive server test |

WebFlux still needs protection against **path ambiguity, proxy rewriting, URI decoding, and HTTP parser differences**, but you must study the mechanisms of Spring WebFlux and the Reactive HTTP server for the exact version. Do not add a Servlet `StrictHttpFirewall` bean to a WebFlux application and expect it to protect `ServerWebExchangeMatcher`.

## 17. Scenario exercises with guided answers

### Scenario A — Semicolon URL rejected

A frontend calls `GET /products;color=red/42`, producing a `RequestRejectedException` in logs. A developer adds `permitAll` for `/products/**` yet the request is still rejected.

**Explanation:** the firewall runs before chain selection and authorization. `permitAll` does not change `StrictHttpFirewall`'s decision. Determine whether matrix variables are a required capability and evaluate proxy/container/matcher consistency before considering relaxing `setAllowSemicolon`.

### Scenario B — Encoded slash needed for ID

An endpoint uses an ID containing `/`, which the client encodes as `%2F`. Local works, staging returns 400.

**Explanation:** gateway, Servlet container, and firewall may handle encoded slashes differently. Prefer an ID design without slashes or move complex data into a validated body/query; do not enable all `setAllow...` setters to dodge the 400.

### Scenario C — OPTIONS blocked

After the backend team trims the HTTP method allowlist down to only GET/POST, cross-origin browsers start reporting CORS preflight errors.

**Explanation:** `OPTIONS` requests can be rejected by the firewall before the CORS processor. Re-evaluate the allowlist for CORS needs, test preflight, and keep auth/CSRF separate. Do not fix with wildcard CORS alongside credentials.

### Scenario D — TRACE detected

An old client sends `TRACE /api/health` and hits a rejection. The team wants to call `setUnsafeAllowAnyHttpMethod(true)`.

**Explanation:** TRACE is not a normal API requirement; check the client/monitoring tool and genuinely supported methods. Do not open all methods just for one client misusing the protocol.

### Scenario E — Unit test passes but gateway returns 404

Unit tests for `StrictHttpFirewall` accept `/api/health`, MockMvc confirms the API chain, yet the public gateway returns 404.

**Explanation:** the request may be mis-rewritten or never routed to the backend. Inspect gateway routing; do not assume the firewall rejected it without a `RequestRejectedException` or corresponding backend log.

### Scenario F — POST returns 403

`POST /settings` has a valid path and passes the firewall, yet returns `403`.

**Explanation:** missing CSRF token or insufficient authorization permissions. The firewall does not replace CSRF/session or authentication; diagnose the rejecting mechanism instead of relaxing request validation.

### Scenario G — 400 missing CSP

A malformed request receives `400` from the container before entering Spring Security, while `GET /health` carries `Content-Security-Policy`.

**Explanation:** security header writers run after a chain is selected; containers or gateways emitting early errors may not inherit backend policies. If CSP/HSTS is needed on public error pages, configure it appropriately at the error-emitting layer.

### Scenario H — Untrusted Host header

The application uses the request's `Host` to build a redirect to the login page. One environment has a reverse proxy that allows arbitrary hosts.

**Explanation:** define the trusted host/proxy boundary, allowlist hosts at the edge/app, and avoid using unvalidated client hosts as redirect targets. The `setAllowedHostnames(...)` predicate can be a supporting layer, not a replacement for trust chain design.

### Scenario I — Static file bypasses chain

Images served directly by a CDN lack `X-Content-Type-Options` issued by the Spring Security backend. The team thinks `StrictHttpFirewall` has a bug.

**Explanation:** the CDN does not call the Java backend; the firewall inspects requests at `FilterChainProxy` when requests reach it. Manage asset policies at the image-serving layer; this is unrelated to URL rejection.

### Scenario J — Configuration in a WebFlux application

A team copies a Servlet `@Bean StrictHttpFirewall` into WebFlux and believes all paths are checked just like Spring MVC.

**Explanation:** `StrictHttpFirewall` is a Servlet API and does not apply directly to `ServerWebExchange`. WebFlux requires its own request validation/path semantics strategy suited to the reactive server.

## 18. Production decision checklist

1. **Keep `StrictHttpFirewall` strict when there is no reason to change it.**
2. **Know that the firewall stands before chain selection** in `FilterChainProxy` on Servlet.
3. **Understand sources of ambiguity:** semicolons, encoded slash/backslash, dot segments, normalization, and invalid methods.
4. **Do not treat `RequestRejectedException` with `permitAll` or by disabling CSRF.**
5. **Do not turn on `setAllow...` in bulk or `setUnsafeAllowAnyHttpMethod`.**
6. **Verify the real path across every layer:** gateway → container → firewall → matcher → handler.
7. **If relaxing a rule, write tests for sensitive routes** to guarantee requests do not enter the wrong chain or bypass authorization.
8. **Test CORS preflight when customizing methods**, especially `OPTIONS`.
9. **Test CSRF/session/auth via their own mechanisms**, without inferring safety from request validation.
10. **Distinguish `RequestRejectedException` from parser 400, authentication 401, and CSRF/authorization 403.**
11. **Establish error and security header policies at the response-emitting layer**, avoiding duplicate/conflicting CSP/HSTS between app and proxy.
12. **Test with unit tests + MockMvc + real HTTP server in an authorized environment**, noting Spring Security/Servlet container versions.
13. **Do not put secrets in logs or URLs** and escape untrusted data when logging rejections.
14. **If using WebFlux, do not apply Servlet `StrictHttpFirewall` directly to the Reactive stack.**
15. **Every change must have a rationale, owner, regression tests, and a rollback plan.**

### References

- [Spring Security Reference — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security Reference — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security API — StrictHttpFirewall](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/StrictHttpFirewall.html)
- [Spring Security API — HttpFirewall](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/HttpFirewall.html)
- [Spring Security API — RequestRejectedException](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/RequestRejectedException.html)
- [Spring Security API — FirewalledRequest](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/FirewalledRequest.html)
- [Spring Security API — FilterChainProxy](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/FilterChainProxy.html)
- [Spring Security Reference — Servlet CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security Reference — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security Reference — Reactive Security Architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html)
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/)
