# Receiving JAXB Objects or Raw XML Data

In Spring Web Services (**Spring-WS**), a SOAP endpoint typically receives payloads in one of two ways: **receiving a Java object mapped by JAXB** or **receiving a raw XML representation** to read and process directly. Both approaches can share the same XSD/WSDL contract, yet they significantly change the endpoint's responsibilities, control over XML structure, memory footprint, and testing strategy.

Suppose a partner sends a `GetOrderRequest`. If the XSD is stable, JAXB turns `orderId` fields into Java properties; the endpoint simply delegates to a business service. If you must handle a specialized XML fragment, transform between partner schemas, or inspect structures not covered by bindings, the endpoint can accept `Source`/DOM and manipulate the XML tree directly. **Receiving raw XML does not mean bypassing the contract or security.**

This lesson belongs to the **Endpoint Construction** chapter of the **SPRING_WEB_SERVICES** module. The entire module focuses on **contract-first** SOAP development using XSD/WSDL, JAXB, endpoints, and SOAP clients, alongside SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing. This lesson clarifies how to choose `@RequestPayload` parameter types, `@ResponsePayload` return types, and the boundary between **XML transport**, **XML binding**, and **business logic**.

## 1. Two Paths from the SOAP Body to the Endpoint

~~~mermaid
flowchart TD
    A["SOAP Envelope received from client"] --> B["Spring-WS MessageDispatcher<br/>endpoint mapping by payload QName"]
    B --> C{"Endpoint parameter type"}
    C -->|"JAXB model"| D["Payload method processor<br/>XML → JAXB object"]
    C -->|"XML Source / DOM"| E["Raw XML payload<br/>Source / Element"]
    D --> F["Application service"]
    E --> G["XML adapter / parser<br/>read structure by namespace"]
    G --> F
    F --> H{"Return type"}
    H -->|"JAXB response"| I["Marshaller → SOAP Body"]
    H -->|"XML Source"| J["Source → SOAP Body"]
    I --> K["SOAP response or Fault"]
    J --> K
~~~

Several terms need clear distinction:

| Component | Responsibility |
| --- | --- |
| `@Endpoint` | Marks a bean as a SOAP endpoint handler |
| `@PayloadRoot` | Maps a method by the **QName of the payload's root element** in the SOAP Body |
| `@RequestPayload` | Instructs Spring-WS to bind the incoming payload to a method parameter via a supported processor |
| `@ResponsePayload` | Converts the method's return value into the response's XML payload |
| JAXB / Spring OXM | Translates between XML and a Java object model |
| `Source` / DOM | XML representations enabling code to work directly with nodes and namespaces |
| `MessageContext` / `SoapMessage` | Accesses request/response messages and non-payload SOAP information when needed |

**Key takeaway:** `@RequestPayload` by default refers to the **payload in the SOAP Body**, not the full SOAP Envelope or HTTP request. When you need SOAP Headers, signatures, transport details, or attachments, use the appropriate API/layer.

### Why Does the QName Matter More Than the Class Name?

Suppose the request's XML root is:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-1024</ord:orderId>
</ord:GetOrderRequest>
~~~

The root's QName is `{urn:example:orders:v1}GetOrderRequest`. Even if the client changes prefix `ord` to `o`, the root retains the same QName. Changing the namespace to `urn:example:orders:v2`, however, produces a different QName that may not match `@PayloadRoot`.

Endpoint mapping does not necessarily rely on the Java class name `GetOrderRequest` or the WSDL operation name. The WSDL links messages/operations to XSD elements; Spring-WS dispatches according to the configured endpoint mapping strategy, with `@PayloadRoot` being a common choice.

## 2. Designing the XSD as Common Ground for Both Approaches

Let `orders.xsd` serve as the source of truth for the payload. A simple example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="PENDING"/>
            <xs:enumeration value="CONFIRMED"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>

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
                <xs:element name="status" type="ord:OrderStatusType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

This XSD defines:

- Two **global elements** `GetOrderRequest` and `GetOrderResponse` in namespace `urn:example:orders:v1`.
- `orderId` required once by default (`minOccurs=1`/`maxOccurs=1`).
- `status` in the response constrained to a three-value enum.
- `xs:sequence` enforcing element ordering.
- `elementFormDefault="qualified"`, placing child elements `orderId` and `status` in the orders namespace as well.

Both the JAXB endpoint and the raw XML endpoint must obey this XSD. The difference lies in **who converts XML to application data**, not whether a contract exists.

A contract-first WSDL 1.1 can reference `ord:GetOrderRequest` in an input `wsdl:message` and `ord:GetOrderResponse` in an output message, then bind them to an operation, SOAP binding, and port. Generating classes with JAXB **does not guarantee** that the SOAP client knows the `soap:address`, SOAP version, `SOAPAction`, or security policy in the WSDL.

## 3. Option A: Receiving a JAXB Object via `@RequestPayload`

When the XSD is agreed upon and exchanged messages have stable structures, **JAXB is the most maintainable default**. The XJC tool can generate Java classes matching the two global elements from the schema.

Example endpoint (assuming `GetOrderRequest`/`GetOrderResponse` are generated and Spring-WS is configured with a compatible JAXB payload method processor):

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderJaxbEndpoint {
    private static final String NS = "urn:example:orders:v1";

    private final OrderApplicationService service;

    public OrderJaxbEndpoint(OrderApplicationService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(@RequestPayload GetOrderRequest request) {
        String orderId = request.getOrderId();
        String status = service.lookupStatus(orderId);

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(orderId);
        response.setStatus(OrderStatusType.fromValue(status));
        return response;
    }
}
~~~

This is **illustrative code**, assuming `OrderApplicationService` returns a valid status and the JAXB generator emitted `OrderStatusType.fromValue(...)`. Method signatures, enum/factory generation style, and package names depend on your toolchain; do not add custom logic inside generated classes just to make examples compile.

Execution steps:

1. Spring-WS selects the method based on the QName of `GetOrderRequest`.
2. The payload argument resolver reads XML per JAXB configuration and constructs `GetOrderRequest`.
3. The endpoint extracts `orderId` and calls the business service.
4. The endpoint builds `GetOrderResponse` from the JAXB model.
5. The response payload processor marshals the object to XML; the SOAP stack wraps it in a response Envelope.

**Benefits:** strongly typed code, minimal DOM manipulation, enums and getters/setters reflecting the designed structure, and straightforward unit testing for business logic.

**Limitations:** JAXB objects do not necessarily preserve every lexical detail of the source XML—such as original prefixes, attribute ordering, whitespace between nodes, or comments. It prioritizes **bound data**, not byte-for-byte preservation of the XML document.

### 3.1. Watch Out for `@XmlRootElement` and `JAXBElement<T>`

When an XSD uses an anonymous complex type inside a global element, XJC typically generates a class with `@XmlRootElement`. With a **named complex type** referenced by a global element, however, the tool may generate a type class and a factory method returning `JAXBElement<T>`.

Conceptual example:

~~~java
ObjectFactory factory = new ObjectFactory();
GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-1024");

JAXBElement<GetOrderRequest> root =
        factory.createGetOrderRequest(request);
~~~

**Do not assume `factory.createGetOrderRequest(...)` exists** for every schema. Inspect the actual `ObjectFactory` and generated annotations. Depending on your Spring-WS version and argument/return-value processor configuration, a method may take a root class annotated with `@XmlRootElement` or `JAXBElement<T>`. If your current method processor does not support the generated JAXB shape, choose the appropriate processor/adapter or mapping approach instead of hand-editing generated classes.

### 3.2. `javax` and `jakarta` Cannot Be Mixed Arbitrarily

Modern Spring-WS applications tied to Jakarta XML Binding typically use:

~~~java
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.annotation.XmlRootElement;
~~~

Older stacks may use `javax.xml.bind.*`. Classes generated with `javax` annotations cannot be treated as directly compatible with a Jakarta JAXB runtime merely by swapping a dependency. Align **XJC, the JAXB API, the JAXB runtime, and Spring Framework/Spring-WS** to the same generation; this is part of contract-first verification.

### 3.3. A JAXB Model Is Not a Domain Model

Although convenient, avoid passing generated `GetOrderRequest` objects deep into every service. A small adapter cleanly separates:

~~~text
SOAP GetOrderRequest (JAXB)
    ↓ endpoint / adapter
GetOrderQuery (application DTO)
    ↓ domain service
OrderStatus (domain result)
    ↓ mapper
SOAP GetOrderResponse (JAXB)
~~~

If a partner changes a namespace, adds an optional field, or upgrades the WSDL from v1 to v2, the boundary mapper can adapt without forcing changes across the entire business domain.

## 4. Option B: Receiving Raw XML via `Source`

Spring-WS supports working directly with XML payloads through several types recognized by endpoint adapters. `javax.xml.transform.Source` is a common interface for representing XML input/output without forcing conversion to a JAXB object.

Example endpoint method:

~~~java
import javax.xml.transform.Source;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderXmlEndpoint {
    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public Source getOrder(@RequestPayload Source requestXml) {
        // XML adapter: read payload, extract orderId by QName,
        // call business service, and build response Source.
        return transformToOrderResponse(requestXml);
    }

    private Source transformToOrderResponse(Source requestXml) {
        throw new UnsupportedOperationException(
                "Implement XML adapter per contract and security policy");
    }
}
~~~

This is an **endpoint signature skeleton**, not a complete runnable handler. The next section implements safer `Source` reading. Spring-WS requires a method processor supporting `Source` in your active endpoint configuration.

**Configuration warning:** `OrderJaxbEndpoint` in section 3 and `OrderXmlEndpoint` in section 4 are **two alternatives for the same QName** `GetOrderRequest`. **Do not register both endpoints with the same `@PayloadRoot` in the same dispatcher** without a separate mapping strategy, as doing so causes conflicts or undefined routing. Pick exactly one implementation for the operation.

### 4.1. `Source` Is an XML Representation, Not a Text String

Common implementations include:

| Type | Characteristics | When to Consider |
| --- | --- | --- |
| `DOMSource` | Backed by an in-memory DOM tree | Need to read, inspect, or edit structure multiple times |
| `SAXSource` | Backed by SAX events | Compatible with event-based parser/processing flows |
| `StreamSource` | Backed by a stream/reader or URI | Need streaming processing while controlling stream and parser lifecycles |
| `StAXSource` | Backed by an XML stream/event reader | Controlled StAX/streaming pipelines |

**Do not assume a specific `Source` implementation** passed by Spring-WS into the handler; never cast `Source` to `DOMSource` without checking or guaranteeing configuration. Furthermore, some stream-backed `Source` instances can only be consumed once: reading one to log it and then forwarding it to JAXB can leave the next step with no data.

If your goal is checking a few payload values by namespace, you can convert `Source` to DOM at the adapter boundary, accepting the tree-building overhead. For large payloads or attachments, consider streaming solutions and strict resource limits.

## 5. How to Read `Source` by Namespace and Build an XML Response

The following example illustrates an XML adapter that **reads the payload and builds a `DOMSource`** without JAXB. It only processes XML entering the endpoint via Spring-WS and must sit behind appropriate security/validation checks.

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import javax.xml.transform.Source;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerException;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMResult;
import javax.xml.transform.dom.DOMSource;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;

public final class OrderXmlAdapter {
    private static final String NS = "urn:example:orders:v1";

    public static String readOrderId(Source payload)
            throws TransformerException {
        // Copy XML payload into DOM without transforming business structure.
        TransformerFactory tf = TransformerFactory.newInstance();
        tf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        tf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        tf.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

        Transformer transformer = tf.newTransformer();
        DOMResult result = new DOMResult();
        transformer.transform(payload, result);

        Node rootNode = result.getNode();
        Element root = (rootNode instanceof Document)
                ? ((Document) rootNode).getDocumentElement()
                : (rootNode instanceof Element ? (Element) rootNode : null);

        if (root == null
                || !NS.equals(root.getNamespaceURI())
                || !"GetOrderRequest".equals(root.getLocalName())) {
            throw new IllegalArgumentException("Invalid request QName");
        }

        NodeList ids = root.getElementsByTagNameNS(NS, "orderId");
        if (ids.getLength() != 1
                || ids.item(0).getParentNode() != root) {
            throw new IllegalArgumentException("Invalid orderId");
        }

        String id = ids.item(0).getTextContent();
        if (id == null || id.isBlank() || id.length() > 100) {
            throw new IllegalArgumentException("Missing or invalid orderId");
        }
        return id;
    }

    public static Source writeResponse(String orderId, String status)
            throws ParserConfigurationException {
        DocumentBuilderFactory dbf = DocumentBuilderFactory.newInstance();
        dbf.setNamespaceAware(true);
        dbf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        Document doc = dbf.newDocumentBuilder().newDocument();
        Element root = doc.createElementNS(NS, "ord:GetOrderResponse");
        root.setAttributeNS(XMLConstants.XMLNS_ATTRIBUTE_NS_URI,
                "xmlns:ord", NS);
        doc.appendChild(root);

        Element id = doc.createElementNS(NS, "ord:orderId");
        id.setTextContent(orderId);
        root.appendChild(id);

        Element state = doc.createElementNS(NS, "ord:status");
        state.setTextContent(status);
        root.appendChild(state);

        return new DOMSource(doc);
    }
}
~~~

With this adapter, you can replace the `getOrder(...)` body in `OrderXmlEndpoint` from section 4 with the concrete implementation below, assuming the endpoint already holds a `service` field of type `OrderApplicationService`:

~~~java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public Source getOrder(@RequestPayload Source requestXml)
        throws TransformerException, ParserConfigurationException {
    String orderId = OrderXmlAdapter.readOrderId(requestXml);
    String status = service.lookupStatus(orderId);
    return OrderXmlAdapter.writeResponse(orderId, status);
}
~~~

This is a **method replacement**, not a new operation to register alongside a handler sharing the same QName. In real integration, **map exceptions to SOAP Faults** via an appropriate resolver; never leak XML paths, parser details, or internal stack traces to clients.

**Limitations of this sample code to keep in mind:**

1. `getElementsByTagNameNS` searches all descendants; the code adds a direct-parent check, yet **does not replace XSD validation** for element ordering, unexpected elements, or enum values.
2. `TransformerFactory` and parser/provider behavior can vary. If a provider does not support the required secure configuration, **fail fast rather than falling back to a less secure mode**.
3. `DOMResult` builds the entire XML tree in memory, so **limit payload size and depth** at an appropriate layer before running on untrusted input.
4. Response construction uses `setTextContent` instead of XML string concatenation, reducing the risk of malformed XML when values contain special characters.
5. `status` must be constrained to the XSD enum by the business service and/or validator; never allow arbitrary data into public responses.
6. Accepting `Source` in an endpoint **does not make the XML source safe by itself**. Security starts with the SOAP message factory/parser, disabling external DTDs/entities, WS-Security, and application resource limits.

### Why Not Parse XML with Regex or String Splitting?

These two XML payloads share the exact same QName and meaning:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-1024</ord:orderId>
</ord:GetOrderRequest>
~~~

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1">
    <o:orderId>ORD-1024</o:orderId>
</o:GetOrderRequest>
~~~

A regex searching literally for `<ord:orderId>` misses the second case. Namespace-aware XPath/DOM/JAXB understands **namespace URI + local name**, independent of whatever prefix the sender chooses. Moreover, string-based parsing struggles with escapes like `&amp;`, CDATA, XML entities, and XML whitespace rules.

## 6. Should You Receive DOM `Element` or `Document` Directly?

Depending on your Spring-WS version and registered endpoint adapter, some processors support DOM types such as `org.w3c.dom.Element` and/or `Document`. When supported, code can use DOM APIs directly without converting `Source` to DOM.

Design-level example:

~~~java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public Source getOrder(@RequestPayload Source requestXml) {
    // Choose Source as the most general type in this lesson's examples.
    // If the endpoint adapter supports Element, you can accept Element
    // and use getNamespaceURI()/getLocalName()/getChildNodes().
    return handleXml(requestXml);
}
~~~

Do not blindly cast every `Source` to DOM. If your team wants `Element` directly in the signature, verify that your Spring-WS **method argument resolver** actually supports that type and write an integration test with `MockWebServiceClient`.

When manipulating DOM, pay special attention to:

- `getNodeName()` may include a prefix, whereas `getLocalName()`/`getNamespaceURI()` reflect the QName.
- `getTextContent()` returns the concatenated text of the node and all its descendants; if a node contains nested structure, reading text alone does not validate the contract.
- `NodeList` can represent direct children or descendants depending on the API call, and `xs:sequence` order must still be checked by a validator.
- XML namespaces of **attributes** differ from element namespaces; `elementFormDefault` does not automatically determine `attributeFormDefault`.

## 7. Endpoint Responses: JAXB Object or XML `Source`?

`@ResponsePayload` indicates that the method's result is processed as the **outbound XML payload**. The return type must be among the types supported by the endpoint adapter.

| Return Type | Characteristics | When Appropriate |
| --- | --- | --- |
| `GetOrderResponse` annotated with JAXB `@XmlRootElement` | Spring-WS/JAXB emits XML from JAXB metadata | Stable XSD contract, type safety prioritized |
| `JAXBElement<GetOrderResponse>` | Carries explicit element QName via factory/binding | Global element references a named type; depends on processor support |
| `DOMSource` / `Source` | Returns payload directly as an XML source | XML adapter needs to preserve or build XML structure directly |
| No payload returned | May emit no response body per method contract | Only when the service contract and message exchange pattern allow it |

Ideal JAXB response for the XSD in section 2:

~~~xml
<ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-1024</ord:orderId>
    <ord:status>CONFIRMED</ord:status>
</ord:GetOrderResponse>
~~~

In code, **never return a complete SOAP Envelope** as a JAXB payload or `DOMSource` when `@ResponsePayload` expects the **Body payload**. Spring-WS is responsible for wrapping the SOAP Envelope. Putting a full Envelope inside the payload can produce protocol-invalid nested Envelopes.

### What to Verify When Building XML Directly?

1. **Root QName**: exact `{urn:example:orders:v1}GetOrderResponse`.
2. **Child element namespaces**: `orderId` and `status` belong to the orders namespace.
3. **Order and cardinality**: `orderId` precedes `status`, with each field matching XSD multiplicity.
4. **Types and values**: `status` belongs to the enum; `orderId` satisfies published constraints.
5. **No data leakage**: never include debug stack traces or internal details in the Body.

When JAXB can already generate compliant XML, hand-building DOM for a simple response only increases effort and risk. Use raw XML only when it solves a concrete integration need.

## 8. Handling SOAP Headers and `MessageContext` Outside `@RequestPayload`

A partner may send a SOAP Header containing a correlation ID, routing info, or a WS-Security token, while the SOAP Body contains only `GetOrderRequest`.

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1"
    xmlns:hdr="urn:example:headers:v1">
    <soapenv:Header>
        <hdr:CorrelationId>req-123</hdr:CorrelationId>
    </soapenv:Header>
    <soapenv:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-1024</ord:orderId>
        </ord:GetOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
~~~

`@RequestPayload GetOrderRequest` or `@RequestPayload Source` only describes the **Body's XML payload**. To inspect SOAP Headers, do not look for `CorrelationId` on the request JAXB model if the Body XSD does not define that field.

When you need message-level data, you can use `MessageContext` in Spring-WS-supported components such as interceptors:

~~~java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapMessage;

public void inspectSoapRequest(MessageContext context) {
    if (context.getRequest() instanceof SoapMessage soapMessage) {
        var soapHeader = soapMessage.getSoapHeader();
        // Use the appropriate SOAP Header API to read elements by known QName.
        // Never trust any Header value prior to verification.
    }
}
~~~

This snippet is **contextual illustration**, without extracting a specific Header yet. If multiple interceptors need to share a sanitized correlation ID, store a property on `MessageContext`; such properties are **per-exchange internal metadata** and do not automatically appear in SOAP Headers/Body or the HTTP response.

**Especially with WS-Security:** never manually parse `wsse:Security` via DOM and treat it as proof of a valid caller. Signatures, timestamps, tokens, encryption, and certificates must be verified by a dedicated SOAP security stack/interceptor per integration policy.

## 9. When to Choose JAXB vs. Raw XML?

| Criterion | JAXB Object | `Source` / DOM XML |
| --- | --- | --- |
| Stable XSD, contract-first | **Strongly recommended** | Possible, though unnecessary |
| Strongly typed Java code | Getters/setters, enums, and models generated | Requires manual node reading, type conversion, and checks |
| XSD field changes | Regenerate classes, update mapper cleanly | May require manual XPath/DOM lookup updates |
| No need to keep lexical XML details | Fits well | More flexible |
| Specialized XML manipulation needed | May require custom adapters | **Suitable** when clearly justified |
| XML with `xs:any` extensions | Flexible bindings possible, needs design | Easier access to extension nodes; still needs contract |
| Large payloads | Object graph can consume memory | Streaming can help, though DOM also consumes memory |
| XML/WS-Security | Still requires configuration | Still requires configuration; adds XML parsing surface |
| Business testing | Easy to unit test with Java types | Requires more XML namespace and node/structure tests |
| Partner interoperability testing | Must compare actual XML | Must also compare actual XML |

**Recommendation for most enterprise SOAP operations:** receive JAXB when the payload XSD is clear and stable, then map to DTOs/domain types. Use raw XML when the integration genuinely requires **transforming, inspecting, or preserving XML structures** that standard JAXB handles poorly.

### Do Not Equate "Raw XML" with "No Schema Needed"

If a partner sends XSD-invalid XML, an endpoint accepting `Source` may still manage to read some fields. That **does not make the payload valid**. Conversely, JAXB can unmarshal XML missing a required field without throwing an error when validation is disabled. Therefore, **both paths require schema validation and business rules** per the contract.

## 10. Hybrid Model: XML Adapter at the Boundary, Strongly Typed Domain Inside

A sensible use case for raw XML is receiving a partner payload in schema A and transforming it into an internal schema B.

~~~mermaid
flowchart LR
    A["Partner SOAP Body<br/>XML per XSD A"] --> B["Spring-WS endpoint<br/>@RequestPayload Source"]
    B --> C["XML adapter<br/>XSLT / DOM / XPath"]
    C --> D["Target XML<br/>per XSD B"]
    D --> E["Schema validation"]
    E --> F["JAXB unmarshal"]
    F --> G["Domain DTO/service"]
    G --> H["Response mapper"]
    H --> I["Contract-compliant SOAP payload"]
~~~

Another approach is generating JAXB bindings for both schema A and schema B and mapping between the two Java object models instead of using XSLT. Choose based on structural and business complexity.

**Do not cram XML parsing, database lookups, transaction management, SOAP signing, and response assembly into a single `@Endpoint`.** An endpoint should orchestrate concisely:

~~~text
Endpoint
  → XML/JAXB adapter (communication boundary)
  → Input validation (XSD + business)
  → Application service (business logic, transactions)
  → Response mapper
  → SOAP message / Fault
~~~

With this separation, you can unit-test the domain service without SOAP and integration-test the full contract at the boundary.

## 11. Validation, SOAP Faults, and Exception Handling

Endpoints receiving JAXB or XML `Source` can encounter three kinds of errors:

| Error Type | Example | Target Handling |
| --- | --- | --- |
| **XML/XSD structural error** | Missing `orderId`; wrong namespace; `status` outside enum | Reject payload; emit client/request-side SOAP Fault per contract |
| **Business/authorization error** | `orderId` does not exist; caller lacks access | Controlled business/security error; do not leak sensitive data |
| **System error** | Misconfigured XML transformer; DB timeout | Server/system Fault, internal logs with correlation ID |

In Spring-WS, exceptions can be mapped to SOAP Faults via an exception resolver such as `SoapFaultMappingExceptionResolver` or an equivalent mechanism. SOAP 1.1 Faults differ structurally from SOAP 1.2 Faults; fault codes, details, and HTTP statuses must fit the service's SOAP binding.

Illustrative SOAP 1.1 Fault:

~~~xml
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
    <soapenv:Body>
        <soapenv:Fault>
            <faultcode>soapenv:Client</faultcode>
            <faultstring>Invalid orderId</faultstring>
        </soapenv:Fault>
    </soapenv:Body>
</soapenv:Envelope>
~~~

Never throw raw exceptions with stack traces expecting the SOAP client to parse them. If the WSDL defines typed fault details, generate/map the detail element to match the schema. On signature/certificate verification failures, use the security policy and stack rather than continuing to parse the payload as valid.

### Where Should Validation Happen?

In Spring-WS, `PayloadValidatingInterceptor` can validate payloads against an XSD at appropriate pipeline stages. For JAXB flows, `Jaxb2Marshaller` or `Unmarshaller` can also be configured with a schema. The two options have different scopes; never assume that simply having an XSD file makes the framework **automatically validate every message**.

Check the following:

1. Root QName and v1/v2 namespaces.
2. `xs:sequence` order and `minOccurs`/`maxOccurs` cardinality.
3. Numeric/date/enum types, `nillable` fields, and `default`/`fixed` values.
4. **Outbound** response XML complies with the XSD, not only inbound requests.
5. All `xs:include`/`xs:import` references resolve properly inside JARs and for external clients.

**Validation does not replace authorization.** An `orderId` conforming to the XSD can still belong to another customer.

## 12. XML Security When Receiving Raw XML

If you process XML directly, the application assumes extra parser and transformer responsibilities:

**XXE / DTD / external entities.** Parsers that allow untrusted documents to load DTDs or external entities risk unauthorized file disclosure, SSRF, or resource exhaustion. Configure the SOAP message factory/parser with safe policies, and on custom parsers disable unneeded features and block external DTDs/schemas.

**Transformers and XSLT.** When using `TransformerFactory` or `XSLT`, restrict `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_STYLESHEET` per provider, and control stylesheet loading/resolution/imports. Never let SOAP clients upload and execute arbitrary stylesheets.

**Denial of Service.** Huge XML payloads, deep nesting, excessive node counts, or complex stylesheets can exhaust CPU/memory. DOM loads the full tree into RAM; even StAX/streaming requires size/depth limits and timeouts.

**SOAP signatures.** If WS-Security signs the SOAP Body, transforming XML after signing or modifying content before/after verification outside policy can break signatures. Only transform at designated boundaries in the proper verify/decrypt/transform/sign order.

**TLS/mTLS and certificates.** TLS protects the transport connection, while WS-Security protects the SOAP message per policy. Receiving JAXB or `Source` in an endpoint does not replace keystore, truststore, authentication, or business authorization configuration.

### Do Not Parse Untrusted XML by Ignoring Configuration Errors

Example with `DocumentBuilderFactory` when parsing **a separate XML file or input stream** outside the SOAP message factory:

~~~java
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
// Only then create the DocumentBuilder and parse the input.
~~~

Some features/attributes depend on the XML parser provider. If your project requires blocking DTDs and the provider does not support the feature, **fail configuration with an error** rather than continuing with a less secure parser. Body size limits, processing timeouts, and resource quotas must still be enforced independently.

**Note:** When `@RequestPayload Source` is supplied by Spring-WS from a SOAP message, it has already passed through the message factory/transport parser. Do not treat the `DocumentBuilderFactory` snippet above as a substitute for hardening the **underlying SOAP parser**.

## 13. Testing Endpoints with Both Data Representations

A unit test on `OrderApplicationService` cannot prove the endpoint handles the right SOAP payload, QName, JAXB model, or XML `Source`.

### 13.1. Testing with `MockWebServiceClient`

Example with a Spring test context that registers the endpoint:

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

String requestXml = """
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
        <ord:orderId>ORD-1024</ord:orderId>
    </ord:GetOrderRequest>
    """;

String responseXml = """
    <ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
        <ord:orderId>ORD-1024</ord:orderId>
        <ord:status>CONFIRMED</ord:status>
    </ord:GetOrderResponse>
    """;

MockWebServiceClient client =
        MockWebServiceClient.createClient(applicationContext);

client.sendRequest(withPayload(new StringSource(requestXml)))
      .andExpect(payload(new StringSource(responseXml)));
~~~

This snippet shows the core test; you need a test `applicationContext` and a service stub/fixture returning `CONFIRMED`. Java text blocks require a compatible JDK (Java 15+). Tests should reflect real endpoint configuration and never register two handlers with identical `@PayloadRoot` concurrently.

For XML assertions, tree/namespace-aware comparison tools are less brittle to formatting/prefix differences. Avoid strict byte-by-byte string comparisons because two XML payloads with different prefixes but the same namespace URI can have identical QNames.

### 13.2. Scenario Matrix to Test

| Group | Scenario | What Must Be Confirmed |
| --- | --- | --- |
| JAXB happy path | Valid request | JAXB fields correct, service called, XSD-valid response |
| XML Source happy path | Same valid payload | XML adapter reads QName/orderId correctly; valid response |
| Different prefix | `ord` changed to `o`, URI unchanged | Both approaches still work |
| Wrong namespace | URI changed to v2 | v1 endpoint does not dispatch as valid or validator rejects |
| Missing required field | No `orderId` | Schema validation/Fault handled properly |
| Unexpected element | Extra node forbidden by XSD | Payload is not silently accepted just because `orderId` was readable |
| Extra SOAP Header | Correlation ID in Header | Not mistaken for a JAXB Body field |
| SOAP Fault | Invalid/nonexistent ID | Fault matches SOAP version and policy |
| Special characters | `&amp;`, Unicode, empty text | Marshalling/DOM does not corrupt XML |
| Large payloads | Large XML / deep nesting | Bounded or handled safely without OOM |
| Security | Invalid WS-Security token/signature | Rejected before trusting business data |
| Independent client | Java/.NET/ESB from published WSDL | SOAP requests/responses interoperate |

### 13.3. Testing the SOAP Client Side

`MockWebServiceServer` helps verify whether `WebServiceTemplate` or a Spring-WS SOAP client generates compliant XML/headers and handles responses/Faults properly. It is not the same as `MockWebServiceClient` (which tests server endpoints).

Integration tests beyond mocks remain essential when environments involve reverse proxies, TLS/mTLS, certificates, WS-Security timestamps, gateway policies, or dynamically published WSDLs/XSDs.

## 14. Design Mistakes and How to Diagnose Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Endpoint is never called | Wrong root QName or `@PayloadRoot` mismatch | Namespace URI + local name in SOAP Body |
| Two endpoints both claim `GetOrderRequest` | Duplicate endpoint mapping | Register only one handler per QName or adjust mapping intentionally |
| JAXB unmarshal fails on "valid-looking" XML | Wrong child element namespace, `xs:sequence`, enum, `javax`/`jakarta` | XSD validation, JAXB runtime/toolchain |
| `ClassCastException` on `Source` | Assuming it is always `DOMSource` | Use `Source` API or transform safely |
| XJC generates type without `@XmlRootElement` | Global element points to named complex type | Check `ObjectFactory`/`JAXBElement` |
| Response has double-nested Envelope | Returning full SOAP Envelope in `@ResponsePayload` | Return root payload only; let SOAP stack wrap Envelope |
| XML response missing child namespaces | Building DOM with `createElement` instead of `createElementNS` | QName of every node, XSD validation |
| JAXB omits required field | Validation disabled, Java value is null | Validate outbound XML against XSD |
| External client cannot call working local endpoint | Wrong `soap:address`/proxy path | Public WSDL URL, binding/endpoint mapping |
| SOAP signature invalid after XML transform | Modified signed XML region | Ordering of WS-Security/transform steps |
| XML security vulnerability | Parser loads external DTDs/entities or lacks limits | XML parser/message factory hardening, quotas |
| Unexpected Fault | Resolver mis-maps exception or proxy alters body | SOAP version, faultcode/detail, HTTP transport |

### Layer-by-Layer Troubleshooting Flow

~~~mermaid
flowchart TD
    A["SOAP client sends request"] --> B{"Reaches Spring-WS?"}
    B -->|No| C["Check URL, proxy, TLS/mTLS"]
    B -->|Yes| D{"Root QName matches endpoint?"}
    D -->|No| E["Check WSDL/XSD, @PayloadRoot"]
    D -->|Yes| F{"XML complies with XSD?"}
    F -->|No| G["Validation + SOAP Fault"]
    F -->|Yes| H{"JAXB binding or XML Source reads properly?"}
    H -->|No| I["Check method processor, parser, namespaces"]
    H -->|Yes| J{"Business logic returns valid result?"}
    J -->|No| K["Check domain service"]
    J -->|Yes| L["Validate SOAP response + security + client"]
~~~

Separating layers this way prevents editing generated JAXB classes to fix issues caused by reverse proxies or interceptors, and avoids loosening XML validation when the real problem is missing binding configuration.

## 15. Practice Exercise: Two Approaches for One Contract

Using `orders.xsd` from section 2, walk through these steps in a Spring-WS application:

1. Use XJC to generate `GetOrderRequest`, `GetOrderResponse`, and `OrderStatusType`, and inspect the actual `@XmlRootElement`/`ObjectFactory`.
2. Build the **JAXB option** using `@RequestPayload GetOrderRequest` and `@ResponsePayload GetOrderResponse`, with a stub service returning `CONFIRMED`.
3. Build the **XML option** using `@RequestPayload Source` and `@ResponsePayload Source`; read `orderId` by namespace and return a `DOMSource`.
4. **Enable only one option per run** because both map the same root QName. Use the same sample SOAP request to compare outputs.
5. Change prefix `ord` to `x` while keeping the namespace URI. Verify both options still recognize the root and fields.
6. Change the namespace URI from v1 to v2; determine whether the failure occurs at endpoint mapping, validation, or the JAXB/DOM adapter.
7. Remove `orderId`, add an unexpected node, or swap response element order. Enable schema validation to verify the XML handler cannot bypass the XSD.
8. Send a SOAP Header with a correlation ID and explain why it does not appear in `GetOrderRequest` JAXB or the Body `Source`.
9. Trigger a controlled business error and map it to a SOAP Fault, checking both SOAP 1.1 and SOAP 1.2 per your actual contract.
10. Test inputs with many nodes or large XML. Compare DOM memory usage with JAXB models and consider streaming where appropriate.
11. If the service uses WS-Security, verify signature/timestamp via an interceptor and then attempt modifying part of the signed XML. Explain the impact.
12. Use `MockWebServiceClient` and an independent SOAP client generated from the WSDL to test interoperability of both options.

## 16. Selection Principles in Enterprise Projects

**Choose JAXB** when the XSD is clear, messages are stable, and you want the endpoint focused on business delegation and type-checked Java models. **Choose raw XML** when integrations need specialized structures, extension handling, or transformations; in that case maintain a clean XML adapter boundary, hardened parsers/transformers, and full validation.

Before shipping an endpoint to production, always check five things:

1. **Contract:** Real XML requests/responses match QNames, XSD, and WSDL.
2. **Binding:** Parameter/return types are supported by the endpoint adapter; `javax`/`jakarta` and JAXB toolchain are aligned.
3. **Validation:** Both requests and responses are checked against the contract alongside business rules; errors map to proper SOAP Faults.
4. **Security:** SOAP headers, WS-Security, certificates, TLS/mTLS, and XML parsers are handled at the right layers, never trusting unverified input.
5. **Interoperability:** Tested with realistic clients rather than only calling Java methods directly or testing happy paths.

**Conclusion:** `@RequestPayload` in Spring-WS can deliver the SOAP Body to an endpoint as either a **JAXB object** or **raw XML** such as `Source`, depending on method processors and configuration. JAXB gives strongly typed code decoupled from low-level XML details; `Source`/DOM provides direct XML tree control when truly required. Whichever path you choose, **XSD/WSDL remains the contract**, `@PayloadRoot` still requires the exact QName, responses must carry valid payloads, and SOAP security/testing remain mandatory. Keeping these boundaries clear keeps **SPRING_WEB_SERVICES** integrations stable, maintainable, and interoperable across enterprise systems.
