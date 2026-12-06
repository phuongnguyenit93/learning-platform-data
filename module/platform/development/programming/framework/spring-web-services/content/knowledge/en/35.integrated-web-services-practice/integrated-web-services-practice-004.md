# Adding a Correlation Header and Verifying Routing

## 1. Context and Objectives

In an enterprise integration system, a SOAP request may pass through an API gateway, an ESB, a load balancer, and several internal services. When tracing an incident, looking only at an order ID or HTTP status is not enough to determine which log records belong to the same invocation. A **correlation ID** ties together logs of the *same execution flow* across sender and receiver.

This lab belongs to the **Integrated Practice** chapter of the **SPRING_WEB_SERVICES** module. The module focuses on **contract-first** SOAP development with XSD/WSDL, JAXB, Spring Web Services endpoints, and SOAP clients, along with SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. Within this lesson, we focus on two companion tasks:

1. Add an XML `CorrelationId` header to SOAP requests, read and validate it on the server, and echo the same value back in the SOAP response for tracing.
2. Verify that Spring-WS routes requests to the **right endpoint** via the QName of the root element in the SOAP Body, even when multiple operations exist or `SOAPAction` is present.

**Expected outcomes:** calling `GetOrderRequest` must invoke the lookup operation and `CancelOrderRequest` must invoke the cancellation operation; both requests carrying a valid correlation ID must receive responses containing that same ID; missing or invalid IDs must return the expected SOAP Fault before business logic executes.

### 1.1. Distinguishing Different Kinds of Information

| Component | Where It Lives | Role |
|---|---|---|
| `meta:CorrelationId` | SOAP Header | Links related requests, responses, logs, and traces |
| `ord:GetOrderRequest` / `ord:CancelOrderRequest` | SOAP Body root element | Supplies the QName mapped to an operation/endpoint |
| `SOAPAction` | HTTP header in SOAP 1.1 | Operation hint per WSDL; can be used as a mapping criterion if configured on the server |
| `wsa:MessageID` / `wsa:RelatesTo` | WS-Addressing SOAP Header | Message identifier and message relationship per WS-Addressing |
| WS-Security token/signature | SOAP Header | Authentication, integrity, or confidentiality according to security policy |

`CorrelationId` is **not** an authentication credential or a default routing key. One correlation ID can propagate across multiple calls; each WS-Addressing message still has its own `MessageID`.

## 2. Integration Scenario and XML Contract

Suppose an order management system exposes two operations at the same `/ws` address:

- `GetOrderRequest(orderId)` → `GetOrderResponse(orderId, status)`.
- `CancelOrderRequest(orderId)` → `CancelOrderResponse(orderId, accepted)`.

Fixed namespace conventions:

| Purpose | Namespace URI |
|---|---|
| Order domain | `urn:demo:order:v1` |
| Technical header | `urn:demo:soap:meta:v1` |
| SOAP 1.1 Envelope | `http://schemas.xmlsoap.org/soap/envelope/` |

**Expanded name (QName) = {namespace URI}localName**. Prefixes such as `ord`, `x`, or `ns1` are arbitrary aliases, so `<ord:GetOrderRequest>` and `<x:GetOrderRequest>` with the same namespace route identically.

Processing flow:

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant D as Spring-WS Dispatcher
    participant I as CorrelationInterceptor
    participant E as OrderEndpoint
    C->>D: SOAP Header(CorrelationId) + Body(GetOrderRequest)
    D->>D: Select endpoint from Body QName
    D->>I: handleRequest()
    I->>I: Validate and record correlation ID
    I->>E: Allow processing
    E-->>D: GetOrderResponse
    D->>I: handleResponse()
    I-->>C: SOAP Header(CorrelationId) + Body(GetOrderResponse)
```

**Order to remember:** `EndpointInterceptor` in Spring-WS runs after `EndpointMapping` has already selected an endpoint. Therefore, an interceptor validates headers but does not alter routing on its own. Routing by header requires building a dedicated `EndpointMapping` or custom routing rule.

### 2.1. XSD for the SOAP Body

A simplified `order-v1.xsd` is shown below; a real implementation can add domain fields and types:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:demo:order:v1"
           targetNamespace="urn:demo:order:v1"
           elementFormDefault="qualified">

  <xs:element name="GetOrderRequest">
    <xs:complexType><xs:sequence>
      <xs:element name="orderId" type="xs:string"/>
    </xs:sequence></xs:complexType>
  </xs:element>

  <xs:element name="GetOrderResponse">
    <xs:complexType><xs:sequence>
      <xs:element name="orderId" type="xs:string"/>
      <xs:element name="status" type="xs:string"/>
    </xs:sequence></xs:complexType>
  </xs:element>

  <xs:element name="CancelOrderRequest">
    <xs:complexType><xs:sequence>
      <xs:element name="orderId" type="xs:string"/>
    </xs:sequence></xs:complexType>
  </xs:element>

  <xs:element name="CancelOrderResponse">
    <xs:complexType><xs:sequence>
      <xs:element name="orderId" type="xs:string"/>
      <xs:element name="accepted" type="xs:boolean"/>
    </xs:sequence></xs:complexType>
  </xs:element>
</xs:schema>
```

Create a separate contract for the header in `meta-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:demo:soap:meta:v1"
           elementFormDefault="qualified">
  <xs:element name="CorrelationId">
    <xs:simpleType>
      <xs:restriction base="xs:string">
        <xs:length value="36"/>
      </xs:restriction>
    </xs:simpleType>
  </xs:element>
</xs:schema>
```

This example uses a 36-character UUID version 4 string. The XSD checks length, while the server enforces the exact format and occurrence count. If the system uses another ID format, both the contract and validation rules must be updated in agreement.

### 2.2. Declaring Headers in a Contract-First WSDL

Separate the header from the payload as a distinct `wsdl:part`. The snippet below illustrates the **relevant parts** of WSDL 1.1, assuming prefixes `wsdl`, `soap`, `tns`, `ord`, and `meta` are declared and the schemas are imported:

```xml
<wsdl:message name="GetOrderInput">
  <wsdl:part name="parameters" element="ord:GetOrderRequest"/>
  <wsdl:part name="correlation" element="meta:CorrelationId"/>
</wsdl:message>
<wsdl:message name="GetOrderOutput">
  <wsdl:part name="parameters" element="ord:GetOrderResponse"/>
  <wsdl:part name="correlation" element="meta:CorrelationId"/>
</wsdl:message>

<!-- Inside wsdl:binding/wsdl:operation for GetOrder -->
<wsdl:operation name="GetOrder">
  <soap:operation soapAction="urn:demo:order:v1:GetOrder"/>
  <wsdl:input>
    <soap:body use="literal" parts="parameters"/>
    <soap:header message="tns:GetOrderInput"
                 part="correlation" use="literal"/>
  </wsdl:input>
  <wsdl:output>
    <soap:body use="literal" parts="parameters"/>
    <soap:header message="tns:GetOrderOutput"
                 part="correlation" use="literal"/>
  </wsdl:output>
</wsdl:operation>
```

Declare the same for `CancelOrder`. In `wsdl:portType`, each operation uses its corresponding message pair. The WSDL must also specify the SOAP 1.1 binding, service address, and `document/literal` style.

**Contract-first note:** `DefaultWsdl11Definition` typically generates a WSDL from payload schemas, but does not automatically infer custom `soap:header` bindings like the one above. If the header is a mandatory part of the contract for integrating systems, publish a **static WSDL with the header declared** (or customize WSDL generation) and verify the actual WSDL document downloaded by clients.

### 2.3. Sample SOAP Request and Response

A SOAP 1.1 request over HTTP carries `Content-Type: text/xml; charset=utf-8` and, per the WSDL binding, `SOAPAction: "urn:demo:order:v1:GetOrder"`:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:demo:order:v1"
    xmlns:meta="urn:demo:soap:meta:v1">
  <soapenv:Header>
    <meta:CorrelationId>123e4567-e89b-42d3-a456-426614174000</meta:CorrelationId>
  </soapenv:Header>
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

Successful response:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:demo:order:v1"
    xmlns:meta="urn:demo:soap:meta:v1">
  <soapenv:Header>
    <meta:CorrelationId>123e4567-e89b-42d3-a456-426614174000</meta:CorrelationId>
  </soapenv:Header>
  <soapenv:Body>
    <ord:GetOrderResponse>
      <ord:orderId>ORD-1001</ord:orderId>
      <ord:status>FOUND</ord:status>
    </ord:GetOrderResponse>
  </soapenv:Body>
</soapenv:Envelope>
```

Because the header lives **outside** the SOAP Body, it neither alters the payload's QName nor forces technical fields into business JAXB classes.

## 3. Configuring Endpoints and Spring-WS Routing

Use Spring-WS with `@EnableWs`, `@Endpoint`, and `@PayloadRoot`. Assume the JAXB classes `GetOrderRequest`, `GetOrderResponse`, `CancelOrderRequest`, and `CancelOrderResponse` have been generated from the XSD (and JAXB marshalling is configured for Spring-WS). The business service `OrderService` is provided by the application.

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String ORDER_NS = "urn:demo:order:v1";
    private final OrderService orders;

    public OrderEndpoint(OrderService orders) {
        this.orders = orders;
    }

    @PayloadRoot(namespace = ORDER_NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(@RequestPayload GetOrderRequest request) {
        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus(orders.findStatus(request.getOrderId()));
        return response;
    }

    @PayloadRoot(namespace = ORDER_NS, localPart = "CancelOrderRequest")
    @ResponsePayload
    public CancelOrderResponse cancelOrder(
            @RequestPayload CancelOrderRequest request) {
        CancelOrderResponse response = new CancelOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setAccepted(orders.cancel(request.getOrderId()));
        return response;
    }
}
```

How Spring-WS selects the method in this configuration:

| First SOAP Body QName | Method |
|---|---|
| `{urn:demo:order:v1}GetOrderRequest` | `OrderEndpoint#getOrder` |
| `{urn:demo:order:v1}CancelOrderRequest` | `OrderEndpoint#cancelOrder` |
| `{urn:demo:order:v2}GetOrderRequest` | Matches neither mapping above |
| `{urn:demo:order:v1}UnknownRequest` | Matches neither mapping above |

`@PayloadRoot` matches both namespace and local name. The XML prefix has no effect on this match. If `@SoapAction` or `@Action` (WS-Addressing) is also configured, Spring-WS registers corresponding endpoint mappings; the ordering/priority of mappings in the application governs cases where multiple mappings could match. Do not treat `SOAPAction` as an authentication mechanism or assume it always overrides the QName.

## 4. Attaching CorrelationId on the SOAP Client

`WebServiceTemplate` accepts a callback when marshalling a request. This example uses **Jakarta SAAJ** (compatible with Spring-WS 4.x on Java 17+) and JAXB classes generated from the XSD:

```java
import jakarta.xml.soap.SOAPEnvelope;
import jakarta.xml.soap.SOAPHeader;
import java.util.UUID;
import javax.xml.namespace.QName;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.saaj.SaajSoapMessage;

public final class OrderSoapClient {
    private static final String META_NS = "urn:demo:soap:meta:v1";
    private final WebServiceTemplate template;
    private final String serviceUri;

    public OrderSoapClient(WebServiceTemplate template, String serviceUri) {
        this.template = template;
        this.serviceUri = serviceUri;
    }

    public GetOrderResponse getOrder(String orderId) {
        GetOrderRequest request = new GetOrderRequest();
        request.setOrderId(orderId);

        // Generate one ID per incoming flow; it can be reused
        // when internal call chains belong to the same business transaction.
        String correlationId = UUID.randomUUID().toString();

        Object value = template.marshalSendAndReceive(
            serviceUri,
            request,
            message -> {
                SaajSoapMessage soap = (SaajSoapMessage) message;
                SOAPEnvelope envelope =
                    soap.getSaajMessage().getSOAPPart().getEnvelope();
                SOAPHeader header = envelope.getHeader();
                if (header == null) {
                    header = envelope.addHeader();
                }
                header.addHeaderElement(
                    new QName(META_NS, "CorrelationId", "meta"))
                    .addTextNode(correlationId);
                soap.setSoapAction("urn:demo:order:v1:GetOrder");
            }
        );
        return (GetOrderResponse) value;
    }
}
```

Ensure `WebServiceTemplate` is configured with a `Jaxb2Marshaller` having the right `contextPath` or `classesToBeBound` and uses `SaajSoapMessageFactory`. If the system uses another message factory, use the `SoapMessage`/`SoapHeader` and `Result` APIs instead of casting to SAAJ.

**Verifying the response on the client:** `marshalSendAndReceive` returns the JAXB object of the **payload** and does not return SOAP Headers directly. You need a `ClientInterceptor` reading `MessageContext.getResponse()` or an API that receives the full response message to verify the echoed correlation ID. Never conclude the server echoed the ID solely because payload unmarshalling succeeded.

## 5. Validating Headers, Logging, and Echoing on the Server

Use an `EndpointInterceptor` applied across routed endpoints. This example requires each request to contain **exactly one** `meta:CorrelationId` as a direct child of the SOAP Header, holding a valid UUID v4. Invalid requests return a SOAP Client/Sender Fault before invoking `OrderService`; valid requests are stored in `MessageContext` and MDC for logging.

```java
import jakarta.xml.soap.SOAPEnvelope;
import jakarta.xml.soap.SOAPHeader;
import java.util.Locale;
import java.util.regex.Pattern;
import javax.xml.namespace.QName;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.saaj.SaajSoapMessage;
import org.w3c.dom.Element;
import org.w3c.dom.Node;

@Component
public final class CorrelationInterceptor implements EndpointInterceptor {
    private static final String META_NS = "urn:demo:soap:meta:v1";
    private static final QName CID =
        new QName(META_NS, "CorrelationId", "meta");
    private static final String KEY = "soap.correlationId";
    private static final Pattern UUID_V4 = Pattern.compile(
        "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}"
        + "-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}");

    @Override
    public boolean handleRequest(MessageContext context, Object endpoint)
            throws Exception {
        String id = extractId((SaajSoapMessage) context.getRequest());
        if (id == null) {
            ((SoapMessage) context.getResponse()).getSoapBody()
                .addClientOrSenderFault(
                    "Missing, duplicate or invalid CorrelationId",
                    Locale.ENGLISH);
            return false;
        }
        context.setProperty(KEY, id);
        MDC.put("correlationId", id);
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext context, Object endpoint)
            throws Exception {
        echoId(context);
        return true;
    }

    @Override
    public boolean handleFault(MessageContext context, Object endpoint)
            throws Exception {
        echoId(context);
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        MDC.remove("correlationId");
    }

    private static String extractId(SaajSoapMessage soap) throws Exception {
        SOAPHeader header = soap.getSaajMessage().getSOAPHeader();
        if (header == null) return null;

        int count = 0;
        String value = null;
        // Inspect direct children only; avoid arbitrary deep searches.
        for (Node node = header.getFirstChild(); node != null;
             node = node.getNextSibling()) {
            if (node instanceof Element element
                    && META_NS.equals(element.getNamespaceURI())
                    && "CorrelationId".equals(element.getLocalName())) {
                count++;
                value = element.getTextContent();
            }
        }
        if (count != 1 || value == null) return null;
        String normalized = value.trim();
        return UUID_V4.matcher(normalized).matches() ? normalized : null;
    }

    private static void echoId(MessageContext context) throws Exception {
        String id = (String) context.getProperty(KEY);
        if (id == null || !context.hasResponse()) return;

        SaajSoapMessage response = (SaajSoapMessage) context.getResponse();
        SOAPEnvelope envelope =
            response.getSaajMessage().getSOAPPart().getEnvelope();
        SOAPHeader header = envelope.getHeader();
        if (header == null) {
            header = envelope.addHeader();
        }
        header.addHeaderElement(CID).addTextNode(id);
    }
}
```

Register the interceptor for endpoints when using `@EnableWs`:

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
@EnableWs
public class SoapEndpointConfig implements WsConfigurer {
    private final CorrelationInterceptor correlationInterceptor;

    public SoapEndpointConfig(CorrelationInterceptor interceptor) {
        this.correlationInterceptor = interceptor;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(correlationInterceptor);
    }
}
```

Key behaviors in this implementation:

- **Short-circuiting business logic on invalid headers:** `handleRequest()` returns `false` after creating the SOAP Fault. Endpoints are not invoked. Faults created directly by this interceptor do not require a correlation ID because the incoming ID was rejected.
- **Echoing on both normal responses and endpoint faults:** `handleResponse()` and `handleFault()` add the header to the response once the request has been accepted. Errors occurring before an endpoint is resolved may bypass this interceptor; covering those requires handling at the dispatcher or gateway layer.
- **Message type constraint:** this example intentionally uses `SaajSoapMessage`; when switching message factories, update header reading/writing accordingly.
- **MDC hygiene:** populate MDC only after the ID is validated and remove it in `afterCompletion()`. Prevent a previous request's ID from leaking to another request when threads are reused.
- **Strict QName matching:** compare namespace URI and local name; never match XML strings by prefix or search for `CorrelationId` inside arbitrary nested nodes.

In production systems, consider rejecting nested XML inside `CorrelationId`, enforcing full-message schema validation, and capping SOAP message sizes before XML parsing. The example uses `getTextContent()` for clarity; add a check that the header contains only a single text node when strict header rules are required.

## 6. Verifying Routing and Headers with MockWebServiceClient

With Spring-WS, `MockWebServiceClient` simulates a request flowing through the application's dispatcher and endpoint mappings, making it well suited for integration testing without opening an HTTP port. Add the `spring-ws-test` test dependency along with Spring Test/JUnit matching your project version.

### 6.1. Building a Request with Body and Header

`RequestCreator` receives a `WebServiceMessageFactory`, builds a message, and hands it to the dispatcher. This is the right mechanism for injecting headers into test requests:

```java
import jakarta.xml.soap.SOAPEnvelope;
import jakarta.xml.soap.SOAPHeader;
import javax.xml.namespace.QName;
import javax.xml.transform.TransformerFactory;
import org.springframework.ws.soap.saaj.SaajSoapMessage;
import org.springframework.ws.test.server.RequestCreator;
import org.springframework.xml.transform.StringSource;

private static RequestCreator request(
        String localName, String correlationId) {
    return factory -> {
        SaajSoapMessage soap =
            (SaajSoapMessage) factory.createWebServiceMessage();

        String xml = "<ord:" + localName
            + " xmlns:ord=\"urn:demo:order:v1\">"
            + "<ord:orderId>ORD-1001</ord:orderId>"
            + "</ord:" + localName + ">";

        TransformerFactory.newInstance().newTransformer()
            .transform(new StringSource(xml), soap.getPayloadResult());

        if (correlationId != null) {
            SOAPEnvelope envelope =
                soap.getSaajMessage().getSOAPPart().getEnvelope();
            SOAPHeader header = envelope.getHeader();
            if (header == null) header = envelope.addHeader();
            header.addHeaderElement(
                new QName("urn:demo:soap:meta:v1", "CorrelationId", "meta"))
                .addTextNode(correlationId);
        }
        return soap;
    };
}
```

`localName` in this helper is trusted, fixed test data. Never concatenate arbitrary user-supplied values into XML like this in production code.

### 6.2. Core Test Cases

Example using a Spring Test `ApplicationContext` configured with the endpoint, interceptor, and mock services:

```java
import static org.springframework.ws.test.server.ResponseMatchers.*;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;
import javax.xml.namespace.QName;

class OrderSoapContractTest {
    private static final String ID =
        "123e4567-e89b-42d3-a456-426614174000";
    @Autowired ApplicationContext applicationContext;
    private MockWebServiceClient client;

    @BeforeEach
    void setUp() {
        client = MockWebServiceClient.createClient(applicationContext);
    }

    @Test
    void getOrderGoesToGetEndpointAndEchoesHeader() {
        client.sendRequest(request("GetOrderRequest", ID))
            .andExpect(noFault())
            .andExpect(xpath(
                "/*[local-name()='GetOrderResponse']").exists())
            .andExpect(soapHeader(
                new QName("urn:demo:soap:meta:v1", "CorrelationId")));
    }

    @Test
    void cancelOrderGoesToCancelEndpoint() {
        client.sendRequest(request("CancelOrderRequest", ID))
            .andExpect(noFault())
            .andExpect(xpath(
                "/*[local-name()='CancelOrderResponse']").exists());
    }

    @Test
    void missingCorrelationIdIsRejectedBeforeBusinessLogic() {
        client.sendRequest(request("GetOrderRequest", null))
            .andExpect(clientOrSenderFault(
                "Missing, duplicate or invalid CorrelationId"));
    }
}
```

This snippet is a test skeleton; add the appropriate Spring Test annotation (`@SpringBootTest` or `@ContextConfiguration`), configure a mock `OrderService`, and include the `request()` helper in the test class. To verify the echoed header **value**, add a custom `ResponseMatcher` that reads the response `SaajSoapMessage` and compares the UUID against the request; `soapHeader(QName)` only proves the header exists, not its string content.

In addition to checking the response QName, verify interactions with the mocked service: `GetOrderRequest` must invoke only `orders.findStatus(...)` and never `orders.cancel(...)`; requests with missing headers must invoke neither. This confirms the **actual execution path**, avoiding situations where two endpoints accidentally return the same payload type.

### 6.3. Required Test Matrix

| # | Input | Expected Result |
|---|---|---|
| 1 | `GetOrderRequest`, valid UUID v4 | Lookup method runs; `GetOrderResponse`; response echoes exact ID |
| 2 | `CancelOrderRequest`, valid UUID v4 | Cancel method runs; `CancelOrderResponse`; response echoes exact ID |
| 3 | SOAP Body prefix changed from `ord` to `x` with same namespace | Still routes to the right endpoint |
| 4 | Same local name, Body namespace changed to `urn:demo:order:v2` | Does not misroute to v1 endpoint; responds per unmapped-endpoint configuration |
| 5 | `CorrelationId` header absent, empty, wrong namespace, or not a UUID v4 | SOAP Client/Sender Fault; business logic not invoked |
| 6 | Two `meta:CorrelationId` elements in the same SOAP Header | SOAP Client/Sender Fault; business logic not invoked |
| 7 | `SOAPAction` declares operation A while Body QName is operation B | Verify actual behavior of your mapping configuration; do not assume SOAPAction always wins |
| 8 | Endpoint throws a business exception mapped to a SOAP Fault | Fault with expected code; valid ID is echoed if the interceptor handles faults |
| 9 | Header with right namespace but different prefix | Valid header is still accepted |
| 10 | Incompatible SOAP version, WSDL `soap:header`, or `mustUnderstand` policy | Record the specific compatibility error and fix the contract or client |

Test cases 4 and 7 with **the full production endpoint mapping configuration**. When no endpoint matches, Spring-WS may raise a dispatcher error or produce a fault depending on the configured handlers and HTTP layer; never assume every application returns the exact same SOAP Fault shape.

### 6.4. Manual Verification over HTTP

Save a sample XML request as `get-order.xml` and send it to the SOAP 1.1 endpoint with an HTTP client:

```bash
curl --fail-with-body -sS -X POST http://localhost:8080/ws \
  -H 'Content-Type: text/xml; charset=utf-8' \
  -H 'SOAPAction: "urn:demo:order:v1:GetOrder"' \
  --data-binary @get-order.xml
```

Verify all three pieces of evidence: (1) QName of the response Body, (2) `CorrelationId` value in the SOAP Header, and (3) server logs showing the same ID and operation. When testing faults, omit `--fail-with-body` if you do not want the CLI tool to treat HTTP 500 as a command failure, then inspect the actual SOAP Fault.

## 7. Operational and Security Rules

**Tracing:** emit structured logs with fields like `correlationId`, `operationQName`, `result`, and `durationMs`. Propagate the correlation ID across services via the SOAP Header per the agreed policy. If a gateway issues IDs, avoid overwriting a valid ID mid-flight without good reason; when generating a new ID, log its link to the upstream ID.

**Trustworthiness:** a client-supplied correlation ID can be forged. Enforce limits on length, format, count, and allowed characters before logging or putting it into MDC. Never use a correlation ID for authorization, caller authentication, or replay protection. Protect transport with TLS; if message-level tamper resistance is required, define a WS-Security policy and sign the necessary headers (including the correlation header when appropriate), and verify signatures on the server.

**Compatibility:** if `soapenv:mustUnderstand="1"` is set on a custom header, every SOAP node acting in that role must understand and process it per specification, or else it may return a `MustUnderstand` Fault. Enable it only when both parties have agreed and tested it. Verify SOAP 1.1 vs. 1.2 separately: Envelope namespaces, content types, and action/fault representations differ.

**Performance and XML safety:** configure message size limits, protect parsers against XML External Entity (XXE)/entity expansion attacks, and validate schemas at trust boundaries. Never log full SOAP Envelopes containing personal data, passwords, tokens, or certificates; mask sensitive fields per system policy.

**Common issues:**

| Symptom | Possible Cause | How to Diagnose |
|---|---|---|
| `No endpoint mapping` | Wrong Body namespace/local name; endpoint not discovered | Print actual QName and check `@Endpoint`, `@PayloadRoot`, and component scan |
| Right endpoint runs but correlation log is missing | Interceptor not registered, header read error, MDC cleared too early | Check `WsConfigurer` and logs in `handleRequest` |
| Right payload returned but response header missing | Not added in `handleResponse`; fault generated before mapping; client reads payload only | Inspect raw SOAP Envelope; trace the fault path |
| SOAP Fault when `mustUnderstand` is enabled | Receiver does not understand the header or role/actor mismatches | Compare WSDL, header policy, and Fault details |
| Client adds header but server does not see it | Wrong namespace, sent as HTTP header instead of SOAP Header, gateway stripped header | Diff raw XML before and after the gateway |
| Test checks header presence but misses wrong value | Only using `soapHeader(QName)` matcher | Add a matcher comparing the correlation ID value |
| `SOAPAction` and Body specify different operations | Multiple mappings exist or action contract is inconsistent | Check `EndpointMapping` order and negative tests for each action |

## 8. Completion Exercise and Acceptance Criteria

1. From the XSD, generate JAXB request/response classes; declare the header XSD and include `soap:header` on both request and response in a contract-first WSDL.
2. Create two operations on the same SOAP endpoint; send lookup and cancellation requests via `WebServiceTemplate` with a UUID v4 in the SOAP Header.
3. Register `CorrelationInterceptor` to validate the header once, return a SOAP Fault for invalid headers, populate MDC, and echo the ID on valid responses.
4. Write tests covering the table in section 6.3, verifying both the echoed ID **value** and **which service method was invoked**, not just HTTP status codes.
5. Capture sample logs carrying the same correlation ID across the client, endpoint, and an internal service; observe a SOAP Fault case and confirm MDC is cleared after the request completes.

The exercise meets acceptance criteria when: the WSDL/XSD contract reflects the header on the wire; routing works independently and accurately by Body QName; every valid request is linked to its response by the same correlation ID; requests with invalid headers are blocked before business logic; and tests demonstrate both success and fault flows.

### Reference Documentation

- Spring Web Services Reference (sections on `@Endpoint`, endpoint mapping, `EndpointInterceptor`, `WebServiceTemplate`, and testing): https://docs.spring.io/spring-ws/docs/4.1.3/reference/html/
- Javadoc `WsConfigurer`: https://docs.spring.io/spring-ws/docs/4.0.x/api/org/springframework/ws/config/annotation/WsConfigurer.html
- Javadoc `MessageContext` and `EndpointInterceptor`: https://docs.spring.io/spring-ws/docs/4.0.17/api/org/springframework/ws/server/EndpointInterceptor.html
- Javadoc `MockWebServiceClient` and `ResponseMatchers`: https://docs.spring.io/spring-ws/docs/4.0.9/api/org/springframework/ws/test/server/MockWebServiceClient.html
