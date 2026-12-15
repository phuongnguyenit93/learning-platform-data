# Java 11+ — HTTP Client: Initializing the Client with Builder

## 1. What Problem Does `HttpClient.newBuilder()` Solve?

Starting in **Java 11**, the `java.net.http` module provides the standard API for sending synchronous (`send`) or asynchronous (`sendAsync`) HTTP requests. The focus of this lesson is **initializing and configuring `HttpClient` using Builder**, before creating `HttpRequest` instances.

Common structure:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .followRedirects(HttpClient.Redirect.NORMAL)
        .version(HttpClient.Version.HTTP_2)
        .build();
```

You need to import `java.net.http.HttpClient` and `java.time.Duration`. The process consists of three steps:

1. Call **`HttpClient.newBuilder()`** to obtain an `HttpClient.Builder`.
2. Call the desired configuration methods; each method returns **the builder itself** for chained calls (*fluent API*).
3. Call **`build()`** to create a new `HttpClient` object with the chosen configuration.

After `build()`, `HttpClient` has an **immutable** configuration and is typically **reused** across many requests, helping share connection management and related resources. You do not need to create a new client for every request. By contrast, **`HttpClient.Builder` has mutable state and is not thread-safe**: do not use the same builder to configure concurrently from multiple threads without external synchronization.

## 2. When Do You Need Builder, and When Do You Use the Default?

If you fully accept the default settings:

```java
HttpClient defaultClient = HttpClient.newHttpClient();
```

By the API contract, the statement above is equivalent to **`HttpClient.newBuilder().build()`**.

Use Builder when the application needs **shared policies for a client**: **connection-establishment** timeout, redirects, preferred HTTP version, proxy, cookies, authentication, TLS, or executor. For example:

```java
HttpClient apiClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(8))
        .followRedirects(HttpClient.Redirect.NEVER)
        .proxy(HttpClient.Builder.NO_PROXY)
        .build();
```

Here `NO_PROXY` requests a direct connection, which is useful when business rules **deliberately** forbid going through a proxy. If you do not call `proxy(...)`, the client may use the **environment's default proxy selector**, so "not configuring a proxy" is **not synonymous** with "guaranteed not to go through a proxy."

**Easily confused names:** `HttpClient.newBuilder()` builds a client. `HttpRequest.newBuilder()` builds **a single request**; the two builders have different roles.

## 3. Important Configuration Options of `HttpClient.Builder`

| Method | Effect | When Needed |
| --- | --- | --- |
| `connectTimeout(Duration)` | Limits the time to **establish a new connection**. | When you do not want to wait too long for a network connection. |
| `followRedirects(HttpClient.Redirect)` | Specifies whether to automatically follow HTTP redirects. | When you need to control the redirect policy. |
| `version(HttpClient.Version)` | Chooses the **preferred** HTTP protocol version; not a guarantee of the final version. | When HTTP/1.1 compatibility or HTTP/2 preference is required. |
| `proxy(ProxySelector)` | Configures how a proxy is selected; includes the `NO_PROXY` constant. | Infrastructure has a proxy, or the app enforces direct connections. |
| `authenticator(Authenticator)` | Provides a mechanism for HTTP challenge authentication when appropriate. | Using HTTP/proxy authentication as required by the system. |
| `cookieHandler(CookieHandler)` | Reads/writes cookies via the chosen handler. | Need session/cookie management, or want an explicit cookie-rejection policy. |
| `sslContext(SSLContext)` | Chooses TLS context, trust/key material per application configuration. | mTLS, enterprise CA, or justified custom TLS configuration. |
| `sslParameters(SSLParameters)` | Selects supported TLS options. | Need to fine-tune TLS per security policy. |
| `executor(Executor)` | Specifies the executor for asynchronous/dependent tasks. | Need a custom thread/resource management policy. |
| `priority(int)` | Sets the default HTTP/2 priority from **1 to 256**. | Only in cases with specific HTTP/2 requirements. |
| `build()` | Creates a **new client** from the builder's state. | Ends the configuration step. |

These are the core configurations present since Java 11 and still supported in modern Java. Newer JDKs may add other Builder options, but the main examples in this lesson only use Java 11-compatible APIs.

### 3.1. `connectTimeout` Is Not the Timeout for the Entire Request

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .build();
```

The 5-second limit applies only when the client **needs to establish a new connection**. If a previous connection is reused, this limit may not take effect. If establishing a connection times out, `send` may throw `HttpConnectTimeoutException` and `sendAsync` may complete exceptionally with that exception.

The `Duration` value must be **greater than 0**; `Duration.ZERO` or a negative value will cause `IllegalArgumentException` at configuration time. Do not use `connectTimeout` to claim a total deadline for all steps of sending a request and receiving a response.

To add a timeout at the **request level**, configure `HttpRequest.Builder.timeout(Duration)`:

```java
// Illustrative snippet; the URI is the endpoint the app wants to call.
// Creating a request does not open any connection.
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://example.com/"))
        .timeout(Duration.ofSeconds(15))
        .GET()
        .build();
```

The snippet above requires importing `java.net.URI`, `java.net.http.HttpRequest`, and `java.time.Duration`. Request timeout and connect timeout address **two different scopes**. Retry policies, total timeout across a retry chain, DNS, and application-level waiting still need separate consideration.

### 3.2. `followRedirects`: Redirect Policy

There are three commonly used values:

- **`NEVER`:** do not automatically follow redirects; this is the default in Java 11.
- **`NORMAL`:** follow appropriate redirects, but **do not automatically downgrade from HTTPS to HTTP**.
- **`ALWAYS`:** allow following redirects even when downgrading from HTTPS to HTTP, so security risks must be carefully weighed.

`followRedirects` does not mean every HTTP 3xx is automatically treated as success. When the policy does not allow following a redirect, the application receives the response to handle it directly. If the server redirects to a different domain, you must review credential/header/cookie leakage, authentication policies, and business requirements; do not simply turn on `ALWAYS` just to "make errors go away."

### 3.3. `version` Is a Preference, Not a Guarantee

```java
HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .build();
```

In Java 11, the choices are `HTTP_1_1` and `HTTP_2`; by default, the client **prefers HTTP/2**. However, the server, TLS, proxy, and implementation capabilities can cause the actual connection to use HTTP/1.1 even when HTTP/2 is preferred.

Distinguish:

- `client.version()` reflects the **configured preferred version**.
- `response.version()` reflects the **protocol version of a specific response**.

Do not use `client.version() == HTTP_2` as proof that every response went over HTTP/2. Modern Java versions may add support for newer protocols, but applications compiled with `--release 11` should only use the Java 11 API surface.

## 4. Default Configuration: Reading the Meaning of Getters Correctly

In Java 11, the important values when setters are **not** called on the builder:

| Property | Default / Meaning |
| --- | --- |
| Redirects | `HttpClient.Redirect.NEVER`. |
| Preferred HTTP version | `HttpClient.Version.HTTP_2`. |
| `connectTimeout()` | `Optional.empty()` when no explicit limit is set. Does **not** mean the actual connection is guaranteed to wait forever. |
| `proxy()` | Can be `Optional.empty()` when no **explicit proxy selector** is configured. The client may still use the system default selector. |
| `executor()` | `Optional.empty()` when no executor is supplied. The implementation still has an internal executor for needed tasks. |
| `cookieHandler()` | `Optional.empty()` if no cookie handler is configured. |
| `sslContext()` | Default TLS context when no custom context is provided. |

**Common logical error:** `client.proxy().isEmpty()` **does not prove** requests go directly to the Internet; it only proves the client has no `ProxySelector` **explicitly configured on the Builder**. If you need to guarantee no proxy is used, pass `proxy(HttpClient.Builder.NO_PROXY)`.

Similarly, `client.executor().isEmpty()` does not mean the client runs all asynchronous operations on the current thread.

## 5. Complete Java 11+ Example and Verified Output

The following example **sends no network requests**. It only builds HTTP clients and inspects readable configuration, so it runs without needing Internet access or a server.

Save to the file **`HttpClientBuilderDemo.java`**:

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;
import java.time.Duration;

public final class HttpClientBuilderDemo {
    public static void main(String[] args) {
        HttpClient.Builder builder = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NORMAL)
                .version(HttpClient.Version.HTTP_2)
                .proxy(HttpClient.Builder.NO_PROXY)
                .cookieHandler(new CookieManager(null, CookiePolicy.ACCEPT_NONE));

        HttpClient configured = builder.build();
        System.out.println("configured-timeout-seconds="
                + configured.connectTimeout().orElseThrow().getSeconds());
        System.out.println("configured-redirect=" + configured.followRedirects());
        System.out.println("configured-version=" + configured.version());
        System.out.println("configured-proxy-present=" + configured.proxy().isPresent());
        System.out.println("configured-cookie-handler=" + configured.cookieHandler().isPresent());

        HttpClient defaults = HttpClient.newHttpClient();
        System.out.println("default-redirect=" + defaults.followRedirects());
        System.out.println("default-version=" + defaults.version());
        System.out.println("default-timeout-present=" + defaults.connectTimeout().isPresent());

        builder.followRedirects(HttpClient.Redirect.NEVER);
        HttpClient another = builder.build();
        System.out.println("original-redirect=" + configured.followRedirects());
        System.out.println("another-redirect=" + another.followRedirects());

        try {
            HttpClient.newBuilder().connectTimeout(Duration.ZERO);
            System.out.println("zero-timeout=unexpected-success");
        } catch (IllegalArgumentException expected) {
            System.out.println("zero-timeout=IllegalArgumentException");
        }
    }
}
```

Compile and run with **JDK 11 or later**; the `--release 11` flag verifies the program uses only Java 11-compatible APIs:

```bash
javac -encoding UTF-8 --release 11 HttpClientBuilderDemo.java
java HttpClientBuilderDemo
```

Stdout output:

```text
configured-timeout-seconds=5
configured-redirect=NORMAL
configured-version=HTTP_2
configured-proxy-present=true
configured-cookie-handler=true
default-redirect=NEVER
default-version=HTTP_2
default-timeout-present=false
original-redirect=NORMAL
another-redirect=NEVER
zero-timeout=IllegalArgumentException
```

Explanation:

1. **`configured-timeout-seconds=5`:** the connection timeout is stored in the client and read back via `Optional<Duration>`.
2. **`configured-redirect=NORMAL`:** the first client has the redirect policy set by the application, not the `NEVER` default.
3. **`configured-version=HTTP_2`:** this is the **preferred** version; the program performs no HTTP handshake, so it proves nothing about whether any server supports HTTP/2.
4. **`configured-proxy-present=true`:** because `NO_PROXY` was explicitly specified; the `Optional` holds a value even though the policy is **no proxy**.
5. **`configured-cookie-handler=true`:** a `CookieManager` was attached. The policy `CookiePolicy.ACCEPT_NONE` chooses **not to accept cookies**, which is different from "no handler."
6. **`default-redirect=NEVER`, `default-version=HTTP_2`, `default-timeout-present=false`:** reflects the defaults of a client created with `newHttpClient()`.
7. **`original-redirect=NORMAL` and `another-redirect=NEVER`:** modifying the builder **after the first `build()`** does not alter the configuration of the already-created client. The next `build()` creates a new client.
8. **`zero-timeout=IllegalArgumentException`:** a connection timeout of `Duration.ZERO` is rejected immediately at configuration time.

**Independence after `build()` does not mean the builder becomes immutable.** You can use the builder to create additional clients, but each `build()` creates a new client object that may have its own resources. In a typical application, build the client at configuration boundaries and reuse that client.

## 6. Separating `HttpClient.Builder` from `HttpRequest.Builder`

One client can execute **many different requests** without building a new client:

```java
// Illustrative snippet for an app that already has HttpClient client.
// Requires importing URI, HttpRequest, HttpResponse, Duration, and IOException.
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://example.com/"))
        .timeout(Duration.ofSeconds(15))
        .header("Accept", "application/json")
        .GET()
        .build();

// The statement below actually makes a network call; it is NOT part of the offline example in Section 5.
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
System.out.println(response.statusCode());
```

`client.send(...)` is synchronous and can throw `IOException` or `InterruptedException`; the example needs to be inside a method with an appropriate `throws` clause or a `try/catch` block. `sendAsync(...)` returns `CompletableFuture<HttpResponse<T>>` and requires handling completion/errors along an asynchronous flow.

| Where to Place | Example Settings | Scope |
| --- | --- | --- |
| **`HttpClient.Builder`** | `connectTimeout`, `followRedirects`, `version`, `proxy`, `sslContext`, `executor`. | Shared policies across multiple requests using the same client. |
| **`HttpRequest.Builder`** | `uri`, `timeout`, `header`, `GET`, `POST`, request body. | Properties of one specific request. |

Do not put `connectTimeout` on `HttpRequest.Builder`, because that is a **client** API. Conversely, `HttpClient.Builder` has no `GET()` or `uri(...)` method to specify the target endpoint for sending a request.

## 7. Proxy, Authentication, and Cookies: Setting the Right Scope

### Proxy

```java
// Use a specific HTTP proxy when infrastructure permits:
ProxySelector fixedProxy =
        ProxySelector.of(new InetSocketAddress("proxy.example.com", 8080));

HttpClient throughProxy = HttpClient.newBuilder()
        .proxy(fixedProxy)
        .build();
```

This snippet only illustrates how to configure it and does not actually connect; it requires importing `java.net.ProxySelector`, `java.net.InetSocketAddress`, and `java.net.http.HttpClient`. Do not put an arbitrary proxy into production if it is not part of real infrastructure. If you want to pick up the system proxy configuration, consider keeping the default instead of specifying `NO_PROXY`.

### Authenticator

```java
HttpClient client = HttpClient.newBuilder()
        .authenticator(myAuthenticator) // an application-provided java.net.Authenticator
        .build();
```

This is an illustrative snippet requiring a valid `myAuthenticator` variable. `Authenticator` supports authentication mechanisms handled by the `HttpClient`/proxy implementation. It is not the place to put a **Bearer token** for every API; when a server requires an Authorization header per a custom contract, set the appropriate policy on requests and protect secrets using the application's credential management mechanism. Never hard-code passwords/tokens into tests or production source code.

### Cookies

```java
CookieManager cookies = new CookieManager();
cookies.setCookiePolicy(CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(cookies)
        .build();
```

The snippet above requires importing `java.net.CookieManager` and `java.net.CookiePolicy`. Attaching a `CookieManager` causes the client to manage cookies according to the chosen policy. If you do not need to persist sessions/cookies, do not automatically create a shared cookie store for untrusted systems. If the application needs to isolate sessions across multiple tenants/accounts, **do not share** a single handler containing cookies across contexts whose data must remain isolated.

## 8. TLS/HTTPS: Keeping Validation Secure

Builder can accept:

```java
HttpClient client = HttpClient.newBuilder()
        .sslContext(configuredSslContext)
        .sslParameters(configuredSslParameters)
        .build();
```

The illustrative snippet requires `configuredSslContext` as a configured `javax.net.ssl.SSLContext` and `configuredSslParameters` as a `javax.net.ssl.SSLParameters`. Most applications can use the **default SSLContext** without calling these two setters. Configure them separately only when there is a real reason such as mutual TLS (mTLS), an organizational CA store, or a managed protocol policy.

**Do not** create a "trust all certificates" trust manager or disable hostname verification just to make requests pass TLS errors. Certificate chains, hostnames, and truststores must be handled properly. Certain `SSLParameters` may be controlled or overridden by the HTTP client implementation; do not assume every TLS option is applied verbatim.

With `followRedirects(HttpClient.Redirect.ALWAYS)`, you must also review HTTPS policy and following redirect paths to different origins. Builder does not replace rules for protecting credentials.

## 9. Executor, Concurrency, and Resource Lifecycle

`executor(Executor)` is useful when a system needs explicit control over resources serving asynchronous work:

```java
// Illustrative snippet in an app managing the executor at lifecycle level.
ExecutorService pool = Executors.newFixedThreadPool(4);
HttpClient client = HttpClient.newBuilder()
        .executor(pool)
        .build();

// Application uses client...
// When no requests/tasks remain that use the executor, shut down the pool per app lifecycle.
pool.shutdown();
```

You need to import `java.util.concurrent.ExecutorService` and `java.util.concurrent.Executors`. Do not call `pool.shutdown()` immediately while asynchronous requests are still running: doing so can disrupt execution of subsequent tasks. When you need to ensure completion, track the `CompletableFuture`s and coordinate shutdown at lifecycle boundaries. In most cases you do not need to set your own executor; you can use the default executor managed by the implementation.

**Reusing `HttpClient`:** a built client can send many requests and typically has a connection pool and shared resources, so creating one client per request can waste resources and forfeit the benefits of reuse. You can provide the client via dependency injection/configuration at the service level.

**Difference between Java 11 and newer versions:** in Java 11, `HttpClient` **does not implement `AutoCloseable`**, so do not write `try (HttpClient client = ...)` in examples compiled with `--release 11`. Starting in **Java 21**, the API adds `close()` and lifecycle management operations; on newer JDKs you can use them when managing resources. Knowledge about Builder, immutable clients, and reuse still applies; the lifecycle part must match the **target JDK**. In all versions, with streaming HTTP responses, the caller must read/cancel/close the corresponding response resources per the body handler contract.

## 10. Common Mistakes When Initializing a Client

| Mistake | How to Fix |
| --- | --- |
| "`newBuilder()` immediately returns an `HttpClient` ready to send requests." | It returns `HttpClient.Builder`; you must call **`build()`**. |
| "Modifying the builder after `build()` also changes the already-created client." | No; every built client has an immutable configuration. |
| "A builder can be used concurrently across multiple threads." | Builder is not thread-safe; configure it before publishing the client. |
| "`connectTimeout` limits the entire request duration." | It limits **opening a new connection**; also use `HttpRequest.timeout(...)` when needed. |
| "`connectTimeout(Duration.ZERO)` means no timeout." | Invalid: throws `IllegalArgumentException`. If you do not want to set one, omit the setter. |
| "`HTTP_2` guarantees an HTTP/2 response." | It is only a preference; check `response.version()` on the actual request. |
| "Not calling `proxy(...)` means no proxy." | It may still use the default proxy selector; use `NO_PROXY` when direct connection is required. |
| "`proxy().isEmpty()` proves requests go directly." | It only says the client has no explicitly configured proxy selector. |
| "`executor().isEmpty()` means the client has no executor." | The implementation may use an internal executor. |
| "`followRedirects(ALWAYS)` is always a safe choice." | It can follow sensitive redirects, including HTTPS to HTTP; pick an appropriate policy. |
| "Every request needs a new client." | You should usually create few clients and reuse them with the same configuration to benefit from connection pooling. |
| "In Java 11, `HttpClient` works directly in try-with-resources." | Not Java 11-compatible; the `close()` management API was added in Java 21. |
| "Using a custom trust-all `sslContext` makes connections safe." | Bypassing certificate checks reduces security; use a policy-compliant truststore/CA. |
| "Configuring the client is enough; no need to check the response." | You still must handle status codes, response payloads, errors, and appropriate request timeouts. |

## 11. Practice Checklist

1. Determine which **shared configuration** the app needs: connect timeout, redirects, preferred version, proxy, cookies, auth, TLS, or executor. If nothing special is needed, `HttpClient.newHttpClient()` suffices.
2. Create an `HttpClient.Builder` via `HttpClient.newBuilder()`, calling setters **before** `build()`.
3. Set a **positive** connection timeout, and also consider per-**request** timeouts according to system requirements.
4. Do not assume preferring HTTP/2 means HTTP/2 in practice; do not assume an empty proxy `Optional` means direct routing.
5. Choose redirects with security in mind; do not allow HTTPS-to-HTTP downgrades by default.
6. Keep TLS validation intact; protect tokens, passwords, and cookies, isolating user/tenant state per policy.
7. Build the client once or a small number of times per **configuration profile**, then reuse it across many requests; do not share an unbuilt builder across threads.
8. Set a custom executor only when needed, and manage the pool lifecycle after dependent tasks complete.
9. Distinguish code **compiled for Java 11** from APIs added in newer JDKs: do not put `HttpClient.close()` in `--release 11` examples.
10. Test with client getters to assert configuration, and test real requests separately to verify redirects, proxy, negotiated HTTP version, TLS, and network behavior.

### Official Documentation

- [Java SE 11 — `HttpClient`: `newBuilder()`, `newHttpClient()`, default configuration](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 11 — `HttpClient.Builder`: full setters and `build()`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html)
- [Java SE 11 — `HttpRequest.Builder`: request-level configuration](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
- [Java SE 26 — `HttpClient`: modern API and lifecycle management (post-Java 11 APIs)](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html)