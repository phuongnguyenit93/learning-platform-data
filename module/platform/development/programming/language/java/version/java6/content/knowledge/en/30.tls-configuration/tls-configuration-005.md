# Process-Wide Impact of Changing the Default SSLContext in Java

## 1. The Core Issue: One TLS Change Can Propagate to Many Components

In Java, `javax.net.ssl.SSLContext` holds the configuration of a TLS/SSL mechanism: where local keys and certificates come from, how peer certificates are verified, the secure random source, and the ability to create TLS sockets/engines. Besides separately created `SSLContext` instances, Java has a **JVM-wide default `SSLContext`** via:

```java
SSLContext.getDefault();
SSLContext.setDefault(sslContext);
```

When an application calls `SSLContext.setDefault(...)`, it **mutates a shared configuration point inside the Java process**. This can cause unintended side effects if another library, HTTP client, or component creates TLS objects **after** the change and picks up the new default.

However, we must be precise:

> **`SSLContext.setDefault` is not a command to "switch TLS for all existing connections".** It changes the object returned by subsequent `SSLContext.getDefault()` calls. Libraries and clients that read the default at initialization time may pick up the new one; already-created clients, active TLS sessions, and components using their own `SSLContext`/`SSLSocketFactory` do not automatically switch to it.

That is the problem of **"Process-Wide Impact of Changing the Default SSLContext"**, under the **TLS Configuration** topic.

After this lesson, you can:

1. Explain the differences between `SSLContext.getInstance("TLS")`, `init(...)`, `getDefault()`, and `setDefault(...)`.
2. Understand why changing the default is **JVM-wide** in scope, not confined to one request or one HTTP client.
3. Distinguish objects created **before vs. after** the default change.
4. Understand `java.net.http.HttpClient` behavior: the default is captured **at client construction**; old clients are not updated.
5. Distinguish the default `SSLContext` from the default **`HttpsURLConnection` socket factory**, which is a **separate** global setting.
6. Choose `HttpClient.Builder.sslContext(...)` or `HttpsURLConnection.setSSLSocketFactory(...)` when you only want to affect a single client/connection.
7. Know the roles of `KeyManagerFactory`, `TrustManagerFactory`, and `KeyStore`.
8. Avoid confusing a custom truststore with disabling certificate or hostname verification.
9. Recognize risks of trust leakage, tenant isolation failures, races, and TLS connection reuse.
10. Formulate deployment, testing, rollback, and operational strategies without modifying JVM-wide configuration when unnecessary.
11. Run a **real TLS example on localhost**, verifying the scenarios with **40 PASS assertions** on OpenJDK 24, Java 17+ source.

**Currency:** This lesson is based on current Java SE 26 API/Javadoc and the Oracle JSSE Security Developer's Guide. The practical program compiles with `javac --release 17` on OpenJDK 24, uses real TLS and a dedicated truststore, does not disable certificate/hostname verification, and makes no external network connections.

## 2. SSLContext and Related Objects

### 2.1. Role of `SSLContext`

`SSLContext` is the factory/configuration context of a TLS implementation. For example:

```java
SSLContext context = SSLContext.getInstance("TLS");
context.init(keyManagers, trustManagers, secureRandom);
```

This is a **snippet** (requiring `keyManagers`, `trustManagers`, `secureRandom` variables and checked exception handling), not a standalone file. Once initialized, an application can create:

- `SSLSocketFactory` via `context.getSocketFactory()`.
- `SSLServerSocketFactory` via `context.getServerSocketFactory()`.
- `SSLEngine` via `context.createSSLEngine(...)`.
- `SSLSessionContext` for client/server sessions.
- Default/supported `SSLParameters` of the context.

An `SSLContext` does not open a connection immediately upon initialization. An actual TLS handshake occurs when a socket/client/server connects or is used, depending on the API.

### 2.2. KeyManager and TrustManager Differ

| Component | Function | Example |
| --- | --- | --- |
| `KeyManager` | Selects private key/certificate **for our side to present** | An HTTPS server must present the server's certificate and private key |
| `TrustManager` | Decides **whether to trust the peer's certificate** | An HTTPS client verifies the server's chain |
| `KeyManagerFactory` | Creates key managers from key material | PKCS12 holding the server private key |
| `TrustManagerFactory` | Creates trust managers from trust material | PKCS12 truststore holding approved certificates |
| `KeyStore` | Abstraction storing keys/certificates | PKCS12 or provider-backed keystore |
| `SecureRandom` | Secure random number source | Passed to `SSLContext.init(...)` |

For an HTTPS client authenticating a server under standard TLS, **`TrustManager`** is especially critical. A client may have no key managers if it does not participate in mutual TLS. For an HTTPS server, `KeyManager` must be able to present an appropriate certificate and private key.

**Do not confuse "adding a trusted certificate" with "accepting all certificates".** A truststore holding controlled certificates/CAs is completely different from implementing an `X509TrustManager` with an empty `checkServerTrusted`; the latter is a severe security vulnerability.

### 2.3. `SSLContext.getInstance("TLS")` Does Not Change the Default

```java
SSLContext isolated = SSLContext.getInstance("TLS");
isolated.init(null, configuredTrustManagers, new SecureRandom());
```

This is an **isolated** context. Merely creating/initializing it **does not alter** `SSLContext.getDefault()`. Nor does it force other `HttpClient` or `HttpsURLConnection` instances to use it unless explicitly configured or unless you deliberately change the default.

Key point: `getInstance("TLS")` and `getDefault()` are two separate operations. The former creates a new context from the selected provider; the latter returns a reference to the shared JVM default context.

### 2.4. Why Use the Protocol Name `"TLS"`?

`SSLContext.getInstance("TLS")` selects an implementation of the TLS protocol family per provider configuration and security policy. On Java SE 26, relevant standard protocol names such as `TLSv1.2` and `TLSv1.3` remain supported. Do not assume creating a context with `"TLS"` guarantees every connection negotiates one specific TLS version; the enabled protocol set, client/server support, security properties, and cipher suites all affect negotiation.

Do not configure it to re-enable SSLv3/TLS 1.0/1.1 as a new option. When pinning protocol versions in production, configure `SSLParameters`/provider policies accordingly and test the TLS handshake on the exact target JDK.

## 3. Rules of `getDefault()` and `setDefault()`

### 3.1. `getDefault` Before Any `setDefault`

Java SE 26 Javadoc specifies:

- If `SSLContext.setDefault(context)` has been called, `getDefault()` returns **that context**.
- If no default has been explicitly set, the first call to `getDefault()` calls `SSLContext.getInstance("Default")`.
- If successful, that object is cached as the default and returned.
- The initial default `SSLContext` is **already usable**, requiring no further `init(...)` call.

Think of the default context as an **initialized and cached object**, not a function that re-reads the truststore from the filesystem on every request.

### 3.2. `setDefault` Replaces the Shared Reference

```java
SSLContext before = SSLContext.getDefault();
SSLContext approved = createConfiguredContext();

SSLContext.setDefault(approved);
boolean changed = SSLContext.getDefault() == approved;
```

This is a **snippet**; `createConfiguredContext()` is an application-defined method returning an initialized context. `changed` will be `true` unless another thread changes the default between statements.

Per Javadoc:
- `setDefault` **does not accept null**; `SSLContext.setDefault(null)` throws `NullPointerException`.
- The passed object **must be ready to use** (initialized if required by the provider).
- It will be returned by subsequent `getDefault` calls.
- The API does not "reset to the original JDK configuration" by passing `null`.
- Changing the default object does not imply that objects already built from the old default are updated.

In the complete example, the test calling `SSLContext.setDefault(null)` verifies it throws `NullPointerException` without altering the valid active context.

### 3.3. What Does "Process-Wide" Mean?

`SSLContext.setDefault` is **static state of the Java runtime within the same JVM**. Multiple threads or modules inside the process can read the same default context via `SSLContext.getDefault()`.

It **does not**:
- Change TLS configuration of a **different** Java process.
- Change the OS or browser truststore outside the JVM.
- Rewrite the `cacerts` or `jssecacerts` files.
- Reconfigure all previously created TLS sockets.
- Force HTTP clients with their own explicit contexts to switch.
- Update every class-level cache in every library.

If a server hosts multiple tenants in the same JVM, process-wide scope can **extend far beyond the tenant/request** you intended to modify. This is the primary risk when surrounding libraries are not under your control.

## 4. Who Is Affected and Who Is Not?

| Component/Path | Effect When Calling `SSLContext.setDefault` | Limits/Conditions |
| --- | --- | --- |
| `SSLContext.getDefault()` called **later** | **Yes, receives the new object** | Unless another thread changes the default again |
| Another thread calling `SSLContext.getDefault()` later | **Yes, same JVM** | Do not treat this as a lifecycle synchronization mechanism for clients |
| New `HttpClient`, no explicit `sslContext` set | **Yes, new default captured at client construction** | Java SE 26 Javadoc documents defaults captured at construction |
| `HttpClient` **already built** before the change | **Does not automatically change** | Client object is immutable and may retain a connection pool |
| `HttpClient` using `Builder.sslContext(context)` | **Does not automatically change** | Uses explicit object |
| New `HttpsURLConnection` | **Cannot be inferred directly from `SSLContext.setDefault` alone** | Has a **separate static default `SSLSocketFactory`** inherited at connection creation |
| Already-created `HttpsURLConnection` | **Does not automatically swap inherited factory** | Can set per-instance before connect |
| `SSLSocketFactory` already retrieved and referenced | **Does not automatically become the new context's factory** | Old factory continues operating under its own lifecycle |
| `SSLSocket`/`SSLEngine` already created | **Not automatically reconfigured** | Requires explicit lifecycle/session management |
| `HttpsServer` using `HttpsConfigurator(explicitContext)` | **Does not change its explicit context** | Server uses the provided context |
| Third-party HTTP/framework client | **Depends on how the library reads/caches TLS defaults** | Read docs and test the exact version |

The key to predicting behavior is answering:

> **When does the consumer read the default, does it cache/copy it, and does it accept an explicit context?**

Never treat "every HTTPS request after `setDefault` uses the new context" as a universal rule. That prediction is overly broad and wrong for many APIs.

## 5. `java.net.http.HttpClient`: Snapshot at Client Construction Time

### 5.1. Default Client

```java
HttpClient first = HttpClient.newHttpClient();
// ...
SSLContext.setDefault(newDefaultContext);
HttpClient second = HttpClient.newHttpClient();
```

Per the Java SE 26 `HttpClient` Javadoc, system-wide defaults are captured when **`HttpClient` is created**. Changing `SSLContext.setDefault` **after** `first` has been built does not affect `first`.

In short:
- `first.sslContext()` still returns the context chosen when `first` was created.
- `second.sslContext()` returns the new default at the time `second` was created.
- `first` can continue reusing its earlier TLS sessions/connections.
- Creating a new builder does not "refresh" an existing client; you must build a **new `HttpClient`**.

### 5.2. Explicit Context Is the More Stable Choice

```java
SSLContext partnerTls = createPartnerTlsContext();

HttpClient client = HttpClient.newBuilder()
        .sslContext(partnerTls)
        .connectTimeout(Duration.ofSeconds(5))
        .build();
```

This is a **snippet**, requiring an application-implemented `createPartnerTlsContext()` method and imports `java.net.http.HttpClient`, `javax.net.ssl.SSLContext`, `java.time.Duration`.

When using `Builder.sslContext(partnerTls)`:
- This client uses the TLS configuration supplied by the application.
- No call to `SSLContext.setDefault` is needed.
- It does not inadvertently make another library's client use this partner's custom truststore.
- Multiple clients with distinct trust policies can coexist.

`HttpClient.sslContext()` lets you inspect the client's context reference. The runnable example compares identity using `==` to prove whether an old client receives the new context.

### 5.3. Connection Reuse Complicates Change Effects

An `HttpClient` typically manages a connection pool. If an HTTPS connection remains open, it can be reused **without starting a new TLS handshake**.

Therefore:
- Changing the global `SSLContext` does not tear down already-authenticated connections.
- Updating a truststore/certificate pin does not immediately invalidate old TLS sessions.
- Already-built clients keep their old context by contract.
- If a security policy change is required, consider a **new client lifecycle**, draining/closing old clients where supported by the API/runtime, and managing open sessions.

On **JDK 21+**, `HttpClient` supports lifecycle management methods such as `close()`/`shutdown()`. **Java 17 lacks these newer lifecycle APIs**, so the example targeting 17 **does not** call `HttpClient.close()`. When describing migrations across JDKs, note versions explicitly rather than using newer APIs in `--release 17` source.

### 5.4. Multiple Clients, Multiple Truststores

```text
One JVM
|
+-- HttpClient A -- SSLContext(trust partner A only)
|
+-- HttpClient B -- SSLContext(trust partner B only)
|
+-- HttpClient C -- SSLContext(JDK default)
|
+-- Global SSLContext.setDefault(...)   <-- shared setting
```

A multi-partner application should prefer per-client contexts over calling `setDefault` when switching between tenants. If global state is changed to tenant A while tenant B is building a client, B can inadvertently receive A's trust policy. "Set then revert in `finally`" provides no safety guarantee when other requests execute concurrently.

## 6. `HttpsURLConnection`: Default SSLSocketFactory Is a Separate Global Configuration

`javax.net.ssl.HttpsURLConnection` remains a valid API in Java SE 26. It obtains its `SSLSocketFactory` and `HostnameVerifier` from **the class's own static default values**.

### 6.1. Clearly Distinguishing the Methods

| API | Scope | Role |
| --- | --- | --- |
| `SSLContext.setDefault(ctx)` | JVM | Changes `SSLContext.getDefault()` |
| `HttpsURLConnection.setDefaultSSLSocketFactory(sf)` | Class-wide/JVM | Changes default socket factory for **new `HttpsURLConnection`s** |
| `HttpsURLConnection.setDefaultHostnameVerifier(hv)` | Class-wide/JVM | Changes default hostname verifier for **new `HttpsURLConnection`s** |
| `connection.setSSLSocketFactory(sf)` | Single connection | Changes factory for one instance before connect |
| `connection.setHostnameVerifier(hv)` | Single connection | Changes hostname verifier for one instance before connect |

Per Java SE 26 Javadoc, **new `HttpsURLConnection` instances are assigned the static defaults at instance creation time**. Already-created objects do not automatically update when the class-level static default changes.

**Changing `SSLContext.setDefault` is NOT equivalent to calling `HttpsURLConnection.setDefaultSSLSocketFactory`.** The two globals must be treated as two independent states in operations and testing.

### 6.2. Counter-Intuitive Example

```java
SSLContext.setDefault(trustedTls);

// DO NOT assume this line has definitely changed HttpsURLConnection's
// static default SSLSocketFactory.
SSLSocketFactory current =
        HttpsURLConnection.getDefaultSSLSocketFactory();
```

`HttpsURLConnection` may already have initialized/cached its class-default factory earlier. In actual tests on OpenJDK 24, the static factory **did not change** when only `SSLContext.setDefault` changed. This matches the Javadoc model: `HttpsURLConnection` manages its own default socket factory.

If you **truly need** one connection to use the new context, the narrower approach is:

```java
HttpsURLConnection conn =
        (HttpsURLConnection) url.openConnection();
conn.setSSLSocketFactory(trustedTls.getSocketFactory());
// Keep standard hostname verification; do not disable it.
```

Snippets require `url` as a `URL` and an initialized `SSLContext trustedTls`. Must be set before connecting; set `setConnectTimeout`/`setReadTimeout` and close streams/`disconnect()`.

### 6.3. Changing the Static Default Factory Is Also a Process-Wide Change

```java
HttpsURLConnection.setDefaultSSLSocketFactory(
        trustedTls.getSocketFactory());
```

Consequences:
- **Subsequently created** `HttpsURLConnection`s inherit the new factory per Javadoc.
- **Already created** `HttpsURLConnection`s do not automatically get the new factory.
- You can still override a **single** instance's factory via `setSSLSocketFactory`.
- This remains a global mutation, not a recommended default for multi-tenant services.

The test uses a certificate trusted only by the trusted context, proving a new `HttpsURLConnection` with the approved static factory connects while an instance using another factory still rejects.

### 6.4. HostnameVerifier Is a Different Policy from TrustManager

`SSLContext`/trust manager decides whether a certificate chain is trusted. Hostname verification checks whether the certificate is valid for the hostname/IP the application intends to connect to.

Both conditions are required:

```text
Certificate chain trusted?
             AND
Endpoint identity (hostname/IP) matches?
             |
             +-- both true -> TLS peer identity may be accepted
```

Do not "fix" with:
```java
HttpsURLConnection.setDefaultHostnameVerifier(
        (hostname, session) -> true);
```

This is a **dangerous anti-pattern, shown only as a warning — never use it**. It disables hostname checking and can affect all `HttpsURLConnection`s created subsequently in the JVM.

The practical example generates a certificate with **Subject Alternative Name `IP:127.0.0.1` and `DNS:localhost`** via `keytool`, uses the HTTPS URI `https://127.0.0.1:port`, and keeps the default hostname verifier. Thus the handshake succeeds because the certificate is genuinely trusted and the endpoint identity matches, not because verification was disabled.

## 7. `SSLSocketFactory.getDefault()` and Other Providers

`SSLSocketFactory.getDefault()` is a separate JSSE API with its own provider/default factory mechanism, and its Javadoc describes checking the `ssl.SocketFactory.provider` security property on first invocation. A factory may be initialized/cached depending on the implementation/provider.

**Do not assume** every call to `SSLSocketFactory.getDefault()` reads the latest `SSLContext.getDefault()` directly. And do not infer that:
- Calling `SSLContext.setDefault` updates all previously created `SSLSocketFactory` instances.
- Changing `HttpsURLConnection`'s factory changes the default `SSLContext`.
- A third-party provider shares the exact caching behavior of SunJSSE/JDK reference implementation.

If your framework grabs a factory at startup and holds onto it, **initialization/caching timing** can matter more than handshake timing.

When investigating, check:
1. The provider and protocol of `SSLContext`.
2. Where the context/factory is created or read.
3. Whether there is a class-level static cache.
4. When the client object is constructed.
5. Whether connection pools/TLS sessions are reused.
6. Whether per-client/per-instance overrides exist.
7. Unit/integration tests on the **exact JDK and library version**.

## 8. How Do Truststore/Keystore System Properties Relate?

The Oracle JSSE Security Developer's Guide describes the JDK reference implementation defaults through properties such as:

| System property | Meaning |
| --- | --- |
| `javax.net.ssl.trustStore` | File or provider-backed truststore used for default trust managers |
| `javax.net.ssl.trustStoreType` | Truststore type, e.g., `PKCS12` |
| `javax.net.ssl.trustStorePassword` | Truststore password if needed |
| `javax.net.ssl.keyStore` | Default keystore providing our own private key/certificate |
| `javax.net.ssl.keyStoreType` | Keystore type |
| `javax.net.ssl.keyStorePassword` | Password to open keystore when needed |

If no truststore is specified, the JDK reference implementation searches according to its policy (typically `jssecacerts` then `cacerts` in the java-home security directory). If you point to a **non-existent** truststore, the JDK documentation notes that **no truststore may be used** in the default trust manager path — which does not mean trusting every certificate.

### 8.1. When System Properties Are Read Matters Greatly

`SSLContext.getDefault()` may be created on first access and hold its references. Other factories/clients may likewise be created/cached. Therefore:

```java
System.setProperty("javax.net.ssl.trustStore", "/config/new-trust.p12");
```

Is **not** a reliable hot-reload mechanism for already-initialized TLS clients. Changing a system property after default managers/contexts have been created may not cause old objects to re-read the new file.

If you need a dedicated truststore:
- Read the truststore into a `KeyStore`.
- Create a `TrustManagerFactory` from that store.
- Call `SSLContext.getInstance("TLS")` and `init(...)`.
- Pass the context explicitly to the target `HttpClient`/factory/server.
- When rotating, create a **new context/client**, managing lifecycle and connection draining per policy.

### 8.2. Never Hardcode Secrets in Production Command Lines

Only in ephemeral fixtures do the `keytool` commands use a **fixed, non-production secret** password. In real environments, avoid passing secrets on the CLI where they risk exposure in process listings/shell history/CI logs; use a secret manager, file permissions, option files, or appropriate input mechanisms.

**Do not put production truststores/passwords into source code or spreadsheets.** This lesson contains only dummy fixtures to demonstrate JDK behavior.

### 8.3. Each Runtime/Provider May Differ

The JSSE Security Developer's Guide notes that specific system properties are characteristics of the **JDK reference implementation**, not a guarantee that every provider reads the exact same property names and types. When using a different security provider, check that provider's documentation and run your own TLS integration tests.

## 9. Operational and Security Impacts of Global TLS Mutation

### 9.1. Trust Leakage Between Tenants

Suppose one JVM calls three services:
- Partner A must trust only CA/certificate A.
- Partner B must trust only CA/certificate B.
- Internal admin service must trust only the internal CA.

If code handling request A temporarily calls `SSLContext.setDefault(trustA)`, and concurrently a thread for B builds a default HTTP client, client B can accidentally pick up trust policy A. This can cause handshake failures or trust behavior that crosses security boundaries.

**Never use the global default as a context-local setting** for a user, tenant, task, coroutine, or request.

### 9.2. Races Between Threads

`setDefault` is not a protocol for serializing all steps:

```text
Thread A: setDefault(trust-A)
Thread B: build HttpClient (unexpectedly captures trust-A)
Thread A: setDefault(original)
Thread B: send HTTPS under trust-A for life of that client
```

Even if thread A uses `try/finally` to restore, thread B **already captured the other context**. A mutex in code A does not protect libraries that do not participate in that mutex. In a multithreaded service, mutating the global at request time is an anti-pattern.

### 9.3. Does Not Change Already-Handshaked Connections

An established SSL/TLS connection does not "re-handshake" simply because the default context changed. `HttpClient` may maintain its own connections, sessions, and pools.

When a certificate/trust policy is revoked:
- Revoking trust in the new config is necessary.
- However, you must also evaluate **already-established connections** and old clients.
- You may need to close old pools/client instances, drain requests, or restart the process per security policy.
- Do not treat `SSLContext.setDefault(newTrusted)` as revoking old links.

### 9.4. Never "Trust All" to Fix Handshake Failures

A common yet dangerous workaround is creating an `X509TrustManager` that performs no certificate check and setting it as the global default. A certificate error affecting only **one** endpoint then becomes a vulnerability for **every new client** in the JVM.

The right approach:
1. Inspect the certificate chain, SAN, and server hostname.
2. Identify why the handshake failed: expired, unknown CA, wrong host, revoked, unsupported TLS, client cert.
3. Provision valid certificates/CAs in a **managed** truststore.
4. Attach the truststore/context only to the client that needs it.
5. Keep hostname verification enabled.
6. Test both success and expected failure with a dummy endpoint.
7. Never enable trust-all in production, not even "temporarily for debugging".

## 10. Design Recommendation: Pass SSLContext via Dependency Injection

Instead of:

```java
// Do not use this to switch trust policy per request:
SSLContext.setDefault(partnerTls);
HttpClient client = HttpClient.newHttpClient();
```

Write:

```java
public final class PartnerGateway {
    private final HttpClient client;

    public PartnerGateway(SSLContext partnerTls) {
        this.client = HttpClient.newBuilder()
                .sslContext(partnerTls)
                .connectTimeout(Duration.ofSeconds(5))
                .build();
    }
}
```

This is an **illustrative class snippet**, requiring imports `HttpClient`, `SSLContext`, and `Duration`, plus business code using `client`. This design:
- Passes the TLS trust boundary into the constructor.
- Mutates no shared state in the JVM.
- Allows tests to inject an explicit test truststore.
- Can create a new client upon rotation.
- Does not impact other customers simply because this partner requires a private CA.

### 10.1. One Client per Expected Partner Identity

When an application serves multiple organizations, you can maintain a map from verified `partnerID` to a separately configured `HttpClient`. The map key must come from **trusted routing/business identity**, not an unvalidated URL.

```java
Map<String, HttpClient> partnerClients = Map.of(
        "partner-A", HttpClient.newBuilder()
                .sslContext(partnerATls).build(),
        "partner-B", HttpClient.newBuilder()
                .sslContext(partnerBTls).build()
);
```

This is a **snippet**, requiring the context variables and imports. It demonstrates per-partner TLS client isolation. Do not spawn thousands of unbounded clients/pools per request; apply bounded lifecycles/quotas.

### 10.2. HttpsURLConnection Has Per-Instance Overrides

```java
HttpsURLConnection c =
        (HttpsURLConnection) targetUrl.openConnection();
c.setSSLSocketFactory(partnerTls.getSocketFactory());
c.setConnectTimeout(5000);
c.setReadTimeout(5000);
try (InputStream in = c.getInputStream()) {
    // Read bounded response; validate protocol/application data.
} finally {
    c.disconnect();
}
```

This is a snippet with imports `HttpsURLConnection` and `InputStream`; `targetUrl`/`partnerTls` must be created beforehand. **Do not call** `setDefaultSSLSocketFactory` just so one connection uses a dedicated truststore.

### 10.3. Dedicated HTTPS Server

When using `com.sun.net.httpserver.HttpsServer`, configure an explicit context:

```java
HttpsServer server = HttpsServer.create(address, backlog);
server.setHttpsConfigurator(new HttpsConfigurator(serverTls));
```

This is a snippet requiring `address`, `backlog`, and `serverTls` built from the server keystore. It isolates TLS server identity from the JVM default client trust configuration. The full code in the fixture uses this approach.

## 11. Testing TLS with Real Certificates Fully Locally

### 11.1. Why Is a Real Integration Test Needed?

A test that only compares references `SSLContext.getDefault() == context` does not prove **which client will trust a certificate**. A more meaningful test needs:
- A real HTTPS server.
- Server certificates not in a context's truststore being rejected.
- Another context trusting that **exact specified certificate**.
- Two clients built before/after changing the default.
- A client configured with an explicit context.
- An `HttpsURLConnection` using static/per-instance factories.
- Verification of both successes and expected TLS handshake failures.
- Cleanup of globals and the server after testing.

This fixture uses JDK `keytool` to create a **self-signed certificate for `localhost` only** and imports it into a **separate truststore**. It does not trust all certificates: the "trusted" client obtains trust anchors exclusively from the explicit store. The "untrusted" client gets trust managers from an empty keystore and must reject the server.

### 11.2. Test Model

```text
Local PKCS12 server.p12 (private key + localhost cert)
                      |
                      v
       HttpsServer 127.0.0.1:ephemeral
       /probe -> HTTPS 200 "tls-ok"
                      |
      +---------------+--------------------+
      |                                    |
      v                                    v
SSLContext trusted                    SSLContext untrusted
PKCS12 trusted.p12                    empty PKCS12 truststore
       |                                    |
       v                                    v
Handshake SUCCEEDS                   Handshake REJECTED
       |
       +-- explicit HttpClient succeeds independent of global
       +-- new default HttpClient succeeds only after setDefault(trusted)
       +-- HttpsURLConnection succeeds after its own factory update
```

In the Java source, `HttpsServer` receives its **own `serverTls`**, without reading the global client `SSLContext`. Hence changing the default client context does not alter the server's certificate.

### 11.3. Test Files

Create a **temporary** folder containing no real secrets. The files:
- `server.p12`: PKCS12 containing the server private key and certificate.
- `server.cer`: exported public certificate.
- `trusted.p12`: PKCS12 truststore holding the imported certificate.
- `SSLContextGlobalImpactDemo.java`: runnable source.

Use these files only in local tests. Short-lived certificates and sample passwords **are not for production**. Do not commit them to Git or copy private keys into Knowledge content.

### 11.4. Creating the Self-Signed Certificate with `keytool`

Run the following commands in the test directory. On Windows PowerShell and Linux/macOS shells, **enter each command on one line**, without backslash continuation:

```bash
keytool -genkeypair -alias demo -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -validity 2 -dname "CN=localhost,OU=Test,O=Demo,C=US" -ext "SAN=DNS:localhost,IP:127.0.0.1" -keystore server.p12 -storetype PKCS12 -storepass fixture-only-changeit123 -keypass fixture-only-changeit123 -noprompt

keytool -exportcert -alias demo -keystore server.p12 -storetype PKCS12 -storepass fixture-only-changeit123 -file server.cer -rfc

keytool -importcert -alias trusted-demo -file server.cer -keystore trusted.p12 -storetype PKCS12 -storepass fixture-only-changeit123 -noprompt
```

- Test certificate is created with RSA 2048/SHA256withRSA.
- `SAN=DNS:localhost,IP:127.0.0.1` allows valid hostname/IP endpoint verification for localhost/test IP.
- There is no public CA; the client succeeds only when the explicit truststore includes the exported certificate.
- `trusted.p12` holds the trusted certificate and does not need the server private key.
- This is a **local ephemeral development fixture**; the private key/password must be protected and deleted once testing completes.
- Never use this self-signed certificate as a real public Internet certificate.

**Practical note:** Command-line passwords are acceptable only for worthless test fixtures. For production secrets, use more secure secret injection per organizational policy.

## 12. Complete Java 17+ Program — `SSLContextGlobalImpactDemo.java`

The code below:
1. Reads `server.p12` and `trusted.p12`.
2. Creates a server `SSLContext` using `KeyManagerFactory`.
3. Creates two client contexts: **trusted** from the imported certificate and **untrusted** from an empty truststore.
4. Starts `HttpsServer` on **127.0.0.1**, ephemeral port, using the test certificate.
5. Verifies old/new default `HttpClient`s, explicit contexts, and corresponding TLS handshakes.
6. Proves `SSLContext.setDefault` is visible to another thread in the same JVM.
7. Proves `HttpsURLConnection`'s class-default factory is a separate setting that does not automatically change when only `SSLContext.setDefault` is called in JDK 24 tests.
8. Proves a new `HttpsURLConnection` inherits the class default while old instances retain the earlier factory.
9. Proves per-instance `setSSLSocketFactory` changes exactly one connection.
10. Leaves the default `HostnameVerifier` intact; TLS tests succeed only because the certificate SAN matches the IP.
11. Does **not** use **trust-all**; failed TLS handshakes are expected security behavior.
12. **Restores both globals** in `finally`, stops the HTTPS server, and shuts down the worker executor.
13. Prints 40 PASS results when executed on OpenJDK 24.

**Caution:** The example **intentionally mutates global state in its own JVM** to teach this mechanism. Run it only in a **separate test JVM**, and never call this program or equivalent mutations inside a production JVM serving traffic. Restoring references in `finally` cannot "undo" clients/connections constructed while the default was altered.

### 12.1. Saving the Source File


```java
import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsServer;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.URL;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.HostnameVerifier;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.TrustManagerFactory;

public final class SSLContextGlobalImpactDemo {
    static int passed;

    static void check(String label, boolean ok) {
        if (!ok) throw new AssertionError("FAIL " + label);
        System.out.println("PASS " + label);
        passed++;
    }

    static KeyStore load(Path file, char[] password) throws Exception {
        KeyStore ks = KeyStore.getInstance("PKCS12");
        try (InputStream in = java.nio.file.Files.newInputStream(file)) {
            ks.load(in, password);
        }
        return ks;
    }

    static SSLContext clientContext(KeyStore trusted) throws Exception {
        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trusted);
        SSLContext result = SSLContext.getInstance("TLS");
        result.init(null, tmf.getTrustManagers(), new SecureRandom());
        return result;
    }

    static SSLContext serverContext(KeyStore withPrivateKey,
                                    char[] password) throws Exception {
        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(withPrivateKey, password);
        SSLContext result = SSLContext.getInstance("TLS");
        result.init(kmf.getKeyManagers(), null, new SecureRandom());
        return result;
    }

    static HttpClient httpClient(SSLContext optionalContext) {
        HttpClient.Builder builder = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(4));
        if (optionalContext != null) builder.sslContext(optionalContext);
        return builder.build();
    }

    static boolean getOk(HttpClient client, URI url) throws Exception {
        HttpRequest req = HttpRequest.newBuilder(url)
                .timeout(Duration.ofSeconds(4))
                .GET().build();
        try {
            HttpResponse<String> r = client.send(req,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
            return r.statusCode() == 200 && r.body().equals("tls-ok");
        } catch (IOException refused) {
            return false; // Expected for a certificate not in this truststore.
        }
    }

    static HttpsURLConnection urlConnection(URL url) throws Exception {
        HttpsURLConnection c = (HttpsURLConnection) url.openConnection();
        c.setConnectTimeout(4000);
        c.setReadTimeout(4000);
        c.setRequestMethod("GET");
        return c;
    }

    static boolean urlOk(HttpsURLConnection connection) throws Exception {
        try {
            try (InputStream in = connection.getInputStream()) {
                String response = new String(
                        in.readAllBytes(), StandardCharsets.UTF_8);
                return connection.getResponseCode() == 200
                        && response.equals("tls-ok");
            }
        } catch (IOException refused) {
            return false;
        } finally {
            connection.disconnect();
        }
    }

    static void reply(com.sun.net.httpserver.HttpExchange exchange)
            throws IOException {
        try (exchange) {
            byte[] payload = "tls-ok".getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
            exchange.sendResponseHeaders(200, payload.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(payload);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: server.p12 trust.p12 store-password");
        }
        char[] password = args[2].toCharArray();

        SSLContext originalGlobal = SSLContext.getDefault();
        SSLSocketFactory originalHttpsFactory =
                HttpsURLConnection.getDefaultSSLSocketFactory();
        HostnameVerifier originalVerifier =
                HttpsURLConnection.getDefaultHostnameVerifier();

        ExecutorService workers = Executors.newFixedThreadPool(4);
        HttpsServer server = null;
        try {
            KeyStore serverStore = load(Path.of(args[0]), password);
            KeyStore trustedStore = load(Path.of(args[1]), password);
            KeyStore emptyStore = KeyStore.getInstance("PKCS12");
            emptyStore.load(null, password);

            SSLContext trusted = clientContext(trustedStore);
            SSLContext untrusted = clientContext(emptyStore);
            SSLContext serverTls = serverContext(serverStore, password);
            check("separate-sslcontexts-created",
                    trusted != untrusted && serverTls != trusted);
            check("contexts-use-tls-protocol",
                    "TLS".equals(trusted.getProtocol())
                    && "TLS".equals(untrusted.getProtocol()));
            check("truststore-has-imported-certificate",
                    trustedStore.getCertificate("trusted-demo") != null);
            check("empty-truststore-has-no-aliases",
                    !emptyStore.aliases().hasMoreElements());

            server = HttpsServer.create(new InetSocketAddress(
                    InetAddress.getByName("127.0.0.1"), 0), 16);
            server.setHttpsConfigurator(new HttpsConfigurator(serverTls));
            server.createContext("/probe",
                    SSLContextGlobalImpactDemo::reply);
            server.setExecutor(workers);
            server.start();
            int port = server.getAddress().getPort();
            URI target = URI.create(
                    "https://127.0.0.1:" + port + "/probe");
            URL targetUrl = target.toURL();

            check("https-server-loopback-ephemeral",
                    server.getAddress().getAddress().isLoopbackAddress()
                    && port > 0);
            check("https-server-uses-explicit-context",
                    server.getHttpsConfigurator().getSSLContext()
                            == serverTls);

            SSLContext.setDefault(untrusted);
            check("global-default-is-now-untrusted",
                    SSLContext.getDefault() == untrusted);

            HttpClient older = httpClient(null);
            HttpClient fixedTrusted = httpClient(trusted);
            HttpClient fixedUntrusted = httpClient(untrusted);
            check("old-client-captures-initial-global-default",
                    older.sslContext() == untrusted);
            check("explicit-trusted-client-uses-own-context",
                    fixedTrusted.sslContext() == trusted);
            check("explicit-untrusted-client-uses-own-context",
                    fixedUntrusted.sslContext() == untrusted);
            check("old-client-rejects-self-signed-server",
                    !getOk(older, target));
            check("explicit-trusted-client-connects-over-tls",
                    getOk(fixedTrusted, target));
            check("explicit-untrusted-client-rejects",
                    !getOk(fixedUntrusted, target));

            HttpsURLConnection oldConnection =
                    urlConnection(targetUrl);
            check("old-httpsurlconnection-inherits-old-static-factory",
                    oldConnection.getSSLSocketFactory()
                            == originalHttpsFactory);

            SSLContext.setDefault(trusted);
            check("global-default-points-to-trusted",
                    SSLContext.getDefault() == trusted);

            AtomicBoolean seesProcessDefault = new AtomicBoolean(false);
            Thread thread = new Thread(() -> {
                try {
                    seesProcessDefault.set(
                            SSLContext.getDefault() == trusted);
                } catch (Exception error) {
                    throw new AssertionError(error);
                }
            });
            thread.start();
            thread.join();
            check("another-thread-sees-same-global",
                    seesProcessDefault.get());

            HttpClient newer = httpClient(null);
            check("new-client-captures-updated-global-default",
                    newer.sslContext() == trusted);
            check("new-default-client-connects",
                    getOk(newer, target));
            check("old-client-retains-old-context",
                    older.sslContext() == untrusted);
            check("old-client-still-rejects",
                    !getOk(older, target));
            check("explicit-untrusted-not-changed",
                    !getOk(fixedUntrusted, target));
            check("explicit-trusted-not-changed",
                    getOk(fixedTrusted, target));

            check("httpsurlconnection-static-factory-not-overwritten",
                    HttpsURLConnection.getDefaultSSLSocketFactory()
                            == originalHttpsFactory);
            check("existing-connection-still-has-old-factory",
                    oldConnection.getSSLSocketFactory()
                            == originalHttpsFactory);
            check("old-httpsurlconnection-still-rejects",
                    !urlOk(oldConnection));

            SSLSocketFactory approvedFactory =
                    trusted.getSocketFactory();
            HttpsURLConnection.setDefaultSSLSocketFactory(approvedFactory);
            check("httpsurlconnection-global-factory-is-new",
                    HttpsURLConnection.getDefaultSSLSocketFactory()
                            == approvedFactory);
            HttpsURLConnection newConnection =
                    urlConnection(targetUrl);
            check("new-httpsurlconnection-inherits-approved-factory",
                    newConnection.getSSLSocketFactory()
                            == approvedFactory);
            check("new-httpsurlconnection-tls-success",
                    urlOk(newConnection));

            HttpsURLConnection perInstance =
                    urlConnection(targetUrl);
            perInstance.setSSLSocketFactory(
                    untrusted.getSocketFactory());
            check("per-instance-ssl-factory-overrides-static-default",
                    !urlOk(perInstance));

            HttpsURLConnection manualOverride =
                    urlConnection(targetUrl);
            manualOverride.setSSLSocketFactory(approvedFactory);
            check("per-instance-trusted-override-success",
                    urlOk(manualOverride));
            check("hostname-verifier-still-original",
                    HttpsURLConnection.getDefaultHostnameVerifier()
                            == originalVerifier);

            SSLContext.setDefault(untrusted);
            check("global-default-can-be-restored-to-other-context",
                    SSLContext.getDefault() == untrusted);
            check("built-client-still-has-trusted-context",
                    newer.sslContext() == trusted);
            check("built-client-works-after-global-changes-again",
                    getOk(newer, target));
            check("new-client-after-revert-uses-untrusted",
                    httpClient(null).sslContext() == untrusted);
            check("httpsurlconnection-separate-default-persists",
                    HttpsURLConnection.getDefaultSSLSocketFactory()
                            == approvedFactory);
            check("reject-null-sslcontext",
                    rejectsNullDefault());

            System.out.println("passed=" + passed);
        } finally {
            // Restore BOTH independently global defaults.
            HttpsURLConnection.setDefaultSSLSocketFactory(
                    originalHttpsFactory);
            SSLContext.setDefault(originalGlobal);
            if (server != null) server.stop(1);
            workers.shutdownNow();
        }
        check("global-sslcontext-restored",
                SSLContext.getDefault() == originalGlobal);
        check("global-https-factory-restored",
                HttpsURLConnection.getDefaultSSLSocketFactory()
                        == originalHttpsFactory);
        check("global-hostname-verifier-unchanged",
                HttpsURLConnection.getDefaultHostnameVerifier()
                        == originalVerifier);
        System.out.println("totalPassed=" + passed);
    }

    static boolean rejectsNullDefault() {
        try {
            SSLContext.setDefault(null);
            return false;
        } catch (NullPointerException expected) {
            return true;
        }
    }
}
```

### 12.2. Compilation and Execution

In a folder containing `SSLContextGlobalImpactDemo.java`, `server.p12`, and `trusted.p12`, using JDK 17+:

```bash
javac --release 17 --add-modules jdk.httpserver -encoding UTF-8 SSLContextGlobalImpactDemo.java
java --add-modules jdk.httpserver SSLContextGlobalImpactDemo server.p12 trusted.p12 fixture-only-changeit123
```

`jdk.httpserver` provides the local `HttpsServer` for testing; `java.net.http` provides the HTTP client; `javax.net.ssl` resides in `java.base`. With a named module, you can declare:

```java
module example.tls {
    requires jdk.httpserver;
    requires java.net.http;
}
```

The `module-info.java` snippet above cannot run standalone and the fixture source is not placed in a named package; if migrating to JPMS, adjust the package/build layout accordingly. The current program runs conveniently via classpath for testing and uses no libraries outside the JDK.

**Test prerequisite:** The OS must allow binding a localhost TCP port. If a sandbox environment blocks loopback sockets, the test cannot run; that is an environment restriction, not evidence that Java TLS methods do not work.

### 12.3. Stdout Verified with OpenJDK 24

```text
PASS separate-sslcontexts-created
PASS contexts-use-tls-protocol
PASS truststore-has-imported-certificate
PASS empty-truststore-has-no-aliases
PASS https-server-loopback-ephemeral
PASS https-server-uses-explicit-context
PASS global-default-is-now-untrusted
PASS old-client-captures-initial-global-default
PASS explicit-trusted-client-uses-own-context
PASS explicit-untrusted-client-uses-own-context
PASS old-client-rejects-self-signed-server
PASS explicit-trusted-client-connects-over-tls
PASS explicit-untrusted-client-rejects
PASS old-httpsurlconnection-inherits-old-static-factory
PASS global-default-points-to-trusted
PASS another-thread-sees-same-global
PASS new-client-captures-updated-global-default
PASS new-default-client-connects
PASS old-client-retains-old-context
PASS old-client-still-rejects
PASS explicit-untrusted-not-changed
PASS explicit-trusted-not-changed
PASS httpsurlconnection-static-factory-not-overwritten
PASS existing-connection-still-has-old-factory
PASS old-httpsurlconnection-still-rejects
PASS httpsurlconnection-global-factory-is-new
PASS new-httpsurlconnection-inherits-approved-factory
PASS new-httpsurlconnection-tls-success
PASS per-instance-ssl-factory-overrides-static-default
PASS per-instance-trusted-override-success
PASS hostname-verifier-still-original
PASS global-default-can-be-restored-to-other-context
PASS built-client-still-has-trusted-context
PASS built-client-works-after-global-changes-again
PASS new-client-after-revert-uses-untrusted
PASS httpsurlconnection-separate-default-persists
PASS reject-null-sslcontext
passed=37
PASS global-sslcontext-restored
PASS global-https-factory-restored
PASS global-hostname-verifier-unchanged
totalPassed=40
```

**QA result:** `javac --release 17 --add-modules jdk.httpserver` on OpenJDK 24 PASS. Running real TLS with `HttpsServer` and clients over loopback achieved **40/40 assertions PASS**. Negative checks confirmed clients lacking the trusted certificate were rejected rather than bypassing validation. All globals were restored in `finally` before the program exited.

### 12.4. Interpreting the Test Groups

| Group | Representative Assertions | Conclusion |
| --- | --- | --- |
| Separate configs | `separate-sslcontexts-created` | Trusted, untrusted, and server contexts are distinct objects |
| PKCS12 truststore | `truststore-has-imported-certificate` | Trust is explicitly provisioned, not trust-all |
| Real HTTPS | `https-server-loopback-ephemeral` | Local TLS server with valid certificate for localhost IP |
| Initial global default | `global-default-is-now-untrusted` | `setDefault` changes `getDefault` reference |
| Old HttpClient | `old-client-captures-initial-global-default` | Client captures default at construction |
| Explicit HTTP client | `explicit-trusted-client-uses-own-context` | Builder enables isolation |
| Negative handshake | `old-client-rejects-self-signed-server` | Empty truststore rejects test certificate |
| Positive handshake | `explicit-trusted-client-connects-over-tls` | Truststore containing certificate allows TLS handshake |
| Cross-thread | `another-thread-sees-same-global` | Default `SSLContext` is JVM-wide |
| New client | `new-client-captures-updated-global-default` | New default affects new client |
| Old client after change | `old-client-still-rejects` | Not retroactive |
| URLConnection static | `httpsurlconnection-static-factory-not-overwritten` | `SSLContext.setDefault` does not set class default factory on tested runtime |
| URLConnection snapshot | `existing-connection-still-has-old-factory` | Old instance retains factory from creation time |
| URLConnection new | `new-httpsurlconnection-inherits-approved-factory` | New instance inherits configured static factory |
| Per-instance override | `per-instance-ssl-factory-overrides-static-default` | One connection can use its own factory |
| Hostname identity | `hostname-verifier-still-original` | Hostname check is not disabled |
| Revert global | `built-client-works-after-global-changes-again` | Already-built `HttpClient` retains its earlier context |
| Cleanup | `global-sslcontext-restored`, `global-https-factory-restored` | Restores global references to initial values |

**Limitations to state clearly:** The test ran on **OpenJDK 24**. It confirms the specific behavior of built-in providers on this runtime and the public contracts published in Java SE 26. It does not guarantee every third-party JSSE/HTTP library shares identical implementation-specific caching. Passing 40/40 also does not prove a production system meets every TLS policy/PKI compliance requirement.

## 13. Does Changing the Default SSLContext Change Certificate Validation Immediately?

Let us ask the specific question:

### Case A: Client Built Before the Change

- The client holds the old `SSLContext`.
- A new `SSLContext.setDefault` does not swap the reference inside the client.
- When the client opens a new TLS connection, it continues using its own context per contract.
- Tests show the old client still rejects the self-signed certificate even after the global default changes to a truststore that accepts it.

### Case B: Client Built After the Change

- No explicit `SSLContext` passed.
- Per Java SE 26 `HttpClient` docs, the client reads the default at construction.
- If the global at that instant is the context trusting the test cert, the handshake can succeed.
- If the global is changed again before the next build, the subsequent client picks up the new default as of its construction time.

### Case C: Client with Explicit Context

- Independent of how the global default changes.
- Trusted explicit client always succeeds against the test server (as long as the endpoint/server is running).
- Untrusted explicit client always rejects that certificate.
- This is how tenant/partner isolation is guaranteed.

### Case D: `HttpsURLConnection`

- Relies on its **own static default `SSLSocketFactory`**, captured at instance creation, not simply equivalent to `SSLContext.getDefault` on every request.
- Use `HttpsURLConnection.setDefaultSSLSocketFactory(...)` when intentionally changing the class default for new instances; however, this remains a global change.
- Use `connection.setSSLSocketFactory(...)` to affect only a specific connection.
- Keep the standard hostname verifier.

### Case E: Already-Open Connections

- You cannot "change the peer certificate trust decision mid-TLS-session" merely because a global reference changed.
- If an application must revoke trust immediately, close/drain old sessions and lifecycles per security policy rather than just calling `setDefault`.

## 14. What to Verify Before Changing the Default in a Project

### 14.1. Map All Consumers

Search **source code you own** for:
- `SSLContext.getDefault()` / `setDefault(...)`.
- `SSLContext.getInstance(...)` and `init(...)`.
- `HttpClient.newHttpClient()` / `HttpClient.newBuilder()`.
- `Builder.sslContext(...)`.
- `HttpsURLConnection.setDefaultSSLSocketFactory(...)`.
- `HttpsURLConnection.setSSLSocketFactory(...)`.
- `SSLSocketFactory.getDefault()`.
- `HttpsURLConnection.setDefaultHostnameVerifier(...)`.
- Framework-specific TLS factories/connection pools.

Do not arbitrarily inspect or modify dependency internals outside your design boundary. When using Spring, Apache HttpClient, Netty, gRPC, or partner SDKs, check **documentation for your exact version** on how `SSLContext`/trust managers are supplied. Never assume all of them follow the JVM default.

### 14.2. Check Client Creation Timing

Operational questions:
- Is the client a singleton created at startup?
- Is it created lazily on the first request?
- Is dependency injection used?
- Are connection pools or TLS session caches present?
- Is there key rotation or truststore reloading?
- Are multiple tenants hosted in the same JVM?
- Can old clients be closed/drained on your JDK/runtime?

Only when you know when each consumer captures configuration can you assess blast radius.

### 14.3. Multiple Sources of TLS Configuration Exist

Every runtime can be influenced by:
- JVM security properties and system properties.
- Default `SSLContext`.
- `HttpsURLConnection`'s default `SSLSocketFactory`.
- Per-instance/per-client context/factory.
- `SSLParameters`.
- Protocol/cipher allowlists and disabled algorithms.
- Truststore/certificate lifecycle.
- TLS session caches and reuse.
- Server-specific `SSLContext`, key managers, mTLS config.
- Framework-specific configuration.

One `setDefault` call modifies only **one** of those configuration layers.

## 15. Safer Truststore Rollout Than Global Mutation

A plan for a service with multiple HTTPS clients:

1. **Provision** approved certificates/CAs into the service/partner's dedicated truststore.
2. **Load** trusted material with `KeyStore` from an organization-controlled configuration path.
3. **Init** a new `TrustManagerFactory` and `SSLContext`.
4. **Test** the explicit client against an authorized staging/localhost or integration environment.
5. **Build** a new `HttpClient` via `Builder.sslContext(newContext)`.
6. **Switch** the specific service/partner dependency/reference at a safe point.
7. **Drain** old requests/connections and close the client where API/runtime supports; restart if needed.
8. **Observe** handshake failures, certificate expiry, wrong hostname, and response latency.
9. **Rollback** by configuration version, not by arbitrary `setDefault` in the request path.
10. **Audit** who changed trust policy, which files were read, and the scope of affected customers.

If the entire JVM genuinely has a single TLS policy and you control all consumers, configuring the default at **startup before creating clients** may be justified. Even then, check `HttpsURLConnection` static factory/lifecycle and third-party libraries separately rather than treating the default as a magic mechanism that synchronizes every library.

### 15.1. When Is a Restart Needed?

For sensitive trust changes:
- Many old clients may retain the old `SSLContext`.
- Static factories/class caches may hold references.
- Already-handshaked TLS connections may remain alive.
- A framework may not support safe reloading.

When there is no way to audit and swap every consumer, a **rolling restart** with updated startup config is often easier to prove safe than a process-wide default "hot swap". This is an architectural recommendation, not a requirement of the `SSLContext` API.

### 15.2. Difference Between Rolling Back a Reference and Rolling Back All Effects

```java
SSLContext original = SSLContext.getDefault();
try {
    SSLContext.setDefault(testContext);
    // Test code.
} finally {
    SSLContext.setDefault(original);
}
```

This pattern restores only the **current global reference**. It does not:
- Remove clients already built with `testContext`.
- Close TLS sessions opened during the test.
- Restore state in libraries that cached the new default.
- Prevent another thread from capturing the test context before `finally` runs.
- Guarantee no third-party code changed the default in between.

Hence **use this only in an isolated test JVM**, never to switch tenant contexts on a server handling live traffic. The fixture also restores `HttpsURLConnection`'s class static default factory separately.

## 16. Common Mistakes to Avoid

**1. Calling `SSLContext.setDefault(custom)` so one HTTP request uses a private CA.**  
This is a JVM-wide global mutation, not per-request configuration.

**2. Thinking `setDefault` updates every previously created HTTPS client.**  
False. `HttpClient` captures the default at construction and keeps its own context.

**3. Thinking changing the global immediately forces all TLS sessions to re-handshake.**  
False. Old sessions/connections do not automatically swap.

**4. Thinking `SSLContext.getInstance("TLS")` changes the default.**  
No; you must initialize it and pass it explicitly or deliberately call `setDefault`.

**5. Calling `SSLContext.setDefault(null)` to reset.**  
Throws `NullPointerException` per Java SE 26 API.

**6. Passing an uninitialized context to `setDefault`.**  
The Javadoc requires the context passed to be immediately usable.

**7. Assuming `HttpsURLConnection` always uses the latest `SSLContext.getDefault()`.**  
It has its own static default `SSLSocketFactory` inherited at instance creation.

**8. Confusing `SSLContext.setDefault` with `HttpsURLConnection.setDefaultSSLSocketFactory`.**  
They are two distinct globals and are not interchangeable.

**9. Changing `HttpsURLConnection.setDefaultSSLSocketFactory` and expecting existing connections to switch.**  
No. Existing instances retain the factory they captured, unless overridden per-instance before connect.

**10. Disabling hostname verification with an always-true verifier.**  
This is a severe security vulnerability.

**11. Writing a `TrustManager` with an empty `checkServerTrusted`.**  
Eliminates peer certificate verification, especially dangerous if set as the JVM-wide default.

**12. Putting production truststore passwords directly on the CLI/in logs.**  
Can leak via process listings/shell history/CI logs.

**13. Setting `javax.net.ssl.trustStore` via `System.setProperty` and expecting old clients to hot-reload.**  
Not guaranteed; caches/default managers may already have been created.

**14. Trusting a non-existent truststore path to fall back safely as you intend.**  
The JDK reference implementation has its own rules and may end up using no truststore; verify and fail closed.

**15. Using one global trust policy for multiple tenants with independent requirements.**  
Leads to trust leakage/tenant confusion.

**16. `setDefault(trustA)`, creating client A, then `setDefault(trustB)` across different requests.**  
Races with other threads creating clients in the same JVM.

**17. Assuming `finally` restoring the default leaves zero side effects.**  
Already-created clients, sockets, and caches persist.

**18. Ignoring connection pooling when updating policy.**  
A client reuses open connections without handshaking again.

**19. Never testing a real TLS handshake, only comparing objects.**  
Must test trusted/untrusted certs and hostname validation.

**20. Self-signing a cert and accepting all self-signed certs in production.**  
Wrong. Trust only specific certificates/CAs from controlled trust sources.

**21. Using a test certificate with CN but missing a SAN for the connected IP.**  
Handshake fails due to endpoint identity mismatch; the fixture includes SAN IP `127.0.0.1`.

**22. Confusing `TrustManagerFactory` with `KeyManagerFactory`.**  
One decides peer trust, the other chooses your own private-key identity.

**23. Thinking `SSLContext.getDefault()` re-reads `cacerts` on every call.**  
No. The Javadoc describes the default object as created/cached on first call.

**24. Failing to realize JSSE providers can differ.**  
Provider-specific initialization/caching must be tested on the deployment runtime.

**25. Enabling weak TLS protocols to work around a certificate error.**  
Wrong layer and weakens security. Inspect trust, SAN, and TLS policy deliberately.

**26. Omitting timeouts and request limits in TLS integration tests.**  
Easily produces hanging tests. The fixture uses short connect/read/request timeouts.

**27. Running a global-mutating fixture inside a live application server.**  
Run tests only in a separate JVM isolated from live traffic.

**28. Assuming a TLS server is always affected by changing the default client context.**  
`HttpsServer` can be given its own `HttpsConfigurator(explicitContext)`.

**29. Failing to manage old clients during rotation.**  
Old clients retain old trust contexts and can reuse connections.

**30. Failing to record Java and provider versions in incidents.**  
Caching/protocol differences cannot be fully explained without runtime metadata.

**31. Treating `SSLSocketFactory.getDefault()` and `SSLContext.getDefault()` as the same call.**  
The factory has its own provider/default/caching behavior; do not assume it updates after a global swap.

**32. Using the "setDefault at request start, restore at request end" recipe to isolate tenants.**  
Static globals have no request scope; concurrency breaks the assumption.

## 17. Code Review and Operations Checklist

- [ ] Clearly defined who owns truststores, certificate pins, and TLS policy.
- [ ] Determined exactly when HTTP/TLS libraries read defaults.
- [ ] Global default is never mutated to serve one request or one tenant.
- [ ] Prefer `HttpClient.Builder.sslContext(context)` for clients needing custom trust.
- [ ] Use `HttpsURLConnection.setSSLSocketFactory(factory)` per-instance when needed.
- [ ] Standard hostname verification preserved; no trust-all used.
- [ ] Distinguished `SSLContext.setDefault` from static `HttpsURLConnection` defaults.
- [ ] Checked both default `SSLSocketFactory` and default `HostnameVerifier` when investigating.
- [ ] Tested clients built before and after global changes.
- [ ] Tested explicit contexts unaffected by global changes.
- [ ] Tested TLS handshakes with trusted and untrusted certs.
- [ ] Tested certificates with SAN matching target DNS/IP.
- [ ] Controlled connection pools/TLS session caches and old-client lifecycles.
- [ ] Rollover/revocation/expiry policies defined for certs and trust anchors.
- [ ] `System.setProperty(...)` not relied upon as a comprehensive runtime reload mechanism.
- [ ] Production passwords not passed on command lines.
- [ ] Metrics for handshake failures, TLS protocol/cipher allowlists, and safe diagnostics in place.
- [ ] Rolling restart/rollback strategy defined where hot reload cannot be proven.
- [ ] Cross-tenant globals avoided; concurrency races verified.
- [ ] Test HTTPS server and executor created/closed with proper lifecycle.
- [ ] Tested in a JVM separate from production.
- [ ] Verified against Java SE 26 docs and actual target runtime.
- [ ] Fixture private keys/real certificate passwords never stored in git or telemetry.

## 18. Review Questions

**1. What is the scope of `SSLContext.setDefault(ctx)`?**  
One JVM/process, for consumers reading the default from that point onward.

**2. Does it change every already-created `HttpClient`?**  
No. Java SE 26 `HttpClient` captures system defaults at construction.

**3. Does a new client created after `setDefault` pick up the new context?**  
If no explicit context is set, a new `HttpClient` uses the default as of build time.

**4. Is a client using `Builder.sslContext(custom)` affected by a global swap?**  
Not automatically; it keeps its explicit context.

**5. Does `SSLContext.getInstance("TLS")` also change the default?**  
No. It creates a separate new context.

**6. What does `SSLContext.getDefault()` do on first call when `setDefault` has not been called?**  
Retrieves `SSLContext.getInstance("Default")`, caches it, and returns an already-usable default context.

**7. Can `SSLContext.setDefault(null)` be called to reset?**  
No. Throws `NullPointerException`.

**8. What state must a new default context be in?**  
Ready for use, already initialized if needed.

**9. When does `HttpsURLConnection` capture its socket factory?**  
Inherits the static default factory at instance creation; can be overridden before connect.

**10. Are `HttpsURLConnection.setDefaultSSLSocketFactory` and `SSLContext.setDefault` the same?**  
No. Two independent global settings.

**11. Does changing the global `SSLContext` force an old `HttpsURLConnection` to use the new factory?**  
No.

**12. How do you change TLS for only one `HttpsURLConnection`?**  
Call `connection.setSSLSocketFactory(...)` before connecting.

**13. Should hostname verification be disabled for self-signed certificates?**  
No. Use a certificate with a valid SAN and an approved truststore.

**14. Where do `TrustManager` and `KeyManager` differ?**  
`TrustManager` evaluates the peer; `KeyManager` supplies our own private key/certificate identity.

**15. Why is `javax.net.ssl.trustStore` not a reliable runtime hot-reload switch?**  
Default contexts/trust managers/clients may already be created and cached.

**16. Why can an old client still work after the global default changes back?**  
It retains its `SSLContext` and may retain its own TLS connections/sessions.

**17. What risk comes from passing a trust-all manager to the global default?**  
It can cause all new consumers relying on the global default to accept forged certificates.

**18. Why does the localhost test need a SAN for `127.0.0.1`?**  
So endpoint identity checking validates against the IP URI without disabling the verifier.

**19. Does the demo call external hosts on the Internet?**  
No. It only starts an HTTPS server on `127.0.0.1` and creates a temporary local truststore.

**20. Why should global-default tests run in a separate JVM?**  
Because global mutations and caches can affect other threads/clients; restoring references does not erase all side effects.

**21. Does changing the global default change an explicit server `SSLContext`?**  
No. `HttpsConfigurator(serverContext)` retains the supplied configuration.

**22. When a trust anchor is revoked, is calling `setDefault` enough?**  
No. Clients, old sessions/connections, and possibly rolling restarts must be handled.

**23. Does 40/40 PASS prove every TLS library behaves identically?**  
No. It confirms JDK APIs, the OpenJDK 24 runtime, and the executed tests; integration tests are needed for other runtimes/providers/frameworks.

## 19. Official Java SE 26 Documentation

- [Java SE 26 — `SSLContext`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLContext.html): `getDefault`/`setDefault`, initialization, socket factories, and `SSLParameters`.
- [Java SE 26 — `HttpClient`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): immutable client, system defaults captured at construction, old clients unchanged on `setDefault`, lifecycle APIs since JDK 21.
- [Java SE 26 — `HttpClient.Builder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): per-client `sslContext` and `sslParameters`.
- [Java SE 26 — `HttpsURLConnection`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/HttpsURLConnection.html): class default `SSLSocketFactory`/`HostnameVerifier` and per-instance overrides.
- [Java SE 26 — `SSLSocketFactory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSocketFactory.html): `getDefault` factory, provider details, and TLS socket creation.
- [Java SE 26 — `TrustManagerFactory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): creating trust managers from a truststore.
- [Java SE 26 — `KeyManagerFactory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html): creating key managers from key entries.
- [Java SE 26 — `KeyStore`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyStore.html): storing and accessing keys/certificates.
- [Java SE 26 — `HttpsServer`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsServer.html): simple JDK HTTPS server.
- [Java SE 26 — `HttpsConfigurator`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsConfigurator.html): explicit `SSLContext` for `HttpsServer`.
- [Oracle Security Developer's Guide (2026) — Customizing JSSE](https://docs.oracle.com/en/java/javase/26/security/security-developer-guide.pdf): default key/trust stores, security properties, provider-specific defaults.
- [Java SE 26 — `SSLParameters`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html): TLS protocol/cipher/endpoint-identification parameters.

**Conclusion:** `SSLContext.setDefault` is a **shared configuration change within the JVM**. It can cause **newly created** clients to inherit a new trust policy, but does not automatically update already-created clients/sockets and does not automatically change `HttpsURLConnection`'s separate static defaults. To guarantee isolation, security, testability, and rotation, create an `SSLContext` initialized with the right truststore and **pass it explicitly to the specific HTTP client or HTTPS server**. Use the global default only intentionally at startup after mapping all consumers; never use global mutation as a mechanism to switch TLS in the request path.
