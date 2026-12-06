# JdkHttpClientMessageSender and Version-Specific Support Verification

In **Spring Web Services (Spring-WS)**, a SOAP client cannot send XML over the network with `Jaxb2Marshaller` or `WebServiceTemplate` alone. Between the JAXB object and the server sits a **transport** layer responsible for opening a connection, issuing an HTTP POST, sending the SOAP Envelope, receiving the HTTP response, and handing data back to the SOAP message factory. One option for this layer is **`JdkHttpClientMessageSender`**, backed by the JDK's `java.net.http.HttpClient`.

This topic belongs to the **HTTP and Connections** chapter of the `SPRING_WEB_SERVICES` module: contract-first SOAP development with XSD/WSDL, JAXB, endpoints, clients, interceptors, SOAP Faults, XML security, WS-Security, certificates, and compatibility testing. This lesson focuses on **verifying support against your exact Spring-WS version** and choosing/configuring an appropriate HTTP message sender rather than guessing from library names.

> **Key point:** Never equate the JDK having `java.net.http.HttpClient` with your running Spring-WS version having `org.springframework.ws.transport.http.JdkHttpClientMessageSender`. The JDK provides the underlying HTTP client; Spring-WS must supply the **`WebServiceMessageSender` adapter implementation** so `WebServiceTemplate` can use it.

The Java examples below illustrate an application on JDK 17+, a Spring-WS version containing the class, SOAP 1.1, and an XSD-generated JAXB model. Endpoint URLs, JAXB packages, timeouts, and TLS policies are example values to replace per real project.

## 1. Where `JdkHttpClientMessageSender` Sits in a SOAP Client

A contract-first SOAP call chain typically flows through these layers:

~~~mermaid
flowchart TD
    A["Java Service / JAXB request"] --> B["WebServiceTemplate"]
    B --> C["Marshaller + SOAP MessageFactory"]
    C --> D["ClientInterceptor / WS-Security"]
    D --> E["WebServiceMessageSender"]
    E --> F["JdkHttpClientMessageSender"]
    F --> G["java.net.http.HttpClient"]
    G --> H["DNS / proxy / TCP / TLS / HTTP"]
    H --> I["SOAP endpoint / gateway"]
    I --> J["HTTP response: status + bytes"]
    J --> K["SOAP parser / Fault resolver / Unmarshaller"]
    K --> A
~~~

This diagram groups steps by responsibility and does not promise the exact internal order of every interceptor/callback. Keep responsibilities clearly separated:

| Component | Role | Not responsible for |
| --- | --- | --- |
| `WebServiceTemplate` | Coordinates request sending/response receiving and applies callbacks and fault resolvers. | Does not deduce SOAP operation logic from Java method names. |
| `Jaxb2Marshaller` | Converts Java objects to XML payloads and vice versa. | Does not open HTTP connections or verify TLS. |
| `SaajSoapMessageFactory` / Axiom | Creates/parses SOAP Envelope, Header, Body/Fault. | Does not decide proxies or connect timeouts. |
| **`JdkHttpClientMessageSender`** | Bridges `WebServiceTemplate` to JDK `HttpClient` via Spring-WS's transport interface. | Does not generate WSDLs, marshal JAXB, or create WS-Security signatures. |
| `java.net.http.HttpClient` | Manages HTTP protocol, connections, proxies, TLS, redirects, and JDK-appropriate options. | Does not understand SOAP payload QNames or XSD. |
| `ClientInterceptor` / security layer | Adds/verifies SOAP messages, headers, and WS-Security as configured. | Does not adjust JDK HTTP client timeouts itself. |
| SOAP server `MessageDispatcherServlet` | Receives requests and routes them to `@Endpoint`. | Does not change merely because the client swaps message senders. |

**Changing the message sender changes the client's connection layer.** WSDL/XSD and JAXB DTOs do not change on their own, yet timeouts, TLS, HTTP versions, proxies, authentication, and status handling can shift; integration tests are therefore mandatory.

### 1.1. Transport URL Differs from WSDL URL

Suppose the WSDL is published at:

~~~text
GET https://orders.example.test/ws/orders.wsdl
~~~

while `soap:address` inside the WSDL declares:

~~~xml
<soap:address location="https://orders.example.test/ws"/>
~~~

Then the SOAP client typically sends:

~~~http
POST /ws HTTP/1.1
Host: orders.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/CreateOrder"
~~~

**Do not send a SOAP POST to `/ws/orders.wsdl` simply because that URL downloads the contract.** `setDefaultUri(...)` on `WebServiceTemplate` must be the environment-specific SOAP endpoint address, never defaulting to the WSDL GET URL.

## 2. Verify the Class Actually Exists in Your Running Version

This is a **mandatory** step before copying configuration. Different Spring-WS releases support different transports and may change setters or constructors across releases.

### 2.1. Milestones Verifiable from Official Javadocs

| Spring-WS line/release | Evidence from API docs | Safe conclusion |
| --- | --- | --- |
| **4.0.4** | The *All Classes and Interfaces* index for this release **does not list** `JdkHttpClientMessageSender`. | **Do not assume** this class exists on a 4.0.4 classpath. |
| **4.0.6** | This Javadoc **includes** `JdkHttpClientMessageSender`, default/`HttpClient` constructors, and `Duration` timeout setters. | Configurable if dependencies/runtime match. |
| **4.0.9, 4.0.17** | Javadocs for these releases include the adapter class. | Still check Javadoc for the **exact patch version**. |
| **4.1.4** | Javadoc has the class, `setHttpClient`, `setConnectionTimeout`, `setRequestTimeout`, and constructors. | Clear API evidence for 4.1.4. |
| **5.0.0-M1** | Milestone Javadoc still includes the class. | A milestone only proves **that specific milestone**, not future patches or upgrade paths. |

An easily misunderstood detail: Javadoc in supporting versions displays **`Since: 4.0`**. That is API-line metadata, **not proof that the class exists in every 4.0.0–4.0.4 release**. Always check the JAR/Javadoc for the **exact release version**, rather than inferring from `@since` or the `current` docs branch.

Reference pages (titles and contents may evolve as the site updates):

- [Spring-WS 4.0.4 — class list](https://docs.spring.io/spring-ws/docs/4.0.4/api/allclasses-index.html).
- [Spring-WS 4.0.6 — JdkHttpClientMessageSender](https://www.springframework.org/spring-ws/docs/4.0.6/api/org/springframework/ws/transport/http/JdkHttpClientMessageSender.html).
- [Spring-WS 4.1.4 — JdkHttpClientMessageSender](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/transport/http/JdkHttpClientMessageSender.html).
- [Spring-WS 5.0.0-M1 — JdkHttpClientMessageSender](https://docs.spring.io/spring-ws/docs/5.0.0-M1/api/org/springframework/ws/transport/http/JdkHttpClientMessageSender.html).
- [Spring-WS 4.1.4 — Reference, HTTP transports](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/).

### 2.2. Actual Resolved Dependencies Matter More Than Starter Names

When a project uses a Spring Boot SOAP starter, a **BOM/dependency management** selects the `spring-ws-core` version. Never infer support solely from the starter name or Spring Boot version without checking the **resolved dependency**.

Example inspection commands **to run in your own project**:

~~~bash
# Maven: check which spring-ws-core version resolves in the dependency tree.
./mvnw dependency:tree -Dincludes=org.springframework.ws:spring-ws-core

# Gradle: inspect the exact dependency and selected version.
./gradlew dependencyInsight --dependency spring-ws-core --configuration runtimeClasspath
~~~

These commands are **guidance**, not output from analyzing any current repository; Maven/Gradle wrapper paths may vary per project. Look for:

- Exact `org.springframework.ws:spring-ws-core` version.
- Version overrides or transitive dependency conflicts.
- Active Spring Framework, Spring Boot, JAXB/Jakarta API, and JDK versions.
- Whether multiple Spring-WS JARs of different versions sit on the runtime classpath.

Seeing `import org.springframework.ws.transport.http.JdkHttpClientMessageSender;` compile in the IDE does not prove production runs cleanly if test/dev and deployment dependencies differ.

### 2.3. Inspect the Class Inside the JAR Instead of Guessing

After identifying **the exact `spring-ws-core` JAR being packaged**, check whether it contains the class:

~~~bash
jar tf spring-ws-core-<actual-version>.jar | grep 'JdkHttpClientMessageSender.class'
~~~

The command above illustrates shell syntax with `grep`; on Windows you can use `findstr`. Replace `<actual-version>` with the real version string rather than typing it literally. Use `javap` or the matching Javadoc to verify constructors and setters:

~~~bash
javap -classpath spring-ws-core-<actual-version>.jar org.springframework.ws.transport.http.JdkHttpClientMessageSender
~~~

On the JDK module path, `java.net.http.HttpClient` belongs to module `java.net.http`. If your application defines `module-info.java`, declare the required module and verify Spring modules as well; for typical Spring Boot classpath applications, you do not need to create a module descriptor just to use the JDK client.

### 2.4. When Unsupported: Never Copy a Class from Another JAR

If your running version **does not have** the sender:

1. Pick `HttpUrlConnectionMessageSender` or another sender supported by that version, or upgrade Spring-WS via a supported BOM.
2. Never copy a `JdkHttpClientMessageSender.class` from a newer release onto an older classpath to "patch in" the feature; binary compatibility can break.
3. Never apply code calling `setRequestTimeout(Duration)` to another sender that uses a different timeout API.
4. After upgrading versions, re-test SOAP 1.1/1.2, JAXB, Faults, security headers, TLS, and interoperability—not just imports.

**Verification takeaway:** proceed with configuration only when the class/API genuinely exists in `spring-ws-core` and your JDK/runtime are compatible. Never choose based on guesses from `current` documentation.

## 3. `JdkHttpClientMessageSender` API and Connection Lifecycle

In Spring-WS releases that include it (e.g., 4.0.6 and 4.1.4), the fully qualified name is:

~~~java
org.springframework.ws.transport.http.JdkHttpClientMessageSender
~~~

It implements `WebServiceMessageSender`, using `java.net.http.HttpClient` to send **HTTP POST** requests carrying SOAP messages. Two published constructors:

~~~java
// Create sender letting Spring-WS configure a default HttpClient.
JdkHttpClientMessageSender sender1 = new JdkHttpClientMessageSender();

// Supply an application-configured HttpClient.
HttpClient httpClient = HttpClient.newHttpClient();
JdkHttpClientMessageSender sender2 =
        new JdkHttpClientMessageSender(httpClient);
~~~

In this Java example `HttpClient` is imported from `java.net.http.HttpClient`, **not** `org.apache.http.client.HttpClient` or `org.apache.hc.client5.http.classic.HttpClient`.

Key APIs published in the 4.1.4 Javadoc:

| API | Kind | Purpose |
| --- | --- | --- |
| `JdkHttpClientMessageSender()` | Constructor | Uses the sender's default JDK HTTP client configuration path. |
| `JdkHttpClientMessageSender(HttpClient)` | Constructor | Supplies an externally configured HTTP client. |
| `setHttpClient(HttpClient)` | Setter | Replaces the HTTP client object used by the sender. |
| `setConnectionTimeout(Duration)` | Setter | Configures connection timeout per the implementation mechanism. |
| `setRequestTimeout(Duration)` | Setter | Configures request timeout per the implementation mechanism. |
| `createConnection(URI)` | Method | Creates a `WebServiceConnection` to the URI. |
| `afterPropertiesSet()` | Lifecycle | Validates/initializes state when the Spring bean is created. |

**Important:** `createConnection(URI)` is a framework API and should not be called manually to bypass `WebServiceTemplate` in normal SOAP clients. Let Spring manage the sender bean and lifecycle so the framework handles SOAP serialization, Faults, callbacks, and connection cleanup.

### 3.1. Minimal Configuration with the Default Sender

~~~java
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.JdkHttpClientMessageSender;

@Configuration
public class JdkSenderConfig {

    @Bean
    public JdkHttpClientMessageSender jdkSender() {
        JdkHttpClientMessageSender sender =
                new JdkHttpClientMessageSender();

        sender.setConnectionTimeout(Duration.ofSeconds(3));
        sender.setRequestTimeout(Duration.ofSeconds(15));
        return sender;
    }
}
~~~

This snippet configures **timeouts on the sender** using the default initialization path. It **does not yet** prove `WebServiceTemplate` uses that bean. Wire the bean to the template in the next section.

**Do not mix up units**: the JDK sender accepts `java.time.Duration`, not `int` milliseconds. Other senders such as Apache or `HttpURLConnection` in other versions expose different setters. If copying legacy `setReadTimeout(5000)` fails on the JDK sender API, you have a class/version mismatch.

### 3.2. One `HttpClient` Can Serve Many Requests

`java.net.http.HttpClient` is designed for reuse. Do not create a new client for **every** SOAP request without strong reason, as doing so forfeits connection reuse and increases socket/TLS handshakes and resource overhead.

Typical pattern:

~~~text
Spring singleton bean: java.net.http.HttpClient
       |
       +-- Spring-WS JdkHttpClientMessageSender bean
                  |
                  +-- WebServiceTemplate
                         |
                         +-- SOAP call 1
                         +-- SOAP call 2
                         +-- SOAP call N
~~~

The JDK client can manage internal keep-alive and connection reuse, yet **pooling depth, connection lifetimes, TLS session reuse, and connection counts** still depend on the JDK, HTTP version, proxies, server, and load. Never claim that using the JDK sender automatically provides the same explicit pool capacities or lease timeouts as Apache HttpClient.

Likewise, never mutate configuration on a sender shared across concurrent calls. Finish configuring the bean before serving traffic; transport reconfiguration normally requires a controlled rollout and tests.

### 3.3. JDK `HttpClient` Does Not Make `WebServiceTemplate` Asynchronous

Even though `java.net.http.HttpClient` has `sendAsync`, Spring-WS `WebServiceTemplate.marshalSendAndReceive(...)` remains a **synchronous call** by template contract. Swapping the message sender does not turn an endpoint call into a reactive stream or non-blocking API.

If asynchronous execution is required, design it at the orchestration/executor/queue layer with concurrency limits and context propagation rather than assuming "JDK HttpClient = async SOAP". For side-effecting SOAP operations, retries and timeouts still require idempotency.

## 4. Wiring the Sender Properly into `WebServiceTemplate`

Below is a **contract-first** SOAP client configuration using a JAXB model generated from XSD in package `com.example.orders.contract`:

~~~java
package com.example.orders.config;

import java.time.Duration;
import java.net.http.HttpClient;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.http.JdkHttpClientMessageSender;

@Configuration
public class OrdersSoapClientConfig {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.contract");
        return marshaller;
    }

    @Bean
    public HttpClient ordersJdkHttpClient() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .version(HttpClient.Version.HTTP_1_1)
                .build();
    }

    @Bean
    public JdkHttpClientMessageSender ordersMessageSender(
            HttpClient ordersJdkHttpClient) {
        JdkHttpClientMessageSender sender =
                new JdkHttpClientMessageSender(ordersJdkHttpClient);
        sender.setRequestTimeout(Duration.ofSeconds(15));
        return sender;
    }

    @Bean
    public WebServiceTemplate ordersTemplate(
            Jaxb2Marshaller ordersMarshaller,
            JdkHttpClientMessageSender ordersMessageSender) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setDefaultUri("https://orders.example.test/ws");
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        template.setMessageSender(ordersMessageSender);
        return template;
    }
}
~~~

**Assumptions:**

- The Spring-WS runtime contains `JdkHttpClientMessageSender` and JAXB classes from `orders.xsd` carry matching metadata.
- `orders.example.test` is only an illustrative hostname, not a live service.
- The WSDL binding uses **SOAP 1.1**, so the example favors HTTP/1.1 on the client to reduce interoperability variables; this is not a universal rule that SOAP only runs over HTTP/1.1.
- `Jaxb2Marshaller` may need different settings if XJC generates `JAXBElement` or multiple packages; declaring a context path does not generate Java classes on its own.
- Timeouts, TLS/proxy/authentication, and connection reuse must fit real SLAs rather than blindly copying 3/15 seconds from the example.

Key distinction: **`setMessageSender(ordersMessageSender)` on the template** is what ensures the client uses that sender. Merely declaring `@Bean JdkHttpClientMessageSender` in the `ApplicationContext` **does not necessarily** switch every `WebServiceTemplate` to use it.

### 4.1. Avoid Ambiguous Overlapping Connection Timeout Configuration

When **building `HttpClient` manually** with `HttpClient.newBuilder().connectTimeout(...)`, set the connect timeout on the JDK builder as shown rather than assuming `sender.setConnectionTimeout(...)` alters an already-built client. JDK `HttpClient` follows the builder pattern; once built, connection/TLS/proxy choices cannot be mutated arbitrarily.

Pick **one of two paths**:

1. **Default sender:** `new JdkHttpClientMessageSender()` and use the setters supported by your exact Javadoc.
2. **Custom client:** build `HttpClient` with `connectTimeout`, proxy, SSL context, redirects, executor, etc., pass it to the constructor or `setHttpClient(...)`, and set request timeout via the sender API.

Do not mix both paths without checking precedence and implementation details in your exact version.

### 4.2. Sending `SOAPAction` per WSDL Binding

`JdkHttpClientMessageSender` does not infer `SOAPAction` from Java class or method names. For SOAP 1.1, you can use `SoapActionCallback`:

~~~java
import org.springframework.ws.soap.client.core.SoapActionCallback;

Object reply = ordersTemplate.marshalSendAndReceive(
    createOrderRequest,
    new SoapActionCallback("urn:example:orders:v1/CreateOrder")
);
~~~

`ordersTemplate` and `createOrderRequest` are existing application objects/beans; `SOAPAction` is an **illustrative value**—verify `soap:operation soapAction` in the real WSDL. SOAP 1.2 represents actions differently in the HTTP media type and SOAP processing; do not copy SOAP 1.1's `text/xml`/`SOAPAction` to every binding.

### 4.3. Single Sender vs. Multiple Senders on a Client

`WebServiceTemplate` supports registering one message sender or multiple senders by URI/transport in versions providing that API. For a single HTTPS SOAP endpoint, **one sender** is easiest to reason about and monitor.

If an application uses both HTTP and JMS transports or separate senders for distinct targets, verify URI-based sender selection behaves as framework-supported. Never register two senders that both support `https` expecting the framework to fail over automatically when one fails; failover/retry requires dedicated, tested logic.

### 4.4. Swapping the Sender Does Not Swap the Message Factory

~~~text
WebServiceTemplate
  ├── messageFactory: SaajSoapMessageFactory / AxiomSoapMessageFactory
  ├── marshaller: Jaxb2Marshaller
  ├── messageSender: JdkHttpClientMessageSender
  ├── faultResolver: SOAP Fault strategy
  └── interceptors: security, tracing, validation (as configured)
~~~

A client handling SOAP 1.2 must configure the matching SOAP message factory and contract binding. **There is no `setSoapVersion(...)` on the JDK sender to switch SOAP versions**: that belongs to the SOAP message factory. Similarly, SOAP Faults are parsed and handled by the SOAP stack and fault resolver, not automatically by JDK `HttpClient`.

## 5. Timeouts: Connect, Request, and End-to-End Deadlines

A common integration mistake is calling every limit a "read timeout." On the JDK HTTP client and Spring-WS adapter, distinguish:

| Concept | Conceptual start/end | Where typically configured |
| --- | --- | --- |
| **Connect timeout** | Wait limit for establishing a new connection where applicable. | `HttpClient.Builder.connectTimeout(Duration)` or supported sender setter. |
| **Request timeout** | Budget for sending the request and receiving the result per JDK/sender mechanics. | `JdkHttpClientMessageSender#setRequestTimeout(Duration)`. |
| **DNS timeout** | Hostname resolution latency. | Not strictly bounded by connect timeout across all JDKs/environments by default. |
| **TLS handshake** | TLS negotiation, hostname, and certificate trust checks. | Depends on JDK HTTP client, SSL stack, and request lifecycle limits. |
| **End-to-end deadline** | Total business time allowed for a call, including retries/backoff. | Application/orchestration layer, not a single setter. |
| **Proxy/gateway timeout** | Limits at reverse proxy, LB, or API gateway. | Separate infrastructure configuration. |

Never claim "`setRequestTimeout(Duration.ofSeconds(15))` guarantees the entire transaction terminates at exactly 15 seconds" in every scenario. DNS, TLS, HTTP/2 negotiation, scheduling, queues, body reads/serialization, retries, and intermediaries all influence when exceptions surface.

### 5.1. Time-Budget Breakdown Example

Suppose a business flow permits roughly **20 seconds** for the Orders SOAP step:

~~~text
Total budget                     20 s
 ├─ Prepare/marshal SOAP         ~1 s
 ├─ HTTP connect                 ~3 s (when opening a new connection)
 ├─ Request/response             ~12 s
 └─ Retry/backoff/processing     remaining budget
~~~

These figures only illustrate **budgeting**, not a general measurement or SLA. If each retry gets a 15-second request timeout across 3 attempts, total runtime can far exceed 20 seconds. Bound **total execution time**, retry counts, and respect caller deadlines.

### 5.2. A Timeout Does Not Prove the Server Did Not Process the Request

~~~mermaid
sequenceDiagram
    participant C as Spring-WS client
    participant S as Orders SOAP
    participant D as Database

    C->>S: CreateOrder, idempotencyKey=op-42
    S->>D: Commit order
    D-->>S: orderId=ORD-000184
    Note over C,S: Response lost or timed out
    C->>S: Retry with same idempotencyKey (if contract allows)
    S->>D: Look up result by key
    D-->>S: ORD-000184
    S-->>C: Return existing result
~~~

If `WebServiceTemplate` throws a network/timeout exception after sending the request, classify it as **outcome unknown**, never assuming the server did not commit. A Correlation ID aids tracing; only an **idempotency key** backed by proper transaction storage mitigates duplicate orders or payments.

## 6. HTTP Version, Redirects, and SOAP Compatibility

### 6.1. HTTP/1.1 or HTTP/2?

JDK `HttpClient` can use HTTP/2 when the server/proxy supports it; the builder's HTTP version is a **preference/strategy**, not a guarantee every hop uses that protocol. To minimize variables with SOAP gateways or legacy systems, section 4 uses:

~~~java
HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .build();
~~~

If your infrastructure has been tested with HTTP/2, evaluate the matching configuration. SOAP 1.1/1.2 is the **SOAP version**, distinct from HTTP/1.1 or HTTP/2. A SOAP 1.1 message can travel over HTTP/2 if the binding/stack supports it; never conflate the two version axes.

### 6.2. Redirects Should Not Be Automatic by Default for SOAP POSTs

The JDK client allows configuring redirect behavior:

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

With SOAP POST, redirects can alter the destination endpoint or request handling depending on HTTP status, policy, and client implementation. Automatically redirecting to another hostname also risks **leaking credentials, message metadata, or sending business commands to the wrong target**.

Safe practice: configure the **right SOAP address** upfront, enforce HTTPS and an endpoint allowlist; if a partner requires redirects, verify the new URI/host/scheme, security, and POST handling in integration tests. Never enable follow-all redirects just to silence `301/302` responses from a proxy.

### 6.3. Keep-Alive and Connection Reuse

A shared `HttpClient` can usually reuse connections. However, that **does not** provide explicit max-connection caps, TTL, eviction, or pool-shutdown APIs like Apache HttpClient. When performance or operations require granular pool control, evaluate your JDK version and backend and choose Apache `HttpComponents5MessageSender` if better suited.

Common causes of lost reuse: creating a new client per call, proxies closing idle connections, server keep-alive limits, changing TLS/certificate configs, DNS/load-balancing shifts, or improper retries. Measure new connections, TLS handshakes, p95/p99 latency, and HTTP statuses on real infrastructure.

## 7. Proxies, TLS, Certificates, and HTTP Authentication

In enterprise environments, a SOAP client may traverse corporate proxies, API gateways, VPNs, or mTLS. A sender using JDK `HttpClient` must obey the environment's **network and trust policies**, not merely work on `localhost`.

### 7.1. Configuring Proxies with JDK APIs

`java.net.http.HttpClient.Builder` supports `ProxySelector`. Directional example:

~~~java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .proxy(ProxySelector.of(
            new InetSocketAddress("proxy.example.test", 8080)))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

The proxy address is illustrative, not a live proxy. In production, use managed addresses/ports, explicit `nonProxyHosts`/internal routing rules, and clear per-destination proxy policies. Avoid mutating global JVM proxy properties inside a SOAP helper when multiple HTTP clients share the process.

If the proxy requires authentication, design an `Authenticator`/credential provider suited to your stack and proxy type; never put usernames/passwords in URLs, header logs, or source code. **Proxy authentication is distinct from SOAP Envelope WS-Security.**

### 7.2. HTTPS and Truststores

When calling:

~~~text
https://orders.example.test/ws
~~~

the JDK HTTP client must complete the TLS handshake, verifying certificate chains, hostnames, and trust anchors as configured. You can supply an `SSLContext` built from valid truststores/keystores:

~~~java
import javax.net.ssl.SSLContext;
import java.net.http.HttpClient;

// sslContext is initialized by the system from trusted truststores/keystores
// and certificate policies—never use trust-all.
SSLContext sslContext = trustedSslContext;

HttpClient client = HttpClient.newBuilder()
        .sslContext(sslContext)
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

This is an **illustrative configuration snippet**; `trustedSslContext` must be provisioned through the application's secure configuration mechanism. Avoid patterns like a `TrustManager` that accepts every certificate or disabling hostname verification: they break trust boundaries and risk sending SOAP data and tokens to spoofed endpoints.

For **mTLS**:

- The client needs key material/a client certificate to authenticate to the server.
- The client must still **verify the server certificate** via valid trust material.
- The server/gateway must check the chain, certificate usage/EKU, identity mapping, and authorization.
- Certificates need full lifecycle management: expiration, rotation, revocation, key permissions, and secret storage.

`JdkHttpClientMessageSender` simply uses the configured HTTP client; it does not issue, sign, or distribute certificates itself.

### 7.3. HTTP Authentication Is Not WS-Security

| Component | Layer | Examples | Responsibility |
| --- | --- | --- | --- |
| HTTP Basic/Bearer authentication | HTTP header/proxy/app gateway. | `Authorization: Basic ...` or `Bearer ...`. | Agreed HTTP sender/callback/transport config. |
| Proxy authentication | HTTP proxy. | `Proxy-Authorization` or JDK `Authenticator`. | Use only with trusted proxies. |
| TLS/mTLS | TLS handshake. | Certificate chain, client key, truststore. | JDK SSL stack/infra. |
| WS-Security | **SOAP Header**. | `wsse:UsernameToken`, `ds:Signature`, timestamp, encryption. | SOAP security interceptor/policy, e.g., WSS4J. |
| Correlation/trace context | SOAP/HTTP metadata. | `CorrelationId`, `traceparent`. | Tracing, **not a credential**. |

Some partners require **both mTLS and WS-Security**. Switching from `HttpComponents5MessageSender` to the JDK sender **does not automatically guarantee WS-Security policy compatibility**. Verify step order: constructing SOAP Headers/security, signing and encrypting the message, sending over HTTPS, and handling SOAP Fault/security responses. Never alter a signed message in a callback not designed to re-sign it.

### 7.4. Certificate Errors Usually Have No SOAP Fault

If the JDK client throws `SSLHandshakeException` upon untrusted certificates, there is likely **no HTTP response and no SOAP response message**. Classify this as a TLS/transport error, never turning it into a `SOAP Sender Fault` or `Client Fault`.

If HTTP connects successfully yet the server returns a SOAP Fault for a bad `UsernameToken` or signature, that is a SOAP message security error. The two cases require completely different fixes: **truststore/hostname/certificates** versus **SOAP Header/security policy/clock skew**.

### 7.5. Restrict Destination Addresses and Prevent SSRF

A SOAP integration client should call a configured endpoint allowlist rather than accepting arbitrary URLs from user requests. Allowing external callers to override the endpoint URI lets attackers probe metadata services or internal networks via the JDK HTTP client.

Recommended controls:

- Allowlist `https` scheme, hostnames, and ports per environment.
- Block loopback, link-local, and internal/metadata endpoints when they are not valid business targets.
- Never follow redirects blindly; if allowed, revalidate every redirect target.
- Govern DNS resolution, proxy behavior, and outbound egress at the infrastructure layer.
- Never construct a connection URI from unvalidated/unauthorized request data.
- Enforce size limits on SOAP requests, responses, and attachments to prevent resource exhaustion.

Keep **"the destination address must be trusted"** separate from **"the request XML must pass XSD."** XSD validation does not stop SSRF if the application picks the endpoint URI from a Body field.

## 8. Comparing Spring-WS HTTP Message Senders

`JdkHttpClientMessageSender` is not the only option. The Spring-WS 4.1.x reference describes `HttpUrlConnectionMessageSender` as the default implementation alongside JDK `HttpClient` and Apache HttpClient senders. Exact class names can vary across Spring-WS generations.

| Sender | Foundation | When to consider | Limits / things to verify |
| --- | --- | --- | --- |
| `HttpUrlConnectionMessageSender` | JDK `HttpURLConnection`. | Simple projects sticking to defaults with modest connection needs. | Version-dependent timeout, auth, and TLS controls; not the same as JDK `HttpClient`. |
| **`JdkHttpClientMessageSender`** | `java.net.http.HttpClient`. | Modern standard JDK HTTP client with builder config and connection reuse. | Class/API must exist in your Spring-WS version; test proxy, redirect, and timeout behavior. |
| `HttpComponents5MessageSender` | Apache HttpClient 5. | Need pool management, HTTP auth, policies, or rich instrumentation. | Needs matching Apache dependencies; API differs from JDK. |
| `SimpleHttpComponents5MessageSender` | Externally supplied Apache HttpClient 5. | Reusing a pre-customized Apache client on supporting versions. | Verify constructor/setters and lifecycle owner. |
| `HttpComponentsMessageSender` (legacy branches) | Older-generation Apache HttpClient. | Maintaining legacy systems on supporting versions. | Do not mechanically copy to HttpComponents5. |
| `ClientHttpRequestMessageSender` | Spring `ClientHttpRequestFactory`. | Leveraging a framework-supported HTTP request factory. | Distinct adapter; never assume it uses JDK `HttpClient` by default. |

**Selection is not based on speed alone.** If a service requires complex auth/proxies, granular pooling controls, wire-level instrumentation, large streaming, or fine TLS management, compare the JDK sender and Apache sender in **load tests on real infrastructure**.

### 8.1. Why Not Switch Senders Just Because of "HTTP/2"?

A SOAP server or corporate proxy may be tuned for HTTP/1.1, enforce legacy connection-close rules, or handle chunked bodies uniquely. JDK `HttpClient` supports HTTP/2, yet **JDK-level HTTP/2 support does not prove every hop to the SOAP server is compatible**.

When evaluating, measure:

- New connections/TLS handshakes, p50/p95/p99 latency.
- Throughput and concurrency caps.
- HTTP status distribution, SOAP Fault rates, timeout rates.
- Behavior with proxies, packet loss, expired certificates, and redirects.
- Peak heap/GC across JAXB payloads, SOAP Envelopes, and MTOM attachments.
- Retry rates, duplicate side effects, and time-to-recovery.

If an existing sender meets SLAs and compatibility demands are strict, there is no urgency to switch immediately.

### 8.2. Never Manage Connections Directly Like Raw HTTP Requests

`WebServiceMessageSender` creates `WebServiceConnection` for Spring-WS. `WebServiceTemplate` owns the workflow of sending messages, reading responses, and managing connections per Spring-WS contract. Avoid:

~~~java
// Discouraged: manually opening a connection and bypassing WebServiceTemplate's
// closing, Fault handling, and XML serialization lifecycle.
sender.createConnection(URI.create(endpointUrl));
~~~

That line illustrates what **not to do without a specialized reason**. For standard SOAP clients, use `marshalSendAndReceive` or `sendSourceAndReceiveToResult` to retain full SOAP handling.

## 9. Mapping HTTP Errors vs. SOAP Faults with the JDK Sender

HTTP transport returns a success or error status; after receiving bytes, Spring-WS parses the SOAP message and handles Faults according to the SOAP version. **JDK `HttpClient` does not understand `soap:Fault` or WSDL fault details on its own.**

### 9.1. Common Scenarios

| Observation | HTTP status/body | Client error category to distinguish |
| --- | --- | --- |
| Successful request-response | Usually `200` with XSD-valid `CreateOrderResponse`. | SOAP success or business status. |
| SOAP 1.1 Client/Server Fault | Usually `500` + `soap:Fault`. | `SoapFaultClientException`/fault resolver per stack. |
| SOAP 1.2 Sender/Receiver Fault | May be `400/500` per binding + `env:Fault`. | Fault code/subcode/reason/detail. |
| Wrong SOAP URL | `404` HTML or empty body. | HTTP transport error, not a SOAP Fault. |
| Wrong media type | `415`, not necessarily SOAP XML. | HTTP/binding mismatch. |
| Gateway error | `502/503/504` with HTML/empty body. | HTTP transport/gateway error. |
| TLS handshake failure | No HTTP response. | SSL/connectivity exception. |
| Timeout after sending POST | Possibly no response. | Unknown outcome; conditional retry only. |
| SOAP response with wrong root QName | `200` and Envelope, but payload deviates from XSD. | Contract/unmarshalling error. |
| Business rejection per WSDL | `200` and `status=REJECTED`. | Business result; do not automatically call it an HTTP failure. |

**Never write `if (httpStatus == 200) success; else retry();`.** That fails when SOAP Faults accompany error statuses and is unsafe for side effects.

### 9.2. Client-Side Exception Handling Example

~~~java
import org.springframework.ws.client.WebServiceClientException;
import org.springframework.ws.client.WebServiceIOException;
import org.springframework.ws.client.WebServiceTransportException;
import org.springframework.ws.soap.client.SoapFaultClientException;

try {
    Object response = ordersTemplate.marshalSendAndReceive(
        createOrderRequest,
        soapActionCallback);

    // Then inspect JAXB response and business status
    // against XSD/WSDL.
} catch (SoapFaultClientException fault) {
    // SOAP Fault: code, reason, detail per SOAP version.
    classifySoapFault(fault);
} catch (WebServiceTransportException transport) {
    // HTTP/transport error: do not assume it is a SOAP Fault.
    classifyTransport(transport);
} catch (WebServiceIOException network) {
    // I/O, timeout, TLS/connectivity depending on root cause.
    classifyNetwork(network);
} catch (WebServiceClientException other) {
    // Other SOAP client framework error.
    classifyClientError(other);
}
~~~

The `classify*` functions, `ordersTemplate`, `createOrderRequest`, and `soapActionCallback` are **application-authored parts**; this snippet shows error-catching placement, not a standalone program. Exceptions may be nested or wrapped differently across Spring-WS/JDK versions; test **live** against HTTP `502`, TLS handshakes, timeouts, and SOAP Faults.

### 9.3. Retries Need Idempotency, Not Just Backoff

~~~text
Client sends CreateOrder
    → Gateway receives POST
    → Orders server creates orderId and commits
    → Response lost due to timeout
    → Client does not know the outcome
~~~

If the client retries with a brand-new transaction ID, it can create a duplicate order. **Correlation IDs** link logs, whereas **idempotency keys** govern repeated attempts when the server enforces the policy. HTTP `429/503` may warrant bounded backoff, while HTTP `404/415` usually signals a configuration fix; SOAP `Sender/Client` Faults usually require fixing the request rather than resending verbatim.

## 10. SOAP Security and Attachments When Swapping Senders

### 10.1. WS-Security Lives at the SOAP Layer, Not in the HTTP Sender

In Spring-WS, a WSS4J-style `ClientInterceptor` adds `UsernameToken`, timestamps, XML Signatures, or encryption before transmitting the SOAP message. The JDK sender simply ships SOAP bytes over HTTP.

After swapping senders, verify:

- The `wsse:Security` header is generated with the exact policy and namespace.
- The server accepts the signature/canonicalization and certificate.
- Security responses and Faults are verified and mapped properly.
- Proxies/redirects do not strip `SOAPAction` or route to unauthorized targets.
- HTTP/SOAP logs redact tokens, key material, and PII.

### 10.2. MTOM/MIME Attachments

Some SOAP operations use `xop:Include` and MIME parts for large binary data. Changing senders can alter transport **chunking, `Content-Type`/boundary, buffering, and response streaming** behavior.

Never assume "the HTTP client supports streaming" means Spring-WS `WebServiceTemplate`, SAAJ/Axiom, JAXB, WS-Security, and proxies all avoid buffering. Test end-to-end from the SOAP message factory, attachment API, and transport sender through the server and gateway.

### 10.3. XML Security Still Needs Dedicated Validation

Upstream SOAP input is untrusted data. If the server or client uses an XML parser permitting improper external entities/DTDs, using JDK `HttpClient` **does not prevent** XXE, entity expansion, or unsafe schema imports. Harden parsers, transformers, XSD resolvers, and message size caps at their respective layers.

## 11. Testing `JdkHttpClientMessageSender` at the Right Layer

Merely creating a Spring bean without sending a real SOAP request does not prove production compatibility. **Separate two test tiers**: SOAP/JAXB logic tests and real HTTP transport tests.

### 11.1. Testing the SOAP Contract with `MockWebServiceServer`

Spring-WS Test provides `MockWebServiceServer` to simulate SOAP responses and Faults for a `WebServiceTemplate` inside an `ApplicationContext`.

~~~java
import java.util.Locale;

import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.ws.soap.client.SoapFaultClientException;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.ws.test.client.RequestMatchers.anything;
import static org.springframework.ws.test.client.ResponseCreators
    .withServerOrReceiverFault;

// ordersTemplate is configured with JAXB marshaller/unmarshaller and SOAP config.
MockWebServiceServer server =
        MockWebServiceServer.createServer(ordersTemplate);

server.expect(anything())
      .andRespond(withServerOrReceiverFault(
          "Temporary service error", Locale.ENGLISH));

assertThrows(SoapFaultClientException.class,
    () -> ordersTemplate.marshalSendAndReceive(createOrderRequest));

server.verify();
~~~

This example requires Spring-WS Test, JUnit, and matching JAXB DTOs; `ordersTemplate` and `createOrderRequest` come from test fixtures. With a custom `FaultMessageResolver`, the thrown exception may differ from the default. `anything()` only verifies a request occurred; add matchers asserting QNames, `SOAPAction`/headers, and schemas in real tests.

**Crucial:** `MockWebServiceServer.createServer(ordersTemplate)` typically **replaces the real sender with a mock sender** to return canned responses. It tests **SOAP client orchestration, marshalling, and Fault handling**, and **does not prove `JdkHttpClientMessageSender` opened TCP/TLS, honored proxies, or enforced timeouts**.

If mock tests pass while real endpoint integration fails, inspect transport rather than blindly altering the JAXB model.

### 11.2. HTTP Integration Testing with a Local Server/Proxy

To verify the JDK sender, stand up a **real HTTP test server** (embedded servlet, loopback HTTP stub, or controlled test service) accepting SOAP POSTs. No Internet access is needed. Valuable assertions include:

1. `WebServiceTemplate` actually uses **`JdkHttpClientMessageSender`**, not the default sender or a mock.
2. The server receives an **HTTP POST** to the exact `soap:address` path and Host.
3. `Content-Type` matches the SOAP 1.1/1.2 binding; `SOAPAction` matches the WSDL.
4. Request SOAP Envelope is well-formed with XSD-valid Body QName; JAXB marshalling preserves the contract.
5. `200` responses containing normal SOAP XML unmarshal cleanly; `500` responses containing SOAP Faults are classified by the fault resolver.
6. `404/415/502` responses with HTML or empty bodies are never mistaken for SOAP Faults.
7. Timeouts, connection resets, and invalid TLS certificates map to the right error categories.
8. Proxy/TLS/redirect rules are honored when simulated in test infrastructure.
9. Over multiple calls, connection reuse, latency, and concurrency meet goals (never extrapolate from one call).
10. For side-effecting operations, retries never create duplicate records due to missing idempotency.

You may use a loopback endpoint `http://127.0.0.1:<port>/ws` **only in tests**; production must enforce HTTPS and real certificate policies. Avoid hardcoding fixed ports in parallel test suites—bind an ephemeral port and read it from the test server.

### 11.3. A `curl` Baseline Does Not Replace Testing the JDK Sender

In a test environment exposing a SOAP 1.1 endpoint at `http://localhost:8080/ws`, save the full UTF-8 request in `request.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soap:Body>
    <ord:CreateOrderRequest>
      <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
    </ord:CreateOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

Send from PowerShell:

~~~powershell
curl.exe --include --request POST --header 'Content-Type: text/xml; charset=utf-8' --header 'SOAPAction: "urn:example:orders:v1/CreateOrder"' --data-binary '@request.xml' 'http://localhost:8080/ws'
~~~

This is an **HTTP/SOAP check via curl**, not running the Spring-WS sender. URL, `SOAPAction`, and XML payload are examples; pull the real schema and action from your service's WSDL/XSD. If the server returns a SOAP Fault, inspect HTTP status, SOAP Envelope, faultcode/reason/detail; if it returns HTTP HTML `502`, inspect the gateway.

A `curl` command can succeed while the JDK client still fails because of truststores, proxies, timeouts, HTTP versions, or source code wired to the wrong sender. Test the actual **`WebServiceTemplate` configured with the JDK sender** before declaring support.

### 11.4. Testing mTLS/SSL and Proxies

| Case | How to stage in tests | What to verify |
| --- | --- | --- |
| Valid TLS certificate | Test server uses cert signed by client's trusted CA. | Handshake succeeds; hostname verification passes. |
| Untrusted TLS certificate | Truststore lacks the signing CA. | Call rejected; never disable validation to pass. |
| Hostname mismatch | Certificate does not match test hostname. | Rejected per policy. |
| mTLS missing client cert | Server requires client certificate. | Handshake fails or is explicitly rejected. |
| Valid proxy | Traffic traverses allowed test proxy. | Proxy receives right request; target stays controlled. |
| Proxy requiring auth | Proxy returns HTTP `407` for missing credentials. | Classified as proxy/auth error, not business SOAP Fault. |
| Unexpected HTTP redirect | Server returns `301/302/307/308`. | SOAP POST is never resent to targets outside allowlist. |
| Connect timeout | Controlled target refuses/drops connection setup. | Exception classified; overall deadline respected. |
| Request timeout | Server receives POST and deliberately delays reply. | Client does not assume server avoided side effects. |
| SOAP Fault | Server returns version-valid Fault. | Fault resolver handles differently from HTML/empty body. |

When testing credentials, use **synthetic/lab credentials and certificates only**; never commit real keys into repositories, logs, test snapshots, or chat.

### 11.5. Load and Memory Testing

Run concurrent SOAP calls through **one** reused JDK `HttpClient`, testing small/medium/large contract payloads while keeping XSD validation and security active.

Monitor:

- Throughput and end-to-end p50/p95/p99 latency.
- Connection setup/TLS handshake counts, reuse rates, and socket errors.
- Rates of HTTP statuses, SOAP Faults, TLS failures, and timeouts.
- Peak heap/GC, allocation rates, and attachment temp disk usage.
- Backpressure/concurrency limits across client, proxy, and server.
- Retry counts, idempotency conflicts, and duplicate side effects.
- Thread counts used by the HTTP client/executor and business requests.

A sound benchmark holds **workload, JDK, network, TLS, XSD/JAXB, message factory, and WS-Security identical** when comparing the JDK sender against another sender. Changing transport and validation simultaneously makes it impossible to attribute performance differences to the sender.

## 12. Troubleshooting Common Issues

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Cannot import `JdkHttpClientMessageSender` | `spring-ws-core` too old or class absent in patch version. | Dependency tree, JAR class list, exact-version Javadoc. |
| `NoClassDefFoundError`/`NoSuchMethodError` at runtime | Compile/runtime mismatch or dependency conflict. | Deployed JARs, BOM overrides, full classpath. |
| Setter `setRequestTimeout` not found | Wrong sender class or different API version. | Check package and Javadoc for exact artifact. |
| Bean exists but client still uses HTTP URLConnection | `WebServiceTemplate` missing `setMessageSender` or overridden by auto-config. | Inspect live template bean and active sender. |
| `SSLHandshakeException` | Truststore/client cert/hostname/TLS mismatch. | Certificate chain, SNI, hostname, trust/keystore, mTLS. |
| HTTP `407 Proxy Authentication Required` | Proxy requires auth. | `ProxySelector`, proxy credentials, and policy. |
| HTTP `301/302` on POST | Wrong SOAP address, gateway redirect, HTTP→HTTPS. | Compare WSDL `soap:address`, fix URI; never follow blindly. |
| HTTP `404` | SOAP POST sent to WSDL GET URL or wrong servlet/context path. | Compare `orders.wsdl` URL vs. `soap:address`. |
| HTTP `415` | SOAP 1.1/1.2 media type/action mismatch. | Check message factory, binding, `Content-Type`, and `SOAPAction`. |
| SOAP Fault despite HTTP connection success | Server processed SOAP and returned a Fault. | Fault code/reason/detail, XSD, WS-Security. |
| HTTP `500` returns HTML | Gateway/server failed without emitting a valid SOAP Fault. | `Content-Type`, body, proxy logs; do not force SOAP exception. |
| Timeout after POST | Slow upstream, proxy, network, or server already committed. | Correlation ID, status query, idempotency, timeout budget. |
| Missing SOAP Header | Callback or WS-Security interceptor unconfigured/skipped. | Capture outgoing Envelope in tests; check callback/interceptor order. |
| MTOM error | MIME multipart, message factory, or chunking/proxy incompatibility. | Test real attachments, `Content-Type`/boundary, limits, and streaming. |
| Latency rose after swapping sender | HTTP version, redirects, pool reuse, proxy, TLS handshakes, logging. | Benchmark each component; do not guess. |
| JDK sender passes mocks, fails in production | Mock tests skip the network sender. | Real HTTP integration tests with proxy/TLS/headers. |

**Ordered debugging flow:** verify version/JAR → check which sender `WebServiceTemplate` uses → SOAP address and `Content-Type` → proxy/TLS/DNS → HTTP status and headers → SOAP Envelope/Fault → JAXB unmarshalling/business status. Diagnose at the first layer showing evidence rather than tweaking multiple timeout flags at once.

## 13. Decision Flow for Adopting the JDK Sender

~~~mermaid
flowchart TD
    A["Want to use JdkHttpClientMessageSender?"] --> B{"Class and API present in runtime spring-ws-core?"}
    B -- "No / unverified" --> C["Keep supported sender or upgrade stack"]
    B -- "Yes" --> D{"JDK, Boot/BOM/Jakarta compatible?"}
    D -- "No" --> C
    D -- "Yes" --> E["Choose default HttpClient or custom HttpClient"]
    E --> F["Wire real sender into WebServiceTemplate"]
    F --> G["Test SOAP contract, TLS/proxy, HTTP status, Faults"]
    G --> H{"Meets correctness, security, and performance?"}
    H -- "No" --> I["Tune configuration or choose another sender"]
    H -- "Yes" --> J["Deploy with monitoring, retry/idempotency policy"]
~~~

### 13.1. Steps to Apply in a Project

**Step 1 — Pin versions.** Confirm `spring-ws-core`, Spring Boot/BOM, JDK, JAXB, and HTTP sender dependencies. Never infer the JDK sender exists in every `4.0.x` merely from `Since: 4.0`.

**Step 2 — Verify the API.** Check the runtime JAR for the class; match constructors and `Duration` setters against the exact Javadoc.

**Step 3 — Choose transport.** If advanced pool/auth controls are unnecessary, the JDK sender may fit. If proxy/auth/concurrency policies are complex, consider `HttpComponents5MessageSender` on supporting versions.

**Step 4 — Create beans and wire the template.** `JdkHttpClientMessageSender` must be the sender used by `WebServiceTemplate`; keep `Jaxb2Marshaller`, SOAP message factory, and security interceptors aligned with the contract.

**Step 5 — Verify network and trust.** Check HTTP/1.1 vs HTTP/2, redirects, proxies, hostnames/certificates, mTLS, timeouts, and endpoint allowlists.

**Step 6 — Verify SOAP semantics.** Check WSDL SOAP address, `SOAPAction`, Envelope 1.1/1.2, WS-Security headers, JAXB responses, SOAP Faults, and XSD validation.

**Step 7 — Run real integration tests.** Mock tests validate SOAP logic, but real HTTP/TLS/proxy tests are needed to prove sender behavior.

**Step 8 — Deploy with observability.** Record redacted correlation/request/trace IDs, HTTP error classes, SOAP Fault categories, latencies/timeouts, backoff, and idempotency; never log raw credentials or sensitive Bodies.

## 14. Practice Exercises with Suggested Answers

### Exercise A — Import Fails on 4.0.4

A project uses `spring-ws-core:4.0.4` and the IDE reports `JdkHttpClientMessageSender` does not exist, yet `4.1.4` docs list the class with `Since: 4.0`.

**Answer:** do not force the import or copy the class from a newer release. Inspect the JAR and exact Javadoc; the 4.0.4 class list does not include it. Keep a supported sender or plan a compatible patch/stack upgrade, then test.

### Exercise B — Sender Bean Exists, Template Still Uses Default

The project defines:

~~~java
@Bean
JdkHttpClientMessageSender sender() {
    return new JdkHttpClientMessageSender();
}
~~~

but instantiates the template with `new WebServiceTemplate()` without calling `setMessageSender(sender)`.

**Answer:** defining the bean alone does not ensure the template selects it. Inject the sender into the template bean and call `setMessageSender(...)`, then run HTTP integration tests to confirm behavior.

### Exercise C — SOAP Fault Treated as Generic HTTP 500

The client catches every HTTP `500` and retries without reading the SOAP Body. Several errors are `soap:Client` Faults caused by malformed requests.

**Answer:** inspect SOAP Fault code/detail/schema, separating HTTP HTML errors from network errors; never retry invalid-input errors unchanged. Retry only conditionally and protect idempotency.

### Exercise D — TLS Fails While `curl` Succeeds

The JDK client throws `SSLHandshakeException`, yet `curl` on the developer workstation reaches the endpoint.

**Answer:** the two clients can use different truststores, proxies, certificate stores, and hostname verification rules. Inspect the actual JDK runtime/truststore/keystore and client configuration rather than disabling certificate verification to make tests pass.

### Exercise E — Switching to JDK Sender Increased Latency

A client making many SOAP calls creates `HttpClient.newHttpClient()` and a new sender on **every** request. The server/proxy may also close idle connections.

**Answer:** switch to a reused HTTP client/sender bean, measure connection/TLS handshake counts and p95/p99 latency, and check HTTP version/proxy behavior. Differences cannot be blamed solely on the sender when workloads and caching differ.

### Exercise F — Timeout During Payment

A client times out after sending `ReservePayment` and plans to retry with a new idempotency key.

**Answer:** this risks recording the transaction twice. Keep the same idempotency key for the same intent, query status, or follow a compensating workflow. Request/attempt IDs can be fresh per attempt for tracing; a correlation ID can span the workflow.

## 15. End-of-Lesson Checklist

| Verification question | Passing criteria |
| --- | --- |
| Right class, right version? | Actual `spring-ws-core` JAR contains `JdkHttpClientMessageSender` and needed APIs. |
| Right JDK/runtime? | `java.net.http.HttpClient` available; modules/classpath aligned. |
| No sender confusion? | Clear distinction between `HttpURLConnection`, JDK `HttpClient`, and Apache HttpClient 5. |
| Wired to template? | `WebServiceTemplate#setMessageSender` uses the exact JDK sender bean. |
| JAXB/contract aligned? | DTOs, QNames, XSD/WSDL, `soap:address`, and `SOAPAction` match. |
| Timeouts sensible? | Connect and request timeouts well-defined; overall SLA/retries bounded. |
| HTTP version/redirects safe? | HTTP/1.1/2 and redirect policy tested against the SOAP gateway. |
| TLS/mTLS trusted? | Certificate chain, hostname, client key, and truststore verified. |
| Proxy/auth compliant? | `ProxySelector`, HTTP authentication, and network permissions follow policy. |
| WS-Security intact? | SOAP Headers/signatures/UsernameTokens handled by the proper security stack. |
| SOAP Faults classified? | HTTP status, SOAP Fault, network/TLS, and business responses separated. |
| Retries safe? | Backoff, max attempts, idempotency, or unknown-outcome handling in place. |
| Attachments/MTOM compatible? | No breakage of MIME, `Content-Type`, size limits, or memory strategy. |
| No SSRF/unsafe redirects? | Destination allowlist/egress controls verified. |
| Real sender tested? | HTTP/TLS/proxy integration tests run in addition to `MockWebServiceServer`. |
| Performance measured? | Latency, throughput, connections, GC, timeouts, and errors monitored. |
| Rollback ready? | Prior sender option retained with sufficient regression tests. |

### Key Takeaways

- **`JdkHttpClientMessageSender` is Spring-WS's HTTP transport adapter backed by JDK `java.net.http.HttpClient`**; it is not a SOAP marshaller, XML parser, WS-Security interceptor, or WSDL generator.
- **Version support must be verified directly**: 4.0.4 Javadoc does not list the class, whereas 4.0.6 and 4.1.4 include it; the `Since: 4.0` tag does not prove every patch release supports it.
- **`WebServiceTemplate` must have the sender explicitly wired**; declaring a standalone sender bean does not guarantee every client uses it.
- **Timeouts, proxies, TLS/mTLS, HTTP versions, and redirects belong to the transport layer**; `SOAPAction`, JAXB/XML, SOAP Faults, XSD, and WS-Security belong to higher layers.
- **JDK `HttpClient` does not turn `WebServiceTemplate` into an async API** and does not automatically guarantee full streaming/zero-copy for SOAP/MTOM.
- **Mock SOAP tests do not prove the HTTP sender works**; real network/TLS/proxy tests are mandatory, alongside idempotency protection on timeouts or retries.
- **Choose a sender based on correctness, compatibility, and operational metrics**, not because a technology label sounds newer.
