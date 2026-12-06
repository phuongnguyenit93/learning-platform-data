# WebServiceMessageFactory, SoapMessageFactory, and Message Creation Responsibilities

A SOAP endpoint may receive the exact HTTP request yet still fail to process it due to a wrong SOAP version, failure to construct a SOAP Envelope, or a missing SAAJ library at runtime. Conversely, a JAXB class marshalling business XML does not mean the application has produced a **complete SOAP message**. To diagnose accurately, you must distinguish the **message creation and reading** layer from **XML mapping**, **endpoint routing**, **HTTP transport**, and **security**.

This lesson belongs to the **Processing Architecture** chapter of the **SPRING_WEB_SERVICES** module. In *contract-first* development with Spring Web Services (Spring-WS), XSD/WSDL defines the structure and exchange protocol; JAXB/Spring OXM maps the payload; endpoints, SOAP clients, SOAP Faults, interceptors, XML security, WS-Security, and certificates operate on different layers. The focus here is **`WebServiceMessageFactory`**, **`SoapMessageFactory`**, and the common implementation **`SaajSoapMessageFactory`**: who creates messages, who parses input, and which responsibilities lie outside the message factory.

Examples use **Jakarta-based Spring-WS**, modern Java, and SOAP 1.1 over HTTP unless SOAP 1.2 is explicitly noted. API names may differ when using legacy Spring-WS with `javax.xml.soap`; choose the Spring-WS/SAAJ version matching your running application stack.

## 1. Where the Message Factory Sits in the Spring-WS Architecture

Follow a SOAP request from an external system:

```mermaid
flowchart TD
    A["SOAP client: HTTP + SOAP XML"] --> B["HTTP transport / servlet"]
    B --> C["WebServiceMessageFactory: reads SOAP message"]
    C --> D["MessageDispatcher + interceptors"]
    D --> E["Endpoint mapping / adapter"]
    E --> F["JAXB / Spring OXM: XML ↔ Java"]
    F --> G["Business processing"]
    G --> H["Create response XML payload"]
    H --> I["WebServiceMessageFactory + SOAP response"]
    I --> J["HTTP transport returns response"]
```

This diagram is a conceptual model. Depending on the endpoint adapter, XML content may be processed directly as DOM, Source, or another payload representation without JAXB. Several interceptors (such as WS-Security checks, schema validation, or header processing) run before or after the endpoint per configuration; steps do not strictly appear in one fixed position as drawn.

The message creation layer handles:

- **Inbound messages**: reads the byte stream and constructs an object representing the SOAP Envelope, Header, Body, and associated metadata.
- **Outbound messages**: initializes an empty message or valid SOAP structure for the client/endpoint to write the payload, headers, or Fault.
- **SOAP message characteristics**: SOAP version, Envelope namespace, access to Header/Body, Fault, and attachments depending on implementation.

It **does not decide on its own** whether a request is authorized for a business operation, whether an order ID exists, or whether an `OrderNotFound` error must be returned.

## 2. `WebServiceMessage` and `WebServiceMessageFactory`

### 2.1. The Message Object: `WebServiceMessage`

In Spring-WS, `org.springframework.ws.WebServiceMessage` is the abstraction for a web service message. Key capabilities include:

| Conceptual Operation | Purpose |
| --- | --- |
| `getPayloadSource()` | Obtains the XML payload for reading/processing as a `Source` |
| `getPayloadResult()` | Obtains a `Result` target for writing the XML payload |
| `writeTo(OutputStream)` | Writes the message representation to a stream for transmission |

`Source` and `Result` belong to Java SE's JAXP (`javax.xml.transform.*`), so the package name still contains `javax` even in projects using Jakarta SOAP/JAXB. The `WebServiceMessage` API is independent of specific JAXB POJO choices; the message can be read/written using any suitable XML tool.

When the message is SOAP, an implementation such as `SaajSoapMessage` provides additional access to Envelope, Header, Body, and Fault via the `SoapMessage` interface.

### 2.2. The Message Factory: `WebServiceMessageFactory`

`org.springframework.ws.WebServiceMessageFactory` defines the contract for creating/reading messages. Two core operations:

```java
// Simplified signatures to show intent; throws clauses and
// API version details omitted.
WebServiceMessage createWebServiceMessage();

WebServiceMessage createWebServiceMessage(InputStream inputStream);
```

- **Without input stream:** creates a new message, typically used for outbound requests or new responses.
- **With input stream:** reads a message from incoming data and builds the corresponding message object.

This is a **factory for WebServiceMessage**, not a factory for Java endpoints, Spring beans, or JAXB classes generated from XSD. Creating a new message also does not mean an HTTP request has been sent or payload data already exists.

### 2.3. Inbound and Outbound Flows

| Direction | Starting Point | Message Factory Role | Next Steps |
| --- | --- | --- | --- |
| Server inbound | HTTP body bytes | Reads and creates `WebServiceMessage` | Mapping, interceptors, payload processing |
| Server outbound | Endpoint result / Fault | Provides message to write response | Payload/header/Fault, transport serialization |
| Client outbound | `WebServiceTemplate` sends request | Creates new message | Marshal payload, callbacks, HTTP transport |
| Client inbound | HTTP response bytes | Reads response into message | Fault handling, unmarshal, callback/extractor |

On the server, transport and message processing may create a context holding both request and response. The response message is not necessarily created eagerly in every situation; for example, one-way operations or errors at the transport layer follow separate paths.

## 3. What Does `SoapMessageFactory` Add?

`org.springframework.ws.soap.SoapMessageFactory` is a specialization of `WebServiceMessageFactory` dedicated to SOAP. It creates messages implementing the `SoapMessage` interface and provides information about the **SOAP version**, via APIs such as `getSoapVersion()`.

```text
WebServiceMessageFactory
        │
        └── SoapMessageFactory
                 │
                 └── SaajSoapMessageFactory
                         │
                         └── creates/reads SaajSoapMessage
```

Points to remember:

1. **`WebServiceMessageFactory`** expresses message creation/reading responsibility in Spring-WS's generic abstraction.
2. **`SoapMessageFactory`** is the SOAP-specific contract, emphasizing SOAP messages and protocol versions.
3. **`SaajSoapMessageFactory`** is a concrete implementation backed by SAAJ underneath.
4. **`SoapMessage`** is the message instance, whereas **`SoapMessageFactory`** is the factory that creates messages. The two have similar names yet distinct roles.

Do not conclude that `SoapMessageFactory` can verify WS-Security, generate WSDL, perform JAXB mapping, or implement business logic on its own. Those responsibilities require other components.

### 3.1. What Does `SoapMessage` Have Beyond an XML Payload?

SOAP is a message protocol with an Envelope structure:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="https://example.org/orders/v1">
    <soapenv:Header/>
    <soapenv:Body>
        <o:LookupOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:LookupOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
```

The message can contain a Header carrying metadata or WS-Security information; Body holds the business payload or a SOAP Fault. Through `SoapMessage`, application code can access SOAP-specific sections such as `getSoapHeader()`, `getSoapBody()`, work with SOAPAction when the protocol version allows, and handle Faults via Spring-WS's SOAP abstraction.

A standalone `LookupOrderRequest` payload **is not** a SOAP Envelope. JAXB processes the payload XML, while the message factory creates/reads the SOAP message containing that payload.

## 4. `SaajSoapMessageFactory` and the SAAJ Provider

**SAAJ** stands for *SOAP with Attachments API for Java*, with Jakarta classes such as:

```java
import jakarta.xml.soap.MessageFactory;
import jakarta.xml.soap.SOAPMessage;
import jakarta.xml.soap.SOAPEnvelope;
import jakarta.xml.soap.SOAPHeader;
import jakarta.xml.soap.SOAPBody;
```

`SaajSoapMessageFactory` belongs to Spring-WS, while `jakarta.xml.soap.MessageFactory` belongs to the **SAAJ API**. These are two distinct layers:

```mermaid
flowchart LR
    WS["Spring-WS transport / WebServiceTemplate"]
    F["Spring-WS SaajSoapMessageFactory"]
    API["Jakarta SAAJ API: MessageFactory"]
    Impl["SAAJ runtime provider"]
    M["SaajSoapMessage / SOAPMessage"]
    WS --> F --> API --> Impl --> M
```

The Spring factory exposes Spring-WS interfaces so the rest of the framework does not have to interact directly with the SAAJ provider. Underneath, the SAAJ provider is responsible for creating and parsing SOAP objects. Distinguish between **API** and **implementation**:

| Library / Role | Example Artifact in Jakarta Ecosystem | Meaning |
| --- | --- | --- |
| Spring-WS core | `org.springframework.ws:spring-ws-core` | Message factory abstraction, endpoint/client infrastructure |
| Jakarta SOAP API | `jakarta.xml.soap:jakarta.xml.soap-api` | Defines `MessageFactory`, `SOAPMessage`, and SAAJ types |
| SAAJ runtime | `com.sun.xml.messaging.saaj:saaj-impl` | Provider implementing creation and handling of SOAP messages |
| JAXB API | `jakarta.xml.bind:jakarta.xml.bind-api` | XML ↔ Java object mapping API |
| JAXB runtime | `org.glassfish.jaxb:jaxb-runtime` | Provider for JAXB marshal/unmarshal |

A Spring Boot starter may already pull several of these libraries into the dependency graph; inspect BOM-managed versions and the **runtime classpath** rather than blindly adding duplicate declarations. On modern Java, never assume the JDK includes SAAJ/JAXB providers out of the box.

### 4.1. Configuring the Message Factory in a Spring Application

Example of Spring-WS using SOAP 1.1:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class SoapMessageConfig {

    @Bean(name = "messageFactory")
    public SaajSoapMessageFactory messageFactory() {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_11);
        return factory;
    }
}
```

Spring manages the bean lifecycle, so factory provider initialization runs via framework hooks. The bean name `messageFactory` is commonly used by Spring-WS servers in servlet/transport configuration; verify your application's actual configuration, especially if auto-configuration is active.

When **a suitable factory is already created by Spring Boot or the application**, do not define an extra duplicate-named factory just to "enable SOAP." The goal is to ensure both server and client use the right SOAP version and provider.

If instantiating `SaajSoapMessageFactory` **outside** a Spring container for direct testing, invoke the lifecycle initialization step before creating messages:

```java
SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
factory.setSoapVersion(SoapVersion.SOAP_11);
factory.afterPropertiesSet();
```

Depending on the Spring-WS version, the factory can accept a pre-constructed SAAJ `MessageFactory` via its constructor. When configuring this way, check that the supplied SAAJ factory's SOAP protocol and the Spring configuration align; do not expect changing a single property to switch an already-created SAAJ provider to another version.

### 4.2. Smoke Test for Creating a SOAP Message

You can test the message factory independently of endpoints and JAXB:

```java
import java.io.ByteArrayOutputStream;
import java.io.StringReader;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stream.StreamSource;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

public class SoapFactorySmoke {

    public static void main(String[] args) throws Exception {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_11);
        factory.afterPropertiesSet();

        SoapMessage message = factory.createWebServiceMessage();
        message.setSoapAction("https://example.org/orders/LookupOrder");

        String payload =
                "<o:LookupOrderRequest " +
                "xmlns:o='https://example.org/orders/v1'>" +
                "<o:orderId>ORD-1001</o:orderId>" +
                "</o:LookupOrderRequest>";

        Transformer transformer =
                TransformerFactory.newInstance().newTransformer();
        transformer.transform(
                new StreamSource(new StringReader(payload)),
                message.getPayloadResult());

        ByteArrayOutputStream output = new ByteArrayOutputStream();
        message.writeTo(output);
        System.out.println(output.toString("UTF-8"));
    }
}
```

This example uses a **fixed, trusted payload** to stay focused on the factory. With untrusted XML, configure the transformer/parser according to policies blocking DTDs, external entities, and external resource access. The output contains a SOAP Envelope and Body holding `LookupOrderRequest`; namespace prefixes and formatting details may vary by provider.

Note that `message.writeTo(output)` **serializes the message** to a stream; this call **does not send an HTTP request**. Setting SOAPAction on `SoapMessage` allows the SOAP transport to emit the corresponding protocol metadata; do not judge HTTP headers solely from what `writeTo` prints.

### 4.3. Creating Messages and Parsing Messages Are Two Separate Branches

The SAAJ API provides mechanisms to create a fresh `SOAPMessage` or read from a stream with appropriate MIME/headers. The Spring factory exposes both capabilities via overloads of `createWebServiceMessage`. When parsing inbound input, the message factory must recognize the SOAP Envelope structure of the configured version; a raw XML payload like `<LookupOrderRequest>...` is not a complete SOAP message ready to feed directly into a SOAP Envelope reader API.

When writing integration tests that read inbound byte streams, supply a **complete SOAP Envelope** along with appropriate transport/MIME metadata per API and provider. Certain errors are detected during parsing before `@PayloadRoot` or JAXB is ever invoked.

## 5. SOAP 1.1 and SOAP 1.2: How Does the Factory Affect Them?

The SOAP version is part of the protocol contract, not a cosmetic message attribute.

| Characteristic | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Typical HTTP media type | `text/xml` | `application/soap+xml` |
| SOAP action over HTTP | Usually uses `SOAPAction` header per SOAP 1.1 binding | Can use the `action` parameter in the `application/soap+xml` media type |
| Common Fault codes | `Client`, `Server` | `Sender`, `Receiver` |
| WSDL 1.1 SOAP extension | `http://schemas.xmlsoap.org/wsdl/soap/` | Separate SOAP 1.2 binding extension, commonly using `soap12` prefix |

SOAP 1.2 Envelope example:

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:o="https://example.org/orders/v1">
    <env:Body>
        <o:LookupOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:LookupOrderRequest>
    </env:Body>
</env:Envelope>
```

To create SOAP 1.2 with an SAAJ-based factory when supported by the provider:

```java
SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
factory.setSoapVersion(SoapVersion.SOAP_12);
factory.afterPropertiesSet();
```

**Do not just change the factory while keeping a SOAP 1.1 WSDL.** A system using SOAP 1.2 must align the binding, HTTP media type, Envelope namespace, Fault format, headers/action, and client side. If a client sends a SOAP 1.2 Envelope to an endpoint configured only for SOAP 1.1, a version mismatch error can occur before the payload enters the endpoint.

### 5.1. Who Is Responsible for Setting Content-Type?

The message factory creates/reads the message representation corresponding to the SOAP version. **HTTP transport** uses the message metadata and transport rules to form the HTTP request/response, including `Content-Type` or related headers. The SAAJ provider also manages MIME metadata attached to the message. Never hard-code `text/xml` for SOAP 1.2 or assume SOAPAction is always a separate HTTP header across every version.

In SOAP 1.1, `SOAPAction` from the WSDL (if defined) can be set by a Spring-WS client via `SoapActionCallback`. In SOAP 1.2, action representation follows different rules. Setting SOAPAction **does not determine** the endpoint URL and does not make an invalid payload match the schema.

## 6. Boundaries with JAXB, Spring OXM, and XSD Validation

Consider a document/literal XSD contract:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/orders/v1"
           elementFormDefault="qualified">
    <xs:element name="LookupOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
    <xs:element name="LookupOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

In Spring-WS:

- **Message factory** creates/reads the SOAP Envelope and provides a target to write the XML payload.
- **JAXB/`Jaxb2Marshaller`** converts Java `LookupOrderRequest` into XML element `LookupOrderRequest` and reads response XML into Java objects.
- **XSD validator** checks whether `orderId` matches the type, order, namespace, and contract constraints.
- **Endpoint** looks up order data and creates the result.
- **SOAP Fault handling** turns eligible errors into a Fault matching the active SOAP version.
- **WS-Security interceptor** handles token, signature, encryption, and certificate policies when required by the contract.

```mermaid
flowchart LR
    POJO["Java request object"]
    OXM["JAXB / Spring OXM"]
    PAY["XML payload"]
    MSG["SOAP message"]
    HTTP["HTTP transport"]
    POJO --> OXM --> PAY --> MSG --> HTTP
    XSD["XSD validator"] -. "validates" .-> PAY
    SEC["WS-Security"] -. "processes Header/Body" .-> MSG
```

### 6.1. Marshalling an Object Does Not Create a SOAP Envelope

Example using Spring OXM alone:

```java
StringWriter out = new StringWriter();
ordersMarshaller.marshal(
        new LookupOrderRequest("ORD-1001"),
        new StreamResult(out));
String xml = out.toString();
```

Assuming `ordersMarshaller` and `LookupOrderRequest` are properly configured (including `@XmlRootElement` or an appropriate JAXB wrapper) and `StringWriter`, `StreamResult` are imported. The result is an **XML payload**, not a SOAP Envelope.

### 6.2. Creating an Envelope Does Not Create Java Objects Either

Conversely:

```java
SoapMessage message = soapMessageFactory.createWebServiceMessage();
```

only creates a new SOAP message for downstream components to write a payload into. It knows nothing about `LookupOrderRequest` having an `orderId` field or any XSD rules, unless a separate component is configured to enforce them.

### 6.3. XSD Validation Is Not the Factory's Responsibility

A message can have a valid Envelope while its payload violates the XSD, for example:

```xml
<o:LookupOrderRequest xmlns:o="https://example.org/orders/v1">
    <o:unexpectedField>X</o:unexpectedField>
</o:LookupOrderRequest>
```

The message factory's job is creating/reading messages; catching `unexpectedField` requires XSD validation, such as `PayloadValidatingInterceptor` or validation configured on the marshaller/unmarshaller. Nor is there any guarantee that an XSD-valid payload satisfies business rules or carries a valid WS-Security signature.

## 7. Message Factory in a SOAP Client with `WebServiceTemplate`

Spring-WS `WebServiceTemplate` orchestrates these steps:

1. Receives the request object or payload-creation callback.
2. Uses the message factory to create a new SOAP request.
3. Marshals the object or lets the callback write XML into the payload.
4. Applies callbacks/interceptors such as SOAPAction, headers, or WS-Security per configuration.
5. Sends the message to HTTP transport.
6. Receives the SOAP response and lets the factory read it back into a message.
7. Checks for a Fault, then unmarshals/extracts the response payload per configuration.

### 7.1. Configuring Factory and JAXB for the Client

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class OrdersClientConfig {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller oxm = new Jaxb2Marshaller();
        oxm.setClassesToBeBound(
                LookupOrderRequest.class,
                LookupOrderResponse.class);
        oxm.setSupportDtd(false);
        oxm.setProcessExternalEntities(false);
        return oxm;
    }

    @Bean
    public WebServiceTemplate ordersTemplate(
            SaajSoapMessageFactory messageFactory,
            Jaxb2Marshaller ordersMarshaller) {
        WebServiceTemplate template =
                new WebServiceTemplate(messageFactory);
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        return template;
    }
}
```

This example assumes a `SaajSoapMessageFactory` bean has been configured per section 4, and both JAXB classes were generated/written matching the XSD. `WebServiceTemplate` uses the factory for both SOAP outbound and inbound messages, and the marshaller for the **payload**. When the framework already auto-configures a `WebServiceTemplate` or message factory, you can reuse that configuration instead of declaring duplicate beans.

### 7.2. Calling a Document/Literal Service

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class OrdersClient {
    private final WebServiceTemplate template;
    private final String endpointUri;

    public OrdersClient(WebServiceTemplate template, String endpointUri) {
        this.template = template;
        this.endpointUri = endpointUri;
    }

    public LookupOrderResponse lookup(String orderId) {
        LookupOrderRequest request = new LookupOrderRequest(orderId);
        return (LookupOrderResponse) template.marshalSendAndReceive(
                endpointUri,
                request,
                new SoapActionCallback(
                        "https://example.org/orders/LookupOrder"));
    }
}
```

`SoapActionCallback` and the endpoint URL carry **different responsibilities**. `SoapActionCallback` uses the action value from the WSDL binding being integrated; `endpointUri` comes from environment configuration. For SOAP 1.2, HTTP/action rules must match the provider and binding—do not copy the SOAP 1.1 example verbatim.

If calling a SOAP 1.1 endpoint while the client configures a SOAP 1.2 factory, JAXB marshalling can still succeed. The error surfaces at the **protocol/message layer** when the server parses the Envelope or checks Content-Type.

## 8. Message Factory on the Server Side

A Spring-WS server typically receives messages through `MessageDispatcherServlet` and transport/dispatcher components. Reading the SOAP message happens before an endpoint is selected:

```mermaid
sequenceDiagram
    participant C as SOAP Client
    participant T as HTTP / MessageDispatcherServlet
    participant F as MessageFactory
    participant I as Interceptor / Dispatcher
    participant E as @Endpoint
    C->>T: POST SOAP Envelope
    T->>F: Read request bytes
    F-->>T: SoapMessage
    T->>I: MessageContext / request
    I->>E: Mapping, convert payload
    E-->>I: Response object / XML
    I->>F: Use response message to write payload/Fault
    F-->>T: Outbound SOAP message
    T-->>C: HTTP SOAP response
```

Relationships:

- **Servlet/transport** handles the connection and reads the HTTP request body, without executing `LookupOrder` business logic.
- **Factory** parses the SOAP message and provides a response message for writing.
- **Dispatcher** selects the endpoint by QName, annotations, or configured mapping mechanisms.
- **Endpoint adapter** passes the converted payload to the matching endpoint method.
- **Interceptors** execute before/after the endpoint or on errors according to the registered Spring-WS lifecycle.

### 8.1. Routing by Payload QName

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS = "https://example.org/orders/v1";

    @PayloadRoot(namespace = NS, localPart = "LookupOrderRequest")
    @ResponsePayload
    public LookupOrderResponse lookup(
            @RequestPayload LookupOrderRequest request) {
        LookupOrderResponse response = new LookupOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus("CONFIRMED");
        return response;
    }
}
```

`@PayloadRoot` routes by the namespace and local name of the payload **inside Body**. The factory already built the SOAP message, yet **does not decide** that the endpoint is `OrdersEndpoint`. JAXB/unmarshalling and the endpoint adapter convert the payload into `LookupOrderRequest` per configuration.

This code is an illustrative example: it requires JAXB classes with matching constructors/getters/setters and response contract, plus proper servlet, message factory, and endpoint adapter configuration to run.

### 8.2. Which Layer Produces a SOAP Fault?

If a client sends a message with the wrong SOAP version, the parser/factory or SOAP infrastructure may detect the error **before the endpoint runs**. If the payload violates the XSD, a validation interceptor can reject it before invoking business logic. If business logic throws an exception, an exception resolver can convert it into a SOAP Fault.

The factory supplies a SOAP message capable of holding a Fault; it **does not automatically map every Java exception to a business Fault**. For instance, `SoapFaultMappingExceptionResolver` maps selected exceptions to Faults per configuration; the message factory and SOAP version determine how the Fault appears on the wire.

| Error Source | Typical Detecting Component | Outcome |
| --- | --- | --- |
| Invalid Envelope, SOAP version mismatch | SOAP parser/message factory/transport | Protocol error before endpoint; returns Fault or HTTP error per config |
| Payload QName has no matching endpoint | Endpoint mapping/dispatcher | No matching endpoint found |
| Invalid `xs:sequence`, missing required element | XSD validation interceptor | Rejects contract-violating payload |
| Incompatible JAXB annotation/root | Unmarshaller/endpoint adapter | XML ↔ Java mapping error |
| Order does not exist | Endpoint business logic | Business Fault if specified by contract |
| Invalid WS-Security signature | Security interceptor/library | Rejects message per security policy |

Do not assume an error always yields a specific SOAP Fault code/HTTP status without checking the SOAP version and the application's error-handling configuration. SOAP 1.1 and SOAP 1.2 also use different Fault formats.

## 9. Interceptors, SOAP Header, and WS-Security

The message factory creates/reads the message structure so other components can interact with **SOAP Header** and **SOAP Body**.

Example interceptor that can inspect a request:

```java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.soap.SoapMessage;

public class AuditEnvelopeInterceptor implements EndpointInterceptor {

    @Override
    public boolean handleRequest(MessageContext context, Object endpoint) {
        WebServiceMessage request = context.getRequest();
        if (request instanceof SoapMessage soap) {
            // Can access soap.getSoapHeader() and getSoapBody()
            // to record appropriate metadata (do not log tokens/signatures).
        }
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
    public void afterCompletion(MessageContext context,
                                Object endpoint, Exception ex) {
    }
}
```

This is an **interceptor skeleton**; registering it in the `WsConfigurer#addInterceptors` chain and implementing actual audit logic must be configured appropriately. Directly reading and dumping full SOAP Body/Header contents into logs can expose passwords, tokens, PII, or signed content.

### 9.1. Which Responsibilities Belong to WS-Security?

**WS-Security** can use XML Signature, XML Encryption, timestamps, tokens, certificates, and elements in the SOAP Header to protect messages. A message factory can hold WS-Security elements inside a message, yet **does not verify signatures or trust chains itself**. Doing so requires configuring dedicated libraries/interceptors such as Spring-WS Security/WSS4J appropriately.

Checks to keep distinct:

1. **Message factory:** can the Envelope be read/written in the right SOAP version?
2. **Schema validation:** does the payload match the XSD/WSDL?
3. **Authentication/authorization:** is the sender permitted to perform the operation?
4. **Signature/certificate verification:** is signed data intact, is the certificate trusted, and is policy satisfied?

Do not alter a signed payload by arbitrarily reparsing and re-emitting XML between verification steps. Canonicalization normalizes certain representational differences, yet does not permit changing signed content, element order, or signed regions.

## 10. Choosing and Configuring Implementations: Performance and Resources

Some Spring-WS versions/stacks support alternative message factory implementations besides SAAJ, such as AXIOM-based models. Exact support, artifacts, and configuration options **depend on the Spring-WS version** in use. This lesson uses SAAJ consistently to avoid relying on an unverified optional provider.

When evaluating implementations, examine:

| Criterion | Practical Question |
| --- | --- |
| SOAP version | Does it create/parse SOAP 1.1/1.2 accurately per the WSDL? |
| Memory usage | To what extent is the message materialized in memory? |
| Attachments | Does it support MIME/MTOM required by the contract? |
| Streaming | Is it truly end-to-end streaming, or will an interceptor buffer the whole message? |
| XML security | Are there options to harden parsers/providers against unintended entity processing? |
| WS-Security | Are security interceptors and XML Signature compatible with the message model? |
| Interoperability | Do inbound, outbound, Faults, and partner clients work together cleanly? |

**Do not infer from seeing an `InputStream` that processing is fully streaming.** SAAJ providers typically construct the SOAP structure in memory; JAXB, validation, WS-Security, or logging can cause content to be read/materialized multiple times. Large payloads and attachments should be benchmarked using realistic messages.

With untrusted inputs, enforce limits on request size, XML depth, element count, processing timeouts, and safe XML parser policies. Merely switching factories **does not automatically eliminate** XXE risks, denial-of-service vectors, TLS misconfigurations, or certificate issues.

## 11. Common Initialization and Processing Errors

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| Cannot instantiate `SaajSoapMessageFactory` | Missing SAAJ provider or incompatible provider version | Check `jakarta.xml.soap-api` and `saaj-impl` on runtime classpath |
| `Unable to create SAAJ meta-factory` or similar `SOAPException` | Provider not found / mixing `javax` and `jakarta` | Inspect exception cause and dependency graph |
| SOAP version mismatch | Client sends SOAP 1.2, server only reads SOAP 1.1 (or vice versa) | Check Envelope namespace, factory, and WSDL binding |
| XML payload marshals fine, yet SOAP fails to send | Factory/transport misconfigured or wrong endpoint URL | Separate OXM test from message factory/HTTP test |
| Sending SOAP 1.2, yet HTTP remains `text/xml` | Message factory/transport configured for wrong version | Check actual Content-Type and WSDL version |
| `@PayloadRoot` is never called | Payload QName or endpoint mapping mismatch | Compare namespace URI/local name, dispatcher logs |
| Unmarshalling fails after SOAP parses cleanly | JAXB model, root element, namespace, or schema mismatch | Check JAXB runtime, `ObjectFactory`/`JAXBElement`, XSD |
| Validation does not block XSD-invalid data | Interceptor not registered or using wrong schema | Check `PayloadValidatingInterceptor` and interceptor order |
| WS-Security signature invalid after editing XML | Signed content was modified/transformed improperly | Check signing/verification steps and canonicalization |
| Works locally, connection fails in production | URL, TLS, proxy, headers, or truststore | Inspect wire messages and production environment |

An effective **diagnostic order** is to determine whether the error occurred before or after `SoapMessage` creation, then check dispatch, JAXB, schema, business logic, and security. If the message cannot even parse as a SOAP Envelope, do not start by editing `@XmlRootElement` on your DTO.

## 12. Testing the Message Factory in Spring-WS

### 12.1. Testing by Layer of Responsibility

| Test Level | What to Prove | Tools / Hints |
| --- | --- | --- |
| Factory smoke | Can initialize SOAP 1.1/1.2 messages and serialize valid Envelopes | Test `SaajSoapMessageFactory` directly |
| Payload OXM | POJO ↔ XML uses right QName, order, and types | Test `Jaxb2Marshaller` |
| XSD validation | Valid payload accepted, invalid payload rejected | XSD validator / `PayloadValidatingInterceptor` |
| Endpoint | Dispatcher picks right method and returns response/Fault | `MockWebServiceClient` |
| SOAP client | Builds request body, callbacks/action, handles response/Fault | `MockWebServiceServer` |
| Transport | HTTP path, Content-Type, SOAPAction, and status work | Integration test against real server |
| WS-Security | Signatures, tokens, certificates, and policies are enforced | Integration test with real security config |
| Contract versions | Client/server on different versions interoperate within bounds | Contract tests against versioned WSDL/XSDs |

Mock tests are great for verifying SOAP payloads and dispatch, yet they do not necessarily exercise **real HTTP**, **TLS**, **proxies**, or production-like MIME/headers. Always run at least one integration test using the actual configured message factory, transport, and packaged provider.

### 12.2. Minimum SOAP Version Matrix

| Factory / Client | Endpoint | Expected Outcome |
| --- | --- | --- |
| SOAP 1.1 | SOAP 1.1 | Can succeed if binding, payload, and policy align |
| SOAP 1.2 | SOAP 1.2 | Can succeed if binding, payload, and policy align |
| SOAP 1.1 | SOAP 1.2 only | Likely protocol/version mismatch error |
| SOAP 1.2 | SOAP 1.1 only | Likely protocol/version mismatch error |
| Right SOAP version, wrong XSD | Same SOAP version | SOAP parses; XSD validation/endpoint may reject |
| Right SOAP version and XSD, wrong signature | Same SOAP version | Security interceptor must reject per policy |

This is a **principled expectation matrix**; exact Fault codes and HTTP statuses depend on the implementation/transport and error-handling setup. Assert the concrete behavior of your stack rather than assuming one fixed error string across every version.

### 12.3. Illustrative Test Scenario

Suppose `MessageDispatcherServlet` serves `/ws/*`, Spring-WS has the `SaajSoapMessageFactory` bean from section 4, and the endpoint from section 8. You can construct three test cases:

1. Send a valid SOAP 1.1 Envelope containing `LookupOrderRequest` → verify SOAP 1.1 response and `LookupOrderResponse`.
2. Send a SOAP 1.2 Envelope to the same SOAP 1.1-only endpoint → verify version/protocol error before the endpoint.
3. Send a structurally valid SOAP 1.1 Envelope whose Body contains `unexpectedField` → with the XSD interceptor enabled, verify contract payload rejection.

Add a bad-signature WS-Security case if required by policy. These cases separate **message parsing**, **schema validation**, and **security validation**, making root causes easy to isolate even when a client reports a generic "SOAP Fault."

## 13. Common Misconceptions

**"The message factory creates request DTOs."** No. It creates `WebServiceMessage` or `SoapMessage`. JAXB/Spring OXM maps DTO classes to/from payload XML.

**"Having a valid XML Body means having a valid SOAP message."** Not enough. A SOAP message also requires the Envelope namespace, Header/Body structure, SOAP version, and protocol constraints.

**"`SaajSoapMessageFactory` and `jakarta.xml.soap.MessageFactory` are the same thing."** No. One is Spring-WS's implementation of the message factory abstraction; the other is the underlying SAAJ API.

**"Setting `SoapVersion.SOAP_12` lets you send SOAP 1.2 to any WSDL."** No. It requires a compatible WSDL binding, HTTP media type/action, and server configuration.

**"`WebServiceTemplate` only needs a JAXB marshaller, not a message factory."** No. The client still needs a mechanism to create/read SOAP messages; Spring may provide a default or auto-configured factory, yet a factory still exists in the pipeline.

**"Having a factory bean automatically enables XSD validation."** No. Validation requires a schema and a dedicated validation component, such as an interceptor or configured marshaller validation.

**"The factory handles all SOAP Faults by itself."** No. Fault format depends on SOAP version; mapping endpoint/validator/security errors to Faults belongs to specialized resolvers/handlers.

**"Having the SAAJ API on the compile classpath guarantees it will run."** No. A compatible runtime provider is required, and mixing `javax.xml.soap` with `jakarta.xml.soap` must be avoided.

## 14. Self-Check Exercises

**Question 1.** `Jaxb2Marshaller` can marshal a `LookupOrderRequest` to XML, yet `SaajSoapMessageFactory` fails to initialize. Should you fix the XSD first or check the provider?

**Answer:** Check the SAAJ API and runtime provider, versions, and runtime classpath first. XSD/JAXB already did their job; the error lies at the SOAP message creation layer.

**Question 2.** Why can two factories both handle the `LookupOrderRequest` payload yet still fail to substitute for one another when using different SOAP versions?

**Answer:** The SOAP version determines the Envelope namespace and protocol/HTTP rules independently of the payload XSD. Client and server must agree on the SOAP binding/version.

**Question 3.** `WebServiceMessageFactory#createWebServiceMessage()` returns a new message. Does that call populate `orderId` or send an HTTP request?

**Answer:** No. The payload is written via JAXB/OXM or an XML callback; a separate transport handles sending data.

**Question 4.** A SOAP 1.1 Envelope parses successfully, yet `@PayloadRoot` does not select the endpoint. Which components should be inspected?

**Answer:** Payload QName (namespace URI + local name), endpoint mapping/adapter, and Spring-WS configuration. Since the factory parsed the SOAP message, the issue is likely at the dispatch layer.

**Question 5.** The XML payload violates `xs:sequence`, yet the endpoint still receives the Java object. Is the factory broken?

**Answer:** No. The message factory only handles the message; JAXB does not validate every XSD constraint by default. Explicit XSD validation must be configured.

**Question 6.** Does a SOAP message with a valid WS-Security signature still need the right SOAP version and valid XSD?

**Answer:** Yes. Signature verification, SOAP parsing, and schema validation are distinct checks; passing one layer does not replace the others.

**Question 7.** Why is `message.writeTo(OutputStream)` insufficient to prove the HTTP `Content-Type` header is correct?

**Answer:** It serializes the message data. HTTP transmission and header generation also belong to transport/MIME processing; an integration test inspecting the actual wire request is needed.

**Question 8.** Should a single mutable SAAJ `SOAPMessage` instance be shared across multiple concurrent requests?

**Answer:** No. Each request/response must have its own message; reuse the properly configured **factory bean**, never share mutable message content across threads.

## Takeaways

- **`WebServiceMessageFactory`** provides the ability to create empty messages and read messages from streams; **`SoapMessageFactory`** specializes in SOAP and SOAP versions.
- **`SaajSoapMessageFactory`** uses the SAAJ API/provider to create/read SOAP Envelope, Header, and Body; distinguish the Spring factory from Jakarta SAAJ `MessageFactory`.
- **A SOAP message differs from an XML payload.** JAXB/Spring OXM maps Java ↔ XML data; the message factory builds the SOAP container; transport sends/receives HTTP.
- **SOAP 1.1 and SOAP 1.2 differ in namespaces, media types, actions, and Faults.** Choose a factory matching the actual WSDL binding and server/client.
- **The factory does not validate XSD, business rules, or WS-Security on its own.** Interceptors, validators, endpoints, and security components each have distinct responsibilities.
- **Testing from the factory through real transport** helps isolate provider, SOAP version, mapping, schema, Fault, and signature/certificate errors in enterprise integrations.
