# Reading Additional Parameters from Headers or MessageContext

In a SOAP service, primary business parameters normally live inside the **SOAP Body**: order IDs, item lists, quantities, or lookup criteria. Yet an endpoint sometimes also needs **supplementary metadata** such as a tracing `correlationId`, caller `clientId`, preferred locale, sender metadata, or data supporting security checks. Not everything belongs in the SOAP Body's XSD. Spring Web Services (Spring-WS) lets you read **SOAP Headers**, accept **`MessageContext`** directly in an endpoint method, and—when genuinely required—access HTTP transport metadata.

This lesson belongs to the **Endpoint Construction** chapter of the **SPRING_WEB_SERVICES** module. The goal is building *contract-first* SOAP services with interoperable XSD/WSDL, JAXB, endpoints, and SOAP clients while handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise integration constraints. This lesson focuses on **choosing the right metadata source without blurring responsibilities across Body, SOAP Header, HTTP Header, and `MessageContext`**.

The examples use Jakarta-era Spring-WS (matching Spring Framework 6 / Spring-WS 4), SOAP 1.1, document/literal. QNames, URIs, and sample values are illustrative; real applications must follow the agreed WSDL/XSD contract and integration specifications.

## 1. Four Places That Can Carry Information About a Request

An HTTP request carrying a SOAP message can simultaneously contain:

```text
HTTP POST /ws
├── HTTP headers
│   ├── Content-Type: text/xml; charset=utf-8
│   ├── SOAPAction: "urn:example:orders:GetOrder"
│   └── X-Correlation-ID: 2dd0-req-10  (if defined by the system)
└── HTTP body = SOAP Envelope
    ├── SOAP Header
    │   └── m:RequestContext
    │       ├── m:correlationId
    │       └── m:clientId
    └── SOAP Body
        └── o:GetOrderRequest
            └── o:orderId

Spring-WS runtime
└── MessageContext
    ├── request: WebServiceMessage
    ├── response: WebServiceMessage (once created)
    └── per-exchange processing properties
```

| Source | Nature | When to Use |
| --- | --- | --- |
| **SOAP Body** | Business XML payload described by XSD/WSDL | Core operation data, e.g., `orderId` |
| **SOAP Header** | XML element inside `Envelope/Header`, having a QName and optional `mustUnderstand` | SOAP-message-level metadata carried across transports per contract |
| **HTTP Header** | HTTP request/response header, **outside the SOAP Envelope** | Transport/gateway metadata such as HTTP tracing, media type, action |
| **`MessageContext`** | Spring-WS server/client processing context object | Accessing request/response messages, sharing internal properties across processing components |

**A property in `MessageContext` does not automatically become a SOAP Header or HTTP Header.** Conversely, a client-supplied header never becomes trusted data merely because it is named `clientId` or `userId`. To use a SOAP Header value in business logic, the application must **read, validate, and map** that value properly.

### 1.1. A SOAP Header Is Not an HTTP Header

SOAP 1.1 example:

```xml
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:o="https://example.org/orders/v1"
            xmlns:m="https://example.org/orders/meta/v1">
    <s:Header>
        <m:RequestContext>
            <m:correlationId>req-2026-1001</m:correlationId>
            <m:clientId>warehouse-app</m:clientId>
        </m:RequestContext>
    </s:Header>
    <s:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </s:Body>
</s:Envelope>
```

Here, `m:RequestContext` is a **SOAP Header element**; `o:GetOrderRequest` is the **SOAP Body payload**. Prefixes `m` and `o` are just aliases; the contract relies on **namespace URI + local name**, e.g., `{https://example.org/orders/meta/v1}RequestContext`.

An HTTP header such as `X-Correlation-ID: req-2026-1001` does not appear in the XML above. If the server accepts both sources, define **precedence, trust, and conflict behavior** explicitly rather than silently mixing them.

## 2. How Headers and `MessageContext` Flow in Spring-WS

```mermaid
flowchart TD
    A["HTTP SOAP request"] --> T["HTTP transport / MessageDispatcherServlet"]
    T --> F["WebServiceMessageFactory: SoapMessage"]
    F --> C["MessageContext: request/response"]
    C --> I["EndpointInterceptor / WS-Security / XSD validation"]
    I --> M["Endpoint mapping by PayloadRoot"]
    M --> R["Method argument resolvers"]
    R --> B["RequestPayload: SOAP Body"]
    R --> H["SoapHeader: SOAP Header element"]
    R --> P["MessageContext: message + properties"]
    B --> E["@Endpoint business method"]
    H --> E
    P --> E
    E --> O["ResponsePayload / SOAP Fault"]
```

This diagram is conceptual and does not impose a rigid internal order across all interceptors and argument resolvers. Steps like WS-Security signature verification, schema validation, and exception resolution depend on configuration. Crucially, the **SOAP message has already been parsed** before the endpoint extracts headers or payloads.

Related APIs:

| API | Spring-WS Package | Role |
| --- | --- | --- |
| `@Endpoint` | `org.springframework.ws.server.endpoint.annotation` | Marks a SOAP handler bean |
| `@PayloadRoot` | `org.springframework.ws.server.endpoint.annotation` | Selects method by **Body payload root** QName |
| `@RequestPayload` | `org.springframework.ws.server.endpoint.annotation` | Binds XML payload to a method parameter |
| `@ResponsePayload` | `org.springframework.ws.server.endpoint.annotation` | Binds return value to the XML response payload |
| `@SoapHeader` | `org.springframework.ws.soap.server.endpoint.annotation` | Instructs Spring-WS to fetch a SOAP Header by QName |
| `SoapHeaderElement` | `org.springframework.ws.soap` | Represents a single SOAP header element |
| `MessageContext` | `org.springframework.ws.context` | Accesses request/response messages and processing properties |
| `SoapMessage` | `org.springframework.ws.soap` | Represents a SOAP message; accesses Header/Body/Action |

Never confuse Spring-WS `@SoapHeader` with Spring MVC `@RequestHeader`. `@RequestHeader` reads **HTTP headers** in an MVC controller; it is not how you read `<s:Header>` XML in a Spring-WS `@Endpoint` method.

## 3. Designing Metadata Contract-First: XSD and WSDL

When supplementary information is part of the **SOAP contract between partners**, define the header's QName and structure in XSD, and specify how it binds to operations in WSDL if using WSDL 1.1.

### 3.1. XSD for the SOAP Body

Sample `orders.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/orders/v1"
           elementFormDefault="qualified">
    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

### 3.2. XSD for the SOAP Header

Sample `order-meta.xsd` with its **own namespace**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/orders/meta/v1"
           elementFormDefault="qualified">
    <xs:element name="RequestContext">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="correlationId" type="xs:string"/>
                <xs:element name="clientId" type="xs:string"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Separating namespaces is optional, yet it lets metadata evolve independently of business payload versions. Apply controlled versioning whenever both sides rely on the header QName and its fields.

### 3.3. Declaring `soap:header` in WSDL 1.1

Illustrative WSDL fragments (within a WSDL document carrying the remaining valid namespaces and elements):

```xml
<!-- xmlns:tns="https://example.org/orders/wsdl/v1"
     xmlns:o="https://example.org/orders/v1"
     xmlns:m="https://example.org/orders/meta/v1"
     xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/" -->

<wsdl:message name="GetOrderInput">
    <wsdl:part name="parameters" element="o:GetOrderRequest"/>
</wsdl:message>
<wsdl:message name="GetOrderOutput">
    <wsdl:part name="parameters" element="o:GetOrderResponse"/>
</wsdl:message>
<wsdl:message name="RequestContextHeaderMessage">
    <wsdl:part name="context" element="m:RequestContext"/>
</wsdl:message>

<wsdl:binding name="OrdersSoap11Binding" type="tns:OrdersPortType">
    <soap:binding style="document"
                  transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
        <soap:operation soapAction="urn:example:orders:GetOrder"/>
        <wsdl:input>
            <soap:body use="literal"/>
            <soap:header
                message="tns:RequestContextHeaderMessage"
                part="context"
                use="literal"/>
        </wsdl:input>
        <wsdl:output>
            <soap:body use="literal"/>
        </wsdl:output>
    </wsdl:operation>
</wsdl:binding>
```

This example assumes `OrdersPortType` defines `GetOrder` and both XSDs are imported in `wsdl:types`. It is a **binding illustration fragment**, not a standalone WSDL. Meaning:

- `wsdl:message` defines **Body input/output** and a separate **header message**.
- `soap:header` inside `wsdl:input` binds header message part `context` to the SOAP call.
- `soap:body use="literal"` continues describing the Body per XSD, without turning `RequestContext` into a field of `GetOrderRequest`.
- `soap:operation soapAction` is protocol metadata (for SOAP 1.1 over HTTP), **not a SOAP Header element**.
- `soap:header` alone does not verify `clientId` or digital signatures. Mandatory header rules, formatting, and security must be specified and tested across the full contract and policy.

A WSDL generated from XSD using standard conventions **will not automatically emit** custom `soap:header` bindings like this. For contracts with explicit headers, inspect the actual published WSDL or serve a static WSDL when exact binding control is required.

## 4. Reading a SOAP Header with `@SoapHeader`

Spring-WS provides `@SoapHeader` to bind an endpoint method parameter to a **SOAP Header element with a specific QName**.

### 4.1. Example Endpoint Reading a Single Header

Suppose `GetOrderRequest` and `GetOrderResponse` are generated from `orders.xsd`. To focus on the header, first read the element as `SoapHeaderElement`:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.server.endpoint.annotation.SoapHeader;

@Endpoint
public class OrdersEndpoint {
    private static final String ORDERS_NS =
            "https://example.org/orders/v1";

    @PayloadRoot(namespace = ORDERS_NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest body,
            @SoapHeader(
                "{https://example.org/orders/meta/v1}RequestContext")
            SoapHeaderElement headerElement) {

        // Header is supplied by QName, not as an HTTP header.
        javax.xml.transform.Source headerXml = headerElement.getSource();

        // In practice: unmarshal headerXml or validate against XSD,
        // then combine valid metadata with body.getOrderId().
        return loadOrder(body.getOrderId());
    }

    private GetOrderResponse loadOrder(String id) {
        // Simplified: invoke business service and build JAXB response.
        return new GetOrderResponse();
    }
}
```

`@SoapHeader` uses `{namespaceURI}localPart` QName syntax. Spring-WS locates headers by **QName**, so differing XML prefixes still match when URI and local name match. The header content can be read via `getSource()` for XML processing or JAXB unmarshalling.

`loadOrder` is merely a business placeholder; a real response must populate contract fields before returning. Production systems must also check header types, lengths, formats, and trustworthiness.

**Missing headers:** do not assume the resolver always passes `null` and lets processing continue normally. `@SoapHeader` parameter handling depends on the argument resolver and configuration. When a header is **optional**, or when you want a custom SOAP Fault when missing, reading via `MessageContext` (section 6) provides clearer control.

### 4.2. Mapping Header XML to a JAXB Object

For typed metadata, define or generate a JAXB class matching `order-meta.xsd`:

```java
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.xml.bind.annotation.XmlType;

@XmlRootElement(
    name = "RequestContext",
    namespace = "https://example.org/orders/meta/v1")
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(propOrder = {"correlationId", "clientId"})
public class RequestContext {

    @XmlElement(
        namespace = "https://example.org/orders/meta/v1",
        required = true)
    private String correlationId;

    @XmlElement(namespace = "https://example.org/orders/meta/v1")
    private String clientId;

    public RequestContext() { }

    public RequestContext(String correlationId, String clientId) {
        this.correlationId = correlationId;
        this.clientId = clientId;
    }

    public String getCorrelationId() { return correlationId; }
    public String getClientId() { return clientId; }
}
```

Sample JAXB/Spring OXM bean for the header:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class HeaderXmlConfiguration {

    @Bean
    public Jaxb2Marshaller requestContextMarshaller() {
        Jaxb2Marshaller jaxb = new Jaxb2Marshaller();
        jaxb.setClassesToBeBound(RequestContext.class);
        jaxb.setSchema(new ClassPathResource("xsd/order-meta.xsd"));
        jaxb.setSupportDtd(false);
        jaxb.setProcessExternalEntities(false);
        return jaxb;
    }
}
```

Receiving and unmarshalling:

```java
private RequestContext parseRequestContext(
        SoapHeaderElement element,
        Jaxb2Marshaller marshaller) {
    Object value = marshaller.unmarshal(element.getSource());
    if (value instanceof RequestContext context) {
        return context;
    }
    throw new InvalidHeaderException("Unexpected SOAP header root");
}
```

`InvalidHeaderException` is an illustrative business exception that must be defined and mapped appropriately. If generated JAXB code omits `@XmlRootElement`, unmarshalling may return `JAXBElement<RequestContext>`; handle it according to your actual `ObjectFactory`/JAXB binding rather than hard-casting. Configuring a schema on Spring OXM enables header validation during unmarshalling, though business rules and security policies still require separate checks.

**Important:** never use JAXB as a WS-Security signature verifier. Signatures must be verified by a dedicated security component before trusting security metadata.

## 5. Receiving `MessageContext` Directly in an Endpoint Method

`MessageContext` is Spring-WS's processing context. An endpoint method can accept it alongside the payload:

```java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.WebServiceMessage;

@Endpoint
public class ContextAwareOrdersEndpoint {
    private static final String NS = "https://example.org/orders/v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse get(
            @RequestPayload GetOrderRequest payload,
            MessageContext messageContext) {

        WebServiceMessage inbound = messageContext.getRequest();
        Object tracking = messageContext.getProperty("tracking.correlationId");

        // When a general header was not already handled by an interceptor:
        // inspect SOAP Headers via inbound as shown in the next section.
        return loadOrder(payload.getOrderId(), tracking);
    }

    private GetOrderResponse loadOrder(String id, Object tracking) {
        // Real service: check permissions, look up order, map response.
        return new GetOrderResponse();
    }
}
```

`MessageContext#getRequest()` returns a `WebServiceMessage`. Check/cast to `SoapMessage` when SOAP Header APIs are needed. `getProperty(...)` returns metadata previously stored by pipeline code (such as an interceptor)—it **does not automatically search for same-named fields in SOAP Headers or HTTP Headers**.

Commonly confused APIs:

| Component | Meaning |
| --- | --- |
| `messageContext.getRequest()` | Current inbound message, typically a `SoapMessage` in SOAP services |
| `messageContext.getResponse()` | Outbound message in context once created/managed |
| `messageContext.hasResponse()` | Indicates whether a response exists in the context |
| `messageContext.setProperty(key, value)` | Stores data shared across steps handling the same message |
| `messageContext.getProperty(key)` | Reads a previously set internal property |

Do not confuse Spring-WS `MessageContext` with another framework's `MessageContext` or with `jakarta.xml.soap.SOAPMessage`. This context is **not durable storage**: never use it to keep user sessions across requests, serve as a global cache, or replace a verified authentication context.

### 5.1. When Is `MessageContext` Better Than `@SoapHeader`?

Use `@SoapHeader` when a method needs **one header with a known QName**. Use `MessageContext` when you need to:

- Read an **optional header** and decide defaults or Faults yourself when missing.
- Inspect **multiple different headers**, or coordinate headers with interceptor-set properties.
- Access **both request and response** in a specialized processing flow.
- Read a property populated by an interceptor (normalized correlation ID, verified tenant info, policy check outcome).
- Decouple header parsing from business methods: let an interceptor handle parsing/validation upfront so the endpoint reads only verified properties.

Good practice keeps endpoints accepting **as few infrastructure parameters as possible**. Metadata reused across many endpoints should be handled centrally rather than having each method parse XML and validate independently.

## 6. Inspecting SOAP Headers via `MessageContext`

When a header is optional or requires custom policy handling, an endpoint or interceptor can unwrap `SoapMessage` and iterate over `SoapHeaderElement`s.

```java
import java.util.Iterator;
import java.util.Optional;
import javax.xml.namespace.QName;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public final class SoapHeaderLookup {
    private static final QName REQUEST_CONTEXT =
            new QName("https://example.org/orders/meta/v1",
                      "RequestContext");

    private SoapHeaderLookup() { }

    public static Optional<SoapHeaderElement> findRequestContext(
            MessageContext messageContext) {
        WebServiceMessage request = messageContext.getRequest();
        if (!(request instanceof SoapMessage soap)) {
            return Optional.empty();
        }

        SoapHeader header = soap.getSoapHeader();
        Iterator<SoapHeaderElement> items =
                header.examineAllHeaderElements();
        while (items.hasNext()) {
            SoapHeaderElement item = items.next();
            if (REQUEST_CONTEXT.equals(item.getName())) {
                return Optional.of(item);
            }
        }
        return Optional.empty();
    }
}
```

This snippet scans header elements for the **exact QName**. Calling code can consume the result:

```java
SoapHeaderElement element = SoapHeaderLookup
        .findRequestContext(messageContext)
        .orElseThrow(() -> new InvalidHeaderException(
                "Missing RequestContext SOAP header"));

RequestContext metadata =
        parseRequestContext(element, requestContextMarshaller);
```

These lines belong inside a method that already has the variables and helpers in scope; they are not a standalone Java file. This example handles **one specific header**. If the contract allows multiple headers with the same QName or specifies ordering/roles, define an explicit duplicate-handling policy instead of silently picking the first element and ignoring the rest.

When headers must be processed by SOAP node `actor`/`role`, calling `examineAllHeaderElements()` alone does not establish that every element is **targeted at the current node**. Respect SOAP processing and `mustUnderstand` rules; use actor/role-filtering methods with the right semantics when provided.

### 6.1. Validating and Normalizing Values

A client-supplied `correlationId` may be untrusted. Illustrative validation rule:

```java
public final class CorrelationIds {
    private CorrelationIds() { }

    public static String normalize(String value) {
        if (value == null || value.isBlank()) {
            throw new InvalidHeaderException("correlationId is required");
        }
        String id = value.trim();
        if (id.length() > 64 ||
                !id.matches("[A-Za-z0-9._:-]+")) {
            throw new InvalidHeaderException("Invalid correlationId");
        }
        return id;
    }
}
```

This character/length rule is **only an example**; base rules on your system contract. Bounding length prevents oversized headers from disrupting logging or tracing. Correlation IDs aid observability, yet **should never serve as sender authentication proof**.

## 7. Interceptor Storing Validated Metadata in `MessageContext`

When multiple endpoints need the same `correlationId`, an `EndpointInterceptor` can read and validate it once, then attach a property for endpoints to consume:

```java
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.SoapHeaderElement;

public class RequestContextInterceptor implements EndpointInterceptor {
    public static final String CORRELATION_ID_KEY =
            "tracking.correlationId";

    private final Jaxb2Marshaller headerMarshaller;

    public RequestContextInterceptor(Jaxb2Marshaller headerMarshaller) {
        this.headerMarshaller = headerMarshaller;
    }

    @Override
    public boolean handleRequest(MessageContext context, Object endpoint) {
        SoapHeaderElement header = SoapHeaderLookup
                .findRequestContext(context)
                .orElseThrow(() -> new InvalidHeaderException(
                        "Missing RequestContext"));

        Object value = headerMarshaller.unmarshal(header.getSource());
        if (!(value instanceof RequestContext requestContext)) {
            throw new InvalidHeaderException("Invalid header format");
        }

        String id = CorrelationIds.normalize(
                requestContext.getCorrelationId());
        context.setProperty(CORRELATION_ID_KEY, id);
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public boolean handleFault(MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        // Clean up any external resources; never retain state across requests.
    }
}
```

This uses the helpers from section 6 and assumes `InvalidHeaderException` and an exception resolver/handler are configured. In practice, account for missing headers, `JAXBElement<?>`, schema errors, duplicate headers, missing required fields, and SOAP Fault policies. Never build a custom interceptor to verify WS-Security signatures manually when Spring-WS/WSS4J already provides dedicated components.

**Registering the interceptor** in Spring-WS configuration:

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
@EnableWs
public class EndpointInterceptorsConfig implements WsConfigurer {

    private final RequestContextInterceptor contextInterceptor;

    public EndpointInterceptorsConfig(
            RequestContextInterceptor contextInterceptor) {
        this.contextInterceptor = contextInterceptor;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(contextInterceptor);
    }
}
```

Register `RequestContextInterceptor` as a bean in the same or another `@Configuration`, wired with the header `Jaxb2Marshaller`. `addInterceptors` only shows how to register an interceptor; in real applications, **the ordering** of signature verification, XSD validation, authorization, and metadata extraction interceptors must be deliberately designed and tested.

### 7.1. Endpoint Simply Reads the Normalized Property

```java
@PayloadRoot(
        namespace = "https://example.org/orders/v1",
        localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse handle(
        @RequestPayload GetOrderRequest request,
        MessageContext context) {
    String correlationId = (String)
            context.getProperty(
                    RequestContextInterceptor.CORRELATION_ID_KEY);

    if (correlationId == null) {
        throw new IllegalStateException(
                "Request metadata interceptor was not applied");
    }
    // Invoke business service and pass correlationId for logging/tracing.
    return orderService.getOrder(request.getOrderId(), correlationId);
}
```

This is an endpoint method fragment requiring an `@Endpoint` class, `orderService`, and mapping configuration. Its primary advantage is **reduced coupling**: the endpoint does not know how the SOAP Header was parsed and consumes only a validated value.

**Avoid generic property names like `"user"` or `"id"` where multiple interceptors might overwrite one another.** Use logically namespaced keys or constants, and document clearly which component owns writing and modifying each key.

## 8. Reading HTTP Headers When Metadata Genuinely Belongs to Transport

Some systems carry trace IDs in HTTP headers such as `X-Correlation-ID`, `traceparent`, or API Gateway-injected headers. These are **HTTP transport** metadata, not SOAP Headers.

In a servlet environment, Spring-WS can access the transport context:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.ws.transport.TransportContext;
import org.springframework.ws.transport.context.TransportContextHolder;
import org.springframework.ws.transport.http.HttpServletConnection;

public final class HttpRequestMetadata {

    private HttpRequestMetadata() { }

    public static String correlationIdFromHttp() {
        TransportContext transport =
                TransportContextHolder.getTransportContext();
        if (transport == null ||
                !(transport.getConnection()
                        instanceof HttpServletConnection connection)) {
            return null;
        }

        HttpServletRequest request =
                connection.getHttpServletRequest();
        return request.getHeader("X-Correlation-ID");
    }
}
```

This example assumes **servlet-based HTTP transport**. If SOAP requests arrive over JMS or another transport, `HttpServletConnection` may not exist; avoid hard-coupling endpoints to HTTP if multiple transports must be supported. Servlet classes in Spring Boot 3 use `jakarta.servlet.*`; older stacks may use `javax.servlet.*`.

**Trust boundary warning:** a raw client-supplied HTTP header can be forged. When a gateway is responsible for issuing IDs, the gateway must strip or overwrite external values and the app must trust only verified proxies. For user identity, rely on verified authentication/authorization results rather than trusting `X-User-ID` or `clientId` in a SOAP Header as an authenticated identity.

### 8.1. Do Not Misuse `MessageContext` to Read HTTP

`MessageContext` knows `WebServiceMessage` and processing properties, and does not provide a built-in `getHttpHeader("...")` API. When an application needs HTTP metadata, access the transport layer via the appropriate API or configure an interceptor/filter that writes **trusted data** into a property. Keeping endpoints independent of HTTP preserves multi-transport portability and simplifies unit tests.

### 8.2. Choosing a `correlationId` Source Consistently

Illustrative policy:

| Scenario | Recommended Behavior |
| --- | --- |
| Valid SOAP Header, HTTP header empty | Use the SOAP correlation ID if permitted by contract |
| Both present and identical | Record the single normalized value |
| Both present and different | Apply agreed precedence or reject—never pick arbitrarily |
| Both absent | If tracing permits, server generates an ID; if contract requires one, return an appropriate error |
| Header exceeds limits / contains invalid characters | Reject or sanitize per policy before logging |
| Header carries identity/tenant | Require authentication and authorization checks; never trust raw values |

In practice, standard distributed tracing headers may be used instead of a custom header, while preserving identical semantics and trust boundaries across client, gateway, and SOAP server.

## 9. Returning Additional SOAP Headers in the Response

If the contract requires the server to return `correlationId` so clients can correlate logs, you do not have to add that field to the Body. You can write a **response SOAP Header** element:

```xml
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:o="https://example.org/orders/v1"
            xmlns:m="https://example.org/orders/meta/v1">
    <s:Header>
        <m:ResponseContext>
            <m:correlationId>req-2026-1001</m:correlationId>
        </m:ResponseContext>
    </s:Header>
    <s:Body>
        <o:GetOrderResponse>
            <o:orderId>ORD-1001</o:orderId>
            <o:status>CONFIRMED</o:status>
        </o:GetOrderResponse>
    </s:Body>
</s:Envelope>
```

To do this, define `ResponseContext` in the XSD/binding/policy if part of the formal contract. The server should never emit arbitrary headers that strict parsers or client `mustUnderstand` rules could reject.

### 9.1. Accessing the Response via `MessageContext`

In an interceptor running while the response is being built, you can use:

```java
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapMessage;

public void addResponseHeader(
        MessageContext context,
        javax.xml.transform.Source responseContextSource)
        throws javax.xml.transform.TransformerException {

    if (!context.hasResponse()) {
        return; // Never assume every message requires a response.
    }
    WebServiceMessage outbound = context.getResponse();
    if (!(outbound instanceof SoapMessage soap)) {
        return;
    }

    SoapHeader header = soap.getSoapHeader();
    javax.xml.transform.Transformer transformer =
            javax.xml.transform.TransformerFactory
                    .newInstance().newTransformer();
    transformer.transform(responseContextSource, header.getResult());
}
```

`responseContextSource` here must be a **trusted XML header fragment** with the exact QName and schema structure. For dynamic data, prefer JAXB marshalling from a validated header class rather than XML string concatenation. When using `TransformerFactory` on untrusted XML, configure secure settings blocking external entities and external resources.

Depending on interceptor placement and response lifecycle, the response message may or may not exist yet; check availability and never assume one-way operations or transport errors always carry a SOAP response.

## 10. Client Sending Additional SOAP Headers

So partners receive `RequestContext`, a Spring-WS client can add headers inside a `WebServiceMessageCallback` while `WebServiceTemplate` builds the outbound SOAP message.

### 10.1. Client Using JAXB for Body and Header

Assumptions:

- `bodyMarshaller` is configured on `WebServiceTemplate` for `GetOrderRequest`/`GetOrderResponse`.
- `headerMarshaller` is the `Jaxb2Marshaller` for `RequestContext` from section 4.
- SOAP 1.1 endpoint and `SOAPAction` match the WSDL.

```java
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapMessage;

public class OrdersSoapClient {

    private final WebServiceTemplate template;
    private final Jaxb2Marshaller headerMarshaller;
    private final String endpointUri;

    public OrdersSoapClient(WebServiceTemplate template,
                            Jaxb2Marshaller headerMarshaller,
                            String endpointUri) {
        this.template = template;
        this.headerMarshaller = headerMarshaller;
        this.endpointUri = endpointUri;
    }

    public GetOrderResponse getOrder(
            String orderId, String correlationId) {
        GetOrderRequest body = new GetOrderRequest();
        body.setOrderId(orderId);

        RequestContext metadata =
                new RequestContext(correlationId, "warehouse-app");

        Object result = template.marshalSendAndReceive(
                endpointUri,
                body,
                message -> {
                    SoapMessage soap = (SoapMessage) message;
                    soap.setSoapAction("urn:example:orders:GetOrder");
                    headerMarshaller.marshal(
                            metadata,
                            soap.getSoapHeader().getResult());
                });

        return (GetOrderResponse) result;
    }
}
```

`SoapHeader#getResult()` lets you write header XML; here JAXB marshals the **root element `RequestContext`** directly into the Header. Do not pre-create a `SoapHeaderElement RequestContext` and then marshal another `RequestContext` inside it, if doing so introduces duplicate wrapper tags violating the schema.

`marshalSendAndReceive` coordinates Envelope creation, Body marshalling, executing the callback, and transport delivery. The callback can fail if the factory does not produce a `SoapMessage` or the header marshaller has the wrong QName; inspect the actual emitted XML in tests. When WS-Security is required, configure security interceptors separately and check header-building vs. signing order so signatures cover the required elements.

### 10.2. `SOAPAction` Is Different from a SOAP Header

In the example above, `soap.setSoapAction("urn:example:orders:GetOrder")` sets the **SOAP 1.1 over HTTP `SOAPAction` transport header**. It does not insert a `<SOAPAction>` element inside `<s:Header>`. In SOAP 1.2, actions are represented differently at the HTTP/media-type layer; adhere to the WSDL binding and message factory version.

### 10.3. Client Reading Response Headers

When responses return header metadata, use a callback/extractor reading `SoapMessage#getSoapHeader()` and unmarshalling the target QName. Plain `WebServiceTemplate.marshalSendAndReceive(...)` primarily returns **the Body payload object**; do not expect it to inject SOAP Headers as fields on `GetOrderResponse`.

If the application needs both Body and Headers, define an internal result type such as `OrderResultWithMetadata` and a dedicated callback/extractor matching the `WebServiceTemplate` API. Never alter the Body XSD merely to cram in metadata already designated for the SOAP Header.

## 11. `mustUnderstand`, `actor`/`role`, and Mandatory Headers

SOAP Headers carry key protocol processing rules—not merely arbitrary XML.

SOAP 1.1 example:

```xml
<s:Header xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
          xmlns:m="https://example.org/orders/meta/v1">
    <m:RequestContext s:mustUnderstand="1">
        <m:correlationId>req-2026-1001</m:correlationId>
    </m:RequestContext>
</s:Header>
```

In SOAP 1.1, `mustUnderstand="1"` indicates mandatory processing when the header targets the current SOAP node under SOAP processing rules. If a node receives a mandatory header that it **does not understand or cannot process semantically**, it must raise the appropriate SOAP error—typically a `MustUnderstand` SOAP Fault.

**Do not conflate three distinct concepts:**

1. **Header presence:** contract/policy dictates which elements must appear.
2. **`mustUnderstand`:** SOAP protocol requirement that the targeted node understand the header.
3. **Header validity and trustworthiness:** determined by XSD, validation logic, and appropriate security checks.

For instance, a header can be **present**, understood by the parser, and have no `mustUnderstand` yet still be rejected because `correlationId` fails format rules. Conversely, `mustUnderstand="1"` never makes a `clientId` an authenticated caller.

### 11.1. SOAP 1.1 `actor` and SOAP 1.2 `role`

SOAP 1.1 uses the `actor` attribute to designate a header's target node; SOAP 1.2 uses `role` and adds rules such as `relay`. A header intended for an intermediary is not necessarily processed by the final endpoint the same way as a header targeting the ultimate receiver.

For systems behind an ESB/API Gateway, clarify:

- Which node is responsible for processing the header?
- Which node must understand `mustUnderstand` headers?
- Is the header forwarded or consumed/stripped by the gateway?
- Which Header/Body parts are signed, and does forwarding preserve signatures?

Never blindly grab the first element in Header while ignoring `actor`/`role` or assuming every SOAP Header targets the business endpoint.

## 12. Security Boundary: Which Metadata Can Be Trusted?

SOAP Headers are convenient for metadata, yet remain **sender-controlled input** unless backed by reliable verification.

| Information | Can Be Read Directly from Header? | Condition Before Trusting |
| --- | --- | --- |
| `correlationId` | Yes, for logging/tracing | Validate format/size; never use as identity proof |
| `locale` | Possibly | Accept only allowlisted values with fallback |
| `clientId` | Can be read | Must match verified identity before authorization decisions |
| `tenantId` | Can be read | Verify tenant lies within the authenticated principal's scope |
| Token in WS-Security Header | Never manually parse and trust | Verify token/signature/timestamp via WS-Security interceptor |
| XML Signature | Never rely on JAXB unmarshalling | Verify via WSS4J/signing policy and proper truststore |
| Gateway-injected HTTP `X-User-ID` | Readable at transport | Trust only from authenticated proxies; strip forged client headers |

In Spring-WS, **`Wss4jSecurityInterceptor`** and compatible security components verify/apply WS-Security per policy. The security layer must validate signatures, tokens, timestamps, and certificates before identity claims are trusted. The endpoint's role is consuming **verified identity/claims** and enforcing business authorization, not verifying signatures manually by comparing raw XML fields.

For signed SOAP Headers, guard carefully against:

- **XML Signature wrapping:** never read a spoofed element merely because its QName matches the signed element; bind processing directly to verified references.
- **XML External Entity (XXE):** restrict DTDs/external entities when parsing untrusted headers, even when using JAXB.
- **Replay attacks:** when required by policy, verify timestamps, nonces, message IDs, and replay caches.
- **Tracing/logging:** never log passwords, security tokens, private keys, PII-bearing SOAP bodies, or full sensitive signatures.
- **TLS and certificates:** transport channel security, hostnames, and trust chains are a separate layer from WS-Security. A valid signature does not replace TLS requirements.

**Processing order must be explicit:** never use a client-supplied `tenantId` for data access before confirming the verified principal is authorized for that tenant.

## 13. Designing SOAP Faults for Header Errors

When a mandatory header is missing, schema-invalid, or violates policy, the endpoint may need to reject the call before business execution. Different failure origins lead to different responses:

| Error | Typical Detection Layer | Response Strategy to Consider |
| --- | --- | --- |
| Missing contract SOAP Header | Argument resolver/interceptor/endpoint | Client/request-side Fault per contract; skip business logic |
| Wrong `RequestContext` QName | Header resolver/validator | Reject, or apply default if header is optional |
| `correlationId` invalid length/characters | Metadata validation | SOAP Fault giving partners enough info to fix the request |
| Unrecognized `mustUnderstand` header | SOAP processing | `MustUnderstand` SOAP Fault matching SOAP version |
| Invalid WS-Security signature | Security interceptor | Security Fault/rejection per policy without leaking secrets |
| Client header lacks tenant access | Authorization layer | Deny access without leaking tenant data |
| JAXB header unmarshal failure | JAXB/OXM | Mapping or malformed-request error |
| Server XSD/schema load or config error | Infrastructure | Server-side fault and internal logs; do not blame client |

In Spring-WS, configure `SoapFaultMappingExceptionResolver` or `@SoapFault`/exception resolvers to map exceptions into Faults. In SOAP 1.1, distinguish `Client` vs. `Server` fault codes; SOAP 1.2 uses `Sender` and `Receiver`. Never hardcode one Fault code for every error before verifying SOAP version, contract, and processing order.

**Never emit raw stack traces, tokens, certificate DNs, filesystem paths, or signature contents inside Fault details.** Consumers need a stable error code and helpful summary, while internal diagnostics belong in controlled logs.

## 14. Testing Headers and `MessageContext`

A thorough test verifies **headers on the wire** and **how the endpoint uses metadata**. Unit-testing `getOrder()` alone with hand-built Java objects does not prove SOAP Headers are handled properly by resolvers or interceptors.

### 14.1. Testing SOAP Requests with Headers

With `MockWebServiceClient`, construct requests from SOAP XML payloads and attach headers via callbacks supported by Spring-WS Test:

```java
import static org.springframework.ws.test.server.RequestCreators.*;
import static org.springframework.ws.test.server.ResponseMatchers.*;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

// Assumes 'client' was created from a Spring-WS ApplicationContext
// with endpoints, marshallers, and interceptors registered.
StringSource requestPayload = new StringSource(
    "<o:GetOrderRequest xmlns:o='https://example.org/orders/v1'>" +
    "<o:orderId>ORD-1001</o:orderId>" +
    "</o:GetOrderRequest>");

client.sendRequest(withPayload(requestPayload))
      .andExpect(noFault());
```

The test above **exercises only the Body happy path**; it does not prove headers were sent. Add a callback building a `SoapMessage`/SOAP Header or use your Spring-WS Test version's request creator API, then assert interceptor/endpoint outcomes.

Illustrative callback reusable when building test or client request messages:

```java
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.client.core.WebServiceMessageCallback;
import org.springframework.ws.soap.SoapMessage;

WebServiceMessageCallback writeHeader = (WebServiceMessage message) -> {
    SoapMessage soap = (SoapMessage) message;
    headerMarshaller.marshal(
            new RequestContext("req-test-1001", "test-client"),
            soap.getSoapHeader().getResult());
};
```

In tests, `headerMarshaller` must be initialized and the callback must be **passed into the request/message creator**; merely declaring a callback variable will not make `client.sendRequest(withPayload(...))` execute it. Verify actual header QNames, namespaces, and XML content, not merely a Java `RequestContext` instance.

### 14.2. Required Test Matrix

| Test Case | Expectation |
| --- | --- |
| Valid SOAP Body, valid `RequestContext` SOAP Header | Endpoint receives both request and metadata accurately |
| Same QName with a different XML prefix | Header is still matched |
| Header with matching local name but **wrong namespace URI** | Fails QName match; handled per policy |
| Required header missing | Rejected or handled per agreed convention |
| Optional header missing | Applies default or server-generated value per policy |
| `correlationId` invalid length/format | Not logged raw; rejected or sanitized properly |
| Two `RequestContext` headers with duplicate QName | Handled per explicit duplicate policy, never silently arbitrary |
| HTTP and SOAP correlation IDs conflict | Applies configured precedence or returns expected error |
| Interceptor sets property in `MessageContext` | Endpoint reads the exact property for that request |
| Two concurrent requests with different IDs | Zero leakage of state/metadata between requests |
| Unhandled SOAP 1.1 `mustUnderstand="1"` | `MustUnderstand` SOAP Fault per node/policy |
| Header targeting a different `actor`/`role` | Processed or relayed strictly per SOAP node role |
| SOAP Header violates XSD `xs:sequence` | Caught by header schema validation when configured |
| Invalid WS-Security token/signature | Security interceptor rejects; endpoint never trusts metadata |
| Client attaches SOAP Header via JAXB | Wire XML has exact root QName with no extra wrapper |
| Server emits SOAP response header | Client extracts metadata per binding |
| Published WSDL includes `soap:header` | Partner codegen/clients understand the header contract |

### 14.3. Distinguishing Testing Levels

- **Header JAXB unit tests:** marshal/unmarshal `RequestContext` and validate against `order-meta.xsd`.
- **Endpoint tests:** verify `@SoapHeader` and `MessageContext` when the endpoint is dispatched.
- **Interceptor tests:** verify missing headers, malformed headers, properties, and interceptor ordering.
- **Client tests:** use `MockWebServiceServer` or message capture to verify outbound Headers/Bodies.
- **HTTP integration tests:** observe full SOAP XML, HTTP `SOAPAction`/`Content-Type`, proxy headers, TLS, and responses/Faults.
- **Security integration tests:** valid and invalid signatures/certificates, truststores, signed parts, timestamps, and tenant authorization.

Mocks do not replace real HTTP/TLS connectivity tests or signature verification under production WS-Security configs.

## 15. Troubleshooting Common Issues

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| `@SoapHeader` fails to bind element | Wrong QName, namespace URI, or element not in SOAP Header | Inspect raw SOAP Envelope; verify QName, not just prefix |
| Body unmarshals while header is missing | Client only marshals Body; callback omitted Header | Inspect outbound SOAP Envelope |
| Header is read yet JAXB cast fails | Generated class uses `JAXBElement` or different root | Inspect `@XmlRootElement`, `ObjectFactory`, unmarshal result type |
| `MessageContext#getProperty(...)` returns `null` | Interceptor did not run, key typo, or property unset | Check interceptor registration, ordering, and return value |
| `correlationId` mixes across two requests | Stored in singleton field or uncleaned `ThreadLocal` | Use per-message properties; eliminate mutable shared state |
| `HttpServletConnection` is absent | Non-servlet HTTP transport in use | Avoid hard-coding HTTP APIs across all endpoints |
| HTTP `X-Correlation-ID` differs from SOAP Header | Gateway rewrites or differing tracing conventions | Define explicit precedence and conflict policy |
| `MustUnderstand` SOAP Fault | Node failed to process a mandatory header targeting it | Check `role`/`actor`, interceptors, and bindings |
| XML parses yet header is contract-invalid | XSD validation disabled or validates Body only | Add dedicated Header validation |
| `clientId` header matches yet authorization fails | Identity unauthenticated or lacks tenant rights | Check WS-Security principal and authorization rules |
| WS-Security signature fails after adding header | XML altered after signing or signed parts mismatch | Inspect callback/interceptor order, policy, and canonicalization |
| Correct `SOAPAction` yet endpoint never runs | `@PayloadRoot` matches Body QName, not just HTTP `SOAPAction` | Check mapping, SOAP version, and endpoint adapter |

**Diagnostic workflow:** (1) capture the actual SOAP Envelope; (2) verify the header sits inside `<s:Header>` with the exact QName; (3) check interceptors/resolvers; (4) verify XSD, policy, and exception mappings; (5) only then inspect business logic. If the request fails parsing as a SOAP message due to Envelope/SOAP version errors, the failure occurs before the endpoint ever reads headers.

## 16. Self-Check Exercises

**Question 1.** A client sends `X-Correlation-ID` over HTTP without `m:RequestContext` in the SOAP Header. Can an `@SoapHeader` method parameter automatically read that HTTP header?

**Answer:** No. `@SoapHeader` binds a SOAP Header element by QName, not HTTP headers. Reading HTTP metadata requires transport APIs or an explicit adapter.

**Question 2.** The SOAP Header contains `<x:RequestContext xmlns:x="https://example.org/orders/meta/v1">`, and the annotation uses QName `{https://example.org/orders/meta/v1}RequestContext`. Do they match?

**Answer:** Yes. Prefix `x` does not determine the QName; namespace URI and local name do.

**Question 3.** Why place a normalized `correlationId` into `MessageContext` instead of having every endpoint unmarshal the SOAP Header itself?

**Answer:** It reuses validation logic, prevents inconsistent checks, keeps endpoints focused on business delegation, and scopes metadata per message. Still document which interceptor sets the property and its execution order.

**Question 4.** Does `MessageContext#setProperty("clientId", ...)` emit a `<clientId>` tag in the SOAP response?

**Answer:** No. Properties exist only inside Spring-WS's processing context; to send data to clients, write to the SOAP Header or Body per contract.

**Question 5.** Does a header with `mustUnderstand="1"` mean `clientId` is authenticated?

**Answer:** No. `mustUnderstand` is a SOAP rule requiring the target node to understand and process the header, not an authentication or signature verification mechanism.

**Question 6.** Can an XML Header that unmarshalled cleanly via JAXB be used immediately for tenant authorization?

**Answer:** It should not be. Authenticate the caller, verify signatures/tokens per policy, and check tenant permissions against the verified identity. JAXB merely maps XML to objects.

**Question 7.** When calling `WebServiceTemplate.marshalSendAndReceive(...)`, does the returned JAXB object automatically carry SOAP Headers?

**Answer:** Not by default. That API typically returns the unmarshalled Body object. Reading response headers requires a callback/extractor or accessing `SoapMessage`.

**Question 8.** Why avoid adding `RequestContext` into the Body XSD just because an endpoint wants `correlationId`?

**Answer:** Doing so alters the business payload contract and can break existing clients. When metadata belongs at the message layer and is already defined in a SOAP Header, use the header per contract; only place genuinely business-level fields in the Body.

**Question 9.** A header element has the right name yet sits inside the SOAP Body. Will `@SoapHeader` bind it as a Header?

**Answer:** No. Position within the Envelope is part of SOAP semantics. An element inside Body is payload/body content, not a SOAP Header block.

**Question 10.** Should you store the latest request's `correlationId` in a field on a singleton `@Endpoint` for other methods to reuse?

**Answer:** No. Singletons process concurrent requests; state will race and leak across calls. Use per-request `MessageContext` or properly scoped tracing contexts.

## Key Takeaways

- **SOAP Body holds business data; SOAP Header holds SOAP-layer XML metadata; HTTP Header holds transport metadata; `MessageContext` holds Spring-WS internal context.** Never conflate these four sources.
- **`@SoapHeader("{namespace}localPart")`** works well for a known mandatory header; **`MessageContext`** fits scanning headers, optional headers, or reading interceptor-provided properties.
- **`SoapHeaderElement#getSource()`** lets JAXB/OXM parse header XML, yet unmarshalling alone never verifies identity, signatures, or full contract rules.
- **Interceptors normalize metadata once** before endpoints consume it; `MessageContext` properties are never transmitted automatically to clients.
- **`mustUnderstand` and `actor`/`role` have specific SOAP protocol meanings.** They never replace schema validation, authorization, or WS-Security.
- **Test both requests and responses on the wire**: QNames, Headers/Bodies, WSDL `soap:header`, HTTP actions, SOAP Faults, certificates, and signatures to prevent cross-system integration bugs.
