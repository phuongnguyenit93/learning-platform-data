# Distinguishing Request Rejection from Request Repair or Normalization

## 1. Core problem: one request can have multiple interpretations

In the **Servlet Firewall** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, Spring Security is used to apply HTTP and browser defense layers: HTTP firewall, CSRF, CORS, security headers, CSP, HSTS, and session protection. For these mechanisms to be effective, security matchers and business handlers must understand the request consistently.

Suppose an application has two areas:

```text
/public/**     allows public reading
/admin/**      ROLE_ADMIN only
```

A client sends a request:

```http
GET /public/../admin/reports HTTP/1.1
Host: app.example.test
```

There are two very different ways to react:

1. **Reject the request:** do not select a security chain or controller for that abnormal representation; return an error.
2. **Repair/normalize the request (normalize/rewrite):** turn `/public/../admin/reports` into `/admin/reports` and then process the new request.

The second approach is safe only if **every layer from the gateway to Spring MVC, matchers, authorization, and resource resolvers** uses the exact same meaning of the URL. If security inspects one path while the business handler processes another path, an authorization decision can be made for the **wrong resource**.

Spring Security Servlet's `StrictHttpFirewall` primarily chooses to **reject suspicious requests rather than repairing them into another form**. This is an intentional defensive choice, not a router bug. Official Javadoc warns that unreliable request normalization easily introduces discrepancies; disabling unnormalized-path checking is not even exposed through a simple setter.

At the same time, understand another point accurately: the `HttpFirewall` interface also supports **wrapping requests** to present a stable path view for security matching. The historical `DefaultHttpFirewall` implementation strips path parameters from `servletPath` and `pathInfo` during matching, then restores the original view after the security chain. **Wrapping a request for matchers does not mean modifying the request-target the client sent.**

### Learning Outcomes

After this lesson, the learner can:

1. Distinguish *reject*, *normalize*, *rewrite*, *canonical URL redirect*, *request wrapping for matching*, and *input validation*.
2. Explain why `StrictHttpFirewall` rejects unnormalized URLs and unaccepted encoded separators.
3. Describe `DefaultHttpFirewall`, `FirewalledRequest.reset()`, and the role of `FilterChainProxy`.
4. Understand differences among `requestURI`, `contextPath`, `servletPath`, `pathInfo`, paths received by Spring MVC, and paths at the gateway.
5. Analyze authorization flaws caused by path parameters, encoded slashes, backslashes, double slashes, dot segments, and double decoding.
6. Choose the right place to canonicalize valid URLs without silently "fixing" a suspicious request after authorization.
7. Write unit tests with `MockHttpServletRequest`, integration tests with `FilterChainProxy` and MockMvc, and then verify through a real container/proxy.
8. Avoid confusing firewall `400`s with `404`, `403`, CORS/CSRF, or infrastructure parser errors.
9. Compare protection approaches on Servlet and Reactive/WebFlux.

## 2. Six operations often lumped together as "normalization"

Do not use the word "normalize" without specifying the **subject**, **timing**, and **responsible component**.

| Operation | Meaning | Example | Risk when misunderstood |
| --- | --- | --- | --- |
| **Reject** | Prevent the representation from proceeding; error response. | `StrictHttpFirewall` rejects `/a/../b`. | Confusing HTTP 400 with a nonexistent route or missing permissions. |
| **Normalize/canonicalize** | Map multiple writings into one standard form. | Resolve dot segments per approved rules. | Two layers normalizing differently leads to bypasses. |
| **Rewrite** | A proxy/router alters the URI before upstream receives it. | `/v1/items` → `/api/items`. | Matcher sees a different path than handler or cache. |
| **Redirect** | Return HTTP 3xx so the client sends a **new request** to the canonical URL. | `/old-catalog` → `/catalog`. | Open redirects, loops, unintended method/body changes. |
| **Request wrapper** | Expose a view of path or metadata to downstream code. | Stripping `;param` during security matching in `DefaultHttpFirewall`. | Treating the temporary view as a repaired original URL. |
| **Business validation** | Verify type, ID, ownership, and domain meaning. | `fileId` must be valid; user can read file. | Believing a URL past the firewall is authorized. |

One request can undergo **multiple** operations. For instance, the gateway routes `/v1/**` to backend, the container parses the URI, the firewall rejects invalid URLs, Spring MVC binds IDs, and the service authorizes resources. The rule to keep is **never turning an ambiguous request into an authorized request under a different interpretation**.

### 2.1. Rejecting is not "normalizing to an error page"

When the firewall throws `RequestRejectedException` and `RequestRejectedHandler` sends HTTP `400`, the request **is not turned into a clean route**. The error response simply signals that the request was not accepted.

Never build a handler that "catches the exception, deletes `..`, and re-invokes the controller". That turns a defensive decision into a dangerous self-repair mechanism.

### 2.2. Normalization is not inherently bad

Normalization can be normal practice when designing URLs: lowercasing hostnames, redirecting an old alias to a new URL, or generating stable slugs from server-side data.

However, distinguish:

- **Canonicalization at URL generation time** from trusted data.
- **Redirecting known aliases** via static mappings.
- **Mutating an arbitrary client-controlled request-target** right before/after authorization.

The first two are usually easy to control; the last carries high risk because it can alter resource identity.

## 3. Servlet architecture: which boundary decides what?

```mermaid
flowchart TD
    A["Client sends URL/raw request-target"] --> B["CDN / WAF / Ingress"]
    B --> C["Servlet HTTP parser"]
    C --> D{"Parser accepts?"}
    D -->|No| X["4xx/5xx from edge or container"]
    D -->|Yes| E["HttpServletRequest"]
    E --> F["DelegatingFilterProxy / FilterChainProxy"]
    F --> G["HttpFirewall: reject or wrap"]
    G --> H{"RequestRejectedException?"}
    H -->|Yes| R["RequestRejectedHandler → error"]
    H -->|No| I["FirewalledRequest"]
    I --> J["Select SecurityFilterChain via matcher"]
    J --> K["Authentication / CSRF / authorization"]
    K --> L["FirewalledRequest.reset on leaving security filters"]
    L --> M["Servlet chain / Spring MVC"]
    M --> N["Resource-level authorization and service"]
    N --> O["HTTP response"]
```

This flow is a learning model. Exact wrapper reset timing and behavior depend on the `FilterChainProxy` implementation/version. What Javadoc confirms is:

- `HttpFirewall` is used by `FilterChainProxy`.
- The firewall can reject or return a request wrapper for the security chain to use.
- `FilterChainProxy` calls `FirewalledRequest.reset()` when the request leaves security filtering to enter the application.
- For wrappers that alter path views, reset restores the original path view.
- Modern `StrictHttpFirewall` has a `StrictFirewalledRequest.reset()` that performs no path restoration because it does not adopt `DefaultHttpFirewall`'s path-parameter-stripping strategy.

### 3.1. Why must requests pass through `FilterChainProxy`?

A custom Servlet filter registered directly with the container and standalone Spring Security filters **do not automatically** gain `FilterChainProxy`'s HTTP firewall and reset mechanics.

Systems using Spring Security Servlet should ensure filter proxy configuration follows the framework. Never nest multiple `FilterChainProxy` instances in one chain to "check twice"; nested wrapping can make behavior unpredictable.

### 3.2. `getFirewalledRequest` and `getFirewalledResponse`

The `HttpFirewall` interface:

```java
public interface HttpFirewall {

    FirewalledRequest getFirewalledRequest(
        HttpServletRequest request) throws RequestRejectedException;

    HttpServletResponse getFirewalledResponse(
        HttpServletResponse response);
}
```

Code illustrates Jakarta Servlet signatures for Spring Security 6.x/7.x. Older Spring Security 5.x uses `javax.servlet.*`.

`getFirewalledRequest` can throw an exception; `getFirewalledResponse` can return a wrapper enforcing response rules. The response wrapper rejecting CR/LF during header writes is **a different kind of response validation**, not repairing a client URI.

## 4. `StrictHttpFirewall`: reject instead of auto-repairing

Per Spring Security Javadoc, `StrictHttpFirewall` is the strict implementation of `HttpFirewall`. It rejects suspicious requests with `RequestRejectedException` rather than guessing how to sanitize URLs and letting them proceed.

Examples to recognize:

| Request-target representation | Risk meaning | Typical strict handling |
| --- | --- | --- |
| `/public/../admin` | Dot segment can change namespace after normalization. | Reject if arriving at firewall unnormalized. |
| `/reports/./daily` | Dot segment has redundant representation. | Reject. |
| `/admin//reports` | Duplicate slash; gateway/router may collapse differently. | Typically rejected under strict blocklist. |
| `/files/a%2Fb` | Encoded slash can become path separator after decoding. | Reject under default encoded-slash policy. |
| `/files/a%5Cb` | Backslash may be treated as separator by some layers. | Reject under default backslash policy. |
| `/public/%2E%2E/admin` | Encoded dot can cause traversal after decoding. | Reject under default encoded-period policy. |
| `/files/a%252Fb` | Can become `a%2Fb` then `a/b` after two decodes. | Reject under default encoded-percent policy. |
| `/secure;mode=test/reports` | Path parameters cause matching differences. | Reject semicolons by default. |
| `TRACE /health` | HTTP method outside default allowlist. | Reject method. |
| Disallowed hostname | Request targets hostname outside deployment policy. | Reject if host allowlist is configured. |

Not all requests above will reach the firewall: the HTTP client, reverse proxy, or Servlet HTTP parser may **reject or transform earlier**. In that case, inspect the right layer instead of projecting mock test outcomes onto Internet behavior.

### 4.1. No setter enables all unnormalized URLs

An important distinction between "customizing" and "disabling":

```java
import org.springframework.security.web.firewall.StrictHttpFirewall;

StrictHttpFirewall firewall = new StrictHttpFirewall();

// These setters adjust specific representation groups only:
// firewall.setAllowSemicolon(true);
// firewall.setAllowUrlEncodedSlash(true);
// firewall.setAllowBackSlash(true);
// firewall.setAllowUrlEncodedPercent(true);

// There is no supported setter to completely disable
// the rule rejecting all unnormalized paths.
```

`StrictHttpFirewall` has options for semicolons/encoded separators, yet Javadoc emphasizes that **checking unnormalized URLs** is a rule not disabled by a simple toggle, because the risk is too high.

Do not turn on setters in bulk trying to turn the firewall into a URL normalizer. A request allowed by one setter can still be rejected by another rule or by the container.

### 4.2. "Reject" does not mean all inputs are scanned upfront

Rules like URL/method/host may be checked during `getFirewalledRequest(...)`. Certain header/parameter predicates on `FirewalledRequest` only execute **when the corresponding getter is called**.

Therefore understand the policy as "reject when a violation is detected", rather than claiming a single wrapper call inspects every header/parameter byte upfront.

### 4.3. A valid URL does not mean authorization is granted

`GET /admin/reports` has a canonical path, so it passes the URL firewall. Yet if the user is a USER lacking `ROLE_ADMIN`, `AuthorizationFilter`/method security or the business service still must deny access.

The firewall does not replace:

- Role/permission/tenant checks.
- CSRF token verification.
- CORS origin/method policies.
- Security headers/CSP/HSTS.
- Cookie/session protection.
- Validation of object IDs and business data.

## 5. `DefaultHttpFirewall`: providing a consistent path view for matchers

`DefaultHttpFirewall` is a different implementation taking a lighter approach than `StrictHttpFirewall` in several historical respects.

Javadoc describes wrapping the request to provide **`servletPath` and `pathInfo` values free of path parameters** while the request traverses the security chain. This helps when servlet containers present semicolon parameters differently, causing inconsistent `RequestMatcher` matches.

Illustrative example:

```text
Initial path seen by Servlet:
  /secure;mode=full/reports;version=1

Path view for security matching (DefaultHttpFirewall):
  /secure/reports

After leaving the security chain:
  /secure;mode=full/reports;version=1
```

**These are three views across the wrapper lifecycle**, not a new HTTP request being sent over the Internet.

### 5.1. Does `DefaultHttpFirewall` "fix all bad URLs"?

No. Official Javadoc states `DefaultHttpFirewall` **also rejects unnormalized paths containing directory traversal sequences**; it is not an all-purpose URL repairer, and still disallows encoded slashes by default.

Do not infer:

```text
StrictHttpFirewall = reject everything
DefaultHttpFirewall = normalize everything
```

The accurate model is:

```text
StrictHttpFirewall:
  prefers rejecting suspicious representations;
  does not rely on repairing URLs to make them safe.

DefaultHttpFirewall:
  applies certain path-view transformations for consistent matching;
  still enforces rejection conditions, not an omnipotent sanitizer.
```

Spring Security Javadoc recommends considering `StrictHttpFirewall` because rejection provides stronger safety guarantees than trying to sanitize suspicious URLs.

### 5.2. Why can switching from Strict to Default be dangerous?

A URI previously rejected at the gate can be accepted by `DefaultHttpFirewall` with path parameters stripped **only during security matching**, while the downstream application still sees the original path.

This raises the burden to prove:

- Security matchers pick the right chain.
- MVC handlers resolve the resource with the exact same meaning.
- Path parameters follow an explicit contract.
- No extra decoding/path mutation happens after authorization.
- Resource-level authorization blocks wrong-tenant/wrong-file access.
- CDN/cache/proxy understand URLs consistently.

**Never switch implementations just to make HTTP `400` disappear** without a full test matrix.

## 6. `FirewalledRequest.reset()`: restoring the view, not rewinding the Internet

`FirewalledRequest` is an abstract `HttpServletRequestWrapper` exposing `reset()` for `FilterChainProxy` to call when a request transitions from security filters to the application.

Javadoc explains its purpose: allowing an implementation to alter part of its state **for security infrastructure** and then restore original values when the request leaves the chain.

### 6.1. Reading the three moments properly

| Moment | What `DefaultHttpFirewall` may expose | Meaning |
| --- | --- | --- |
| Before `FilterChainProxy` | Servlet request created by container. | Already subject to parser/ingress transformations. |
| During security matching | `servletPath`/`pathInfo` with path parameters stripped. | Goal is stable matching. |
| After `FirewalledRequest.reset()` | Original wrapper path values restored. | Controller may receive a different representation than security matchers. |

The HTTP request sent by the client is not "restored" after reset. The request already traversed infrastructure; reset affects only the **wrapper's view**.

### 6.2. Does `StrictHttpFirewall` use `reset()` to return a different path?

In modern source, `StrictFirewalledRequest.reset()` is a no-op method. That aligns with the strict strategy: **never silently strip semicolons and flip them back on for controllers like `DefaultHttpFirewall`**.

Still keep in mind: the Servlet container or proxy **may already** normalize before the strict firewall sees the request. "Strict does not auto-repair" does not mean requests arrive at Java with raw client bytes intact on every path.

### 6.3. Do not call reset too early yourself

Never write a custom filter calling `reset()` before all security matching/authorization needing a consistent path view finishes. Let `FilterChainProxy` own the wrapper lifecycle. If an app needs to store a canonical resource ID, **parse and validate** it per business contract rather than calling reset as a data-normalization step.

## 7. `requestURI`, `servletPath`, and `pathInfo` do not necessarily match

The APIs:

```java
request.getRequestURI();
request.getContextPath();
request.getServletPath();
request.getPathInfo();
request.getQueryString();
```

are all provided by Servlet yet carry distinct meanings:

- `requestURI` is the request URI path per the Servlet API, excluding query.
- `contextPath` represents the deployment's context root.
- `servletPath` is the path portion tied to servlet mapping.
- `pathInfo` is additional path data depending on servlet mapping.
- `queryString` is the query, excluded from paths matched by most URL matchers.

Example public request:

```http
GET /portal/admin/reports?page=2 HTTP/1.1
Host: app.example.test
```

If the app is deployed at context root `/portal` and DispatcherServlet maps `/`, values may correspond to:

```text
requestURI  = /portal/admin/reports
contextPath = /portal
servletPath = /admin/reports
pathInfo    = null
queryString = page=2
```

This is **one example**, not a rule for every servlet mapping. With `/api/*` mapping, `servletPath`/`pathInfo` split differently. Fields may also undergo container decoding/normalization.

### 7.1. Why are custom regexes checking `requestURI` error-prone?

Anti-pattern:

```java
// Risk: context path, pathInfo, semicolons, encoding, and prefixes can differ.
boolean protectedRoute =
    request.getRequestURI().startsWith("/admin");
```

If the context root is `/portal`, `/portal/admin/reports` does not start with `/admin`. If the path is `/administer`, `startsWith("/admin")` matches wrongly. An encoded separator could be decoded by another layer into a different route.

Use Spring Security matchers matching your version and servlet mapping, paired with **deny-by-default** and service-layer permission checks. Avoid building custom canonicalization functions for authorization when the framework already provides tested parsers/matchers.

### 7.2. Matching against paths exposed by the firewall

Some matchers rely on `servletPath + pathInfo`, while MVC/`PathPattern`-integrated matchers handle parsing differently. Never assume every `RequestMatcher` type inspects the exact same raw string.

When facing an ambiguous URL, measure:

1. Form of the URL sent by the client.
2. Upstream URI after proxy rewrite.
3. Servlet API paths before the firewall.
4. Path view inside `FirewalledRequest` when matchers run.
5. Selected controller/resource.
6. Actual identity authorized.

## 8. Why does "repair then process" cause authorization discrepancies?

Consider the policy:

```text
/public/**   -> permitAll
/admin/**    -> hasRole("ADMIN")
/**          -> denyAll
```

An abnormal request may undergo two interpretations:

```text
Security matcher sees:      /public/../admin/reports
Handler after normalizing:  /admin/reports
```

If a faulty matcher views the path as `/public/**` while the handler accesses an admin resource, access can be granted based on **a different path than the actual resource**. Systems relying solely on path-based rules without resource-level authorization suffer worst.

### 8.1. Rule to uphold

**Every authorization decision must apply to the exact same resource identity the handler uses to perform the action.**

Do not merely ask "is there a `@GetMapping`?" or "did the request pass the firewall?"; verify:

- Who is the user/role/tenant?
- What is the final resource ID?
- Does any parser decode again?
- Does the repository/storage use the exact authorized ID?
- Do proxy/cache layers collapse two URL representations?

### 8.2. "Security check" and "use" must never diverge

```java
// ANTI-PATTERN: checking permissions on representation A,
// yet using representation B after extra decoding.
String visiblePath = request.getRequestURI();

if (visiblePath.startsWith("/public/")) {
    String decodedAgain = java.net.URLDecoder.decode(
        visiblePath, java.nio.charset.StandardCharsets.UTF_8);
    // use decodedAgain to access a resource ...
}
```

Beyond check/use divergence, `URLDecoder` follows `application/x-www-form-urlencoded` semantics turning `+` into space; it is not an appropriate parser for general URI paths. Never decode arbitrarily after authorization.

### 8.3. A resource-level authorization example

```java
// Application PSEUDOCODE: authorize on a server-resolved entity.
Report report = reportRepository.requireById(reportId);

if (!reportAccessPolicy.canRead(authentication, report)) {
    throw new AccessDeniedException("Not allowed");
}

return reportService.render(report);
```

If users control `reportId`, parse it under an explicit schema, resolve **a single unique record**, and enforce permissions on that record. Never treat URL path prefixes as proof of ownership.

## 9. Semicolons, path parameters, and matrix variables

`;` in paths can carry path parameters/matrix variables depending on spec/router:

```text
/products;category=book/42
/secure;mode=debug/reports
```

### 9.1. Behavior of the two firewalls

- `StrictHttpFirewall`: **rejects semicolons** by default; can be relaxed via `setAllowSemicolon(true)` when a genuine business need exists.
- `DefaultHttpFirewall`: can **strip path parameters from `servletPath`/`pathInfo` during security matching**, then reset the view for downstream.

Do not read Spring Security reference mentioning "path parameters are removed for matching" and conclude `StrictHttpFirewall` **accepts semicolons and silently strips them** by default. Those are two separate behavior branches.

### 9.2. When wanting to use `@MatrixVariable`

If a Spring MVC controller uses:

```java
@GetMapping("/cars/{carId}")
String showCar(
        @PathVariable String carId,
        @MatrixVariable(name = "color", required = false)
        String color) {
    return carId + ":" + color;
}
```

and a client sends `/cars/42;color=red`, verify the entire chain:

- Was `StrictHttpFirewall` intentionally configured to allow semicolons?
- Does Spring MVC parse matrix variables properly for the version/`PathPatternParser`?
- Which URL does the security matcher see?
- Does authorization rely on `carId` and actual owner rather than only path prefix?
- Do gateway/CDN strip/rewrite `;...` or merge cache keys?
- Is legacy `;jsessionid=...` URL rewriting present?

One setter does not solve all consistency concerns. Avoid URL rewriting for session IDs whenever cookie-only session tracking works.

### 9.3. Do not "strip" semicolons in a filter after authorization

If a security matcher permitted a request based on path A, yet another filter strips `;mode=...` converting it to path B, a policy mismatch can occur. Use only framework-designed mechanisms and test **authorization with under-privileged users**.

## 10. Encoded slash, backslash, percent, and double decoding

Delimiters can be represented with percent encoding:

```text
/  -> %2F
\  -> %5C
.  -> %2E
%  -> %25
```

Examples:

```text
/files/a%2Fb
/files/a%5Cb
/files/a%252Fb
```

### 10.1. The issue is not merely "decoded or not"

One layer may receive `a%2Fb` as **one segment containing an encoded slash**, while another decodes it to `a/b` treating it as **two segments**. If matchers/security and handlers/storage pick different resources, authorization fails.

### 10.2. Double decoding

```text
URL data:        /files/a%252Fb
First decode:    /files/a%2Fb
Second decode:   /files/a/b
```

Never build a loop decoding until no `%` remains:

```java
// ANTI-PATTERN: never turn repeated decoding into a normalization policy.
while (value.contains("%")) {
    value = java.net.URLDecoder.decode(
        value, java.nio.charset.StandardCharsets.UTF_8);
}
```

Define an explicit parsing and resource ID contract. When storing an ID containing a slash, use an opaque ID or a query/body field instead of forcing the entire gateway/container/security stack to agree on encoded separators in paths.

### 10.3. A relaxing setter does not mean normalizing

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// Exception example requiring security review:
// firewall.setAllowUrlEncodedSlash(true);
```

Enabling this option **accepts an additional representation**, without creating a contract that all layers always turn it into `/` or preserve `%2F`. Effects depend on the servlet connector, proxy rewrites, MVC matcher, and business code.

### 10.4. Backslash on Windows is not a standard URL separator

Although Windows filesystems use backslashes in many APIs, HTTP URL paths are not local filesystem paths. Never pass `getRequestURI()` directly into `Path.of(...)` to open files.

Resolve files using validated IDs, server-side mappings, canonical paths under a storage root, and authorization on the real resource; watch symlinks if applicable.

## 11. Dot segments and duplicate slashes

Two classic examples:

```text
/public/../admin
/admin//reports
```

### 11.1. Why is `/a/../b` suspicious?

It may be normalized to `/b` by one layer; if another layer keeps `/a/../b` as a literal string during permission checks, the two layers understand different namespaces.

`StrictHttpFirewall` rejects unnormalized URLs. `DefaultHttpFirewall` also restricts path traversal per Javadoc. Never treat Default as an official bypass for `/../`.

### 11.2. Duplicate slashes differ from dot segments

`/admin//reports` may be collapsed to `/admin/reports` by some gateways, while another router preserves double slashes. Strict's specific rules for duplicate slashes do not mean every server shares identical semantics.

When clients have no reason to generate URLs with duplicate slashes, **fixing the URL generator/client** is usually safer than relaxing the firewall.

### 11.3. "Normalizing at the gateway" can be valid yet does not exempt testing

An ingress may define a canonical URI policy in front of the backend. If so:

- Maintain a single, version-controlled rule set.
- Do not decode separators inconsistently across multiple hops.
- Ensure edge auth/rate limits/caching use matching canonical identities.
- Ensure Spring Security and MVC resolve the same real resource.
- Test bypass routes with adverse methods/users/tenants.
- Never leave direct-to-backend routes bypassing edge policies.

Crucially: once the gateway mutates a request, `StrictHttpFirewall` sees only the **remaining representation**. It cannot prove the client originally sent a "clean" URL.

## 12. Should you normalize before the firewall?

`StrictHttpFirewall` Javadoc notes normalizing before the firewall or using `DefaultHttpFirewall` as **technically possible approaches**, while simultaneously warning that normalization is brittle and explaining why rejection was chosen.

Understand this as a **tradeoff**, not default advice.

### 12.1. If clients are sending invalid URLs

Priority steps:

1. Define the URL contract and resource IDs.
2. Fix the URL generator/client/library.
3. If valid legacy URL aliases exist, use explicit redirect mappings.
4. Separate separator-containing data out of path structures.
5. Relax a rule only with a legitimate use case and full cross-layer tests.

### 12.2. If canonicalizing at ingress is required

Adopt only a tightly designed policy:

- Specify the **exact input set** eligible for transformation.
- Restrict applicable methods/schemes/hosts/paths.
- Never apply generic `replace("//", "/")` blindly across all paths.
- Never parse a URL to string, rewrite, and re-parse with a different library.
- Handle percent encoding under one contract and avoid double decoding.
- Watch cache keys/redirects/public URLs.
- Keep backend firewall strict and authorization conservative.
- Test end-to-end from public edge to backend with consistent request identity.
- Maintain rollout/rollback plans, safe logs, and a clear owner.

### 12.3. Distinguish "internal rewrite" from "client redirect"

**Internal rewrite:** client sends A, gateway forwards B upstream. The browser does not necessarily know about B; cookies/caches/links may still follow A.

**Redirect:** server returns `Location: B` with a 3xx status; client chooses to send a **new request** to B. This is publicly observable and usually easier to reason about for **valid** aliases.

Yet redirects are **not** a fix for malformed requests. If a URL is rejected by the HTTP parser or firewall before MVC, no controller can emit a redirect for that URL.

## 13. Designing canonical URLs without repairing suspicious requests

### 13.1. Using fixed alias mappings

An app replacing `/v1/catalog` with `/catalog` can emit an explicit redirect for the valid legacy route.

```java
import java.net.URI;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CatalogAliasController {

    @GetMapping("/v1/catalog")
    ResponseEntity<Void> redirectAlias() {
        return ResponseEntity
            .status(HttpStatus.PERMANENT_REDIRECT) // HTTP 308
            .location(URI.create("/catalog"))
            .build();
    }
}
```

**Distinction:** this controller handles a **registered valid URL**. It does not strip `..`, `%2F`, or `;` from arbitrary client URLs.

### 13.2. Why are relative redirects better than concatenating untrusted Hosts?

`Location: /catalog` stays on the same origin in normal scenarios, avoiding concatenating client-controlled `request.getServerName()` into an absolute URL. For authentication/reset-password/OAuth redirects, even better is using a **canonical public base URL** managed by deployment or a verified tenant/domain registry.

### 13.3. Choosing redirect codes and HTTP methods intentionally

`301`, `302`, `307`, and `308` have different semantics for caching and preserving method/body. For example, `308` generally preserves method and body on the follow-up request, yet should not be applied blindly to all POST/DELETE or state-changing endpoints.

When migrating APIs:

- Confirm whether clients support 308.
- Avoid redirect loops.
- Avoid leaking credentials to another host.
- Test method, body, cookies, and CORS.
- Control redirect caching.
- Keep authorization and CSRF on the target endpoint's request.

A redirect from an old route to a new route still passes through the **second request's** policies. Clients are not exempted from security checks simply because the first request was canonicalized.

## 14. Business-data "normalization" differs from URL normalization

Not all canonicalization involves the firewall.

For example, user-entered emails, product codes, or slugs:

```text
Raw input:       "  spring security  "
Normalized slug: "spring-security"
```

A service may intentionally generate slugs from data, yet must determine:

- Is canonicalization for a **search key** or an **identity**?
- Does it lose distinctions the domain requires?
- Does authorization run on the looked-up record or raw string?
- Can two distinct inputs collide?
- Should both original and canonical values be stored per business rules?

**Never apply slug rules to the firewall's URI parser.** Domain normalization and HTTP path normalization hold separate duties.

### 14.1. When should resource IDs be normalized?

If an API accepts a unique opaque ID, validate format then fetch the record. If an ID has published aliases, alias mapping must resolve to **a single server-owned canonical record**, followed by authorization on that record.

Never check permissions on an ID first, replace it with a normalized form, and fetch a different record.

### 14.2. Casing also has multiple semantics

DNS hostnames are typically case-insensitive; path segments, resource IDs, and parameters are **not inherently** case-insensitive. Never lowercase entire request paths merely because host lookups are case-insensitive.

## 15. Safe Servlet configuration: keep `StrictHttpFirewall` by default

In many Spring Security Servlet applications, no explicit firewall declaration is needed: `StrictHttpFirewall` is the default choice.

If you want it stated explicitly in Java config, e.g. Spring Security 6.x/7.x:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class ServletFirewallConfiguration {

    @Bean
    WebSecurityCustomizer firewallCustomizer() {
        return web -> web.httpFirewall(
            new StrictHttpFirewall());
    }
}
```

This is a **configuration-placement example**, not a mandatory step for every project. Avoid defining multiple competing firewall beans/customizers. When Spring Security already has configuration, unify in one place and test the runtime instance.

### 15.1. If matrix variables are genuinely needed

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// Only after security review and matrix-variable testing:
firewall.setAllowSemicolon(true);
```

This **permits an additional representation**; it does not turn `StrictHttpFirewall` into `DefaultHttpFirewall` and does not guarantee controllers/matchers agree automatically.

### 15.2. Why not choose `DefaultHttpFirewall` as a "quick fix"?

```java
import org.springframework.security.web.firewall.DefaultHttpFirewall;

// NOT recommended solely to make a strict-blocked URL work:
DefaultHttpFirewall permissive = new DefaultHttpFirewall();
```

This implementation has different matching behavior from strict; Javadoc recommends considering strict. Use Default only after reviewing legacy requirements and writing tests proving matching, CSRF, CORS, authorization, path handling, and resource identity.

### 15.3. `HttpSecurity.addFilterBefore` does not replace `HttpFirewall`

`HttpFirewall` is applied by `FilterChainProxy` **before chain selection**. A filter added with `HttpSecurity.addFilterBefore(...)` runs inside an already selected `SecurityFilterChain`.

If an in-chain filter normalizes paths, security matchers may already have selected a chain using the **pre-normalization** view, causing discrepancies. Never use such a filter in place of `StrictHttpFirewall`.

## 16. Unit tests: `StrictHttpFirewall` rejects rather than repairing URLs

Java 17+, Spring Security Servlet 6.x/7.x, Spring Test, and JUnit 5 example.

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.FirewalledRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class StrictRejectInsteadOfNormalizeTest {

    private final StrictHttpFirewall firewall =
        new StrictHttpFirewall();

    private MockHttpServletRequest request(String uri) {
        var r = new MockHttpServletRequest("GET", uri);
        r.setServletPath(uri);
        return r;
    }

    @Test
    void rejectsDotSegmentsInsteadOfRewritingThem() {
        var raw = request("/public/../admin/reports");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(raw));

        // Original mock request is not rewritten to "/admin/reports" by firewall.
        assertEquals("/public/../admin/reports",
            raw.getRequestURI());
    }

    @Test
    void rejectsSemicolonByDefault() {
        var raw = request("/secure;mode=full/reports");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(raw));
    }

    @Test
    void rejectsEncodedSlashByDefault() {
        var raw = request("/files/a%2Fb");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(raw));
    }

    @Test
    void acceptsAnAlreadyCanonicalPath() {
        var raw = request("/admin/reports");

        FirewalledRequest safe = firewall.getFirewalledRequest(raw);
        assertEquals("/admin/reports", safe.getServletPath());
        safe.reset();
    }
}
```

### 16.1. What does the test prove?

- `getFirewalledRequest(...)` throws an exception for prohibited representations on the constructed **mock request**.
- There is no "return a repaired path" step.
- `MockHttpServletRequest` bypasses proxies and Tomcat's parser; therefore unit tests **do not prove that raw request-target reaches Java** in production.

For URLs that clients normalize themselves before sending, HTTP integration tests may not reproduce the exact unit-test string; never treat that difference as a `StrictHttpFirewall` bug.

### 16.2. Do not construct mocks with an empty method

```java
// Easily causes RequestRejectedException because empty method is not in allowlist:
var mock = new MockHttpServletRequest();
```

In Spring Test versions, the no-arg constructor can produce an empty method. When testing paths, use `new MockHttpServletRequest("GET", path)`, as in the example above.

## 17. Unit test: `DefaultHttpFirewall` and the temporary `servletPath` view

The following test **intentionally uses the non-strict implementation** to observe the request wrapper.

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.DefaultHttpFirewall;
import org.springframework.security.web.firewall.FirewalledRequest;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DefaultFirewallPathViewTest {

    @Test
    void stripsPathParametersForMatchingAndRestoresOnReset() {
        String original = "/secure;mode=full/reports;v=1";

        var raw = new MockHttpServletRequest("GET", original);
        raw.setServletPath(original);

        var firewall = new DefaultHttpFirewall();
        FirewalledRequest safe =
            firewall.getFirewalledRequest(raw);

        // Security view, not a new HTTP client request-target.
        assertEquals("/secure/reports", safe.getServletPath());

        safe.reset();

        // Wrapper exposes the original path after security filtering.
        assertEquals(original, safe.getServletPath());
        assertEquals(original, raw.getServletPath());
    }
}
```

This is a **comparison test**, not advice to switch production to `DefaultHttpFirewall`. This implementation's Javadoc documents path-parameter stripping and reset.

### 17.1. Why must the test call `reset()`?

Without calling reset, the test sees only the temporary view during security matching. Learners might mistakenly conclude controllers also always receive `/secure/reports`. `FilterChainProxy` calls reset when leaving security filtering; this is part of the wrapper contract.

### 17.2. Do not assume `requestURI` always matches `servletPath`

In the test, we intentionally set both values identically to isolate behavior. Real Servlet containers have context roots, servlet mappings, and decoding rules making `requestURI`, `servletPath`, and `pathInfo` differ.

If a specific Javadoc/version alters implementation details, update tests based on actual path APIs rather than forcing assertions from another release.

## 18. Testing `FilterChainProxy`: which path does the matcher see, and which does downstream see?

This test is especially useful because it proves the **path view changes over time**, not merely via a manual `reset()` call.

A semicolon request is accepted by `DefaultHttpFirewall`. Security matchers and filters see the parameter-stripped path, then the downstream Servlet chain sees the original path after reset.

```java
import java.util.concurrent.atomic.AtomicReference;

import jakarta.servlet.Filter;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.DefaultSecurityFilterChain;
import org.springframework.security.web.FilterChainProxy;
import org.springframework.security.web.firewall.DefaultHttpFirewall;
import org.springframework.security.web.util.matcher.RequestMatcher;

import static org.junit.jupiter.api.Assertions.assertEquals;

class FilterChainProxyPathViewTest {

    @Test
    void matchingViewIsNotTheSameAsDownstreamView()
            throws Exception {

        String original = "/secure;mode=full/reports";

        AtomicReference<String> matchedPath =
            new AtomicReference<>();
        AtomicReference<String> insideSecurity =
            new AtomicReference<>();
        AtomicReference<String> afterSecurity =
            new AtomicReference<>();

        RequestMatcher matcher = request -> {
            matchedPath.set(request.getServletPath());
            return "/secure/reports".equals(request.getServletPath());
        };

        Filter probe = (request, response, chain) -> {
            insideSecurity.set(
                ((jakarta.servlet.http.HttpServletRequest) request)
                    .getServletPath());
            chain.doFilter(request, response);
        };

        var securityChain =
            new DefaultSecurityFilterChain(matcher, probe);
        var proxy = new FilterChainProxy(securityChain);

        // Used solely in test to illustrate historical path stripping.
        proxy.setFirewall(new DefaultHttpFirewall());

        var request = new MockHttpServletRequest("GET", original);
        request.setServletPath(original);
        var response = new MockHttpServletResponse();

        proxy.doFilter(request, response, (req, res) ->
            afterSecurity.set(
                ((jakarta.servlet.http.HttpServletRequest) req)
                    .getServletPath()));

        assertEquals("/secure/reports", matchedPath.get());
        assertEquals("/secure/reports", insideSecurity.get());
        assertEquals(original, afterSecurity.get());
    }
}
```

**What this test does not prove:** whether NGINX or Tomcat forwards semicolons, whether MVC has a matching route, or whether final resource authorization is safe. It only tests the **path-view mechanism inside `FilterChainProxy`** when using one specific firewall implementation.

### 18.1. Why does reset happen before the Servlet chain?

In current `FilterChainProxy`, once security filters complete, the proxy calls `firewallRequest.reset()` before forwarding to the original Servlet chain. Even when no security filters/chain match, it manages the request wrapper according to its lifecycle.

This is why you should never assume controllers always see the exact same `servletPath` that `RequestMatcher` used during chain selection.

### 18.2. What if switched to strict in this test?

Default `StrictHttpFirewall` will reject the semicolon request before matchers/filters are ever invoked. That is a different strategy, not a Mockito/MockMvc bug.

## 19. MockMvc: testing routing and authorization on valid paths

Alongside direct firewall tests, prove that **valid requests** enter the right security chain and under-privileged users cannot access sensitive resources.

### 19.1. Sample security chains

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class FirewallRoutingDemoSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain adminChain(HttpSecurity http)
            throws Exception {

        http
            .securityMatcher("/admin/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().hasRole("ADMIN"))
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallbackChain(HttpSecurity http)
            throws Exception {

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
```

The configuration uses a `denyAll` fallback for unmatched routes; this is a more conservative principle than an overly broad `permitAll` fallback.

### 19.2. Sample controller

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class FirewallRoutingDemoController {

    @GetMapping("/public/ping")
    String publicPing() {
        return "public";
    }

    @GetMapping("/admin/reports")
    String adminReports() {
        return "private";
    }
}
```

### 19.3. Testing normal access and insufficient permissions

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class FirewallRoutingDemoMvcTest {

    @Autowired MockMvc mvc;

    @Test
    void publicEndpointWorks() throws Exception {
        mvc.perform(get("/public/ping"))
            .andExpect(status().isOk())
            .andExpect(content().string("public"));
    }

    @Test
    void ordinaryUserCannotReachAdminResource() throws Exception {
        mvc.perform(get("/admin/reports")
                .with(user("reader").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminCanReachAdminResource() throws Exception {
        mvc.perform(get("/admin/reports")
                .with(user("owner").roles("ADMIN")))
            .andExpect(status().isOk());
    }
}
```

`user(...)` belongs to `spring-security-test`. Spring Boot test packages shift across some major versions; verify your project version before copying imports.

### 19.4. Testing abnormal requests should use two test tiers

```java
// Do not hardcode one status assertion across every setup:
// mvc.perform(get("/public/../admin/reports"))
//     .andExpect(status().isBadRequest());
```

In MockMvc, `RequestRejectedException` may be converted to `400` by a handler, bubble to the test harness, or the request builder/container may simulate paths differently. Use direct unit tests to prove **firewall rules**; use HTTP integration tests with a real Servlet server to prove **final responses**.

### 19.5. Why not test only with an ADMIN user?

An abnormal URL can be misread by the router/authorization yet still return `200` for an ADMIN. Crucial tests must include **under-privileged users**, other tenants, and fallback chains.

## 20. Real HTTP testing: client, gateway, container, and firewall

`MockHttpServletRequest` does not perform full HTTP parsing, percent decoding, path rewriting, or proxy normalization. When an issue spans multiple layers, test in an **owned/authorized** environment, ideally staging.

### 20.1. Valid baseline

```bash
curl -sS -D - -o /dev/null \
  'https://staging.example.test/public/ping'

curl -sS -D - -o /dev/null \
  'https://staging.example.test/admin/reports'
```

Two requests returning different statuses due to authentication/authorization is expected. Record method, principal/cookies, and expected status for each case.

### 20.2. Encoded slash

```bash
curl -sS -D - -o /dev/null \
  'https://staging.example.test/files/a%2Fb'
```

Reading status **is insufficient** to tell which layer rejected. Determine the raw request-target at the client, the URI forwarded by the gateway, parser behavior, and rejection logs on the backend.

### 20.3. Dot segments and `--path-as-is`

Some HTTP clients normalize dot segments before sending. Use `--path-as-is` on staging when testing variants:

```bash
curl --path-as-is -sS -D - -o /dev/null \
  'https://staging.example.test/public/../admin/reports'
```

This option does not guarantee every hop preserves the URL. NGINX, CDNs, or the Servlet container may still normalize/reject. Never conclude the firewall received the verbatim string just because the shell command has `/../`.

### 20.4. Semicolons and matrix variables

```bash
curl -sS -D - -o /dev/null \
  'https://staging.example.test/cars/42;color=red'
```

If the app does not support matrix variables, rejection is the expected policy. If it requires matrix variables, test the right interceptor/router, authorization, and cache keys; send URLs only in authorized environments.

### 20.5. Comparing public edge vs. direct backend

```bash
# Public HTTPS:
curl -sS -D - -o /dev/null \
  'https://staging.example.test/public/ping'

# Direct backend only when authorized and topology aligns:
curl -sS -D - -o /dev/null \
  'http://127.0.0.1:8080/public/ping'
```

When comparing, hold conditions comparable: method, Host, context path, headers, authentication, forwarded scheme, and app version. If the backend sits at a different context root or the edge rewrites paths, the two requests **are no longer a fair comparison**.

### 20.6. Response headers on rejected requests

A request rejected by the parser/firewall before `HeaderWriterFilter` may lack CSP, HSTS, `X-Frame-Options`, or `X-Content-Type-Options` emitted by the Spring Security chain. If baseline headers are required on all public error responses, identify the **response-emitting layer** (edge, container, or handler) and policy ownership at that layer.

## 21. When does an HTTP status help and when does it mislead?

| Status/symptom | Layer that may emit it | Next check |
| --- | --- | --- |
| `400` + `RequestRejectedException` at backend | Spring Security firewall | Check rules and `RequestRejectedHandler`. |
| `400` yet backend has no request log | CDN/NGINX/Servlet parser | Check ingress/connector and request-target. |
| `400` from MVC binding | Parameter/DTO validation | Check controller/exception resolver; do not relax firewall. |
| `301`/`308` | Alias redirect/canonical URL logic | Check Location, method, and target security. |
| `401`/login redirect | Authentication entry point | Check principal/credentials. |
| `403` | Authorization or CSRF | Check token, role, resource ID. |
| `404` | Missing handler or gateway rewrite | Check routing before blaming firewall. |
| `405` | Method unsupported by MVC | Check method handler; do not attribute to firewall. |
| `502`/`503` | Gateway/upstream | Did the backend receive the request? |
| `200` yet wrong resource selected | Possible authorization/normalization mismatch | Check resource identity and negative tests. |
| CSP/HSTS missing on `400` | Error emitted before security header writers | Check response ownership at edge/container. |

**Conclusion:** request rejection and redirect/canonicalization can both produce HTTP responses, yet **status alone does not describe the entire request transformation chain**. Observe each layer.

## 22. How do CSRF, CORS, HSTS, CSP, and sessions interact?

### 22.1. CSRF and methods

`POST /account` with a completely canonical URL can still be rejected by CSRF protection if using a cookie session without a valid token. That is **not** a URL needing normalization.

Never disable CSRF just because a request returns `403`. Inspect the CSRF token repository/handler and authentication model.

### 22.2. CORS preflight

A browser can send an `OPTIONS` preflight with `Origin` and `Access-Control-Request-Method`. `OPTIONS` is in `StrictHttpFirewall`'s default method allowlist, yet preflight can be rejected by CORS policy if origin/method/headers are disallowed.

A request with an ambiguous path may be rejected by the firewall before CORS processing; opening a wildcard `Access-Control-Allow-Origin` does not make that path safe.

### 22.3. HSTS does not repair request URIs

HSTS instructs browsers to use HTTPS for a covered hostname; it does not decide whether a URL path is normalized or rejected. HSTS also does not replace TLS/ingress request validation.

### 22.4. CSP does not replace authorization

CSP protects certain browser behaviors around loading and executing resources. It does not ensure `/public/../admin` matches the right role; firewall and authorization still must function.

### 22.5. URL rewriting and `;jsessionid` sessions

Some legacy Servlet stacks append `;jsessionid=...` to URLs when cookies are unused. This is a semicolon path parameter and can conflict with default `StrictHttpFirewall`.

Prefer cookie-based session tracking with proper cookie attributes (`Secure`, `HttpOnly`, `SameSite` per threat model). If URL session rewriting is mandatory, evaluate leakage via logs/referrers/caches and the full proxy/firewall/router chain rather than simply setting `setAllowSemicolon(true)`.

### 22.6. Authorization is an unskippable layer

A request accepted by the firewall with a canonical URL still must pass auth and resource-level permission checks. That is a core principle of the `SPRING_SECURITY_HTTP_PROTECTION` service when coordinating multiple defense layers.

## 23. Reactive/WebFlux: same problem, different mechanisms

The **SPRING_SECURITY_HTTP_PROTECTION** module covers both Servlet and Reactive. `StrictHttpFirewall` and `DefaultHttpFirewall` in this lesson are **Servlet** implementations operating on `HttpServletRequest`/`FirewalledRequest`.

| Purpose | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Request model | `HttpServletRequest` | `ServerWebExchange`/`ServerHttpRequest` |
| Firewall interface | `HttpFirewall` | `ServerWebExchangeFirewall` |
| Strict implementation | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Security chain manager | `FilterChainProxy` | `WebFilterChainProxy` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Matcher | `RequestMatcher` | `ServerWebExchangeMatcher` |
| Rejection | `RequestRejectedException`/`RequestRejectedHandler` | Reactive rejection exception/handler per version |
| Unit/integration tests | `MockHttpServletRequest`, MockMvc, Servlet server | `MockServerWebExchange`, WebTestClient, Reactive server |

### 23.1. Do not copy `FirewalledRequest.reset()` to Reactive

Reactive requests are represented via `ServerWebExchange` and publishers. Do not expect Servlet-style `getServletPath`/`getPathInfo` or an equivalent `reset()` with identical semantics.

Consult `StrictServerWebExchangeFirewall` for your running Spring Security version; configure/test with Reactive APIs rather than registering a Servlet firewall bean expecting it to protect WebFlux.

### 23.2. Reactor Netty also has a parser before Spring Security

A malformed URL can be rejected by Reactor Netty or ingress before `WebFilterChainProxy`, similar to Servlet containers. Mock `WebTestClient` does not prove a real HTTP parser preserves path representations; test a Reactive HTTP server and public gateway when issues involve cross-layer normalization.

### 23.3. Security principles remain unchanged

Across stacks, the critical decisions remain:

- Reject out-of-contract requests instead of silently guessing intent.
- Parsers, matchers, and handlers use consistent canonical resource identities.
- Enforce authorization on real resources.
- Never trust a URL as "clean" merely because a filter or proxy rewrote it.
- Test both abnormal inputs and under-privileged users.

## 24. Troubleshooting matrix: reject or normalize?

| Symptom | Hypothesis | Handling |
| --- | --- | --- |
| `/a/../b` throws `RequestRejectedException` | Strict rejects unnormalized paths | Fix client URL; do not add a post-matching filter deleting `..`. |
| `/cars/42;color=red` gets `400` | Semicolons rejected by strict | Evaluate `setAllowSemicolon` only if matrix variables are genuinely needed. |
| `%2F` rejected in dev yet staging proxy returns `404` | Another layer handles encoded slashes | Check edge/container parser, not just MVC. |
| Switching to `DefaultHttpFirewall` makes semicolon routes match | Matcher view strips parameters | Verify app view after reset and resource authorization. |
| Controller sees a different path than security matcher | `FirewalledRequest.reset()` or proxy rewrite | Inspect paths at each checkpoint and eliminate policy mismatch. |
| Enabled `setAllowUrlEncodedSlash` yet public still `400` | Proxy/container rejects before firewall | Stop opening more rules blindly. |
| 308 redirect loop | Conflicting alias mapping/canonical URL at edge/app | Pick one owner for canonical URLs and inspect Location. |
| `getRequestURI` includes context root while matcher does not | Servlet path fields differ | Use matchers matching servlet mapping. |
| `URLDecoder` turns `+` into space | Form decoder applied to URI path | Use proper URI parser/context and avoid extra decodes. |
| MockMvc reports valid request yet Tomcat rejects | HTTP parser differs from mock | Add HTTP integration tests. |
| USER reads another tenant's file after normalization | Resource identity/authorization mismatch | Canonical record lookup and object-level authorization. |
| CDN caches two URLs under one entry | Inconsistent proxy cache-key normalization | Fix cache isolation; keep private/no-store. |
| POST `403` | CSRF/authorization rather than URL rejection | Inspect token and principal. |
| OPTIONS preflight fails | Firewall path/allowed method or CORS | Test preflight and actual requests separately. |
| HSTS/CSP absent on `400` | Error emitted before Spring header writers | Check response header ownership at edge/container. |
| Replacing `StrictHttpFirewall` with Default removes `400` yet auth tests fail | Wider accept surface, different matching | Restore strict; analyze root cause. |

### Ten-step inspection workflow

1. Record URL, method, scheme, Host, status, and environment.
2. Confirm whether the client self-normalized dot segments or encodings before sending.
3. Confirm whether the gateway rewrote paths, merged slashes, decoded URIs, or altered Host.
4. Check whether the Servlet HTTP parser rejected before Java.
5. Record `requestURI`, `contextPath`, `servletPath`, and `pathInfo` in a suitable test environment.
6. Confirm whether `FilterChainProxy` uses `StrictHttpFirewall` or another implementation.
7. Confirm whether `FirewalledRequest` alters the matcher path view and when reset runs.
8. Confirm selected security chain, authenticated principal, and permissions on the real resource.
9. Measure status, Location, security headers, cache keys, and error owner on public HTTPS.
10. Apply a narrow fix, run negative tests, and record regression results before release.

Never log raw bearer tokens, session cookies, or full parameter maps just to investigate path matching issues.

## 25. Practice scenarios with guided answers

### Scenario A — Traversal URL blocked

Request `GET /public/../admin/reports` is rejected by the strict firewall. A developer wants to rewrite it to `/admin/reports` and let it proceed.

**Answer:** never arbitrarily repair rejected requests. Fix the client/URL generator; if a valid alias is needed, use explicit mappings. Enforce authorization on the real route/resource.

### Scenario B — `DefaultHttpFirewall` and path parameters

A unit test for `DefaultHttpFirewall` sees `getServletPath()` as `/secure/reports` during matching yet sees `;mode=...` again after `reset()`.

**Answer:** the wrapper alters only the **path view for security matching**, not the original HTTP request. Verify MVC routing and resource-level authorization after reset.

### Scenario C — Does Strict strip semicolons?

A tester thinks the strict firewall accepts `/secure;hack=1/reports` by default and strips `;hack=1`.

**Answer:** Strict **rejects semicolons** by default, unlike Default's path-parameter-stripping mechanism. Do not conflate the two implementations.

### Scenario D — Encoded slash in file ID

A client wants to use `/files/teamA%2Freport` and the server returns `400`.

**Answer:** prefer opaque IDs or query/body; evaluate an encoded-slash exception only when parser/matcher/handler/storage share a consistent contract and negative authorization tests exist.

### Scenario E — Plus sign lost

An application decodes `/products/C++` with `URLDecoder` and ends up with a different path.

**Answer:** form decoding is not a general URI path parsing rule. Use context-appropriate router/URI APIs and avoid re-decoding after matching.

### Scenario F — GET alias redirected with 308

An old URL `/v1/catalog` is redirected to `/catalog` via a 308 redirect.

**Answer:** valid if it is a published alias with tested Location/method/caching and security checks on the new URL. Does not mean arbitrary malformed URIs should be redirected.

### Scenario G — Wrong security chain selected

`/admin/**` requires ADMIN, fallback `/**` requires only authenticated. An encoded/normalized string enters the fallback yet the controller later serves the admin resource.

**Answer:** fix chain selection and parsing consistency; use a deny-by-default fallback and enforce permissions in the resource/service, not solely in URL matchers.

### Scenario H — Proxy collapses duplicate slashes

Public request `/admin//reports` is normalized by NGINX while direct backend tests do not normalize.

**Answer:** document edge/server policy, compare upstream URIs, and ensure caches, authorization, and controllers align. Do not assume the firewall saw the raw URL.

### Scenario I — CORS preflight blocked

OPTIONS to a path with an encoded slash is rejected by the firewall.

**Answer:** OPTIONS methods and CORS are one issue; a URL rejected by the firewall is another. Never open an Origin wildcard to fix a URL; fix the request or rule.

### Scenario J — CSRF 403

A form POST has a canonical path yet lacks a CSRF token and returns 403.

**Answer:** that is CSRF protection, not URI normalization/rejection. Preserve token/session policies.

### Scenario K — Cookie session in URL

A legacy client uses `/home;jsessionid=...`, and strict rejects it.

**Answer:** prefer cookie-only session tracking and evaluate URL-rewriting security risks. If enabling semicolons, test matrix variables, session leakage, and proxy/caching.

### Scenario L — MockMvc passes, real server 400

A unit test builds `MockHttpServletRequest` with an encoded URL that Strict inspects, yet public requests never show up in backend logs.

**Answer:** the HTTP parser/gateway likely rejects earlier. Inspect infrastructure rather than rushing to change Spring's firewall.

### Scenario M — Default fixed the path, so why does the controller still see the old path?

A developer calls `getServletPath()` from a controller and sees the semicolon returned.

**Answer:** `FilterChainProxy` calls `FirewalledRequest.reset()` when leaving security filters; this behavior is by design.

### Scenario N — Full HSTS yet broken policy

Public responses include CSP/HSTS, yet inconsistent URL normalization lets a USER access the wrong resource.

**Answer:** browser security headers do not replace URL parsing/authorization. You need the right chain, canonical resource IDs, and negative tests.

### Scenario O — Redirecting using client-supplied Host

An app normalizes aliases by concatenating `request.getServerName()` into `Location` without checking Host.

**Answer:** use relative redirects or trusted canonical public base URLs/domain registries; avoid Host-header poisoning/open redirects.

### Scenario P — Using a replace filter before the controller

A filter running after Spring Security runs `replace("//", "/")` to fix paths.

**Answer:** this risks divergent representations between security checks and use. Handle at a contracted parser/ingress boundary, or reject; never mutate paths after authorization.

## 26. Production checklist

1. **Clearly distinguish reject, normalize, rewrite, redirect, wrapper view, and business validation**.
2. **Keep `StrictHttpFirewall` at defaults** unless the application has a legitimate requirement to relax.
3. **Know Strict prefers rejecting unnormalized URLs**, not silently repairing them.
4. **Never confuse `DefaultHttpFirewall` with a comprehensive safe normalizer**; it still rejects certain paths.
5. **Understand `DefaultHttpFirewall` strips path parameters for matching** and `FirewalledRequest.reset()` restores the original view.
6. **Never assume Strict also strips semicolons** when by default it rejects them.
7. **Never create filters that decode/replace paths after authorization**.
8. **Never apply `URLDecoder` blindly to URI paths**, especially with `+` and multi-layer encodings.
9. **Never decode repeatedly in a loop until a string looks "clean"**.
10. **Keep path/resource identity consistent** across gateway, Servlet parser, security matcher, and MVC handler.
11. **Keep fallback authorization conservative**; never put unknown paths under `permitAll`.
12. **Enforce resource-level authorization** even when URLs are already canonical.
13. **Prefer fixing client URL generators** over needlessly relaxing the firewall.
14. **Use redirects only for published valid aliases**, never redirecting arbitrary malformed URIs.
15. **Never trust unverified Host/Forwarded headers** to build Location/canonical URLs.
16. **Test semicolons, encoded slash/backslash/period, percent/double decoding, double slashes, and dot segments** in appropriate staging.
17. **Test under-privileged users and other tenants**; ADMIN `200` is insufficient.
18. **Distinguish firewall unit tests, FilterChainProxy path-view tests, MockMvc tests, and HTTP server/gateway tests**.
19. **Do not blame Spring Security for every `400`**, as parsers/edge may reject earlier.
20. **Keep CSRF/CORS/sessions and security response headers** as independent policies.
21. **Verify error responses have appropriate CSP/HSTS at the response-emitting layer** if required by the organization.
22. **Keep request logs safe**, never writing raw tokens/cookies/malformed queries.
23. **Never create multiple conflicting FilterChainProxies or firewall beans**.
24. **Test container/ingress URI parsing after every upgrade or route change**.
25. **Compare Servlet and Reactive APIs**, never applying `FirewalledRequest.reset()` to WebFlux.
26. **Document URL contracts, policy owners, exceptions, tests, rollout, and rollback plans**.

### References

- [Spring Security Reference — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security API — StrictHttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/StrictHttpFirewall.html)
- [Spring Security API — DefaultHttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/DefaultHttpFirewall.html)
- [Spring Security API — HttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/HttpFirewall.html)
- [Spring Security API — FirewalledRequest](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/FirewalledRequest.html)
- [Spring Security API — FilterChainProxy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/FilterChainProxy.html)
- [Spring Security Source — StrictHttpFirewall.java](https://github.com/spring-projects/spring-security/blob/main/web/src/main/java/org/springframework/security/web/firewall/StrictHttpFirewall.java)
- [Spring Security Source — FilterChainProxy.java](https://github.com/spring-projects/spring-security/blob/main/web/src/main/java/org/springframework/security/web/FilterChainProxy.java)
- [Spring Security Reference — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security Reference — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security Reference — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Security API — StrictServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html)
- [Spring Framework Reference — Path Matching](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html)
- [Spring Framework Reference — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/)
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal)
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)
- [NGINX — Request Processing](https://nginx.org/en/docs/http/request_processing.html)
