# Creating and Reading SoapHeader and SoapHeaderElement

A SOAP request does not only contain business data in its `Body`. It also has a **Header** to carry coordination information between message-processing components, such as correlation IDs, routing, WS-Addressing, or WS-Security structures. In **Spring Web Services (Spring-WS)**, the `SoapHeader` and `SoapHeaderElement` APIs allow applications to read or create SOAP Header elements by their exact **QName**, instead of concatenating XML strings manually.

However, the Header is not an arbitrary "data bag": every element has a namespace, may target a specific SOAP node/role, may carry `mustUnderstand`, and must comply with the integration contract. In particular, **having a Header does not prove the request is authenticated**. Verifying signatures, tokens, and certificates must be delegated to appropriate security mechanisms.

This lesson belongs to the **Headers and Context** chapter of the **SPRING_WEB_SERVICES** module. Within the module's **contract-first** SOAP workflow, XSD/WSDL describes the contract, JAXB maps Java payloads, endpoints and SOAP clients process messages, and interceptors, SOAP Faults, XML security, WS-Security, and TLS/mTLS protect exchanges with enterprise systems. The focus here is **creating and reading `SoapHeader`/`SoapHeaderElement`** across endpoints, interceptors, and clients, while distinguishing them from `MessageContext`, SOAP Body, and HTTP Headers.

## 1. SOAP Envelope with Header and Body

An illustrative SOAP 1.1 Envelope:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:hdr="urn:example:headers:v1"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Header>
        <hdr:CorrelationId>req-8f21</hdr:CorrelationId>
    </soapenv:Header>
    <soapenv:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-1024</ord:orderId>
        </ord:GetOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
~~~

In this example:

- `soapenv:Envelope` is the outer SOAP structure, following the SOAP 1.1 namespace.
- `soapenv:Header` contains one **header block**, `hdr:CorrelationId`.
- The QName of the header block is `{urn:example:headers:v1}CorrelationId`.
- `soapenv:Body` contains the business payload `ord:GetOrderRequest` with QName `{urn:example:orders:v1}GetOrderRequest`.

The valid Envelope-level ordering is **Header (if present) before Body**. A Header may contain multiple header blocks. The `CorrelationId` element is a **custom contract example**; SOAP does not define this header natively, nor does it require every client to send it.

### SOAP Header, SOAP Body, and HTTP Header Do Not Replace One Another

| Location | Example | Purpose | Typical Access Mechanism |
| --- | --- | --- | --- |
| **SOAP Header** | `hdr:CorrelationId`, `wsse:Security` | Metadata on the SOAP message, with QName and SOAP attributes | `SoapMessage.getSoapHeader()` |
| **SOAP Body** | `ord:GetOrderRequest` | Operation data per XSD/WSDL | `@RequestPayload`, JAXB, or XML `Source` |
| **HTTP Header** | `Content-Type`, `SOAPAction`, `Authorization` | HTTP transport metadata | Transport API or client/gateway config |
| **MessageContext property** | `requestId`, start timestamp | Temporary data **internal to one invocation** | `MessageContext.getProperty(...)` |

`MessageContext.setProperty("requestId", ...)` **does not create** `<hdr:CorrelationId>`. Likewise, adding a SOAP Header via `SoapHeader` **does not set** the `SOAPAction` HTTP header. Each location has its own responsibility and transmission scope.

## 2. Essential Spring-WS APIs

Key interfaces in the Spring-WS stack:

| API | Meaning | Useful Operations |
| --- | --- | --- |
| `WebServiceMessage` | Message at the Spring Web Services layer | Accessing the payload |
| `SoapMessage` | SOAP message: Envelope, Header, Body | `getSoapHeader()`, `getSoapBody()`, and related SOAP details |
| `SoapHeader` | Container of SOAP header blocks | Adding new elements, iterating over header elements |
| `SoapHeaderElement` | A specific header block with QName/content/SOAP attributes | `getName()`, `getText()`, `setText(...)`, `setMustUnderstand(...)`, `setActorOrRole(...)` |
| `MessageContext` | Context of a single Spring-WS processing cycle | `getRequest()`, `hasResponse()`, `getResponse()`, and properties |
| `EndpointInterceptor` | Hooks before/after endpoint execution and on the Fault path | `handleRequest`, `handleResponse`, `handleFault`, `afterCompletion` |

Example accessing the Header from a request:

~~~java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapMessage;

public SoapHeader requestHeader(MessageContext context) {
    if (!(context.getRequest() instanceof SoapMessage soapMessage)) {
        throw new IllegalStateException("Expected a SOAP request");
    }
    return soapMessage.getSoapHeader();
}
~~~

This snippet uses **Java 16+** `instanceof` pattern matching. For older Java versions, use a traditional type check and cast. The example assumes the service is deployed with a SOAP message factory; do not cast every `WebServiceMessage` to `SoapMessage` without checking.

### Role of QName in SoapHeaderElement

A QName consists of **namespace URI + local name**; the prefix is merely an alias for the namespace within the XML document.

~~~java
import javax.xml.namespace.QName;

public final class HeaderNames {
    public static final String NS = "urn:example:headers:v1";
    public static final QName CORRELATION_ID =
            new QName(NS, "CorrelationId");

    private HeaderNames() {}
}
~~~

Therefore, the following two XML snippets represent **one header QName**:

~~~xml
<hdr:CorrelationId xmlns:hdr="urn:example:headers:v1">
    req-8f21
</hdr:CorrelationId>

<!-- Equivalent in QName and text value, different prefix. -->
<t:CorrelationId xmlns:t="urn:example:headers:v1">
    req-8f21
</t:CorrelationId>
~~~

Do not use `getNodeName()` or regex matching for literal `hdr:CorrelationId` to decide whether the header has the right name; with `SoapHeaderElement`, prefer comparing `QName` directly.

## 3. Creating a Simple SOAP Header on the Server

For a SOAP response, Spring-WS lets you create a header block from `SoapHeader`:

~~~java
import javax.xml.namespace.QName;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public void addCorrelationHeader(SoapMessage soapResponse,
                                 String correlationId) {
    QName name = new QName(
            "urn:example:headers:v1", "CorrelationId");

    SoapHeaderElement element =
            soapResponse.getSoapHeader().addHeaderElement(name);
    element.setText(correlationId);
}
~~~

The resulting XML is structurally equivalent (the prefix may vary depending on the SOAP implementation):

~~~xml
<soapenv:Header
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
    <h:CorrelationId xmlns:h="urn:example:headers:v1">
        req-8f21
    </h:CorrelationId>
</soapenv:Header>
~~~

**Why use `addHeaderElement(QName)` instead of string concatenation?** The framework handles creating the element inside the proper SOAP Header; QName preserves exact XML identity and `setText` writes content as text, avoiding errors from manually concatenating `&`, `<`, or `>`.

**Do not call `addHeaderElement(...)` repeatedly without checking** if multiple components in the pipeline add `CorrelationId`. SOAP allows multiple header blocks, but the business contract may permit only one; duplicate headers are a source of compatibility issues and inconsistent validation risks.

### 3.1. Creating a Header Does Not Send a New SOAP Message

`SoapHeaderElement` is only an element **inside an existing SOAP message** managed by Spring-WS. For the client to receive it:

1. The endpoint/adapter must produce a response or Fault per the exchange pattern.
2. The header must be added **to the response message**, not the request message.
3. Spring-WS/the transport must actually send that response.
4. The client must read the Header or have a supporting SOAP processing stack.

If you modify `context.getRequest().getSoapHeader()` on the server and expect the response to carry the new Header, you are editing the **incoming message**, not the reply.

### 3.2. Creating a Header with `mustUnderstand` and role/actor When Needed

A header block can be marked as required to be understood and processed by the target SOAP node:

~~~java
SoapHeaderElement routing = soapResponse.getSoapHeader()
        .addHeaderElement(new QName(
                "urn:example:headers:v1", "RoutingHint"));
routing.setText("internal-route-a");
routing.setMustUnderstand(true);
// Set actor/role only when required by the protocol contract:
// routing.setActorOrRole("SOAP version-appropriate role/actor URI");
~~~

**Do not enable `mustUnderstand=true` merely because a Header feels "important".** If the targeted receiver does not understand/process a mandatory Header, the SOAP processing model requires responding with a **MustUnderstand Fault**. An optional correlation ID normally does not need this flag; routing/security headers may need it, but it must be designed into the contract between SOAP nodes.

`setActorOrRole(...)` specifies the target SOAP node/role according to the SOAP version. The URI and semantics depend on SOAP 1.1 vs SOAP 1.2; do not blindly assign an HTTP hostname here.

## 4. Reading SoapHeader and SoapHeaderElement from Requests

When receiving a request, you should:

- Identify the **exact QName**.
- Never assume the header is guaranteed to be present.
- Never silently pick the first header when **two headers share the same QName**.
- Validate the value against the contract, length limits, and allowed characters.
- Never treat client-supplied metadata as proof of authentication.

The helper below reads a **simple text header** and rejects duplicates:

~~~java
import java.util.Iterator;
import javax.xml.namespace.QName;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapHeaderElement;

public final class HeaderReader {
    public static String readOptionalText(SoapHeader header, QName expected) {
        if (header == null) {
            return null; // No SOAP Header present.
        }
        String found = null;
        boolean seen = false;

        Iterator<SoapHeaderElement> elements =
                header.examineAllHeaderElements();

        while (elements.hasNext()) {
            SoapHeaderElement current = elements.next();
            if (!expected.equals(current.getName())) {
                continue;
            }
            if (seen) {
                throw new IllegalArgumentException(
                        "Duplicate SOAP Header: " + expected);
            }
            seen = true;
            found = current.getText();
        }
        return found;
    }

    private HeaderReader() {}
}
~~~

Meaning:

- `examineAllHeaderElements()` provides an iterator over all header blocks.
- `current.getName()` is a QName, not a text prefix.
- `current.getText()` fits **simple text-only headers**.
- Returning `null` above can represent "header absent" if the contract treats input as plain text; if you need to distinguish an empty header from an absent one, return a result type with a **presence flag** rather than just `String`.

With `xs:string` data, whitespace in XML content may be part of the value. Do not call `trim()` by default and treat "empty after trim" as equivalent to empty per XSD: that is a separate **business normalization rule**. If the contract uses `xs:token` or another restriction, follow XML Schema whitespace rules and test in practice; when WS-Security signatures are present, do not alter signed XML to normalize it.

**API note:** header traversal and text-reading support depend on the SOAP provider integrated into Spring-WS; consult the JavaDoc/behavior of your runtime version when advanced features are needed. Do not force every header block into DOM just to compare prefixes.

### Are Empty, Missing, and Nil Headers Different?

Yes. For an application header defined in XSD:

~~~xml
<!-- CorrelationId header absent -->

<hdr:CorrelationId xmlns:hdr="urn:example:headers:v1"/>

<hdr:CorrelationId xmlns:hdr="urn:example:headers:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

An absent header, an empty element, and nil are three distinct XML cases. Whether nil is allowed depends on the XSD element's `nillable` attribute; rules for header presence/absence may also be governed by WSDL contracts, policies, and application logic. For a mandatory **non-empty** correlation ID, the text-reading helper must be followed by length/format validation rather than assuming element presence guarantees a valid value.

## 5. Complex Header Structures: XML Source Instead of Just getText

A header may contain multiple fields:

~~~xml
<hdr:RoutingInfo xmlns:hdr="urn:example:headers:v1">
    <hdr:TenantCode>tenant-a</hdr:TenantCode>
    <hdr:Channel>PARTNER_API</hdr:Channel>
</hdr:RoutingInfo>
~~~

With this structure, `getText()` may return text from child nodes but **does not preserve individual field identities**. Do not split text by spaces or rely on character positions. There are two appropriate approaches:

1. **JAXB/XSD binding:** declare the header element in the schema, generate JAXB classes for it, and marshal/unmarshal from XML `Source` with the exact QName.
2. **XML Source/DOM/StAX:** obtain the XML of `SoapHeaderElement` via supported APIs and parse it using namespace-aware tools enforcing schema constraints.

`SoapHeaderElement` provides capabilities to work with XML representations such as `Source`/`Result` through the SOAP abstraction/provider. When using these APIs, keep in mind it represents the **header block** content, not the full SOAP Envelope; XML construction must preserve the root element QName and child elements.

**Conceptual JAXB example:**

~~~java
// Schema generates a JAXB root class RoutingInfo with @XmlRootElement.
// The header block was previously retrieved from the SOAP message by exact QName.
JAXBContext jaxbContext = JAXBContext.newInstance(RoutingInfo.class);
Unmarshaller unmarshaller = jaxbContext.createUnmarshaller();
unmarshaller.setSchema(routingInfoSchema);
RoutingInfo info =
        (RoutingInfo) unmarshaller.unmarshal(routingHeader.getSource());
~~~

This is an abbreviated example (requiring appropriate Jakarta/Javax imports and declarations for `routingInfoSchema` and `routingHeader`). If the generated type lacks `@XmlRootElement`, the JAXB result may need to be read as `JAXBElement<RoutingInfo>` using the declared-type overload; do not force a wrong class cast. In long-lived applications, reuse `JAXBContext` carefully, create `Unmarshaller` per thread/invocation, and restrict XML external entities/resolvers.

### Parsing Untrusted XML Safely

If you create your own parser or transformer in an XML adapter, configure protections against **XXE/DTD/external entities**, enforce size/depth limits, and guard against resource exhaustion. With stream-backed `Source` instances, reading multiple times may lose data; never assume the XML parser supports rewinding.

If a SOAP Header is within a region signed or encrypted by WS-Security, do not perform arbitrary transformations **after signing** or before/after decryption/verification in violation of policy. Reading the Header in an endpoint must occur after the required security pipeline steps.

## 6. MessageContext: Where to Find Request and Response Headers

Spring-WS's `MessageContext` holds the request, response, and properties for a single invocation. From the context, an interceptor or suitable component can access:

~~~java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapMessage;

public void inspect(MessageContext context) {
    if (context.getRequest() instanceof SoapMessage request) {
        var inboundHeader = request.getSoapHeader();
        // Read headers of the incoming message.
    }

    if (context.hasResponse()
            && context.getResponse() instanceof SoapMessage response) {
        var outboundHeader = response.getSoapHeader();
        // Read / add headers of the outgoing response message.
    }
}
~~~

**Why check `hasResponse()` first?** In Spring-WS's default context implementation, `getResponse()` may **lazily initialize the response when called for the first time**. If you only want to observe whether a response already exists, calling `getResponse() != null` can mutate context state and interfere with message creation. When intentionally creating/writing a response, follow the lifecycle of endpoints/adapters and the SOAP stack.

### MessageContext Properties Are Not SOAP Headers

~~~java
context.setProperty("com.example.trace.requestId", "req-8f21");
~~~

This statement only sets **internal** metadata; the SOAP client cannot see it. To return that same ID in a Header, call `addHeaderElement(...)` on the **response `SoapMessage`**. Conversely, a client sending `hdr:CorrelationId` does not cause Spring-WS to automatically populate a `requestId` property. An adapter/interceptor must read the header, normalize/validate it, and explicitly set the property if needed.

## 7. Complete Example: Interceptor Reading Request Header and Adding Response Header

Suppose the system decides:

- Header `{urn:example:headers:v1}CorrelationId` is **optional** in requests.
- If absent, the server generates a new ID.
- If present, the ID must match `[A-Za-z0-9_-]{1,64}`; more than one Header with the same QName is rejected.
- Successful responses **and** SOAP Faults (when a response exists in the pipeline) may carry the correlation ID to aid reconciliation.
- The ID is strictly **observability metadata**, not proof of access rights or client identity.

`EndpointInterceptor` example:

~~~java
import java.util.Iterator;
import java.util.Collections;
import java.util.UUID;
import java.util.regex.Pattern;
import javax.xml.namespace.QName;

import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public final class CorrelationHeaderInterceptor
        implements EndpointInterceptor {

    private static final QName CORRELATION =
            new QName("urn:example:headers:v1", "CorrelationId");
    private static final String PROPERTY =
            CorrelationHeaderInterceptor.class.getName() + ".correlationId";
    private static final Pattern SAFE_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    @Override
    public boolean handleRequest(MessageContext context, Object endpoint) {
        if (!(context.getRequest() instanceof SoapMessage request)) {
            throw new IllegalStateException("Request is not SOAP");
        }

        String id = null;
        boolean seen = false;
        SoapHeader incomingHeader = request.getSoapHeader();
        Iterator<SoapHeaderElement> headers =
                incomingHeader == null
                        ? Collections.emptyIterator()
                        : incomingHeader.examineAllHeaderElements();
        while (headers.hasNext()) {
            SoapHeaderElement element = headers.next();
            if (!CORRELATION.equals(element.getName())) {
                continue;
            }
            if (seen) {
                throw new IllegalArgumentException(
                        "CorrelationId appears multiple times");
            }
            seen = true;
            id = element.getText();
        }

        if (!seen) {
            id = UUID.randomUUID().toString();
        } else if (id == null || !SAFE_ID.matcher(id).matches()) {
            throw new IllegalArgumentException(
                    "Invalid CorrelationId");
        }
        context.setProperty(PROPERTY, id);
        return true;
    }

    private void addHeaderIfPossible(MessageContext context) {
        if (!context.hasResponse()
                || !(context.getResponse() instanceof SoapMessage response)) {
            return;
        }
        Object value = context.getProperty(PROPERTY);
        if (!(value instanceof String id)) {
            return;
        }

        // Example assumes only this interceptor owns CorrelationId
        // on the response; in real integrations, check for duplicate headers.
        SoapHeaderElement header =
                response.getSoapHeader().addHeaderElement(CORRELATION);
        header.setText(id);
    }

    @Override
    public boolean handleResponse(MessageContext context, Object endpoint) {
        addHeaderIfPossible(context);
        return true;
    }

    @Override
    public boolean handleFault(MessageContext context, Object endpoint) {
        addHeaderIfPossible(context);
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        context.removeProperty(PROPERTY);
    }
}
~~~

This code uses Java 16+ pattern matching; `EndpointInterceptor` must be **registered in Spring-WS configuration** to take effect. The Java snippet illustrates lifecycle behavior, not a complete SOAP service configuration. Exceptions thrown from `handleRequest` must be mapped by an appropriate **SOAP Fault policy**; if an exception occurs before a response exists, the interceptor cannot guarantee adding the correlation ID to the Fault.

### Processing Flow with Header

~~~mermaid
sequenceDiagram
    participant Client as SOAP client
    participant Interceptor as CorrelationHeaderInterceptor
    participant Endpoint as Spring-WS @Endpoint
    Client->>Interceptor: SOAP Header: CorrelationId=req-8f21
    Interceptor->>Interceptor: Match QName, check duplicate/format
    Interceptor->>Interceptor: MessageContext.setProperty(id)
    Interceptor->>Endpoint: @RequestPayload GetOrderRequest
    Endpoint-->>Interceptor: GetOrderResponse or Fault
    Interceptor->>Interceptor: Add CorrelationId to response Header
    Interceptor-->>Client: SOAP response / Fault with Header when possible
    Note over Interceptor: afterCompletion cleans up property
~~~

### Why an Interceptor Is Not the Only Barrier

An `EndpointInterceptor` in the endpoint pipeline may **not execute** when a request is rejected before mapping: TLS handshake failure, unparseable XML, no matching endpoint, or gateway errors. Therefore, a requirement that "every HTTP/SOAP error must always include a CorrelationId Header" requires **multi-layered** observability, not relying solely on this interceptor.

## 8. Reading Headers Directly in an Endpoint via @SoapHeader

When an endpoint genuinely needs a business Header, Spring-WS provides the `@SoapHeader` annotation for method arguments on supported endpoint adapters:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.server.endpoint.annotation.SoapHeader;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";
    private final OrderService service;

    public OrderEndpoint(OrderService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request,
            @SoapHeader("{urn:example:headers:v1}CorrelationId")
                    SoapHeaderElement correlationHeader) {

        String correlationId = correlationHeader.getText();
        // Validate Header data per the business contract.
        return service.findOrder(request.getOrderId(), correlationId);
    }
}
~~~

**Conditions for this example:** JAXB request/response classes and the service already exist; the endpoint adapter configuration supports this injection; and the contract **requires the Header to be present** for this method. If the Header is optional, explicitly test how the argument resolver behaves when the Header is missing, or read via `MessageContext`/interceptor and handle absence yourself. Never call `getText()` on a reference assumed to always be non-null without verifying the path.

Advantage of `@SoapHeader`: the endpoint clearly declares a specific **business header** it expects without manually traversing the entire SOAP Envelope in every method.

Drawback: the endpoint depends directly on Spring SOAP APIs, which is acceptable at the **boundary adapter** but should not leak `SoapHeaderElement` into domain services. Convert values into validated Java DTOs/fields before invoking business logic.

### @SoapHeader vs @RequestPayload

~~~java
@RequestPayload GetOrderRequest request
@SoapHeader("{urn:example:headers:v1}CorrelationId")
        SoapHeaderElement header
~~~

The first parameter extracts the **Body payload** matching the request XSD; the second extracts a **Header block**. Placing `@RequestPayload` on `SoapHeaderElement` or looking for a header inside `GetOrderRequest` when the Body schema does not describe it crosses boundaries incorrectly.

## 9. SOAP Client: Adding Headers via WebServiceTemplate

A Spring-WS client using `WebServiceTemplate` can add SOAP Headers in a `WebServiceMessageCallback` before sending the request:

~~~java
import javax.xml.namespace.QName;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public final class OrderSoapClient {
    private final WebServiceTemplate template;

    public OrderSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object getOrder(GetOrderRequest request, String correlationId) {
        return template.marshalSendAndReceive(request, message -> {
            if (!(message instanceof SoapMessage soap)) {
                throw new IllegalStateException("SOAP message required");
            }
            SoapHeaderElement element = soap.getSoapHeader()
                    .addHeaderElement(new QName(
                            "urn:example:headers:v1", "CorrelationId"));
            element.setText(correlationId);
        });
    }
}
~~~

This snippet assumes `WebServiceTemplate` has an appropriate marshaller/unmarshaller (such as `Jaxb2Marshaller`) and default URI or endpoint path configured, and generated `GetOrderRequest` has supported root binding. For an XJC model requiring `JAXBElement`, the client must use the appropriate root object factory; do not edit generated classes.

**Before sending**, the client should validate the format/length of `correlationId` and avoid putting sensitive data in it. `WebServiceMessageCallback` runs on the client side while the request message is being prepared; it does not create Headers on the server.

### SOAPAction and Header Are Two Different Mechanisms

In SOAP 1.1, if the WSDL defines a SOAPAction, you can pass an appropriate callback such as `SoapActionCallback` or combine callbacks per the client API; **do not create** a SOAP Header block named `SOAPAction` to replace the HTTP `SOAPAction` header.

In SOAP 1.2, action may live in the `application/soap+xml` media type parameter; in WS-Addressing, `wsa:Action` is a separate SOAP Header. They serve distinct roles and must not be conflated merely because both contain the word "action".

## 10. Reading Headers on the SOAP Client Response

When the client needs to reconcile the `CorrelationId` returned by the server, you can place that logic in a `ClientInterceptor` to inspect the SOAP response within the same exchange:

~~~java
import org.springframework.ws.client.support.interceptor.ClientInterceptor;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapMessage;

public class CorrelationResponseInterceptor
        implements ClientInterceptor {

    @Override
    public boolean handleRequest(MessageContext context) {
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext context) {
        if (context.hasResponse()
                && context.getResponse() instanceof SoapMessage response) {
            String id = HeaderReader.readOptionalText(
                    response.getSoapHeader(), HeaderNames.CORRELATION_ID);
            // Feed id into the application's designed tracing mechanism.
            // Do not assume this id proves server identity.
        }
        return true;
    }

    @Override
    public boolean handleFault(MessageContext context) {
        return handleResponse(context);
    }

    @Override
    public void afterCompletion(MessageContext context, Exception ex) {
        // Clean up client-side data if needed.
    }
}
~~~

The example requires registering `ClientInterceptor` on `WebServiceTemplate` per your actual client configuration. Whether the framework/client mapping handles Faults before or after another callback should be verified with integration tests on your target version; do not assume `handleResponse` alone suffices when reading Headers accompanying a SOAP Fault.

**Note on SOAP response Headers:** the contract may require a correlation ID **both on success and on Fault**. Test every server branch because response/fault interceptors can fire under different conditions, and errors occurring before SOAP message creation may produce no Header at all.

## 11. mustUnderstand, actor, role, and relay

SOAP Headers include mechanisms to control **which node a header block targets** and whether the target node must understand it.

### 11.1. SOAP 1.1

Example:

~~~xml
<soapenv:Header
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:hdr="urn:example:headers:v1">
    <hdr:RoutingHint
        soapenv:mustUnderstand="1"
        soapenv:actor="http://schemas.xmlsoap.org/soap/actor/next">
        route-a
    </hdr:RoutingHint>
</soapenv:Header>
~~~

In SOAP 1.1:

- `soapenv:mustUnderstand="1"` means the header block **must be understood/processed** by the SOAP node it targets; `"0"` means optional.
- `soapenv:actor` identifies the role/node receiving the header; `http://schemas.xmlsoap.org/soap/actor/next` means the header targets the next node per the processing model.
- A header without `actor` normally targets the **ultimate receiver**.

**Do not return a MustUnderstand Fault simply upon seeing an unfamiliar header.** You must check whether the header **targets the current SOAP node** and has mandatory `mustUnderstand`. An intermediary does not necessarily process a header meant only for the final recipient.

### 11.2. SOAP 1.2

SOAP 1.2 changes the Envelope namespace and uses `role` instead of `actor`. It also defines `relay` for certain intermediary processing scenarios:

~~~xml
<env:Header
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:hdr="urn:example:headers:v1">
    <hdr:RoutingHint
        env:mustUnderstand="true"
        env:role="http://www.w3.org/2003/05/soap-envelope/role/next"
        env:relay="true">
        route-a
    </hdr:RoutingHint>
</env:Header>
~~~

Key points:

| Criterion | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Header target | `actor` | `role` |
| Mandatory understanding value | `mustUnderstand="1"` | `mustUnderstand="true"` or corresponding lexical boolean |
| `relay` mechanism | No SOAP 1.2 `relay` attribute | Yes, follows the SOAP 1.2 processing model |
| "Header not understood" Fault | SOAP 1.1 MustUnderstand Fault | `env:MustUnderstand` with SOAP 1.2 Fault structure |

**Attributes must be written in the exact SOAP version namespace.** Do not take SOAP 1.1's `soapenv:actor` and insert it into a SOAP 1.2 message. Likewise, do not treat `relay=true` as "forward every Header" without evaluating node roles, targeting, and processed state.

### 11.3. role/mustUnderstand Values Are Not Authorization Decisions

A client can set `mustUnderstand` or send a header named `AdminRoute`. That does not prove the sender has administrative privileges. Authorization decisions must rely on **verified identity/claims**, service policies, and business authorization, not untrusted routing metadata.

## 12. Including Headers in XSD/WSDL Contracts When Interoperability Is Needed

An application header that partners are required to send should have a **clear schema and contract documentation**. Example defining a dedicated element for CorrelationId:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:headers:v1"
           xmlns:hdr="urn:example:headers:v1"
           elementFormDefault="qualified">
    <xs:element name="CorrelationId">
        <xs:simpleType>
            <xs:restriction base="xs:string">
                <xs:minLength value="1"/>
                <xs:maxLength value="64"/>
                <xs:pattern value="[A-Za-z0-9_-]+"/>
            </xs:restriction>
        </xs:simpleType>
    </xs:element>
</xs:schema>
~~~

In WSDL 1.1, a header can be described in the SOAP binding with `soap:header`, referencing a `wsdl:message` and `wsdl:part`:

~~~xml
<!-- Illustrative excerpt; prefixes/binding definitions already declared. -->
<wsdl:message name="TrackingHeaderMessage">
    <wsdl:part name="correlation"
               element="hdr:CorrelationId"/>
</wsdl:message>

<wsdl:binding name="OrdersSoap11Binding"
              type="tns:OrdersPortType">
    <soap:binding style="document"
                  transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
        <soap:operation soapAction="urn:example:orders:GetOrder"/>
        <wsdl:input>
            <soap:body use="literal"/>
            <soap:header message="tns:TrackingHeaderMessage"
                         part="correlation"
                         use="literal"/>
        </wsdl:input>
        <wsdl:output>
            <soap:body use="literal"/>
            <soap:header message="tns:TrackingHeaderMessage"
                         part="correlation"
                         use="literal"/>
        </wsdl:output>
    </wsdl:operation>
</wsdl:binding>
~~~

The snippet above is **not a complete WSDL**: `definitions` must declare `wsdl`, `soap`, `tns`, `hdr` namespaces, the Header schema section, input/output Body messages, `portType`, and `service`/`port`. This template illustrates separating **Header binding** from **Body binding** in contract-first design.

**Do not assume `@PayloadRoot` routes by WSDL `soap:header`.** `@PayloadRoot` typically relies on the Body root element. Headers can be inspected separately using `@SoapHeader` or a suitable interceptor/argument resolver; routing by SOAPAction or WS-Addressing are separate strategies.

### Declaring Headers in WSDL Does Not Automatically Validate Every Server Header

Having an XSD/WSDL element does not mean the runtime automatically validates every SOAP Header. `PayloadValidatingInterceptor` can be configured to validate the Body payload, but **you should not infer that it validates all custom Headers**. If Header validation is required, use a dedicated schema-aware binding/validator and test negative cases.

Similarly, WSDL `soap:header` only describes message packaging/binding; it does not replace **WS-SecurityPolicy** or runtime `mustUnderstand` handling and authentication. Partners may use different SOAP stacks, so verify code generation and Header handling with actual clients.

## 13. WS-Security Header: Handled Differently from Ordinary Metadata Headers

A secured SOAP request may contain a structure like:

~~~xml
<soapenv:Header
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">
    <wsse:Security soapenv:mustUnderstand="1">
        <!-- Security token, timestamp, signature generated by the security stack. -->
    </wsse:Security>
</soapenv:Header>
~~~

This is a **Header syntax snippet**, not a complete or policy-valid WS-Security message: `wsse:Security` is missing actual tokens/signatures. The namespace URI must match the OASIS specification. Inner structures may include `wsu:Timestamp`, `wsse:UsernameToken`, `ds:Signature`, or encryption info per agreed policy.

Even though `wsse:Security` is XML-wise a SOAP Header block, **never use `SoapHeaderElement.getText()` to inspect UsernameToken/Signature and mark the request "authenticated"**. The security stack must verify:

- XML signatures and which parts are **actually signed** (preventing signature wrapping or wrong-node selection).
- Timestamp, validity window, and replay prevention per policy.
- X.509 certificates/truststore, trust chains, key usage, and identity mapping.
- UsernameToken or other tokens per profile, algorithm, and configuration.
- Body/header encryption/decryption in the agreed processing order.

In Spring-WS, components such as **`Wss4jSecurityInterceptor`** are configured to enforce the appropriate policy. Only after security verification succeeds should the application use the trusted result for authorization; never trust a client-supplied `authenticated=true` property or mark authentication prior to verification.

### SOAP Headers Do Not Replace TLS/mTLS

TLS protects the connection between client and endpoint/proxy; mTLS uses certificates to authenticate the connection at the transport layer. WS-Security handles integrity, authentication, and/or confidentiality at the **SOAP message** layer per policy. Having a Header containing `CorrelationId` or `Security` does not prove TLS is enabled; conversely, valid TLS does not guarantee a custom Header conforms to XSD.

### Caution When Modifying Signed Headers

If a SOAP Header or Body is part of signed data, modifying its contents **after signing** can invalidate the signature. An interceptor adding a correlation header must be ordered appropriately relative to message signing; if the new Header is required to be signed, include it in the signing policy configuration.

## 14. Receiving Invalid Headers: Choosing SOAP Faults and Logging

A custom header may violate the contract:

| Error | Example | Designed Response |
| --- | --- | --- |
| **Missing required Header** | `CorrelationId` absent when partner contract requires it | Return client/request error per SOAP policy |
| **Duplicate QName** | Two `hdr:CorrelationId` elements | Reject or apply explicit contract rule; avoid arbitrary choice |
| **Wrong Header namespace** | `urn:example:headers:v2` instead of v1 | Do not treat as the same Header; consider version negotiation |
| **Schema-invalid value** | ID exceeds limit, unexpected characters | Validate and return contract error |
| **Invalid MustUnderstand** | Mandatory header targeting a node that doesn't understand it | Return MustUnderstand Fault per SOAP version |
| **Wrong role/actor** | Header targets a different intermediary | Respect SOAP processing model |
| **Invalid WS-Security** | Invalid signature/timestamp/token | Reject per security policy; do not run business logic |
| **No SOAP response** | TLS/proxy error before Spring-WS | Transport error; cannot guarantee returning SOAP Header/Fault |

Example SOAP 1.1 Fault structure:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
    <soapenv:Body>
        <soapenv:Fault>
            <faultcode>soapenv:Client</faultcode>
            <faultstring>Invalid CorrelationId</faultstring>
        </soapenv:Fault>
    </soapenv:Body>
</soapenv:Envelope>
~~~

This is an example of a **business/protocol Fault for an invalid Header**, not necessarily the exact Fault Spring-WS automatically returns if an interceptor throws `IllegalArgumentException`. Configure an appropriate exception resolver or handler to map errors to contract-compliant SOAP Faults. For an unhandled mandatory `mustUnderstand`, return a **MustUnderstand Fault** matching the SOAP version instead of an ordinary business fault.

SOAP 1.2 uses `Code`, `Reason`, `Detail` and rules differing from SOAP 1.1. Do not copy SOAP 1.1 structures verbatim into SOAP 1.2.

**Logging:** prefer logging the validated correlation ID, QName, role, error type, and processing duration. Never dump the entire SOAP Header if it contains tokens, signatures, certificate assertions, or sensitive data. In multi-tenant systems, a client-provided correlation ID must not be assumed globally unique or unconditionally trustworthy without rules.

## 15. Testing Headers on Both Endpoint and Client

A unit test on a Java service does not prove SOAP Headers are serialized properly or read by the right QName. You must test against **actual SOAP messages**.

### 15.1. Recommended Test Matrix

| Scenario | Input | Expected Outcome |
| --- | --- | --- |
| Standard Header | `hdr:CorrelationId=req-8f21` | Interceptor/endpoint reads exact QName and value |
| Prefix changed | `h:CorrelationId` with same URI | Header still recognized |
| Namespace URI changed | `urn:example:headers:v2` | Not treated as v1 header |
| Missing optional Header | No CorrelationId | Server generates new ID per example |
| Missing required Header | Missing header required by contract | Controlled contract error |
| Empty value | `<hdr:CorrelationId/>` | Rejected if rules disallow empty values |
| Duplicate Header | Two blocks with same QName | Not chosen arbitrarily; error per policy |
| Content with XML characters | ID contains `&`/`<` | Escaped properly when created, then validated and potentially rejected by format |
| Other Header | `hdr:RoutingHint` present | Not mistaken for CorrelationId |
| Successful response | Server produces `GetOrderResponse` | Includes Header when configured |
| Business SOAP Fault | Endpoint throws handled error | Header present on Fault if pipeline supports and policy requires |
| Pre-dispatcher error | HTTP/TLS/XML parse failure | Do not expect interceptor to emit SOAP Header |
| `mustUnderstand` | Mandatory targeted header unsupported by node | Fault per SOAP processing model |
| Invalid WS-Security | Invalid signature/token/timestamp | Business logic skipped; appropriate security Fault/policy |
| Client interoperability | Java/.NET/ESB client from WSDL | Agrees on QName/Body/Header/binding |

### 15.2. `MockWebServiceClient` for Server Endpoints

`MockWebServiceClient` in Spring-WS can send SOAP requests with Headers, for instance via APIs that build a SOAP Envelope from an XML source supported by your library version, or via a custom request creator. Verify:

1. The interceptor is registered in the test `ApplicationContext`.
2. The `CorrelationId` Header has the right QName and is stored into `MessageContext`.
3. The Body request dispatches to the right `@PayloadRoot`.
4. The actual SOAP response/Header or SOAP Fault contains the expected details.
5. Two separate requests carry distinct correlation IDs without sharing context state.

If a test only uses the `withPayload(...)` helper, note that it creates the **Body payload** and does not necessarily build a request with custom SOAP Headers; use an appropriate helper/request creator to truly test Headers.

### 15.3. `MockWebServiceServer` for SOAP Clients

With `WebServiceTemplate`, `MockWebServiceServer` can verify that the client creates a SOAP request with header blocks of the expected QName/content, and then return a response or Fault for the client to handle. This is a **client-side** test and does not replace server endpoint testing.

Real integration tests remain necessary when deploying TLS/mTLS, reverse proxies, WS-Security, WSDL imports, SOAP 1.1/1.2, and clients built on other technologies.

### 15.4. Do Not Compare XML Simply as Byte Strings

The following header blocks share the same QName:

~~~xml
<h:CorrelationId xmlns:h="urn:example:headers:v1">req-8f21</h:CorrelationId>
<trace:CorrelationId xmlns:trace="urn:example:headers:v1">req-8f21</trace:CorrelationId>
~~~

Because XML prefixes can vary, use a **namespace-aware** parser, XPath with a namespace context, DOM/JAXB, or assertions on QName and text content. When testing WS-Security signatures, run actual canonicalization and verification rather than substituting XML string comparisons.

## 16. Troubleshooting Common SoapHeader Issues

| Symptom | Possible Cause | First Check |
| --- | --- | --- |
| `getSoapHeader()` has Header but ID isn't read | Wrong QName/local name/namespace URI | Log QNames of filtered Header blocks |
| Changing prefix breaks code | Regex or `nodeName` prefix matching | Compare `QName` or `namespaceURI/localName` |
| Client doesn't receive Header despite `setProperty` | Confusing internal property with message Header | Check `response.getSoapHeader().addHeaderElement` |
| Header appears twice | Multiple interceptors/endpoints add the block | Assign a single owner; check for duplicates before adding |
| Header present on success response, absent on Fault | `handleFault` unhandled or Fault created at another layer | Inspect pipeline/exception resolver |
| `getResponse()` makes response "appear" early | Calling lazy getter to check existence | Call `hasResponse()` first |
| SOAP client reports MustUnderstand | Flag set true but receiver doesn't understand Header or role mismatches | Inspect Header QName, role/actor, SOAP version |
| SOAP 1.1 Header sent to SOAP 1.2 fails | Wrong Envelope namespace, actor/role/attribute | Check WSDL binding and SOAP version |
| Complex Header parsed incorrectly | Using `getText()` on multi-element XML | Read `Source` with namespace-aware JAXB/DOM |
| Server marks authenticated just because `Security` exists | Skipping signature/token verification | Use proper security interceptor/policy |
| JAXB payload valid yet Header invalid | Schema validation only checks Body | Add dedicated validation for custom Headers |
| SOAP response signature fails after adding Header | Header modified after signing step | Inspect signing/marshaling/interceptor order |

### Troubleshooting Workflow

~~~mermaid
flowchart TD
    A["SOAP request via transport"] --> B{"Envelope parsed?"}
    B -->|No| C["Check XML, SOAP version, parser"]
    B -->|Yes| D{"Correct SOAP Header QName?"}
    D -->|No| E["Compare namespace URI + local name"]
    D -->|Yes| F{"Header targets current node/role?"}
    F -->|No| G["Check actor/role, mustUnderstand"]
    F -->|Yes| H{"Header contract/verified?"}
    H -->|No| I["Validation or WS-Security policy"]
    H -->|Yes| J["MessageContext / endpoint processes"]
    J --> K{"Response Header created?"}
    K -->|No| L["Check response vs Fault, interceptor registration"]
    K -->|Yes| M["Test real client, WSDL/binding/interoperability"]
~~~

## 17. Self-Assessment Exercises

### Exercise 1 — Creating a Header with the Right QName

Write a `WebServiceMessageCallback` that adds `CorrelationId` to a SOAP request; use `new QName("urn:example:headers:v1", "CorrelationId")`. Inspect the generated XML and explain why the prefix may differ from `hdr` in the example while the message remains valid.

### Exercise 2 — Reading Headers in an Interceptor

Write an `EndpointInterceptor` that iterates over all Header blocks, accepts only `CorrelationId` with the right QName, detects duplicates, and validates a length of 1–64 characters. If missing, generate a UUID; if invalid, map the error to a SOAP Fault per policy.

### Exercise 3 — Distinguishing Correlation ID Storage Locations

Compare `MessageContext.setProperty(...)`, `SoapHeader.addHeaderElement(...)`, and the HTTP header `X-Correlation-ID`. In each case, how long does the data live and can the client see it?

### Exercise 4 — Complex Headers

Design an XSD for `RoutingInfo` containing `TenantCode` and `Channel`. Explain why `SoapHeaderElement.getText()` is insufficient for safe mapping, then choose JAXB/XSD binding or a namespace-aware parser to read it.

### Exercise 5 — SOAP Processing Model

Create two SOAP messages: SOAP 1.1 using `actor` and SOAP 1.2 using `role`/`relay`; each message includes a `mustUnderstand` header. Identify which SOAP node is responsible and when a MustUnderstand Fault must be returned.

### Exercise 6 — SOAP Header and WS-Security

A partner sends `wsse:Security` with a UsernameToken, but the signature or timestamp is invalid. Does seeing that XML element alone allow the application to treat the caller as authenticated? Describe the required controls and interceptor placement.

### Exercise 7 — Fault and Interoperability Testing

Write tests for a successful SOAP request and a SOAP Fault, verifying the correlation header on the response. Next, generate a client from a WSDL with `soap:header` and test with at least one client on another technology stack to confirm shared understanding of QName, optional/required rules, and mustUnderstand.

## 18. Design and Implementation Checklist

| Check | Acceptance Criteria |
| --- | --- |
| **QName** | Header block has exact namespace URI/local name, not relying on prefix |
| **Contract** | Required or complex headers are clearly described via XSD/WSDL/policy when needed |
| **Data source** | SOAP Header distinguished from Body, HTTP Header, and MessageContext property |
| **Serialization** | Uses `SoapHeader.addHeaderElement`/JAXB/XML APIs; no raw string concatenation |
| **Presence** | Handles missing, empty, nil, and duplicate Headers per contract |
| **SOAP version** | `actor` (1.1), `role`/`relay` (1.2), and `mustUnderstand` match SOAP version |
| **Server pipeline** | Interceptor/endpoint registered, reads request properly, and edits response properly |
| **Client pipeline** | WebServiceTemplate callback and client interceptor handle request/response/Fault |
| **Security** | Verifies tokens/signatures/certificates per WS-Security; hardens XML parser; logs no secrets |
| **Fault** | Distinguishes business validation, MustUnderstand, security, and transport errors |
| **Interoperability** | Tests published WSDL/XSD, SOAP 1.1/1.2, QNames, and diverse clients |

**Conclusion:** `SoapHeader` is the container for header blocks in a SOAP message; `SoapHeaderElement` is **a Header element with a QName, content, and SOAP attributes**. In Spring-WS, you can retrieve them from `SoapMessage` via `MessageContext`, read them in interceptors or endpoints using `@SoapHeader`, and create Headers on responses or SOAP clients using `addHeaderElement(...)`. To keep a **SPRING_WEB_SERVICES** system interoperable and secure, distinguish Headers from Body/HTTP/context properties, handle `mustUnderstand` and actor/role per SOAP version, manage duplicate or missing Headers, describe contracts in XSD/WSDL, and apply proper WS-Security/validation. When these boundaries are respected, SOAP Headers become a clear coordination tool rather than a hard-to-diagnose source of integration failures.
