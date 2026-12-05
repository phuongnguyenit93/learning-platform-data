# Allowed Methods, Allowed Headers, and Exposed Headers

## 1. Why distinguish these three permissions?

A frontend at `https://app.example` calls a Spring Security API at `https://api.example` to create an order. The frontend needs to:

1. Send an HTTP `POST`.
2. Set request headers `Content-Type: application/json` and `Authorization: Bearer ...`.
3. Read the `X-Request-Id` response header to help operations with tracing.
4. Read the `X-RateLimit-Remaining` response header to display remaining quota.

These needs belong to **three distinct permissions** in Cross-Origin Resource Sharing (CORS):

| CORS permission | HTTP response header | Question answered |
| --- | --- | --- |
| **Allowed methods** | `Access-Control-Allow-Methods` | Is the actual request allowed to use the intended HTTP method? |
| **Allowed headers** | `Access-Control-Allow-Headers` | Is the actual request allowed to carry the requested non-safelisted **request headers**? |
| **Exposed headers** | `Access-Control-Expose-Headers` | Is JavaScript allowed to **read additional response headers** beyond the default group? |

The first two headers are evaluated by the browser on the **preflight OPTIONS response** when the request requires a preflight. The third header is evaluated on the **actual response** when JavaScript wants to read custom response headers.

All of these also depend on the baseline `Access-Control-Allow-Origin` permission and, when applicable, `Access-Control-Allow-Credentials`. Configuring these three permissions properly does not substitute for authentication, authorization, CSRF, or session controls.

### Learning Objectives

After this lesson, you will be able to:

- Analyze a preflight request via `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
- Choose `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers` values appropriate for your API.
- Use `Access-Control-Expose-Headers` so the frontend can read necessary response headers without exposing everything indiscriminately.
- Distinguish request headers from response headers and understand the limits of the `*` wildcard, especially with credentials.
- Configure Spring Security **Servlet** and **Reactive**, and test allowed and rejected cases using DevTools, `curl`, and test examples.

This lesson belongs to the `SPRING_SECURITY_HTTP_PROTECTION` module, where HTTP and browser defenses including CORS, CSRF, CSP, security headers, HSTS, HTTP firewall, and session security are combined across both platforms. The scope here is **CORS rules for methods and headers**, not a general guide for disabling other protection layers.

## 2. Understand the flow before configuring

Suppose JavaScript executes:

~~~javascript
const response = await fetch("https://api.example/api/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer <access-token>",
    "X-Request-Id": "req-frontend-202"
  },
  body: JSON.stringify({ productId: 42, quantity: 2 })
});
~~~

This request usually requires a **preflight** because:

- `Content-Type: application/json` does not belong to the CORS-safelisted values for `Content-Type`.
- `Authorization` is not a CORS-safelisted request header.
- `X-Request-Id` is a custom request header.

The browser checks beforehand using an auto-generated `OPTIONS` request:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example
Origin: https://app.example
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type, x-request-id
~~~

The preflight carries the **names** of the request headers about to be sent, without the token value or the order's JSON body. It is normal for the browser to send lowercase header names and varying order.

The API permits it and responds:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-Id
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

The browser checks **origin**, **method**, and **request headers**. Only if the preflight conditions pass does it send the actual `POST /api/orders` with the real headers and body.

The API processes it and returns the actual response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example
Access-Control-Expose-Headers: X-Request-Id, X-RateLimit-Remaining
X-Request-Id: req-api-817
X-RateLimit-Remaining: 49
Vary: Origin

{"id":817,"status":"CREATED"}
~~~

Thanks to `Access-Control-Expose-Headers`, the frontend can read:

~~~javascript
console.log(response.status); // 201
console.log(response.headers.get("X-Request-Id"));        // "req-api-817"
console.log(response.headers.get("X-RateLimit-Remaining")); // "49"
const createdOrder = await response.json();
~~~

If the actual response does **not** have a valid `Access-Control-Allow-Origin`, the frontend cannot read the response at all even if the preflight succeeded. If only `Access-Control-Expose-Headers` is missing, the frontend can read the body/status when CORS is valid, but `response.headers.get("X-Request-Id")` generally returns `null` because that header is not in the default readable response header group.

~~~mermaid
sequenceDiagram
    participant UI as JavaScript at app.example
    participant Browser as Browser
    participant API as API at api.example

    UI->>Browser: fetch(POST JSON + Authorization + X-Request-Id)
    Browser->>API: OPTIONS /api/orders<br/>Origin + Request-Method + Request-Headers
    API-->>Browser: 204 + Allow-Origin + Allow-Methods + Allow-Headers
    alt Preflight is valid
        Browser->>API: POST /api/orders with actual body and request headers
        API-->>Browser: 201 + Allow-Origin + Expose-Headers + JSON
        Browser-->>UI: Response + readable response headers
    else Preflight lacks a permission
        Browser-->>UI: CORS error, POST not sent
    end
~~~

In the diagram, the `OPTIONS` message is the browser-generated **preflight**; `POST` is the application's **actual request**. API security still applies to the actual `POST`.

## 3. Allowed methods: methods permitted via preflight

`Access-Control-Allow-Methods` is a response header stating which **HTTP methods** the server accepts for the cross-origin request being queried by the preflight.

Example:

~~~http
Access-Control-Allow-Methods: GET, POST, PUT
~~~

The server is declaring CORS permissions for the listed methods. When the preflight asks:

~~~http
Access-Control-Request-Method: POST
~~~

`POST` is in the list, so the method check passes. But if the preflight asks:

~~~http
Access-Control-Request-Method: DELETE
~~~

and the response only allows `GET, POST, PUT`, the method check fails. The browser does not send the actual `DELETE` in this flow.

### 3.1. Method in preflight vs. method of the main request

In a preflight request:

~~~http
OPTIONS /api/orders HTTP/1.1
Access-Control-Request-Method: POST
~~~

`OPTIONS` is the HTTP method of the **preflight**; `POST` is the method of the **actual request asking for permission**. Therefore, you do not need to assume `OPTIONS` must be added to `Access-Control-Allow-Methods` whenever the frontend executes `POST`. This header authorizes the intended **POST** method, while handling `OPTIONS` itself is the responsibility of the CORS pipeline/gateway.

Examples to distinguish:

| Actual request to send | Method in `Access-Control-Request-Method` | Which method must be allowed? |
| --- | --- | --- |
| `POST /api/orders` | `POST` | `POST` |
| `PUT /api/orders/817` | `PUT` | `PUT` |
| `DELETE /api/orders/817` | `DELETE` | `DELETE` |
| `GET /api/profile` with `Authorization` | `GET` | `GET` |

A `GET` with an `Authorization` header can still require a preflight, even though `GET` is a CORS-safelisted method.

### 3.2. Safelisted methods and when there is no preflight

The CORS-safelisted methods are `GET`, `HEAD`, and `POST`. A cross-origin request using these methods does **not automatically** require a preflight. However, it may still need a preflight due to request headers or other conditions.

Examples:

~~~javascript
// Usually no preflight: GET with no custom headers.
await fetch("https://api.example/api/products");

// Usually triggers preflight because application/json is not a safelisted Content-Type.
await fetch("https://api.example/api/orders", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ productId: 42 })
});

// Usually triggers preflight because the DELETE method is not safelisted.
await fetch("https://api.example/api/orders/817", {
  method: "DELETE"
});
~~~

**No preflight does not mean no CORS.** The browser still evaluates `Access-Control-Allow-Origin` on the actual response. `Access-Control-Allow-Methods` is not a firewall-style header permitting all requests; it serves the method check of the **preflight**. Whether the server lets a client execute `DELETE` or `PUT` is not decided by CORS headers: proper routing, authentication, and authorization are required.

### 3.3. A CORS-allowed method does not mean authorized

Suppose the configuration is:

~~~http
Access-Control-Allow-Methods: GET, POST, PUT, DELETE
~~~

This is a **CORS permission declaration** for the browser. It does not create a `DELETE` endpoint, does not authenticate a bearer token, does not grant an employee permission to delete orders, and does not bypass the API's HTTP 405 or HTTP 403 rules.

For example, an actual `DELETE /api/orders/817` may pass a valid preflight yet be rejected by the API with `403 Forbidden` because the user is not an administrator. If the actual response still carries a valid `Access-Control-Allow-Origin`, the frontend can read status 403 and show an appropriate message.

Practice: only declare methods actually designed for the relevant API/cross-origin callers, and always protect the actual methods with server-side authorization.

## 4. Allowed headers: request headers the frontend may send

`Access-Control-Allow-Headers` in the **preflight response** declares the **request header names** allowed to be used in the actual request if the browser needs to ask permission for them.

For example, JavaScript wants to send:

~~~http
Authorization: Bearer <access-token>
Content-Type: application/json
X-Request-Id: req-frontend-202
~~~

The preflight may ask:

~~~http
Access-Control-Request-Headers: authorization, content-type, x-request-id
~~~

The server responds:

~~~http
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-Id
~~~

The browser checks every requested header name. HTTP header names are **case-insensitive**, so `authorization` and `Authorization` are treated as the same name.

If the server only responds:

~~~http
Access-Control-Allow-Headers: Content-Type
~~~

then the preflight **does not satisfy** the `Authorization` and `X-Request-Id` requests. The browser stops before sending the actual request.

### 4.1. Distinguishing safelisted request headers

Certain request headers and qualifying values are **CORS-safelisted**, so they do not always need to be declared in a preflight. Common examples:

- `Accept`.
- `Accept-Language` and `Content-Language`.
- `Content-Type` when its value matches one of `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain` and meets the specification's constraints.

`Content-Type: application/json` is **not** safelisted, whereas `Content-Type: text/plain` under qualifying conditions is usually safelisted.

The `Content-Type` header name alone is not enough to determine preflight; its **value** matters too. Some safelisted request headers have additional value content/length constraints. The final decision rules belong to the browser.

| Header set in request | Usually triggers preflight? | Explanation |
| --- | --- | --- |
| `Accept: application/json` | No, for this header alone | Typically satisfies safelist |
| `Content-Type: text/plain` | No, for this header alone | Content-Type typically safelisted |
| `Content-Type: application/x-www-form-urlencoded` | No, for this header alone | Content-Type typically safelisted |
| `Content-Type: application/json` | Yes | Not a safelisted value |
| `Authorization: Bearer ...` | Yes | Non-safelisted header name |
| `X-Request-Id: ...` | Yes | Custom request header |
| `X-Client-Version: 1.2` | Yes | Custom request header |

These are ordinary HTTP examples. Body type, Fetch APIs, and other conditions can also affect whether a preflight occurs.

### 4.2. Headers that should not be set manually

The browser manages certain request headers itself, such as `Origin`, `Host`, `Cookie`, and `Access-Control-Request-*` headers. JavaScript cannot arbitrarily assign many of these *forbidden request headers*.

When code runs:

~~~javascript
await fetch("https://api.example/api/me", {
  credentials: "include"
});
~~~

`credentials: "include"` controls whether the browser sends matching cookies. It does **not** cause JavaScript to set `Cookie` manually and does **not** by itself trigger a preflight. Whether cookies are actually sent depends on `SameSite`, `Secure`, domain/path, and browser policy.

Conversely, when JavaScript directly sets `Authorization`, the browser usually must include this header name in the preflight request; the bearer token value itself only appears in the actual request.

### 4.3. Wildcard in Access-Control-Allow-Headers

You may encounter:

~~~http
Access-Control-Allow-Headers: *
~~~

However, `*` has applicability conditions and **should not be treated as a universal replacement for every header in all situations**:

- The wildcard is interpreted under CORS rules for requests not using the `include` credentials mode. For requests using credentials, `*` does not act as a general wildcard in that way.
- `Authorization` is a **CORS non-wildcard request-header name**: never assume `*` alone suffices for the browser to permit this header. List `Authorization` explicitly.
- If the client needs `Authorization`, JSON `Content-Type`, and `X-Request-Id`, explicitly configuring those three names is easier to audit and narrower in scope.

Spring Framework handles `allowedHeaders("*")` in its own way, potentially echoing back the requested header list in the preflight. Even so, that is not a reason to indiscriminately allow all headers in a production policy; choose an allowlist tailored to actual frontend requirements.

## 5. Exposed headers: which response headers can JavaScript read?

Even when CORS allows JavaScript to read the **response body** and **HTTP status**, the browser still restricts which **response headers** JavaScript can retrieve from `Response.headers`.

A group of response headers is CORS-safelisted for reading by default:

| Response header usually readable by default | Example purpose |
| --- | --- |
| `Cache-Control` | Cache directives |
| `Content-Language` | Content language |
| `Content-Length` | HTTP content length |
| `Content-Type` | Media type, e.g., JSON |
| `Expires` | Cache expiration |
| `Last-Modified` | Resource modification timestamp |
| `Pragma` | Cache-related compatibility directive |

Note: a header being in the safelist does not mean **the server is required to return it**; if it is absent from the actual response, `response.headers.get(...)` still returns `null`. Other Fetch restrictions may still apply in special contexts.

### 5.1. Example: wanting to read X-Request-Id

The server responds:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example
X-Request-Id: req-api-817

{"result":"ok"}
~~~

JavaScript:

~~~javascript
const response = await fetch("https://api.example/api/health");
console.log(response.status);                     // 200
console.log(response.headers.get("Content-Type")); // "application/json"
console.log(response.headers.get("X-Request-Id")); // null (not exposed yet)
~~~

CORS may have already allowed JavaScript to read the JSON, but `X-Request-Id` **is not part of the default readable response header group**.

The server must add **on the actual response**:

~~~http
Access-Control-Expose-Headers: X-Request-Id
~~~

Then:

~~~javascript
const requestId = response.headers.get("X-Request-Id");
console.log(requestId); // "req-api-817"
~~~

Similarly, if the frontend wants to read API rate-limit info:

~~~http
Access-Control-Expose-Headers: X-Request-Id, X-RateLimit-Remaining
X-RateLimit-Remaining: 49
~~~

JavaScript reads:

~~~javascript
const remaining = response.headers.get("X-RateLimit-Remaining");
console.log(remaining); // "49"
~~~

The value of `Access-Control-Expose-Headers` is a list of **response header names**, not their values. The actual header must be returned in the actual response. Configuring an exposed header that does not exist will not create that header.

### 5.2. Do not confuse allowed headers with exposed headers

The following two configurations serve **opposite directions**:

~~~http
# Preflight response:
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-Id
~~~

~~~http
# Actual response:
Access-Control-Expose-Headers: X-Request-Id, X-RateLimit-Remaining
~~~

- `Access-Control-Allow-Headers` allows the frontend to **send request headers**.
- `Access-Control-Expose-Headers` allows the frontend to **read response headers**.

A name like `X-Request-Id` may appear in both requests and responses, so it must be declared in the **correct direction**. Adding it to `Allow-Headers` does not make `response.headers.get("X-Request-Id")` work if the response lacks `Expose-Headers`.

### 5.3. Wildcards and forbidden headers

`Access-Control-Expose-Headers: *` can act as a wildcard for response headers when the request's credentials mode permits it. When the request uses `credentials: "include"`, `*` is **not** interpreted as an expose wildcard in that way; list the specific header names you want to read.

In particular, `Set-Cookie` is a **forbidden response-header name** for JavaScript. For example:

~~~http
Access-Control-Expose-Headers: Set-Cookie, X-Request-Id
Set-Cookie: SESSION=...; HttpOnly; Secure
X-Request-Id: req-api-817
~~~

Even if the server lists `Set-Cookie`, JavaScript still **cannot** read it via `response.headers.get("Set-Cookie")`. The browser may still process cookie storage under its own cookie and credentials rules. Other headers carrying sensitive information should also be evaluated before exposing them to an allowed origin.

## 6. Summary of the three headers by HTTP position

| Component | Request or response? | Where does it mainly appear? | Example |
| --- | --- | --- | --- |
| `Access-Control-Request-Method` | Browser sends request | Preflight OPTIONS request | `POST` |
| `Access-Control-Request-Headers` | Browser sends request | Preflight OPTIONS request | `authorization, content-type` |
| `Access-Control-Allow-Methods` | Server sends response | Preflight OPTIONS response | `GET, POST` |
| `Access-Control-Allow-Headers` | Server sends response | Preflight OPTIONS response | `Authorization, Content-Type` |
| `Access-Control-Expose-Headers` | Server sends response | Actual response | `X-Request-Id` |
| `Access-Control-Allow-Origin` | Server sends response | Preflight and actual response needing CORS | `https://app.example` |
| `Access-Control-Allow-Credentials` | Server sends response | When response needs to support credentials | `true` |
| `Access-Control-Max-Age` | Server sends response | Preflight response | `600` |

**A rule to remember:** `Allow-Methods` and `Allow-Headers` belong to the stage asking **"may this actual request be sent?"**; `Expose-Headers` belongs to the stage **"which fields on the actual response may JS read?"**.

## 7. Spring Security Servlet configuration

Spring Security on Servlet should handle CORS earlier than authentication filters, because preflight `OPTIONS` requests typically do not carry the actual request's authentication tokens or cookies. You can declare a `CorsConfigurationSource` and enable `http.cors(...)`:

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
class SecurityConfiguration {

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

        cors.setAllowedOrigins(List.of("https://app.example"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Authorization",
            "Content-Type",
            "X-Request-Id"
        ));
        cors.setExposedHeaders(List.of(
            "X-Request-Id",
            "X-RateLimit-Remaining"
        ));
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

Explanation corresponding to the three fields in this lesson:

1. `setAllowedMethods(...)` lets the browser send actual requests with `GET`, `POST`, and `PUT` after a qualifying preflight. The API may still return 403 or 405 based on the endpoint and user permissions.
2. `setAllowedHeaders(...)` lets requests send `Authorization`, `Content-Type`, and `X-Request-Id` when preflighted.
3. `setExposedHeaders(...)` lets JavaScript read response headers `X-Request-Id` and `X-RateLimit-Remaining` if the server returns them.
4. `setMaxAge(600L)` lets the browser cache the preflight result within browser limits.
5. `registerCorsConfiguration("/api/**", cors)` applies the policy to the corresponding API request paths.

This example **does not enable** `allowCredentials`; it is suitable for illustrating cross-origin requests that do not require cookies via `credentials: "include"`. If the API genuinely uses session cookies or needs to read responses from requests using credentials mode `include`, consider adding `cors.setAllowCredentials(true)`, using an explicit origin allowlist, and configuring cookies/sessions/CSRF appropriately.

`anyRequest().authenticated()` does not by itself provide a login mechanism or resource server; configure real authentication when integrating into an application. Never disable CSRF just to fix a CORS error on `POST`.

### 7.1. How is configuration mapped to HTTP?

When receiving a preflight:

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://app.example
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type, x-request-id
~~~

Spring CORS checks the origin and method/headers against the configuration. For an accepted request, the response may contain:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: Authorization,Content-Type,X-Request-Id
Access-Control-Max-Age: 600
~~~

On the actual response, Spring may add:

~~~http
Access-Control-Allow-Origin: https://app.example
Access-Control-Expose-Headers: X-Request-Id,X-RateLimit-Remaining
~~~

Exact formatting and whitespace are serialized by the framework; tests should focus on the **permitted names/methods** rather than whether there are spaces between comma-separated values. The `X-Request-Id` and `X-RateLimit-Remaining` headers themselves must actually be produced by your application/filters.

## 8. Equivalent configuration for Spring Security Reactive

With WebFlux, configure via `ServerHttpSecurity` and `SecurityWebFilterChain`, using `UrlBasedCorsConfigurationSource` from the `org.springframework.web.cors.reactive` package:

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
        cors.setAllowedOrigins(List.of("https://app.example"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-Request-Id"
        ));
        cors.setExposedHeaders(List.of(
            "X-Request-Id", "X-RateLimit-Remaining"
        ));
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

Across both Servlet and Reactive, the semantics of allowed methods/headers/exposed headers are **identical**. The difference lies in the filter and security chain types. If the system uses a standalone `CorsWebFilter` in WebFlux, order it before any authentication layer that would block preflights and avoid duplicating CORS configurations across multiple layers.

In systems with a reverse proxy or API gateway, check `OPTIONS` routing, headers on 401/403/500 error responses, and headers injected by the gateway. Correct configuration inside the application can still fail in the browser if a proxy strips or duplicates headers.

## 9. Testing methods, request headers, and exposed headers

### 9.1. Preflight test matrix

Suppose only origin `https://app.example`, methods `GET`, `POST`, `PUT`, and request headers `Authorization`, `Content-Type`, `X-Request-Id` are allowed.

| What does the preflight ask? | Expected outcome | Reason |
| --- | --- | --- |
| `POST` + `authorization, content-type` | Allow | Method and both headers are in allowlist |
| `PUT` + `content-type` | Allow | Method/header allowed |
| `DELETE` + `content-type` | Reject | `DELETE` is not in `Allow-Methods` |
| `POST` + `x-admin-override` | Reject | Custom header not allowed |
| `GET` + `authorization` | Allow | `GET` is allowed, `Authorization` is allowed |
| `POST` + `authorization`, with `Origin: https://evil.example` | Reject | Origin is not allowed even though method/headers are valid |

Note: for actual requests that do not require a preflight, the browser does not check `Allow-Methods` and `Allow-Headers` per the table above before sending; instead it checks CORS permissions on the actual response. This matrix applies specifically to **required preflights**.

### 9.2. Testing OPTIONS with curl

Simulate a valid preflight:

~~~bash
curl -i -X OPTIONS "https://api.example/api/orders" \
  -H "Origin: https://app.example" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: authorization, content-type, x-request-id"
~~~

Change the method to a disallowed method:

~~~bash
curl -i -X OPTIONS "https://api.example/api/orders" \
  -H "Origin: https://app.example" \
  -H "Access-Control-Request-Method: DELETE" \
  -H "Access-Control-Request-Headers: content-type"
~~~

Change the request header to a disallowed name:

~~~bash
curl -i -X OPTIONS "https://api.example/api/orders" \
  -H "Origin: https://app.example" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: x-admin-override"
~~~

With Spring's standard CORS handling, an invalid preflight request may receive `403 Invalid CORS request`. Depending on proxies/security filters, the specific HTTP response may vary. In DevTools, what you need to verify is that the browser **does not send the actual request** after a rejected preflight.

`curl` only simulates HTTP requests/responses and **does not enforce CORS policy like a browser**. The domains above are examples; replace them with your real API when running. In older Windows PowerShell, use `curl.exe` if `curl` is aliased to `Invoke-WebRequest`.

### 9.3. Testing exposed headers in the browser

Suppose the API returns:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example
Access-Control-Expose-Headers: X-Request-Id, X-RateLimit-Remaining
X-Request-Id: req-api-818
X-RateLimit-Remaining: 37
Content-Type: application/json
~~~

From the exact frontend origin:

~~~javascript
const res = await fetch("https://api.example/api/products");
console.log({
  status: res.status,
  contentType: res.headers.get("Content-Type"),
  requestId: res.headers.get("X-Request-Id"),
  remaining: res.headers.get("X-RateLimit-Remaining")
});
~~~

If you remove only `Access-Control-Expose-Headers` from the actual response while keeping the origin allowed:

- `status` and body can still be read.
- `Content-Type` can usually still be read because it is safelisted.
- `X-Request-Id` and `X-RateLimit-Remaining` usually return `null`, even though they appear in the Network tab.

Note: if the browser receives an **opaque response** (such as due to `mode: "no-cors"`), code faces different restrictions. `no-cors` is not a fix or a way to gain cross-origin read permissions.

### 9.4. Servlet testing with MockMvc

With Spring Boot and matching test dependencies, an example testing preflights when the configuration from section 7 is loaded:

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
class CorsPermissionsIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void allowsRequestedPostAndHeaders() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://app.example")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers",
                    "authorization,content-type,x-request-id"))
            .andExpect(status().isOk())
            .andExpect(header().exists("Access-Control-Allow-Methods"))
            .andExpect(header().exists("Access-Control-Allow-Headers"));
    }

    @Test
    void rejectsMethodNotInAllowlist() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://app.example")
                .header("Access-Control-Request-Method", "DELETE"))
            .andExpect(status().isForbidden());
    }

    @Test
    void rejectsUnknownRequestedHeader() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://app.example")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers", "x-admin-override"))
            .andExpect(status().isForbidden());
    }
}
~~~

This test illustrates the behavior of Spring CORS configuration and has not been executed against a live project. Testing exposed headers requires the actual response of an endpoint returning those headers; when authentication is required, provide a valid session or token setup for the actual request. With WebFlux, use `WebTestClient` and the same set of preflight headers.

## 10. Diagnosing easily confused errors

| Symptom | Common cause | How to verify |
| --- | --- | --- |
| `OPTIONS` 204/200 yet browser still blocks | Missing matching `Access-Control-Allow-Methods` or `Access-Control-Allow-Headers` | Compare each `Access-Control-Request-*` header against the response |
| Only `POST application/json` fails, `GET` works | Preflight for JSON `Content-Type` is not handled | Inspect OPTIONS and `Access-Control-Allow-Headers` |
| Only requests with `Authorization` fail | `Authorization` header not explicitly allowed | Check header names in preflight |
| `DELETE` blocked by CORS | `DELETE` not in allowed methods | Check `Access-Control-Request-Method` and configuration |
| `OPTIONS` returns 401/403 due to security | CORS processed after authentication or gateway blocks OPTIONS | Check Spring Security filter ordering and proxy routing |
| `POST` returns 403 yet frontend only sees network/CORS error | Error actual response lacks appropriate `Allow-Origin` | Inspect the POST response in Network |
| Can read JSON but `headers.get("X-Request-Id")` returns null | Missing `Access-Control-Expose-Headers` on actual response, or header absent | Compare actual response headers with exposed headers |
| Using `Expose-Headers: Set-Cookie` still cannot read cookie | `Set-Cookie` is a forbidden response header | Check cookie policy/DevTools; do not try to read it via JS |
| Using wildcard with `credentials: "include"` fails | CORS wildcard rules restrict usage with credentials | Use specific origins and header names as needed |
| Difference between direct access and via gateway | Proxy blocks OPTIONS, strips/alters response headers, or duplicates CORS headers | Compare requests/responses at each layer |
| OPTIONS not visible on one call | Preflight result may be cached | Check `Access-Control-Max-Age`, cache state, or try a fresh session |

### 10.1. Step-by-step troubleshooting in DevTools

1. Open **Network** on the frontend running at its real origin and locate the API request.
2. Determine whether the request has an **OPTIONS preflight**; if not, check safelist conditions and preflight caching.
3. On OPTIONS, compare `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers` against `Access-Control-Allow-*` in the response.
4. If OPTIONS fails, inspect Spring Security CORS, gateway, and authentication rules. Do not assume the bug is in the business endpoint.
5. If OPTIONS succeeds, check whether the **actual request** appears and whether its response has a valid `Access-Control-Allow-Origin`.
6. If the body is readable but custom response headers are not, check `Access-Control-Expose-Headers` **on the actual response** and verify the target header actually exists.
7. For requests using session cookies, separately verify `credentials`, `Access-Control-Allow-Credentials`, cookie `SameSite`/`Secure`, and CSRF.

Do not use `mode: "no-cors"` to suppress error messages because it restricts response readability and does not fix server configuration issues.

## 11. Boundaries with authentication, CSRF, and browser defenses

In the Spring Security HTTP Protection module, CORS is one layer cooperating with other mechanisms:

| Mechanism | Problem solved |
| --- | --- |
| CORS `Allow-Methods` | Is the browser allowed to send the actual request using the method asked in preflight? |
| CORS `Allow-Headers` | Is the browser allowed to send the request headers asked in preflight? |
| CORS `Expose-Headers` | Which additional response headers on the actual response may JS read? |
| Authentication | Who is the user or client sending the actual request? |
| Authorization | Is the principal permitted to call that endpoint and operation? |
| CSRF protection | Does a state-changing request pass defenses against unintended actions? |
| CSP `connect-src` | Which destinations is the page's own JavaScript allowed to connect to? |
| Session/cookie protection | How are sessions and cookies issued, transmitted, and protected? |

An API allowing `DELETE` in `Access-Control-Allow-Methods` does **not** grant every user permission to delete. An API allowing `Authorization` in `Access-Control-Allow-Headers` does **not** mean the token is valid. An API exposing `X-RateLimit-Remaining` does **not** mean every origin can read the response; the origin must still be permitted by CORS.

In particular, **CORS does not replace CSRF protection**. Certain cross-site requests can reach the server without needing a preflight, and preventing JavaScript from reading the result does not stop the server from modifying data. CSRF protection must be based on authentication, session design, and actual state-changing behavior.

## 12. Self-check scenarios

**Scenario A.** Frontend sends `PUT` with `Content-Type: application/json`. Preflight returns `Allow-Methods: GET, POST` and `Allow-Headers: Content-Type`. Is the actual PUT sent?

**Answer:** No. `PUT` is not in the returned `Access-Control-Allow-Methods`, so the preflight fails even though `Content-Type` is allowed.

**Scenario B.** Frontend sends a JSON `POST` with `Authorization`. Preflight returns `Allow-Methods: POST` and `Allow-Headers: Content-Type`. Is the actual POST sent?

**Answer:** No. `Authorization` is in `Access-Control-Request-Headers` but missing from the returned `Access-Control-Allow-Headers`.

**Scenario C.** Actual response has a valid `Access-Control-Allow-Origin`, `X-Request-Id: abc-123`, and JSON. JavaScript reads the JSON, but `response.headers.get("X-Request-Id")` is `null`. What needs fixing?

**Answer:** Add `Access-Control-Expose-Headers: X-Request-Id` to the **actual response**. Adding `X-Request-Id` to `Access-Control-Allow-Headers` does not solve response header reading permissions.

**Scenario D.** Server adds `Access-Control-Expose-Headers: Set-Cookie`. Can JavaScript read the `Set-Cookie` value?

**Answer:** No. `Set-Cookie` belongs to the forbidden response headers group and cannot be exposed for reading via Fetch like custom response headers.

**Scenario E.** A `GET` adds no custom request headers and does not need a preflight. The server omits `Access-Control-Allow-Methods` on the actual response. Is JavaScript necessarily blocked?

**Answer:** No. `Allow-Methods` is used for preflight checks. For the actual response of a GET that needs no preflight, the browser checks `Access-Control-Allow-Origin` and corresponding CORS conditions. If read permission is valid, omitting `Allow-Methods` on the actual response is not by itself a reason to block.

**Scenario F.** Frontend uses `credentials: "include"` and the server returns `Access-Control-Allow-Origin: *`, `Access-Control-Allow-Credentials: true`, `Access-Control-Expose-Headers: X-Request-Id`. Can JS read `X-Request-Id`?

**Answer:** No. CORS already failed on `Access-Control-Allow-Origin: *` under this credentials mode; exposing additional headers cannot fix the origin error. A specific origin and proper credentials conditions are required.

---

**Remember:** **`Access-Control-Allow-Methods` and `Access-Control-Allow-Headers`** tell the browser whether the preflight permits **sending the actual request** with the intended method and request headers. **`Access-Control-Expose-Headers`** tells JavaScript **which additional response headers may be read** once the actual response passes CORS checks. Verify the exact request/response stage, and always maintain Spring Security's authentication, authorization, CSRF, and session protections.
