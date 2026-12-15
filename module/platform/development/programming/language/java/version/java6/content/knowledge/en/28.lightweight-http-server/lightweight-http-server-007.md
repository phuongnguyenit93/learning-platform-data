# Authenticator and On-Demand Identity Management with Lightweight HTTP Server in Java 17+

## 1. Problem: Which Endpoint Needs Authentication, and Who Can Do What?

A small Java application can use `com.sun.net.httpserver.HttpServer` to serve health-check endpoints, run internal tools, receive callbacks, or expose an API for a group of services. Not every endpoint has the same access policy:

- `/public` may be public: requires no login.
- `/me` needs to know the authenticated user: requires valid credentials or a token.
- `/admin` is restricted to users with an administrator role.
- `/token` may require a Bearer token instead of HTTP Basic.
- An account may be disabled, have a role revoked, or have its token revoked **after the server has already started**.

Java SE provides the **`Authenticator`** and **`BasicAuthenticator`** APIs in the **`jdk.httpserver` module**, package **`com.sun.net.httpserver`**. This is a public API still supported in JDK 17+ and Java SE 25, even though the package name starts with `com.sun`. It is **not** `java.net.Authenticator` used for **client-side** HTTP connections. The two `Authenticator` classes have different responsibilities and are not interchangeable.

The **main topic** of this lesson is **"Authenticator and On-Demand Identity Management"**: attaching an authenticator per `HttpContext`, producing a trusted `HttpPrincipal` after authentication, keeping user/role data in a separate store, and enforcing policies per request.

Three concepts to keep separate:

1. **Authentication:** do the credentials/token belong to a known and active identity?
2. **Identity:** which stable principal represents the account? Has the account been disabled, had keys rotated, or changed tenants?
3. **Authorization:** is that principal allowed to perform this specific action on this resource?

A server returning `200` just because username/password matched is **not enough** if the endpoint requires the `admin` role. Conversely, reading a client-sent `X-User: admin` header and trusting it as an authenticated identity is a severe flaw: ordinary HTTP request headers are controlled by the client.

## 2. API Placement in Modern Java

| API | Module | Role |
| --- | --- | --- |
| `HttpServer` | `jdk.httpserver` | Create, bind address/port, listen for HTTP |
| `HttpsServer` / `HttpsConfigurator` | `jdk.httpserver` | Serve HTTPS when properly configured with TLS/`SSLContext` |
| `HttpContext` | `jdk.httpserver` | Map paths to handlers, filters, and authenticators |
| `HttpHandler` | `jdk.httpserver` | Process requests routed by context |
| `HttpExchange` | `jdk.httpserver` | Request/response headers, body, method, URI, `getPrincipal()` |
| `Authenticator` | `jdk.httpserver` | Base class to verify credentials on incoming requests |
| `BasicAuthenticator` | `jdk.httpserver` | HTTP Basic; override `checkCredentials` |
| `Authenticator.Success` | `jdk.httpserver` | Authentication succeeded with an `HttpPrincipal` |
| `Authenticator.Retry` | `jdk.httpserver` | Client needs to resend credentials/challenge in a new request |
| `Authenticator.Failure` | `jdk.httpserver` | Authentication attempt failed |
| `HttpPrincipal` | `jdk.httpserver` | Identity holding username and realm granted by the Authenticator |
| `HttpClient` | `java.net.http` | Standard Java HTTP client for testing the server |
| `SecretKeyFactory` | `java.base` | Example PBKDF2 password verifier generation to avoid storing plaintext |

`jdk.httpserver` is a **JDK-specific module**, suited for compact embedded servers, local automation, and development environments. Java SE 25 documentation describes the default implementation as a **simple** HTTP server, not aimed at a full-featured/high-performance Internet-facing platform. Never treat a 200-line auth example as a default replacement for an identity provider, API gateway, and full application security in large systems.

If using a JPMS module descriptor for your own application:

~~~java
module example.smallhttp {
    requires jdk.httpserver;
    requires java.net.http;
}
~~~

This `module-info.java` snippet merely illustrates dependencies of a **named module** having both a server and an HTTP client. The complete program below runs on the **classpath** without `module-info`; `--add-modules jdk.httpserver` is specified explicitly to make the server module dependency clear.

### Do Not Confuse Three Auth Mechanisms

| Mechanism | Data Received from Client | Who Verifies? | When to Choose |
| --- | --- | --- | --- |
| HTTP Basic | `Authorization: Basic ...` (Base64 username:password) | `BasicAuthenticator.checkCredentials` | Internal/test or an environment with TLS + password management policy |
| Opaque Bearer token | `Authorization: Bearer ...` | Custom `Authenticator` + trusted token store/introspection | Small APIs, random tokens, with expiry/revocation |
| OAuth 2.0 / OIDC access token | Bearer token from IdP, often JWT or opaque | Verified issuer/audience/signature/scopes/expiry via gateway/SDK/IdP | Multi-service systems, user federation/SSO, production |

**Do not treat Base64 as encryption.** HTTP Basic resends the password on every request and must run over **HTTPS/TLS** when accessed outside a controlled loopback test environment. A Bearer token is also a secret: anyone holding the token can generally use it until expiry or revocation; HTTPS, secure storage, and scoped permissions remain mandatory.

## 3. `HttpContext.setAuthenticator`: Enabling Auth Per Route

An `HttpServer` can have multiple contexts:

~~~java
HttpServer server = HttpServer.create(
        new InetSocketAddress("127.0.0.1", 0), 0);

server.createContext("/public", publicHandler);

HttpContext me = server.createContext("/me", meHandler);
me.setAuthenticator(basicAuthenticator);

HttpContext admin = server.createContext("/admin", adminHandler);
admin.setAuthenticator(basicAuthenticator);

HttpContext token = server.createContext("/token", tokenHandler);
token.setAuthenticator(bearerAuthenticator);
~~~

This is an **illustrative snippet inside a method** requiring handlers, authenticators, imports, and `server.start()`/`stop()`; it is not a standalone runnable Java file. **`setAuthenticator` applies to one context**, rather than enabling login globally across the server. If a context has no authenticator attached, the server does not enforce authentication for it.

`HttpContext.setAuthenticator(auth)` returns the previous authenticator. Passing `null` removes authentication from the context—which can accidentally make an endpoint **public**, so check carefully when modifying routing or hot-reloading configuration. In real systems, endpoint/permission configuration should be **deny-by-default** and audited/code-reviewed.

### Prefix Matching Is Not Exact Route Matching

`HttpServer` matches contexts by **longest matching prefix** of the request URI path, not a REST router that automatically matches full paths only. Thus context `/admin` can receive a request for `/admin-extra`.

If the handler relies solely on having been selected by the context, the application might handle the wrong route. In the demo, the handler also verifies:

~~~java
if (!"/admin".equals(exchange.getRequestURI().getPath())) {
    respond(exchange, 404, "Not found");
    return;
}
~~~

This is a snippet inside a handler requiring an existing `respond` helper. If you have sub-routes like `/admin/users`, build a router with explicit policies for sub-routes rather than applying this exact match blindly and blocking legitimate endpoints. Also consider percent-encoding, path normalization, trailing slashes, and reverse-proxy URL rewriting to prevent bypasses, especially when protocols allow differently encoded equivalent paths.

**When auth is attached to a context**, authentication normally runs before the context's handler is invoked. Thus the handler can read `HttpExchange.getPrincipal()` and enforce authorization, while still never skipping checks if the principal is `null` or the account was disabled.

## 4. The `Authenticator.authenticate(HttpExchange)` Contract

A custom `Authenticator` overrides:

~~~java
@Override
public Authenticator.Result authenticate(HttpExchange exchange) {
    // Check credentials; return the appropriate Result subtype.
}
~~~

Three primary result types:

| Result | Interpretation | Example |
| --- | --- | --- |
| `new Authenticator.Success(principal)` | Authenticated; attaches `HttpPrincipal` to exchange for the handler | Valid token/credentials |
| `new Authenticator.Retry(401)` | Client needs to supply credentials and retry; set appropriate challenge response headers | Missing `Authorization`, return `WWW-Authenticate` |
| `new Authenticator.Failure(401)` | Credentials were presented but failed verification | Wrong token, wrong password, invalid account |

The `Authenticator` Javadoc distinguishes `Retry` from `Failure`. `Retry` does not mean "the server retries the request itself": it tells the client to make a **new HTTP exchange** using the status/headers that the authenticator placed on `HttpExchange`. `Failure` indicates the authentication attempt failed. Never return `Success` for an anonymous user expecting the handler to authorize properly unless your security model explicitly defines an anonymous identity.

### Distinguishing HTTP 401 and 403

| HTTP status | Meaning | Example |
| --- | --- | --- |
| **200 OK** | Authn and authz succeeded; handler processes request | User `linh` views `/me` |
| **401 Unauthorized** | Unauthenticated or invalid credentials; usually includes `WWW-Authenticate` | Missing Basic, wrong password, revoked token |
| **403 Forbidden** | Authenticated, but lacks permission for the operation | User `minh` with role `reader` accesses `/admin` |
| **404 Not Found** | No valid resource/route under current policy | `/admin-extra` is not a supported endpoint |
| **405 Method Not Allowed** | Endpoint exists but HTTP method is unsupported | POST to a GET-only endpoint |
| **429 Too Many Requests** | Rate limit or attempt threshold exceeded | Login/token validation rate limit per policy |
| **503 Service Unavailable** | Auth source/IdP failed or unavailable | Fail closed; do not grant access via insecure fallback |

HTTP `401 Unauthorized` has a slightly misleading name: in web security models it represents an **authentication challenge**, whereas `403` represents **authorization denial**. Do not return `403` for every wrong password or `401` for a logged-in account lacking admin rights unless a specific protocol dictates otherwise.

### `HttpPrincipal` Holds Identity Granted by the Authenticator

After success:

~~~java
HttpPrincipal principal = exchange.getPrincipal();
if (principal == null) {
    respond(exchange, 403, "No authenticated principal");
    return;
}
String username = principal.getUsername();
String realm = principal.getRealm();
~~~

This is a snippet inside a handler. `HttpPrincipal` holds **username and realm**, not built-in roles, scopes, tenant IDs, or user profiles. `getPrincipal()` can return `null` if the context has no authenticator; therefore **never assume every request is authenticated**.

**Do not do this:**

~~~java
// Wrong: the client can set this header arbitrarily.
String user = exchange.getRequestHeaders().getFirst("X-User");
// Wrong: immediately trusting user as an authenticated identity.
~~~

If using a reverse proxy that supplies verified identity headers, enforce a strict **trusted proxy boundary**: strip client-supplied headers, restrict connections to the proxy, authenticate proxy→backend, and map claims safely. Never cite trusted-proxy setups as an excuse to accept arbitrary `X-User` headers from the Internet.

## 5. `BasicAuthenticator`: Simple Case and Limitations

`BasicAuthenticator` is an abstract class that already handles HTTP Basic syntax and challenges. You simply override:

~~~java
BasicAuthenticator auth = new BasicAuthenticator(
        "internal-tools", StandardCharsets.UTF_8) {
    @Override
    public boolean checkCredentials(String username, String password) {
        return identities.checkPassword(username, password);
    }
};
~~~

This is a snippet inside a method; `identities` must be a real **credential verifier** with proper imports. `BasicAuthenticator` has existed since Java 6; the overload taking a `Charset` (such as UTF-8) has been supported since Java 14, fitting Java 17+. Current Javadoc **recommends UTF-8** and notifies the client of the charset; avoid relying on the platform-default charset for Unicode usernames/passwords when you can specify it explicitly.

The client sends:

~~~http
GET /me HTTP/1.1
Host: example.invalid
Authorization: Basic <base64(username:password)>
~~~

This is solely an **HTTP request diagram** showing structure; `<base64(username:password)>` is a placeholder rather than real credentials. The Basic header is a secret; **never log/trace raw `Authorization` headers** or put them in URLs/query parameters.

### What Is the Realm For?

`BasicAuthenticator("internal-tools", UTF_8)` uses the realm to describe the protection scope and challenge, e.g.:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="internal-tools", charset="UTF-8"
~~~

This is an illustrative Basic challenge response format; exact headers are generated by the server/provider, not stdout of the program below. **A realm is not a role** and does not prove an account belongs to a tenant or has admin privileges. The realm is returned in `HttpPrincipal.getRealm()`, so never treat client-supplied realm values as a trust policy.

### Password Validation Must Not Just Compare Plaintext

This code:

~~~java
return "secret123".equals(password);
~~~

is an **anti-pattern**, not how production passwords are stored. Systems must store **per-user salted password verifiers**, never plaintext. In the self-contained program, we use standard Java `PBKDF2WithHmacSHA256`, `SecureRandom` for salts, and `MessageDigest.isEqual` to compare digests. **The 210,000 iterations in the demo are simply for a clear test**, not a permanent security benchmark or current optimal setting. Production systems must apply up-to-date work factors per threat model/OWASP and server cost, preferring **Argon2id** via a vetted library when the environment permits.

`checkCredentials(String, String)` receives the password as a Java `String` per the API signature, so **the original cannot be completely wiped from memory**; the code copies it to a `char[]` for key derivation and wipes the temporary array. Do not claim this erases every copy of the secret. System-level TLS, rate limiting, credential rotation, and memory/log protections are still required.

### Credentials Are Verified Per Incoming Request

`BasicAuthenticator` calls `checkCredentials` on every request needing authentication. It does not automatically turn HTTP Basic into a session lifecycle or identity cache. If you cache credential verifications, you must design cache lifetimes, revocation, and security risks yourself; generally never cache plaintext passwords or retain auth secrets longer than necessary. Password hashing is intentionally expensive, so high-traffic services should transition to **sessions or scoped access tokens** issued by an identity provider instead of running PBKDF2 on every API request.

## 6. On-Demand Identity Management: User Store, Roles, Disabling, and Revocation

**IdentityStore** in the demo holds an immutable structure per `Account` inside a `ConcurrentHashMap` for updates while the server is running:

~~~text
users["linh"] -> Account(
    salt, PBKDF2 password hash,
    roles = {"reader", "admin"},
    enabled = true
)

users["minh"] -> Account(
    salt, PBKDF2 password hash,
    roles = {"reader"},
    enabled = true
)
~~~

Names and passwords in the demo are test fixtures only, **not a production account system**. Key operations:

- `register`: creates a test account and password verifier.
- `checkPassword`: verifies the Basic credential plus enabled status.
- `active`: checks whether the account still exists and is active.
- `hasRole`: checks role membership **at request time**.
- `revokeRole`: updates the role set; subsequent requests immediately see the new permissions.
- `disable`: marks the account disabled; even a valid Basic password is no longer accepted.

In production, display usernames differ from **stable account IDs**; prevent collisions from Unicode normalization, case folding, and account renames. In multi-tenant apps, the identity key is typically **(tenantId, subjectId)** or a global opaque ID rather than a display name like `linh`. Check roles per **resource/tenant/action**, not just a single global role.

### Authentication vs. Authorization in the Handler

~~~java
HttpPrincipal p = exchange.getPrincipal();
if (p == null || !identities.active(p.getUsername())) {
    respond(exchange, 403, "Account inactive");
    return;
}
if (!identities.hasRole(p.getUsername(), "admin")) {
    respond(exchange, 403, "Forbidden");
    return;
}
respond(exchange, 200, "Allowed");
~~~

This snippet **lives inside a handler** and assumes helper methods. Normally, disabled Basic users are blocked **in the Authenticator** with `401`; checking `active` inside the handler provides defense-in-depth against a **race** where an account is disabled right after authentication succeeds and before the handler runs.

**Never** read roles or permissions from a custom header sent by the client. If tokens carry roles/scopes, verify the signature, issuer, audience, expiry, and trust conditions **before** trusting claims. If a role is revoked while a token remains valid, explicitly weigh the trade-off between snapshot claims and real-time authorization lookups.

### Why `ConcurrentHashMap.computeIfPresent` Fits Here

In the demo, we do not mutate a `HashSet` of roles shared concurrently across handler threads. Instead, we create a new `Set.copyOf` and swap an immutable `Account` via `computeIfPresent`. This prevents partially updated role sets from being observed. **It does not mean in-flight requests are aborted immediately**: a request that passed authorization right before a role was revoked can still complete. For sensitive admin actions, enforce authorization checks **close to commit time** or add transaction/race controls.

## 7. Custom `Authenticator` for Random Tokens (Opaque Bearer)

`Authenticator` is an extension point. If an API uses `Authorization: Bearer TOKEN`, you can implement:

~~~java
@Override
public Authenticator.Result authenticate(HttpExchange exchange) {
    String header = exchange.getRequestHeaders().getFirst("Authorization");
    if (header == null) {
        exchange.getResponseHeaders().set(
                "WWW-Authenticate", "Bearer realm=\"my-api\"");
        return new Authenticator.Retry(401);
    }
    // Verify token against token store / IdP / JWT validation policy.
    // When valid, return Success(new HttpPrincipal(subject, realm)).
    return new Authenticator.Failure(401);
}
~~~

This is an **illustrative skeleton that intentionally does not validate tokens** and must never be used directly in production. The `Failure(401)` line simply shows the default rejection branch; the runnable program below includes a real implementation at the level of an **internal random test token**.

When writing a custom `Authenticator`, distinguish:
- **`Retry(401)`:** missing `Authorization`; return challenge.
- **`Failure(401)`:** malformed/wrong/expired/revoked token.
- **`Success(new HttpPrincipal(...))`:** only after the token is verified against a **trusted source** that yields an identity.
- **`WWW-Authenticate`:** send when challenging; never include the raw token or sensitive details in diagnostic headers.
- **Token expiry/revocation:** the token issuer/store must enforce these; `Authenticator` does not provide them automatically.
- **Scopes/audience:** access tokens must be scoped to the endpoint; a principal does not replace permission checks.

The demo generates a 32-byte `SecureRandom` token, Base64URL-encodes it for transport, stores only its **SHA-256 digest** on the server, and compares with `MessageDigest.isEqual`. Raw tokens are never printed and can be revoked by clearing the token verifier. **This remains a single-token, single-user model without expiry, rotation, or persistence**, not a production identity solution.

### Opaque Tokens vs. JWTs

| Property | Opaque token | JWT access token |
| --- | --- | --- |
| Token contents | Hard-to-guess random value | Structured claims and signature |
| Verification | Trusted token store/introspection; hashed token comparison | Verify signature, issuer, audience, expiry, `nbf`, algorithm, key ID/JWKS |
| Revocation | Delete/mark revoked server-side | Depends on expiry, denylist/introspection/token lifecycle |
| Role permissions | Server-side lookup or introspection claims | Claims can be stale until expiration |
| Risks | Token leakage, token store compromise | Token leakage, accepting wrong issuer/audience/alg/key |
| Demo code | Random token with digest + revocation | **Does not implement a JWT validator** |

If production requires OAuth 2.0/OIDC, use an IdP/gateway and vetted JWT/OIDC libraries rather than writing signature verification or JWK fetching from scratch with ad-hoc string parsing. Never confuse an **ID token** with an **access token**: an ID token valid for logging into a client **is not automatically authorized to call another resource server**.

## 8. Complete Java 17+ Program: Public Endpoint, Basic, Bearer, Dynamic Roles

The example **`HttpIdentityDemo.java`** uses the **standard JDK** modules `jdk.httpserver` and `java.net.http` with no Maven, database, TLS certificate, Redis, or Internet needed. It starts an HTTP server **only on `127.0.0.1`**, lets `port=0` choose an available port, and sends requests from `HttpClient` in the same process.

**Scope and warning:** this is a loopback test with two test-only passwords embedded in source and plaintext loopback HTTP. **Never** bind `0.0.0.0` to expose this example to the Internet, never use real credential literals, and never send unencrypted HTTP Basic over a network. Real systems require TLS at the server or a trusted reverse proxy, secret management/hardening, and an appropriate IdP/token service.

What the program does:
1. Creates two accounts `linh` and `minh` with salted PBKDF2 verifiers.
2. Attaches the same `BasicAuthenticator` to `/me` and `/admin` contexts.
3. Creates a custom `BearerAuthenticator` for `/token` using a hashed random revocable token.
4. Leaves `/public` without an authenticator.
5. In handlers, reads `exchange.getPrincipal()` and queries roles/state from `IdentityStore`.
6. Sends test requests for missing/wrong Basic, denied role, revoked role, missing/valid/revoked token, disabled account, and mismatched path.
7. Stops the server and executor in `finally` so no threads or sockets linger after the test.

Create **`HttpIdentityDemo.java`**:

~~~java
import com.sun.net.httpserver.Authenticator;
import com.sun.net.httpserver.BasicAuthenticator;
import com.sun.net.httpserver.HttpContext;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpPrincipal;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Duration;
import java.util.Arrays;
import java.util.Base64;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicReference;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public final class HttpIdentityDemo {
    private static final int WORK_FACTOR = 210_000;
    private static final SecureRandom RANDOM = new SecureRandom();

    record Account(byte[] salt, byte[] passwordHash,
                   Set<String> roles, boolean enabled) { }

    static byte[] derive(char[] password, byte[] salt) throws Exception {
        PBEKeySpec spec = new PBEKeySpec(password, salt, WORK_FACTOR, 256);
        try {
            return SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")
                    .generateSecret(spec).getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    static final class IdentityStore {
        private final ConcurrentHashMap<String, Account> users =
                new ConcurrentHashMap<>();

        void register(String username, String password, Set<String> roles)
                throws Exception {
            byte[] salt = new byte[16];
            RANDOM.nextBytes(salt);
            char[] chars = password.toCharArray();
            byte[] digest;
            try {
                digest = derive(chars, salt);
            } finally {
                Arrays.fill(chars, '\0');
            }
            users.put(username, new Account(salt, digest,
                    Set.copyOf(roles), true));
        }

        boolean checkPassword(String username, String candidate) {
            Account account = users.get(username);
            if (account == null || !account.enabled()) return false;
            char[] chars = candidate.toCharArray();
            try {
                byte[] digest = derive(chars, account.salt());
                try {
                    return MessageDigest.isEqual(account.passwordHash(), digest);
                } finally {
                    Arrays.fill(digest, (byte) 0);
                }
            } catch (Exception ex) {
                throw new IllegalStateException("Credential service unavailable", ex);
            } finally {
                Arrays.fill(chars, '\0');
            }
        }

        boolean active(String username) {
            Account account = users.get(username);
            return account != null && account.enabled();
        }

        boolean hasRole(String username, String role) {
            Account account = users.get(username);
            return account != null && account.enabled()
                    && account.roles().contains(role);
        }

        void revokeRole(String username, String role) {
            users.computeIfPresent(username, (name, previous) -> {
                Set<String> updated = new java.util.HashSet<>(previous.roles());
                updated.remove(role);
                return new Account(previous.salt(), previous.passwordHash(),
                        Set.copyOf(updated), previous.enabled());
            });
        }

        void disable(String username) {
            users.computeIfPresent(username, (name, previous) ->
                    new Account(previous.salt(), previous.passwordHash(),
                            previous.roles(), false));
        }
    }

    static final class BearerAuthenticator extends Authenticator {
        private final IdentityStore identities;
        private final AtomicReference<byte[]> activeTokenHash;

        BearerAuthenticator(IdentityStore identities, byte[] hash) {
            this.identities = identities;
            this.activeTokenHash = new AtomicReference<>(hash);
        }

        void revoke() {
            activeTokenHash.set(null);
        }

        private Result deny(HttpExchange exchange, boolean missing) {
            exchange.getResponseHeaders().set(
                    "WWW-Authenticate", "Bearer realm=\"local-demo\"");
            exchange.getResponseHeaders().set("Cache-Control", "no-store");
            return missing ? new Retry(401) : new Failure(401);
        }

        @Override public Result authenticate(HttpExchange exchange) {
            String value = exchange.getRequestHeaders().getFirst("Authorization");
            if (value == null) return deny(exchange, true);
            if (!value.startsWith("Bearer ")) return deny(exchange, false);
            String encoded = value.substring("Bearer ".length());
            if (encoded.length() > 100) return deny(exchange, false);
            byte[] candidate;
            try {
                candidate = Base64.getUrlDecoder().decode(encoded);
            } catch (IllegalArgumentException invalid) {
                return deny(exchange, false);
            }
            if (candidate.length != 32) {
                Arrays.fill(candidate, (byte) 0);
                return deny(exchange, false);
            }
            byte[] expected = activeTokenHash.get();
            if (expected == null || !identities.active("linh")) {
                Arrays.fill(candidate, (byte) 0);
                return deny(exchange, false);
            }
            byte[] digest;
            try {
                digest = MessageDigest.getInstance("SHA-256").digest(candidate);
            } catch (Exception unexpected) {
                throw new IllegalStateException(unexpected);
            } finally {
                Arrays.fill(candidate, (byte) 0);
            }
            boolean valid = MessageDigest.isEqual(expected, digest);
            Arrays.fill(digest, (byte) 0);
            if (!valid) return deny(exchange, false);
            return new Success(new HttpPrincipal("linh", "local-demo"));
        }
    }

    static void respond(HttpExchange exchange, int code, String body)
            throws IOException {
        byte[] content = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=UTF-8");
        exchange.getResponseHeaders().set("Cache-Control", "no-store");
        exchange.getResponseHeaders().set("X-Content-Type-Options", "nosniff");
        exchange.sendResponseHeaders(code, content.length);
        try (var response = exchange.getResponseBody()) {
            response.write(content);
        }
    }

    static void handle(HttpExchange exchange, String exactPath,
                       IdentityStore users, String requiredRole)
            throws IOException {
        try {
            if (!exactPath.equals(exchange.getRequestURI().getPath())) {
                respond(exchange, 404, "Not found");
                return;
            }
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.getResponseHeaders().set("Allow", "GET");
                respond(exchange, 405, "Method not allowed");
                return;
            }
            HttpPrincipal principal = exchange.getPrincipal();
            if (principal == null || !users.active(principal.getUsername())) {
                respond(exchange, 403, "Account not active");
                return;
            }
            if (requiredRole != null
                    && !users.hasRole(principal.getUsername(), requiredRole)) {
                respond(exchange, 403, "Forbidden");
                return;
            }
            respond(exchange, 200, "Hello, " + principal.getUsername());
        } finally {
            exchange.close();
        }
    }

    static String basic(String username, String password) {
        String encoded = Base64.getEncoder().encodeToString(
                (username + ":" + password).getBytes(StandardCharsets.UTF_8));
        return "Basic " + encoded;
    }

    static int request(HttpClient client, URI base, String path,
                       String authorization, String claimedUser)
            throws Exception {
        HttpRequest.Builder builder = HttpRequest.newBuilder(base.resolve(path))
                .timeout(Duration.ofSeconds(5)).GET();
        if (authorization != null) builder.header("Authorization", authorization);
        if (claimedUser != null) builder.header("X-User", claimedUser);
        return client.send(builder.build(),
                HttpResponse.BodyHandlers.discarding()).statusCode();
    }

    public static void main(String[] args) throws Exception {
        IdentityStore identities = new IdentityStore();
        // Test-only passwords. Never copy into production or expose over HTTP.
        identities.register("linh", "demo-linh", Set.of("admin", "reader"));
        identities.register("minh", "demo-minh", Set.of("reader"));

        BasicAuthenticator basic = new BasicAuthenticator(
                "local-demo", StandardCharsets.UTF_8) {
            @Override public boolean checkCredentials(String user, String password) {
                return identities.checkPassword(user, password);
            }
        };

        byte[] opaque = new byte[32];
        RANDOM.nextBytes(opaque);
        String token = Base64.getUrlEncoder().withoutPadding().encodeToString(opaque);
        byte[] tokenHash = MessageDigest.getInstance("SHA-256").digest(opaque);
        Arrays.fill(opaque, (byte) 0);
        BearerAuthenticator bearer = new BearerAuthenticator(identities, tokenHash);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService pool = Executors.newFixedThreadPool(4);
        server.setExecutor(pool);

        server.createContext("/public", exchange -> {
            try {
                if (!"/public".equals(exchange.getRequestURI().getPath())) {
                    respond(exchange, 404, "Not found");
                } else {
                    respond(exchange, 200, "Public");
                }
            } finally {
                exchange.close();
            }
        });
        HttpContext me = server.createContext("/me",
                ex -> handle(ex, "/me", identities, null));
        me.setAuthenticator(basic);
        HttpContext admin = server.createContext("/admin",
                ex -> handle(ex, "/admin", identities, "admin"));
        admin.setAuthenticator(basic);
        HttpContext tokenContext = server.createContext("/token",
                ex -> handle(ex, "/token", identities, "reader"));
        tokenContext.setAuthenticator(bearer);

        server.start();
        try {
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(3)).build();
            URI base = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/");
            System.out.println("public: "
                    + request(client, base, "/public", null, null));
            System.out.println("missing Basic: "
                    + request(client, base, "/me", null, null));
            System.out.println("wrong password: "
                    + request(client, base, "/me",
                            basic("linh", "incorrect"), null));
            System.out.println("valid Basic: "
                    + request(client, base, "/me",
                            basic("linh", "demo-linh"), null));
            System.out.println("role denied: "
                    + request(client, base, "/admin",
                            basic("minh", "demo-minh"), "linh"));
            System.out.println("admin allowed: "
                    + request(client, base, "/admin",
                            basic("linh", "demo-linh"), null));
            identities.revokeRole("linh", "admin");
            System.out.println("admin role revoked: "
                    + request(client, base, "/admin",
                            basic("linh", "demo-linh"), null));
            System.out.println("missing Bearer: "
                    + request(client, base, "/token", null, null));
            System.out.println("valid Bearer: "
                    + request(client, base, "/token",
                            "Bearer " + token, null));
            bearer.revoke();
            System.out.println("revoked Bearer: "
                    + request(client, base, "/token",
                            "Bearer " + token, null));
            identities.disable("minh");
            System.out.println("disabled account: "
                    + request(client, base, "/me",
                            basic("minh", "demo-minh"), null));
            System.out.println("exact-path enforcement: "
                    + request(client, base, "/admin-extra",
                            basic("linh", "demo-linh"), null));
        } finally {
            server.stop(0);
            pool.shutdownNow();
        }
    }
}
~~~

Compile and run from the directory containing `HttpIdentityDemo.java`, with JDK 17 or later:

~~~bash
javac --release 17 --add-modules jdk.httpserver HttpIdentityDemo.java
java --add-modules jdk.httpserver HttpIdentityDemo
~~~

**Expected stdout**, independent of random ports or tokens because the program prints HTTP status codes only:

~~~text
public: 200
missing Basic: 401
wrong password: 401
valid Basic: 200
role denied: 403
admin allowed: 200
admin role revoked: 403
missing Bearer: 401
valid Bearer: 200
revoked Bearer: 401
disabled account: 401
exact-path enforcement: 404
~~~

### How to Read the Results

- `public: 200`: `/public` has no authenticator attached and is accessible without an `Authorization` header.
- `missing Basic: 401`: `BasicAuthenticator` requires Basic credentials; the server returns a challenge.
- `wrong password: 401`: user `linh` exists, but the verifier does not match.
- `valid Basic: 200`: the authenticator grants `HttpPrincipal("linh", "local-demo")`, and the handler confirms the account is active.
- `role denied: 403`: `minh` has valid credentials but lacks the `admin` role. The request also deliberately sends `X-User: linh`; the handler **ignores the spoofed header** and trusts `HttpPrincipal` granted by the Authenticator.
- `admin allowed: 200`: `linh` initially holds the `admin` role.
- `admin role revoked: 403`: after `revokeRole("linh", "admin")`, Basic authentication still succeeds, but authorization on the next request denies admin access.
- `missing Bearer: 401`: the custom authenticator demands a token with `WWW-Authenticate: Bearer...`.
- `valid Bearer: 200`: the random token's digest matches, creating the principal.
- `revoked Bearer: 401`: the token verifier was cleared; the same token no longer authenticates.
- `disabled account: 401`: `minh` was disabled in `IdentityStore`, so even the right password does not yield a principal.
- `exact-path enforcement: 404`: `/admin-extra` may be routed to context `/admin` via prefix matching; the handler rejects it because it is not the exact route.

**All 401/403/200 values shown here reflect this test suite's logic**, not a promise that another application with frameworks, sessions, cookies, or OAuth will return identical statuses under every protocol. When implementing, follow RFC 9110, RFC 7617, and RFC 6750 for your chosen scheme.

## 9. Design Details in the Program

### 9.1. Salted PBKDF2: Internal Verifier Example Only

`register` generates a 16-byte random salt per user and derives the verifier:

~~~java
PBEKeySpec spec = new PBEKeySpec(password, salt, 210_000, 256);
byte[] derived = SecretKeyFactory
        .getInstance("PBKDF2WithHmacSHA256")
        .generateSecret(spec).getEncoded();
spec.clearPassword();
~~~

This illustrates creating a verifier with standard Java SE; the full program uses `try/finally` to guarantee cleanup. In production, use an appropriate password-hashing service/library with dedicated cost/rotation configuration, credential-stuffing defenses, and constant-time checks. **Never** store raw passwords, log username/password pairs, or put secrets in URL queries. When an account does not exist, implement strategies to prevent account enumeration and timing leaks with uniform responses as needed.

### 9.2. `HttpPrincipal` Does Not Carry Roles

`BasicAuthenticator` creates a principal from the verified username. The custom Bearer authenticator likewise creates a principal once the token matches. The `admin` role is read solely in the **handler** from the current `IdentityStore`, never copied from a request header. This separates verification from authorization.

However, `HttpPrincipal("linh", "local-demo")` does not carry a global immutable subject ID. Multi-tenant applications need an identity-mapping layer with subject ID, tenant ID, issuer, and assurance level. Never use a display username as a cross-tenant key if tenants can share usernames.

### 9.3. Random Tokens and Revocation

`SecureRandom` produces 32 bytes, and `Base64.getUrlEncoder().withoutPadding()` creates the string used in `Authorization: Bearer`. The server stores only the `SHA-256` digest and compares with `MessageDigest.isEqual`. Token hashing differs from password hashing: random high-entropy tokens can use a SHA-256 digest as a verifier in this model, whereas **human passwords** with low entropy require slow salted password hashing such as PBKDF2 or Argon2id.

Do not mistake `BearerAuthenticator.revoke()` for a multi-user token store design. The demo has **one single token**, no database, token IDs, tenants, expiry, rotation, or introspection API. Production needs a token store/key management, expiry/revocation, scopes, owner binding, auditing, and proper token-checking workflows.

### 9.4. An In-Flight Request Can Finish After Role Revocation

Under concurrency, this sequence can happen:
1. The Authenticator verifies the user.
2. The handler checks `hasRole("linh", "admin")`: true.
3. The `admin` role is revoked by another request.
4. The handler still finishes its task based on the earlier check.

A role revocation affects **subsequent checks** and does not automatically roll back already-executing work. For critical operations (money transfers, system permission changes), re-check permissions **near commit time** or enforce transaction/authorization version checks. Never promise system-wide instantaneous revocation just because `ConcurrentHashMap` is used.

### 9.5. HTTP Responses and Closing Resources

`respond(...)` encodes `String` to UTF-8 bytes, sets `Content-Type: text/plain; charset=UTF-8` and `Cache-Control: no-store`, calls `sendResponseHeaders` with the byte length, and writes `getResponseBody()`. It uses try-with-resources to close the response stream and `exchange.close()` to clean up the exchange.

The program stops `HttpServer` and `ExecutorService` in `finally`. In production servers, shutdown needs graceful draining, request deadlines, and lifecycle management; `server.stop(0)` in the demo stops immediately for tests, not as a draining strategy for thousands of requests.

## 10. Choosing an Authentication Model Based on Requirements

Not every application should manage users and passwords itself:

| Context | Approach | Trade-off |
| --- | --- | --- |
| Developer program on localhost | Loopback-only HTTP, Basic/test token for tests | Never expose to network; never use real credentials |
| Internal tool with a few users | Basic **over TLS only** or protected at a trusted reverse proxy | Password management, rotation, rate limits |
| Internal service-to-service | mTLS or OAuth2 client-credentials access token | Trust chains, rotation, and inter-service identity |
| Web app with end users | OIDC login via IdP + protected cookie session | Needs CSRF/cookie flags/session lifecycle |
| Public API | OAuth2 access token or API key/token managed via gateway | Audience, scopes, expiry, quotas, revocation |
| Multi-role / multi-tenant system | IdP + authorization policy engine / RBAC / ABAC | Must prevent cross-tenant access |
| High audit/compliance needs | Central gateway/IdP with policies, logs, key rotation | Higher setup complexity, stronger consistency/security |

**The Authenticator in the lightweight HTTP server is just the hook for credential verification, not an IAM system.** Depending on scale, organizations should use an IdP/SSO, dedicated auth service, policy engine, API gateway, and application-framework security rather than stuffing every concern into one `authenticate()` method.

### Basic and Bearer in Practice

Basic can suffice for local testing, though passwords travel on almost every request and browsers may cache credentials. To log out or revoke access, you must change the password, lock the account, or change server policy; do not treat HTTP Basic as safe session logout like dedicated session management.

Bearer tokens are convenient for APIs, yet any leaked token can be replayed before expiry. Tokens require high entropy, expiry, audience/scopes, TLS transport, rotation/revocation, and secure storage. For JWTs, never use `Base64.getDecoder` and trust claims **before** verifying the cryptographic signature and issuer/audience/alg/exp/nbf. For OAuth2/OIDC, use up-to-date providers/SDKs rather than rolling custom JWT-like strings.

### TLS Integration

`HttpsServer` is a subclass of `HttpServer`; it requires a proper `SSLContext`, certificate, and cipher/protocol configuration. Alternatively, place the HTTP service behind a TLS-terminating reverse proxy **with backend network isolation and authentication**. Simply saying "the reverse proxy has HTTPS" is insufficient if external clients can still connect directly to the HTTP backend over an exposed port.

**The example in section 8 deliberately binds `127.0.0.1` only**. Changing it to `0.0.0.0` while keeping Basic over plaintext HTTP exposes passwords on the network. Treat that as a major security boundary change requiring review, not a minor config tweak.

## 11. Permission Models: RBAC, ABAC, and Object-Level Authorization

The `role="admin"` example shows **Role-Based Access Control (RBAC)**, whereas real applications require:

- `viewer` can read resources belonging to their own tenant.
- `editor` can modify resources when in the same team and still active.
- `admin` can manage users **within authorized tenants**, not automatically across every tenant.
- Resource ownership may differ from holding a high-level role.
- A revoked admin must not use an old token to restore their own roles.

Consequently, systems typically need **ABAC (Attribute-Based Access Control)** or object-level checks:

~~~text
authorize(
    principal: subjectId, tenantId, roles,
    action: "invoice:update",
    resource: invoiceId, tenantId, ownerId,
    context: time, current account state, authentication assurance
)
    -> ALLOW / DENY
~~~

This is **pseudocode**, not a JDK API. Authorization decisions should be accompanied by audit trails and policy versions, especially under compliance regimes. Do not check roles only during routing while skipping object ownership checks; if a user guesses another tenant's `/invoices/{id}`, a `reader` role must never grant arbitrary access.

**Default deny:** every new endpoint must have an explicit authentication/authorization policy. Calling `server.createContext` without an authenticator on an admin endpoint accidentally exposes it publicly; in larger systems, enforce routing/security policies via automated tests rather than scattered manual wiring.

### Authorization Over Time

- Account **disabled**: Basic/password and token validation must observe the disabled state.
- Role **revoked**: permission checks in handlers/policy engines must read current roles or token versions.
- Password **rotated**: old passwords must stop working; whether active sessions/tokens revoke is an explicit policy.
- Account **deleted**: old identities may require retained audit records; avoid reusing IDs to prevent confusion.
- Key **rotated**: client credentials/certificates need controlled overlap and cutoff windows.
- Tenant **suspended**: even users with valid passwords must be blocked from acting on an inactive tenant.

State updates must propagate consistently across worker instances. The demo's `ConcurrentHashMap` lives in one process only; it is not a shared identity repository across multiple replicas.

## 12. Authenticator Lifecycle and State Management

### Each Request Must Be Evaluated Independently

`Authenticator` is invoked for every request entering a protected context. It can serve many concurrent connections; never store `currentUsername` in a shared mutable field:

~~~java
// Wrong: mutable shared field on a singleton authenticator.
String currentUsername;

@Override
public Result authenticate(HttpExchange exchange) {
    // currentUsername = ...; // another request can overwrite this
    return new Failure(401);
}
~~~

This is an anti-pattern, not usable code. All per-request state must stay in local variables, `HttpExchange`, or `HttpPrincipal`; shared maps must be thread-safe. If caching token introspection results, enforce TTLs, revocation, and max entries, and avoid caching secret material indefinitely.

### Authentication Can Be Expensive

PBKDF2/scrypt/Argon2id are intentionally CPU/RAM intensive to resist brute-force attacks. Using HTTP Basic across many requests can incur heavy hashing overhead. Do not respond by lowering the work factor to brute-forceable levels. Instead consider:
- issuing sessions or short-lived access tokens after login;
- rate limiting by account/IP/tenant with bounded exponential backoff;
- reducing Basic exposure on high-traffic endpoints;
- using connection pooling and bounded timeouts to the identity service;
- measuring PBKDF2 latency, executor saturation, and requests/second.

### Thread Resources and DoS

`HttpServer.setExecutor(Executor)` lets you choose the executor. The demo uses a 4-thread fixed pool because requests are small and tests are simple. Production needs:
- bounded concurrency/queues, request body sizes, header sizes, timeouts, and keep-alive limits;
- deadlines on password/IdP/token checks;
- protection against credential stuffing and malformed `Authorization` headers;
- never blocking request threads indefinitely on external IdP calls;
- circuit breakers / fail-closed strategies during AuthN backend outages;
- separating `401` (auth fail) and `403` (authorization deny) metrics;
- CPU/memory bounds so abnormal requests cannot starve other traffic.

JDK `jdk.httpserver` provides several system properties for timeouts and max connections in the default implementation, yet defaults do not constitute a complete production security policy. Inspect your exact JDK version/provider, and never treat demo numbers as capacity benchmarks.

## 13. Common Mistakes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Confusing `java.net.Authenticator` with `com.sun.net.httpserver.Authenticator` | Configures client auth instead of server | Use `jdk.httpserver` for inbound server auth |
| Creating an admin context without setting an authenticator | Endpoint becomes public | Attach auth explicitly and test security routes |
| Calling `setAuthenticator(null)` during config updates | Accidentally disables authentication | Modify auth only via controlled processes |
| Trusting client-sent `X-User` | Impersonation | Read `exchange.getPrincipal()` from a trusted authenticator |
| Assuming `HttpPrincipal` already holds roles | Misses current permissions | Query `IdentityStore`/policy engine |
| Valid password grants admin access | AuthN ≠ AuthZ | Check role, tenant, action, resource |
| Returning `200` for disabled accounts | Old credentials remain usable | Recheck account state/expiry/revocation |
| Returning `403` for every wrong password | Lacks scheme challenge | Return `401`/`WWW-Authenticate` properly |
| Returning `Success` merely when a token parses | Accepts unverified/expired tokens | Verify issuer/alg/audience/expiry/revocation |
| Trusting JWT payloads right after Base64 decoding | Claims can be forged | Verify signature + trust policy first |
| Running Basic over public plaintext HTTP | Exposes username/password | Require HTTPS/TLS |
| Thinking Base64 is encryption | Credentials exposed if intercepted | TLS and secret hygiene |
| Hardcoding passwords in production code | Secret exposure | Vault/IdP, salted hashes, rotation |
| Comparing plaintext passwords with `String.equals` | Stores plaintext, side channels | Salted/costed password verifier and safe compare |
| Treating 210,000 PBKDF2 iterations as a permanent standard | Fails to adapt security cost | Tune per current guidelines |
| Simple tokens with no expiry/revocation | Leaked tokens live forever | Token lifecycle/rotation/expiry |
| One `AtomicReference` token shared for multiple users | Mixes identities | Token store bound to subject/tenant/audience |
| Checking only global role without checking tenant | Cross-tenant data breach | Object-level authorization |
| Assuming `/admin` context matches exact path | `/admin-extra` gets routed there | Exact handler path / router canonicalization |
| Revoking a role without re-checking | User retains old privileges | Per-request server-side authorization |
| Trusting upstream headers without proxy boundary | Header spoofing | Strip headers, proxy mTLS/ACLs, trusted forwarding |
| Logging `Authorization` or tokens in traces | Credential leak | Redact secrets, sanitize logs |
| Caching plaintext Basic passwords | Leak / hard revocation | Tokens/sessions or bounded verified cache |
| Using lightweight HTTP server as a full IdP | Missing security, audit, PKI, scaling | Dedicated IdP/gateway/framework |
| Forgetting to close `HttpExchange`/response body | Leaks sockets/resources | try-with-resources + `finally` |
| Unlimited login attempts | Brute-force / credential stuffing | Rate limiting, lockout policy, monitoring |
| Assuming display usernames are globally unique | Collisions/renames/tenant confusion | Opaque subject ID + tenant/issuer |
| Testing only happy-path requests | Misses bypass bugs | Negative auth/authz tests |

## 14. Test Suite to Run Before Enabling Authenticator

| Scenario | Expectation |
| --- | --- |
| Public context without `Authorization` | `200` on valid route |
| Protected Basic missing header | `401`, Basic challenge |
| Basic wrong password | `401` |
| Basic nonexistent username | `401`, no account existence leak |
| Basic Unicode username/password | Matches charset policy, over TLS only |
| Valid Basic to `/me` | `200` with matching principal |
| User with `reader` role accessing `/admin` | `403` |
| User with `admin` role accessing `/admin` | `200` |
| `reader` user spoofing `X-User: admin` | Still `403`, no spoofing |
| `admin` role revoked after a successful request | Subsequent request returns `403` |
| Account disabled after prior Basic success | Subsequent request returns `401` |
| Bearer missing token | `401`, Bearer challenge |
| Malformed/unknown Bearer token | `401`, no 500 exception |
| Valid Bearer token | `200` with right principal |
| Revoked/expired Bearer token | `401` |
| Bearer token whose subject is disabled | `401` or per defined scheme/profile |
| Insufficient Bearer role | `403` |
| `/admin-extra` invalid route | `404`, not treated as admin |
| POST to GET-only route after auth | `405` + `Allow: GET` |
| Excessive wrong password attempts | `429`/throttling per policy |
| IdP/credential backend failure | Fail closed, `503`/safe error without granting access |
| JWT wrong issuer/audience/alg/expiry | Reject; never trust claims |
| Users sharing a username in two tenants | Identities do not collide |
| Forged reverse-proxy forwarded user header | Stripped or rejected |
| Accessing another tenant's resource | `403`/404 per policy without leaking existence |
| Burst of concurrent credentials | No principal mixing or memory quota breach |
| Server shutdown with in-flight requests | No thread/socket leaks; graceful policy |

**Verify both status codes and business side effects.** An endpoint returning `403` after writing to a database prior to checking permissions is still a vulnerability. Authorization must execute before irreversible side effects, or be guarded by transactions/checks near commit time.

### Manual Inspection Example Using curl Against Real HTTPS

~~~bash
# Use only against an HTTPS endpoint configured with a trusted certificate.
curl -i https://service.example.invalid/me
curl -i -u 'user:password' https://service.example.invalid/me
curl -i -H "Authorization: Bearer <access-token>" \
  https://service.example.invalid/token
~~~

These commands are **illustrative only**; `example.invalid` is not a running server and `<access-token>` is a placeholder. **Never** put real passwords in terminal history or CI logs, and never pass `curl -k` to skip TLS certificate validation. With Basic, `curl -u` can expose secrets in process arguments and shell history; use your environment's secure secret-input mechanism.

## 15. Self-Check Questions

1. **Where does the JDK HTTP server's `Authenticator` live?** `com.sun.net.httpserver.Authenticator` in `jdk.httpserver`.
2. **Is it `java.net.Authenticator`?** No, the `java.net` class is a separate mechanism for client-side auth.
3. **How do you enable auth only for `/admin`?** Create an `HttpContext` for that route and call `setAuthenticator` on it.
4. **Must the entire `HttpServer` use auth when only one context needs it?** No, configure per context; review default policies.
5. **What does `BasicAuthenticator` require overriding?** `checkCredentials(String, String)`.
6. **Why use `BasicAuthenticator(realm, UTF_8)`?** Explicit charset handles Unicode cleanly and is supported since Java 14.
7. **Does Base64 in HTTP Basic encrypt secrets?** No, TLS is required.
8. **What does `Retry(401)` typically indicate?** The client has not provided auth or needs a challenge and another request.
9. **How does `Failure(401)` differ from `Retry`?** Credential verification was attempted and failed.
10. **What object does `Success` carry?** The `HttpPrincipal` of the authenticated identity.
11. **Which API lets the handler retrieve the principal?** `exchange.getPrincipal()`.
12. **Does `HttpPrincipal` automatically contain the `admin` role?** No, only username and realm.
13. **What does a user with a valid password but missing role receive?** Typically `403`.
14. **What do missing or wrong passwords return?** `401` with the appropriate Basic challenge.
15. **Why not trust `X-User` sent by the request?** Clients can spoof identity headers.
16. **Why check exact path for `/admin`?** `HttpServer` uses longest-prefix matching and may route `/admin-extra` to that context.
17. **Why hash passwords with a per-user salt?** Avoids storing plaintext and raises the cost of offline attacks.
18. **Is the demo's PBKDF2 work factor a standard production configuration?** No.
19. **Is a Bearer token a secret?** Yes; it requires TLS, expiry, revocation, and scoping.
20. **How does the demo revoke its simple opaque token?** `activeTokenHash.set(null)`.
21. **Does revoking a role abort in-flight requests that already passed authz?** No, in-flight requests can race.
22. **What distinguishes a role from an identity?** Identity is the subject; role is an input to authorization.
23. **With JWTs, can you simply Base64-decode claims and trust them?** No, signature/trust/claims must all be verified.
24. **Is an admin endpoint missing `setAuthenticator` safe?** No, unless another protective layer guards it.
25. **Should the demo Basic server bind `0.0.0.0`?** No, the code is intended for loopback only.
26. **What is needed to use Basic over the Internet?** HTTPS/TLS, credential lifecycle, rate limits, auditing, and policies.
27. **If the IdP does not respond, should it default to `Success`?** No, fail closed.
28. **Why use `ConcurrentHashMap` and immutable role sets?** Reduces races and partial mutations across handler threads.
29. **Why does `minh` sending `X-User: linh` still get 403 in the demo?** The real user is read from `HttpPrincipal`, ignoring the spoofed header.
30. **If multiple tenants share username "linh", can display name serve as global ID?** No; use stable subject IDs plus tenant/issuer.
31. **What should default auth be for newly added endpoints?** Deny-by-default for protected routes, with explicit policy per endpoint.
32. **Does the lightweight JDK HTTP server replace an OAuth2/OIDC provider?** No, it only provides primitives for receiving and handling requests.
33. **Why does 403 differ from 401 even though both reject requests?** 401 relates to authentication; 403 relates to permissions after authentication.
34. **How do you avoid leaking tokens/passwords in logs?** Redact `Authorization`, do not log query secrets, and sanitize traces.
35. **Should a custom `Authenticator` store `currentUsername` in a shared field?** No; use local per-request state and the principal.
36. **After authn/authz pass, can you skip checking the object's tenant?** No, resource-level authorization is still required.

## 16. Current Official Documentation

- [Java SE 25 — Module jdk.httpserver](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/module-summary.html): lightweight HTTP server API, limitations, and module.
- [Java SE 25 — HttpServer](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): creating contexts, longest-prefix path routing, executor, lifecycle.
- [Java SE 25 — HttpContext](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpContext.html): `setAuthenticator`, handler, filters, and context attributes.
- [Java SE 25 — Authenticator](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/Authenticator.html): `authenticate` and `Success`/`Retry`/`Failure` results.
- [Java SE 25 — BasicAuthenticator](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/BasicAuthenticator.html): HTTP Basic, `checkCredentials`, realm, and UTF-8 charset overload.
- [Java SE 25 — HttpPrincipal](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpPrincipal.html): username, realm.
- [Java SE 25 — HttpExchange](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): `getPrincipal`, request/response headers, status/stream lifecycle.
- [Java SE 25 — HttpsServer](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsServer.html): embedded HTTPS with `SSLContext`/TLS config.
- [Java SE 25 — HttpClient](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): JDK HTTP testing client.
- [Java SE 25 — PBEKeySpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/PBEKeySpec.html): password-derived key parameters and `clearPassword`.
- [Java SE 25 — MessageDigest](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/MessageDigest.html): `isEqual` for comparing verifiers/token digests.
- [RFC 7617 — The Basic HTTP Authentication Scheme](https://www.rfc-editor.org/rfc/rfc7617): HTTP Basic and Base64 credential handling.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer `Authorization`, `WWW-Authenticate`, and bearer token security.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP 401, 403, 404, 405 statuses and challenge semantics.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login throttling, password policies, account lifecycle, and defensive design.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): modern password hashing, salts, and cost tuning.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): default deny, least privilege, and object-level authorization.

**Conclusion:** `HttpContext.setAuthenticator` enables a lightweight HTTP server to enforce **per-endpoint authentication**; `BasicAuthenticator` works when Basic is appropriate over a secure transport, while a custom `Authenticator` can verify Bearer tokens against a trusted issuer/store. Once `Success` attaches an `HttpPrincipal`, the application must still verify **roles, account state, tenant, resource, and action** in the authorization layer. **401 and 403 represent two distinct failure types.** As requirements grow (many users, OIDC/SSO, token lifecycles, audits, cross-service trust), delegate identity management to an IdP/gateway/security framework instead of turning `jdk.httpserver` primitives into a homegrown IAM system.
