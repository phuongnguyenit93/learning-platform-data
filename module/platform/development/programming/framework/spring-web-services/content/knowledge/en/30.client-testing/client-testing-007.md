# Testing Callbacks, Interceptors, and Correlation Metadata

A SOAP client does not simply build XML and send it out. Before sending, it may attach SOAP Headers, WS-Addressing metadata, timestamps, WS-Security signatures, or correlation IDs. Upon receiving a response, the client must validate the result, handle SOAP Faults, update request state, and potentially accept asynchronous callbacks over a separate connection. If an interceptor attaches the wrong Header, a callback is processed twice, or a response is matched to the wrong request, the client can send a valid payload yet process the wrong transaction.

**Testing callbacks, interceptors, and correlation metadata** must prove three things:

1. The client sends the right SOAP message and required metadata.
2. Interceptors perform the right responsibilities in the right order without leaking credentials.
3. Responses/callbacks correlate to the exact request, partner, and transaction; duplicates, retries, timeouts, and Faults never mistakenly complete the wrong work.

This lesson belongs to the **Client Testing** chapter of the **SPRING_WEB_SERVICES** module. The module covers contract-first SOAP development with Spring Web Services, XSD/WSDL design, JAXB, endpoints and SOAP clients, handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing. Here the focus is on clients using `WebServiceTemplate`, client interceptors, `MockWebServiceServer`, WS-Addressing, and callback receivers.

Examples use Java 17+, JUnit 5, Mockito, and Spring-WS Test. Specific APIs may differ across Spring-WS versions; domain classes and XML namespaces are illustrative and must match your actual WSDL/XSD.

## 1. Client Components Requiring Testing

```mermaid
flowchart TD
    A["Application service"] --> B["SOAP client adapter"]
    B --> C["Request builder / JAXB"]
    C --> D["Client interceptor chain"]
    D --> E["Message sender / HTTP transport"]
    E --> F["SOAP server"]
    F --> G["SOAP response or Fault"]
    G --> H["Response interceptor"]
    H --> I["Unmarshaller / response mapper"]
    I --> J["Application result"]
    F -. "Async callback later" .-> K["Callback receiver"]
    K --> L["Correlation + idempotency + handler"]
```

| Component | Responsibility | Test Question |
| --- | --- | --- |
| SOAP client adapter | Converts input to SOAP request | Right operation, payload, endpoint? |
| Marshaller | Converts JAXB object to XML | Right namespace, fields, nil/optional? |
| Client interceptor | Adds/checks Headers and security metadata | Runs in right order, exactly once? |
| Message sender | Sends over HTTP/JMS | Right URL, timeout, TLS, and HTTP status? |
| Response interceptor | Processes response before returning to caller | Verifies metadata/signature, doesn't swallow Faults? |
| Fault handling | Maps SOAP Fault to application error | Fault code/reason handled properly? |
| Correlation store | Links requests and callbacks | Matches right partner/job/MessageID? |
| Callback receiver | Receives async responses | Authenticates sender, prevents duplicates/replays? |

Client mocks do not prove TLS handshakes or real callback receiver HTTP endpoints. Pick tools matched to the boundary.

## 2. Distinguishing SOAPAction, WS-Addressing Action, and Correlation

| Field | Meaning | Purpose |
| --- | --- | --- |
| HTTP `SOAPAction` | HTTP header per SOAP 1.1 binding | Selects operation per binding |
| `wsa:Action` | Action URI in SOAP Header | Message semantics |
| `wsa:MessageID` | Unique message ID | Identifies request/message |
| `wsa:RelatesTo` | Reference to related message | Correlates response to request |
| Business correlation ID | Transaction/job ID | Tracks business flow |
| Idempotency key | Deduplication key | Prevents repeated side effects on retry |

`SOAPAction` or `wsa:Action` does not replace `MessageID`; `RelatesTo` is not authorization; a business correlation ID does not automatically guarantee idempotency. Each field serves a distinct purpose.

### 2.1. Correlated Request and Response

```xml
<s:Envelope
    xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:o="https://example.org/orders/v1">
    <s:Header>
        <wsa:Action>urn:example:orders:GetOrder</wsa:Action>
        <wsa:MessageID>urn:uuid:11111111-1111-4111-8111-111111111111</wsa:MessageID>
        <wsa:ReplyTo>
            <wsa:Address>http://www.w3.org/2005/08/addressing/anonymous</wsa:Address>
        </wsa:ReplyTo>
        <wsa:To>https://soap.partner.example.org/orders</wsa:To>
    </s:Header>
    <s:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </s:Body>
</s:Envelope>
```

Response:

```xml
<s:Envelope
    xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:o="https://example.org/orders/v1">
    <s:Header>
        <wsa:Action>urn:example:orders:GetOrderResponse</wsa:Action>
        <wsa:RelatesTo>urn:uuid:11111111-1111-4111-8111-111111111111</wsa:RelatesTo>
    </s:Header>
    <s:Body>
        <o:GetOrderResponse>
            <o:orderId>ORD-1001</o:orderId>
            <o:status>PAID</o:status>
        </o:GetOrderResponse>
    </s:Body>
</s:Envelope>
```

Tests must verify that the response links to the right request, especially when multiple requests run concurrently. Checking only the Body is insufficient if the client manages multiple requests via WS-Addressing.

## 3. MockWebServiceServer for Testing the SOAP Client Side

Spring-WS Test provides `MockWebServiceServer` to set expectations on requests sent by `WebServiceTemplate` and return mock responses. It works well for verifying XML payloads/QNames, `SOAPAction`, SOAP Headers, interceptor-added metadata, responses, SOAP Faults, and call counts.

It does **not** test real servers, TLS handshakes, production certificate trust, or HTTP callback receivers. Those boundaries require separate integration tests.

### 3.1. Configuring the Template for Tests

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
class SoapClientTestConfiguration {
    @Bean
    Jaxb2Marshaller orderMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.ws");
        return marshaller;
    }

    @Bean
    WebServiceTemplate orderWebServiceTemplate(
            Jaxb2Marshaller orderMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(orderMarshaller);
        template.setUnmarshaller(orderMarshaller);
        return template;
    }
}
```

`contextPath` is the XSD-generated JAXB package. If production uses schema validation, a specific SOAP version, or interceptors, the test context must reflect that configuration. Never create a completely different test template and conclude that production interceptors work.

### 3.2. Setting Request and Response Expectations

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

@SpringJUnitConfig(SoapClientTestConfiguration.class)
class OrderSoapClientTest {
    @Autowired
    WebServiceTemplate template;

    MockWebServiceServer server;

    @BeforeEach
    void setUp() {
        server = MockWebServiceServer.createServer(template);
    }

    @Test
    void sendsGetOrderAndMapsResponse() {
        String expectedRequest = """
                <o:GetOrderRequest
                    xmlns:o="https://example.org/orders/v1">
                    <o:orderId>ORD-1001</o:orderId>
                </o:GetOrderRequest>
                """;
        String response = """
                <o:GetOrderResponse
                    xmlns:o="https://example.org/orders/v1">
                    <o:orderId>ORD-1001</o:orderId>
                    <o:status>PAID</o:status>
                </o:GetOrderResponse>
                """;

        server.expect(payload(new StringSource(expectedRequest)))
                .andRespond(withPayload(new StringSource(response)));

        Object result = template.marshalSendAndReceive(
                "https://soap.partner.example.org/orders",
                buildGetOrderRequest("ORD-1001"));

        assertNotNull(result);
        server.verify();
    }
}
```

This is a skeleton: generated JAXB classes and `buildGetOrderRequest` belong to the application. Real tests should assert the type and fields of the result instead of `assertNotNull`. `MockWebServiceServer` must bind to the exact template the client actually uses; if the client creates a different template or sender, the mock server will not intercept requests.

## 4. Verifying SOAPAction and WS-Addressing Headers

Testing only the payload does not confirm the action. You can add a SOAP Action matcher:

```java
import static org.springframework.ws.test.client.RequestMatchers.soapAction;

server.expect(soapAction("urn:example:orders:GetOrder"))
        .andExpect(payload(new StringSource(expectedRequest)))
        .andRespond(withPayload(new StringSource(response)));
```

Matchers and overloads depend on your version. If the contract uses SOAP 1.2, check the media type/`action` parameter per the binding; never assume SOAP 1.1 HTTP `SOAPAction`.

WS-Addressing Headers must be checked by QName/namespace, not by comparing prefixes:

```java
import javax.xml.namespace.QName;
import java.util.Iterator;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.test.client.RequestMatcher;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.SoapHeaderElement;

final class WsAddressingActionMatcher implements RequestMatcher {
    private static final String WSA =
            "http://www.w3.org/2005/08/addressing";
    private final String expected;

    WsAddressingActionMatcher(String expected) {
        this.expected = expected;
    }

    @Override
    public void match(WebServiceMessage message) throws Exception {
        if (!(message instanceof SoapMessage soap)) {
            throw new AssertionError("SOAP message expected");
        }
        QName actionName = new QName(WSA, "Action");
        Iterator<SoapHeaderElement> headers =
                soap.getSoapHeader().examineAllHeaderElements();
        int count = 0;
        String actual = null;
        while (headers.hasNext()) {
            SoapHeaderElement header = headers.next();
            if (actionName.equals(header.getName())) {
                count++;
                actual = SoapHeaderText.read(header.getSource());
            }
        }
        if (count != 1 || !expected.equals(actual)) {
            throw new AssertionError("Unexpected WS-Addressing Action");
        }
    }
}
```

`SoapHeaderText.read` is a test helper converting a `Source` to text for the `MessageFactory`/provider in use. The matcher illustrates checking exact QNames and preventing duplicates; add the DOM/Transformer helper in your test project.

### 4.1. Unique MessageID in Production, Fixed in Tests

```java
public interface MessageIdGenerator {
    String nextMessageId();
}

public final class FixedMessageIdGenerator implements MessageIdGenerator {
    @Override
    public String nextMessageId() {
        return "urn:uuid:11111111-1111-4111-8111-111111111111";
    }
}
```

Inject a generator for deterministic tests. Production must generate unique IDs per contract, such as UUID URNs. Never use a fixed ID for all requests, as responses can correlate to the wrong request or trigger false replay rejections.

## 5. Client Interceptors: Order, Invocation Count, and State

Spring-WS `ClientInterceptor` provides hooks before sending a request, after a response, on a Fault, and upon completion. Interceptors can add trace/correlation Headers, audit, sign messages, verify responses, or handle errors.

Scenarios to test:

- Registered on the right `WebServiceTemplate`.
- Header added exactly once without overwriting security/contract-managed Headers.
- Response hook runs on success.
- Fault hook runs when the server returns a SOAP Fault.
- Fault is not turned into success or swallowed.
- Exceptions from interceptors are handled per client policy.
- No request-specific mutable state stored in singleton interceptors.
- Credentials/signing keys never appear in logs.

### 5.1. Interceptor Adding a Correlation Header

```java
import javax.xml.namespace.QName;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapMessage;

public final class CorrelationHeaderInterceptor
        implements ClientInterceptor {
    private static final QName CORRELATION = new QName(
            "https://example.org/context/v1", "CorrelationId");
    private final CorrelationIdProvider ids;

    public CorrelationHeaderInterceptor(CorrelationIdProvider ids) {
        this.ids = ids;
    }

    @Override
    public boolean handleRequest(MessageContext context) {
        WebServiceMessage request = context.getRequest();
        if (!(request instanceof SoapMessage soap)) {
            return false;
        }
        soap.getSoapHeader()
                .addHeaderElement(CORRELATION)
                .setText(ids.currentCorrelationId());
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext context) {
        return true;
    }

    @Override
    public boolean handleFault(MessageContext context) {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Exception ex) {
        // Do not retain message or principal in fields after request completes.
    }
}
```

`CorrelationIdProvider` is an application dependency. It must return a per-invocation correlation ID rather than using a singleton mutable `currentId` field. Concurrent requests can overwrite each other's IDs if state is scoped improperly.

### 5.2. Testing Hooks in Isolation vs. Testing Wiring

You can unit test an interceptor with `MessageContext`:

```java
@Test
void addsCorrelationHeader() {
    CorrelationIdProvider ids = () -> "corr-1001";
    CorrelationHeaderInterceptor interceptor =
            new CorrelationHeaderInterceptor(ids);
    MessageContext context = soapMessageContext(
            "<o:GetOrderRequest xmlns:o='https://example.org/orders/v1'/>");

    assertTrue(interceptor.handleRequest(context));
    assertEquals(1, countHeader(
            context.getRequest(),
            new QName("https://example.org/context/v1",
                    "CorrelationId")));
}
```

`soapMessageContext` and `countHeader` are test helpers creating messages via Spring-WS `MessageFactory`. This test only checks hook logic; it does not prove the interceptor is wired into the template. Add `MockWebServiceServer` expectations on actual requests sent by the template.

### 5.3. Verifying Chain Order

A chain might be designed as:

```text
Request:
  [Tracing] → [Correlation] → [WS-Security signing] → [Transport]

Response:
  [Transport] → [WS-Security validation] → [Correlation check] → [Tracing]

Fault:
  [Transport] → [Security/Fault handling] → [Audit]
```

Actual order depends on configuration and framework version; do not assume response hooks automatically run in reverse request order unless the contract guarantees it. Use an event recorder in tests:

```java
final class RecordingInterceptor implements ClientInterceptor {
    private final String name;
    private final List<String> events;

    RecordingInterceptor(String name, List<String> events) {
        this.name = name;
        this.events = events;
    }
    @Override
    public boolean handleRequest(MessageContext context) {
        events.add(name + ":request");
        return true;
    }
    @Override
    public boolean handleResponse(MessageContext context) {
        events.add(name + ":response");
        return true;
    }
    @Override
    public boolean handleFault(MessageContext context) {
        events.add(name + ":fault");
        return true;
    }
    @Override
    public void afterCompletion(MessageContext context, Exception ex) {
        events.add(name + ":complete");
    }
}
```

Use two instances with distinct names, register them just like production, and verify events after both a successful request and a Fault. Tests must reflect the exact ordering intentionally required by the application.

### 5.4. Easy-to-Miss Interceptor Bugs

- Signing the message before the correlation Header is added: the new Header is left unsigned.
- Logging the full Envelope after tokens or certificates are attached.
- An interceptor returning `false` halts the chain, yet tests only verify responses.
- `handleFault` swallows exceptions, making callers think the request succeeded.
- Retries create duplicate Headers or semantically wrong `MessageID`s.
- Reading response Headers before security validation completes.
- Mutable fields in singletons mixing request state across threads.

## 6. Testing Callbacks and RelatesTo

When a client sends a request with a `MessageID`, an asynchronous response must reference that message via `RelatesTo` or a dedicated correlation contract. Callback handlers must never look up jobs using an unscoped ID alone.

```java
public record PendingSoapRequest(
        String partnerId,
        String tenantId,
        String messageId,
        String businessCorrelationId,
        String idempotencyKey,
        String expectedAction,
        Instant expiresAt) { }
```

Fields are generated and stored per security design. Never trust self-asserted partner/tenant values in a callback without authenticating the sender; correlation lookups must be scoped by partner and tenant.

### 6.1. Responses Can Arrive Out of Order

```mermaid
sequenceDiagram
    participant C as SOAP Client
    participant S as Partner Service
    C->>S: Request A (MessageID=msg-A)
    C->>S: Request B (MessageID=msg-B)
    S-->>C: Response B (RelatesTo=msg-B)
    S-->>C: Response A (RelatesTo=msg-A)
    Note over C: Match by correlation, not arrival order
```

Tests must prove response B completes job B and response A completes A. A `lastRequestId` variable or uncorrelated FIFO queue will mismatch out-of-order responses.

### 6.2. Correlation Cases to Test

| Scenario | Expected Behavior |
| --- | --- |
| `RelatesTo` matches pending request | Matches exact request |
| `RelatesTo` does not exist | Reject/quarantine, never guess |
| `RelatesTo` belongs to another partner | Reject |
| `RelatesTo` belongs to another tenant | Reject |
| Callback arrives after expiry | Reject or apply late-response policy |
| Callback arrives twice | Idempotent acknowledgement, no repeated side effect |
| Two requests share business correlation, different `MessageID` | Disambiguate per contract |
| Response `Action` mismatches | Reject |
| Invalid callback signature | Reject before updating pending state |
| Valid signature but wrong tenant | Authorization rejects |

## 7. Callback Receivers and Duplicate Delivery

A callback receiver is a new endpoint. Tests must verify: sender identity via mTLS/WS-Security/JWT per contract; valid `RelatesTo`; right response `Action` and payload QName; matching tenant/partner ownership; timestamp/replay policies; duplicate callbacks never execute business side effects twice; and late callbacks or missing pending requests are handled deliberately.

Pseudocode:

```java
CallbackResult accept(
        VerifiedPartner partner,
        VerifiedTenant tenant,
        CallbackMessage message) {
    PendingSoapRequest pending = store.find(
            partner.id(), tenant.id(), message.relatesTo())
        .orElseThrow(UnknownCorrelationException::new);

    if (!pending.expectedAction().equals(message.action())) {
        throw new CallbackRejectedException();
    }
    return store.completeOnce(
            pending.messageId(),
            message.idempotencyKey(),
            () -> businessHandler.handle(message.payload()));
}
```

This is pseudocode. `completeOnce` must be atomic/transactional, using unique constraints, compare-and-set, or an inbox table with a unique key. An in-memory `if` check will not stop two nodes from processing duplicates concurrently.

## 8. SOAP Faults, Transport Errors, and Retries

| Failure | Client Symptom | Test Coverage |
| --- | --- | --- |
| SOAP Sender/Client Fault | `SoapFaultClientException`/fault exception per API | Code/reason/detail contract |
| SOAP Receiver/Server Fault | Fault from server | Retry classification |
| HTTP 401/403 | HTTP/transport error; possibly no SOAP Envelope | Authentication handling |
| HTTP 404/415 | Transport/protocol error | Endpoint/media type |
| DNS/connect timeout | Transport exception | Timeout/retry |
| TLS handshake | SSL exception | Trust/hostname/mTLS |
| Interceptor exception | Client invocation failure | Not swallowed, no corrupted state |
| Correlation mismatch | Application security rejection | Pending job not updated |

Never assume every error becomes a SOAP Fault. HTTP security filters can reject before the dispatcher; TLS fails before any message; HTTP error bodies may not be SOAP.

### 8.1. Mocking SOAP Faults

```java
import static org.springframework.ws.test.client.ResponseCreators.withServerOrReceiverFault;

server.expect(payload(new StringSource(expectedRequest)))
        .andRespond(withServerOrReceiverFault(
                "Order service temporarily unavailable",
                Locale.ENGLISH));

assertThrows(SoapFaultClientException.class,
        () -> template.marshalSendAndReceive(endpoint, request));
```

Creators, imports, and exception types depend on your Spring-WS and SOAP versions. Use the right message factory/binding; when required by contract, verify Fault code/reason rather than merely asserting an exception occurred.

### 8.2. Do Not Retry Every Fault

| Error | Default Retry? | Notes |
| --- | --- | --- |
| SOAP Sender/Client Fault from bad request | No | Fix request/contract |
| Transient SOAP Receiver/Server Fault | Possibly | Bounded retry + idempotency |
| HTTP 429/503 | Possibly | Respect quota/`Retry-After` |
| HTTP 401/403 | Do not auto-retry credentials | Inspect token/permissions |
| Timeout after server may have processed | Only with idempotency | Outcome may be `UNKNOWN` |
| TLS certificate/hostname failure | No | Fix trust/identity |
| Correlation mismatch | No | Security/integrity rejection |

Tests must verify retries do not trigger duplicate side effects. Clearly define `MessageID`/idempotency semantics: each attempt may use a new `MessageID` while keeping the business idempotency key, or reuse `MessageID` per contract; never conflate the two roles.

## 9. Timeouts, Retries, and Non-Repeating Interceptors

When the client retries, verify:

- Actual request count matches retry budget.
- Interceptors do not add duplicate Headers across attempts.
- Credentials/signatures per attempt satisfy timestamp/nonce policy.
- Correlation/business IDs remain linked to the same operation.
- `MessageID`/idempotency keys follow the contract.
- Late responses from earlier attempts never mistakenly complete newer attempts.
- Cancellation/timeout cleans up pending state or marks it `UNKNOWN`.

Never hide retries inside an interceptor if an application retry policy also runs; that can multiply attempt counts. Separate retry orchestration from message mutation and record retries via events/metrics.

## 10. Reading Response Headers Safely

Response interceptors or client adapters may read `RelatesTo`, `Action`, trace IDs, or security metadata. Only read Headers after message security validation completes if the contract requires signatures.

Verify QName/namespace, single Header occurrence, `RelatesTo` matching a pending message, `Action` appropriate for a response, and role/actor/`mustUnderstand` per binding. Never trust `From`, tenant, or partner from unauthenticated Headers. If a Header drives an integrity-sensitive decision, it must be included in the actual signed parts and be the exact node consumed by the application.

Do not use broad XPath expressions matching all elements with the same local name if XML Signature Wrapping risks causing the client to read an unsigned node.

## 11. Security Boundary: Mocks Do Not Prove Production Certificates

| Test | Proves | Does Not Prove |
| --- | --- | --- |
| Mockito verify interceptor | Hook interaction/mock wiring | Cryptographic validity of XML Signature |
| `MockWebServiceServer` inspects Header | Client message Headers/payload | Real TLS handshake |
| WSS4J test with test keys/certs | Signature/token validation under test config | Production CA/truststore/rotation |
| HTTPS integration | TLS/hostname/mTLS under test setup | Production gateway without proxy |
| Partner interoperability | Fixture/staging compatibility | Arbitrary configs outside test env |

Never put production private keys or tokens in fixtures. Never disable hostname verification, signature validation, or trust checks to make tests pass.

## 12. Testing Asynchronous Flows and Thread Safety

A SOAP client can issue multiple requests concurrently and receive out-of-order callbacks. Tests should dispatch at least two requests with distinct `MessageID`s, return responses in reverse order, verify each `Future`/job receives its exact result, send concurrent duplicate callbacks, test late or wrong-partner/tenant callbacks, check pending registry cleanup/expiry, and ensure interceptors store neither correlation nor principals in mutable fields.

Illustrative sketch:

```java
@Test
void matchesOutOfOrderResponsesByMessageId() {
    PendingRequestStore store = new InMemoryPendingRequestStore();
    store.register(pending("partner-A", "TENANT-A", "msg-A"));
    store.register(pending("partner-A", "TENANT-A", "msg-B"));

    coordinator.accept(response("msg-B", "ORD-2002"));
    coordinator.accept(response("msg-A", "ORD-1001"));

    assertEquals("ORD-1001", store.resultFor("msg-A").orderId());
    assertEquals("ORD-2002", store.resultFor("msg-B").orderId());
}
```

This is a unit-test sketch; store, coordinator, and fixtures are domain test doubles. It tests correlation logic, not the HTTP callback listener or WSS4J.

## 13. Client Testing Matrix

| Area | Success Cases | Failure/Negative Cases |
| --- | --- | --- |
| Request mapping | Accurate QName/body | Wrong namespace/fields |
| SOAP Action | Action matches binding | Action mismatch |
| WS-Addressing | Valid `MessageID`/`Action`/`ReplyTo` | Missing/duplicate/invalid |
| Request interceptor | Header added once | Duplicate/header overwrite |
| Response interceptor | Accurate `Action`/`RelatesTo` | Uncorrelated response |
| Fault callback | Accurate Fault mapping | Fault swallowed/details leaked |
| Correlation | Out-of-order matched accurately | Unknown/foreign tenant/partner |
| Idempotency | Safe duplicate ack | Repeated side effects |
| Retry | Bounded retry per policy | Retry storm/double execution |
| Security | Valid signature/cert fixture | Bad signature/untrusted cert |
| Transport | Expected status/media type | Timeout/TLS/401/415 |
| Concurrency | Independent concurrent requests | Cross-request interceptor state leakage |

## 14. Fixtures and Test Organization

```text
src/test/java/
  .../client/
    OrderSoapClientTest.java
    CorrelationHeaderInterceptorTest.java
    WsAddressingMatcherTest.java
    CallbackCoordinatorTest.java
    CallbackReceiverTest.java
    SoapFaultMappingTest.java
src/test/resources/
  soap/
    get-order-request.xml
    get-order-response.xml
    get-order-fault.xml
    response-wrong-relates-to.xml
    duplicate-correlation-header.xml
  certificates/
    test-client.p12
    test-truststore.p12
```

Never commit production keys/tokens; certificate fixtures must contain test keys only. XML fixtures must match the WSDL/XSD version. Use a fake `Clock`/ID generator for deterministic expiry and correlation tests.

## 15. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Tests pass but Header missing on wire | Interceptor not wired to real template | `MockWebServiceServer` on exact template |
| Header appears twice | Duplicate registration / retry mutation | Check QName count and invocations |
| Response matched to wrong job | Matched by arrival order / last ID | Match by `RelatesTo`/`MessageID` |
| Duplicate callback double-updates | Non-atomic idempotency | Unique key/inbox/transaction |
| Fault treated as success | `handleFault`/exception mapping swallows error | Assert Fault path |
| Retry creates multiple transactions | `MessageID`/idempotency conflated | Separate attempt ID and business key |
| Signature omits Header | Signing runs before Header mutation | Sign after all protected Headers |
| Token leaked in logs | Full Envelope dumped | Redact/sanitize |
| Flaky concurrency test | Mutable interceptor field | Invocation-local state |
| Mocks used to claim TLS works | No handshake performed | HTTPS integration test |
| Late callback completes expired job | Missing expiry/state check | Explicit late-response policy |

## 16. Workflow for Adding a New Test

1. Identify whether the test targets request mapping, interceptors, responses, Faults, callbacks, or correlation.
2. Choose the boundary: interceptor unit test, `MockWebServiceServer`, callback coordinator unit test, or HTTP integration.
3. Use a minimal fixture with clear `MessageID`/correlation values.
4. Assert payloads and Headers whenever Headers belong to the contract.
5. Verify invocation counts and side effects.
6. Add negative cases: missing, duplicate, mismatch, unknown, late, and replay.
7. If security-dependent, use test crypto fixtures and check actual signed parts.
8. If transport-dependent, run HTTP/TLS integration tests.
9. Classify failures cleanly: message construction, interceptor, transport, Fault mapping, correlation, or receiver.

## 17. Self-Check Exercises

**Q1.** Does `MockWebServiceServer` verify TLS hostname verification?

**Answer:** No. That requires an HTTPS integration test with a real handshake.

**Q2.** Are `SOAPAction` and `wsa:Action` the same Header?

**Answer:** No. `SOAPAction` is an HTTP header in SOAP 1.1 binding; `wsa:Action` is a WS-Addressing SOAP Header.

**Q3.** What is `RelatesTo` used for?

**Answer:** Linking a response to a prior message; it does not grant authorization or guarantee idempotency by itself.

**Q4.** Why must out-of-order responses be tested?

**Answer:** Concurrent requests can return out of order; matching by arrival order will complete the wrong job.

**Q5.** What is wrong with an interceptor adding a correlation Header after XML Signature?

**Answer:** The Header will not be covered by the signature. Mutation/signing order must protect all required parts.

**Q6.** Why shouldn't a correlation ID be stored in a singleton interceptor field?

**Answer:** Concurrent requests overwrite state and pick up the wrong ID; use invocation-local or scoped context.

**Q7.** Two callbacks with the same `RelatesTo` arrive concurrently; is an in-memory boolean enough to prevent duplicates?

**Answer:** No, not in multi-threaded or multi-node systems; use transactions, unique constraints, or compare-and-set.

**Q8.** A callback has a valid signature, but the partner lacks tenant authorization—should it be accepted?

**Answer:** No. Signer authentication and business authorization are two separate steps.

**Q9.** Should every SOAP Fault be retried?

**Answer:** No. Sender Faults usually require fixing the request; Receiver Faults may be transient; follow retry policy and idempotency rules.

**Q10.** Why test the Fault hook separately?

**Answer:** Interceptors can swallow exceptions or skip auditing Faults if only happy-path responses are tested.

**Q11.** Should a fixed `MessageID` from unit tests be used in production?

**Answer:** No. Fixed IDs are test fixtures only; production needs unique IDs and replay/correlation policies.

**Q12.** Does a passing mock client test prove the HTTP callback receiver endpoint works?

**Answer:** No. You need receiver tests and HTTP integration tests against the real endpoint.

## Remember

- **`MockWebServiceServer`** verifies requests/responses sent by the exact `WebServiceTemplate`; it does not verify TLS handshakes or callback HTTP servers.
- Distinguish **`SOAPAction`, WS-Addressing `Action`, `MessageID`, `RelatesTo`, business correlation ID, and idempotency key**.
- Client interceptors require testing **wiring, order, invocation count, response/Fault hooks, and thread safety**.
- Headers requiring signatures must be added before signing; tests must verify actual signed parts.
- Match responses/callbacks via verified correlation scoped by partner/tenant, supporting out-of-order arrival.
- Duplicate and late callbacks require atomic state transitions and idempotency; never rely on plain in-memory variables in distributed systems.
- Do not retry every SOAP Fault/transport error; separate permanent, transient, and uncertain-timeout failures.
- Real TLS, mTLS, certificate trust, and HTTP callbacks require integration tests at their actual transport boundaries.
