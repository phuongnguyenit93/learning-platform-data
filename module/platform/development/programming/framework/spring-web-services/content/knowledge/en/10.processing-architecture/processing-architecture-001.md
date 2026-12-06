# Request Flow from Transport to Endpoint and Back to Response

## 1. Big Picture: Which Layers Does a SOAP Request Pass Through?

When building a **contract-first** SOAP service with **Spring Web Services (Spring-WS)**, we usually start from XSD/WSDL, generate the JAXB model, write an `@Endpoint`, and create a SOAP client. However, to diagnose errors and design a reliable enterprise integration, it is necessary to understand **where the request actually travels from the moment it reaches the network until the response is sent back**.

Example: an accounting system publishes the `GetInvoice` operation. A client sends a SOAP request containing invoice ID `INV-100` over HTTPS. Spring-WS receives the message, finds the endpoint based on the QName of the payload element, converts XML into data the method can process, executes business logic, creates a SOAP response or SOAP Fault, and sends it back over HTTP.

Key concepts:

- **Transport**: the mechanism carrying the message, typically HTTP/HTTPS; other transports require their own receiver/binding.
- **`WebServiceMessage`**: the message model at the Spring-WS layer, such as a SOAP message, decoupled from servlet details.
- **`MessageDispatcher`**: the central component dispatching messages to the appropriate endpoint.
- **`EndpointMapping`**: determines which endpoint to invoke from the request, for example by the QName of the payload root.
- **`EndpointInterceptor`**: inspects or processes before/after the endpoint, such as validation, logging, or security per configuration.
- **`EndpointAdapter`**: enables the dispatcher to invoke the endpoint via the appropriate mechanism, converting arguments and results.
- **`@Endpoint`**: the component implementing SOAP business logic in Spring-WS.
- **`MessageContext`**: the context holding the request message, response message (once created), and processing state.

**Learning objectives:** you will be able to trace both inbound and outbound flows, distinguish HTTP/SOAP/contract/business errors, explain where JAXB, interceptors, and Fault resolvers are configured, and write tests that properly observe each layer.

### 1.1. HTTP SOAP Processing Flow Diagram

```mermaid
flowchart TD
    C["SOAP client: WebServiceTemplate or another client"]
    T["HTTP(S) POST: headers + XML Envelope"]
    H["HTTP server / Servlet container"]
    S["MessageDispatcherServlet"]
    F["WebServiceMessageFactory: reads SOAP XML"]
    X["MessageContext: request / response"]
    D["MessageDispatcher"]
    M["EndpointMapping: @PayloadRoot / @SoapAction"]
    I["EndpointInterceptor(s): handleRequest"]
    A["EndpointAdapter: arguments / result"]
    E["@Endpoint: business logic"]
    R["Response payload or SOAP Fault"]
    O["HTTP response written to the connection"]

    C --> T --> H --> S --> F --> X --> D --> M --> I --> A --> E
    E --> R --> D --> S --> O --> C
```

This diagram simplifies many branches to show the main path. In reality:

1. `EndpointMapping` may fail to find an endpoint.
2. An interceptor may reject processing before the business method runs.
3. The XML may fail right at the parsing or JAXB binding layer.
4. The endpoint may throw an exception that is converted into a SOAP Fault by an exception resolver.
5. Responses and Faults may pass through **different interceptor callbacks**.
6. HTTP/TLS/proxy errors may occur **even before a `WebServiceMessage` exists**.

Therefore, a log line saying "request arrived at servlet" does not prove the request ever entered the Java endpoint.

### 1.2. Who Is Responsible for What?

| Layer | Typical Component | Role |
| --- | --- | --- |
| Network/transport | TCP, TLS, HTTP server, servlet container | Accepts connections, HTTPS, HTTP method/headers/body |
| HTTP adapter | `MessageDispatcherServlet` | Bridges HTTP request/response with Spring-WS message processing |
| SOAP message | `SaajSoapMessageFactory` or corresponding `WebServiceMessageFactory` | Creates/reads `WebServiceMessage`, handles SOAP structure |
| Dispatch | `MessageDispatcher` | Coordinates mapping, interceptors, adapters, and error handling |
| Endpoint selection | `PayloadRootAnnotationMethodEndpointMapping`, action-based mapping | Selects the endpoint matching the message |
| Cross-cutting | `EndpointInterceptor` | Validation, security, logging, and custom interception logic per configuration |
| Endpoint invocation | `DefaultMethodEndpointAdapter` with appropriate argument/return handlers | Invokes the method and maps request/response |
| Business | `@Endpoint` → service/domain/repository | Performs business operations |
| Fault handling | `EndpointExceptionResolver` and corresponding SOAP resolvers | Creates/customizes SOAP Faults when a handled error occurs |
| Response transport | Servlet/message connection | Serializes the SOAP response to the HTTP body |

## 2. Inbound Contract: XSD and WSDL Determine the Payload QName

In the `SPRING_WEB_SERVICES` module, contract-first means **defining the XML messages before writing the endpoint**. Suppose an XSD has namespace `urn:example:invoice:v1` and two global elements `GetInvoiceRequest` and `GetInvoiceResponse`.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:invoice:v1"
    targetNamespace="urn:example:invoice:v1"
    elementFormDefault="qualified">

    <xs:complexType name="GetInvoiceRequestType">
        <xs:sequence>
            <xs:element name="invoiceId" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="GetInvoiceResponseType">
        <xs:sequence>
            <xs:element name="invoiceId" type="xs:string"/>
            <xs:element name="status" type="xs:string"/>
            <xs:element name="amount" type="xs:decimal"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="GetInvoiceRequest"
                type="tns:GetInvoiceRequestType"/>
    <xs:element name="GetInvoiceResponse"
                type="tns:GetInvoiceResponseType"/>
</xs:schema>
```

Two important names for request-response processing:

```text
Request payload root:  {urn:example:invoice:v1}GetInvoiceRequest
Response payload root: {urn:example:invoice:v1}GetInvoiceResponse
```

A common document/literal WSDL 1.1 can use:

```xml
<wsdl:message name="GetInvoiceInput">
    <wsdl:part name="parameters"
               element="tns:GetInvoiceRequest"/>
</wsdl:message>
<wsdl:message name="GetInvoiceOutput">
    <wsdl:part name="parameters"
               element="tns:GetInvoiceResponse"/>
</wsdl:message>
```

This is an **illustrative WSDL snippet**, without full `definitions`, `types`, `portType`, `binding`, and `service`. When integrated into a complete WSDL, the `tns` prefix must point to `urn:example:invoice:v1`.

WSDL tells the client the **request/response elements** and binding. WSDL itself does not execute logic, create an `@Endpoint`, or automatically enable validation on the server. The runtime steps in this lesson occur when an actual request is sent into the application.

### 2.1. Element Name, Not Class Name

In XSD, `GetInvoiceRequestType` is the **complex type** name; `GetInvoiceRequest` is the **global element** name. Spring-WS can dispatch by the QName of the **payload root element**, not by the Java class name or the WSDL operation name.

For example, these two payloads have the same root QName:

```xml
<GetInvoiceRequest xmlns="urn:example:invoice:v1">
    <invoiceId>INV-100</invoiceId>
</GetInvoiceRequest>
```

```xml
<inv:GetInvoiceRequest xmlns:inv="urn:example:invoice:v1">
    <inv:invoiceId>INV-100</inv:invoiceId>
</inv:GetInvoiceRequest>
```

The `inv` prefix and the default namespace only differ in representation. If a request contains `<GetInvoiceRequest>` **without declaring a namespace**, the root is `{}GetInvoiceRequest` and will not match `@PayloadRoot(namespace = "urn:example:invoice:v1", ...)`.

## 3. First Leg: Transport Receives the HTTP Request

A SOAP 1.1 request sent over HTTP can look like this:

```http
POST /ws HTTP/1.1
Host: api.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:invoice:v1:GetInvoice"

<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:inv="urn:example:invoice:v1">
    <soap:Body>
        <inv:GetInvoiceRequest>
            <inv:invoiceId>INV-100</inv:invoiceId>
        </inv:GetInvoiceRequest>
    </soap:Body>
</soap:Envelope>
```

Analyzing from the outside in:

| Component | Role |
| --- | --- |
| `POST /ws` | HTTP method and path routed by the servlet container |
| `Host` | Target HTTP host, which may pass through a reverse proxy |
| `Content-Type: text/xml` | Typical media type for SOAP 1.1 over HTTP |
| `SOAPAction` | HTTP header per SOAP 1.1 binding, optionally used as routing metadata |
| `soap:Envelope` | SOAP 1.1 message structure |
| `soap:Body` | Container holding the business payload |
| `inv:GetInvoiceRequest` | Payload root element used to select a `@PayloadRoot` endpoint |

Important point: **HTTP headers are not SOAP Headers**. `SOAPAction` sits outside the XML, whereas `<soap:Header>` (if present) sits inside `Envelope`, containing XML header blocks such as application metadata or `wsse:Security`.

### 3.1. Errors That Can Block Requests Before Entering Spring-WS

- DNS, firewall, or TCP connection failure.
- TLS handshake failure due to hostname, certificate, or truststore.
- Reverse proxy rejecting the request due to authentication, body size, rate limit, or routing.
- HTTP method/path not matching servlet mapping.
- HTTP request body truncated, exceeding limits, or unreadable.

In these scenarios, **there may not be a `MessageContext` or a SOAP Fault**. A `401`, `403`, `404`, `413`, or gateway `502` error can be generated by the HTTP/proxy layer. Do not look for bugs inside `@Endpoint` when the request has not reached the servlet.

### 3.2. SOAP 1.1 and SOAP 1.2 Are Not Arbitrarily Interchangeable

| Characteristic | SOAP 1.1 over HTTP | SOAP 1.2 over HTTP |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Media type | Usually `text/xml` | `application/soap+xml` |
| Action | `SOAPAction` HTTP header | `action` parameter on media type when used |
| Fault | `faultcode`, `faultstring`, `detail` | `Code`, `Reason`, `Detail` |

The message and `WebServiceMessageFactory` must agree on the version. Simply changing the media type from SOAP 1.1 to `application/soap+xml` while keeping the old Envelope can cause a SOAP version or parsing error before endpoint invocation.

## 4. `MessageDispatcherServlet`: Bridging HTTP and Spring-WS

In a servlet-based application, `MessageDispatcherServlet` is the standard entry point for Spring-WS SOAP-over-HTTP. It relies on servlet mapping configuration to receive HTTP requests, works with a message factory, and passes messages into `MessageDispatcher` processing.

Java configuration example with Spring Boot:

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@EnableWs
@Configuration
public class SoapTransportConfiguration {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet> soapServlet(
            ApplicationContext applicationContext) {

        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();
        servlet.setApplicationContext(applicationContext);
        servlet.setTransformWsdlLocations(true);

        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
```

This example illustrates the servlet role and the `/ws/*` path. Running it in practice requires appropriate Spring-WS/Spring Boot dependencies, endpoints, JAXB mappings, and other beans chosen by the project.

### 4.1. SOAP Receiving URL Differs from WSDL Publishing URL

A deployment may expose:

```text
GET  /ws/invoices.wsdl    --> returns WSDL document if corresponding bean exists
POST /ws                  --> receives SOAP Envelope to execute operation
```

These two URLs **serve two different purposes**. The name `GetInvoice` does not automatically create an HTTP route `/ws/GetInvoice` like a REST controller. With document/literal SOAP, the operation is typically identified from the contract, action, and payload inside `Body`.

### 4.2. The Servlet Does Not Interpret Business Logic

`MessageDispatcherServlet` handles the transport layer and invokes the SOAP receiver; it **does not contain** logic to look up invoices or perform billing calculations. Business responsibility resides in `@Endpoint` and backing services.

This allows endpoints to focus on XML/SOAP data instead of manually reading `HttpServletRequest.getInputStream()`, parsing the Envelope, and constructing each HTTP header.

### 4.3. Servlet Differs from Spring MVC Controller

Spring-WS `@Endpoint` is not Spring MVC `@RestController`/`@RequestMapping`. Routing for `@Endpoint` relies on **Spring-WS endpoint mappings**, not MVC handler mappings for REST URLs.

If a project uses both REST and SOAP, they may have different servlets, handler mappings, and error response rules. Do not assume all exceptions go through the same `@ControllerAdvice` or the same JSON error handler.

## 5. From XML Bytes to `WebServiceMessage` and `MessageContext`

Once the HTTP body reaches Spring-WS, a **`WebServiceMessageFactory`** creates or reads the message according to the configured format. For SOAP, `SaajSoapMessageFactory` is a common choice based on SAAJ.

You can picture it as:

```text
HTTP request body bytes
         |
         v
WebServiceMessageFactory / SOAP parser
         |
         v
WebServiceMessage
  - SOAP Envelope
  - SOAP Header (if present)
  - SOAP Body and payload
         |
         v
MessageContext
  - request message
  - response message (when created/initialized)
  - state associated with the processing cycle
```

`WebServiceMessage` abstracts the message at the Spring-WS layer. `MessageContext` allows the dispatcher, interceptors, and endpoints to process the request/response within a shared context.

### 5.1. The Message Factory Can Detect Errors Before Endpoint Mapping

Example request:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <inv:GetInvoiceRequest>
            <inv:invoiceId>INV-100</inv:invoiceId>
        </inv:GetInvoiceRequest>
    </soap:Body>
</soap:Envelope>
```

The `inv` prefix has not been declared. This XML is namespace-invalid. The parser can fail **before `EndpointMapping` or `@Endpoint` is called**.

Similarly, a mismatched SOAP version, corrupted body, conflicting XML declaration/encoding, or oversized content can cause the request to be blocked at the message-reading stage.

**Error-analysis boundary:** the exact response (HTTP status, SOAP Fault, or transport error) depends on the SOAP version, message factory, and how Spring-WS/the servlet container handles the exception. Do not promise that every XML parse error will go to an endpoint's `SoapFaultMappingExceptionResolver`.

### 5.2. When Is the Response Created?

`MessageContext` provides access to the request message and allows creating/accessing the response within the same processing cycle. Depending on the API/message factory, the response may be created lazily when needed rather than necessarily being fully initialized as soon as the request enters the servlet.

When the endpoint returns data, the endpoint adapter/return-value handler writes XML into the response message; when an error is resolved by a fault resolver, a SOAP Fault is placed into the appropriate response. Afterward, the message is serialized back to the transport.

## 6. `MessageDispatcher`: Selecting an Endpoint Based on the Message

`MessageDispatcher` is the central component of Spring-WS, acting as the message-level dispatcher: determining the endpoint, applying interceptors, choosing an adapter to invoke the endpoint, and coordinating exception/response handling.

The **endpoint mapping** stage is where many "request never enters method" bugs begin.

### 6.1. Mapping by Payload Root QName

Example:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;

@Endpoint
public class InvoiceEndpoint {

    private static final String NS = "urn:example:invoice:v1";

    @PayloadRoot(namespace = NS, localPart = "GetInvoiceRequest")
    public Object getInvoice(/* parameters and response covered later */) {
        // ...
        return null;
    }
}
```

`@PayloadRoot` requires the payload root element to have the QName:

```text
{urn:example:invoice:v1}GetInvoiceRequest
```

`PayloadRootAnnotationMethodEndpointMapping` is a Spring-WS mapping that supports this annotation. The goal is to find the right **endpoint method** based on the payload QName, **not merely** based on the Java method name or HTTP URL.

The Java snippet above **illustrates mapping syntax**; the method does not yet implement business logic and cannot be used as a working endpoint.

### 6.2. Mapping by SOAPAction

Spring-WS also supports mapping based on SOAPAction, for example via the `@SoapAction` annotation:

```java
import org.springframework.ws.soap.server.endpoint.annotation.SoapAction;

@SoapAction("urn:example:invoice:v1:GetInvoice")
public Object getInvoice(/* ... */) {
    // ...
    return null;
}
```

This illustrates **another mapping option**. In a real system, SOAPAction-based mapping and QName-based mapping can be configured together, with priority/selection order depending on the Spring-WS configuration. Avoid declaring two endpoints competing for the same request without controlling mapping order.

In SOAP 1.1, SOAPAction resides in the HTTP header; it is **not identical** to the payload element nor is it the WSDL operation name. Two messages with the same SOAPAction can still have different payload QNames.

### 6.3. When Endpoint Mapping Fails

Common causes:

| Symptom | Why It Doesn't Match |
| --- | --- |
| `<GetInvoiceRequest>` without `xmlns` | Root belongs to empty namespace, does not match `NS` |
| `xmlns="urn:example:invoice:v2"` | v2 namespace differs from v1 |
| Client sends `GetInvoiceRequestType` as root | Type name is not the global element specified by the contract |
| Endpoint bean not scanned by Spring | `@Endpoint` is not present in the application context |
| Wrong annotation localPart | `GetInvoice` differs from `GetInvoiceRequest` |
| Incorrect SOAPAction | Can affect mapping if the server uses action-based routing |

If no endpoint is found, the dispatcher handles it with its own error mechanism; **do not assume** a business method or an interceptor attached to an unfound endpoint will be invoked.

### 6.4. Endpoint Mapping Differs from Endpoint Adapter

**Mapping chooses "who receives the request?"; the adapter answers "how do we invoke that endpoint?"**

```text
MessageDispatcher
  |
  +-- EndpointMapping --> identifies @Endpoint + method
  |
  +-- EndpointAdapter --> resolves arguments, invokes method,
                         handles return value
```

If mapping finds the method but no adapter supports the parameter types or annotations used, the request can still fail. Distinguish between errors finding the endpoint and errors converting XML/JAXB into Java parameters.

## 7. `EndpointInterceptor`: Inspecting and Intervening Around Invocation

In Spring-WS, a **server-side `EndpointInterceptor`** executes cross-cutting logic around message processing after the matching endpoint has been identified by the dispatcher mechanism.

Examples of needs:

- Validate payloads against XSD before reaching business logic.
- Verify WS-Security signatures/tokens using a dedicated interceptor.
- Attach correlation IDs and measure processing duration.
- Record technical metadata (avoiding logging sensitive content).
- Add/process SOAP Headers per the contract when appropriate.

An interceptor has the main callbacks:

| Callback | Typical Timing/Meaning |
| --- | --- |
| `handleRequest` | Before endpoint processing; can decide to continue or halt the chain |
| `handleResponse` | When a normal response exists, before response completion |
| `handleFault` | When the response is a SOAP Fault and goes through the fault-handling branch |
| `afterCompletion` | Cleanup/summary after the corresponding dispatch phase |

The order and which callbacks actually execute depend on the interceptor chain along with the request, fault, or exception branch. An error occurring **before an endpoint is identified** may not trigger any endpoint interceptor at all; therefore, interceptors are not a complete observation tool for every HTTP/XML error.

### 7.1. Example Interceptor Inspecting Metadata

The minimal snippet below only counts requests and reads metadata; in production, use an appropriate logging/tracing framework:

```java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

public class AuditInterceptor implements EndpointInterceptor {

    @Override
    public boolean handleRequest(
            MessageContext messageContext, Object endpoint) {
        // Can extract SOAP metadata for controlled correlation/logging.
        return true;  // Allows continuing to the next interceptor/endpoint.
    }

    @Override
    public boolean handleResponse(
            MessageContext messageContext, Object endpoint) {
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext messageContext, Object endpoint) {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext messageContext,
            Object endpoint,
            Exception ex) {
        // Clean up request-scoped resources if any.
    }
}
```

This is an **interface example**, without business logic or bean registration. If `handleRequest` returns `false`, the dispatcher stops executing subsequent steps in the chain; it **does not automatically mean** it creates an HTTP 403 or an appropriate SOAP Fault by default. The interceptor is responsible for creating a response/fault or coordinating with the error mechanism per design.

### 7.2. Where Does the Validation Interceptor Sit?

In a contract-first service, `PayloadValidatingInterceptor` can be configured to check request/response contents against XSD when needed. In the normal flow:

```text
EndpointMapping
    -> EndpointInterceptor.handleRequest
         -> XSD validation (if configured)
    -> EndpointAdapter
         -> JAXB unmarshalling
         -> @Endpoint
```

Never assume that **merely having an XSD or WSDL automatically enables runtime validation**. If unconfigured, the application may accept partially invalid contract data or only fail at the JAXB/business step.

### 7.3. Client Interceptor Is a Different Type

`ClientInterceptor` sits inside the `WebServiceTemplate` flow on the **service-calling side**, observing client-side requests/responses/faults. It is not a server `EndpointInterceptor` and does not prove the request reached the partner's `@Endpoint` method.

When tracing a request, be sure whether logs belong to the client or server to avoid misidentifying where a failure occurred.

## 8. `EndpointAdapter`: From SOAP Payload to Java Method

After the dispatcher locates an endpoint, a matching **`EndpointAdapter`** invokes the endpoint in a supported form. For Spring-WS annotated methods, `DefaultMethodEndpointAdapter` along with argument resolvers and return-value handlers play the primary role.

In our contract-first `GetInvoice` example, data can flow along this chain:

```text
SOAP Body XML
    |
    v
QName {urn:example:invoice:v1}GetInvoiceRequest
    |
EndpointMapping selects InvoiceEndpoint.getInvoice(...)
    |
EndpointAdapter resolves @RequestPayload
    |
JAXB unmarshalling (if JAXB mapping is used)
    |
GetInvoiceRequestType / JAXBElement<GetInvoiceRequestType>
    |
Invoke Java method
```

**Point to remember:** not every endpoint accepts JAXB types. Spring-WS supports multiple parameter/response types within the scope of registered argument resolvers and return-value handlers, such as XML `Source`/DOM or JAXB. The actual adapter and configuration determine which method signatures are valid.

### 8.1. An Endpoint Using a JAXB-Generated Model

Suppose XJC generated the following artifacts from the XSD in section 2:

```text
GetInvoiceRequestType
GetInvoiceResponseType
ObjectFactory.createGetInvoiceRequest(...)
ObjectFactory.createGetInvoiceResponse(...)
```

Suppose `ObjectFactory` returns `JAXBElement` for the two global elements. We can write:

```java
import jakarta.xml.bind.JAXBElement;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class InvoiceEndpoint {

    private static final String NS = "urn:example:invoice:v1";

    private final InvoiceService invoiceService;
    private final ObjectFactory objectFactory = new ObjectFactory();

    public InvoiceEndpoint(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetInvoiceRequest")
    @ResponsePayload
    public JAXBElement<GetInvoiceResponseType> getInvoice(
            @RequestPayload JAXBElement<GetInvoiceRequestType> root) {

        GetInvoiceRequestType request = root.getValue();
        InvoiceRecord invoice =
            invoiceService.findById(request.getInvoiceId());

        GetInvoiceResponseType response =
            new GetInvoiceResponseType();
        response.setInvoiceId(invoice.id());
        response.setStatus(invoice.status());
        response.setAmount(invoice.amount());

        return objectFactory.createGetInvoiceResponse(response);
    }
}
```

In this example:

- `InvoiceService` and `InvoiceRecord` are hypothetical application components, not built-in Spring-WS classes.
- `GetInvoiceRequestType`, `GetInvoiceResponseType`, and `ObjectFactory` come from JAXB binding; actual names depend on code generation.
- `InvoiceRecord.id()`, `status()`, and `amount()` are assumed methods on the application model.
- Running it for real requires a JAXB runtime, binding/endpoint adapter supporting `JAXBElement`, and corresponding configuration beans.

If the compiler generates classes annotated with `@XmlRootElement`, the method can accept/return the root class directly. **Do not force every project to use `JAXBElement`**: inspect the generated classes and test marshalling/unmarshalling against the XSD.

### 8.2. Role of Annotations on the Method

| Annotation | Responsibility |
| --- | --- |
| `@Endpoint` | Declares the bean as a Spring-WS endpoint, not a REST controller |
| `@PayloadRoot(namespace, localPart)` | Selects the method for the payload root QName |
| `@RequestPayload` | Marks the parameter populated from the SOAP request payload |
| `@ResponsePayload` | Marks the return value written into the SOAP response payload |

A method with `@RequestPayload` **is not automatically discovered** if a suitable endpoint mapping is missing. Similarly, returning a Java object **does not automatically produce the right XML root** if the JAXB binding does not know which QName to write.

### 8.3. When JAXB Unmarshalling Fails

Suppose the XSD specifies:

```xml
<xs:sequence>
    <xs:element name="invoiceId" type="xs:string"/>
</xs:sequence>
```

If the client sends the right root but a child element has the wrong namespace or the JAXB runtime does not recognize the data type, the error can occur **at the method argument resolution step**, before the body of `getInvoice(...)` runs.

That is why a log saying "endpoint was mapped" still **does not prove** the business service executed.

Executing JAXB mapping is also **not by default equivalent to full XSD validation**. To enforce constraints such as `minOccurs`, `xs:sequence`, and `xs:restriction` strictly per the contract, enable schema validation where appropriate.

## 9. From Business Result to SOAP Response

When `getInvoice(...)` returns successfully:

1. The `EndpointAdapter`/return-value handler receives the Java result.
2. The XML binding component (e.g., JAXB) converts the object into an XML payload.
3. The payload is placed into the `SOAP Body` of the response message.
4. Matching interceptors can process the response.
5. The dispatcher completes, and the transport component writes the SOAP message to the HTTP response.

Payload example:

```xml
<GetInvoiceResponse xmlns="urn:example:invoice:v1">
    <invoiceId>INV-100</invoiceId>
    <status>PAID</status>
    <amount>1250.50</amount>
</GetInvoiceResponse>
```

In SOAP 1.1, it resides inside the Envelope:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:inv="urn:example:invoice:v1">
    <soap:Body>
        <inv:GetInvoiceResponse>
            <inv:invoiceId>INV-100</inv:invoiceId>
            <inv:status>PAID</inv:status>
            <inv:amount>1250.50</inv:amount>
        </inv:GetInvoiceResponse>
    </soap:Body>
</soap:Envelope>
```

HTTP response in the normal case:

```http
HTTP/1.1 200 OK
Content-Type: text/xml; charset=utf-8

<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:inv="urn:example:invoice:v1">
    <soap:Body>
        <inv:GetInvoiceResponse>
            <inv:invoiceId>INV-100</inv:invoiceId>
            <inv:status>PAID</inv:status>
            <inv:amount>1250.50</inv:amount>
        </inv:GetInvoiceResponse>
    </soap:Body>
</soap:Envelope>
```

**HTTP 200** confirms the HTTP layer sent a successful response, yet the client still needs to verify the SOAP version, response QName, and data against the XSD. If the client expects `GetInvoiceResponse` while the server sends `InvoiceResponse`, unmarshalling can fail despite HTTP 200.

### 9.1. The Endpoint Produces Payload, Not Raw HTTP Responses

In the typical Spring-WS model, an `@Endpoint` method returns a Java/XML payload. The dispatcher and transport handle the SOAP Envelope and HTTP serialization per configuration. Manipulating `HttpServletResponse` directly inside an endpoint increases HTTP coupling, makes message-level logic harder to reuse, and risks inconsistent responses.

This is an architectural advantage of Spring-WS: the business method processes contract data, while sending over HTTP belongs to the transport layer.

### 9.2. A SOAP Response Does Not Have to Contain Only Body

A SOAP message can carry a `Header` with correlation, routing, or security information per the contract. When using WS-Security, message signing/protection can be applied by an interceptor or dedicated processor. Do not manually stuff tokens/signatures into a business field just because the endpoint method only sees the JAXB payload.

## 10. Error Branch: Exceptions, SOAP Fault, and HTTP Status

A request can fail at multiple stages. Not every error becomes a SOAP Fault, nor does every SOAP Fault carry the same HTTP status across all configurations.

```mermaid
flowchart TD
    A["HTTP request reaches server"] --> B{"Accepted by Transport / TLS / HTTP?"}
    B -- "No" --> C["Connection or HTTP/proxy error, possibly without SOAP"]
    B -- "Yes" --> D{"SOAP XML readable?"}
    D -- "No" --> E["Parse / version / message factory error"]
    D -- "Yes" --> F{"Endpoint found?"}
    F -- "No" --> G["Mapping error / no endpoint found"]
    F -- "Yes" --> H{"Processed by interceptor / adapter / endpoint?"}
    H -- "Success" --> I["SOAP response"]
    H -- "Error handled by resolver" --> J["SOAP Fault"]
    H -- "Unhandled error" --> K["Server/transport error, depends on configuration"]
    I --> L["HTTP response"]
    J --> L
```

### 10.1. Illustrative SOAP 1.1 Fault

Suppose the service cannot find ID `INV-404` and decides to represent the business error as a SOAP Fault:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:err="urn:example:invoice:fault:v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invoice not found</faultstring>
            <detail>
                <err:InvoiceError>
                    <err:code>INVOICE_NOT_FOUND</err:code>
                    <err:invoiceId>INV-404</err:invoiceId>
                </err:InvoiceError>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

Note that the Fault example above is an **illustrative API design decision**; the XSD in section 2 does not yet define `InvoiceError` or a corresponding WSDL fault message. If you want clients to generate fault models/handling with a stable contract, you must define the detail schema, fault messages, and actual configuration.

With SOAP 1.1 HTTP binding, a SOAP Fault normally accompanies HTTP `500 Internal Server Error` per the binding specification. However, systems with different proxies, exception handlers, and configurations may behave differently; clients should inspect **HTTP status, `Content-Type`, and SOAP body** together.

### 10.2. Role of Exception Resolvers

In Spring-WS, **`EndpointExceptionResolver`** is the extension point for handling exceptions when the dispatcher invokes an endpoint. Implementations can map exceptions to SOAP Faults, for example:

- `SoapFaultMappingExceptionResolver`: maps exception types to fault code/string per configuration.
- `SimpleSoapExceptionResolver`: a way to create a SOAP Fault corresponding to an exception per Spring-WS mechanisms.
- Custom resolvers or callbacks to construct business fault details when needed.

Model flow:

```text
@Endpoint / adapter / interceptor (once inside the dispatcher phase)
             |
          exception
             |
    EndpointExceptionResolver
             |
      SOAP Fault response (if handled)
             |
    EndpointInterceptor.handleFault (along processing branch)
             |
      Transport sends response
```

**Limitation:** errors from TLS connections, proxies, HTTP servlet routing, or XML parsing before the dispatcher finds an endpoint are not necessarily handled by the same resolver. Therefore, **configuring a Fault resolver does not replace full transport error handling**.

### 10.3. Fault 1.2 Differs from Fault 1.1

In SOAP 1.2, the Envelope namespace is `http://www.w3.org/2003/05/soap-envelope` and Fault uses `Code`, `Reason`, `Detail` (along with related elements). High-level fault codes can be `Sender` or `Receiver`, unlike `Client`/`Server` in SOAP 1.1.

Do not send a SOAP 1.1 Fault with a SOAP 1.2 Content-Type and expect clients to handle it. The SOAP version, Fault structure, HTTP binding, and message factory must be consistent.

### 10.4. Which Error Belongs to Which Layer?

| Symptom | Suspected Layer First | Verification Step |
| --- | --- | --- |
| Cannot connect TCP/HTTPS | Network/TLS | DNS, certificate chain, hostname, firewall |
| HTTP 404 with HTML body | HTTP route/proxy/servlet | URL, servlet mapping, reverse proxy |
| HTTP 415 | Media type/SOAP version | Content-Type and Envelope namespace |
| Unparseable SOAP XML | Message factory/XML parser | XML structure, encoding, prefix/namespace |
| Endpoint not found | Mapping | Payload root QName, `@PayloadRoot`, bean registration |
| Endpoint found but JAXB fails | EndpointAdapter/JAXB | Global root element, JAXB context, and XSD |
| XSD validation fails | Interceptor/validator | `minOccurs`, `xs:sequence`, QName, restriction |
| Business exception | Endpoint/service + resolver | Fault code/detail and exception mapping |
| HTTP 500 HTML body | Server/proxy | Access/error logs; body is not a SOAP Fault |
| HTTP 500 SOAP Fault body | SOAP processing | Inspect Fault code/reason/detail, correlation ID |

## 11. Client-Side Flow: What Does `WebServiceTemplate` Send and Receive?

To understand the full request-response cycle, look at the process from the Spring-WS client side:

```mermaid
sequenceDiagram
    participant App as Client application
    participant T as WebServiceTemplate
    participant J as JAXB marshaller
    participant S as MessageSender
    participant SV as Spring-WS server

    App->>T: marshalSendAndReceive(request)
    T->>J: Marshal payload root
    J-->>T: XML payload
    T->>S: SOAP Envelope + HTTP metadata
    S->>SV: HTTP(S) POST
    SV-->>S: SOAP response or SOAP Fault
    S-->>T: WebServiceMessage
    T->>J: Unmarshal response if appropriate
    J-->>T: Java response
    T-->>App: Java object or exception/fault
```

`WebServiceTemplate` coordinates message creation, payload marshalling, executing request callbacks/client interceptors, sending over transport, and reading the response. SOAP Fault/transport error handling details can be customized via client strategies and configuration.

### 11.1. Configuring JAXB for the Client

Suppose the JAXB compiler generated package `org.example.invoice.contract` containing `ObjectFactory` and the models from the XSD in section 2.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class InvoiceClientConfiguration {

    @Bean
    public Jaxb2Marshaller invoiceMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("org.example.invoice.contract");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate invoiceTemplate(
            Jaxb2Marshaller invoiceMarshaller) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(invoiceMarshaller);
        template.setUnmarshaller(invoiceMarshaller);
        return template;
    }
}
```

This is a **basic XML binding configuration**. In production, you need an appropriate message sender for HTTPS, timeouts, authentication, TLS/mTLS, and possibly a message factory matching the SOAP version.

### 11.2. Client Sends a Request with the Exact QName

```java
import jakarta.xml.bind.JAXBElement;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public class InvoiceSoapClient {

    private final WebServiceTemplate template;
    private final ObjectFactory factory = new ObjectFactory();

    public InvoiceSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public GetInvoiceResponseType getInvoice(String invoiceId) {

        GetInvoiceRequestType request = new GetInvoiceRequestType();
        request.setInvoiceId(invoiceId);

        JAXBElement<GetInvoiceRequestType> root =
            factory.createGetInvoiceRequest(request);

        Object result = template.marshalSendAndReceive(
            "https://api.example.org/ws",
            root,
            new SoapActionCallback(
                "urn:example:invoice:v1:GetInvoice"
            )
        );

        if (!(result instanceof JAXBElement<?> element)
                || !(element.getValue()
                        instanceof GetInvoiceResponseType)) {
            throw new IllegalStateException(
                "Unexpected SOAP response representation"
            );
        }

        return (GetInvoiceResponseType) element.getValue();
    }
}
```

This example illustrates the case where JAXB uses `JAXBElement` for global elements. A real client should also check the **response QName**, because the same Java type may be reused under different element names. The code requires a Java version supporting pattern matching for `instanceof` and imports for the generated classes/Java dependencies.

`SoapActionCallback` in the example assumes the SOAP 1.1 WSDL publishes that action. **Do not infer the action from the method name**; if the actual WSDL defines a different action, the client must follow the real contract.

### 11.3. Client Fault Differs from Normal Response

When the server returns a SOAP Fault, `WebServiceTemplate` typically goes through the fault-handling branch and may throw an exception representing the SOAP Fault instead of returning a Java response object as in the example. If it receives HTTP 500 HTML from a proxy, the client may encounter a transport/parse error rather than a SOAP Fault.

Therefore, the client side needs to:

1. Distinguish connection/timeout/TLS errors.
2. Recognize HTTP status and media type.
3. Recognize a SOAP Fault when the response is a valid SOAP message.
4. Classify business Faults and determine retry eligibility.

A client should **not** retry unconditionally merely upon receiving `500` or a timeout. An order-creation or payment operation may already have been executed by the server before the response was lost.

## 12. Transport Independence: What Parts Are Reusable?

SOAP is a message model not tied strictly to HTTP. Spring-WS has a message-oriented architecture: `WebServiceMessage`, the dispatcher, mappings, and endpoints decouple much of SOAP processing from HTTP servlets.

However, **transport independence does not mean you can swap an HTTP URL for an arbitrary URI and run over any protocol**. With JMS or another transport, both ends must support appropriate message senders/receivers, bindings, destinations, correlation, retries, and security.

| Aspect | HTTP/HTTPS | Messaging/JMS (if supported) |
| --- | --- | --- |
| Entry point | Servlet mapping, URL/path | Listener and destination/queue |
| Delivery mechanism | HTTP POST and response connection | Message producer/consumer, potentially asynchronous |
| SOAP message | `Envelope` and payload per contract | Can retain the same SOAP model with appropriate binding |
| Transport metadata | HTTP headers/status | Message properties, acknowledgment, delivery state |
| Endpoint processing | Spring-WS dispatcher/adapter/endpoint | Message-level parts can be reused if transport module supports it |
| Response | HTTP response corresponding to request | Needs reply destination and correlation if request-response is required |
| Errors | HTTP status, TLS, timeout | Broker/ack/redelivery/dead-letter and other policies |

In real projects, endpoints should generally work with contract data and business services rather than coupling tightly to `HttpServletRequest`. That allows reusing message processing when changing transport architecture, while HTTP-specific responsibilities are handled at the receiving/sending layer.

Not all Spring-WS versions provide the same transport modules; verify your stack's actual capabilities before promising JMS or other channel support.

## 13. Where Do Validation, WS-Security, and Observability Fit in the Flow?

A reliable enterprise integration needs to inspect requests **at multiple layers**. The transport layer and the SOAP layer address different risks; one cannot replace the other.

### 13.1. HTTP/TLS Authentication Happens Before or Outside the SOAP Dispatcher

For example, when a client uses HTTPS with mTLS:

```text
Client
  |
  +-- TLS handshake / certificate verification
  |
  +-- HTTP headers and HTTP authentication (if any)
  |
  +-- SOAP Envelope read by application
  |
  +-- Spring-WS message processing
```

If a certificate is untrusted or the hostname mismatches, the connection can fail **before the server receives XML**. You cannot handle a TLS handshake error with `EndpointExceptionResolver` or `@PayloadRoot`.

When a reverse proxy terminates TLS, know which segments are protected by which TLS leg. `HTTPS` protects the connection; **WS-Security** can protect the message and parts of the message across multiple hops when properly implemented according to standard.

### 13.2. WS-Security Header Resides Inside the SOAP Envelope

In SOAP 1.1, a message may carry:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:inv="urn:example:invoice:v1">
    <soap:Header>
        <wsse:Security>
            <!-- Valid token/signature generated by WS-Security library -->
        </wsse:Security>
    </soap:Header>
    <soap:Body>
        <inv:GetInvoiceRequest>
            <inv:invoiceId>INV-100</inv:invoiceId>
        </inv:GetInvoiceRequest>
    </soap:Body>
</soap:Envelope>
```

This snippet **only illustrates placement**; the `wsse:Security` section does not contain a usable token or XML Signature. In Spring-WS, solutions such as `Wss4jSecurityInterceptor` (in supported stacks) can perform signature verification, token validation, or encryption per configuration.

If a signature is invalid, processing can stop **before invoking business logic**. This is by design; if `getInvoice` still executes when security checks should have blocked it, review interceptor registration, ordering, and policy.

### 13.3. XSD Checks and Business Validation Do Not Replace Each Other

For example:

- XSD verifies whether `invoiceId` has the right structure, element name, and namespace.
- Business service verifies whether invoice `INV-100` exists or whether the caller is authorized to view it.
- Security interceptor verifies credentials/signatures per policy.

Do not stuff all business rules into the schema. A valid `xs:string` does not prove an invoice ID exists or belongs to the caller.

### 13.4. Safe XML Processing

SOAP/XML can contain untrusted input. Parsers and validation pipelines must be properly configured to mitigate risks such as XXE, external entity resolution, and excessive resource consumption.

Recommended practices:

- Use maintained message factories/parsers and Spring-WS libraries configured for safe XML processing.
- Control DTD/external entities, schema imports, and URL resolvers; do not arbitrarily open access to external sources.
- Limit request size/complexity and processing time.
- Validate against version-controlled XSDs and accept only contracted payload/binding types.
- Control error output, avoiding leaking stack traces or sensitive details in `faultstring`/`Detail`.

### 13.5. Cross-Layer Logging/Correlation

A useful trace usually needs the same **correlation ID** appearing across HTTP, SOAP, and business layers:

```text
HTTP access   requestId=req-9  method=POST path=/ws status=200
SOAP inbound  requestId=req-9  payload={urn:example:invoice:v1}GetInvoiceRequest
Dispatcher    requestId=req-9  endpoint=InvoiceEndpoint.getInvoice
Business      requestId=req-9  invoiceId=<redacted> result=FOUND
SOAP outbound requestId=req-9  payload={urn:example:invoice:v1}GetInvoiceResponse
HTTP access   requestId=req-9  durationMs=84
```

This is an **illustrative log**, not an automatic Spring-WS format. The system must configure correlation/tracing and propagate the ID across steps. If using a SOAP Header to carry correlation, read the exact QName of the header block; if using an HTTP header, remember it belongs to transport.

Do not log passwords, bearer tokens, private keys, entire `wsse:Security` blocks, or personal data inside the SOAP Body. Record sanitized QNames, operations, timings, statuses, and error codes.

## 14. Processing Order and Useful Breakpoints

The flow below is a **typical logical sequence** when a request enters an endpoint with a JAXB payload, not a guarantee that every callback fires in all scenarios:

| Step | Component | Data / What to Observe |
| --- | --- | --- |
| 1 | HTTP server/reverse proxy | Method `POST`, URL, TLS, Content-Type, content length |
| 2 | `MessageDispatcherServlet` | Has the request reached the Spring-WS application? |
| 3 | `WebServiceMessageFactory` | Is XML parsed into a SOAP message of the right version? |
| 4 | `MessageDispatcher` / `EndpointMapping` | Payload root QName and selected endpoint |
| 5 | `EndpointInterceptor.handleRequest` | Did validation/security/correlation block the request? |
| 6 | `EndpointAdapter` + JAXB resolver | Was XML converted into the expected Java type? |
| 7 | `@Endpoint` / business service | Did logic run, and what was the result or exception? |
| 8 | Return-value handler / JAXB | Were the right response QName and schema-valid XML produced? |
| 9 | `handleResponse` or `handleFault` | Which response/fault processing ran? |
| 10 | Servlet/HTTP connection | How was the SOAP message serialized; what are status/headers/body? |

### 14.1. If There Are No Logs in `@Endpoint`

Ask in order:

1. Is there an HTTP access log at the right endpoint path?
2. Could the SOAP Envelope and Content-Type be parsed properly?
3. What QName does the actual payload root have?
4. Has `@Endpoint` been scanned/registered by Spring?
5. Did mapping or an interceptor block the request?
6. Could `EndpointAdapter` resolve `@RequestPayload` and the JAXB type?

**Do not start by modifying the business service before proving the endpoint was actually invoked.**

### 14.2. If Business Logic Ran but the Client Still Reports an Error

Check:

- Did the endpoint throw an exception after committing a transaction?
- Could JAXB marshal the response root, or did it hit an `@XmlRootElement`/`JAXBElement` error?
- Does the response match the QName/WSDL/XSD?
- Did a response/security interceptor fail signing or alter the XML?
- Did the HTTP connection or proxy drop the response before the client read it?
- Is the client using a different model/WSDL version or missing support for a new enum value?

Example: the server logs "invoice lookup succeeded", yet `WebServiceTemplate` reports `unexpected element`. The cause may lie in a **response QName differing from the contract**, not in the data query.

### 14.3. An Important Point on Transactions and Retries

Suppose the `PayInvoice` operation records payment status. The server committed the transaction, but the HTTP connection dropped before the client received the response. The client cannot conclude the transaction did not happen.

If an operation has side effects, design an **idempotency key**, transaction ID, and status lookup rules for retries. Do not rely on SOAP/HTTP to provide *exactly-once delivery* for business operations by default.

## 15. Testing Each Layer with Spring-WS and HTTP

No single test type proves the entire pipeline works correctly. Separate tests by interaction boundary.

### 15.1. Testing Mapping and SOAP Payloads with `MockWebServiceClient`

Spring-WS provides a test module supporting `MockWebServiceClient` to send messages into the server processing mechanism at the application level without spinning up a real HTTP client.

Illustrative example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

class InvoiceEndpointTest {

    @Autowired
    private ApplicationContext applicationContext;

    @Test
    void getInvoiceReturnsExpectedPayload() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(applicationContext);

        StringSource request = new StringSource("""
            <GetInvoiceRequest xmlns="urn:example:invoice:v1">
                <invoiceId>INV-100</invoiceId>
            </GetInvoiceRequest>
            """);

        StringSource expected = new StringSource("""
            <GetInvoiceResponse xmlns="urn:example:invoice:v1">
                <invoiceId>INV-100</invoiceId>
                <status>PAID</status>
                <amount>1250.50</amount>
            </GetInvoiceResponse>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(payload(expected));
    }
}
```

This is an **illustrative test skeleton**, not a complete standalone runnable test: it requires a Spring test context/runner, `InvoiceEndpoint` and `InvoiceService` beans with fixed test data, JAXB support, and the `spring-ws-test` dependency. Java text blocks require a compatible Java version.

This type of test verifies mapping, adapter, and XML output under server configuration. It **does not directly verify** HTTP servlet mapping, TLS, proxies, or networking.

### 15.2. End-to-End HTTP Testing with Real SOAP Requests

Save the following SOAP XML to `get-invoice.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:inv="urn:example:invoice:v1">
    <soap:Body>
        <inv:GetInvoiceRequest>
            <inv:invoiceId>INV-100</inv:invoiceId>
        </inv:GetInvoiceRequest>
    </soap:Body>
</soap:Envelope>
```

Once the application is configured and running locally, you can send:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:invoice:v1:GetInvoice"' \
  --data-binary @get-invoice.xml
```

The command uses Bash syntax for illustration. On PowerShell, use `curl.exe` with appropriate quoting/line continuation. The file and service in the example must actually exist before running; `example.org` URLs represent hypothetical systems.

When inspecting:

1. Read HTTP status, Content-Type, and response body.
2. Check that the SOAP Envelope has the right version.
3. Confirm the response root QName is `{urn:example:invoice:v1}GetInvoiceResponse`.
4. Validate the response against the XSD.
5. Cross-check the response against business logic and correlation logs.

### 15.3. Meaningful Failure Test Cases

| Test Case | Intentional Perturbation | What to Verify |
| --- | --- | --- |
| Wrong URL | Send POST to an unmapped path | Handled at HTTP/servlet level, endpoint does not run |
| Wrong SOAP version | SOAP 1.2 Envelope with SOAP 1.1 Content-Type | Server rejects / returns appropriate version fault; does not enter business logic as valid request |
| Broken XML | Missing closing tag or undeclared prefix | Message parsing fails with a diagnosable error |
| Wrong root QName | `xmlns="urn:example:invoice:v2"` | Mapping/XSD mismatch |
| Missing `invoiceId` | Send incomplete request fields | Validation blocks if configured; response matches policy |
| JAXB type error | Data incompatible with binding | Error occurs before or during adapter/unmarshalling step |
| Business exception | Simulate non-existent invoice | SOAP Fault/detail per contract if configured |
| Wrong response root | Return `InvoiceResponse` instead of `GetInvoiceResponse` | Caught by client/schema tests |
| WS-Security error | Invalid token/signature | Security layer blocks before business logic |
| Wrong TLS certificate | Client does not trust server CA | Transport error, typically without a SOAP Fault |
| Timeout after commit | Drop connection after server processes request | Verify idempotency and retry behavior |

**Expectation boundary:** the exact status/fault type in each case depends on the SOAP version, Spring-WS setup, validation interceptor, and exception resolver. Write tests according to the **specific system contract**, rather than hardcoding one Fault code for every SOAP application.

### 15.4. Publishing WSDL and Sending SOAP Are Two Separate Tests

```text
GET  http://localhost:8080/ws/invoices.wsdl
POST http://localhost:8080/ws
```

A successful WSDL GET only proves metadata publication works. A successful SOAP POST additionally requires mapping, XML binding, security, endpoint, business logic, and response serialization. When debugging, test both paths if clients consume the WSDL.

## 16. Practice Scenarios and Solutions

### Exercise 1. Put in the Right Order

Given the components: `@Endpoint`, `MessageDispatcherServlet`, `EndpointAdapter`, `EndpointMapping`, HTTP POST, `WebServiceMessageFactory`, `MessageDispatcher`.

**Question:** For a valid SOAP request with successful endpoint mapping, what is the logical order from when the request reaches the server?

**Answer:**

```text
HTTP POST
  -> MessageDispatcherServlet
  -> WebServiceMessageFactory
  -> MessageDispatcher
  -> EndpointMapping
  -> (EndpointInterceptor.handleRequest if present)
  -> EndpointAdapter
  -> @Endpoint
```

For the response, the method's result is processed through the adapter/return-value handlers and response interceptors before Spring-WS writes the message out to HTTP.

### Exercise 2. HTTP 200 from WSDL, Yet SOAP POST Returns an Error

`GET /ws/invoices.wsdl` returns successfully, yet when the client sends a SOAP POST it gets a "no endpoint found" message.

**Answer:** Publishing a WSDL does not automatically create an `@Endpoint`. Check the XML payload root QName, `@PayloadRoot` or SOAPAction mapping, component scanning, and existence of the endpoint bean. Never assume that because WSDL loads, runtime dispatch is configured properly.

### Exercise 3. Same Local Name, Different Namespace

The endpoint expects:

```java
@PayloadRoot(
    namespace = "urn:example:invoice:v1",
    localPart = "GetInvoiceRequest"
)
```

The client sends:

```xml
<GetInvoiceRequest>
    <invoiceId>INV-100</invoiceId>
</GetInvoiceRequest>
```

**Answer:** The root sent by the client is `{}GetInvoiceRequest`. The endpoint expects `{urn:example:invoice:v1}GetInvoiceRequest`. Because the namespaces differ, mapping does not match. Marshal the root with the exact namespace URI.

### Exercise 4. EndpointMapping Found the Method, Yet the Method Never Runs

Server logs show `GetInvoiceRequest` arrived with the right QName. `PayloadValidatingInterceptor` is configured and rejects the XML because `invoiceId` is missing. The business method produces no logs.

**Answer:** This can be expected behavior: the validation interceptor blocks the request **before** `EndpointAdapter` invokes the method. Inspect the response/fault produced by validation and interceptor logs; do not conclude mapping or dependency injection is broken just because the method logged nothing.

### Exercise 5. Distinguishing a SOAP Fault from an HTTP Error

Case A: an HTTP 500 response has `Content-Type: text/xml` and a SOAP 1.1 `Fault` inside `Body`.

Case B: HTTP 500 has `Content-Type: text/html` and body `<h1>Gateway error</h1>`.

**Answer:** A is a SOAP Fault and you should inspect `faultcode`/`faultstring`/`detail`. B is not a SOAP Fault; inspect the reverse proxy, server, or HTTP infrastructure. **HTTP status 500 alone is insufficient to classify the error.**

### Exercise 6. Right JAXB Class, Wrong Response

The server returns Java `GetInvoiceResponseType` with schema-valid child elements. However, the SOAP Body root is named `GetInvoiceResponseType` instead of `GetInvoiceResponse`.

**Answer:** The root element is using the **type name** instead of the **global element** QName. Use proper JAXB root binding, such as `ObjectFactory.createGetInvoiceResponse(...)` returning a `JAXBElement` if required by the generated model. Then validate the XML and compare against `wsdl:part element`.

### Exercise 7. Why Are There No SOAP Interceptor Logs When mTLS Fails?

The client fails to complete the TLS handshake because its truststore does not trust the server certificate.

**Answer:** The connection failed at the TLS layer before SOAP XML entered Spring-WS. `EndpointInterceptor` does not handle TLS handshakes, so it is not invoked. Inspect the certificate chain, truststore, hostname, reverse proxy, and network logs.

### Exercise 8. Timeout After Business Execution

The SOAP request `PayInvoice` is processed and committed successfully by the server, but the client loses the connection before receiving the SOAP response.

**Answer:** The client cannot conclude the operation failed. Unconditional retries can create duplicate transactions. An idempotency key, transaction status, or a mechanism to query the outcome by correlation/transaction ID is needed before resending.

### Exercise 9. Moving from HTTP to JMS: Does the Business Method Need Changes?

An organization wants to switch transport to consume messages from a queue while keeping the `GetInvoiceRequest` payload and XSD.

**Answer:** The XML contract and parts of endpoint logic can be reused if the stack supports appropriate SOAP/JMS. However, you must add listeners/senders, destinations, reply correlation, message acknowledgment, retry/redelivery, broker security, and error/timeout handling. You cannot simply replace `https://...` with a JMS URI string and consider it done.

## 17. Checklist for Implementing and Diagnosing a SOAP Service

1. **Contract:** XSD/WSDL exposes the exact global element QNames and SOAP bindings for request/response.
2. **Transport:** HTTP path, Content-Type, SOAP version, TLS/certificates, and proxies are consistently configured.
3. **Message factory:** SOAP Envelope parses cleanly; XML processor has limits and secure configuration.
4. **Dispatcher/mapping:** `@Endpoint` is registered by Spring; `@PayloadRoot` QName or SOAPAction mapping matches the contract.
5. **Interceptor:** request validation, WS-Security, and logging are placed properly; understand how rejection branches produce Faults/responses.
6. **Adapter/JAXB:** request root binding, method arguments, return value, and response QName are handled properly.
7. **Business:** business service enforces authorization, transactions, and idempotency matching the operation's nature.
8. **Fault:** exception resolvers handle intended errors, do not expose sensitive information, and produce Faults compatible with the SOAP version.
9. **Response transport:** HTTP status, Content-Type, SOAP Envelope, and payload/fault are verified from the client side.
10. **Integration testing:** test public WSDL, SOAP request-response, invalid XML/XSD, authentication, Faults, TLS, timeouts, and older client versions.

## 18. Summary: Reading a Request as a Chain of Responsibility

- **Transport** delivers HTTP(S) bytes to the application; errors here may have no SOAP message.
- **`MessageDispatcherServlet` and `WebServiceMessageFactory`** turn received content into message objects for Spring-WS processing.
- **`MessageDispatcher` and `EndpointMapping`** select an endpoint by SOAP content such as payload root QName, not by REST URLs by default.
- **`EndpointInterceptor`** runs configured checks around the endpoint, while **`EndpointAdapter`** resolves arguments and results to invoke the Java method.
- **`@Endpoint`** invokes business logic and returns data; JAXB/XML binding builds the response payload, or an exception resolver can generate a SOAP Fault.
- **Response** passes back through Spring-WS and transport to serialize onto HTTP; the client side must still verify SOAP version, QName, XSD, and Faults.
- **WSDL/XSD, security, certificates, and testing** affect the entire flow, yet each component operates at a distinct layer.

When a request "does not reach the endpoint" or "the server processed it yet the client reports an error," trace the boundaries **transport → SOAP message → dispatcher → mapping → interceptor → adapter → business logic → response/fault → transport**. This approach helps pinpoint the root cause without fixing the wrong layer.

### References

- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
- [Spring Web Services — API Documentation](https://docs.spring.io/spring-ws/docs/current/api/).
- [W3C — SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/).
- [W3C — SOAP Version 1.2, Part 1: Messaging Framework](https://www.w3.org/TR/soap12-part1/).
- [W3C — SOAP Version 1.2, Part 2: Adjuncts](https://www.w3.org/TR/soap12-part2/).
- [W3C — Web Services Description Language (WSDL) 1.1](https://www.w3.org/TR/2001/NOTE-wsdl-20010315).
- [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/).
