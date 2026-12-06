# Handling mustUnderstand via SoapEndpointInterceptor

When a SOAP client sends an element inside `SOAP Header` with `mustUnderstand="1"`, it is not merely attaching extra data. It requires that **the receiving SOAP node understand and process that header if the header targets that node**. If no component takes responsibility for handling it, the receiver must report a **`MustUnderstand` SOAP Fault** protocol error instead of silently ignoring it.

In **Spring Web Services (Spring-WS)**, the `SoapEndpointInterceptor` interface is a key extension point for declaring which SOAP Headers an interceptor recognizes. This lesson belongs to the **Headers and Context** chapter of the **SPRING_WEB_SERVICES** module. The context is **contract-first** SOAP service development: designing XSD/WSDL, JAXB mapping, building endpoints and SOAP clients, handling SOAP Faults/interceptors, protecting XML/WS-Security, verifying certificates, and testing interoperability in enterprise system integrations.

This lesson clearly distinguishes **being declared as understanding a header** from **actually validating and enforcing the header**, explains SOAP 1.1/1.2 `actor/role`, and builds an example featuring `SoapEndpointInterceptor#understands(...)`, `handleRequest(...)`, and wire-level testing.

Java examples use modern Spring-WS on Java 17+, the Jakarta ecosystem for JAXB/SAAJ, and SOAP 1.1 unless SOAP 1.2 is explicitly specified. URIs, operations, and endpoints below are illustrative; your partner's contract is always authoritative.

## 1. How Does SOAP Header Differ from SOAP Body and HTTP Header?

A SOAP 1.1 request may look like:

```xml
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:o="https://example.org/orders/v1"
            xmlns:m="https://example.org/orders/meta/v1">
    <s:Header>
        <m:RequestContext s:mustUnderstand="1">
            <m:correlationId>req-2026-501</m:correlationId>
            <m:sourceSystem>warehouse-app</m:sourceSystem>
        </m:RequestContext>
    </s:Header>
    <s:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </s:Body>
</s:Envelope>
```

In this example:

- `o:GetOrderRequest` is the **business payload** inside SOAP Body; Spring-WS can route it via `@PayloadRoot` and map it via JAXB.
- `m:RequestContext` is a **SOAP Header block**; its QName is `{https://example.org/orders/meta/v1}RequestContext`.
- `s:mustUnderstand="1"` is an **attribute in the SOAP Envelope namespace**, not a `mustUnderstand` field in the business XSD of `RequestContext`.
- `correlationId` and `sourceSystem` are metadata content. They do not by themselves prove client identity or access permissions.
- An HTTP header such as `SOAPAction` or `X-Correlation-ID` sits **outside** the SOAP Envelope, at the transport layer.

**The XML prefix is not the header identifier.** Changing `m` to `meta` yields the same QName if the namespace URI and local name remain unchanged. Changing the namespace URI while keeping local name `RequestContext` produces a different header.

### 1.1. Which Layer Is Responsible?

| Component | Role |
| --- | --- |
| SOAP client | Constructs Envelope/Body/Header and sets `mustUnderstand` per contract |
| `WebServiceMessageFactory` / `SoapMessageFactory` | Creates and reads SOAP messages matching the SOAP version |
| `SoapMessageDispatcher` / Spring-WS infrastructure | Applies dispatch rules and mustUnderstand handling per Spring-WS mechanics |
| `SoapEndpointInterceptor` | Declares SOAP header understanding and processes headers in the interceptor lifecycle |
| `@Endpoint` | Executes business logic after the request is dispatched and required checks pass |
| XSD validator | Validates structure/types/namespaces of payloads or headers when configured |
| WS-Security interceptor | Verifies tokens, signatures, timestamps, certificates, and policies per config |
| HTTP transport | Carries bytes, HTTP statuses/headers, and TLS connections |

No single interceptor that "knows a header name" automatically replaces XSD validation, signature verification, authorization, and replay protection layers.

## 2. SOAP `mustUnderstand` Semantics

### 2.1. Mandatory-to-Understand Headers

`mustUnderstand` is a standard attribute of a **SOAP Header block**. It states that the targeted node must **understand and properly process the semantics** of the header; if unable to do so, the node must not proceed with the message as though no requirement existed.

SOAP 1.1 typically writes:

```xml
<m:RequestContext
    xmlns:m="https://example.org/orders/meta/v1"
    xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
    s:mustUnderstand="1">
    <m:correlationId>req-2026-501</m:correlationId>
</m:RequestContext>
```

If the attribute is absent or false, the **MustUnderstand** rule does not force the node to process that block. However, the **application contract** may still require the header; a missing or malformed header can still be rejected under other business rules or security policies.

**Do not confuse:**

1. **Header presence**: the element appears inside SOAP Header.
2. **mustUnderstand**: the receiving node has an obligation to understand and process it when targeted.
3. **XSD validity**: whether the XML content of the header conforms to the schema.
4. **Trustworthiness**: whether the header data is authenticated for origin, integrity, and authorization.

A header can satisfy (1) and (2) while still violating (3) or (4).

### 2.2. How Do SOAP 1.1 and SOAP 1.2 Differ?

| Feature | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope Namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Processing obligation attribute | `s:mustUnderstand` | `env:mustUnderstand` |
| Common true value | `1` | `true` or `1` |
| Common false value | `0` | `false` or `0` |
| Target node designation | `actor` | `role` |
| Forwarding unprocessed headers | Per SOAP 1.1 rules | SOAP 1.2 also defines the `relay` attribute |
| Fault code when not understood | `MustUnderstand` in SOAP 1.1 | `env:MustUnderstand` in SOAP 1.2 |

Do not use the SOAP 1.1 Envelope namespace for a SOAP 1.2 message. Even if the business element `m:RequestContext` is identical, the **SOAP version** governs `mustUnderstand`, role, Faults, and HTTP binding.

SOAP 1.2 example:

```xml
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope"
              xmlns:m="https://example.org/orders/meta/v1"
              xmlns:o="https://example.org/orders/v1">
    <env:Header>
        <m:RequestContext env:mustUnderstand="true">
            <m:correlationId>req-2026-501</m:correlationId>
        </m:RequestContext>
    </env:Header>
    <env:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </env:Body>
</env:Envelope>
```

### 2.3. When Does a `MustUnderstand` Fault Occur?

The core condition: **a SOAP Header block targets the processing node, is marked mustUnderstand=true, and the node does not understand/process that block**.

For example, the client sends:

```xml
<s:Header xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
          xmlns:x="https://example.org/unknown/v1">
    <x:SpecialRouting s:mustUnderstand="1">
        <x:route>A</x:route>
    </x:SpecialRouting>
</s:Header>
```

If the server has no component taking responsibility for `{https://example.org/unknown/v1}SpecialRouting` and the header targets the current server, the request must be rejected with the corresponding protocol error. Never assume "process the Body first and ignore unknown Headers".

Conversely, **a header without mustUnderstand** may be ignored per SOAP semantics unless specified otherwise by WSDL/policy/application rules. A SOAP Fault for a **missing contract-required header** differs from a `MustUnderstand` SOAP Fault for **not understanding a sent header**.

## 3. `actor` and `role`: Which Node Is the Header For?

In practice, a SOAP message can traverse multiple nodes:

```mermaid
flowchart LR
    C["SOAP client"] --> G["SOAP intermediary / gateway"]
    G --> E["Spring-WS endpoint"]
    H1["Header for gateway"] -.-> G
    H2["Header for ultimate receiver"] -.-> E
```

A header with `mustUnderstand="1"` does not automatically force **every** node along the path to understand it. The obligation applies when the header **targets** that node via `actor` (SOAP 1.1) or `role` (SOAP 1.2).

### 3.1. SOAP 1.1 `actor`

SOAP 1.1 supports the `s:actor` attribute, for example:

```xml
<m:GatewayContext
    xmlns:m="https://example.org/gateway/v1"
    xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
    s:actor="http://schemas.xmlsoap.org/soap/actor/next"
    s:mustUnderstand="1">
    <m:routeKey>zone-a</m:routeKey>
</m:GatewayContext>
```

The value `.../actor/next` targets the next SOAP node under SOAP 1.1. A header omitting `actor` normally targets the **ultimate receiver**. Do not assume a plain HTTP API Gateway processes SOAP according to intermediary rules; this behavior applies only when that component genuinely acts as a SOAP node.

### 3.2. SOAP 1.2 `role`

SOAP 1.2 defines standard roles such as `next`, `ultimateReceiver`, and `none`, alongside application-defined roles. The `relay` attribute governs forwarding qualifying headers per SOAP 1.2 rules; it **does not** turn an un-understood `mustUnderstand` header into one permitted to be silently accepted.

When designing with Spring-WS:

- Determine whether the Spring-WS server acts as the **ultimate receiver** or whether a SOAP intermediary performs separate processing.
- Do not claim responsibility for every header merely because `mustUnderstand=1`.
- If routing by `actor/role`, ensure the dispatcher/interceptors and gateway are configured with matching roles.
- Test both headers targeting the current node and headers meant for other nodes. Processing/forwarding behavior must follow the SOAP version and real topology.

## 4. Spring-WS Recognizes Headers via `SoapEndpointInterceptor`

### 4.1. The SOAP-Specific Interface

Spring-WS provides `org.springframework.ws.soap.server.SoapEndpointInterceptor`, a specialization of `EndpointInterceptor`. Beyond standard lifecycle callbacks, it defines:

```java
boolean understands(SoapHeaderElement header);
```

Meaning: the interceptor answers **whether it understands this specific SOAP header**. The dispatcher can consult that declaration when enforcing `mustUnderstand` processing rules.

Related methods:

| Method | Question It Answers |
| --- | --- |
| `understands(SoapHeaderElement)` | "Which SOAP headers does this interceptor recognize and take responsibility for?" |
| `handleRequest(MessageContext, Object)` | "When handling the request, will I validate/enforce the header and decide whether to proceed?" |
| `handleResponse(MessageContext, Object)` | "Do I process or append anything on the response?" |
| `handleFault(MessageContext, Object)` | "Do I handle anything when the response is a SOAP Fault?" |
| `afterCompletion(MessageContext, Object, Exception)` | "Is any resource cleanup required after processing?" |

**Crucial point:** `understands(...)` is **not** a function that verifies signatures, unmarshals, validates content, or authorizes access; it only declares header understanding. Returning `true` while `handleRequest(...)` fails to actually process the header properly violates the semantic contract of `mustUnderstand`.

### 4.2. Typical Lifecycle

```mermaid
flowchart TD
    A["SOAP Envelope parsed"] --> B["Analyze Header / role"]
    B --> C{"Mandatory header<br/>targeting this node?"}
    C -->|No| D["Continue pipeline per config"]
    C -->|Yes| E{"Any component understands header?"}
    E -->|No| F["SOAP Fault MustUnderstand"]
    E -->|Yes| G["Interceptor processes and validates"]
    G --> H{"Header valid and authorized?"}
    H -->|No| I["Request/security Fault per policy"]
    H -->|Yes| D
    D --> J["Business endpoint"]
```

This diagram shows **logical responsibilities**, not a guarantee that every callback fires in identical order across all Spring-WS versions. `understands(...)` is consulted by the dispatcher in its mustUnderstand handling, while `handleRequest(...)` participates in the interceptor chain; verify exact configuration and runtime behavior of your Spring-WS version with tests.

If a header **is recognized as understood** yet contains a malformed value, emit an appropriate **validation or security error**, rather than pretending the interceptor "did not understand the QName" just because `correlationId` is blank.

## 5. Designing a Contract-Compliant Metadata Header

Suppose the `GetOrder` service requires metadata to trace requests across systems. Separating Body and Header clarifies semantics:

**Body:** `GetOrderRequest` holds the order ID.

```xml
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

**Header:** `RequestContext` holds correlation ID and source system:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/orders/meta/v1"
           elementFormDefault="qualified">
    <xs:element name="RequestContext">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="correlationId" type="xs:string"/>
                <xs:element name="sourceSystem" type="xs:string"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Using non-overlapping QNames:

```text
Body:   {https://example.org/orders/v1}GetOrderRequest
Header: {https://example.org/orders/meta/v1}RequestContext
```

### 5.1. Declaring `soap:header` in WSDL

WSDL 1.1 lets `wsdl:binding` attach a message part to the SOAP Header:

```xml
<!-- Fragment in WSDL 1.1, assuming prefixes are already declared. -->
<wsdl:message name="RequestContextMessage">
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
                message="tns:RequestContextMessage"
                part="context"
                use="literal"/>
        </wsdl:input>
        <wsdl:output>
            <soap:body use="literal"/>
        </wsdl:output>
    </wsdl:operation>
</wsdl:binding>
```

This is an instructional fragment, not a standalone WSDL: it needs `wsdl:definitions`, namespaces, `wsdl:types`, and complete `wsdl:portType/message` input/output declarations. `soap:header` describes a Header block used per the binding. It **does not automatically add `mustUnderstand="1"` to every message**, guarantee the client sends the header, or auto-configure `SoapEndpointInterceptor`.

To enforce metadata processing, combine **WSDL/policy/integration agreements**, SOAP attributes on sent messages, and server-side validation logic. Simple WSDL generation from XSDs does not necessarily emit custom `soap:header` declarations; inspect the actual published WSDL document.

## 6. JAXB Class for `RequestContext`

So the interceptor does not assemble XML strings manually, map the header element to Java:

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
@XmlType(propOrder = {"correlationId", "sourceSystem"})
public class RequestContext {
    @XmlElement(
        namespace = "https://example.org/orders/meta/v1",
        required = true)
    private String correlationId;

    @XmlElement(namespace = "https://example.org/orders/meta/v1")
    private String sourceSystem;

    public RequestContext() { }

    public RequestContext(String correlationId, String sourceSystem) {
        this.correlationId = correlationId;
        this.sourceSystem = sourceSystem;
    }

    public String getCorrelationId() {
        return correlationId;
    }

    public String getSourceSystem() {
        return sourceSystem;
    }
}
```

In an official contract-first project, prefer **generating JAXB classes from XSD**. The code above illustrates the same QName rules. `@XmlElement(required=true)` does not replace schema validation: JAXB unmarshaling can still produce an object with missing values if validation is not enabled.

Example Spring OXM bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class HeaderMappingConfiguration {

    @Bean
    public Jaxb2Marshaller requestContextMarshaller() {
        Jaxb2Marshaller mapping = new Jaxb2Marshaller();
        mapping.setClassesToBeBound(RequestContext.class);
        mapping.setSchema(
                new ClassPathResource("xsd/request-context.xsd"));
        mapping.setSupportDtd(false);
        mapping.setProcessExternalEntities(false);
        return mapping;
    }
}
```

The file `xsd/request-context.xsd` is the metadata XSD from section 5 stored on the classpath per project convention. If XSD-generated code lacks `@XmlRootElement`, JAXB may return `JAXBElement<RequestContext>` via `ObjectFactory`. Handle the result type and QName according to the real schema; never cast unconditionally.

## 7. Implementing `SoapEndpointInterceptor`

We want the interceptor to recognize **only one header QName**:

```text
{https://example.org/orders/meta/v1}RequestContext
```

And during request processing, the interceptor must:

1. Locate the header by exact QName, without matching prefixes.
2. Reject missing or multiple headers if the contract requires exactly one.
3. Unmarshal/validate against the metadata XSD.
4. Normalize the correlation ID, enforcing length and character limits.
5. Store the validated value in `MessageContext` for the endpoint to use.
6. Never trust `sourceSystem` as an authenticated identity without verifying the security principal.

### 7.1. Value Validation Component

```java
public final class CorrelationIds {
    private CorrelationIds() { }

    public static String normalize(String value) {
        if (value == null || value.isBlank()) {
            throw new InvalidContextHeaderException(
                    "correlationId is required");
        }
        String id = value.trim();
        if (id.length() > 64 ||
                !id.matches("[A-Za-z0-9._:-]+")) {
            throw new InvalidContextHeaderException(
                    "Invalid correlationId");
        }
        return id;
    }
}

public class InvalidContextHeaderException extends RuntimeException {
    public InvalidContextHeaderException(String message) {
        super(message);
    }
}
```

These two `public` classes must be placed in **two separate Java files** in a real project. The length/regex rules merely illustrate a metadata contract; actual constraints must be agreed upon by integrating parties. Never use `correlationId` as a credential or authentication token.

### 7.2. Complete Interceptor

```java
import java.util.Iterator;
import javax.xml.namespace.QName;
import jakarta.xml.bind.JAXBElement;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.server.SoapEndpointInterceptor;

public final class RequestContextInterceptor
        implements SoapEndpointInterceptor {

    public static final String CORRELATION_ID_PROPERTY =
            "orders.tracing.correlationId";

    private static final QName REQUEST_CONTEXT_QNAME =
            new QName("https://example.org/orders/meta/v1",
                      "RequestContext");

    private final Jaxb2Marshaller headerMarshaller;

    public RequestContextInterceptor(
            Jaxb2Marshaller headerMarshaller) {
        this.headerMarshaller = headerMarshaller;
    }

    @Override
    public boolean understands(SoapHeaderElement header) {
        // Claim responsibility only for the supported QName.
        // Do not return true for every header with mustUnderstand=true.
        return REQUEST_CONTEXT_QNAME.equals(header.getName());
    }

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {

        WebServiceMessage request = context.getRequest();
        if (!(request instanceof SoapMessage soap)) {
            throw new InvalidContextHeaderException(
                    "Expected a SOAP message");
        }

        SoapHeaderElement selected = null;
        int matches = 0;

        Iterator<SoapHeaderElement> iterator =
                soap.getSoapHeader().examineAllHeaderElements();
        while (iterator.hasNext()) {
            SoapHeaderElement item = iterator.next();
            if (understands(item)) {
                selected = item;
                matches++;
            }
        }

        if (matches != 1) {
            throw new InvalidContextHeaderException(
                    "Exactly one RequestContext header is required");
        }

        Object parsed = headerMarshaller.unmarshal(
                selected.getSource());
        RequestContext metadata = toRequestContext(parsed);

        String correlationId = CorrelationIds.normalize(
                metadata.getCorrelationId());
        context.setProperty(
                CORRELATION_ID_PROPERTY, correlationId);

        // sourceSystem metadata is merely a client claim.
        // If used for authorization, cross-check against authenticated identity.
        return true;
    }

    private static RequestContext toRequestContext(Object raw) {
        if (raw instanceof RequestContext direct) {
            return direct;
        }
        if (raw instanceof JAXBElement<?> element
                && REQUEST_CONTEXT_QNAME.equals(element.getName())
                && element.getValue() instanceof RequestContext wrapped) {
            return wrapped;
        }
        throw new InvalidContextHeaderException(
                "Unexpected RequestContext JAXB root");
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
        // If external resources were allocated, clean up per request lifecycle.
    }
}
```

These Java classes serve as an **illustrative skeleton** and require additional endpoint, WSDL, XSD, bean, and exception resolver configuration to run as a service. Key takeaways:

- `understands(...)` checks only the QName and returns `false` for unknown headers.
- `handleRequest(...)` **actually reads, validates, and normalizes** the understood metadata.
- `MessageContext#setProperty` stores data **within the message processing scope**, without writing it to the SOAP response or HTTP response.
- `RequestContextInterceptor` is a shared bean; never store correlation IDs in mutable fields of a singleton interceptor.
- `handleResponse` and `handleFault` can be used if response metadata must be added, though not needed for this request-reading example.

**Role limitation:** `examineAllHeaderElements()` iterates over present header elements; this code is written for a simple **ultimate receiver** topology where `RequestContext` targets the server. If the service acts as a SOAP intermediary, inspect `actor/role` per node rather than processing headers meant for another node solely because the QName matches. Add appropriate role checks/tests and rely on the SOAP stack's targeting mechanism.

### 7.3. Why Not Simply Check `header.getMustUnderstand()`?

Never write:

```java
@Override
public boolean understands(SoapHeaderElement header) {
    return header.getMustUnderstand(); // WRONG: blindly accepts any mandatory header
}
```

This flawed code tricks the dispatcher into thinking every header with `mustUnderstand=true` is understood by the interceptor. A client sending `x:UnknownSecurityPolicy` would not be rejected properly if no other component handles it. **The understanding check must rest on the QName and implemented semantics**, not merely the flag value.

Likewise, never write `return true;` for all headers just to "silence MustUnderstand errors". That **disables a protocol guarantee**.

## 8. Registering the Interceptor in Spring-WS

A `SoapEndpointInterceptor` only takes effect when **registered in the appropriate interceptor/dispatcher chain**. Simply having a bean in the Spring container does not guarantee the dispatcher uses it for all requests.

Example Spring-WS Java configuration **separating interceptor bean definition and registration** into two classes:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
public class RequestContextBeans {
    @Bean
    public RequestContextInterceptor requestContextInterceptor(
            Jaxb2Marshaller requestContextMarshaller) {
        return new RequestContextInterceptor(requestContextMarshaller);
    }
}

@Configuration
@EnableWs
public class SoapWsConfigurer implements WsConfigurer {
    private final RequestContextInterceptor contextInterceptor;

    public SoapWsConfigurer(
            RequestContextInterceptor contextInterceptor) {
        this.contextInterceptor = contextInterceptor;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(contextInterceptor);
    }
}
```

These two `public` classes belong in **two separate Java files**. Separating bean creation avoids circular dependencies caused by a `@Configuration` constructor trying to inject a bean declared inside that same class. In applications using auto-configuration, avoid registering duplicate servlets or interceptors by another path.

### 8.1. Scope and Processing Order

If an interceptor is registered globally across all endpoints, yet only `GetOrder` requires `RequestContext`, having `handleRequest(...)` **always** reject requests missing the header will break other operations. Define the scope clearly:

- Register the interceptor only for matching endpoints when configuration supports mapping/selection.
- Or distinguish operations/payload QNames and require metadata only on relevant operations.
- Or establish from WSDL/policy that **every operation** requires that header.

For security, never rely on an untested default order. If `sourceSystem` affects authorization, verify WS-Security identity/signatures before using that claim for access decisions; steps extracting correlation IDs solely for logging may follow different policies, yet still require input limits and validation.

## 9. Endpoint Reading Normalized Metadata

Once the interceptor completes, the endpoint method can focus on business logic:

```java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS = "https://example.org/orders/v1";

    private final OrderService orderService;

    public OrdersEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request,
            MessageContext context) {

        String correlationId = (String) context.getProperty(
                RequestContextInterceptor.CORRELATION_ID_PROPERTY);
        if (correlationId == null) {
            throw new IllegalStateException(
                    "RequestContext was not processed");
        }
        return orderService.getOrder(
                request.getOrderId(), correlationId);
    }
}
```

`OrderService`, `GetOrderRequest`, and `GetOrderResponse` are illustrative types requiring implementations/JAXB mappings matching the XSD. Here:

- `@PayloadRoot` routes by **Body root QName**, not by SOAP Header QName.
- `@RequestPayload` handles business XML/Java data.
- `MessageContext` supplies the property set by the interceptor.
- If the interceptor did not run, the endpoint must **not** treat unknown headers as validated.

`MessageContext` serves only a single message's lifecycle; do not use it as a database, session, or cross-request user state store. Never store `correlationId` in a mutable field on a singleton `@Endpoint`.

## 10. Client Setting `mustUnderstand` Properly

A Spring-WS client can send the SOAP Body via JAXB and attach `RequestContext` to the SOAP Header using a callback. With Spring OXM:

```java
import javax.xml.namespace.QName;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public final class OrdersClient {
    private static final QName HEADER_NAME =
            new QName("https://example.org/orders/meta/v1",
                      "RequestContext");

    private final WebServiceTemplate template;
    private final Jaxb2Marshaller headerMarshaller;
    private final String endpointUri;

    public OrdersClient(WebServiceTemplate template,
                        Jaxb2Marshaller headerMarshaller,
                        String endpointUri) {
        this.template = template;
        this.headerMarshaller = headerMarshaller;
        this.endpointUri = endpointUri;
    }

    public GetOrderResponse getOrder(String orderId, String traceId) {
        GetOrderRequest body = new GetOrderRequest();
        body.setOrderId(orderId);
        RequestContext metadata =
                new RequestContext(traceId, "warehouse-app");

        Object result = template.marshalSendAndReceive(
                endpointUri,
                body,
                message -> {
                    SoapMessage soap = (SoapMessage) message;
                    soap.setSoapAction("urn:example:orders:GetOrder");

                    // Marshaling the RequestContext root element directly
                    // into the SOAP Header:
                    headerMarshaller.marshal(
                            metadata,
                            soap.getSoapHeader().getResult());

                    // Locate the marshaled header element to set
                    // the SOAP mustUnderstand attribute on the exact block.
                    var elements = soap.getSoapHeader()
                                       .examineAllHeaderElements();
                    while (elements.hasNext()) {
                        SoapHeaderElement header = elements.next();
                        if (HEADER_NAME.equals(header.getName())) {
                            header.setMustUnderstand(true);
                        }
                    }
                });

        return (GetOrderResponse) result;
    }
}
```

This example demonstrates **adding a header and setting the flag on the newly created element**. At runtime, you need JAXB marshallers for both Body and Header, a SOAP message factory matching the version, operation/`SOAPAction` matching the real WSDL, and the endpoint URI from environment config. When using different message implementations/buffering, **inspect the serialized XML** to ensure the newly marshaled element can be located and its attribute updated inside the callback.

An alternative is **creating `SoapHeaderElement` via the `SoapHeader` API and writing its child content**. When doing so, **never marshal a complete `RequestContext` root inside `SoapHeaderElement RequestContext`** if that creates two nested `RequestContext` wrappers. Choose a writing approach that matches the contract XML.

### 10.1. Inspecting the SOAP Message on the Wire

Expected SOAP 1.1 Header:

```xml
<s:Header xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
          xmlns:m="https://example.org/orders/meta/v1">
    <m:RequestContext s:mustUnderstand="1">
        <m:correlationId>req-2026-501</m:correlationId>
        <m:sourceSystem>warehouse-app</m:sourceSystem>
    </m:RequestContext>
</s:Header>
```

Never assert that `SOAPAction` appears as an XML node inside Header: `SOAPAction` in SOAP 1.1 over HTTP is binding/HTTP metadata, whereas `RequestContext` is a SOAP Header block. In SOAP 1.2, action/media type rules differ and must be verified per version.

## 11. `MustUnderstand` SOAP Faults and Other Faults

### 11.1. Fault for an Un-Understood Header

When a mandatory header targets the server yet **no component understands it**, the SOAP 1.1 response may carry a Fault:

```xml
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/">
    <s:Body>
        <s:Fault>
            <faultcode>s:MustUnderstand</faultcode>
            <faultstring>Mandatory SOAP header was not understood</faultstring>
        </s:Fault>
    </s:Body>
</s:Envelope>
```

This is a **semantic Fault example**, not a guarantee of the exact `faultstring`, HTTP status, or namespace prefix produced by your provider. Spring-WS and the SOAP version determine the concrete output format.

### 11.2. Understood Header with Invalid Data

Suppose `RequestContext` contains:

```xml
<m:RequestContext xmlns:m="https://example.org/orders/meta/v1"
                  xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
                  s:mustUnderstand="1">
    <m:correlationId>   </m:correlationId>
</m:RequestContext>
```

The interceptor **understands the QName** and attempts to process it, yet `correlationId` violates policy. This is not "unrecognized header" in the mustUnderstand sense; it is a **header understood yet invalid**. You can map `InvalidContextHeaderException` to a client-error SOAP Fault, such as SOAP 1.1 `Client` or SOAP 1.2 `Sender` per configuration. If an error stems from the server side (corrupt schema, missing JAXB provider), a Server/Receiver Fault is more appropriate.

A system needs an **exception resolver** or error-handling mechanism to translate application exceptions into consistently formatted SOAP Faults. Not every exception thrown inside an interceptor automatically produces the desired Fault code without configuration.

### 11.3. Error Classification Table

| Case | Detecting Layer | Expected Outcome |
| --- | --- | --- |
| Unknown header with mustUnderstand=true targeting current node | SOAP dispatcher | `MustUnderstand` SOAP Fault |
| Unknown header with mustUnderstand=false | SOAP processing/policy | May be ignored unless policy forbids |
| Unknown header targeting another SOAP node | SOAP role/actor handling | Do not take responsibility when not targeted |
| Mandatory `RequestContext` completely absent | Interceptor/contract | Missing-metadata Fault per policy; **not `MustUnderstand` by default** |
| Duplicate `RequestContext` | Interceptor/validation | Reject if contract allows only one |
| `RequestContext` with right QName, XSD-invalid content | Header validation | Request/schema Fault |
| `RequestContext` with blank correlationId | Business metadata validation | Request Fault per contract |
| Invalid WS-Security token/signature | Security interceptor | Security Fault/rejection per policy |
| Wrong SOAP Envelope version | SOAP message factory/transport | VersionMismatch or appropriate protocol error |
| Exception inside `getOrder` business logic | Endpoint/exception resolver | Defined business SOAP Fault or error response |

**Never send raw stack traces, tokens, private keys, certificate details, or sensitive header dumps in Fault details.** Return a client-actionable error code and log full root causes to a secured logging store with the normalized correlation ID.

## 12. `SoapEndpointInterceptor` Is Not a "Silver Bullet" Security Interceptor

A header with `mustUnderstand="1"` may be business metadata, or it may belong to **WS-Security**, such as `wsse:Security`. Separate these concerns:

- **`SoapEndpointInterceptor#understands`**: does this node have a component recognizing the header QName?
- **Security processor/WSS4J**: is the token valid? Is the signature valid? Is the timestamp expired? Is the certificate trusted? Do signed parts satisfy policy?
- **Authorization layer**: is the verified principal permitted to view that order/tenant?
- **XSD/JAXB validation**: does the element structure conform to the schema?

**Never write an interceptor returning `true` for `wsse:Security` merely to suppress a `MustUnderstand` Fault.** Without a real WSS4J/policy processor, you cause the system to advertise understanding of a security header without verifying anything.

With signed SOAP Headers, never parse an element sharing the same name and treat it as the signed portion if the security library verified a different XML region. **XML Signature wrapping** vulnerabilities occur when one node's signature is verified while business logic reads a spoofed node elsewhere. Rely on the security stack's verification results and APIs per signed-parts/ID-reference policy.

### 12.1. Interceptor Ordering and Trust Boundaries

Example chain:

```text
SOAP message
    │
    ├── Security interceptor: verify signature/token/timestamp
    │
    ├── Header interceptor: read RequestContext, validate QName/XSD
    │
    ├── XSD payload validation (if applicable)
    │
    └── Endpoint: check permissions, execute business logic
```

This is a **recommended conceptual order when metadata affects access decisions**, not a claim that Spring-WS always orders them automatically. Actual dispatcher lifecycles and interceptors must be configured and tested; some verification steps may happen prior to mapping/dispatch or at a transport gateway.

A client-supplied `sourceSystem` or `tenantId` in a Header **does not become a trusted identity** simply because `mustUnderstand=true` or `understands` returned `true`. Cross-check against the authenticated principal, tenant permissions, and dedicated policies.

### 12.2. SOAP Headers Through Gateways/Intermediaries

If a gateway truly operates as a SOAP intermediary and consumes a header targeted at its role, it may need rules to strip or forward headers per the SOAP version. If it is merely an HTTP reverse proxy, the gateway typically ignores SOAP header semantics. Do not rely on `actor/role` to substitute for transport security or inter-node isolation without testing.

## 13. Testing mustUnderstand with Spring-WS

A unit test invoking `interceptor.understands(...)` directly is not enough: test **real SOAP messages** and how the dispatcher handles mandatory headers.

### 13.1. Behavior Matrix

| Test Case | Sent Header | Expectation |
| --- | --- | --- |
| 1 | `RequestContext` right QName, MU=true, valid data | Interceptor processes, endpoint invoked |
| 2 | `RequestContext` right QName, MU=false, valid data | Interceptor still processes if policy requires; does not depend on MU=true |
| 3 | `UnknownHeader` different QName, MU=true, targets endpoint | Dispatcher returns `MustUnderstand` |
| 4 | `UnknownHeader` different QName, MU=false | No `MustUnderstand` from this header; other policies may reject |
| 5 | Missing `RequestContext`, no header | Contract/policy dictates missing-header error; not `MustUnderstand` by default |
| 6 | Two `RequestContext` headers | Interceptor rejects if only one allowed |
| 7 | `RequestContext` wrong namespace URI, MU=true | Not understood by interceptor; `MustUnderstand` if targeting node |
| 8 | `RequestContext` right QName, blank `correlationId` | Header understood, fails dedicated validation |
| 9 | Right QName header, `actor/role` targets another node | Handled per SOAP role; node does not claim responsibility |
| 10 | SOAP 1.2 `mustUnderstand="true"` on SOAP 1.2 server | SOAP 1.2-compliant MU behavior |
| 11 | SOAP 1.2 sent to SOAP 1.1-only server | Version/protocol error, not JAXB Body error |
| 12 | `wsse:Security` with MU=true, security unconfigured | Never "bypassed" by an interceptor accepting all QNames |
| 13 | Invalid WS-Security signature or token | Security layer rejects per policy |
| 14 | Two concurrent requests with distinct correlationIds | `MessageContext` does not leak state between requests |

Also assert response SOAP Fault codes, appropriate Fault details, and **confirm the endpoint did not run** on blocked cases. A returned Fault alone does not prove the right cause unless you inspect the fault code and execution path.

### 13.2. Unit Testing `understands`

If you construct a test `SoapHeaderElement` with a QName, assert:

```java
assertTrue(interceptor.understands(requestContextHeader));
assertFalse(interceptor.understands(unknownHeader));
```

These two lines assume `requestContextHeader` and `unknownHeader` fixtures were built via `SoapMessage`/mocks compatible with Spring-WS. This unit test proves **QName recognition**, not that the dispatcher invokes the interceptor or returns the right SOAP Fault.

### 13.3. Endpoint Testing with `MockWebServiceClient`

With `MockWebServiceClient`, you can send a valid Body into the Spring-WS context and use a callback to attach SOAP Headers (depending on your test API version), then assert the response:

```java
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;
import static org.springframework.ws.test.server.RequestCreators.*;
import static org.springframework.ws.test.server.ResponseMatchers.*;

StringSource body = new StringSource(
    "<o:GetOrderRequest xmlns:o='https://example.org/orders/v1'>" +
    "<o:orderId>ORD-1001</o:orderId>" +
    "</o:GetOrderRequest>");

// Body-only test: this case DOES NOT prove mustUnderstand.
mockClient.sendRequest(withPayload(body))
          .andExpect(noFault());
```

The snippet above is a **Body test scaffold**; if `RequestContext` is mandatory for all operations and the interceptor is active, this `noFault()` test **will not pass as written** without attaching the Header. To truly test mustUnderstand, build a SOAP message with Headers, verify the QName/MU flag, and send it through a pipeline with the registered interceptor.

When the Spring-WS Test API supports callbacks on `RequestCreator`, use a callback to write Headers or define a custom `RequestCreator`. Example header-writing logic to integrate into a request:

```java
// Callback body to be plugged into an appropriate request creator.
message -> {
    SoapMessage soap = (SoapMessage) message;
    headerMarshaller.marshal(
        new RequestContext("req-test-1", "test-system"),
        soap.getSoapHeader().getResult());
    // Find the header by exact QName and call setMustUnderstand(true).
}
```

This snippet illustrates only the callback body, not a standalone Java method. Inspect the wire XML structure rather than checking only JAXB objects. A **missing-header** test under a mandatory policy should assert a Fault, not `noFault()`.

### 13.4. End-to-End Testing

Unit/mock tests cannot replace:

- HTTP requests carrying SOAP 1.1 `Content-Type: text/xml` and contract-compliant `SOAPAction`.
- SOAP 1.2 using the matching Envelope namespace and `application/soap+xml` media type.
- Endpoint URLs actually receiving POSTs, not confusing them with GET WSDL URLs.
- Wire-level SOAP parsers receiving exact `mustUnderstand`, actor/role, and QNames.
- WS-Security tokens/signatures/timestamps, certificates, and truststores.
- Proxies/intermediaries processing or relaying headers per agreed roles.

## 14. Diagnosing Common Errors

| Symptom | Common Cause | Where to Check |
| --- | --- | --- |
| `MustUnderstand` Fault despite having an interceptor | `SoapEndpointInterceptor` unregistered, wrong QName, or wrong role | Check Spring context/dispatcher, namespace URI, actor/role |
| `understands(...)` matches yet `handleRequest(...)` never runs | Mapping, chain, lifecycle, or dispatcher config differs from expectations | Trace interceptors and run integration tests |
| Header understood yet endpoint still fails | Header content violates schema/logic, WS-Security, or Body error | Classify the actual Fault instead of checking only header name |
| MU=true on unknown header still not blocked | Interceptor returns true indiscriminately, or header targets another node | Inspect `understands` logic and targeting |
| Header has matching local name yet doesn't match | Wrong namespace URI | Compare QName, never prefix or local name alone |
| `handleRequest(...)` reports missing header | Client only marshaled Body; callback omitted Header | Capture actual SOAP Envelope |
| `ClassCastException` unmarshaling JAXB header | Root is `JAXBElement<?>` or mismatched model | Use `ObjectFactory`; verify QName and generated classes |
| Two requests mix correlation IDs | State stored in singleton field or uncleaned ThreadLocal | Use per-request `MessageContext` |
| Header has `clientId` yet authorization fails | Unauthenticated data or mismatch with principal | Check security identity/authorization |
| SOAP 1.2 request rejected before interceptor | Message factory/transport accepts only SOAP 1.1 | Compare WSDL binding, Envelope, and Content-Type |
| Client reports security fault after adding Header | Signed parts or signing/XML transformation order broken | Inspect policy and signature verification |
| SOAP intermediary misprocesses header | Ignoring `actor/role` and per-node responsibilities | Test real topology/gateway |

The troubleshooting sequence should be **capture Envelope → identify SOAP version → check Header QName/role/MU → confirm interceptor registration → classify Fault → inspect XSD/security/endpoint**. Never alter Body XSD if the real cause is a mandatory header not understood by the dispatcher.

## 15. Best Practices for Mandatory Headers

1. **Use stable, dedicated-namespace QNames** for each SOAP Header type with clear semantics.
2. **Document headers in WSDL/bindings and integration policies** when part of the contract. Do not expect XSD-to-WSDL generators to guess custom headers.
3. **`understands(...)` must return true only for genuinely supported headers.**
4. **`handleRequest(...)` must enforce what was claimed as understood**, validating schemas/content and handling errors properly.
5. **Respect actor/role.** A node must never claim to understand a header belonging to another node's role.
6. **Never use `mustUnderstand` as authentication or authorization.** Security claims require signatures/verification and permission checks.
7. **Store request metadata in `MessageContext` properties**, avoiding mutable singleton state and sensitive log dumps.
8. **Define clear SOAP Faults** distinguishing un-understood headers, malformed header data, business errors, and security failures.
9. **Test unknown mandatory headers**, not just happy-path requests.
10. **Test client and server over the wire** under the actual SOAP version, transport, security policy, and gateway topology.

## 16. Self-Check Exercises

**Q1.** A client sends `<x:Unknown s:mustUnderstand="1"/>` targeting the current server. The interceptor only understands `RequestContext`. What should the server do?

**Answer:** Never ignore an un-understood mandatory header. Per SOAP rules, respond with a `MustUnderstand` Fault matching the SOAP version and processing config.

**Q2.** Why is `understands(header) { return header.getMustUnderstand(); }` wrong?

**Answer:** It claims responsibility for **every** mandatory header, including unimplemented QNames and semantics. You must explicitly match the header types you actually support.

**Q3.** A `RequestContext` has MU=true and the right QName, yet `correlationId` is blank. Should a `MustUnderstand` Fault be returned?

**Answer:** Typically this is an **understood header with an invalid value**. Validate it and return an appropriate request/policy Fault; do not conflate content errors with not understanding the header.

**Q4.** Can a header without `mustUnderstand` still be mandatory under the business contract?

**Answer:** Yes. WSDL/policies/application logic may require the header. `mustUnderstand` only governs the obligation to understand/process if sent and targeted at the node.

**Q5.** Two headers `m:RequestContext` and `other:RequestContext` use different prefixes but the same namespace URI. Should `understands(...)` treat them as two different headers?

**Answer:** No. QName depends on **namespace URI + local name**, not prefix.

**Q6.** A SOAP Gateway is an intermediary and the Spring-WS server is the ultimate receiver. Must a header targeting `actor/next` always be processed by the final Spring-WS server?

**Answer:** Not automatically. Check which node is "next" at each hop and follow forwarding/role rules. If the gateway is the SOAP node consuming that header, the backend does not assume responsibility merely because the QName matches.

**Q7.** An interceptor stores `context.setProperty("orders.tracing.correlationId", id)`. Will the client automatically receive a SOAP response Header with that name?

**Answer:** No. `MessageContext` properties exist solely for internal processing. To return metadata to the client, explicitly write the SOAP Header/Body per contract.

**Q8.** If WSS4J is not configured, should you add `understands(wsse:Security) = true` to avoid a Fault?

**Answer:** No. Doing so hides missing security enforcement. Configure a real security interceptor/policy and test signatures, tokens, and certificates.

**Q9.** Does a test calling `understands(...)` directly and seeing `true` prove SOAP requests are handled properly?

**Answer:** No. Test the dispatcher, `handleRequest`, schema validation, error paths, endpoints, and wire-level messages.

**Q10.** Why does a signed header with MU=true still require business authorization checks?

**Answer:** Signatures verify integrity/origin per policy; `mustUnderstand` is a SOAP protocol obligation; authorization decides whether the principal is permitted to execute the operation or access the specific resource.

## Key Takeaways

- **`mustUnderstand` is a commitment to process a SOAP header targeted at a node**, not an "important header" tag or authentication mechanism.
- **`SoapEndpointInterceptor#understands(SoapHeaderElement)` declares header understanding; `handleRequest(...)` must actually process and validate it.** Never claim to understand all headers to suppress errors.
- **SOAP 1.1 uses `actor`, SOAP 1.2 uses `role`**; only the targeted node bears the corresponding obligation. `MustUnderstand` is a protocol SOAP Fault, distinct from invalid-header-data errors.
- **WSDL `soap:header` describes headers in bindings**, while wire `mustUnderstand`, validation, and policies must be built and tested explicitly.
- **XSD/JAXB, WS-Security, certificates, business permissions, and the SOAP dispatcher have separate responsibilities.** Unmarshaled data is never trustworthy by default.
- **Always test unknown headers with MU=true, missing/duplicate/wrong-QName headers, roles, SOAP versions, and security failures**, not only happy-path requests.
