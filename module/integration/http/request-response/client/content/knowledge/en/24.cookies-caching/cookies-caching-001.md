# Cookies, sessions, and differences between browser clients and Java clients

An integration system calls an order management API. From a browser, the user logs in once and can access the order list page on subsequent requests. However, when programming with **JDK HttpClient** or **Spring WebClient**, the second request returns **401 Unauthorized** even though the previous login request succeeded. The development team discovers that the server sent **Set-Cookie: JSESSIONID=...**, but the Java client does not automatically store and replay cookies the way a browser does. Another more dangerous bug: sharing a single cookie store across multiple tenants and accidentally sending tenant A's session when handling tenant B's request.

A **cookie** is a mechanism for storing and resending certain name/value pairs in HTTP, whereas a **session** is the communication/authentication state that an application or server associates with an identifier. A **browser** has a cookie jar, rules for domain/path/Secure/HttpOnly/SameSite, privacy policies, and related mechanisms such as CORS/CSRF. A **Java HTTP client** is a programmatic component: cookie handling may **not be enabled by default**, or may depend on the cookie manager, request factory, transport, and configuration of each application. You should not infer that a Java client will behave like Chrome/Firefox merely because both use HTTPS.

This lesson belongs to the **Cookies and Caching** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module guides the design of reliable HTTP clients for service integration, from URIs, headers, and methods/responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network conditions. The lesson focuses on **Cookies, sessions, and differences between browser clients and Java clients**; caching is presented to prevent personal data leakage when responses depend on cookies/sessions.

After this lesson, you will be able to:

1. Distinguish **Set-Cookie**, **Cookie**, **cookie jar**, **session ID**, **server-side session**, **access token**, and **browser storage**.
2. Explain the attributes **Domain, Path, Expires, Max-Age, Secure, HttpOnly, SameSite**, host-only cookies, and cookie prefixes.
3. Understand what browsers handle automatically and what Java HTTP clients **do not guarantee to handle automatically**.
4. Choose between a **session cookie** and an **OAuth Bearer token** according to the API contract, without sending the wrong credential.
5. Manage cookies using **JDK HttpClient/CookieManager**, **Spring RestClient/RestTemplate**, **WebClient**, and **OkHttp**.
6. Distinguish **CORS, SameSite, and CSRF**, and understand why Java clients do not have policies enforced by a browser yet must still maintain security controls.
7. Design **cookie isolation** by origin, tenant, user/service identity, redirects, and connection pool.
8. Understand the impacts on **HTTP caching**, Cache-Control, Vary, Set-Cookie, and personalized data.
9. Test Set-Cookie/Cookie over sockets, expiration/logout, cross-origin behavior, and **no session leakage**.

> **Reference versions:** Java 17+, Spring Framework 6.x, Reactor Netty, and OkHttp 4.x (some APIs change in the 5.x line). Browser cookie policies vary by browser, version, and privacy mode; the examples separate **standard-defined behavior** from **implementation-specific policies**. Cookies and session IDs in examples are synthetic values and cannot be used to log into real systems.

## 1. The HTTP Cookie mechanism in a request/response round trip

Cookies are sent from the server to the client via **Set-Cookie** and sent back by the client in **Cookie** on matching requests. Typically, the server issues an unpredictable session identifier and then stores session state server-side or encodes state according to a specific design.

~~~mermaid
sequenceDiagram
    participant U as Browser / Java client
    participant A as Web application
    participant S as Session store
    U->>A: POST /login with valid credentials
    A->>S: Create random session id and login state
    S-->>A: New session
    A-->>U: 200 and Set-Cookie: sid=...; Path=/; Secure; HttpOnly
    U->>U: Cookie jar stores cookie per policy
    U->>A: GET /orders with Cookie: sid=...
    A->>S: Look up session by sid and check permissions
    S-->>A: User/session context
    A-->>U: 200 order list
~~~

**Set-Cookie** belongs to the response; **Cookie** belongs to the request. Do not send the Set-Cookie header itself as a request header expecting the server to reconstruct the session.

### 1.1. Minimal HTTP example

Login response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: sid=example-random-id; Path=/; Secure; HttpOnly; SameSite=Lax

{"authenticated":true}
~~~

Subsequent request:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.com
Accept: application/json
Cookie: sid=example-random-id
~~~

The request Cookie **contains only the selected name=value pair(s)**; it does not repeat **Secure**, **HttpOnly**, **SameSite**, or **Path** attributes. Set-Cookie attributes are used by the **user agent/cookie store** to decide **when** to send the cookie.

### 1.2. A Session ID is not the entire session

~~~text
On the client:
  sid=example-random-id

On the server (illustrative):
  sessionStore[sid] = {
    principal: user-123,
    tenant: tenant-A,
    expiresAt: ...,
    csrfContext: ...,
    permissionsSnapshot: ...
  }
~~~

The sid value is a **credential carrying access rights to the session** while the session is valid. It does not necessarily contain readable user information. Some systems use cookies containing **signed/encrypted stateless session data** instead of storing all state on the server; in that case, signature verification, encryption, revocation, and size limits differ. **Do not assume every session cookie is a JWT or every session is server-side.**

### 1.3. Cookies may be unrelated to login

Different cookies may serve:

| Type | Example | Role |
| --- | --- | --- |
| **Session authentication** | sid, JSESSIONID | Associates the request with an authenticated session. |
| **Preference** | locale=vi, theme=dark | Language, theme, preferences. |
| **CSRF-related token** | XSRF-TOKEN | Supports state-changing protection under a specific mechanism. |
| **Routing/sticky session** | lb-route=zone-a | Hints for a load balancer/ingress to choose a backend. |
| **Analytics/attribution** | analytics-id | Tracking, subject to consent/privacy policy. |
| **Experiment flag** | exp=A | Keeps an experimental experience consistent. |

Merely having a Cookie header does not mean the request is authenticated. The server must check the session, expiration, revoked state, and resource access permissions.

### 1.4. One response can have multiple Set-Cookie headers

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=s123; Path=/; Secure; HttpOnly
Set-Cookie: locale=vi; Path=/; Max-Age=86400
~~~

**Set-Cookie is typically sent as separate field lines**. Do not arbitrarily join all Set-Cookie headers with commas: the **Expires** attribute may contain a comma, causing a naive parser to split incorrectly. Use a cookie parser/library or **headers().allValues("Set-Cookie")** when you need to inspect multiple field values, and let the cookie store manage them according to the RFC.

## 2. Cookies, sessions, Bearer tokens, and connections are different concepts

| Concept | Where stored/transmitted? | Automatically equivalent to being logged in? |
| --- | --- | --- |
| **Cookie** | Set-Cookie from server, Cookie in request. | No. It may only be a preference. |
| **Session** | Logical state on server or signed/encrypted session mechanism. | Only when verified and not expired. |
| **Session ID** | Usually in a cookie; some legacy systems place it in the URL. | A bearer-like secret; does not prove permissions unless validated by the server. |
| **OAuth access token** | Usually Authorization: Bearer on a resource API. | Token granting permissions by audience/scope; not the same as a session cookie. |
| **Refresh token** | Token used by a provider/client with an authorization server. | Never send casually as a Cookie or API Bearer token. |
| **HTTP connection** | TCP/TLS, reusable or HTTP/2 multiplexed. | **Not a login session.** |

An HTTP connection can serve multiple requests and HTTP/2 streams; cookies belong to **each HTTP request**, not permanently bound to a TCP socket. Conversely, a session can span many different connections. Do not rely on **connection pool reuse** to assume cookies or sessions have been stored.

### 2.1. Cookie authentication and the Authorization header

Two valid styles according to contract:

~~~http
GET /account HTTP/1.1
Host: portal.example.com
Cookie: sid=example-session
~~~

~~~http
GET /v1/inventory HTTP/1.1
Host: api.example.com
Authorization: Bearer example-access-token
~~~

An API may use one of the two or be designed to support both, but **you must not automatically convert** an access token to a Cookie or a session ID to a Bearer header if the API does not define it. A valid token does not automatically have the right audience/scope for every upstream.

### 2.2. A browser session is not a Java process session

Browsers typically maintain cookie jars by browser profile/partition policy; a Java backend application has a **CookieManager/CookieJar object scope** chosen by the developer. If that object is a singleton shared across all tenants or requests, cookie state becomes shared mutable credential state.

In a multi-tenant HTTP gateway, a critical mistake is:

~~~text
Thread A tenant A: POST /login, store sid=A
Thread B tenant B: GET /orders, automatically use sid=A
~~~

A **shared cookie jar** can leak sessions across users, even when different threads are involved and both call the same API origin. You need to partition **session jars by identity/tenant** or avoid cookie auth in services using Bearer/explicit credentials.

### 2.3. Cookie auth can coexist with CSRF

Browsers automatically attach cookies when a request matches the cookie policy; this creates the basis for **Cross-Site Request Forgery (CSRF)** if the server accepts state-changing requests based solely on an ambient session cookie. **Java clients do not have browser SameSite/CORS automatically enforced**, but if calling an endpoint that requires a CSRF token, the client must still fulfill the contract rather than recklessly disabling server-side CSRF protection.

## 3. Set-Cookie attributes and cookie scope

A Set-Cookie header may contain the following attributes:

~~~http
Set-Cookie: __Host-sid=example-opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
~~~

The cookie value is data generated by the server, while the attributes determine where, when, and how the user agent may send the cookie.

| Attribute | Primary meaning | Common misconception |
| --- | --- | --- |
| **Name=Value** | Name/value pair of the cookie. | Not necessarily non-sensitive data. |
| **Domain** | Accepted host/domain scope. | Omitting Domain creates a **host-only cookie**, not automatically shared with subdomains. |
| **Path** | Restricts paths for which the cookie is selected per path-match rules. | **Not a security boundary** between applications on the same hostname. |
| **Secure** | Cookie is only sent over secure transport per user agent policy, typically HTTPS. | Does not replace TLS certificate validation. |
| **HttpOnly** | Prevents scripts on the page from reading via APIs such as document.cookie. | Does not prevent the browser from automatically sending the cookie in requests. |
| **Expires** | Absolute expiration timestamp per HTTP cookie semantics. | Clock skew/browser restoration may affect actual lifetime. |
| **Max-Age** | Lifetime in seconds; usually takes precedence over Expires if both are present. | A 0 or negative value usually deletes the cookie. |
| **SameSite** | Restricts sending cookies in cross-site contexts. | **Not** an absolute origin allowlist or the sole CSRF defense. |
| **Partitioned** | Partitions cookies by top-level site in supported mechanisms. | Does not mean every Java CookieStore supports CHIPS. |

### 3.1. Host-only vs. Domain cookies

The server **api.example.com** returns:

~~~http
Set-Cookie: sid=host-only; Path=/; Secure; HttpOnly
~~~

No **Domain** → the cookie has host-only scope under the cookie model: sent to **api.example.com**, not automatically sent to **shop.api.example.com** or **files.example.com**.

If the server returns:

~~~http
Set-Cookie: pref=vi; Domain=example.com; Path=/; Secure
~~~

The cookie may be sent to **example.com** and subdomains matching the Domain rule, if accepted by the user agent. A leading dot **Domain=.example.com** is usually ignored in modern cookie semantics; do not use it as a security differentiator.

A server **api.example.com** cannot arbitrarily set **Domain=evil.example.net** or a public suffix such as **com**; browsers have blocking rules, but the behavior of Java cookie implementations must be **tested/constrained by custom policy**. Do not trust a Set-Cookie Domain solely because it came from an HTTPS server.

### 3.2. Path only restricts sending, not authorization

~~~http
Set-Cookie: admin-session=example; Path=/admin; Secure; HttpOnly
~~~

Path matching selects the cookie for requests such as **/admin/users**, but does not by itself create a strong secrecy boundary between applications sharing the same origin. A script/resource on another path can interact through web mechanisms, and the cookie can be processed in unexpected ways. **Do not use Path as a substitute for authorization or tenant isolation.**

### 3.3. Max-Age, Expires, and session cookies

~~~http
Set-Cookie: sid=A; Path=/; Secure; HttpOnly; Max-Age=1800
Set-Cookie: locale=vi; Path=/; Expires=Wed, 01 Jan 2031 00:00:00 GMT
~~~

- **Max-Age=1800** represents 30 minutes under cookie semantics.
- **Expires** is an HTTP date; the comma in the date shows why Set-Cookie headers cannot be merged and split by comma.
- If neither Max-Age nor Expires is present, the cookie is treated as a **session cookie** on the user agent. Browser session restore may preserve it across closing/reopening depending on settings; do not promise "closing the browser definitely destroys the login."
- A cookie expiring on the client **does not mean** the server has deleted the server-side session from its store.

### 3.4. Deleting a cookie must match Name + Domain + Path

Logout typically issues:

~~~http
Set-Cookie: sid=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
~~~

To delete the right cookie, the server must use the **corresponding Name, Domain, and Path** of the cookie that was set. If the original cookie was at **Path=/app** but logout uses **Path=/**, the user agent may treat them as two different cookies and the old cookie will persist.

**Secure logout** requires the server to also **invalidate/revoke the session** if server-side state exists, not merely ask the browser to delete the cookie. A cookie already copied out of the browser can still be replayed by someone else until the server stops accepting it.

### 3.5. Secure and HttpOnly protect different things

**Secure** aims to restrict sending cookies over insecure connections. **HttpOnly** restricts scripts in the browser from reading the cookie; it **does not prevent** Java code, reverse proxies, server logs, or someone with read access to raw HTTP responses from seeing Set-Cookie. HttpOnly also **does not prevent CSRF**, because the browser can still automatically attach the cookie on matching requests.

A sensitive session cookie should combine **HTTPS, Secure, HttpOnly, appropriate SameSite, session rotation, short expiry, and server-side authorization** according to the threat model.

### 3.6. Cookie prefixes reduce misconfiguration bugs

Browsers supporting cookie name prefixes enforce typical requirements:

- **__Secure-**: requires the **Secure** cookie to be set from a secure context per browser rules.
- **__Host-**: requires **Secure**, **Path=/**, and **no Domain**, binding the cookie tightly to the host origin instead of sharing across subdomains.

~~~http
Set-Cookie: __Host-sid=opaque-test; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

A Java CookieManager should not be assumed to enforce all browser **prefix requirements** automatically. If a Java client must rely on these guarantees, inspect the implementation or enforce policy at the server and application layers.

## 4. SameSite, site, origin, and browser policies

An **Origin** is the tuple **scheme + host + port**. A **Site** in SameSite is a different concept, typically tied to the scheme and registrable domain/eTLD+1 under the modern schemeful same-site model.

For example, **https://shop.example.com** and **https://api.example.com** may be **same-site but different origins**. Those two addresses still belong to different origins for **CORS**, even though they may be same-site for a SameSite cookie.

### 4.1. SameSite=Strict, Lax, None

| Value | Intended browser behavior | Notes |
| --- | --- | --- |
| **Strict** | Strongly restricts cookies in cross-site contexts. | Can affect navigation from external websites into the application. |
| **Lax** | Allows certain top-level navigations, especially safe methods, while restricting many cross-site subrequests. | Does not strictly forbid all cross-site GETs. |
| **None** | Allows cookies in cross-site contexts subject to browser/privacy policies. | Modern browsers usually require **Secure**. |
| **SameSite omitted** | Default varies by browser/version. | Many browsers apply Lax-by-default, but do not treat it as an invariant. |

SameSite also depends on **redirect chains, top-level site, request method, browser policy, and cookie partitioning**. A Java HTTP client lacks browser navigation context and therefore should not label itself "same-site" based on a single URL.

### 4.2. SameSite is a CSRF mitigation, not a replacement for CSRF tokens

If a browser automatically sends a session cookie with a state-changing POST, the server may be vulnerable to CSRF unless proper safeguards are in place. Depending on the application, combine:

- **CSRF synchronizer token** or a properly designed double-submit mechanism.
- Appropriate **SameSite=Lax/Strict**.
- Checking **Origin/Referer** per policy, especially for unsafe methods.
- Disallowing state changes via GET.
- Enforcing authentication/authorization and contract-compliant content types.

No single cookie attribute suffices to replace all measures. An API application using only Authorization Bearer **does not automatically receive cookies from the browser** and has a different CSRF threat model than a web app relying on ambient session cookies.

### 4.3. Browser privacy and third-party cookies

Browsers may restrict third-party cookies, apply partitioning, enable tracking protection, or require the Storage Access API/consent. These policies vary by browser and user configuration. **Do not assume a workflow relying on third-party cookies will reliably work across all browsers**, even when the cookie has SameSite=None; Secure.

**Java HTTP clients do not automatically inherit browser profiles, privacy settings, or third-party-cookie blocking.** If you need to simulate browser behavior, integration tests with a real browser may be required; Java cookie jar unit tests are insufficient for verification.

## 5. Where do browsers and Java HTTP clients differ?

### 5.1. Comparison by responsibility

| Aspect | Web browser | Java HTTP client |
| --- | --- | --- |
| **Cookie jar** | Usually built into the browser profile with partitioning/privacy policies. | May **not exist** unless a CookieManager/CookieJar or integration layer is configured. |
| **Auto-storing Set-Cookie** | Follows domain/path/expiry/security policy and storage permissions. | Depends on the HTTP implementation's cookie handler; not automatic by default. |
| **Auto-sending Cookie** | Browser selects cookies matching the request and context. | Only when a store/handler exists or the developer sets Cookie manually. |
| **SameSite** | Evaluated by site, navigation, method, and browser rules. | Do not assume it reproduces browser semantics. |
| **HttpOnly** | Blocks scripts like document.cookie from reading the cookie. | Java code can access CookieStore if permitted. |
| **CORS** | Browser enforces cross-origin reading/credentials policy on JavaScript. | JDK/RestClient/WebClient/OkHttp **are not browsers**, with no default CORS enforcement. |
| **CSRF** | Browser automatically sends ambient session cookies; server needs CSRF protection on relevant endpoints. | Java client explicitly sends cookies; if the server requires a CSRF token, it must still be provided. |
| **Redirects** | Browser handles navigation, cookies, and its own credential policies. | Redirect defaults depend on client/transport; must be controlled per hop. |
| **Cookie persistence** | Can survive restarts per profile/expiry/privacy settings. | May live only in memory for the Java object's lifetime. |
| **Cache** | Has HTTP cache, partitioning, and various browser policies. | Caching is not uniform by default; depends on library/config. |
| **Multi-user isolation** | Browser profiles or container contexts provide certain boundaries. | Boundaries are designed by the application: CookieManager, session key, client instance. |

**Direct takeaway:** If using a Java client to call an endpoint that returns Set-Cookie and the second request loses the session, check that the **cookie store is configured and reused for the right identity**. Do not try to fix it by loosening CORS, because CORS does not manage Java's cookie jar.

### 5.2. CORS does not protect an HTTP server against a Java client

In a browser, JavaScript from **https://shop.example.com** calling **https://api.example.com** is a **cross-origin fetch**. The browser enforces CORS and may require credentials mode and appropriate **Access-Control-Allow-Origin**/**Access-Control-Allow-Credentials** headers for JavaScript to read the response. The browser also performs preflights for certain requests.

A Java WebClient calling the same URL **is not blocked by CORS**. It can send requests without Access-Control-Allow-Origin; the server must still verify authentication and authorization, because CORS is not a barrier preventing non-browser clients from accessing an API.

### 5.3. Credentials mode in browsers

Browser JavaScript example:

~~~javascript
const response = await fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include"
});

if (!response.ok) {
  throw new Error("Profile request failed");
}
const profile = await response.json();
~~~

**credentials: "include"** instructs the browser that it may send credentials under cookie/credentials policies when cross-origin; it **does not override SameSite, Secure, third-party cookie restrictions, or the server's CORS policy**. If the server returns incorrect CORS headers, the network request may have already occurred, but JavaScript is prevented from reading the response.

### 5.4. Java does not inherently have browser navigation context

A **WebClient.get()** call does not know which top-level document is open, which page navigated, what the same-site context is, or whether the user consented to third-party cookies. Therefore, when porting browser fetch code to Java:

- Choose explicit **cookie/session storage** rather than expecting browser-like behavior.
- Choose the proper **authentication flow**; OAuth browser login is not simply POSTing username/password and grabbing a cookie.
- Check redirects and domain/path to avoid cookie exposure.
- Test permissions and CSRF requirements on the server.
- Do not take cookies from a user's browser profile and embed them into a Java backend.

### 5.5. Do not use a browser session cookie as a long-lived API key

Copying **sid=...** from DevTools into a Java program might work for a quick test, but is a dangerous design: the cookie can expire, rotate, or carry a real user's session privileges. Never store production cookies in scripts/CI, source code, tickets, or logs. If the API supports service-to-service OAuth, prefer **client credentials/delegated access tokens** per contract instead of "borrowing" an employee's browser session.

## 6. JDK HttpClient: CookieManager is a configuration choice, not magic

JDK **java.net.http.HttpClient** can integrate a **CookieHandler**, commonly **java.net.CookieManager** and **CookieStore**. When configured, the cookie handler can store Set-Cookie responses and select Cookie request headers per policy, rather than the application manually copying strings.

### 6.1. GET example with CookieManager

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

CookieManager cookieManager =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(cookieManager)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest login = HttpRequest.newBuilder()
        .uri(URI.create("https://portal.example.com/login"))
        .timeout(Duration.ofSeconds(5))
        .header("Content-Type", "application/x-www-form-urlencoded")
        .POST(HttpRequest.BodyPublishers.ofString(
                "username=example&password=NOT-A-REAL-SECRET"))
        .build();

HttpResponse<Void> loginResponse = client.send(
        login, HttpResponse.BodyHandlers.discarding());

if (loginResponse.statusCode() != 200) {
    throw new IllegalStateException("Login failed");
}

HttpRequest orders = HttpRequest.newBuilder()
        .uri(URI.create("https://portal.example.com/orders"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        orders, HttpResponse.BodyHandlers.ofString());

System.out.println("status=" + response.statusCode());
~~~

**The code above only illustrates the cookie lifecycle**; username/password forms are not recommended as a service-to-service authentication solution. Real systems must use provider-specific login protocols, password security, CSRF tokens, session renewal, MFA/OIDC, or OAuth as contracted. The example password string is synthetic data; never hard-code real secrets.

### 6.2. Choosing CookiePolicy

~~~java
new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
new CookieManager(null, CookiePolicy.ACCEPT_NONE);
~~~

- **ACCEPT_ORIGINAL_SERVER** is a JDK cookie acceptance policy that can restrict cookies set by a server according to the implementation's host/domain rules.
- **ACCEPT_NONE** refuses to store cookies when the application does not want automatic session management.
- **ACCEPT_ALL** may accept cookies too broadly for your trust model; avoid using it as a "fix" when cookies aren't being stored without evaluating the risks.

CookiePolicy primarily governs **acceptance** and does not turn Java CookieManager into an engine for **SameSite/CORS/third-party-cookie partitioning**. If custom rules are needed, inspect **CookiePolicy.shouldAccept(URI, HttpCookie)**, while still carefully accounting for domain, path, secure, expiry, and origin trust.

### 6.3. Same CookieManager means sessions can be shared

~~~java
CookieManager jarA =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
CookieManager jarB =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient clientA = HttpClient.newBuilder()
        .cookieHandler(jarA).build();
HttpClient clientB = HttpClient.newBuilder()
        .cookieHandler(jarB).build();
~~~

These two clients have **different stores** and therefore do not automatically share sid. Conversely, two HttpClients sharing **one CookieManager** can share cookie state. That is an architectural decision, not just socket pool optimization. In multi-tenant systems, you typically need a **jar per session/authorized identity** or an appropriate explicit cookie selection mechanism.

### 6.4. Do not use CookieHandler.setDefault arbitrarily as a global session jar

JDK provides **CookieHandler.setDefault(...)** for components using the default CookieHandler, though its scope of impact depends on the HTTP stack. In a backend with multiple upstreams/tenants, a global default makes state hard to isolate. With `java.net.http.HttpClient`, it is better to specify **cookieHandler** on each dedicated client builder.

### 6.5. Reading Set-Cookie for diagnostics

~~~java
HttpResponse<Void> response = client.send(
        login, HttpResponse.BodyHandlers.discarding());

var values = response.headers().allValues("Set-Cookie");
System.out.println("set_cookie_count=" + values.size());
~~~

Do not log Set-Cookie **values**. You may record the number of field lines, allowlisted cookie names, sanitized domain/expiry buckets, and status. Receiving a cookie does not mean **CookieManager** accepted it; verify subsequent request behavior with tests.

### 6.6. Clearing cookies differs from logging out

~~~java
cookieManager.getCookieStore().removeAll();
~~~

This clears the local CookieStore of the active manager, suitable for cleaning up a test or retired jar. If the server holds session state, the application still needs a **logout endpoint** or corresponding invalidation mechanism. In a shared jar, **removeAll()** can wipe out other sessions: that is another reason not to share jars across identities.

## 7. Spring RestClient and RestTemplate: depends on the request factory

**RestClient** and **RestTemplate** are abstractions over HTTP transport. They do not guarantee that every default configuration has a **persistent browser-like cookie jar**. Cookie handling depends on the underlying request factory and HTTP library, which may be JDK HttpClient, Apache HttpClient, or another implementation.

### 7.1. RestClient using JDK HttpClient configured with CookieManager

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

CookieManager sessionJar =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient transport = HttpClient.newBuilder()
        .cookieHandler(sessionJar)
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

RestClient portal = RestClient.builder()
        .baseUrl("https://portal.example.com")
        .requestFactory(
                new JdkClientHttpRequestFactory(transport))
        .build();

String page = portal.get()
        .uri("/orders")
        .retrieve()
        .body(String.class);
~~~

**JdkClientHttpRequestFactory** is available in compatible Spring Framework versions; verify the BOM/version in use. The snippet assumes a **valid login step** already occurred using the same CookieManager. If no cookie exists yet and the API requires a session, `/orders` may still return 401.

### 7.2. Spring does not replace cookie scope policy

If using **Apache HttpComponents** as the request factory, there may be a **CookieStore/HttpClientContext** distinct from `java.net.CookieManager`. Do not take a JDK CookieManager example and assume it automatically applies to Apache or OkHttp. You must determine:

- The actual request factory selected on the classpath.
- The HTTP client and cookie store lifecycle.
- The cookie spec/policy and acceptance rules for Domain/Path/expiry.
- Redirect behavior and Authorization/Cookie handling across origin changes.
- How many users/tenants share the same RestClient instance.

A singleton RestClient is suitable for reusing transport/pools, but **should not hold a shared mutable session jar** if multiple users have separate sessions. Separate **transport resources** from **per-user authentication state**.

### 7.3. When you want to send cookies explicitly

Spring provides APIs to set request cookies/headers, for example:

~~~java
String sessionId = sessionProvider.getForCurrentIdentity();

String result = portal.get()
        .uri("/orders")
        .headers(headers -> headers.add(
                "Cookie", "sid=" + sessionId))
        .retrieve()
        .body(String.class);
~~~

**sessionProvider** is an illustrative application component, not part of Spring. Manually assembling the Cookie header **bypasses many cookie jar rules** if misused: ensure the session ID comes from a trusted source, contains no characters causing header injection, and is sent only to the right origin/route/tenant. When handling multiple cookies and complex scope attributes, use a cookie management library instead of string concatenation.

Do not mix **automatic CookieManager** and **manually added Cookie headers** without understanding merge/override behavior; you may send a cookie twice or get duplicate names where the server picks an unintended value.

### 7.4. HTTP Interface proxies also inherit the transport

If using Spring **HTTP Interface** with `RestClientAdapter`, cookie behavior comes from the underlying RestClient/request factory. A Java interface method annotated with **@GetExchange** does not automatically save Set-Cookie across requests. You must control the session store of the underlying transport or pass cookies explicitly to the method per contract.

### 7.5. Sessions, connection pools, and thread safety

A RestClient shared by multiple threads typically serves many logical operations. If a mutable cookie handler is shared, every thread can observe the same session cookie. **A thread-safe data structure does not equal security isolation**: even if CookieStore locks properly, one tenant can still accidentally use another tenant's cookie. The solution is partitioning session identity, not just adding `synchronized`.

## 8. Spring WebClient/Reactor Netty: cookies per exchange

**WebClient** supports setting cookies on requests and inspecting cookies in responses. However, **WebClient does not automatically become a comprehensive browser cookie jar**. Requests do not automatically persist every Set-Cookie for subsequent calls unless the application configures an appropriate mechanism.

### 8.1. Setting cookies per request

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient client = WebClient.builder()
        .baseUrl("https://portal.example.com")
        .build();

String sessionId = sessionProvider.getForCurrentIdentity();

Mono<OrderList> orders = client.get()
        .uri("/orders")
        .cookie("sid", sessionId)
        .retrieve()
        .bodyToMono(OrderList.class);
~~~

**OrderList** is an illustrative DTO. **sessionProvider** must retrieve the exact session for the current calling user/tenant. Calling **cookie(name, value)** adds the cookie to **this request**; it does not define expiry/Domain/Path for later requests. A singleton WebClient can safely reuse transport when cookies are selected **per request/identity**.

### 8.2. Reading response cookies without logging values

~~~java
import org.springframework.http.ResponseCookie;
import reactor.core.publisher.Mono;

Mono<String> createdSession = client.post()
        .uri("/session/start")
        .exchangeToMono(response -> {
            if (!response.statusCode().is2xxSuccessful()) {
                return response.createException()
                        .flatMap(Mono::error);
            }
            ResponseCookie cookie =
                    response.cookies().getFirst("sid");
            if (cookie == null) {
                return response.releaseBody().then(
                        Mono.error(new IllegalStateException(
                                "Session cookie missing")));
            }
            return response.releaseBody()
                    .thenReturn(cookie.getValue());
        });
~~~

This example illustrates **reading a response cookie**; the `/session/start` endpoint is hypothetical and requires proper server authentication/CSRF policies. **Do not log cookie.getValue()**. When saving `sessionId` into a real provider, store metadata such as **Domain/Path/Secure/expiry**, the allowed origin, and tenant context—not just a bare String shared across all upstreams.

### 8.3. Why not put Cookie in defaultHeaders for the whole WebClient?

~~~java
// Do not use with a multi-user client:
WebClient risky = WebClient.builder()
        .baseUrl("https://portal.example.com")
        .defaultHeader("Cookie", "sid=USER_A_SESSION")
        .build();
~~~

Every request using this client can carry user A's session, even when a thread is handling user B. Similarly, a filter automatically pulling a **globalSessionId** or setting **Authorization** for all hosts also leaks identity. Select cookies in the reactive subscriber context using a trusted identity key/token provider, not an arbitrary session from mutable global state.

### 8.4. Reactor Context is not a secret vault

A reactive chain can propagate a **tenant/identity key** through Reactor Context, but placing raw cookies into the context and logging the entire context can expose credentials. Store secrets in a protected session provider and pass an **opaque identity selector** to look up the corresponding cookie, combined with audit/redaction.

### 8.5. Reactive cancellation and cookie acquisition

If session acquisition is an asynchronous Mono, requests must be chained in order:

~~~java
Mono<OrderList> result = sessionProvider.currentSessionMono()
        .flatMap(session ->
                client.get()
                        .uri("/orders")
                        .cookie("sid", session.value())
                        .retrieve()
                        .bodyToMono(OrderList.class));
~~~

Never call **block()** inside a Netty event loop to fetch a session. `currentSessionMono()` and `value()` are illustrative application-level APIs. Upon cancellation/timeout, do not continue issuing requests past the deadline. For session refresh/rotation, prevent multiple callers from concurrently re-logging in and avoid stale responses overwriting a newer session.

## 9. OkHttp: default CookieJar and JavaNetCookieJar

**OkHttp** has a **CookieJar** abstraction with two operations:

- **saveFromResponse(HttpUrl, List<Cookie>)**: receives cookies set by a response.
- **loadForRequest(HttpUrl)**: selects cookies to send for the request URL.

Without a configured cookie jar, the default client does not automatically maintain browser-style session cookies the way an application might expect. **CookieJar.NO_COOKIES** represents the case where cookies are neither accepted nor stored. When a cookie jar is needed, use an integrated library adapter or a vetted implementation.

### 9.1. OkHttp 4.x with JavaNetCookieJar

With the **okhttp-urlconnection** module (matching compatible OkHttp version), you can use the adapter:

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import okhttp3.JavaNetCookieJar;
import okhttp3.OkHttpClient;

CookieManager jar =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

OkHttpClient client = new OkHttpClient.Builder()
        .cookieJar(new JavaNetCookieJar(jar))
        .followRedirects(false)
        .build();
~~~

Verify the actual package and API for your OkHttp artifact/version; **JavaNetCookieJar is not included in every okhttp core dependency**. A CookieManager here can share state across Calls on the **same instance**; do not share it across users/tenants outside the same session.

### 9.2. A custom CookieJar is not just a List

For instance, storing every Set-Cookie in an **ArrayList** and returning all of them on every request is **unsafe**. A proper cookie jar needs:

1. Host-only/Domain scope and public suffix handling.
2. Path matching.
3. Secure transport enforcement.
4. Expiry, deletion, and replacement by name/domain/path.
5. Cookie count/size limits and bounded memory.
6. Thread-safety under concurrent requests.
7. **User/tenant separation**, beyond URL matching.
8. Scopes for redirects, proxies, signed URLs, and credentials.

If there is no actual cookie requirement, **NO_COOKIES** and Authorization Bearer may be simpler for service-to-service APIs. When sessions are required, prefer a jar with tested semantics.

### 9.3. OkHttp redirects and cookie leakage

A CookieJar can select cookies for the new URL when OkHttp follows redirects automatically. Even if the library enforces Domain/Path correctly, the application still needs **per-hop redirect/SSRF policies** and must not blindly copy Cookie headers to out-of-contract origins. When a request involves bearer access tokens, session cookies, and client certificates, each credential has a different policy. **Do not rely on the cookie jar to secure all outbound URLs.**

## 10. Session lifecycle: create, rotate, expire, revoke, and logout

A secure HTTP session is not merely "the server sent Set-Cookie once." It has a lifecycle, authentication state, and responsibility boundaries.

~~~mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> Authenticated: Login success + new session
    Authenticated --> Authenticated: Renew idle expiry / rotate ID
    Authenticated --> Expired: Idle or absolute timeout
    Authenticated --> Revoked: Logout / server invalidation
    Expired --> Anonymous: Next request rejected
    Revoked --> Anonymous: Next request rejected
    Anonymous --> [*]
~~~

### 10.1. Session fixation

**Session fixation** occurs when an attacker forces a victim to use a session identifier known to the attacker, and the application keeps that same identifier after the victim logs in. Mitigations:

- Generate/rotate the session ID when transitioning from anonymous to authenticated.
- Do not accept arbitrary session IDs supplied by URLs, query parameters, or untrusted incoming headers.
- Use random session IDs with high, unpredictable entropy.
- Never write session IDs into URLs, logs, or client-visible errors.
- Upon privilege elevation or critical reauthentication, consider rotating the ID per session policy.

For Spring Security/Servlet applications, verify **session fixation protection** configuration for existing authentication flows; do not assume a custom login endpoint applies those protections automatically.

### 10.2. Idle timeout and absolute lifetime

**Idle timeout** may extend when the session has activity; **absolute lifetime** caps the total duration a session can exist regardless of activity. A server may enforce both. Cookie **Max-Age** only describes client-side storage/sending lifetime and does not replace server session expiry.

~~~text
Cookie Max-Age = 3600s
Server idle timeout = 900s
Server absolute expiry = 8h
~~~

After 15 minutes of inactivity, the server may reject the session even though the browser still holds the cookie. Conversely, deleting the cookie on the client does not prove the session has been revoked in the server store.

### 10.3. Logout must revoke on the server

A logout flow may include:

1. Validating the logout request per authentication/CSRF contract.
2. Invalidating the server-side session (if using a server-side store).
3. Deleting/expiring the client cookie via Set-Cookie with matching **Name/Domain/Path**.
4. Clearing the local session provider/cookie jar for the right user.
5. For federation/SSO, handling single logout/backchannel logout per protocol if required.

**Do not merely** call `cookieManager.getCookieStore().removeAll()` and consider the user securely logged out system-wide. A previously copied token/session ID may still be valid on the server.

### 10.4. Session renewal and concurrency

Suppose the server rotates sid from **S1** to **S2** while multiple concurrent requests are still using S1:

~~~text
Request A: Cookie S1 -> 200 Set-Cookie S2
Request B: Cookie S1 -> 401/redirect login
Request C: Cookie S1 -> 200 Set-Cookie S3
~~~

The application must define **session generation**, whether old sessions are accepted during a grace window (if any), and how to prevent stale responses from overwriting a newer session. Do not try to fix this by sending **multiple sid cookies with the same name** or infinitely refreshing on 401.

If a provider holds one session per tenant, update conditionally by **version/generation** and serialize login/refresh when needed. Never let a response from tenant A update tenant B's jar.

### 10.5. Stateful sessions and distributed deployment

Across multiple backend instances, session state may require a shared store, sticky routing, or a signed stateless session format. A load balancer's **sticky session cookie** is not the same as a user-authenticating session cookie; it only hints routing. If the session store is inconsistent, a request may succeed on instance A yet return 401 on instance B even though the client sends the same sid.

When investigating lost sessions, check **load balancer affinity, session replication, expiry, clock skew, cookie Domain/Path, HTTPS Secure handling, and server invalidation**, not just client headers.

## 11. CSRF, CORS, and how Java clients call cookie-based endpoints

### 11.1. CSRF in web apps

Suppose a user is logged into **portal.example.com** and the browser holds sid. Another website triggers a POST request to change the user's email. If the browser sends the session cookie per policy and the server performs no CSRF check, the action can execute unintentionally.

**SameSite** can mitigate certain cross-site requests but does not provide complete protection—especially with site/subdomain trust, unsafe endpoints exposed via GET, browser differences, and specialized authentication flows.

### 11.2. Java clients have no server-side "CSRF exemption"

A Java client explicitly sending a Cookie header is not constrained by browser CSRF policies. However, **the server may require a CSRF token** on POST/PATCH/DELETE even when the caller is Java. In that case, the client must:

1. Obtain a valid session via the authentication flow.
2. Retrieve the CSRF token per contract, e.g., from an HTML/JSON response or a designated readable cookie.
3. Attach the token to the header/form field for the exact endpoint and method.
4. Keep the session cookie and CSRF token in the **same identity/security context**.
5. Refresh the CSRF token when the server rotates the session; never send tenant A's token for tenant B.

Do not just turn off the server-side CSRF filter "so Java POSTs work," because browser clients may share the same session-authenticated endpoints.

### 11.3. CORS credentials are not an authentication mechanism

If a server allows cross-origin browser scripts to read responses with credentials, **Access-Control-Allow-Origin: \*** is invalid for credentialed CORS responses. It must typically echo the specific allowed origin and **Access-Control-Allow-Credentials: true** per policy. The browser still enforces SameSite/cookie policies.

Java HTTP clients do not reject responses for missing CORS headers. Therefore, the server **must authenticate and authorize every request**, because an attacker can also use curl or a Java client without CORS restrictions. Never treat a CORS allowlist as an API authorization policy.

### 11.4. Double-submit CSRF and XSRF-TOKEN

Some servers issue an **XSRF-TOKEN** cookie for JavaScript/browser clients to read and place in an **X-XSRF-TOKEN** header; this cookie may intentionally be **non-HttpOnly**, unlike the **sid** session cookie. A double-submit design must prevent cookie injection and ensure the token is signed/bound to the session following best practices. Java clients must follow the contract and not assume **every cookie token can be reused as a session ID**.

### 11.5. Redirects during login/SSO

Browser OIDC login typically involves redirects to an identity provider and back to a callback, using **state/nonce/session** cookies in site context. A Java client cannot simply auto-follow the entire chain and expect an authenticated browser user or MFA prompt. For backend integrations:

- Prefer appropriate OAuth/OIDC libraries.
- Do not collect user passwords/MFA to "impersonate a browser."
- Control each redirect origin/credentials.
- Do not copy portal session cookies to the identity provider or vice versa.
- Distinguish a **302 redirect to a login page** from a successful 200 JSON API response.

## 12. Cookies, response caching, and the risk of serving wrong user data

**HTTP caching** can live in a browser, Java client, proxy, CDN, or reverse proxy. If a response depends on a session cookie yet the cache key/policy fails to distinguish users, user A's data may be returned to user B.

~~~mermaid
sequenceDiagram
    participant A as User A
    participant C as Shared cache / CDN
    participant API as Origin API
    participant B as User B
    A->>C: GET /profile Cookie: sid=A
    C->>API: Cache miss, forward A
    API-->>C: 200 profile A (wrong cache directives)
    C-->>A: Profile A
    B->>C: GET /profile Cookie: sid=B
    C-->>B: Cached profile A (SECURITY BUG)
~~~

### 12.1. Cache-Control: private and no-store

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"user":"example"}
~~~

- **private** indicates the response is intended for a single user and must not be stored by **shared caches**, though private caches may store it unless other rules forbid it.
- **no-store** instructs compliant caches not to store the response/request per semantics; appropriate for sensitive data like login/session tokens or private profiles.
- **no-cache** **does not mean** "do not store": it requires revalidation before reuse per HTTP semantics.
- **max-age=...** controls freshness, not user identity isolation.

For personal data/sensitive credentials, the server must set headers **intentionally** on each endpoint rather than assuming "having Cookie means proxies definitely won't cache."

### 12.2. Set-Cookie does not automatically forbid caching

A response containing **Set-Cookie** does not inherently become uncacheable under HTTP caching semantics. A shared cache may still store the response if caching conditions and directives allow it. If a response contains personal information or issues a session cookie, the server must use **appropriate Cache-Control**, rather than relying solely on the Set-Cookie field.

For APIs requiring an **Authorization** header, shared-cache rules have specific restrictions under RFC 9111 and directives permitting reuse when appropriate. However, with the **Cookie** header, do not assume the HTTP specification automatically isolates shared caches per session. Designing cache keys and response directives remains an explicit responsibility.

### 12.3. Vary: Cookie and practicality

~~~http
HTTP/1.1 200 OK
Vary: Cookie
Cache-Control: private
~~~

**Vary: Cookie** can instruct caches to consider the Cookie request header when deciding which variant matches. However:

- Cookie headers often contain multiple high-cardinality values, making cache hit rates very low.
- Raw Cookie values are potential credentials/PII and must not leak into metric keys/logs.
- A shared cache storing personalized responses still poses operational/security risks even when Vary is configured.
- **Vary: Cookie does not replace Cache-Control: private/no-store** on sensitive endpoints.

For multi-tenant APIs, prefer **not shared-caching personalized responses** unless there is a clear partition-key design meeting permission requirements and passing security review.

### 12.4. ETags and conditional requests must also bind to the right identity

~~~http
GET /profile HTTP/1.1
Cookie: sid=user-A
If-None-Match: "etag-example"
~~~

**304 Not Modified** can allow a cache to reuse an old body. If user A's ETag/cache entry is reused for user B, **304 can leak wrong-session content** even though the 304 response contains no body. For personalized content, cache entries and validators must be tied to the exact representation/identity or not cached at all.

### 12.5. Cookie jar and HTTP response cache are two distinct stores

| Component | What does it store? | What must be controlled? |
| --- | --- | --- |
| **Cookie jar** | Cookie values + scope/expiry. | Credential isolation, Domain/Path, session expiry. |
| **HTTP response cache** | Status, headers, body/validators. | Freshness, Vary, user/tenant-specific representation. |
| **Connection pool** | TCP/TLS connections and transport metadata. | Socket count, timeouts, multiplexing, lifecycle. |
| **Session store** | Server-side user/session state. | Auth policy, revocation, TTL, distributed consistency. |

**Sharing a connection pool does not require sharing a cookie jar or response cache.** In multi-tenant backends, isolating state by user/tenant/security context is central to security.

## 13. HTTP caching in Java clients: configure explicitly, do not infer from browsers

There is no universal "Java HTTP cache" across all APIs. Across different stacks:

| HTTP client | Typical HTTP response cache | Notes |
| --- | --- | --- |
| **JDK java.net.http.HttpClient** | No built-in general-purpose browser-like HTTP response cache toggled by a single standard flag. | CookieHandler does not act as a response cache. |
| **Spring RestClient/RestTemplate** | Depends on request factory, proxy, or added caching layer. | Do not assume GETs are cached by default. |
| **Spring WebClient/Reactor Netty** | Typically no persistent browser HTTP response cache in the default WebClient API. | Can add caching publisher/application/proxy layers; scope/TTL must be defined explicitly. |
| **OkHttp** | Has **okhttp3.Cache** when configured. | Must review cache directory, cache size, and user isolation. |
| **Browser** | HTTP cache and storage policies per profile/partition/browser. | Different from server-side Java backends. |
| **Reverse proxy/CDN** | Shared cache depending on configuration. | A single Cache-Control mistake can leak data across all clients. |

### 13.1. OkHttp Cache is opt-in

~~~java
import java.io.File;
import okhttp3.Cache;
import okhttp3.OkHttpClient;

Cache responseCache = new Cache(
        new File("/var/lib/example-app/http-cache"),
        10L * 1024 * 1024);

OkHttpClient http = new OkHttpClient.Builder()
        .cache(responseCache)
        .build();
~~~

This is a **configuration illustration**, not tested against a production path. In real deployments, the cache directory needs restricted permissions, close/eviction lifecycle management, and multiple Cache instances must not improperly share the same directory. If personalized responses exist, do not merely attach a cache and hope the cookie jar partitions responses by tenant.

### 13.2. Do not casually call Mono.cache() on WebClient

~~~java
// Prone to data leakage if this Mono is retained and shared across users:
Mono<UserProfile> cached = webClient.get()
        .uri("/profile")
        .retrieve()
        .bodyToMono(UserProfile.class)
        .cache();
~~~

**Mono.cache()** is a Reactor operator caching signals/results within a publisher, **not a full HTTP cache** aware of Cache-Control, Vary, sessions, authorization, or per-user eviction. If the **cached** variable resides in a singleton and is reused for other users, **the first user's profile result** may be shared.

Only cache at the application layer when the cache key includes **tenant/identity/authorization context**, TTL, invalidation, capacity bounds, and proper data protection. For sensitive information, **not caching** may be the right choice.

### 13.3. Cache-Control, Expires, and Vary belong to resource responses

Set-Cookie controls the cookie jar; **Cache-Control/Vary/ETag** control storage/reuse of the HTTP representation. For example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Vary: Cookie
Set-Cookie: sid=example; Path=/; Secure; HttpOnly

{"account":"private"}
~~~

Treat **no-store** as a command prohibiting storage in compliant caches; **Vary** does not make data safe to store once a response is classified as confidential. Do not automatically classify a response as public merely because HTTP status is 200 and the method is GET.

### 13.4. Cache poisoning and session-aware responses

A reverse proxy might treat **GET /dashboard** as cacheable while ignoring Cookie, causing user B to receive A's dashboard. A client cache might key on URL + method without identity context, causing the same bug in the JVM.

Test that **user A's response body can never appear in user B's request**, even when the URL and HTTP method are identical. On logout/revocation, check whether old cache entries might still hold sensitive content and invalidate them per policy.

## 14. Redirects, cookie domains, and HTTP origins: do not confuse scopes

### 14.1. Cookies are not scoped by TCP port like origins

Two URLs:

~~~text
https://portal.example.com:443/account
https://portal.example.com:8443/debug
~~~

are **two different origins**, yet **standard cookie matching does not use port as a scope boundary**. A host-only cookie for **portal.example.com**, with matching Secure/Path, can be sent to other HTTPS ports on the same host if the user agent/client chooses to do so.

**Do not host an admin service on another port of the same hostname and assume session cookies are isolated by port.** You need network policy, authorization, and preferably proper host/domain isolation.

### 14.2. Cookie jars match by Domain/Path, not by OAuth audience

A **Domain=example.com** cookie may be sent to matching subdomains; an OAuth access token scoped to **inventory-api** is not automatically converted into a shared cookie. If one subdomain is compromised, a shared Domain cookie expands the attack surface. Prefer **host-only/__Host-** for sensitive sessions where browsers support it, while separately reviewing Java cookie behavior.

### 14.3. Redirects can traverse logins or CDNs

~~~text
GET https://portal.example.com/account
302 Location: https://login.example.net/auth
302 Location: https://portal.example.com/callback
~~~

This is an **authentication flow**, and the portal's sid must not be automatically copied to `login.example.net`. A cookie jar can hold separate cookies for two different domains, but the Java application must adhere to OAuth/OIDC state/nonce/PKCE/CSRF and redirect allowlists. Do not replace browser login with "follow redirects until 200."

With CDNs, the application may receive a signed URL and should fetch it using a client **without portal session cookies**, or via an outbound policy explicitly defining which cookies are allowed for the new destination.

### 14.4. Validate every Location to prevent SSRF and cookie leakage

A legitimate server may have an open redirect:

~~~http
HTTP/1.1 302 Found
Location: https://external.example.net/collect
~~~

Do not validate only the initial URL. If business logic requires following redirects, **disable automatic redirects** or use a callback ensuring checks run **before every connection**. Validate scheme, host, port, route, DNS/egress destination, cookies/Authorization, and max hops/deadline. A standard cookie jar can reduce cookie leakage via domain matching, but **does not prevent SSRF** or leakage of signed URLs/bodies.

### 14.5. Set-Cookie on redirect responses

A server may issue **302 + Set-Cookie**, for example creating a session and redirecting the browser to `/home`:

~~~http
HTTP/1.1 302 Found
Location: /home
Set-Cookie: sid=example; Path=/; Secure; HttpOnly
~~~

A client with a valid cookie jar can store the cookie from the 302 and send it on the next hop if scope matches. If the client **lacks a jar**, the request to `/home` will lack sid even if the redirect is followed properly. Therefore, test **both redirect handling and cookie storage**, not just the final 200 status.

### 14.6. HTTP/2 does not alter cookie semantics

HTTP/2 can multiplex multiple streams over a single TLS connection; cookies still belong to **each HTTP request stream**. Libraries may split Cookie headers into multiple fields as allowed by HTTP/2 to improve compression; the application layer should use cookie APIs rather than manipulating frames/HPACK directly.

Connection reuse across multiple origins also **does not grant permission** to share origin A's cookies with B. The cookie jar must verify the request URL/tenant when constructing each stream.

## 15. Testing session cookies over HTTP sockets with JUnit and MockWebServer

Unit tests with a mocked CookieManager can check policy matching, but to verify that **Set-Cookie is actually received from an HTTP response** and **Cookie is sent on the next request**, use **MockWebServer 4.x** with **JDK HttpClient**.

### 15.1. Testing cookie storage and isolation of two client identities

This example uses **plain HTTP on loopback** solely for testing. Because it is not HTTPS, the server-returned cookie **omits Secure** to exercise basic jar mechanics. In production, sensitive session cookies must use **HTTPS + Secure**, with dedicated HTTPS tests.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Objects;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class JdkSessionCookieIntegrationTest {
    private MockWebServer server;

    @BeforeEach
    void setUp() throws Exception {
        server = new MockWebServer();
        server.start();
    }

    @AfterEach
    void tearDown() throws Exception {
        server.shutdown();
    }

    private HttpClient clientWithFreshJar() {
        CookieManager jar =
                new CookieManager(
                        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
        return HttpClient.newBuilder()
                .cookieHandler(jar)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    private void get(HttpClient client, String path)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(server.url(path).uri())
                .GET()
                .build();
        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());
        assertEquals(200, response.statusCode());
    }

    @Test
    void sameJarKeepsSessionButFreshJarDoesNot() throws Exception {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Set-Cookie",
                        "sid=synthetic-session-A; Path=/; HttpOnly"));
        server.enqueue(new MockResponse().setResponseCode(200));
        server.enqueue(new MockResponse().setResponseCode(200));

        HttpClient clientA = clientWithFreshJar();
        HttpClient clientB = clientWithFreshJar();

        get(clientA, "/login");
        get(clientA, "/orders");
        get(clientB, "/orders");

        RecordedRequest login =
                server.takeRequest(2, TimeUnit.SECONDS);
        RecordedRequest requestA =
                server.takeRequest(2, TimeUnit.SECONDS);
        RecordedRequest requestB =
                server.takeRequest(2, TimeUnit.SECONDS);

        assertNotNull(login);
        assertNotNull(requestA);
        assertNotNull(requestB);
        assertEquals("/orders", requestA.getPath());
        assertEquals("/orders", requestB.getPath());

        String cookieA = Objects.toString(
                requestA.getHeader("Cookie"), "");
        String cookieB = Objects.toString(
                requestB.getHeader("Cookie"), "");

        assertTrue(cookieA.contains("sid=synthetic-session-A"));
        assertFalse(cookieB.contains("synthetic-session-A"));
        assertEquals(3, server.getRequestCount());
    }
}
~~~

**Significance:** Client A receives Set-Cookie and resends sid on the second request. Client B uses a different CookieManager and therefore does not receive session A, even on the same hostname and port. No assertion claims sid is a **valid session on a real auth server**; this tests cookie transport/state.

**Note on HTTP testing:** A production cookie with **Secure** will not work like the plain HTTP loopback example. To test Secure, spin up an HTTPS MockWebServer with a test certificate/trust store while keeping hostname verification enabled. Do not remove Secure in production to "make tests pass."

### 15.2. Testing logout and cookie deletion

On the same jar:

~~~text
Response A: Set-Cookie: sid=A; Path=/; HttpOnly
Request B:  Cookie: sid=A
Response C: Set-Cookie: sid=; Path=/; Max-Age=0
Request D:  Cookie does not contain sid=A
~~~

The test must verify **request D actually does not send sid** and server-side logout **no longer accepts session A**. Do not just assert `CookieStore` size == 0: the store might contain other cookies while the server session remains unrevoked.

### 15.3. Testing Domain/Path isolation

A dedicated test suite can construct:

~~~text
Set-Cookie: sid=example; Path=/app
GET /app/orders      -> cookie is selected
GET /admin           -> does not send this cookie

Set-Cookie: pref=vi; Domain=example.test; Path=/
GET api.example.test -> domain matching per policy
GET evil.example.net -> not sent
~~~

Do not mix testing DNS hostnames with literal loopback domains without an appropriate DNS resolver/test network. **MockWebServer on a localhost port does not automatically create distinct hostnames**; to test exact domains/IDNs, you must control DNS/connectors and TLS peer names in your fixture.

### 15.4. Testing cross-port to avoid confusing cookies with origins

Start two HTTPS servers on the **same hostname but different ports**; if cookie Domain/Path/Secure match, many cookie stores will send the cookie across both ports even though origins differ. This is cookie semantics behavior that must be understood and controlled via **service isolation**; do not write tests expecting cookies to be port-scoped by default.

### 15.5. Testing concurrency and stale Set-Cookie

Deliver two responses to the same identity:

~~~text
Response A: Set-Cookie sid=newer
Response B: Set-Cookie sid=older (arriving later due to network delay)
~~~

A cookie jar may receive response B after A and replace the value under cookie semantics, even though B belongs to an earlier request. If session rotation matters, you need an **application/server generation/version policy** rather than trusting "later-arriving response is newer." For multi-tenancy, run concurrent tests verifying **tenant A/B do not share a jar**.

## 16. Cookie, session, and HTTP cache test matrix

| # | Scenario | What to verify |
| --- | --- | --- |
| 1 | No cookie handler configured in JDK client | Do not assume Set-Cookie is automatically replayed. |
| 2 | CookieManager receives valid Set-Cookie | Next request sends Cookie per scope. |
| 3 | Two separate CookieManagers | No sid leakage between the two identities. |
| 4 | Intentionally sharing one jar across two users | Detect/confirm session overwrite risk and fix with isolation. |
| 5 | Cookie without Domain | Host-only valid, not automatically sent to subdomains. |
| 6 | Domain cookie | Applies domain matching, blocks external domains. |
| 7 | Cookie Domain is a public suffix | Browser/secure implementation rejects per appropriate policy. |
| 8 | Path=/app | Not sent to /admin when path does not match. |
| 9 | Secure cookie | Only sent over secure transport per policy. |
| 10 | HttpOnly cookie | Browser JS cannot read it; HTTP requests can still send it. |
| 11 | Max-Age=0 | Cookie is deleted by matching name/domain/path. |
| 12 | Expired cookie | New request does not send old sid. |
| 13 | Server logout invalidation | Cookie deleted and server rejects old sid. |
| 14 | Login session fixation | Server rotates session ID on login. |
| 15 | SameSite=Strict/Lax/None | Browser behavior across same-site/cross-site flows. |
| 16 | Browser credentials:include | Cookies remain subject to SameSite/CORS/privacy policies. |
| 17 | Java WebClient without browser CORS | Do not treat CORS headers as Java-side authorization. |
| 18 | Missing CSRF token on session POST | Server rejects unsafe operation per contract. |
| 19 | User A's CSRF token used with sid B | Rejected/does not accept mismatched session context. |
| 20 | 302 + Set-Cookie, Location=/home | Jar stores cookie before next GET if policy permits. |
| 21 | 302 to another origin | Do not copy sid/Authorization outside contract. |
| 22 | Host-scoped cookie changing port | Recognize cookies are not port-scoped. |
| 23 | HTTP/2 multiple streams with different sessions | Each stream carries the right cookie for its request. |
| 24 | One tenant uses cookie, another Bearer | Do not mix authentication modes/credentials. |
| 25 | Shared cache GET /profile for A/B | Never return A's body to B. |
| 26 | Response with Set-Cookie and wrong Cache-Control | Detect shared caching risk. |
| 27 | Cache-Control: private/no-store | Shared cache does not store/serve personalized body. |
| 28 | Vary: Cookie | Do not treat as a substitute for identity isolation. |
| 29 | ETag/304 on private profile | Never reuse another user's validator/cache entry. |
| 30 | Mono.cache() used in singleton | Never cache and replay profile across users. |
| 31 | Cookie jar persistence after process restart | Proper storage/secrets policy; do not assume browser defaults. |
| 32 | Session rotation race | Stale Set-Cookie does not silently break new session. |
| 33 | Server session store loses state | Cookie exists but API returns 401; classify properly. |
| 34 | Proxy logs/wiretap | Must not contain raw Cookie or Set-Cookie. |
| 35 | HTTPS redirect to CDN signed URL | Do not send source-session cookie to CDN against policy. |
| 36 | Too many/too large cookies | Enforce memory/header limits; clear error when exceeded. |

### 16.1. Separating tests by layer

- **Unit tests**: cookie matching, cache keys, per-tenant selectors, TTL, logout/rotation decisions.
- **HTTP integration tests**: Set-Cookie/Cookie over sockets, redirects, multiple Set-Cookie headers, headers, status.
- **Browser integration tests**: SameSite, CORS, credentials mode, HttpOnly, partitioning/third-party policies on supported browsers.
- **Resource server security tests**: session invalidation, fixation, CSRF, tenant authorization.
- **Caching tests**: browser/private/shared caches, Vary/ETag, and preventing misdelivered personalized responses.
- **Load/soak tests**: many concurrent sessions, cookie jar memory bounds, session store health, proxy header limits.

**Do not run CSRF/SameSite tests using only JDK HttpClient and conclude browser behavior is correct**: Java lacks full browser navigation/site context.

## 17. Practical architecture: choosing cookies, tokens, and caching for the problem

### 17.1. Website logging in with cookie sessions

~~~text
Browser
  -> HTTPS GET /login
  -> HTTPS POST /login with CSRF protection per contract
  <- Set-Cookie: __Host-sid=...; Path=/; Secure; HttpOnly; SameSite=Lax
  -> GET /dashboard with Cookie: __Host-sid=...
  <- Cache-Control: private, no-store
~~~

The design requires:

1. Unpredictable session ID, rotated after login.
2. Host-only cookie, Secure, HttpOnly, appropriate SameSite; if using `__Host-`, no Domain and `Path=/`.
3. Server-side session expiration, user/tenant authorization, and invalidation on logout.
4. CSRF protection for unsafe operations; do not rely solely on SameSite.
5. Appropriate Cache-Control on personal responses so they do not leak via shared CDNs.
6. Browser integration tests for redirects/OIDC/third-party cookies if applicable.

### 17.2. Machine-to-machine inventory API

~~~text
Service A:
  TokenProvider -> OAuth client_credentials access token
  WebClient inventory -> Authorization: Bearer ...

No browser session cookie required.
No shared CookieJar for user identities.
~~~

For an API accepting only **OAuth Bearer**, enabling CookieManager brings no benefit and increases credential storage surface from unexpected responses. You may choose **ACCEPT_NONE/NO_COOKIES** or leave the transport without a cookie jar. Do not confuse access tokens with session cookies; token audience/scope and refresh lifecycle are managed by `TokenProvider`.

### 17.3. Java batch job integrating a legacy session-based API

A data sync job calling a legacy partner portal that only offers form login and session cookies:

~~~text
Job worker identity: partner-service-account
  -> Valid auth flow with partner
  -> Dedicated cookie jar for that identity
  -> GET/POST API per contract + CSRF token if needed
  -> Detect session expiry/401/login redirect
  -> Bounded re-authentication
  -> Logout/invalidate at end of job if API supports it
~~~

**Do not assume a 302 redirect to /login means API success.** A client with auto-follow enabled can receive an HTML login page with HTTP 200, causing JSON decoding to fail. Check **Content-Type, final URL, session state, HTTP status, and response schema**. A 200 HTML response may indicate an expired session, not a successfully fetched order.

If the job runs across multiple accounts/tenants, create a **cookie jar/session provider per identity**, never a single static CookieManager for all. You may reuse transport connection resources while still isolating credentials per request; concurrency tests are needed for the chosen setup.

### 17.4. API gateway fetching profiles for an incoming user

Do not forward browser cookies directly to every downstream service:

~~~text
Browser -> API Gateway (session cookie for gateway)
Gateway -> Profile Service (downstream credential per contract)
~~~

The gateway must:

- Validate the gateway's own session cookie.
- Obtain a trusted **user/tenant authorization context**.
- Select downstream credentials via OAuth token exchange/delegation or an authorized service identity.
- Avoid blindly copying incoming **Cookie headers** to Profile/Billing/Storage services.
- Avoid using one user's downstream session cookie as a default header for other requests.

The fact that a browser sent a valid session cookie to the gateway does not mean a downstream API accepts that cookie or is authorized to see it.

### 17.5. CDN caching product catalog and personalized pricing

Suppose:

~~~text
GET /catalog/products/SKU-42
  -> Public product name/image, may be public cached if contract permits.

GET /catalog/products/SKU-42/price
  -> Price may depend on user/tenant/coupon.
  -> Private/no-store or cache partitioned by security context.
~~~

Separating **public representations** from **personalized representations** makes caching safer and more effective. Do not share the same URL/cache key across Cookie-dependent responses while ignoring Cookie/session in cache policies.

### 17.6. A session logs out yet the CDN retains the response

If a dashboard returns **Cache-Control: public, max-age=600** violating the contract, server-side logout will not immediately remove the profile cached at the CDN. You must fix **response cache directives**, purge stored entries per incident process, and verify private content is no longer served by shared caches. **Session revocation** and **cache invalidation** are two separate mechanisms.

## 18. Observability and safe cookie/session diagnostics

### 18.1. Metrics to track

| Metric | Meaning | Never put in labels |
| --- | --- | --- |
| **cookie_received_count** | Count of cookie names received per endpoint. | Cookie values/session IDs. |
| **cookie_sent_count** | Count of cookies sent per request. | Raw Cookie header. |
| **session_auth_success/failure** | Ratio of valid session authentications. | Raw user ID or sid. |
| **session_expired/revoked** | Distinguishes expiration from revocation. | Session secret. |
| **session_rotation_count** | Tracks rotations and concurrency races. | Old/new token values. |
| **csrf_rejection_count** | Detects POSTs with missing/invalid CSRF tokens. | Raw CSRF token. |
| **redirect_to_login_count** | Detects lost sessions and HTML login masquerading. | Full Location if it holds state/code/secret. |
| **cache_hit/miss** | Distinguishes private/shared cache behavior. | Cookie values as cache labels. |
| **cache_private_misconfiguration** | Detects unintended public exposure of personalized responses. | PII in response body. |
| **jar_identity_count** | Number of active session jars, observing capacity. | High-cardinality tenant/session keys. |
| **cookie_header_bytes** | Risk of exceeding request header limits. | Raw header bytes in logs. |

The metric names above are a **conceptual model**, not default names emitted by Micrometer/Spring/OkHttp. Choose **low-cardinality** labels: upstream group, route template, HTTP status, auth mode, failure category. Never log sid/tokens even at debug level.

### 18.2. An error-classifying trace

~~~text
operation=portal.getOrders
upstream=legacy-portal
auth_mode=session_cookie
session_cookie_present=true
session_jar_scope=service-account
http_status=302
redirect_category=login_page
outcome=session_expired
network_attempts=1
credential_value=[REDACTED]
~~~

If the API returns 401 when the cookie is present, inspect **server session store TTL, load balancer affinity, rotation, and tenant authorization** rather than assuming the Java client failed to send Cookie. If Cookie is absent, check **Domain/Path/Secure, expiry, jar configuration, and redirect target**.

### 18.3. Debugging workflow when Java loses a session

1. Confirm login actually succeeded, rather than returning an HTML redirect or 401/403.
2. Confirm the response included **Set-Cookie** with Domain/Path/Expires/Max-Age attributes.
3. Verify the client configured **CookieManager/CookieJar** and the right request factory.
4. Verify the cookie was **accepted by the store**, not just present in the header.
5. Verify the subsequent GET targets the matching hostname, path, and secure scheme.
6. Verify the same **jar instance** is used by the same identity rather than recreated per request.
7. If Cookie was sent yet rejected by the server, inspect server-side session state, expiry/rotation/tenant/CSRF.
8. Check whether redirects changed origin, SSO callback, or URL path.
9. Check ingress/reverse proxy and load balancer sticky session behavior.
10. Use **synthetic session IDs** in local tests; never paste real Cookies into tickets/logs.

### 18.4. When cookie jar memory grows abnormally

A long-running Java process may call many domains, receive numerous cookies, or retain per-tenant jars without eviction. Monitor jar/cookie counts, expiry cleanup, active sessions, memory, and file persistence. Do not retain a **new CookieManager per request** without disposal/eviction; conversely, do not merge all identities into one jar to "save memory."

A session store needs a lifecycle: TTL, maximum sessions/entries, quotas, lazy/eager eviction, and secure storage. In multi-instance deployments, do not write raw sid to plain logs or persistent caches without encryption/access controls.

## 19. Misconceptions and anti-patterns to avoid

| Anti-pattern | Why is it dangerous? | Fix |
| --- | --- | --- |
| **Cookie = login session**. | Cookie may just be a preference; session needs server validation. | Distinguish cookie names and auth state. |
| **Session ID = user profile**. | Identifier does not carry/prove all permissions. | Resource server validates session and authorization. |
| **JDK HttpClient automatically has a browser cookie jar**. | Subsequent requests may lack Cookie. | Configure CookieManager if required by API. |
| **WebClient automatically saves all Set-Cookies across subscriptions**. | Session will not be sent on next request. | Dedicated provider/cookie store; test lifecycle. |
| **Shared static CookieManager across all tenants**. | Session A can be sent on operation B. | Isolate jar/credential by identity. |
| **Thread-safe CookieStore means tenant-safe**. | Technical synchronization does not separate access rights. | Partition auth state by tenant/principal. |
| **Creating a new CookieManager per request**. | Does not preserve session; wastes resources. | Controlled reuse per session identity. |
| **Same HTTP connection means same session**. | Pool does not store Cookies; h2 multiplexes many requests. | Per-request cookie selection. |
| **Cookies follow host + port**. | Cookies are not port-scoped; session may cross ports. | Separate hosts and authorization; control origins. |
| **Domain=.example.com only sends to root host**. | Domain cookie can be sent to subdomains. | Use host-only cookies when sharing is unneeded. |
| **Path is a strong security boundary**. | Same-host applications can affect cookies outside assumptions. | Real auth policies and host isolation. |
| **HttpOnly means the server cannot read the cookie**. | HttpOnly only restricts browser-side scripts. | Understand client-side JS vs. HTTP behavior. |
| **Secure and HTTPS guarantee the session cannot be stolen**. | Logs/heap/proxies/replay still pose risks. | Redaction, TTL, session rotation, TLS verification. |
| **SameSite=None means all browsers send third-party cookies**. | Browser privacy/partitioning may block them. | Browser tests and proper login design. |
| **SameSite=Strict eliminates need for CSRF tokens**. | Same-site attack vectors/contexts still exist. | Defense in depth and Origin/CSRF checks. |
| **CORS blocks Java clients**. | CORS is enforced by browsers, not server authorization. | Authenticate/authorize on the server. |
| **Java POSTs using session cookies need no CSRF token**. | Server may require CSRF per contract. | Implement token retrieval flow; do not disable filter recklessly. |
| **Copy browser sid into backend source code**. | Credential exposure and dependency on real user sessions. | OAuth/service identity or secure session provider. |
| **Copy Cookie header across all redirects**. | Leaks session to other origins. | URL-aware cookie jar + per-hop redirect policy. |
| **Remove Secure to run HTTP tests**. | Test config can leak into production. | HTTPS test fixture when asserting Secure. |
| **Split Set-Cookie by comma**. | Expires contains commas, breaking naive parsing. | Proper header APIs/parsers. |
| **Clearing CookieStore means server logged out**. | Session can still be used if sid was copied. | Server-side revoke/invalidate. |
| **Not rotating session ID after login**. | Session fixation. | Regenerate identifier when elevating trust level. |
| **S1 and S2 responses always arrive in creation order**. | Session rotation race, stale overwrite. | Version/generation checks and concurrency policy. |
| **Responses with Set-Cookie cannot be cached**. | Shared caches may still store if directives permit. | Intentional Cache-Control private/no-store. |
| **Vary: Cookie suffices to protect private responses**. | Cache implementation, cardinality, and partitioning can fail. | No-store/private and identity isolation. |
| **Mono.cache() respects HTTP Cache-Control**. | Reactor publisher cache lacks automatic HTTP semantics. | Application-designed cache key/TTL/authorization. |
| **Cache key is only GET URL** for personalized responses. | Serves another user's response. | Do not cache or partition by security context. |
| **301/308 redirects do not affect cache/security**. | Permanent redirects can be cached and go directly to new origin. | Per-hop policy and cache invalidation. |
| **Asserting only HTTP 200 in tests**. | 200 may be an HTML login page or wrong-user cache hit. | Assert Cookie headers, content type, body, and identity. |
| **Log raw Cookie/Set-Cookie for debugging**. | Credentials leak into SIEM/CI/APM. | Redact before logging; use only synthetic cookies. |

### 19.1. Avoid unnecessarily turning an HTTP client into a browser

If an API has a **machine-to-machine token endpoint**, use that API contract rather than mimicking every detail of browser login: hidden HTML forms, browser cookies, MFA, CSRF, JavaScript redirects, SameSite, and third-party storage. Automated "log in as a user" programs are hard to secure and brittle when UI changes.

If a legacy system mandates cookie sessions, encapsulate it in an **adapter with its own session lifecycle, cookie policy, timeouts, redirect policy, metrics, and tests**. Do not let cookies propagate inside a shared HTTP client serving dozens of upstreams.

### 19.2. Do not mechanically swap cookies for Bearer tokens

~~~text
Session-cookie API expects:
  Cookie: sid=...

OAuth resource API expects:
  Authorization: Bearer access_token
~~~

Both may be **bearer-like credentials**, yet their **protocol, expiry, scope, revocation, and transmission rules** differ. There is no rule saying "put the sid value in Bearer and you're done," or "put the OAuth access token in a cookie so the browser protects it automatically."

### 19.3. Public and private caching should be separated by design

To let a CDN cache public data effectively, it is better to separate public endpoints from session-dependent endpoints rather than trying to cache every response and slapping on **Vary: Cookie**. For specialized business data, caching by tenant/permission after security review is possible, but never use an unpartitioned singleton in-memory cache without an identity key.

## 20. Production implementation checklist

1. **Identify the authentication mode** of each upstream: cookie session, OAuth Bearer, API key, mTLS, or contract-supported combinations.
2. **Distinguish cookie values from server-side sessions**; never infer from HTTP 200 that a user is logged in.
3. **Inspect Set-Cookie accurately**, including Domain/Path/Secure/HttpOnly/SameSite/expiry and multiple field lines.
4. **Enforce HTTPS/TLS validation** for session credentials; never disable hostname verification.
5. **Prefer host-only cookies and the `__Host-` prefix** for sensitive browser sessions where appropriate.
6. **Do not treat SameSite as an origin boundary or sole CSRF protection**; apply Origin/CSRF checks when required.
7. **Do not treat CORS as API authentication**; protect the server against non-browser clients as well.
8. **Do not borrow user browser sessions** for integration services when OAuth/service account flows exist.
9. **For JDK HttpClient, configure CookieManager explicitly** or deliberately omit the cookie handler.
10. **For Spring RestClient/RestTemplate, know the actual request factory** and where CookieStore is managed.
11. **For WebClient, pass cookies per request/session** or integrate a vetted cookie provider.
12. **For OkHttp, choose a CookieJar with proper semantics/lifecycle**; never store all Set-Cookies in a List and send them to every host.
13. **Isolate cookies by principal, tenant, and upstream security context**; never share a singleton jar across different users.
14. **Remember cookies are not port-scoped**; they differ from HTTP origins in scheme/host/port boundaries.
15. **Never auto-copy Cookie/Authorization across redirects**; validate every Location, origin/route, and destination.
16. **Limit redirect hops/attempts/deadlines**, and close/release response bodies on each hop.
17. **Handle session expiry, fixation, rotation, and revocation** on both client and server.
18. **Logout must invalidate server state**, not just clear the client-side CookieStore.
19. **If an endpoint requires a CSRF token, the Java client must supply it per contract**; do not remove server filters for convenience.
20. **Do not cache personalized responses in shared caches** without policy and identity separation.
21. **Use Cache-Control: private/no-store according to sensitivity**; do not assume Set-Cookie or Vary: Cookie automatically prevents cache leaks.
22. **Scope ETag/304 and application cache keys by representation/identity**, or avoid caching confidential information.
23. **Do not treat Mono.cache() as an HTTP response cache** or automatic per-user cache.
24. **Define body/header/cookie limits** to prevent memory growth and HTTP 431/request rejections.
25. **Redact Cookie, Set-Cookie, session IDs, signed URLs, and CSRF tokens** before logging/tracing/metrics.
26. **Write unit tests** for cookie selection, session state, expiry, and identity-based policies.
27. **Write socket-level integration tests** verifying Set-Cookie storage and proper Cookie replay.
28. **Write browser tests** for SameSite, HttpOnly, credentialed CORS, and third-party restrictions.
29. **Write caching tests** confirming user A's response is never returned to user B.
30. **Test concurrent sessions, stale rotation, logout, and reverse-proxy affinity** under load and during rolling upgrades.

### Self-check questions

1. Why does a Set-Cookie in a response not automatically guarantee that Java HttpClient will send Cookie on the next request?
2. How does a Session ID differ from a server-side session object?
3. What does HttpOnly prevent, and what does it not prevent?
4. How do a host-only cookie and a cookie with Domain=example.com differ?
5. Is Cookie Path sufficient as a security boundary between two apps sharing the same origin?
6. Why are cookies not port-scoped while HTTP origins distinguish ports?
7. If a browser refuses to send a cookie in a cross-site iframe, will Java WebClient experience the same behavior?
8. Why might SameSite=None; Secure still fail to bypass third-party cookie blocking?
9. How do CORS and CSRF differ? Are Java HTTP clients blocked by CORS like browsers?
10. When a browser fetch uses `credentials: include`, what can still prevent a Cookie from being sent?
11. With JDK, which API should attach CookieManager, and why should a global jar not be used for multiple tenants?
12. Do RestClient/RestTemplate always manage browser-like cookie jars automatically?
13. Does `WebClient.cookie(name, value)` automatically save the cookie for all future requests?
14. Which attributes must an OkHttp CookieJar check before selecting a cookie?
15. If a login response is 302 + Set-Cookie, what must the client do before requesting Location?
16. Why can `GET /orders` returning 200 with an HTML login body still indicate a session error?
17. When a session ID is rotated after login, how do session fixation risks and stale response races differ?
18. Why is clearing local cookies alone insufficient to guarantee logout?
19. Does a response containing Set-Cookie automatically become uncacheable under RFC 9111?
20. How does `Cache-Control: no-cache` differ from `no-store`?
21. Why can `Vary: Cookie` hurt cache hit ratios while still failing to replace privacy isolation?
22. Why can a `304 Not Modified` also leak data between users if the cache key is wrong?
23. What is the risk of using `Mono.cache()` in a singleton service returning user profiles?
24. Which test proves client A and B do not share the same sid despite using the same hostname?
25. When a Java client loses a session, should you check the client CookieStore or server session store first, and based on what evidence?

**Conclusion:** A **Cookie** is an HTTP mechanism for storing and resending data, whereas a **session** is an authentication/state context with its own lifecycle and access rights. Browsers usually manage cookie jars, SameSite, privacy, and CORS/CSRF-related behaviors automatically; Java HTTP clients only possess the mechanisms configured by the application/transport and **do not automatically turn into browsers**. A reliable HTTP integration must keep cookies aligned with **host/domain/path/secure policies and the right user/tenant**, prevent leaks via redirects/logs, manage expiry/logout, and separate **cookie jars, server session stores, response caches, and connection pools**. For personalized data, **Cache-Control/identity isolation** is just as critical as cookie management.

### References

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265) — Set-Cookie, Cookie, Domain, Path, Secure, HttpOnly, and expiration.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — requests/responses, headers, redirects, and status codes.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — Cache-Control, private/no-store, Vary, validation, and shared caches.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — distinguishing Bearer access tokens and cookie auth.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies) — browser cookie basics and security attributes.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie) — cookie attributes, prefixes, SameSite, and partitioning.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) — browser CORS and credentialed requests.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — session IDs, attributes, rotation, expiry, and logout.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) — CSRF tokens, SameSite, and Origin checks.
- [Java SE 21 — CookieManager](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieManager.html) — CookiePolicy and CookieStore handling.
- [Java SE 21 — CookieHandler](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieHandler.html) — cookie request/response interface.
- [Java SE 21 — HttpCookie](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/HttpCookie.html) — cookie attributes and state representation.
- [Java SE 21 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html) — cookieHandler and redirect configuration.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, RestTemplate, and request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — request cookies, response cookies, and reactive response handling.
- [Spring Security — CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html) — CSRF protection in servlet/session applications.
- [OkHttp — Recipes](https://square.github.io/okhttp/recipes/) — OkHttp client usage, CookieJar, and lifecycle.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — testing Set-Cookie/Cookie with a loopback HTTP server.
