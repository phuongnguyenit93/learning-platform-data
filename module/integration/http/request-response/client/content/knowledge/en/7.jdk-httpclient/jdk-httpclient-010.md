# Configuring SSLContext, SSLParameters, and Executor

An integration application calls a partner API over HTTPS. In development, JDK `HttpClient` connects successfully; in staging, `SSLHandshakeException` occurs because an internal CA is not yet trusted. After configuring the truststore, the application is rejected again because the partner requires a **client certificate (mTLS)**. Under increased load, `sendAsync(...)` calls also slow down abnormally because the executor is occupied by heavy work. These three issues have different causes, even though all surface while using the same HTTP client.

This lesson belongs to the **JDK HttpClient** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The scope is designing reliable HTTP clients for service integration applications: URIs, headers, methods and responses, authentication, timeouts, retries, connection management, error handling, observability, and testing abnormal network scenarios. The focus here is intentionally configuring **`SSLContext`, `SSLParameters`, and `Executor`** on `java.net.http.HttpClient` (available since Java 11).

## 1. Three Components Solve Three Problem Groups

| Component | Primary Function | Configuration Example | Not Responsible For |
| --- | --- | --- | --- |
| **`SSLContext`** | Source of TLS configuration: trust managers to verify server certificates, key managers to provide client identity for mTLS, cryptographic randomness source | `HttpClient.Builder.sslContext(context)` | HTTP status, OAuth tokens, JSON parsing, business retries |
| **`SSLParameters`** | TLS connection policies/parameters: protocols, cipher suites, endpoint identification algorithm, and certain TLS options | `HttpClient.Builder.sslParameters(params)` | Reading certificate files, creating trust managers, allocating threads |
| **`Executor`** | Executes certain asynchronous/auxiliary tasks inside the HTTP client | `HttpClient.Builder.executor(executor)` | Deciding trusted CAs, replacing timeouts, sizing connection pools by thread count |

Relationships among classes:

```mermaid
flowchart LR
    A["Application code<br/>HttpRequest + send/sendAsync"] --> H["JDK HttpClient"]
    SC["SSLContext<br/>KeyManager + TrustManager"] --> H
    SP["SSLParameters<br/>TLS policy"] --> H
    EX["Executor<br/>asynchronous work"] --> H
    H --> N["TLS / HTTP connection"]
    N --> S["Partner API"]
```

**Core Point:** TLS protects and authenticates the **connection channel**, whereas headers like `Authorization: Bearer ...` handle authentication/authorization at the **HTTP/API layer** if the contract requires it. A valid TLS connection does not prove the user is authorized to read or modify every resource.

## 2. Common Case: Using the JDK's Default TLS

If the partner uses a TLS certificate trusted by a CA in Java's default truststore and **does not require a client certificate**, you usually do not need to build a custom `SSLContext`:

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .version(HttpClient.Version.HTTP_2)
    .build();
```

When `sslContext(...)` is omitted, `HttpClient` uses the JDK environment's default TLS context. The client performs certificate chain and HTTPS hostname verification via the JDK's built-in mechanisms. `HTTP_2` here is a **preferred version**, not a guarantee the server will use HTTP/2; negotiation or fallback can happen based on both sides' capabilities and configuration.

Start with the default configuration if it meets requirements, as it inherits JDK security updates and avoids maintaining custom CAs/cipher suites unnecessarily.

**What NOT to do just to "make it work":** replace the trust manager with logic accepting every certificate, disable hostname verification, re-enable legacy TLS, or set global JSSE properties just to fix one partner connection. These shortcuts defeat server verification and can compromise other connections in the same application.

## 3. `SSLContext`: Truststore, Keystore, and mTLS

`SSLContext` configures the TLS protocol in Java. For an HTTPS HTTP client, the two most important manager types are:

- **`TrustManager`:** decides whether to trust the certificate chain presented by **the server**. Usually created via `TrustManagerFactory` from a truststore holding trusted CAs/certificates.
- **`KeyManager`:** selects **the client's** certificate and private key to present when the server requests client authentication. Usually created via `KeyManagerFactory` from a keystore holding the private key and client certificate chain.

`KeyStore` is Java's key/certificate container type; the same class can hold multiple entry types. **Whether a file acts as a truststore or keystore depends on how it is passed into TrustManagerFactory or KeyManagerFactory**, not merely its filename.

### 3.1. Distinguishing One-Way HTTPS from mTLS

```mermaid
sequenceDiagram
    participant C as JDK HttpClient
    participant S as API server
    C->>S: Open TLS, ClientHello
    S-->>C: Server certificate + CA chain
    Note over C: TrustManager verifies chain<br/>and hostname must match
    opt Server requires mTLS
        S-->>C: CertificateRequest
        C->>S: Client certificate and proof of key possession
        Note over S: Server verifies client certificate<br/>and maps identity/permissions
    end
    C->>S: HTTP request over TLS channel
    S-->>C: HTTP response
```

With standard HTTPS, the client verifies the server's certificate. With **mutual TLS (mTLS)**, the server also requires the client to prove its identity with a certificate/private key; `KeyManager` must be configured. Attaching a client keystore **does not guarantee** the server will accept it: the certificate could be expired, have the wrong CA/EKU, be revoked, or lack mapping to a partner account.

A partner can require **both mTLS and a Bearer token**. These two mechanisms serve different purposes and must be implemented according to the contract.

### 3.2. Example Creating `SSLContext` from PKCS#12

The following Java 11+ example allows:

1. Using a **dedicated truststore** in PKCS#12 format when the partner uses an internal CA.
2. Falling back to JSSE's **default trust anchors** when no truststore path is passed.
3. Optionally loading a PKCS#12 client keystore when mTLS is needed.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManager;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class PartnerTls {
    private PartnerTls() {}

    public static SSLContext createContext(
            Path trustStorePath, char[] trustStorePassword,
            Path clientKeyStorePath, char[] clientStorePassword,
            char[] clientKeyPassword)
            throws GeneralSecurityException, IOException {

        TrustManagerFactory trustFactory = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());

        // If trustStorePath == null, JSSE uses default trust anchors.
        KeyStore trustedCAs = trustStorePath == null
            ? null : loadPkcs12(trustStorePath, trustStorePassword);
        trustFactory.init(trustedCAs);

        KeyManager[] keyManagers = null;
        if (clientKeyStorePath != null) {
            KeyStore clientKeys = loadPkcs12(
                clientKeyStorePath, clientStorePassword);

            KeyManagerFactory keyFactory = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
            keyFactory.init(clientKeys, clientKeyPassword);
            keyManagers = keyFactory.getKeyManagers();
        }

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
            keyManagers,
            trustFactory.getTrustManagers(),
            new SecureRandom());
        return context;
    }

    private static KeyStore loadPkcs12(Path path, char[] password)
            throws GeneralSecurityException, IOException {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(path)) {
            store.load(input, password);
        }
        return store;
    }
}
```

In the example, paths and passwords **are supplied from application-managed configuration/secrets**; never hardcode credentials or commit keystores containing private keys into repositories. Using `char[]` avoids retaining passwords inside immutable string literals; protecting and clearing sensitive data must still follow the system's security architecture.

#### Four Ways to Call the Helper per TLS Contract

| Scenario | Truststore Parameter | Client Keystore Parameter | Meaning |
| --- | --- | --- | --- |
| Server uses JDK-trusted CA; client needs no mTLS | `null` | `null` | Verify server cert against default trust |
| Server uses private CA | Truststore file + password | `null` | Trust only anchors from the custom store |
| mTLS with server using default CA | `null` | Client keystore + password | Present certificate when server requests it |
| mTLS with private CA | Custom truststore | Client keystore | Client verifies server and server verifies client |

**Trust-scope warning:** `TrustManagerFactory.init(customKeyStore)` uses trust anchors from the supplied store; it **does not automatically merge** all public CAs from the JDK. If an API needs both internal CAs and public CAs, design an approved trust store or trust manager logic covering both. Never build a "composite trust manager" that catches exceptions and accepts certificates unconditionally.

In a multi-partner application, pass `SSLContext` into **the specific HttpClient dedicated to that partner**, rather than calling `SSLContext.setDefault(...)` and accidentally altering trust for the entire process.

### 3.3. Certificate Files and Formats

| Artifact | Typical Content | Role in Sample Code |
| --- | --- | --- |
| Truststore `partner-trust.p12` | Root/intermediate CAs the client chooses to trust | `TrustManagerFactory` |
| Keystore `partner-client.p12` | Client application's private key + certificate chain | `KeyManagerFactory` |
| PEM certificate `.crt` | Public certificate, **no private key** | Must be imported/converted appropriately before using with PKCS#12 example |
| PKCS#12 `.p12`/`.pfx` | Can contain both private keys and certificates; depends on how generated | `KeyStore.getInstance("PKCS12")` |

Never confuse **the CA the client uses to verify the server** with **the client certificate presented to the server**. Putting only the client certificate into a truststore does not give Java a private key to perform mTLS.

## 4. `SSLParameters`: Controlling TLS Policies

`SSLParameters` describes TLS session parameters. In common cases, **leaving defaults** keeps pace with JDK security updates. If security teams or partners require specific protocol/cipher lists, verify they are supported by the provider/JDK and are not weaker than current policy.

Illustrative example:

```java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;

SSLContext context = SSLContext.getDefault();
SSLParameters parameters = context.getDefaultSSLParameters();

// Set explicitly only when operational/security requirements are verified.
parameters.setProtocols(new String[] { "TLSv1.3", "TLSv1.2" });

// Expresses intent to enforce HTTPS endpoint name identification.
parameters.setEndpointIdentificationAlgorithm("HTTPS");
```

This is a syntax illustration, not a claim that every TLS provider supports both protocols in every environment. When applying restrictive policies, compare against `context.getSupportedSSLParameters()`, check JDK security policies, and test real handshakes. Never re-enable `SSLv3`, `TLSv1`, or `TLSv1.1` just to talk to legacy servers; handle compatibility through a security-reviewed process.

### 4.1. Frequently Confused Attributes

| Setting | Effect | Notes |
| --- | --- | --- |
| `setProtocols(...)` | Restricts TLS protocols offered by client per applied policy | Provider/server must intersect; otherwise handshake fails |
| `setCipherSuites(...)` | Restricts cipher suite list | Depends on TLS version/provider; usually keep strong JDK defaults |
| `setEndpointIdentificationAlgorithm("HTTPS")` | Selects HTTPS endpoint name identification on SSL engine | JDK `HttpClient` already performs HTTPS hostname checks; do not disable checks |
| `setApplicationProtocols(...)` | ALPN, e.g., `h2` and `http/1.1` | **Do not set manually** on `HttpClient` because ALPN is handled internally and caller changes may be ignored |
| `setNeedClientAuth(...)` | Configures requiring client certificates on **the server side** | **Does not replace KeyManager** for outbound JDK HttpClient |
| `setServerNames(...)` | Supplies SNI names per TLS policy | Normally let client derive from URI hostname; customize only with explicit contract |

The Javadoc for `HttpClient.Builder.sslParameters(...)` notes that certain parameters used internally by the implementation, **such as application protocols**, should not be set by callers as they may be ignored. Choosing `HttpClient.Version.HTTP_2` only expresses HTTP preference; client and server still must complete TLS/ALPN negotiation if using HTTP/2 over HTTPS.

### 4.2. Hostname Verification Differs from Trusting a CA

Two independent checks:

1. **Chain trust:** Does the server certificate have a valid chain terminating at a client-trusted trust anchor?
2. **Endpoint identity:** Does the certificate contain a DNS name/IP address matching the hostname in the HTTPS URI?

For example, suppose the truststore trusts a valid internal CA, yet the client calls `https://192.0.2.10` while the certificate only lists DNS SAN `api.partner.example`. The connection can still fail **even though the CA is trusted**. Call the exact DNS name listed in the certificate or ask the partner to issue a matching certificate; never disable hostname verification.

If the environment involves an HTTPS proxy, mTLS, SNI, network interception, or a service mesh, determine exactly which components terminate TLS and which certificates are presented. Approved proxies may use an organizational CA; add that CA to trust only per security policy.

## 5. `Executor` in `HttpClient`: Asynchronous Execution

`HttpClient.Builder.executor(Executor)` specifies the executor used for **asynchronous/auxiliary tasks** of the HTTP client. If omitted, the JDK uses an implementation-defined default executor. A dedicated executor helps manage resources, name threads, and isolate one client's work from other executors.

What the executor **does not guarantee**:

- Does not determine **connection count** to the server; connection reuse, HTTP/2 multiplexing, and pooling are managed by the HTTP stack.
- Does not turn `send(...)` into non-blocking: `send` still waits on the calling thread.
- Does not replace `connectTimeout`, `HttpRequest.timeout`, or business deadlines.
- Does not guarantee all `CompletableFuture` callbacks run on the configured executor: chaining via `thenApply`, `thenApplyAsync`, prior completing stages, and explicit executors all affect execution context.
- Does not automatically propagate MDC, trace context, or `ThreadLocal`-based security across threads.

### 5.1. Why Can an Executor Become a Bottleneck?

Suppose an executor has only two threads and gets used for hundreds of heavy JSON parsing or database queries. If the client or callbacks block threads with `join()` waiting for results whose completion also requires those threads, the application can hit **thread starvation** and latency spikes. Exact details depend on JDK implementation, yet the general principle holds: **never block I/O-serving executors with heavy work or cyclic wait dependencies**.

```mermaid
flowchart LR
    A["sendAsync"] --> B["HTTP client / executor"]
    B --> C["Response completes"]
    C --> D["Lightweight data transform"]
    D --> E["Return business result"]
    C -. "Heavy task" .-> F["Executor dedicated to CPU / DB"]
    F --> E
```

For heavy processing, consider a separate business executor with bounded queues/concurrency and observability. Do not assume granting huge thread counts automatically improves throughput; excessive threads also drive CPU contention, memory footprint, and downstream pressure.

### 5.2. Example Configuring Both TLS and Executor

The following example uses **one reusable `HttpClient`** and a dedicated `ExecutorService` for the client. `SSLContext` was created beforehand by `PartnerTls.createContext(...)` in section 3; the small GET body uses `BodyHandlers.ofString()` purely for illustration:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;

public final class PartnerHttpCaller implements AutoCloseable {
    private final ExecutorService executor;
    private final HttpClient client;

    public PartnerHttpCaller(SSLContext context) {
        this.executor = Executors.newFixedThreadPool(8);

        SSLParameters tls = context.getDefaultSSLParameters();
        tls.setProtocols(new String[] { "TLSv1.3", "TLSv1.2" });
        tls.setEndpointIdentificationAlgorithm("HTTPS");

        this.client = HttpClient.newBuilder()
            .sslContext(context)
            .sslParameters(tls)
            .executor(executor)
            .connectTimeout(Duration.ofSeconds(3))
            .version(HttpClient.Version.HTTP_2)
            .build();
    }

    public CompletableFuture<HttpResponse<String>> fetchOrder(
            String accessToken) {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.partner.example/v1/orders/42"))
            .timeout(Duration.ofSeconds(8))
            .header("Accept", "application/json")
            .header("Authorization", "Bearer " + accessToken)
            .GET()
            .build();

        return client.sendAsync(
            request, HttpResponse.BodyHandlers.ofString());
    }

    @Override
    public void close() {
        // Call only after async calls complete or have been
        // cancelled/coordinated to stop per application policy.
        executor.shutdown();
    }
}
```

**Limitations of the example:**

1. `Executors.newFixedThreadPool(8)` is easy to read, yet its task queue **is unbounded**. In production, consider `ThreadPoolExecutor` with a bounded queue, rejection rules, and load metrics if request backlogs could build up.
2. Setting `TLSv1.3`/`TLSv1.2` fits only when the environment supports them and policy requires them; otherwise keep the JDK's default TLS settings.
3. `HttpRequest.timeout` is neither a circuit breaker nor an overall timeout across business steps. `connectTimeout` primarily bounds new connection setup and may not apply when using reused connections.
4. When `sendAsync` fails, `CompletableFuture` completes exceptionally; callers must distinguish `IOException`/TLS/timeouts/HTTP statuses. HTTP `4xx`/`5xx` with valid responses normally **do not** automatically turn into exceptional futures just because of those statuses.
5. `close()` here shuts down **the application-owned executor**; do not treat it as proof that all `HttpClient` connections closed on Java 11. Lifecycle management APIs on `HttpClient` differ across JDK versions, so follow the actual runtime version and shut down only after in-flight requests are handled.

To use `PartnerHttpCaller` at application scale, create one instance via DI/singleton, reuse it for that partner, monitor the executor, and perform orderly shutdown when stopping the service. Creating a new `HttpClient` and executor **per request** loses connection reuse benefits and increases thread overhead.

### 5.3. Distinguishing `thenApply`, `thenApplyAsync`, and HTTP Executor

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService cpuExecutor = Executors.newFixedThreadPool(4);
CompletableFuture<HttpResponse<String>> future =
    partnerClient.fetchOrder(accessToken);

CompletableFuture<OrderDto> parsed = future.thenApplyAsync(
    response -> parseAndValidateOrder(response),
    cpuExecutor);
```

Here `parseAndValidateOrder(...)` is a hypothetical adapter function: it must check status, content type, and schema before returning a DTO. `thenApplyAsync(..., cpuExecutor)` explicitly sets the executor for parsing/validation instead of assuming heavy callbacks run on an appropriate executor. Throwing an exception inside the callback fails the `parsed` future; never swallow errors and return `null`.

Never call `future.join()` inside a task already occupying all threads of the executor needed to complete that future. In reactive designs, use composition and concurrency bounds instead of blocking threads.

## 6. Timeouts, TLS Errors, and Connection Lifecycles

These three configurations must work alongside timeouts and **never replace timeouts**:

| Mechanism | Scope | What Must Be Tested |
| --- | --- | --- |
| `HttpClient.Builder.connectTimeout(...)` | Establishing **new connections** within API scope | Unreachable endpoint, IPv4/IPv6, proxy |
| `HttpRequest.Builder.timeout(...)` | Time limit of one request per JDK mechanics | Slow TLS, slow server response, long body download |
| Business deadline | Total duration for steps including retries/backoff | Attempt count does not breach end-to-end budget |
| Executor capacity | Ability to progress async work | Traffic spikes, heavy tasks, full queues, shutdown |
| TLS policy | Certificates, hostname, protocol, client auth | Wrong CA, expired cert, missing mTLS, protocol mismatch |

Setting `connectTimeout` does not guarantee every connection fails right at that mark across all TLS/proxy setups; test **request timeout** and application deadlines separately. Do not conflate `HttpConnectTimeoutException`, `HttpTimeoutException`, and `SSLHandshakeException`: they point to different incident categories.

### 6.1. How to Classify Exceptions

| Observation | Likely Cause | Initial Handling |
| --- | --- | --- |
| `SSLHandshakeException`, CA chain build error | Untrusted CA, expired/invalid cert chain | Check truststore, CA, and chain; do not disable validation |
| Hostname/certificate identity error | DNS/IP in URI mismatches certificate SAN | Fix hostname or certificate; never skip hostname verification |
| Server rejects after requesting client certificate | Missing/wrong client keypair, CA/EKU, wrong identity mapping | Check `KeyManager` and partner-side mTLS configuration |
| TLS alert on protocol/cipher | No mutually compatible protocol/cipher suite | Compare policies on both ends; do not downgrade security blindly |
| `HttpConnectTimeoutException` | New connection setup exceeded limit | Check DNS, proxy, network, routing, and connect timeout |
| `HttpTimeoutException` | Request exceeded configured timeout | Check processing time, body, deadline, and system load |
| `RejectedExecutionException` or task backlog | Executor overloaded/shutting down (implementation dependent) | Tune concurrency and lifecycle; do not retry infinitely |
| `401`/`403` via complete HTTP response | Invalid API credentials/permissions | Handle token/permissions per contract; usually not a TLS issue |

Do not rely on **fixed exception message strings**, because the JDK, TLS providers, and proxies can change wording. Prefer classifying by exception type/cause chain and recording safe operational metadata.

### 6.2. TLS Handshake Failures Are Not Infinite-Retry Signals

Untrusted CAs, wrong hostnames, or invalid client certificates usually **cannot heal themselves** after a few retries. Retrying continuously amplifies load and obscures misconfiguration. Consider retries only when evidence points to genuine transient issues (such as brief network drops), bounded and compliant with idempotency.

If TLS fails before the HTTP request is sent, the server normally did not process an HTTP request on that failed connection. However, if a failure happens **after an HTTP request already traversed a valid TLS connection**, such as a connection reset while waiting for a response, you cannot conclude the server skipped the POST operation. Retry decisions still depend on the business contract.

### 6.3. Certificate Rotation and Running Truststores

Truststore/keystore files are loaded into `SSLContext` by application logic; editing files on disk **does not automatically update** active contexts or existing TLS connections. When a partner rotates certificates/client keys:

1. Update trust/key material via an approved secret management mechanism.
2. Construct a new `SSLContext` and `HttpClient` with verified configuration when needed.
3. Route new requests to the new client, let in-flight requests finish, and retire old resources per runtime capability.
4. Monitor handshake failures, active connections, request timeouts, and signs of old keystore dependency.

Test the overlap window between old and new certificates to minimize disruption. Never overwrite a keystore while a large upload relies on it and assume every connection instantly switches to the new credential.

## 7. Security: Configurations to Avoid

| Practice | Risk | Proper Practice |
| --- | --- | --- |
| `X509TrustManager` accepting all certificates | Connection susceptible to spoofing/man-in-the-middle | Use verified CAs/truststores |
| Disabling hostname verification | Valid certificate of another host may be accepted | Target URI matching SAN; keep endpoint verification |
| Setting a global truststore just for one partner | Alters trust for other services in the process | Scope `SSLContext` per `HttpClient` |
| Committing private keys/client `.p12` to repository | Leaks application mTLS identity | Use secret management and strict file permissions |
| Enabling weak protocols/ciphers to "fix handshake" | Weakens confidentiality/integrity of connections | Resolve compatibility with partner and security policy |
| Tampering with `HttpClient` ALPN | Breaks HTTP/2 negotiation or gets ignored | Let client manage ALPN; inspect negotiated protocol |
| Running heavy blocking work on HTTP client's executor | Thread starvation, timeouts, growing queues | Offload heavy tasks and cap concurrency |
| Logging `Authorization` headers or private keys | Leaks credentials into telemetry | Log only metadata, failure category, and correlation ID |

**Never** bypass TLS failures by falling back from HTTPS to unencrypted HTTP. For APIs carrying tokens, personal data, or transaction details, downgrading exposes data and violates contracts.

## 8. Testing Configuration Over Real Transports

For `SSLContext`/`SSLParameters`, tests that merely mock `HttpClient.send(...)` verify neither CAs, SANs, client certificates, TLS negotiation, nor proxies. Use an **HTTPS test server** with certificates issued by a test CA, and test against authorized partner staging environments. Tests should not depend on a public CA that rotates unpredictably.

| Scenario | Expectation |
| --- | --- |
| Valid server cert, trusted CA | TLS handshake succeeds, HTTP response readable |
| Internal CA missing from client truststore | Handshake fails; does not accept cert automatically |
| Valid CA, yet URI hostname mismatches SAN | Handshake/endpoint validation fails |
| Expired or not-yet-valid server cert | Refuses to establish trusted HTTPS connection |
| Server requires mTLS, client lacks keypair | Connection rejected or auth cannot complete |
| Valid client cert, server trusts client CA | mTLS handshake succeeds per server policy |
| Client cert wrong CA, expired, or unauthorized | Rejected; not confused with JSON error |
| Client/server share no common TLS protocol | Handshake fails without unconditional downgrade to weak TLS |
| Server supports HTTP/2 via ALPN | `response.version()` reflects negotiated HTTP version |
| Server supports only HTTP/1.1 | HTTP client falls back when API/config allows |
| HTTPS through authorized corporate proxy | Connects per trust/proxy policy; does not leak tokens to wrong origin |
| Small executor under high load | Latency, queue, task completion, and shutdown monitored |
| `sendAsync` running during shutdown | Does not close resources before handling/coordinating in-flight calls |
| New connection timeout and request timeout | Exceptions classified accurately, no infinite retries |
| Server resets after receiving POST body | Does not assume server skipped processing; uses idempotency/reconciliation |
| Rotating truststore/keypair mid-lifecycle | New client uses new config; old client drained cleanly |

### 8.1. A Test Checking `response.version()`

```java
// Illustrative snippet after HTTPS test server is properly configured.
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://tls-test.internal.example/health"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

HttpResponse<Void> response = client.send(
    request, HttpResponse.BodyHandlers.discarding());

HttpClient.Version negotiated = response.version();
// Assert HTTP_2 or HTTP_1_1 based on test server configuration.
// Never assume .version(HTTP_2) always yields HTTP_2 responses.
```

In real tests, certificates, CAs, hostnames, and truststores must live in **controlled test fixtures**, or staging environments with proper DNS/TLS. Checking `response.version()` alone does not fully verify mTLS policies; separately test missing or invalid client certificates.

### 8.2. Operational Observability Suggestions

Record non-secret fields:

```text
partner=shipping-api
method=GET
route=/v1/orders/{id}
tls_error_kind=none
http_version=HTTP_2
http_status=200
elapsed_ms=186
retry_attempt=1
trace_id=<trace-id>
```

When handshake fails, `http_status` may **have no value**, because no HTTP response was received. Use `tls_error_kind=certificate_untrusted`, `hostname_mismatch`, or `protocol_negotiation` when accurately classified; avoid logging raw certificates/private keys/tokens. For the executor, monitor active threads, queue length, rejected tasks (if bounded), wait times, and pending async requests.

## 9. Practical Scenario

**Context:** `ShippingPartnerAdapter` must call `https://api.shipping.example` over HTTPS. Development uses a public CA, staging routes through a gateway with an internal CA, and production requires mTLS and a Bearer token. The app handles a few hundred concurrent requests; `sendAsync` uses one reused client.

**Question 1: Is a custom SSLContext necessary in development?**

Not necessarily. If the server presents a certificate trusted by default JSSE anchors and requires no client keypair, the default client usually suffices.

**Question 2: Does loading the client certificate into the truststore satisfy mTLS?**

No. Client-side mTLS needs **private key + certificate chain** via `KeyManager`; the truststore serves server verification.

**Question 3: The server cert signed by an internal CA is trusted, yet the hostname mismatches SAN. Should you disable hostname verification?**

No. Target the matching hostname in the URI or fix the environment's certificate/routing. CA trust does not replace endpoint name checking.

**Question 4: Does setting `HttpClient.Version.HTTP_2` force the server to use only HTTP/2?**

No. It is a preferred version; actual usage follows protocol negotiation. Inspect `HttpResponse.version()` and test endpoints.

**Question 5: Does an 8-thread executor mean the client only opens 8 connections?**

No. The executor runs async tasks, whereas connection management is handled separately by the HTTP stack; HTTP/2 can multiplex many streams over a single connection.

**Question 6: What kind of error is it if the partner returns `401` after a successful handshake?**

That is an **HTTP response**, likely related to API-layer credentials/authorization; do not automatically assume a truststore/mTLS failure, even if the contract combines mTLS with a Bearer token.

**Question 7: The partner rotates its CA in production; is swapping the `.p12` file at the old path enough?**

You cannot assume so. An already-initialized `SSLContext` does not automatically reload files; you need a controlled process to refresh contexts/clients and drain old connections.

## 10. Configuration and Operations Checklist

### TLS and Identity

- [ ] Determined whether partner uses a public CA or internal CA, and whether mTLS is required.
- [ ] Selected proper truststore for **server certificates** and keystore with **private key/client certificate** for mTLS.
- [ ] Verified DNS/SAN, certificate validity dates, trust chain, and related SNI/proxy settings.
- [ ] No trust-all manager, no disabled hostname verification, no downgrade to weak TLS.
- [ ] If customizing `SSLParameters`, verified protocols/ciphers are supported by JDK/provider/server.
- [ ] Did not manually interfere with ALPN when `HttpClient` negotiates HTTP/2.
- [ ] Credentials/PKCS#12 managed securely, with a certificate rotation plan.

### Executor and Reliability

- [ ] One `HttpClient` reused appropriately with service/partner lifecycle.
- [ ] Separated HTTP client executor from connection pools and application CPU/DB executors.
- [ ] Enforced concurrency/queue caps and handling for executor overload.
- [ ] Avoided blocking the executor with `join()` calls prone to cyclic wait dependencies.
- [ ] Configured connect timeout, per-request timeout, and business deadlines.
- [ ] Tested TLS handshake failures, hostname errors, mTLS, timeouts, HTTP/1.1 vs. 2, and shutdown.
- [ ] Retries gated by error type, idempotency, and time budget; deterministic certificate failures never retried infinitely.
- [ ] Properly observed TLS/transport failures, HTTP status when present, executor state, and traces without leaking credentials.

**Key Takeaway:** **`SSLContext`** defines *which CAs to trust and which client identity to present*; **`SSLParameters`** defines *TLS connection policies*; **`Executor`** schedules *JDK `HttpClient` asynchronous work*. Reliable configuration preserves certificate/hostname verification, isolates trust per partner, uses executors appropriately, coordinates timeouts and retries, and tests TLS failures and high-load behavior over real transports.
