# CORS Simple Requests and Preflight Requests

## Learning Objectives

After this lesson, you will be able to:

- Explain why JavaScript calling a cross-origin REST API must obey CORS, even when the request is sent normally.
- Distinguish a **simple request** (a request without preflight) from a request requiring a **preflight**, based on method, headers, and content type.
- Read the HTTP sequence `OPTIONS → actual request` and understand the role of each CORS header in both requests and responses.
- Configure CORS properly in Java/Spring, diagnose errors using DevTools, and test both success and failure scenarios.
- Avoid confusing CORS with authentication, authorization, or CSRF protection.

## 1. Why Do Browsers Need CORS?

Suppose a frontend application runs at `https://app.example.com`, while the REST API runs at `https://api.example.com`. These two addresses are **cross-origin** because their hostnames differ. An origin is defined by the tuple **scheme + host + port**: `http://localhost:5173` and `http://localhost:8080` are also different origins even though they run on the same machine.

The **Same-Origin Policy (SOP)** restricts JavaScript from one origin from reading data from another origin. **Cross-Origin Resource Sharing (CORS)** is the mechanism using HTTP headers by which an API server permits specific origins to read responses through a browser.

For example, the frontend calls:

```javascript
const response = await fetch("https://api.example.com/api/products");
const products = await response.json();
```

The API may receive the request and return `200 OK`, yet JavaScript still cannot read the JSON if the response lacks valid CORS headers. This is the core distinction: **whether a request can be sent and whether JavaScript may read the response are two separate questions**.

Browsers automatically enforce CORS for `fetch` and `XMLHttpRequest`. Tools such as `curl`, Postman, and most Java HTTP clients do not enforce the browser's response-reading policy. Therefore, "it works in Postman" does not prove the frontend can call it.

## 2. Simple Requests: No Prior OPTIONS Request

"**Simple request**" is a widely used term in CORS documentation; in the Fetch algorithm, the corresponding conditions closely align with **CORS-safelisted** criteria. When a request satisfies these conditions, the browser can send the **main request directly**, without asking the server beforehand via a preflight.

Common key conditions:

| Component | Typical Condition to Avoid Preflight |
| --- | --- |
| HTTP method | `GET`, `HEAD`, or `POST` |
| Application-set headers | Only headers in the CORS-safelisted request-header list, such as `Accept`, `Accept-Language`, `Content-Language`, `Content-Type`, and `Range` (single byte range) |
| `Content-Type` if set | Media type is `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain` |
| Other constraints | Header values must satisfy Fetch safety limits; certain uses of upload listeners/streams can also trigger a preflight |

This is a **practical rule**, not a name-only check. For example, safelisted headers still have value and length constraints; headers automatically added by the browser such as `Origin` do not by themselves trigger a preflight.

### Example GET Without Preflight

```javascript
const result = await fetch("https://api.example.com/api/products", {
  method: "GET",
  headers: { Accept: "application/json" }
});
console.log(await result.json());
```

Typical HTTP exchange:

```http
GET /api/products HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin

[{"id":1,"name":"Keyboard"}]
```

The server permits this origin via `Access-Control-Allow-Origin`, so JavaScript can read the response. If that header is omitted, **the `GET` can still reach the server and be processed**, but the browser blocks JavaScript from reading the response and `fetch` typically rejects with `TypeError: Failed to fetch`.

### Example POST That Can Still Be a Simple Request

```javascript
await fetch("https://api.example.com/api/feedback", {
  method: "POST",
  headers: { "Content-Type": "text/plain" },
  body: "Useful documentation"
});
```

A `POST` with `text/plain` and no unsafe headers typically does not require a preflight. Conversely, changing `Content-Type` to `application/json` triggers a preflight. **Do not disguise JSON as `text/plain` just to avoid a preflight**: the server may reject it with `415 Unsupported Media Type`, and declaring the right media type matters far more than saving one `OPTIONS` round trip.

> **Remember:** "Simple" only means *no preflight*; it does **not** mean the response is always readable, needs no authentication, or cannot cause data mutations.

## 3. When Is a Preflight Request Needed?

When a request falls outside the safelisted criteria, the browser typically sends an `OPTIONS` request to ask the server first:

- `POST` or `PUT` with `Content-Type: application/json`.
- `GET` with `Authorization: Bearer ...`.
- Requests with custom headers such as `X-Request-Id`.
- Methods such as `PUT`, `PATCH`, or `DELETE`, even without a body.

A preflight is **generated automatically by the browser**, not an `OPTIONS` call that developers manually issue with `fetch`.

### Flow of a JSON POST with a Bearer Token

Frontend:

```javascript
const response = await fetch("https://api.example.com/api/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    Authorization: "Bearer <access-token>"
  },
  body: JSON.stringify({ productId: 42, quantity: 2 })
});

if (!response.ok) throw new Error("HTTP " + response.status);
const order = await response.json();
```

**Step 1 — the browser sends a preflight:**

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Three key headers:

- `Origin`: the origin requesting API access.
- `Access-Control-Request-Method`: the method the **actual request** intends to use; here `POST`.
- `Access-Control-Request-Headers`: the list of non-safelisted headers the actual request plans to send; names are typically lowercased.

**Step 2 — the API approves the preflight request:**

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
```

`204` is a common success status; another `2xx` response can also be valid. The response body is not the focus of a preflight. The browser checks the allowed origin, method, and headers.

**Step 3 — only after a valid preflight is the actual request sent:**

```http
POST /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{"productId":42,"quantity":2}
```

**Step 4 — the actual response must also satisfy CORS:**

```http
HTTP/1.1 201 Created
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Location: /api/orders/9001

{"id":9001,"status":"CREATED"}
```

A successful preflight **does not replace** the CORS check on the `POST` response. If the actual response lacks an appropriate `Access-Control-Allow-Origin`, the browser still prevents JavaScript from reading the result even though the order may already have been created.

### Decision Flow

```mermaid
flowchart TD
    A["JavaScript calls a cross-origin API"] --> B{"Does the request require preflight?"}
    B -- "No" --> D["Send actual request"]
    B -- "Yes" --> C["Browser sends OPTIONS"]
    C --> E{"Preflight valid?"}
    E -- "No" --> F["Block actual request"]
    E -- "Yes" --> D
    D --> G{"Actual response satisfies CORS?"}
    G -- "Yes" --> H["JavaScript reads response"]
    G -- "No" --> I["JavaScript cannot read response"]
```

Preflights generally **do not carry cookies or the actual request's Bearer token**. Therefore, if middleware requires authentication on every `OPTIONS` request and returns `401` before CORS processing, the actual request will never be sent. Integrate CORS at the right position in the filter chain so preflights are evaluated independently of endpoint authentication.

## 4. Distinguishing CORS Headers

| Header | Where Does It Appear? | Purpose |
| --- | --- | --- |
| `Origin` | Actual request and preflight | Indicates the origin initiating the request |
| `Access-Control-Request-Method` | Preflight request | The HTTP method the actual request intends to use |
| `Access-Control-Request-Headers` | Preflight request | Headers the actual request wants to send |
| `Access-Control-Allow-Origin` | Preflight response and actual response | Which origin is permitted to read the response |
| `Access-Control-Allow-Methods` | Preflight response | Methods permitted in the preflight context |
| `Access-Control-Allow-Headers` | Preflight response | Permitted request headers |
| `Access-Control-Max-Age` | Preflight response | Duration (seconds) the browser may cache the preflight result |
| `Access-Control-Allow-Credentials` | CORS responses when using credentials | Allows the frontend to read responses in credentials mode |
| `Access-Control-Expose-Headers` | Actual response | Lets JavaScript read additional response headers beyond the defaults |

Two common points of confusion:

1. `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers` in the **preflight response** only allow the browser to **send the actual request** with that method/header. They do not replace controller business checks, authorization policies, or returning CORS headers on the actual response.
2. `Access-Control-Expose-Headers: X-Request-Id, Location` is used when the frontend wants to read those **response headers** via `response.headers.get(...)`. It does not grant permission for the frontend to **send the `X-Request-Id` request header**; that belongs to `Access-Control-Allow-Headers`.

### Origin Wildcard and Credentialed Requests

For public APIs, a response with `Access-Control-Allow-Origin: *` can generally be used for requests **without** credentials enabled. When the frontend uses `credentials: "include"` to send cookies cross-origin, the response requires:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

**Never combine `Access-Control-Allow-Origin: *` with requests using credentials mode `include`.** The allow-origin value must be a specific permitted origin and the response must include `Access-Control-Allow-Credentials: true`. If the server responds dynamically based on an allowlisted `Origin`, `Vary: Origin` ensures caches serve the right variant.

Example frontend using cookies:

```javascript
const profile = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
```

`credentials: "include"` **does not guarantee** cookies will be sent: `SameSite`/`Secure` attributes, third-party cookie policies, and the difference between *cross-origin* and *cross-site* still apply. Nor does CORS allow JavaScript to read `HttpOnly` cookies.

For preflight responses that vary by method or requested headers, consider `Vary: Access-Control-Request-Method, Access-Control-Request-Headers` at the HTTP cache/proxy layer. Never treat a client-supplied `Origin` as an unconditionally trusted value for sensitive decisions; validate against a server-side allowlist.

## 5. Configuring CORS in Java/Spring

Suppose the legitimate frontend is `https://app.example.com` and the backend exposes endpoints under `/api/**`. In Spring MVC, CORS can be configured by path:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class ApiCorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("https://app.example.com")
            .allowedMethods("GET", "POST", "PUT", "PATCH", "DELETE")
            .allowedHeaders("Authorization", "Content-Type", "X-Request-Id")
            .exposedHeaders("X-Request-Id", "Location")
            .allowCredentials(true)
            .maxAge(600);
    }
}
```

This example allows a single explicit origin; only applications authenticating via cookies need `allowCredentials(true)`. If the API does not use cookies or credentials mode `include` at all, omit that option. `exposedHeaders` is needed only when JavaScript actually reads those response headers.

When using **Spring Security**, integrate CORS into the security filter chain so preflights are processed before authentication/authorization logic:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .cors(Customizer.withDefaults())
        // Keep authentication, authorization, and CSRF mechanisms
        // appropriate for the application in real security configurations.
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .build();
}
```

This demonstrates **CORS integration**, not a complete security configuration to copy straight into production: an application must configure login or resource server support, public routes, authorization rules, and CSRF matching its actual token/cookie model. With Spring Security, `cors(Customizer.withDefaults())` can pick up Spring MVC's CORS configuration when declared appropriately in the same application.

**Common configuration mistakes:**

- Adding CORS headers only in controllers: `OPTIONS` can be blocked by filters before reaching controllers, and `401`/`403`/`500` responses may lack headers.
- Enabling `allowedOrigins("*")` together with `allowCredentials(true)`: an invalid configuration for credentialed CORS; use explicit origins instead.
- Allowing every origin, method, and header as a "quick fix": widens browser-based data exposure and can leak resources if authentication/authorization is weak.
- Mixing controller `@CrossOrigin` with global configuration without checking how policies combine: leads to unpredictable behavior.
- Allowing only `GET` while the frontend sends `POST`, or forgetting `Authorization`/`Content-Type` in allowed headers: preflight is rejected.

## 6. Testing and Diagnostics

### Testing Preflight with curl

```bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: authorization,content-type"
```

Verify a successful response has the right `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods` containing `POST`, and `Access-Control-Allow-Headers` permitting both `Authorization` and `Content-Type`. This command **simulates an HTTP preflight**; `curl` itself does not check or enforce CORS like a browser.

Next, use DevTools → **Network** and filter by `OPTIONS` / `Fetch/XHR` to inspect:

1. Does an `OPTIONS` request appear? If not, the request may be simple or the preflight result may be cached.
2. What status and allow headers does `OPTIONS` return? Is there a redirect, `401`, `403`, or a missing required header?
3. Does the actual request follow `OPTIONS`? If not, the failure occurred at the preflight stage.
4. If the actual request was sent yet the frontend still reports a CORS error, check whether the **actual response**—including error responses—contains `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials` (if needed).

| Symptom | Cause to Check |
| --- | --- |
| JSON `POST` never reaches controller; Network shows only `OPTIONS 401` | Security filter requires auth on preflight or CORS runs too late |
| `OPTIONS 204` followed by `POST 201`, yet `fetch` fails | `POST` response lacks or has wrong `Access-Control-Allow-Origin`; also check credentials |
| Plain `GET` works, `GET` with Bearer token fails | `Authorization` triggers preflight; API does not allow that header |
| Fails only when calling `credentials: "include"` | `Access-Control-Allow-Origin: *`, missing `Access-Control-Allow-Credentials: true`, or blocked cookies |
| Localhost works in Postman, fails in frontend | Postman does not enforce CORS; check the full origin including port |
| `OPTIONS` appears inconsistently | Preflight results can be cached separately, depending on `Access-Control-Max-Age` and browser limits |

### Testing with MockMvc

In a Spring application wired with MVC and Security configuration, a preflight test can be written as:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void preflightForOrderCreationIsAllowed() throws Exception {
    mockMvc.perform(options("/api/orders")
            .header("Origin", "https://app.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                    "authorization,content-type"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Access-Control-Allow-Origin", "https://app.example.com"))
        .andExpect(header().string(
            "Access-Control-Allow-Methods", "GET,POST,PUT,PATCH,DELETE"));
}
```

This is an illustrative test body: it requires `@Test`, an injected `mockMvc`, and an appropriate test context. Spring MVC normally returns `200` for a successful preflight; with other infrastructure, assert `2xx` per the actual contract instead of hardcoding a status. The `Access-Control-Allow-Methods` string also depends on configuration/serialization, so asserting it contains `POST` is safer than matching the entire string.

Add independent test cases:

- Non-allowlisted origins are rejected.
- `Access-Control-Request-Method: DELETE` is rejected if disallowed by the endpoint/policy.
- Unconfigured headers like `X-Admin-Override` are rejected.
- Actual requests returning `401`/`403` still carry appropriate CORS headers so valid-origin frontends can inspect the status.
- When using cookies, test the explicit origin, `Access-Control-Allow-Credentials: true`, and `SameSite`/`Secure` behavior in a real browser.

Do not rely solely on `MockMvc` unit tests: they verify backend HTTP configuration but **do not simulate browser security policies**. An integration test running the frontend on `http://localhost:5173` and the backend on `http://localhost:8080` in a real browser catches cookie, redirect, and proxy issues.

## 7. CORS Is Not Complete API Security

CORS determines **which origin's JavaScript can read a response** in a browser. It does not authenticate users, replace per-resource authorization, or prevent state-changing requests on its own. A simple `POST` can be sent before the browser evaluates CORS on the response, similar to cross-origin form submissions; therefore, backends must still protect sensitive operations against CSRF when using cookie authentication.

Non-browser clients can set an arbitrary `Origin` header or omit it altogether. Thus, **never use a CORS allowlist as a trust boundary in place of JWT/session validation, authorization, rate limiting, or CSRF controls**. Always enforce server-side permissions per resource and user; enable only truly required origins, never unconditionally reflect any `Origin`, and do not allow `Origin: null` without a clear justification.

A performance note: `Access-Control-Max-Age` reduces `OPTIONS` round trips, though browsers may cap the duration or evict entries early; preflight caching also differs from ordinary HTTP response caching. Never build system logic assuming "there is always exactly one `OPTIONS` before every `POST`." To reduce latency, prioritize accurate preflight configuration and sensible caching rather than sacrificing media types or security policies.

## 8. Hands-On Exercises

**Exercise 1 — Predict which requests need preflight.** Assume every call originates from `https://app.example.com` to `https://api.example.com`:

```javascript
// A
fetch("https://api.example.com/api/products");

// B
fetch("https://api.example.com/api/feedback", {
  method: "POST",
  headers: { "Content-Type": "text/plain" },
  body: "great"
});

// C
fetch("https://api.example.com/api/orders", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ quantity: 1 })
});

// D
fetch("https://api.example.com/api/me", {
  headers: { Authorization: "Bearer token" }
});
```

**Suggested answer:** A and B typically do not require preflight; C requires preflight due to `application/json`, and D requires preflight due to `Authorization`. All four still require a valid CORS response for JavaScript to read the data. B may fail at the business layer if the endpoint does not accept `text/plain`.

**Exercise 2 — Implement and observe.** Create a frontend on port `5173` calling a Spring API on port `8080`. Allow only `http://localhost:5173`, `GET` and `POST`, and `Content-Type`/`Authorization` headers. Inspect Network for `GET` and JSON `POST`; record the method, `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`, and CORS headers on both responses. Then remove `Authorization` from the allowlist and verify whether the actual request is blocked before reaching the controller.

**Exercise 3 — Failure analysis.** The preflight returns `204` with appropriate headers, and the `POST` returns `201`, yet the frontend still receives `TypeError: Failed to fetch`. Identify what condition is missing on the **`POST` response**, inspect any error responses, and explain why data creation could occur even though JavaScript threw an error.

**Self-assessment criteria:** You can distinguish **preflight failure (actual request never sent)** from **actual-response CORS failure (actual request may have executed)**, and prove it using a Network trace and actual headers.

## Further Reading

- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#cors-protocol)
- [Spring Framework — CORS](https://docs.spring.io/spring-framework/reference/web/webmvc-cors.html)
