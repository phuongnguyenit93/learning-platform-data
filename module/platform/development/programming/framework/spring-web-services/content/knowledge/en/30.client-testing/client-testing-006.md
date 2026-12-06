# Testing Marshalling, Unmarshalling, and Business Error Mapping

A SOAP client must convert Java data into XML per the XSD/WSDL, read XML responses into accurate Java types, and then classify Faults or transport errors into business outcomes the application understands. A request can marshal successfully yet carry the wrong QName; a response can be well-formed yet fail JAXB mapping; a partner can return a SOAP Fault; or the connection can time out after a transaction has committed.

This lesson belongs to the **Client Testing** chapter of the **SPRING_WEB_SERVICES** module, focusing on testing marshalling, unmarshalling, and contract-first error mapping. Examples use XSD-generated JAXB types and Spring-WS 4.x / Spring Framework 6 / Java 17+ as a baseline. Types such as `SubmitPaymentRequest` and `SubmitPaymentResponse` represent project-generated classes.

## 1. Learning Objectives

1. Distinguish marshalling and unmarshalling.
2. Configure `Jaxb2Marshaller` as both `Marshaller` and `Unmarshaller`.
3. Verify request XML has the right QName, namespace, element sequence, and datatypes.
4. Verify responses map into the right JAXB objects and domain results.
5. Use `MockWebServiceServer` to test `WebServiceTemplate` without real HTTP calls.
6. Use `RequestMatchers` and `ResponseCreators` appropriately.
7. Test XSD validation, schema-invalid responses, and malformed XML.
8. Distinguish SOAP Faults, HTTP/transport errors, and binding errors.
9. Map Fault codes/details to typed business exceptions.
10. Test retries, idempotency, and sensitive data protection.

## 2. Data Flow

~~~mermaid
flowchart TD
    A["Domain command"] --> B["Request mapper"]
    B --> C["JAXB request"]
    C --> D["Marshaller"]
    D --> E["SOAP Body XML"]
    E --> F["WebServiceTemplate"]
    F --> G["Remote SOAP endpoint"]
    G --> H["Response or Fault"]
    H --> I["Unmarshaller / Fault resolver"]
    I --> J{"Result"}
    J -->|Response| K["JAXB response"]
    K --> L["Domain mapper"]
    L --> M["Business result"]
    J -->|Fault| N["SoapFaultClientException"]
    J -->|Transport| O["WebServiceException"]
    J -->|Invalid XML| P["Binding error"]
~~~

| Boundary | Test Question |
|---|---|
| Domain → JAXB | Are amounts/dates/enums/optional fields mapped correctly? |
| JAXB → XML | Do QName/namespace/elements/types match the contract? |
| XML → JAXB | Does the response deserialize completely? |
| SOAP/HTTP → domain error | Are Faults/transport/malformed responses classified properly? |

Mocking `WebServiceTemplate` entirely only proves the client calls a method with some object; it does not verify XML. `MockWebServiceServer` tests the message sent by the template, whereas HTTP integration tests verify real transport.

## 3. Marshalling and Unmarshalling

**Marshalling** converts objects to XML:

~~~text
SubmitPaymentRequest
  -> JAXB Marshaller
  -> <pay:SubmitPaymentRequest>...</pay:SubmitPaymentRequest>
  -> SOAP Body
~~~

**Unmarshalling** converts XML responses into objects:

~~~text
SOAP Body
  -> JAXB Unmarshaller
  -> SubmitPaymentResponse
  -> Domain mapper
  -> PaymentReceipt
~~~

Both directions can fail independently. JAXB round-tripping in the same JVM does not prove that two independent SOAP stacks agree on the contract.

## 4. Configuring Jaxb2Marshaller

One `Jaxb2Marshaller` can perform both marshalling and unmarshalling:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class SoapClientConfiguration {
    @Bean
    public Jaxb2Marshaller paymentMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.payments.ws");
        return marshaller;
    }
}
~~~

`contextPath` points to the JAXB-generated package containing `ObjectFactory` and XSD classes. Another option is `setClassesToBeBound(...)` with a list of types. Pick one approach consistently and ensure all required root elements and types are in the context.

### 4.1. Schema Validation and XML Hardening

~~~java
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setContextPath("com.example.payments.ws");
marshaller.setSchemas(
    new ClassPathResource("contracts/payments.xsd")
);
marshaller.setSupportDtd(false);
marshaller.setProcessExternalEntities(false);
~~~

If schemas use `include`/`import`, verify resources resolve from the classpath. Do not allow external schema/DTD access outside policy. Schema validation checks XML structure/types; it does not replace business validation or authorization.

## 5. WebServiceTemplate and Client Façade

`WebServiceTemplate` is the entry point for SOAP request/response calls:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class PaymentTemplateConfiguration {
    @Bean
    public WebServiceTemplate paymentTemplate(
            Jaxb2Marshaller paymentMarshaller) {
        WebServiceTemplate template =
            new WebServiceTemplate(paymentMarshaller);
        template.setDefaultUri(
            "https://partner.example.test/soap/payments"
        );
        return template;
    }
}
~~~

The constructor taking a marshaller requires an object implementing both `Marshaller` and `Unmarshaller`; `Jaxb2Marshaller` satisfies this. Production endpoint URIs come from externalized configuration.

Place a domain-oriented façade on top of the template:

~~~java
public interface PaymentPartnerClient {
    PaymentReceipt submit(PaymentCommand command);
    PaymentStatus findStatus(String paymentId);
}
~~~

The façade maps commands to JAXB requests, invokes the template, maps responses, and translates Fault/transport/binding errors into integration/business errors with clear semantics.

## 6. MockWebServiceServer

`MockWebServiceServer` belongs to `org.springframework.ws.test.client`. It binds to `WebServiceTemplate`, verifies request messages against expectations, and builds response messages returned to the template.

~~~java
import org.springframework.ws.test.client.MockWebServiceServer;

MockWebServiceServer mockServer =
    MockWebServiceServer.createServer(webServiceTemplate);
~~~

You can create a mock server from `WebServiceTemplate`, `WebServiceGatewaySupport`, or `ApplicationContext`. After calling the client, always call `mockServer.verify()` to confirm expectations were met. This tests message exchange in-process without opening real HTTP sockets.

### 6.1. Test Lifecycle

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant C as Client
    participant W as WebServiceTemplate
    participant M as MockWebServiceServer
    T->>M: createServer(template)
    T->>M: expect + andRespond
    T->>C: submit(command)
    C->>W: marshalSendAndReceive
    W->>M: SOAP request
    M->>M: Match request
    M-->>W: Synthetic response/Fault
    W-->>C: JAXB object/exception
    C-->>T: Domain result/error
    T->>M: verify()
~~~

Each test should have its own mock server/expectations; do not share mutable state across test methods running in parallel.

## 7. Testing Marshalling with the Payload Matcher

`RequestMatchers.payload(Source)` compares the SOAP Body against expected XML:

~~~java
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;
import org.springframework.xml.transform.StringSource;

mockServer.expect(payload(new StringSource("""
    <pay:SubmitPaymentRequest
        xmlns:pay="urn:example:payments:v1">
        <pay:requestId>REQ-100</pay:requestId>
        <pay:tenantId>TENANT-A</pay:tenantId>
        <pay:accountId>ACC-100</pay:accountId>
        <pay:amount>250.00</pay:amount>
        <pay:currency>VND</pay:currency>
    </pay:SubmitPaymentRequest>
    """)))
    .andRespond(withPayload(new StringSource("""
        <pay:SubmitPaymentResponse
            xmlns:pay="urn:example:payments:v1">
            <pay:paymentId>PAY-900</pay:paymentId>
            <pay:status>ACCEPTED</pay:status>
        </pay:SubmitPaymentResponse>
        """)));
~~~

This matcher verifies the Body, not SOAP Headers, `SOAPAction`, WS-Security, or TLS. Add appropriate matchers when those are part of the contract.

A QName consists of a namespace URI and local name. A prefix is only an alias; different prefixes are not necessarily an error if the QName stays the same. Tests should check values, decimal precision, dates/times, enum lexical values, optional elements, `xsi:nil`, and collection ordering/cardinality.

## 8. validPayload and RequestMatchers

`RequestMatchers.validPayload(Resource...)` validates the request payload against XSD:

~~~java
import static org.springframework.ws.test.client.RequestMatchers.validPayload;
import org.springframework.core.io.ClassPathResource;

mockServer.expect(validPayload(
    new ClassPathResource("contracts/payments.xsd")
));
~~~

Exact schema/resource overloads depend on your test artifact version; check Javadoc when passing multiple schemas/imports.

Key matchers:

| Matcher | Purpose |
|---|---|
| `anything()` | Imposes no request constraints |
| `payload(Source)` | Compares Body |
| `validPayload(Resource...)` | Validates Body against XSD |
| `xpath(...)` | Evaluates XPath |
| `soapHeader(QName)` | Checks Header presence |
| `soapEnvelope(Source)` | Compares full Envelope |
| `connectionTo(URI/String)` | Verifies endpoint URI |

`soapHeader(QName)` checks Header presence by QName; to check values or attributes, use XPath or a custom matcher. Matchers can be chained with `andExpect(...)`. Avoid `anything()` on happy paths when the goal is verifying XML.

## 9. Testing Unmarshalling with Response Payloads

`ResponseCreators.withPayload(Source)` builds a response payload for the real unmarshaller to process:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;
import org.springframework.xml.transform.StringSource;

@Test
void unmarshalsPartnerResponse() {
    mockServer.expect(payload(expectedRequest))
        .andRespond(withPayload(new StringSource("""
            <pay:SubmitPaymentResponse
                xmlns:pay="urn:example:payments:v1">
                <pay:paymentId>PAY-900</pay:paymentId>
                <pay:status>ACCEPTED</pay:status>
            </pay:SubmitPaymentResponse>
            """)));

    PaymentReceipt receipt = client.submit(command);

    assertEquals("PAY-900", receipt.paymentId());
    assertEquals(PaymentStatus.ACCEPTED, receipt.status());
    mockServer.verify();
}
~~~

Domain types, mappers, and fixtures are test dependencies. This test is valuable because the response passes through the real `WebServiceTemplate` and `Jaxb2Marshaller`, followed by assertions on domain fields.

### 9.1. Response Edge Cases

| Response XML | What to Check |
|---|---|
| Decimal `250.00` | Precision/scale |
| Optional element absent | Null/default semantics |
| Empty element | Distinct from absent |
| `xsi:nil=true` | Nullable per schema |
| Date `2026-11-27` | No timezone shift |
| Timestamp with offset | Parsed per policy |
| Unknown enum | Clear rejection/fallback |
| Different root QName | Never mapped to wrong response |

Do not let Java default values turn missing required fields into `0`/`false`. Use schema validation when constraints live in the XSD.

## 10. Schema-Invalid Responses or Malformed XML

Example of well-formed XML with an invalid decimal:

~~~xml
<pay:SubmitPaymentResponse xmlns:pay="urn:example:payments:v1">
    <pay:paymentId>PAY-900</pay:paymentId>
    <pay:amount>not-a-decimal</pay:amount>
</pay:SubmitPaymentResponse>
~~~

If schema validation is configured, unmarshalling must fail. If validation is disabled, JAXB only enforces binding constraints; do not assume all XSD semantic rules are checked. Malformed XML, unknown root QNames, unsupported `xsi:type`, or missing schema imports can trigger binding/transform exceptions. The client must never return a default domain success.

## 11. SOAP Faults and ResponseCreators

A SOAP Fault is a structured response message, not a business payload. `ResponseCreators` provides creators for MustUnderstand, Client/Sender, Server/Receiver, and VersionMismatch; there are also `withError()` and `withException()` to simulate response connection failures.

~~~java
import static org.springframework.ws.test.client.ResponseCreators.withClientOrSenderFault;

mockServer.expect(payload(expectedRequest))
    .andRespond(withClientOrSenderFault(
        "Invalid account state",
        Locale.ENGLISH
    ));
~~~

Receiver Fault:

~~~java
import static org.springframework.ws.test.client.ResponseCreators.withServerOrReceiverFault;

mockServer.expect(payload(expectedRequest))
    .andRespond(withServerOrReceiverFault(
        "Partner service unavailable",
        Locale.ENGLISH
    ));
~~~

Specific overloads depend on your Spring-WS test release. Use the Fault version matching the client's SOAP binding.

## 12. FaultMessageResolver and SoapFaultClientException

`WebServiceTemplate` handles SOAP Faults via `FaultMessageResolver`. The default `SoapFaultMessageResolver` throws `SoapFaultClientException`. A client façade can map this exception:

~~~java
import org.springframework.ws.soap.client.SoapFaultClientException;

public PaymentReceipt submit(PaymentCommand command) {
    SubmitPaymentRequest request = requestMapper.toSoap(command);
    try {
        SubmitPaymentResponse response =
            (SubmitPaymentResponse) webServiceTemplate
                .marshalSendAndReceive(endpointUri, request);
        return responseMapper.toDomain(response);
    } catch (SoapFaultClientException ex) {
        throw faultMapper.toDomainException(ex);
    }
}
~~~

Generated types, mappers, and the template are injected. Never catch every `RuntimeException` and classify it as a business rejection; configuration/programming bugs must be surfaced separately.

### Mapping by Code/Detail

| Remote Fault | Domain Outcome |
|---|---|
| Sender + `INVALID_ACCOUNT` | `InvalidPaymentAccountException` |
| Sender + `LIMIT_EXCEEDED` | `PaymentLimitExceededException` |
| Sender + `DUPLICATE_REQUEST` | `DuplicatePaymentRequestException` |
| Receiver | `PartnerProcessing`/`UnavailableException` |
| MustUnderstand | `PartnerProtocolException` |
| VersionMismatch | `PartnerProtocolException` |
| Unknown detail | `UnknownPartnerFaultException` |

Prefer Fault codes/subcodes and structured Detail QNames/schemas. Fault reasons can vary by language or release; never parse arbitrary reason text as a stable protocol. SOAP 1.1 has `faultcode`/`faultstring`/`detail`; SOAP 1.2 has `Code`/`Reason`/`Detail` and subcodes.

## 13. Transport Errors That Are Not SOAP Faults

The server may be unreachable, TLS handshakes may fail, proxies may return 502/503/504, or timeouts and connection resets may occur. These errors can happen before any SOAP Envelope exists.

~~~java
import static org.springframework.ws.test.client.ResponseCreators.withError;
import static org.springframework.ws.test.client.ResponseCreators.withException;

mockServer.expect(payload(expectedRequest))
    .andRespond(withError(new IOException("connection reset")));

mockServer.expect(payload(expectedRequest))
    .andRespond(withException(new IOException("read failed")));
~~~

Check overloads and exception types for your Spring-WS test release. Transport failures must map to communication/integration errors, not `InvalidPaymentAccountException`.

## 14. Error Classification Matrix

| Category | Example | Mapping |
|---|---|---|
| SOAP business Fault | Invalid account/limit exceeded | Typed business exception |
| SOAP protocol Fault | VersionMismatch/MustUnderstand | `PartnerProtocolException` |
| SOAP Receiver Fault | Remote processing failed | `PartnerProcessingException` |
| HTTP/transport | Timeout/503/TLS error | `PartnerCommunicationException` |
| XML binding | Wrong QName/type/schema | `PartnerContractException` |
| Local marshalling | JAXB cannot serialize | `LocalClientSerializationException` |
| Local validation | Negative amount | Domain validation before network |

Sender Faults usually indicate an invalid request; retrying the same request does not help. Receiver Faults need policies based on code and partner. Transport timeouts can leave outcomes uncertain.

## 15. Idempotency and Retries

A timeout after `SubmitPayment` does not prove the partner never received or committed it. Blind retries can produce duplicate payments.

Use a stable business `requestId` for the same business intent. Transport retries may open new connections, but must not generate a new `requestId`. The partner contract must define whether duplicate requests return the previous response, a Fault, or require a status query.

Test connect timeouts, timeouts after sending the request, partner commit followed by lost response, retries with the same `requestId`, `DuplicateRequest` Faults, and status reconciliation. Never retry all SOAP Faults or non-idempotent operations by default.

## 16. Marshalling Failures Occur Before Sending the Request

Marshalling can fail because a JAXB type is missing from the context, a root element wrapper is missing, invalid XML characters are present, an unsupported object type is passed, or an adapter throws an exception. If it fails before transport, mock expectations are not consumed.

Assert that local serialization/contract errors are classified properly, no request goes to the partner, no fake business result is returned, and local errors are not mis-mapped as remote rejections. Log operation/correlation IDs without dumping sensitive payloads.

## 17. Unmarshalling/Schema Errors Must Never Become Success

A response may parse as well-formed XML yet fail mapping because of an unknown root QName, wrong datatype, new enum value, violated sequence, or missing schema import. Test using production's actual validator and binding.

Assert a clear error category, never retry contract-invalid responses indefinitely, and never log full sensitive XML. If the partner introduces a new enum value, policy must deliberately reject or handle unknown values.

## 18. Custom RequestMatcher and ResponseCreator

When standard matchers are insufficient, implement `RequestMatcher` to inspect the URI and `WebServiceMessage`:

~~~java
import java.io.IOException;
import java.net.URI;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.test.client.RequestMatcher;

public final class HttpsEndpointMatcher implements RequestMatcher {
    @Override
    public void match(URI uri, WebServiceMessage request)
            throws IOException {
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new AssertionError("Expected HTTPS endpoint");
        }
    }
}
~~~

Custom matchers should verify specific requirements. Checking the URI scheme in a mock test does not prove a real TLS handshake. Custom `ResponseCreator`s build messages via `WebServiceMessageFactory`; use them when specialized Fault details, Headers, or attachments exceed built-in factories.

## 19. Unit, Mock, and HTTP Integration Tests

| Layer | Tool | Purpose |
|---|---|---|
| Mapper unit | JUnit | Domain ↔ JAXB |
| Marshalling unit | JAXB/`Jaxb2Marshaller` | Local binding/schema |
| Client integration | `MockWebServiceServer` | XML request/response/Fault |
| HTTP integration | Embedded server/HTTP stub | Status, headers, framing |
| TLS integration | HTTPS fixture | Truststore, hostname, mTLS |
| Contract interop | Partner sandbox | WSDL/XSD/SOAP compatibility |
| Resilience | Fault/timeout injection | Retry/idempotency/unknown outcome |

`MockWebServiceServer` tests message exchange without opening sockets; it does not prove TLS, proxies, DNS, HTTP pooling, or partner interoperability. Use HTTP tests for those criteria.

## 20. Client Integration Test Example

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

class PaymentPartnerClientTest {
    private MockWebServiceServer mockServer;
    private PaymentPartnerClient client;

    @BeforeEach
    void setUp() {
        // Inject real WebServiceTemplate configured with Jaxb2Marshaller.
        mockServer = MockWebServiceServer.createServer(webServiceTemplate);
        client = new DefaultPaymentPartnerClient(
            webServiceTemplate, endpointUri, requestMapper,
            responseMapper, faultMapper
        );
    }

    @Test
    void marshalsAndUnmarshalsPayment() {
        mockServer.expect(payload(new StringSource("""
            <pay:SubmitPaymentRequest
                xmlns:pay="urn:example:payments:v1">
                <pay:requestId>REQ-100</pay:requestId>
                <pay:amount>250.00</pay:amount>
                <pay:currency>VND</pay:currency>
            </pay:SubmitPaymentRequest>
            """)))
            .andRespond(withPayload(new StringSource("""
                <pay:SubmitPaymentResponse
                    xmlns:pay="urn:example:payments:v1">
                    <pay:paymentId>PAY-900</pay:paymentId>
                    <pay:status>ACCEPTED</pay:status>
                </pay:SubmitPaymentResponse>
                """)));

        PaymentReceipt receipt = client.submit(command);

        assertEquals("PAY-900", receipt.paymentId());
        assertEquals(PaymentStatus.ACCEPTED, receipt.status());
        mockServer.verify();
    }
}
~~~

This is a skeleton: dependencies, generated types, and domain fixtures must be injected/initialized in the test context. Use the real template and marshaller, replacing only the transport with `MockWebServiceServer`.

## 21. Test Case Matrix

| ID | Scenario | Expected |
|---|---|---|
| M01 | Valid JAXB request | Accurate QName/values |
| M02 | Decimal/date/enum | Accurate lexical/semantic values |
| M03 | Optional element absent | Contract-compliant XML |
| M04 | SOAP Header/Action | Accurate headers |
| M05 | XSD request validation | `validPayload` passes |
| U01 | Valid response | Accurate unmarshalling/domain mapping |
| U02 | Optional/nil response | Accurate nullable semantics |
| U03 | Enum/date/decimal | Exact mapping |
| U04 | Unknown root QName | Contract error |
| U05 | Wrong datatype/schema | No business success |
| F01 | Sender Fault invalid account | Typed business exception |
| F02 | Sender Fault limit | Limit exception |
| F03 | Receiver Fault | Partner processing error |
| F04 | MustUnderstand/VersionMismatch | Protocol error |
| F05 | Unknown Fault detail | Safe fallback |
| T01 | Connection error | Communication error |
| T02 | Read timeout | Unknown outcome |
| T03 | TLS trust failure | Security/transport error |
| R01 | Retry with same `requestId` | No duplicates |
| R02 | `DuplicateRequest` Fault | Reconcile |
| L01 | Local marshal failure | No request sent |
| L02 | Malformed response | Unmarshal/contract error |
| O01 | Wrong endpoint URI | Matcher fails |
| S01 | Error logging | No PII/credentials exposed |

## 22. Troubleshooting

| Symptom | Cause | Check |
|---|---|---|
| Payload mismatch | JAXB annotations/namespace/wrapper | Generated QName/context |
| Unknown JAXB element | Missing `ObjectFactory`/type | `contextPath`/`classesToBeBound` |
| Marshal fails before HTTP | Request graph/adapter/type | Root wrapper/schema |
| Unmarshal fails | Wrong QName/type/order | Response fixture/XSD |
| Decimal loses precision | Used `double` | `BigDecimal` |
| Date shifts a day | `LocalDate` converted via instant/timezone | XSD ↔ Java type |
| Fault becomes raw exception | Fault resolver/custom mapping | `FaultMessageResolver` |
| Sender Fault retries infinitely | Retrying every exception | Fault category |
| Timeout creates duplicate payment | Missing idempotency | `requestId`/reconciliation |
| `verify` fails | Client didn't call template/URI mismatch | Branch/default URI |
| Mock passes, partner fails | Mock doesn't check TLS/HTTP | Wire/sandbox test |
| Logs expose XML | Raw payload logging | Metadata-only logging |

## 23. Hands-On Exercise: Contract-First Payment Client

**Scenario:** A partner provides `payments.wsdl` and `payments.xsd`. JAXB classes are generated in package `com.example.payments.ws`. The `SubmitPayment` operation accepts `requestId`/`account`/`amount`/`currency` and returns `paymentId`/`status` or a SOAP Fault detail.

### Tasks

1. Configure `Jaxb2Marshaller` context path and XSD schemas.
2. Create `WebServiceTemplate` with an externalized endpoint URI.
3. Build `PaymentPartnerClient` accepting `PaymentCommand` and returning `PaymentReceipt`.
4. Write a `MockWebServiceServer` test verifying payloads.
5. Check QName, decimal precision, dates, optional fields, and namespaces.
6. Use `validPayload` to verify against XSD.
7. Test unmarshalling and domain response mapping.
8. Test SOAP Headers/Action with matchers.
9. Simulate a Sender Fault for invalid account and map it to a typed exception.
10. Simulate a Receiver Fault and map it to a partner processing error.
11. Test malformed responses/unknown QNames/schema failures.
12. Test `withError`/`withException` per your API version.
13. Verify local marshalling failures send no request.
14. Test timeouts and retries with the same `requestId`.
15. Verify logs contain no PII, credentials, or raw payloads.
16. Add HTTP/TLS tests for truststores and `Content-Type`.

### Self-Check Questions

1. How do marshalling and unmarshalling differ?
2. Why can `Jaxb2Marshaller` be used in both directions?
3. How does a payload matcher differ from schema validation?
4. What parts make up a QName?
5. Are different prefixes always an error?
6. Which part of the template does `MockWebServiceServer` replace?
7. Why call `verify()`?
8. Does `validPayload` validate Headers?
9. What does the `soapHeader` matcher verify?
10. How does a SOAP Fault differ from HTTP 503?
11. What exception does the default `FaultMessageResolver` throw?
12. Why not map every Receiver Fault as retryable?
13. Does a timeout after payment prove it wasn't committed?
14. Why must malformed responses never return a default success?
15. When are HTTP/TLS tests needed beyond mocks?
16. Why shouldn't every `RuntimeException` be caught as `InvalidPayment`?

### Reference Answers

| Question | Answer |
|---|---|
| 1 | Object → XML is marshalling; XML → object is unmarshalling. |
| 2 | It implements both `Marshaller` and `Unmarshaller`. |
| 3 | Payload matcher compares XML; schema matcher validates against XSD. |
| 4 | Namespace URI and local name. |
| 5 | No, if the QName remains identical. |
| 6 | Transport exchange is mocked; the template still marshals and unmarshals. |
| 7 | Confirms expectations were satisfied. |
| 8 | No; `validPayload` validates the Body. |
| 9 | Presence by QName; detailed values require XPath or a custom matcher. |
| 10 | A Fault is SOAP message-level; 503 is an HTTP status. |
| 11 | `SoapFaultClientException` on the default resolver path. |
| 12 | A Receiver Fault can be permanent or transient; depends on code and policy. |
| 13 | No; the partner may have committed before the response was lost. |
| 14 | Creates false success and masks contract violations. |
| 15 | When testing TLS, HTTP headers/statuses, proxies, or wire framing. |
| 16 | Masks programming/config errors and breaks domain semantics. |

## 24. Production-Quality Checklist

- [ ] JAXB types are generated from the exact XSD/WSDL version.
- [ ] `Jaxb2Marshaller` context and schema resources are accurate.
- [ ] Parser disallows DTD/external entity processing outside policy.
- [ ] Request tests check QName, values, datatypes, and optional fields.
- [ ] `validPayload` validates outbound XML against XSD.
- [ ] SOAP Headers/Action are verified separately.
- [ ] Response fixtures include edge cases.
- [ ] Unmarshal tests cover dates/decimals/enums/nil/collections.
- [ ] Invalid responses never yield domain success.
- [ ] Sender/Receiver/Protocol Faults are classified separately.
- [ ] Fault mapping uses codes/details rather than arbitrary reason text parsing.
- [ ] Transport/TLS errors have dedicated mappings.
- [ ] Retry policy does not retry every Fault.
- [ ] Payment retries preserve a stable `requestId`/idempotency key.
- [ ] Local marshalling failures send no request.
- [ ] `MockWebServiceServer.verify()` is always called.
- [ ] Fixtures do not reuse mutable streams or messages.
- [ ] Logs never record raw SOAP, credentials, tokens, or PII.
- [ ] HTTP/TLS/proxy behavior is tested separately.
- [ ] Contract compatibility has versioned fixtures/sandboxes.

## 25. Summary

SOAP client testing must verify **both directions of data conversion** and how the system reacts to failures. `Jaxb2Marshaller` converts generated JAXB requests to XML and response XML back to objects; `MockWebServiceServer` inspects the actual message built by `WebServiceTemplate` using payload/schema/XPath/Header/Envelope matchers, then supplies responses or Faults to test the client. Call `verify()` to ensure expectations ran.

Classify errors by layer: **marshalling errors** happen locally before transport; **unmarshalling/schema errors** occur when responses mismatch bindings; **SOAP Faults** are partner message-level responses; **transport errors** belong to HTTP/TLS/connections. Map them into domain exceptions/results with clear semantics based on contract Fault codes/details and with safe fallbacks for unknown errors. Never turn every exception into a business rejection or retry every Fault.

For side-effecting operations, timeouts can leave an **unknown outcome**. Use `requestId`/idempotency and reconciliation to avoid duplicate transactions. Combining mapper unit tests, `MockWebServiceServer`, XML/XSD assertions, SOAP Fault/transport tests, and HTTP/TLS integration tests keeps your client faithful to contract-first mappings and provides reliable business error handling.

## References

- [Spring Web Services Reference Documentation — Client-side API and Testing](https://docs.spring.io/spring-ws/docs/4.0.x/reference/html/#client)
- [Spring Web Services Reference Documentation — Client-side Testing](https://docs.spring.io/spring-ws/docs/4.0.x/reference/html/#client-testing)
- [MockWebServiceServer API](https://docs.spring.io/spring-ws/docs/4.0.x/api/org/springframework/ws/test/client/MockWebServiceServer.html)
- [Spring-WS 4.1.4 Reference Documentation](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/)
