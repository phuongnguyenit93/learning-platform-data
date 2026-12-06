# Implementing Validation and Business SOAP Faults with Schema-Compliant Details

## 1. Context and Expected Outcomes

In enterprise integration with **Spring Web Services (Spring-WS)**, SOAP messages must adhere to the published XML contract. An ordering system must distinguish between two categories of invalid requests:

- **Contract violations (schema validation):** missing required fields, wrong data types, wrong namespace, wrong element ordering, or values failing XSD restrictions. Example: quantity equals 0 when the XSD requires a positive integer.
- **Business rule violations (business validation):** a message is XSD-valid yet violates system policy. Example: requesting 101 items when the business cap is 100.

This integrated practice lesson in the **SPRING_WEB_SERVICES** module implements a SOAP service *contract-first*: designing XSD/WSDL, using JAXB and Spring-WS endpoints, rejecting structurally invalid requests via an interceptor, emitting SOAP Faults with a schema-valid **detail** element, and testing from the client's perspective. This approach lets integrating systems branch on stable error codes instead of parsing human-readable error strings.

After completing this lesson, you will be able to:

1. Define request, response, and business fault data types in XSD.
2. Publish a WSDL declaring the business fault so clients understand the contract.
3. Enable XML validation at the service boundary and distinguish it from business checks.
4. Translate business exceptions into standard SOAP Faults with structurally valid details.
5. Write tests covering the happy path, invalid requests, and business faults, and verify SOAP 1.1/1.2 and JAXB compatibility.

> Example scope: **Java 17+, Spring Boot 3.x, and Spring-WS 4.x** (Jakarta XML/SOAP). The examples below use SOAP 1.1, an order placement endpoint, and SAAJ to build the Fault detail. If your project uses Boot 2.x/Spring-WS 3.x, javax/jakarta imports and dependency settings will differ.

## 2. Contract-First Design and Validation Boundaries

An order placement request has two fields: an order ID and a quantity. The XSD enforces valid characters and length 1–40 for the order ID and a positive integer for quantity; the system additionally checks a limit of 100 items. When the limit is exceeded, the service returns error code **QUANTITY_LIMIT** along with a safe message and a reference ID (**correlationId**).

| Scenario | Detecting Layer | Expected Outcome |
| --- | --- | --- |
| Missing orderId; quantity = 0 | XSD / PayloadValidatingInterceptor | Client-side SOAP Fault (Client/Sender) |
| quantity = 101 | Business service | Client-side SOAP Fault with BusinessFault detail, code = QUANTITY_LIMIT |
| orderId already processed previously | Business service / persistence | SOAP Fault with BusinessFault detail, code = ORDER_DUPLICATED |
| quantity = 100, valid orderId | Endpoint and service | Successful PlaceOrderResponse |
| Database error or internal failure | Infrastructure / server error handling | Server-side SOAP Fault (Server/Receiver), no stack trace leaked |

A production system typically has three validation layers:

1. **XML well-formedness + SOAP processing:** the XML parser and SOAP stack process envelope structure and XML syntax.
2. **XSD validation:** confirms the payload belongs to the published contract vocabulary.
3. **Business validation:** checks system state, limits, business permissions, uniqueness, and cross-field rules.

XSD does not replace business logic: a quantity of 101 is still a valid positive integer. Conversely, encoding frequently changing business thresholds into the XSD alters the contract and forces unnecessary client updates.

## 3. Defining the XSD for Request, Response, and Fault

Create the illustrative resource **src/main/resources/xsd/orders.xsd**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:minLength value="1"/>
            <xs:maxLength value="40"/>
            <xs:pattern value="[A-Z0-9-]+"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="BusinessCodeType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="QUANTITY_LIMIT"/>
            <xs:enumeration value="ORDER_DUPLICATED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="PlaceOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="tns:OrderIdType"/>
                <xs:element name="quantity" type="xs:positiveInteger"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="PlaceOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="accepted" type="xs:boolean"/>
                <xs:element name="trackingId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="BusinessFault">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="code" type="tns:BusinessCodeType"/>
                <xs:element name="message" type="xs:string"/>
                <xs:element name="correlationId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

A structurally valid request:

~~~xml
<ord:PlaceOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-2026-001</ord:orderId>
    <ord:quantity>101</ord:quantity>
</ord:PlaceOrderRequest>
~~~

The request above **passes XSD validation**, yet fails the business cap check. If quantity is 0, it fails xs:positiveInteger and the interceptor can reject it before the endpoint runs.

Note the following points:

- Namespace and element name form a **QName**, such as {urn:example:orders:v1}BusinessFault. The prefix ord is only an optional alias; the namespace URI identifies the contract.
- Because elementFormDefault="qualified", the child elements code, message, and correlationId inside Fault detail must also belong to this namespace.
- xs:sequence requires **exact element order**, and each field appears once when minOccurs/maxOccurs are omitted.
- Do not use message as a machine-readable error identifier. Clients should branch on code; message may be localized or reworded.
- When extending the enum code list, assess compatibility with clients generated from the XSD. If flexible code additions are required, consider xs:string alongside a separately published error catalog.

## 4. Binding the Fault in WSDL

XSD defines data; WSDL 1.1 defines the operations and fault messages a client may receive. A WSDL excerpt for the placeOrder operation:

~~~xml
<!-- Inside wsdl:definitions with declared:
     xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
     xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
     xmlns:tns="urn:example:orders:v1"
     targetNamespace="urn:example:orders:v1"
     and wsdl:types importing/embedding orders.xsd. -->

<wsdl:message name="PlaceOrderInput">
    <wsdl:part name="parameters" element="tns:PlaceOrderRequest"/>
</wsdl:message>
<wsdl:message name="PlaceOrderOutput">
    <wsdl:part name="parameters" element="tns:PlaceOrderResponse"/>
</wsdl:message>
<wsdl:message name="PlaceOrderFaultMessage">
    <wsdl:part name="fault" element="tns:BusinessFault"/>
</wsdl:message>

<wsdl:portType name="OrdersPortType">
    <wsdl:operation name="placeOrder">
        <wsdl:input message="tns:PlaceOrderInput"/>
        <wsdl:output message="tns:PlaceOrderOutput"/>
        <wsdl:fault name="BusinessFault"
                    message="tns:PlaceOrderFaultMessage"/>
    </wsdl:operation>
</wsdl:portType>

<wsdl:binding name="OrdersBinding" type="tns:OrdersPortType">
    <soap:binding style="document"
                  transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="placeOrder">
        <soap:operation soapAction="urn:example:orders:v1/placeOrder"/>
        <wsdl:input><soap:body use="literal"/></wsdl:input>
        <wsdl:output><soap:body use="literal"/></wsdl:output>
        <wsdl:fault name="BusinessFault">
            <soap:fault name="BusinessFault" use="literal"/>
        </wsdl:fault>
    </wsdl:operation>
</wsdl:binding>
~~~

This is an **excerpt**, not a complete deployable WSDL file. A real WSDL also requires wsdl:definitions, wsdl:types referencing the XSD, and wsdl:service/wsdl:port with soap:address. Any schema import URLs must be reachable from the client code-generation environment.

Spring-WS provides DefaultWsdl11Definition to generate WSDL from XSD using Request/Response/Fault suffix conventions. However, **never assume** that an element named BusinessFault will automatically attach to placeOrder as intended: inspect the actual published WSDL. When clear and stable wsdl:fault declarations are required, the easiest way to maintain control is serving an approved static WSDL via SimpleWsdl11Definition.

Example of registering a static WSDL whose full content lives at **src/main/resources/wsdl/orders.wsdl**:

~~~java
@Bean(name = "orders")
public SimpleWsdl11Definition ordersWsdl() {
    return new SimpleWsdl11Definition(
        new ClassPathResource("wsdl/orders.wsdl"));
}
~~~

When MessageDispatcherServlet is mapped to /ws/*, the document is typically published at **/ws/orders.wsdl**. Verify the live endpoint, WSDL, and schemaLocation in the running environment instead of relying solely on the bean name.

## 5. Configuring Validation at the Spring-WS Boundary

An illustrative Spring-WS configuration:

~~~java
import java.util.List;

import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.ws.transport.http.MessageDispatcherServlet;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;
import org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition;

@EnableWs
@Configuration
public class OrdersWsConfig implements WsConfigurer {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet> soapServlet(
            ApplicationContext context) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    public SimpleWsdl11Definition ordersWsdl() {
        return new SimpleWsdl11Definition(
            new ClassPathResource("wsdl/orders.wsdl"));
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        PayloadValidatingInterceptor validation =
            new PayloadValidatingInterceptor();
        validation.setXsdSchema(ordersSchema());
        validation.setValidateRequest(true);
        validation.setValidateResponse(true);
        interceptors.add(validation);
    }

    @Bean
    public BusinessFaultResolver businessFaultResolver() {
        return new BusinessFaultResolver();
    }
}
~~~

The remaining imports and classes are shown in the next sections. Spring Boot can auto-configure MessageDispatcherServlet when using the web services starter; the example above explicitly specifies the URL so learners see the SOAP entry point. When integrating into an existing application, choose **one** servlet registration mechanism to avoid overlapping mappings.

PayloadValidatingInterceptor validates the **payload inside the SOAP Body** against the XSD. Enable validateRequest to reject invalid input early; validateResponse catches schema-invalid success responses during development and integration. This **does not automatically prove** that the Fault detail structure is valid: Fault details must be validated separately against the XSD in tests.

The interceptor validates structure; it does not invoke business checks or generate a BusinessFault detail matching the schema above. By default, an XSD error yields a SOAP Fault reporting validation failure, not necessarily with a BusinessFault detail. If the contract requires **every** client error to carry a standard detail element, customize the interceptor's validation error handling to emit a unified fault and write tests for that path.

## 6. Creating Business Logic and Exceptions with Stable Error Codes

Assume JAXB/XJC generated PlaceOrderRequest and PlaceOrderResponse from orders.xsd in package example.orders.jaxb. The endpoint below receives requests routed by Spring-WS via QName, enforces the 100-item rule, and returns the response:

~~~java
import java.math.BigInteger;
import java.util.UUID;

import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

import example.orders.jaxb.PlaceOrderRequest;
import example.orders.jaxb.PlaceOrderResponse;

@Endpoint
public class OrdersEndpoint {
    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "PlaceOrderRequest")
    @ResponsePayload
    public PlaceOrderResponse placeOrder(
            @RequestPayload PlaceOrderRequest request) {

        if (request.getQuantity().compareTo(BigInteger.valueOf(100)) > 0) {
            throw new BusinessRuleException(
                "QUANTITY_LIMIT",
                "Maximum quantity per order is 100.",
                UUID.randomUUID().toString());
        }

        PlaceOrderResponse response = new PlaceOrderResponse();
        response.setAccepted(true);
        response.setTrackingId("TRACK-" + request.getOrderId());
        return response;
    }
}
~~~

The business exception cleanly separates the public message from internal causes:

~~~java
public final class BusinessRuleException extends RuntimeException {
    private final String code;
    private final String publicMessage;
    private final String correlationId;

    public BusinessRuleException(
            String code, String publicMessage, String correlationId) {
        super(publicMessage);
        this.code = code;
        this.publicMessage = publicMessage;
        this.correlationId = correlationId;
    }

    public String code() { return code; }
    public String publicMessage() { return publicMessage; }
    public String correlationId() { return correlationId; }
}
~~~

In a real system, rules and duplicate orderId checks belong in a transactional **service** with a repository, not directly inside the endpoint. The example keeps the data flow short to focus on Faults. Tracking IDs and correlationId values here are illustrative; production implementations need meaningful identifiers, corresponding logging, and idempotency guarantees.

A business exception must carry a code belonging to the BusinessCodeType enum. You can use a Java enum for codes to avoid typos; when adding a new code, update the contract through your versioning workflow.

## 7. Mapping BusinessRuleException to a SOAP Fault with Detail

In SOAP 1.1, caller data/precondition errors are typically **Client**; unexpected server processing errors are typically **Server**. SOAP 1.2 uses the corresponding codes **Sender** and **Receiver**. Here we choose Client for QUANTITY_LIMIT because the request is structurally valid yet rejected by a business rule.

An EndpointExceptionResolver intercepts the exception, attaches a SOAP Fault to the response, and adds an **ord:BusinessFault** element directly under SOAP detail. To make DOM/SOAP manipulation explicit and avoid building XML via string concatenation, the example uses Jakarta SAAJ:

~~~java
import java.util.Locale;
import javax.xml.namespace.QName;

import jakarta.xml.soap.DetailEntry;
import jakarta.xml.soap.SOAPException;
import jakarta.xml.soap.SOAPFault;

import org.springframework.core.Ordered;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointExceptionResolver;
import org.springframework.ws.soap.saaj.SaajSoapMessage;

public final class BusinessFaultResolver
        implements EndpointExceptionResolver, Ordered {

    private static final String NS = "urn:example:orders:v1";

    @Override
    public boolean resolveException(
            MessageContext context, Object endpoint, Exception exception) {

        if (!(exception instanceof BusinessRuleException business)) {
            return false;
        }
        if (!(context.getResponse() instanceof SaajSoapMessage response)) {
            return false;
        }

        // Spring-WS produces faultcode Client (SOAP 1.1)
        // or Sender (SOAP 1.2), depending on the active SOAP version.
        response.getSoapBody().addClientOrSenderFault(
            "Business rule rejected", Locale.ENGLISH);

        try {
            SOAPFault fault =
                response.getSaajMessage().getSOAPBody().getFault();
            DetailEntry detail = fault.addDetail().addDetailEntry(
                new QName(NS, "BusinessFault", "ord"));

            detail.addChildElement(new QName(NS, "code", "ord"))
                .addTextNode(business.code());
            detail.addChildElement(new QName(NS, "message", "ord"))
                .addTextNode(business.publicMessage());
            detail.addChildElement(new QName(NS, "correlationId", "ord"))
                .addTextNode(business.correlationId());
            return true;
        } catch (SOAPException cause) {
            throw new IllegalStateException(
                "Cannot create SOAP BusinessFault detail", cause);
        }
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE;
    }
}
~~~

Key highlights of this implementation:

- BusinessFault is the **single root element** inside detail for this error type. Its three child elements match xs:sequence and share the XSD namespace.
- SAAJ builds XML nodes, so message values are properly escaped; never concatenate XML strings from exceptions or user input.
- The resolver handles only BusinessRuleException. It returns false for other exceptions so downstream resolvers can handle them; never map all server errors to QUANTITY_LIMIT.
- This example assumes the **SAAJ** message factory. If the application configures Axiom or another SOAP message implementation, build the detail using a transport-neutral API or the matching implementation.
- All public codes and messages must be controlled: avoid exposing SQL, stack traces, tokens, certificate details, or system internals in responses. Log details internally under correlationId.

If you use SoapFaultMappingExceptionResolver, you can map exception classes to Fault codes and customize the detail inside customizeFault. Choosing a single unified error-handling entry point prevents multiple resolvers from overwriting the same response.

### Actual SOAP Fault for quantity = 101

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Body>
        <soapenv:Fault>
            <faultcode>soapenv:Client</faultcode>
            <faultstring>Business rule rejected</faultstring>
            <detail>
                <ord:BusinessFault>
                    <ord:code>QUANTITY_LIMIT</ord:code>
                    <ord:message>Maximum quantity per order is 100.</ord:message>
                    <ord:correlationId>662c1ad3-e1b1-48ed-8b78-a8fcf60ef164</ord:correlationId>
                </ord:BusinessFault>
            </detail>
        </soapenv:Fault>
    </soapenv:Body>
</soapenv:Envelope>
~~~

Extract **only** the ord:BusinessFault element (and its descendants) when validating against orders.xsd. Never validate the entire SOAP Envelope against orders.xsd: the Envelope belongs to the SOAP specification's namespace and schema, not the business schema.

In SOAP 1.2, the structure changes to env:Fault/env:Code/env:Value, env:Reason/env:Text, and env:Detail. Never return a SOAP 1.1 Fault body inside a SOAP 1.2 envelope. In systems serving SOAP Faults over HTTP, HTTP 500 is common for SOAP 1.1 faults; clients must inspect the SOAP body rather than judging solely by HTTP status code.

## 8. Testing Requests with a SOAP Client

Wrap the request in a SOAP 1.1 Envelope:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Header/>
    <soapenv:Body>
        <ord:PlaceOrderRequest>
            <ord:orderId>ORD-2026-001</ord:orderId>
            <ord:quantity>101</ord:quantity>
        </ord:PlaceOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
~~~

Save this content to **business-invalid.xml** and send it to the configured servlet:

~~~bash
curl -i http://localhost:8080/ws \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1/placeOrder"' \
  --data-binary @business-invalid.xml
~~~

Expected result: a SOAP Fault with code Client and BusinessFault/code = QUANTITY_LIMIT. With quantity = 100, you receive PlaceOrderResponse with accepted = true. With quantity = 0, the XSD interceptor returns a validation fault before business execution. The SOAPAction in the example matches the illustrative WSDL; dispatching via @PayloadRoot relies on the payload's QName.

A Spring-WS client using WebServiceTemplate typically receives SOAP faults via **SoapFaultClientException**. You can read the fault code/reason and then inspect the detail by QName/schema to translate it into the appropriate domain error:

~~~java
try {
    Object response = webServiceTemplate.marshalSendAndReceive(request);
    // Process PlaceOrderResponse...
} catch (SoapFaultClientException ex) {
    QName faultCode = ex.getFaultCode();
    String reason = ex.getFaultStringOrReason();
    // Read ex.getSoapFault().getFaultDetail(), verify the
    // {urn:example:orders:v1}BusinessFault element, then parse
    // code/correlationId per the published contract.
}
~~~

In the snippet above, webServiceTemplate and request are initialized in the client; import org.springframework.ws.soap.client.SoapFaultClientException and javax.xml.namespace.QName. Never drive business decisions from reason/message text because wording can vary by locale or server configuration.

## 9. Automated Testing and Compatibility Verification

Spring-WS tests can use MockWebServiceClient to feed payloads directly into MessageDispatcher without starting an HTTP server. Minimal example:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;

@SpringBootTest
class OrdersSoapTest {
    @Autowired ApplicationContext applicationContext;
    private MockWebServiceClient client;

    @BeforeEach
    void setup() {
        client = MockWebServiceClient.createClient(applicationContext);
    }

    @Test
    void rejectedBySchema() {
        String payload = """
            <ord:PlaceOrderRequest xmlns:ord="urn:example:orders:v1">
              <ord:orderId>ORD-1</ord:orderId>
              <ord:quantity>0</ord:quantity>
            </ord:PlaceOrderRequest>
            """;
        client.sendRequest(withPayload(new StringSource(payload)))
            .andExpect(clientOrSenderFault());
    }

    @Test
    void rejectedByBusinessRule() {
        String payload = """
            <ord:PlaceOrderRequest xmlns:ord="urn:example:orders:v1">
              <ord:orderId>ORD-2</ord:orderId>
              <ord:quantity>101</ord:quantity>
            </ord:PlaceOrderRequest>
            """;
        client.sendRequest(withPayload(new StringSource(payload)))
            .andExpect(clientOrSenderFault());
    }
}
~~~

The two tests above only prove that a client-side Fault occurred, **not** that the detail content satisfies the contract. In HTTP/SAAJ integration tests, read the response SOAP Envelope, locate the node by QName {urn:example:orders:v1}BusinessFault, and pass that node alone to javax.xml.validation.Validator:

~~~java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.transform.dom.DOMSource;
import org.w3c.dom.Element;

// detailRoot: BusinessFault Element extracted from the SOAP Fault response.
Schema schema = SchemaFactory
    .newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI)
    .newSchema(new java.io.File("src/main/resources/xsd/orders.xsd"));
schema.newValidator().validate(new DOMSource(detailRoot));
~~~

This is the schema assertion step: tests must **extract** detailRoot from the live response and first assert that the node exists and that both namespace URI and localName match. Tests should also assert that code equals QUANTITY_LIMIT and correlationId is populated; otherwise, checking only faultcode can yield false positives.

### Recommended Test Matrix

| Test Case | Payload / Condition | Assertion |
| --- | --- | --- |
| Success | Valid orderId, quantity = 1 and 100 | No Fault; response matches XSD |
| Missing field | Missing orderId | Client/Sender Fault before endpoint |
| Invalid type | Non-numeric or 0 quantity | Client/Sender Fault from validation |
| Wrong QName | Wrong PlaceOrderRequest namespace | Endpoint does not match contract; verify error per dispatcher config |
| Wrong order | quantity before orderId | Validation fails due to xs:sequence |
| Business rule | quantity = 101 | Client/Sender Fault, XSD-valid BusinessFault detail, QUANTITY_LIMIT |
| Duplicate order | Repository reports already processed | BusinessFault detail, ORDER_DUPLICATED |
| System failure | Service throws infrastructure error | Server/Receiver Fault, no sensitive info leaked |
| SOAP version | Configured 1.1 and 1.2 clients | Version-accurate Envelope/Fault, detail keeps expected QName |
| Client code generation | Generate stubs from published WSDL | Stubs expose operation and wsdl:fault, decode error codes |

If using stubs generated from the WSDL, test against at least one client in a different language/stack (such as .NET or JAX-WS/Jakarta XML WS) to verify the fault element, prefixes/namespaces, and exception mapping. Store sample requests and responses as test fixtures for compatibility regression checks.

## 10. Common Implementation Mistakes

**(1) Detail present but invalid against schema.** Developers place code and message directly under detail without the BusinessFault wrapper element, forget child namespaces, or add children out of order. Fix this by validating detailRoot independently against the XSD and asserting the QName.

**(2) XSD and WSDL out of sync.** The XSD defines BusinessFault, yet the WSDL omits wsdl:fault, so code-generated clients do not recognize the fault type. Publish and review the built WSDL, and ensure schema imports are accessible.

**(3) Interceptor validates only requests.** The server might return schema-invalid payloads undetected. Enable validateResponse and add response tests; weigh runtime cost and response-error handling per environment requirements. Fault details still require separate validation tests.

**(4) Treating every error as Client/Sender.** Database failures, XML signing errors, or internal bugs are not caused by the caller's business data. Accurate classification helps partner systems decide whether to retry, alert, or fix the request.

**(5) Leaking internals in faultstring/detail.** Never reflect raw exceptions or arbitrary user-supplied XML back to callers. Publish only safe codes and messages, using correlationId for log lookup.

**(6) Assuming JAXB unmarshalling enforces all XSD constraints.** JAXB mapping only binds XML; many constraints such as pattern/minLength and business rules require explicit validation. Test each layer independently and allow clients to run schema validation if needed.

**(7) Confusing SOAP Faults with HTTP status codes.** A SOAP Fault is protocol-level content. HTTP status codes depend on SOAP version and transport; clients must parse the envelope rather than treating every non-2xx HTTP response as a bodyless failure.

**(8) Unversioned contract changes.** Changing namespaces, reordering xs:sequence, renaming error codes, or removing elements breaks existing clients. Enforce namespace versioning and compatibility testing before rollout.

## 11. Safe Operations in Enterprise Integration

When taking this lab into real integration environments, separate responsibilities and maintain consistent error conventions:

- **XML rules and security:** cap SOAP request size, configure parsers against DTD/XXE and XML bombs, bound field lengths and element counts, and set client/downstream timeouts. XSD validation does not replace these defenses.
- **WS-Security and certificates:** verify signatures, timestamps, and tokens/certificates in an interceptor before processing business data. Authentication/authorization failures need their own fault policy rather than masquerading as QUANTITY_LIMIT; never expose keys or cryptographic verification details.
- **Traceability:** propagate correlationId across requests, logs, service calls, and responses; validate length/format when accepted from callers. Never use sensitive identifiers as correlationId.
- **Contract durability:** keep the published error code set concise; manage compatibility across code enums, WSDL faults, and XML schemas. Test across versions before handing off to partners.
- **Idempotency and retries:** QUANTITY_LIMIT is a business error requiring input correction, not an identical retry. ORDER_DUPLICATED may indicate a retried call; define idempotency semantics explicitly. Infrastructure failures may be retried with backoff when operations are safe.
- **Operational observability:** track XSD validation failures, Fault counts by code, validation latency, and Server/Receiver Fault rates; emit structured logs with sensitive fields masked.

Expected processing flow:

~~~mermaid
flowchart TD
    A[SOAP request] --> B[XML parser and SOAP message]
    B --> C{Payload matches XSD?}
    C -- No --> D[Client or Sender Fault from validation]
    C -- Yes --> E[JAXB and endpoint]
    E --> F{Meets business rules?}
    F -- No --> G[BusinessRuleException]
    G --> H[BusinessFaultResolver]
    H --> I[SOAP Fault with BusinessFault detail]
    F -- Yes --> J[PlaceOrderResponse]
    J --> K[Validate response against XSD]
    K --> L[Successful SOAP response]
~~~

The diagram focuses on the primary flow. Parsing exceptions, security failures, and infrastructure errors require dedicated handling paths per service configuration.

## 12. Extension Exercises and Acceptance Criteria

**Exercise A — add ORDER_DUPLICATED.** Simulate a repository detecting a duplicate orderId. Throw BusinessRuleException with code ORDER_DUPLICATED using the existing BusinessFault detail structure without inventing custom XML variants. Test repeated calls and define idempotency requirements.

**Exercise B — standardize schema errors.** By default, faults raised by PayloadValidatingInterceptor may differ from BusinessFault detail. Require all client input errors to return a contract-compliant fault detail, add code VALIDATION_ERROR to the XSD, customize validation error handling, and verify public messages do not leak internal parser strings. Update the WSDL and client before applying the contract change.

**Exercise C — cross-platform client verification.** Generate a client from the live WSDL and send requests with quantity 0, 100, and 101. Verify the client receives the faultcode, detail QName, code, and correlationId; add a SOAP 1.2 scenario if both sides support it.

An implementation meets acceptance criteria when:

1. The XSD defines request, response, and BusinessFault (with code and correlationId) and is explicitly versioned.
2. The WSDL publishes the operation and corresponding wsdl:fault, and client stub generation succeeds.
3. Schema-invalid requests are rejected before business execution.
4. XSD-valid requests violating limits receive a Client/Sender Fault whose detail passes XSD validation.
5. Valid requests return schema-compliant responses; server exceptions are classified separately.
6. Automated tests verify faultcode, **detail contents by QName/XSD**, and client-side decoding.

The expected outcome is a Spring Web Services service with a transparent, extensible, and testable error contract that is stable enough for enterprise system integration.
