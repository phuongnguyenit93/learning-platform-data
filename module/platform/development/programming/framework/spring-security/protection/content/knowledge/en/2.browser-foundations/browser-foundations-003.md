# Same-Origin Policy and the Read Boundary

## Lesson Objectives

The **Same-Origin Policy (SOP)** is the foundational mechanism by which browsers restrict data reading and interaction between websites of different origins. This lesson belongs to the **Browser Foundations** chapter in the **SPRING_SECURITY_HTTP_PROTECTION** module: applying HTTP and browser protection layers with Spring Security, from CORS, CSRF, security headers, CSP, and HSTS to session protection and the HTTP firewall on both **Servlet** and **Reactive (WebFlux)**.

After completing this lesson, you can:

1. Identify the origin of a URL and distinguish **same-origin**, **cross-origin**, and **same-site**.
2. Explain SOP's read boundaries in **fetch/XHR**, **iframe DOM**, **Web Storage**, and **canvas**.
3. Distinguish **sending a request**, **embedding a resource**, **executing a script**, and **reading a response**.
4. Explain how **CORS** grants controlled read access, and why SOP/CORS alone do not prevent **CSRF** or **XSS**.
5. Apply this knowledge to Spring Security Servlet/WebFlux CORS configuration and error diagnosis, especially when the frontend and API have different origins.

## 1. The Security Problem: May One Website Read Another Website's Data?

A user is logged into **https://bank.example** and simultaneously visits an untrusted page **https://attacker.test**. If JavaScript on attacker.test could freely read account pages, API contents, or storage areas of bank.example, the user's private information would be exposed simply because both pages are open in the browser.

The **Same-Origin Policy** establishes boundaries between contexts of different origins. For attacker.test:

- Scripts cannot freely read the **DOM** of an iframe from bank.example.
- Scripts cannot read the **body of a fetch response** from bank.example without an appropriate permission mechanism such as CORS.
- Scripts cannot read **localStorage** of bank.example.
- However, the browser can still allow **initiating certain requests** or **embedding certain cross-origin resources**, depending on the operation type and relevant policies.

This is the core principle:

> **Forbidding JavaScript from reading cross-origin data does not mean every cross-origin request is prevented from being sent.**

Do not say "SOP blocks all access to other domains": that phrasing does not accurately describe browser behavior.

## 2. Identifying Origin: Scheme, Host, and Port

For regular HTTP/HTTPS addresses:

**Origin = (scheme, host, port)**

~~~text
https://app.example.com:8443/account?tab=profile#top
└─┬──┘  └──────┬──────┘ └┬─┘
scheme        host       port

Origin = https://app.example.com:8443
~~~

**Path, query, and fragment do not participate in origin comparison.** HTTP has default port 80 and HTTPS has default port 443; default ports are normalized.

Suppose a page is running at **https://app.example.com:443/dashboard**:

| Accessed URL | Same-origin? | Explanation |
| --- | --- | --- |
| https://app.example.com/api/me | Yes | Same scheme, host, and default HTTPS port 443. |
| https://APP.example.com:443/settings | Yes | HTTP/HTTPS host is normalized case-insensitively. |
| https://app.example.com:8443/api/me | No | Different port. |
| http://app.example.com/api/me | No | Different HTTP/HTTPS scheme. |
| https://api.example.com/api/me | No | Different host/subdomain. |
| https://example.com/api/me | No | Different host. |
| https://app.example.com.evil.test/api/me | No | This is a host under evil.test. |
| https://app.example.com/api/me?limit=2#result | Yes | Path, query, and fragment do not change the origin. |

In the browser:

~~~javascript
console.log(window.location.origin);
// Example: "https://app.example.com"

console.log(new URL("https://api.example.com/v1/users").origin);
// "https://api.example.com"

console.log(new URL("https://app.example.com:443/profile").origin);
// "https://app.example.com"
~~~

A domain name and an IP address may point to the same server yet remain two different hosts. **localhost**, **127.0.0.1**, and **[::1]** do not become same-origin merely because they refer to the same machine.

**Note on exceptions:** The tuple formula applies directly to regular HTTP/HTTPS origins. Some documents have an **opaque origin**, such as documents using data: URLs or certain sandboxed iframes. Such origins cannot be represented by the familiar HTTP/HTTPS tuple; the Origin header can sometimes carry the value **null**. Never trust Origin: null by default.

### 2.1. Origin Differs from Site

Under modern **schemeful same-site** policies, site is determined by scheme and registrable domain (based on the Public Suffix List) for regular domain hosts. Site does not use port as a boundary.

~~~text
https://app.example.com
https://api.example.com

=> Typically same-site: https://example.com
=> Cross-origin: different host app.example.com / api.example.com
~~~

Therefore **same-site does not mean same-origin**. **SameSite** cookie rules use site evaluation, while SOP and CORS evaluate origin. Two subdomains on the same site can still require CORS when the frontend reads JSON from the API.

## 3. Which Behaviors Does SOP Restrict?

Cross-origin operations generally fall into three groups, with different protection rules:

| Group | Examples | Typical outcome |
| --- | --- | --- |
| **Cross-origin reads** | fetch reading JSON; reading an iframe's DOM; reading canvas pixels; accessing another origin's storage | Restricted by SOP or corresponding rules unless a valid authorization mechanism exists. |
| **Cross-origin sends or writes** | Navigations; submitting HTML forms; certain HTTP requests | In many cases the request can be initiated; preflight, cookie, CSP, and server rules still apply. |
| **Cross-origin embeds** | Images, iframes, scripts, stylesheets, video | Can be loaded or rendered under specific rules; does not mean JavaScript can read all internal data. |

For example, a page can display an image from a CDN:

~~~html
<img src="https://cdn.example.net/logo.png" alt="Logo">
~~~

However, displaying the image does not automatically allow JavaScript to read that image's pixels from a canvas.

A page can also embed an iframe from another website if the target website allows it, yet the parent page's code does not thereby gain permission to read the iframe's document.

### 3.1. Why Can a Request with Side Effects Still Be Sent?

Consider a form:

~~~html
<form action="https://bank.example/transfer" method="POST">
  <input type="hidden" name="amount" value="100">
  <input type="hidden" name="to" value="attacker">
  <button type="submit">Continue</button>
</form>
~~~

When the browser submits the form, the request is subject to the corresponding cookie, navigation, and security rules. If the authentication cookie is sent and the server lacks appropriate CSRF protection, the request can cause side effects even though code on the source website cannot read the response.

**SOP/CORS does not replace CSRF protection.** Restricting read access is a separate problem from verifying whether an action was authorized by the user.

## 4. SOP with fetch and XMLHttpRequest

Suppose the frontend is at **https://app.example.com** and the API is at **https://api.example.com**.

### 4.1. Same-Origin fetch

~~~javascript
const response = await fetch("/api/me");
if (!response.ok) throw new Error("HTTP " + response.status);
const profile = await response.json();
~~~

If this relative URL is on the same origin, the browser does not require CORS for JavaScript to read the response. Still, the server can return **401/403** due to authentication or authorization.

### 4.2. Cross-Origin fetch

~~~javascript
const response = await fetch("https://api.example.com/api/me");
const profile = await response.json();
~~~

In this case, JavaScript wants to read a cross-origin response; the browser checks the **CORS** policy. If the API does not allow the frontend's origin, the browser blocks code from reading the response body.

A request may appear in DevTools **Network** and be processed by the server before the browser reports a CORS error. In other cases, the actual request was never sent because the **preflight** failed. Inspect each stage rather than guessing from a single error message.

Suppose the server allows frontend **https://app.example.com**:

~~~http
GET /api/me HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
~~~

The response may include:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json

{"displayName":"Minh"}
~~~

The **Access-Control-Allow-Origin** header tells the browser which origin is allowed to read the CORS response. The **Origin** value contains only scheme, host, and port, with no path. The **Vary: Origin** header helps intermediate caches distinguish CORS responses when the server varies them by Origin.

A public API that does not need credentials can use wildcard CORS within reasonable bounds, but should not open read access for sensitive responses to every origin.

### 4.3. Preflight: OPTIONS Before the Actual Request

Some cross-origin requests force the browser to send an **OPTIONS preflight**. For example, a POST with Content-Type: application/json and custom header X-CSRF-TOKEN usually requires a preflight:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

An allowing response might be:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Content-Type, X-CSRF-TOKEN
Vary: Origin
~~~

Only after a valid preflight does the browser send the POST under CORS rules. Not every cross-origin request triggers a preflight; requests falling under the CORS safelist can be sent directly.

**Preflight is not user authentication.** It normally does not include session cookies. If a security filter requires a logged-in session before handling OPTIONS, the preflight may fail with 401/403.

### 4.4. Requests with Cookies/Sessions and Credentials

Cross-origin fetch with cookies usually requires an explicit credentials configuration:

~~~javascript
const response = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
const profile = await response.json();
~~~

Example response headers when the server allows reading with credentials:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Do not combine wildcard with credentials:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

Browsers reject wildcard Allow-Origin for CORS responses with credentials. You should also not reflect every client-sent Origin while enabling credentials: that policy can open read access for cookie-authenticated data to untrusted websites.

**credentials: "include" does not bypass cookie policy.** Cookies are sent only if they satisfy Domain, Path, Secure, SameSite, and browser restrictions. CORS grants permission to read the response, whereas cookies/sessions determine whether the request carries session data.

### 4.5. mode: "no-cors" Does Not Fix JSON Reading Errors

~~~javascript
const response = await fetch("https://api.example.com/api/me", {
  mode: "no-cors"
});

console.log(response.type);   // Usually "opaque"
console.log(response.status); // 0 for an opaque response
~~~

In this example context, no-cors restricts which requests can be sent and the response is typically an **opaque response**. JavaScript cannot read the JSON body or the actual HTTP status from an opaque response.

If you truly want the frontend to read cross-origin API data, you need **proper CORS on the server** or a properly designed same-origin proxy architecture. Changing mode to no-cors to "turn off CORS" misses the point.

## 5. Iframes: Embeddable Yet DOM Unreadable

Suppose page **https://app.example.com** embeds an iframe:

~~~html
<iframe id="report" src="https://reports.example.net/summary"></iframe>
~~~

If the target page allows embedding, the iframe can be displayed. However, JavaScript on the parent page cannot freely read the DOM of a cross-origin iframe:

~~~javascript
const frame = document.getElementById("report");

try {
  console.log(frame.contentWindow.document.body.innerText);
} catch (error) {
  console.error(error.name); // Usually "SecurityError"
}
~~~

SOP also restricts DOM access in the reverse direction from the iframe to the parent page. Some limited operations on a cross-origin window may still be allowed; do not equate "cannot read DOM" with "cannot communicate".

### 5.1. Controlling Embedding with Security Headers

Applications with sensitive admin pages usually do not want to be embedded in iframes by external websites. The server can send:

~~~http
Content-Security-Policy: frame-ancestors 'self'
X-Frame-Options: SAMEORIGIN
~~~

**frame-ancestors** in CSP decides which ancestors may embed the page; **X-Frame-Options** is an older mechanism with more limited expressiveness. They defend against scenarios like **clickjacking** by restricting embedding.

SOP and frame-ancestors address two distinct questions: **once embedded, can the DOM be read?** and **is embedding the page allowed?**.

### 5.2. postMessage for Controlled Information Exchange

If a parent page and a cross-origin iframe need to exchange data legitimately, **window.postMessage** can be used.

Sender inside the iframe at **https://reports.example.net**:

~~~javascript
window.parent.postMessage(
  { type: "REPORT_READY", reportId: "r42" },
  "https://app.example.com"
);
~~~

Receiver at **https://app.example.com**:

~~~javascript
const expectedOrigin = "https://reports.example.net";
const reportFrame = document.getElementById("report");

window.addEventListener("message", (event) => {
  if (event.origin !== expectedOrigin) return;
  if (event.source !== reportFrame.contentWindow) return;

  const data = event.data;
  if (!data || data.type !== "REPORT_READY") return;
  if (typeof data.reportId !== "string") return;

  console.log("Report ready:", data.reportId);
});
~~~

Validate **event.origin**, **event.source** where appropriate, and the payload structure. The sender should specify an exact **targetOrigin** instead of an asterisk when sending sensitive data. **postMessage does not disable SOP**; it is a communication channel explicitly opted into by both sides.

## 6. SOP Boundaries in Canvas, Scripts, and Storage

### 6.1. Cross-Origin Images and Tainted Canvas

An image from a cross-origin CDN can be displayed; however, if JavaScript draws that image onto a canvas without appropriate CORS permission, the canvas becomes **tainted** and pixels cannot be read:

~~~javascript
const image = new Image();
image.src = "https://cdn.example.net/chart.png";

image.onload = () => {
  const canvas = document.createElement("canvas");
  canvas.width = image.naturalWidth;
  canvas.height = image.naturalHeight;

  const context = canvas.getContext("2d");
  context.drawImage(image, 0, 0);

  try {
    context.getImageData(0, 0, 1, 1);
  } catch (error) {
    console.error(error.name); // "SecurityError" if the canvas is tainted
  }
};
~~~

If pixel reading is legitimately needed, the source server must grant CORS permission and the client must load the image in an appropriate mode, such as setting **image.crossOrigin = "anonymous"** before assigning src. Displaying an image **does not imply permission to export the image or read its pixels**.

### 6.2. Scripts Loaded from Another Origin Run with the Embedding Page's Privileges

~~~html
<script src="https://cdn.example.net/widget.js"></script>
~~~

When allowed to load and execute, this script typically runs within the origin context of the embedding page. Therefore, choosing an external script URL is a **code execution trust decision**, not merely a file-loading decision. If the CDN is compromised by an attacker, malicious script can act with the privileges of the page that embedded it.

SOP **does not prevent XSS** once malicious code is already executing in a trusted origin. Handle untrusted data safely, configure an appropriate CSP, and consider **Subresource Integrity (SRI)** for third-party static resources.

### 6.3. Web Storage Differs from Cookies

**localStorage** is bound to origin, so scripts from **https://app.example.com** cannot read localStorage of **https://api.example.com**:

~~~javascript
// Reads the storage area of the current page's origin.
const token = localStorage.getItem("token");
~~~

**sessionStorage** also depends on the browsing context/tab in addition to origin.

**Cookies** follow their own rules: Domain, Path, Secure, SameSite, HttpOnly, and other attributes. A cookie with Domain=example.com may be eligible to be sent to multiple subdomains, yet **that does not grant permission to read localStorage or DOM across subdomains**. HttpOnly cookies cannot be read via document.cookie in normal contexts.

### 6.4. Opaque Origins and Sandboxed Iframes

A sandboxed iframe without allow-same-origin is typically assigned a distinct origin:

~~~html
<iframe
  src="/untrusted-preview"
  sandbox="allow-scripts"
  title="Preview">
</iframe>
~~~

Even though the URL has a path on the same host as the parent page, the sandboxed iframe can be treated as a different origin. Be careful with combining **allow-scripts** and **allow-same-origin** for untrusted same-origin content: that combination can weaken the intended sandbox boundary.

## 7. SOP, CORS, CSRF, and Other Defense Layers

Suppose an application uses:

~~~text
Frontend: https://app.example.com
API:      https://api.example.com

Same site (typically https://example.com), different origin.
~~~

| Mechanism | Primary purpose | Does not solve by itself |
| --- | --- | --- |
| **SOP** | Restricts cross-origin reading and interaction by browser code. | Does not block every request with side effects. |
| **CORS** | Server permits specific origins to read cross-origin responses. | Not authentication; does not prevent CSRF by itself. |
| **CSRF protection** | Verifies state-changing requests carry valid proof per application design. | Does not prevent XSS executing within a trusted origin. |
| **SameSite cookie** | Restricts cookies based on site context. | Does not mean same-origin or rule out attacks from same-site subdomains. |
| **CSP** | Restricts content sources and execution behavior, depending on directives. | Does not replace CORS or authorization. |
| **HSTS** | Directs browsers to use HTTPS for a host per known policy. | Does not make HTTP and HTTPS same-origin. |

CSRF scenario: an external website submits a POST form to an endpoint using a session cookie. SOP can stop external code from **reading the response**, yet the request can still reach the server if other rules allow it. If the server does not check CSRF, the endpoint can be at risk.

XSS scenario: malicious script running **inside the application's origin** can call APIs and read responses that the legitimate application is allowed to read. SOP does not distinguish "good" vs "bad" scripts within the same origin.

Another scenario: **WebSocket** does not use the fetch/XHR CORS model; the server must validate Origin alongside authentication and authorization in its own way. CORS for REST APIs does not automatically secure WebSockets.

## 8. Integrating CORS into Spring Security

Suppose the frontend is at **https://app.example.com** and the API is at **https://api.example.com**. The API uses cookies/sessions and must allow the frontend to read credentialed responses. The configuration below illustrates **how to handle SOP/CORS** while keeping default CSRF protection; a real system also needs a mechanism to issue CSRF tokens and appropriate session configuration.

### 8.1. Servlet: Spring Security 6.x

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
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(auth ->
                        auth.anyRequest().authenticated())
                // Default CSRF protection remains active.
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

**Notes:**

- Specify the origin as **https://app.example.com**, without adding a path like /dashboard because paths are not part of an origin.
- Register the policy for **/api/**; other URLs do not automatically receive the same CORS policy.
- Adjust the list of methods/headers to match the actual API. Do not open all origins arbitrarily.
- OPTIONS preflight requests typically have no cookies; ensure CORS handling runs before authentication steps that might reject the preflight.

### 8.2. Reactive: Spring WebFlux

In WebFlux, use the CORS source in the **org.springframework.web.cors.reactive** package:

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
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .cors(cors -> cors.configurationSource(corsConfigurationSource()))
                .authorizeExchange(auth ->
                        auth.anyExchange().authenticated())
                // Default CSRF protection remains active.
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

Choose only **Servlet or Reactive** configuration matching your application stack. Do not mix CorsConfigurationSource classes from the two stacks; valid CORS does not grant API usage if authentication, authorization, or CSRF validation fails.

### 8.3. Frontend POST with a Valid CSRF Token

~~~javascript
// Example: csrfToken has been validly issued by the application.
const response = await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ productId: 42 })
});
~~~

The snippet assumes **csrfToken** was issued via a legitimate mechanism, such as a protected JSON CSRF endpoint with appropriate CORS allowed. The server must bind and validate the token according to its actual CSRF protection mechanism.

The POST request typically triggers an OPTIONS preflight. If the preflight succeeds yet POST returns 403, inspect the **CSRF token**, session, and authorization; it is not automatically a CORS error.

## 9. Diagnosing Along the Exact Read Boundary

Test in **DevTools → Network** and **Console** using an authorized test environment.

### 9.1. Cross-Origin GET

~~~javascript
try {
  const r = await fetch("https://api.example.com/api/me");
  console.log(await r.json());
} catch (error) {
  console.error("Could not read response:", error);
}
~~~

Check in Network: was the GET sent? Did the server return a response? Does **Access-Control-Allow-Origin** match the page's actual Origin? Are there TLS/DNS network errors or redirects? Do not jump to conclusions solely from a Console message.

### 9.2. POST Preflight

~~~javascript
await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": "invalid-demo-token"
  },
  body: JSON.stringify({ productId: 42 })
});
~~~

The token above is intentionally invalid and for test environments only. Observe:

1. Does **OPTIONS** appear?
2. Does OPTIONS return appropriate CORS headers or fail with 401/403/redirect?
3. If OPTIONS succeeds, does the browser send **POST**?
4. If POST fails with 403, do the logs indicate CSRF or authorization?

### 9.3. HTTP Testing with curl

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Use **curl.exe** on PowerShell if needed to avoid PowerShell's curl alias. This command checks the headers advertised by the server; it **does not enforce SOP/CORS like a browser**.

### 9.4. Symptom Table

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Fetch reports CORS, yet Network shows GET 200. | Response is missing or has wrong Access-Control-Allow-Origin or credentials header. | Compare Origin and response headers. |
| OPTIONS gets 401/403. | CORS is processed after a security filter, or method/header is not allowed. | Check filter ordering and CORS configuration. |
| OPTIONS succeeds, yet POST gets 403. | Invalid CSRF token or authorization. | Inspect security logs, token, and session. |
| Cookie is not sent despite credentials: include. | Domain, Path, Secure, SameSite, or browser policies. | Inspect Cookies/Request Headers in DevTools. |
| Iframe renders, yet DOM access throws SecurityError. | SOP blocks cross-origin iframe reads. | Use postMessage if the two sides need to communicate. |
| Iframe is blocked from rendering. | CSP frame-ancestors, X-Frame-Options, or load error. | Inspect headers and Console. |
| Image renders, yet canvas throws SecurityError. | Canvas is tainted. | Check image CORS and image.crossOrigin. |
| API works with curl, yet fetch cannot read it. | curl is not constrained by SOP/CORS. | Test in a real browser. |

## 10. Common Security Misconceptions

| Misconception | Why is it wrong? |
| --- | --- |
| "CORS blocked it, so the server definitely never received the request." | A request not requiring preflight may already have been sent; only reading the response was blocked. |
| "Opening CORS to all origins will fix all 403 errors." | A 403 can come from CSRF, authorization, HTTP firewall, or other logic; opening read access indiscriminately creates risk. |
| "The Origin header proves the client is a trusted website." | Non-browser HTTP clients can set Origin themselves; authentication must be independent. |
| "Same-site is same-origin." | Different subdomains and ports can share a site while having different origins. |
| "no-cors lets fetch read JSON." | Opaque responses do not allow JavaScript to read the body in the normal way. |
| "SOP blocks all XSS." | Malicious scripts running in the same origin can have the same privileges as application scripts. |
| "SOP prevents CSRF by itself." | Certain cross-origin requests can still be sent and cause side effects. |
| "Being able to embed an iframe means being able to read its DOM." | Embedding policy is separate from cross-origin DOM read permissions. |
| "Enabling CORS for REST means WebSockets are secure." | WebSockets require their own Origin checks, authentication, and authorization mechanisms. |

## 11. Applied Scenarios

### Scenario A — Was the GET Sent?

A script from **https://attacker.test** uses fetch to call the profile API of **https://bank.example**. The API does not return matching CORS headers. Can you conclude the GET never reached the server?

**Answer:** No. The GET may have been sent and processed, while code on attacker.test was prevented from reading the response by CORS/SOP. Check Network and server logs.

### Scenario B — Two Subdomains on the Same Site

**https://app.example.com** calls **https://api.example.com**. Both URLs may be same-site. Can the frontend automatically read the API's JSON when the API has not configured CORS?

**Answer:** No. Different hosts mean different origins; same-site does not waive CORS requirements.

### Scenario C — Password Change Form

An external website submits a POST form to a password-change endpoint that uses a session cookie. CORS does not allow that website to read the response. Can CSRF protection be turned off?

**Answer:** No. SOP/CORS restricts read access; it does not guarantee requests have no side effects. The endpoint still needs CSRF protection, authentication, and authorization.

### Scenario D — Iframe Throws SecurityError

A page at **https://app.example.com** embeds iframe **https://reports.example.net**. Accessing **iframe.contentWindow.document** throws SecurityError. How should this be resolved?

**Answer:** This is SOP's cross-origin DOM restriction. If the two applications collaborate, use postMessage with a specific targetOrigin and validate event.origin/source/payload rather than trying to disable SOP.

### Scenario E — Canvas Fails to Read Image

A CDN image displays, yet after drawing it onto a canvas, **getImageData** or **toDataURL** throws SecurityError.

**Answer:** The canvas is tainted. To read pixels, the client must load the image in an appropriate CORS mode and the image server must grant appropriate CORS headers; this is not a broken img display issue.

### Scenario F — OPTIONS Passes, POST 403

OPTIONS returns 204 with valid CORS headers, yet a JSON POST with X-CSRF-TOKEN still gets 403.

**Answer:** Preflight only checks the CORS policy; the actual request can still fail due to CSRF token, session, or permissions. Inspect Spring Security logs and the token before modifying CORS policy.

### Scenario G — Compromised CDN Script

An authenticated application loads a script from an external CDN. The CDN serves malicious code. Does SOP prevent the malicious code from reading data that the authenticated page is allowed to read?

**Answer:** No. Embedded scripts can execute within the page's origin. Control sources with CSP, SRI where appropriate, and defend against XSS/script injection.

## 12. Takeaways

- **SOP restricts reading and interaction across origins**, but does not forbid every request or every form of cross-origin embedding.
- **Origin = scheme + host + port** for regular HTTP/HTTPS; path, query, and fragment do not participate. **Same-site does not mean same-origin.**
- **Fetch/XHR, iframe DOM, canvas, and Web Storage** each have specific read boundaries. Being able to display an image or submit a form does not mean JavaScript can read the data.
- **CORS** opens cross-origin response reading in a controlled manner; **no-cors does not enable reading JSON**.
- **CSRF tokens, authentication, authorization, SameSite cookies, CSP, HSTS, and session protection** complement SOP in Spring Security systems.
- When implementing on **Servlet or Reactive**, distinguish **preflight**, **CORS response**, **CSRF**, and **authorization** to fix the exact root cause.
