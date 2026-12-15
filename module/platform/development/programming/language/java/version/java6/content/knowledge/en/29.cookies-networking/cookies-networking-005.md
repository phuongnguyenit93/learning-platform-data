# Session Scope and Preventing Cross-User Cookie Sharing in Java

HTTP is a protocol in which each request by itself carries no history of previous requests. To maintain a login or workflow, the server typically issues a **session token** via the `Set-Cookie` header, and the client sends that token back in the `Cookie` header on subsequent requests. In Java, cookies can be handled with `java.net.CookieManager`, `CookieStore`, `CookiePolicy`, `CookieHandler`, and a cookie manager can be attached to `java.net.http.HttpClient` via `HttpClient.Builder.cookieHandler(...)`.

**High-impact mistake:** if a Java service acting on behalf of multiple users shares **one `CookieManager` or one `CookieStore`** across all of them, HTTP requests to the same origin/path can carry **someone else's login cookie**. This is a **cross-identity session state sharing bug**, and it is not solved by `CookiePolicy.ACCEPT_ORIGINAL_SERVER`, `HttpOnly`, `SameSite`, or running over HTTPS. Those enforce different rules; **they do not create user boundaries**.

This lesson belongs to **Cookies and Networking**, focusing specifically on **session scope and preventing cross-user cookie sharing**. Its content uses only principles and APIs applicable in **Java 17+ and Java SE 26**: client-side cookie jars, HTTP cookie scope, server-side session binding, logout/revocation, session fixation, multi-user/multi-tenant isolation, and browser security. Points related to RFC 6265bis are explicitly noted as **a current HTTPWG draft**, not conflated with a published RFC.

Two complete Java 17+ programs have been compiled with `javac --release 17` and run on **JDK 24**: `CookieSessionIsolationDemo.java` (18/18 checks) and `CookieScopeRulesDemo.java` (12/12 checks). They do not connect to the Internet: the first uses an in-process **loopback** server, and the second calls `CookieManager.put/get` directly with synthetic URIs without opening sockets.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish cookie, cookie jar, session token, session record, and business principal.
2. Understand how `CookieManager` combines `CookieStore` and `CookiePolicy`.
3. Know that `HttpClient.Builder.cookieHandler` attaches cookie state **to a specific client**, rather than using JVM-wide `CookieHandler.setDefault`.
4. Explain why two `HttpClient` instances **can still share cookies** if both are attached to **the same CookieManager**.
5. Design **a separate cookie jar per user/logical session** in multi-user applications.
6. Distinguish browser cookie rules from a Java HTTP client, especially `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, and cookie prefixes.
7. Understand host-only cookies, widening scope via `Domain`, path matching, and why **ports do not create a cookie security boundary**.
8. Design server-side mapping from token → **user, tenant, expiration, revoked state**, rather than treating cookie values as self-authenticating identities.
9. Rotate session IDs on login/privilege elevation, prevent session fixation, and terminate sessions on logout.
10. Understand that client-side cookie expiration does not replace server-side idle/absolute timeouts or token revocation.
11. Avoid exposing sessions via logs, HTTP response caches, redirects, proxies, subdomains, or concurrent tasks.
12. Verify isolation using 18 integration checks and 12 scope checks running on Java 17+.

## 2. Three Distinct Boundaries to Keep Separate

A session has at least three scopes:

| Boundary | Question Answered | Related Mechanisms | What It Cannot Protect Against Alone |
| --- | --- | --- | --- |
| **HTTP cookie scope** | **Which host/path/scheme** should receive this cookie? | `Domain`, `Path`, `Secure`, expiry, and browser policies. | Who the legitimate user of the request is. |
| **Client cookie jar scope** | **Which object/store** holds the cookies for these requests? | `CookieManager`, `CookieStore`, `HttpClient.cookieHandler`, browser profile. | Mixing users if you intentionally share a jar. |
| **Server session principal scope** | **Which user/tenant/session** does this token represent, and is it still valid? | Session registry, token lookup, authentication, authorization, timeout/revocation. | Cannot be replaced by URL/domain/path matching. |

A request can satisfy cookie Domain/Path/Secure rules and **still carry another user's cookie** because the client chose the wrong jar. A token can also be sent to the right host yet already be expired or revoked by the server. Conversely, even with isolated cookie jars, flawed server-side tenant validation can still cause data exposure.

```text
Java multi-user application
  |
  +-- logical user Alice
  |     +-- CookieManager A / CookieStore A
  |     +-- HttpClient A -> Cookie: sid=token-A
  |
  +-- logical user Bob
        +-- CookieManager B / CookieStore B
        +-- HttpClient B -> Cookie: sid=token-B

                 HTTPS service
                       |
              validate opaque token
                       |
               server session store
                 token-A -> Alice/tenant-X
                 token-B -> Bob/tenant-Y
                       |
             authorize resource per user/tenant
```

Rule of thumb: **cookie scope routes the credential; the cookie jar holds the credential; the server validates the credential and permissions**. All three must be right.

## 3. A Cookie Is Not Synonymous with a Session

A cookie is a name–value pair with attributes sent by a server to a user agent:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=RANDOM_TOKEN; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

This is a **header illustration**; `RANDOM_TOKEN` is a placeholder for an unpredictable server-generated token, **not a real credential**. A subsequent request may send:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: sid=RANDOM_TOKEN
```

The `Cookie` request header sends only **name=value** pairs; it does not repeat `Secure/HttpOnly/Path` attributes. Those attributes are used by the user agent when **storing/sending** the cookie, not as “security proof” attached by the client on every request.

The server must read the token, look up the session record in a trusted system, check session age, revocation status, tenant, principal, and authorization; it cannot merely check for the presence of a `Cookie` header.

### 3.1. A Session Token Is a Bearer Credential

Anyone who obtains a valid session token can attempt to present it on behalf of the owner. Therefore:

- The server generates random tokens with a **CSPRNG**, never `Math.random()`, timestamps, emails, IPs, or sequential IDs.
- Tokens should have **at least 128 bits of entropy** as a practical recommendation; the demo uses 24 bytes from `SecureRandom` (192 bits) encoded with unpadded Base64URL.
- Tokens should be **opaque**, containing no readable name, email, role, tenant, or sensitive data.
- Never place tokens in URLs/queries/paths, because browser history, logs, referrers, and caches can leak them.
- Use HTTPS for the entire authenticated session, not just the login page.
- The server enforces idle timeouts, absolute timeouts, logout/revocation, and rotation when auth/privileges change.
- Never write raw tokens into logs, metrics, traces, or exception messages.

**Cookie attributes do not make a stolen bearer token safe.** Protection against XSS, CSRF, network interception, unsafe logging, and missing server-side authorization remains essential.

### 3.2. Cookie Persistence Differs from Session Validity

`Max-Age` or `Expires` controls how long the user agent **retains the cookie**. If omitted, the cookie is normally treated as a session cookie per user-agent rules; some browsers support session restore, so it may survive closing and reopening the browser. This **does not** replace server-side validity.

A token revoked by the server must become invalid **even if an old copy still exists** and an attacker sends it directly with a custom HTTP client. Conversely, if the browser deletes the cookie but the server fails to revoke the session token, a stolen copy can still be used.

## 4. CookieManager, CookieStore, and CookiePolicy in Java

`CookieManager` is the concrete implementation of `CookieHandler`. According to Oracle Java SE 26:

- `CookieManager` decides whether to accept/reject cookies through a `CookiePolicy`.
- Accepted cookies are stored in a `CookieStore`.
- Creating `new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER)` makes Java use the JDK-provided **in-memory CookieStore**.
- The default constructor `new CookieManager()` uses the `ACCEPT_ORIGINAL_SERVER` policy.
- `CookieStore` provides `get(URI)`, `getCookies()`, `getURIs()`, `remove(...)`, and `removeAll()`.
- `CookiePolicy` provides `ACCEPT_ALL`, `ACCEPT_NONE`, `ACCEPT_ORIGINAL_SERVER`, or a custom application-implemented policy.

Example:

```java
CookieManager jar =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
HttpClient client = HttpClient.newBuilder()
        .cookieHandler(jar)
        .build();
```

This is a code fragment needing imports and does not execute an HTTP request. Crucially: **CookieManager is tied to the `client` object above**; it does not automatically create user identity.

### 4.1. CookiePolicy Controls Cookie Acceptance, Not User Identity

| Policy | Role | What It Does Not Guarantee |
| --- | --- | --- |
| `ACCEPT_ALL` | Accepts cookies per JDK policy logic. | Should not be the default for clients receiving HTTP from untrusted sources. |
| `ACCEPT_NONE` | Does not accept cookies returned by responses. | Not a server logout/revocation. |
| `ACCEPT_ORIGINAL_SERVER` | Accepts cookies belonging to the original server per Java implementation. | Does not distinguish Alice from Bob on the same URL. |
| Custom `CookiePolicy` | Enforces domain-specific acceptance rules. | Does not replace cookie jar isolation or business authorization. |

If Alice and Bob both access **the same `https://api.example.test`**, both session cookies share the same host/path. `ACCEPT_ORIGINAL_SERVER` can accept **both**, because it **has no awareness of users**. If they share one store and the same cookie name, the most recent `Set-Cookie` overwrites the previous cookie: a concrete way sessions get mixed up.

### 4.2. CookieStore Holds Credentials

`CookieStore.getCookies()` can return `HttpCookie` objects containing session token values. Even when the returned list is unmodifiable, its contents remain **sensitive**; never print the list or cookie values in production logs.

`removeAll()` clears **cookies in a single store**. It only deletes client-side state:

- It does not automatically call a logout endpoint.
- It does not invalidate the session token on the server.
- If the store is shared, this operation **wipes the state of every logical user sharing that jar**.
- If the token was copied elsewhere, it can still be replayed until the server revokes or expires it.

Therefore, maintain **explicit ownership** for each store/session lifecycle. When ending a user session, invalidate the token **on the server**, then clear that user's jar or replace the corresponding jar/client.

### 4.3. Current HttpCookie Is Not a Complete Browser Cookie Model

Oracle Java SE 26 documents `HttpCookie` as having **partial RFC 6265 support** plus some legacy logic from RFC 2965. `HttpCookie` has `getSecure()`, `isHttpOnly()`, `getDomain()`, `getPath()`, and `getMaxAge()`, yet the API does not provide properties like `getSameSite()` or `getPartitioned()` equivalent to full modern browser behavior.

**Do not assume:** JDK `CookieManager` is a full browser enforcing every SameSite, `__Host-`, `Partitioned`/CHIPS, or cookie-prefix algorithm like Chrome/Firefox/Safari. If exact browser emulation is needed, use browser integration tests or a cookie implementation evaluated for that use case.

## 5. System-Wide CookieHandler vs. HttpClient-Specific cookieHandler

This is a critical distinction in Java:

**`CookieHandler.setDefault(handler)`** sets the **JVM-wide** cookie handler for Java HTTP URL stream protocol handlers, commonly associated with `HttpURLConnection`. It is not bound to the current user and is **unsuitable** when a server process makes requests on behalf of multiple users.

```java
// Do not use as a multi-user cookie isolation design.
CookieHandler.setDefault(new CookieManager());
```

This is an **illustrative** anti-pattern, not recommended code for multi-user applications.

**`HttpClient.Builder.cookieHandler(handler)`** (Java 11+) binds a specific handler to one `HttpClient`:

```java
CookieManager aliceJar =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
CookieManager bobJar =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient aliceClient = HttpClient.newBuilder()
        .cookieHandler(aliceJar)
        .build();
HttpClient bobClient = HttpClient.newBuilder()
        .cookieHandler(bobJar)
        .build();
```

Here **the two cookie stores are genuinely distinct**. If you construct two clients yet pass **the same `sharedJar` variable**, both clients still use **one cookie store**, and the cross-user mixing risk remains.

**Additional note:** `HttpClient.newHttpClient()` or a builder without `cookieHandler` **does not automatically inherit `CookieHandler.setDefault` as a dedicated cookie store**. Per `HttpClient.cookieHandler()`, if the builder sets no handler, the returned `Optional` is empty. Do not assume all Java HTTP APIs share the same global scope.

### 5.1. Good Ownership Design

```text
UserSessionContext (Alice)
  -> HttpClient Alice
     -> CookieManager Alice
        -> CookieStore Alice

UserSessionContext (Bob)
  -> HttpClient Bob
     -> CookieManager Bob
        -> CookieStore Bob

Avoid:
  static CookieManager GLOBAL_JAR
      -> all HttpClients/user sessions point to it.
```

Do not use `ThreadLocal<CookieManager>` as a default solution for async tasks: session logic can hop across thread pools, virtual threads, callbacks, and retries on different threads. **Session context must be passed explicitly according to logical request/user ownership.** If using an object pool, ensure a jar holding a previous user's token is never reused for the next user.

### 5.2. Can TCP Connections Be Shared?

Separating cookie jars does not necessarily mean every network connection must forever have its own socket; however, when using separate `HttpClient` instances, connection management typically belongs to each client. Never trade away **cookie credential isolation** just to share a connection pool unless you have a transport/client library design that explicitly isolates security contexts.

Cookie state, `Authorization` headers, proxy authentication, TLS client certificates, caches, and redirects must all be evaluated alongside **principal ownership**; swapping only the cookie jar while sharing a static bearer header will not prevent identity mixing.

## 6. Why Same Host + Same Path Does Not Distinguish Users

User-agent cookie matching looks primarily at **URL scope**, not who is logged in at the business layer:

```text
Alice:
  GET https://api.example.test/me
  Cookie: sid=TOKEN_A

Bob:
  GET https://api.example.test/me
  Cookie: sid=TOKEN_B

Both:
  scheme=https
  host=api.example.test
  path=/me

If sharing CookieStore:
  Set-Cookie: sid=TOKEN_A; Path=/
  then Set-Cookie: sid=TOKEN_B; Path=/
  -> the next request may carry TOKEN_B,
     even when code thinks it is calling for Alice.
```

`Domain`, `Path`, and `Secure` **have no “userId” dimension**. One host can serve millions of users; if a Java server's outbound client uses a global cookie jar, valid host matching can still **send the wrong valid token**.

### 6.1. Common Mistakes

```java
// Anti-pattern: one static jar attached to every client.
static final CookieManager SHARED =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

// Each request/user creates a new client yet STILL shares the jar.
HttpClient clientForAnyUser = HttpClient.newBuilder()
        .cookieHandler(SHARED).build();
```

The code above illustrates the problem, not a complete program. No amount of `synchronized` fixes **wrong ownership**: even if the store is thread-safe, it still holds credentials for different identities. Synchronization prevents data races; it does not separate sessions.

## 7. Browser Cookie Scope: Domain, Path, Secure, HttpOnly, SameSite

The attributes below are important, yet solve **different problems**:

| Attribute/Rule | Goal | Does Not Guarantee |
| --- | --- | --- |
| Omit `Domain` | Browser creates a **host-only cookie**, not spread to subdomains. | Does not isolate two users on the same host/profile. |
| `Domain=example.test` | Allows the cookie to apply to the domain and matching subdomains. | Does not prove subdomains are trusted; can widen attack surface. |
| `Path=/app` | Limits request paths receiving the cookie via path-matching. | Not a security boundary between apps on the same host. |
| `Secure` | Browser sends the cookie over HTTPS/secure channels per policy. | Does not prevent XSS/CSRF/token theft elsewhere. |
| `HttpOnly` | Prevents `document.cookie` from reading the cookie via browser JavaScript. | Does not stop malicious scripts from triggering authenticated browser actions. |
| `SameSite=Strict/Lax/None` | Restricts cookies in cross-site browser request contexts. | Does not replace authentication/authorization or CSRF tokens. |
| `Max-Age`/`Expires` | User-agent TTL/persistence. | Does not revoke the token on the server. |
| `__Host-` prefix | Supporting browsers require Secure, `Path=/`, no Domain, secure origin. | Does not separate users on the same host/browser profile or provide TLS automatically. |
| `Partitioned` | Browser partitioned-cookie mechanism in third-party contexts where supported. | Not a per-user isolation mechanism for Java CookieManager. |

**“Session” cookies in browsers** are normally shared across tabs in the same browser profile, not isolated between tab A/user A and tab B/user B. If you truly need two independent identities signed in to the same website, use **separate browser profiles/containers** or a dedicated application-isolation design; `Path` does not reliably isolate users.

### 7.1. Domain: Host-Only and Subdomains

In modern browsers, omitting `Domain` normally creates a **host-only** cookie (strictly the host that set it). With `Domain=example.test`, the cookie can be sent to `api.example.test`, `shop.example.test`, and matching subdomains—if accepted by the browser under public-suffix/host rules.

**Recommendation:** session auth cookies should **omit Domain** unless subdomain sharing is required. If multiple apps share a parent domain with differing trust levels, avoid broad Domains to prevent cookie tossing and subdomain fixation.

**Do not confuse with `java.net.HttpCookie`:** the JDK 24/26 implementation has **partial** RFC 6265 support and `HttpCookie.domainMatches` also documents legacy RFC 2965 matching rules. In JDK 24 tests, `Domain=.example.test` was accepted by the cookie manager and sent to a subdomain, whereas `Domain=example.test` was rejected by `ACCEPT_ORIGINAL_SERVER` in the same scenario. **Do not turn this quirk into a mandatory rule for modern browsers.** It is proof that you must test the exact HTTP client/provider if an application relies on cookie-domain behavior.

### 7.2. Ports Do Not Isolate Cookies

Under the cookie protocol, ports are not a security boundary component as many assume:

```text
https://api.example.test:443/account
https://api.example.test:8443/account
```

Cookies can be sent to **the same host on a different port**, depending on scheme/path/attributes and the user agent. Do not assume running multi-user apps on different ports of the same host automatically separates auth cookies.

In `CookieScopeRulesDemo`, the `portNotAnIsolationBoundary=PASS` check demonstrates on JDK 24 that a Secure cookie matching domain/path is still selected for a URI on the same host at port 8443.

### 7.3. Path Is Not an Authorization Boundary

`Path=/portal` typically restricts **automatic sending** of the cookie to `/portal` and subpaths. On the same host, however, apps can read/write cookies across other paths; cross-path JavaScript access is also not a user-level security boundary. Applications at different trust levels should prefer **host separation** and explicit auth design rather than treating `Path` as a sandbox.

### 7.4. Secure and HTTPS

A production session auth cookie should carry `Secure` and be sent over HTTPS throughout the entire session. `Secure` enforces secure-channel transmission rules, yet misconfigured TLS termination/proxy forwarding or an unblocked public HTTP endpoint can still introduce risk.

**In the loopback HTTP demo**, `Set-Cookie` intentionally **omits `Secure`** so Java `HttpClient` can send the token over `http://localhost` for testing. This is **an exception for local testing**, not a configuration template for internet-facing production.

### 7.5. SameSite and CSRF

- `SameSite=Strict` fits when an application does not need cross-site navigation/flows carrying cookies.
- `SameSite=Lax` generally supports safe top-level navigations, yet does not stop all CSRF.
- `SameSite=None` is for cases genuinely requiring cross-site delivery and per browser rules must be combined with `Secure`.
- Do not rely on browser default SameSite: actual defaults vary by environment.
- For state-changing requests, consider CSRF tokens, Origin/Referer validation, and custom headers per threat model.

**`SameSite` is a browser rule, not proof of user authentication, and it does not require Java CookieManager to simulate all browser same-site conditions.** CORS is not authentication either.

### 7.6. `__Host-` Cookie Prefix

A commonly used browser auth cookie configuration:

```http
Set-Cookie: __Host-sid=RANDOM_TOKEN; Path=/; Secure; HttpOnly; SameSite=Lax
```

Under browser prefix rules, `__Host-` requires `Secure`, no `Domain`, `Path=/`, and a secure origin. This reduces the risk of cookies being overwritten by subdomains. However:

- It does not automatically ensure high token entropy.
- It does not automatically terminate sessions on the server.
- It does not replace per-user jar isolation in a Java backend.
- Ports remain no cookie isolation boundary.
- Do not assume Java `HttpCookie` performs full browser prefix validation.

This example header is for a **conceptual HTTPS production policy**; do not use it verbatim in the HTTP localhost demo.

## 8. Server-Side Session Store and User/Tenant Binding

The server should store a session record describing identity and lifecycle. Model:

```text
token verifier -> SessionRecord {
    userId
    tenantId
    authenticationLevel
    createdAt
    lastActivityAt
    absoluteExpiresAt
    revoked
    device / session metadata
}
```

This is a data model, not a JDK object. The server must **verify the record on every authenticated request** and enforce authorization on the target resource. A cookie named `sid` merely identifies a record while the token is unrevoked; the token value is **not `userId`**.

### 8.1. Do Not Trust userId from Query/Header After Seeing a Cookie

Boundary mistake:

```text
GET /orders?userId=alice
Cookie: sid=TOKEN_BOB

Application:
  "Has sid cookie, so use userId=alice from query"
  -> broken access control if Bob can view Alice's data.
```

Correct: derive the **authenticated principal from server-side token lookup**, then verify that the resource belongs to that user/tenant per policy. A `userId` in a query/path can serve as input **to select a resource**, but **grants no authority by itself**. This defends against broken object-level authorization/IDOR independently of the cookie manager.

### 8.2. Session Fixation and Rotation

When a user transitions from anonymous → authenticated, or upon privilege elevation, the server should **issue a new session ID** and invalidate the old ID per policy. Never reuse a client-supplied ID and attach login privileges to it.

In the demo, each `POST /login` generates a new token using `SecureRandom` (simulating session issuance). **The demo does not verify passwords and is not a production authentication system**; it merely accepts fake user labels `alice`/`bob` to demonstrate cookie jar isolation.

### 8.3. Idle/Absolute Timeout, Revocation, Logout

- **Idle timeout:** inactivity beyond the policy window invalidates the session.
- **Absolute timeout:** total lifetime expires even with activity.
- **Logout:** revoke the server-side session record and send a cookie deletion matching `Path/Domain`.
- **Reauthentication:** may be required for sensitive actions or risk signals.
- **Rotation:** issue a new token with replay/race handling per policy.

Sending `Set-Cookie: sid=; Max-Age=0; Path=/` only **deletes the cookie on the user agent**. **Server-side session revocation is mandatory**, because a stolen copy of the session token can still be sent from another HTTP client.

### 8.4. Distributed Session Storage

The demo uses an in-memory `ConcurrentHashMap` for brevity. Multi-replica production services typically need a centralized/replicated session store or a carefully evaluated token/state architecture. Consider:

- Atomic revocation/rotation.
- TTL consistency and clock handling.
- Races among logout/retries/parallel requests.
- Hashing/verifier storage if the threat model includes read-only store leaks.
- Tenant separation and access control on the data store.
- At-rest encryption and backup protection.
- Eviction/cleanup, metrics, auditing, and incident response.

Do not use a simple static map and assume sessions persist across restarts or horizontal scaling.

## 9. Designing Per-User/Per-Session CookieManager

A Java service calling an upstream service on behalf of multiple users should have a **session context with explicit ownership**:

```text
Incoming request (verified principal = Alice)
    |
resolve logical outbound-session key:
  tenant=X + user=Alice + upstream-account=A
    |
lookup/create CookieManager scoped for this identity
    |
invoke upstream via HttpClient tied to that cookie jar
    |
response goes back only to Alice's request context
```

Rules:

1. Never use a singleton jar for all users.
2. Do not create a new jar on **every request** if state must persist across requests; create one per **logical session/login**.
3. Key isolation contexts by **verified principal/tenant/account**, never by an arbitrary `userId` from an unverified HTTP header.
4. One user with multiple upstream accounts may need **multiple separate jars** even with the same `userId`.
5. Do not rely on `ThreadLocal` as a session boundary across asynchronous callbacks/retries; pass context explicitly.
6. Manage lifecycle: create, use, rotate, logout/revoke, expire, clear/dispose.
7. When using retries/redirects, audit host/credentials and whether cookies could be sent to the wrong server.
8. With a system-level shared `HttpClient`, do not attach a shared CookieManager to send authenticated cookies for multiple users.
9. Enforce **cache isolation**: user-specific HTTP responses must never be stored under a URL-only cache key.
10. Never use `CookieStore.getCookies()` for debug logging; those can be bearer tokens.

### 9.1. When Is One Shared CookieManager Appropriate?

A **single-user desktop app** or a **single service account** with one principal and one upstream session can use one long-lived CookieManager. Whenever one process handles multiple logical identities, however, a shared jar can mix sessions. “All requests go to the same domain” is a reason to **separate jars even more strictly**, not a reason to merge them.

## 10. Complete Program 1 — CookieSessionIsolationDemo.java

This program **uses no real accounts**. It creates an `HttpServer` on loopback with three routes:

- `POST /login`: accepts fake label `alice` or `bob` to **simulate** session creation, generates a 192-bit token via `SecureRandom`, stores the mapping on the server, and returns `Set-Cookie`.
- `GET /me`: reads the `sid` cookie, looks up the session store, and returns `user:alice` or `user:bob` if valid, otherwise 401.
- `POST /logout`: removes the token from the session store and sends a `Max-Age=0` cookie.

The program creates `HttpClient` instances with **separate CookieManagers** for Alice and Bob, then intentionally creates two clients sharing **one `CookieManager`** in the **negative test** section. It proves:

- With separate jars: Alice gets only Alice, Bob gets only Bob.
- With a shared jar: the client meant to represent Bob can see Alice's session cookie, and then the client meant to represent Alice can see Bob's session cookie. This is **an architectural bug demonstrated without real data**, not a pattern to deploy.
- Clearing the jar does not automatically revoke the server token.
- Logging out Alice invalidates Alice's old token while Bob remains unaffected.
- Cookie policy `ACCEPT_NONE` does not establish an authenticated session after a cookie-setting response, and an `HttpClient` without a cookie jar does not retain sessions automatically.

**Requires no Internet connection, database, Maven/Gradle, or external libraries.**

### 10.1. Full Source

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.time.Duration;
import java.util.Base64;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class CookieSessionIsolationDemo {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Map<String, String> SESSIONS = new ConcurrentHashMap<>();
    private static final Set<String> DEMO_USERS = Set.of("alice", "bob");

    static String newToken() {
        byte[] bytes = new byte[24];
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }

    static String cookieValue(HttpExchange e) {
        for (String header : e.getRequestHeaders().getOrDefault(
                "Cookie", java.util.List.of())) {
            for (String piece : header.split(";")) {
                String item = piece.trim();
                if (item.startsWith("sid=")) {
                    return item.substring(4).replace("\"", "");
                }
            }
        }
        return null;
    }

    static void respond(HttpExchange e, int status, String text)
            throws IOException {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        e.getResponseHeaders().set("Content-Type",
                "text/plain; charset=utf-8");
        e.getResponseHeaders().set("Cache-Control", "no-store");
        e.sendResponseHeaders(status, bytes.length);
        try (var out = e.getResponseBody()) {
            out.write(bytes);
        }
    }

    static boolean method(HttpExchange e, String wanted)
            throws IOException {
        if (wanted.equals(e.getRequestMethod())) return true;
        e.getResponseHeaders().set("Allow", wanted);
        respond(e, 405, "method-not-allowed");
        return false;
    }

    static void login(HttpExchange e) throws IOException {
        try (e) {
            if (!method(e, "POST")) return;
            byte[] bytes;
            try (var input = e.getRequestBody()) {
                bytes = input.readNBytes(16);
            }
            String user = new String(bytes, StandardCharsets.UTF_8);
            if (!DEMO_USERS.contains(user)) {
                respond(e, 400, "demo-user-unknown");
                return;
            }
            String token = newToken();
            SESSIONS.put(token, user);
            // LOCAL HTTP DEMO ONLY: production requires HTTPS and Secure.
            e.getResponseHeaders().add("Set-Cookie",
                    "sid=" + token + "; Path=/; HttpOnly; SameSite=Lax");
            respond(e, 200, "session-created");
        }
    }

    static void me(HttpExchange e) throws IOException {
        try (e) {
            if (!method(e, "GET")) return;
            String token = cookieValue(e);
            String user = token == null ? null : SESSIONS.get(token);
            if (user == null) {
                respond(e, 401, "anonymous");
            } else {
                respond(e, 200, "user:" + user);
            }
        }
    }

    static void logout(HttpExchange e) throws IOException {
        try (e) {
            if (!method(e, "POST")) return;
            String token = cookieValue(e);
            if (token != null) SESSIONS.remove(token);
            e.getResponseHeaders().add("Set-Cookie",
                    "sid=; Max-Age=0; Path=/; HttpOnly; SameSite=Lax");
            respond(e, 200, "logged-out");
        }
    }

    static HttpClient client(CookieManager jar) {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .cookieHandler(jar)
                .build();
    }

    static HttpResponse<String> call(HttpClient client,
            URI base, String path, String body) throws Exception {
        HttpRequest.Builder builder = HttpRequest.newBuilder(
                base.resolve(path)).timeout(Duration.ofSeconds(5));
        if (body == null) builder.GET();
        else builder.POST(HttpRequest.BodyPublishers.ofString(
                body, StandardCharsets.UTF_8));
        return client.send(builder.build(),
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }

    static void check(String name, HttpResponse<String> actual,
                      int status, String body) {
        if (actual.statusCode() != status || !body.equals(actual.body())) {
            throw new AssertionError(name + ": expected " + status + "/"
                    + body + ", got " + actual.statusCode() + "/"
                    + actual.body());
        }
        System.out.println(name + "=PASS");
    }

    static void yes(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        System.out.println(name + "=PASS");
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
        ExecutorService pool = Executors.newFixedThreadPool(4);
        server.setExecutor(pool);
        server.createContext("/login", CookieSessionIsolationDemo::login);
        server.createContext("/me", CookieSessionIsolationDemo::me);
        server.createContext("/logout", CookieSessionIsolationDemo::logout);
        try {
            server.start();
            URI base = URI.create(
                    "http://localhost:" + server.getAddress().getPort() + "/");
            CookieManager aliceJar = new CookieManager(
                    null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
            CookieManager bobJar = new CookieManager(
                    null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
            HttpClient alice = client(aliceJar);
            HttpClient bob = client(bobJar);

            check("freshAliceAnonymous",
                    call(alice, base, "/me", null), 401, "anonymous");
            check("aliceLogin",
                    call(alice, base, "/login", "alice"),
                    200, "session-created");
            check("bobLogin",
                    call(bob, base, "/login", "bob"),
                    200, "session-created");
            check("aliceIsolated",
                    call(alice, base, "/me", null),
                    200, "user:alice");
            check("bobIsolated",
                    call(bob, base, "/me", null),
                    200, "user:bob");
            yes("isolatedJarsSeparate", aliceJar != bobJar
                    && aliceJar.getCookieStore().getCookies().size() == 1
                    && bobJar.getCookieStore().getCookies().size() == 1);

            String aliceOld = aliceJar.getCookieStore().getCookies()
                    .stream().filter(c -> "sid".equals(c.getName()))
                    .findFirst().orElseThrow().getValue();

            CookieManager sharedJar = new CookieManager(
                    null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
            HttpClient sharedOne = client(sharedJar);
            HttpClient sharedTwo = client(sharedJar);
            check("sharedDemoLoginAlice",
                    call(sharedOne, base, "/login", "alice"),
                    200, "session-created");
            check("sharedJarAliceSeenByBob",
                    call(sharedTwo, base, "/me", null),
                    200, "user:alice");
            check("sharedDemoLoginBob",
                    call(sharedTwo, base, "/login", "bob"),
                    200, "session-created");
            check("sharedJarBobSeenByAlice",
                    call(sharedOne, base, "/me", null),
                    200, "user:bob");
            sharedJar.getCookieStore().removeAll();
            check("sharedJarCleared",
                    call(sharedOne, base, "/me", null),
                    401, "anonymous");

            check("logoutAlice",
                    call(alice, base, "/logout", ""),
                    200, "logged-out");
            check("aliceInvalidated",
                    call(alice, base, "/me", null),
                    401, "anonymous");
            check("bobUnaffected",
                    call(bob, base, "/me", null),
                    200, "user:bob");

            HttpClient noJar = HttpClient.newHttpClient();
            HttpRequest replay = HttpRequest.newBuilder(base.resolve("/me"))
                    .timeout(Duration.ofSeconds(5))
                    .header("Cookie", "sid=" + aliceOld)
                    .GET().build();
            check("replayedOldTokenRejected",
                    noJar.send(replay, HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8)),
                    401, "anonymous");
            check("noCookieClientAnonymous",
                    call(noJar, base, "/me", null),
                    401, "anonymous");

            CookieManager reject =
                    new CookieManager(null, CookiePolicy.ACCEPT_NONE);
            HttpClient noCookies = client(reject);
            check("noCookieAcceptPolicyLogin",
                    call(noCookies, base, "/login", "alice"),
                    200, "session-created");
            check("acceptNoneDoesNotPersist",
                    call(noCookies, base, "/me", null),
                    401, "anonymous");
            System.out.println("checks=18/18");
        } finally {
            server.stop(0);
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
            SESSIONS.clear();
        }
    }
}
```

### 10.2. Compiling and Running

Save the UTF-8 source strictly as `CookieSessionIsolationDemo.java` and run:

```bash
javac --release 17 -encoding UTF-8 CookieSessionIsolationDemo.java
java CookieSessionIsolationDemo
```

`jdk.httpserver` provides `HttpServer`, `java.net.http` provides `HttpClient`, and `java.base` contains `CookieManager`. With Java 17+ and classpath code like this demo, the JDK resolves them during compilation. If using a named `module-info.java`, declare `requires jdk.httpserver;` and `requires java.net.http;`. No external JAR is needed. The server binds loopback on an OS-assigned port and stops in `finally`.

### 10.3. Verified Exact Stdout on JDK 24

```text
freshAliceAnonymous=PASS
aliceLogin=PASS
bobLogin=PASS
aliceIsolated=PASS
bobIsolated=PASS
isolatedJarsSeparate=PASS
sharedDemoLoginAlice=PASS
sharedJarAliceSeenByBob=PASS
sharedDemoLoginBob=PASS
sharedJarBobSeenByAlice=PASS
sharedJarCleared=PASS
logoutAlice=PASS
aliceInvalidated=PASS
bobUnaffected=PASS
replayedOldTokenRejected=PASS
noCookieClientAnonymous=PASS
noCookieAcceptPolicyLogin=PASS
acceptNoneDoesNotPersist=PASS
checks=18/18
```

There are **18 PASS checks** and one summary line. No random tokens are printed. Results do not depend on specific token values because checks compare only safe statuses/bodies.

### 10.4. Interpreting Each Result Group

**`freshAliceAnonymous`:** an unauthenticated client has no `sid`, and the server returns 401. The `me` handler proactively handles `token == null` without calling `ConcurrentHashMap.get(null)`.

**`aliceLogin/bobLogin`:** two HTTP clients with two separate cookie jars receive separate `Set-Cookie` headers. The user labels are purely for simulation, with no password or real identity check.

**`aliceIsolated/bobIsolated/isolatedJarsSeparate`:** subsequent requests automatically carry the matching cookie; Alice's and Bob's `CookieStore` instances are distinct objects.

**`sharedDemoLoginAlice` then `sharedJarAliceSeenByBob`:** the first client writes Alice's token into a `sharedJar`; the second client, though logically labeled “Bob client”, automatically sends Alice's token. The check intentionally asserts `user:alice` to expose the hazard.

**`sharedDemoLoginBob` then `sharedJarBobSeenByAlice`:** Bob's login writes a new `sid` cookie into **the same jar**, causing the first client to subsequently see Bob's session. This is a **cautionary negative test**, not “correct production behavior”.

**`sharedJarCleared`:** calling `removeAll()` on the shared store stops the client from automatically sending cookies. However, an issued token on the server is not revoked merely because the client cleared its jar.

**`logoutAlice/aliceInvalidated`:** the `/logout` handler removes Alice's token mapping from `SESSIONS`. Afterward, Alice is unauthenticated.

**`bobUnaffected`:** Bob uses a separate jar and still has a valid session; Alice logging out does not terminate Bob's session.

**`replayedOldTokenRejected`:** a jar-less client intentionally replays Alice's old token; the server still returns 401 because the record was destroyed. This demonstrates **server-side revocation**, as opposed to deleting cookies on the client.

**`noCookieClientAnonymous`:** `HttpClient.newHttpClient()` without a cookie handler does not retain the session cookie in this test.

**`noCookieAcceptPolicyLogin` then `acceptNoneDoesNotPersist`:** `ACCEPT_NONE` receives the “session-created” HTTP response, yet does not save the cookie, so the next request stays unauthenticated.

### 10.5. Demo Limitations — Do Not Copy Verbatim into Production

- The `POST /login` endpoint accepts only fake labels `alice`/`bob`, with **no passwords**, OAuth2/OIDC, or credential validation. This generates dummy data to test cookie isolation, **not an authentication implementation**.
- `sid` on localhost HTTP **omits `Secure`** so the demo can run. Over production HTTPS, set `Secure`, `HttpOnly`, and appropriate `SameSite`; consider the `__Host-` prefix.
- `ConcurrentHashMap` lacks session idle/absolute timeouts, persistence, distributed storage, and authZ/tenant binding.
- `cookieValue` is a minimal parser for a single simple cookie; it is not a full parser for untrusted raw Cookie headers, duplicate cookie names, quoting, or profile edge cases.
- `readNBytes(16)` is a toy input limit, not a production login API.
- There is no CSRF token/referer/origin checking; the login/logout routes do not serve Internet browsers.
- Network failures, redirects, retries, and real identity providers are not handled.
- The lesson's goal is **cookie jar scope and server revocation**, not providing a full-featured secure session framework.
- The tests do not run in a browser; `HttpClient` and `CookieManager` differ from browsers regarding SameSite/prefixes.

## 11. Complete Program 2 — CookieScopeRulesDemo.java

The second test uses no network. It invokes directly:

```java
CookieManager.put(URI responseUri,
                  Map<String, List<String>> responseHeaders);
CookieManager.get(URI requestUri,
                  Map<String, List<String>> requestHeaders);
```

These are conceptual method signatures, not standalone runnable code without a manager instance and real arguments. `put` stores cookies from `Set-Cookie`, and `get` generates cookie headers matching the URI per the Java implementation.

### 11.1. What Is Verified

- HTTPS + matching path returns the `Secure` cookie.
- HTTP does not send the `Secure` cookie.
- A non-Secure preferences cookie can still be sent over HTTP; never use this kind of cookie for session auth.
- Path `/account` is not applied to `/public`.
- Host-only cookies are not sent to a different host.
- A different port with the same host/scheme/path **does not create an isolation boundary**.
- Explicit `Domain=.example.test` on the test JDK allows subdomains to receive the cookie.
- `Max-Age=0` no longer appears when retrieving cookies.
- `CookieStore.removeAll` clears client cookie state.

### 11.2. Full Source

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.util.List;
import java.util.Map;

public final class CookieScopeRulesDemo {
    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        System.out.println(name + "=PASS");
    }

    private static String cookies(CookieManager manager, String uri)
            throws Exception {
        return manager.get(URI.create(uri), Map.of())
                .getOrDefault("Cookie", List.of()).toString();
    }

    public static void main(String[] args) throws Exception {
        CookieManager jar = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
        URI host = URI.create("https://api.example.test/login");
        jar.put(host, Map.of("Set-Cookie", List.of(
                "sid=abc123; Path=/account; Secure; HttpOnly",
                "prefs=vi; Path=/; Max-Age=3600")));

        String sameHttps = cookies(jar,
                "https://api.example.test/account/profile");
        check("httpsAccountSendsSid",
                sameHttps.contains("sid=abc123"));
        check("httpsAccountSendsPrefs",
                sameHttps.contains("prefs="));

        String http = cookies(jar,
                "http://api.example.test/account/profile");
        check("httpBlocksSecureSid",
                !http.contains("sid=abc123"));
        check("httpAllowsNonSecurePrefs",
                http.contains("prefs="));

        String otherPath = cookies(jar,
                "https://api.example.test/public");
        check("pathLimitsSid",
                !otherPath.contains("sid=abc123"));
        check("pathAllowsPrefs",
                otherPath.contains("prefs="));

        String otherHost = cookies(jar,
                "https://untrusted.example.test/account/profile");
        check("hostOnlyLimitsSid",
                !otherHost.contains("sid=abc123"));
        check("hostOnlyLimitsPrefs",
                !otherHost.contains("prefs="));

        String otherPort = cookies(jar,
                "https://api.example.test:8443/account/profile");
        check("portNotAnIsolationBoundary",
                otherPort.contains("sid=abc123"));

        // JDK HttpCookie has partial RFC 6265 support;
        // historical domain matcher expects leading dot here.
        jar.put(host, Map.of("Set-Cookie", List.of(
                "team=shared; Domain=.example.test; Path=/; Secure")));
        check("domainCookieReachesSubdomain",
                cookies(jar,
                        "https://sub.example.test/").contains("team="));

        jar.put(host, Map.of("Set-Cookie", List.of(
                "short=later; Path=/; Max-Age=0")));
        check("expiredCookieNotSent",
                !cookies(jar,
                        "https://api.example.test/").contains("short="));

        jar.getCookieStore().removeAll();
        check("removeAllClearsJar",
                cookies(jar,
                        "https://api.example.test/account/profile")
                        .equals("[]"));
        System.out.println("scopeChecks=12/12");
    }
}
```

### 11.3. Compiling, Results, and Formatting Differences Explained

```bash
javac --release 17 -encoding UTF-8 CookieScopeRulesDemo.java
java CookieScopeRulesDemo
```

**Verified Stdout on JDK 24:**

```text
httpsAccountSendsSid=PASS
httpsAccountSendsPrefs=PASS
httpBlocksSecureSid=PASS
httpAllowsNonSecurePrefs=PASS
pathLimitsSid=PASS
pathAllowsPrefs=PASS
hostOnlyLimitsSid=PASS
hostOnlyLimitsPrefs=PASS
portNotAnIsolationBoundary=PASS
domainCookieReachesSubdomain=PASS
expiredCookieNotSent=PASS
removeAllClearsJar=PASS
scopeChecks=12/12
```

There are **12 PASS checks** and one summary line. The `example.test` URIs are merely strings passed to `CookieManager.get/put`; the program **makes no HTTP connections to those domains**.

A helpful API detail: the JDK can serialize the `prefs` cookie as `prefs="vi";$Path="/";...` rather than literal `prefs=vi`. Therefore, the check tests `contains("prefs=")` instead of relying on one version-specific header format. If an application needs standard header parsing, use a proper parser instead of calling `String.contains` as authorization logic. **This code only tests cookie-selection behavior**, not how to read access permissions in production.

### 11.4. Do Not Misinterpret the Domain Result

Java SE 26 `HttpCookie` states **partial support for RFC 6265**. In the JDK 24 runtime used for testing, `CookieManager` with `CookiePolicy.ACCEPT_ORIGINAL_SERVER` accepted `Domain=.example.test` for a subdomain, yet **did not accept `Domain=example.test`** in the corresponding scenario. This relates to Java's historical domain matcher.

Under **modern browser cookie rules**, a leading dot in Domain can be ignored per standard semantics. **Do not use JDK quirks to design browser security policies**, and do not use browser assumptions to guess `CookieManager` behavior without testing.

## 12. Preventing Cookie Leaks Under Concurrent Multi-User Handling

A Java service typically runs concurrent request handlers. Session-scope bugs do not even require a race condition:

```text
t=1 Alice request -> sharedJar receives sid=A
t=2 Bob request   -> sharedJar sends sid=A -> wrong user
t=3 Bob login     -> sharedJar receives sid=B (replaces A)
t=4 Alice request -> sharedJar sends sid=B -> wrong user
```

This is an **ownership** bug reproducible sequentially; adding `synchronized`/locks on the cookie manager **does not fix the identity**.

### 12.1. Multi-Tenancy

In a multi-tenant system, never key a shared jar only by `host` or `serviceName` when multiple tenants/users hit the same upstream origin. A proper partition key may need:

```text
(tenantId, verifiedUserId, upstreamAccountId, authSessionId)
```

Use only verified/controlled keys. Depending on the use case, the same user may have multiple sessions across devices or multiple upstream accounts—each credential context needs separate isolation.

### 12.2. Background Jobs and Async Callbacks

When thousands of tasks run concurrently:

- Pass an explicit `UserSessionContext` into each task.
- Do not rely on a mutable static `currentUser` variable.
- Do not rely on `ThreadLocal` without propagating context across async boundaries.
- Do not reuse a global `HttpClient` with a global cookie jar across multiple tenants.
- Before every upstream request, verify session ownership is still valid.
- When a user logs out, cancel queued jobs or prevent jobs from continuing to use the revoked credential.
- If a cookie jar has a TTL, tie resource cleanup to the logical session lifecycle.

### 12.3. Redirects and Same-Origin Assumptions

An HTTP client has its own redirect policy. When a request carries a session cookie and the server returns a redirect, evaluate:

- Is the redirect target host trusted/allowlisted?
- Where could the client's cookie/domain/path matching send the cookie?
- Are custom `Authorization` headers copied to the redirect target?
- Could an HTTPS→HTTP downgrade happen?
- Could it redirect from tenant A's host to tenant B's host?

Do not enable `followRedirects(ALWAYS)` on an application's outbound client carrying strong credentials without URI policies and testing.

## 13. Shared Response Caches Can Also Mix Users

Even when cookie jars are properly isolated, a caching layer can return another user's data if the cache key uses only the URL:

```text
GET /account -> cache key "/account"
Alice -> response "balance Alice" is cached
Bob   -> cache hit "/account" => receives "balance Alice"
```

For session-sensitive content, use an appropriate caching policy such as:

```http
Cache-Control: no-store
```

This is a **sample header**; production systems must evaluate browser/private/shared caches and CDN behavior. Some scenarios permit controlled `private` caching, yet **never use a shared cache by default for authenticated content**. `Vary: Cookie` is not a universal fix safe across every proxy/CDN; you must understand actual cache keys and bypass rules.

Similarly, never put session tokens into `ETag`, URLs, analytics events, or logs. Whether using OAuth bearer tokens or cookies, every credential requires strict access boundaries.

## 14. Test Matrix to Prevent Cross-User Cookie Sharing

| Test | Setup | Expected Result |
| --- | --- | --- |
| Independent Alice and Bob | Two CookieManagers, same URL. | Alice→Alice, Bob→Bob. |
| Shared jar | Two HttpClients pointing to one CookieManager. | Negative test catches session crossover. |
| `ACCEPT_ORIGINAL_SERVER` policy | One shared jar, same host. | Policy does not separate users itself. |
| Fresh unauthenticated user | Empty jar. | 401/anonymous. |
| Client without cookie handler | `HttpClient.newHttpClient()`. | Does not replay session from another user's jar. |
| `ACCEPT_NONE` | Rejects `Set-Cookie`. | Subsequent request remains anonymous. |
| Logout | Revoke server session + expire cookie. | Old token is invalid. |
| Replay logged-out token | Custom request with old token. | 401; server-side revocation works. |
| Bob when Alice logs out | Two independent jars. | Bob remains authenticated. |
| Same host, different port | Cookie scoped to same host. | Do not assume port creates isolation. |
| Secure cookie over HTTP | HTTP URL. | Secure cookie not sent per policy. |
| Host-only cookie to subdomain | Different host. | Not sent per host-only rule. |
| Broad Domain | Parent domain cookie. | Detect potential sharing across subdomains. |
| Path restriction | `/account` vs. `/public`. | Scoped by path, not authZ. |
| Expired cookie | `Max-Age=0`. | Not sent again. |
| Duplicate cookie names | Two names/scopes/paths. | Parser/server applies deterministic policy, not random choice. |
| Multi-thread/async | Two users running concurrently. | No cross-session state. |
| Multi-tenant | Same host and user labels, different tenants. | Token bound to right tenant and resource authZ checked. |
| Browser tabs | Two tabs in same profile. | Do not expect cookies to isolate per tab automatically. |
| Login privilege upgrade | Old ID and new ID. | Old token invalidated on rotation. |
| Cache isolation | `GET /me` `/account`. | Never serves cross-user cached response. |
| Redirect | 3xx from upstream. | Never leaks cookie/token to unauthorized host. |

**Tests must never print raw cookie values.** Instead, assert synthetic statuses/bodies, a session identifier hash only in controlled environments, or jar counts; never write secrets to CI logs.

## 15. Common Anti-Patterns

| Mistake | Why Dangerous | Right Approach |
| --- | --- | --- |
| One `static CookieManager` for all users. | Sends wrong user's session cookie to same origin. | One jar per logical user/session. |
| Two HttpClients sharing one `CookieManager`. | Still shares the same store. | Two independent CookieManagers + stores. |
| `CookieHandler.setDefault` in a multi-user service. | Global cookie state without user identity. | Per-client handler and explicit ownership. |
| Using `ThreadLocal` as sole user scope. | Async/pooled threads can drift across sessions. | Pass verified session context. |
| `CookiePolicy.ACCEPT_ORIGINAL_SERVER` = per-user policy. | Checks only server/domain rules, unaware of principal. | Separate jars and check authZ. |
| `Domain=example.test` for sessions not needing subdomains. | Cookie spreads to untrusted subdomains. | Host-only, omit Domain. |
| Using `Path` to isolate two tenants. | Path is not a security boundary. | Tenant authorization and jar isolation. |
| Assuming different port means different user. | Cookie scope is not port-isolated. | Host separation + principal binding. |
| Assuming `HttpOnly` stops all XSS abuse. | Scripts can still invoke actions with browser credentials. | Prevent XSS, CSRF, and enforce authZ. |
| Assuming `SameSite` is authentication. | Only a browser cross-site delivery control. | AuthN/authZ and CSRF defenses. |
| Sending session tokens in URLs. | Leaks via history/logs/referrers. | HttpOnly Secure cookie or evaluated mechanism. |
| Token is email/userId/timestamp. | Predictable / leaks PII. | Opaque CSPRNG token. |
| Only deleting the cookie on logout. | Server session stays valid if token is replayed. | Server-side revoke + cookie expiry. |
| Trusting browser close as logout. | Session restore and stolen copies remain valid. | Server-side idle/absolute timeouts. |
| Treating JDK CookieManager like Chrome. | `HttpCookie` is partial RFC 6265, lacking full SameSite/CHIPS. | Test actual client implementation. |
| Printing `CookieStore.getCookies()` when debugging. | Leaks bearer credentials. | Redact/hash; never log raw secrets. |
| Shared HTTP response cache keyed only by URL. | Returns Alice's data to Bob. | Cache isolation/`no-store` for sensitive data. |
| Picking account from query input after seeing `sid`. | IDOR/tenant breakout. | Derive verified principal from token. |
| Logging out Alice via `sharedJar.removeAll()`. | Can delete Bob's cookie and fails to revoke server tokens. | Separate jar ownership + server revoke. |
| Using one test jar for multiple test users. | CI mixes state; flaky/leaky tests. | Set up/tear down a dedicated jar per test. |

## 16. Production Deployment Checklist

- [ ] Clearly separated cookie scope, client jar ownership, and server principal scope?
- [ ] Each user/tenant/upstream login has an independent CookieManager when needed?
- [ ] No global CookieHandler or static cookie jar holding multi-user sessions?
- [ ] HttpClient created/attached with the right `cookieHandler` per logical session?
- [ ] No shared CookieStore across supposedly independent managers?
- [ ] Not relying on `ThreadLocal` as the sole identity source across async workers?
- [ ] On login, server issues a new token from a CSPRNG with sufficient entropy?
- [ ] Token is opaque, free of readable PII/userId/role, and never in URLs?
- [ ] Production auth cookies have Secure, HttpOnly, and appropriate SameSite over HTTPS?
- [ ] Considered `__Host-` prefix, host-only cookies, and `Path=/`?
- [ ] Omitted broad `Domain` unless subdomain sharing is genuinely required?
- [ ] Not relying on `Path`/port to isolate tenants or users?
- [ ] Understand how browser cookie rules differ from Java CookieManager's partial RFC 6265 support?
- [ ] Server session record binds `userId`, `tenantId`, expiration, and revoked state?
- [ ] Every endpoint checks resource-level authorization using the verified principal?
- [ ] ID rotated on login/privilege change and session fixation prevented?
- [ ] Idle and absolute timeouts, logout revocation, and replay tests implemented?
- [ ] Only the right jar's cookies cleared on session end, never someone else's jar?
- [ ] Secrets/log redaction and `Cache-Control: no-store` enabled for sensitive data?
- [ ] Redirect/proxy/`Authorization` header controls enforced in outbound clients?
- [ ] Tested same-host different-port, Domain/Path, Secure, and expiry against the real JDK?
- [ ] Concurrent tests with two users, same host, same cookie name?
- [ ] Evaluated retries, background tasks, and multi-replica session storage?
- [ ] Kept fake login demos completely separate from production authentication implementations?

## 17. Practice Exercises

**A — Two users, one host.** Run `CookieSessionIsolationDemo` and explain why `aliceIsolated` and `bobIsolated` PASS when using two separate jars.

**B — Shared jar.** Replace the two jars with one shared jar and observe `sharedJarAliceSeenByBob` and `sharedJarBobSeenByAlice`. Do not use real users or tokens in tests.

**C — ACCEPT_ORIGINAL_SERVER.** State why the acceptance policy still does not separate Alice and Bob: both share the same scheme, host, and path.

**D — No cookies.** Create `HttpClient.newHttpClient()` and call `/me`. Compare it with a client having a per-session cookie handler and with `CookiePolicy.ACCEPT_NONE`.

**E — Logout/replay.** Save Alice's token in test memory, log Alice out, and replay the token with a manual request. Explain why the server must reject it even though the token string still exists.

**F — No fake logout.** Try calling only `getCookieStore().removeAll()` without calling server logout. Explain why that does not invalidate a stolen copy of the token.

**G — Domain/path.** Run `CookieScopeRulesDemo`, change `Path=/account` to `Path=/`, and see which URLs receive the cookie.

**H — Same host, different ports.** Compare `:443` with `:8443`. Why can't port serve as a user security boundary?

**I — Browser policy.** Design browser-based integration tests for `SameSite=Strict`, `Lax`, and `None; Secure`, without using Java CookieManager to claim all browser behaviors.

**J — `__Host-` prefix.** State the requirements for a browser to accept `__Host-sid` and why the Domain attribute should be avoided. Note the limitation: two people sharing one browser profile still share a cookie jar.

**K — Multi-tenant.** Build a fake `SessionRecord` with `userId`/`tenantId`; have a user in tenant X try to access a tenant Y resource. A valid session does not mean authorized access.

**L — Session fixation.** Simulate an anonymous session and login; require the server to issue a new ID and reject the old ID after privilege elevation.

**M — Async context.** Run two tasks through the same thread pool. Design an explicit `UserSessionContext` instead of a global `currentUser` or unpropagated `ThreadLocal`.

**N — Cache test.** Key a cache solely by `/me`, simulate Bob receiving Alice's body, then fix it with cache isolation/`no-store`. Distinguish cookie jar leaks from response cache leaks.

**O — Observability.** Write an event log containing only the code `SESSION_REVOKED`, a dummy/hashed user/session correlation ID, and the result; never log raw `sid`.

**P — Production plan.** Draft a checklist covering CSPRNG, trust boundaries, session timeouts, logout, TLS, SameSite, CSRF, user/tenant authorization, cache isolation, and JDK/browser cookie scope compatibility before internet deployment.

## 18. Self-Check Questions

**1. Are a cookie and a login session the same thing?** — No. A cookie can carry an opaque session token; the session is authenticated and managed by server state and a business principal.

**2. Does `CookiePolicy.ACCEPT_ORIGINAL_SERVER` separate Alice and Bob?** — No, it evaluates cookie acceptance policy from the server and has no user awareness.

**3. Are two distinct `HttpClient` instances enough for isolation?** — No, if both share the same `CookieManager`/`CookieStore`.

**4. What scope does `CookieHandler.setDefault` have?** — System-wide for Java HTTP URL protocol handlers, not a logical user session.

**5. How do you attach a dedicated jar to an `HttpClient`?** — `HttpClient.newBuilder().cookieHandler(jar).build()` with a jar belonging to that specific user/session.

**6. Why shouldn't `ThreadLocal` be the default session scope?** — Async tasks/pooled threads can execute on different threads; explicit ownership/context propagation is required.

**7. What does omitting `Domain` mean for a browser cookie?** — Host-only cookie; not automatically spread across all subdomains.

**8. Do `Domain` and `Path` separate users?** — No, they route cookies by URL.

**9. Do ports 443 and 8443 isolate cookies by default?** — No; different ports on the same host do not create a cookie security boundary.

**10. What does `Secure` protect?** — Ensures the cookie is sent over secure transport per user-agent policy; real HTTPS and other defenses are still required.

**11. Does `HttpOnly` eliminate all CSRF risk?** — No, the browser can still send cookies automatically in requests; `HttpOnly` primarily stops JavaScript from reading the cookie.

**12. Can `SameSite` replace authorization?** — No. It is a browser cross-site cookie delivery control, not principal authentication or resource authorization.

**13. What does the `__Host-` prefix require?** — `Secure`, `Path=/`, no `Domain`, and a secure origin on supporting browsers.

**14. Does `CookieStore.removeAll` revoke the token on the server?** — No. The token/session record must be revoked on the server.

**15. Does closing the browser always end a session?** — No. Session restore exists; the server must enforce timeouts/revocation.

**16. Why is a new session ID needed after login/privilege elevation?** — Mitigates session fixation and ensures binding to the new authentication level.

**17. Does Java `HttpCookie` have full browser `SameSite`/`Partitioned` semantics?** — Do not assume so; Java SE 26 documents partial RFC 6265 support and lacks equivalent full property APIs.

**18. How many cases did the demos verify?** — `CookieSessionIsolationDemo`: 18/18; `CookieScopeRulesDemo`: 12/12, compiled with Java 17 and run on JDK 24. Total of 30 checks with verified results, using no real accounts or tokens.

## 19. Official Documentation and Current Guidelines

- [Oracle Java SE 26 — CookieManager](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookieManager.html): CookieHandler/CookiePolicy/CookieStore mechanism; defaults to ACCEPT_ORIGINAL_SERVER and an in-memory store.
- [Oracle Java SE 26 — CookieStore](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookieStore.html): add/get/getCookies/remove/removeAll and expiration.
- [Oracle Java SE 26 — CookieHandler](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookieHandler.html): callbacks and system-wide `setDefault/getDefault`.
- [Oracle Java SE 26 — CookiePolicy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookiePolicy.html): ACCEPT_ALL/ACCEPT_NONE/ACCEPT_ORIGINAL_SERVER.
- [Oracle Java SE 26 — HttpCookie](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/HttpCookie.html): Domain/Path/Secure/HttpOnly/Max-Age, partial RFC 6265 support, and legacy domainMatches.
- [Oracle Java SE 26 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): per-client `cookieHandler` configuration.
- [Oracle Java SE 26 — HttpClient](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): `cookieHandler()` Optional; default client has no handler attached unless set on the builder.
- [Oracle Java SE 17 — CookieManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/CookieManager.html): API compatibility used in the `--release 17` demos.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): entropy, session lifecycle, Session Fixation, Secure/HttpOnly/SameSite, host-only/prefixes, logout, and server timeouts.
- [HTTPWG — draft-ietf-httpbis-rfc6265bis](https://httpwg.org/http-extensions/draft-ietf-httpbis-rfc6265bis.html): updated **draft** on browser cookie storage, scope, SameSite, and `__Host-`; not described as a published RFC.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): standard-track foundation for Domain, Path, and security caveats.

**Conclusion:** **Domain/Path/Secure** scope answers “which URL receives the cookie”, whereas **CookieManager/CookieStore** decides “whose cookies are being held”. In a Java multi-user service, **never share a cookie jar across logical sessions**. On the server, an opaque session token is useful only when verified, bound to the right user/tenant, timed out, and revoked. Combine per-user jar isolation, HTTPS/Secure/HttpOnly/SameSite in browser contexts, CSRF protection, server-side authorization, no-store cache policies, and negative cross-user/cross-tenant tests to prevent session mixing.
