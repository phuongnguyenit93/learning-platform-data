# Timeout, TLS, and Proxy Errors Requiring Additional Real-Transport Testing

## 1. Context: The SOAP Client Passes Tests Yet Fails on a Real Network

A Spring Web Services application calls a partner system using `WebServiceTemplate`. Unit tests using mock responses and internal test endpoints all pass. Upon deploying to staging, requests fail:

- DNS for the partner hostname is flaky or resolves to different IPs.
- TCP connections fail to establish before the deadline.
- The server receives the request yet fails to send the response quickly enough.
- TLS handshakes fail due to trust chains, hostnames, SNI, or expired certificates.
- The partner requires mutual TLS (mTLS), yet the client does not present the right certificate.
- The enterprise proxy only permits `CONNECT` to specific hosts/ports or requires proxy authentication.
- Retries after timeouts create duplicate orders because the server committed before the response was lost.

These failures reside in the **transport path**: DNS, TCP, TLS, proxies, HTTP, and timeouts. Tests that only mock `WebServiceTemplate`, `WebServiceMessageSender`, or SOAP responses never traverse those layers and therefore cannot prove network configuration works.

This is **"Timeout, TLS, and Proxy Errors Requiring Additional Real-Transport Testing"**, part of the **Client Testing** chapter of the **SPRING_WEB_SERVICES** module. The module covers contract-first SOAP development with XSD/WSDL, JAXB, endpoints/clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing.

After this lesson, you will be able to:

- Distinguish connect timeouts, read/response timeouts, connection-pool wait timeouts, and overall deadlines.
- Design integration tests for DNS, TCP, TLS, and mTLS.
- Verify trust chains, hostnames, SANs, SNI, certificate expiry, and rotation.
- Test HTTP proxies, `CONNECT` tunnels, proxy authentication, and bypass rules.
- Verify HTTP statuses, `Content-Type`, SOAP Faults, and transport exceptions.
- Design bounded retries with backoff, jitter, and idempotency.
- Stand up local test infrastructure with real TLS/proxies without depending on production partner systems.
- Diagnose failures by phase, exception, handshake logs, and correlation IDs.

## 2. What Do Mock Tests and Transport Integration Tests Prove?

### 2.1. Layers in a SOAP Client Call

```mermaid
flowchart TD
    A["Application service"] --> B["WebServiceTemplate"]
    B --> C["Marshaller / SOAP message"]
    C --> D["Client interceptors"]
    D --> E["HTTP message sender"]
    E --> F["Proxy selection"]
    F --> G["DNS resolution"]
    G --> H["TCP connect"]
    H --> I["TLS handshake"]
    I --> J["HTTP request / SOAP payload"]
    J --> K["Remote SOAP endpoint"]
    K --> L["HTTP response / SOAP payload"]
    L --> M["Unmarshal / fault handling"]
```

A mock at layer B or C verifies the SOAP payload and mappers, yet never passes through F–I. A mock transport sender can fake HTTP responses, yet cannot prove real sockets, certificates, or proxies work. Thus the test strategy needs multiple layers.

### 2.2. Test Scope and Evidence

| Test Type | Components Verified | Cannot Prove Alone |
|---|---|---|
| Mapper unit tests | JAXB/domain mapping | HTTP, TLS, DNS |
| Mock SOAP client/server support | Request payloads, response mapping | TCP/TLS/proxy |
| Embedded local HTTP server | HTTP method, headers, status, body | TLS if plain HTTP server |
| Local HTTPS integration | TLS handshake, hostname, trust, HTTP | Real proxy if connected directly |
| Local proxy integration | `CONNECT`, routing, proxy auth | Production proxy policies |
| Staging/partner sandbox | Near-production interoperability | Every rare failure and network path |

**Mocks remain valuable for SOAP logic**, while timeouts, TLS, and proxies require tests with real sockets and handshakes. Choose tests according to the evidence needed rather than assuming one test type replaces all others.

### 2.3. Testing Transport Without Calling Production Systems

You can stand up local fixtures:

- A local HTTP server accepting requests and holding sockets open to test read timeouts.
- An HTTPS server with a test CA, server certificate, and client certificate.
- A local proxy selectively allowing or denying `CONNECT`.
- DNS tests using controlled loopback hostname resolution or a custom resolver.
- A delayed/faulting endpoint simulating slow responses, connection resets, or HTTP errors.

Fixtures use dedicated test keys/certificates, never production private keys. Every test must clean up sockets, executors, proxy processes, and temporary files to prevent flaky suites.

## 3. Timeouts: Must Be Tested per Phase

A "5-second timeout" does not automatically mean the entire SOAP call stops after 5 seconds. Clients typically have multiple distinct timeouts.

### 3.1. Connect Timeout

Connect timeout bounds the time spent establishing the TCP connection to the destination. It can expire when:

- The host is unreachable or routes are dropped.
- A firewall silently drops `SYN`.
- The proxy refuses/drops TCP connections.
- DNS resolved, yet the IP is unreachable.

The result is typically `ConnectTimeoutException`, `SocketTimeoutException` during connect, or an HTTP-client-specific exception. Exact exception names depend on the transport implementation.

### 3.2. Read/Response Timeout

Read timeout bounds the wait time for socket data after the connection is established. The server might:

- Receive the request and delay the response.
- Send a partial response and stall.
- Hold the connection open with no further bytes.
- Process SOAP longer than the client's deadline.

A read timeout **does not prove the server did not execute business work**. The request may have committed at the provider before the response was delayed or lost.

### 3.3. Connection-Pool Acquisition Timeout

HTTP clients often use a connection pool. When the pool has no available connections, a call waits for a slot before sending the request. This phase is separate from TCP connect and read:

- Pool acquisition timeout: waiting to lease a connection.
- Connect timeout: opening the socket.
- TLS handshake timeout: waiting for negotiation/certificate exchange to finish (often governed by socket timeouts).
- Read timeout: waiting for response data.

Never confuse pool saturation with a slow partner. Observe pool leased/available/pending counts, acquire latency, and request concurrency.

### 3.4. Overall Deadline

An operation may span multiple attempts and multiple phases. If each retry has a 5-second connect/read timeout, total call duration can far exceed 5 seconds.

Example:

```text
Overall deadline: 8 s
Attempt 1: connect 1 s + read 3 s
Backoff: 200 ms
Attempt 2: connect 1 s + remaining read until deadline
```

In SLA-bound applications, propagate a deadline from the application layer down to the client/retry policy. Never configure two independent timeouts and assume total duration is bounded.

### 3.5. Timeout Matrix

| Phase | Common Configuration | Failure to Simulate |
|---|---|---|
| DNS | Resolver/system policy | Host fails to resolve or resolves slowly |
| Pool wait | Connection request timeout | Pool slots exhausted |
| TCP connect | Connect timeout | Port drops/does not accept |
| TLS handshake | Socket/handshake timeout | Peer fails to complete handshake |
| HTTP write | Write timeout or deadline | Peer stops reading request |
| HTTP read | Socket/read timeout | Peer sends no response |
| Overall call | Application deadline | Sum of phases/retries exceeds SLA |

Not every Java HTTP transport exposes an independent setting for each row. Check your sender/client API and test the actual behavior of your pinned dependency version.

## 4. Configuring Timeouts for a Spring-WS Client

`WebServiceTemplate` uses `WebServiceMessageSender` to transmit messages. Timeouts are normally configured on the transport sender or underlying HTTP client, not on the JAXB marshaller.

### 4.1. Choosing a Transport

Spring-WS supports various senders, such as:

- `HttpUrlConnectionMessageSender`: based on JDK `HttpURLConnection`.
- `HttpComponentsMessageSender`: Apache HttpComponents integration.
- Custom senders: when specialized TLS/proxy/pool policies are required.

Constructors, setters, and version support differ across Spring-WS/HttpComponents releases. **Do not copy HttpComponents 4 timeout properties to HttpComponents 5** or vice versa.

### 4.2. Example Sender and Template Configuration

The snippet below illustrates a configuration pattern with Apache HttpComponents 4 and a Spring-WS version supporting those setters:

```java
@Bean
HttpComponentsMessageSender ordersMessageSender() {
    HttpComponentsMessageSender sender =
            new HttpComponentsMessageSender();
    sender.setConnectionTimeout(1_000);
    sender.setReadTimeout(3_000);
    return sender;
}

@Bean
WebServiceTemplate ordersWebServiceTemplate(
        Jaxb2Marshaller ordersMarshaller,
        HttpComponentsMessageSender ordersMessageSender) {
    WebServiceTemplate template = new WebServiceTemplate();
    template.setMarshaller(ordersMarshaller);
    template.setUnmarshaller(ordersMarshaller);
    template.setMessageSender(ordersMessageSender);
    template.setDefaultUri("https://partner.example.test/soap/orders");
    return template;
}
```

This is an illustrative configuration; verify the exact API and lifecycle of your pinned Spring-WS/HttpComponents versions. `connectionTimeout` and `readTimeout` are two separate limits. When using a pool, also configure connection-request/acquisition timeout on the underlying client.

### 4.3. Tests Must Prove Timeouts Take Effect

A test that wires beans without standing up a delayed server does not prove timeouts work. Instead:

1. Use a local server recording that the request arrived.
2. Have the server hold the response longer than the read timeout.
3. Call `WebServiceTemplate`.
4. Assert the call fails within a bounded elapsed time.
5. Assert the server received the request, proving a read timeout rather than a connect failure.
6. Clean up server and connections.

To test connect timeouts, the fixture needs a destination that drops or delays accepting connections. Avoid relying on an arbitrary public Internet IP that might unexpectedly become reachable and destabilize tests.

## 5. Testing TLS: Trust, Hostname, and Handshakes

A TLS handshake authenticates the server, negotiates ciphers/session keys, and may authenticate the client if the server requires mTLS. A passing SOAP payload test proves none of these.

### 5.1. Distinguishing Encryption, Trust, and Hostname Verification

Three distinct requirements:

1. **Encryption:** data traversing the connection is encrypted.
2. **Trust chain:** the server certificate is signed by a CA trusted by the client, or trusted per policy.
3. **Hostname verification:** the hostname the client dials matches an appropriate SAN in the server certificate.

A self-signed certificate encrypts the connection yet is untrusted. A certificate with a trusted chain can still be invalid for the target hostname. Disabling hostname verification to make tests pass hides real configuration errors.

### 5.2. Subject Alternative Name (SAN)

The client calls:

```text
https://soap.partner.example.test/services/orders
```

The certificate must include a matching DNS SAN, e.g.:

```text
DNS:soap.partner.example.test
```

Modern hostname verification relies on SANs. Do not design tests relying on the Common Name alone. Negative tests should use a CA-valid certificate with a mismatched SAN to prove hostname verification is truly enabled.

### 5.3. SNI (Server Name Indication)

A single server IP can host multiple certificates/virtual hosts. The client sends the hostname via SNI in the TLS `ClientHello` so the server picks the right certificate.

Testing SNI:

- Use a local TLS server/fixture with multiple virtual hosts if supported by your stack.
- Call using hostname A and hostname B, confirming the peer presents each corresponding certificate.
- Test absent/differing SNI if the system must handle legacy clients.
- Log the hostname/SNI used without logging private material.

Calling `127.0.0.1` directly may not send SNI the way a DNS hostname does; map test hostnames to loopback via hosts/custom resolver or appropriate test transport routing.

### 5.4. Truststores and Certificate Chains

A server chain may contain a leaf certificate and intermediate CAs; clients typically trust a root CA in their truststore. Common failures:

- Missing intermediate certificate on the server.
- New CA not yet distributed to the client truststore.
- Expired certificate or `NotBefore` still in the future.
- Wrong alias/certificate selected in truststore.
- Chain violating runtime algorithm/policy constraints.
- Revoked certificate when the client lacks or disables policy-mandated revocation checking.

Tests need both positive and negative chains. Do not simply add the leaf certificate to the truststore to "fix" a test if production policy requires CA trust; leaf pinning and CA trust are different models.

### 5.5. Configuring Truststores per Transport

Depending on the HTTP client, trust material can be wired via `SSLContext`, a TLS strategy/connection manager, or the JDK default `SSLContext`. Configure per client/partner instead of mutating the JVM-wide truststore when an application calls multiple partners with differing trust policies.

Diagram:

```mermaid
flowchart TD
    A["WebServiceTemplate"] --> B["HTTP client / sender"]
    B --> C["TLS SSLContext"]
    C --> D["Trust manager"]
    D --> E["Truststore / CA policy"]
    C --> F["Hostname verifier"]
    F --> G["Target host SAN"]
    C --> H["Client key manager if mTLS"]
    H --> I["Client keystore"]
```

### 5.6. Never Disable TLS Checks in Tests

Avoid trust-all `X509TrustManager`s, `NoopHostnameVerifier`, or accepting arbitrary certificate chains. Those setups only prove the server can handshake once all security barriers are turned off. Positive tests should intentionally trust a test CA; negative tests prove invalid certificates are rejected.

## 6. Testing mTLS (Mutual TLS)

In mTLS, the client authenticates the server and the server also requires and verifies the client's certificate. mTLS is commonly used to identify workloads/partners at the transport layer, often combined with WS-Security for message-level identity and integrity.

### 6.1. Distinguishing Client Certificates from WS-Security Tokens

| Aspect | TLS Client Certificate | WS-Security Token/Signature |
|---|---|---|
| Layer | TLS handshake | SOAP message |
| Timing | Before HTTP/SOAP exchange | After creating SOAP message |
| Identity | Client/workload/certificate subject | Message signer/username/token |
| Scope | Connection | Message or SOAP parts |
| Across intermediaries | TLS termination can end mTLS | Signatures can travel end-to-end with the message |
| Rotation | Keystore/cert lifecycle | Token/key/credential policy |

Having mTLS does not mean the SOAP body is signed. Having a WS-Security signed SOAP message does not mean the TLS peer was authenticated.

### 6.2. mTLS Test Matrix

| Client Credential | Server Policy | Expected Result |
|---|---|---|
| Valid cert, trusted CA | Requires mTLS | Handshake succeeds |
| No client cert | Requires mTLS | Handshake rejected |
| Expired cert | Requires mTLS | Handshake rejected |
| Cert signed by untrusted CA | Requires mTLS | Handshake rejected |
| Valid cert, wrong EKU/key usage | Requires mTLS | Rejected per policy |
| Valid cert, server requires standard TLS only | Client cert optional | Connects per server policy |

### 6.3. Example Creating an SSLContext with Client Key and Truststore

The following Java illustrates JDK TLS primitives; it does not configure a Spring-WS sender by itself:

```java
KeyStore trustStore = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(trustStorePath)) {
    trustStore.load(in, trustStorePassword);
}

TrustManagerFactory trustManagers =
        TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
trustManagers.init(trustStore);

KeyStore clientKeyStore = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(clientKeyStorePath)) {
    clientKeyStore.load(in, clientKeyStorePassword);
}

KeyManagerFactory keyManagers =
        KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
keyManagers.init(clientKeyStore, clientKeyPassword);

SSLContext sslContext = SSLContext.getInstance("TLS");
sslContext.init(
        keyManagers.getKeyManagers(),
        trustManagers.getTrustManagers(),
        new SecureRandom());
```

In this example:

- The truststore holds the CAs/anchors trusted by the client.
- The client keystore holds the client's private key and certificate chain.
- Key password may differ from store password.
- Production passwords/key material must come from a secret provider; tests use dedicated fixtures.

Wiring `SSLContext` into the HTTP client depends on your Apache HttpClient/JDK transport version. Never put real passwords in source code, logs, or command lines.

### 6.4. Testing Alias Selection and Certificate Rotation

If a keystore holds multiple key entries, the client might select a certificate that violates partner policy. Tests must verify the actual certificate received by the server, not merely that the keystore file exists.

For rotation:

1. Server trusts both old and new CAs/certificates during an overlap period.
2. Client switches to the new certificate.
3. Observe handshakes and server identity mapping.
4. Confirm old clients are no longer active after cutoff.
5. Revoke trust for the old cert on schedule.

Never remove old trust before every instance/partner has rotated certificates.

## 7. Negative Certificate Tests and Handshake Failures

A TLS suite requires both positive and negative handshake cases:

- Untrusted chain.
- SAN mismatching hostname.
- Expired or not-yet-valid certificate.
- Server requires mTLS, client sends no certificate.
- Client sends an untrusted certificate.
- Non-overlapping TLS protocol/ciphers.
- Certificate rotation across old/new CAs.
- SNI pointing to a different virtual host.

Handshake failures typically happen before any HTTP request is sent. In that case, there is no HTTP status or SOAP Fault to assert; tests must catch the transport/TLS exception and verify the endpoint never received the SOAP operation.

### 7.1. Building a Local HTTPS Fixture

A local HTTPS server with test certificates enables real testing without calling production partners. You can use JDK `HttpsServer`, Netty, Jetty, or another suitable test server.

Conceptual initialization with JDK:

```java
HttpsServer server = HttpsServer.create(
        new InetSocketAddress("127.0.0.1", 0), 0);
server.setHttpsConfigurator(new HttpsConfigurator(serverSslContext));
server.createContext("/soap/orders", exchange -> {
    // Read SOAP request and record request count.
    // Return SOAP fixture response or delay intentionally.
});
server.start();

URI endpoint = URI.create(
        "https://soap.partner.example.test:" + server.getAddress().getPort()
                + "/soap/orders");
```

This is an illustrative skeleton. The hostname in the URL must resolve to loopback while still matching the server certificate's SAN. Use a test hosts entry, custom resolver, or test transport routing; dialing an IP directly causes hostname verification/SNI to check IP SANs instead of DNS SANs.

### 7.2. Proving Invalid Certificates Are Rejected

A negative test should:

1. Start an HTTPS server with a certificate signed by a test CA absent from the client truststore.
2. Send a SOAP request with `WebServiceTemplate`.
3. Assert a TLS/SSL exception in the cause chain.
4. Assert the server handler received zero HTTP requests (when handshake fails before HTTP).
5. Never relax truststores or hostname verification to turn a negative test into a fake pass.

### 7.3. Testing Hostname Mismatch Separately

Use a trusted test CA that issues a certificate for a different hostname. The client dials a URL whose DNS name is absent from the SAN; the handshake must fail on hostname verification.

This separates:

- Trust failure: the chain is untrusted.
- Hostname failure: the chain may be trusted, yet identity does not match.

Give these two cases separate fixtures for clear diagnostics.

## 8. Testing HTTP Proxies and CONNECT Tunnels

Enterprise applications frequently reach partners via a forward proxy. HTTPS typically uses HTTP `CONNECT` to ask the proxy for a TCP tunnel to the target `host:port`; the TLS handshake then runs end-to-end between client and server through the tunnel (unless TLS interception is used).

### 8.1. Steps of HTTPS Through a Proxy

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant P as HTTP proxy
    participant S as SOAP server
    C->>P: TCP connect proxy
    C->>P: CONNECT soap.partner.test:443
    P->>S: TCP connect target
    S-->>P: TCP accepted
    P-->>C: 200 Connection Established
    C->>S: TLS ClientHello through tunnel
    S-->>C: TLS handshake/certificate
    C->>S: HTTPS POST SOAP
    S-->>C: HTTPS SOAP response
```

In standard `CONNECT` tunneling, the proxy only relays bytes and cannot read the SOAP body without TLS interception. With TLS interception, the client sees a certificate issued by the enterprise proxy CA and needs an approved trust policy.

### 8.2. Proxy Test Cases

| Case | Fixture Behavior | Expected |
|---|---|---|
| Proxy reachable | Accepts TCP and `CONNECT` | Client proceeds to TLS |
| Proxy connection refused | Socket refuses connection | Connect/proxy exception |
| `CONNECT` denied | Returns 403/405 | Client sends no SOAP request to origin |
| Destination denied | Proxy blocks host/port | Error identifies destination clearly |
| Proxy auth required | Returns 407 | Client authenticates per policy |
| Valid proxy credentials | Accepts `Proxy-Authorization` | Tunnel established |
| Invalid proxy credentials | Keeps returning 407 | Call fails without infinite retries |
| Bypassed host | Client skips proxy | Proxy receives no `CONNECT` |

### 8.3. Distinguishing Proxy Authentication from Origin Authentication

HTTP `407 Proxy Authentication Required` asks the client to authenticate to the proxy. HTTP `401 Unauthorized` comes from the origin service (through the tunnel, or from a reverse proxy/origin). These two credentials belong to distinct trust boundaries:

- Proxy credentials: authenticate the user/workload to the proxy.
- Origin credentials: HTTP Basic/Bearer or other credentials for the SOAP service.
- TLS client certificate: authenticates the client during TLS handshake under mTLS.
- WS-Security: protects/authenticates the SOAP message.

Never send proxy passwords as origin `Authorization`, and never log any credentials.

### 8.4. Proxy Selection and Bypass Rules

Tests must verify the right proxy is selected per destination:

- Target host/port requiring a proxy.
- Internal hosts bypassed.
- Bypass by domain suffix or exact host.
- Separate HTTP vs. HTTPS proxies (if policy defines both).
- Proxy fallback/failover if primary is unavailable.
- Unexpected impact of environment variables or JVM proxy properties.

JDK `ProxySelector`, Apache HttpClient route planners, and custom sender configurations behave differently. Verify your specific transport rather than assuming every sender reads `https_proxy` or JVM properties identically.

### 8.5. Local Recording Proxy

Local proxy tests should record essential metadata:

- `CONNECT` authority (`host:port`).
- Whether `Proxy-Authorization` was sent (never log credential values).
- Proxy status and response timing.
- Whether the final destination received the SOAP request.
- Whether the client bypassed directly.

The proxy fixture does not need to decrypt TLS. You can run a local TLS origin server behind the proxy to test true tunneling.

## 9. HTTP Responses, Transport Exceptions, and SOAP Faults

A SOAP operation can fail at multiple layers. Client tests must distinguish failures from HTTP transport, SOAP protocol, and business contract.

### 9.1. Failure Categories

| Scenario | Layer | Typical Indicator |
|---|---|---|
| DNS lookup fails | Naming/network | `UnknownHostException` or resolver exception |
| TCP refused/reset | Socket | `ConnectException`, `SocketException` |
| Connect/read timeout | Socket | `SocketTimeoutException` or transport-specific timeout |
| TLS handshake fails | TLS | `SSLHandshakeException`, `SSLPeerUnverifiedException` |
| Proxy auth required | HTTP proxy | HTTP 407 |
| HTTP unauthorized | Origin HTTP | HTTP 401 |
| HTTP forbidden | Origin HTTP | HTTP 403 |
| Unsupported media type | HTTP | HTTP 415 |
| SOAP Fault | SOAP protocol/application | `SoapFaultClientException` or fault resolver |
| XML unmarshal fails | JAXB/XML | `UnmarshallingFailureException`/parser cause |

Exact exception names depend on the sender and HTTP client. Tests should assert on the error category/cause and required observable behavior rather than hard-coding full message strings that change across JDK/library versions.

### 9.2. HTTP Errors Do Not Automatically Equal SOAP Faults

Servers or proxies can return HTTP 502/503/504 with HTML or plain text rather than a SOAP Envelope. Never assume the JAXB unmarshaller always receives a SOAP payload. Conversely, providers can return SOAP Faults per their published binding/status.

Tests must include:

- HTTP 200 + valid SOAP response.
- HTTP status carrying a valid SOAP Fault per SOAP binding.
- HTTP 401/403/407/429/502/503/504 with non-SOAP bodies.
- HTTP 200 with malformed XML or wrong payload QName.
- HTTP 200 + SOAP Fault if permitted/handled by the contract or client stack.

### 9.3. Error Responses from Proxies vs. Origins

HTTP 502/504 from a proxy can look like a gateway error from an API gateway or origin. Safe logs should record destination, proxy route, and response metadata for classification, while never logging `Authorization` headers or SOAP bodies containing sensitive data.

### 9.4. Testing Status and Content-Type Independently

`WebServiceTemplate` primarily returns SOAP results or throws exceptions via the sender/fault resolver; when you need to assert exact raw HTTP statuses or headers, test at the HTTP integration layer with a transport server/proxy that observes requests and responses.

Never replace a SOAP endpoint response with a template-level mock response and conclude `Content-Type` or HTTP status handling works.

### 9.5. Content-Type and SOAP Version

Typically SOAP 1.1 HTTP binding uses `text/xml`, and SOAP 1.2 uses `application/soap+xml`; `SOAPAction` or the `action` parameter also depends on binding. Tests must check real outbound requests and real inbound responses:

- HTTP `POST` method to the right endpoint.
- `Content-Type` matching the SOAP version.
- Charset able to decode the contract XML.
- `SOAPAction` or `action` parameter matching the WSDL.
- Response `Content-Type` accepted by the client.
- HTTP status/fault mapping matching the transport implementation.

A valid SOAP 1.2 XML body can still be rejected by a peer if the client sends SOAP 1.1 `Content-Type`/action.

## 10. Retries, Timeouts, and Idempotency

A timeout is a scenario where **the business outcome may be unknown**. The client sent the full request; the provider may have processed and committed it, yet the response did not return before the deadline. Retrying then can execute the operation a second time.

### 10.1. Three States After a Timeout

1. Request never reached the provider: retry may be the first execution.
2. Provider received it but hasn't committed: retry depends on transaction/operation semantics.
3. Provider committed, yet response was lost: retrying without idempotency creates duplicate side effects.

Clients usually cannot deduce business state from `SocketTimeoutException` alone.

### 10.2. Only Retry Permitted Failures

A policy may consider bounded retries for:

- Certain connection failures prior to sending the request.
- Read timeouts when the operation is idempotent and deduplicated.
- HTTP 429/503/504 per retry contract and `Retry-After`.
- Transient proxy unavailability if classified as retryable.

Never auto-retry:

- Business SOAP Faults such as validation, not found, or conflict.
- HTTP 400/401/403/404 unless a dedicated credential-refresh mechanism exists.
- TLS trust/hostname/certificate failures.
- XML parse/schema/unmarshal failures.
- Side-effecting operations lacking an idempotency guarantee.

### 10.3. Exponential Backoff and Jitter

Example retry schedule:

```text
Attempt 1: immediate
Attempt 2: base delay + random jitter
Attempt 3: larger exponential delay + random jitter
Stop: max attempts or overall deadline
```

Backoff eases load when a partner is overloaded; jitter prevents synchronized client retries from creating a thundering herd. Bound attempt counts, total deadlines, and concurrency; never configure infinite retries.

### 10.4. Idempotency Keys in SOAP Requests

When business operations create records, include `clientRequestId`/an idempotency key in the contract. The provider must:

- Enforce a well-defined uniqueness scope (partner/tenant/operation).
- Retain keys and outcomes long enough to cover the retry window.
- Return the stored outcome for the same key/same payload without re-running side effects.
- Reject the same key with a different payload per policy.
- Provide status lookup/reconciliation when clients don't know if a request committed.

A custom SOAP header can carry correlation/idempotency metadata if defined by contract. Headers only help if the provider actually enforces the semantics; adding an XML field alone does not create idempotency.

### 10.5. Testing Timeouts After Commit

This is the single most important test proving safe retries:

1. Server receives request with idempotency key `K`.
2. Server records the side effect once.
3. Server holds the response until the client times out or deliberately closes the connection.
4. Client retries with the same key `K`.
5. Server returns the stored outcome without creating a second side effect.
6. Assert the order/database mutation count equals exactly one.

Do not assert only that the client eventually got a response; assert business state and side-effect counts.

### 10.6. Never Retry with a New Key After a Timeout

If the client generates a fresh idempotency key on every attempt, the provider treats retries as new operations. Generate the key once per logical operation and keep it identical across all attempts.

### 10.7. Retry Budgets and Circuit Breakers

With many client instances, aggregate retries can overwhelm partner systems. Combine:

- Retry budgets limiting retry volume over time.
- Circuit breakers pausing calls when failure rates cross thresholds.
- Concurrency limits/bulkheads capping in-flight requests.
- Deadline propagation preventing requests when callers have already timed out.

Circuit breaker tests must verify open/half-open/closed transitions, not merely assert a single call failed.

## 11. Example Integration Test for Response Timeouts

A local server can accept a request and intentionally stall past the read timeout. Crucially, verify the server actually received the request before the client timed out.

### 11.1. Delayed HTTP Fixture Using JDK HttpServer

```java
AtomicInteger requestCount = new AtomicInteger();
CountDownLatch requestReceived = new CountDownLatch(1);

HttpServer server = HttpServer.create(
        new InetSocketAddress("127.0.0.1", 0), 0);
server.createContext("/soap/orders", exchange -> {
    requestCount.incrementAndGet();
    requestReceived.countDown();
    try {
        Thread.sleep(1_500);
        byte[] response = soapResponse.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "text/xml; charset=utf-8");
        exchange.sendResponseHeaders(200, response.length);
        exchange.getResponseBody().write(response);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    } finally {
        exchange.close();
    }
});
server.start();
```

The test invokes a client configured with a read timeout shorter than 1,500 ms:

```java
try {
    assertThrows(WebServiceIOException.class,
            () -> ordersWebServiceTemplate.marshalSendAndReceive(
                    endpointUrl, request));
    assertTrue(requestReceived.await(1, TimeUnit.SECONDS));
    assertEquals(1, requestCount.get());
} finally {
    server.stop(0);
}
```

This is an illustrative skeleton; the final exception may be a transport-specific subclass or wrapper. Assert on root cause/phase rather than locking tests to an exception message string. Use managed lifecycles, stop servers in `@AfterEach` or `try/finally`, and leave no stray threads after tests.

### 11.2. Distinguishing Read Timeouts from Connect Timeouts

In the delayed server above, the `requestReceived` latch confirms the HTTP request reached the server, so the failure happened after connecting. For connect timeout tests:

- Use a local fixture closing the port or a controlled firewall/network namespace.
- Against a refused connection, expect fast connection refused rather than a timeout.
- To test true connect timeouts, use a route/fixture that drops packets or accepts TCP connections very slowly in a reproducible way.
- Never use a random public Internet IP as a timeout test endpoint.

### 11.3. Verifying Overall Deadlines During Retries

A fake clock/timer in retry policy unit tests verifies backoff math. Transport integration tests should use short timeouts with sufficient margin, measure elapsed time, and confirm:

- Total elapsed time does not exceed deadline plus reasonable tolerance.
- No further attempt starts once the deadline expires.
- Every attempt reuses the same logical request ID/idempotency key.
- Cancellation halts retries and releases connections.

Avoid long sleeps in test suites. Control delayed fixtures with latches/barriers and delays just long enough to trigger the timeout under test.

## 12. Transport Integration Test Matrix

A concise matrix covering the highest-impact risks:

| Category | Positive Case | Negative Case | Evidence |
|---|---|---|---|
| DNS | Test hostname resolves properly | Unknown host | Request reaches right server or resolver fails |
| TCP | Server accepts connection | Refused/reset/drop | Connect behavior/exception |
| Connect timeout | Connects before deadline | Route stalls past deadline | Bounded elapsed time |
| Read timeout | Fast response | Server receives request then delays | Request count + timeout |
| Pool | Slot available | Pool connections held busy | Pending/acquire timeout |
| TLS trust | Test CA trusted | Unknown CA/incomplete chain | Handshake result |
| Hostname | SAN matches | SAN mismatch | Hostname verification result |
| SNI | Right virtual host | Wrong/absent SNI | Server selects certificate |
| mTLS | Valid client cert | Missing/expired/untrusted cert | Server handshake identity |
| Rotation | Old/new certs during overlap | Expired old trust | Per-phase outcomes |
| Proxy | `CONNECT` succeeds | 403/407/refused | Proxy log + origin request count |
| Bypass | Direct route works | Misconfigured bypass rule | Proxy skipped/used as expected |
| HTTP | 200 valid SOAP | 401/403/429/502/503/504 | Status/header/error mapping |
| Retry | Transient failure then success | Exhausts attempts/deadline | Attempt count/backoff |
| Idempotency | Same key after timeout | Same key/different payload | Single side effect or rejection |

You do not need to run the full matrix on every pull request. Split suites:

- **PR suite:** deterministic local HTTP/TLS, XPath/contract, short timeouts, simple local proxy.
- **Nightly suite:** pool saturation, mTLS rotation, proxy auth/failover, retry/circuit breaker concurrency.
- **Staging suite:** partner sandbox, corporate proxy route, production-like CA chains and network policies.

## 13. Organizing TLS/Proxy Test Fixtures

Example layout:

```text
src/test/
  java/
    .../transport/
      SoapReadTimeoutIT.java
      SoapConnectTimeoutIT.java
      SoapTlsTrustIT.java
      SoapMtlsIT.java
      SoapProxyConnectIT.java
      SoapRetryIdempotencyIT.java
  resources/
    tls/
      test-root-ca.p12
      server-valid-san.p12
      server-wrong-san.p12
      client-valid.p12
      client-expired.p12
      untrusted-root.p12
```

These `.p12` files are dedicated test fixtures containing only test keys/certificates, never production credentials. Never commit production private keys or real passwords. If CI pipelines can generate key pairs during test setup, prefer ephemeral per-run material with cleanup.

### 13.1. Managing Certificate Fixtures

- Use explicit SANs for test hostnames.
- Track fixture expiration dates and algorithms/key sizes.
- Expired-cert tests need fixtures whose validity deterministically lies in the past; never depend on waiting for wall-clock expiry.
- Never install test certificates into the JVM default truststore.
- Each test should trust only the required CAs to avoid accidental trust-all behavior.
- Automatically check for expiring fixtures so suites do not suddenly fail on a future date.

### 13.2. Proxy Fixtures Must Be Deterministic

Local proxies should be controllable for:

- `CONNECT` status codes.
- Delays before proxy responses.
- `407` auth challenges.
- Allowed/denied target hosts.
- Connection close/reset.
- Recording request counts and `CONNECT` authorities.

Reset fixture state between tests so one test cannot affect the next.

## 14. Diagnosing Timeouts, TLS, and Proxies

| Symptom | Likely Cause | Next Check |
|---|---|---|
| `UnknownHostException` | DNS/search domain/resolver | Hostname, DNS config, split-horizon |
| `ConnectException: refused` | Port not listening or firewall `REJECT` | Destination/port, proxy endpoint |
| Connect timeout | `SYN`/route dropped | Network ACLs, routes, proxy reachability |
| Read timeout after server receives request | Slow processing or dropped response | Server traces, downstream latency, commit status |
| Pool timeout | Connection pool exhausted/leaked | Leased/available/pending metrics, connection release |
| PKIX path building failed | Untrusted CA/intermediate | Actual certificate chain and truststore |
| No subject alternative DNS name | SAN mismatching host | URL hostname, certificate SAN |
| `SSLHandshakeException` | Protocol/cipher/cert/client auth | Safe TLS debug, peer alert |
| Server reports no client certificate | mTLS key manager/alias | Keystore, key entry, key password |
| TLS fails only via proxy | `CONNECT` route/TLS interception | Proxy CA, `CONNECT` status, SNI |
| HTTP 407 | Proxy authentication | Proxy credentials/scheme/policy |
| HTTP 401 | Origin authentication | SOAP service authorization |
| HTTP 502/504 | Proxy/gateway/upstream failure | Response headers, proxy route, correlation |
| SOAP Fault instead of HTTP exception | Peer parsed SOAP and returned protocol fault | Fault QName/detail and HTTP binding |
| Request runs twice after timeout | Non-idempotent retry | Key stability, provider deduplication, commit timing |
| Failure only in CI | Clock, CA fixtures, proxy env, parallel tests | Clock, system properties, port collisions, cleanup |

### 14.1. Gathering Evidence Without Leaking Secrets

Log:

- Hostname/destination port and proxy route (never log proxy passwords).
- Failed phase, elapsed time, and timeout settings.
- Sanitized exception class/cause chain.
- TLS protocol/cipher and certificate fingerprint/issuer per policy.
- HTTP status, response `Content-Type`, and correlation ID.
- Attempt number and hashed/masked idempotency key if sensitive.

Never log:

- Private keys, keystore passwords, or truststore passwords.
- Raw `Authorization`/`Proxy-Authorization` values.
- Full SOAP bodies containing PII, tokens, or payment info.
- Session keys or TLS secrets.

### 14.2. Controlled Use of TLS Debug Logging

JVM TLS debug logging reveals helpful handshake details, yet produces huge logs containing potentially sensitive metadata. Enable it only inside an isolated test/process, collect briefly, and protect the artifact. Never enable it globally in production just to diagnose one request.

## 15. Release Checklist for SOAP Client Transport

### Timeouts and Retries

- [ ] Connect/read/pool timeouts configured per SLA.
- [ ] Overall deadline covers all attempts and backoff.
- [ ] Read timeout tested after requests truly reach the server.
- [ ] Retries bound attempts, backoff/jitter, and retryable conditions.
- [ ] Side-effecting operations have idempotency/reconciliation strategies.
- [ ] Cancellation releases connections and halts retries.

### TLS and mTLS

- [ ] Truststore holds policy-compliant CAs/chains.
- [ ] Hostname/SAN verification remains enabled.
- [ ] SNI tested if servers use virtual hosts.
- [ ] mTLS uses the right client cert/alias/key usage.
- [ ] Positive/negative handshake cases have independent fixtures.
- [ ] Certificate rotation has an overlap/cutoff/rollback plan.
- [ ] No trust-all or disabled hostname verifiers exist in configuration.

### Proxy and HTTP

- [ ] Proxy routes and bypass rules are verified.
- [ ] `CONNECT` status and proxy authentication are tested.
- [ ] Proxy credentials are isolated from origin credentials.
- [ ] HTTP 401/403/407/429/502/503/504 are handled properly.
- [ ] SOAP `Content-Type`/action match the SOAP binding.
- [ ] Logs contain no credentials or sensitive SOAP payloads.

### CI and Operations

- [ ] Local TLS/proxy fixtures need no Internet or production systems.
- [ ] Tests clean up servers, sockets, threads, and temporary cert files.
- [ ] Parallel tests never collide on ports or share mutable SSL properties.
- [ ] Test clocks/expirations are deterministic.
- [ ] Nightly/staging suites cover real network policies.
- [ ] Metrics distinguish DNS/connect/TLS/proxy/read/fault/retry phases.

## 16. Hands-On Exercises

### Exercise 1 — Read Timeout

Start a local HTTP server accepting SOAP requests, increment request count, and delay the response past read timeout. Confirm the client fails, the server received exactly one request, and the test does not confuse it with a connect timeout.

### Exercise 2 — Connect Timeout and Refused Connection

Stop a server from listening to observe connection refused. Compare with a reproducible network-drop fixture. Record exceptions and elapsed times; explain why the two scenarios differ.

### Exercise 3 — Pool Acquisition Timeout

Create a pool with max 1 connection and hold the first connection unreleased. Dispatch a second request, verify acquisition timeout, and check pending/leased metrics.

### Exercise 4 — Trust Chain

Start local HTTPS with a certificate signed by a test CA. Run twice: client trusts CA vs. client does not trust CA. Prove only the first succeeds.

### Exercise 5 — Hostname/SAN

Use a trusted CA but a certificate SAN for a different hostname. Call with a mismatched hostname and verify hostname verification fails. Never use `NoopHostnameVerifier`.

### Exercise 6 — mTLS

Start a server requiring client certificates. Test valid cert, missing cert, and cert from an untrusted CA. Count HTTP requests on the server to separate handshake failures from HTTP authorization failures.

### Exercise 7 — SNI and Rotation

Set up two virtual hosts with distinct certificates. Verify the client sends the right SNI; simulate an overlap phase trusting both old and new certs, then switch the client to the new cert.

### Exercise 8 — Proxy CONNECT

Run a local proxy recording `CONNECT` authorities. Test success, 403, 407, and proxy connection refused. Ensure credentials are never logged.

### Exercise 9 — Proxy Bypass

Configure host A to go through the proxy and host B to bypass. Check proxy recording counts and origin server request counts to prove actual routing.

### Exercise 10 — HTTP Errors and SOAP Faults

Create an endpoint returning HTTP 503 with plain-text body, HTTP 401, and a SOAP Fault with typed detail. Verify the client properly distinguishes transport exceptions from `SoapFaultClientException`.

### Exercise 11 — Retries with Idempotency

Have the provider persist orders by idempotency key while intentionally delaying the first response past client timeout. Have the client retry with the same key; verify one order exists and the retry returns the stored outcome.

### Exercise 12 — Overall Deadline

Configure two attempts and backoff. Verify no new attempt starts once the deadline expires, total elapsed time stays within tolerance, and the retry key remains unchanged.

### Exercise 13 — CI Transport Suite

Organize PR/nightly/staging test groups. Run tests in parallel and confirm zero port collisions, certificate fixture races, or leaked executors. Record phase timings without logging SOAP secrets.

## 17. Summary

**Timeouts, TLS, and proxies are properties of the transport path, so they must be tested with real sockets and handshakes.** Mock SOAP payloads remain essential for unit/contract tests, yet cannot prove DNS, TCP, certificates, hostname verification, mTLS, proxy `CONNECT`, or connection pools work properly.

A resilient client distinguishes connect, read, pool, and overall deadlines; verifies trust chains, SANs, SNI, and client certificates; tests proxy routing, bypasses, and authentication; and classifies HTTP errors, SOAP Faults, and XML failures. Post-send timeouts create uncertain business states, so retries must enforce bounded attempts, deadlines, backoff/jitter, and stable idempotency keys.

In Spring-WS, timeout/TLS/proxy settings depend on the specific `WebServiceMessageSender` and HTTP client. Pin transport versions, build local HTTPS/proxy fixtures, use dedicated test certificates, run positive/negative cases, and assert side effects. At release time, ensure metrics distinguish phases, logs omit secrets, and a certificate rotation plan exists. This approach verifies your SOAP client across both message and transport layers under conditions closely matching enterprise integration.
