# Simulating Slow Connections, Mid-Stream Failures, and Size Limits

A SOAP integration test must verify what happens when the network and partner deviate from the happy path. A partner may accept a request yet return a response very slowly; a response may arrive in chunks and stall mid-stream; the server may reset the connection while the client is reading; a request or response may exceed size limits; or a proxy may reject the body before Spring-WS ever sees the SOAP Envelope.

This lesson belongs to the **Integration Testing** chapter of the **SPRING_WEB_SERVICES** module, focusing on simulating **slow connections, mid-stream failures, and size limits**. We use `WebServiceTemplate` as the SOAP client, an HTTP mock server such as WireMock to create network behaviors, and an embedded Spring-WS server to verify receiving-side limits. The lesson brings together contract-first XSD/WSDL, JAXB marshalling/unmarshalling, SOAP Faults, HTTP transport, WS-Security, and MTOM attachments.

Spring-WS's client-side `MockWebServiceServer` is very useful for generating SOAP payloads/Faults in-process, but it does not open an HTTP socket. To test real read timeouts, partial responses, connection resets, chunked transfer, TLS, or byte limits, use a mock HTTP server alongside the exact HTTP message sender used in production. WireMock supports fixed delays, random delays, chunked dribble, and malformed/reset responses. [WireMock: Simulating Faults](https://wiremock.org/docs/simulating-faults/)

## 1. Learning Objectives

1. Distinguish connection timeout, read timeout, response delay, and slow-dribble response.
2. Stand up a mock HTTP endpoint to simulate a slow SOAP partner.
3. Simulate truncated responses, malformed chunks, and connection resets.
4. Test SOAP client timeout/IO failure handling without producing fake business success.
5. Measure and verify request/response bytes against configured limits.
6. Test large request bodies, large SOAP XML, and MTOM attachments.
7. Distinguish limits across the client, proxy, servlet container, message factory, and application.
8. Test retry/idempotency when a response is lost after the partner already processed the request.
9. Use real HTTP tests for transport behavior and mock message tests for contract behavior.
10. Build a repeatable fault-injection matrix that does not depend on random timing.

## 2. Failure Layer Map in SOAP Integration

~~~mermaid
flowchart TD
    A["SOAP client"] --> B["WebServiceTemplate"]
    B --> C["HTTP message sender"]
    C --> D["TCP/TLS"]
    D --> E["Proxy / gateway"]
    E --> F["Remote servlet container"]
    F --> G["MessageDispatcherServlet"]
    G --> H["SOAP / MIME parser"]
    H --> I["Endpoint + application"]
    I --> J["SOAP response"]
    J --> H
    H --> F
    F --> E
    E --> D
    D --> C
    C --> B
    B --> A
~~~

| Layer | Failure Example | Tool / Test |
|---|---|---|
| Client configuration | Wrong connect/read timeout | HTTP mock + config test |
| HTTP sender | Pool exhausted, acquisition timeout | HTTP mock/load test |
| TCP/TLS | Refused/reset/certificate failure | Local HTTP/HTTPS server |
| Proxy/gateway | 413/502/503/504/idle timeout | Proxy integration |
| Servlet container | Request-size/connector timeout | Embedded server test |
| SOAP/MIME parser | Malformed XML/MIME | SOAP/MIME test |
| Application | Slow operation, Fault after processing | Endpoint test |
| Client mapping | Exception misclassified | Client façade test |

An HTTP error can occur before SOAP parsing and carry no SOAP Envelope. A SOAP Fault is a valid message-level response and must be distinguished from a transport failure.

## 3. Timeouts Have Multiple Meanings

| Timeout | Starts Counting From | What It Bounds |
|---|---|---|
| DNS/name resolution | When resolving host | Address lookup |
| Connect timeout | When opening TCP | Establishing connection |
| TLS handshake timeout | When negotiating TLS | Secure channel |
| Pool acquisition timeout | When borrowing a connection | Waiting for an idle connection |
| Write timeout | When writing request | Sending bytes |
| Read/response timeout | When waiting/reading response | Waiting for data |
| Proxy upstream timeout | Proxy waiting on backend | Gateway waiting on upstream |
| Overall operation deadline | Entire call | Total allowed time |

A partner may accept TCP quickly yet send no bytes for a long time; that is a read timeout, not a connect timeout. Another partner may send the first bytes quickly and then trickle data very slowly; depending on the HTTP client, the read timeout may measure the idle-read gap rather than total duration. Both must be simulated.

## 4. Configuring Timeouts for WebServiceTemplate

`WebServiceTemplate` delegates HTTP I/O to `WebServiceMessageSender`. How timeouts are configured depends on the sender and HTTP client implementation. Do not assume a single generic setter on the template controls all timeouts.

On Spring Boot versions providing `WebServiceTemplateBuilder` and `HttpClientSettings`, you can configure connect/read timeouts via the builder:

~~~java
import java.time.Duration;

import org.springframework.boot.http.client.HttpClientSettings;
import org.springframework.boot.webservices.client.WebServiceMessageSenderFactory;
import org.springframework.boot.webservices.client.WebServiceTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration(proxyBeanMethods = false)
public class PartnerSoapClientConfiguration {

    @Bean
    WebServiceTemplate partnerWebServiceTemplate(
            WebServiceTemplateBuilder builder) {

        HttpClientSettings settings = HttpClientSettings.defaults()
            .withConnectTimeout(Duration.ofSeconds(2))
            .withReadTimeout(Duration.ofSeconds(4));

        builder.httpMessageSenderFactory(
            WebServiceMessageSenderFactory.http(settings)
        );
        return builder.build();
    }
}
~~~

Package/builder methods depend on the Spring Boot version. If your project lacks the builder API above, configure the sender implementation directly for your version. Check the BOM/Javadoc of your actual HTTP sender. The Spring Boot Web Services reference documents the builder and customizing connect/read timeouts: https://docs.spring.io/spring-boot/reference/io/webservices.html

### 4.1. Deadline Budget

~~~text
Connect timeout:       2 s
Read timeout:          4 s
Overall partner call:  6 s
Caller request budget: 8 s
Proxy upstream budget: 9 s
~~~

Values are illustrative only. The total budget must account for pool acquisition, DNS/TLS, retries, and response serialization. Two retries with a 4-second read timeout can exceed the caller budget if the overall deadline is not managed.

### 4.2. Read Timeout Is Not an Overall Deadline

Some HTTP clients define read timeout as the wait per read or gap without data. A response continuously sending small chunks may never trigger an idle timeout even if total elapsed time is huge. If you need to bound the total call, enforce a separate deadline/cancellation policy and verify your HTTP client's semantics.

## 5. Building an HTTP Fault Server with WireMock

WireMock runs as a real HTTP server, so a SOAP client using the production sender still sends requests over a socket. WireMock can be started embedded inside JUnit, Testcontainers, or a dedicated test service.

~~~java
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class PartnerTransportTest {
    private WireMockServer wireMock;

    @BeforeEach
    void startServer() {
        wireMock = new WireMockServer(0);
        wireMock.start();
    }

    @AfterEach
    void stopServer() {
        wireMock.stop();
    }

    String partnerUrl() {
        return wireMock.baseUrl() + "/soap/payments";
    }
}
~~~

Port `0` asks the server to pick an ephemeral free port; tests fetch the actual URL via `baseUrl()`. Parallel tests require isolated server/stub state. Avoid fixed ports that collide with other processes.

### 5.1. Wiring the Mock URL into Client Configuration

Do not swap the production endpoint by editing source code. Use a test property or constructor/configuration override to point the partner URL to WireMock. Inspect the request journal to confirm requests hit the right path and HTTP method. Tests should fail fast if the URI still points to the production partner.

## 6. Simulating a Partner Slow to Respond

WireMock's `withFixedDelay(milliseconds)` causes the server to wait before sending the response. This tests read timeouts when the peer accepts the request yet starts the response late.

~~~java
wireMock.stubFor(post(urlPathEqualTo("/soap/payments"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "text/xml; charset=utf-8")
        .withBody(validSoapResponse)
        .withFixedDelay(1500)));
~~~

If the client read timeout is 300 ms, the test expects a transport/read timeout. If the timeout is 3 seconds, the response should arrive normally. Never call `Thread.sleep()` in tests to stall requests; configure the delay directly on the mock server.

### 6.1. Testing Both Sides of the Timeout Threshold

| Test | WireMock Delay | Client Read Timeout | Expected Outcome |
|---|---:|---:|---|
| Below threshold | 100 ms | 1,000 ms | Receives response |
| Above threshold | 1,500 ms | 300 ms | Read timeout |
| Near threshold | 800 ms | 800 ms | Avoid; scheduler-dependent |
| Increased timeout | 1,500 ms | 3,000 ms | Receives response |

Do not test right on the exact millisecond boundary; CI runners and OS schedulers introduce timing variance. Use a wide enough margin for deterministic tests.

## 7. Simulating Chunked Dribble Responses

A response may start on time yet stream the body in tiny fragments very slowly. WireMock's `withChunkedDribbleDelay(numberOfChunks, totalDuration)` splits the body into chunks over the specified duration.

~~~java
wireMock.stubFor(post(urlPathEqualTo("/soap/payments"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "text/xml; charset=utf-8")
        .withBody(validSoapResponse)
        .withChunkedDribbleDelay(8, 2400)));
~~~

Eight chunks over 2.4 seconds lets you observe the HTTP sender's read timeout semantics. Do not assume the full 2.4 seconds counts as a single read timeout. If the client resets its idle timer whenever bytes arrive, the response may finish. If the application enforces an overall deadline, that deadline must still trigger separately.

### 7.1. What to Assert?

Measure elapsed duration within a wide band, confirm no premature success response is returned, and capture exceptions/causes on timeout. Do not assert exact milliseconds. For low-level socket semantics, use an appropriate HTTP mock server and test with the exact sender deployed in production.

## 8. Simulating Mid-Stream Response Failures

A mid-stream failure differs from the server returning HTTP 500: the peer may send valid status/headers, transmit part of the XML, and then close the socket. The client may receive a truncated response or an I/O exception while parsing.

WireMock supports fault modes such as malformed response chunks, random data then close, empty responses, and connection resets:

~~~java
import static com.github.tomakehurst.wiremock.client.Fault.MALFORMED_RESPONSE_CHUNK;

wireMock.stubFor(post(urlPathEqualTo("/soap/payments"))
    .willReturn(aResponse().withFault(MALFORMED_RESPONSE_CHUNK)));
~~~

Or:

~~~java
import static com.github.tomakehurst.wiremock.client.Fault.RANDOM_DATA_THEN_CLOSE;

wireMock.stubFor(post(urlPathEqualTo("/soap/payments"))
    .willReturn(aResponse().withFault(RANDOM_DATA_THEN_CLOSE)));
~~~

Fault modes depend on the OS/network stack. WireMock documentation notes that `CONNECTION_RESET_BY_PEER` may behave differently on Windows; do not rely on it as the sole test. Prefer portable malformed/truncated responses and tag reset tests per platform.

### 8.1. What to Assert?

- The client does not return a success object with default fields.
- The error is classified as an appropriate transport/protocol response failure.
- No unbounded retries occur.
- HTTP connections and response streams are released.
- Correlation ID/operation metadata appear in diagnostic logs.
- Sensitive SOAP payloads or WS-Security Headers are not logged.

Exact exception types vary across `URLConnection`, Apache `HttpClient`, and JDK `HttpClient`. Assert exception category/cause semantics rather than hardcoding implementation-specific exceptions unless the project locks down that sender.

## 9. Distinguishing HTTP Error Responses from Truncated Responses

| Scenario | HTTP Headers | Body | Typical Client Outcome |
|---|---|---|---|
| SOAP Sender Fault | Often HTTP 500 | Complete SOAP Fault | `SoapFaultClientException` |
| Gateway 502 | HTTP 502 | HTML/JSON | HTTP/transport error |
| Empty response | May be status 200 | Empty | Empty/malformed response |
| Truncated SOAP | Valid status/headers | Unclosed XML | I/O/XML parse error |
| Reset before headers | None | None | Connection exception |
| Read timeout | Incomplete response | Possibly partial | Read timeout/I/O error |

Do not map all of these into `PaymentRejected`. A SOAP Sender Fault means the remote endpoint returned a message-level Fault; a connection reset can leave the outcome unknown.

## 10. Simulating Failures While Uploading the Request

Some failures happen while the client is uploading the body: the server reads part of the request and closes the connection, or a proxy rejects after reading header/body limits. This matters for large SOAP/MTOM payloads because marshalling may produce a long body.

Scenarios to include:

1. Server accepts the connection and closes before reading the body.
2. Server reads part of the body and closes.
3. Server reads the entire request and closes before responding.
4. Server returns HTTP 413 when the body exceeds the threshold.
5. Proxy times out during a slow upload.
6. Client write timeout or connection reset while streaming the request.

WireMock fault simulation is mainly tailored for HTTP stub behavior. To test exact partial request consumption, write a local socket/HTTP test server or use a fault proxy capable of controlling the inbound stream. Malformed response chunks do not simulate every client upload failure.

### 10.1. Distinguishing Incomplete Upload from Server Commit

If the peer disconnects after reading the full request, it may have already processed/committed business logic before the response was lost. The client cannot conclude the transaction did not run solely from an `IOException`. Use an idempotency key/`requestId` and status reconciliation.

## 11. Multi-Layered Size Limits

A SOAP message can hit limits across multiple components:

~~~mermaid
flowchart LR
    A["Client body generation"] --> B["Client sender/stream"]
    B --> C["Proxy request limit"]
    C --> D["HTTP connector limit"]
    D --> E["SOAP/MIME parser limit"]
    E --> F["Application quota"]
~~~

| Location | Measured Data | Purpose |
|---|---|---|
| Client marshalling | Generated XML bytes | Avoid building oversized requests |
| Client attachment source | Raw file/stream bytes | Pre-upload quota |
| Proxy/gateway | HTTP body bytes | Block oversized requests at the edge |
| Servlet connector | Request bytes/buffering | Protect server resources |
| SOAP/MIME parser | Envelope + MIME part sizes | Bound XML/MIME processing |
| Application | Document/business size | Business quota |
| Client response reader | Response bytes | Block oversized partner responses |
| Temp storage | Attachment/temp file bytes | Prevent disk exhaustion |

Limits at the proxy can return HTTP 413 before the SOAP Dispatcher runs. Limits in the application can return a SOAP Sender/Client Fault if the Envelope parsed far enough. Identify the enforcing layer and expected response.

## 12. Checking Request Body Size on the Client Side

When the client marshals objects to SOAP XML or sends MTOM, measure actual bytes, not Java `String` character count. UTF-8 can take multiple bytes per character; MIME boundaries, headers, and the SOAP Envelope also make the total body larger than the payload text.

With a mock HTTP server, inspect the recorded request body. Pseudocode:

~~~java
// Pseudocode: RecordedRequest belongs to a specific mock server,
// not a general Spring-WS API.
RecordedRequest recorded = mockServer.takeRequest();
byte[] requestBytes = recorded.getBody().readByteArray();

assertTrue(requestBytes.length <= configuredMaxRequestBytes);
~~~

Compare byte length against the limit and check `Content-Length`/chunked behavior. If the body is streamed, do not buffer unboundedly just to measure it; use a bounded counting stream or server-side byte counter.

### 12.1. Verifying Oversized Requests Are Rejected

A server receiving SOAP requests should have a clear acceptance boundary: max size and status/Fault when exceeded. Test sending:

- Body below limit: endpoint is invoked.
- Body at exact limit: behavior follows inclusive/exclusive specification.
- Body 1 byte over limit: rejected.
- Chunked body without `Content-Length`: actual bytes still enforced.
- MTOM multipart with an attachment exceeding per-part limit.
- Total attachments exceeding aggregate quota.

Do not inspect only the `Content-Length` header; clients can use chunked transfer or untrusted headers.

## 13. Testing Request Limits on an Embedded Spring-WS Server

To test real limits, run a Spring Boot embedded server on a random port and send large HTTP SOAP POSTs. Do not use `MockWebServiceClient` for this test because it bypasses sockets/connectors.

The test fixture must know where the limit is enforced: reverse proxy, server connector, filter, multipart resolver, SOAP message factory, or application. A valid assertion may be HTTP 413 from the connector/proxy; if the application parses the Envelope, it may return a SOAP Fault per contract. Do not assume every layer returns the same response.

### 13.1. Counting Side Effects

Beyond status, use spies/counters or repository fixtures to confirm oversized requests do not enter the business service and write no data. If the connector/proxy blocks before the servlet, endpoint invocation count must be zero. If the application rejects after parsing, the transaction must not commit.

### 13.2. Chunked Bodies

Send a chunked request without an explicit `Content-Length` to verify real byte-limit enforcement. An implementation checking only `Content-Length` can be bypassed. Use an HTTP client supporting streaming/chunked transfer and a real server; mock transports do not prove framing behavior.

## 14. SOAP XML and Parser Resource Limits

HTTP body size is not the only limit. An XML small in bytes can be deeply nested or contain huge numbers of elements/attributes; therefore, enforce depth/node count/parser complexity limits matching the XML stack and threat model.

Check:

- Max Envelope size.
- Max element depth.
- Max attributes/nodes/text length.
- DTD/external entities disabled.
- XSD import/include catalog allowlist.
- Processing time and parser memory.
- SOAP Header count/size.
- No unnecessary repeated parsing of the same body.

An Envelope below the HTTP body limit can still cause severe memory/CPU pressure if the XML structure is pathological. Test XML depth/node limits alongside security/contract validation.

## 15. MTOM: Per-Part and Total Attachment Limits

MTOM carries binaries via `multipart/related`, with the SOAP Body referencing binaries using `xop:Include` and `Content-ID`. Distinguish these limits:

- SOAP Envelope bytes.
- Number of MIME parts.
- Size of each individual part.
- Aggregate size of attachments.
- MIME header/`Content-ID` length.
- Temp disk bytes and retention time.
- Concurrent upload count.

Test missing/duplicate `Content-ID`, `XOP` references with no matching part, attachments exceeding per-part limits, and multiple parts exceeding aggregate quota. If WS-Security signs attachments, verify the exact profile/bytes; do not just assert the Body contains an XOP element.

### 15.1. Do Not Convert Large Attachments to byte[] by Default

Buffering entire binaries on the heap increases allocations/GC and risks OOM under concurrency. If the contract/workload involves large files, use streaming or bounded temporary storage and verify cleanup across success, Faults, timeouts, disconnects, and shutdown.

## 16. Client-Side Response Body Limits

A partner can return an oversized XML/MTOM response even for a tiny request. SOAP clients need a policy bounding response bytes/total attachments. Many HTTP senders lack a single generic property covering total received bytes; inspect your HTTP client capabilities, bounded stream wrappers, or custom message senders/receivers.

Test responses under the limit succeeding, and responses over the limit rejected before JAXB unmarshalling builds an oversized object graph. With MTOM, count MIME parts as well, not just the SOAP Body. If the HTTP client buffers the entire response before the application sees the message, the limit must be enforced earlier at the transport layer.

## 17. Fault Injection with WireMock

A test can switch stub behavior to simulate HTTP errors:

~~~java
wireMock.stubFor(post(urlPathEqualTo("/soap/payments"))
    .willReturn(aResponse()
        .withStatus(504)
        .withHeader("Content-Type", "text/plain")
        .withBody("upstream timeout")));
~~~

Slow response:

~~~java
wireMock.stubFor(post(urlPathEqualTo("/soap/payments"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "text/xml")
        .withBody(validSoapResponse)
        .withFixedDelay(1800)));
~~~

Partial/corrupt response:

~~~java
wireMock.stubFor(post(urlPathEqualTo("/soap/payments"))
    .willReturn(aResponse()
        .withFault(Fault.MALFORMED_RESPONSE_CHUNK)));
~~~

These are separate scenarios. Do not register overlapping stubs without resetting state. Use scenario names or reset mappings between tests, and inspect the request journal to confirm calls reached the mock server.

## 18. Testing with the Production HTTP Sender

A fault test is only valid if it uses the same HTTP sender type, pool configuration, TLS settings, and timeout policy as production. If tests use `URLConnection` while production uses Apache `HttpClient`/JDK `HttpClient`, exceptions, timeout semantics, pooling, and connection reuse may differ.

Build the template through the exact same configuration factory/bean, overriding only the URI to point to the mock host. Do not mock `WebServiceMessageSender` when the goal is transport fault testing. Mocking the message layer and testing the real HTTP layer are two distinct test levels.

## 19. Retries, Circuit Breakers, and Idempotency

Slow/partial responses can leave the outcome ambiguous. If a client sends a payment, the partner commits successfully, and then the response resets, a second retry can double-charge if the server is not idempotent.

| Failure | Retry? | Condition |
|---|---|---|
| Connect refused before sending | Possible | Retry budget, partner availability |
| Read timeout after sending | Do not blindly retry | Idempotency key and reconciliation |
| Truncated response | Do not blindly retry | Unknown outcome |
| HTTP 429/503 | Possible | `Retry-After`/backoff/idempotency |
| SOAP Sender/Client Fault | Usually no | Request needs fixing |
| SOAP Receiver Fault | Depends | Fault code and partner policy |
| Invalid TLS certificate | Do not keep retrying | Fix trust/config |
| Request/response too large | Do not retry as-is | Change payload/contract |

A circuit breaker stops sending when a partner fails continuously; it does not replace timeouts or idempotency. Retries need an overall deadline, exponential backoff, jitter, max attempts, and error classification.

## 20. Logging and Measuring Fault Tests

~~~text
partner=payments-partner
operation=SubmitPayment
scenario=partial-response
connectTimeoutMs=500
readTimeoutMs=800
requestBytes=20480
responseBytesRead=1024
elapsedMs=812
outcome=TRANSPORT_FAILURE
correlationId=test-corr-001
~~~

Never log raw SOAP Envelopes, `UsernameToken`, `PasswordText`, WS-Security signatures/private keys, payment details, or attachment bytes. In tests, payload fixtures are synthetic and logs can be checked for proper redaction.

Metrics should include timeout counts by connect/read/pool, reset/truncated response counts, 413 counts, request/response bytes, MTOM part counts, upload durations, active connections, and client pool saturation.

## 21. Determinism: Keeping Fault Tests Stable in CI

- Fixed delays should have a wide margin relative to timeout assertions.
- Avoid testing right on the timeout boundary.
- Use dynamic ports and tear down servers in `finally`/`AfterEach`.
- Never use `Thread.sleep` to synchronize tests.
- Use a bounded test-level timeout larger than the client timeout.
- Reset stub mappings/request journals between scenarios.
- Tag OS-sensitive reset tests.
- Use isolated fixtures when tests run in parallel.
- Repeat tests to catch resource leaks.

WireMock notes that `CONNECTION_RESET_BY_PEER` may behave differently on Windows; prefer portable malformed chunks and isolate reset tests by platform. https://wiremock.org/docs/simulating-faults/

## 22. Embedded Server Integration Test Suite

A real test server should verify:

1. HTTP requests under the size limit reach the SOAP endpoint.
2. Requests over the limit are rejected before business side effects.
3. Chunked bodies over the limit are still blocked based on actual bytes.
4. Malformed XML does not reach the business operation.
5. MTOM attachments exceeding per-part/aggregate limits are rejected.
6. Slow uploads are bounded per policy.
7. Proxy 413/504 responses are classified as transport errors, not parsed as SOAP Faults.
8. Valid SOAP Faults still parse when the Envelope is valid.
9. Connection disconnects leave no partial database transactions.
10. Temp attachment files are cleaned up on both success and failure.
11. Health/readiness/shutdown do not hang requests indefinitely.

Use a random-port embedded server and real HTTP. If production sits behind an ingress, at least one test environment must run through a production-like proxy/config; embedded-only tests do not prove edge policies.

## 23. Test Matrix: Slow Network, Mid-Stream Failures, and Size Limits

| ID | Fault Scenario | Layer | Expected Result |
|---|---|---|---|
| N01 | Delay below read timeout | HTTP client | Success |
| N02 | Delay above read timeout | HTTP client | Read timeout |
| N03 | Chunked dribble response | HTTP client | Per read/overall deadline |
| N04 | HTTP 504 | Gateway/client | Communication error |
| N05 | Empty HTTP response | HTTP/message parser | Empty/truncated error |
| N06 | Malformed response chunk | TCP/HTTP | I/O/protocol error |
| N07 | Reset before response headers | TCP | Connection error |
| N08 | Close after partial XML | HTTP/XML | Truncated response, no success |
| N09 | Server reads request then stays silent | Application/HTTP | Timeout, unknown outcome |
| N10 | Slow client write closed by server | Upload/network | Write/connection error |
| S01 | Request under max bytes | Server/proxy | Accept |
| S02 | Request at exact threshold | Size policy | Policy-defined boundary |
| S03 | Request 1 byte over max | Server/proxy | Reject |
| S04 | Chunked request over max | Connector/application | Reject by actual bytes |
| S05 | SOAP XML exceeds Envelope limit | Parser | Reject before business logic |
| S06 | XML depth/node count exceeds limit | Parser | Safe rejection |
| S07 | MIME part exceeds per-part max | MIME layer | Reject |
| S08 | Total MTOM parts exceed quota | MIME/application | Reject |
| S09 | Small body, large attachment | MIME layer | Reject |
| S10 | Partner response exceeds max bytes | Client transport | Abort/fail safely |
| S11 | MTOM response exceeds aggregate limit | Client MIME | Reject |
| R01 | Partner commits then response resets | Business/retry | Unknown outcome, reconcile |
| R02 | Retry with same `requestId` | Idempotency | No duplicate |
| R03 | Retries exceed deadline budget | Resilience | Stop retrying |
| R04 | Repeated delays/failures | Circuit breaker | Open/half-open per policy |
| C01 | Partial upload then disconnect | Server/application | Do not commit partial document |
| C02 | Temp file remains after failure | Storage | Cleanup/recovery |
| C03 | Request size rejected | Endpoint | Business invocation count = 0 |
| C04 | Valid SOAP Fault body | SOAP client | Maps `SoapFaultClientException` |
| C05 | HTTP error body is HTML | SOAP client | Never treated as SOAP Fault |

## 24. Troubleshooting

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Delay test never times out | Sender read timeout differs from test config | Inspect effective sender/client |
| Test hits connect timeout | Mock server not started or connect budget too low | Assert server started/port |
| Dribble response succeeds | Read timeout is idle-read timeout | Check overall deadline |
| Reset test hangs on Windows | OS socket reset behavior | Use portable malformed chunk |
| Unexpected exception type | Different HTTP senders | Inspect cause chain |
| Request-size test does not return 413 | Limit enforced at another layer/app returns Fault | Identify enforcement layer |
| Chunked request bypasses limit | Only `Content-Length` checked | Count actual bytes |
| MTOM upload OOM | Buffering/`byte[]`/raw logging | Streaming/storage quotas |
| Oversized response reaches JAXB | Limit applied too late | Enforce before unmarshalling |
| Retry creates duplicates | Unknown outcome, missing idempotency | `requestId`/reconciliation |
| SOAP Fault turns into transport error | Proxy rewrite or `Content-Type` | Inspect Envelope/headers |
| HTTP 500 HTML mapped to Fault | Overly broad mapper | Inspect body and Fault resolver |
| Temp files leak | Cleanup only on happy path | Test Fault/reset/shutdown |
| Flaky tests | Timing near threshold/shared port | Margins/dynamic port/lifecycle |

## 25. Hands-On Exercise: Simulating an Unstable Payment Partner

**Context:** A Spring-WS client sends `SubmitPayment` over HTTPS to a partner. The request includes `requestId`, `account`, `amount`, and an optional attachment. The client uses `WebServiceTemplate` with connect/read timeouts. The partner occasionally responds slowly, or commits and then resets the connection. The gateway enforces a 2 MiB limit on HTTP requests and 1 MiB per attachment.

### Tasks

1. Configure `WebServiceTemplate` using the production HTTP sender.
2. Set connect/read timeouts and an overall deadline.
3. Start a local WireMock server on a dynamic port.
4. Test a 100 ms delay returning a successful response.
5. Test a delay longer than the read timeout and assert a communication timeout.
6. Test chunked dribble to verify read-timeout semantics.
7. Test malformed response chunks and partial SOAP XML.
8. Test empty responses, HTTP 504, and HTML error responses.
9. Test request bodies under 2 MiB, at the threshold, and over the threshold.
10. Test chunked transfers over the limit without `Content-Length`.
11. Test MTOM with a single attachment under 1 MiB, at the threshold, and over the threshold.
12. Test multiple attachments exceeding aggregate quota if the contract allows multiple parts.
13. Test SOAP XML depth/node limits.
14. Use a real embedded server to verify oversized requests do not enter the business service.
15. Use a partner simulator to simulate commit followed by response reset.
16. Retry with the prior `requestId` and confirm no duplicate payment occurs.
17. Verify timeouts/partial responses never produce a default success object.
18. Verify temp files/streams are cleaned up across every failure branch.
19. Ensure logs contain no credentials/tokens/payment payloads.
20. Run the suite in CI and tag reset-by-peer tests by platform if necessary.

### Self-Check Questions

1. How does connect timeout differ from read timeout?
2. Why might a dribble response fail to trigger an idle read timeout?
3. Which case is fixed delay suited to test?
4. Which behavior does chunked dribble verify?
5. How does a malformed response chunk differ from an HTTP 500 SOAP Fault?
6. Why does `MockWebServiceServer` not prove socket reset handling?
7. Should request size be measured in characters or bytes?
8. Why should you not trust `Content-Length` alone?
9. Does a proxy returning 413 require a SOAP Envelope?
10. How do SOAP parser limits differ from HTTP body limits?
11. Which per-part and aggregate limits apply to MTOM?
12. Why should response limits be enforced before unmarshalling?
13. Does a timeout after `SubmitPayment` prove the partner did not commit?
14. Should an idempotent retry keep or change `requestId`?
15. Why should tests avoid sitting right on the timeout boundary?
16. Why can reset tests behave differently on Windows?
17. How does a SOAP Fault differ from a transport failure?
18. When should you test via ingress instead of only an embedded server?
19. How do you prove an oversized request produced zero business side effects?
20. Why not buffer large attachments onto the heap by default?

### Reference Answers

| Question | Answer |
|---|---|
| 1 | Connect bounds opening the connection; read bounds waiting/reading responses per sender semantics. |
| 2 | Continuously arriving bytes may reset the idle timer even though total response duration is long. |
| 3 | Server accepts the request yet delays the first response bytes. |
| 4 | Response body delivered chunk by chunk over a duration. |
| 5 | A SOAP Fault is a valid Envelope; malformed chunks fail to form a complete message. |
| 6 | `MockWebServiceServer` dispatches in-process with no TCP socket. |
| 7 | Actual bytes of the encoding/stream. |
| 8 | Chunked transfers or spoofed headers may not reflect actual bytes. |
| 9 | No; a proxy can reject before SOAP parsing. |
| 10 | HTTP limits bound total body size; XML limits bound structure/complexity. |
| 11 | Part count, per-part size, total size, headers, and temp storage. |
| 12 | Prevents JAXB/DOM from materializing oversized data in memory. |
| 13 | No; the partner may have committed before the response was lost. |
| 14 | Keep the same key for the same business operation. |
| 15 | Scheduler/CI timing makes outcomes flaky at the exact boundary. |
| 16 | OS socket reset/linger behaviors differ. |
| 17 | A Fault is a SOAP message; a transport failure is a send/receive I/O error. |
| 18 | When testing routing, forwarded headers, edge limits, and proxy timeouts/TLS. |
| 19 | Assert endpoint invocation count equals zero and the DB did not commit. |
| 20 | Avoids heap pressure, GC pauses, and OOM under concurrency. |

## 26. Pre-Production Checklist

- [ ] Connect, pool-acquisition, read/write, and overall deadlines are distinguished.
- [ ] Tests use the exact HTTP sender deployed in production.
- [ ] Fixed delay tests below/above thresholds have stable margins.
- [ ] Chunked dribble tests verify timeout semantics.
- [ ] Partial/truncated/malformed responses are handled safely.
- [ ] HTTP 413/502/503/504 are never mistaken for SOAP Faults.
- [ ] Request max bytes are enforced for both `Content-Length` and chunked streams.
- [ ] Response max bytes are enforced prior to JAXB unmarshalling.
- [ ] XML Envelope size/depth/node limits match the threat model.
- [ ] MIME per-part/aggregate/count/header limits are configured.
- [ ] MTOM streaming/temp storage has quotas and cleanup.
- [ ] Oversized/malformed requests produce zero business side effects.
- [ ] Transport failures after sending requests are treated as unknown outcomes when appropriate.
- [ ] Retries have max attempts, backoff/jitter, deadlines, and idempotency keys.
- [ ] Circuit breakers do not mask permanent contract errors.
- [ ] Mock HTTP server tests use the same HTTP sender configuration as production.
- [ ] Embedded servers and ingress/proxies have separate integration tests.
- [ ] Reset-by-peer tests account for Windows/Unix differences.
- [ ] Logs/metrics contain only safe metadata, no raw SOAP/tokens/attachments.
- [ ] Fault suite is deterministic with dynamic ports and reliable teardown.
- [ ] Temp files/connections/streams close across both success and failure paths.
- [ ] Partner/contract versions have interoperability fixtures.

## 27. Summary

SOAP integration testing must proactively reproduce adverse network and payload conditions that real partners are hard to trigger on demand. **Fixed delays** simulate late responses; **chunked dribble** simulates trickled data; **malformed/truncated/reset faults** simulate broken responses or mid-stream disconnects. These experiments require an HTTP mock server and the same HTTP message sender as production to observe accurate timeouts, exceptions, and connection lifecycles.

Size limits must be enforced at multiple layers: client request generation, proxy, servlet connector, SOAP/MIME parser, application quota, and client response reader. Measure actual bytes rather than characters or `Content-Length` alone; test chunked transfers, SOAP XML complexity, and MTOM per-part/aggregate limits. HTTP 413 at a proxy can happen before any SOAP Envelope exists, whereas valid Fault responses must map per the SOAP contract.

Finally, failures after sending a request can leave an **unknown outcome**. Never blindly retry payments or document submissions just because a response timed out or reset. Preserve idempotency keys, reconcile state, and verify zero partial side effects. Combining WireMock fault injection, embedded-server size tests, proxy tests, and metadata-only observability keeps Spring Web Services resilient to latency, disconnects, and large payloads while safeguarding business correctness.

## References

- [Spring Boot — Web Services: WebServiceTemplateBuilder and HTTP client timeouts](https://docs.spring.io/spring-boot/reference/io/webservices.html)
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/)
- [WireMock — Simulating Faults](https://wiremock.org/docs/simulating-faults/)
- [Spring Framework — Testing Client Applications and mock web servers](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html)
