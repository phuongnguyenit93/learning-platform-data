# Credentials, Cookies, and Constraints When Allowing Origins

## 1. The problem: CORS allowing reading responses with an active login session

In a Spring Security system, a frontend at `https://app.example.com` may need to call an API at `https://api.example.com` to display logged-in user information. These two addresses are **cross-origin** because their hostnames differ. If the API uses a session cookie, the frontend may need to send the cookie on cross-origin requests and read personal data from the response.

This problem is not solved by a single header. There are at least **three independent decisions**:

1. **Does JavaScript ask the browser to send credentials?** Fetch uses the `credentials` option.
2. **Is the browser actually allowed to send the cookie to the API?** The cookie must satisfy Domain/Path, `Secure`, `SameSite`, and the browser's cookie policy.
3. **Does the browser allow JavaScript to read the returned response?** CORS must permit the origin and satisfy credentials mode requirements, typically via `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials`.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, this combination must work alongside authentication, authorization, CSRF protection, security headers, CSP, HSTS, HTTP firewall, and session management across both **Servlet** and **Reactive**. CORS only governs exposing cross-origin responses to JavaScript; it does not authenticate users or replace those defense layers.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish `credentials: "omit"`, `"same-origin"`, and `"include"`, especially when the frontend and API live on two different subdomains.
- Explain when `Access-Control-Allow-Credentials: true` must be used and why it must not be paired with `Access-Control-Allow-Origin: *` for requests using credentials mode `include`.
- Distinguish **cross-origin** from **cross-site**, and understand `SameSite`, `Secure`, `HttpOnly`, Domain/Path, and third-party cookie policies.
- Configure CORS with a trusted origin allowlist for Spring Security Servlet and Reactive, verifying both preflight and actual responses.
- Diagnose cases where cookies are not sent, the browser blocks responses, or requests fail due to CSRF/authentication yet are mistaken for CORS errors.

## 2. What do credentials include?

In the Fetch context, *credentials* can involve cookies, HTTP authentication credentials, and client-side TLS certificates. Typical web systems care most about **session cookies**. Additionally, JavaScript can explicitly set an `Authorization: Bearer ...` header, but setting this header must be distinguished from Fetch's `credentials` option.

Example:

~~~javascript
// API uses a session cookie managed by the browser.
const response = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

As opposed to:

~~~javascript
// API uses a bearer token explicitly placed in the header by the application.
const response = await fetch("https://api.example.com/api/me", {
  credentials: "omit",
  headers: {
    Authorization: "Bearer <access-token>"
  }
});
~~~

In the bearer token example, `Authorization` is a programmatically set header and typically causes the cross-origin request to require a **preflight**. It does not mean the browser automatically looks up a session cookie to send. You must protect the token according to the application's authentication model; CORS configuration does not determine whether that token is valid.

### 2.1. The three values of Fetch credentials

| Value | Main behavior | When calling `https://api.example.com` from `https://app.example.com` |
| --- | --- | --- |
| `omit` | Never automatically sends Fetch-managed credentials; does not accept `Set-Cookie` via Fetch's credentials mechanism | Does not send session cookies even if the browser has them stored |
| `same-origin` | Sends/receives credentials by default for **same-origin** requests | **Does not** send cookies on this request because the API is cross-origin |
| `include` | Lets the browser send/receive credentials even for cross-origin requests, subject to cookie and browser policies | Can send matching cookies to the API |

The default value of `fetch()` is **`"same-origin"`**. If `credentials` is omitted, requests from `app.example.com` to `api.example.com` do not automatically send the API's session cookie, even though both addresses may be same-site.

~~~javascript
// Defaults to credentials: "same-origin".
await fetch("https://api.example.com/api/me");

// Explicitly requests using credentials in a cross-origin request.
await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

**Key point:** `credentials: "include"` is a request for a **credentials mode**, not a command forcing the browser to attach cookies. Cookies can still be withheld due to cookie attributes, domain, anti-tracking rules, or privacy settings. At the same time, CORS with credentials mode `include` imposes strict conditions even when no cookie is actually sent.

## 3. Two CORS headers that must be understood together

When JavaScript from `https://app.example.com` performs a `fetch` with `credentials: "include"`, an API wanting the browser to allow reading the response must return:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Specifically:

- `Access-Control-Allow-Origin` specifies the **explicit origin allowed to read the response**, and must match the request's `Origin`.
- `Access-Control-Allow-Credentials: true` indicates the server consents to exposing the response for a request in a credentials mode requiring this condition. The valid value is `true`, case-sensitive per CORS syntax; do not use `True` or `1`.
- `Vary: Origin` helps HTTP caches distinguish responses by origin when the server chooses `Access-Control-Allow-Origin` based on the received `Origin`.

### 3.1. Why is a wildcard origin rejected?

The following response is **invalid** for JavaScript to read under `credentials: "include"`:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

The `*` wildcard cannot grant CORS read permission in credentials mode `include`. The browser refuses to expose the response to JavaScript, even when the server processed the request and returned HTTP 200.

Similarly, returning a specific origin without `Access-Control-Allow-Credentials: true` is also insufficient:

~~~http
Access-Control-Allow-Origin: https://app.example.com
# Missing Access-Control-Allow-Credentials: true
~~~

| `Access-Control-Allow-Origin` | `Access-Control-Allow-Credentials` | Can Fetch `credentials: "include"` read the response? |
| --- | --- | --- |
| `https://app.example.com` | `true` | Yes, if other CORS conditions pass |
| `https://app.example.com` | Missing | No |
| `https://evil.example.com` | `true` | No, because the origin does not match |
| `*` | `true` | No, wildcard is forbidden in this mode |
| Missing | `true` | No |
| `https://app.example.com` | `false` or invalid syntax | No |

The final column speaks only to **response reading permission**. Whether the API returns 401/403, cookies are withheld, or CSRF fails are separate issues requiring separate investigation.

### 3.2. Allow-Credentials does not create cookies

`Access-Control-Allow-Credentials: true` is a **server response header**, not an instruction telling the browser to automatically send a session ID. The browser decides whether to send cookies based on the Fetch credentials mode and cookie rules. Nor can JavaScript read an `HttpOnly` session cookie to attach it manually to a request.

In an application using manual bearer tokens, do not turn on `allowCredentials(true)` by default merely because requests carry `Authorization`. Whether `Access-Control-Allow-Credentials` is needed depends on **Fetch's credentials mode and CORS requirements**, whereas `Authorization` is a header that must be permitted in preflight when required. The server must always validate the token.

## 4. Two different concepts: cross-origin vs. cross-site

This is a common reason why CORS configuration looks right yet cookies still fail to work.

- **Origin** is defined by *scheme + host + port*.
- **Site** in modern cookie policies is typically based on *scheme + registrable domain* (for example `example.com` in these illustrative domains); port does not participate in determining site.

| Frontend page | Target API | Cross-origin? | Usually cross-site? |
| --- | --- | --- | --- |
| `https://app.example.com` | `https://app.example.com/api` | No | No |
| `https://app.example.com` | `https://api.example.com` | Yes | No, usually same-site |
| `https://app.example.com:443` | `https://app.example.com:8443` | Yes | No, different port |
| `https://app.example.com` | `http://api.example.com` | Yes | Yes, due to different scheme under schemeful same-site |
| `https://app.example.com` | `https://login.partner.test` | Yes | Yes, different site |

The table describes common HTTPS and HTTP contexts. The *Public Suffix List* and registrable domain resolution are essential when evaluating real sites; you cannot simply split a hostname string at the last dot. In particular, `localhost` and IP addresses must be evaluated according to browser rules rather than assumed to behave like production subdomains.

### 4.1. Why can `SameSite=Lax` work between two subdomains?

Suppose:

- Frontend: `https://app.example.com`.
- API: `https://api.example.com`.
- Session cookie is set by the API for host `api.example.com` with `SameSite=Lax`.

The two hosts are **cross-origin** yet usually **same-site**. If the frontend uses `credentials: "include"` and the cookie satisfies the remaining constraints, a `SameSite=Lax` cookie can be sent on requests to the API. You are not forced to switch to `SameSite=None` solely because the API is on another subdomain.

CORS must still permit the specific frontend origin and support credentials mode if JavaScript needs to read the response. Cookie `SameSite` and CORS answer **two different questions**.

### 4.2. When is `SameSite=None; Secure` needed?

If a page at `https://portal.example.com` makes a request to `https://api.partner.test` and authenticates with a cookie belonging to `api.partner.test`, that is a **cross-site request**.

For a cookie to have a chance of being sent in a cross-site context, it generally needs:

~~~http
Set-Cookie: SESSION=opaque-value; Path=/; HttpOnly; Secure; SameSite=None
~~~

Even this **does not guarantee** the browser will send the cookie: many browsers restrict third-party cookies using tracking prevention, cookie partitioning, or user settings. `SameSite=None; Secure` is a necessary condition in many scenarios, not a way to bypass all privacy restrictions.

For small and medium applications, hosting the frontend and backend under properly governed sites or using a backend-for-frontend can be simpler than relying entirely on third-party cookies. Architectural changes must still account for CSRF, login sessions, and data permissions.

## 5. Which host receives a cookie?

An HTTP cookie is not shared across every website bearing the same company name. The browser evaluates cookies for a **request destination** based on at least these attributes:

| Attribute | Effect |
| --- | --- |
| `Domain` | Limits the host or group of subdomains allowed to receive the cookie |
| `Path` | Limits the request path to which the cookie is sent |
| `Secure` | Sends the cookie only over secure connections per browser policy |
| `HttpOnly` | Prevents JavaScript from accessing the cookie via `document.cookie` |
| `SameSite` | Controls whether the cookie is sent in same-site/cross-site contexts |
| `Expires` or `Max-Age` | Limits lifetime |
| `Partitioned` (where supported) | Requests partitioning the cookie by top-level site, supporting certain embedded/cross-site cases |

### 5.1. Host-only cookies

Response from `https://api.example.com`:

~~~http
Set-Cookie: SESSION=server-generated-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

If `Domain` is **omitted**, the cookie is typically *host-only*, sent only to `api.example.com` when other conditions pass. `https://app.example.com` does not need to read that cookie directly in order to ask the browser to send it to `api.example.com` via Fetch `credentials: "include"`.

This is usually appropriate for session cookies: keep the cookie scoped to the API hostname instead of widening cookie receipt across all subdomains.

### 5.2. Cookies declaring Domain

A response from an eligible subdomain might set:

~~~http
Set-Cookie: SESSION=server-generated-id; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The cookie now has a broader host scope. `Domain` settings must obey browser DNS/public suffix rules; not every server can set cookies for arbitrary domains. Widening `Domain` increases the number of hosts that can receive the cookie, so do not do it merely to fix a CORS error. In systems with multiple subdomains of differing trust levels, host-only cookies usually reduce blast radius if one subdomain is compromised.

### 5.3. HttpOnly and Set-Cookie

`HttpOnly` prevents JavaScript from reading a cookie via `document.cookie`. It **does not stop the browser from sending the cookie** on permitted HTTP requests.

At the same time, `Set-Cookie` is a **forbidden response-header name** for Fetch. Even if the API configures:

~~~http
Access-Control-Expose-Headers: Set-Cookie
~~~

JavaScript still cannot read `Set-Cookie` via `response.headers.get("Set-Cookie")`. The browser can store the cookie if the request and cookie policies satisfy the corresponding conditions; storing the cookie does not require JavaScript to read the header.

### 5.4. Cookies can be rejected even when CORS succeeds

Suppose the API returns:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Set-Cookie: SESSION=...; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Yet the actual request is cross-site, uses `credentials: "omit"`, or has its cookie blocked by browser policy. In that case, the frontend **may** still read the body under CORS, while the login session is neither established nor preserved as expected.

Cookie transmission/storage and CORS checks can lead to separate outcomes. Inspect the **Cookies** tab in DevTools and the reasons cookies were blocked, instead of guessing solely from the `Access-Control-Allow-Credentials` header.

## 6. Full flow: logging in with a cookie and calling the API

Consider a **same-site yet cross-origin** architecture:

- Frontend: `https://app.example.com`.
- API: `https://api.example.com`.
- Browser holds a session cookie scoped to `api.example.com`.
- Frontend needs to call `GET /api/me`.

### 6.1. JavaScript request

~~~javascript
async function loadProfile() {
  const res = await fetch("https://api.example.com/api/me", {
    method: "GET",
    credentials: "include"
  });

  if (!res.ok) {
    throw new Error("Failed to fetch profile: HTTP " + res.status);
  }

  return await res.json();
}
~~~

This ordinary `GET` may **not require a preflight**. `credentials: "include"` by itself does not require the browser to send `OPTIONS`.

### 6.2. Actual request

If the cookie is valid and permitted by the browser:

~~~http
GET /api/me HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: SESSION=opaque-session-id
~~~

The `Cookie` header is attached by the browser; normal JavaScript cannot assign `Cookie` directly in Fetch.

### 6.3. Actual response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store

{"userId":42,"displayName":"Lan"}
~~~

If the session is valid, the API returns data matching the **user's permissions**. Only if CORS also passes does the browser hand the response to JavaScript.

`Cache-Control: private, no-store` in the example shows a measure to reduce caching risk for sensitive data; design caching based on the real data sensitivity, independently of CORS rules.

~~~mermaid
sequenceDiagram
    participant UI as JavaScript at app.example.com
    participant Browser as Browser
    participant API as Spring Security API at api.example.com
    UI->>Browser: fetch(/api/me, credentials include)
    Browser->>Browser: Check Domain/Path/Secure/SameSite/cookie policy
    Browser->>API: GET /api/me + Origin + Cookie (if permitted)
    API->>API: Authenticate session and authorize
    API-->>Browser: 200 or 401/403 + Allow-Origin + Allow-Credentials
    Browser->>Browser: Verify CORS permissions for credentials mode
    alt Valid
        Browser-->>UI: Readable response and JSON
    else Missing or invalid CORS permissions
        Browser-->>UI: CORS error, cannot read response
    end
~~~

**Two independent failure scenarios:**

- Cookie is not sent → API returns `401 Unauthorized`. If the 401 response has valid CORS headers, the frontend **can read status 401** and display a login prompt.
- API returns 200 without `Access-Control-Allow-Credentials: true` → the frontend **cannot read the response**, even though the API authenticated and processed the request successfully.

Never "fix" the second error by allowing all origins, because the response may contain personal data.

## 7. When a request requires preflight, how do credentials behave?

The frontend makes a state-changing request with a session cookie and CSRF token:

~~~javascript
async function changeDisplayName(csrfToken) {
  const res = await fetch("https://api.example.com/api/profile", {
    method: "PUT",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-TOKEN": csrfToken
    },
    body: JSON.stringify({ displayName: "Lan Nguyen" })
  });

  if (!res.ok) {
    throw new Error("Update failed: HTTP " + res.status);
  }
}
~~~

`PUT`, `Content-Type: application/json`, and `X-CSRF-TOKEN` make this request require a preflight. The browser normally **does not send the actual request's session cookie or authentication tokens in the CORS preflight**:

~~~http
OPTIONS /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, x-csrf-token
~~~

A valid preflight response for an actual request using credentials mode `include`:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-TOKEN
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Only if the preflight passes does the browser send the actual request:

~~~http
PUT /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Content-Type: application/json
X-CSRF-TOKEN: <valid-csrf-token>
Cookie: SESSION=opaque-session-id

{"displayName":"Lan Nguyen"}
~~~

The actual response **must also** carry valid CORS permissions:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Spring Security must still authenticate the session, authorize the user, and verify the CSRF token on the **actual PUT**. The preflight is not a profile-update request and should not be blocked for lacking a session cookie.

### 7.1. Preflight omitting cookies does not mean the actual request omits cookies

This is a common misconception: an `OPTIONS` request lacking `Cookie` is **normal**. Configurations that force OPTIONS preflights to be session-authenticated usually cause 401/403 errors and prevent the browser from **sending the actual PUT**.

Let CORS handle the preflight before Spring Security's authentication step. Simply adding a permit rule for `OPTIONS` without CORS response headers is still not enough.

### 7.2. Preflight is not a CSRF defense

A form-style `POST` may not require a preflight. If a session cookie exists and the application lacks CSRF protection, the state-changing request can be processed by the server even when JavaScript on an unfamiliar page **cannot read the response**. Therefore, CSRF protection must still be grounded in the cookie/session model and state-changing risk, not on whether a preflight occurs.

## 8. Spring Security Servlet configuration

With Spring MVC + Spring Security, you can declare an explicit CORS policy and integrate it early via `HttpSecurity.cors`:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();

        // Only frontends permitted to read authenticated responses.
        cors.setAllowedOrigins(List.of(
            "https://app.example.com",
            "https://admin.example.com"
        ));
        cors.setAllowCredentials(true);
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Content-Type",
            "X-CSRF-TOKEN",
            "Authorization"
        ));
        cors.setExposedHeaders(List.of("X-Request-Id"));
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

**How to read the configuration:**

- `allowedOrigins` contains the **trusted frontend** origins, not the API URL. Do not include paths.
- `allowCredentials(true)` enables Spring to return `Access-Control-Allow-Credentials: true` for valid CORS requests; it **does not send cookies** and does not issue sessions.
- `allowedMethods` and `allowedHeaders` are for preflight; `exposedHeaders` lets the frontend read the specified additional response headers.
- `http.cors(Customizer.withDefaults())` integrates CORS handling into the security filter chain so preflights are properly handled before authentication filters fail due to missing cookies.
- `anyRequest().authenticated()` still requires the actual request to authenticate; however, this snippet **does not yet configure a specific login mechanism**. Combine it with session login, authorization, and CSRF per your real application.

### 8.1. Do not use `allowedOrigins("*")` when credentials are enabled

Wrong example:

~~~java
CorsConfiguration cors = new CorsConfiguration();
cors.setAllowedOrigins(List.of("*"));
cors.setAllowCredentials(true); // Invalid with wildcard allowedOrigins.
~~~

Spring checks this combination and can reject the configuration during processing. Do not fix it by unconditionally reflecting `Origin` from the request. The right approach is an explicit origin allowlist.

`allowedOriginPatterns` lets you set patterns and return the matched origin specifically, but supporting `allowCredentials(true)` **does not mean broad patterns are safe**:

~~~java
// Only use if the organization genuinely controls every subdomain that can match.
cors.setAllowedOriginPatterns(List.of(
    "https://*.trusted-frontends.example.com"
));
~~~

A hijacked or user-created subdomain can cause an overly broad pattern to grant authenticated data read access to untrusted JavaScript. Only use patterns after evaluating subdomain ownership.

### 8.2. Where are cookies created?

CORS **does not create session cookies**. In a Servlet application using sessions, cookies are typically created by the servlet container or login mechanism and sent in a `Set-Cookie` response header. You must separately configure `Secure`, `HttpOnly`, `SameSite`, Domain/Path, session timeouts, session fixation protection, and appropriate CSRF protection.

Do not assume enabling `cors.setAllowCredentials(true)` automatically adds `SameSite=None`, creates cookies, or enables HTTPS/HSTS. These are independent settings in the system.

## 9. Spring Security Reactive / WebFlux configuration

With WebFlux, use `ServerHttpSecurity`, `SecurityWebFilterChain`, and `UrlBasedCorsConfigurationSource` from the reactive package:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveSecurityConfiguration {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(
            "https://app.example.com",
            "https://admin.example.com"
        ));
        cors.setAllowCredentials(true);
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "Authorization"
        ));
        cors.setExposedHeaders(List.of("X-Request-Id"));
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);

        return http
            .cors(spec -> spec.configurationSource(source))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .build();
    }
}
~~~

The meanings of `allowedOrigins`, `allowCredentials`, and CORS headers do not differ from Servlet. What requires attention is **processing order in the reactive pipeline**: preflight must have a chance to be handled by CORS before authentication blocks it for lacking a cookie/token. If using a standalone `CorsWebFilter`, coordinate filter ordering and avoid simultaneously declaring multiple conflicting CORS header mechanisms.

Sessions in WebFlux have their own management mechanism, potentially going through `WebSession` and the application's session cookie. Do not copy servlet container configuration verbatim and assume reactive cookie attributes behave identically. `SameSite`, `Secure`, session, and CSRF policies must be configured on the session/cookie management component matching the running stack.

## 10. Allowed origins are a data trust decision

A system should only grant CORS permissions in credentials mode to frontends **trusted to read data on the user's behalf**.

Suppose a user is logged into `api.example.com`. If the API returns:

~~~http
Access-Control-Allow-Origin: https://evil.example.com
Access-Control-Allow-Credentials: true
~~~

and the browser sends valid cookies when JavaScript on `evil.example.com` calls the API, the unfamiliar page can **read private data** returned by the API for that user. This happens because the server granted response read permissions to an untrusted origin.

Dangerous mistakes:

~~~java
// WRONG: reflects any Origin declared by the client.
String origin = request.getHeader("Origin");
response.setHeader("Access-Control-Allow-Origin", origin);
response.setHeader("Access-Control-Allow-Credentials", "true");
~~~

~~~java
// WRONG: broad wildcard for authenticated session information.
cors.setAllowedOriginPatterns(List.of("*"));
cors.setAllowCredentials(true);
~~~

An unrestricted pattern or unchecked reflection defeats the purpose of an allowlist. Instead, list only frontends that are genuinely operated and secured. An `Origin` from a request **does not prove the caller is a legitimate user**; non-browser HTTP clients can set a fake `Origin`.

Nor is it enough to say "all pages in the company are safe." If a subdomain allows user-uploaded HTML/JS, suffers DNS takeover, has XSS, or is operated by a third party, granting CORS with credentials to that entire subdomain can widen the impact.

## 11. CORS, CSRF, and other protection headers

| Mechanism | Problem solved |
| --- | --- |
| Fetch `credentials` | Under which mode is the browser asked to send/receive credentials? |
| Cookie `SameSite` / `Secure` / `HttpOnly` | In which context is the cookie sent, over what connection, and can JS read it directly? |
| CORS `Allow-Origin` / `Allow-Credentials` | May cross-origin JavaScript read the response under this credentials mode? |
| Authentication | Which user/client does the request represent? |
| Authorization | Is the user/client permitted to use the resource, data, or operation? |
| CSRF protection | Are session-based state-changing requests protected against unintended triggers? |
| CSP `connect-src` | Which destinations is JavaScript on the frontend allowed to connect to? |
| HSTS, TLS, and session security | Protects HTTPS transport, session cookies, session lifecycle, and session hijacking risks |

### 11.1. Does CORS prevent CSRF?

**No.** CORS generally restricts JavaScript from reading responses rather than blocking all cross-site requests from reaching the server. A cross-site HTML form can submit a request of a type that needs no preflight; the browser may still attach cookies if cookie policies permit. If the server processes a state-changing operation without CSRF protection, the browser blocking response reads does not prevent the side effect.

With Spring Security using session cookies, keep appropriate CSRF token verification enabled. APIs relying on bearer tokens that the browser does not attach automatically have a different CSRF threat model, yet you still need to assess whether other authentication paths exist; never disable CSRF mechanically.

### 11.2. Avoiding conflicts between CORS and security error handling

An API may return `401` when unauthenticated or `403` when lacking permissions or a CSRF token. If error responses lack valid CORS headers, JavaScript only sees a CORS error and cannot read the actual status. When diagnosing, check **actual error responses** across Servlet filters, Reactive filters, gateways, and exception handlers.

### 11.3. Care with sensitive data and caching

For responses personalized by cookie, design caching to avoid accidentally sharing user data through a CDN/proxy. `Vary: Origin` only separates variants by origin when response headers depend on origin; it **does not by itself solve** per-user data caching. For private data, consider `Cache-Control: private` or `no-store` and configure caches appropriately.

## 12. Layer-by-layer testing instead of just looking for "CORS error"

### 12.1. Expectation matrix

Suppose the API grants CORS credentials solely to `https://app.example.com` and uses session cookies.

| Scenario | Can browser send cookie? | Can JavaScript read response? |
| --- | --- | --- |
| `Origin: https://app.example.com`, `credentials: "include"`, valid cookie, full CORS | Yes | Yes, if response passes CORS |
| `Origin: https://app.example.com`, `credentials: "same-origin"` to cross-origin API | No under this Fetch mode | Readable if non-credentialed CORS is valid |
| `Origin: https://evil.example.com`, `credentials: "include"` | Depends on cookie/third-party policy | No, if allowlist rejects origin |
| `credentials: "include"`, response `Allow-Origin: *` | Depends on cookie policy | No, wildcard is invalid |
| `credentials: "include"`, response missing `Allow-Credentials` | Depends on cookie policy | No |
| `credentials: "include"`, cookie blocked by `SameSite` | No | Can read HTTP 401 if response has valid CORS |
| `credentials: "include"`, preflight gets 401 | Never reaches actual request | No; actual request is not sent |
| Actual response 403 due to CSRF, valid CORS | If request had cookie it may have been sent | Yes, reads 403 for handling |

In the "Can browser send cookie?" column, the answer also depends on whether the cookie actually exists, Domain/Path/`Secure`/`SameSite`, and browser policies. No CORS header can **force** a browser to attach a blocked cookie.

### 12.2. Using DevTools

From the **real frontend** running at the configured origin:

1. Open **Network** and select the `/api/me` request.
2. Check **Request Headers**: is `Origin: https://app.example.com` present? Is `Cookie` present? If the cookie is missing, check the Cookies tab and the reason the cookie was blocked.
3. Check **Response Headers**: are `Access-Control-Allow-Origin` matching the origin and `Access-Control-Allow-Credentials: true` present?
4. For `PUT` or JSON `POST` requests, check **OPTIONS preflight**: did it receive 401/403, disallow the method, or disallow `X-CSRF-TOKEN`?
5. If OPTIONS succeeds, verify the **actual request** appears and check whether 401/403/500 error responses carry CORS headers.
6. If cookies are not sent despite `credentials: "include"`, inspect `SameSite`, `Secure`, Domain/Path, HTTP/HTTPS, and third-party cookie policy.
7. Cross-check **Console** with Network: CORS errors in Console rarely reveal the full authentication or cookie reason at the server layer.

Do not fix with `mode: "no-cors"`: this mode makes the response restricted (*opaque*), granting neither JSON read access nor session access.

### 12.3. Inspecting API headers with curl

Check the actual response:

~~~bash
curl -i "https://api.example.com/api/me" \
  -H "Origin: https://app.example.com"
~~~

You can simulate a request carrying a test cookie:

~~~bash
curl -i "https://api.example.com/api/me" \
  -H "Origin: https://app.example.com" \
  -H "Cookie: SESSION=<test-session-id>"
~~~

And a preflight for an update request:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type, x-csrf-token"
~~~

**Never use real session IDs in commands saved to shell history, logs, or shared tools.** Examples use placeholders/test sessions only. Replace `.example` domains with your real test API.

`curl` does not enforce SOP/CORS and does not apply browser cookie policies like Fetch does. Therefore, curl seeing a successful response **does not prove** JavaScript at any origin can read it or that the browser will send cookies. In older PowerShell, invoke `curl.exe` if `curl` is aliased to `Invoke-WebRequest`.

### 12.4. Servlet preflight testing example with MockMvc

An integration test with Spring Security and the configuration from section 8:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CredentialCorsPreflightTest {

    @Autowired
    MockMvc mvc;

    @Test
    void permitsTrustedOriginWithoutPreflightCookie() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://app.example.com")
                .header("Access-Control-Request-Method", "PUT")
                .header("Access-Control-Request-Headers",
                    "content-type,x-csrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin", "https://app.example.com"))
            .andExpect(header().string(
                "Access-Control-Allow-Credentials", "true"));
    }

    @Test
    void rejectsUntrustedOrigin() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://evil.example.com")
                .header("Access-Control-Request-Method", "PUT"))
            .andExpect(status().isForbidden());
    }
}
~~~

This test suite illustrates checking **cookie-less preflights**. For end-to-end testing with actual requests, add an application with endpoints, login/session mechanisms, and CSRF tokens, perform appropriate integration requests, and observe real browser behavior. In WebFlux, equivalent tests can be written with `WebTestClient`.

This is an intentional learning example and **not a test that has been executed** on a real project.

## 13. Credentials and cookie troubleshooting table

| Symptom | Possible cause | Check or fix |
| --- | --- | --- |
| `fetch` throws CORS error despite HTTP 200 | Missing `Allow-Credentials: true` or wrong `Allow-Origin` | Inspect actual response and Fetch credentials mode |
| Console reports wildcard cannot be used with credentials | `Allow-Origin: *` and `credentials: "include"` | Return only a specific trusted origin |
| `GET /api/me` gets 401 and no cookie is seen | Fetch is using default `same-origin` | Use `credentials: "include"` if intentionally allowing cross-origin cookie calls |
| Using `include` yet cookie is still missing | Cookie Domain/Path/`Secure`/`SameSite` or third-party policy | Inspect Cookies tab, site/origin, HTTPS, and browser policy |
| Cross-origin same-site works, cross-site fails | `SameSite=Lax`/`Strict` or third-party cookie blocked | Determine site; for cross-site check `SameSite=None; Secure` and browser limits |
| `OPTIONS` gets 401 for missing cookie | Security filter/gateway requires authentication on preflight | Handle CORS before authentication; inspect OPTIONS route |
| OPTIONS 200 yet browser does not send PUT | Missing matching `Allow-Methods`, `Allow-Headers`, or `Allow-Credentials` | Compare preflight request and preflight response |
| PUT has cookie yet returns 403 | Missing/wrong CSRF token or insufficient permissions | Inspect server logs, authorization, and CSRF separately |
| POST/PUT gets 401 or 403 yet JS only sees CORS error | Actual error response lacks CORS headers | Add consistent CORS handling for error responses |
| API returns Set-Cookie yet browser does not save it | Fetch credentials mode/cookie policy prevents storage | Inspect cookie rejection reason in DevTools |
| `response.headers.get("Set-Cookie")` is null | `Set-Cookie` is forbidden to read from Fetch | Inspect cookies in DevTools; do not try to expose `Set-Cookie` |
| Intermittent results behind CDN | Cache does not distinguish origin/user | Check `Vary: Origin`, `Cache-Control`, and personalized caching |
| Fails only in gateway deployment | Gateway blocks OPTIONS or modifies/duplicates CORS headers | Compare responses at gateway and application |
| `http://app.example.com` is disallowed | Allowlist only has `https://app.example.com` | Scheme is part of origin; verify real browser origin |

## 14. Applied exercises

**Scenario 1.** Page `https://app.example.com` calls `https://api.example.com/api/me`. The API's cookie has `Secure; HttpOnly; SameSite=Lax`. Fetch omits `credentials`. Both hosts are same-site and the cookie exists; will the browser automatically send the cookie?

**Answer:** Not under Fetch's default for **cross-origin** requests. The default is `credentials: "same-origin"`. If you want the browser to consider cookies on cross-origin requests, `credentials: "include"` is needed; the cookie itself must still pass cookie conditions.

**Scenario 2.** The API returns `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true`. The frontend uses `credentials: "include"`, but the cookie is blocked so the request has no Cookie header. Can the frontend read the response?

**Answer:** No. The wildcard rule is evaluated by **credentials mode `include`**, not by whether the actual request happens to contain a cookie.

**Scenario 3.** Frontend and API are two HTTPS subdomains on the same site. Must a `SameSite=Lax` cookie be changed to `SameSite=None` to call the API with Fetch?

**Answer:** Not necessarily. Being same-site despite being cross-origin, a `SameSite=Lax` cookie can be sent if other conditions pass; Fetch still requires `credentials: "include"` for cross-origin requests.

**Scenario 4.** The API returns `Set-Cookie: SESSION=...; HttpOnly; Secure; SameSite=None`, and CORS is correct. The browser still blocks the cookie on a third-party site. Can adding `Access-Control-Allow-Credentials` again fix this?

**Answer:** No. Cookies can be blocked by third-party-cookie policies/partitioning or cookie/path attributes. CORS does not override browser privacy policies.

**Scenario 5.** A `PUT` OPTIONS preflight is sent without a session cookie; Spring Security returns 401. Should JavaScript attach the cookie to OPTIONS manually?

**Answer:** No. The browser manages preflights and generally does not attach the actual request's credentials to preflights. Configure CORS handling early enough so preflights are evaluated by origin/method/headers. Authentication/authorization/CSRF apply to the actual PUT.

**Scenario 6.** Credentialed CORS works, yet a cross-site form POST still alters server data. Is this a bug in `Access-Control-Allow-Origin`?

**Answer:** Not necessarily. CORS is not a mechanism that blocks all cross-site requests. CSRF protection and session/cookie design are needed so state-changing requests are only processed when valid.

**Scenario 7.** Can `Access-Control-Expose-Headers: Set-Cookie` be set so JavaScript can read the session cookie?

**Answer:** No. `Set-Cookie` is filtered out by the browser from response headers readable by Fetch, even with Expose-Headers. Session cookies should be managed by the browser and server, using `HttpOnly` where appropriate.

**Scenario 8.** The development team adds `https://*.example` to `allowedOriginPatterns` and enables `allowCredentials(true)` because all subdomains belong to the company. Is this configuration already safe enough?

**Answer:** Not yet conclusive. You must verify whether every subdomain matching the pattern is genuinely trusted, including third-party hosting, user-created subdomains, XSS, and dangling DNS records. For sensitive session data, prefer an explicit origin allowlist.

---

**Remember:** To read cross-origin responses using session cookies, you simultaneously need **the right Fetch credentials mode**, **cookies permitted to be sent under browser cookie policy**, and **a CORS response accepting the specific origin and credentials mode**. `Access-Control-Allow-Credentials: true` does not create cookies; `SameSite=None` does not replace CORS; wildcard `Access-Control-Allow-Origin: *` is invalid with `credentials: "include"`. In Spring Security, configure a trusted allowlist for Servlet/Reactive, let preflights pass through the right flow, and keep authentication, authorization, CSRF, and session protections separate.
