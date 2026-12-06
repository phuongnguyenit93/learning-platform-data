# Simulating SOAP Faults, Transport Errors, and Unreadable Content

## Learning Objectives

In the **SPRING_WEB_SERVICES** module, SOAP clients must handle both successful responses and errors. Three scenarios that are frequently confused are valid SOAP Faults, HTTP/transport errors without a SOAP Envelope, and responses containing bytes that cannot be read or parsed. Spring Web Services (Spring-WS) provides `WebServiceTemplate`, `WebServiceMessageSender`, `WebServiceConnection`, Fault resolvers, and client testing support to simulate these scenarios.

After this lesson, you will be able to distinguish `SoapFaultClientException`, `WebServiceTransportException`, `WebServiceIOException`, content-type errors, and parse errors; use `MockWebServiceServer` to simulate SOAP responses/Faults; mock senders/connections to produce status/body/I/O failures; test SOAP 1.1/1.2; verify retries/idempotency; and select the right integration test layer.

## 1. Classifying SOAP Call Outcomes

| Outcome | What the Client Receives | Interpretation |
| --- | --- | --- |
| Valid SOAP response | Valid Envelope + Body | Unmarshal and process data. |
| SOAP Client/Sender Fault | SOAP Fault rejecting request | Generally do not retry the same request. |
| SOAP Server/Receiver Fault | SOAP Fault during server processing | Classify code/detail; may be transient. |
| HTTP 401/403 | Authentication/authorization error | Typically blocked before the SOAP dispatcher. |
| HTTP 404/405/415 | Wrong route, method, or media type | Fix endpoint/binding. |
| HTTP 429/503 | Quota/service unavailable | Retry with bounds. |
| Timeout/reset | Incomplete response received | Write operations may already have committed. |
| Empty body | No SOAP document | Message creation/transport failure. |
| HTML/JSON body | Non-SOAP content | Proxy/gateway error page. |
| Malformed XML | Bytes present but XML fails to parse | Message parsing failure. |
| Wrong `Content-Type` | Message factory rejects it | Media type/binding mismatch. |

Do not catch every exception and return an empty response. That prevents callers from distinguishing authentication, validation, infrastructure failures, and uncertain transaction outcomes.

## 2. Three Failure Boundaries

```mermaid
flowchart TD
    A["Application calls WebServiceTemplate"] --> B["Create SOAP request"]
    B --> C["Sender / Connection"]
    C -->|connect, send, read I/O| T["Transport exception"]
    C -->|HTTP response| D["Status + headers + body"]
    D -->|unsupported content type| U["Message creation error"]
    D -->|empty or malformed bytes| P["SOAP parsing error"]
    D -->|valid SOAP Envelope| E["Inspect SOAP Body"]
    E -->|Fault| F["FaultMessageResolver"]
    F --> X["SoapFaultClientException or custom mapping"]
    E -->|normal payload| G["Unmarshaller / application"]
```

**Transport boundary:** send/read/network fails, or the transport handles an HTTP error per implementation.

**Message boundary:** an HTTP response exists, but the message factory cannot build a SOAP message due to content type, body, or parser failure.

**SOAP/application boundary:** a valid Envelope contains a normal payload or a Fault; then the resolver, unmarshaller, or application processes it.

The exact exception depends on the sender, SOAP version, message factory, and Spring-WS version. Test against your actual BOM rather than assuming all malformed responses raise the same exception class.

## 3. Processing Flow Inside WebServiceTemplate

At a high level:

1. Select `WebServiceMessageSender` and create `WebServiceConnection`.
2. Create the request via `WebServiceMessageFactory`.
3. Run client interceptors and marshal payload/headers.
4. Send the request.
5. Receive status, headers, and response stream.
6. Create a SOAP message from the response.
7. If the Body is a Fault, invoke `FaultMessageResolver`.
8. If it is a normal response, run response interceptors and unmarshal.
9. Close the connection/resources.

The default `SoapFaultMessageResolver` normally throws `SoapFaultClientException` on a SOAP Fault. A custom resolver can translate the Fault into a domain exception. Tests must state clearly whether they test the default or a custom resolver.

### 3.1. An HTTP Error Is Not Automatically a SOAP Fault

HTTP 401 may be rejected by Spring Security before `MessageDispatcherServlet`, with no SOAP Envelope. HTTP 500 may carry a SOAP Fault, an HTML proxy page, plain text, or an empty body. Do not infer from the status code alone that the body is always SOAP XML.

### 3.2. A Parse Error Does Not Equal a Network Error

A connection can succeed and read all bytes, yet the XML may be malformed or the `Content-Type` unsupported by the message factory. This is a message parsing failure, distinct from connect/read timeouts.

## 4. Common Exceptions

| Exception | Typical Scenario | How to Handle |
| --- | --- | --- |
| `SoapFaultClientException` | Default Fault resolver receives a SOAP Fault. | Inspect Fault code/detail; do not retry all Faults. |
| `WebServiceTransportException` | Transport/HTTP status or connection failure depending on sender. | Check status/sender/body policy. |
| `WebServiceIOException` | I/O failure during send/read. | Preserve cause; evaluate timeout/reset and outcome. |
| `UnknownContentTypeException` | Unsupported response `Content-Type`. | Investigate proxy/server/binding. |
| `WebServiceMessageException` | Creating/reading/writing the SOAP message failed. | Inspect parser, SAAJ/Axiom, and payload. |
| Runtime/configuration exception | Marshaller/template/programming bug. | Do not treat as a network or retryable error. |

This is a guiding taxonomy. Exception hierarchy and wrapping depend on version and sender. Assert on your wrapper's exception contract and stable cause categories rather than locking tests to parser error message strings.

## 5. Configuring WebServiceTemplate for Tests

```java
@Configuration
public class OrderSoapClientConfiguration {

    @Bean
    SaajSoapMessageFactory orderMessageFactory() {
        SaajSoapMessageFactory factory =
                new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_11);
        return factory;
    }

    @Bean
    WebServiceTemplate orderTemplate(
            SaajSoapMessageFactory messageFactory,
            Jaxb2Marshaller marshaller,
            WebServiceMessageSender sender) {

        WebServiceTemplate template =
                new WebServiceTemplate(messageFactory);
        template.setMarshaller(marshaller);
        template.setUnmarshaller(marshaller);
        template.setMessageSender(sender);
        template.setDefaultUri("https://soap.example.test/ws/orders");
        return template;
    }
}
```

This is a skeleton. `Jaxb2Marshaller` must be configured with the XSD-generated context path/classes; sender, URI, credentials, TLS, and timeouts come from environment configuration. Never hard-code production endpoints or secrets.

For SOAP 1.2, use `SoapVersion.SOAP_12`, the appropriate binding, and test `application/soap+xml`. Changing only the expected Envelope XML without updating the factory and media type is not enough.

## 6. MockWebServiceServer: Simulating SOAP Responses

`MockWebServiceServer` tests `WebServiceTemplate` using a mock connection. It lets you declare request expectations and response creators without a real network.

```java
MockWebServiceServer server =
        MockWebServiceServer.createServer(webServiceTemplate);

server.expect(connectionTo(endpoint))
    .andExpect(payload(expectedRequest))
    .andRespond(withPayload(expectedResponse));

GetOrderResponse response = client.getOrder("ORD-42");

server.verify();
```

`client` is an application wrapper; XML fixtures and endpoint are test data. Import static methods from `RequestMatchers`/`ResponseCreators` matching your Spring-WS version. Call `server.verify()` to confirm expectations were consumed.

### 6.1. Well Suited to Verify

- Request payload, headers, and URI at the client message boundary.
- Marshalling/serialization of the SOAP request.
- Client interceptors along the request/response path.
- Normal SOAP responses and JAXB unmarshalling.
- SOAP Faults returned by the mock server.
- Behavior of the application wrapper upon receiving specific messages.

Do not use it to draw conclusions about DNS, TLS/mTLS, proxies, socket timeouts, servlet filter chains, or production gateways.

## 7. Simulating SOAP Faults

Spring-WS `ResponseCreators` provides Fault creators such as `withFault` depending on the API version.

```java
server.expect(payload(expectedRequest))
    .andRespond(withFault(
        SoapFaultDefinition.CLIENT,
        "Invalid order identifier"));

assertThrows(
    SoapFaultClientException.class,
    () -> client.getOrder("bad-id"));

server.verify();
```

This skeleton assumes the default `SoapFaultMessageResolver`. If a wrapper translates the Fault, the expected exception must be the domain exception. `SoapFaultDefinition.CLIENT` is an API declaration; SOAP 1.2 corresponds to `Sender`. Cross-check overloads/Javadoc for your version.

### 7.1. Fault Reason and Detail

If the contract defines a typed Fault, check the QName/detail code instead of relying on an English reason if it is not part of the contract. Never expose stack traces, keystore paths, tokens, or tenant data in public details.

### 7.2. SOAP 1.1 and SOAP 1.2

SOAP 1.1 uses `faultcode`, `faultstring`, and `detail`; SOAP 1.2 uses `Code`, `Reason`, `Subcode`, and `Detail`. Test message factories, bindings, media types, and Fault semantics separately.

## 8. Non-SOAP-Fault HTTP Statuses

Simulate scenarios such as 401/403, 404/405/415, 429/503, 502/504, and 500 with HTML/plain text/empty body. `MockWebServiceServer` primarily creates SOAP messages; raw HTTP status/body control depends on the API version.

When you need exact control over status codes, headers, and non-SOAP bodies, use a custom `WebServiceMessageSender`/`WebServiceConnection` or an embedded HTTP server with a real sender. Do not assume `withPayload` or `withFault` can simulate every HTTP condition.

## 9. Mocking WebServiceConnection

A test connection can:
- Record requests in `send(WebServiceMessage)`.
- Build responses from streams in `receive(WebServiceMessageFactory)`.
- Reflect statuses in `hasError()`/`getErrorCode()` per the API.
- Throw `IOException` during send/receive.
- Record `close()` and stream cleanup.

Example skeleton:

```java
final class StubConnection implements WebServiceConnection {

    private final InputStream response;
    private final int status;
    private boolean sent;

    StubConnection(InputStream response, int status) {
        this.response = response;
        this.status = status;
    }

    @Override
    public void send(WebServiceMessage message) {
        sent = true;
    }

    @Override
    public WebServiceMessage receive(
            WebServiceMessageFactory factory) throws IOException {
        if (!sent) {
            throw new IllegalStateException("Request not sent");
        }
        return factory.createWebServiceMessage(response);
    }

    @Override
    public boolean hasError() {
        return status >= 400;
    }

    @Override
    public int getErrorCode() {
        return status;
    }

    @Override
    public void close() throws IOException {
        response.close();
    }

    // Implement remaining interface methods per your exact version.
}
```

This is a skeleton and will not compile standalone until all methods required by your BOM are implemented. Use Mockito if you only need to simulate exceptions or verify `close`; use a real sender with an embedded server if you need to prove HTTP integration.

## 10. Empty Bodies and Malformed XML

```java
byte[] empty = new byte[0];

byte[] truncated =
    "<soap:Envelope".getBytes(StandardCharsets.UTF_8);

byte[] malformed = """
    <soap:Envelope
      xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
      <soap:Body><x:Request></soap:Body>
    </soap:Envelope>
    """.getBytes(StandardCharsets.UTF_8);
```

- Empty: no SOAP document.
- Truncated: stream ends before the Envelope is complete.
- Malformed: not well-formed XML or invalid SOAP structure.
- Malformed Fault detail: Envelope parses up to the Fault, but the detail violates the contract.

Depending on SAAJ/Axiom/parser, exceptions may be `WebServiceMessageException`, `SoapMessageCreationException`, or wrapped causes. Assert on the wrapper contract and stable causes rather than parser message text.

## 11. Timeouts, Resets, and I/O Failures

Transport failures can occur during DNS, connect, TLS handshake, send, read, or close.

```java
when(connection.receive(any(WebServiceMessageFactory.class)))
    .thenThrow(new IOException("simulated read timeout"));
```

Tests verify:
- Template/wrapper throws an exception matching the contract.
- The cause chain preserves a useful I/O exception type.
- The connection closes even when `receive` fails.
- No fake success DTO is returned.
- Retries enforce deadlines/budgets.

### 11.1. A Timeout After POST Does Not Prove the Server Didn't Process It

For `SubmitOrder`, the request may have reached the server and committed to the database while the response was lost. Blind retries can create duplicate orders. Use an idempotency key/business request ID, status lookup, or reconciliation.

## 12. Wrong Content-Type and Non-SOAP Responses

Test `text/html` login/proxy pages, `application/json` error objects, `text/plain` gateway messages, SOAP 1.1 media types sent to a SOAP 1.2 client, and SOAP `Content-Type` with a malformed body. The message factory may throw `UnknownContentTypeException` or a message creation exception before the Fault resolver runs.

Do not map HTML/JSON to a business Fault. Log status, content type, correlation, and bounded, redacted diagnostics; never log entire bodies that may contain stack traces or PII.

## 13. HTTP 500 SOAP Fault vs. HTTP 500 HTML

Test all of: HTTP 500 + SOAP Envelope Fault, HTTP 500 + HTML, HTTP 503 + empty body, HTTP 401/403 from a gateway, and HTTP 200 + SOAP Fault if permitted by the stack/profile.

Some senders stop on the HTTP status before parsing the Fault, while others let the Fault resolver read the message. Behavior depends on the transport sender. Do not assert only the status code or assume every HTTP 500 carries a SOAP Fault.

## 14. Custom FaultMessageResolver

`WebServiceTemplate` allows configuring a `FaultMessageResolver`. The default `SoapFaultMessageResolver` usually throws `SoapFaultClientException`; a custom resolver can map typed Faults to domain exceptions.

```java
template.setFaultMessageResolver(
        new SoapFaultMessageResolver());
```

Test custom resolvers with Fault code/namespace v1/v2, detail QName/code, empty or alternate-language reasons, SOAP 1.1 Client/Server, SOAP 1.2 Sender/Receiver, and redaction. A resolver must not swallow a Fault and return null/empty results.

## 15. Retryability

| Error | Retry? | Conditions |
| --- | --- | --- |
| SOAP Client/Sender Fault | Usually no | Fix request/policy. |
| Validation/business Fault | Usually no | Retry only if the code explicitly denotes a transient issue. |
| SOAP Server/Receiver Fault | Possibly | Backoff/idempotency. |
| HTTP 401 | Not immediately | Renew credentials per policy. |
| HTTP 403 | No | Fix authorization. |
| HTTP 404/405/415 | No | Fix endpoint/binding. |
| HTTP 429 | Possibly | `Retry-After`/quota. |
| HTTP 502/503/504 | Possibly | Backoff + jitter + deadline. |
| Connect timeout before send | Possibly | Bounded budget. |
| Read timeout after POST write | Uncertain outcome | Idempotency/reconciliation. |
| Malformed SOAP | No blind retry | Contract/deployment defect. |
| Wrong `Content-Type` | No blind retry | Fix proxy/server. |
| Invalid TLS certificate | No | Fix trust/certificate. |

Retries are governed by application policy: deadlines, exponential backoff, jitter, circuit breakers, and retry budgets. Never implement infinite retries inside a Fault resolver.

## 16. Testing the Application Wrapper

```java
public OrderResult getOrder(String orderId) {
    try {
        return (OrderResult) template.marshalSendAndReceive(
                endpoint, new GetOrderRequest(orderId));
    } catch (SoapFaultClientException ex) {
        throw faultTranslator.translate(ex);
    } catch (WebServiceIOException ex) {
        throw new OrderServiceUnavailableException(ex);
    } catch (WebServiceTransportException ex) {
        throw transportTranslator.translate(ex);
    }
}
```

Inspect the actual exception hierarchy to avoid catching subtypes/base types in the wrong order. For example, `UnknownContentTypeException`/`WebServiceMessageException` are not handled here; the application must define a policy. Never turn programming/configuration errors into "server unavailable."

Mocking `WebServiceTemplate` to test exception mapping is a unit test of the wrapper; it does not prove that a real sender throws the same exception over the network.

## 17. JUnit 5 with MockWebServiceServer

```java
@SpringJUnitConfig(OrderClientTestConfiguration.class)
class OrderSoapClientFaultTest {

    @Autowired
    WebServiceTemplate template;

    @Autowired
    OrderSoapClient client;

    MockWebServiceServer server;

    @BeforeEach
    void setUp() {
        server = MockWebServiceServer.createServer(template);
    }

    @Test
    void mapsClientFaultToDomainValidationError() {
        server.expect(payload(requestFor("bad-id")))
            .andRespond(withFault(
                SoapFaultDefinition.CLIENT,
                "Invalid order identifier"));

        assertThrows(
            InvalidOrderRequestException.class,
            () -> client.getOrder("bad-id"));

        server.verify();
    }
}
```

This skeleton assumes the wrapper, test context, and Fault translator exist. Without translation, the expected exception may be `SoapFaultClientException`. Always verify expectations so tests do not pass when no request was sent.

## 18. Choosing the Right Simulation Layer

| Tool | Use For | Limitations |
| --- | --- | --- |
| `MockWebServiceServer` | SOAP request/response/Fault at the client message seam. | No TLS/socket/gateway. |
| Mockito sender/connection | I/O, status/body, and `close`. | Does not simulate the full HTTP stack. |
| Embedded HTTP server | Status/headers/raw body/timeouts with a real sender. | Does not represent every partner stack. |
| Partner interoperability | SOAP version, WS-Security, certs, MTOM/MIME. | Requires approved environment/credentials. |
| Load/resilience test | Latency, concurrency, retry storms/resource limits. | Requires a controlled environment. |

Choose the smallest seam that answers the question. Do not build a large custom mock HTTP stack when an embedded server with a real sender fits better.

## 19. SOAP 1.1 and SOAP 1.2

SOAP 1.1 Envelope namespace is `http://schemas.xmlsoap.org/soap/envelope/` and typically `Content-Type` `text/xml`. SOAP 1.2 uses `http://www.w3.org/2003/05/soap-envelope` and `application/soap+xml`. Fault 1.1 uses `faultcode`/`faultstring`/`detail`; 1.2 uses `Code`/`Reason`/`Subcode`/`Detail`.

Test the right message factory, binding, media type, Fault code/detail, and wrong-version rejection. Do not just change the expected XML namespace while leaving the transport setup unchanged.

## 20. Unreadable Responses and Lifecycle

| Scenario | How to Construct | Expectation |
| --- | --- | --- |
| Empty body | Zero-length stream | Does not produce a normal payload. |
| Truncated XML | Cut off mid-Envelope | Parsing/message failure. |
| Malformed XML | Misnested tags | Parsing failure. |
| Wrong media type | HTML/JSON/text | Content-type/message failure. |
| Unsupported charset | Header/bytes mismatch | Decode/parser failure. |
| Read `IOException` | Stream throws I/O mid-read | I/O exception and cleanup. |
| Missing SOAP Body | Invalid Envelope structure | SOAP/message failure. |
| Malformed Fault detail | Invalid detail | Does not translate into a fake business error. |
| Oversized response | Body exceeds limit | Rejects, avoids OOM. |

Verify streams/connections close on both success and failure, retries do not reuse a consumed stream, attachment temp files are cleaned up, timeouts enforce deadlines, and bodies are not buffered/logged unboundedly. Use streams that record `close` or mock connections to verify lifecycle.

## 21. Security in Failure Tests

Never put raw JWTs, UsernameTokens, private keys, certificate bytes, PII, or production files in fixtures. Error pages and Fault details can contain hosts, paths, or stack traces. Inject a sentinel secret into mock responses and assert that public exceptions and logs redact it.

If a SOAP Fault is signed, being able to parse the Fault does not prove the signature is valid. When policy mandates Fault verification, use a dedicated verification path; never treat an unverified Fault as an authenticated result.

## 22. Client Failure Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| F01 | SOAP Client/Sender Fault | Domain validation/policy error. |
| F02 | SOAP Server/Receiver Fault | Retry category per policy. |
| F03 | Fault detail v1/v2 | Correct QName/code. |
| F04 | HTTP 401 | Authentication error, not a business Fault. |
| F05 | HTTP 403 | Authorization error, no blind retry. |
| F06 | HTTP 404/405/415 | Endpoint/binding error. |
| F07 | HTTP 429 | `Retry-After`/quota policy. |
| F08 | HTTP 503/504 | Bounded retry. |
| F09 | Connect timeout | Transport failure. |
| F10 | Read timeout after POST write | Uncertain outcome/idempotency. |
| F11 | Connection reset | I/O error, resources closed. |
| F12 | Empty body | Message creation failure. |
| F13 | Truncated/malformed XML | Parse failure. |
| F14 | HTML `text/html` | Wrong type, no business mapping. |
| F15 | JSON `application/json` | Unknown content type/rejection. |
| F16 | SOAP type + malformed XML | SOAP parsing failure. |
| F17 | Wrong SOAP version | Binding/media type mismatch. |
| F18 | Custom Fault resolver | Correct domain mapping. |
| F19 | `IOException` on receive | Cause preserved, connection closed. |
| F20 | Oversized SOAP/MTOM | Size limit, no OOM. |
| F21 | Secret in body | Not exposed publicly/in logs. |
| F22 | Retry write | No duplicate side effect with idempotency. |

## 23. Exercises and Answers

1. **HTTP 401 without Envelope?** HTTP authentication/transport error, not a SOAP Fault.
2. **Retry Client/Sender Fault?** Usually no; fix request/policy.
3. **Retry Server/Receiver Fault?** Only when the code denotes a transient condition and budget allows.
4. **Read timeout after SubmitOrder?** Outcome uncertain; idempotency/status lookup before retry.
5. **HTTP 500 + HTML?** Do not unmarshal as Fault; classify `Content-Type`.
6. **Empty body?** Report message/transport failure, do not return an empty DTO.
7. **Malformed XML?** Test cause category, do not assert parser message text.
8. **Wrong Content-Type?** Investigate binding/proxy, do not map to a business error.
9. **What does MockWebServiceServer do?** Simulates SOAP client messages, not real networking.
10. **Need socket timeouts?** Embedded HTTP server or transport mock.
11. **Resolver swallows Fault?** Risks hiding errors; propagate/map to a domain exception.
12. **SOAP 1.2 Fault?** Check `Code`/`Reason`/`Subcode` and `application/soap+xml`.
13. **Connection reset?** Preserve cause, clean up, and respect retry budget.
14. **Wrong Fault QName?** Do not mis-map as a business exception.
15. **Signed Fault?** Must be verified separately; parsing does not imply trusted.
16. **HTTP 429?** Respect `Retry-After`, avoid retry storms.
17. **HTTP 403?** Fix authorization, do not retry indefinitely.
18. **Large MTOM response?** Test size limits, integrity, and temp cleanup over real transport.

## 24. Troubleshooting

| Symptom | Cause | Check |
| --- | --- | --- |
| `SoapFaultClientException` instead of domain error | Resolver/translator not configured. | `FaultMessageResolver` and wrapper. |
| HTTP 500 becomes transport exception | Sender handles status before Fault. | Sender and body. |
| HTML becomes message exception | Proxy/login page instead of SOAP. | Status, `Content-Type`, route. |
| Malformed XML gets wrapped | Parser/message factory wraps cause. | Cause chain/version. |
| Mock passes, network fails | Mock does not open TLS/socket/proxy. | HTTP integration with real sender. |
| Unverified expectations | Forgot `server.verify()`. | Test lifecycle. |
| Connection not closed | Broken close path. | Verify `close` on exceptions. |
| Retry creates duplicate order | Timeout after commit. | Idempotency/reconciliation. |
| SOAP 1.2 unsupported media type | Factory/sender mismatch. | WSDL binding/`Content-Type`. |
| Fault detail fails to parse | QName/schema mismatch. | Namespace/fixture. |

## 25. Principles for Durable Testing

- Mock at the exact boundary you want to test.
- Use `MockWebServiceServer` for SOAP request/response behavior.
- Use mocked connections for I/O/status/body control.
- Use an embedded HTTP server for status/headers/timeouts with a real sender.
- Use partner tests for mTLS, WSS4J, SOAP 1.1/1.2, and MTOM.
- Assert on stable exception types/causes rather than parser message text.
- Verify cleanup, retries, idempotency, and side effects.
- Keep fixtures small, versioned, and free of production secrets.
- Test both valid Faults and non-SOAP responses.
- Never treat mock tests as proof that production networking is right.

## 26. Checklist

- [ ] `WebServiceTemplate` has clear `MessageFactory`, marshaller/unmarshaller, sender, and `FaultResolver`.
- [ ] `MockWebServiceServer` is bound to the exact template.
- [ ] Expected request URL/payload/headers are verified.
- [ ] Normal responses unmarshal correctly.
- [ ] SOAP Client/Sender and Server/Receiver Faults are tested.
- [ ] Fault detail QName/code/version mapping is verified.
- [ ] HTTP 401/403/404/405/415 are classified separately.
- [ ] 429/503/504 have appropriate retry policies.
- [ ] Connect/read timeouts, resets, and `IOException`s are simulated.
- [ ] Empty/truncated/malformed XML is tested.
- [ ] Wrong `Content-Type`/HTML/JSON never becomes a business Fault.
- [ ] HTTP 500 SOAP Fault is distinguished from HTTP 500 HTML.
- [ ] SOAP 1.1/1.2 media types and Fault formats are tested separately.
- [ ] Connections/streams/attachment temp files are cleaned up.
- [ ] Read timeouts on writes use idempotency/reconciliation.
- [ ] Custom Fault resolvers never swallow errors or leak data.
- [ ] Fault signatures are not treated as verified without explicit checking.
- [ ] Response size/time limits are tested.
- [ ] HTTP integration and partner interoperability tests exist.
- [ ] Fixtures contain no production secrets/PII.

## 27. Official References

1. [Spring-WS 4.1.4 Reference — Client-side testing](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/#client-side-testing) — `MockWebServiceServer` and response creators.
2. [MockWebServiceServer API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/MockWebServiceServer.html) — client testing.
3. [ResponseCreators API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/ResponseCreators.html) — SOAP response/Fault creation.
4. [WebServiceTemplate API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/client/core/WebServiceTemplate.html) — send/receive, sender, and Fault resolver.
5. [WebServiceConnection API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/WebServiceConnection.html) — connection lifecycle.
6. [WebServiceMessageSender API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/WebServiceMessageSender.html) — sender contract.
7. [SoapFaultMessageResolver API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/client/SoapFaultMessageResolver.html) — default Fault handling.
8. [SoapFaultClientException API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/client/SoapFaultClientException.html) — Fault accessors.
9. [WebServiceTransportException API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/client/WebServiceTransportException.html) — transport exception.
10. [WebServiceIOException API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/client/WebServiceIOException.html) — I/O exception.
11. [SOAP 1.1](https://www.w3.org/TR/SOAP/) and [SOAP 1.2](https://www.w3.org/TR/soap12-part1/) — Fault semantics.
12. [RFC 9110 HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) — status and representations.
13. [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — safe diagnostics.
14. [Apache WSS4J Documentation](https://ws.apache.org/wss4j/) — message security verification.

**Example Scope:** Targeted at Spring-WS 4.1.4, Java 17+, and JUnit 5. Sender/connection snippets are skeletons to complete per your actual interfaces/BOM. Maven/Gradle/JUnit were not executed in STEP 4; no runtime verification is claimed. Check Javadoc/version before using overloads or relying on exception behavior.

## Summary

**SOAP Faults, transport errors, and unreadable responses are three distinct scenarios that must be tested separately.** `MockWebServiceServer` simulates SOAP requests/responses at the client message boundary; mocked connections or an embedded HTTP server help produce unusual status codes, timeouts, I/O failures, empty bodies, and malformed XML. The default `SoapFaultMessageResolver` usually turns SOAP Faults into `SoapFaultClientException`; network/parser errors produce other exception groups depending on the sender and message factory.

A resilient client does not swallow errors into empty responses, does not blindly retry after a read timeout on a write operation, and does not mistake an HTTP error page for a SOAP Fault. Classify the layer properly, preserve causes and correlation IDs for diagnostics, clean up connections/streams, and apply idempotency/reconciliation when outcomes are uncertain. Combine mock tests with real HTTP, TLS/mTLS, and interoperability tests so your SOAP client handles errors safely in enterprise environments.
