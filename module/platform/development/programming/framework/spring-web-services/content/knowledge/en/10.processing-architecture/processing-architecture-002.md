# WebServiceMessage and SoapMessage in the Message Model

## 1. Why Understand the Message Model?

In **Spring Web Services (Spring-WS)**, a SOAP service does not simply receive Java objects and return Java objects. Over the wire, systems exchange **XML messages**: a SOAP Envelope with a Header, Body, potentially a Fault, and additional information such as an action, WS-Security signature, or attachments. Spring-WS uses message abstractions to connect the transport layer, XML processing, endpoint mapping, and business logic.

With a **contract-first** development approach, teams design **XSD/WSDL** first, generate **JAXB** code when needed, and then implement endpoints and SOAP clients. To analyze integration errors, you must distinguish:

- **`WebServiceMessage`:** the general abstraction for a web service message, providing ways to read/write the XML payload and serialize the message.
- **`SoapMessage`:** a specialized abstraction for SOAP messages, adding Envelope, Header, Body, SOAP version, SOAP Action, and SOAP-specific operations.
- **`MessageContext`:** the context for a single message exchange on the server processing side, holding request/response and properties related to processing.
- **`WebServiceMessageFactory` / `SoapMessageFactory`:** the object that creates or reads messages, typically using an SAAJ implementation when handling SOAP.

This lesson belongs to the **Processing Architecture** chapter and focuses on the roles, APIs, and lifecycles of `WebServiceMessage` and `SoapMessage`. By the end, you will be able to explain why an endpoint receives a valid JAXB request yet fails on a SOAP Header, why `SOAPAction` differs from the payload QName, how interceptors inspect messages, and how to test these differences.

## 2. Position of the Two Interfaces in the Spring-WS Architecture

Conceptual model:

~~~mermaid
flowchart TD
    C["SOAP client / WebServiceTemplate"] --> T["HTTP(S) transport"]
    T --> S["MessageDispatcherServlet"]
    S --> F["WebServiceMessageFactory / SoapMessageFactory"]
    F --> M["MessageContext: request / response"]
    M --> I["EndpointMapping and EndpointInterceptor"]
    I --> A["EndpointAdapter"]
    A --> E["@Endpoint / business logic"]
    E --> A
    A --> M
    M --> O["WebServiceMessage / SoapMessage response"]
    O --> T
~~~

This diagram is a **high-level model**; the exact order of mapping, interceptors, exception handling, and response creation depends on the actual dispatcher path. Key takeaway: HTTP provides the transport channel, the **message factory** builds the message representation, the **dispatcher** orchestrates processing, and the **endpoint** executes application logic.

| Component | Abstraction Level | What It Manages |
| --- | --- | --- |
| `WebServiceMessage` | A single message | XML payload, payload write target, message serialization |
| `SoapMessage` | A single SOAP message | SOAP Envelope/Header/Body, version, action |
| `MessageContext` | One request/response execution | Request, response, and processing properties |
| `WebServiceMessageFactory` | Creation/reading mechanism | Creates new messages or reads messages from input |
| `WebServiceTemplate` | SOAP/web service client | Prepares requests, transport, receives and interprets responses |
| `MessageDispatcherServlet` | HTTP server entry point | Receives HTTP requests and feeds them into Spring-WS |
| `EndpointInterceptor` | Hook before/after endpoint | Validation, security, tracing, and message processing |

**Important relationship:** every `SoapMessage` is a `WebServiceMessage`, but not every `WebServiceMessage` implementation exposes SOAP APIs. If an API declares type `WebServiceMessage`, do not call `getSoapHeader()` until you verify the actual instance is a `SoapMessage`.

## 3. `WebServiceMessage`: The General Message Abstraction

`org.springframework.ws.WebServiceMessage` is the low-level interface describing a web service message. Commonly used core methods:

| API | Role |
| --- | --- |
| `getPayloadSource()` | Obtains a `javax.xml.transform.Source` to read the XML payload |
| `getPayloadResult()` | Obtains a `javax.xml.transform.Result` to write the XML payload |
| `writeTo(OutputStream)` | Serializes the message to bytes for transmission or inspection |

### 3.1. Payload Differs from the Full Message

Suppose an HTTP request carries SOAP:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
    <soap:Header>
        <o:CorrelationId>REQ-2048</o:CorrelationId>
    </soap:Header>
    <soap:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

For standard document/literal SOAP, the payload operated on by an endpoint is the business element **`o:GetOrderRequest` inside Body**. It is distinct from:

1. **SOAP Envelope**: the outer wrapper element, in the SOAP namespace.
2. **SOAP Header**: extension elements such as correlation ID, WS-Addressing, and WS-Security.
3. **SOAP Body**: the container holding request/response content, or a SOAP Fault when errors occur.
4. **HTTP headers**: `Content-Type`, HTTP authentication, `SOAPAction` in SOAP 1.1; these headers reside **outside the XML Envelope**.

`getPayloadSource()` targets the **payload**, meaning it does not return the entire Envelope along with Headers. When you need to read SOAP Headers or inspect a Fault, use `SoapMessage` and its dedicated APIs.

### 3.2. `Source` Is XML Input, `Result` Is XML Output

`Source` and `Result` are standard abstractions in the Java API for XML Processing (JAXP), located in `javax.xml.transform`:

- `Source` represents an XML data source for reading/transformation.
- `Result` represents a destination for writing XML transformation output.
- `Transformer` can transfer content from a `Source` to a `Result`.

A standalone snippet illustrating **writing a payload into a new message**:

~~~java
import java.io.ByteArrayOutputStream;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;
import org.springframework.xml.transform.StringSource;

SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
factory.setSoapVersion(SoapVersion.SOAP_11);
factory.afterPropertiesSet();

WebServiceMessage message = factory.createWebServiceMessage();

String payload =
        "<o:GetOrderRequest xmlns:o=\"urn:example:orders:v1\">"
      + "<o:orderId>ORD-1001</o:orderId>"
      + "</o:GetOrderRequest>";

Transformer transformer =
        TransformerFactory.newInstance().newTransformer();
transformer.transform(
        new StringSource(payload),
        message.getPayloadResult());

SoapMessage soap = (SoapMessage) message;
soap.setSoapAction("urn:example:orders:GetOrder");

ByteArrayOutputStream output = new ByteArrayOutputStream();
message.writeTo(output);
byte[] serializedMessage = output.toByteArray();
~~~

This example highlights the difference between **writing a payload** into `getPayloadResult()` and **serializing the message** via `writeTo(...)`. With a `SoapMessage` created by SAAJ, the serialized output carries the SOAP Envelope, not just `GetOrderRequest`. Exact bytes, XML prefixes, or namespace declaration order depend on the implementation; never compare XML as fixed strings.

This is a Spring-WS/SAAJ API snippet, **not a complete runnable program**: Maven/Gradle needs compatible Spring-WS and SAAJ/JAXB dependencies. In real applications, configure a shared message factory and handle payloads via JAXB or an appropriate XML component, rather than instantiating factories/transformers per business operation.

### 3.3. Do Not Overuse `writeTo(...)` for Logging Data

`writeTo(OutputStream)` is useful when testing serialization or writing transport adapters; however, dumping the entire SOAP message may expose:

- WS-Security headers with UsernameTokens, timestamps, signatures, or authentication data.
- Personal data, payment details, or transaction identifiers inside the Body.
- Large payloads or attachments causing logs to balloon.

In production, log **correlation ID, payload QName, SOAP version, action, processing status, and duration**, with masking mechanisms where needed. Serializing a message just to log it can also consume resources and affect implementation behavior while the message is still being constructed or streams have not been fully consumed.

## 4. `SoapMessage` Extends the Model for SOAP

`org.springframework.ws.soap.SoapMessage` is a specialized interface extending `WebServiceMessage`. Key operations:

| `SoapMessage` API | Purpose |
| --- | --- |
| `getEnvelope()` | Accesses the SOAP Envelope representation |
| `getSoapHeader()` | Accesses the SOAP Header |
| `getSoapBody()` | Accesses the SOAP Body, including Fault support |
| `getVersion()` | Identifies the SOAP version of the message |
| `getSoapAction()` | Reads the message action per the Spring-WS model |
| `setSoapAction(String)` | Sets the action on an outbound message |

Example inspecting a message once it is known to be SOAP:

~~~java
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.soap.SoapBody;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.SoapVersion;

void inspect(WebServiceMessage message) {
    if (!(message instanceof SoapMessage)) {
        throw new IllegalArgumentException("Expected a SOAP message");
    }

    SoapMessage soapMessage = (SoapMessage) message;
    SoapVersion version = soapMessage.getVersion();
    String action = soapMessage.getSoapAction();
    SoapBody body = soapMessage.getSoapBody();

    boolean fault = body.hasFault();

    // Record version/action/fault in the monitoring system
    // without logging sensitive SOAP content.
}
~~~

`getSoapHeader()` and `getEnvelope()` provide access to SOAP-specific parts. If an endpoint only cares about business objects from the Body, it can use `@RequestPayload` without touching `SoapMessage` directly. When dealing with security, header processing, or SOAP Faults, you must understand this specialized layer.

## 5. Envelope, Header, and Body: Each Part Carries a Responsibility

### 5.1. SOAP 1.1 Structure

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1"
    xmlns:sec="urn:example:security:v1">
    <soap:Header>
        <sec:ClientId soap:mustUnderstand="1">APP-A</sec:ClientId>
    </soap:Header>
    <soap:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

The three elements `Envelope`, `Header`, and `Body` here use the SOAP 1.1 namespace: `http://schemas.xmlsoap.org/soap/envelope/`. `GetOrderRequest` belongs to a different business namespace: `urn:example:orders:v1`.

**Header** can carry metadata for message processing, such as tracing, routing, or WS-Security. The `mustUnderstand` attribute carries meaning at the target SOAP node: the node is required to process that header according to SOAP rules; if unable to do so, SOAP provides a `MustUnderstand` Fault mechanism. The header in the example above is an **illustrative extension**; it does not automatically become an enforced security policy without code/interceptors that understand `sec:ClientId`.

**Body** holds business content per the XSD/WSDL contract or a SOAP Fault. In the document/literal model, the first child element of Body is typically the request/response global element. Never infer the entire contract solely from a Java method's local name; cross-check the expanded name of the XML element.

### 5.2. SOAP 1.2 Structure

~~~xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:o="urn:example:orders:v1">
    <env:Header/>
    <env:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </env:Body>
</env:Envelope>
~~~

SOAP 1.2 uses Envelope namespace `http://www.w3.org/2003/05/soap-envelope`. SOAP 1.1 and SOAP 1.2 are **not equivalent merely because they share local names Envelope/Header/Body**. Message factory, HTTP Content-Type, WSDL binding, and SOAP Fault handling must match the version.

| Aspect | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common HTTP media type | `text/xml` | `application/soap+xml` |
| Typical HTTP action | `SOAPAction` header | `action` parameter on media type when used |
| Primary sender fault code | `Client` | `Sender` |
| Primary receiver fault code | `Server` | `Receiver` |

Changing the Envelope namespace in an XML string without aligning the binding/`MessageFactory` is **not a valid way to switch SOAP versions**.

## 6. `SoapBody` and SOAP Fault

`SoapBody` represents the Body of a SOAP message. From it you can inspect Fault status:

~~~java
import org.springframework.ws.soap.SoapBody;
import org.springframework.ws.soap.SoapFault;
import org.springframework.ws.soap.SoapMessage;

void inspectFault(SoapMessage soapMessage) {
    SoapBody body = soapMessage.getSoapBody();
    if (body.hasFault()) {
        SoapFault fault = body.getFault();
        String reason = fault.getFaultStringOrReason();
        // Can read Fault code and detail per SOAP version/contract.
    }
}
~~~

SOAP 1.1 Fault example:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid orderId</faultstring>
            <detail>
                <e:OrderFault
                    xmlns:e="urn:example:orders:fault:v1">
                    <e:errorCode>ORDER_ID_INVALID</e:errorCode>
                </e:OrderFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
~~~

In SOAP 1.2, the Fault element uses `env:Code`, `env:Reason`, and `env:Detail`. Do not write code reading only `faultstring` under the assumption every message is SOAP 1.1. Spring-WS methods like `getFaultStringOrReason()` help hide API-level differences, but specific codes/details must still align with the contract.

In Spring-WS, exceptions from endpoints can be converted into SOAP Faults via `EndpointExceptionResolver` implementations such as `SoapFaultMappingExceptionResolver` or `SoapFaultAnnotationExceptionResolver` when configured. **Not every Java exception automatically becomes a business Fault with details defined in the WSDL**. DNS/TLS/gateway errors can occur before Spring-WS produces any SOAP response.

On a SOAP client using `WebServiceTemplate`, when a SOAP Fault is received, normal processing typically throws `SoapFaultClientException` rather than returning a JAXB response object. Never assume every Fault message travels through the success-result handling branch.

## 7. `SoapHeader`, Action, and Information Outside the Body

### 7.1. SOAP Header Is Not an HTTP Header

Compare these two snippets:

~~~http
POST /ws/orders HTTP/1.1
Host: api.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:GetOrder"
~~~

~~~xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:t="urn:example:trace:v1">
    <t:CorrelationId>REQ-2048</t:CorrelationId>
</soap:Header>
~~~

In SOAP 1.1, `SOAPAction` is an **HTTP header**, whereas `CorrelationId` in the example is an **XML element inside the SOAP Header**. With WS-Addressing, `wsa:Action` may be an element inside the SOAP Header; it is not automatically identical to the HTTP `SOAPAction`, even though interoperability policies may require consistency between them.

Spring-WS provides `SoapMessage.setSoapAction(...)` on the SOAP abstraction to set the action on a request. How the action is written to the transport depends on the SOAP version and sender/binding; with standard SOAP 1.1 HTTP, it corresponds to the `SOAPAction` header. Do not try to use `getPayloadResult()` to add HTTP headers or SOAP Headers: the payload `Result` is where **Body content** is written.

### 7.2. Headers for WS-Security and Routing

WS-Security typically places security elements inside the SOAP Header: tokens, timestamps, signatures, encryption metadata, or other policy-specified components. These headers can be verified by interceptors before the `@Endpoint` method executes business logic.

Consequences:

- A **schema-valid JAXB payload** does not guarantee request acceptance if the signature is wrong or the token has expired.
- An improperly handled SOAP Header can cause a Fault before the endpoint runs.
- **Do not remove/modify security headers** in custom interceptors without understanding canonicalization, signatures, and policy; modifying content after signing can invalidate the signature.
- Header namespaces and `mustUnderstand` must be processed properly according to the SOAP version and node role.

## 8. `WebServiceMessageFactory` and SOAP Message Implementations

A message interface does not instantiate an XML parser or SOAP Envelope on its own. That role belongs to the **message factory**. On the server side, Spring-WS receives bytes from the transport, uses the factory to create a message, and passes it to the dispatcher.

Two conceptual operations:

~~~java
WebServiceMessage fresh = messageFactory.createWebServiceMessage();

WebServiceMessage incoming =
        messageFactory.createWebServiceMessage(inputStream);
~~~

Here `messageFactory` has type `WebServiceMessageFactory`, and `inputStream` is the message data received from the transport. This is a standalone API snippet, omitting how the stream is acquired, stream ownership/closing, and exception handling.

When working with SOAP, applications typically use a factory capable of creating `SoapMessage` instances. One option is **`SaajSoapMessageFactory`**:

~~~java
SaajSoapMessageFactory soap11Factory =
        new SaajSoapMessageFactory();
soap11Factory.setSoapVersion(SoapVersion.SOAP_11);
soap11Factory.afterPropertiesSet();

SoapMessage request =
        soap11Factory.createWebServiceMessage();
~~~

This factory creates messages backed by SAAJ. The snippet assumes the runtime includes a compatible SAAJ API/implementation. Factory options and SOAP 1.2 support depend on the Spring-WS version, SOAP stack, and actual configuration.

### 8.1. Configuring SOAP Version on the Factory

For systems supporting SOAP 1.2, the factory can be configured with:

~~~java
factory.setSoapVersion(SoapVersion.SOAP_12);
~~~

That alone is not enough to publish a complete SOAP 1.2 service: the WSDL must have a matching binding, request/response Content-Type must be accurate, and endpoints plus interceptors must support SOAP 1.2 messages and faults. Also, do not assume changing the factory version automatically updates a static WSDL already published to partners.

### 8.2. SAAJ Is an Implementation, Not the WSDL Contract

SAAJ provides a library-level XML/SOAP message model. `SaajSoapMessage` is the corresponding `SoapMessage` implementation. Application code should prefer **Spring-WS interfaces** when simply reading SOAP Headers/Body/action; use concrete SAAJ classes only when low-level features are genuinely needed and dependencies are controlled.

Key design principle: **never tie a partner's SOAP contract to a specific Java implementation**. A .NET or other-language client never sees `SaajSoapMessage` objects; it only receives XML and HTTP adhering to the agreed WSDL/XSD and security policies.

## 9. How Does `MessageContext` Differ from `WebServiceMessage`?

During a single SOAP request execution, the server needs to manage the **request message**, the ability to create a **response message**, and auxiliary data. `org.springframework.ws.context.MessageContext` fulfills that role.

Commonly used APIs:

| `MessageContext` API | Meaning |
| --- | --- |
| `getRequest()` | Retrieves the `WebServiceMessage` request being processed |
| `hasResponse()` | Checks whether a response has been created yet |
| `getResponse()` | Retrieves the response message, potentially creating it on demand per context mechanics |
| `setResponse(WebServiceMessage)` | Sets the response message in the context |
| `getProperty(...)` / `setProperty(...)` | Shares properties across processing steps in the context |

**`MessageContext` is not a SOAP Envelope**. It is the object coordinating the processing cycle, potentially holding two different messages: request and response. A `SoapMessage` represents only **one** of those messages.

~~~mermaid
flowchart LR
    MC["MessageContext"]
    MC --> REQ["request: WebServiceMessage"]
    MC --> RES["response: WebServiceMessage"]
    REQ --> SREQ["SoapMessage / Request envelope"]
    RES --> SRES["SoapMessage / Response envelope"]
~~~

Do not call `getResponse()` merely to check whether a response exists; in certain implementations/contexts, doing so can trigger lazy creation of a response. Use `hasResponse()` to inspect state without side effects.

### 9.1. A Request Does Not Always Have a Business Response

Some operations may be one-way or fail before the endpoint responds. Depending on the communication pattern, HTTP binding, and dispatcher, the response may be a SOAP message, a SOAP Fault, or carry no business payload. Therefore, never assume **every request always comes with a JAXB response object**.

## 10. Endpoints and JAXB Operate on Only Part of the Model

Given the contract:

~~~xml
<xs:element name="GetOrderRequest">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>
</xs:element>
~~~

Suppose the schema has `targetNamespace="urn:example:orders:v1"` and `elementFormDefault="qualified"`. A Spring-WS endpoint can match the request by root element QName:

~~~java
import javax.xml.transform.Source;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.xml.transform.StringSource;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public Source getOrder(@RequestPayload Source request) {
        // Minimal example of an endpoint receiving and returning a payload.
        // A real application must parse/validate the request and run business logic.
        return new StringSource(
                "<o:GetOrderResponse " +
                "xmlns:o=\"urn:example:orders:v1\">" +
                "<o:status>FOUND</o:status>" +
                "</o:GetOrderResponse>");
    }
}
~~~

`@RequestPayload Source` receives the payload content from the SOAP Body; `@ResponsePayload Source` supplies the payload content for the response. The example does not construct the SOAP Envelope directly because the framework handles that outer wrapper through the message infrastructure.

When using JAXB, the signature can replace `Source` with XJC-generated classes such as `GetOrderRequest` and `GetOrderResponse`. Then the adapter/marshaller converts the XML payload into objects and vice versa based on JAXB mappings. However:

- **JAXB does not automatically process SOAP Headers** when you only map DTOs from the Body.
- **`@PayloadRoot` maps the payload QName**, not based on the Java class name.
- **`@ResponsePayload` writes the return value into the Body**, and does not automatically convert an exception into a typed SOAP Fault.
- **XSD validation** must be configured separately if you want full verification of types, element order, minOccurs/maxOccurs, and facets.

The endpoint example above illustrates the model and omits full response XSD/WSDL, business logic, and security. In a complete contract-first application, add `GetOrderResponse` and fault types to the published XSD/WSDL before finalizing integration.

## 11. When Do Interceptors Interact with the Message?

Spring-WS provides `EndpointInterceptor`, letting you place logic into the endpoint request/response/Fault processing chain. This is the key place for validation, WS-Security, auditing, and correlation IDs.

High-level flow:

~~~mermaid
flowchart TD
    A["SOAP request in MessageContext"] --> B["EndpointMapping"]
    B --> C["Interceptor: handleRequest"]
    C --> D{"Allow to proceed?"}
    D -- "No" --> F["May create response/Fault or stop processing"]
    D -- "Yes" --> E["@Endpoint / EndpointAdapter"]
    E --> G{"Succeeded?"}
    G -- "Yes" --> H["Interceptor: handleResponse"]
    G -- "Error converted to Fault" --> I["Interceptor: handleFault"]
    H --> J["Complete / serialize"]
    I --> J
    F --> J
~~~

This is a simplified diagram; `afterCompletion` and exception flows depend on actual execution outcomes. Returning `false` from `handleRequest` prevents invoking the endpoint; how the response/Fault message is created depends on the interceptor and dispatcher.

An illustrative interceptor that only reads metadata:

~~~java
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.SoapMessage;

public class SoapMetadataInterceptor implements EndpointInterceptor {

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {
        WebServiceMessage request = context.getRequest();

        if (request instanceof SoapMessage) {
            SoapMessage soap = (SoapMessage) request;
            String action = soap.getSoapAction();
            // Record action/trace metadata if permitted.
            // Avoid logging raw SOAP Headers containing sensitive data.
        }
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        // Release resources or record processing outcome.
    }
}
~~~

To use this interceptor, the application must **register it in the Spring-WS interceptor chain** via appropriate configuration; merely creating the class is not enough. A custom interceptor should operate on `WebServiceMessage` and `SoapMessage` according to its responsibility while avoiding modifying verified SOAP signatures, payloads, or headers.

### 11.1. Validation and Security Do Not Replace Each Other

| Component | What It Verifies |
| --- | --- |
| XSD validation (e.g., `PayloadValidatingInterceptor`) | Whether the payload matches the XML/schema structure and facets |
| SOAP Header processing | Whether headers are interpreted per SOAP version/role/mustUnderstand |
| WS-Security interceptor | Tokens, signatures, timestamps, encryption, and configured security policies |
| HTTP/TLS layer | Connection, certificates, HTTP/TLS-level authentication/authorization when configured |
| Business service | Whether order ID exists, operation permissions, business rules |

A request can be **XSD-valid** yet rejected because its signature is invalid. Conversely, a request with a valid signature can still contain an `orderId` of the wrong data type. Each verification layer serves a distinct purpose.

## 12. `WebServiceTemplate` Views the Message Model from the Client Side

On the SOAP client side, Spring-WS uses `WebServiceTemplate` to prepare requests, invoke transport, and handle responses:

~~~mermaid
flowchart LR
    A["Java request object"] --> B["JAXB marshaller"]
    B --> C["WebServiceMessage / SoapMessage request"]
    C --> D["WebServiceConnection: HTTP(S)"]
    D --> E["SOAP server"]
    E --> F["WebServiceMessage response"]
    F --> G["Fault detection or unmarshal"]
    G --> H["Java response / exception"]
~~~

Client example using JAXB:

~~~java
import org.springframework.ws.soap.client.core.SoapActionCallback;

GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-1001");

GetOrderResponse response = (GetOrderResponse)
        webServiceTemplate.marshalSendAndReceive(
                "https://api.example.test/ws/orders",
                request,
                new SoapActionCallback("urn:example:orders:GetOrder"));
~~~

`GetOrderRequest`, `GetOrderResponse`, and `webServiceTemplate` are application components; marshaller/unmarshaller configuration and WSDL binding must match. `SoapActionCallback` operates on the SOAP message before sending to set the action; the JAXB object only represents the business payload.

### 12.1. Callbacks Operate on the Message, Extractors Read the Response

When low-level handling is needed, clients can use these abstractions:

- `WebServiceMessageCallback`: customizes the request message before sending, such as setting an action or permitted SOAP Headers.
- `WebServiceMessageExtractor<T>`: reads/extracts information from the response once received, when the client flow allows it.
- `WebServiceMessageFactory`: instantiates SOAP messages of the right version, configured on `WebServiceTemplate`.

Callbacks/extractors **do not replace** schemas and security policies. For instance, adding a `wsa:Action` to the SOAP Header does not automatically guarantee that HTTP `SOAPAction`, WSDL operation, and WS-Addressing policy are all aligned.

### 12.2. Faults and Transport Errors Live at Different Layers

| Symptom | Is There a SOAP Message to Read? | Handling Direction |
| --- | --- | --- |
| Successful SOAP response | Yes | Unmarshal payload, inspect business result |
| Valid SOAP Fault | Yes | Read fault code/reason/detail per contract |
| HTTP 500 returning HTML | HTTP response exists, but no valid SOAP Envelope | Handle transport/server error, do not parse as SOAP Fault |
| DNS/connect timeout | No valid HTTP response yet | Handle network error, do not invent a Fault code |
| Read timeout after sending request | No complete response to verify | Do not blindly retry operations with side effects |

In a standard SOAP client, `WebServiceTemplate` typically detects SOAP Faults and throws `SoapFaultClientException`. To analyze HTTP, timeout, or TLS errors, handle the corresponding transport/I/O error group. Avoid catching every exception and returning the same "SOAP Fault" code, as that erases information about which layer failed.

## 13. Attachments and MTOM: Payload Is Not All the Data

A SOAP message can include files or binary data via MIME attachments or MTOM/XOP depending on the contract and message implementation. In such cases, you cannot assume from `getPayloadSource()` that **every byte of binary data sits inline inside the XML**.

Contract example:

~~~xml
<xs:element name="fileContent" type="xs:base64Binary"/>
~~~

Inline, bytes can be represented as Base64 inside the SOAP Body. With MTOM, the payload can use XOP include references pointing to a MIME part, while the binary data is transmitted in a matching package attachment. Attachment-related APIs may reside on interfaces or extended implementations supporting MIME; **do not assume every `WebServiceMessage` exposes identical attachment methods**.

For large files, account for memory overhead, streaming, and transport/server size limits. Never dump serialized messages containing attachments to logs. Test MTOM interoperability between Java and partner systems, especially when WSDL/XSD declares `xs:base64Binary` yet sender and receiver use different binary optimization mechanisms.

## 14. SOAP Version, Namespaces, and XML Parsing Rules

To work accurately with message abstractions, keep three namespace categories distinct:

| Purpose | Example |
| --- | --- |
| SOAP 1.1 Envelope | `http://schemas.xmlsoap.org/soap/envelope/` |
| SOAP 1.2 Envelope | `http://www.w3.org/2003/05/soap-envelope` |
| Business XSD | `urn:example:orders:v1` |

`<s:Envelope xmlns:s="...">` and `<soap:Envelope xmlns:soap="...">` have the same QName if their URIs match. However, `<GetOrderRequest>` without a namespace **differs** from `<o:GetOrderRequest xmlns:o="urn:example:orders:v1">` even though the local name is identical.

When using `@PayloadRoot`, Spring-WS matches **namespace URI + local name** of the payload root. During JAXB unmarshalling, namespaces and `elementFormDefault` in the XSD also determine whether XML aligns with DTOs.

**Do not draw conclusions from well-formed XML alone.** A parser may read the Envelope XML cleanly while schema validation still rejects `orderId` for wrong type, missing fields, wrong element order, or mismatched namespace. XSD validation and SOAP Fault handling should be integrated at the right points in the processing chain.

## 15. Security When Working Directly with Messages

Low-level message access gives flexibility but requires discipline around XML and sensitive data:

1. **Never parse XML without secure configuration**: when using SAX/DOM/TransformerFactory on untrusted input, restrict external entities, external DTDs/schemas, and resource access.
2. **Do not treat `getPayloadSource()` as already validated data**: apply schema validation and business checks as required.
3. **Do not treat TLS as a replacement for WS-Security**: TLS secures the connection; signatures/message security have their own scope and requirements.
4. **Do not modify payload/headers after signing** if changes could break canonicalization/signature validation.
5. **Do not log raw messages by default** because SOAP Headers may contain secrets/tokens, Bodies may contain PII, and attachments can be huge.
6. **Restrict request and payload sizes** at the transport/parser layer; avoid DOM over very large data when streaming alternatives exist.
7. **Do not retry unconditionally on timeouts** for operations with side effects; the business state after sending the request may be indeterminate.

A solid enterprise contract clearly specifies XSD/WSDL, SOAP version, security headers, certificates/trust, SOAP Faults, and interoperability testing. `WebServiceMessage` gives access to the data, yet **does not automatically enforce trust and security policies**.

## 16. Testing the Processing Architecture Across Multiple Layers

With Spring-WS, you can use `MockWebServiceClient` to test endpoints and `MockWebServiceServer` to test SOAP clients. However, HTTP status codes, TLS, reverse proxies, and network errors require integration testing over an appropriate transport.

A minimal test suite:

| Test Case | What to Verify |
| --- | --- |
| Message factory creates SOAP 1.1 | Envelope namespace and HTTP media type compatible with SOAP 1.1 |
| Message factory creates SOAP 1.2 | Envelope namespace and binding compatible with SOAP 1.2 |
| `getPayloadResult()` writes request | Business XML resides in Body, not placed into SOAP Header |
| `writeTo(...)` serializes message | Contains expected versioned Envelope and payload |
| `getPayloadSource()` reads request | Reads right payload root QName, does not assume Source contains full Envelope |
| `SoapMessage.getSoapAction()` | Action matches contract, not confused with endpoint URL |
| SOAP Header with correlation ID | Header has right namespace and does not corrupt Body |
| Unhandled `mustUnderstand` header | SOAP processor handles error according to corresponding rules |
| XSD-valid request | Endpoint receives payload and returns right response QName |
| XSD-invalid request | Validator/interceptor reports error when configured |
| SOAP Fault | Reads Fault code/reason/detail, does not treat it as normal JAXB response |
| HTTP error returning HTML | Client classifies transport error, does not attempt SOAP Fault parsing |
| DNS/TLS/read timeout | Handled at transport layer; does not fabricate a SOAP fault code |
| Invalid WS-Security signature/token | Rejected per security policy before sensitive business execution |
| With MIME/MTOM attachment | Binary data preserved without logging sensitive content |
| XML prefix changes | Same namespace URI/local name still recognized |

### 16.1. What Can Be Mock-Tested vs. What Needs Live Runs?

**Mock endpoints** are ideal for testing `@PayloadRoot`, interceptor chains, payloads, SOAP Faults, and most Spring-WS behavior inside the application context. **HTTP/TLS/proxy tests** require real environments or dedicated transport simulation, because mocks typically cannot reproduce DNS, TCP, handshakes, gateway HTTP statuses, or timing issues.

For partner-published contracts, add **JAXB round-trip** tests and XML validation against the XSD: Java object → SOAP payload → XSD validation → Java object. Also verify envelope version, header policies, and Faults where needed; DTO round-trips alone do not prove full message processing works.

## 17. Scenario Exercise

The `OrderService` system has an endpoint handling `GetOrderRequest` using `@RequestPayload GetOrderRequest` generated from JAXB. A client sends three requests:

**A.** A SOAP 1.1 Envelope with an XSD-valid Body, yet the Header contains an expired WS-Security token.

**B.** A valid SOAP 1.1 Envelope and Header, yet payload `GetOrderRequest` carries namespace `urn:example:orders:v2` while `@PayloadRoot` registers `urn:example:orders:v1`.

**C.** A valid SOAP 1.1 Envelope and payload, yet the client receives HTTP 502 with an HTML body from a gateway.

Explain:

1. Which case(s) can be rejected **before the Java endpoint runs**?
2. In case B, would changing prefix `o` to `x` fix the error?
3. In case C, should `SoapBody.getFault()` be used to read the HTML?
4. When safe logging is needed, which metadata should be prioritized?

**Suggested Answers:**

- **A:** the WS-Security interceptor can reject the message before business logic; an XSD-valid Body does not make an expired token valid.
- **B:** the payload QName does not match the endpoint mapping; no endpoint may be found. Changing the prefix **without changing the namespace URI** will not resolve the issue.
- **C:** the gateway returned an HTTP/HTML error; there is no valid SOAP Envelope to read `SoapBody`/`SoapFault`. Classify it as a transport/gateway error.
- **Logging:** log correlation ID, operation, root QName, SOAP version, action, HTTP status, Fault code when present, and duration; mask security credentials and personal data.

## 18. Quick Self-Check

1. Which `WebServiceMessage` method reads the payload, and which writes the payload?
2. Which abstraction should be used to inspect SOAP Headers or Faults?
3. How does `MessageContext` differ from `SoapMessage`?
4. Is calling `soap.setSoapAction(...)` the same as writing `wsa:Action` in the SOAP Header?
5. If `WebServiceTemplate` receives a SOAP Fault, is it deserialized as a successful JAXB response by default?
6. Does `getPayloadSource()` always contain HTTP headers, SOAP Headers, and attachments?
7. Why can a valid JAXB payload still be rejected by a WS-Security interceptor?

**Answers:**

1. `getPayloadSource()` reads, `getPayloadResult()` writes; `writeTo(...)` serializes the message.
2. `SoapMessage` and `SoapHeader`/`SoapBody`/`SoapFault` elements.
3. `MessageContext` manages a processing cycle containing request/response, whereas `SoapMessage` is **one** SOAP message.
4. **No.** Transport/SOAP action and the WS-Addressing Header may relate under policy, yet they are two different components.
5. **No.** A SOAP Fault must be detected and handled via the error path.
6. **No.** The payload is the business section; headers/attachments and transport have separate APIs/abstractions.
7. Because XSD/JAXB checks XML structure/conversion, whereas WS-Security checks message security policies.

## 19. Takeaways

- **`WebServiceMessage`** provides the general API to read/write XML payloads and serialize messages.
- **`SoapMessage`** extends `WebServiceMessage`, adding SOAP Envelope, Header, Body, version, action, and Fault access.
- **`MessageContext`** holds request/response during one server processing execution; it is not a SOAP Envelope and should not be confused with a message.
- **`WebServiceMessageFactory`** creates/reads messages; `SaajSoapMessageFactory` is a SOAP implementation. The actual SOAP version must match the WSDL binding and transport.
- **`@RequestPayload`, JAXB, and `@PayloadRoot`** generally operate on the Body payload; security headers and SOAP Faults sit in additional processing layers.
- **`EndpointInterceptor`** can inspect, validate, or process messages before/after the endpoint; XSD validation and WS-Security protect different concerns.
- **HTTP headers, SOAP Headers, and SOAP Body** are three distinct information layers; `SOAPAction` is neither the endpoint URL nor the request element name.
- When building contract-first Spring-WS integrations, test **payload QName, SOAP version, message serialization, interceptors, Faults, TLS, and security policies** so enterprise services operate reliably.
