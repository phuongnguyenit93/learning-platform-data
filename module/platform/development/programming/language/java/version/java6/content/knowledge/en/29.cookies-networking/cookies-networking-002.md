# HttpCookie, Domain, Path, Secure, and Expiration

## 1. Overview: Cookies in Modern Java

HTTP is a protocol with independent requests. For a browser or HTTP client to carry state across requests, the server can return **`Set-Cookie`**; the client stores that state according to its policy and sends `name=value` pairs in the **`Cookie`** header on subsequent requests.

Java SE has provided **`java.net.HttpCookie`, `CookieHandler`, `CookieManager`, `CookiePolicy`, `CookieStore`** since Java 6; they **still apply in Java SE 26**. The goal of this lesson is how to use them with **current** HTTP cookie rules, rather than recommending RFC 2965 Version/Port/Set-Cookie2 mechanisms as a modern standard. For the Java 11+ HTTP client, `HttpClient.Builder.cookieHandler(...)` explicitly integrates a cookie manager into the client.

A session cookie can be issued in a response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque_token; Path=/; Max-Age=900; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
~~~

The browser receives the response, stores the cookie if valid, and can later send:

~~~http
GET /account/profile HTTP/1.1
Host: shop.example.com
Cookie: __Host-session=opaque_token
~~~

**Note:** the `Cookie` header **does not send back** the `Domain`, `Path`, `Secure`, `HttpOnly`, `Max-Age`, or `SameSite` flags. The server cannot rely solely on the request `Cookie` header to know whether the client actually enforces the cookie policy; the server still needs a session store, authentication, and authorization.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish the `Set-Cookie` response header, the `Cookie` request header, and the `HttpCookie` object in Java.
2. Understand **host-only cookies** when Domain is omitted, **domain-scoped cookies** when Domain is set, and subdomain risks.
3. Explain how `Path`/default path works, segment-boundary matching, and the security limits of Path.
4. Configure `Secure` and `HttpOnly`; understand SameSite, the `__Host-` prefix, and browser attributes not modeled by `HttpCookie`.
5. Compare `Max-Age`, `Expires`, and session cookies; know `getMaxAge()`, `setMaxAge()`, and `hasExpired()`.
6. Avoid using `HttpCookie.toString()` as a `Set-Cookie` response header.
7. Use `CookieManager` and `CookieStore` with `CookiePolicy.ACCEPT_ORIGINAL_SERVER`, and attach `CookieHandler` to Java HttpClient.
8. Test cookie behavior with two compiled/runnable Java 17+ programs with verifiable output.
9. Design session cookies for HTTPS, avoiding session fixation, CSRF, XSS, and sensitive data exposure.

## 2. Browsers, Java Clients, and Servers Have Different Responsibilities

~~~text
Server                         Browser / Java HTTP client
  |                                      |
  | <------- GET /login ---------------- |
  |                                      |
  | -- Set-Cookie: sid=...; ... -------->|
  |                                      |
  |                             Cookie jar checks:
  |                             domain / path / expiry
  |                             secure / policy / SameSite
  |                                      |
  | <--- GET /account; Cookie: sid=... --|
  |                                      |
  | -- Response after session check --->|
~~~

- **Server** issues `Set-Cookie` with scope/expiration and stores session state if needed. The server itself decides whether the token value is valid and whether the user is authorized.
- **Browser** enforces that browser's domain/path/secure/SameSite/third-party/eviction policies.
- **Java HttpClient with CookieManager** has its own cookie jar and policy, but is not a browser. In particular, **SameSite**, **Partitioned/CHIPS**, and third-party tracking controls cannot be fully emulated from `java.net.HttpCookie` alone.

A cookie value is **data sent back by the client**, not proof of authentication. When receiving a session token, the server should look up the token in storage, verify TTL/revocation/authorization, and never trust a role/price/tenant ID inside a cookie just because it appears there.

### 2.1. Multiple Set-Cookie Headers, Not One Cookie Header

Multiple **independent** `Set-Cookie` headers can be issued:

~~~http
Set-Cookie: __Host-session=opaque; Path=/; Max-Age=900; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Max-Age=86400; Secure; SameSite=Lax
~~~

Do not arbitrarily concatenate them with commas; `Expires` contains a comma in its HTTP date, and parsers can mishandle it. Use a server API that supports multi-value response headers, such as `Headers.add("Set-Cookie", value)`.

### 2.2. Attributes Are Not an Encryption Mechanism

`Secure` only restricts the transmission channel, and `HttpOnly` only restricts browser script APIs from reading the cookie. Neither **encrypts** cookies in server logs, memory, storage, response dumps, or backups. Session tokens must be sufficiently random, short-lived, managed server-side, and never appear in URLs or logs.

## 3. Domain: Omitting It Means Host-Only

### 3.1. Host-Only Cookie

Suppose a server at `https://shop.example.com` returns:

~~~http
Set-Cookie: session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Because **no Domain is present**, the browser creates a cookie bound to the **exact host `shop.example.com`**. It is not sent automatically to `api.shop.example.com` or `example.com`. This is the preferred scope for sessions that do not need sharing across subdomains.

### 3.2. Domain-Scoped Cookie

~~~http
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; SameSite=Lax
~~~

If the origin is permitted to set that Domain and the browser accepts it, the cookie can be sent to `example.com` and subdomains such as `shop.example.com` and `api.example.com`. This increases the **attack surface** if any subdomain is compromised. Omit Domain when state sharing is unnecessary.

A server at `shop.example.com` cannot set a cookie for `unrelated.example.net`. Modern browsers normally reject Domains that are **public suffixes** such as `com` and `co.uk`. `Domain=*` is not a valid cookie wildcard. A leading dot in `Domain=.example.com` is ignored under modern rules; write `Domain=example.com` explicitly.

### 3.3. Cookies Are Not Isolated by Port

Cookie scope is fundamentally based on hostname, path, and scheme-related policies, **not using TCP port as a boundary**. Two applications on different ports of the same hostname can still affect cookie scope depending on the situation; do not treat changing ports as a security boundary.

### 3.4. HttpCookie.setDomain and getDomain

~~~java
HttpCookie cookie = new HttpCookie("locale", "vi");
cookie.setDomain("example.com");
System.out.println(cookie.getDomain());
~~~

This is an **illustrative snippet**, not a standalone file; the accessor output is `example.com`. It only sets a property on the **Java object**, and does not generate an HTTP response or force a browser to accept the Domain.

`HttpCookie.domainMatches(...)` still exists, but Java Javadoc describes historical rules related to RFC 2965. Do not use this helper as a full implementation of modern browser rules, public-suffix checks, host-only flags, or third-party policies. When `CookieManager` stores a cookie, it associates the cookie with the origin URI internally; `getDomain()==null` on a manually constructed object does **not** replace full browser verification.

## 4. Path: Segment Boundary, Not Authorization

A cookie with:

~~~http
Set-Cookie: preference=blue; Path=/account; Secure; Max-Age=120
~~~

can be sent to `/account`, `/account/profile`, `/account/orders/1`, but not to `/outside`, `/catalog`, or `/accountant`. The path-match rule in RFC 6265 is **not** simply `requestPath.startsWith(cookiePath)`: `/accountant` lacks the `/` separator after `/account`.

### 4.1. Default Path

If a response comes from `https://example.com/docs/Web/HTTP/index.html` and omits `Path`, the browser computes a default path from the directory, e.g., `/docs/Web/HTTP/`, **not always `/` by default**. Therefore, login cookies intended for the whole host usually must explicitly specify `Path=/`.

### 4.2. Path Does Not Protect Data

`Path=/admin` **does not** replace authorization on `/admin` endpoints. Applications within the same origin may share security context in other ways, and malicious scripts can trigger requests. Always verify user identity, roles, and permissions on the server.

### 4.3. HttpCookie.setPath/getPath

~~~java
HttpCookie cookie = new HttpCookie("pref", "blue");
cookie.setPath("/account");
boolean expectedPath = "/account".equals(cookie.getPath());
~~~

This is an excerpt: it **does not send** the cookie anywhere yet. The cookie handler/browser is the component that selects which cookies apply to each request. The integration test program in section 10 uses a real Java CookieManager to confirm `/account/profile` receives the cookie and `/outside` does not.

## 5. Secure and HttpOnly

### 5.1. Secure

`Secure` instructs the user agent to send the cookie only over a secure channel, typically HTTPS, to avoid sending secrets in unencrypted HTTP requests.

~~~java
HttpCookie cookie = new HttpCookie("sid", "opaque");
cookie.setSecure(true);
boolean secure = cookie.getSecure();
~~~

The excerpt above only sets `Secure` on the object. It **does not enable TLS**, does not turn `http://` into `https://`, does not secure storage/logs, and does not authenticate sessions. In production, issue session cookies over HTTPS with proper HSTS/TLS/proxy setup. Some browsers have an exception for `localhost`, which **does not apply** to public hosts.

### 5.2. HttpOnly

~~~java
HttpCookie cookie = new HttpCookie("sid", "opaque");
cookie.setHttpOnly(true);
boolean httpOnly = cookie.isHttpOnly();
~~~

`HttpOnly` prevents JavaScript on the page from accessing the cookie via `document.cookie`, reducing the chance of session token theft via XSS. However, JavaScript **can still send HTTP requests** and the browser automatically attaches cookies per its credentials/cookie policy. Thus HttpOnly does not replace **XSS prevention, CSRF tokens, Origin checks, or authorization**.

The `setHttpOnly/isHttpOnly` API exists in Java 17/26; it was added after the original Java 6 release, so do not claim every current method existed in JDK 6. The exercises use Java 17+ to keep examples runnable.

### 5.3. Comparison

| Attribute | What It Controls | What It Does Not Guarantee |
| --- | --- | --- |
| `Secure` | Cookie is sent only over a secure scheme per user-agent policy | Does not encrypt server storage/logs, does not provide HTTPS by itself |
| `HttpOnly` | Browser scripts cannot read via document.cookie | Scripts can still send requests; does not stop all XSS/CSRF |
| `Path` | Restricts request URI paths | Does not provide real authorization/isolation |
| `Domain` | Restricts/allows hosts and subdomains | Does not authenticate the request's host identity on the server |
| `Max-Age/Expires` | Client-side retention duration | Does not replace server-side expiry/revocation |
| `SameSite` | Sending conditions in cross-site contexts | Does not guarantee complete CSRF prevention |

## 6. SameSite, __Host-, and Browser Features Without Setters in HttpCookie

### 6.1. SameSite

- `SameSite=Strict`: restricts sending cookies on cross-site requests to the maximum extent.
- `SameSite=Lax`: suitable for many websites because it can allow certain safe top-level navigations while restricting most cross-site background requests.
- `SameSite=None`: intended when cross-site cookies are needed; **must be paired with `Secure`** per browser policy.

SameSite helps mitigate CSRF, but does not replace CSRF tokens, Origin/Referer validation, and XSS defenses.

**Actual API:** `java.net.HttpCookie` in Java SE 26 **does not provide `setSameSite(...)`**. Do not invent that method. To emit SameSite to browsers, use a web framework with its own API or construct a **validated `Set-Cookie` header**. Similarly, `HttpCookie` has no `setPartitioned(...)` setter for modern partitioned/CHIPS cookies.

### 6.2. The __Host- Prefix

For sessions valid strictly on the exact hostname, browsers supporting the `__Host-` prefix require:

1. Being set from a secure origin (HTTPS);
2. Having the `Secure` flag;
3. **No `Domain` attribute**;
4. `Path=/`.

~~~http
Set-Cookie: __Host-session=opaque; Path=/; Max-Age=900; Secure; HttpOnly; SameSite=Lax
~~~

The `__Secure-` prefix requires a secure origin + Secure, but can include Domain if business logic genuinely needs it. MDN also describes `__Http-`/`__Host-Http-` prefixes for HttpOnly; target browser compatibility must be evaluated. Naming a Java cookie starting with `__Host-` **does not automatically enforce** browser rules when calling `new HttpCookie(...)`.

### 6.3. Partitioned/CHIPS Cookies

Modern browsers support `Partitioned` to partition storage by top-level site and require `Secure`. This is a browser policy **not fully reproduced by Java CookieManager**. A Java HTTP client lacks browser navigation frame/site context. When a system relies on cross-site/iframe cookies, test with real browsers.

## 7. Expiration: Max-Age, Expires, and Deletion

### 7.1. Max-Age Is in Seconds

~~~http
Set-Cookie: session=opaque; Path=/; Max-Age=1800; Secure; HttpOnly
~~~

`Max-Age=1800` is a maximum lifetime of **1800 seconds**, not minutes, hours, or days. Note that `setMaxAge(long)` also takes **seconds**, not milliseconds.

### 7.2. Expires Is an Absolute Date/Time

~~~http
Set-Cookie: session=opaque; Path=/; Expires=Wed, 01 Jan 2031 00:00:00 GMT; Secure; HttpOnly
~~~

`Expires` is a UTC/GMT HTTP-date. If both `Max-Age` and `Expires` are present, **Max-Age takes precedence**, per RFC 6265 and Java SE 26 `HttpCookie.getMaxAge()`. Browsers may account for clock skew and reserve the right to evict cookies early due to privacy/memory constraints.

### 7.3. Session Cookies

~~~http
Set-Cookie: session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Without Max-Age/Expires, it is usually a **session cookie**. However, browsers can **restore sessions** after closing/reopening, so do not rely on closing a tab/browser as a guaranteed logout. The server must enforce **absolute TTL, idle timeout, and revocation**.

### 7.4. HttpCookie.getMaxAge and setMaxAge

~~~java
HttpCookie cookie = new HttpCookie("session", "opaque");
cookie.setMaxAge(900L);
long maxAgeSeconds = cookie.getMaxAge(); // 900.
boolean expired = cookie.hasExpired();
~~~

According to Oracle Java SE 26:

| Value | Meaning |
| --- | --- |
| `getMaxAge()==-1` default | No fixed expiry; session-style |
| `setMaxAge(900)` | Maximum lifetime of 900 seconds from creation |
| `setMaxAge(0)` | Immediate expiration / deletion request |
| `hasExpired()` | Checks cookie object age against its Max-Age |

`getMaxAge()` returns the configured/computed **lifetime**, not a live countdown of remaining seconds at call time. If server-side expiration is needed, maintain an `Instant expiresAt` in the session store rather than looking only at cookies from the client.

### 7.5. Max-Age and Expires During HttpCookie.parse()

The `getMaxAge()` Javadoc describes the precedence order:

1. If the application called `setMaxAge(...)`, use that value;
2. otherwise, use the parsed `Max-Age`;
3. if Max-Age is absent, use the seconds computed from the parsed `Expires`;
4. if neither attribute is present, return `-1`.

The example program in section 9 parses both `Max-Age=120` and `Expires=2031`, yielding `120`.

### 7.6. Deletion/Logout

~~~http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
~~~

For the browser to delete the original cookie, you must use **the same name and matching Domain/Path scope**. For example, if the original cookie had `Path=/account`, sending `Path=/` on logout may create/remove a different entry while leaving the old cookie intact. Also **revoke the session server-side**: a client can retain/copy/replay the old value even after the browser deletes it.

## 8. HttpCookie.parse(), toString(), and Header Injection Risk

### 8.1. Methods to Remember

| API | Current Role |
| --- | --- |
| `new HttpCookie(name,value)` | Creates a Java cookie model |
| `HttpCookie.parse(header)` | Parses a Set-Cookie header string into a list of cookies |
| `getDomain()/setDomain()` | Domain attribute |
| `getPath()/setPath()` | Path attribute |
| `getSecure()/setSecure()` | Secure flag |
| `isHttpOnly()/setHttpOnly()` | HttpOnly flag |
| `getMaxAge()/setMaxAge()` | Lifetime in seconds |
| `hasExpired()` | Checks whether expired |
| `getName()/getValue()/setValue()` | Cookie name/value |
| `toString()` | Representation for a **Cookie request header**, not a Set-Cookie response |

`HttpCookie` has historical methods `setVersion`, `setPortlist`, `setComment` for supporting older cookie specifications, but new applications should not be guided to depend on `Set-Cookie2` or Version/Port cookies.

### 8.2. Parsing Set-Cookie

~~~java
List<HttpCookie> cookies = HttpCookie.parse(
    "Set-Cookie: theme=blue; Domain=shop.example.com"
  + "; Path=/account; Max-Age=120; Secure; HttpOnly");
HttpCookie first = cookies.get(0);
~~~

This is an **excerpt**. In practice, you must check the list, name, attributes, origin, and policy. `parse` can return multiple entries or throw `IllegalArgumentException` on invalid syntax; it does not mean a browser will accept the domain/public suffix/prefix. Do not join multiple `Set-Cookie` lines into one comma-separated string.

### 8.3. toString() Does Not Build a Response Header

According to the Javadoc, `HttpCookie.toString()` is a representation of a **cookie request header value**. It must **not** be used to emit a complete response `Set-Cookie`:

~~~java
// Wrong: misses policy for Secure, Path, Max-Age, and SameSite.
responseHeaders.add("Set-Cookie", cookie.toString());
~~~

Use a framework cookie-builder or a builder with strict policy instead. When assembling manually, cookie name/value must be validated not to contain `;`, CR/LF, or control characters to prevent header injection. For session tokens, generate bytes from `SecureRandom` and encode with unpadded Base64URL:

~~~java
byte[] random = new byte[32]; // 256 bit.
new java.security.SecureRandom().nextBytes(random);
String token = java.util.Base64.getUrlEncoder()
        .withoutPadding().encodeToString(random);
~~~

**Excerpt**, without session storage/HTTPS yet. Do not use `Random` or timestamps as session secrets; do not log tokens.

## 9. Runnable Java 17+: HttpCookie, Domain/Path/Secure/Expiration

The `HttpCookieAttributesDemo.java` program has been run on OpenJDK 24 with `--release 17`. It:

- Creates a cookie named `__Host-session` with **host-only intent** (null Domain), `Path=/`, `Secure`, `HttpOnly`, `Max-Age=1800`.
- Uses a builder accepting only URL-safe ASCII name/value, Secure/HttpOnly/Path/no-Domain policy, and SameSite Lax/Strict.
- Verifies that `HttpCookie.toString()` differs from the constructed `Set-Cookie`.
- Parses `Domain=shop.example.com`, `Path=/account`, `Max-Age=120`, and `Expires=2031`, confirming Max-Age precedence.
- Confirms default Max-Age `-1` and that `Max-Age=0` is already expired.

This is an API learning example; **a fixed token is not secure enough for production**. The builder does not verify TLS termination; the application must issue cookies over HTTPS.

### 9.1. File HttpCookieAttributesDemo.java

~~~java
import java.net.HttpCookie;
import java.util.List;

public final class HttpCookieAttributesDemo {
    private static void check(boolean test, String why) {
        if (!test) throw new AssertionError(why);
    }

    private static String setCookieHeader(HttpCookie cookie, String sameSite) {
        // Static application policy: only URL-safe ASCII opaque tokens.
        if (!cookie.getName().matches("[A-Za-z0-9_\\-]+")
                || !cookie.getValue().matches("[A-Za-z0-9_\\-]+")) {
            throw new IllegalArgumentException("Unsafe cookie name/value");
        }
        if (!"/".equals(cookie.getPath()) || cookie.getDomain() != null
                || !cookie.getSecure() || !cookie.isHttpOnly()
                || cookie.getMaxAge() < 0) {
            throw new IllegalArgumentException("Invalid __Host- session policy");
        }
        if (!"Lax".equals(sameSite) && !"Strict".equals(sameSite)) {
            throw new IllegalArgumentException("SameSite must be allowlisted");
        }
        return cookie.getName() + "=" + cookie.getValue()
                + "; Path=/; Max-Age=" + cookie.getMaxAge()
                + "; Secure; HttpOnly; SameSite=" + sameSite;
    }

    public static void main(String[] args) {
        HttpCookie session = new HttpCookie("__Host-session", "opaque_token_42");
        session.setPath("/");
        session.setSecure(true);
        session.setHttpOnly(true);
        session.setMaxAge(1800L);
        check(session.getDomain() == null, "host-only intent");
        check(session.getSecure() && session.isHttpOnly(), "security flags");
        check("/".equals(session.getPath()), "path");
        check(session.getMaxAge() == 1800, "age");
        String header = setCookieHeader(session, "Lax");
        check(header.equals("__Host-session=opaque_token_42"
                + "; Path=/; Max-Age=1800; Secure; HttpOnly; SameSite=Lax"),
                "header");
        System.out.println("host-only-intent=true");
        System.out.println("path=" + session.getPath());
        System.out.println("secure=" + session.getSecure());
        System.out.println("http-only=" + session.isHttpOnly());
        System.out.println("max-age-seconds=" + session.getMaxAge());
        System.out.println("samesite-in-set-cookie=" + header.contains("; SameSite=Lax"));
        System.out.println("toString-is-set-cookie="
                + session.toString().equals(header));

        List<HttpCookie> parsed = HttpCookie.parse(
                "Set-Cookie: preference=blue; Domain=shop.example.com"
                + "; Path=/account; Max-Age=120"
                + "; Expires=Wed, 01 Jan 2031 00:00:00 GMT"
                + "; Secure; HttpOnly");
        check(parsed.size() == 1, "one cookie");
        HttpCookie preference = parsed.get(0);
        check("shop.example.com".equals(preference.getDomain()), "domain");
        check("/account".equals(preference.getPath()), "path");
        check(preference.getMaxAge() == 120, "Max-Age precedence");
        check(preference.getSecure() && preference.isHttpOnly(), "attributes");
        System.out.println("parsed-domain=" + preference.getDomain());
        System.out.println("parsed-path=" + preference.getPath());
        System.out.println("max-age-precedence=" + preference.getMaxAge());

        HttpCookie sessionOnly = new HttpCookie("temporary", "t");
        check(sessionOnly.getMaxAge() == -1, "session age");
        System.out.println("default-max-age=" + sessionOnly.getMaxAge());

        HttpCookie deletion = new HttpCookie("temporary", "x");
        deletion.setMaxAge(0);
        check(deletion.hasExpired(), "zero age expiry");
        System.out.println("zero-max-age-expired=" + deletion.hasExpired());
        System.out.println("tests=PASS");
    }
}
~~~

### 9.2. Compiling and Stdout

~~~bash
javac -encoding UTF-8 --release 17 HttpCookieAttributesDemo.java
java HttpCookieAttributesDemo
~~~

**Exact** tested stdout:

~~~text
host-only-intent=true
path=/
secure=true
http-only=true
max-age-seconds=1800
samesite-in-set-cookie=true
toString-is-set-cookie=false
parsed-domain=shop.example.com
parsed-path=/account
max-age-precedence=120
default-max-age=-1
zero-max-age-expired=true
tests=PASS
~~~

**Explanation:** `host-only-intent=true` is the intent to configure **no Domain**; to get host-only behavior in a browser, Domain must actually be omitted when issuing `Set-Cookie` over HTTPS. `toString-is-set-cookie=false` confirms object serialization does not replace a response builder. `max-age-precedence=120` matches the Javadoc, and `zero-max-age-expired=true` is the immediate-deletion state. Do not infer from this fixture that every browser handles cookie prefixes/SameSite the same way as a Java object.

## 10. CookieManager, CookieStore, CookiePolicy, and HttpClient

### 10.1. Roles of the Classes

- `CookieHandler` defines `get(uri,requestHeaders)` to supply cookies for outgoing requests and `put(uri,responseHeaders)` to receive cookies from responses.
- `CookieManager` is an implementation holding a `CookieStore` and a `CookiePolicy`.
- `CookieStore` stores `HttpCookie` instances, retrieves cookies for a URI, and cleans up expired entries.
- `CookiePolicy.ACCEPT_ORIGINAL_SERVER` is the default policy, restricting acceptance to the original server. `ACCEPT_ALL` is inappropriate without a very clear reason and trust controls; `ACCEPT_NONE` rejects all cookies.

For Java 11+ HttpClient, use a dedicated instance:

~~~java
CookieManager manager =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
HttpClient client = HttpClient.newBuilder()
        .cookieHandler(manager)
        .build();
~~~

This is an excerpt. It is better than arbitrarily calling `CookieHandler.setDefault(...)` for the whole JVM when multiple libraries share the same process. The default CookieManager uses an **in-memory store**, and does not automatically provide a persistent browser profile or server-side session management.

### 10.2. What CookieManager Does NOT Guarantee

- Does not fully simulate **SameSite, third-party cookies, CHIPS/Partitioned, or browser storage eviction**.
- Does not replace browser security testing when implementing web login, OAuth redirects, iframes, or CSRF protection.
- Does not evaluate roles/authorization for the server.
- Does not guarantee persistence across JVM restarts when using the in-memory store.
- Does not replace memory/TTL cleanup limits, redirect controls, and proxy settings.
- Does not automatically add response attributes like SameSite to `HttpCookie`.

The cookie jar can hold credentials; avoid dumping `manager.getCookieStore().getCookies()` into application logs.

## 11. Runnable Java 17+: Loopback Client/Server and Cookie Scope

The `CookieManagerHttpClientDemo.java` program executes an integration flow without using the Internet:

1. Creates a JDK `HttpServer` on `127.0.0.1` port `0`.
2. `GET /login` returns `Set-Cookie: preference=blue; Path=/account; Max-Age=120; HttpOnly`.
3. Java `HttpClient.cookieHandler(manager)` automatically stores the cookie.
4. `GET /account/profile` sends back the cookie within Path scope.
5. `GET /outside` does not send the cookie outside scope.
6. Separately creates a `Secure` cookie for logical `https://api.example.com` via `CookieManager.put`, verifying `get(HTTPS)` returns the cookie and `get(HTTP)` does not, **without connecting to the Internet**.
7. Shuts down the server and executor in `finally`.

The `preference` cookie on loopback HTTP is only for testing Path, **not a production session/login**. Never transmit a real session secret over HTTP.

### 11.1. File CookieManagerHttpClientDemo.java

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class CookieManagerHttpClientDemo {
    static void send(HttpExchange ex, String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set("Content-Type", "text/plain; charset=utf-8");
        ex.sendResponseHeaders(200, bytes.length);
        try (OutputStream out = ex.getResponseBody()) {
            out.write(bytes);
        }
    }

    static boolean present(String name, Map<String, List<String>> headers) {
        return headers.getOrDefault("Cookie", List.of()).stream()
                .anyMatch(value -> value.contains(name + "="));
    }

    static void check(boolean test, String why) {
        if (!test) throw new AssertionError(why);
    }

    public static void main(String[] args) throws Exception {
        CookieManager manager = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
        ExecutorService workers = Executors.newFixedThreadPool(2);
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 16);
        server.createContext("/login", ex -> {
            try (ex) {
                ex.getResponseHeaders().add("Set-Cookie",
                        "preference=blue; Path=/account; Max-Age=120; HttpOnly");
                send(ex, "created");
            }
        });
        server.createContext("/account", ex -> {
            try (ex) {
                send(ex, ex.getRequestHeaders()
                        .getFirst("Cookie") == null ? "missing" : "received");
            }
        });
        server.createContext("/outside", ex -> {
            try (ex) {
                send(ex, ex.getRequestHeaders()
                        .getFirst("Cookie") == null ? "missing" : "received");
            }
        });
        server.setExecutor(workers);
        server.start();
        try {
            String origin = "http://127.0.0.1:" + server.getAddress().getPort();
            HttpClient client = HttpClient.newBuilder()
                    .cookieHandler(manager)
                    .connectTimeout(Duration.ofSeconds(2))
                    .build();
            HttpResponse<String> login = client.send(
                    HttpRequest.newBuilder(URI.create(origin + "/login"))
                            .timeout(Duration.ofSeconds(5)).GET().build(),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            check(login.statusCode() == 200, "login");
            check(manager.getCookieStore().getCookies().size() == 1, "stored");

            HttpResponse<String> inScope = client.send(
                    HttpRequest.newBuilder(URI.create(origin + "/account/profile"))
                            .timeout(Duration.ofSeconds(5)).GET().build(),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            HttpResponse<String> outside = client.send(
                    HttpRequest.newBuilder(URI.create(origin + "/outside"))
                            .timeout(Duration.ofSeconds(5)).GET().build(),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            check("received".equals(inScope.body()), "in-scope cookie");
            check("missing".equals(outside.body()), "out-of-scope cookie");

            manager.put(URI.create("https://api.example.com/login"),
                    Map.of("Set-Cookie", List.of(
                            "session=secret; Path=/; Max-Age=120; Secure; HttpOnly")));
            check(present("session", manager.get(
                    URI.create("https://api.example.com/account"), Map.of())),
                    "HTTPS secure cookie");
            check(!present("session", manager.get(
                    URI.create("http://api.example.com/account"), Map.of())),
                    "HTTP must not receive Secure cookie");

            System.out.println("cookie-stored=" + (manager.getCookieStore().getCookies().size() == 2));
            System.out.println("account-path-received=" + inScope.body().equals("received"));
            System.out.println("other-path-received=" + outside.body().equals("received"));
            System.out.println("secure-over-https=true");
            System.out.println("secure-over-http=false");
            System.out.println("tests=PASS");
        } finally {
            server.stop(1);
            workers.shutdown();
            if (!workers.awaitTermination(5, TimeUnit.SECONDS)) workers.shutdownNow();
        }
    }
}
~~~

### 11.2. Compiling/Running

Because the program uses `com.sun.net.httpserver.HttpServer`, include the `jdk.httpserver` module:

~~~bash
javac -encoding UTF-8 --release 17 --add-modules jdk.httpserver CookieManagerHttpClientDemo.java
java --add-modules jdk.httpserver CookieManagerHttpClientDemo
~~~

**Exact** stdout, run successfully on OpenJDK 24:

~~~text
cookie-stored=true
account-path-received=true
other-path-received=false
secure-over-https=true
secure-over-http=false
tests=PASS
~~~

**Interpretation:** CookieManager stored both cookies for the two origins in the fixture; `/account/profile` was sent the preference cookie while `/outside` was not; the Secure cookie was selected by `CookieManager.get` only for the HTTPS URI. The HTTPS check only exercises in-memory cookie filtering and **does not send requests to api.example.com**. Do not use this result in place of browser SameSite/third-party tests.

### 11.3. HttpServer Must Emit Set-Cookie, Not Cookie

The `/login` response uses `ex.getResponseHeaders().add("Set-Cookie", "...")`. For two cookie values, you must call `add` twice instead of `set` overwriting them. Never put strings from untrusted requests into headers. For sensitive data, HTTPS is mandatory; the localhost HTTP demo is only for learning how cookies are transmitted/received.

## 12. Secure Session Workflow in a Real Application

### 12.1. Login

A web application using cookie sessions typically:

1. Accepts login over HTTPS and authenticates user/MFA per policy.
2. Generates a session token using `SecureRandom` with sufficient entropy, safely encoded in the cookie value.
3. Stores the session server-side (user ID, issuedAt, expiresAt, idle timeout, revokedAt, scopes).
4. Emits `Set-Cookie` with an appropriate name/prefix, **no Domain** if subdomains are not needed, `Path=/` for host-level sessions, **Secure**, **HttpOnly**, **SameSite=Lax/Strict**, and bounded `Max-Age`.
5. Rotates the token after login, privilege elevation, password reset, or sensitive events to mitigate session fixation.
6. Never logs tokens or places them in URLs, metrics labels, or browser-accessible content.
7. Combines TLS/HSTS, CSRF protection, XSS prevention, and per-request authorization.

### 12.2. Every Request

- Read the cookie value, but treat it as client-controlled data.
- Look it up in the session store, verifying not-expired, not-revoked, and matching tenant/user.
- Check permissions for the specific action/resource; a valid token does **not** automatically grant all privileges.
- Extend the session in a controlled way if using sliding expiration, still enforcing an absolute expiry.
- Monitor for credential stuffing/replay/rate limits and protect logs.
- If the cookie is missing or invalid, return an appropriate auth status; do not leak sensitive details.

### 12.3. Logout

- Revoke the session token on the server.
- Emit a deletion `Set-Cookie` with the **same name, Domain, and Path scope** along with `Max-Age=0`.
- If multiple cookies share the same name with different paths/domains, handle all of them with an explicit policy.
- Test that the old token is rejected **even if the client still attempts to send the Cookie header**.
- Manage all-device logout, refresh token families, and credential rotation if required by business logic.

### 12.4. What About Stateless Cookies/JWTs?

A signed/encrypted stateless cookie requires its own measures for key rotation, replay protection, issuer/audience checks, expiration, revocation, size limits, and signing algorithms. **`HttpCookie` only represents HTTP metadata**; it neither signs nor encrypts values. Never turn `name=value` directly into authorization because the client can tamper with it.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `HttpCookie.toString()` as Set-Cookie | Drops Secure/Path/Max-Age/SameSite | Use a policy-enforcing builder |
| Setting Domain for every session | Broadly shared with subdomains | Use host-only when possible |
| Using `Domain=*` | Not a valid wildcard | Specific, minimal Domain |
| Treating `Path` as access permission | Leads to authorization bugs | Validate permissions in backend |
| `Path=/account` and logout `Path=/` | Stale cookie may remain | Match the exact scope |
| Setting Secure while server uses HTTP | Neither traffic nor logic is secure | HTTPS is mandatory |
| Forgetting Secure on session cookies | Credentials may be sent over HTTP | Secure + TLS/HSTS |
| Forgetting HttpOnly on tokens | JavaScript can read tokens | HttpOnly + XSS defenses |
| Treating HttpOnly as CSRF defense | JS can still trigger requests | CSRF tokens/Origin |
| SameSite=None without Secure | Browser rejects or ignores | SameSite=None; Secure |
| Calling `cookie.setSameSite(...)` | HttpCookie has no such method | Framework Set-Cookie |
| Treating Max-Age as milliseconds | Severely wrong expiry | Max-Age is in **seconds** |
| Treating getMaxAge as remaining seconds | Broken TTL logic | Server `expiresAt` |
| Trusting browser close always deletes cookies | Session restore can retain them | Server expiry/revocation |
| Clearing only client cookie on logout | Old token stays valid | Revoke on the server |
| Joining multiple Set-Cookie with commas | Mis-parses Expires | Separate header per cookie |
| Putting user input in headers | Header injection | ASCII allowlist/escaping |
| Tokens from timestamps/Random | Predictable | SecureRandom with enough entropy |
| Logging the Cookie header | Leaks sessions | Redaction/omission |
| Using `CookiePolicy.ACCEPT_ALL` by default | Overly permissive cookie acceptance | ACCEPT_ORIGINAL_SERVER |
| Treating CookieManager identically to a browser | SameSite/Partitioned differ | Browser integration tests |
| Writing cookie jar to plaintext disk | Credential disclosure | Secure storage/retention |
| Duplicate cookie same name different scope | Server picks wrong session | Clear naming/scoping |

## 14. Testing Checklist

| Scenario | Expected Result |
| --- | --- |
| Host-only cookie | Not sent to other subdomains |
| `Domain=example.com` | Can be sent to eligible subdomains |
| Domain mismatched with origin | Rejected by browser |
| Domain is a public suffix | Rejected by browser per policy |
| `Path=/account` | Matches `/account/profile` |
| `Path=/account` | Does not match `/accountant` or `/outside` |
| Path omitted | Browser uses default directory |
| Secure over HTTPS | Sent if other constraints match |
| Secure over HTTP | Not sent, except specific local browser exceptions |
| HttpOnly | Unreadable via `document.cookie` |
| SameSite Lax/Strict/None | Correct behavior in cross-site contexts |
| SameSite=None without Secure | Rejected by browser |
| `__Host-` missing Secure/`Path=/` | Rejected by prefix-supporting browsers |
| `__Host-` declaring Domain | Rejected by browser |
| Both Max-Age and Expires present | Max-Age takes precedence |
| `Max-Age=0` | Matching-scope cookie is deleted |
| No Max-Age/Expires | Session cookie; server TTL still applies |
| Session restore | Does not bypass server expiration |
| CookieManager+HttpClient | Cookie jar automatically attaches matching scope |
| Header injection | Unsafe name/value is rejected |
| Multiple Set-Cookie | No cookies are lost |
| Logout | Server revocation and client deletion |
| Manual replay of expired/revoked session | Backend still rejects |
| Java JDK upgrade | Parser/policy behavior matches tests |
| Browser differences | Test actual Chromium/Firefox/WebKit |
| Logs | Cookies/tokens are not written out |

### 14.1. Do Not Treat Java Tests as a Browser Conformance Suite

CookieManager is a Java HTTP cookie handler, not a full browser. When building web applications, test `SameSite`, public-suffix rules, cookie prefixes, partitioning, third-party flows, OAuth redirects, logout, and mobile webviews in real browsers. Browser behaviors can change across versions and feature flags; verify against the current deployment environment.

### 14.2. A Secure Cookie Does Not Mean a Secure Session

Even a `Set-Cookie` with proper Secure/HttpOnly/SameSite still requires **server-side TTL, identity/session fixation prevention, CSRF, XSS controls, and authorization**. Security does not live solely in HTTP header strings.

## 15. Self-Assessment Questions

**1.** How does `Set-Cookie` differ from `Cookie`?

**Answer:** `Set-Cookie` is in the response and carries attributes; `Cookie` is in the request and carries `name=value` pairs.

**2.** Is a cookie without Domain sent to every subdomain?

**Answer:** No, browsers use host-only scope.

**3.** What is the risk of `Domain=example.com`?

**Answer:** Scope expands to matching subdomains, increasing the attack surface if any subdomain is untrusted.

**4.** Does `Path=/account` match `/accountant`?

**Answer:** No, because of path segment boundaries.

**5.** Does Path replace authorization?

**Answer:** No, the server must verify identity and permissions.

**6.** Does Secure automatically enable HTTPS?

**Answer:** No. It is a cookie-sending attribute; the backend must provide proper TLS.

**7.** Does HttpOnly block all JavaScript requests?

**Answer:** No, it stops JS from reading the cookie directly, not the browser from sending the cookie per request policy.

**8.** What must accompany `SameSite=None`?

**Answer:** `Secure` and real HTTPS.

**9.** Does `HttpCookie` have `setSameSite` and `setPartitioned`?

**Answer:** Those setters do not exist in Java SE 26.

**10.** Does `Max-Age=60` mean one minute or 60 days?

**Answer:** 60 seconds.

**11.** When both Max-Age and Expires are present, which takes precedence?

**Answer:** Max-Age.

**12.** Does `getMaxAge()` count down?

**Answer:** No, it returns the configured/computed lifetime value.

**13.** Does the default `Max-Age=-1` guarantee closing the tab logs the user out?

**Answer:** No; browser session restore and server policy are independent.

**14.** Why shouldn't `HttpCookie.toString` be used to create `Set-Cookie`?

**Answer:** Per the Javadoc, it is a request cookie header representation, not a full response header with attributes.

**15.** Does `CookieManager` replace a server-side session store?

**Answer:** No. It only manages cookies inside the Java client.

**16.** When a cookie is deleted on the client, does the server still need to revoke the token?

**Answer:** Yes, if the token could still be replayed or stolen.

### Exercises

1. Run both Java programs; compare actual stdout.
2. Change `Max-Age=120` to `3600` in the parsed header, confirming precedence over Expires.
3. Change `setMaxAge(1800)` to `0` and call `hasExpired()`.
4. Replace `Domain=shop.example.com` with a parent domain and explain the browser scope difference.
5. Change `Path=/account` to `/` in the CookieManager demo and predict `/outside`.
6. Try `/accountant` to explore path segment boundaries and test further in a browser.
7. Add validation rejecting token name/value containing CR/LF/semicolons in the builder.
8. Generate a session token with `SecureRandom` + `Base64URL` and do not print it to logs.
9. Add a second `Set-Cookie` on the HTTP server; inspect `CookieStore`.
10. Add a logout endpoint deleting the exact cookie name/path with `Max-Age=0` and revoking server state.
11. Build a real HTTPS integration test suite for `Secure` and the `__Host-` prefix.
12. Test `SameSite=Lax/Strict/None` across browser cross-site flows.
13. Write a backend session store with idle timeout and absolute expiry.
14. Have a client send a `Cookie` header with a revoked token; ensure the backend returns an appropriate 401/403.
15. Test Java CookieManager across HTTP redirects with a strict policy, without using `ACCEPT_ALL`.
16. Benchmark a large CookieStore and measure cleanup/memory.
17. Compare Java 17/Java 26 Javadocs and modern browsers to avoid designing around legacy RFC 2965.

## 16. Official Applicable Documentation

- [Oracle Java SE 26 — HttpCookie](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/HttpCookie.html): constructors, parse, domain/path/secure, HttpOnly, Max-Age/Expires/hasExpired, and toString.
- [Oracle Java SE 26 — CookieManager](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookieManager.html): client cookie management.
- [Oracle Java SE 26 — CookieStore](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookieStore.html): storing and retrieving cookies, expired cookies.
- [Oracle Java SE 26 — CookiePolicy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookiePolicy.html): ACCEPT_ORIGINAL_SERVER, ACCEPT_NONE, ACCEPT_ALL.
- [Oracle Java SE 26 — CookieHandler](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookieHandler.html): get/put hooks.
- [Oracle Java SE 26 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): per-client `cookieHandler`.
- [Oracle Java SE 26 — HttpServer](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): JDK HTTP server demo.
- [Oracle Java SE 26 — HttpExchange](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): response headers.
- [Oracle Java SE 26 — SecureRandom](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/SecureRandom.html): generating session tokens.
- [Oracle Java SE 26 — Base64](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Base64.html): URL-safe encoding.
- [Oracle Java SE 17 — HttpCookie](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/HttpCookie.html): Java 17 target.
- [IETF RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): domain/path/Max-Age/Expires/Secure and HTTP cookie semantics.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): SameSite, `__Host-` prefix, Partitioned.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): browser cookie behavior.
- [MDN — Secure cookie configuration](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/Cookies): cookie security recommendations.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): server session security.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): state-changing requests.

**Remember:** Java's `HttpCookie` **remains current** but is not a browser. **No Domain** indicates host-only intent; **Path** is a sending scope, not authorization; **Secure** requires real HTTPS; **HttpOnly** reduces the risk of scripts reading tokens; **SameSite** must be added via a framework/header builder, not via a `HttpCookie.setSameSite` method. **Max-Age takes precedence over Expires**, `getMaxAge()` does not count down, and `Max-Age=0` deletes matching-scope cookies. `HttpCookie.toString()` is **not a complete Set-Cookie**, and client cookie lifetime **does not replace server-side session expiration/revocation**.
