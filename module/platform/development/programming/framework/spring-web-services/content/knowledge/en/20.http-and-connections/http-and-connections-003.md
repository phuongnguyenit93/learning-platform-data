# HttpComponents5MessageSender and Apache HttpClient 5 Configuration

A SOAP client can generate XSD-valid XML, send the right SOAPAction, and declare a valid JAXB model yet still fail because of **HTTP connections**: failing to acquire a connection from the pool, timing out during TLS setup, hitting a misrouted proxy, presenting the wrong mTLS certificate, or having the server process a request while the client loses the response. For enterprise integration systems, configuring the message sender is therefore part of **reliability, performance, and security**, not merely picking an HTTP library.

In **Spring Web Services (Spring-WS)**, `WebServiceTemplate` coordinates creating the SOAP message and transmitting it via `WebServiceMessageSender`. `HttpComponents5MessageSender` is a message sender backed by **Apache HttpClient 5 classic (blocking)** for HTTP(S) POST. It is well suited when a SOAP client needs connection pooling, controlled timeouts, HTTP authentication, TLS/mTLS configuration, proxy routing, or connection observability. However, you must distinguish **Spring-WS-managed sender configuration** from an **application-built HttpClient 5**; in particular, Spring-WS 4.1 introduced an important API change for supplying a custom `HttpClient`.

This lesson belongs to the **HTTP and Connections** chapter of the **SPRING_WEB_SERVICES** module. Within **contract-first** SOAP development using XSD/WSDL, JAXB, endpoints, and SOAP clients, the sender is responsible only for **transport**; it does not replace payload validation, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. The goal is configuring each layer accurately, understanding the boundaries of each timeout type, and diagnosing HTTP errors without confusing them with XML/SOAP errors.

## 1. Where Does the Sender Sit in a SOAP Client Call?

~~~mermaid
flowchart LR
    A["Java request<br/>JAXB object"] --> O["Jaxb2Marshaller<br/>XML payload"]
    O --> F["WebServiceMessageFactory<br/>SOAP Envelope"]
    F --> T["WebServiceTemplate"]
    T --> S["HttpComponents5MessageSender<br/>Apache HttpClient 5"]
    S --> P["Proxy / TLS / mTLS"]
    P --> R["SOAP endpoint"]
    R --> P
    P --> S
    S --> T
    T --> U["SOAP Fault handler<br/>or JAXB unmarshaller"]
    U --> B["Java response / exception"]
~~~

| Component | Responsibility | What it does **not** do automatically |
| --- | --- | --- |
| `Jaxb2Marshaller` | Marshals Java objects into XML Body; unmarshals XML responses | Does not open HTTPS connections |
| `SaajSoapMessageFactory` | Creates/reads SOAP Envelope, Header, and Body per SOAP 1.1/1.2 | Does not configure the HTTP pool |
| `WebServiceTemplate` | Coordinates sending requests, receiving responses/Faults, running callbacks/interceptors | Does not decide TLS/timeout policies per contract |
| `HttpComponents5MessageSender` | Opens HTTP(S) connections, sends/receives SOAP bytes, manages HTTP client/pool | Does not verify business logic or sign SOAP |
| `Wss4jSecurityInterceptor` when configured | WS-Security: signing, encrypting, verifying messages | Does not replace TLS trust/hostname verification |

**Boundary line:** WSDL/XSD defines **what the message must be**; message factory/OXM defines **the SOAP/XML representation**; Apache HttpClient 5 defines **how it is sent and received over HTTP**.

For instance, `GetOrderRequest` has QName `{urn:example:orders:v1}GetOrderRequest` and is sent to `https://partner.example.org/soap`. The sender does not inspect that QName; the client needs proper JAXB/schema validation configuration. Conversely, a valid QName will not fix a `PKIX path building failed` error at the TLS layer.

## 2. Choosing the Right Spring-WS and Apache HttpClient Generation

HTTP sender class names look similar but **cannot be swapped by name alone**:

| Component | Ecosystem | When to use |
| --- | --- | --- |
| `HttpUrlConnectionMessageSender` | HTTP URLConnection API | Basic clients, simple transport requirements |
| `HttpComponentsMessageSender` | Apache HttpClient **4.x**, package `org.apache.http.*` | Legacy Spring-WS systems matching that stack |
| **`HttpComponents5MessageSender`** | Apache HttpClient **5.x**, package `org.apache.hc.*` | Clients using HttpClient 5 and compatible Spring-WS |
| **`SimpleHttpComponents5MessageSender`** | Spring-WS **4.1+** with application-supplied HttpClient 5 | When building HttpClient 5 manually or using `HttpComponents5ClientFactory` |

According to Spring-WS Javadoc, `HttpComponents5MessageSender` has been available since **Spring-WS 4.0.5**. In the **4.0.x** branch, it offered a constructor accepting `org.apache.hc.client5.http.classic.HttpClient`. **As of Spring-WS 4.1.0**, that constructor and `setHttpClient(...)` are marked **deprecated, slated for removal**, and the documentation recommends `SimpleHttpComponents5MessageSender` when supplying a preconfigured HTTP client.

Accordingly, this lesson follows two paths:

1. **Basic configuration:** `new HttpComponents5MessageSender()` followed by supported setters, letting Spring-WS build and manage the HTTP client.
2. **Advanced configuration on Spring-WS 4.1+:** build via `HttpComponents5ClientFactory.withDefaults()` and pass it to `SimpleHttpComponents5MessageSender`, or build a `CloseableHttpClient` manually and pass it to the Simple sender.

**Do not use `new HttpComponents5MessageSender(customClient)` as a general recommended pattern**: it exists in 4.0.x, but is deprecated in 4.1. Furthermore, passing a hand-built client **does not automatically attach** conflicting-header filtering, nor does it automatically apply the sender's timeout setters.

### 2.1. Maven Dependencies

In a Spring Boot project with a BOM/dependency management compatible with Spring-WS:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ws</groupId>
        <artifactId>spring-ws-core</artifactId>
    </dependency>
    <dependency>
        <groupId>org.apache.httpcomponents.client5</groupId>
        <artifactId>httpclient5</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ws</groupId>
        <artifactId>spring-ws-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

This is a **dependency snippet**, not a complete POM. If your BOM does not manage a dependency, pick compatible versions from the Spring-WS/Spring Boot matrix; do not strip versions blindly without dependency management. JAXB/OXM, SAAJ, and WS-Security may require additional project dependencies.

Apache HttpClient 5 uses `org.apache.hc.client5.*` and HttpCore 5 uses `org.apache.hc.core5.*`. Never copy `org.apache.http.client.*` imports (HttpClient 4) into HttpClient 5 code.

## 3. Simple `HttpComponents5MessageSender` Configuration

The example below targets **Spring-WS 4.1.x**, using `java.time.Duration` setters and the default pool constructed by Spring-WS:

~~~java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.HttpComponents5MessageSender;

@Configuration
public class PartnerTransportConfiguration {

    @Bean
    public HttpComponents5MessageSender partnerMessageSender() {
        HttpComponents5MessageSender sender =
                new HttpComponents5MessageSender();

        sender.setConnectionTimeout(Duration.ofSeconds(3));
        sender.setReadTimeout(Duration.ofSeconds(12));
        sender.setMaxTotalConnections(80);
        sender.setMaxConnectionsPerHost(
                Map.of("https://partner.example.org:443", "20"));
        return sender;
    }
}
~~~

Values `3s`, `12s`, `80`, and `20` are illustrative; size them according to SLAs, SOAP payload size, worker counts, and partner rate/concurrency limits.

**Explanation:**

- The no-arg constructor creates a sender with a **default HTTP client/pooling connection manager**.
- `setConnectionTimeout(Duration)` sets the connect limit via the sender API.
- `setReadTimeout(Duration)` sets the socket read limit via the sender API.
- `setMaxTotalConnections(int)` caps total connections in the default manager.
- `setMaxConnectionsPerHost(Map<String,String>)` configures per-host/route limits. This API takes a **map of strings**, not `Map<String,Integer>`; format the host string in the URI format supported by your version's Javadoc.
- Spring calls `afterPropertiesSet()` during bean initialization so the sender constructs the configured client.

**Do not replace `setMaxConnectionsPerHost(...)` with `setMaxConnPerRoute(...)` on the sender**: the latter belongs to Apache's connection manager, not directly to the Spring-WS sender API. Separating configuration levels prevents compilation errors.

### 3.1. Wiring the Sender into `WebServiceTemplate`

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;
import org.springframework.ws.transport.http.HttpComponents5MessageSender;

@Bean
public WebServiceTemplate partnerWebServiceTemplate(
        SaajSoapMessageFactory soap11Factory,
        Jaxb2Marshaller ordersOxm,
        HttpComponents5MessageSender partnerMessageSender) {

    WebServiceTemplate template =
            new WebServiceTemplate(soap11Factory);
    template.setMessageSender(partnerMessageSender);
    template.setMarshaller(ordersOxm);
    template.setUnmarshaller(ordersOxm);
    template.setDefaultUri("https://partner.example.org/soap");
    return template;
}
~~~

This example assumes `soap11Factory` and `ordersOxm` are beans configured with the right SOAP version and JAXB packages. Do not register two template beans with the same name or use a `.wsdl` URL as `defaultUri`. In real applications, pull endpoint URLs, timeouts, and pool limits from **controlled configuration**, and never hardcode secrets in source code.

**Pick one sender/configuration model per template based on needs.** If code subsequently calls `sender.setHttpClient(customClient)` after configuring timeouts/pooling in 4.1, you are switching ownership models and may nullify earlier setters; switch to the Simple sender when supplying a custom client.

## 4. HTTP POST and SOAP Binding: What Does the Sender Receive and Send?

SOAP 1.1 example sending a `GetOrderRequest`:

~~~http
POST /soap HTTP/1.1
Host: partner.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:GetOrder"
Accept: text/xml

<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:ord="urn:example:orders:v1">
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1024</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

This illustrates the **HTTP wire format**, not every literal header that will appear: Apache HttpClient may add `Content-Length`, `Transfer-Encoding`, connection headers, and compression/keep-alive headers. The SOAP factory and callback—not the pool manager—determine the Envelope, `Content-Type`, and action matching the binding.

| Element on the wire | Primary source of control |
| --- | --- |
| `POST /soap`, host, proxy | `WebServiceTemplate` URI and Apache HTTP sender |
| TLS/mTLS, certificate verification | HTTP client SSL/TLS stack, network configuration |
| `Content-Type: text/xml` vs `application/soap+xml` | SOAP version/binding and message factory |
| `SOAPAction` in SOAP 1.1 | `SoapActionCallback`/SOAP message API and WSDL |
| SOAP Header `wsse:Security` | WS-Security interceptor/policy, not the HTTP sender |
| SOAP Body `ord:GetOrderRequest` | JAXB/OXM and XSD contract |

**Do not manually force `Content-Type` to SOAP 1.2 just to get past an HTTP 415** when the factory is still generating a SOAP 1.1 Envelope. Align the WSDL port, SOAP version, endpoint URL, JAXB namespace, and sender settings.

## 5. Understanding Apache HttpClient 5 Timeout Types

An HTTP/SOAP call can block at **multiple points**:

~~~mermaid
flowchart LR
    A["Client calls"] --> B["Wait for pool lease<br/>connectionRequestTimeout"]
    B --> C["Open TCP/TLS connection<br/>connectTimeout, TLS config"]
    C --> D["Write SOAP request"]
    D --> E["Wait for response<br/>responseTimeout"]
    E --> F["Read bytes<br/>socket/read timeout"]
    F --> G["Unmarshal JAXB"]
~~~

| Timeout | Meaning | What does it **not** control? |
| --- | --- | --- |
| **Connection request timeout** | Time waiting to borrow a connection from the pool | Does not bound network connect itself |
| **Connect timeout** | Time to establish a new connection; TLS negotiation depends on client/TLS config | Does not cover total SOAP processing time |
| **Response timeout** | Waiting for server response as interpreted by HttpClient 5 `RequestConfig` | Not automatically an aggregate deadline across all steps |
| **Socket/read timeout** | Waiting for socket I/O/reads | Does not guarantee the entire request finishes within an absolute duration |
| **Overall business deadline** | End-to-end time budget for the business operation | Must be designed at the application/call boundary; never comes from a single setter |

Do not lump everything into a single `timeout=10000` variable without knowing **which stage** each setter governs. In Apache HttpClient 5, values typically use `Timeout`/`TimeValue`, whereas Spring-WS 4.x senders use `Duration` on several setters; check each version's API.

### 5.1. When the Pool Runs Out of Connections

If `max per route=20` and 30 requests arrive simultaneously, 20 requests occupy connections while 10 **wait for a lease**. A 3-second `connectTimeout` does not necessarily protect the 10 requests waiting on the pool. Configure **`connectionRequestTimeout`** in HttpClient 5's `RequestConfig` and monitor pending requests and leased connections.

### 5.2. Timeout After the Server Already Processed the Request

If `PlaceOrder` commits to the database and the server is slow returning the response, the client may hit a **response timeout**. A timeout proves the client **did not receive a timely reply**, not that the server **never executed the action**. Retry policies may apply only to idempotent operations, or else require an **idempotency key** and status reconciliation.

### 5.3. Do Not Configure Infinite Timeouts to "Stop Errors"

Some APIs treat zero as infinite; misconfiguration can pin threads or pool leases indefinitely. For partner-facing clients:

1. Set finite connect, lease, and response/read timeouts.
2. Enforce an overall workflow deadline if the application requires one.
3. Bound concurrency and use bulkheads so one slow partner cannot stall the entire service.
4. Classify timeouts by stage: pool wait, network connect, TLS handshake, response read.
5. Emit metrics and correlation IDs without logging SOAP Security Headers or sensitive data.

## 6. Connection Pooling: Why Defaults Are Not Enough for Production

Apache HttpClient 5 uses `PoolingHttpClientConnectionManager`, keeping reusable connections keyed by **route**. A route depends on the target (scheme, host, port) and may include a proxy/tunnel. Pooling shines when many SOAP calls hit the same partner, avoiding repeated TCP/TLS handshakes.

| Pool concept | Practical meaning |
| --- | --- |
| **Max total connections** | Ceiling on connections across the entire manager |
| **Max connections per route** | Ceiling on connections for one specific target/proxy route |
| **Leased** | Connections currently in use by requests |
| **Available** | Idle connections ready for reuse |
| **Pending** | Requests waiting to acquire a connection from the pool |
| **TTL** | Maximum lifetime of a connection |
| **Idle eviction** | Closing idle connections according to policy |
| **Validate after inactivity** | Checking whether an idle connection is still usable before reuse |

**Sizing example:** If a partner serves 40 requests/s at 0.5 s average latency, average concurrency is roughly **20** (Little's Law, assuming steady state). A per-route pool of 20 covers only the **average**, before traffic spikes, tail latency, TLS churn, and headroom. Measure `p95/p99 latency` and load-test rather than using that formula as a final pool size.

### 6.1. Practical Sizing Rules

- **Max per-route must not exceed max total** when using a single route and keeping config predictable.
- Do not grow the pool indefinitely: every connection consumes sockets/file descriptors, server-side resources, and can overload the partner.
- A large pool without bounded thread pools/request concurrency can still accumulate huge queues.
- Track **leased/available/pending**; sustained pending counts indicate an undersized pool, slow upstream, or connection leaks.
- Align TTL/idle eviction policies with load balancer and partner idle timeouts to reduce "connection reset by peer" on stale connections.
- When multiple partners use distinct certificates/trust policies, consider **isolating HTTP clients/pools** so transport identities/credentials never cross targets.

### 6.2. Pooling Does Not Mean SOAP Multiplexing

Classic `CloseableHttpClient` primarily uses thread-blocking request/response execution. Reusing multiple TCP connections does not mean **all requests run concurrently over a single socket**. Do not assume "setting max total=100 means the server processes 100 concurrent requests"; thread limits, network paths, proxies, rate limits, and partner capacity still constrain throughput.

## 7. Spring-WS 4.1+: Using `HttpComponents5ClientFactory` for Customization

When you need **lease timeouts**, response timeouts, retry/redirect controls, or custom connection managers, Spring-WS 4.1 docs point to `HttpComponents5ClientFactory` and **`SimpleHttpComponents5MessageSender`**.

The example below uses APIs present in **Spring-WS 4.1.x** and Apache HttpClient 5:

~~~java
import java.time.Duration;
import java.util.Map;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.HttpComponents5ClientFactory;
import org.springframework.ws.transport.http.SimpleHttpComponents5MessageSender;

@Configuration
public class PartnerAdvancedHttpConfiguration {

    @Bean
    public SimpleHttpComponents5MessageSender partnerAdvancedSender() {
        HttpComponents5ClientFactory factory =
                HttpComponents5ClientFactory.withDefaults();

        factory.setConnectionTimeout(Duration.ofSeconds(3));
        factory.setReadTimeout(Duration.ofSeconds(12));
        factory.setMaxTotalConnections(80);
        factory.setMaxConnectionsPerHost(
                Map.of("https://partner.example.org:443", "20"));

        factory.addClientBuilderCustomizer(builder -> {
            RequestConfig requestConfig = RequestConfig.custom()
                    .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                    .setResponseTimeout(Timeout.ofSeconds(12))
                    .build();
            builder.setDefaultRequestConfig(requestConfig);

            // Prevent unintended retries/redirects on SOAP POSTs.
            builder.disableAutomaticRetries();
            builder.disableRedirectHandling();
        });

        return new SimpleHttpComponents5MessageSender(factory);
    }
}
~~~

**Notable points:**

1. Spring-WS 4.1's `withDefaults()` applies SOAP-friendly defaults, including `RemoveSoapHeadersInterceptor` (see section 9).
2. `setConnectionTimeout`, `setReadTimeout`, and pool settings configure the factory that builds the Apache client.
3. `RequestConfig.setConnectionRequestTimeout(...)` caps how long a call waits for a **connection lease from the pool**.
4. `RequestConfig.setResponseTimeout(...)` sets the response wait limit in Apache HttpClient 5.
5. `disableAutomaticRetries()`/`disableRedirectHandling()` illustrate preventing automatic resends or destination changes on SOAP POST without business-level policy.
6. `SimpleHttpComponents5MessageSender` accepts the factory and runs the client created from that configuration. **Do not call `setHttpClient(...)` on `HttpComponents5MessageSender`** to swap clients after configuration.

**Note the distinction between "read timeout" and "response timeout":** the example shows both so you can see both Spring-WS and Apache APIs. Do not assume these two parameters are identical across every HttpClient 5 branch; verify the actual provider/`RequestConfig` behavior and test slow-header and slow-body responses. Avoid conflicting values.

### 7.1. Why Use `withDefaults` Instead of `new HttpComponents5ClientFactory()`?

Spring-WS provides `HttpComponents5ClientFactory.withDefaults()` to configure defaults needed for SOAP compatibility. Specifically, if you build a client manually and omit the mechanism that strips HTTP headers pre-added by SOAP implementations, Apache may reject requests encountering invalid or duplicate `Content-Length`/`Transfer-Encoding` headers.

Thus, **`withDefaults` reduces manual configuration errors**, though it does not automatically set up enterprise mTLS, truststores, or WS-Security. Security configuration remains the application's responsibility.

## 8. Building Apache `CloseableHttpClient` 5 Manually: Deep Control

Some projects require direct customization of the connection manager, socket options, or HTTP execution chain. On Spring-WS 4.1+, pass `CloseableHttpClient` to `SimpleHttpComponents5MessageSender`.

The following example is **intentionally separate from the factory example in section 7**; it is an alternative approach—do not register both sender beans for the same client without qualifiers:

~~~java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.ws.transport.http.HttpComponents5ClientFactory;
import org.springframework.ws.transport.http.SimpleHttpComponents5MessageSender;

@Bean
public SimpleHttpComponents5MessageSender customApache5Sender() {
    PoolingHttpClientConnectionManager manager =
            PoolingHttpClientConnectionManagerBuilder.create()
                    .setMaxConnTotal(80)
                    .setMaxConnPerRoute(20)
                    .setDefaultConnectionConfig(ConnectionConfig.custom()
                            .setConnectTimeout(Timeout.ofSeconds(3))
                            .setSocketTimeout(Timeout.ofSeconds(12))
                            .setTimeToLive(TimeValue.ofMinutes(5))
                            .build())
                    .build();

    RequestConfig requests = RequestConfig.custom()
            .setConnectionRequestTimeout(Timeout.ofSeconds(2))
            .setResponseTimeout(Timeout.ofSeconds(12))
            .build();

    CloseableHttpClient client = HttpClients.custom()
            .setConnectionManager(manager)
            .setDefaultRequestConfig(requests)
            .addRequestInterceptorFirst(
                    new HttpComponents5ClientFactory.RemoveSoapHeadersInterceptor())
            .disableAutomaticRetries()
            .disableRedirectHandling()
            .build();

    return new SimpleHttpComponents5MessageSender(client);
}
~~~

**Version scope:** this snippet illustrates Apache HttpClient 5 APIs supporting `ConnectionConfig`/`setDefaultConnectionConfig` (notably **5.2+**) and Spring-WS **4.1+**. On HttpClient 5.0/5.1 or Spring-WS 4.0.x, method names and timeout placement differ; verify against your exact Javadoc rather than copying blindly.

**Characteristics:**

- `PoolingHttpClientConnectionManagerBuilder` configures the pool per policy.
- `ConnectionConfig` sets connect/socket timeouts and connection TTL.
- `RequestConfig` sets pool lease and response timeouts.
- `HttpClients.custom()` builds a **classic blocking** HTTP client.
- `addRequestInterceptorFirst(...)` ensures the interceptor stripping conflicting transport headers is registered when building an Apache client manually.
- `SimpleHttpComponents5MessageSender` wraps the custom client directly.

### 8.1. Client and Pool Shutdown Lifecycle

`CloseableHttpClient` holds resources such as sockets and pools and must be **closed when the application shuts down**, never created fresh per SOAP request. If the Spring-WS sender owns the lifecycle and closes the client, do not declare extra beans that **close the same instance** without understanding ownership. If the application manages a shared `CloseableHttpClient` directly, establish **one clear owner to close** the client/pool at shutdown and avoid closing while requests are in flight.

Do not write:

~~~java
public Object callPartner(Object request) {
    CloseableHttpClient client = HttpClients.createDefault();
    // Creating a new client + pool on every request and forgetting to close it.
    // This is NOT a production pattern.
    throw new UnsupportedOperationException("Example to avoid");
}
~~~

Reuse configured templates, senders, and clients after startup; never mutate `defaultUri`, `SSLContext`, or pool settings between concurrent calls on a singleton.

## 9. `RemoveSoapHeadersInterceptor`: A Small Detail That Causes Frequent Errors

**The problem:** some SOAP message implementations (including SAAJ) pre-populate HTTP transport headers such as:

~~~http
Content-Length: 423
Transfer-Encoding: chunked
~~~

Apache HttpClient 5 must manage entity encoding and content length accurately itself. When these headers are pre-set, duplicated, or inconsistent, the client may throw an HTTP error before sending the request.

Spring-WS provides:

~~~java
new HttpComponents5ClientFactory.RemoveSoapHeadersInterceptor()
~~~

This interceptor removes **`Content-Length`** and **`Transfer-Encoding`** from the request before Apache HttpClient applies the actual transfer mechanism. It **does not** modify SOAP Headers, does not strip `wsse:Security` or `CorrelationId`, and is not a Spring-WS `ClientInterceptor`; it is an **Apache HTTP request interceptor**.

| Interceptor type | Operating layer |
| --- | --- |
| Spring-WS `ClientInterceptor` | Before/after SOAP message, SOAP Faults, logging/security |
| Apache `HttpRequestInterceptor` | HTTP request processing, headers/connection behavior |
| `RemoveSoapHeadersInterceptor` | HTTP headers `Content-Length` and `Transfer-Encoding`; does not touch XML |

**Rule:** if you use `HttpComponents5MessageSender()` with defaults or `HttpComponents5ClientFactory.withDefaults()`, Spring-WS applies the needed customizations. If you supply your own `HttpClient`, you are responsible for compatible interceptors and headers. Do not try to "fix" this by wiping all HTTP headers or turning XML SOAP Headers into HTTP headers.

## 10. TLS/mTLS with Apache HttpClient 5

A production SOAP client usually mandates HTTPS. TLS/mTLS involves **trust material**, **client identity**, and **hostname verification policies**, all owned by the HTTP client/transport:

| Material or check | Function |
| --- | --- |
| **Truststore / trust anchors** | Determines which servers/certificate chains are trusted |
| **Hostname verification** | Checks whether the server certificate matches the endpoint hostname |
| **Client keystore + private key** | Authenticates the client when the partner requires mTLS |
| **TLS protocol/cipher policy** | Permits only policy-approved TLS versions and ciphers |
| **Certificate rotation** | Safely rotates certificates/keys without breaking integrations |

### 10.1. Creating an `SSLContext` from Truststore and Keystore

Conceptual **configuration example** using Apache HttpCore 5, assuming `serverTrustStore` and `clientKeyStore` were loaded as `KeyStore` instances from a secure secret location:

~~~java
import java.security.KeyStore;
import javax.net.ssl.SSLContext;
import org.apache.hc.core5.ssl.SSLContexts;

public SSLContext partnerSslContext(
        KeyStore serverTrustStore,
        KeyStore clientKeyStore,
        char[] clientKeyPassword) throws Exception {

    return SSLContexts.custom()
            .loadTrustMaterial(serverTrustStore, null)
            .loadKeyMaterial(clientKeyStore, clientKeyPassword)
            .build();
}
~~~

Safety conditions:

- `serverTrustStore` contains **only approved trust anchors**, never trust-all.
- `clientKeyStore` holds a valid certificate/private key for the **intended partner/environment**.
- Manage keystore passwords via secret management; never hardcode or log them.
- Zero out or clean temporary secret material where appropriate; follow keystore rotation policies.
- Use **standard hostname verification**; never disable hostname checks to "make PKIX errors go away".

### 10.2. Attaching `SSLContext` to HttpClient 5

Apache HttpClient 5 varies across minor versions: earlier 5.x releases use `SSLConnectionSocketFactoryBuilder` via `setSSLSocketFactory(...)`, while newer releases offer `TlsSocketStrategy` and `ClientTlsStrategyBuilder`. Therefore the snippet below shows **usage on HttpClient 5 versions supporting `buildClassic()`/`setTlsSocketStrategy(...)`**, and is not verbatim across all 5.x versions:

~~~java
import javax.net.ssl.SSLContext;
import org.apache.hc.client5.http.ssl.ClientTlsStrategyBuilder;
import org.springframework.ws.transport.http.HttpComponents5ClientFactory;

HttpComponents5ClientFactory factory =
        HttpComponents5ClientFactory.withDefaults();

factory.addConnectionManagerBuilderCustomizer(managerBuilder -> {
    managerBuilder.setTlsSocketStrategy(
            ClientTlsStrategyBuilder.create()
                    .setSslContext(partnerSslContext)
                    .buildClassic());
});

// Then use new SimpleHttpComponents5MessageSender(factory).
~~~

`partnerSslContext` is the verified `SSLContext` created in the previous section. **This snippet applies only to versions exposing the APIs above**; on HttpClient 5.2.x, use the version-appropriate SSL socket factory strategy. Never mix an HttpClient 4 class with HttpClient 5's `PoolingHttpClientConnectionManagerBuilder`.

**Never use `TrustAllStrategy` or `NoopHostnameVerifier` in production.** They disable the guarantees TLS exists to provide and can send SOAP requests carrying tokens and signatures to an impostor server.

### 10.3. Distinguishing mTLS and WS-Security Certificates

A SOAP request may require both mechanisms side by side:

- **mTLS:** client certificate presented and verified during TLS connection establishment.
- **WS-Security/X.509:** certificate/key used to sign or encrypt the **SOAP message**, verified on Header/Body per policy.

The two certificates may be the same or distinct by design, yet **successful mTLS does not prove the SOAP Body was signed correctly**. Conversely, a valid SOAP signature does not replace HTTPS/hostname verification when the contract requires TLS.

## 11. Proxies, HTTP Authentication, and Destination Restrictions

In enterprise networks, clients often route through outbound proxies and use HTTP authentication. Apache HttpClient 5 provides proxy settings, credentials providers, and auth scopes; where they apply must be tightly controlled.

### 11.1. Proxies Must Align with DNS and TLS

~~~mermaid
flowchart LR
    A["SOAP client"] --> B["Corporate proxy<br/>CONNECT tunnel / policy"]
    B --> C["TLS to partner"]
    C --> D["partner.example.org/soap"]
~~~

When using an HTTPS proxy:

- The connection to the proxy and the TLS connection to the destination server may involve different certificates and hostnames.
- A `CONNECT` tunnel may require its own proxy authentication.
- DNS/proxy resolution order, `NO_PROXY`, and truststores affect connectivity.
- mTLS certificates may pass through the tunnel to the **actual target server**, or terminate at a proxy depending on architecture; confirm the trust boundary.

Never follow HTTP 301/302 redirects to arbitrary hosts: doing so can leak Headers containing tokens or enterprise data to an untrusted target. In the custom factory example, `disableRedirectHandling()` ensures explicit destination control; when redirects are legitimately required, enforce an allowlist and test it.

### 11.2. Authentication Is Not Automatically SOAP Authorization

| Auth type | Layer | What to watch |
| --- | --- | --- |
| HTTP Basic/Digest | HTTP headers/auth challenge | Transmit only over TLS; scope credentials tightly |
| Proxy authentication | HTTP proxy | Never leak proxy credentials to the target server |
| mTLS | TLS handshake | Identity certificate and trust policy |
| WS-Security UsernameToken/Signature | SOAP Header | Verify token, timestamp, signature, and signed parts |
| Business authorization | Server domain/application | Caller is permitted to act on the requested resource |

Spring-WS `HttpComponents5MessageSender` exposes `setCredentials(...)` and `setAuthScope(...)` tied to Apache HttpClient 5. **HttpClient 5 types** reside in `org.apache.hc.client5.http.auth.*`, not HttpClient 4's `org.apache.http.auth.*`. Never configure overly broad auth scopes or force preemptive Basic Auth to every destination without an explicit security contract.

### 11.3. Preventing SSRF with Dynamic URIs

`WebServiceTemplate` allows passing a URI per call, but **must never accept arbitrary URIs supplied by external callers**. Otherwise an attacker could send SOAP requests or authorization headers to metadata services, internal networks, or non-partner domains.

Safeguards:

1. Store endpoint URLs in a central allowlist/config, never directly from user payloads.
2. Disallow redirects to schemes/hosts outside the allowed set.
3. Restrict internal DNS/IP targets per policy if the client calls multiple endpoints.
4. Bind certificates, credentials, and pools strictly per partner/tenant.
5. Log sanitized host/route names rather than passwords or HTTP `Authorization` headers.

## 12. Retries, Idempotency, and "Unknown Outcome" Errors

Apache HttpClient 5 supports transport-level retries, but SOAP operations fall into two groups:

| Operation | Examples | Retry after timeout? |
| --- | --- | --- |
| Read-only / business-idempotent | `GetOrder`, conditional balance lookup | May retry with caps, backoff, and rate limits |
| Side-effecting | `PlaceOrder`, `CancelPayment`, `TransferFunds` | Only via designed idempotency/business recovery |

### 12.1. Why Not Automatically Retry Every SOAP POST?

Suppose:

~~~text
Client sends PlaceOrder (requestId=REQ-42).
Server receives and records order O-100.
Response is lost due to proxy/connection reset.
Client catches IOException.
Client resends the request because it "saw no response".
Server may record a second order O-101.
~~~

An HTTP client cannot tell from an I/O error whether side effects occurred. Even a `Server`/`Receiver` Fault does not prove full rollback, especially when the service calls downstream systems.

**Proper design** requires:

- A business idempotency key scoped by caller/tenant.
- A unique constraint or atomic mechanism ensuring one logical intent executes once.
- Verifying that a retried key carries the same payload/fingerprint.
- Calling a status query/reconciliation endpoint when outcomes are unknown.
- Bounded retries with exponential backoff and jitter respecting rate limits.
- Respecting WS-Security signatures/timestamps/replay policies on retried requests.

### 12.2. Separating HTTP Retries, SOAP Fault Retries, and Business Retries

| Error layer | What the client knows | Recommended handling |
| --- | --- | --- |
| Failed to open TCP connection | Request likely never reached the target server | Bounded transport retry policy |
| Timeout reading response | Request **may already have been processed** | Require idempotency/reconciliation |
| SOAP Fault `Sender/Client` | Request usually needs fixing per code/detail | Do not retry blindly |
| SOAP Fault `Receiver/Server` | Receiver-side issue, possibly transient | Check idempotency and specific error code |
| TLS handshake/certificate mismatch | Broken trust or identity config | Fix certificate/policy; never retry unboundedly |
| Pool lease timeout | Local saturation or slow upstream | Tune concurrency/pool; avoid retry storms |

In the Apache factory example, `disableAutomaticRetries()` is a safe default so the application explicitly governs retries on SOAP POSTs. If you re-enable automatic retries, understand the retry strategy, idempotency, repeatable request entities, and retryable error predicates in your specific HttpClient 5 version.

## 13. SOAP Faults, HTTP Status, and Response Parsing

The sender hands HTTP response data to Spring-WS; `WebServiceTemplate` and the SOAP message factory determine how to process the SOAP Body/Fault.

| HTTP transport output | Meaning |
| --- | --- |
| HTTP 200 with valid SOAP response | Client can unmarshal Body into a JAXB response |
| HTTP 500 with valid SOAP 1.1 Fault | SOAP 1.1 HTTP binding normally uses 500 for Faults; client parses Fault |
| HTTP error with SOAP 1.2 Fault | Check HTTP mapping per SOAP 1.2 binding; parse `Code`/`Reason` |
| HTTP 502/504 HTML from proxy | **Not a SOAP Fault** despite 5xx status |
| TCP reset / TLS failure with no response | No SOAP Envelope to parse |
| HTTP 200 but response XML fails schema | Contract/OXM/server issue, not the pool manager |

In a Spring-WS client, a SOAP Fault typically surfaces as `SoapFaultClientException`; HTTP I/O errors surface through transport exceptions such as `WebServiceIOException`. **Do not catch a single exception and declare every failure a SOAP Fault.**

### `SOAPAction` and HTTP Headers

In SOAP 1.1, `SOAPAction` usually comes from `SoapActionCallback` or `SoapMessage.setSoapAction(...)`; SOAP 1.2 uses different action semantics via media-type parameters/binding. Do not insert a SOAP Header block named `SOAPAction` to substitute for the HTTP action, and never manually force `Content-Length`.

### Do Not Trust the Body Just Because HTTP Status Is 200

Clients must verify schema conformance, SOAP version, and typed JAXB responses against the contract. If a partner returns an HTML login page or proxy error with HTTP 200, unmarshalling will fail; trace the root cause to **transport/auth/proxy** rather than editing the XSD without reason.

## 14. XML Security and WS-Security When Using HttpClient 5

The HTTP sender does not automatically make a SOAP message secure. Layers must cooperate:

~~~mermaid
flowchart TD
    A["Java DTO"] --> B["JAXB marshal per XSD"]
    B --> C["SOAP message factory"]
    C --> D["Outbound WS-Security<br/>sign/encrypt Header/Body"]
    D --> E["Apache HttpClient 5<br/>TLS/mTLS + HTTP"]
    E --> F["SOAP partner"]
    F --> E
    E --> G["Inbound WS-Security<br/>verify/decrypt"]
    G --> H["XSD validation / JAXB unmarshal"]
~~~

Notes:

1. **Safe XML parsing:** the SOAP message factory, JAXB unmarshaller, and custom XML parsers must block unnecessary external entities/DTDs, enforce size/depth limits, and use trusted schema resolvers.
2. **Signature coverage:** WS-Security must verify the exact SOAP Body/Headers consumed by the client, not merely the presence of a `ds:Signature` element.
3. **Certificate trust:** the HTTP sender's mTLS certificate and the message's WS-Security certificate may belong to two separate policies.
4. **Outbound ordering:** add business Headers before signing if those Headers must be signed; altering Headers/Body after signing invalidates the signature.
5. **Inbound ordering:** decrypt/verify per security policy before running XSD validation; never unmarshal and trust unverified data.

Never enable `TrustAllStrategy` or skip WS-Security signatures to "get past integration errors." Verify each policy at its proper layer using managed test certificates.

## 15. Environment-Driven Spring Configuration Without Hardcoded Secrets

Example application configuration file:

~~~yaml
soap:
  partner:
    endpoint: "https://partner.example.org/soap"
    connect-timeout: 3s
    read-timeout: 12s
    pool-max-total: 80
    pool-max-per-route: 20
    retries-enabled: false
~~~

A Spring Boot 3+ configuration record bound with `@ConfigurationProperties` (when registered via `@EnableConfigurationProperties` or equivalent):

~~~java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "soap.partner")
public record PartnerSoapProperties(
        String endpoint,
        Duration connectTimeout,
        Duration readTimeout,
        int poolMaxTotal,
        int poolMaxPerRoute,
        boolean retriesEnabled) {
}
~~~

Using it in configuration:

~~~java
@EnableConfigurationProperties(PartnerSoapProperties.class)
@Configuration
public class ManagedPartnerSenderConfig {
    @Bean
    public HttpComponents5MessageSender managedSender(
            PartnerSoapProperties props) {
        HttpComponents5MessageSender sender =
                new HttpComponents5MessageSender();
        sender.setConnectionTimeout(props.connectTimeout());
        sender.setReadTimeout(props.readTimeout());
        sender.setMaxTotalConnections(props.poolMaxTotal());
        sender.setMaxConnectionsPerHost(
                Map.of("https://partner.example.org:443",
                        Integer.toString(props.poolMaxPerRoute())));
        return sender;
    }
}
~~~

**This is an illustrative variant for Spring-WS 4.1**; add imports as well as OXM and message factory beans in a complete application. For production, **normalize the endpoint to a `URI`**, derive scheme/host/port from `props.endpoint()`, and validate the URI against an allowlist rather than repeating a host literal as shown here. `retriesEnabled` is an application policy flag and has no effect on `HttpComponents5MessageSender` unless you wire it into your factory or retry component.

### Sensitive Values That Must Not Live in Public `application.yml`

- Keystore/truststore passwords, private key passwords.
- HTTP Basic/Proxy credentials.
- WS-Security `UsernameToken` passwords, signing keystore secrets.
- Access tokens or sensitive tenant details.

Place secrets in a secret manager or controlled environment with rotation, auditing, and access controls. Keeping timeouts, pool sizes, and URIs in versioned config does not mean committing secrets to the repository.

## 16. Logging, Tracing, and Metrics for the HTTP Client

To diagnose a "slow" request, break down timing at minimum:

~~~text
requestId=req-8f21
partner=orders-partner
stage=HTTP_SEND
elapsedMs=814
httpStatus=200
soapOutcome=SUCCESS
poolLeased=17
poolPending=3
~~~

This is an **illustrative application log format**, not a default Apache/Spring-WS format. Design metric collection from the actual client/connection manager alongside `WebServiceTemplate` or your tracing framework.

| Metric | Question answered |
| --- | --- |
| `http.client.requests` by partner/operation/outcome | Which partner is seeing elevated errors? |
| Latency p50/p95/p99 | Is service speed stable? |
| Pool leased/available/pending | Is the pool congested? |
| Connect/TLS errors | Are there network or certificate problems? |
| Lease timeouts | Are pending requests stalled by long-held connections? |
| Response/read timeouts | Is the partner slow or the network hanging? |
| SOAP Fault code/detail | Contract/business errors vs. server failures? |
| Retry attempts and idempotency outcomes | Are retries amplifying load or causing side effects? |

**Do not enable long-term TRACE logging of raw HTTP/SOAP bodies or `org.apache.hc.*` in production** when payloads contain customer data, WS-Security headers, or authorization credentials. For debugging, use an isolated environment, synthetic fixtures, and redaction filters.

## 17. Three-Tier Testing: OXM, SOAP Client, and Real Transport

### 17.1. Unit/Integration Testing with `MockWebServiceServer`

`MockWebServiceServer` tests `WebServiceTemplate` on the client side: verifying the generated request XML has the right QName and that responses/Faults are handled. Abbreviated example:

~~~java
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

MockWebServiceServer server =
        MockWebServiceServer.createServer(webServiceTemplate);

server.expect(payload(new StringSource(
        "<ord:GetOrderRequest xmlns:ord='urn:example:orders:v1'>" +
        "<ord:orderId>ORD-1024</ord:orderId>" +
        "</ord:GetOrderRequest>")))
    .andRespond(withPayload(new StringSource(
        "<ord:GetOrderResponse xmlns:ord='urn:example:orders:v1'>" +
        "<ord:orderId>ORD-1024</ord:orderId>" +
        "<ord:status>CONFIRMED</ord:status>" +
        "</ord:GetOrderResponse>")));

Object response =
        webServiceTemplate.marshalSendAndReceive(
                newOrderRequest("ORD-1024"));

// Assert response according to the actual JAXB binding.
server.verify();
~~~

This snippet assumes `webServiceTemplate` has OXM configured and `newOrderRequest` is a test fixture. **Do not conclude this test proves pooling, timeouts, or TLS**: `MockWebServiceServer` replaces transport with a mock sender and opens no real HTTPS connections.

### 17.2. Real HTTP Testing with a Mock SOAP Endpoint

To test `HttpComponents5MessageSender`, stand up a real HTTP(S) test server (such as an embedded server or wire-level test fixture) serving controlled SOAP responses.

Matrix:

| Scenario | Test server setup | Expected outcome |
| --- | --- | --- |
| Happy path | Valid SOAP 1.1 XML | Valid HTTP POST + SOAPAction + Body |
| SOAP 1.2 | 1.2 Envelope/Content-Type | Correct binding, no 415/VersionMismatch |
| Lease timeout | Small per-route pool, multiple slow requests | Pool wait expires and error is classified |
| Connect timeout | Unreachable target in controlled test env | Threads do not block indefinitely |
| Response timeout | Server intentionally delays response | Times out per config; no blind retry |
| Stale connection | Server/proxy closes keep-alive early | Pool handles/recovers per policy |
| Proxy route | Through test proxy | Correct host, port, CONNECT/auth policy |
| HTTP 502 HTML | Proxy returns non-SOAP response | Client separates HTTP/transport error from SOAP Fault |
| HTTP 500 SOAP Fault | Valid SOAP 1.1 Fault | Spring-WS receives and classifies Fault |
| Redirect | Server returns 302 to another host | No automatic leaking of secrets outside allowlist |
| HTTP header conflict | SOAP impl pre-sets length/transfer headers | Apache handles cleanly via `RemoveSoapHeadersInterceptor` |
| Concurrent load | Many SOAP POSTs to same route | Pool bounds by total/per-route with no leaks |

**Important:** a mock HTTP endpoint does not replace testing against the **real partner**, yet it validates sender/pool/timeout mechanics that `MockWebServiceServer` cannot faithfully simulate.

### 17.3. Testing TLS/mTLS and Certificates

To verify HTTPS transport:

1. Generate a test CA and certificate with a SAN matching the test hostname.
2. Start an HTTPS test server using its dedicated keystore.
3. Test **valid truststore**: handshake succeeds.
4. Test **wrong truststore/wrong hostname**: handshake must be rejected.
5. If mTLS is enabled, test missing client certificate, expired certificate, and untrusted issuer certificate.
6. Test certificate rotation alongside the connection pool: how do existing and new connections behave when server/keys change?
7. Test WS-Security signatures separately if required by the contract; TLS tests alone are insufficient.

Never enable trust-all or ignore-hostname in tests and claim TLS policy is verified.

### 17.4. Distinguishing Client and Server Tests

- `MockWebServiceServer`: tests a **SOAP client** using `WebServiceTemplate`.
- `MockWebServiceClient`: tests a **Spring-WS server endpoint**.
- HTTP mock/embedded HTTPS: tests **Apache HttpClient 5 transport**.
- End-to-end partner staging: tests **published WSDL/XSD, proxies, TLS/mTLS, WS-Security, and real interoperability**.

## 18. Troubleshooting `HttpComponents5MessageSender`

| Symptom | Primary suspect | What to check |
| --- | --- | --- |
| `NoClassDefFoundError: org/apache/hc/...` | Missing/mismatched Apache HttpClient 5 or HttpCore 5 | Dependency graph, BOM, runtime classpath |
| `HttpComponents5MessageSender` not found | Spring-WS version lacks this class | API version (available since 4.0.5) |
| `SimpleHttpComponents5MessageSender` not found | Running Spring-WS 4.0.x | Class introduced in 4.1 |
| IDE flags custom-client constructor deprecated | Spring-WS 4.1+ | Migrate to `SimpleHttpComponents5MessageSender` |
| `Content-Length header already present` or transfer header error | Custom client missing SOAP HTTP interceptor | `HttpComponents5ClientFactory.withDefaults()` or add `RemoveSoapHeadersInterceptor` |
| Lease timeout / high pool pending | Exhausted connections, slow partner, leak | Pool metrics, concurrency, request duration |
| `ConnectTimeoutException` | Target unreachable, firewall/proxy/DNS | Endpoint URL, network, connect timeout |
| `SocketTimeoutException` | Timed out waiting for response/socket I/O | Read/response timeout, upstream latency |
| `SSLHandshakeException` | Trust, hostname, cipher/protocol, or mTLS | Truststore, SAN, certificate chain, TLS handshake |
| `PKIX path building failed` | Certificate chain untrusted | Check CA/truststore; never use trust-all |
| HTTP 407 | Proxy demands authentication | Proxy credentials/scope/tunnel config |
| HTTP 401/403 | Wrong HTTP auth/authorization | HTTP credentials, scope, server policy |
| HTTP 404/405 while GET WSDL works | SOAP POST hitting wrong URL | `defaultUri`, proxy rewrite, WSDL `soap:address` |
| HTTP 415 | SOAP version/`Content-Type` mismatch | SOAP factory, 1.1/1.2 binding |
| HTTP 502/504, HTML body | Gateway/proxy failure | Proxy logs, upstream health; do not parse as SOAP Fault |
| SOAP Fault `VersionMismatch` | Wrong Envelope namespace | SAAJ factory/`SoapVersion` |
| JAXB unmarshal fails | Wrong response Body namespace/schema | JAXB/OXM, XSD; do not adjust the pool first |
| Retries create duplicate orders | HTTP/application retry lacks idempotency | Retry strategy, business idempotency key |
| Connection leak/high file descriptors | Client/pool created repeatedly or never closed | Bean lifecycle, pool manager ownership |

### Ordered Diagnostic Flow

~~~mermaid
flowchart TD
    A["SOAP call failed"] --> B{"Can open HTTPS connection?"}
    B -->|No| C["Sender, DNS, proxy, TLS/mTLS"]
    B -->|Yes| D{"Acquired lease from pool?"}
    D -->|No| E["Pool max, pending, timeout, leaks"]
    D -->|Yes| F{"HTTP POST hits right URL?"}
    F -->|No| G["defaultUri, redirect, proxy route"]
    F -->|Yes| H{"SOAP version / Content-Type valid?"}
    H -->|No| I["SAAJ factory and WSDL binding"]
    H -->|Yes| J{"Body, SOAPAction, and WS-Security valid?"}
    J -->|No| K["OXM, Headers, signature policy"]
    J -->|Yes| L{"SOAP response or HTTP error?"}
    L -->|SOAP Fault| M["Read Fault Code/Detail, business/security"]
    L -->|HTTP error| N["Status, proxy, upstream timeout"]
    L -->|SOAP success| O["Unmarshal JAXB, schema validation"]
~~~

This is a **diagnostic flow**, not an immutable internal sequence of Spring-WS. If a proxy returns HTTP 502, editing generated JAXB classes will not help. If SOAP response XML fails to parse, raising `maxTotalConnections` will not fix it. Always investigate at the **first failing layer**.

## 19. Hands-On Exercises

### Exercise 1 — Default Sender Configuration

Create an `HttpComponents5MessageSender` bean with 3 s connect timeout, 12 s read timeout, max total 80, and max per route 20 for one partner. Attach it to `WebServiceTemplate` alongside a JAXB marshaller. Send `GetOrderRequest` and verify the SOAP Body has the expected QName.

### Exercise 2 — Experiencing Pool Exhaustion

Use an HTTP test server that takes 2 seconds per request. Set pool per-route to 2, send 10 concurrent requests, and observe `leased`/`pending`. Add a 1-second `connectionRequestTimeout` via `HttpComponents5ClientFactory`. Explain why connect timeout is not lease timeout.

### Exercise 3 — Comparing Spring-WS 4.0.x and 4.1.x

Read the version-specific Javadoc to verify when `HttpComponents5MessageSender(HttpClient)` was deprecated and when `SimpleHttpComponents5MessageSender` was introduced. Write a configuration using 4.1's `withDefaults()` and explain the purpose of `RemoveSoapHeadersInterceptor`.

### Exercise 4 — TLS/mTLS Connectivity

Create an HTTPS test server with a certificate containing the right SAN. Configure a strict truststore and test replacing it with a wrong truststore; if the partner mandates mTLS, add a client keystore. Never use trust-all, and distinguish the mTLS certificate from the SOAP signature certificate.

### Exercise 5 — Retries and Idempotency

Simulate a server that creates an order while the connection drops before the response returns. Have the client resend `PlaceOrder`. Design an idempotency key and status query mechanism to prevent creating a duplicate order while keeping WS-Security timestamp/replay policies enabled.

### Exercise 6 — `Content-Length`/`Transfer-Encoding`

Build a `CloseableHttpClient` without the SOAP remove-header interceptor and test a request with a SOAP implementation that pre-populates HTTP transfer headers. Add `HttpComponents5ClientFactory.RemoveSoapHeadersInterceptor` and compare outcomes. Explain why this interceptor operates at the HTTP layer rather than touching SOAP XML Headers.

### Exercise 7 — Layered Testing

Use `MockWebServiceServer` to test JAXB payloads and SOAP Faults. Next, use an embedded HTTP(S) server to test timeouts/pooling/redirects. Finally, test partner staging against the published WSDL, TLS/mTLS, WS-Security, and real certificate trust.

### Exercise 8 — Multiple Partners

Design two SOAP clients: Partner A uses SOAP 1.1 and mTLS; Partner B uses SOAP 1.2, WS-Security, and MTOM. Decide which components to isolate (marshaller, factory, sender, `SSLContext`, pool) and what resource limits keep an overloaded Partner B from slowing down Partner A.

## 20. Production Checklist

| Area | Requirement to satisfy |
| --- | --- |
| **Versions** | Spring-WS supports `HttpComponents5MessageSender`; Apache HttpClient 5/Core 5 aligned |
| **API** | 4.1+ uses Simple sender when supplying a custom `HttpClient`; no reliance on deprecated constructors |
| **Contract** | SOAP version, WSDL port, QName, SOAPAction, and endpoint URL verified |
| **Pool** | Max total/per-route, lease timeout, TTL/idle eviction, leased/available/pending metrics |
| **Timeouts** | Finite connect, response/read, pool lease, and overall deadline aligned with SLA |
| **HTTP headers** | `RemoveSoapHeadersInterceptor` present when building a custom Apache client |
| **Retries** | No automatic retries on side-effecting SOAP POSTs; contract-aligned idempotency/reconciliation |
| **TLS/mTLS** | Truststore, keystore, hostname verification, certificate rotation, and strict policy |
| **Proxy/auth** | Target and proxy allowlists; strict auth scope; no credential leaks via redirects |
| **SOAP security** | WS-Security signature/encryption/timestamp/replay policies separate from TLS |
| **XML** | Safe XML parser/OXM, XSD validation, and payload/attachment limits |
| **Resource lifecycle** | Shared client/pool reused, closed once at shutdown, never created per request |
| **Observability** | Latency p95/p99, connection metrics, SOAP Fault codes, correlation IDs, redacted logs |
| **Testing** | `MockWebServiceServer` for SOAP payloads; HTTP(S) integration for sender/pool; partner interop |

## 21. Official References for API Verification

Setter names, constructors, and class locations can vary by version. When applying to a project, check directly:

- [Spring-WS 4.1 — HttpComponents5MessageSender](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/transport/http/HttpComponents5MessageSender.html): constructors, `Duration` timeouts, pool settings, deprecated APIs.
- [Spring-WS 4.1 — SimpleHttpComponents5MessageSender](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/transport/http/SimpleHttpComponents5MessageSender.html): accepting Apache `HttpClient` or `HttpComponents5ClientFactory`.
- [Spring-WS 4.1 — HttpComponents5ClientFactory](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/transport/http/HttpComponents5ClientFactory.html): `withDefaults()`, builder customizers, timeout/pool settings, and SOAP HTTP header interceptor.
- [Spring-WS 4.0 — HttpComponents5MessageSender](https://docs.spring.io/spring-ws/docs/4.0.12/api/org/springframework/ws/transport/http/HttpComponents5MessageSender.html): comparing APIs when the project has not yet upgraded to 4.1.
- [Apache HttpClient 5 — migration to classic APIs](https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/migration-to-classic.html): HTTP connection manager, pool, TLS, timeouts, and request config.

**Conclusion:** `HttpComponents5MessageSender` brings **Apache HttpClient 5** into the SOAP sending pipeline of **SPRING_WEB_SERVICES**, addressing HTTP connection pooling, timeouts, TLS/mTLS, proxies, and transport configuration. On **Spring-WS 4.1+**, use the default sender and setters for common requirements; when a custom Apache `HttpClient` is needed, prefer **`SimpleHttpComponents5MessageSender` paired with `HttpComponents5ClientFactory.withDefaults()`** or a self-configured client with the proper HTTP header interceptor. Even with an optimized transport, the SOAP client must still honor WSDL/XSD, JAXB/OXM, SOAP Faults, and WS-Security policies. Sustainable integration comes from **placing configuration at the right layer, bounding resources, and testing both SOAP payloads and real HTTP(S) connectivity**.
