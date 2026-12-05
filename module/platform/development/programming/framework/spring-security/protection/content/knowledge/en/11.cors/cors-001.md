# How CORS Solves Cross-Origin Response Reading Permissions

## 1. The problem: the browser must decide who can read data

Suppose a user is logged into `https://bank.example` and simultaneously opens a page at `https://evil.example`. The second page can run JavaScript inside the same user's browser. If scripts from any arbitrary page were allowed to freely read HTTP responses from `https://bank.example`, they could steal account information that the user has access to.

The **Same-Origin Policy (SOP)** is the browser's default security boundary: JavaScript from one *origin* is generally not allowed to arbitrarily read response content belonging to another origin. **Cross-Origin Resource Sharing (CORS)** is a coordination protocol between the browser and the server to create a **controlled exception** to that boundary.

Example of a legitimate application:

- Frontend: `https://app.example`.
- Spring Boot API: `https://api.example`.
- Frontend calls `fetch("https://api.example/products")` to display the product list.

The two services are **cross-origin**, even though both belong to `example`. The API can explicitly allow the frontend's JavaScript to read the response by returning the appropriate CORS HTTP headers.

> Key takeaway: CORS determines **whether the browser hands over the response content to JavaScript on the calling origin**. CORS does not authenticate users, authorize resources, or block HTTP requests from reaching the server.

### How is an origin defined?

An *origin* consists of **scheme (protocol) + host + port**. Changing any component produces a different origin. The URL path does not participate in determining the origin.

| URL called from `https://app.example` | Same origin? | Reason |
| --- | --- | --- |
| `https://app.example/profile` | Yes | Same scheme, host, and default port 443 |
| `https://app.example:443/profile` | Yes | Port 443 is the default port for HTTPS |
| `http://app.example/profile` | No | Different scheme |
| `https://api.example/profile` | No | Different host |
| `https://app.example:8443/profile` | No | Different port |

**Cross-origin vs. cross-site:** `https://app.example` and `https://api.example` are typically *same-site* yet still *cross-origin*. This distinction matters when considering `SameSite` cookies: cookie rules and CORS rules are two separate mechanisms.

## 2. What does CORS control, and what does it not control?

A page can often **initiate** many cross-origin interactions (such as loading images, submitting HTML forms, or making certain `fetch` requests). However, SOP restricts the ability to **read** responses from JavaScript. Certain resource types like images, scripts, and stylesheets have their own embedding rules; the fact that they can load does not mean JavaScript can read all of their bytes.

Two questions must be kept separate:

1. **Is the request sent to the server?** This depends on the request type and preflight rules; many requests are still sent even if JavaScript is later prevented from reading the response.
2. **Can JavaScript read the response status, body, and headers?** The browser evaluates CORS and exposes only what is allowed.

For example: the API finishes processing `GET /balance` and returns HTTP 200, but without an appropriate `Access-Control-Allow-Origin`. In DevTools you may see the network request and response, while `fetch` in JavaScript throws a CORS error and cannot access the body for processing.

CORS is **not** a server-side firewall: `curl`, Postman, or a backend calling another backend does not automatically enforce SOP like a browser does. You must not rely on CORS to block forged clients, prevent CSRF, or protect an API from unauthorized access.

## 3. Basic flow: the server allows an origin to read the response

For a standard `GET` request, the browser can send the cross-origin request directly with an `Origin` header:

~~~http
GET /products HTTP/1.1
Host: api.example
Origin: https://app.example
Accept: application/json
~~~

The server checks whether that origin is on the allowlist. If it is, the server returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example
Vary: Origin

[{"id":1,"name":"Keyboard"}]
~~~

The browser compares `Origin` with `Access-Control-Allow-Origin`. Because the values match, JavaScript on `https://app.example` can read the response:

~~~javascript
const response = await fetch("https://api.example/products");
const products = await response.json();
console.log(products);
~~~

If the server returns `Access-Control-Allow-Origin: https://admin.example` or omits this header, the browser blocks JavaScript from reading the response. **The server may still have received, processed, and successfully responded to the request.**

~~~mermaid
sequenceDiagram
    participant JS as JavaScript at app.example
    participant Browser as Browser
    participant API as API at api.example
    JS->>Browser: fetch("/products" on api.example)
    Browser->>API: GET /products + Origin: https://app.example
    API-->>Browser: 200 + Access-Control-Allow-Origin
    alt Origin is allowed
        Browser-->>JS: Provides status, body, and readable headers
    else Missing or invalid CORS permissions
        Browser-->>JS: CORS error / fetch rejected
    end
~~~

`Access-Control-Allow-Origin: *` means the server allows any origin to read the response when the request **does not use cross-origin credentials mode**. The wildcard `*` cannot be used to grant permission for a `fetch` request with `credentials: "include"`.

The `Vary: Origin` header is necessary when the server chooses the `Access-Control-Allow-Origin` value based on each request's `Origin`: intermediate caches must know that the response depends on the origin so they do not mistakenly reuse a cached variant for another origin.

## 4. When does the browser send a preflight OPTIONS request?

Some cross-origin requests require checking permissions **before sending the main request**. The browser automatically sends a *preflight* request using the `OPTIONS` method. Typically, requests using methods other than simply-allowed `GET`, `HEAD`, or `POST`, or using headers outside the safelisted headers, require a preflight.

Common examples:

- `POST` with `Content-Type: application/json`.
- A request with an `Authorization` or `X-Request-Id` header set by JavaScript.
- `PUT` or `DELETE`.

A `GET` or `POST` request does **not automatically** require a preflight; this depends on the method, headers, and `Content-Type`. Under the relevant conditions, the safelisted `Content-Type` values are `application/x-www-form-urlencoded`, `multipart/form-data`, and `text/plain`.

Suppose the frontend is about to call:

~~~javascript
await fetch("https://api.example/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer <access-token>"
  },
  body: JSON.stringify({ productId: 1, quantity: 2 })
});
~~~

First, the browser asks the API:

~~~http
OPTIONS /orders HTTP/1.1
Host: api.example
Origin: https://app.example
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type
~~~

The API can respond with:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
~~~

If the permissions are valid, the browser then sends the actual `POST /orders` request. **The actual POST response still needs the appropriate CORS headers** for JavaScript to read it; success on `OPTIONS` does not replace permission to read the final response.

If the preflight is rejected (missing permission for the origin, method, or header), the browser **does not send the main request** in this flow. If the request does not require a preflight, the browser can send the main request and only afterward decide not to let JavaScript read the response.

`Access-Control-Max-Age` allows the browser to cache the preflight result within the browser's own limits. Therefore, you should not assume every API call will always trigger a new `OPTIONS` request.

## 5. CORS headers and their exact roles

| Header | Where it appears | Role |
| --- | --- | --- |
| `Origin` | Actual request and preflight | Declares the origin of the calling context |
| `Access-Control-Allow-Origin` | Response | Origin allowed to read, or `*` when valid |
| `Access-Control-Request-Method` | Preflight request | Asks the server if the upcoming method is allowed |
| `Access-Control-Request-Headers` | Preflight request | Asks the server if the upcoming request headers are allowed |
| `Access-Control-Allow-Methods` | Preflight response | Lists the methods allowed for the main request |
| `Access-Control-Allow-Headers` | Preflight response | Lists the request headers allowed to be used |
| `Access-Control-Allow-Credentials` | CORS response when credentials are needed | Allows the browser to expose the response of a request using credentials |
| `Access-Control-Max-Age` | Preflight response | Suggests how long to cache the preflight result |
| `Access-Control-Expose-Headers` | Actual response | Allows JavaScript to read additional response headers beyond the default group |
| `Vary: Origin` | Origin-dependent response | Helps caches separate variants by the Origin header |

You must distinguish between **allowing sending a request header** and **allowing reading a response header**:

- `Access-Control-Allow-Headers: Authorization` grants the frontend permission to **send** the `Authorization` header in the main request; it does not mean the frontend can read every response header.
- `Access-Control-Expose-Headers: X-Request-Id` grants the frontend permission to **read** the `X-Request-Id` response header via `response.headers.get("X-Request-Id")`. Some common response headers such as `Content-Type` are already readable by default via the CORS safelist.
- `Set-Cookie` is a forbidden response header for JavaScript; declaring `Access-Control-Expose-Headers` does not allow `fetch` to read `Set-Cookie`.

Note: HTTP header names are case-insensitive, but in examples the origin values must represent the exact origin you want to permit. `Access-Control-Allow-Origin` does not accept a comma-separated list as a mechanism for multiple origins; the server typically selects one valid origin to return for the corresponding request.

## 6. Reading responses when sending cookies or credentials

Suppose the frontend wants to read profile data from the API and send the appropriate cookies along with the request:

~~~javascript
const response = await fetch("https://api.example/me", {
  credentials: "include"
});
const profile = await response.json();
~~~

For the browser to expose the response to JavaScript, the API needs to return at least the corresponding headers:

~~~http
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Two common mistakes:

1. Using `Access-Control-Allow-Origin: *` with `credentials: "include"`. The browser does not accept this combination to expose the response.
2. Assuming `Access-Control-Allow-Credentials: true` causes cookies to be sent automatically. In reality, sending and storing cookies also depends on Fetch's `credentials` mode, cookie attributes, `SameSite`/`Secure` rules, and the browser's cookie policy.

For genuinely **cross-site** requests that require cookies, cookies generally must have `SameSite=None; Secure` (and may still be subject to third-party cookie restrictions). Cross-origin is **not necessarily** cross-site, so you cannot infer a `SameSite=None` requirement solely from differing subdomains.

Configure an explicit allowlist of trusted origins. Do not simply reflect any arbitrary `Origin` value while simultaneously enabling `Access-Control-Allow-Credentials: true`: doing so could allow untrusted sites to read sensitive data through a logged-in user's browser.

## 7. CORS, authentication, CSRF, and other defense layers

In Spring Security, CORS sits alongside HTTP defense layers such as CSRF, sessions, security headers, and CSP, but each mechanism answers **a different question**:

| Mechanism | Primary security question |
| --- | --- |
| CORS | Is JavaScript on another origin allowed to **read the response**? |
| Authentication | Who does this request represent? |
| Authorization | Is that identity allowed to access this resource or perform this operation? |
| CSRF protection | Did a state-changing request genuinely originate from a valid user interaction? |
| Cookie `SameSite` | Should the cookie be sent in the corresponding same-site/cross-site context? |
| CSP `connect-src` | Which destinations is JavaScript from this page itself allowed to open connections to? |

A cross-site form can trigger a state-changing operation under certain conditions, even when the originating page cannot read the response due to SOP/CORS. Therefore, **CORS does not replace CSRF protection**, especially for applications authenticated via session cookies. Conversely, an API requiring a bearer token must still authenticate and authorize the token on every request, even if the origin is allowed by CORS.

Every allowed origin is a place where JavaScript can read the data permitted by the current authentication credentials. Treat the allowlist as a trust decision, and review carefully when opening access to endpoints that return private information.

## 8. Relation to Spring Security Servlet and Reactive

In a Spring Security application, CORS rules must be processed early enough so that preflight `OPTIONS` requests are not rejected by authentication filters when the preflight request carries no normal login credentials.

For a **Servlet / Spring MVC** application, an illustrative configuration:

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
        http
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated());
        return http.build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example"));
        config.setAllowedMethods(List.of("GET", "POST"));
        config.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        config.setExposedHeaders(List.of("X-Request-Id"));
        config.setAllowCredentials(true);
        config.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }
}
~~~

This is an example configuring CORS permissions for `/api/**`, **not a complete authentication configuration**. You must configure login/token mechanisms, CSRF, and endpoint authorization appropriate for your application type. `setAllowedOrigins` is the allowlist of trusted origins; the methods and headers here are examples rather than mandatory values for every API. Only set `setAllowCredentials(true)` when the flow genuinely requires it.

For **Reactive / Spring WebFlux**, the goal is the same: configure CORS in the WebFlux/Spring Security WebFlux pipeline to handle preflights and attach headers to actual responses. However, you must use the corresponding reactive APIs (such as `CorsWebFilter` and the `UrlBasedCorsConfigurationSource` class from the reactive package), rather than bringing a Servlet filter directly into `SecurityWebFilterChain`.

In both platforms, avoid overlapping or inconsistent CORS declarations across controllers, security filters, gateways, and reverse proxies: returned headers can end up missing or duplicated, causing the browser to reject the response.

## 9. Diagnosing CORS errors by real-world symptoms

| Symptom | Cause to check | How to verify |
| --- | --- | --- |
| API returns 200 but `fetch` reports a CORS error | Response is missing or has wrong `Access-Control-Allow-Origin` | DevTools → Network → actual request → Response Headers |
| Only `POST application/json` or requests using `Authorization` fail | Preflight `OPTIONS` gets 401/403, or missing allowed method/header | Inspect OPTIONS request, `Access-Control-Request-*`, and response headers |
| Sending `credentials: "include"` but JS cannot read response | Server returns `Access-Control-Allow-Origin: *` or lacks `Access-Control-Allow-Credentials: true` | Inspect actual response; for preflighted requests check preflight too |
| CORS passes but server does not receive cookies | Cookie `SameSite`/`Secure`, Fetch credentials, cookie policy, domain/path | Inspect Request Headers and the Cookies tab in DevTools |
| `response.headers.get("X-Request-Id")` returns null | Custom response header is not exposed | Check `Access-Control-Expose-Headers` |
| Only certain origins or environments fail intermittently | Wrong allowlist, cache missing `Vary: Origin`, proxy modifying headers | Compare Origin, response headers, and gateway layer |
| JS cannot read 401/403/500 error body | Error response does not carry appropriate CORS headers | Inspect the response of the failed request itself |

You can inspect server responses from the command line:

~~~bash
curl -i -H "Origin: https://app.example" https://api.example/products
~~~

And simulate a preflight:

~~~bash
curl -i -X OPTIONS https://api.example/orders \
  -H "Origin: https://app.example" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: authorization, content-type"
~~~

The `curl` command is useful for seeing what headers the server returns, but `curl` **does not enforce browser CORS policy**. To confirm that JavaScript is allowed to read the response, test from the exact origin in a browser and check DevTools Console/Network. The `Origin` header can be spoofed by non-browser clients; the server must never treat that header alone as proof of user authentication.

## 10. Self-check questions

**Scenario A.** Frontend `https://shop.example` calls `https://api.example/catalog` using `GET`. The API succeeds and returns JSON, but without `Access-Control-Allow-Origin`. Can JavaScript read the JSON?

**Answer:** No. The network request may have succeeded, but the browser does not grant JavaScript permission to read the cross-origin response.

**Scenario B.** Frontend sends a JSON `POST` with `Authorization`. The server allows the origin on the POST response but rejects `OPTIONS` with 401. Will the browser send the POST?

**Answer:** Normally no. The browser requires the preflight to succeed before sending the main request in this case. You need to configure CORS handling before preflight authentication and allow the appropriate method/headers.

**Scenario C.** The API has `Access-Control-Allow-Origin: *` and the frontend uses `credentials: "include"`. Is adding `Access-Control-Allow-Credentials: true` sufficient?

**Answer:** No. Responses using credentials require `Access-Control-Allow-Origin` to specify a trusted origin explicitly, along with `Access-Control-Allow-Credentials: true`. The actual cookie must also be accepted by the browser according to its own rules.

---

**Remember:** CORS is a mechanism where **the server declares permissions and the browser enforces cross-origin response reading permissions**. Distinguish actual requests from preflight requests, allowing request headers from exposing response headers, and CORS permissions from authentication, authorization, CSRF, and cookie policies.
