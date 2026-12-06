# Returning JAXB Objects, Source, or Supported XML Elements

In a **contract-first** SOAP service using Spring Web Services (Spring-WS), an endpoint does not return JSON or a `ResponseEntity` the way Spring MVC typically does. The business result must be serialized into an **XML payload** placed inside the `SOAP Body`, matching the exact element and structure published in the XSD/WSDL. Spring-WS can accomplish this from a **JAXB object**, a `JAXBElement<T>`, a `Source` object, or—given an appropriate processor—an XML element from supported DOM/XML libraries.

This lesson belongs to the **Endpoint Construction** chapter and focuses on choosing return types, declaring `@ResponsePayload`, ensuring exact QNames, distinguishing the responsibilities of endpoint adapters and marshallers, catching errors when converting Java to XML, and testing the contract with SOAP clients. This forms the foundation for integrating JAXB/XJC, SOAP Faults, XSD validation interceptors, XML security, and WS-Security in enterprise applications.

## 1. What Does an Endpoint Actually Return?

An endpoint method may instantiate a Java object, yet **on the wire** the SOAP client receives a message such as:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Body>
        <ord:GetOrderResponse>
            <ord:orderId>42</ord:orderId>
            <ord:status>PAID</ord:status>
            <ord:total>125.50</ord:total>
        </ord:GetOrderResponse>
    </soap:Body>
</soap:Envelope>
```

In this example, the **payload** is the `ord:GetOrderResponse` element. Spring-WS coordinates the message factory, endpoint adapter, and conversion mechanisms to place that payload inside the SOAP Body; the business method typically produces only the **Body content**, without manually assembling the entire SOAP Envelope.

```mermaid
flowchart LR
    A["HTTP POST + SOAP Envelope"] --> B["MessageDispatcherServlet"]
    B --> C["EndpointMapping by request QName"]
    C --> D["@Endpoint + @PayloadRoot"]
    D --> E{"Return type"}
    E --> F["JAXB object / JAXBElement"]
    E --> G["Source / XML element"]
    F --> H["Payload return-value handler"]
    G --> H
    H --> I["SOAP Body: XSD-valid response QName"]
    I --> J["SOAP response / client"]
```

**Three layers that must never be confused:**

1. **HTTP endpoint URL**, e.g., `/ws`, specifies where SOAP requests are sent.
2. **Request QName**, e.g., `{https://example.com/orders/v1}GetOrderRequest`, lets Spring-WS locate the handler method, typically via `@PayloadRoot`.
3. **Response QName**, e.g., `{https://example.com/orders/v1}GetOrderResponse`, is the XML name the WSDL/XSD specifies the client must receive. It is **not inferred merely from the Java class name**.

## 2. The XSD Contract as the Baseline for Every Return Type

We use the same contract across all three response approaches in this lesson. Here is an illustrative example with a fixed `targetNamespace` and simple data types:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.com/orders/v1"
           targetNamespace="https://example.com/orders/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderStatus">
        <xs:restriction base="xs:string">
            <xs:enumeration value="NEW"/>
            <xs:enumeration value="PAID"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:positiveInteger"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:positiveInteger"/>
                <xs:element name="status" type="tns:OrderStatus"/>
                <xs:element name="total" type="xs:decimal"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

For **document/literal** WSDL 1.1, the output message may declare:

```xml
<wsdl:message name="GetOrderOutput"
              xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
              xmlns:ord="https://example.com/orders/v1">
    <wsdl:part name="parameters" element="ord:GetOrderResponse"/>
</wsdl:message>
```

This WSDL snippet illustrates only the `message` portion; a complete WSDL also requires `definitions`, `types`, `portType`, `binding`, and `service`. Crucially, the output references the **global element** `GetOrderResponse`, not a Java class name, `Source`, or `Element`.

Therefore, all three return approaches must produce a payload matching:

```text
Root QName: {https://example.com/orders/v1}GetOrderResponse
Children:   orderId -> status -> total (per xs:sequence)
Values:     orderId > 0, status in enum, total is xs:decimal
```

A response that is merely well-formed XML can still fail XSD validation if `status` is missing, `<ord:total>abc</ord:total>` is emitted, or child elements are out of order.

## 3. How Does `@ResponsePayload` Work with the Endpoint Adapter?

An annotation-based handler looks like:

```java
@PayloadRoot(
    namespace = "https://example.com/orders/v1",
    localPart = "GetOrderRequest"
)
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request) {
    // Build response based on request.
}
```

In this method:

- `@PayloadRoot` specifies the **request payload QName** to handle.
- `@RequestPayload` instructs the appropriate argument resolver to convert the request SOAP Body into a Java value.
- `@ResponsePayload` marks the return value as the **SOAP response payload**.
- **The Java parameter and return types** must be supported by the argument resolvers/return-value handlers of the active endpoint adapter.

These processors are typically provided or configured when Spring-WS annotation support is enabled, e.g., via `@EnableWs`. The exact set of supported types depends on **your Spring-WS version, the XML/JAXB libraries on the classpath, and adapter configuration**. Not every Java object can be marshalled automatically just because the method carries `@ResponsePayload`.

**`@ResponsePayload` is not equivalent to Spring MVC's `@ResponseBody`.** `@RestController`, `ResponseEntity`, `HttpMessageConverter`, or MVC JSON converters are not the default mechanism for returning a SOAP Body in `@Endpoint`. To control SOAP Headers, attachments, HTTP status, or SOAP Faults, use the appropriate Spring-WS APIs and extension points.

## 4. Choosing a Return Type: JAXB, `JAXBElement`, `Source`, DOM

| Return Type | Best Suited When | Important Conditions / Discipline |
| --- | --- | --- |
| JAXB object with root mapping | Stable XSD contract, many fields, Java type safety desired | JAXB-compatible class with a defined root QName, e.g., `@XmlRootElement` |
| `JAXBElement<T>` | Global element references a named complex type; explicit QName and nil state needed | Create wrapper via `ObjectFactory`/`@XmlElementDecl` |
| `javax.xml.transform.Source` | Existing XML, transform/XSLT processing, dynamic payload integration | `Source` must represent **a single payload element**, not a full SOAP Envelope |
| `org.w3c.dom.Element` or equivalent DOM | Explicit manipulation of XML nodes and namespaces needed | Use directly only if a DOM return-value handler is configured; can wrap in `DOMSource` |
| JDOM/dom4j Element or other XML types | System already uses that library and adapter has the corresponding processor | Not supported by default in every Spring-WS release; verify empirically |
| `String`, `Map`, arbitrary DTO | **Not a default choice** for SOAP XML | Requires custom binding/adapter or switching to a supported type |

In the following examples, **JAXB object, `JAXBElement`, and `Source` are alternatives** for *the same request QName*. Do not register three endpoints concurrently for `GetOrderRequest` with identical `@PayloadRoot` expecting Spring-WS to choose based on return type. Each runtime configuration should have **one unambiguously selected handler** per request QName.

## 5. Option A — Returning a JAXB Object with `@XmlRootElement`

When the XSD declares the global element `GetOrderResponse` with an **anonymous complex type** as in section 2, JAXB/XJC typically generates a `GetOrderResponse` class with a root element mapping. Generated code may look structurally equivalent to:

```java
@jakarta.xml.bind.annotation.XmlRootElement(name = "GetOrderResponse")
public class GetOrderResponse {
    // orderId, status, total fields and accessors generated by XJC.
}
```

This is an **illustrative structural outline**, not standalone compilable generated code. The namespace may be declared via `@XmlSchema` in `package-info.java` rather than directly on each annotation. Always inspect the **actual XJC-generated** classes.

Endpoint:

```java
import java.math.BigDecimal;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersJaxbEndpoint {
    private static final String NS =
            "https://example.com/orders/v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        GetOrderResponse result = new GetOrderResponse();
        result.setOrderId(request.getOrderId());
        result.setStatus(OrderStatus.PAID);
        result.setTotal(new BigDecimal("125.50"));
        return result;
    }
}
```

This example assumes `GetOrderRequest`, `GetOrderResponse`, and `OrderStatus` come from XJC and the endpoint adapter supports the `jakarta.xml.bind` JAXB generation. For `xs:positiveInteger`, XJC may generate `BigInteger`; here `orderId` is copied from request to response so no numeric type assumption is needed. In production, status and total must come from an application service; fixed values are used here to focus on the **return type**.

Spring-WS uses the matching return-value handler to marshal the JAXB object into a payload. If all annotations/QNames match the contract, the client sees `ord:GetOrderResponse` at the root of the SOAP Body, **not Java package names** or Java object serialization.

### When Option A Fails

A typical error message is:

```text
unable to marshal type ... as an element
because it is missing an @XmlRootElement annotation
```

This is just a **common error pattern**, not a guaranteed verbatim string. It happens when a class represents an **XML type** without a known **XML root element QName**. Do not arbitrarily add `@XmlRootElement` to generated code or alter the published XSD just to silence the error. Check whether XJC generated an `ObjectFactory` providing a `JAXBElement<T>` for the global element.

## 6. Option B — Returning `JAXBElement<T>` When a Global Element Uses a Named Type

Change how the output is defined in the XSD (this is an **illustrative variant**, not applied simultaneously with section 2's XSD):

```xml
<xs:complexType name="OrderResultType">
    <xs:sequence>
        <xs:element name="orderId" type="xs:positiveInteger"/>
        <xs:element name="status" type="tns:OrderStatus"/>
        <xs:element name="total" type="xs:decimal"/>
    </xs:sequence>
</xs:complexType>

<xs:element name="GetOrderResponse" type="tns:OrderResultType"/>
```

Here `tns` is declared as `https://example.com/orders/v1` on the example's `xs:schema`. XJC can generate `OrderResultType` as a Java class representing the **named complex type** and generate an `ObjectFactory` with a method declaring the global element `GetOrderResponse`.

Alternative endpoint example:

```java
import java.math.BigDecimal;
import jakarta.xml.bind.JAXBElement;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersJaxbElementEndpoint {
    private static final String NS =
            "https://example.com/orders/v1";
    private final ObjectFactory objectFactory = new ObjectFactory();

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public JAXBElement<OrderResultType> getOrder(
            @RequestPayload GetOrderRequest request) {
        OrderResultType value = new OrderResultType();
        value.setOrderId(request.getOrderId());
        value.setStatus(OrderStatus.PAID);
        value.setTotal(new BigDecimal("125.50"));

        return objectFactory.createGetOrderResponse(value);
    }
}
```

The code assumes XJC generated `ObjectFactory#createGetOrderResponse(OrderResultType)` and the return-value handler supports `JAXBElement`. Verify the exact signatures in your **generated sources**; custom bindings may produce different Java names. This is an **alternative endpoint** and must not run alongside `OrdersJaxbEndpoint` from section 5 because both handle the same request QName.

`JAXBElement<T>` carries:

- **The element QName**, i.e., `{https://example.com/orders/v1}GetOrderResponse`.
- **The declared type** and the Java value `OrderResultType`.
- Associated XML state, such as `nil` when schema and bindings allow it.

This allows the same Java type to appear under different global elements without coupling the Java class name to XML tag names. In contract-first development, this capability is crucial: **elements and types are two distinct XSD constructs**.

### Can You Construct `JAXBElement` Manually with a QName?

Technically JAXB lets you create the wrapper using its constructor:

```java
new JAXBElement<>(
    new javax.xml.namespace.QName(
        "https://example.com/orders/v1", "GetOrderResponse"),
    OrderResultType.class,
    value
);
```

Here `value` is the prepared `OrderResultType` instance. However, in projects where XJC generates classes from XSD, **prefer `ObjectFactory`** because its methods are tied to the contract-derived declarations. Hardcoding QNames manually risks namespace mismatches on version upgrades or element typos.

## 7. Option C — Returning `Source` with `DOMSource`

`javax.xml.transform.Source` is JAXP's abstraction for an XML source. It belongs to Java SE and has common implementations:

| Implementation | Representation | Key Notes |
| --- | --- | --- |
| `DOMSource` | DOM `Node` or `Element` tree | Easy control of QNames and child elements; allocates DOM in memory |
| `StreamSource` | `InputStream`, `Reader`, system ID | Source must stay readable until Spring-WS processes it; manage resources carefully |
| `SAXSource` | SAX parser and `InputSource` | Suits SAX XML pipelines; configure a secure XML reader |
| `StAXSource` | StAX stream/event reader | Depends on XML processor/adapter support; manage reader lifecycle |

These are **JAXP `Source` types**, not HTTP response types. For a Spring-WS endpoint whose return-value handler supports `Source`, the method can return a `Source` representing **just the response payload element**.

Example building XML with DOM safely instead of string concatenation:

```java
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.Source;
import javax.xml.transform.dom.DOMSource;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersSourceEndpoint {
    private static final String NS =
            "https://example.com/orders/v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public Source getOrder(
            @RequestPayload GetOrderRequest request) throws Exception {
        Document document = DocumentBuilderFactory
                .newInstance()
                .newDocumentBuilder()
                .newDocument();

        Element root = document.createElementNS(NS, "ord:GetOrderResponse");
        document.appendChild(root);

        appendText(document, root, "orderId",
                request.getOrderId().toString());
        appendText(document, root, "status", "PAID");
        appendText(document, root, "total", "125.50");

        return new DOMSource(root);
    }

    private static void appendText(
            Document document, Element parent,
            String localName, String value) {
        Element child = document.createElementNS(NS, "ord:" + localName);
        child.setTextContent(value);
        parent.appendChild(child);
    }
}
```

This snippet creates a **brand-new Document** rather than parsing external XML, so no external entity loading occurs here. `setTextContent` escapes text nodes via DOM, preventing breakage when data contains `&` or `<` as in manual XML string concatenation. In production, reuse a configured XML builder/factory, delegate to a real business service, and handle exceptions per policy.

Important details:

1. `createElementNS(NS, "ord:GetOrderResponse")` creates an element in the business namespace. The `ord` prefix is merely a serializer hint; **the namespace URI determines the QName**.
2. `appendText(...)` creates child elements in the same namespace per `elementFormDefault="qualified"`.
3. The sequence `orderId`, `status`, `total` must match `xs:sequence`.
4. `new DOMSource(root)` passes the **payload root** to Spring-WS, not a nested `soap:Envelope` inside the Body.
5. `@ResponsePayload` lets the matching return-value handler write the `Source` into the SOAP Body.

**Never return a full SOAP Envelope via `@ResponsePayload Source`.** If `Source` contains `soap:Envelope`, Spring-WS may insert it inside the Body as a business element, producing a malformed SOAP message. When you need to manipulate SOAP Headers, attachments, or transport properties, use the proper message APIs instead of overloading the payload return value.

### Why Avoid Building XML with `String.format`?

Dangerous example:

```java
String xml = "<ord:status>" + statusFromUser + "</ord:status>";
```

If the value contains `&` or `<`, the XML breaks or data gets interpreted as unintended markup. Even with escaping, you still must manage namespaces, encoding, and schema element ordering. DOM, JAXB, and dedicated XML serializers ensure contract compliance far more reliably.

If you are forced to use `StreamSource(new StringReader(xml))`, the string must already be properly constructed XML, the `Reader` must remain open until the handler consumes it, and any XML parser/transformer involved must be hardened against XXE commensurate with input trust.

## 8. Returning XML Elements Directly (DOM/JDOM/dom4j): Know Adapter Limits

Some Spring-WS configurations directly support **`org.w3c.dom.Element`** or other XML tree types via corresponding method processors. For instance, you may encounter:

```java
@ResponsePayload
public org.w3c.dom.Element getOrder(
        @RequestPayload GetOrderRequest request) throws Exception {
    // Build Document and root Element with the right namespace.
    return buildGetOrderResponseElement(request);
}
```

`buildGetOrderResponseElement` above is an illustrative application helper, not a Spring-WS API. It must return the **`GetOrderResponse` element itself**, not a `Document` node wrapping a SOAP Envelope.

However, **do not assume every XML element class is supported in every Spring-WS release**. Annotation endpoint adapters only handle types recognized by registered `MethodReturnValueHandler`s. DOM `Element`, DOM `Document`, JDOM2 `Element`, dom4j `Element`, and StAX types are not freely interchangeable. Support and classpath requirements vary across Spring-WS versions and configurations.

If you have not verified a dedicated tree processor, the safest option is **wrapping the DOM `Element` in a `DOMSource`** and declaring return type `Source`, as in section 7. That also keeps the method signature less coupled to a specific XML tree library.

### Choosing JAXB or `Source`?

**Prefer JAXB** when the contract is clear, there are many data types, you want to prevent element-ordering/namespace errors, and Java types suit the business service. **Prefer `Source`** when you already have an XML payload to forward, are applying XSLT, or have a valid reason to manipulate the XML layer directly. Yet when returning `Source`, the application takes full responsibility for **exact QNames, required fields, ordering, types, and schema validation**.

In enterprise integrations, `Source` should not be used to dodge JAXB generation for well-defined XSD elements. Doing so increases manual XML code and the risk of sending partner-incompatible responses.

## 9. Can You Mix Different Argument and Return Types?

An endpoint can accept one payload representation and return another **provided** the endpoint adapter configuration supports both. For example, section 7 receives a JAXB `GetOrderRequest` and returns a `DOMSource`: this works validly when both the JAXB argument resolver and the `Source` return-value handler are registered.

Do not assume that declaring a `Jaxb2Marshaller` bean automatically makes every `@Endpoint` use that bean. Some annotation method processors use **JAXB annotations/runtime directly**, whereas other setups pass an OXM marshaller/unmarshaller to a specific adapter. Verify the exact Spring-WS processing path in your version.

Example when you only need XML without JAXB classes:

```java
@PayloadRoot(
    namespace = "https://example.com/orders/v1",
    localPart = "GetOrderRequest"
)
@ResponsePayload
public Source getOrder(@RequestPayload Source requestPayload) {
    // Process requestPayload with a secure XML parser/transformer,
    // then return a Source containing a valid GetOrderResponse.
    throw new UnsupportedOperationException("Example only");
}
```

This snippet illustrates the **method signature**; it is not a runnable business endpoint because the body is intentionally unimplemented. When reading an inbound `Source`, use a secure XML parser and manage stream lifetimes—never assume a `Source` can be read multiple times.

### What About `void` or `null` Return Types?

Returning no payload (e.g., a `void` method) can fit **one-way** operations or specific response conventions when supported by the adapter. However, if the WSDL describes a **request-response** operation requiring `GetOrderResponse`, returning `null` or `void` can produce an empty Body or integration failure and is **not the right way to report "order not found"**.

When business logic cannot find data, design a contract response or SOAP Fault; do not return `null` ambiguously. Likewise, returning `Optional<GetOrderResponse>` is not automatically supported as a JAXB XML payload by Spring-WS.

## 10. XML QNames: What Makes a Response "Right Shape, Wrong Contract"?

Consider this broken XML:

```xml
<GetOrderResponse>
    <orderId>42</orderId>
    <status>PAID</status>
    <total>125.50</total>
</GetOrderResponse>
```

This snippet **has no namespace**. According to the XSD in section 2, the global element must be `{https://example.com/orders/v1}GetOrderResponse` and its child elements must also belong to that namespace. Schema-validating clients will reject the message even though local names look identical.

XML can also go wrong by naming the root after a Java class or type:

```xml
<ord:OrderResultType xmlns:ord="https://example.com/orders/v1">
    ...
</ord:OrderResultType>
```

If the WSDL output specifies **element `GetOrderResponse`**, `OrderResultType` does not become the contract element just because it is a type name or Java class name. That is precisely why distinguishing `@XmlRootElement` and `JAXBElement` matters.

| Part | Determined By | Do Not Confuse With |
| --- | --- | --- |
| Payload root QName | Global element in XSD/WSDL | Class name, Java package |
| Child element QName | XSD declaration + `elementFormDefault`/`form` | Fixed prefix `ord` |
| Data types and enums | XSD types, restrictions | Arbitrary Java serialization format |
| Element order | `xs:sequence`, `choice`, or content model | Arbitrary Java object property order |
| SOAP Envelope namespace | SOAP 1.1/1.2 | Business namespace inside Body |

Reliable verification compares **namespace URI + local name**, rather than requiring every system to emit the same XML prefix.

## 11. Why Successful Marshalling Still Does Not Guarantee a Valid Response

JAXB handles converting objects to XML, yet **schema validation cannot be assumed to be enabled automatically**. For example, the XSD requires `status` to be an enum and `total` to be `xs:decimal`. If a response is built from unchecked Java values or hand-constructed `Source`, it could emit:

```xml
<ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>42</ord:orderId>
    <ord:status>UNKNOWN</ord:status>
    <ord:total>125.50</ord:total>
</ord:GetOrderResponse>
```

This XML is **well-formed** yet invalid because `UNKNOWN` is not in `OrderStatus`. When XJC generates a Java enum, using `OrderStatus.PAID` prevents out-of-enum values in that code path, but does not replace full output schema validation across custom bindings, `Source`, nullable fields, alternate adapters, or version upgrades.

Spring-WS provides `PayloadValidatingInterceptor` to validate SOAP payloads against XSD, including on the **response** path when configured:

```java
@Bean
public PayloadValidatingInterceptor responseValidator(XsdSchema schema) {
    PayloadValidatingInterceptor interceptor =
            new PayloadValidatingInterceptor();
    interceptor.setXsdSchema(schema);
    interceptor.setValidateRequest(true);
    interceptor.setValidateResponse(true);
    return interceptor;
}
```

This is an **illustrative bean configuration**; for the interceptor to execute, register it in Spring-WS's interceptor list, e.g., via `WsConfigurer#addInterceptors`. Also ensure the XSD loads completely along with all `xs:include`/`xs:import` files.

When outbound XML fails XSD validation, that is a **server-side error**, not a reason to return a Client/Sender Fault just because XML generation occurred during a client's SOAP call. Handle it so partners never receive a contract-invalid success response; exact behavior and fault/transport status depend on the interceptor, exception resolver, message factory, and environment.

## 12. Common Errors When Returning JAXB or Source

| Symptom | Where It Occurs | How to Check / Fix |
| --- | --- | --- |
| No handler found for return type | Endpoint adapter | Check `@ResponsePayload`, method processors, classpath, and `@EnableWs` config |
| JAXB reports missing `@XmlRootElement` | JAXB marshalling | Check global element; use `ObjectFactory`/`JAXBElement` if needed |
| Response root is type name instead of element name | XML/JAXB binding | Compare QName with WSDL output; use proper root declaration |
| DOM XML lacks namespaces | DOM creation | Use `createElementNS`, not just `createElement` |
| Response has nested `soap:Envelope` inside Body | `Source` response | Return only the payload root; let Spring-WS wrap the Envelope |
| `StreamSource` exhausted or `Reader` closed | `Source` lifecycle | Ensure `Source` remains readable until response processing completes |
| SOAP Body lacks response element | Method returns `null`/`void`, bad mapping | Check WSDL one-way vs. request-response; use Fault for business errors |
| XSD response reports missing required field | JAXB object or DOM missing data | Fix server data, enable response validation |
| `No endpoint mapping found` | Request routing | Inspect `GetOrderRequest` QName, not the return type |
| `No adapter for endpoint` | Endpoint adapter | Verify parameter and return types have registered handlers |
| `JAXBException` from `javax`/`jakarta` mismatch | JAXB runtime/dependencies | Align Spring-WS, JAXB runtime, and XJC-generated code |
| Two methods share `@PayloadRoot` | Endpoint mapping | Keep exactly one unambiguous handler per QName |
| Security SOAP Fault despite valid XML | WS-Security interceptor | Check signature, timestamp, certificates, truststore, and policy |
| .NET client rejects response | XSD/WSDL interoperability | Validate response and test with a client generated from published WSDL |

Notice that **"no endpoint found"** occurs during **request routing**, whereas **"cannot marshal response"** occurs after a handler is selected. Investigating the wrong layer leads to needlessly editing URLs or `@PayloadRoot` when the true cause is the response's root QName.

### Distinguishing Request Errors from Response Errors

- **Request violates XSD:** can be rejected before the endpoint with a client/sender SOAP Fault if the SOAP message is valid enough to respond to.
- **Request valid per XSD but violates business rules:** the application service returns a well-designed domain error, rather than turning it into a fake JAXB error.
- **Response fails to marshal:** inspect server models, annotations, `ObjectFactory`, return-value handlers, and XSD; this is a server defect.
- **Response XML is valid yet fails WS-Security policy:** check signing/encryption steps and protected content, not just marshalling.
- **Transport drops before response:** no SOAP Fault may arrive; the client must handle uncertain request state.

Never expose stack traces, file paths, certificate/keystore details, or sensitive data in `faultstring` or SOAP Fault details.

## 13. Security When Manually Constructing XML Responses

When an endpoint uses JAXB from contract-generated models, the framework manages most XML serialization. When using `Source` or hand-built DOM, pay extra attention to:

1. **Namespaces and output encoding:** never emit namespace-less XML fragments; let serializers escape characters rather than escaping manually.
2. **Secure XML parsers:** if reading requests or external XML to build a `Source`, block XXE/external DTDs/entities and enforce resource limits; `DocumentBuilderFactory.newDocumentBuilder().newDocument()` alone creates an empty tree and does not parse untrusted input.
3. **Schema validation:** validate outbound responses after transformation to block XSD-invalid payloads whether from JAXB or DOM.
4. **Sensitive data:** include only contract-authorized fields in the Body; never log full objects/XML containing customer secrets.
5. **WS-Security:** sign or encrypt message parts per policy after payload creation, following framework ordering. Never modify signed nodes without accounting for signature validity.
6. **XML Signature wrapping:** ensure the verified SOAP structure and the payload read by application code refer to the exact same element, not an injected sibling node.

A `Source`-built response that passes XSD validation can still fail security requirements if WS-Security signatures, certificates, or timestamps are missing or wrong. Security and validation are separate layers.

## 14. Testing All Three Return Types with Spring-WS

A test's goal is not merely "the method returns a non-null object," but proving **the SOAP Body contains the exact payload QName and content matching the WSDL/XSD**.

### 14.1. Testing Endpoints with `MockWebServiceClient`

In Spring-WS Test, `MockWebServiceClient` dispatches request payloads to endpoints without opening an HTTP port. Conceptual example:

```java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

String request = """
    <ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
        <ord:orderId>42</ord:orderId>
    </ord:GetOrderRequest>
    """;

String response = """
    <ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
        <ord:orderId>42</ord:orderId>
        <ord:status>PAID</ord:status>
        <ord:total>125.50</ord:total>
    </ord:GetOrderResponse>
    """;

MockWebServiceClient client =
        MockWebServiceClient.createClient(applicationContext);
client.sendRequest(withPayload(new StringSource(request)))
      .andExpect(noFault())
      .andExpect(payload(new StringSource(response)));
```

This assumes `applicationContext` is a test context with the endpoint/adapter registered, necessary imports, and a Java version supporting text blocks. In actual tests, activate **only one of the endpoints** from section 5, 6, or 7 for the same request QName. To verify schema compliance beyond payload matching, add response XSD validation.

### 14.2. Testing with a SOAP Client and Published WSDL

Once running in a Servlet container, send a request via a SOAP client:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: ""' \
  --data-binary @request.xml
```

This is a SOAP 1.1 example where `request.xml` holds a **complete SOAP Envelope**; URL, `SOAPAction`, and message factory must match the actual WSDL. Fetching the WSDL from its published URL and generating a fresh client confirms that the wire response matches the contract partners see.

When testing SOAP 1.2, use the proper Envelope namespace and `application/soap+xml` media type rather than changing only the HTTP header. WS-Security tests may require signatures, certificates/truststores, timestamps, or encryption per policy.

### 14.3. Mandatory Test Matrix

| Case | Return Type / Injected Error | Expected Outcome |
| --- | --- | --- |
| R01 | JAXB object with valid root mapping | SOAP Body contains `GetOrderResponse` in correct namespace |
| R02 | `JAXBElement<OrderResultType>` from `ObjectFactory` | Root QName matches global element, not type name |
| R03 | `DOMSource` containing one valid Element | SOAP Body holds a single valid payload root |
| R04 | DOM Element built with `createElement` without namespace | Rejected by XSD response validation |
| R05 | Returning `Source` containing a full `soap:Envelope` | Test catches Envelope improperly nested inside Body |
| R06 | Response missing `status` | XSD validation fails |
| R07 | Response with `status=UNKNOWN` | XSD validation fails on enumeration |
| R08 | Response with `total=abc` | XSD validation fails on decimal |
| R09 | Swapping order of `status` and `total` | XSD validation fails on sequence |
| R10 | Changing root namespace to `orders/v2` | No longer matches v1 output contract |
| R11 | JAXB type missing `@XmlRootElement` with no wrapper | Marshalling fails; never sends contract-invalid success |
| R12 | Returning `JAXBElement` with wrong manual QName | Contract test detects wrong QName |
| R13 | `@ResponsePayload` omitted or return handler missing | Test detects expected payload is not produced |
| R14 | Two endpoints share `@PayloadRoot` request QName | Conflicting configuration/routing detected and eliminated |
| R15 | Method returns `null` when WSDL requires response | Test detects Body fails contract |
| R16 | Schema-invalid request | Request validation/client Fault per policy |
| R17 | XSD-valid XML for nonexistent order | Defined Business Fault, not a JAXB error |
| R18 | Valid response XML missing required WS-Security | Rejected by security/interoperability tests |
| R19 | Client generated from published WSDL reads response | Deserializes cleanly per contract |
| R20 | Marshal JAXB then unmarshal back | Preserves data, enums, and QNames |

For R01–R03, use **the exact same business data**, XSD, and test expectations to compare behavior across return types, toggling **only one active implementation** per run. Use schema-aware comparison rather than comparing raw prefixes or whitespace in serialized XML.

## 15. Exercise: Migrating an Endpoint Returning `Source` to JAXB

An integration team has an endpoint assembling XML with `StringBuilder`:

```java
@PayloadRoot(
    namespace = "https://example.com/orders/v1",
    localPart = "GetOrderRequest"
)
@ResponsePayload
public Source getOrder(@RequestPayload GetOrderRequest request) {
    // Build XML string by concatenating status and total fields.
    // Return StreamSource from that XML string.
    throw new UnsupportedOperationException("Exercise skeleton");
}
```

They want to migrate to JAXB to eliminate escaping bugs and namespace errors. Requirements:

1. Keep the WSDL/XSD unchanged with output element `GetOrderResponse`.
2. Generate JAXB classes from the XSD; check whether `GetOrderResponse` has `@XmlRootElement` or a named type with a global element declaration.
3. If root mapping exists, change the return type to `GetOrderResponse`, populate the Java fields, and `return result`.
4. If it is a named type without root mapping, create `JAXBElement<OrderResultType>` via `ObjectFactory`.
5. Keep the `@PayloadRoot` request QName unchanged; **do not change the SOAP URL, SOAPAction, or WSDL merely because Java output generation changed**.
6. Re-run R01/R02, verify root QName `{https://example.com/orders/v1}GetOrderResponse`, validate against XSD, and test with an integrated client.

**Evaluation criterion:** if an external JAXB binding renames the Java class to `OrderPayload` while the XML root remains `GetOrderResponse`, the contract is preserved. If clients receive `<ord:OrderPayload>`, the implementation leaked a Java name into the XML contract and must be fixed.

## 16. Checklist for Choosing a SOAP Endpoint Return Type

1. **Start from the output element in the XSD/WSDL**, confirming namespace URI, local name, structure, and element order.
2. **Prefer a JAXB object** when a proper root mapping exists and data maps cleanly to Java.
3. **Use `JAXBElement<T>` when attaching a global element QName to a named type**, preferring XJC-generated `ObjectFactory`.
4. **Use `Source` when direct XML manipulation is genuinely required**, ensuring only the payload root is returned and managing Reader/Stream lifetimes.
5. **Return DOM/JDOM/dom4j Elements directly only when confirmed supported by the adapter**, without assuming all tree types work.
6. **Ensure `@ResponsePayload` and the right return-value handler are present**, never using Spring MVC REST/JSON return styles for SOAP endpoints.
7. **Never register multiple handlers for the same request QName** unless explicit, tested mapping rules disambiguate them.
8. **Verify JAXB/Jakarta version, root annotations, and schema bindings**, especially when generated models change.
9. **Enable and test response XSD validation** at the right layer to catch server-generated payload defects.
10. **Distinguish SOAP Faults from normal responses**, avoiding returning `null` when the WSDL mandates output.
11. **Maintain security layers**: hardened XML parsers, WS-Security, and certificates/TLS per policy.
12. **Test against the published WSDL** using an independent SOAP client, not only direct Java method calls.

**Conclusion:** A Spring-WS endpoint can return a JAXB object, `JAXBElement<T>`, `Source`, or an adapter-supported XML element, yet every option must emit the **same valid XML payload matching the output contract**. The best choice preserves clear QNames, minimizes manual XML handling, supports schema validation, and can be verified independently by SOAP clients. In contract-first development, **Java types are only an implementation detail; the XSD/WSDL and SOAP Body content are the contract with your partners**.
