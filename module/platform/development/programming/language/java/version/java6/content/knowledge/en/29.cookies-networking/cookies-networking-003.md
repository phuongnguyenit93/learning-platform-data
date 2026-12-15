# CookiePolicy, CookieStore, and Custom Storage in Java 17+

## 1. The Problem: When to Accept Cookies, Where to Store Them, and Whom to Send Them To?

A Java application acting as an **HTTP client** often calls services with login sessions, internal dashboards, APIs, or admin pages. The server sends a `Set-Cookie` header; the client must decide **whether to save the cookie**, **how long to keep it**, and **which cookies are allowed to be sent back** when calling the next URL. If an application handling multiple accounts or tenants shares a single cookie jar, login session cookies can be sent to the wrong user or wrong service.

Four Java APIs that remain current in **Java 17+ and JDK 25**:

- `java.net.CookiePolicy`: checks whether **a newly received cookie** should be accepted.
- `java.net.CookieStore`: stores, looks up, replaces, expires, and removes `HttpCookie` objects.
- `java.net.CookieManager`: coordinates policy and store, turning response `Set-Cookie` headers into stored cookies and generating request `Cookie` headers.
- `java.net.http.HttpClient.Builder.cookieHandler(...)`: attaches a dedicated `CookieManager` to a modern HTTP client.

Key point: **accepting, storing, and sending back are three distinct decisions**. Changing `CookiePolicy` to `ACCEPT_NONE` stops accepting **future** cookies, but **does not delete already-stored cookies**. A custom `CookieStore` does not automatically replace the initial acceptance logic of `CookiePolicy`. And `HttpClient` uses the intended jar only when you attach the right handler.

~~~text
Server HTTP response
    Set-Cookie: session=...; Path=/private; Secure; HttpOnly; Max-Age=120
                         |
                         v
                  CookieManager.put
                         |
                 CookiePolicy.shouldAccept
                   /               \
                accept            reject
                  |                 |
            CookieStore.add     do not store
                  |
              in-memory jar
                  |
      HttpClient request to matching URI
                  |
             CookieManager.get
                  |
             CookieStore.get
                  |
        Domain/Path/Secure/expiry filtering
                  |
                  v
           Cookie: session=...
~~~

`CookiePolicy` is **not** a server-side access-control check; a cookie is only a state carrier. The server must still verify the session token and enforce authorization independently.

## 2. Class Map and Module Scope

| Class/Interface | Module | Role |
| --- | --- | --- |
| `CookieHandler` | `java.base` | Cookie-handling API at the HTTP headers boundary |
| `CookieManager` | `java.base` | `CookieHandler` implementation coordinating policy/store |
| `CookiePolicy` | `java.base` | Decides accept/reject for incoming cookies |
| `CookieStore` | `java.base` | HTTP cookie storage and lifecycle |
| `HttpCookie` | `java.base` | Cookie name/value, domain/path, flags, and max-age |
| `HttpClient` | `java.net.http` | Java 11+ HTTP client with `Builder.cookieHandler` |
| `HttpURLConnection` | `java.base` | Older HTTP client still usable; tied to global `CookieHandler` |
| `HttpServer` | `jdk.httpserver` | Embedded server used in loopback integration tests |

`java.net.CookiePolicy` is unrelated to `java.security.Policy` or browser JavaScript cookie policies. The server API `com.sun.net.httpserver.HttpServer` is a separate component: it emits `Set-Cookie`, whereas `CookieManager` in this lesson runs on the **client side**.

Using `CookieManager` in the right place reduces manual state management:

~~~java
CookieManager manager = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(manager)
        .build();
~~~

This snippet is valid inside a method with appropriate imports. `store=null` instructs the JDK to create the default **in-memory CookieStore**. If `policy=null`, the default policy is also `ACCEPT_ORIGINAL_SERVER`. `CookieManager()` is equivalent to the constructor with two `null` arguments.

**Do not** misuse `CookieHandler.setDefault(...)` to manage multi-user sessions, because it alters the default handler for components using global state in the JVM. In Java 17+, prefer `HttpClient.Builder.cookieHandler(manager)` to build separate jars per client/tenant/session.

## 3. Set-Cookie Differs from Cookie, and Why Attributes Exist

A server may send:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=abc123; Path=/account; Max-Age=1800; Secure; HttpOnly
Content-Type: text/plain; charset=UTF-8

OK
~~~

Once accepted by policy, an HTTPS request within the matching scope may send:

~~~http
GET /account/me HTTP/1.1
Host: api.example.test
Cookie: sid=abc123
~~~

`Set-Cookie` carries storage and scoping directives, while `Cookie` normally carries the `name=value` pairs to send back. Clients do not send `Secure`, `Path`, or `HttpOnly` attributes back as proof of authentication. Those attributes are enforced on the client/browser when deciding whether to store and send the cookie.

| Attribute | Meaning | What to Avoid |
| --- | --- | --- |
| `Name=Value` | State data | Putting passwords or credentials in logs |
| `Domain` | Domain/subdomain scope | Accepting an overly broad domain |
| `Path` | Path scope for sending cookies | Treating Path as an authorization mechanism |
| `Secure` | Restricts sending to secure connections, usually HTTPS | Treating Secure as a substitute for TLS certificate validation |
| `HttpOnly` | For browsers, blocks certain non-HTTP APIs from reading the cookie | Thinking Java code cannot read the cookie jar |
| `Max-Age` | Relative lifetime (seconds), 0 to expire, -1 usually session | Treating this number as an absolute timestamp |
| `Expires` | Expiration timestamp in the header | Ignoring differences from Max-Age |
| `SameSite` | Restricts cross-site requests in browsers | Assuming Java CookieManager enforces it like Chrome |
| `Partitioned` | Separates cookies by partitioning context | Assuming Java HttpCookie models full partition keys |

When sending multiple cookies, use **separate `Set-Cookie` headers**, and do not arbitrarily merge them with commas, especially when `Expires` contains a comma:

~~~http
Set-Cookie: sid=...; Path=/; Secure; HttpOnly
Set-Cookie: lang=vi; Path=/; Secure
~~~

This sample is illustrative and contains no real tokens.

## 4. `CookiePolicy`: Three Built-In Policies

`CookiePolicy` is a functional interface with the method:

~~~java
boolean shouldAccept(URI uri, HttpCookie cookie);
~~~

Three public choices:

~~~java
CookiePolicy.ACCEPT_ALL
CookiePolicy.ACCEPT_NONE
CookiePolicy.ACCEPT_ORIGINAL_SERVER
~~~

| Policy | Main Behavior | When Appropriate |
| --- | --- | --- |
| `ACCEPT_ALL` | Allows accepting all cookies passed to the callback | Only when sources are controlled; not a secure default |
| `ACCEPT_NONE` | Does not store new cookies | Stateless client or actively rejecting cookies |
| `ACCEPT_ORIGINAL_SERVER` | Accepts only cookies from the original server per JDK implementation | Useful baseline; does not replace a modern browser cookie security profile |

`CookiePolicy.ACCEPT_ORIGINAL_SERVER` **does not automatically verify certificate/TLS chains, SameSite, public suffixes, or partitioning like a browser**. For sensitive services, write a stricter custom policy, for example:

~~~java
CookiePolicy strict = (uri, cookie) ->
        "https".equalsIgnoreCase(uri.getScheme())
        && "api.example.test".equalsIgnoreCase(uri.getHost())
        && cookie.getSecure()
        && cookie.isHttpOnly()
        && cookie.getMaxAge() > 0
        && cookie.getMaxAge() <= 3600
        && CookiePolicy.ACCEPT_ORIGINAL_SERVER.shouldAccept(uri, cookie);
~~~

This is an excerpt from the program in section 8. It **intentionally** accepts only Secure+HttpOnly cookies with a lifetime of 1–3600 seconds from the exact HTTPS host. This policy **rejects session cookies with `Max-Age=-1`**, fitting a strict demo rather than a universal rule for every app. If business requirements need session cookies, adjust the `Max-Age` condition per approved policy.

Criteria to consider for a custom policy:
1. Which schemes are allowed: HTTPS only, or loopback exceptions?
2. Which hosts/origins are on the allowlist? Should IDN/IPv6 be canonicalized?
3. Does the cookie have an overly broad `Domain`? Host-only, subdomain policy, and PSL?
4. Are `Secure`, `HttpOnly`, and a maximum TTL required for session tokens?
5. Are session cookies without Max-Age accepted?
6. Could tokens/personal information be sent to unrelated endpoints?

**Important warning:** `CookiePolicy` decides during `CookieManager.put(...)`, i.e., **receiving** `Set-Cookie`; it is not invoked as an authorization callback on every outgoing request. Previously stored cookies can still appear in `CookieManager.get(...)` after the policy changes.

~~~java
manager.setCookiePolicy(CookiePolicy.ACCEPT_NONE);
// Blocks new cookies; old cookies remain stored.
boolean cleared = manager.getCookieStore().removeAll();
~~~

Per the Javadoc, `setCookiePolicy(null)` does not change the existing policy; do not treat it as “reset to default”.

## 5. `CookieStore`: All Six Operations

The storage interface contract:

~~~java
void add(URI uri, HttpCookie cookie);
List<HttpCookie> get(URI uri);
List<HttpCookie> getCookies();
List<URI> getURIs();
boolean remove(URI uri, HttpCookie cookie);
boolean removeAll();
~~~

**`add`:** receives a cookie, optionally associated with a `URI` or `uri=null` if the cookie already has Domain/Path. When an equivalent cookie already exists, the store should replace it according to identity semantics. `HttpCookie.equals` checks name/domain/path; cookies with the same name on two domains/paths can coexist. Do not use a `Map<String, String>` keyed only by name.

**`get(uri)`:** returns valid cookies associated with the URI/domain per the store contract. `CookieManager.get(uri, requestHeaders)` also converts them into request headers and checks additional scope rules like Path/Secure per implementation. The two methods **are not identical** and do not return the same data type.

**`getCookies()`:** returns all unexpired cookies. The Javadoc states the returned list cannot be modified. However, `HttpCookie` is **mutable**; if a store exposes internal objects directly, outside code could call `setValue` or `setPath` and corrupt state. The custom store in this lesson returns snapshot clones.

**`getURIs()`:** lists the URIs associated with cookies, not a list of every host that could match a Domain. With `add(null, cookie)`, a cookie may have no URI association.

**`remove(uri,cookie)`:** removes the matching cookie, returning true if it existed and was removed. For URI-associated cookies, pass the matching URI; an arbitrary URI is not guaranteed to remove properly.

**`removeAll()`:** clears the entire jar, returning true if changed. This is a **local client-side** action and does not revoke a server session/token.

**Expiration:** the store is responsible for not returning expired cookies. `HttpCookie.hasExpired()` and `getMaxAge()` help check this; a persistent store must take extreme care when converting Max-Age into an absolute expiration timestamp across restarts. Never restore an old Max-Age as a fresh unbounded lifetime.

## 6. Why Use Composition to Write a Custom Store?

To write a complete custom cookie jar from scratch, you would have to implement Domain/Path matching, expiry, Host-only, Secure, cookie prefixes, public suffixes, same-name cookies with different scopes, thread safety, TTL, and cleanup. It is very easy to write a flawed Map that sends a session cookie to a different domain.

This lesson uses **composition**: writing `BoundedCookieStore implements CookieStore` while **delegating basic matching operations** to the in-memory CookieStore created by `new CookieManager().getCookieStore()`:

~~~text
CookieManager
    |
    +-- CookiePolicy: accept/reject new cookies
    |
    +-- BoundedCookieStore implements CookieStore
             |
             +-- delegate JDK in-memory CookieStore
             +-- active cookie count quota
             +-- name+value length quota
             +-- clone objects on add and get
             +-- synchronized operations
             +-- remove, removeAll, expire via delegate
~~~

Important limitations:
- The `maxChars` quota counts **Java UTF-16 code units** of `name+value`; it is not a full HTTP header byte limit and excludes Domain/Path and overhead.
- The count quota rejects new cookies when full. In real sessions, servers often need to refresh cookies; fortunately, the code permits **replacing a cookie with the same identity** even when the jar is full.
- There is no eviction strategy (LRU) or per-domain quota; production systems should design these explicitly instead of silently dropping cookies.
- The JDK delegate uses the JDK CookieManager's semantics and is not itself a modern browser jar for SameSite/partitioned/public suffix rules.
- There is no persistence, encryption, backup, key rotation, or token revocation; this is an **in-memory** example.

### Defensive Copying

~~~java
private static List<HttpCookie> snapshot(List<HttpCookie> cookies) {
    return cookies.stream().map(c -> (HttpCookie) c.clone()).toList();
}
~~~

Java `Stream.toList()` (Java 16+) returns an unmodifiable list, while each `HttpCookie.clone()` isolates the mutable object. Still, **the value remains a secret readable from the clone**, so never hand snapshots to untrusted components or print the whole list to logs.

### Thread Safety

The code uses `synchronized` on every store method because checking `getCookies().size()` and then calling `add(...)` must be atomic under the same lock. If you only use `ConcurrentHashMap` and perform check-then-act across multiple operations, two concurrent requests could both see capacity available and exceed the quota. In production, measure lock contention and choose per-session jars rather than one jar across all tenants.

## 7. Dedicated HttpClient or JVM-Wide Default CookieHandler?

For Java 17+:

~~~java
CookieManager privateManager =
        new CookieManager(new BoundedCookieStore(100, 4096),
                CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(privateManager)
        .build();
~~~

This is an example snippet inside a class that has `BoundedCookieStore` from section 8. Each tenant/session uses a separate manager if sharing cookies is not permitted. Never create a single static global jar and share it between Alice and Bob.

Although this API exists:

~~~java
CookieHandler.setDefault(new CookieManager());
~~~

it is a **global setting** for clients that consult the default `CookieHandler`, including `HttpURLConnection` code paths. Do not pick this approach as a tenant boundary. `HttpClient.newBuilder().cookieHandler(manager)` is clearer and easier to test.

`HttpClient.Builder.authenticator(...)` (with `java.net.Authenticator`) is a **different** HTTP authentication mechanism; it does not act as a cookie jar or store all `Set-Cookie` headers.

## 8. Complete Java 17+ Code with Real Tests

The **`CookiePolicyStoreDemo.java`** program runs two test groups:

1. **Without network:** calls `CookieManager.put/get` with a synthetic HTTPS URI `api.example.test`; demonstrates strict acceptance, Path, Secure, HttpOnly, replacement, capacity, `ACCEPT_NONE`, and `removeAll`.
2. **Loopback HTTP integration:** runs `HttpServer` on `127.0.0.1` and an ephemeral port; an `HttpClient` with a `cookieHandler` receives `Set-Cookie` from `/app/start`, sends it back to `/app/check`, and does not send it to `/outside`. Another HttpClient without a handler does not share the jar; after `removeAll`, the cookie is no longer sent either.

**Security:** Plaintext HTTP is used only on loopback with dummy data `sid=demo`. Do not use real login cookies over public HTTP, and do not bind the server to `0.0.0.0`. Real clients/servers require HTTPS/TLS and certificate validation.

Create `CookiePolicyStoreDemo.java` with the following contents:

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.CookieStore;
import java.net.HttpCookie;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class CookiePolicyStoreDemo {
    static final class BoundedCookieStore implements CookieStore {
        private final CookieStore delegate = new CookieManager().getCookieStore();
        private final int capacity;
        private final int maxChars;
        private int dropped;

        BoundedCookieStore(int capacity, int maxChars) {
            if (capacity < 1 || maxChars < 1) throw new IllegalArgumentException();
            this.capacity = capacity;
            this.maxChars = maxChars;
        }

        @Override public synchronized void add(URI uri, HttpCookie cookie) {
            Objects.requireNonNull(cookie, "cookie");
            // Let the JDK store process a Max-Age=0 deletion/replacement.
            if (cookie.hasExpired() || cookie.getMaxAge() == 0) {
                delegate.add(uri, (HttpCookie) cookie.clone());
                return;
            }
            int chars = cookie.getName().length()
                    + (cookie.getValue() == null ? 0 : cookie.getValue().length());
            if (chars > maxChars) {
                dropped++;
                return;
            }
            boolean replacing = delegate.getCookies().stream()
                    .anyMatch(saved -> saved.equals(cookie));
            if (!replacing && delegate.getCookies().size() >= capacity) {
                dropped++;
                return;
            }
            delegate.add(uri, (HttpCookie) cookie.clone());
        }

        private static List<HttpCookie> snapshot(List<HttpCookie> cookies) {
            return cookies.stream().map(c -> (HttpCookie) c.clone()).toList();
        }

        @Override public synchronized List<HttpCookie> get(URI uri) {
            Objects.requireNonNull(uri, "uri");
            return snapshot(delegate.get(uri));
        }

        @Override public synchronized List<HttpCookie> getCookies() {
            return snapshot(delegate.getCookies());
        }

        @Override public synchronized List<URI> getURIs() {
            return List.copyOf(delegate.getURIs());
        }

        @Override public synchronized boolean remove(URI uri, HttpCookie cookie) {
            Objects.requireNonNull(cookie, "cookie");
            return delegate.remove(uri, cookie);
        }

        @Override public synchronized boolean removeAll() {
            return delegate.removeAll();
        }

        synchronized int droppedCount() { return dropped; }
    }

    static boolean hasCookie(Map<String, List<String>> headers, String name) {
        return headers.entrySet().stream()
                .filter(e -> e.getKey().equalsIgnoreCase("Cookie"))
                .flatMap(e -> e.getValue().stream())
                .anyMatch(line -> line.contains(name + "="));
    }

    static boolean hasCookie(HttpExchange exchange, String name) {
        return exchange.getRequestHeaders().getOrDefault("Cookie", List.of())
                .stream().anyMatch(line -> line.contains(name + "="));
    }

    static void respond(HttpExchange exchange, int status, String text)
            throws IOException {
        byte[] content = text.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", "text/plain; charset=UTF-8");
        exchange.sendResponseHeaders(status, content.length);
        try (var output = exchange.getResponseBody()) {
            output.write(content);
        }
    }

    static String get(HttpClient client, URI base, String path) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(base.resolve(path))
                .timeout(Duration.ofSeconds(5)).GET().build();
        return client.send(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)).body();
    }

    public static void main(String[] args) throws Exception {
        BoundedCookieStore store = new BoundedCookieStore(2, 128);
        CookiePolicy strict = (uri, cookie) ->
                "https".equalsIgnoreCase(uri.getScheme())
                && "api.example.test".equalsIgnoreCase(uri.getHost())
                && cookie.getSecure()
                && cookie.isHttpOnly()
                && cookie.getMaxAge() > 0
                && cookie.getMaxAge() <= 3600
                && CookiePolicy.ACCEPT_ORIGINAL_SERVER.shouldAccept(uri, cookie);
        CookieManager manager = new CookieManager(store, strict);
        URI origin = URI.create("https://api.example.test/secure/login");
        manager.put(origin, Map.of("Set-Cookie", List.of(
                "sid=alpha; Path=/secure; Secure; HttpOnly; Max-Age=120")));
        System.out.println("strict accepted: " + store.getCookies().size());
        System.out.println("secure path sent: " + hasCookie(manager.get(
                URI.create("https://api.example.test/secure/home"), Map.of()), "sid"));
        System.out.println("other path sent: " + hasCookie(manager.get(
                URI.create("https://api.example.test/outside"), Map.of()), "sid"));
        System.out.println("plain HTTP sent: " + hasCookie(manager.get(
                URI.create("http://api.example.test/secure/home"), Map.of()), "sid"));

        manager.put(origin, Map.of("Set-Cookie", List.of(
                "analytics=one; Path=/secure; Secure; Max-Age=120")));
        System.out.println("no HttpOnly rejected: " + (store.getCookies().size() == 1));

        manager.put(origin, Map.of("Set-Cookie", List.of(
                "sid=beta; Path=/secure; Secure; HttpOnly; Max-Age=120")));
        System.out.println("same identity replaced: " + (store.getCookies().size() == 1
                && store.getCookies().get(0).getValue().equals("beta")));

        manager.put(origin, Map.of("Set-Cookie", List.of(
                "pref=ok; Path=/secure; Secure; HttpOnly; Max-Age=120")));
        manager.put(origin, Map.of("Set-Cookie", List.of(
                "extra=overflow; Path=/secure; Secure; HttpOnly; Max-Age=120")));
        System.out.println("bounded cookie count: " + store.getCookies().size());
        System.out.println("capacity rejection counted: " + store.droppedCount());

        manager.setCookiePolicy(CookiePolicy.ACCEPT_NONE);
        manager.put(origin, Map.of("Set-Cookie", List.of(
                "new=blocked; Path=/secure; Secure; HttpOnly; Max-Age=120")));
        System.out.println("policy changes future acceptance only: "
                + (store.getCookies().size() == 2));
        System.out.println("removeAll cleared: "
                + (store.removeAll() && store.getCookies().isEmpty()));

        BoundedCookieStore localStore = new BoundedCookieStore(3, 128);
        CookieManager localManager =
                new CookieManager(localStore, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService workers = Executors.newFixedThreadPool(2);
        server.setExecutor(workers);
        server.createContext("/app", exchange -> {
            try {
                String path = exchange.getRequestURI().getPath();
                if (path.equals("/app/start")) {
                    exchange.getResponseHeaders().add("Set-Cookie",
                            "sid=demo; Path=/app; HttpOnly; Max-Age=120");
                    respond(exchange, 200, "issued");
                } else if (path.equals("/app/check")) {
                    respond(exchange, 200,
                            Boolean.toString(hasCookie(exchange, "sid")));
                } else {
                    respond(exchange, 404, "not found");
                }
            } finally {
                exchange.close();
            }
        });
        server.createContext("/outside", exchange -> {
            try {
                respond(exchange, 200,
                        Boolean.toString(hasCookie(exchange, "sid")));
            } finally {
                exchange.close();
            }
        });
        server.start();
        try {
            URI base = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/");
            HttpClient withCookies = HttpClient.newBuilder()
                    .cookieHandler(localManager)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();
            HttpClient isolated = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();
            System.out.println("local first response: "
                    + get(withCookies, base, "/app/start"));
            System.out.println("local replay: "
                    + get(withCookies, base, "/app/check"));
            System.out.println("local outside path: "
                    + get(withCookies, base, "/outside"));
            System.out.println("separate client without handler: "
                    + get(isolated, base, "/app/check"));
            System.out.println("local store count: "
                    + localStore.getCookies().size());
            System.out.println("local removeAll: " + localStore.removeAll());
            System.out.println("local after logout: "
                    + get(withCookies, base, "/app/check"));
        } finally {
            server.stop(0);
            workers.shutdownNow();
        }
    }
}
~~~

Run from the directory containing the file, with JDK 17 or higher:

~~~bash
javac --release 17 --add-modules jdk.httpserver CookiePolicyStoreDemo.java
java --add-modules jdk.httpserver CookiePolicyStoreDemo
~~~

**Exact stdout** compiled and run on OpenJDK 24.0.2, targeting Java 17:

~~~text
strict accepted: 1
secure path sent: true
other path sent: false
plain HTTP sent: false
no HttpOnly rejected: true
same identity replaced: true
bounded cookie count: 2
capacity rejection counted: 1
policy changes future acceptance only: true
removeAll cleared: true
local first response: issued
local replay: true
local outside path: false
separate client without handler: false
local store count: 1
local removeAll: true
local after logout: false
~~~

### Result Analysis

- `strict accepted: 1`: Strict CookiePolicy accepted the `sid` cookie from the matching HTTPS host, with Secure+HttpOnly, Max-Age 120.
- `secure path sent: true`: `CookieManager.get` returns the Cookie header for `/secure/home`.
- `other path sent: false` and `plain HTTP sent: false`: does not send outside Path or downgrade to plaintext HTTP.
- `no HttpOnly rejected: true`: the strict policy rejects another cookie lacking HttpOnly.
- `same identity replaced: true`: `sid=beta` replaces `sid=alpha`, keeping only one cookie of that identity.
- `bounded cookie count: 2`: only `sid` and `pref` are stored. `extra` is rejected because the jar reached capacity.
- `capacity rejection counted: 1`: the counter tracks quota-rejected cookies without printing values.
- `policy changes future acceptance only: true`: switching to `ACCEPT_NONE` prevents accepting `new` without deleting the two existing cookies.
- `removeAll cleared: true`: the first jar is now empty.
- `local first response: issued`: loopback server returns `Set-Cookie`.
- `local replay: true`: the HttpClient with the attached handler automatically sends back `sid=demo` to `/app/check`.
- `local outside path: false`: respecting `Path=/app`, `/outside` does not receive that cookie.
- `separate client without handler: false`: the independent client does not receive the first client's jar.
- `local store count: 1`: the store attached to HttpClient holds one cookie after the first response.
- `local removeAll: true` and `local after logout: false`: clearing the jar causes the next request not to send `sid`.

**Verification Scope:** the demo uses no real TLS, no real hostnames, does not demonstrate browser-grade SameSite/partitioned-cookie semantics, and does not guarantee every provider/JDK behaves identically in every edge case. It fully demonstrates the `CookiePolicy`–`CookieManager`–`CookieStore`–`HttpClient` coordination path on a tested JDK.

## 9. Notable Design Points Explained

### 9.1. Allowing Replacement When the Store Is Full

~~~java
boolean replacing = delegate.getCookies().stream()
        .anyMatch(saved -> saved.equals(cookie));
if (!replacing && delegate.getCookies().size() >= capacity) {
    dropped++;
    return;
}
delegate.add(uri, (HttpCookie) cookie.clone());
~~~

Do not reject refreshing a cookie with the same identity merely because capacity is reached. However, `HttpCookie.equals` is only part of the identity model; for special partitioning/portlist/protocol requirements, separate criteria and tests are needed.

### 9.2. Expired and Max-Age=0

~~~java
if (cookie.hasExpired() || cookie.getMaxAge() == 0) {
    delegate.add(uri, (HttpCookie) cookie.clone());
    return;
}
~~~

This lets the delegate process expired/deletion cookies instead of letting the quota check block cookie deletion. However, a custom store must explicitly verify `Max-Age=0` behavior for its implementation. To remove one specific cookie directly, `CookieStore.remove(uri,cookie)` is the direct API; it requires the right URI association and identity.

### 9.3. Immutable List Does Not Mean Immutable Cookie

`getCookies()` returns an unmodifiable list, yet `HttpCookie` has setters. The wrapper returns clones so callers cannot directly mutate internal cookies. This protects state only; it **does not protect cookie values** from Java code that receives the snapshot.

### 9.4. Synchronized Only Within the Store

`synchronized` makes quota operations atomic, but a `CookiePolicy` with its own mutable state still needs thread safety. Never use one global `CookieManager` across tenants and assume a lock preserves session isolation. Enforce boundaries by creating separate jars, separate policies, and controlling callers.

### 9.5. Do Not Use Counters as Session Logs

Printing `droppedCount` or `getCookies().size()` can be useful; printing raw `HttpCookie.toString()` or `Cookie` headers can leak sessions. Log policy errors using reason codes and sanitized correlation IDs, avoiding cookie values, `Set-Cookie`, `Authorization`, and raw URLs containing secrets.

## 10. Domain, Path, Secure, HttpOnly, and Browser Semantics

### Domain and Host-Only

With the header:

~~~http
Set-Cookie: sid=example; Path=/; Secure; HttpOnly
~~~

a browser profile typically treats a cookie without `Domain` as **host-only**. Adding `Domain=example.test` allows the cookie to apply to matching subdomains, increasing risks of session fixation or cross-subdomain trust boundary violations. The JDK's `CookiePolicy.ACCEPT_ORIGINAL_SERVER` does not replace public-suffix validation or browser rules. If a secure application requires an exact hostname, enforce it with explicit policy/implementation rather than relying only on the default.

### Path Is Not Authorization

A cookie with `Path=/secure` does not automatically protect `/secure` with access control. It only affects which URIs receive the cookie. The HTTP server must validate session, permissions, tenant, and CSRF policy independently. Test prefix matching and URL encoding to avoid leaking cookies to unintended paths.

### Secure Does Not Replace TLS

`Secure` is only a flag restricting cookie transmission over insecure URLs. It does not prove a certificate is valid, does not encrypt payloads, and does not stop active attackers in all scenarios. Use HTTPS/TLS with hostname/certificate validation, prevent downgrade redirects, and never write tokens to logs.

### HttpOnly Differs from Security in Java

`HttpOnly` restricts JavaScript/browser APIs from reading cookies. It does not block `java.net.HttpCookie.getValue()` when Java code is given access to the `CookieStore`. Never confuse browser controls with Java process isolation.

### SameSite and Partitioned

`SameSite=Strict/Lax/None` depends on the **browser's** top-level site, navigation type, HTTP method, and cross-site context. `Partitioned` requires a partition key per the website model. Current Java `HttpCookie` does not provide a complete model for SameSite or partition keys like a browser. **Never** take `CookieManager.get` output and conclude a browser will send the same cookie in a CSRF/OAuth login scenario.

For **server-side** web apps, configure the proper attributes in the HTTP response `Set-Cookie` and use independent CSRF defenses. For browser automation, use browser cookie APIs instead of the JDK cookie jar when SameSite/partitioning must be emulated.

### Port Is Not a Reliable Cookie Boundary

Under HTTP state rules, cookies are not isolated by port like the same-origin boundary (scheme/host/port). Two services on different ports of the same hostname can interact with cookies under certain conditions. If two tenants or trust zones share a hostname on different ports, **do not** rely on cookie scope as a reliable isolation barrier; separate them with hostnames, keys, and server-side identity.

## 11. Expiration and Logout

`Max-Age > 0`: cookie has a relative lifetime in seconds. `Max-Age = 0`: deletion/expiration mechanism for the same identity. `Max-Age = -1` on `HttpCookie` typically indicates a session cookie with no specified expiration. `CookieStore` must exclude expired cookies.

Logout should involve both sides:

~~~text
Client:
  CookieStore.remove or removeAll
  do not reuse the old client/session jar
  clean up resources and private session state

Server:
  invalidate/revoke the session or refresh token
  issue Set-Cookie with Max-Age=0 matching Name/Domain/Path
  enforce expiry, replay checks, and token rotation
~~~

Calling only `removeAll()` on the client **does not** revoke cookies already copied by an attacker or another process. Server-side revocation remains necessary whenever logout has security significance.

Changing a cookie with the same name but a different Domain/Path can create a distinct identity. Therefore, the expiration header must match the original cookie's Path/Domain. Otherwise, the app may think it logged out while the old cookie still persists in the jar.

## 12. When Is a Persistent CookieStore Needed?

The JDK in-memory store suits HTTP clients running within a single process. If a CLI/app must preserve sessions across restarts, a custom persistent store may be needed, which is a dedicated security task:

| Concern | Requirement |
| --- | --- |
| Metadata | Name/value/domain/path/secure/httpOnly/creation/expiry/portlist |
| Lifetime | Store absolute expiry and recompute properly after restart; do not reset Max-Age |
| Security | Encrypt-at-rest, file permissions, secret key management |
| Identity | Per-user/tenant/store isolation; do not mix cookies |
| Atomicity | Atomic file writes to prevent corruption on crash |
| Concurrency | Multiple threads/processes, locking/versioning |
| Quota | Per-host/per-session counts, size, TTL, cleanup |
| Logout | Purge local store and revoke remote session |
| Migration | Format versioning and encrypted-key rotation |
| Compliance | Data retention and credential deletion |

**Do not serialize solely using `HttpCookie.toString()` to build a persistent jar**: the header value does not preserve all metadata or original creation/expiry semantics. If you restore by instantiating a new `HttpCookie` with the old `Max-Age`, the lifetime can be erroneously extended.

For multi-user systems, consider a dedicated IdP/SDK/session management solution instead of saving plaintext session cookies to disk yourself. A persistent jar without encryption, rotation, and auditing is often riskier than asking the user to sign in again.

## 13. Limits, Concurrency, and Privacy

A malicious server or misconfigured endpoint can return thousands of cookies, huge cookie values, or continuously expiring cookies. `BoundedCookieStore` implements only two basic quotas. Production also needs:
- **Total header byte limits** before/at the HTTP layer; the demo's `name+value` quota does not replace this step.
- Cookie counts **per host, per registrable domain, per tenant**.
- Cookie value/name/attribute sizes, redirect limits, and deadlines.
- Policies for session vs. persistent cookies, refresh, eviction, duplicate identity, and expired cleanup.
- Synchronization and monitoring of capacity rejections, **without** logging session values.
- Thread isolation across multiple HttpClients; bounded queuing to avoid memory pressure.

A `synchronized` lock prevents races among `add/get/remove` on a single store instance, but does not automatically make application-wide security thread-safe. If each user has a separate jar, separating ownership both improves security and reduces contention.

## 14. Troubleshooting and Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Set-Cookie` received but jar is empty | CookiePolicy rejected, invalid parsing, quota | Test `manager.put` with exact header and URI |
| Jar has cookie but request doesn't send it | Domain/Path/Secure/expiry mismatch | Test `manager.get` with the final request URI |
| Secure cookie not sent over HTTP | Expected Secure flag behavior | Use real HTTPS; never drop Secure in production |
| HttpOnly cookie still sent on requests | Expected: HttpOnly doesn't block HTTP transport | Distinguish from browser script access |
| Changed policy to ACCEPT_NONE but old cookie remains | Policy affects future cookies only | Clear jar on logout |
| New cookie with same name doesn't grow jar count | Replacement for same name/domain/path | Verify exact identity and path |
| Two cookies with same name coexist | Different Domain or Path | Do not key solely by name |
| Oversized cookie rejected | `maxChars` quota | Review quota limits; do not disable blindly |
| New cookie dropped when jar is full | Quota rejection | Implement eviction policy; monitor dropped count |
| Cookie survives too long after restart | Persistent store restored Max-Age wrongly | Store absolute expiry |
| Two users share a cookie | Using shared global default jar/manager | Per-user/tenant jar and lifecycle |
| Another client lacks cookies | `cookieHandler` not attached | Use `builder.cookieHandler` |
| Server session still valid after clearing jar | Not revoked on server | Invalidate session remotely |
| SameSite behavior differs from browsers | JDK CookieManager doesn't emulate browsers | Use a browser-grade implementation |
| Path matching fails with encoded URLs | URL normalization or scope policy | Test exact URLs, routing, and proxy paths |
| Cookie values leaked in logs | Printing raw Cookie/Set-Cookie headers | Redact and restrict diagnostics |

**Anti-pattern:**

~~~java
// Do not use in production: can print session secrets.
System.out.println(manager.getCookieStore().getCookies());
~~~

Instead of printing the cookie jar, log only counts, rejection reasons, and sanitized correlation IDs.

## 15. Recommended Test Matrix

| Case | Expected Result |
| --- | --- |
| Cookie from allowlisted HTTPS host | Accepted per strict policy |
| Different host or scheme | Rejected |
| Cookie missing Secure | Rejected per strict policy |
| Cookie missing HttpOnly | Rejected per strict policy |
| Session cookie `Max-Age=-1` | Rejected if policy requires positive TTL |
| Max-Age exceeding quota | Rejected |
| `Path=/secure` and request `/secure/home` | Sent |
| `Path=/secure` and request `/outside` | Not sent |
| Secure cookie over HTTP | Not sent |
| Replace cookie with same identity | Cookie count does not increase |
| Add cookie N+1 within quota N | Rejected or evicted per policy |
| Name/value exceeding `maxChars` | Rejected |
| Expired cookie | Not returned by `get`/`getCookies` |
| `Max-Age=0` | Deletion/expiration handled for matching scope |
| `remove(uri,cookie)` | Only the matching cookie is removed |
| `removeAll` | Jar is empty |
| `setCookiePolicy ACCEPT_NONE` | Blocks new cookies; old cookies remain |
| Two HttpClients with two managers | No cookie leakage to the other jar |
| HttpClient without handler | Does not automatically send another client's jar |
| HTTP loopback Set-Cookie + Cookie | Sent back on matching path |
| Cross-origin redirect test | Does not send cookies outside scope |
| Broad Domain or public suffix cookie | Rejected if profile forbids |
| `__Host-`/`__Secure-` cookie prefixes | Test with real implementation if needed |
| Concurrent add/get/remove | Does not exceed quota or corrupt state |
| Malformed or excessive Set-Cookies | No crash/DoS; quotas enforced |
| Persistent restore | Metadata/absolute expiry/tenant preserved |
| Server-revoked session | Old cookie no longer grants access |
| Browser SameSite/Partitioned | Do not extrapolate from JDK CookieManager results |

Additional tests to keep separate from the illustrative program include HTTPS certificate verification, Unicode/IDN/IPv6 host normalization, port boundaries, public suffix policy, CSRF, redirects, clock manipulation, disk encryption, multi-process persistence, and high-load benchmarks.

## 16. Self-Check Questions

1. **What does CookiePolicy do?** Decides whether to accept new cookies via `shouldAccept`.
2. **What does CookieStore do?** Stores, looks up, filters expired, and removes cookies.
3. **What does CookieManager do?** Combines CookiePolicy/CookieStore with HTTP headers.
4. **Default policy of CookieManager?** `ACCEPT_ORIGINAL_SERVER`.
5. **Default store of CookieManager?** In-memory.
6. **How do you attach a manager to modern HttpClient?** `Builder.cookieHandler`.
7. **Does switching to ACCEPT_NONE delete old cookies?** No.
8. **Is ACCEPT_ALL a good default?** Not with untrusted sources.
9. **Does `HttpCookie.getSecure()` prove a trusted TLS certificate?** No.
10. **Does HttpOnly stop Java code from reading the value?** No.
11. **Does Cookie Path protect data via authorization?** No.
12. **What is `Max-Age=0` used for?** Deleting or expiring a cookie.
13. **What is `Max-Age=-1`?** Typically a session cookie.
14. **Can two cookies have the same name?** Yes, with different domains/paths.
15. **Why not roll your own `Map<URI,String>` for cookies?** Matching/expiry/scoping rules are complex.
16. **Why isn't an unmodifiable `getCookies()` list enough?** `HttpCookie` elements are mutable.
17. **Why clone inside a custom store?** Prevents callers from mutating internal state.
18. **Why synchronize operations?** Ensures check-then-add quota logic is atomic.
19. **Does BoundedCookieStore have persistent storage?** No.
20. **Is the `maxChars` quota an HTTP header byte quota?** No.
21. **Does clearing the local jar revoke the server session?** No.
22. **Does `CookieStore.getURIs` list every host matching Domain?** No.
23. **Should `CookieHandler.setDefault` be used for multiple tenants?** Avoid; separate client-level jars.
24. **Does an HttpClient without `cookieHandler` use another client's jar?** Not in the demo, because no manager is shared.
25. **Does Java CookieManager fully simulate browser SameSite?** No.
26. **Is a Secure cookie sent to an HTTPS wrong host?** Still subject to Domain/Path/host policy; not permitted automatically.
27. **How to accept cookies from a single host only?** Custom `CookiePolicy` checking scheme, host, attributes, and original-server.
28. **What does logout definitely need server-side?** Invalidate/revoke the session/token as appropriate.
29. **If a cookie jar is used across multiple threads, what is needed?** Thread-safe store and ownership isolation.
30. **When using browser automation to test SameSite, should CookieManager replace it?** No; browser semantics must be used.
31. **Should raw cookies be logged?** Never for real credentials/sessions.
32. **If cookies must be persisted, how should they be secured?** Encrypt-at-rest, file ACLs, key rotation, absolute expiry, and per-user isolation.

## 17. Official and Applicable Documentation

- [Java SE 25 — CookiePolicy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/CookiePolicy.html): `shouldAccept` and the three predefined policies.
- [Java SE 25 — CookieStore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/CookieStore.html): six operations, immutable lists, and expired cookie lifecycle.
- [Java SE 25 — CookieManager](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/CookieManager.html): store/policy, `get`/`put`, in-memory default, and `setCookiePolicy`.
- [Java SE 25 — CookieHandler](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/CookieHandler.html): interface and global `getDefault`/`setDefault`.
- [Java SE 25 — HttpCookie](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/HttpCookie.html): Domain/Path/Secure/HttpOnly/Max-Age attributes, equals, and mutable setters.
- [Java SE 25 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): per-client `cookieHandler`.
- [Java SE 25 — HttpServer](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): loopback server in integration tests.
- [IETF — HTTP cookies update draft (6265bis)](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/): modern browser cookie requirements, SameSite, Prefix, and Public Suffix considerations; status in publication process as of late 2026.
- [IETF — RFC 6265](https://www.rfc-editor.org/rfc/rfc6265): published HTTP state management standard preceding the update; consult for historical reference when needed.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): cookie attributes, browser behavior, and security limitations.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifetime, cookie security, logout, token rotation.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): SameSite and CSRF defense-in-depth.

**Conclusion:** `CookiePolicy` decides **which cookies to accept**, `CookieStore` manages **stored cookie state**, and `CookieManager` connects both to HTTP. In Java 17+, use `HttpClient.Builder.cookieHandler` to attach dedicated jars per client or security context; avoid uncontrolled global cookie jars. When a custom store is required, favor composition, quotas, defensive copying, expiration, thread safety, and testing host/path/scheme/ownership. Do not treat JDK `CookieManager` as a full browser cookie engine, and do not confuse clearing local cookies with revoking a session on the server.
