# Java 17+ Hands-On Practice: HTTP Test Server and Session Cookie Management

## 1. Introduction and Objectives

HTTP is **stateless across requests**; a server does not automatically remember that `GET /me` following `POST /login` came from the same client. In real applications, a **session cookie** typically carries an **opaque, unpredictable session ID**. The client stores that ID in a cookie and sends it back via the `Cookie` header; the server uses the ID to look up a **server-side session record**, verifying expiration and validity. Ultimately, the server-side record decides whether the request is accepted.

This exercise belongs to the **Hands-on Practice** topic under **"HTTP test server and session cookie management"**. We build a small **local HTTP server bound to `127.0.0.1` on an ephemeral port** using the JDK's `com.sun.net.httpserver.HttpServer`, alongside separate `java.net.http.HttpClient` instances with isolated `CookieManager`s to test the full session lifecycle.

Outcomes achieved:

1. Create a **loopback-only HTTP server** via `HttpServer.create(new InetSocketAddress(..., 0), backlog)` and stop it with `stop(0)`.
2. Define four endpoints: `GET /health`, `POST /login`, `GET /me`, and `POST /logout`, exercising `200`, `401`, `404`, and `405`.
3. Generate session tokens via `SecureRandom` using 32 bytes (256 bits of random input), Base64URL-encoded without padding to **43 characters**; return the token only in `Set-Cookie`, never in response bodies or logs.
4. Issue cookie `DEMO_SESSION` with `Path=/`, `HttpOnly`, `SameSite=Lax`, and `Max-Age=120`. Explain why this local HTTP demo **omits** `Secure`, whereas production HTTPS **must** set `Secure`.
5. Use `HttpClient.Builder.cookieHandler(CookieManager)`, `CookiePolicy.ACCEPT_ORIGINAL_SERVER`, and `CookieStore` to simulate two independent cookie jars.
6. Verify subsequent requests send the cookie back, while an unauthenticated client still receives `401`.
7. **Rotate the session ID upon re-login** and revoke the old ID server-side; reject any client-invented ID.
8. Have `POST /logout` **revoke the server record** and return a deletion cookie with `Max-Age=0`; deleting the client cookie alone is **insufficient**.
9. Distinguish **client cookie lifetime** from **server-side session validity**; use a controllable clock to test `120s` expiration without sleeping two minutes.
10. Understand how Java's `CookieManager` may transmit cookies as `DEMO_SESSION="..."` with `$Version`/`$Path` metadata; our test parser handles both quoted and unquoted forms while validating IDs strictly.
11. Support both an **automated test** mode and a manual **`serve`** mode for testing with `curl`; `serve` uses real wall time, while automated mode uses an advanceable test clock.
12. Understand security boundaries: this is **not** a production authentication system; it lacks password verification, CSRF protection, TLS, rate limiting, and distributed session storage. Use strictly in a lab environment.

**Verbatim Special Note:** "Note: Take only knowledge still applicable today, do not use outdated or legacy knowledge." `HttpServer` (`jdk.httpserver`), `HttpClient` (`java.net.http`), `CookieManager`, `CookieStore`, `HttpCookie`, `SecureRandom`, Java records, and `ConcurrentHashMap` are all current APIs verified against **Java SE/JDK 26** Javadocs. The program compiles with **`javac --release 17`** and ran cleanly on Windows OpenJDK 24. It avoids `sun.net.httpserver.*`, nonexistent servlet `HttpSession`, and obsolete APIs.

## 2. Exercise Architecture

```text
+-----------------------------+     HTTP on 127.0.0.1:<port>
| Client A                    | -------------------------------+
| HttpClient + CookieManager A|                                |
| CookieStore A               |                                v
+-----------------------------+          +-------------------------+
                                         | HttpServer              |
+-----------------------------+          | /health GET             |
| Client B                    | -------> | /login  POST            |
| HttpClient + CookieManager B|          | /me     GET             |
| CookieStore B               |          | /logout POST            |
+-----------------------------+          +-------------------------+
                                                   |
                                                   v
                                        ConcurrentHashMap<String, Session>
                                        token  -> (user, expiresAt)
                                        SecureRandom + server-time
```

Role separation:

- **Server** decides which IDs are valid, access rights, and expiration, never trusting user claims written into cookies by a client.
- **Client** holds the ID and attaches the `Cookie` header on follow-up requests per cookie policy, path, and host.
- **`CookieManager`** manages cookies for a Java HTTP client; **it does not replace** server-side session storage or authentication.
- Two separate `CookieManager` instances do not share cookie jars. Never call global `CookieHandler.setDefault(...)` in this exercise, as that risks leaking cookie state across clients.
- **Bind only `127.0.0.1`**: never bind `0.0.0.0` or public interfaces. Port `0` asks the OS for an ephemeral free port; after `HttpServer.create`, read the assigned port via `server.getAddress().getPort()`.

### 2.1. Every HTTP Request Has Its Own Exchange

`HttpExchange` represents one request/response pair. The handler reads `getRequestMethod()`, `getRequestURI()`, and `getRequestHeaders()`; writes `Set-Cookie`/`Content-Type` into `getResponseHeaders()`; calls `sendResponseHeaders(status, bodyLength)`; and writes bytes to `getResponseBody()`. Always close the response body stream, e.g., via `try (OutputStream out = ...)`.

**Never** retain an `HttpExchange` across requests; it belongs strictly to one exchange. The session store lives outside individual exchanges.

### 2.2. Why Register Only `HttpContext("/")`?

`HttpServer` matches contexts by longest path prefix. If a single `"/"` context handles requests without checking the full path, unintended paths could be dispatched mistakenly. The example registers `server.createContext("/", this::handle)` and performs **exact comparisons** against `"/health"`, `"/login"`, `"/me"`, and `"/logout"`, returning `404` for everything else. Larger applications should separate handlers, contexts, and middleware cleanly with dedicated router tests.

## 3. Server HTTP Contract

| Endpoint | Method | Session Required? | Success Response | Error / Special Behavior |
| --- | --- | --- | --- | --- |
| `/health` | `GET` | No | `200`, body `ok` | Other methods → `405` |
| `/login` | `POST` | No | `200`, body `logged-in`, `Set-Cookie` header | Always issues demo session; **does not verify credentials** |
| `/me` | `GET` | Yes | `200`, body `user=student` | Missing, forged, revoked, or expired → `401` |
| `/logout` | `POST` | Optional | `200`, body `logged-out`, cookie-clearing header | Deletes server record if present; repeated calls still `200` |
| Any other path | Any | — | — | `404` body `not-found` |

Using the wrong HTTP method on a known endpoint returns `405 Method Not Allowed` with the corresponding `Allow` header. Request paths are matched **exactly**, not by arbitrary prefixes. The server consistently emits `Content-Type: text/plain; charset=utf-8`, `Cache-Control: no-store`, and `X-Content-Type-Options: nosniff` in the fixture.

### 3.1. Session Creation Flow

```http
POST /login HTTP/1.1
Host: 127.0.0.1:<port>

HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Cache-Control: no-store
Set-Cookie: DEMO_SESSION=<random-token>; Path=/; HttpOnly; SameSite=Lax; Max-Age=120

logged-in
```

This **illustrates the protocol**; `<port>` and `<random-token>` are placeholders replaced at runtime, not fixed outputs. Real tokens are random and **must not be printed in reports or logs**.

When `POST /login` arrives:
1. Check for an old session cookie **if present** and revoke it in the server store. This rotates the ID upon entering a new login session rather than reusing a client-supplied token.
2. Generate **32 bytes** with `SecureRandom.nextBytes`; Base64URL-encode without padding to a 43-character token.
3. Store `token -> Session("student", expiresAt = now + 120s)` in `ConcurrentHashMap`.
4. Return `Set-Cookie` in the HTTP response; body is only `logged-in`, omitting the token.
5. Client's `CookieManager`, if permitted by policy, stores the cookie by URI/Path and resends it on subsequent requests.

`POST /login` here **performs no real authentication**; the exercise focuses on cookie/session lifecycles. Production servers must issue sessions **only after** verifying credentials/identity, with rate limiting, credential-stuffing defenses, and step-up auth where needed.

### 3.2. Session-Authenticated Request Flow

```http
GET /me HTTP/1.1
Host: 127.0.0.1:<port>
Cookie: DEMO_SESSION=<random-token>

HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Cache-Control: no-store

user=student
```

The server:
- Extracts the token from the `Cookie` header — never from URL query strings, fragments, or bodies.
- Rejects missing, duplicate-named, malformed, or nonexistent tokens.
- Rejects tokens where `currentTime >= expiresAt` and evicts the expired record when detected.
- Returns the user only when a valid, unexpired server record exists.

Never trust a cookie containing raw `user=admin` or `role=owner` without proper cryptographic verification/signing. This lesson uses **opaque session IDs**; user identity and roles stay inside the server-side `Session`.

### 3.3. Logout Flow

```http
POST /logout HTTP/1.1
Host: 127.0.0.1:<port>
Cookie: DEMO_SESSION=<random-token>

HTTP/1.1 200 OK
Set-Cookie: DEMO_SESSION=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0

logged-out
```

`Max-Age=0` tells the client to **delete the cookie**, while `sessions.remove(token)` **revokes access immediately server-side** (within the concurrency scope of the fixture). Asking a browser to clear its cookie without revoking the server record allows a stolen copy of the ID to keep working. Our tests replay the old token after logout and assert `401`.

## 4. A Cookie Is Not the Session Record

| Component | Stored Where? | Owned By? | Expiration / Invalidation |
| --- | --- | --- | --- |
| `Set-Cookie` header | Server response | Server constructs instruction | Client applies if policy accepts |
| `Cookie` header | Client request | Client sends per store/policy | Depends on client |
| `HttpCookie` | Java client `CookieStore` | `CookieManager` | `Max-Age`/`Expires`/policy via client clock |
| `Session` | Lab server `ConcurrentHashMap` | Server | `expiresAt`, logout, rotation, process shutdown |
| Session ID | In cookie and server map key | Server-generated; client holds and returns | Revoked/removed/expired; never predictable from username |

**Two independent clocks:** In automated tests, server `now` jumps from `2026-01-01T00:00:00Z` to `00:02:01Z` instantaneously; the client's `HttpCookie` still uses **real JVM wall time** and has not expired the cookie yet. Even though the client keeps sending the ID, the server **must return `401`** because the server-side TTL has expired.

**Do not sleep 120 seconds in unit/integration tests:** use an injectable controllable clock for fast, deterministic tests. Conversely, manual `serve` mode uses real `Instant.now()`, so server TTL advances in real time. Never run a manual-test server on a frozen clock, or sessions would never expire server-side.

### 4.1. Browser Session Cookies vs Session IDs

- A **browser session cookie** usually means a cookie **omitting `Max-Age`/`Expires`**; the browser retains it for its session lifetime (which may still survive browser restarts via session restore, so it is not a reliable security boundary).
- A **cookie carrying a session ID** simply means its value references a server session; it **may** carry `Max-Age`.
- The example sets `Max-Age=120` to test client-expiry headers, giving the cookie a **120-second storage lifetime** while still holding an opaque session ID.
- The server must enforce an independent TTL. Never delegate session validity solely to browser cookie deletion.

If you want a browser-session cookie, **omit `Max-Age`/`Expires`** from `Set-Cookie`, while still enforcing server-side expiration and revocation. Deleting the browser cookie never replaces server logout.

### 4.2. Cookie Host and Path

The lesson **omits `Domain`** from `Set-Cookie` to issue a host-only cookie. Cookies are scoped by host and path; **ports do not isolate cookies like origins do**, so running two services on different ports of the same host can cause cookie name collisions. Our test runs one loopback server and gives each simulated client its own `CookieManager`.

`Path=/` ensures the cookie is sent to both `/me` and `/logout`. Path is a routing scope, **not** an authorization boundary: never rely on `Path` to block JavaScript on other paths from accessing cookies. In production, scope `Domain` and `Path` as narrowly as workflows permit, and prefer the `__Host-` prefix over HTTPS when applicable.

### 4.3. `HttpOnly`, `SameSite`, `Secure`

| Attribute | Primary Effect | Key Limitation |
| --- | --- | --- |
| `HttpOnly` | Browser blocks script access via `document.cookie` | Does not stop XSS from sending authenticated requests |
| `SameSite=Lax` | Browser restricts cookie sending on certain cross-site requests | Defense-in-depth only; does not replace CSRF tokens or Origin checks |
| `Secure` | Sent only over HTTPS (with browser exceptions for localhost) | Does not protect if server skips TLS or tokens leak elsewhere |
| `Path=/` | Client sends cookie to matching paths | Not an access-control mechanism |
| No `Domain` | Host-only cookie | Still shared across ports on the same host |
| `Max-Age=120` | Instructs client to expire after 120 seconds | Does not replace server TTL |
| `Max-Age=0` | Instructs client to delete cookie | Does not end server session unless server revokes |

**Important:** Because the lab runs plain HTTP on loopback, it **omits** `Secure` so Java `HttpClient` attaches the cookie to `http://127.0.0.1`. **Never copy a `Secure`-less configuration to production**: deploy end-to-end HTTPS with `Secure; HttpOnly; SameSite=Strict/Lax` per requirements. On HTTPS, consider `__Host-SESSION` with `Secure; Path=/` and no `Domain`. Never name a non-`Secure` HTTP cookie `__Host-` — browsers reject it per prefix rules.

### 4.4. Java `HttpCookie` Is Not a Web Browser

`java.net.HttpCookie` provides **partial** support for RFC 6265 and older cookie specs; `CookieManager` manages `CookieStore`/policy and **does not** enforce modern browser rules like top-level-site `SameSite` semantics. In our fixture:
- The `Set-Cookie` header **contains** `SameSite=Lax` (verified as response text).
- `HttpCookie.isHttpOnly()`, `getPath()`, and `getMaxAge()` are verified in Java's `CookieStore`.
- **Never** treat `CookieManager` test passes as proof of how real web browsers enforce `SameSite` or CSRF defenses. Run real browser integration tests when browser behavior matters.

## 5. Java `CookieManager` and Quoted `Cookie` Headers

### 5.1. Proper Client Setup

```java
CookieManager manager = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
HttpClient client = HttpClient.newBuilder()
        .cookieHandler(manager)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
```

This is a **snippet**; full imports and context appear in Section 8. `CookieManager(null, ...)` uses an in-memory `CookieStore`; `CookiePolicy.ACCEPT_ORIGINAL_SERVER` accepts cookies only matching the origin server policy. Never call global `CookieHandler.setDefault`. To simulate two separate users, instantiate **two separate `CookieManager`s and `HttpClient`s**.

Key types:
- `java.net.CookieHandler`: cookie request/response hook abstraction.
- `java.net.CookieManager`: default implementation pairing policy and store.
- `java.net.CookieStore`: stores, lists, and deletes cookies; `getCookies()` is not "all server sessions."
- `java.net.HttpCookie`: models name/value/domain/path/max-age/`HttpOnly`/`Secure`/version.
- `java.net.http.HttpClient`: modern JDK HTTP client accepting a `CookieHandler` via its builder.
- `CookiePolicy.ACCEPT_NONE`: rejects all received cookies; login may return `200`, yet subsequent requests carry no session.

### 5.2. Real Quirk Encountered During Testing

Initially, the server validated a regex directly on the raw cookie value and returned `401` right after the client received a cookie. The reason: on the tested JVM, Java's `CookieManager` sent cookies in **versioned/quoted** form:

```text
Cookie: $Version="1"
Cookie: DEMO_SESSION="<base64url-value>";$Path="/";$Domain="127.0.0.1"
```

This **illustrates syntax**; Java's HTTP stack may combine or order `Cookie` headers differently without guaranteeing exact byte formatting. `<base64url-value>` is a placeholder, not a real secret. `$Version`, `$Path`, and `$Domain` are versioned-cookie metadata emitted by Java's client; **do not treat them as separate session cookies**.

The lab server:
1. Reads **all** `Cookie` header values.
2. Splits pairs on `;`, looking strictly for `DEMO_SESSION`.
3. Accepts either unquoted values or values wrapped in **one pair of `"..."` quotes**.
4. Strips valid surrounding quotes, then **requires exactly 43 Base64URL characters**.
5. If **duplicate cookies with the same name** appear or the token is invalid, returns unauthenticated without guessing precedence.

This parser is **intentionally scoped to the lab's ID format**, not a general RFC 6265 parser. Production systems should rely on well-tested HTTP framework/cookie parsers hardened against duplicate cookie names, malformed quoting/attributes, and header injection.

### 5.3. Never Trust Request `Cookie` Headers as `Set-Cookie` Attributes

Request `Cookie` headers normally carry only `name=value`. `HttpOnly`, `Secure`, `SameSite`, `Path`, and `Max-Age` are **client instructions in `Set-Cookie`**, not authorization flags echoed by the client. Even if a client sends a valid token from elsewhere, those attributes prove nothing about request origin. Validate session records and origin/CSRF rules server-side.

## 6. Server Session Design: Issue, Store, Rotate, Revoke

### 6.1. Random Session Identifier

```java
byte[] bytes = new byte[32];
new SecureRandom().nextBytes(bytes);
String token = Base64.getUrlEncoder()
        .withoutPadding().encodeToString(bytes);
```

Standalone token snippet. Each token contains **32 random bytes** (given a healthy CSPRNG entropy source), encoding to **43 Base64URL characters** without padding; never embed usernames, roles, passwords, or incrementing counters in tokens. Never use `Random` or `Math.random()` for security-sensitive session IDs.

JDK's `SecureRandom` supplies a CSPRNG suited for this, though production also requires key/storage lifecycle management and availability planning beyond RNG alone.

### 6.2. Server-Side Store

Each `Session` record is an immutable Java record:

```java
private record Session(String user, Instant expiresAt) {}
private final Map<String, Session> sessions = new ConcurrentHashMap<>();
```

Snippet inside `TestServer`. The token is the **map key**; `user` and `expiresAt` remain server-side. `ConcurrentHashMap` supports concurrent HTTP worker threads, yet remains an **in-memory single-process store** lost upon JVM exit, lacking persistence, distributed coordination, quotas, background sweeping, and auth middleware. Use Redis, a database, or your framework's vetted session module in production.

**Concurrency note:** `ConcurrentHashMap` does not make `get -> check expiry -> respond` transactional with respect to concurrent logout. An in-flight request can read a session moments before a concurrent logout removes it. The test suite runs sequentially to verify baseline correctness, **not** linearizable revocation across arbitrary thread races. Production sensitive endpoints need explicit concurrency and re-authorization designs.

### 6.3. Rotation and Session Fixation

On `POST /login`:
- If the client sent an **existing issued token**, the server removes that old record.
- The server **always generates a fresh token** via CSPRNG and stores the new record.
- Never accept a client-invented token to "activate a matching session."
- Old tokens cease working immediately, even if another client replays them.

This practices a key part of **session fixation** defense. Production must rotate sessions **after real authentication or privilege escalation**, not on an unauthenticated demo endpoint.

### 6.4. Logout Means Server Revocation, Not Just Cookie Deletion

On logout, remove the key from `sessions` and send a clearing `Set-Cookie`; in our test, a client replaying the old token receives `401` because the server record is gone. Never let intermediaries cache user-specific data: set `Cache-Control: no-store`. Keep session tokens out of URLs, request logs, and analytics tags.

### 6.5. Expiration: Check Server-Side on Every Protected Request

`Session` carries `expiresAt`. When a protected request arrives:
- Allow only if `currentTime().isBefore(session.expiresAt())`.
- `now == expiresAt` is **expired**; avoid off-by-one `<=` errors.
- Call `sessions.remove(token, session)` so an expired cleanup never deletes a newer session concurrently inserted under the same key.
- In this fixture, expired entries are evicted lazily on access with no background reaper. Unaccessed sessions would stay in memory indefinitely; production needs bounded TTL stores and active eviction.

**Test server clock** uses a mocked `AtomicReference<Instant>`; **serve clock** uses real `Instant.now()`. This cleanly separates **test determinism** from **real-time manual testing**.

## 7. Running the Program and Environment Setup

### 7.1. Requirements

- **JDK 17+** including module `jdk.httpserver` (present in standard OpenJDK/JDK distributions, though possibly omitted from custom `jlink` images).
- PowerShell/cmd/POSIX shell and permission to bind a loopback port.
- No Gradle, Maven, Spring, database, Internet, proxy, TLS certificates, or third-party dependencies needed.
- Run from an **isolated lab directory**. Never bind public interfaces or deploy this sample as a real authentication service.

Java packages used:
- `com.sun.net.httpserver.HttpServer`/`HttpExchange` in **module `jdk.httpserver`** (a *supported documented JDK-specific API*, distinct from unsupported internal `sun.*` packages).
- `java.net.http.HttpClient`/`HttpRequest`/`HttpResponse` in `java.net.http`.
- `java.net.CookieManager`/`CookiePolicy`/`HttpCookie` in `java.base`.
- `java.security.SecureRandom`, `java.time.Instant`, and `java.util.concurrent.*` in standard JDK modules.

### 7.2. Source Filename and Compile Commands

Save Section 8's source into **`SessionHttpDemo.java`**. From a terminal in that directory:

```bash
javac --release 17 --add-modules jdk.httpserver SessionHttpDemo.java
java --add-modules jdk.httpserver SessionHttpDemo
```

Verified **compiling and running cleanly on Windows OpenJDK 24**; `--release 17` targets Java 17 source/API compatibility. The same commands apply directly on JDK 17.

In a named-module project, `module-info.java` needs `requires jdk.httpserver;` and `requires java.net.http;`:

```java
module demo.httpsessions {
    requires jdk.httpserver;
    requires java.net.http;
}
```

This `module-info.java` is a **snippet for modular projects** — do not place it in the single-file demo directory, and it is unnecessary for classpath execution.

### 7.3. Automated Self-Test Mode vs `serve` Mode

With no arguments: the program binds an ephemeral port, runs all assertions, prints results, and **stops the server** automatically.

Passing `serve`:

```bash
java --add-modules jdk.httpserver SessionHttpDemo serve
```

Stdout looks like:

```text
server=http://127.0.0.1:<ephemeral-port>
stop=press-enter
```

The actual port varies per run. Keep the server terminal open and send HTTP requests from a **second terminal**. Press Enter in the server terminal to exit (`System.in.read()`); when stdin is closed, `serve` mode exits immediately, so run it in an interactive terminal.

**`serve` mode uses the real wall clock**, so sessions expire ~120 real seconds after creation, whereas automated tests advance instantly. Because wall-clock `Instant.now()` can jump on system clock changes, production idle timeouts often pair wall clocks with monotonic elapsed time.

## 8. Complete QA-Verified Source `SessionHttpDemo.java`

Self-contained single public class, private Java record, HTTP test server, `HttpClient` wrapper, and full assertions. Names `alice` and `bob` merely represent two **simulated cookie jars**, not real authenticated users.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.HttpCookie;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicReference;

public final class SessionHttpDemo {
    private static final String COOKIE = "DEMO_SESSION";
    private static final long SESSION_SECONDS = 120;
    private static int passed = 0;

    private record Session(String user, Instant expiresAt) {}

    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        passed++;
        System.out.println(name + "=true");
    }

    private static final class TestServer implements AutoCloseable {
        private final AtomicReference<Instant> now =
                new AtomicReference<>(Instant.parse("2026-01-01T00:00:00Z"));
        private final boolean realTime;
        private final Map<String, Session> sessions = new ConcurrentHashMap<>();
        private final SecureRandom random = new SecureRandom();
        private final ExecutorService workers = Executors.newFixedThreadPool(4);
        private final HttpServer server;
        private final URI base;

        TestServer(boolean realTime) throws IOException {
            this.realTime = realTime;
            server = HttpServer.create(new InetSocketAddress(
                    InetAddress.getByName("127.0.0.1"), 0), 16);
            server.createContext("/", this::handle);
            server.setExecutor(workers);
            base = URI.create("http://127.0.0.1:" + server.getAddress().getPort());
            server.start();
        }

        private Instant currentTime() {
            return realTime ? Instant.now() : now.get();
        }

        URI url(String path) {
            return base.resolve(path);
        }

        void advanceSeconds(long seconds) {
            if (realTime) throw new IllegalStateException("real-time mode");
            now.updateAndGet(x -> x.plusSeconds(seconds));
        }

        private String newToken() {
            byte[] bytes = new byte[32];
            random.nextBytes(bytes);
            return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
        }

        private String findSessionCookie(HttpExchange exchange) {
            List<String> headers = exchange.getRequestHeaders().get("Cookie");
            if (headers == null) return null;
            String result = null;
            int found = 0;
            for (String header : headers) {
                for (String piece : header.split(";")) {
                    String entry = piece.trim();
                    int eq = entry.indexOf('=');
                    if (eq < 1) continue;
                    if (!entry.substring(0, eq).trim().equals(COOKIE)) continue;
                    String value = entry.substring(eq + 1).trim();
                    if (value.length() >= 2 && value.startsWith("\"")
                            && value.endsWith("\"")) {
                        value = value.substring(1, value.length() - 1);
                    }
                    result = value;
                    found++;
                }
            }
            if (found != 1 || result == null ||
                    !result.matches("[A-Za-z0-9_-]{43}")) return null;
            return result;
        }

        private void handle(HttpExchange exchange) throws IOException {
            String path = exchange.getRequestURI().getPath();
            String method = exchange.getRequestMethod();
            if (path.equals("/health")) {
                if (!method.equals("GET")) {
                    notAllowed(exchange, "GET");
                    return;
                }
                respond(exchange, 200, "ok");
            } else if (path.equals("/login")) {
                if (!method.equals("POST")) {
                    notAllowed(exchange, "POST");
                    return;
                }
                String previous = findSessionCookie(exchange);
                if (previous != null) sessions.remove(previous);
                String token = newToken();
                sessions.put(token, new Session("student",
                        currentTime().plusSeconds(SESSION_SECONDS)));
                exchange.getResponseHeaders().set("Set-Cookie",
                        COOKIE + "=" + token
                        + "; Path=/; HttpOnly; SameSite=Lax; Max-Age="
                        + SESSION_SECONDS);
                respond(exchange, 200, "logged-in");
            } else if (path.equals("/me")) {
                if (!method.equals("GET")) {
                    notAllowed(exchange, "GET");
                    return;
                }
                String token = findSessionCookie(exchange);
                Session session = token == null ? null : sessions.get(token);
                if (session == null) {
                    respond(exchange, 401, "unauthorized");
                    return;
                }
                if (!currentTime().isBefore(session.expiresAt())) {
                    sessions.remove(token, session);
                    respond(exchange, 401, "unauthorized");
                    return;
                }
                respond(exchange, 200, "user=" + session.user());
            } else if (path.equals("/logout")) {
                if (!method.equals("POST")) {
                    notAllowed(exchange, "POST");
                    return;
                }
                String token = findSessionCookie(exchange);
                if (token != null) sessions.remove(token);
                exchange.getResponseHeaders().set("Set-Cookie",
                        COOKIE + "=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0");
                respond(exchange, 200, "logged-out");
            } else {
                respond(exchange, 404, "not-found");
            }
        }

        private void notAllowed(HttpExchange exchange, String allowed)
                throws IOException {
            exchange.getResponseHeaders().set("Allow", allowed);
            respond(exchange, 405, "method-not-allowed");
        }

        private void respond(HttpExchange exchange, int code, String message)
                throws IOException {
            byte[] body = message.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type",
                    "text/plain; charset=utf-8");
            exchange.getResponseHeaders().set("Cache-Control", "no-store");
            exchange.getResponseHeaders().set("X-Content-Type-Options", "nosniff");
            exchange.sendResponseHeaders(code, body.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(body);
            }
        }

        @Override
        public void close() {
            server.stop(0);
            workers.shutdownNow();
            sessions.clear();
        }
    }

    private static final class TestClient {
        final CookieManager cookies;
        final HttpClient http;
        TestClient(CookiePolicy policy) {
            cookies = new CookieManager(null, policy);
            http = HttpClient.newBuilder()
                    .cookieHandler(cookies)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();
        }
        HttpResponse<String> get(URI url) throws Exception {
            return http.send(HttpRequest.newBuilder(url)
                    .timeout(Duration.ofSeconds(5)).GET().build(),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        }
        HttpResponse<String> post(URI url) throws Exception {
            return http.send(HttpRequest.newBuilder(url)
                    .timeout(Duration.ofSeconds(5))
                    .POST(HttpRequest.BodyPublishers.noBody()).build(),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        }
    }

    private static String token(TestClient client) {
        return client.cookies.getCookieStore().getCookies().stream()
                .filter(c -> c.getName().equals(COOKIE))
                .findFirst().orElseThrow().getValue();
    }

    private static TestClient replayClient(URI uri, String token) {
        TestClient client = new TestClient(CookiePolicy.ACCEPT_ORIGINAL_SERVER);
        HttpCookie cookie = new HttpCookie(COOKIE, token);
        cookie.setPath("/");
        client.cookies.getCookieStore().add(uri, cookie);
        return client;
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && args[0].equals("serve")) {
            try (TestServer server = new TestServer(true)) {
                System.out.println("server=" + server.base);
                System.out.println("stop=press-enter");
                System.in.read();
            }
            return;
        }
        if (args.length != 0)
            throw new IllegalArgumentException("Usage: SessionHttpDemo [serve]");

        try (TestServer server = new TestServer(false)) {
            TestClient alice = new TestClient(CookiePolicy.ACCEPT_ORIGINAL_SERVER);
            TestClient bob = new TestClient(CookiePolicy.ACCEPT_ORIGINAL_SERVER);
            check("loopbackBound",
                    server.server.getAddress().getAddress().isLoopbackAddress());
            check("ephemeralPortAssigned", server.server.getAddress().getPort() > 0);
            check("healthOk", alice.get(server.url("/health")).statusCode() == 200);
            check("healthBody", alice.get(server.url("/health")).body().equals("ok"));
            check("anonymousUnauthorized",
                    alice.get(server.url("/me")).statusCode() == 401);
            check("bobInitiallyUnauthorized",
                    bob.get(server.url("/me")).statusCode() == 401);
            check("loginRequiresPost",
                    alice.get(server.url("/login")).statusCode() == 405);
            check("meRequiresGet",
                    alice.post(server.url("/me")).statusCode() == 405);
            check("unknownRoute404",
                    alice.get(server.url("/unknown")).statusCode() == 404);

            HttpResponse<String> first = alice.post(server.url("/login"));
            check("loginStatus200", first.statusCode() == 200);
            check("loginBody", first.body().equals("logged-in"));
            String setCookie = first.headers().firstValue("set-cookie")
                    .orElseThrow();
            check("responseHasSessionCookie",
                    setCookie.startsWith(COOKIE + "="));
            check("cookiePathRoot", setCookie.contains("; Path=/"));
            check("cookieHttpOnly", setCookie.contains("; HttpOnly"));
            check("cookieSameSiteLax", setCookie.contains("; SameSite=Lax"));
            check("cookieMaxAge", setCookie.contains("; Max-Age=120"));
            check("noSecureOnHttpDemo", !setCookie.contains("; Secure"));
            check("responseNoStore",
                    first.headers().firstValue("Cache-Control")
                            .orElseThrow().equals("no-store"));
            List<HttpCookie> stored = alice.cookies.getCookieStore().getCookies();
            check("cookieManagerStoredExactlyOne", stored.size() == 1);
            check("cookieManagerHttpOnly", stored.get(0).isHttpOnly());
            check("cookieManagerPath", "/".equals(stored.get(0).getPath()));
            check("cookieManagerMaxAge", stored.get(0).getMaxAge() == 120);
            String firstToken = token(alice);
            check("secureRandomTokenLength", firstToken.length() == 43);
            check("tokenBase64Url", firstToken.matches("[A-Za-z0-9_-]{43}"));
            check("serverHasSession", server.sessions.containsKey(firstToken));

            HttpResponse<String> me = alice.get(server.url("/me"));
            check("aliceAuthenticated", me.statusCode() == 200);
            check("aliceResponseBody", me.body().equals("user=student"));
            check("bobStillUnauthenticated",
                    bob.get(server.url("/me")).statusCode() == 401);

            TestClient invented = replayClient(server.url("/"), "Z".repeat(43));
            check("inventedSessionDenied",
                    invented.get(server.url("/me")).statusCode() == 401);
            HttpResponse<String> second = alice.post(server.url("/login"));
            String secondToken = token(alice);
            check("secondLoginStatus", second.statusCode() == 200);
            check("sessionRotated", !secondToken.equals(firstToken));
            check("oldSessionRevoked", !server.sessions.containsKey(firstToken));
            check("newSessionExists", server.sessions.containsKey(secondToken));
            TestClient oldCopy = replayClient(server.url("/"), firstToken);
            check("replayedOldTokenDenied",
                    oldCopy.get(server.url("/me")).statusCode() == 401);
            check("newTokenAccepted",
                    alice.get(server.url("/me")).statusCode() == 200);

            check("bobLoginStatus",
                    bob.post(server.url("/login")).statusCode() == 200);
            String bobToken = token(bob);
            check("clientsHaveDifferentTokens", !bobToken.equals(secondToken));
            check("bobAuthenticated",
                    bob.get(server.url("/me")).statusCode() == 200);

            HttpResponse<String> logout = alice.post(server.url("/logout"));
            check("logoutStatus200", logout.statusCode() == 200);
            check("logoutBody", logout.body().equals("logged-out"));
            String deletingCookie = logout.headers()
                    .firstValue("set-cookie").orElseThrow();
            check("logoutExpiresCookie",
                    deletingCookie.contains("Max-Age=0"));
            check("logoutRevokesServerRecord",
                    !server.sessions.containsKey(secondToken));
            check("aliceUnauthorizedAfterLogout",
                    alice.get(server.url("/me")).statusCode() == 401);
            check("bobUnaffectedByAliceLogout",
                    bob.get(server.url("/me")).statusCode() == 200);
            TestClient leakedCopy = replayClient(server.url("/"), secondToken);
            check("revokedTokenReplayDenied",
                    leakedCopy.get(server.url("/me")).statusCode() == 401);

            TestClient noCookies = new TestClient(CookiePolicy.ACCEPT_NONE);
            check("acceptNoneLoginStatus",
                    noCookies.post(server.url("/login")).statusCode() == 200);
            check("acceptNoneStoresNothing",
                    noCookies.cookies.getCookieStore().getCookies().isEmpty());
            check("acceptNoneCannotAuthenticate",
                    noCookies.get(server.url("/me")).statusCode() == 401);

            TestClient lateReplay = replayClient(server.url("/"), bobToken);
            server.advanceSeconds(SESSION_SECONDS + 1);
            check("clockAdvancedDeterministically",
                    server.now.get().equals(
                            Instant.parse("2026-01-01T00:02:01Z")));
            check("expiredTokenRejectedByServer",
                    lateReplay.get(server.url("/me")).statusCode() == 401);
            check("expiredServerRecordRemoved",
                    !server.sessions.containsKey(bobToken));
            check("expiredClientCannotAuthenticate",
                    bob.get(server.url("/me")).statusCode() == 401);
            check("clientClockNotAdvanced",
                    !bob.cookies.getCookieStore().getCookies().isEmpty());
            check("logoutIdempotent",
                    alice.post(server.url("/logout")).statusCode() == 200);

            System.out.println("scenario=isolation,rotation,logout,expiry");
            System.out.println("checksPassed=" + passed);
        }
    }
}
```

### 8.1. Key Parts to Inspect in the Code

- **`TestServer`** binds `HttpServer` on `127.0.0.1` port `0`, uses `Executors.newFixedThreadPool(4)`, and cleans up with `server.stop(0)` + `workers.shutdownNow()` on close.
- **`findSessionCookie`** parses real headers, strips surrounding quotes if both ends are double-quoted, rejects duplicates/malformed tokens, and ignores `$Path` metadata.
- **`handle`** dispatches exact methods/paths and returns HTTP statuses without any business framework.
- **`Session`** is an immutable `(user, expiresAt)` record; `ConcurrentHashMap` serves as the in-process store.
- **`SecureRandom`** generates a fresh token per login; `sessions.remove(previous)` handles rotation.
- **`currentTime()`** uses a mocked clock in automated tests and real `Instant.now()` in `serve` mode — an intentional separation.
- **`TestClient`** pairs a dedicated `CookieManager` with an `HttpClient`, avoiding global defaults.
- **`replayClient`** is used **only in tests** to simulate a client holding a given ID (forged, rotated-out, or expired). This is not a guide for harvesting other users' session IDs.
- **`check`** throws `AssertionError` on failure and increments the counter on success. Thus `name=true` prints only when the check genuinely passes.
- **`main`** with zero arguments runs 54 assertions; with `serve`, starts an interactive HTTP server until Enter is pressed.

### 8.2. Responsibility Map

| Class/Method | Responsibility | Mistake to Avoid |
| --- | --- | --- |
| `TestServer.newToken()` | Generate random opaque ID | Using username/time as token |
| `TestServer.findSessionCookie()` | Parse exact cookie name and validate shape | Assuming `Cookie` headers are always unquoted |
| `TestServer.handle()` | Routing and HTTP responses | Using `GET` for state-changing logout |
| `TestServer.currentTime()` | Separate test server TTL from real time | Using a frozen clock in manual serve mode |
| `TestServer.close()` | Close socket, executor, and store | Leaking server processes |
| `TestClient` | Maintain per-client cookies | Sharing one `CookieManager` across "users" |
| `CookieStore.getCookies()` | Inspect client cookies | Confusing with server-stored session data |
| `replayClient` | Test unissued or revoked IDs | Accepting arbitrary IDs as new sessions |
| `check(...)` | Fail immediately and log PASS evidence | Relying on "success" logs without assertions |

## 9. Actual Results: 54/54 Assertions

With no arguments, **exact stdout** on Windows OpenJDK 24 after `javac --release 17` (omitting random tokens and ports):

```text
loopbackBound=true
ephemeralPortAssigned=true
healthOk=true
healthBody=true
anonymousUnauthorized=true
bobInitiallyUnauthorized=true
loginRequiresPost=true
meRequiresGet=true
unknownRoute404=true
loginStatus200=true
loginBody=true
responseHasSessionCookie=true
cookiePathRoot=true
cookieHttpOnly=true
cookieSameSiteLax=true
cookieMaxAge=true
noSecureOnHttpDemo=true
responseNoStore=true
cookieManagerStoredExactlyOne=true
cookieManagerHttpOnly=true
cookieManagerPath=true
cookieManagerMaxAge=true
secureRandomTokenLength=true
tokenBase64Url=true
serverHasSession=true
aliceAuthenticated=true
aliceResponseBody=true
bobStillUnauthenticated=true
inventedSessionDenied=true
secondLoginStatus=true
sessionRotated=true
oldSessionRevoked=true
newSessionExists=true
replayedOldTokenDenied=true
newTokenAccepted=true
bobLoginStatus=true
clientsHaveDifferentTokens=true
bobAuthenticated=true
logoutStatus200=true
logoutBody=true
logoutExpiresCookie=true
logoutRevokesServerRecord=true
aliceUnauthorizedAfterLogout=true
bobUnaffectedByAliceLogout=true
revokedTokenReplayDenied=true
acceptNoneLoginStatus=true
acceptNoneStoresNothing=true
acceptNoneCannotAuthenticate=true
clockAdvancedDeterministically=true
expiredTokenRejectedByServer=true
expiredServerRecordRemoved=true
expiredClientCannotAuthenticate=true
clientClockNotAdvanced=true
logoutIdempotent=true
scenario=isolation,rotation,logout,expiry
checksPassed=54
```

**54/54 PASS assertions**, exit code `0`, server and executor cleanly shut down. Additionally, `java --add-modules jdk.httpserver SessionHttpDemo serve` was smoke-tested: printed the real loopback URI/port and `stop=press-enter`, exiting cleanly upon EOF. QA created temporary `.java/.class` files in a separate TEMP directory and cleaned them up without modifying the project.

### 9.1. Test Groups

| Group | Representative Checks | Meaning |
| --- | --- | --- |
| Server | `loopbackBound`, `ephemeralPortAssigned` | Loopback only, OS assigns port |
| Routes | `healthOk`, `unknownRoute404`, `loginRequiresPost` | HTTP method/path/status enforcement |
| Unauthorized | `anonymousUnauthorized`, `bobInitiallyUnauthorized` | No session by default |
| `Set-Cookie` | `cookiePathRoot`, `cookieHttpOnly`, `cookieSameSiteLax`, `cookieMaxAge` | Server emits expected lab attributes |
| Token | `secureRandomTokenLength`, `tokenBase64Url` | 32 random bytes → 43-char Base64URL |
| Client | `cookieManagerStoredExactlyOne`, `cookieManagerHttpOnly` | `HttpClient` `CookieManager` stores cookie |
| Isolation | `bobStillUnauthenticated`, `clientsHaveDifferentTokens` | Separate cookie stores |
| Strict session | `inventedSessionDenied` | Server rejects client-invented tokens |
| Rotation | `sessionRotated`, `oldSessionRevoked`, `replayedOldTokenDenied` | Re-login never reuses old IDs |
| Logout | `logoutRevokesServerRecord`, `revokedTokenReplayDenied` | Server-side deletion, not client-only |
| Policy | `acceptNoneStoresNothing`, `acceptNoneCannotAuthenticate` | Client refusing cookies holds no session |
| Time | `expiredTokenRejectedByServer`, `clientClockNotAdvanced` | Server TTL independent of cookie TTL |
| Cleanup | `logoutIdempotent` | Repeated logout needs no active session |

### 9.2. Why Does Fixed Stdout Omit Real Session IDs?

Session tokens and ports are generated fresh on every run. Printing real tokens to stdout, screenshots, or CI logs would expose live bearer credentials while a session is valid, even in a lab. Instead, checks assert **length, character set, store presence, and HTTP status** without printing tokens. Automated tests also assert `port > 0`, while only manual `serve` prints the local endpoint so learners can connect.

### 9.3. Multiple Clients Same User, Distinct Sessions

Both clients receive `user=student` because login has no credentials, yet **their session IDs differ** and logging out Alice does not revoke Bob's session. This demonstrates **cookie/session isolation**, not user authorization. Production systems must define single-device vs all-device logout, per-user session policies, and revocation scopes explicitly.

## 10. Manual Testing with `curl`

### 10.1. Start the Server

Terminal 1:

```bash
java --add-modules jdk.httpserver SessionHttpDemo serve
```

The program prints `server=http://127.0.0.1:<port>` with the real port. Suppose **for illustration only** it prints **`49152`**. In the commands below, **replace `49152` with the port printed in Terminal 1**, rather than assuming the same port every run.

### 10.2. Check Unauthenticated Access

Terminal 2:

```bash
curl -i http://127.0.0.1:49152/health
curl -i http://127.0.0.1:49152/me
```

Expect `/health` to return `200` body `ok`, and `/me` to return `401` body `unauthorized`. `curl -i` prints raw response headers from the live server; exact header order may vary.

### 10.3. Log In and Save a Cookie Jar

```bash
curl -i -c session.cookies -X POST http://127.0.0.1:49152/login
curl -i -b session.cookies http://127.0.0.1:49152/me
```

- `-c session.cookies` tells `curl` to **write the cookie jar to a local file** after the response.
- `-b session.cookies` tells `curl` to **send cookies** from that file when requesting `/me`.
- Within 120 seconds, `/me` returns `200` body `user=student`.
- `session.cookies` holds a **sensitive session token** while active, even in a lab. Run in a private test directory, never commit the file, never share logs or cookie jars, and delete it when done. On Windows PowerShell, use `curl.exe` if `curl` is aliased to `Invoke-WebRequest`.

### 10.4. Log Out and Verify Revocation

```bash
curl -i -b session.cookies -c session.cookies -X POST http://127.0.0.1:49152/logout
curl -i -b session.cookies http://127.0.0.1:49152/me
```

Expect logout to return `200` and `Set-Cookie` with `Max-Age=0`; the subsequent `/me` returns `401`. Passing `-c session.cookies` on logout updates the jar from the response; even if you omit `-c` so the file keeps the old token, **the server still rejects it** because the server record was revoked.

Press Enter in Terminal 1 to stop the server. Delete `session.cookies` per your test hygiene; never retain tokens long-term or push them to Git.

### 10.5. Testing Rotation with `curl`

With the same `session.cookies`, send a second `POST /login` updating the jar. Both responses issue fresh tokens and the prior token is revoked. To verify the old token fails, copy the cookie jar **only in your local test directory** before the second login and send `GET /me` with the old copy; the server returns `401` while the updated jar returns `200`. Never paste raw tokens into bug reports.

### 10.6. Testing Two Separate Browsers/Clients

Create two separate files `alice.cookies` and `bob.cookies` if testing isolation with `curl`. Log in each file, verify `/me` for each, then log out only one file. **Never share `session.cookies`** when simulating two independent clients. With Java `HttpClient`, the equivalent is two separate `CookieManager` instances.

## 11. Detailed Security Scenarios Analysis

### 11.1. Attacker-Chosen Session ID

The server accepts only IDs **it generated and stored**. If a client invents `DEMO_SESSION=ZZZ...` with 43 valid characters but no server record, `/me` returns `401`. **Matching a regex does not make a token valid**; it only filters shape prior to lookup.

### 11.2. Session Fixation and Rotation

If a server accepts an arbitrary browser-supplied ID and "attaches privileges" to it on login, an attacker can fix the ID in advance before the victim logs in. The lab replaces any prior ID with a new token and revokes the old record upon login. Production must also rotate upon privilege changes, re-authentication, and logout-all events.

### 11.3. Token Replay After Logout

Even if a client keeps a copy of an old cookie, `sessions.remove(token)` ensures the server rejects that ID. In tests, `replayClient(..., secondToken)` receives `401` after logout. **Never stop logout logic at sending `Max-Age=0` alone.**

### 11.4. Rejecting Cookies with `CookiePolicy.ACCEPT_NONE`

`POST /login` still returns `200` and `Set-Cookie`, yet a Java `CookieManager` with `ACCEPT_NONE` stores nothing. The next request lacks an ID and `/me` returns `401`. This separates "server issued cookie" from "client accepted cookie."

### 11.5. Server Expiration While Client Still Holds Cookie

The lab records `expiresAt` server-side and checks it on `GET /me`. After advancing the test clock `121` seconds, the record is expired and deleted on access. Bob's `CookieStore` runs on real time so it still retains the ID; **the server still returns `401`**. This matters under clock skew, dropped clearing cookies, browser session restore, or clients intentionally retaining IDs.

### 11.6. Duplicate Cookies with the Same Name

Cookies can collide across Domain/Path scopes; a server should never arbitrarily pick "first" or "last." Our lab parser counts `DEMO_SESSION` occurrences and returns `null` if more than one appears, rejecting ambiguity. That is a minimal lab rule; production parsers and cookie policies must follow full cookie standards.

### 11.7. Never Send Session IDs in URLs

Never design endpoints like `/me?sessionId=...` or `/login?token=...`. URLs leak into server logs, browser history, `Referer` headers, and analytics, and get shared accidentally. Use properly flagged cookies with server-side validation. APIs not using browser cookies should adopt secure token schemes designed for that context.

## 12. Security Limitations — Why Never Deploy This Server to the Internet

**This is a laboratory HTTP server for learning and testing. Never deploy it as a production authentication backend.** Specifically:

1. **No user authentication:** `POST /login` issues `student` to any caller. There are no passwords, identity providers, MFA, or authorization checks.
2. **No TLS:** cookies omit `Secure` to work over local HTTP loopback. Production **must use end-to-end HTTPS** with `Secure`, plus HSTS and `__Host-` prefixes where appropriate.
3. **No complete CSRF protection:** `SameSite=Lax` provides defense-in-depth only. State-changing routes like login/logout require anti-CSRF tokens or Origin/Fetch Metadata checks.
4. **No XSS protection:** `HttpOnly` blocks JS from reading the ID, yet XSS can still issue authenticated requests as the victim; real web UIs need output encoding, CSP, and input validation.
5. **In-memory map lacks active expiry sweeping:** lazy removal triggers only on lookup. Production needs TTL eviction, capacity quotas, and abuse protection.
6. **No distributed session store:** restarts wipe sessions and multiple instances share no state. Production needs Redis, a DB, or framework session clustering with consistent revocation.
7. **No idle timeout / full renewal policies:** only a fixed `120s` absolute TTL; no sliding idle expiration, refresh, or forced re-authentication.
8. **No quotas or rate limiting:** callers could hit `/login` repeatedly until memory runs out; binding loopback reduces exposure without replacing resource limits.
9. **No cross-request atomic revocation:** thread-safe `ConcurrentHashMap` does not make logout abort handlers already mid-flight. Sensitive operations need authorization rechecks and state coordination.
10. **Minimal hand-rolled cookie parser:** covers only a small subset, not full RFC 6265 encoding, escaping, or multi-header edge cases. Production should use a maintained framework/library.
11. **No reverse-proxy / Host / Origin trust config:** never bind `0.0.0.0`, expose this handler publicly, or trust `X-Forwarded-Proto` from untrusted clients.
12. **No security event auditing/observability:** production requires redacted security logs, metrics, alerts, anomaly detection, and incident response.
13. **Raw session keys held in process memory:** production should consider storing only verifier hashes in data stores, encrypting backups, and restricting dump access.
14. **No secret hygiene around CLI/logs:** the demo avoids printing tokens, yet `curl -i` and cookie files expose IDs; clean them up and never attach them to tickets or CI.
15. **No real cross-site browser testing:** Java `HttpClient` does not faithfully emulate browser cookie engines; run browser automation tests for `SameSite`, `Secure`, CORS, and CSRF.
16. **No full body-size limits, concurrency bounds, or backpressure:** this minimal handler expects empty bodies; production must enforce request size limits, content types, socket timeouts, bounded queues, and graceful shutdown.

For production sessions, prefer maintained, audited frameworks/services such as Spring Security, Servlet container session management, or your stack's session middleware. `HttpServer` in `jdk.httpserver` is a documented API suited primarily for lightweight local testing, demos, and controlled tooling, not public-facing auth servers.

## 13. Common Errors and Fixes

| Symptom | Likely Cause | Check / Fix |
| --- | --- | --- |
| `module not found: jdk.httpserver` | Custom JDK image lacks module | Check `java --list-modules`; use JDK containing `jdk.httpserver` |
| `Could not find or load main class` | Wrong filename, directory, or classpath | Save `SessionHttpDemo.java`; compile from right folder |
| `BindException` | Hardcoded port already in use | Pass port `0` for OS assignment; never guess ports |
| Server unreachable | `serve` exited because stdin closed | Run in an interactive terminal keeping stdin open |
| HTTP `404` | Wrong URL path | Use exact `/health`, `/login`, `/me`, `/logout` |
| HTTP `405` | Wrong HTTP method | `POST` for login/logout; `GET` for health/me |
| Login `200` yet `/me` `401` | Cookie not saved/sent | Inspect `CookieManager` and `CookiePolicy` |
| Java client saved cookie yet server returns `401` | Quoted `Cookie` value or `$Version` metadata | Lab parser strips quotes safely and validates ID |
| `CookieManager.getCookieStore()` empty | `ACCEPT_NONE` or rejected cookie | Use `ACCEPT_ORIGINAL_SERVER`; inspect domain/path/expiry |
| Cookie present yet `401` | Forged, expired, revoked, or missing ID | Inspect server session lifecycle, not just header |
| Cookie jar still has ID after logout | Client didn't overwrite jar on clearing `Set-Cookie` | Pass `curl -c`; server still revokes properly |
| Bob logged out when Alice logged out | Shared `CookieManager` or buggy store | Give each client its own `CookieManager` |
| Token ends with `=` | Base64 encoder padding enabled | Use `withoutPadding()` for exact 43 chars |
| Token length not 43 | Not 32 bytes or wrong encoder | Verify `new byte[32]` + Base64URL |
| Immediate expiry after test clock advance | Expected | Test server clock jumped 121 seconds |
| Cookie remains in client store after server expiry | Expected: client clock is independent | Server must reject expired tokens even if client sends them |
| `HttpOnly` cookie visible in Java `CookieStore` | Expected | `HttpOnly` restricts browser JS, not privileged Java client code |
| `SameSite=Lax` untested by `HttpCookie` | Partial Java cookie support | Use real browser security tests |
| `Secure` stops local HTTP lab from sending cookies | `Secure` requires HTTPS | Keep local HTTP lab separate; use HTTPS + `Secure` in prod |
| Cookie sent to another port on same host | Cookies do not isolate by port | Isolate host/name/context in tests |
| CORS error from web frontend | Cross-origin browser policy | Never enable `Access-Control-Allow-Origin:*` with credentials; design CORS/CSRF explicitly |
| Boundary timer test fails | Wrong time comparison | Expire whenever `!now.isBefore(expiresAt)` |
| Flaky timing test using sleep | Relied on `Thread.sleep(120000)` | Inject controllable `AtomicReference` clock |
| HTTP handler leaks threads | Server/executor unclosed | Use `try(TestServer ...)` and `close()` |
| Response hangs | Response body unclosed or wrong length | Call `sendResponseHeaders` + try-with-resources |
| Server loses sessions on restart | In-memory store only | Expected for lab; prod requires persistent/clustered store |
| Unbounded sessions in map | No sweeper/quota | Add eviction, caps, and rate limiting in prod |
| Duplicate `Cookie` header | Multiple scopes with same name | Reject ambiguity; use standards-compliant framework parser |
| Lab server exposed publicly | Bound wrong interface | Keep `127.0.0.1`; never port-forward publicly |
| `curl` behaves oddly in PowerShell | PowerShell alias | Run `curl.exe` |
| Token appears in logs | `curl -i`/proxy/debug output | Redact; never commit cookie jars or logs |

## 14. Extension Exercises

**Exercise 1 — Inspect request headers:** Read `User-Agent` from `exchange.getRequestHeaders()` and log it **without any session ID**. Separate diagnostics from credentials.

**Exercise 2 — Test the exact expiration boundary:** Advance exactly 119 seconds and verify `GET /me` returns `200`; advance 1 more second and verify `401`. Assert the exact `now == expiresAt` boundary.

**Exercise 3 — Verify logout idempotency:** Call `POST /logout` twice with the same `CookieManager`. Explain why both return `200` even though the session record disappeared on the first call.

**Exercise 4 — Two client jars:** Using separate `CookieManager`s, log in both, log out A, and confirm B stays authorized. Then create client C with `ACCEPT_NONE` and observe it fail `/me`.

**Exercise 5 — Cookie policy:** Switch `CookiePolicy.ACCEPT_ORIGINAL_SERVER` to `ACCEPT_NONE` and call `POST /login`. Explain why login returns `200` while no session persists.

**Exercise 6 — Cookie rotation:** Log Alice in twice, record both IDs only inside test code, and assert the first ID is revoked. Never log raw tokens.

**Exercise 7 — Forged token:** Send a 43-character token never issued by the server and assert `401`. Explain why regex matching is necessary yet insufficient.

**Exercise 8 — Malformed/duplicate cookies:** Send two `DEMO_SESSION` cookies in one test request; verify the server rejects ambiguity. For complex parsing, adopt a maintained library instead of ad hoc branches.

**Exercise 9 — Browser behavior:** Set up a separate HTTPS test environment and verify `Secure`/`__Host-` and `SameSite` using real browser automation rather than Java `CookieManager`.

**Exercise 10 — Server-side idle timeout:** Track `lastSeenAt` alongside absolute `expiresAt`, guard races, and prevent endless session extension solely from periodic polling.

**Exercise 11 — Session quotas:** Cap active sessions per user or test instance, adding a bounded sweeper that shuts down cleanly on server close.

**Exercise 12 — CSRF defense:** Add CSRF tokens or Origin/Fetch Metadata validation to `POST` endpoints in a browser simulation rather than relying on `SameSite` alone.

**Exercise 13 — HTTPS:** Switch to `HttpsServer` or terminate TLS via a trusted reverse proxy and enable `Secure`. Test proper `SSLContext`/hostname verification without disabling TLS checks.

**Exercise 14 — Async `HttpClient`:** Convert requests to `HttpClient.sendAsync`, compose `CompletableFuture`s, and verify cookies propagate in sequence without sharing `CookieManager` across users.

**Exercise 15 — Graceful shutdown:** Drain in-flight tasks cleanly on a managed executor and close clients before stopping the server.

**Exercise 16 — Separate app code from test harness:** Extract `LocalSessionServer` accepting an injectable `Clock` and write JUnit 5 tests in a real project, keeping ephemeral ports and loopback isolation.

## 15. Self-Check Questions

**1. Does HTTP remember a user automatically across two requests?** No; state must be carried and verified server-side.

**2. What should the `DEMO_SESSION` cookie hold?** An opaque, unpredictable ID — not username, password, or role.

**3. In the lab, who stores `Session("student", expiresAt)`?** The server, in `ConcurrentHashMap`.

**4. What does port `0` mean?** Ask the OS to assign an available ephemeral TCP port.

**5. Which address does the server bind?** `127.0.0.1`, never a public interface.

**6. Which API creates the HTTP server?** `com.sun.net.httpserver.HttpServer` in `jdk.httpserver`.

**7. Which API attaches a cookie handler to the HTTP client?** `HttpClient.Builder.cookieHandler(...)`.

**8. Is `CookieManager` a server session store?** No, it lives on the client.

**9. Should independent simulated clients share one `CookieManager`?** No.

**10. Which header sets a cookie in a login response?** `Set-Cookie`.

**11. Which header sends cookies back on requests?** `Cookie`.

**12. In the lab, which HTTP method logs in?** `POST`.

**13. What does `/me` return without a valid session?** `401 unauthorized`.

**14. What does a nonexistent endpoint return?** `404 not-found`.

**15. What does a wrong HTTP method on a valid route return?** `405 method-not-allowed`.

**16. How are session tokens generated?** `SecureRandom.nextBytes` with 32 bytes.

**17. Why is the token 43 characters long?** 32 bytes Base64URL-encoded without padding.

**18. Can a client-invented cookie matching the regex be accepted?** No; a valid server-side record must also exist.

**19. Why rotate tokens on re-login?** Mitigates session fixation by retiring the old ID.

**20. Is clearing the browser cookie enough for logout?** No; the server session record must be revoked too.

**21. Do server TTL and cookie `Max-Age` stay synchronized automatically?** No; each side tracks time independently.

**22. Can a client holding an unexpired cookie access `/me` after server expiry?** No; the server must return `401`.

**23. Does `HttpOnly` prevent all XSS attacks?** No; it only stops browser scripts from reading the cookie value directly.

**24. Does `SameSite=Lax` replace CSRF defenses?** No.

**25. Does a production session cookie need `Secure`?** Yes, over HTTPS.

**26. Why does the lab omit `Secure`?** Because it runs locally over `http://127.0.0.1` to focus on cookie transport; never copy this to production.

**27. Are cookies isolated by port?** Never rely on port as a cookie isolation boundary between services on the same host.

**28. Does `HttpCookie` emulate full browser `SameSite` rules?** No; it supports RFC 6265 partially.

**29. Why might the server parser see a quoted cookie value?** Java `CookieManager` / legacy versioned cookie formatting.

**30. Does passing 54/54 checks prove production readiness?** No; it verifies only the session/cookie scenarios in this fixture.

## 16. Current Documentation and Standards

- [Oracle Java SE 26 — HttpServer](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): bind, context matching, executor, start/stop, port.
- [Oracle Java SE 26 — HttpExchange](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): request/response headers and response body.
- [Oracle Java SE 26 — Headers](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/Headers.html): HTTP header `getFirst`/`set`/`add`.
- [Oracle Java SE 26 — module jdk.httpserver](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/module-summary.html): lightweight HTTP server API.
- [Oracle Java SE 26 — HttpClient](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): JDK HTTP client, sync/async calls.
- [Oracle Java SE 26 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `cookieHandler`, `connectTimeout`.
- [Oracle Java SE 26 — HttpRequest](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.html): building GET/POST requests, timeouts.
- [Oracle Java SE 26 — HttpResponse](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.html): `statusCode`, `headers`, `body`.
- [Oracle Java SE 26 — CookieManager](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookieManager.html): `CookieHandler` implementation, `CookiePolicy`.
- [Oracle Java SE 26 — CookiePolicy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookiePolicy.html): `ACCEPT_ORIGINAL_SERVER` / `ACCEPT_NONE`.
- [Oracle Java SE 26 — CookieStore](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookieStore.html): client-side cookie storage and lookup.
- [Oracle Java SE 26 — HttpCookie](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/HttpCookie.html): `HttpOnly`, `Secure`, `Path`, `Max-Age`, partial RFC 6265.
- [Oracle Java SE 26 — SecureRandom](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/SecureRandom.html): cryptographic random bytes.
- [Oracle Java SE 26 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): concurrent store.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, `Max-Age`, and host-only cookies.
- [MDN — Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cookie): request `Cookie` headers and duplicate cookie names.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet): entropy, secure cookie flags, session fixation, revocation, absolute timeout.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF defenses beyond `SameSite`.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): HTTPS/TLS settings for production.

## 17. Conclusion

**A cookie is not an authenticated session by itself.** It simply carries an ID and client-side attributes. The server must issue unpredictable IDs, retain server-side records, validate every request, rotate IDs on login/privilege changes, revoke on logout, enforce TTLs, and reject client-invented IDs. `HttpClient` paired with `CookieManager` tests Java client cookie jars well, without replacing real browser security testing.

This lesson delivers a complete **Java 17+-compatible `SessionHttpDemo.java`** running an HTTP server bound strictly to `127.0.0.1` on port `0`, four routes, and two clients with separate `CookieManager`s. **54/54 checks passed** on OpenJDK 24, covering login, `Set-Cookie` formatting/attributes, isolation, rotation, forged IDs, post-logout replay, `ACCEPT_NONE`, and server expiration even while clients keep cookies. `serve` mode supports manual `curl` testing on a real clock, while automated mode uses an injectable test clock for speed. **This is strictly a practice environment** — always add HTTPS, `Secure` cookies, CSRF protection, and real authentication/authorization before building a production service.
