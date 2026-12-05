# Content-Type, Simple Requests, and Preflighted Requests

## Lesson Objectives

When a web page calls an API on a different origin, in some cases the browser sends **POST** directly, while in other cases the browser sends an **OPTIONS preflight** first before deciding whether to send the actual POST. The difference typically comes from **HTTP method, request headers**, especially **Content-Type**, and how the request is constructed.

This lesson belongs to the **Browser Foundations** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. This knowledge supports the HTTP and browser defense layers in Spring Security: **CORS, CSRF, security headers, CSP, HSTS, HTTP firewall, and session protection**, across both **Servlet** and **Reactive/WebFlux**.

After this lesson, you can:

1. Distinguish **request** Content-Type from **response** Content-Type, and identify which media types belong to the CORS safelist.
2. Compare **simple requests** against requests requiring **CORS preflight** by method, request headers, and context conditions.
3. Correctly read **Origin**, **Access-Control-Request-Method**, **Access-Control-Request-Headers**, and **Access-Control-Allow-Origin/Methods/Headers/Credentials**.
4. Explain why **preflight does not replace authentication, authorization, and CSRF protection**.
5. Configure, test, and diagnose CORS in Spring Security on both **Servlet** and **Reactive**.

## 1. When Does CORS Come Into Play?

Suppose the frontend runs at **https://app.example.com** and the API runs at **https://api.example.com**:

~~~text
Page: https://app.example.com
API:  https://api.example.com

Same scheme (https), typically same site (https://example.com).
Different host, therefore CROSS-ORIGIN.
~~~

For regular HTTP/HTTPS URLs:

**Origin = (scheme, host, port)**

When JavaScript on one origin wants to read data returned by an API on a different origin via fetch/XHR, the browser uses **Cross-Origin Resource Sharing (CORS)**. Within CORS, separate three questions:

- **Does the browser send the actual request?** Sometimes immediately, sometimes after an OPTIONS preflight.
- **Does the browser send cookies/credentials?** Depends on fetch credentials mode, cookie Domain/Path/Secure/SameSite, and browser policy.
- **Can JavaScript read the response?** The browser checks the CORS headers of the **actual response**, even after a preflight succeeds.

Same-site does not mean same-origin. Two subdomains can be same-site so SameSite cookies are eligible to be sent, yet CORS is still needed if JavaScript wants to read the cross-origin API response.

## 2. Request Content-Type Differs from Response Content-Type

**Content-Type** describes the media type of the HTTP body attached to that message.

Example **request** sending JSON:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"productId":42,"quantity":1}
~~~

Example **response** returning JSON:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{"orderId":101,"status":"CREATED"}
~~~

When CORS documentation says **application/json typically triggers a preflight**, it refers to the **request Content-Type**, not the response Content-Type. A GET can receive JSON without needing a preflight merely because the response is JSON.

### 2.1. The Three CORS-Safelisted Content-Types

In standard CORS requests, the **request Content-Type** media type essences on the CORS safelist are:

- **application/x-www-form-urlencoded**
- **multipart/form-data**
- **text/plain**

For other media types, such as **application/json**, **application/xml**, **application/octet-stream**, or **application/problem+json**, the request Content-Type is not safelisted and typically causes a cross-origin fetch to require a preflight.

| Request Content-Type | Common body | CORS-safelisted Content-Type? |
| --- | --- | --- |
| application/x-www-form-urlencoded | HTML form or URLSearchParams | Yes, if additional limits are met. |
| multipart/form-data | FormData, file upload form | Yes, if additional limits are met. |
| text/plain | Plain text | Yes, if additional limits are met. |
| application/json | JSON body | No. |
| application/xml | XML body | No. |
| application/octet-stream | Generic binary data | No. |

The safelist checks the **parsed MIME type** (media type essence), plus conditions on header value bytes/characters and length. Therefore:

~~~http
Content-Type: text/plain;charset=UTF-8
~~~

still has essence text/plain and generally qualifies for the safelist if other limits hold. Do not assume "having charset always triggers preflight".

### 2.2. FormData and Multipart Boundaries

With FormData, the browser automatically sets the boundary separating parts:

~~~javascript
const form = new FormData();
form.append("displayName", "An");
form.append("avatar", fileInput.files[0]);

await fetch("https://api.example.com/api/avatar", {
  method: "POST",
  body: form
});
~~~

The **fileInput** variable in this example is an existing file input element with a selected file. **Do not manually set Content-Type to multipart/form-data without a boundary**:

~~~javascript
// Avoid: the browser cannot insert the boundary properly when overridden like this.
await fetch("https://api.example.com/api/avatar", {
  method: "POST",
  headers: { "Content-Type": "multipart/form-data" },
  body: form
});
~~~

Without a boundary, the server may fail to parse the multipart body. The browser generates Content-Type automatically when sending FormData normally. Even though multipart may not require a preflight, upload APIs must still enforce authentication, authorization, CSRF checks when using cookies/sessions, file validation, and size limits.

## 3. What Is a "Simple Request" Really?

**Simple request** is a common term in CORS documentation referring to requests that can be sent **without a preflight** when restrictive conditions are satisfied. In the modern Fetch specification, this is based on **CORS-safelisted methods**, **CORS-safelisted request headers**, and other conditions.

Keep these terms distinct:

| Term | Meaning |
| --- | --- |
| **HTTP safe method** | A method that does not request business state changes, such as GET or HEAD. |
| **CORS simple request** | A request satisfying conditions so no prior OPTIONS check is needed. |
| **Same-origin request** | A request to the same scheme, host, and port as the source. |
| **Authenticated request** | The server has verified identity per policy. |
| **CSRF-protected request** | The request satisfies the application's anti-CSRF mechanism. |

**POST can be a simple request, yet it is not an HTTP safe method.** A form POST can alter state; therefore, "simple" does not mean "safe".

### 3.1. Method Conditions

| Method | CORS-safelisted? | Notes |
| --- | --- | --- |
| **GET** | Yes | Usually no preflight if other conditions hold. |
| **HEAD** | Yes | Similar to GET regarding method condition. |
| **POST** | Yes | Can alter business state. |
| **PUT** | No | Usually requires preflight for cross-origin CORS requests. |
| **PATCH** | No | Usually requires preflight. |
| **DELETE** | No | Usually requires preflight. |
| **OPTIONS** | No | Not among the three CORS-safelisted methods, even though OPTIONS itself is used by browsers for preflight. |

OPTIONS and TRACE have *safe* semantics under HTTP, yet that does not make them CORS-safelisted methods for business requests. HTTP safe and CORS-safelisted are two different concepts.

### 3.2. Request Header Conditions

Common CORS-safelisted **request header** names include:

- **Accept**
- **Accept-Language**
- **Content-Language**
- **Content-Type**, only with safelisted media type essences
- **Range**, with an allowed single byte range syntax

These headers must also meet restrictions on **values**, length, or syntax. Not every arbitrary value of Accept, Range, or Content-Type is safelisted.

Conversely, headers like **Authorization**, **X-API-KEY**, **X-Requested-With**, and **X-CSRF-TOKEN** are not on the CORS safelist. Adding them to a cross-origin fetch request typically forces the browser to send OPTIONS.

### 3.3. Conditions Beyond Method and Headers

Certain request API features, such as streaming request bodies or certain upload event listeners, can trigger a preflight even when method and Content-Type look safelisted at first glance. Use **DevTools → Network** to observe actual behavior before drawing firm conclusions.

Not every cross-origin request is fetch/XHR. **HTML forms**, navigations, images, iframes, and scripts follow separate rules. In particular, an HTML form can send a cross-origin request without a CORS preflight, unlike a JSON fetch with custom headers.

## 4. Examples: Form POST Without Preflight, JSON POST With Preflight

Suppose a page at **https://app.example.com** calls **https://api.example.com**.

### 4.1. POST application/x-www-form-urlencoded

~~~javascript
const params = new URLSearchParams();
params.set("message", "Hello");

await fetch("https://api.example.com/api/feedback", {
  method: "POST",
  body: params
});
~~~

When the browser generates the matching Content-Type and no other factor forces a preflight, this request is typically **sent immediately**. JavaScript still reads the response only if the API returns appropriate CORS headers.

Traditional HTML forms can send a similar POST:

~~~html
<form action="https://api.example.com/api/feedback" method="post">
  <input name="message" value="Hello">
  <button type="submit">Submit</button>
</form>
~~~

Do not assume form POSTs skip server-side checks. If an endpoint uses cookies/sessions to alter state, appropriate CSRF protection and permissions are mandatory.

### 4.2. POST text/plain

~~~javascript
await fetch("https://api.example.com/api/notes", {
  method: "POST",
  headers: {
    "Content-Type": "text/plain;charset=UTF-8"
  },
  body: "Illustrative note"
});
~~~

This case typically skips preflight if other conditions hold. If the server intends to process JSON, do not send JSON disguised as text/plain just to avoid OPTIONS: that blurs the media type contract and can create CSRF exposure if the server accepts unexpected body formats.

### 4.3. POST application/json

~~~javascript
await fetch("https://api.example.com/api/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ productId: 42, quantity: 1 })
});
~~~

This is a CORS request that typically **requires a preflight** because the request Content-Type is not safelisted. The browser sends OPTIONS to ask the server about POST and the content-type header, proceeding to send POST only if the preflight passes.

### 4.4. Form POST with X-CSRF-TOKEN

~~~javascript
const params = new URLSearchParams({ productId: "42" });

await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/x-www-form-urlencoded",
    "X-CSRF-TOKEN": csrfToken
  },
  body: params
});
~~~

**csrfToken** must be validly issued by the application. Even though Content-Type application/x-www-form-urlencoded is safelisted, the **X-CSRF-TOKEN** header is not safelisted, so a normal CORS request must preflight.

Merely adding an X-CSRF-TOKEN header **does not guarantee CSRF is validated**. The server must generate, bind, and verify the token via an actual mechanism.

### 4.5. Quick Comparison Matrix

| Request from JavaScript | Usually requires OPTIONS preflight? | Reason |
| --- | --- | --- |
| GET with safelisted headers | No | Method and headers qualify. |
| POST text/plain | No | Request Content-Type is safelisted. |
| POST application/x-www-form-urlencoded | No | Request Content-Type is safelisted. |
| POST FormData multipart/form-data | No | Media type is safelisted, if no other condition triggers. |
| POST application/json | **Yes** | Content-Type is not safelisted. |
| POST application/xml | **Yes** | Content-Type is not safelisted. |
| GET with X-API-KEY | **Yes** | Custom header is not safelisted. |
| GET with Authorization: Bearer | **Yes** | Authorization is not safelisted. |
| POST with X-CSRF-TOKEN | **Yes** | Custom header is not safelisted. |
| PUT, PATCH, or DELETE | **Yes** | Method is not safelisted. |

The conclusions above assume a **standard CORS fetch/XHR request**, with no exception or extra property forcing preflight. **Response Content-Type application/json does not trigger a preflight.**

## 5. How Does the Browser Send OPTIONS Preflight?

Suppose the frontend intends to send a JSON POST with X-CSRF-TOKEN.

~~~mermaid
sequenceDiagram
    participant F as Frontend
    participant B as Browser
    participant A as Spring API
    F->>B: fetch POST JSON + X-CSRF-TOKEN
    B->>A: OPTIONS preflight
    A-->>B: CORS headers allow/deny
    alt Preflight accepted
        B->>A: Actual POST
        A-->>B: POST response
        B-->>F: Response if actual response CORS passes
    else Preflight rejected
        B-->>F: CORS error, POST not sent
    end
~~~

### 5.1. Preflight Request

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Meaning:

- **Origin**: the origin of the page initiating the request, consisting of scheme, host, and port; no path.
- **Access-Control-Request-Method**: the method to be used in the actual request, e.g. POST.
- **Access-Control-Request-Headers**: the **names** of request headers the browser wants permission to send. This header does not contain the CSRF token value or JSON body.

Preflight headers are generated by the browser; JavaScript must not attempt to spoof Origin or Access-Control-Request-*.

**Not every OPTIONS request is a CORS preflight.** An HTTP client may send OPTIONS to query server capabilities. A CORS preflight is typically identified by **Origin** combined with **Access-Control-Request-Method**.

### 5.2. Preflight Response

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PUT, PATCH, DELETE
Access-Control-Allow-Headers: Content-Type, X-CSRF-TOKEN, Authorization
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin
~~~

| Response header | Meaning |
| --- | --- |
| **Access-Control-Allow-Origin** | Specific origin allowed to read the CORS response. |
| **Access-Control-Allow-Methods** | Methods allowed by the CORS policy. |
| **Access-Control-Allow-Headers** | Request headers allowed by the CORS policy. |
| **Access-Control-Allow-Credentials** | Allows reading credentialed CORS responses when configured appropriately. |
| **Access-Control-Max-Age** | Allows the browser to cache the preflight result within applicable limits. |
| **Vary: Origin** | Helps caches distinguish responses by Origin if policy varies by Origin. |

Seeing **204 No Content** alone is not enough. The browser also checks whether the CORS headers permit the intended **origin, method, and headers**.

**Access-Control-Allow-Methods: POST does not grant permission to place an order**; it is only the result of the CORS check. The API must still authenticate the session, validate the CSRF token, and authorize the user on the actual POST request.

### 5.3. Actual POST Request and Actual CORS Response

Once preflight succeeds, the browser may send:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Content-Type: application/json
X-CSRF-TOKEN: valid-token-issued-by-application
Cookie: __Host-session=opaque-value

{"productId":42,"quantity":1}
~~~

The cookie appears here **only if** the actual request uses an appropriate credentials mode and all cookie rules permit it. The response may be:

~~~http
HTTP/1.1 201 Created
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json

{"id":101,"status":"CREATED"}
~~~

**The browser checks the CORS headers of the actual POST response a second time.** A successful preflight does not guarantee the browser will let JavaScript read the response if the POST response is missing Allow-Origin or Allow-Credentials.

We must separate:

1. **CORS preflight succeeds.**
2. **The actual request is sent and processed by the server.**
3. **The actual response is allowed to be read by JavaScript in the browser.**

These three outcomes do not imply one another.

### 5.4. CORS Preflight Cache

**Access-Control-Max-Age** allows the browser to cache preflight results for matching requests; browsers may cap or cache for less time than the server sent. This is a **preflight cache**, distinct from HTTP caching of JSON payloads.

If the first request sends OPTIONS yet subsequent identical requests show no new OPTIONS, do not assume the browser stopped enforcing CORS. The browser may be reusing a cached preflight result. Actual requests still must pass auth/CSRF/authorization, and actual responses remain subject to CORS.

## 6. Cookies, Credentials, and Authorization

### 6.1. Preflight Usually Does Not Carry Session Cookies

In the standard CORS model, **OPTIONS preflight does not carry session cookies** even when the actual POST uses cookies. If the server demands cookie authentication at the OPTIONS step, preflight can receive 401/403, preventing the browser from sending the POST.

To support valid frontend integration, **CORS handling must occur before filters that might reject preflight**. Afterward, the actual POST must still pass authentication, authorization, and CSRF token checks.

Some platforms have specific nuances regarding TLS client certificates during preflight, yet that is not a basis for designing authentication on OPTIONS. For HTTP/session apps, never expect preflight to carry a Cookie header.

### 6.2. fetch credentials Mode

| credentials mode | Behavior |
| --- | --- |
| **same-origin** (default) | Credentials are handled for same-origin requests; cross-origin fetch does not send credentials automatically. |
| **include** | Allows sending credentials on cross-origin fetch when cookie/browser policies permit. |
| **omit** | Does not send credentials and does not process Set-Cookie via the normal credentials flow. |

Frontend **https://app.example.com** wants to call cookie-authenticated API **https://api.example.com**:

~~~javascript
await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

For credentialed CORS responses, the API needs to allow a specific origin:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Do not use:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

for credentialed CORS responses, because browsers reject wildcard Allow-Origin when reading those responses.

**credentials: "include" does not bypass Domain, Path, Secure, SameSite, or third-party cookie policies.** Two subdomains can be same-site yet cross-origin; fetch still requires appropriate credentials and CORS when reading the response.

### 6.3. Authorization Triggers Preflight Even on GET

~~~javascript
await fetch("https://api.example.com/api/me", {
  headers: {
    "Authorization": "Bearer " + accessToken
  }
});
~~~

A GET with an Authorization header is outside the CORS safelist. The browser typically sends:

~~~http
OPTIONS /api/me HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

CORS permitting Authorization **does not mean the API accepts the token**. The server must verify token signature/value, scope, and permissions per application design.

Unlike automatically sent cookies, a Bearer token held in a JavaScript variable or localStorage **is not automatically pulled and attached to Authorization by the browser**; application code must do so. For endpoints using automatically sent credentials, CSRF must still be evaluated independently.

## 7. Why Simple Requests Do Not Mean Safety Against CSRF

Suppose a user is logged into **https://bank.example**. A session cookie exists. An untrusted website **https://outside.test** can attempt to submit a form:

~~~html
<form action="https://bank.example/transfer" method="POST">
  <input type="hidden" name="amount" value="100">
  <input type="hidden" name="to" value="unwanted-recipient">
  <button type="submit">Continue</button>
</form>
~~~

The form can submit a POST in a cross-origin context **without requiring a CORS preflight**. Whether cookies are sent depends on SameSite and other attributes. **CORS can stop JavaScript from outside.test from reading the response, yet it does not guarantee the server never received and processed the POST.**

### 7.1. SameSite Reduces Risk, Yet Has Limits

**SameSite=Lax** cookies are generally not sent on regular cross-site POST forms, yet **can be sent on cross-site top-level GET navigations**. Hence never implement transfers, cancellations, or logouts via GET.

In addition, an untrusted subdomain such as **https://untrusted.example.com** is typically **same-site** with the API **https://api.example.com**. SameSite is not a strong enough trust boundary across all subdomains.

### 7.2. Do Not Rely on Preflight as the Sole CSRF Defense

Requiring the frontend to use **application/json** or custom headers can force browsers to preflight, yet that **does not replace CSRF tokens and authorization**. If the server accepts **text/plain**, **application/x-www-form-urlencoded**, or another format and interprets it as a business action, requests can be crafted via forms without preflight.

You should:

- Enable and integrate **CSRF protection** for state-changing operations when relying on cookies/sessions.
- Validate **Content-Type** and parsers strictly according to the API contract; never accept unexpected body formats merely because they parse.
- Enforce authentication and authorization even on requests with a valid CSRF token.
- Use Secure, HttpOnly, SameSite, and narrow cookie scope appropriately.
- Optionally supplement with Origin, Referer, and Fetch Metadata checks per design; these headers are not identity credentials.
- Never use GET to modify business state.

In Spring Security, **GET/HEAD/TRACE/OPTIONS** are typically treated by the default CSRF matcher as methods not requiring a CSRF token; **POST/PUT/PATCH/DELETE** require a token when CSRF is enabled. A JSON POST preceded by OPTIONS still needs a valid CSRF token on the actual POST request.

## 8. Configuring CORS in Spring Security Servlet

Suppose the API runs on Spring MVC/Servlet, the frontend is **https://app.example.com**, API endpoints reside under **/api/**, and session cookies are used for authentication.

Example configuration with Spring Security 6.x:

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
class ServletCorsSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(auth ->
                        auth.anyRequest().authenticated())
                // Keep default CSRF protection.
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(
                List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "Authorization", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

Things to understand:

1. **cors(Customizer.withDefaults())** integrates CORS handling into the security filter chain. CORS needs to run before security steps that could reject an unauthenticated preflight without cookies.
2. **allowedOrigins** contains only the exact origin **https://app.example.com**; do not include paths like **/dashboard** or arbitrary wildcards.
3. **allowedHeaders** includes Content-Type, Authorization, and X-CSRF-TOKEN: allows CORS requests to send needed headers, yet does not mean the server skips token validation.
4. **allowedMethods** lists methods the API expects to accept via CORS. The OPTIONS preflight method is recognized separately by the CORS handler; this declares the **methods of actual requests**, not a blanket authorization for all operations.
5. **allowCredentials(true)** is appropriate only when the API intentionally supports credentials. When enabled, do not use wildcard Allow-Origin for credentialed responses.
6. **maxAge(600)** instructs the browser to cache preflight results per policy; browsers may cap the duration.
7. The **/api/** path is registered with the CORS policy; other paths do not automatically receive the same policy.

This illustrative configuration keeps **default CSRF protection**, yet does not provide a login or CSRF token issuance endpoint out of the box. For a cross-origin SPA using cookies/sessions, design a valid flow for the frontend to obtain the CSRF token and send it back on state-changing operations.

### 8.1. Why Does OPTIONS Often Get 401/403?

A preflight usually has no session cookie. If it is blocked by a login-requiring filter, gateway, or HTTP firewall **before the CORS handler**, the browser does not send the actual POST and may show a CORS error.

In that case, verify whether the request reaches the right **SecurityFilterChain** containing the CORS configuration. If the application has multiple filter chains, a reverse proxy, or a gateway, inspect each layer to pinpoint where 401/403 originates.

Never fix a preflight error by **disabling CSRF application-wide**. CSRF must be checked on the **actual POST request**, while OPTIONS preflight must be evaluated against the CORS policy.

### 8.2. A Method Can Be Allowed by CORS Yet Rejected by Spring Security

For example, the browser may receive OPTIONS 204 for POST /api/orders, then send POST with a cookie but a wrong CSRF token. Spring Security returns 403. This is the expected result when the actual request lacks valid CSRF proof.

Similarly, a user who sent a valid CSRF token yet is not permitted to update someone else's order must still be rejected by authorization. **CORS does not grant business access permissions.**

## 9. Configuring CORS in Spring Security Reactive/WebFlux

With WebFlux, use **ServerHttpSecurity** and the CORS classes in the **reactive package**:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
class ReactiveCorsSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .cors(cors -> cors.configurationSource(corsConfigurationSource()))
                .authorizeExchange(auth ->
                        auth.anyExchange().authenticated())
                // Keep default CSRF protection.
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(
                List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "Authorization", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

Browsers apply the same CORS/preflight rules for the frontend regardless of whether the backend is Servlet or WebFlux. The differences are the configuration API, security processing chain, and session system:

- Servlet uses **SecurityFilterChain**, **HttpSecurity**, and Spring Web servlet CORS classes.
- WebFlux uses **SecurityWebFilterChain**, **ServerHttpSecurity**, and CORS classes in **org.springframework.web.cors.reactive**.
- Do not mix **CorsConfigurationSource/UrlBasedCorsConfigurationSource** classes across the two stacks.
- For session/cookie applications on WebFlux, provide a CSRF token issuance and validation flow compatible with **WebSession** and the frontend.
- Preflight is a browser/CORS concern, **not an artifact of a reactive or blocking backend**.

The Servlet and WebFlux examples are two choices **for two separate stacks**, not used simultaneously in the same application just to get CORS.

## 10. Testing OPTIONS and Actual Requests

A test suite should cover both allowed and rejected cases, verifying method, Origin, headers, and whether the server executes business logic.

### 10.1. Inspecting Preflight via curl

In a test environment you control with an API at **http://localhost:8080**, simulate an OPTIONS request generated by a valid frontend origin:

~~~bash
curl -i -X OPTIONS "http://localhost:8080/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Observe the status and headers:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PUT, PATCH, DELETE
Access-Control-Allow-Headers: Content-Type, Authorization, X-CSRF-TOKEN
Access-Control-Allow-Credentials: true
~~~

The example headers represent the expected policy if the corresponding configuration was applied. Actual responses may differ in header order, casing, formatting, or status code.

Try a disallowed origin:

~~~bash
curl -i -X OPTIONS "http://localhost:8080/api/orders" \
  -H "Origin: https://untrusted.test" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

**Expected outcome:** The API **does not grant CORS permission** to untrusted.test. It may return 403 or another rejection response depending on configuration; not every system needs to return the exact same error status.

Try an unapproved method/header:

~~~bash
curl -i -X OPTIONS "http://localhost:8080/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: TRACE" \
  -H "Access-Control-Request-Headers: x-unapproved-header"
~~~

**curl does not enforce SOP or CORS like a browser.** It only helps inspect what the server returns. To confirm whether JavaScript can actually read the response, test in a browser with a real Origin.

### 10.2. Comparing text/plain and application/json in DevTools

Run from a test page at **https://app.example.com**:

~~~javascript
async function testRequest(contentType, body) {
  try {
    const response = await fetch("https://api.example.com/api/test", {
      method: "POST",
      headers: { "Content-Type": contentType },
      body
    });
    console.log(contentType, response.status, await response.text());
  } catch (error) {
    console.error(contentType, error);
  }
}

await testRequest("text/plain", "hello");
await testRequest("application/json", JSON.stringify({ hello: "world" }));
~~~

This example is for a **test endpoint**; do not call a production endpoint that can alter state. In **DevTools → Network**, observe:

1. Does POST text/plain go straight out or does OPTIONS appear? If OPTIONS appears, check other request factors.
2. Does POST application/json send OPTIONS with **Access-Control-Request-Headers: content-type**?
3. What status and CORS headers are returned for OPTIONS?
4. Does the actual POST appear?
5. Does the actual POST response have a valid **Access-Control-Allow-Origin**?
6. Is a redirect or **CSP connect-src / Mixed Content** policy blocking the connection?

Inspect **Network and Console together**. A "CORS error" message does not always clarify whether the server already received the actual request.

### 10.3. Testing Requests with Credentials

Cross-origin frontend using cookies:

~~~javascript
await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

In **DevTools → Application/Storage → Cookies**, verify whether the API host's cookie is stored. In **Network → Cookies/Request Headers**, check whether the **actual** request carries the Cookie header.

If OPTIONS has no cookie while the actual POST does, that is normal behavior. If POST lacks the cookie, check Domain, Path, Secure, SameSite, credentials mode, and browser cookie policies. If POST has the cookie yet returns 403, check the CSRF token and authorization.

### 10.4. Testing Matrix

| Case | Expected CORS behavior | Additional checks required |
| --- | --- | --- |
| Cross-origin GET, safelisted headers only | Usually no preflight | Actual response must have matching CORS for script to read. |
| POST text/plain | Usually no preflight | Server must still check CSRF with sessions/cookies. |
| POST application/x-www-form-urlencoded | Usually no preflight | Never process sensitive transactions without CSRF tokens. |
| POST FormData multipart/form-data | Usually no preflight | Boundary, file size, permissions, and CSRF. |
| POST application/json | Usually preflight | Allow-Headers permits Content-Type. |
| POST + X-CSRF-TOKEN | Usually preflight | Allow-Headers and actual token value. |
| GET + Authorization | Usually preflight | Authorization allowed and actual token verified. |
| Cross-origin PUT/PATCH/DELETE | Usually preflight | Method allowed, yet still passes CSRF and permissions. |
| Origin not in allowlist | No CORS permission granted | Do not reflect Origin automatically with credentials enabled. |
| Preflight 204, POST 403 | OPTIONS passes; POST rejected | Distinguish CSRF from authorization. |
| Preflight 204, POST 200, JS still errors | Actual response fails CORS | Check Allow-Origin/Allow-Credentials on POST. |
| Subsequent requests show no OPTIONS | Preflight result may be cached | Check Max-Age, browser, and cache state. |

## 11. Diagnosing Common Implementation Errors

### 11.1. OPTIONS Returns 401 or 403

**Symptom:** Browser shows a CORS error; Network shows only OPTIONS 401/403 and no POST.

**Possibility:** Preflight was blocked by an authentication filter, reverse proxy, gateway, or HTTP firewall, or CORS policy disallows the Origin/method/header.

**Resolution:** Check where the status originates, Origin, Access-Control-Request-Method/Headers, path, and CORS processing order. Let valid preflights be evaluated by the CORS handler before the system demands authentication for business requests.

### 11.2. OPTIONS Succeeds, POST Gets 403

**Symptom:** OPTIONS 204 has valid headers; POST is sent yet returns 403.

**Possibility:** Wrong/missing CSRF token, invalid session, insufficient user permissions, or other security logic rejecting it.

**Resolution:** Inspect Spring Security logs, how tokens are issued and sent, session, and resource permissions. **Never open CORS indiscriminately or disable CSRF** to handle an authorization/CSRF-layer 403.

### 11.3. POST Succeeds, Yet JavaScript Is Blocked from Reading

**Symptom:** Network shows POST HTTP 200/201 and server logs show the order was created, yet fetch reports a CORS error.

**Possibility:** The actual response is missing or has wrong Access-Control-Allow-Origin, missing Allow-Credentials when using credentials, or a proxy stripped/duplicated headers.

**Resolution:** Inspect the **POST response**, not only OPTIONS. Do not immediately retry an order-creation or payment POST, since the server may already have processed it. Confirm business state and consider idempotency where appropriate.

### 11.4. text/plain Sends Successfully, application/json Fails

**Symptom:** POST text/plain goes directly; switching to JSON makes the browser send OPTIONS and block it.

**Possibility:** Allowed-Headers lacks Content-Type, OPTIONS is blocked by a filter, or path/origin policy is wrong.

**Resolution:** Adjust CORS and preflight ordering for the JSON API. Do not turn all JSON into text/plain just to skip OPTIONS; the server should validate Content-Type strictly per contract.

### 11.5. GET with Authorization Still Triggers OPTIONS

**Symptom:** GET API with Bearer token makes the browser send OPTIONS even with no body.

**Explanation:** Authorization is not on the CORS safelist, so preflight is required. Permit Authorization in CORS for valid origin scopes, while **validating the token on the actual GET request**.

### 11.6. Error Appears Only After a Redirect

An API may redirect 301/302/307/308 to a URL on another origin. The new target's CORS policy, actual method, and redirect rules during preflight can trigger errors.

**Resolution:** Observe the **entire redirect chain** in DevTools. Inspect the final URL, CORS headers at each hop, HTTPS/HSTS, and proxy configuration. Never assume a valid initial URL means every post-redirect URL is valid.

### 11.7. CSP, Mixed Content, or Firewall Confused with CORS

- **CSP connect-src** can forbid fetch to a target even when the API allows CORS.
- **Mixed Content** can block HTTP requests from an HTTPS page.
- **HSTS** can cause the browser to upgrade requests to HTTPS.
- An **HTTP firewall**, reverse proxy, or gateway can block OPTIONS or a specific method before the request reaches the application.

Compare Console messages with Network and logs from each layer. Keep security headers, the HTTP firewall, and HTTPS policies intact; avoid changing CORS when the error comes from another layer.

## 12. Scenario Exercises

### Scenario A — GET Receiving JSON

Frontend makes a cross-origin GET with safelisted request headers. The API returns Content-Type: application/json. Does the fact that the response is JSON force a preflight?

**Answer:** No. Response Content-Type does not trigger preflight by itself. JavaScript needs matching CORS headers on the response to read the data.

### Scenario B — JSON POST

Frontend sends POST application/json to a cross-origin API with no other custom headers. Is a preflight required?

**Answer:** Usually yes, because request Content-Type application/json is not on the CORS safelist.

### Scenario C — POST text/plain with Charset

A POST request uses Content-Type: text/plain;charset=UTF-8 with no unusual headers. Does having charset guarantee a preflight is required?

**Answer:** No. The media type essence is still text/plain; it generally qualifies for the safelist when header length/value limits and other request characteristics are satisfied.

### Scenario D — GET with Bearer

Cross-origin GET carries Authorization: Bearer token. Because GET is a safe HTTP method, no preflight is needed?

**Answer:** False. Authorization is not safelisted; the request typically triggers OPTIONS. HTTP safe does not mean CORS simple.

### Scenario E — Form POST Without OPTIONS

An external website creates a POST form to a state-changing endpoint using a session cookie. No OPTIONS is seen. Is the endpoint safe from CSRF?

**Answer:** Cannot conclude that. Forms can be submitted without preflight; cookies may be attached depending on SameSite and context, so the server must enforce appropriate CSRF protection.

### Scenario F — OPTIONS Without Cookies

OPTIONS returns 401 because it has no session cookie, while the frontend uses credentials: include for POST. Should the frontend be asked to manually attach cookies to OPTIONS?

**Answer:** No. Browsers manage preflight; OPTIONS normally carries no session cookies. Handle CORS before authentication-requiring steps, while the actual POST remains subject to auth/CSRF/permissions.

### Scenario G — Preflight Passes, POST Lacks Permission

OPTIONS returns 204 with valid CORS headers, POST carries a valid cookie and CSRF token, yet the user tries to edit someone else's order. Should the action execute?

**Answer:** No. CSRF tokens and CORS do not grant resource ownership permissions; the server must reject it under authorization.

### Scenario H — Wildcard and Credentials

The API returns Allow-Origin: * together with Allow-Credentials: true. The frontend uses credentials: include. Can JavaScript read the response?

**Answer:** No. Credentialed CORS requires a matching specific origin and rejects Allow-Origin wildcard.

### Scenario I — FormData Multipart Error

The frontend manually sets Content-Type multipart/form-data without declaring a boundary when sending FormData. What error can the API encounter?

**Answer:** The server may fail to parse the multipart body. Let the browser generate Content-Type/boundary; still validate files, permissions, and CSRF.

### Scenario J — Preflight Cache

The first JSON call shows OPTIONS, while subsequent calls do not. Is it certain the browser stopped checking CORS?

**Answer:** No. The preflight result may be cached per Access-Control-Max-Age and browser limits; actual responses must still satisfy CORS.

### Scenario K — Switching JSON to text/plain to Avoid OPTIONS

An application sends a JSON body yet sets Content-Type: text/plain, and the server accepts both. Is this good security design?

**Answer:** No. It makes the media type contract ambiguous and can allow non-preflighted requests to trigger sensitive logic. The server should restrict Content-Type and enforce actual CSRF/permission checks.

### Scenario L — Preflight Passes, Actual Response Missing Allow-Origin

OPTIONS succeeds. POST creates the order successfully, yet the POST response lacks valid CORS headers. Can the frontend read the JSON, and should it retry immediately?

**Answer:** The browser prevents the frontend from reading the JSON; do not retry blindly because the order may already have been created. Fix CORS on the actual response and inspect business state.

## 13. Takeaways

- **Request Content-Type** is a key factor in CORS preflight. **Response Content-Type: application/json does not trigger preflight by itself**.
- Commonly safelisted media type essences: **application/x-www-form-urlencoded**, **multipart/form-data**, and **text/plain**, subject to header value limits.
- **GET, HEAD, and POST** are common CORS-safelisted methods; **PUT, PATCH, DELETE** and requests using **Authorization, X-CSRF-TOKEN**, or custom headers typically require preflight.
- **Simple request does not mean HTTP safe method** and does not guarantee CSRF safety; form POSTs can reach the server without preflight.
- **OPTIONS preflight** queries the intended **Origin, method, and request headers**, normally carries no cookies, and contains no business body.
- A successful preflight permits the browser to send the actual request under CORS, yet **the actual request must still pass authentication, authorization, and CSRF**, and the actual response still needs matching CORS headers for JavaScript to read it.
- **credentials: include** does not bypass SameSite/Domain/Path/Secure. Credentialed CORS responses cannot use wildcard Allow-Origin.
- With Spring Security **Servlet and WebFlux**, configure specific origins/methods/headers, process CORS before filters that might block preflight, and preserve CSRF when using cookies/sessions.
- When diagnosing, distinguish **OPTIONS 401/403**, **POST 403**, **POST succeeded yet frontend blocked from reading**, and errors from CSP, Mixed Content, reverse proxies, or the HTTP firewall.
