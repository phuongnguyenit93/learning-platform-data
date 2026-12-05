# Same-Origin, Cross-Origin, and Cross-Site Requests

## Lesson Objectives

In web security, an HTTP request is not described solely by its **method** and **URL**. The browser also evaluates the **context that initiated the request**: which page initiated it, which origin/site the target URL belongs to, and whether the request was made via fetch, a form, navigation, or an embedded resource. This information directly affects the **Same-Origin Policy (SOP)**, **CORS**, **SameSite** cookies, **CSRF**, and **Fetch Metadata** headers.

This lesson belongs to the **Browser Foundations** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. Learners apply this knowledge to HTTP and browser protection layers in **Spring Security**, including CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and sessions, on both **Servlet** and **Reactive (WebFlux)**.

After this lesson, you can:

1. Classify requests as **same-origin**, **cross-origin yet same-site**, or **cross-site** for regular HTTP/HTTPS URLs.
2. Explain why a request **was sent to the server** yet JavaScript **could not read the response**, or why a request was blocked at the **preflight** step.
3. Distinguish the conditions under which a browser **sends cookies** from the conditions under which **CORS allows reading the response**, and identify CSRF risks in each request type.
4. Analyze **Origin**, **Sec-Fetch-Site**, **Sec-Fetch-Mode**, and **Sec-Fetch-Dest** headers, along with missing-header cases and navigation requests.
5. Use DevTools and Spring Security Servlet/WebFlux configurations to test the three request groups, handle CORS, and preserve CSRF, authentication, and authorization checks.

## 1. Where Is a Request Evaluated From and To?

Suppose a user opens the page:

~~~text
Source page: https://app.example.com/dashboard
~~~

JavaScript on the page may call an API, the page may load an image, or the user may click a link. We then separate two parts:

- **Source/initiator**: the context initiating the request, usually the page or document running the code.
- **Target/destination**: the HTTP/HTTPS URL the browser is attempting to access.

Example:

~~~text
┌─────────────────────────────────┐
│ https://app.example.com         │
│ JavaScript / HTML / navigation  │
└───────────────┬─────────────────┘
                │
          Initiates request
                │
      ┌─────────┼────────────────────┐
      ▼         ▼                    ▼
  /api/me   https://api...      https://news...
  same-     cross-origin         cross-site
  origin    yet same-site       (if different site)
~~~

To determine the relationship, **compare origin first**, then **compare site**. However, not every request has a simple source page: a URL typed into the address bar, a bookmark, browser-initiated navigation, or a document with an opaque origin can have a special context. When analyzing, rely on actual request data rather than guessing from the server address.

## 2. Rules for Determining Origin and Site

### 2.1. Origin: Scheme + Host + Port

For regular HTTP/HTTPS:

**Origin = (scheme, host, port)**

~~~text
https://api.example.com:8443/orders?status=new#latest
^^^^^   ^^^^^^^^^^^^^^^ ^^^^
scheme        host        port

Origin: https://api.example.com:8443
~~~

**Path, query, and fragment** are not part of the origin. Default ports **80** for HTTP and **443** for HTTPS are normalized during comparison.

~~~text
https://app.example.com          = https://app.example.com:443
https://app.example.com          ≠ http://app.example.com
https://app.example.com          ≠ https://api.example.com
https://app.example.com          ≠ https://app.example.com:8443
~~~

HTTP/HTTPS host names are case-insensitive after normalization. **Two host names pointing to the same IP can still have different origins**. Similarly, localhost and 127.0.0.1 do not become a single host just because both refer to the local machine.

**SOP and CORS evaluate the origin boundary**. For reading cross-origin responses from JavaScript, the browser must apply CORS when the API or request type requires that mechanism.

### 2.2. Site: Scheme + Registrable Domain

Under modern **schemeful same-site** evaluation, for regular HTTP/HTTPS domains:

**Site = (scheme, registrable domain)**

The **registrable domain** is determined using the Public Suffix List, often expressed as **eTLD+1**. Port does not participate in site comparison; subdomains can differ while the site stays the same.

~~~text
https://app.example.com      → site https://example.com
https://api.example.com:8443 → site https://example.com
https://billing.example.net  → site https://example.net
http://app.example.com       → site http://example.com
~~~

For domains like **shop.example.co.uk**, the public suffix is **co.uk**, so the registrable domain is normally **example.co.uk**. Do not implement site calculation by "taking the last two labels of the hostname": that rule fails for many public suffixes and multi-tenant services.

For special hosts or IPs without a registrable domain, browsers apply appropriate host-based rules. In typical development examples, **http://localhost:3000** and **http://localhost:8080** are same-site yet cross-origin.

**Same-site is only an address relationship, not proof that two systems are equally trustworthy.** A subdomain operated by a partner or compromised by an attacker can be same-site with a sensitive API.

### 2.3. Three Important Request Categories

| Request type | Origin relationship | Site relationship | Meaning |
| --- | --- | --- | --- |
| **Same-origin** | Same scheme, host, port | Typically same-site | JavaScript typically does not need CORS to read responses of same-origin requests. |
| **Cross-origin, same-site** | Differs in at least one origin component | Same schemeful site | JavaScript needs CORS to read cross-origin responses; SameSite cookies can be sent in appropriate contexts. |
| **Cross-site** | Different origin for regular URLs | Different schemeful site | JavaScript needs CORS to read responses; SameSite cookies typically restrict many request types. |

This classification does not replace other policies: even a same-origin request can still be rejected by CSP, authorization checks, sessions, or CSRF.

### 2.4. Classification Table with a Fixed Source URL

Suppose the request is initiated from **https://app.example.com/dashboard**, default HTTPS port 443:

| Target URL | Conclusion | Reason |
| --- | --- | --- |
| https://app.example.com/api/me | **Same-origin** | Matching scheme, host, port. |
| https://app.example.com:443/api/me | **Same-origin** | 443 is the default HTTPS port. |
| https://app.example.com:8443/api/me | **Cross-origin, same-site** | Port differs; site ignores port. |
| https://api.example.com/orders | **Cross-origin, same-site** | Different subdomain, same scheme and registrable domain. |
| https://example.com/account | **Cross-origin, same-site** | Different host, yet same site https://example.com. |
| http://app.example.com/api/me | **Cross-site** | Scheme differs; schemeful site includes scheme. |
| https://app.example.net/api/me | **Cross-site** | Different registrable domain. |
| https://app.example.com.evil.test/api/me | **Cross-site** | The registrable domain is evil.test, not example.com. |
| https://app.example.com/profile?tab=1#top | **Same-origin** | Path, query, and fragment do not change the origin. |

With an SPA at **http://localhost:5173** and a Spring Boot API at **http://localhost:8080**, requests from the SPA to the API are **cross-origin, same-site**. That is why browsers can still display CORS errors even though both services run on the same machine.

## 3. Same Target URL, Different Request Types Behave Differently

Beyond the source–target relationship, **how the request is initiated** also determines security restrictions:

| Initiation method | Example | Can be sent cross-origin? | Can script read the response? |
| --- | --- | --- | --- |
| **fetch / XMLHttpRequest** | JavaScript fetching JSON API | Yes, depending on CORS mode, preflight, and other policies | Only when SOP/CORS or a corresponding permission mechanism is satisfied. |
| **HTML Form** | Form POST to an external URL | Generally can be sent per form and browser rules | The source script cannot automatically read the target page's response body. |
| **Top-level navigation** | Clicking a link, typing a URL | Generally can navigate per browser rules | The source page cannot read the cross-origin target page's DOM. |
| **Image/video/embedded resource** | img, video, stylesheet | Many types can load cross-origin | Being able to render does not mean being able to read every pixel/body. |
| **iframe** | Embedding a page from another host | Can embed if the target page and browser allow | Cross-origin iframe DOM reading is restricted by SOP. |
| **Script from CDN** | script src on another host | Can load/execute if policies permit | Embedded code typically runs in the **embedding** page's origin, so the script source must be trusted. |

A POST with side effects can **reach the server without letting the source website read the response**. This is the foundation explaining CSRF risk. Conversely, a fetch with a header outside the CORS safelist can be stopped at the **OPTIONS preflight**, in which case the actual POST was never sent.

### 3.1. Same-Origin Request

Source page **https://app.example.com** calls:

~~~javascript
const response = await fetch("/api/me");
if (!response.ok) {
  throw new Error("HTTP " + response.status);
}
const profile = await response.json();
~~~

The relative URL resolves to a same-origin URL (assuming the document's base URL was not altered). The browser does not require the API to advertise a CORS policy for JavaScript to read same-origin JSON.

Yet this request can still receive **401** (unauthenticated), **403** (insufficient permissions or CSRF on state-changing operations), **CSP connect-src** blocks, or other protections. Same-origin does not mean "always allowed".

### 3.2. Cross-Origin Yet Same-Site Request

Source page **https://app.example.com** calls:

~~~javascript
const response = await fetch("https://api.example.com/api/me");
const profile = await response.json();
~~~

Because the hosts differ, the request is **cross-origin**; JavaScript needs CORS to read the body. The two hosts may be **same-site**, yet a same-site relationship **does not unlock SOP**.

If the API only accepts session cookies, also check fetch's **credentials** option: fetch defaults to **same-origin**, so a cross-origin request does not automatically attach the API's cookies even when both hosts are same-site.

### 3.3. Cross-Site Request

Source page **https://app.example.com** calls:

~~~javascript
const response = await fetch("https://partner.example.net/api/public");
const data = await response.json();
~~~

This is **cross-site** because the registrable domains differ. JavaScript can still read the data if the API intentionally permits appropriate CORS, such as for public data. However, SameSite=Strict/Lax cookies of the target have cross-site restrictions; using credentials in a cross-site context requires considering cookies, fetch mode, and third-party policies.

Do not conclude "cross-site" means an API must always reject it. There are legitimate cross-site integrations: public data, federated login, or embedded widgets. What matters is explicitly deciding **which requests are allowed, with which credentials, and to perform which actions**.

## 4. Same-Origin Policy and CORS: Read Permission Differs from Send Permission

The **Same-Origin Policy (SOP)** restricts the ability of code from origin A to read and interact with data from origin B in the browser. **Cross-Origin Resource Sharing (CORS)** is how server B grants response read permission to appropriate origins when using APIs like fetch/XHR.

Consider the request:

~~~http
GET /api/catalog HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
~~~

To let JavaScript from app.example.com read JSON, the API may return:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json

{"products":[]}
~~~

Points to remember:

- The **Origin** header contains **scheme, host, port**, without path or query.
- If the server allows only certain origins, **Access-Control-Allow-Origin** must reflect that policy accurately.
- **Vary: Origin** is useful when CORS header contents depend on Origin and intermediate caches exist.
- Public APIs not using credentials may consider wildcard **Access-Control-Allow-Origin: *** within appropriate scope. APIs using session cookies should not open indiscriminately to all origins.
- CORS does not replace authentication and authorization. Non-browser HTTP clients like curl are not blocked by SOP/CORS from reading responses.

### 4.1. When Is a Preflight Needed?

Some cross-origin requests must go through an **OPTIONS preflight**. For instance, a frontend sending a JSON POST with an anti-CSRF header:

~~~javascript
// csrfToken was validly issued by the application through a separate flow.
await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ productId: 42 })
});
~~~

The browser typically sends:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

An allowing server may return:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Content-Type, X-CSRF-TOKEN
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Once the preflight is accepted by the browser, the actual POST is sent. The POST must still pass Spring Security's authentication, authorization, and CSRF validation.

**Preflight is not an authentication step** and typically carries no cookies/session. If middleware requires login before handling OPTIONS, legitimate requests can fail with CORS errors.

### 4.2. Not Every Cross-Origin POST Triggers a Preflight

An HTML form can submit a POST with a supported content type like **application/x-www-form-urlencoded** without triggering a CORS preflight like a JSON request with custom headers:

~~~html
<form action="https://api.example.com/transfer" method="POST">
  <input type="hidden" name="amount" value="100">
  <button type="submit">Submit</button>
</form>
~~~

In a test environment, this request can reach the server; whether cookies are attached depends on **SameSite** and other attributes. CORS is not a shield against CSRF. State-changing endpoints need proper CSRF checks, **even when cross-origin pages cannot read the response**.

### 4.3. mode: no-cors Is Not a Solution for Reading JSON

~~~javascript
const response = await fetch("https://api.example.com/api/catalog", {
  mode: "no-cors"
});

console.log(response.type);   // Usually "opaque"
console.log(response.status); // 0 for an opaque response
~~~

An opaque response does not give JavaScript access to the body or real HTTP status like a normal response. **no-cors does not disable SOP** and is not a valid way to read API data when the server lacks CORS configuration.

### 4.4. Redirects Can Change the Final Origin

A fetch may start at the same origin yet the server returns **302/307/308** redirecting to another origin. How the browser handles the redirect chain and final response can move the request across a CORS boundary; preflight and redirects also have their own conditions.

Example:

~~~text
https://app.example.com/api/report
    └─ HTTP 302 → https://reports.example.net/export
                         └─ final cross-origin response
~~~

When DevTools reports a CORS error, **inspect the entire redirect chain**, not only the first URL the application called. If a request with cookies/session is redirected to another host, check the new URL, cookie-sending policy, and risk of leaking tokens via URL parameters or headers.

### 4.5. CSP, Mixed Content, and Security Headers Can Still Block Requests

CORS is not the only policy affecting requests. For example:

- **Content-Security-Policy: connect-src** can restrict targets for fetch, XHR, WebSocket, or related connections.
- **Mixed Content** can cause browsers to block certain insecure requests from an HTTPS page to HTTP.
- **Content-Security-Policy: frame-ancestors** or **X-Frame-Options** can prevent embedding a page in an iframe, separate from DOM read permissions.
- **HSTS** helps browsers use HTTPS for hosts with a known policy, yet does not make HTTP and HTTPS the same origin.
- Some cross-origin resource policies like **Cross-Origin-Resource-Policy (CORP)** can restrict loading certain resources in no-cors mode, whereas **CORS** focuses on response access for relevant APIs.

Therefore, "blocked by browser" errors must be diagnosed using the **specific error message and actual HTTP headers**.

## 5. Cookies and Credentials: Being Able to Send Does Not Mean Being Able to Read the Response

The browser can automatically attach session cookies to requests when the target URL, cookie attributes, and initiating context match. However, **fetch credentials**, **SameSite cookies**, and **CORS** are three separate evaluation steps.

### 5.1. Cookies Are Selected by URL and Context

An example cookie created by **https://api.example.com**:

~~~http
Set-Cookie: __Host-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The browser evaluates:

| Condition | Impact |
| --- | --- |
| **Host-only / Domain** | Does the cookie apply to the target host? |
| **Path** | Does the target path match the cookie scope? |
| **Secure** | Does the URL use a channel considered secure under cookie policy? |
| **SameSite** | Is the request in a same-site or cross-site context? |
| **Expires/Max-Age** | Is the cookie still valid in the browser? |
| **Third-party cookie/partitioning** | Is the cookie blocked or partitioned in an embedded context? |
| **Credentials mode** | Does the fetch/XHR API allow sending credentials for this request? |

**HttpOnly does not forbid the browser from sending cookies**: it prevents normal JavaScript from reading the cookie value via document.cookie. An HttpOnly session cookie can still be sent by the browser when conditions match; that is also why HttpOnly does not prevent CSRF by itself.

Cookies **are not scoped by port** like origins. A cookie for localhost can be sent to different ports on localhost if other conditions match, while those two URLs remain cross-origin.

### 5.2. fetch credentials = same-origin, include, and omit

| Option | Behavior for requests made by fetch |
| --- | --- |
| **same-origin** (default) | Sends credentials for same-origin requests when applicable; does not automatically send credentials cross-origin. |
| **include** | Allows sending credentials even on cross-origin requests, while still obeying cookie and browser policies. |
| **omit** | Does not send request credentials; also does not process Set-Cookie via the normal fetch credentials flow. |

Example **https://app.example.com** calling **https://api.example.com**:

~~~javascript
// Cross-origin: by default does not include API cookies in fetch.
await fetch("https://api.example.com/api/me");

// Requests the browser to send cookies if other conditions allow.
await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

For credentialed CORS responses, the server needs to allow the specific origin:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

**Do not use** the combination of wildcard Allow-Origin and Allow-Credentials true. The browser will not let JavaScript read a credentialed CORS response with a wildcard origin.

Even with credentials: include set, **SameSite=Strict/Lax** cookies can still be withheld in cross-site contexts and third-party cookies can be blocked. Nor is CORS the sole condition determining whether a cookie from a Set-Cookie response is stored.

### 5.3. SameSite by Request Type

Suppose a valid cookie for **https://bank.example** is stored; a cross-site page **https://outside.test** initiates requests. The table below describes typical behavior when all other cookie conditions hold:

| Cross-site action | SameSite=Strict | SameSite=Lax | SameSite=None; Secure |
| --- | --- | --- | --- |
| User clicks a **top-level GET navigation** link | Usually not sent | Usually sent | Can be sent |
| **POST** form from another site | Not sent | Usually not sent with explicit Lax | Can be sent |
| Embedding **img** from the target site | Not sent | Not sent | Can be sent |
| Cross-site **fetch** with credentials: include | Not sent | Not sent | Can be sent |

For cookies without a declared SameSite attribute, some browsers apply a Lax-like default and may have compatibility exceptions for newly created cookies; do not rely on such exceptions in security design. SameSite=None does not bypass third-party cookie blocking policies.

In particular, **iframe contexts** can involve the top-level page's site and ancestors, so do not evaluate SameSite using only the two URLs inside the iframe. An iframe of app.example.com embedded at outside.test can be subject to cross-site rules when the iframe calls an API on the same registrable domain.

### 5.4. Authorization Added by JavaScript Differs from Automatically Sent Cookies

~~~javascript
const accessToken = getTokenFromApplication();

await fetch("https://api.example.com/api/me", {
  headers: {
    Authorization: "Bearer " + accessToken
  }
});
~~~

**getTokenFromApplication()** is an illustrative helper, not a built-in API. The browser **does not automatically pull a Bearer token from localStorage** and attach it to the Authorization header for every request. The application must actively perform that step.

Meanwhile, session cookies can be automatically sent by the browser on matching requests. This difference significantly affects **CSRF** analysis. However, **HTTP authentication** or **TLS client certificates** can be credentials automatically used by the browser in certain contexts; do not conclude that a system not using cookies definitely has no requests carrying automatic credentials.

## 6. Origin and Fetch Metadata Headers: What Does the Server See?

Browsers can send several headers that help the server understand request context. Two useful groups are **Origin** and **Sec-Fetch-***.

### 6.1. Origin Indicates a Source Origin, Yet Can Be Absent

Example cross-origin request from frontend:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Content-Type: application/json
~~~

The **Origin** header usually appears in CORS requests and many POST requests, yet **is not guaranteed to be present on every GET, navigation, or resource type**. Some requests can carry **Origin: null**, such as opaque-origin contexts.

Servers should not validate the request source with a check like:

~~~text
Origin contains string "example.com" → trusted
~~~

Because **https://example.com.evil.test** also contains that string. When verifying allowed origins, match the **exact origin value with explicitly defined scheme/host/port** against the designed policy.

**The Origin header is not proof that the caller is logged in**. Non-browser HTTP clients can set the Origin header themselves. Therefore CORS and Origin validation do not replace authentication, authorization, or business checks.

### 6.2. Sec-Fetch-Site: Relationship of Source to Target

Modern browsers typically send the **Sec-Fetch-Site** header:

| Value | Typical interpretation |
| --- | --- |
| **same-origin** | Request was initiated in a context with the same origin as the target. |
| **same-site** | Different origin, yet same site as the target. |
| **cross-site** | Initiating context and target belong to different sites. |
| **none** | No regular initiating site, such as user-initiated direct navigation. |

Example request from page **https://app.example.com** to API **https://api.example.com**:

~~~http
GET /api/me HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Sec-Fetch-Site: same-site
Sec-Fetch-Mode: cors
Sec-Fetch-Dest: empty
~~~

This is **cross-origin yet same-site**, not same-origin. **Sec-Fetch-Site** represents the relationship of the request context; **Origin** is the source origin when sent. Not every request includes both headers.

### 6.3. Sec-Fetch-Mode, Sec-Fetch-Dest, and Sec-Fetch-User

| Header | Example values | General meaning |
| --- | --- | --- |
| **Sec-Fetch-Mode** | cors, no-cors, navigate, same-origin | Which mode the browser is using to initiate the request. |
| **Sec-Fetch-Dest** | empty, document, image, script, iframe | Resource/destination type the request targets. |
| **Sec-Fetch-User** | ?1 | Appears in some user-activated navigations; not present on every request. |

Comparing two contexts hitting the same endpoint:

~~~http
GET /dashboard HTTP/1.1
Host: app.example.com
Sec-Fetch-Site: none
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
Sec-Fetch-User: ?1
~~~

~~~http
GET /api/me HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Sec-Fetch-Site: same-site
Sec-Fetch-Mode: cors
Sec-Fetch-Dest: empty
~~~

The values above are **examples**; there is no guarantee every browser version always sends all headers identically.

**Sec-Fetch-Site: none does not mean the request is unconditionally trusted**: it is an initiation context, typically associated with user actions like typing a URL or using a bookmark. It does not prove the user is logged in or that the request is authorized to modify data.

### 6.4. Fetch Metadata as an Additional Layer Against Unintended Requests

A server can use Fetch Metadata to implement a **resource isolation policy**: restricting unwanted cross-site requests to internal endpoints while allowing designed navigation patterns or public resources.

A conceptual policy:

~~~text
If a request reaches a sensitive endpoint:
  - Authenticate the user and check endpoint authorization.
  - Validate the CSRF token for session-based state-changing operations.
  - If Fetch Metadata is present, optionally reject unsupported
    cross-site requests.
  - If headers are absent, apply an explicitly designed fallback policy.
  - Allow legitimate exceptions for approved navigations or integrations.
~~~

Do not mechanically enforce "allow only same-site" because:

- **Same-site subdomains can be untrusted**, so same-site does not prove a request is safe.
- Many legitimate flows are **cross-site**, such as federated login, links from email, or public resources.
- Some clients/browsers omit Fetch Metadata; non-browser clients can spoof headers.
- These headers do not replace **CSRF tokens, authentication, or authorization**.

For requests following a redirect chain, Fetch Metadata context can reflect the sites involved; when inspecting redirects, look at the **actual header values** rather than inferring solely from the final URL.

## 7. CSRF: Risk from Browsers Automatically Sending Cookies

Another website can attempt to make a logged-in user perform an unintended action:

~~~text
Logged-in user: https://bank.example
Attacker-controlled page: https://outside.test
State-changing API: https://bank.example/transfer
~~~

If the session cookie is eligible to be sent and the endpoint relies solely on the cookie to accept the action, the request can cause side effects even though outside.test is not granted CORS permission to read the response.

Each defense layer has a distinct role:

| Mechanism | Role in example |
| --- | --- |
| **SOP** | Restricts external page from reading DOM/responses from bank.example. |
| **CORS** | Bank decides which origins may read API responses in JavaScript. |
| **SameSite cookie** | Reduces likelihood of cookies being sent in many cross-site requests. |
| **CSRF token** | Server verifies proof that a state-changing request originated legitimately per application design. |
| **Authentication/authorization** | Server validates session and permission to perform the action. |
| **Origin/Referer/Fetch Metadata** | Can provide additional signals about request source/context. |

**A same-site yet cross-origin request can also be untrusted**. For instance, a compromised subdomain **https://untrusted.example.com** is still typically same-site with **https://api.example.com**. If the server relies only on SameSite or Sec-Fetch-Site: same-site and drops CSRF protection, risk remains.

Conversely, for requests coming from code running in the same origin due to **XSS**, SOP also does not stop malicious scripts from using the page's privileges. Proper CSP, XSS defenses, and input/output protections are required separately.

### 7.1. GET Must Be Safe from Side Effects

**SameSite=Lax** cookies are typically sent when a user performs a top-level GET navigation from another website. Therefore, an endpoint performing a dangerous action over GET can be triggered via an external link.

Use GET/HEAD for read operations and appropriate HTTP methods for state changes, combined with CSRF tokens when using cookies/sessions. Merely switching POST to GET to "avoid CSRF" is a design flaw.

## 8. Spring Security Scenario: Frontend and API on Different Origins

Suppose:

~~~text
Frontend: https://app.example.com
API:      https://api.example.com
Session:  host-only cookie of api.example.com
Endpoint scope: /api/**
~~~

Requests from frontend to API are **cross-origin, same-site**. We simultaneously need:

1. To allow the exact frontend origin to read API responses via **CORS**.
2. To let the browser send cookies when URL, SameSite, and fetch credentials match.
3. To require the API to enforce **authentication, authorization**, and **CSRF protection** for state-changing operations.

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
                // Keep default CSRF protection when using cookies/sessions.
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

This CORS policy **applies only to /api/**. The list of allowed methods/headers must reflect real needs; GET/POST here are just examples. CORS must be processed before steps that could reject OPTIONS preflight, since preflight usually carries no cookies.

**Do not disable CSRF just to stop POST 403 errors** when the application uses session cookies. Instead, design how the frontend receives and sends valid tokens.

### 8.2. Reactive: Spring WebFlux

On the Reactive stack, use **ServerHttpSecurity** and the CORS classes in **org.springframework.web.cors.reactive**:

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
                // Keep default CSRF protection with WebSession/cookies.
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

**Do not mix** Servlet and WebFlux CorsConfigurationSource classes. The two examples are used separately depending on stack; the browser's origin/site determination does not change with the backend.

For POST requests with a CSRF token, Spring Security also requires configuring token issuance, cookies/sessions, and related parts according to your actual application. The code snippets above illustrate CORS handling, **not a complete authentication and token-issuance configuration**.

### 8.3. Sending POST Through the Browser from an SPA

~~~javascript
// The csrfToken value must be validly issued by the application.
const response = await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ productId: 42 })
});

if (!response.ok) {
  throw new Error("Request failed: HTTP " + response.status);
}
~~~

In practice, an appropriate mechanism to issue and refresh CSRF tokens is required. Even when OPTIONS preflight succeeds, POST can still receive 401/403 if the session, CSRF token, or permissions are invalid.

## 9. Testing the Three Request Types in the Browser

A reliable testing procedure must observe **both request and response** in DevTools, distinguishing whether the browser sent the request and whether JavaScript could read the data.

### 9.1. Preparing Three Test Targets

Example in an authorized development environment:

| Case | Source page | Target API | Relationship |
| --- | --- | --- | --- |
| A | https://app.example.com | https://app.example.com/api/me | Same-origin |
| B | https://app.example.com | https://api.example.com/api/me | Cross-origin, same-site |
| C | https://app.example.com | https://partner.example.net/api/me | Cross-site |

You can use test hosts you control; the URLs in the table are **illustrative addresses**, not endpoints guaranteed to exist.

### 9.2. Testing fetch GET

In the source page's Console:

~~~javascript
async function probe(url) {
  try {
    const response = await fetch(url, { credentials: "include" });
    console.log(url, response.status, await response.text());
  } catch (error) {
    console.error(url, error);
  }
}

await probe("/api/me");
await probe("https://api.example.com/api/me");
await probe("https://partner.example.net/api/me");
~~~

**Do not use credentials: include carelessly with sensitive data at origins outside your trust boundary**. This is an illustration for test environments; in real applications send credentials only to permitted endpoints.

Observe:

- Are **Sec-Fetch-Site** and **Origin** headers present?
- How does Network display the request, response, and redirects?
- Are cookies sent with each request?
- Does the response have appropriate CORS headers for JavaScript to read?
- Was the request rejected with 401/403 by the application or blocked by the browser before reading?

### 9.3. Testing POST with Preflight

In a test environment with an API and account you are authorized to use:

~~~javascript
// Use a valid test token if you want to test the success flow.
await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": "invalid-token-for-negative-test"
  },
  body: JSON.stringify({ productId: 42 })
});
~~~

The token above is **intentionally invalid** to observe the CSRF error once OPTIONS succeeds. Run only against test endpoints without unintended side effects. Check in Network: how **OPTIONS** is answered, whether **POST** is sent, and if POST gets 403 whether it is due to CSRF or authorization.

### 9.4. Reading Preflight Headers with curl

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

The curl command helps inspect the HTTP response and headers advertised by the server; it **does not enforce SOP/CORS** like a browser. On PowerShell, use **curl.exe** to avoid the curl alias if present. Also test a disallowed origin in the test environment to verify the server does not grant CORS arbitrarily.

### 9.5. Diagnostic Matrix

| Symptom | Cause to check | Resolution approach |
| --- | --- | --- |
| Same-origin GET returns 401. | Missing session/token or expired session. | Check cookie/Authorization and authentication configuration. |
| Cross-origin fetch reports CORS error despite Network showing GET 200. | Response does not grant read access to Origin or credentials mismatch. | Check Allow-Origin, Allow-Credentials, Vary. |
| OPTIONS returns 401/403. | CORS processed after a filter blocking preflight, or method/header not allowed. | Check CORS configuration and filter ordering. |
| OPTIONS passes, POST returns 403. | Invalid CSRF token or missing permissions. | Check CSRF and authorization logs; do not open CORS indiscriminately. |
| Cookie missing in same-site cross-origin fetch. | Default same-origin credentials or cookie mismatch. | Check credentials: include and Domain/Path/Secure/SameSite. |
| Cross-site fetch carries no cookie despite include. | SameSite Strict/Lax or third-party cookie policy. | Check request context, cookie attributes, and browser. |
| API works in curl, yet fetch is blocked. | curl does not enforce SOP/CORS like a browser. | Use Network/Console and actual CORS headers. |
| HTTPS request fails before CORS when going to HTTP. | Mixed Content, TLS, or redirect. | Check URL, HTTPS policies, and entire redirect chain. |
| Can the app read an iframe? | Depends on origin and sandbox; cross-origin restricts DOM. | Use postMessage with origin checks when communication is needed. |
| Sec-Fetch-Site is same-site, yet request is untrusted. | Source may be a compromised/controlled subdomain. | Enforce CSRF protection, authorization, and explicit origin allowlist. |

## 10. Classification and Troubleshooting Exercises

### Scenario 1 — Different Path

Source page **https://app.example.com/cart** calls **https://app.example.com/api/orders**. Is this same-origin or cross-origin? Does the browser require CORS for the script to read JSON?

**Answer:** Same-origin, because only the path differs; CORS is not needed just to read same-origin responses. The request still requires permissions and CSRF where appropriate.

### Scenario 2 — Different Port

SPA **http://localhost:3000** calls Spring API **http://localhost:8080**. Are the two URLs same-site or same-origin?

**Answer:** In a standard HTTP localhost context, they are **same-site** yet **cross-origin** due to different ports. Cross-origin fetch wanting to read JSON needs CORS; fetch's default credentials mode does not automatically send API cookies.

### Scenario 3 — Two Subdomains

Frontend **https://app.example.com** calls **https://api.example.com**. The API uses a host-only HttpOnly cookie with SameSite=Strict. Can the cookie be sent?

**Answer:** Yes, if the context is same-site, the target URL matches the cookie, and the frontend sets credentials: include. HttpOnly does not stop the browser from sending cookies, yet cross-origin fetch still needs CORS for JavaScript to read the response.

### Scenario 4 — Switching HTTPS to HTTP

Page **https://app.example.com** requests **http://app.example.com/api/me**. Are the two URLs same-site under schemeful same-site? What kind of blocking besides CORS might the request encounter?

**Answer:** No; different schemes make it **cross-site** and cross-origin. The browser may also apply **Mixed Content** or HTTPS-upgrade/HSTS policies; inspect the actual URL.

### Scenario 5 — Form POST Without JavaScript

A cross-site website submits a POST form to a state-changing endpoint that uses a session cookie. The server's CORS does not allow the external site. Can you conclude the request cannot reach the server?

**Answer:** No. Form POST can be sent via standard form submission without needing a CORS preflight like certain JSON fetches. Whether cookies accompany it depends on SameSite and other conditions; the server must have CSRF defense.

### Scenario 6 — Sec-Fetch-Site: same-site

A request arrives at **https://api.example.com** carrying **Sec-Fetch-Site: same-site** and **Origin: https://blog.example.com**. Can CSRF token validation be skipped?

**Answer:** No. The blog may be a third-party or compromised subdomain. Same-site does not prove this is a legitimate action, and the Origin header does not replace authentication.

### Scenario 7 — Preflight Passes, Then POST Gets 403

A JSON POST from the frontend requires X-CSRF-TOKEN. OPTIONS returns 204 with valid CORS headers, yet POST returns 403. Is this definitely a CORS error?

**Answer:** No. The CSRF token may be invalid, the session wrong, or the user lacking permissions. A passing preflight does not confirm the POST is permitted by business/security rules.

### Scenario 8 — Redirect Changes Origin

Frontend calls **/api/export** on the same origin, and the server redirects to **https://files.example.net/export**. DevTools reports a CORS error. Which URL should you inspect?

**Answer:** Inspect the entire redirect chain and the origin/headers of the final response, along with preflight/redirect conditions. A same-origin initial URL does not guarantee the final response stays same-origin.

### Scenario 9 — Missing Origin

A direct navigation GET to an API carries no Origin header. Should you automatically treat the request as malicious or trusted due to the missing Origin?

**Answer:** Do not decide based on a single header. Distinguish request type, method, login state, CSRF, and Fetch Metadata/Referer if present; the policy must handle absent headers deliberately.

### Scenario 10 — Request from Non-Browser Code

A backend script manually sends **Origin: https://app.example.com** to the API. Can CORS stop that script from reading the data?

**Answer:** No. CORS is enforced by browsers; a backend HTTP client can set Origin itself and read HTTP responses. The server must authenticate, authorize, and protect endpoints independently.

## 11. Key Principles to Remember

1. **Origin = scheme + host + port** for regular HTTP/HTTPS URLs. **Schemeful site = scheme + registrable domain** for hosts with a registrable domain; ports do not change the site.
2. **Same-origin**, **cross-origin same-site**, and **cross-site** are three categories with different practical implications. **Same-site does not imply same-origin**.
3. **SOP/CORS determines JavaScript's permission to read cross-origin responses**. Browsers can still send certain cross-origin or cross-site requests, so separate network behavior from read permission.
4. **Cookies are sent per Domain/Path/Secure/SameSite and request context**, plus credentials mode when using fetch/XHR; **HttpOnly does not prevent the browser from sending cookies**.
5. **CORS does not replace CSRF, authentication, or authorization.** Requests with valid cookies must still undergo CSRF checks on state changes in a session model.
6. **Origin** and **Fetch Metadata** aid contextual diagnosis and defense, yet headers can be absent and are not proof of identity.
7. When configuring **Spring Security Servlet/WebFlux**, let preflights be handled properly, restrict CORS origins strictly to what is permitted, and keep appropriate session/CSRF protection layers.
