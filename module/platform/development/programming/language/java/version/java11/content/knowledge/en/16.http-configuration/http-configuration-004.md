# `Authenticator` and Credentials When Configuring the Java HTTP Client (Java 11+)

## 1. The problem: who has permission to access an HTTP endpoint?

In a Java application, not every HTTP endpoint is a public resource. An API may require account/password authentication, a corporate proxy may require separate credentials, or a service may use an access token. When the receiving side does not yet have valid credentials, it can return HTTP `401 Unauthorized` or `407 Proxy Authentication Required` along with an **authentication challenge**.

Java 11 standardized the HTTP Client in the `java.net.http` module. One authentication-related configuration is:

```java
import java.net.Authenticator;
import java.net.http.HttpClient;

HttpClient client = HttpClient.newBuilder()
        .authenticator(myAuthenticator)
        .build();
```

Here, `myAuthenticator` is an instance of `java.net.Authenticator` implemented or provided by the application. Its responsibility is to **return credentials when the HTTP client needs them**; it does not create user sessions, does not authorize data access, and does not replace TLS security.

Make these distinctions upfront:

- **Authentication:** proving identity or authority to use a credential to a server/proxy.
- **Authorization:** determining whether an authenticated identity is allowed to perform a specific action.
- **`Authenticator`:** Java API that helps supply username/password upon challenge.
- **`Authorization`:** the **HTTP request header** name typically used to send credentials to a server, carrying Basic or Bearer tokens depending on the protocol.
- **`Proxy-Authorization`:** the separate HTTP request header for **proxy** authentication.
- **HTTPS/TLS:** protects information in transit; it does not mean the application has been granted permission to call the API.

**Lesson focus:** `HttpClient.Builder.authenticator(Authenticator)`, `PasswordAuthentication`, Basic authentication challenges, distinguishing server vs. proxy, safe credential management, and when to send `Authorization` proactively instead of using `Authenticator`. These APIs exist in Java 11 and remain supported in current JDKs.

## 2. The HTTP challenge-response mechanism: `401` and `407`

### 2.1. Server authentication: HTTP 401

An HTTP Basic authentication exchange typically follows this pattern:

```text
Java HttpClient                      API server
      |                                  |
      | GET /private                     |
      |--------------------------------->|
      |                                  |
      | 401 Unauthorized                 |
      | WWW-Authenticate: Basic          |
      |                   realm="demo"   |
      |<---------------------------------|
      |                                  |
      | HttpClient queries Authenticator |
      | → PasswordAuthentication         |
      |                                  |
      | GET /private                     |
      | Authorization: Basic <base64>    |
      |--------------------------------->|
      |                                  |
      | 200 OK                           |
      |<---------------------------------|
```

This is a **simplified diagram of a single authentication attempt**. On a client that already holds authentication state for the same scope, the implementation may reuse credentials per its internal mechanism; do not treat the exact number of requests as a fixed contract.

Components:

- `401 Unauthorized`: the server requires **authentication** or the credentials received were invalid.
- `WWW-Authenticate`: response header advertising the authentication scheme, e.g., `Basic realm="demo"`.
- `Basic`: HTTP authentication scheme, not the `http`/`https` protocol name.
- `realm`: hint of the protection space advertised by the server; treat it as challenge metadata, not a secret.
- `Authorization`: request header carrying **server** credentials; must only be sent to defined trusted endpoints and scopes.

A `401` response **does not automatically make a request succeed**: Java can only retrieve credentials and retry within the limits of the implementation and supported authentication schemes. If credentials are wrong or rejected by the server, the response may still be `401` or sending may fail. The caller must still check `response.statusCode()`.

### 2.2. Proxy authentication: HTTP 407

When using an HTTP proxy, a challenge can originate from the proxy:

```text
Java HttpClient                  HTTP proxy                     Server
     |                              |                             |
     | request via proxy            |                             |
     |----------------------------->|                             |
     | 407 Proxy Authentication     |                             |
     | Proxy-Authenticate: Basic    |                             |
     |<-----------------------------|                             |
     | Authenticator: PROXY         |                             |
     | Proxy-Authorization ...      |                             |
     |----------------------------->|  forwards per protocol      |
     |                              |---------------------------->|
```

The `Proxy-Authenticate`/`Proxy-Authorization` header pair belongs **to the proxy**, distinct from `WWW-Authenticate`/`Authorization` of the origin server.

| Scenario | Party requesting credentials | Response status | Challenge header | Request credential header | Callback type |
| --- | --- | --- | --- | --- | --- |
| Server requires authentication | Origin server | `401` | `WWW-Authenticate` | `Authorization` | `Authenticator.RequestorType.SERVER` |
| Proxy requires authentication | Proxy | `407` | `Proxy-Authenticate` | `Proxy-Authorization` | `Authenticator.RequestorType.PROXY` |

An application may use a proxy without needing credentials for the origin server, or it may have to authenticate with **both** using **different** credentials. Do not reuse the server username/password as the proxy password by default.

### 2.3. `403 Forbidden` differs from `401`

`403 Forbidden` generally means the server understood the request but refuses to fulfill it due to access-permission policies. It **does not automatically ask** `Authenticator` to supply new credentials. In practice, servers may use statuses in custom ways, but under the standard HTTP model:

- `401` + challenge: credentials may be needed or need updating;
- `403`: usually a **permissions** or server-policy issue;
- `407` + proxy challenge: proxy credentials are needed or need updating;
- `200` or other success status: still validate the response content per contract.

**Do not treat every `4xx` as a prompt to re-enter a password**, and do not treat `Authenticator` as the solution for `403`, `429`, or `5xx`.

## 3. Key Java APIs and each component's responsibility

| API | What is it used for? | Key takeaways |
| --- | --- | --- |
| `HttpClient.newBuilder()` | Creates a client builder | Builder can configure authenticator, proxy, timeout, redirects, etc. |
| `HttpClient.Builder.authenticator(auth)` | Attaches an `Authenticator` to the HTTP client | Applies at client scope, not a per-`HttpRequest` parameter |
| `java.net.Authenticator` | Provides callback to fetch credentials per requestor | Typically overrides `getPasswordAuthentication()` |
| `java.net.PasswordAuthentication` | Holds username and `char[]` password | Returned from callback for the HTTP client to handle auth |
| `getRequestorType()` | Distinguishes SERVER/PROXY | Keep the two credential sets in separate scopes |
| `getRequestingHost()/getRequestingPort()` | Identifies target requesting credentials | Check against an allowlist before returning secrets |
| `getRequestingScheme()` | Authentication scheme, e.g., Basic | **Not** the URI scheme `https` |
| `getRequestingProtocol()` | Protocol requesting authentication | Usually `http` or `https` in HTTP |
| `getRequestingPrompt()` | Prompt/realm from the requester | Can be used as a scope-constraining condition |
| `HttpRequest.Builder.header(...)` | Sets `Authorization` when API needs manual tokens/headers | Not all auth methods go through `Authenticator` |
| `HttpResponse.statusCode()` | Inspects response status | Mandatory even when an authenticator is configured |

### `Authenticator` is a callback class, not an all-purpose credential store

Override signature:

```java
import java.net.Authenticator;
import java.net.PasswordAuthentication;

Authenticator auth = new Authenticator() {
    @Override
    protected PasswordAuthentication getPasswordAuthentication() {
        // Return credentials only when requestor/scope matches.
        return null;
    }
};
```

This is **skeleton code**: `null` means no credentials are provided. In a real application, the callback should verify **who is asking** before deciding to return the corresponding username/password.

The `getPasswordAuthentication()` API takes no direct parameters, but subclasses can call protected methods to inspect the challenge context. Certain fields such as host, URL, or site may be `null` when unavailable. Do not write code assuming they are always non-null.

`HttpClient.Builder.authenticator(auth)` lets a **specific client** use that authenticator. Java also has JVM-wide `Authenticator.setDefault(...)`, which is unnecessary here: **per-client** configuration is clearer and avoids unexpectedly affecting other connections in the process.

### `PasswordAuthentication` and `char[]` passwords

`PasswordAuthentication` holds username and password as a character array:

```java
PasswordAuthentication credential =
        new PasswordAuthentication(
                "lesson-user",
                "lesson-pass".toCharArray());
```

These are only **synthetic credentials for testing**. In production:

- Never hard-code real passwords in source code, test artifacts, command lines, or URLs.
- Load credentials from a secret manager, protected configuration source, or approved token-issuance mechanism.
- Issue credentials only for the exact host/proxy/realm and with least privilege.
- Never print username/password, `Authorization`, `Proxy-Authorization`, or request bodies containing secrets into logs.
- Protect, rotate, and revoke secrets per policy. Using `char[]` can help control some copies in memory, though it **does not guarantee the secret was never copied** into other objects or runtime structures.

## 4. Writing an authenticator with proper scope checks

A dangerous mistake is **returning the same username/password for every challenge**:

```java
// DO NOT use across multiple endpoints or untrusted proxies.
Authenticator tooBroad = new Authenticator() {
    @Override
    protected PasswordAuthentication getPasswordAuthentication() {
        return new PasswordAuthentication(user, password);
    }
};
```

This is an **illustrative snippet inside a method** with `user`/`password` already declared. It does not verify the source requesting credentials. If the client encounters an unexpected redirect or proxy, an overly broad credential policy can leak secrets.

Instead, check at least:

1. Is `getRequestorType()` `SERVER` or `PROXY` as expected?
2. Is `getRequestingHost()` in the exact allowlist? For a protected endpoint, it is best to compare against the expected literal hostname.
3. Does `getRequestingPort()` match the configured port?
4. Is `getRequestingScheme()` an application-supported scheme, such as `Basic`?
5. Is `getRequestingPrompt()` (realm) within the accepted scope if the API advertises a realm?
6. Do the URI scheme/transport meet security policy, especially **HTTPS** when sending Basic over the Internet?

Example with scope checks:

```java
static final class ScopedAuthenticator extends Authenticator {
    private final String allowedHost;
    private final int allowedPort;
    private final String allowedRealm;
    private final String username;
    private final char[] password;

    ScopedAuthenticator(
            String allowedHost,
            int allowedPort,
            String allowedRealm,
            String username,
            char[] password) {
        this.allowedHost = allowedHost;
        this.allowedPort = allowedPort;
        this.allowedRealm = allowedRealm;
        this.username = username;
        this.password = password.clone();
    }

    @Override
    protected PasswordAuthentication getPasswordAuthentication() {
        if (getRequestorType() != RequestorType.SERVER) {
            return null;
        }

        if (!allowedHost.equalsIgnoreCase(getRequestingHost())
                || getRequestingPort() != allowedPort
                || !"basic".equalsIgnoreCase(getRequestingScheme())
                || !allowedRealm.equals(getRequestingPrompt())) {
            return null;
        }

        return new PasswordAuthentication(
                username, password.clone());
    }
}
```

This is a **helper class** placed in a program importing `java.net.Authenticator` and `java.net.PasswordAuthentication`. In real usage, initialize it with secrets from a secure source, manage lifecycle/clearing copies per policy, and restrict the client to send only to allowed endpoints. This example focuses on callback scoping and does not implement a secret manager.

**Note:** checking host/port/realm inside the callback is one layer of defense; **it does not replace** input URL validation, redirect control, TLS certificate verification, proxy policy, or secret management. The `Basic` authentication scheme provides no inherent "secret encryption".

## 5. When is the callback invoked? Basic is a challenge-response mechanism

With Basic authentication:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="demo"
```

The HTTP Client can receive the challenge and query `Authenticator` for credentials. With the JDK's built-in HTTP Client, this automatic path targets HTTP Basic authentication; **do not assume `Authenticator` understands every scheme**, especially Digest/NTLM/Kerberos/OAuth2/JWT/Bearer, without checking implementation capabilities and server requirements.

In Java SE 26, the implementation note on `HttpClient.Builder.authenticator` states that the built-in implementation currently supports HTTP **Basic**. When an API requires another mechanism, use a dedicated authenticator/SDK or build `Authorization` manually per the agreed protocol; do not expect a `PasswordAuthentication` callback to turn a password into an OAuth token.

### What does the Basic header actually contain?

Per RFC 7617, with ASCII-only account `lesson-user` and password `lesson-pass`, the Basic credential value is:

```text
Base64(ASCII("lesson-user:lesson-pass"))
```

Corresponding request header:

```http
Authorization: Basic <base64-of-username-colon-password>
```

**Base64 is representation encoding, not encryption.** Anyone receiving or observing the header can Base64-decode it back into username/password. Therefore:

- In production, use **HTTPS** with full TLS certificate verification; never send Basic over plain HTTP on untrusted networks.
- Never write Authorization headers to logs, telemetry, or public exception messages.
- Avoid overly broad Basic credentials. One user/password reused across many systems increases blast radius if leaked.
- For usernames/passwords containing non-ASCII characters, the Basic charset must match server capability and contract (RFC 7617 defines a `charset` parameter); do not assume every party interprets Unicode identically. The example program uses ASCII for deterministic test results.

Using `Authenticator` for Basic lets the HTTP Client handle many challenge/retry details. Still, treat it as **scope-bound credential** authentication, not a full session or token-rotation mechanism.

## 6. Complete Java 11+ program: Basic authentication server and client with Authenticator

The following program simulates an **HTTP server on loopback** (`127.0.0.1`), **making no Internet calls**. It uses `com.sun.net.httpserver.HttpServer` from the JDK `jdk.httpserver` module solely as a test fixture; do not use this server as a production authentication service.

Endpoints:

- `/secure`: requires valid `Authorization: Basic ...`; if absent or wrong, returns `401` and `WWW-Authenticate: Basic realm="demo"`.
- `/public`: returns `200` without authentication.
- `/forbidden`: returns `403` without requesting new authentication.

The test verifies: missing credentials, Basic challenge via scoped authenticator, public request, manually set Authorization header, and `403`.

Save the full program as **`HttpAuthenticatorDemo.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.Authenticator;
import java.net.InetSocketAddress;
import java.net.PasswordAuthentication;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.concurrent.atomic.AtomicInteger;

public class HttpAuthenticatorDemo {
    // SYNTHETIC credentials only for the server running on loopback.
    private static final String GOOD_TOKEN = "Basic " +
            Base64.getEncoder().encodeToString(
                    "lesson-user:lesson-pass".getBytes(
                            StandardCharsets.US_ASCII));

    static void respond(HttpExchange exchange, int status, String body)
            throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }

    static final class ScopedAuthenticator extends Authenticator {
        private final int allowedPort;
        final AtomicInteger callbacks = new AtomicInteger();

        ScopedAuthenticator(int allowedPort) {
            this.allowedPort = allowedPort;
        }

        @Override
        protected PasswordAuthentication getPasswordAuthentication() {
            boolean eligible =
                    getRequestorType() == RequestorType.SERVER &&
                    "127.0.0.1".equals(getRequestingHost()) &&
                    getRequestingPort() == allowedPort &&
                    "basic".equalsIgnoreCase(getRequestingScheme()) &&
                    "demo".equals(getRequestingPrompt());

            if (!eligible) {
                return null;
            }

            callbacks.incrementAndGet();
            return new PasswordAuthentication(
                    "lesson-user", "lesson-pass".toCharArray());
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        AtomicInteger protectedRequests = new AtomicInteger();

        server.createContext("/secure", exchange -> {
            protectedRequests.incrementAndGet();
            String authorization =
                    exchange.getRequestHeaders()
                            .getFirst("Authorization");

            if (!GOOD_TOKEN.equals(authorization)) {
                exchange.getResponseHeaders().set(
                        "WWW-Authenticate",
                        "Basic realm=\"demo\"");
                respond(exchange, 401, "AUTH_REQUIRED");
            } else {
                respond(exchange, 200, "PRIVATE_DATA");
            }
        });

        server.createContext("/public",
                exchange -> respond(exchange, 200, "PUBLIC_DATA"));
        server.createContext("/forbidden",
                exchange -> respond(exchange, 403, "FORBIDDEN"));
        server.start();

        try {
            int port = server.getAddress().getPort();
            URI base = URI.create(
                    "http://127.0.0.1:" + port + "/");

            HttpRequest protectedRequest = HttpRequest.newBuilder(
                    base.resolve("secure"))
                    .GET()
                    .build();

            // Client without authenticator: receives 401.
            HttpClient noCredentials = HttpClient.newBuilder()
                    .proxy(HttpClient.Builder.NO_PROXY)
                    .build();

            HttpResponse<String> initial = noCredentials.send(
                    protectedRequest,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            System.out.println(
                    "withoutAuth=" + initial.statusCode());

            // Authenticator issues password only for loopback server,
            // exact port, exact Basic realm.
            ScopedAuthenticator auth =
                    new ScopedAuthenticator(port);

            HttpClient client = HttpClient.newBuilder()
                    .proxy(HttpClient.Builder.NO_PROXY)
                    .authenticator(auth)
                    .build();

            HttpResponse<String> granted = client.send(
                    protectedRequest,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            System.out.println(
                    "withAuth=" + granted.statusCode());
            System.out.println(
                    "body=" + granted.body());
            System.out.println(
                    "callbacks=" + auth.callbacks.get());

            // Public endpoint does not need a new challenge.
            HttpResponse<String> publicResult = client.send(
                    HttpRequest.newBuilder(base.resolve("public"))
                            .GET()
                            .build(),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            System.out.println(
                    "publicStatus=" + publicResult.statusCode());

            // Pre-attach WRONG Authorization on a specific request.
            String wrongValue = "Basic " +
                    Base64.getEncoder().encodeToString(
                            "lesson-user:wrong".getBytes(
                                    StandardCharsets.US_ASCII));

            HttpRequest manualWrong = HttpRequest.newBuilder(
                    base.resolve("secure"))
                    .header("Authorization", wrongValue)
                    .GET()
                    .build();

            HttpResponse<String> wrong = client.send(
                    manualWrong,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            System.out.println(
                    "manualWrongStatus=" + wrong.statusCode());
            System.out.println(
                    "callbacksAfterManual=" +
                    auth.callbacks.get());

            HttpResponse<String> forbidden = client.send(
                    HttpRequest.newBuilder(base.resolve("forbidden"))
                            .GET()
                            .build(),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            System.out.println(
                    "forbiddenStatus=" + forbidden.statusCode());
            System.out.println(
                    "protectedRequests=" + protectedRequests.get());
        } finally {
            server.stop(0);
        }
    }
}
```

Compile and run with JDK 11 or newer:

```bash
javac --release 11 --add-modules jdk.httpserver HttpAuthenticatorDemo.java
java --add-modules jdk.httpserver HttpAuthenticatorDemo
```

**Stdout verified by `--release 11` compilation and actual execution:**

```text
withoutAuth=401
withAuth=200
body=PRIVATE_DATA
callbacks=1
publicStatus=200
manualWrongStatus=401
callbacksAfterManual=1
forbiddenStatus=403
protectedRequests=4
```

### Result analysis

1. `withoutAuth=401`: the server requires Basic authentication; the client supplies no credentials and thus keeps the `401` response.
2. `withAuth=200` and `body=PRIVATE_DATA`: the client with `Authenticator` answers the challenge and receives the protected data.
3. `callbacks=1`: in **this test run**, the callback was invoked once for the matching challenge. Do not rely on this count to claim every implementation/connection always invokes the callback exactly once.
4. `publicStatus=200`: the public endpoint returns normally; no additional challenge is needed.
5. `manualWrongStatus=401` and `callbacksAfterManual=1`: the request had a **pre-set `Authorization` header**. The built-in implementation uses that header and does not call the authenticator again to "fix" the invalid credentials.
6. `forbiddenStatus=403`: the server refuses by policy; there is no automatic conversion into a Basic challenge.
7. `protectedRequests=4`: the server observed four requests to `/secure` in the scenario: the request missing credentials, the challenge/attempt from the client with the authenticator, and the request with the manually set wrong header. This value describes **this specific fixture**, not a retry-count contract across all HTTP clients.

### Why does the example use HTTP instead of HTTPS?

Because the server runs on **the test machine's loopback**, using synthetic username/password credentials solely to reproduce the challenge flow. **Never copy `http://...` with Basic credentials into production.** With real servers, use HTTPS, verified hostnames, and system-accepted TLS rules. The program prints no credentials to stdout; Basic headers are compared strictly inside the local server.

## 7. Does a request with a manually set `Authorization` use the callback?

For the current JDK built-in `HttpClient` implementation, the `HttpClient.Builder.authenticator` Javadoc notes:

- If a request already has `Authorization`, **that header value is used** for the corresponding authentication; `Authenticator` is not called to provide replacement credentials for that request.
- If a request already has `Proxy-Authorization`, similar handling applies to the corresponding proxy authentication.
- When a pre-set header is rejected by the server/proxy, the authentication failure is returned to the application; the client does not automatically rewrite the header and retry via the authenticator.

Therefore, do not mix the two models unintentionally:

**Model A — HTTP Basic challenge via Authenticator:**

```java
HttpClient client = HttpClient.newBuilder()
        .authenticator(scopedAuthenticator)
        .build();

HttpRequest request = HttpRequest.newBuilder(targetUri)
        .GET()
        .build();
// Do not manually set Authorization for this request.
```

**Model B — proactively setting Authorization per API contract:**

```java
String accessToken = obtainAccessTokenSecurely();

HttpRequest request = HttpRequest.newBuilder(targetUri)
        .header("Authorization", "Bearer " + accessToken)
        .GET()
        .build();
```

Model B uses `obtainAccessTokenSecurely()` as an **application-defined function**, not a built-in Java API; the snippet is illustrative. In production, the token must come from a token provider/SDK or trusted secret source; refresh, scopes, and expiration are handled per protocol.

For Bearer tokens, **`Authenticator` is not the place to automatically request/refresh OAuth2 access tokens**. `Bearer` and `Basic` are different authentication schemes. OAuth2/OpenID Connect also involve token issuance, audience, scopes, refresh, expiration, and potentially proof-of-possession; `PasswordAuthentication` provides none of those capabilities.

### Example Bearer header from a protected configuration source

```java
import java.net.URI;
import java.net.http.HttpRequest;

String token = System.getenv("SERVICE_ACCESS_TOKEN");
if (token == null || token.isBlank()) {
    throw new IllegalStateException(
            "Missing SERVICE_ACCESS_TOKEN");
}

HttpRequest bearerRequest = HttpRequest.newBuilder(
        URI.create("https://api.example.com/v1/private"))
        .header("Authorization", "Bearer " + token)
        .GET()
        .build();
```

This is a **snippet inside a method**, sending no request to the placeholder URL. An environment variable is one **example configuration source**; prefer a secret manager or organization-approved workload identity when available. Do not print `token` or request headers to logs; enforce expiration, audience, host, and redirect controls.

## 8. Reading context information inside `getPasswordAuthentication()`

An `Authenticator` may handle different challenges. The following methods help decide **whether to return credentials**:

| Method | Practical meaning | Constraint |
| --- | --- | --- |
| `getRequestorType()` | `SERVER` or `PROXY` | Do not use the same credentials for every type |
| `getRequestingHost()` | Host requesting authentication | Can be `null`; use an allowlist |
| `getRequestingPort()` | Connection port needing authentication | Check exact service/proxy port |
| `getRequestingProtocol()` | Connection protocol requested, typically HTTP/HTTPS | Do not confuse with auth scheme |
| `getRequestingScheme()` | Authentication scheme, e.g., `Basic` | Compare scheme name case-insensitively |
| `getRequestingPrompt()` | Prompt/realm from the challenge | Check realm if applicable |
| `getRequestingURL()` | URL associated with the authentication request | Can be `null` depending on context; do not treat as already-trusted origin |
| `getRequestingSite()` | `InetAddress` if available | Can be `null`; do not rely solely on reverse DNS |

### Distinguishing "protocol" from "authentication scheme"

Suppose accessing `https://api.example.com/private` and the server asks for `Basic`:

- `getRequestingProtocol()` indicates the connection protocol, typically `https`.
- `getRequestingScheme()` indicates the **HTTP authentication scheme**, e.g., `basic`.
- `getRequestingPrompt()` may carry the realm, e.g., `"api"`.

Do not write:

```java
// WRONG: Basic is the authentication scheme, not the URI scheme.
// "https".equalsIgnoreCase(getRequestingScheme())
```

If the application needs to guarantee the transport is HTTPS, validate the **request URI/target policy** before sending, while checking the appropriate callback context. Seeing `Basic` does not prove TLS is active.

### Returning `null` when out of scope

This is the safe choice:

```java
@Override
protected PasswordAuthentication getPasswordAuthentication() {
    if (getRequestorType() != RequestorType.SERVER
            || !"api.example.com".equalsIgnoreCase(
                    getRequestingHost())) {
        return null;
    }
    return new PasswordAuthentication(user, password.clone());
}
```

This snippet is **not sufficient** for a real system without also checking port, scheme, realm, URL, and redirect policy; it illustrates the principle of **never automatically issuing secrets to requests outside the allowlist**. When a host serves multiple realms or environments, scoping solely by host is too broad.

## 9. Proxy configuration and keeping proxy credentials separate from server credentials

For enterprise applications going through a proxy, use `HttpClient.Builder.proxy(ProxySelector)`. Example combining a proxy-scoped authenticator:

```java
import java.net.Authenticator;
import java.net.InetSocketAddress;
import java.net.PasswordAuthentication;
import java.net.ProxySelector;
import java.net.http.HttpClient;

String proxyHost = "proxy.example.com";
int proxyPort = 8080;
String proxyUser = System.getenv("PROXY_USER");
String proxyPass = System.getenv("PROXY_PASSWORD");

if (proxyUser == null || proxyPass == null) {
    throw new IllegalStateException("Proxy credentials missing");
}

Authenticator proxyAuth = new Authenticator() {
    @Override
    protected PasswordAuthentication getPasswordAuthentication() {
        if (getRequestorType() == RequestorType.PROXY
                && proxyHost.equalsIgnoreCase(getRequestingHost())
                && getRequestingPort() == proxyPort
                && "basic".equalsIgnoreCase(
                        getRequestingScheme())) {
            return new PasswordAuthentication(
                    proxyUser, proxyPass.toCharArray());
        }
        return null;
    }
};

HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress(proxyHost, proxyPort)))
        .authenticator(proxyAuth)
        .build();
```

This is **illustrative code** that only works when an actual proxy with a compatible authentication scheme exists; there is no fixed stdout. Secrets in env are just a simple option to represent an external configuration source outside source code.

**Limits to remember:**

- `ProxySelector` decides which proxy to use; `Authenticator` decides credentials when a matching challenge occurs.
- When calling an origin server, server challenges must be distinguished from proxy challenges.
- For HTTPS through a proxy, the CONNECT/tunnel protocol and JDK configuration can restrict certain authentication schemes. Do not arbitrarily disable JDK safeguards for Basic over tunnels just to "make 407 go away".
- If the proxy requires Kerberos/Negotiate, NTLM, or another scheme, do not assume the built-in `HttpClient.Builder.authenticator` supports all of them. Check the exact JDK/deployment support and choose an appropriate solution.
- A proxy is an infrastructure component with its own trust level. Proxy credentials **must not** be sent via `Authorization` to an origin server.

## 10. Authentication and SSL/TLS: protecting credentials in transit

Basic authentication itself **does not encrypt** username/password. It only places `username:password` into a Base64 string, which is decodable.

An Internet request configuration requires:

1. URIs using `https://`, never falling back to `http://` because "Basic auth is already used".
2. Properly configured TLS trust store/certificates; never disable hostname verification or accept all certificates.
3. Never sending credentials to hostnames outside the allowlist, even after redirects or DNS/proxy changes.
4. Issuing credentials with minimal scope, rotating and revoking when needed.
5. Never storing secrets in URLs like `https://user:pass@host` or query parameters.
6. Never assuming masking a few characters in logs eliminates risk: HTTP headers, tracing, dumps, and exceptions must also be controlled.

**Do not confuse `Authenticator` with mutual TLS (mTLS).** mTLS uses a certificate/keypair at the TLS layer, configured through `SSLContext`/key managers per system design. `Authenticator`/`PasswordAuthentication` handles HTTP credential challenges and does not provide a client certificate. An API may require both mTLS **and** HTTP Authorization simultaneously.

### Redirects and the risk of sending credentials to unintended hosts

`HttpClient` has a redirect-following policy on the builder. When redirects are enabled, evaluate which endpoints are permitted to receive credentials, especially when switching hosts or downgrading from HTTPS to HTTP.

Do not rely solely on the `getRequestingHost()` callback to prove every final target request is safe: the application must still validate input URLs, post-redirect URLs per policy, proxies, and the risk of exposing credentials when using a pre-set `Authorization` header. With sensitive tokens, do not automatically follow redirects to untrusted origins.

### Credential rotation

If credentials change, an `Authenticator` holding a fixed password may keep using the old one. Production designs should support fetching the current secret version or recreating the client/authenticator under a controlled lifecycle. Do not embed credentials in a global singleton in a way that makes rotation and environment isolation difficult.

## 11. Error handling: the callback does not replace HTTP response checks

`Authenticator` only solves **supplying credentials when asked**. After `send` completes, code still needs to check:

```java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

switch (response.statusCode()) {
    case 200:
        // Valid body per API contract.
        break;
    case 401:
        // Missing/wrong/expired credentials or unhandled challenge.
        break;
    case 403:
        // Permissions or policy disallowed.
        break;
    case 407:
        // Proxy requires authentication.
        break;
    default:
        // Handle per endpoint: 204, redirect, 429, 5xx, etc.
}
```

This is an **illustrative snippet inside a method** with `client` and `request` already declared; branch behavior must match the business contract. In particular:

- Do not assume every `2xx` has a text body. `204 No Content` can be a valid success.
- Do not retry passwords infinitely on repeated `401` responses; this risks account lockout or rate-limiting.
- Do not treat `403` as a prompt to swap in a new password. Check scopes/roles/policies with the API owner.
- An `IOException`, `HttpTimeoutException`, or TLS error does not mean the password is wrong; handle transport errors separately.
- With `sendAsync`, transport/timeout failures can complete the future exceptionally; whereas an HTTP `401` can still be represented as an `HttpResponse` after the client handles the challenge as supported. Check status in the result-handling stage.

### `sendAsync` with `Authenticator`

Configure the authenticator on **`HttpClient`**, then use async normally:

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

CompletableFuture<String> body = future.thenApply(resp -> {
    if (resp.statusCode() != 200) {
        throw new IllegalStateException(
                "HTTP status " + resp.statusCode());
    }
    return resp.body();
});
```

This is **illustrative code** assuming `client`, `request`, and `CompletableFuture` import. `Authenticator` may be queried during async authentication handling; the callback should not perform heavy network I/O, print secrets to console, or depend on a UI thread.

### Malformed or missing server/proxy challenges

A `401` response missing `WWW-Authenticate` or carrying an unsupported scheme may not trigger the expected callback. Likewise, a `407` from a proxy without a valid `Proxy-Authenticate` is not guaranteed to be handled merely by configuring an authenticator.

Do not solve this by automatically attaching a Basic header to **every request**. Instead, verify the actual response status/challenge, client configuration, allowlist, supported schemes, proxy, and TLS.

## 12. Practical setup workflow for an HTTP API using Basic auth

Suppose the system already has an HTTPS endpoint and credentials in a securely configured secret source.

1. Verify the API contract requires HTTP Basic (not Bearer, mTLS, or HMAC).
2. Confirm the endpoint uses `https://` and valid TLS certificates; never disable certificate checks.
3. Build a scoped `Authenticator` verifying `RequestorType.SERVER`, exact host, exact port, Basic scheme, and expected realm.
4. Configure `HttpClient` with `.authenticator(...)`, `.connectTimeout(...)`, explicit proxy policy, and strict redirect policy (`NEVER` if redirecting to other hosts could leak secrets).
5. Load username/password from the secret manager when needed; avoid storing them in global static fields or logs.
6. Send requests, check `response.statusCode()`, handle `401`/`403`/`407`/`429`/`5xx`, and handle `IOException`/`HttpTimeoutException`.
7. Write integration tests against a controlled local fixture covering: no credentials, valid challenge, invalid credentials, `403`, wrong host/realm scope, and no secret leakage in logs.

## 13. Choosing the right authentication pattern for Java 11+

| API requirement | Mechanism | Recommended Java 11 approach |
| --- | --- | --- |
| HTTP Basic challenge | Username/password per `WWW-Authenticate: Basic` | Use `Authenticator` with host/proxy checks and HTTPS |
| Proxy Basic | Proxy username/password per `Proxy-Authenticate: Basic` | Use `ProxySelector` + `Authenticator` for `RequestorType.PROXY` if supported by JDK/deployment |
| Bearer token | Access token in `Authorization: Bearer ...` | Obtain/rotate token via provider, set header proactively; do not expect `Authenticator` to mint tokens |
| API key in custom header | Service-defined key/secret | Header per API contract, secret manager, HTTPS |
| HMAC request signing | Signature over method, path, body, timestamp, etc. | Use exact SDK/signature implementation; do not substitute Basic |
| OAuth2/OIDC | Access token, refresh, scopes/audience, identity flow | Use a dedicated library/SDK to issue and manage tokens; HTTP Client just sends requests |
| mTLS | Client certificate/private key at TLS layer | Configure SSL/TLS context; not `PasswordAuthentication` |

No single option solves all authorization or secret lifecycle requirements. What matters is **matching the server's requirement** and keeping credentials confidential throughout the system.

### When the server requires preemptive Basic

Some APIs require the very first request to already include `Authorization: Basic ...`. In that case, the application can proactively build the Basic header **if policy and contract allow**:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

String user = "demo";  // Illustrative only; production must read from secret manager.
String pass = "test";

String basic = Base64.getEncoder().encodeToString(
        (user + ":" + pass).getBytes(StandardCharsets.US_ASCII));

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/private"))
        .header("Authorization", "Basic " + basic)
        .GET()
        .build();
```

This is not the default fallback when `Authenticator` is already configured: requests with a pre-set header take the **explicit Authorization** branch; the built-in JDK implementation will not invoke the callback to fix credentials when the server rejects them. You must control logs/redirects and protect real secrets. For non-ASCII usernames/passwords, do not arbitrarily choose `US_ASCII`; use the exact server encoding contract per RFC 7617.

## 14. Common errors and how to fix them

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Authenticator` configured, yet server still returns `401` | Challenge invalid/unsupported, wrong password, host/realm scope mismatch | Inspect status and `WWW-Authenticate` (do not log secrets), check callback context and credentials |
| `getPasswordAuthentication()` is never called | No matching challenge, request already has Authorization, unsupported scheme, or server/proxy mismatch | Inspect actual flow; do not assume callback runs on every request |
| HTTP `403`, yet code keeps rotating passwords | Blocked by authorization policy, not a standard login challenge | Check API roles/scopes/permissions rather than retrying passwords |
| Server credentials sent to proxy | Did not distinguish `SERVER`/`PROXY` | Use `getRequestorType` and separate credential stores |
| Same credentials used for every host | Callback always returns user/password | Allowlist host/port/realm/protocol and restrict redirects |
| Proxy returns `407` | Proxy auth not configured or proxy scheme blocked | `ProxySelector` + scoped proxy authenticator; check tunnel and JDK policy |
| Server uses Bearer, yet callback returns a password | Confusing Basic challenge with token-based auth | Use a token provider and `Authorization: Bearer` |
| Manually set wrong Authorization header is never corrected | JDK uses explicit header instead of callback | Pick **one** mechanism per request; fix token/header at the source |
| Authentication works over HTTP, leaking credentials | Basic is only Base64, not encryption | Use HTTPS/TLS, certificate checks, and environment controls |
| Callback receives null host or URL | API can return `null` in certain contexts | Null-safe validation; return `null` when trust info is insufficient |
| TLS error mistaken for wrong password | Wrong certificate/hostname/trust store | Fix TLS configuration; never disable verification |
| Client retries login endlessly | Unbounded retry logic or persistently wrong secret | Cap retries, protect against account lockout, and audit |
| Token expires, yet `PasswordAuthentication` is used | Mixing password callbacks with OAuth2 token lifecycle | Use SDK/token manager with safe refresh |
| Calling `Authenticator.setDefault` causes unintended side effects | Global policy alters other connections | Attach `Authenticator` to a specific `HttpClient.Builder` |
| Logs contain `Authorization`/`Proxy-Authorization` | Raw headers written during debugging | Redact/sanitize and restrict log access |
| Testing real accounts against HTTP loopback/fixtures | Test setup copied out of scope | Use only synthetic credentials in fixtures; use HTTPS and secret manager in production |

## 15. Practice questions with answers

**1.** Does `HttpClient.newBuilder().authenticator(auth).build()` automatically send the password on every request?

**Answer:** Do not think of it that way. The authenticator supplies credentials during the HTTP Client's authentication flow, typically upon receiving a matching challenge; the implementation may cache state. Do not assume every request invokes the callback or every connection sends passwords upfront.

**2.** Server returns `401` with `WWW-Authenticate: Basic realm="demo"`. If the callback should issue credentials only for that server, what must it check?

**Answer:** At minimum `RequestorType.SERVER`, expected host/port, `getRequestingScheme()` being Basic, and the accepted realm; outside the callback, also enforce HTTPS/URL/redirect policies.

**3.** Does `getRequestingScheme()` returning `Basic` prove the request used HTTPS?

**Answer:** No. `Basic` is the HTTP **authentication scheme**; the URI/transport scheme is `http` or `https`, typically checked from the request URI and protocol info.

**4.** What type does `PasswordAuthentication` store the password as?

**Answer:** `char[]`. Using a character array helps control some copies, though it does not by itself guarantee all secret traces are erased from memory.

**5.** A Java client has an authenticator configured, but the request already has `Authorization: Bearer ...` attached. With the built-in JDK HTTP Client, will the callback be invoked to fix an invalid Bearer token?

**Answer:** Not for that authentication; explicit `Authorization` takes precedence and the client does not automatically retry via the authenticator to repair the token. A token manager is needed to refresh/fix tokens per the API.

**6.** How does `401` differ from `407`?

**Answer:** `401` comes from the origin server with `WWW-Authenticate`/`Authorization`; `407` comes from a proxy with `Proxy-Authenticate`/`Proxy-Authorization`.

**7.** Server returns `403`. Should that be treated as a signal to call `getPasswordAuthentication` again?

**Answer:** Not by default. `403` is typically a policy/authorization issue. Check permissions and the server contract.

**8.** Does Base64 in HTTP Basic encrypt and secure the password?

**Answer:** No. Base64 can be decoded trivially. Use HTTPS/TLS and proper secret management.

**9.** Can `Authenticator` be used to automatically acquire or refresh OAuth2 access tokens?

**Answer:** That is not its standard purpose. Use a dedicated SDK/token provider and attach `Authorization: Bearer` as appropriate.

**10.** Can callback `getRequestingHost()` be `null`?

**Answer:** Yes, per the API contract. Perform null checks and refuse to supply credentials if the target cannot be verified.

**11.** With two services and two different credential sets, should a single authenticator always return the same password?

**Answer:** No. Separate permissions by service, host/port, realm, and trust boundary; typically use separately configured clients or a tightly controlled secret selector.

**12.** What does the loopback program returning `withoutAuth=401` and `withAuth=200` prove?

**Answer:** That the same Basic endpoint required credentials and the client with the scoped `Authenticator` answered the challenge in the test scenario. It does not prove sending Basic over public Internet HTTP is safe.

**13.** Does `HttpClient.sendAsync` use the authenticator configured on the client?

**Answer:** Yes, within the client's supported scope; async only changes result delivery to a `CompletableFuture`. Errors and HTTP statuses must still be checked.

**14.** When the client encounters `HttpTimeoutException`, does that mean the password is wrong?

**Answer:** No. That is a timeout/transport issue; handle it independently of authentication status.

## Applicable official documentation

- [Oracle Java SE 11 — `HttpClient.Builder`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `authenticator(Authenticator)`, proxy, timeout, and HTTP client settings.
- [Oracle Java SE 26 — `HttpClient.Builder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): implementation note on pre-set `Authorization`/`Proxy-Authorization` and HTTP Basic support of the built-in JDK client.
- [Oracle Java SE 11 — `Authenticator`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/Authenticator.html): `getPasswordAuthentication`, `RequestorType`, requesting host/port/scheme/prompt/protocol/URL.
- [Oracle Java SE 11 — `PasswordAuthentication`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/PasswordAuthentication.html): username/password pair.
- [Oracle Java SE 11 — `HttpClient`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): builder-configured HTTP client, `send`, and `sendAsync`.
- [Oracle Java SE 11 — `HttpRequest.Builder`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): building requests and setting headers intentionally.
- [RFC 7617 — The 'Basic' HTTP Authentication Scheme](https://www.rfc-editor.org/rfc/rfc7617.html): Basic, realm, Base64, charset, and security considerations.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): statuses `401`, `403`, `407`, `WWW-Authenticate`, and `Proxy-Authenticate`.

**Key takeaway:** `Authenticator` is a **challenge-driven credential source** attached to `HttpClient`, not an authorization tool or OAuth client. For Basic auth, restrict to the exact server/proxy, host/port/realm, prefer HTTPS, and never expose secrets. When a request explicitly sets `Authorization`, the caller must proactively manage those credentials; always check response statuses even after authentication runs.
