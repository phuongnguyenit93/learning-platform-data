# Trade-Offs of Placing the Token in URL Parameters

In the `SPRING_SECURITY_HTTP_PROTECTION` module, Spring Security coordinates CSRF, CORS, security headers/CSP/HSTS, HTTP firewall, and session management to prevent unintended state-changing browser requests. In the **CSRF and Forms** chapter, a seemingly minor decision—sending the CSRF token in **URL query parameters** instead of the body or headers—can affect how requests are processed, operational behavior, and security data leakage.

There is one technical scenario that makes this tempting: **file uploads via plain HTML forms**, where the CSRF token sits inside `multipart/form-data`, yet the server wants to check CSRF *before* parsing the multipart body. Putting the token into the query string of the **POST target URL** lets the filter read it earlier. In return, the URL may be recorded in many places where sensitive request bodies or headers normally do not appear.

**Guiding conclusion:** Putting a CSRF token in the URL is a **known trade-off, not a default choice**. With JavaScript, prefer sending it in an **HTTP header**; with regular forms, prefer a hidden input in the **POST body** when processing order fits. Never confuse a CSRF token with a session ID, access token, or presigned URL.

## 1. Learning Objectives

After this lesson, readers can:

- Distinguish a CSRF token in the **query string**, **POST body**, and **HTTP header**, understanding their impact on `CsrfFilter` and Servlet/WebFlux flows.
- Explain why a URL carrying a token easily leaks into **access logs, reverse proxies, observability systems, browser history, `Referer`, and analytics tools**.
- Analyze plain HTML file uploads: choosing between parsing multipart before security, query tokens, or switching to JavaScript headers.
- Design POST forms without leaking tokens via URLs; distinguish **GET for reading data** from **POST for mutating state**.
- Use Spring MVC/Servlet and JavaScript to replace URL tokens with header/body tokens without disabling CSRF.
- Diagnose 403 due to CSRF vs. 401/login redirects, CORS errors, insufficient permissions, or multipart parsing failures.
- Write MockMvc tests for tokens in parameters and headers while evaluating log/URL exposure risks in test environments.
- Compare options on Spring WebFlux/Reactive and design mitigations when legacy systems cannot migrate immediately.

## 2. Is a CSRF Token Part of a URL?

**Not necessarily.** A CSRF token is server-issued data bound to a security context to verify that a state-changing request originated along the expected flow. For cookie-authenticated browser apps, a request can carry both a **session cookie** and a **CSRF token**:

- **Session cookie** identifies authentication/session state; browsers usually send it automatically to matching origins.
- **CSRF token** is explicitly attached by the form or JavaScript, such as a `_csrf` field in the POST body or an `X-CSRF-TOKEN` header.
- **`CsrfTokenRepository`** stores/loads the expected token; **`CsrfTokenRequestHandler`** determines how the value is exposed to and read from requests.
- **`CsrfFilter`** on Servlet validates the token for protected HTTP methods (typically POST, PUT, PATCH, DELETE).

For Spring Security Servlet, the default repository is normally `HttpSessionCsrfTokenRepository`. The expected token is bound to the session and is not necessarily reissued after every POST. Spring Security 6 uses deferred CSRF tokens by default and BREACH masking via `XorCsrfTokenRequestAttributeHandler`: the rendered token string may change across GET requests even when the expected token in the session stays the same.

### 2.1. Three Places a Token Can Be Sent

```http
# Option A — Query string on the POST request URL
POST /orders/confirm?_csrf=<rendered-token> HTTP/1.1
Cookie: JSESSIONID=<session-cookie>

# Option B — Field in the POST body
POST /orders/confirm HTTP/1.1
Cookie: JSESSIONID=<session-cookie>
Content-Type: application/x-www-form-urlencoded

orderId=42&_csrf=<rendered-token>

# Option C — HTTP header
POST /orders/confirm HTTP/1.1
Cookie: JSESSIONID=<session-cookie>
X-CSRF-TOKEN: <rendered-token>
Content-Type: application/json

{"orderId":42}
```

These examples only show token placement—**not real request tokens**. Header and parameter names may differ if the application customizes the repository/handler; read them from `CsrfToken.getHeaderName()` and `CsrfToken.getParameterName()` when needed.

`CsrfFilter` can accept a token sent via a header or a request parameter. In Servlet, a request parameter may come from the query string or a parsed form body. That capability makes query parameters look like a quick fix for multipart bodies. **However, "Spring Security can read the token" is not the same as "that location is safe to hold the token."**

### 2.2. A POST with a Query String Is Still a POST

When an HTML form has:

```html
<form method="post"
      action="/orders/confirm?_csrf=<token>"
      enctype="application/x-www-form-urlencoded">
    <button type="submit">Confirm</button>
</form>
```

the submitted request is a **POST**, because `method="post"`; the query string is merely part of the target URL. Having a query token **does not** make GET a safe action for mutating data. A link `<a href="/orders/confirm?_csrf=...">` issues a GET and must not be used to confirm, delete, or log out.

Spring Security's default CSRF policy usually **does not check tokens on GET/HEAD/OPTIONS/TRACE**, because applications are expected to follow HTTP safe-method semantics for those methods. Putting a token in a GET URL does not make a state-changing GET handler well-designed.

## 3. Why Is Putting the Token in the URL Sometimes Chosen?

The clearest technical reason is **file upload with a plain HTML form**, especially without JavaScript.

With a multipart request:

```http
POST /files/upload HTTP/1.1
Cookie: JSESSIONID=<session-cookie>
Content-Type: multipart/form-data; boundary=----demo

------demo
Content-Disposition: form-data; name="_csrf"

<token-in-multipart-body>
------demo
Content-Disposition: form-data; name="document"; filename="report.pdf"
Content-Type: application/pdf

<file-data>
------demo--
```

Before the server decodes the multipart body, `_csrf` may not yet be available as a request parameter. For the CSRF filter to read the hidden input, multipart must be decoded **before** checking the token. On Servlet, one way is placing `MultipartFilter` before Spring Security.

Some systems prefer to **keep multipart parsing after security** to reduce temporary file creation from unauthorized requests. Spring Security documentation mentions the option of passing the CSRF token in the **action URL** query string so the filter can read the token without parsing the multipart body.

```mermaid
flowchart TD
  A["Multipart HTML form sends POST body only"] --> B{"When can _csrf be read?"}
  B --> C["Parse multipart before security"]
  C --> D["Token in body; may write temp files before checking"]
  B --> E["Keep parser after security"]
  E --> F["Token in URL query"]
  F --> G["Filter reads early; URL risks leaking token"]
  A --> H["If JavaScript is available"]
  H --> I["Send CSRF via HTTP header"]
  I --> J["Filter checks early without putting token in URL"]
```

**Benefit of query:** The token is immediately present on the POST request URL; the filter can read it without parsing the multipart body just to find the token. **Cost:** The token sits in a place that many system layers **log by default** and can share.

Note: a reverse proxy, WAF, CDN, or servlet container may still **buffer the entire HTTP body before security filters run**. Putting the token in a query string or header does not remove the need for request limits at ingress.

## 4. Leakage Channels When Tokens Appear in URLs

Putting a token in a URL does not mean it is "encrypted" simply because the site runs over HTTPS. HTTPS protects traffic in transit, yet many legitimate components **see the decrypted URL** and can store it.

| Channel | Why Can Query Tokens Enter? | Practical Risk |
| --- | --- | --- |
| **Web server access logs** | Request-line or `request_uri` logs usually include the query string. | Tokens remain in long-lived logs readable by many staff or systems. |
| **Reverse proxy, CDN, WAF** | Routing/security appliances record URIs for diagnostics and traffic analysis. | Tokens are replicated across multiple systems and third-party vendors. |
| **APM, distributed tracing, error monitoring** | Instrumentation automatically captures request URLs/attributes on errors. | Tokens enter traces, spans, dashboards, alerts, and incident reports. |
| **Analytics / RUM** | Observability scripts may collect the current URL or form action/request URLs. | Tokens leave the application's original boundary and retention policy. |
| **Browser history/bookmarks, copied links, screenshots** | URLs with queries may persist in history or be copied by users/extensions. | Tokens leak on shared devices, support tickets, or browser recordings. |
| **`Referer` header** | When a tokenized URL becomes a page URL and triggers navigation/subrequests, it can appear in `Referer` depending on policy. | Can leak to other same-origin systems and under some configurations to external origins. |
| **Cache keys, cache logs** | Caches/proxies commonly use URLs as part of keys and metadata. | Tokens may persist in cache metadata even if the response is not cached. |
| **Redirects / chained URLs** | Apps or middleware may preserve query strings across redirects or link builders. | Tokens travel beyond the intended endpoint into subsequent page URLs. |

**Nuance on certainty:** Not every browser stores every POST action URL in history, and not every page sends full query strings to external sites in `Referer`. With modern policies like `strict-origin-when-cross-origin`, HTTPS→HTTPS cross-origin requests usually send only the *origin*, though **same-origin** requests can still transmit full paths/queries. The risk of URL queries lies in the **aggregate of many channels**—especially server/proxy logs—not just `Referer`.

### 4.1. Token Leakage Model Through Observability Systems

```text
Browser sends:
POST /files/upload?_csrf=MASKED_TOKEN (session cookie attached)
                  |
                  v
Reverse proxy  -----> access.log: "POST /files/upload?_csrf=..."
                  |
                  v
APM/Tracing  ------> span.http.url: "/files/upload?_csrf=..."
                  |
                  v
Spring Security -> Valid CSRF -> Controller

Tokens recorded in logs/traces may outlive the session.
```

If a session's token leaks, an outsider **does not automatically obtain the session cookie from the CSRF token alone**. Yet in a CSRF attack, the goal is to make **the victim's own browser** send its existing cookie. If an attacker obtains the CSRF token matching the victim's session, one layer of protection can be neutralized in that context. Exploitability still depends on the repository, token lifetime, session, `SameSite`, other defenses, and request capability.

Never argue that a token is harmless because "it's only CSRF, not a password." It is still a **value that must not be broadcast**.

### 4.2. Are HTTPS, SameSite, and Referrer-Policy Enough?

No. Each layer plays a different role:

- **HTTPS + HSTS** reduces eavesdropping/downgrade attacks on the wire, without preventing legitimate servers and proxies from logging request URLs.
- **`Referrer-Policy: no-referrer`** prevents `Referer` headers from documents, without stripping the token from the served request URL or removing proxy/APM logs.
- **`Cache-Control: no-store`** limits caching response bodies, without guaranteeing logging/tracing tools won't record the URL.
- **`SameSite` cookies** mitigate certain cross-site cookie-sending scenarios; they do not completely replace CSRF protection.
- **CSP and XSS defenses** reduce unauthorized scripts reading the DOM/tokens. If XSS exists, an attacker can read tokens from hidden inputs or meta tags as well, so CSP remains vital—though it never "legitimizes" URL tokens.
- **CORS** governs whether JavaScript can read cross-origin responses; it does not inherently stop a cross-site form from submitting a request.

If the design can keep tokens out of URLs, **eliminating them at the source** is better than relying on downstream mitigations.

## 5. Comparing URL, Body, and Header

| Criterion | URL Query | Hidden Input in POST Body | JavaScript-Sent Header |
| --- | --- | --- | --- |
| Works with plain HTML forms | Yes | Yes | No, unless JavaScript or a special client mechanism is used. |
| `CsrfFilter` reads before multipart parse | Possible | Possibly **no**, depending on filter/multipart parser | Possible, if no parser is placed before security. |
| Appears in request URI and default access logs | **High risk** | Normally no, if logs do not capture bodies | Normally no, if logs do not capture headers; still requires redaction. |
| Can be copied via links/redirects/URL analytics | **Risky** | Less exposed | Less exposed. |
| Depends on multipart boundary handling | Not for reading token | Yes, if token is in multipart body | Not for reading token. |
| Convenience with server-rendered Thymeleaf | Must explicitly build action/query | `th:action` integration usually auto-inserts hidden field | Render meta tags or GET token endpoint + JS. |
| Can token placement fix stale session/token errors? | **No** | **No** | **No**. |
| Recommendation | Avoid; consider only under explicit legacy constraints | Preferred for standard forms | Preferred for JavaScript uploads. |

Note: **Headers are not immune to logging.** If APM captures all request headers or a debug proxy enables sensitive logging, CSRF headers can also be logged. Always configure **redaction** regardless of placement. The difference is that URIs are logged by default across far more infrastructure layers than bodies or headers.

## 6. Illustrative Servlet Example: Upload Form and URL Token

Suppose a Spring Boot 3 app uses Spring MVC, Spring Security, and Thymeleaf or JSP. Illustrative controller and filter chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/files/**").authenticated()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

`/files/**` requires an authenticated user; `POST /files/upload` also requires CSRF. `permitAll()` does not automatically disable CSRF, and a valid CSRF token **does not grant upload permission**.

Minimal controller:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseBody;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

@Controller
public class FileUploadController {
    public record UploadReceipt(long bytesReceived) {}

    @GetMapping("/files/upload")
    String form() {
        return "file-upload";
    }

    @PostMapping(value = "/files/upload",
                 consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @ResponseBody
    ResponseEntity<UploadReceipt> upload(
            @RequestParam("document") MultipartFile document) {
        if (document.isEmpty()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "No file selected");
        }

        // Demo: only indicates the file was received by parser/controller.
        // Has not validated contents or persisted the file durably.
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new UploadReceipt(document.getSize()));
    }
}
```

### 6.1. Using a Query Token: An Intentional Example to See the Trade-Off

In JSP (Servlet), you can build a URL with a CSRF parameter using taglibs to URL-encode the query value properly:

```jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>

<!-- Illustrates a workaround only when multipart cannot be parsed before security.
     NOT recommended as a default production pattern. -->
<c:url var="unsafeUploadAction" value="/files/upload">
    <c:param name="${_csrf.parameterName}" value="${_csrf.token}" />
</c:url>

<form method="post"
      action="<c:out value='${unsafeUploadAction}'/>"
      enctype="multipart/form-data">
    <label for="document">Document</label>
    <input id="document" name="document" type="file" required>
    <button type="submit">Upload</button>
</form>
```

**Note:** This example uses Jakarta-compatible JSP/JSTL; older Java EE/JSP environments use a different taglib URI. `<c:url>` builds context-aware URLs and encodes parameters, while `<c:out>` escapes output into HTML attributes. However, **proper encoding does not solve token exposure because the token still sits in the URL**.

If the server receives `POST /files/upload?_csrf=...` and the request handler reads the token from parameters, `CsrfFilter` can validate before a parser needs to read the multipart body for `_csrf`. This holds only when **no early middleware/multipart filter** has already read the body. Never treat this action URL as a GET link to mutate state; the request must remain a POST.

An equivalent representation to **spot the risk** (never use in production):

```html
<!-- URL tokens can leak into application logs or tracing. -->
<form method="post"
      action="/files/upload?_csrf=RENDERED_TOKEN"
      enctype="multipart/form-data">
    <input type="file" name="document">
    <button type="submit">Upload</button>
</form>
```

Never use `RENDERED_TOKEN` as a fixed token or treat it as a real value.

### 6.2. What Happens If a Query Token Leaks?

Suppose every POST request from the user's page has the URI:

```text
/files/upload?_csrf=masked-value...
```

A reverse proxy can record this exact URI. `masked-value` should not be dismissed as harmless: it is a request token representation that Spring Security can validate within the matching context. It may remain usable until the expected token in the repository/session changes; XOR masking mitigates BREACH on compressed responses, **not making a leaked token safe to expose publicly**.

In multi-user logging systems, someone with log access may accidentally or intentionally view another user's request token. In practice, additional factors like session lifetime and log access controls apply; still, the architecture should not widen the token exposure surface when alternatives exist.

## 7. Alternative A: Hidden Token in the POST Body

This is the natural approach for standard forms on Spring MVC + Thymeleaf:

```html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Upload Document</title>
</head>
<body>
    <form method="post"
          th:action="@{/files/upload}"
          enctype="multipart/form-data">
        <label for="document">Document</label>
        <input id="document" name="document" type="file" required>
        <button type="submit">Upload</button>
    </form>
</body>
</html>
```

When Spring MVC and Spring Security integrate properly, `th:action` on a POST form uses `CsrfRequestDataValueProcessor` to insert the hidden input into the rendered HTML:

```html
<form method="post"
      action="/files/upload"
      enctype="multipart/form-data">
    <input id="document" name="document" type="file">
    <button type="submit">Upload</button>
    <input type="hidden" name="_csrf" value="token-from-request">
</form>
```

**Strength:** Clean URL—the token stays out of the request line. **Challenge with multipart:** If the token is only in the multipart body, the server may have to parse the body before `CsrfFilter`. On Servlet, the solution commonly discussed in Spring Security is configuring `MultipartFilter` to run before `springSecurityFilterChain`:

```java
import jakarta.servlet.ServletContext;
import org.springframework.security.web.context.AbstractSecurityWebApplicationInitializer;
import org.springframework.web.multipart.support.MultipartFilter;

// Example for apps using the traditional Security initializer.
public class SecurityInitializer
        extends AbstractSecurityWebApplicationInitializer {

    @Override
    protected void beforeSpringSecurityFilterChain(
            ServletContext servletContext) {
        insertFilters(servletContext, new MultipartFilter());
    }
}
```

This example targets initializer-based apps. **Do not blindly add this initializer to Spring Boot**, which already manages filter registration; in Boot, configure `FilterRegistrationBean` ordering appropriately and verify at runtime.

The trade-off shifts from **URL token leakage** to **pre-security resource consumption**: the multipart parser may write temporary files even when the token is wrong or the request is unauthenticated. Enforce limits on size, part count, concurrency, transfer duration, and temp storage, and verify cleanup along error paths.

### 7.1. Resource Limits Are Mandatory

Spring Boot Servlet example:

```properties
spring.servlet.multipart.enabled=true
spring.servlet.multipart.max-file-size=5MB
spring.servlet.multipart.max-request-size=6MB
```

The 5 MB / 6 MB values are illustrative. Real applications also need limits at reverse proxies, disk quotas, file count/concurrency limits, and monitoring. `MultipartFile` only represents the uploaded part; durable storage requires a service enforcing ownership, MIME/magic-byte checks, safe filenames, and private storage.

A failed CSRF request returning 403 **does not prove** the multipart parser didn't write a temporary file if configured to run before security.

## 8. Alternative B: Sending CSRF via an HTTP Header

When JavaScript is available on the page, headers are usually superior: `CsrfFilter` can read the token without query parameters and without decoding the multipart body **just to find the token**.

### 8.1. Exposing the Token in HTML

Add meta tags to the Thymeleaf page:

```html
<meta name="_csrf" th:content="${_csrf.token}">
<meta name="_csrf_header" th:content="${_csrf.headerName}">

<form id="fileForm" method="post"
      th:action="@{/files/upload}"
      enctype="multipart/form-data">
    <input type="file" name="document" required>
    <button type="submit">Upload</button>
</form>
<p id="uploadStatus" role="status"></p>
```

The token and header name are rendered by Spring Security from the current request. Never hardcode `X-CSRF-TOKEN` if the handler/repository can be customized. Never pull the raw token straight from the session repository and send it in a header when using the default XOR request handler.

### 8.2. fetch + FormData

```javascript
const form = document.getElementById("fileForm");
const statusNode = document.getElementById("uploadStatus");

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const token = document.querySelector(
        'meta[name="_csrf"]').content;
    const headerName = document.querySelector(
        'meta[name="_csrf_header"]').content;

    const body = new FormData(form);

    try {
        const response = await fetch(form.action, {
            method: "POST",
            credentials: "same-origin",
            headers: { [headerName]: token },
            body
        });

        if (response.redirected || response.status === 401) {
            statusNode.textContent =
                "Please log in again and open a fresh upload page.";
            return;
        }
        if (response.status === 403) {
            statusNode.textContent =
                "Request could not be accepted. Check your session and permissions.";
            return;
        }
        if (!response.ok) {
            statusNode.textContent =
                "Upload failed: HTTP " + response.status;
            return;
        }

        statusNode.textContent = "Server received the request.";
    } catch {
        statusNode.textContent =
            "Connection lost; verify the outcome before resubmitting.";
    }
});
```

**Never manually assign `Content-Type: multipart/form-data` when using `FormData`.** The browser must attach the `boundary` matching the body. Setting `Content-Type` without a boundary can cause the parser to return 400/415 or fail decoding multipart.

`FormData(form)` may still include the hidden `_csrf` field auto-inserted by Thymeleaf; that does not mean the request URL has to contain the token. The filter can validate the header token before parsing the body, **as long as no `MultipartFilter` or other middleware runs ahead of security**.

### 8.3. When There Is No Server-Rendered Template

An SPA can GET the token from a controlled same-origin endpoint:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CsrfEndpoint {
    public record CsrfResponse(String headerName, String token) {}

    @GetMapping("/api/csrf")
    ResponseEntity<CsrfResponse> current(HttpServletRequest request) {
        CsrfToken csrf = (CsrfToken) request.getAttribute(
                CsrfToken.class.getName());
        if (csrf == null) {
            throw new IllegalStateException(
                    "CSRF token is not yet present in request");
        }

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(new CsrfResponse(
                        csrf.getHeaderName(), csrf.getToken()));
    }
}
```

If using the example security chain from Section 6 and adding this endpoint, configure matching authorization for `/api/csrf`. The endpoint reads the token for the **current request**; it does not bypass the security filter chain and does not turn an unauthenticated caller into a logged-in user. After logout/login or session timeout, obtain a token in the new context.

If `fetch` gets redirected to login, the frontend may receive HTML with status 200 after the redirect. Check `response.redirected` and `Content-Type` rather than treating every 200 as valid JSON.

## 9. Choosing an Approach by Constraints and Risks

Use this table when designing or reviewing systems:

| Constraint | Preferred Choice | Reason |
| --- | --- | --- |
| Standard POST form without files | Hidden token in body | No multipart parsing needed; keeps token out of URLs. |
| Upload with JavaScript | CSRF header from request or GET token endpoint | Security can read before multipart parse; clean URLs. |
| Plain HTML upload without JS, small file limits, controlled environment | Hidden token + `MultipartFilter` before security | Avoids URL leaks; must accept/bound temp files before CSRF. |
| Plain HTML upload, strict requirement not to parse multipart before security | Reconsider architecture; query token only as a controlled exception | No option satisfies every constraint while eliminating all trade-offs. |
| Infrastructure logs all URLs without redaction capability | **Never put tokens in query strings** | Risk of token leakage through logs/tracing is too high. |
| High-value transactions (payments, role changes, deletions) | Body/header + authorization + idempotency | URL tokens widen exposure; CSRF does not guarantee single execution. |
| Cross-origin clients | Explicit CORS/credentials design, prefer API headers if appropriate | CORS preflight is distinct from CSRF; never disable CSRF to bypass preflight errors. |

**Consider a URL exception only when** you have verified neither headers nor bodies can work acceptably, mapped all URL logging/query points, enforced policies, bounded lifetimes, and defined a replacement plan. Without those conditions, never "trade security for convenience" by appending `?_csrf=...` to every action.

## 10. If a URL Token Must Be Kept Temporarily: Mitigations and Sunset Plan

For legacy systems that cannot switch immediately, implement mitigations—but **do not equate them with removing the token from the URL**.

### 10.1. Map Everywhere the URL Is Observed

Audit the following layers using **dummy or canary values**, never real production tokens in reports:

1. Do ingress/load balancers log request targets or query strings?
2. Do reverse proxies/WAFs/CDNs capture full request URIs on 403/413/5xx events?
3. Does tracing/APM collect `http.url`, `url.full`, or request attributes containing queries?
4. Does analytics capture the current URL or form action URLs?
5. Do error reporting, support tooling, or alert payloads attach full URLs?
6. Do redirects, template links, and 3xx responses accidentally preserve query tokens?
7. Can browsers or extensions store/screenshot/copy tokenized URLs?

Whenever a point records tokens, change collection or scrub queries **before persistence**. Do not merely mask tokens in dashboard UIs while raw values remain in storage.

### 10.2. Redaction Principle Example

Suppose the system receives:

```text
POST /files/upload?folder=reports&_csrf=MASKED_VALUE&mode=replace
```

For logs, record only a URI with **sensitive queries removed or redacted**, for example:

```text
POST /files/upload?folder=reports&_csrf=[REDACTED]&mode=replace
```

Or log only the stable path `/files/upload` with a request ID. When using allowlists, keep only genuinely required parameter names; **never rely solely on a denylist** if other token names like `csrfToken`, `XSRF-TOKEN`, or custom keys exist.

Apply redaction at **every layer** that receives the URI. Changing application logs alone does nothing if an upstream proxy already records full URLs. If tokens were exposed, follow organizational incident/retention procedures and consider invalidating affected sessions/tokens when risk assessment warrants it.

### 10.3. Measures That Are Insufficient Alone

| Measure | What Does It Help? | What Does It Fail to Solve? |
| --- | --- | --- |
| `Referrer-Policy: no-referrer` | Reduces `Referer` leakage from pages | Does not strip queries from access logs or request URIs. |
| `Cache-Control: no-store` | Reduces caching of responses | Does not remove request URIs from APM/CDN traces. |
| HTTPS/HSTS | Protects wire traffic and blocks downgrades | Legitimate proxies/servers still see the URL. |
| Shorter token lifetimes | Shrinks exposure window if leaked | Does not stop leakage; increases errors on long-open forms. |
| Hiding parameters from address bar after redirect | Reduces some user URL copy-paste cases | POST action URL may already have been logged before redirect. |
| Adding CSP | Reduces some XSS exploitation paths | Does not make query tokens secret in logs. |

When migrating URL tokens to headers/bodies, also check whether logs accidentally record **full headers or bodies**. Combine redaction with data-minimization principles.

## 11. Reactive/WebFlux: Equivalent Choice, Different Mechanism

Spring Security Reactive uses `CsrfWebFilter`, defaults to `WebSessionServerCsrfTokenRepository`, and exposes tokens as `Mono<CsrfToken>` on `ServerWebExchange`. Never bring Servlet's `MultipartFilter` into WebFlux.

As in Servlet, tokens inside a multipart body may require reading the body to extract parameters. In WebFlux, `ServerCsrfTokenRequestAttributeHandler` provides `setTokenFromMultipartDataEnabled(boolean)`, which **defaults to false**. If using `XorServerCsrfTokenRequestAttributeHandler` and needing plain body-only HTML forms to work, enable it accordingly and evaluate resource consumption.

### 11.1. WebFlux Prefers Headers When JavaScript Is Available

Example Reactive security chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchange -> exchange
                        .pathMatchers("/files/**", "/api/csrf")
                        .authenticated()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

A GET endpoint can deliver the token to the frontend without placing it in query strings:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveCsrfEndpoint {
    public record CsrfResponse(String headerName, String token) {}

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<CsrfResponse>> current(ServerWebExchange exchange) {
        Mono<CsrfToken> publisher =
                exchange.getAttribute(CsrfToken.class.getName());

        if (publisher == null) {
            return Mono.error(new IllegalStateException(
                    "No CSRF publisher in exchange"));
        }

        return publisher.map(token -> ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(new CsrfResponse(
                        token.getHeaderName(), token.getToken())));
    }
}
```

This configuration belongs to **a separate WebFlux application**. Never cast `Mono<CsrfToken>` to `CsrfToken` or call `block()` on the event loop. Once the frontend receives the token, POST uploads send it in a header just like the `FormData` example in Section 8. Watch session cookies, authentication, and CORS if the client is cross-origin.

### 11.2. If Reading the Token from the Multipart Body Is Mandatory

Illustrative Reactive handler configuration:

```java
import org.springframework.security.web.server.csrf.XorServerCsrfTokenRequestAttributeHandler;

// Inside ServerHttpSecurity configuration for WebFlux:
XorServerCsrfTokenRequestAttributeHandler handler =
        new XorServerCsrfTokenRequestAttributeHandler();

handler.setTokenFromMultipartDataEnabled(true);

// Wire in builder:
// http.csrf(csrf -> csrf.csrfTokenRequestHandler(handler));
```

Enabling token reading from multipart bodies can force WebFlux to parse multipart data before verifying CSRF, creating memory/disk trade-offs similar to Servlet. If JavaScript uploads send headers, do not enable this just to look for body tokens. In WebFlux, codec limits and multipart readers are configured differently from Servlet's `spring.servlet.multipart.*`.

### 11.3. Do Query Tokens in WebFlux Eliminate URL Risks?

No. If the system allows handlers to read tokens from URL request parameters, all log, tracing, `Referer`, and analytics risks **remain intact**. Do not assume switching from Servlet to WebFlux makes query tokens safer. Verify query-token reading behavior in your **actual request handler version** before picking any workaround; never assume parameter parsing matches Servlet identically.

## 12. Testing: Verify Both Functionality and Absence of Token Leakage

### 12.1. MockMvc — CSRF in Parameters and Headers

With Spring Security Test, `csrf()` adds a valid token to request parameters by default; `csrf().asHeader()` places the token in an HTTP header. Both verify the filter accepts tokens from those locations, **yet `csrf()` does not prove a real token was embedded into an action URL**.

Example for the `/files/upload` controller from Section 6:

```java
import static org.hamcrest.Matchers.is;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfTokenPlacementTests {

    @Autowired
    MockMvc mvc;

    private MockMultipartFile document() {
        return new MockMultipartFile(
                "document", "report.txt", "text/plain",
                "demo".getBytes(StandardCharsets.UTF_8));
    }

    @Test
    void missingCsrfIsForbidden() throws Exception {
        mvc.perform(multipart("/files/upload")
                        .file(document())
                        .with(user("learner")))
                .andExpect(status().isForbidden());
    }

    @Test
    void invalidCsrfParameterIsForbidden() throws Exception {
        mvc.perform(multipart("/files/upload")
                        .file(document())
                        .with(user("learner"))
                        .with(csrf().useInvalidToken()))
                .andExpect(status().isForbidden());
    }

    @Test
    void parameterTokenIsAcceptedByFilter() throws Exception {
        mvc.perform(multipart("/files/upload")
                        .file(document())
                        .with(user("learner"))
                        .with(csrf()))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.bytesReceived", is(4)));
    }

    @Test
    void headerTokenIsAcceptedByFilter() throws Exception {
        mvc.perform(multipart("/files/upload")
                        .file(document())
                        .with(user("learner"))
                        .with(csrf().asHeader()))
                .andExpect(status().isCreated());
    }

    @Test
    void invalidHeaderIsForbidden() throws Exception {
        mvc.perform(multipart("/files/upload")
                        .file(document())
                        .with(user("learner"))
                        .with(csrf().asHeader().useInvalidToken()))
                .andExpect(status().isForbidden());
    }
}
```

`MockMultipartFile` in MockMvc pre-populates multipart data. Therefore, these tests **do not prove** `MultipartFilter` ran in the right order or that real temp files were created and cleaned up. Beyond MockMvc, run embedded servlet container tests if multipart parsing trade-offs are central.

### 12.2. Specifically Testing Tokens in URL Query Strings

If you must verify that a legacy system accepts tokens in the **query string** rather than the body, run an integration test with real HTTP requests:

1. GET the authenticated form in the same session.
2. Extract the test form's CSRF token or token endpoint response **for the current request**; never write token values into test output.
3. Construct a multipart POST with `_csrf` only in the **query string** and **no token in body or headers**.
4. Keep the same cookie/session as the GET and confirm 201/2xx from the controller if the handler allows query tokens.
5. Replace with an invalid query token and expect 403 per default config.
6. Inspect **test-environment** access logs/traces to see whether URLs with sensitive markers were recorded; configure redaction if detected.
7. Compare against sending the token via a header with a clean URL, then document the chosen approach.

Never copy real CSRF tokens into shell commands, test reports, or public screenshots. Have the test client keep tokens in memory and log **only** status codes and redacted URLs.

### 12.3. Operational Security Testing

| Test Case | What to Observe | Pass Criteria |
| --- | --- | --- |
| POST missing CSRF | Status and controller side effects | 403 by default; upload logic does not execute. |
| POST invalid token in query | CSRF validation | 403 by default; no durable file write. |
| POST valid token in query | Request URI/logs, status | Works functionally in test; log exposure risk documented to decide usage. |
| POST valid token in header | Request header, body, status | Succeeds; URL contains no token. |
| Body-only multipart POST | Filter order and temp disk | Succeeds with proper parser; temp files and cleanup verified. |
| Session logged out / timed out | Old token and cookie | Old request rejected or redirected to login per config. |
| Insufficient permissions | Authentication/authorization | Valid CSRF token alone does not grant access. |
| Logs/APM capturing URI | Query redaction | No real tokens appear in logs, traces, alerts, or analytics under control. |
| Oversized file or too many parts | Proxy/container size limits | Blocked per policy; does not exhaust disk/inodes. |
| Retry after network error | File/upload ID status | Does not create unintended duplicate uploads. |

### 12.4. Limits of Unit Tests

A `.with(csrf())` test can pass even when the actual HTML **lacks a hidden input**. An HTTP test returning 201 can pass even when a proxy **logged the token**. Therefore, separate verification layers are needed:

- **View tests:** Rendered HTML places the token in the intended location and never puts it in URLs if policy forbids it.
- **Filter tests:** Missing/wrong-token POSTs are rejected; valid header/body tokens are accepted.
- **Container tests:** Multipart parsing order and temporary resources are observed directly.
- **Operations tests:** Logs, APM, tracing, proxies, and caches do not retain token values outside policy.
- **Business tests:** Ownership, file validation, and idempotency work independently of CSRF.

## 13. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Multipart form has hidden `_csrf`, yet POST returns 403 | Filter could not read parameter from multipart body | Use headers with JS or configure multipart parser before security with resource limits. |
| Adding `?_csrf=...` to action stops the 403 | Query token lets filter read before body, yet raises URL leak risk | Do not treat as a final fix; audit logs and prefer migrating to headers/body. |
| GET of tokenized page recorded in analytics | Token placed into document or link URLs | Remove tokens from URLs; audit redirects and observability tools. |
| Query token still returns 403 | Wrong-session token, handler/repository mismatch, broken URL encoding | Check current request's token, cookie, handler, URL encoding, and security chain. |
| Rendered token value differs on each GET | XOR masking/BREACH protection | Do not assume token repository rotated. |
| Token redacted in app logs, still appears in proxy | Redaction applied at only one tier | Scrub URIs at ingress/CDN/WAF and APM before persistence. |
| Header upload still creates temp files before 403 | Middleware/`MultipartFilter` ran before security | Check filter ordering or proxy/container buffering. |
| CORS preflight fails when using header | Custom header needs matching origin/headers/credentials | Adjust CORS allowlist; do not disable CSRF. |
| Old form POSTs return 403 after logout | Token/session was cleared or changed | Log back in and GET a fresh form/token. |
| 403 despite valid token | Authorization/ownership denial | Check permissions and error type; CSRF does not grant access. |
| Query token appears in redirect URL | App preserved query across navigation | Never propagate sensitive queries; redirect to clean URLs. |
| Logs contain both session ID and CSRF token | Logging cookies/queries or full request dumps | Urgently audit log access, redaction, and follow incident procedures. |

## 14. Scenario Exercise

**Context:** An internal app accepts PDFs via `POST /files/upload`. The current frontend is a plain HTML JSP form. The dev team hit a 403 CSRF error on upload and proposed changing it immediately to `/files/upload?_csrf=...`. The stack includes a reverse proxy, APM, and analytics on some pages.

Carry out:

1. Explain why a multipart POST with a hidden token can return 403 when the security filter runs before the multipart parser.
2. Create a comparison table of the three options: `MultipartFilter` before security, CSRF token in query, and JavaScript sending a header. Clearly list **benefits** and **trade-offs** for each.
3. Use a JSP page to generate a URL query token **in a test environment** without recording secrets in logs/reports. Document every system where the query appeared.
4. Design a replacement using Thymeleaf/JSP reading the token from the request and `fetch + FormData` sending it in a header. Show that no token needs to be written to the query string.
5. If supporting JavaScript-disabled browsers is mandatory, choose pre-security multipart parsing with file size, request size, concurrency, and temp quota limits; explain the DoS risk.
6. Write MockMvc tests for missing/invalid tokens, valid parameter tokens, and valid header tokens. Explain why those tests do not inspect proxy logs or true filter order.
7. Check `Referrer-Policy`, `Cache-Control`, APM redaction, proxy logs, and redirects. Evaluate which measures merely mitigate vs. **eliminate the leakage source**.
8. For WebFlux, identify differences in `CsrfWebFilter`, `Mono<CsrfToken>`, and `setTokenFromMultipartDataEnabled`.
9. Write an Architecture Decision Record: which approach goes to production, rollout and rollback plan, residual risks, and post-deployment verification criteria.

**Completion criteria:** The learner understands that URL tokens can resolve multipart parsing order yet are not a preferred token channel; can design safer alternatives for Servlet and Reactive; and verifies both functionality and operational token-leakage surfaces.

## References

- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): multipart handling, CSRF token strategies, deferred tokens, and BREACH.
- [Spring Security Reference — Servlet CSRF Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): `csrf()`, `csrf().asHeader()`, and invalid tokens.
- [Spring Security Reference — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and repositories/handlers.
- [Spring Security API — ServerCsrfTokenRequestAttributeHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRequestAttributeHandler.html): option for reading multipart bodies in WebFlux.
- [Spring Framework — MultipartFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/multipart/support/MultipartFilter.html): servlet filter responsibilities and placement.
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Referrer-Policy): semantics and limits of `Referer` policies.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF protection and keeping tokens out of URLs/logs.
- [OWASP — Information Exposure Through Query Strings in URL](https://owasp.org/www-community/vulnerabilities/Information_exposure_through_query_strings_in_url): leakage channels for sensitive data in query strings.
