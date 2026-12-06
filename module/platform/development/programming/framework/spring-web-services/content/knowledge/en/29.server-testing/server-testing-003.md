# RequestCreator, RequestCreators, and Building Requests from Payloads or Envelopes

In Spring Web Services (Spring-WS) server testing, **RequestCreator** describes how to prepare an incoming SOAP request. The **RequestCreators** class provides factory methods to build requests from XML payloads, SOAP Headers, or full SOAP Envelopes. Choosing the right creator keeps tests focused on endpoint mapping and business payloads, or lets you verify message-level behavior such as SOAP version, WS-Addressing, WS-Security, and required Headers.

This lesson belongs to the **Server Testing** chapter of the **SPRING_WEB_SERVICES** module. The module develops SOAP services contract-first, so tests must align with XSD/WSDL, QNames, JAXB mapping, endpoints, interceptors, SOAP Faults, and XML security. A schema-valid payload is not guaranteed to be a policy-compliant SOAP message: a missing Header, wrong Envelope namespace, or missing WS-Security can cause a request to be rejected before the endpoint runs.

The core tool is **MockWebServiceClient**, used for server-side Spring-WS testing inside an application context. It is an in-process test client: it dispatches messages through Spring-WS components without **opening a real TCP/HTTP socket**. Therefore, it does not prove TLS handshakes, reverse proxies, connector limits, or MIME wire behavior.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the role of `RequestCreator` and `RequestCreators`.
2. Build requests from payloads using `withPayload`.
3. Build requests with SOAP Headers or full SOAP Envelopes.
4. Distinguish between payload, Header, and Envelope.
5. Use `MockWebServiceClient` through endpoint mappings and interceptors.
6. Write a custom `RequestCreator` for dynamic Headers and test fixtures.
7. Choose XML `Source` types and manage stream lifecycles.
8. Write tests for SOAP 1.1/1.2, WS-Addressing, SOAP Faults, and WS-Security.
9. Recognize the limits of in-process tests and when HTTP integration tests are required.
10. Verify that rejected requests produce no business side effects.

## 2. What is RequestCreator?

`RequestCreator` represents **how to construct the incoming `WebServiceMessage`**. The test client invokes the creator to prepare the request, and Spring-WS then dispatches it through endpoint mappings, interceptors, the endpoint adapter, and the endpoint.

~~~mermaid
sequenceDiagram
    participant T as Test
    participant C as MockWebServiceClient
    participant R as RequestCreator
    participant M as WebServiceMessage
    participant D as Spring-WS dispatcher
    participant E as Endpoint
    T->>C: sendRequest(creator)
    C->>R: createRequest(message)
    R->>M: write payload/header/envelope
    C->>D: dispatch message
    D->>D: mapping + interceptors
    D->>E: invoke endpoint
    E-->>C: response message
    C-->>T: ResponseActions
~~~

| Layer | Contents | Example |
|---|---|---|
| Payload | Business element inside the SOAP Body | `SubmitPaymentRequest` |
| SOAP Header | Control/constraint metadata | `wsa:Action`, `wsse:Security` |
| SOAP Envelope | Envelope, optional Header, and Body | Complete SOAP message |

If you are only testing JAXB or business logic, a payload creator is usually enough. If you are testing `mustUnderstand`, WS-Addressing, WS-Security, SOAP roles, or SOAP version, you need an appropriate Header or Envelope.

## 3. MockWebServiceClient in Spring-WS tests

Example creating a client from an application context:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.context.ApplicationContext;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.ws.test.server.MockWebServiceClient;

class PaymentEndpointTest {
    @Autowired
    ApplicationContext applicationContext;

    MockWebServiceClient client;

    @BeforeEach
    void setUp() {
        client = MockWebServiceClient.createClient(
            applicationContext
        );
    }
}
~~~

This is a skeleton; the test context must be initialized by the Spring Test framework or Spring Boot test support to inject `ApplicationContext`. The context must include the endpoints, mappings, adapters, and interceptors under test.

Example sending a payload:

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import org.springframework.xml.transform.StringSource;

client.sendRequest(
    withPayload(new StringSource("""
        <pay:CheckStatusRequest
            xmlns:pay="urn:example:health:v1"/>
        """))
).andExpect(noFault());
~~~

This illustrates the basic flow. Packages, static imports, and APIs must match your project's Spring-WS test artifact. A `noFault` assertion only verifies there is no SOAP Fault; it does not prove response fields, security policy, or transport.

### 3.1. Test dependency

Use the Spring-WS test dependency from the same version line as the Spring-WS runtime. If the project uses the Spring Boot BOM, let the BOM manage compatible versions. Never pull a newer Spring-WS test artifact into an older project where Spring Framework or WSS4J is on a different version line.

## 4. RequestCreators.withPayload

`withPayload(Source)` creates a request placing the `Source` inside the SOAP Body. This is the right creator when a test focuses on the payload root QName, JAXB mapping, `PayloadRoot`-style endpoint mapping, schema validation, and business behavior.

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import org.springframework.xml.transform.StringSource;

RequestCreator request = withPayload(
    new StringSource("""
        <pay:GetPaymentRequest
            xmlns:pay="urn:example:payments:v1">
            <pay:paymentId>PAY-100</pay:paymentId>
        </pay:GetPaymentRequest>
        """)
);
~~~

For dynamic requests, create a fresh `Source` per test or invocation. Never reuse a stream that has already been consumed or closed. A creator should hold only immutable fixture data, not a message instance.

### 4.1. QName matters more than prefix

Two payloads can share the same QName even with different prefixes:

~~~xml
<pay:GetPaymentRequest xmlns:pay="urn:example:payments:v1">
    <pay:paymentId>PAY-100</pay:paymentId>
</pay:GetPaymentRequest>
~~~

~~~xml
<x:GetPaymentRequest xmlns:x="urn:example:payments:v1">
    <x:paymentId>PAY-100</x:paymentId>
</x:GetPaymentRequest>
~~~

The prefixes `pay` and `x` differ, yet the namespace URI and local name are identical. Endpoint mappings must match by QName and should not depend on prefixes unless the contract requires a specific serialization. Dropping the namespace URI or changing to a slightly different namespace produces a different QName.

### 4.2. When is withPayload not enough?

A payload-only creator is insufficient when tests need to prove:

- `wsa:Action` present in the SOAP Header.
- `wsse:Security` generated and verified by WSS4J.
- Different Envelope namespaces between SOAP 1.1 and SOAP 1.2.
- `mustUnderstand`, `actor`/`role`, and SOAP Header processing.
- Fault codes/reasons per SOAP version.
- Proper serialization of MIME/MTOM parts.

## 5. Adding SOAP Headers with a custom RequestCreator

`RequestCreators` 4.1.x does not provide a `withSoapHeader(Source)` factory method. When you need Headers alongside a payload, write a custom `RequestCreator`, or use `withSoapEnvelope` for fixed fixtures containing both Header and Body. The example below uses a custom creator to build a WS-Addressing Action:

~~~java
import org.springframework.xml.transform.StringSource;

client.sendRequest(
    new PartnerRequestCreator(
        "urn:example:payments:GetPayment",
        new StringSource("""
        <pay:GetPaymentRequest
            xmlns:pay="urn:example:payments:v1">
            <pay:paymentId>PAY-100</pay:paymentId>
        </pay:GetPaymentRequest>
        """)
    )
).andExpect(noFault());
~~~

Do not assume an API overload exists to combine multiple creators. In Spring-WS 4.1.x, `RequestCreators` focuses on `withPayload` and `withSoapEnvelope`; separate Headers require a custom creator or a full Envelope fixture.

The Header must reside inside the SOAP Header and use the standard namespace URI. Placing `wsa:Action` inside the Body is not equivalent to an Action Header. Custom tenant or correlation headers also require explicit QNames and versions.

### 5.1. SOAP role and mustUnderstand

Create separate test cases for processed Headers, required Headers with no matching interceptor, Headers targeted at a different role, and duplicate Headers forbidden by contract. The expected outcome is not always `noFault`; for an unrecognized `mustUnderstand` Header, the server may be required to return a Fault.

## 6. RequestCreators.withSoapEnvelope

`withSoapEnvelope(Source)` lets a test supply the **entire SOAP Envelope**. Use it when you need control over SOAP version, Headers, Body, namespaces, roles, or message structure.

~~~java
import static org.springframework.ws.test.server.RequestCreators.withSoapEnvelope;
import org.springframework.xml.transform.StringSource;

client.sendRequest(
    withSoapEnvelope(new StringSource("""
        <soap:Envelope
            xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:wsa="http://www.w3.org/2005/08/addressing"
            xmlns:pay="urn:example:payments:v1">
            <soap:Header>
                <wsa:Action>urn:example:payments:GetPayment</wsa:Action>
            </soap:Header>
            <soap:Body>
                <pay:GetPaymentRequest>
                    <pay:paymentId>PAY-100</pay:paymentId>
                </pay:GetPaymentRequest>
            </soap:Body>
        </soap:Envelope>
        """))
).andExpect(noFault());
~~~

This is SOAP 1.1 because the Envelope namespace is `http://schemas.xmlsoap.org/soap/envelope/`. SOAP 1.2 uses `http://www.w3.org/2003/05/soap-envelope` with a different binding and Content-Type. Do not just swap the HTTP Content-Type; the message factory and Envelope must match.

The Envelope creator is useful for Header ordering, malformed Envelopes, SOAP version mismatches, `mustUnderstand`, `role`/`actor`, WS-Addressing, and SOAP security fixtures. A parser may reject the request before endpoint mapping; tests should verify no business side effects occurred.

## 7. Custom RequestCreator

When factory methods are not enough, implement `RequestCreator` to prepare the `WebServiceMessage`. Check method signatures and packages against your Spring-WS test version; skeleton example:

~~~java
import java.io.IOException;
import javax.xml.transform.Source;
import javax.xml.transform.TransformerFactory;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.WebServiceMessageFactory;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.test.server.RequestCreator;
import org.springframework.xml.transform.StringSource;

public final class PartnerRequestCreator implements RequestCreator {
    private final Source payload;

    private final String action;

    public PartnerRequestCreator(String action, Source payload) {
        this.action = action;
        this.payload = payload;
    }

    @Override
    public WebServiceMessage createRequest(
            WebServiceMessageFactory messageFactory)
            throws IOException {
        WebServiceMessage message =
            messageFactory.createWebServiceMessage();
        if (!(message instanceof SoapMessage soapMessage)) {
            throw new IOException("SOAP message implementation required");
        }
        try {
            var transformer =
                TransformerFactory.newInstance().newTransformer();
            var header = new StringSource(
                "<wsa:Action xmlns:wsa=\"http://www.w3.org/2005/08/addressing\">"
                + action + "</wsa:Action>");
            transformer.transform(header, soapMessage.getSoapHeader().getResult());
            transformer.transform(payload, soapMessage.getPayloadResult());
            return message;
        } catch (javax.xml.transform.TransformerException ex) {
            throw new IOException("Could not create SOAP request", ex);
        }
    }
}
~~~

This example illustrates the Spring-WS 4.x `RequestCreator` API: it receives a `WebServiceMessageFactory` and **returns a `WebServiceMessage`**. It requires a SOAP message implementation. Here, `action` is a static test value; if accepting arbitrary values, write the Header with an XML writer to escape properly rather than raw string concatenation. Check the `SoapMessage`/`Result` APIs for your actual implementation.

A custom creator should:

1. Mutate only the message created during the invocation.
2. Check the implementation type and fail clearly if unsupported.
3. Write Headers with the exact QName and role.
4. Write the Body from a fresh or re-readable `Source`.
5. Never store `WebServiceMessage`, `Transformer`, or `Result` in shared fields.
6. Never swallow errors while writing the Header or Body.

If you only need a fixed full envelope, `withSoapEnvelope` is usually easier to read and requires less code.

## 8. Source and stream lifecycle

Spring-WS uses JDK XML transformation abstractions such as `javax.xml.transform.Source`/`Result`. Common `Source` implementations:

| Source | When to use | Notes |
|---|---|---|
| `StringSource` | Short XML fixtures | Readable, explicit namespaces |
| `StreamSource` | `InputStream`/`Reader`/files | Manage stream closing |
| `DOMSource` | Existing DOM `Document` | Higher memory, DOM is mutable |
| `SAXSource` | Existing SAX pipeline | Parser must be hardened |
| `StAXSource` | XML streaming | Support depends on stack |

A `StreamSource` can be one-shot. Never reuse the same `InputStream` across requests once consumed or closed. Create a fresh `Source` per invocation, or keep an immutable XML string and wrap it in a new `Source`. For untrusted XML, harden the parser against DTDs/external entities; test fixtures should likewise avoid external schema references.

## 9. Contract-first payload tests

For XSD/WSDL contracts, verify payload root QName, element ordering, required/optional elements, types, and versions.

~~~xml
<pay:SubmitPaymentRequest xmlns:pay="urn:example:payments:v1">
    <pay:requestId>REQ-100</pay:requestId>
    <pay:tenantId>TENANT-A</pay:tenantId>
    <pay:accountId>ACC-100</pay:accountId>
    <pay:amount>250.00</pay:amount>
    <pay:currency>VND</pay:currency>
</pay:SubmitPaymentRequest>
~~~

Split tests into valid payload, missing required element, invalid decimal type, wrong namespace/local name, wrong element order, and old/new version QNames. You do not need to embed the entire WSDL in every payload test, but you do need contract tests for generated JAXB types, QNames, and schema validation configuration.

## 10. SOAP 1.1 and SOAP 1.2

| Version | Envelope namespace | Common HTTP media type |
|---|---|---|
| SOAP 1.1 | `http://schemas.xmlsoap.org/soap/envelope/` | `text/xml` |
| SOAP 1.2 | `http://www.w3.org/2003/05/soap-envelope` | `application/soap+xml` |

With `withSoapEnvelope`, the fixture must use the right namespace. Test SOAP 1.1 and SOAP 1.2 separately when a service publishes both bindings. Verify Fault serialization, Action handling, and `mustUnderstand` semantics. A SOAP 1.1 Envelope does not become SOAP 1.2 merely by changing an HTTP header.

## 11. WS-Addressing and custom context headers

Example Header fragment:

~~~xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ctx="urn:example:context:v1">
    <wsa:Action>urn:example:payments:GetBalance</wsa:Action>
    <ctx:CorrelationId>corr-test-001</ctx:CorrelationId>
    <ctx:ClientApplication>partner-billing</ctx:ClientApplication>
</soap:Header>
~~~

This is a fragment, not a complete Envelope. In a test, place this fragment inside a full Envelope via `withSoapEnvelope` or write it into the SOAP Header in a custom `RequestCreator`. Tenant and correlation headers must be checked for provenance, namespace, duplicate values, and signature coverage if they influence security decisions. A caller-declared tenant ID never proves tenant authorization.

## 12. UsernameToken and XML Signature test fixtures

When the server requires WS-Security, payload-only requests may be rejected for missing `wsse:Security`. Positive tests should use a WSS4J test client/configuration to generate valid tokens. Negative tests should cover:

- Missing Security Header.
- `UsernameToken` missing `Username` or `Password`.
- Wrong `PasswordText` or disallowed token profile.
- Nonce replay or expired `Created` timestamp.
- Valid token but missing XML Signature when policy requires signing.
- Mathematically valid signature that does not sign the required Body/Header.
- Untrusted certificate.
- Duplicate IDs / signature wrapping.

Never craft a fake `ds:Signature` with placeholder `SignatureValue` for positive tests. Use WSS4J or an XML security library to create real signatures with test keys, and have the receiver verify trust and signed parts. Never use test keys in production.

## 13. Combining creators and dynamic headers

A test needing a correlation ID, WS-Addressing, and partner metadata can use a full envelope fixture, a composition API if supported by your version, or a custom creator. Create a new `Source` per invocation and avoid mutating shared XML fixtures via string replacement. Use an XML writer or Marshaller for dynamic values to escape XML safely and prevent malformed input.

Separate tests for Action, correlation, tenant, and Security Headers. When everything is packed into one giant happy-path test, failures obscure which part broke.

## 14. ResponseActions and assertions

After `sendRequest`, `MockWebServiceClient` returns `ResponseActions` to assert on the response. Common matchers verify `noFault`, payload, XPath, SOAP Headers, or Faults; exact APIs depend on your Spring-WS test release.

~~~java
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

client.sendRequest(
    withPayload(new StringSource("""
        <pay:GetPaymentRequest
            xmlns:pay="urn:example:payments:v1">
            <pay:paymentId>PAY-100</pay:paymentId>
        </pay:GetPaymentRequest>
        """))
)
.andExpect(noFault())
.andExpect(payload(new StringSource("""
    <pay:GetPaymentResponse
        xmlns:pay="urn:example:payments:v1">
        <pay:paymentId>PAY-100</pay:paymentId>
        <pay:status>APPROVED</pay:status>
    </pay:GetPaymentResponse>
    """)));
~~~

Verify responses by payload semantics and avoid depending on indentation or prefixes unless required by serialization rules. `noFault` is not enough when you need to confirm response fields, Headers, SOAP version, or Fault codes.

## 15. Testing Faults with invalid requests

A request whose Body is missing fields can serve as a validation test:

~~~java
client.sendRequest(
    withPayload(new StringSource("""
        <pay:SubmitPaymentRequest
            xmlns:pay="urn:example:payments:v1"/>
        """))
).andExpect(hasFault());
~~~

This is a fragment requiring the static imports/matchers for your dependency version. For important contracts, assert sanitized Fault code/reason/detail rather than just asserting that any Fault occurred. A parser exception, missing endpoint mapping, or HTTP gateway rejection does not necessarily produce a SOAP Fault and cannot be fully simulated by `MockWebServiceClient` alone.

## 16. Interceptor chain and request creators

`RequestCreator` only builds the input; it does not guarantee that security or validation interceptors are enabled. The test `ApplicationContext` must contain the real endpoint mappings, adapters, interceptors, and registration order you want to test.

Verify that interceptors:

- Are registered in the server configuration.
- Run in the intended lifecycle phase.
- Reject malformed or unauthorized requests before business side effects occur.
- Do not log raw credentials or raw XML.
- Behave appropriately on success, response, and Fault paths.
- Are not accidentally excluded by an overly narrow test slice.

A mock test that skips security configuration can pass even when the production interceptor is not wired. For critical policies, run a full application context integration test.

## 17. MTOM and attachments

`withPayload` does not verify multipart/related MTOM wire formatting. Attachment tests require a message factory and test fixtures capable of representing MIME parts. Verify:

- The SOAP Body contains `xop:Include` with the right `cid` reference.
- The MIME part `Content-ID` matches the reference.
- `Content-Type` and boundary are valid.
- Size/stream lifecycles and missing/duplicate `Content-ID` cases.
- Attachment bytes are signed/verified per profile if policy requires it.

`MockWebServiceClient` can verify endpoint logic when the message implementation supports attachments, but it does not replace HTTP/MIME integration tests across servers/proxies for streaming, chunked transfer, and size limits.

## 18. MockWebServiceClient does not replace HTTP integration tests

`MockWebServiceClient` is fast and deterministic, but it opens no sockets. It does not prove:

- Embedded Tomcat/Jetty connectors, port binding, and thread pools.
- HTTP 401/403/413, proxy 502/504, or forwarded headers.
- TLS handshakes, hostname verification, and mTLS.
- `Content-Length`, chunked transfer, or keep-alive.
- MIME multipart streaming through a proxy.
- HTTP connection pools.
- Public WSDL addresses behind an ingress.
- Graceful shutdown with in-flight requests.

Use Spring Boot random-port tests or HTTP/TLS/proxy tests as needed. Keep mock tests focused on endpoint mapping, payload semantics, and interceptor logic.

## 19. Statelessness and concurrency

`RequestCreator` test fixtures should not store per-request state in singletons. Common pitfalls:

| Bug | Symptom | Fix |
|---|---|---|
| Reusing a consumed `StreamSource` | Empty Body on second request | Create a fresh `Source` |
| Reusing mutable DOM across tests | Flaky / cross-test mutation | Create a fresh `Document` |
| Creator retains `SoapMessage` | Headers leak between tests | Populate only the message passed in |
| Static nonce/timestamp | Replay tests fail or expire | Generate tokens per scenario |
| Shared `Transformer` | Thread-safety not guaranteed | Create per invocation |
| Test order dependency | Passes individually, fails in suite | Isolate fixtures |

Creators should be stateless or hold only immutable values. Never store `WebServiceMessage`, `SecurityContext`, credentials, or mutable request DTOs in shared fields.

## 20. Test suite by failure boundary

| Group | Creator | Assertion |
|---|---|---|
| Payload routing | `withPayload` | Endpoint QName/mapping |
| JAXB contract | `withPayload` | Required fields/types/namespace |
| WS-Addressing | Header/Envelope | `Action`/`To`/`MessageID` |
| SOAP version | Envelope | Namespace/version |
| WS-Security | Envelope/custom/WSS4J fixture | Token/signature verification |
| SOAP Fault | Malformed Payload/Envelope | Fault code/detail |
| MTOM | MIME-capable fixture | Attachment/`Content-ID` |
| Interceptors | Scenario-specific creator | Validation/security before business logic |
| Transport | HTTP client against real server | TLS/status/headers/limits |

Test names should clearly describe the failure boundary, e.g., `rejectsMissingUsernameTokenBeforeInvokingEndpoint`. Do not lump every behavior into a single test that hides the root cause on failure.

## 21. Troubleshooting

| Symptom | Cause | Where to check |
|---|---|---|
| Endpoint not found | Wrong payload QName/namespace | `@PayloadRoot`/XSD |
| Interceptor requires Header | Used `withPayload` | Header/Envelope creator |
| Action not recognized | Placed in Body or wrong namespace | SOAP Header + WSA namespace |
| SOAP 1.2 rejected | SOAP 1.1 Envelope namespace | Version/message factory |
| XML fails to parse | Malformed `StringSource` | Validate fixture |
| Unexpected Fault | Overly broad assertion | Check Fault code/reason |
| Duplicate Headers | Multiple creators wrote same QName | Full Envelope/creator composition |
| Positive WS-Security test fails | Placeholder token/signature | Generate via WSS4J test keys |
| Mock passes, HTTP fails | Missing connector/proxy/TLS checks | HTTP integration test |
| Empty Body on second call | Reused one-shot `Source` | Factory creating new `Source` |
| Flaky test suite | Shared mutable state | Per-test fixtures |
| MTOM mock passes, partner fails | MIME wire format untested | Raw HTTP multipart test |

## 22. Hands-on lab: building requests at three levels

**Scenario:** A SOAP server exposes `GetPayment` and `SubmitPayment`, with JAXB types generated from XSD. `SubmitPayment` requires `wsa:Action`, a `UsernameToken`, and an XML Signature over the SOAP Body.

### Tasks

1. Set up a test context with `MessageDispatcherServlet`, endpoint mappings, and interceptors.
2. Create `MockWebServiceClient` from the proper context.
3. Test payload-only `GetPayment` using `withPayload`.
4. Test the SOAP Header `Action` using a custom creator; `RequestCreators` 4.1.x has no `withSoapHeader`.
5. Create a SOAP 1.1 full Envelope fixture.
6. Create a SOAP 1.2 fixture if the contract includes that binding.
7. Use a WSS4J test configuration to generate a valid `UsernameToken`.
8. Generate a real XML Signature with a test certificate and sign the required parts.
9. Write negative tests for missing token, wrong password, expired timestamp, and unsigned Body.
10. Assert that the business service is not invoked when security or validation fails.
11. Assert response payloads and SOAP Fault codes/reasons.
12. Write a custom creator that injects a dynamic correlation ID.
13. Test that `Source`/streams are not reused after consumption.
14. Test MTOM over real HTTP if the operation uses attachments.
15. Test TLS, proxies, HTTP status, and headers outside `MockWebServiceClient`.
16. Run the suite repeatedly or in parallel to detect shared mutable fixtures.

### Self-check questions

1. What is `RequestCreator` responsible for?
2. How does `withPayload` differ from `withSoapEnvelope`?
3. Why is `withPayload` sufficient for endpoint mapping tests?
4. When must you create SOAP Headers?
5. Where does `wsa:Action` live?
6. What determines the SOAP version?
7. Do different prefixes always break endpoint mapping?
8. Why is the namespace URI more important than the prefix?
9. Does `MockWebServiceClient` open an HTTP socket?
10. What must be tested against a real embedded server?
11. When is a custom creator necessary?
12. Why might a `StreamSource` not be reusable?
13. How should positive WS-Security tests avoid placeholders?
14. Does `UsernameToken` automatically sign the Body?
15. If policy requires a signed Body, is a test with only `UsernameToken` enough?
16. Does `MockWebServiceClient` replace MTOM wire tests?
17. Why is `noFault` not enough for every case?
18. How do you prove a business method did not run when security fails?

### Reference answers

| Question | Answer |
|---|---|
| 1 | Preparing the incoming `WebServiceMessage` for the server-side mock client. |
| 2 | One places the payload in the Body; the other provides the full Envelope/Header/Body. |
| 3 | Endpoint mapping typically matches on payload root QName. |
| 4 | When testing WS-Addressing, security, custom metadata, or role/`mustUnderstand`. |
| 5 | Inside the SOAP Header using the WS-Addressing namespace. |
| 6 | The Envelope namespace/message factory and HTTP binding. |
| 7 | No, as long as QName namespace URI and local name match. |
| 8 | Prefixes are only aliases; namespace URIs identify the vocabulary. |
| 9 | No, it dispatches in-process inside the Spring-WS context. |
| 10 | Connectors, HTTP status/headers, TLS, proxies, limits, and socket behavior. |
| 11 | When dynamic Headers or composite setup lack a built-in factory method. |
| 12 | The `InputStream` may be one-shot and already consumed/closed. |
| 13 | Use WSS4J to create tokens/signatures with test keys and a real verifier. |
| 14 | No, XML Signature is a separate action/policy. |
| 15 | No, signed-parts validation is required. |
| 16 | No, HTTP/MIME integration is needed when checking wire behavior. |
| 17 | It does not verify exact Fault codes/details or security policies. |
| 18 | Verify the service mock/spy/repository was not invoked or did not commit. |

## 23. Quality checklist for RequestCreator tests

- [ ] Spring-WS test dependency matches the runtime version.
- [ ] `ApplicationContext` includes the endpoints, mappings, adapters, and interceptors under test.
- [ ] `MockWebServiceClient` is created from the right context.
- [ ] Payload fixtures conform to XSD/QNames.
- [ ] `withPayload` is used for body-focused tests.
- [ ] Headers are placed in the SOAP Header, not mixed into the Body.
- [ ] `withSoapEnvelope` is used for SOAP version and full-message tests.
- [ ] Custom creators compile against the API version and fail clearly on unsupported message implementations.
- [ ] `Source`/streams/DOM are never mutably reused across tests.
- [ ] SOAP 1.1/1.2 fixtures use the matching Envelope namespace.
- [ ] WS-Addressing `Action`/`To` use the right namespace and Header placement.
- [ ] Positive WS-Security tests use real WSS4J test keys.
- [ ] Negative tests cover missing tokens, bad signatures, unsigned required Body, and replays.
- [ ] No business side effects occur when request security or contract validation fails.
- [ ] Response assertions verify payload or Fault code/detail per test objective.
- [ ] MTOM/attachment wire behavior is covered by HTTP tests when applicable.
- [ ] HTTP/TLS/proxy/status/headers are tested outside `MockWebServiceClient`.
- [ ] Raw SOAP Headers, credentials, and PII are never logged.
- [ ] Creators hold no shared mutable request or security state.
- [ ] Test names clearly describe the failure boundary.

## 24. Summary

**RequestCreator** describes how to build a request message for the server-side Spring-WS test client; **RequestCreators** 4.1.x provides factory methods to build requests from payloads or full SOAP Envelopes. Choose `withPayload` when testing payload QNames, JAXB mapping, endpoints, and validation. Choose `withSoapEnvelope` when testing WS-Addressing, SOAP versions, `role`/`mustUnderstand`, WS-Security, or overall message structure. When you only need to add Headers, implement a custom `RequestCreator` that creates a `WebServiceMessage` via `WebServiceMessageFactory` and writes both Header and Body. Do not assume `withSoapHeader` or creator-combining overloads exist.

**MockWebServiceClient** verifies Spring-WS dispatching inside an application context without opening an HTTP socket. It does not replace integration tests for embedded connectors, TLS/mTLS, reverse proxies, HTTP framing, MIME/MTOM wire behavior, or public WSDL URLs. A strong suite combines payload tests, full-envelope/security tests, Fault/negative tests, and HTTP integration tests while ensuring rejected requests produce no business side effects.
