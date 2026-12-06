# Reading and Building Payloads with DOM and Managing Namespaces

## 1. Where Does DOM Fit in Contract-First SOAP Services?

In Spring Web Services (Spring-WS), SOAP services are typically built **contract-first**: XSD describes data types and XML elements, WSDL describes operations and bindings, and Java endpoints receive requests and produce responses conforming to the contract. JAXB/OXM is usually a convenient way to convert between XML and Java objects, yet certain situations require reading or building XML directly.

**DOM (Document Object Model)** is an API that represents XML as an in-memory node tree. It fits when an endpoint only needs to inspect a few elements, handle XML extensions, or integrate with a library expecting `org.w3c.dom.Element`/`Document` rather than JAXB objects. DOM gives explicit control over element names, namespaces, attributes, and node ordering.

However, DOM is error-prone if a developer:

- Compares names by prefix such as `ord:orderId` instead of QName.
- Creates elements with `createElement` instead of `createElementNS`.
- Accidentally selects a deeply nested element via `getElementsByTagNameNS`.
- Treats parseable XML as XSD-valid XML.
- Neglects XXE, DTDs, size limits, and WS-Security requirements.
- Mutates an XML-signed message without accounting for canonicalization and signatures.

This lesson belongs to the **Direct XML Processing** chapter of the **SPRING_WEB_SERVICES** module, focusing on **Reading and building payloads with DOM and managing namespaces**. Throughout the lesson, we use the `GetOrder` contract as a running example and connect it with Spring-WS endpoints, SOAP Faults, JAXB, and enterprise interoperability testing.

After this lesson, you will be able to read DOM using a secure parser, select nodes by QName, create properly namespaced XML, wire DOM into SOAP endpoints, validate against XSD, and design tests for prefixes, default namespaces, nil, attributes, security, and interoperability.

## 2. Distinguishing the SOAP Envelope from the Payload

SOAP 1.1 request:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderRequest correlationId="REQ-2026-001">
            <ord:orderId>ORD-2048</ord:orderId>
            <ord:includeHistory>true</ord:includeHistory>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

The namespaces serve distinct roles:

| Component | Namespace URI | Function |
|---|---|---|
| `Envelope`, `Header`, `Body` | `http://schemas.xmlsoap.org/soap/envelope/` | SOAP 1.1 structure |
| `GetOrderRequest`, `orderId` | `urn:example:orders:v1` | Business contract |
| Unprefixed `correlationId` | No namespace | Unqualified attribute per illustrative XSD |

SOAP 1.2 uses the Envelope namespace `http://www.w3.org/2003/05/soap-envelope`; never confuse this protocol namespace with the business data namespace.

In Spring-WS, `MessageDispatcherServlet` and the SOAP message factory handle the Envelope. For an `@Endpoint` method using `@RequestPayload Element`, the parameter is typically the **root payload element** `GetOrderRequest`, not `soap:Envelope`. If you need SOAP Headers, use `SoapMessage`/`MessageContext` APIs or an appropriate interceptor—do not look for `soap:Header` inside the payload tree.

~~~mermaid
flowchart TD
    A["HTTP SOAP request"] --> B["MessageDispatcherServlet"]
    B --> C["SOAP Envelope / Header / Body"]
    C --> D["Payload QName"]
    D --> E["Spring-WS @PayloadRoot"]
    E --> F["@RequestPayload Element"]
    F --> G["DOM reads fields"]
    G --> H["Application service"]
    H --> I["DOM builds response payload"]
    I --> J["SOAP Body response"]
~~~

Key takeaway: **DOM manipulates the XML tree**, whereas **Spring-WS places the payload tree inside the SOAP Envelope**. Both layers must be tested separately.

## 3. DOM Objects You Need to Know

| API | Role | Notes |
|---|---|---|
| `Document` | XML document | Has one document element |
| `Element` | XML element | Has namespace URI, local name, attributes |
| `Node` | Base type | Can be element, text, comment, CDATA, etc. |
| `NodeList` | Collection of nodes | May contain descendant nodes or various node types |
| `Attr` | Attribute | Has its own QName; not a child element |
| `DocumentBuilderFactory` | Configures DOM parsers | Enable namespace awareness and security |
| `DocumentBuilder` | Parses XML, creates new `Document` | Do not share across threads unless guaranteed safe |
| `DOMSource` | Exposes DOM as a `Source` | Compatible with JAXP and Spring-WS APIs |
| `Transformer` | Serializes/transforms XML | Requires secure configuration |
| `QName` | Namespace URI + local name | Prefix-independent XML identifier |

Illustrative payload tree:

~~~text
Document
└── Element {urn:example:orders:v1}GetOrderRequest
    ├── Attr {}correlationId = "REQ-2026-001"
    ├── Text (whitespace)
    ├── Element {urn:example:orders:v1}orderId
    │   └── Text "ORD-2048"
    ├── Text (whitespace)
    └── Element {urn:example:orders:v1}includeHistory
        └── Text "true"
~~~

Newlines and indentation in XML can appear as `Text` nodes. Therefore, `getFirstChild()` does not necessarily return an `Element`; always check `getNodeType()` while traversing.

## 4. Namespaces and QNames: What to Know Before Writing Java

A QName is the pair:

~~~text
QName = {namespace URI}local name
~~~

The two XML snippets below represent the exact same global element:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1"/>
~~~

~~~xml
<x:GetOrderRequest xmlns:x="urn:example:orders:v1"/>
~~~

Both have QName `{urn:example:orders:v1}GetOrderRequest`. The prefixes `ord` and `x` are merely notation.

Another document using a default namespace:

~~~xml
<GetOrderRequest xmlns="urn:example:orders:v1">
    <orderId>ORD-2048</orderId>
</GetOrderRequest>
~~~

still has root and child QNames in namespace v1. The prefix may be null, but the namespace URI is not null.

### 4.1. Compare QNames, Not Prefixed getNodeName

**Error-prone:**

~~~java
if ("ord:GetOrderRequest".equals(root.getNodeName())) {
    // Depends on the ord prefix in the incoming document.
}
~~~

**Better:**

~~~java
private static final String ORDERS_NS =
    "urn:example:orders:v1";

boolean matches =
    ORDERS_NS.equals(root.getNamespaceURI())
    && "GetOrderRequest".equals(root.getLocalName());
~~~

This accepts `ord:`, `x:`, and a default namespace with the same URI, while refusing to silently accept `urn:example:orders:v2`.

### 4.2. Default Namespaces Do Not Apply to Unprefixed Attributes

Example:

~~~xml
<GetOrderRequest
    xmlns="urn:example:orders:v1"
    correlationId="REQ-2026-001"/>
~~~

- Element `GetOrderRequest` belongs to namespace v1.
- Attribute `correlationId` has **no namespace**.

To read it:

~~~java
String correlationId =
    root.getAttribute("correlationId");
~~~

If an attribute is declared with a namespace, such as `ord:messageType`, you must use `getAttributeNS(ORDERS_NS, "messageType")`. XSD governs whether attributes are qualified or unqualified via `attributeFormDefault` and `form`.

A namespace URI does not have to be the URL hosting the XSD file. A document may load its schema from `https://api.example.test/ws/orders-v1.xsd` while declaring `targetNamespace="urn:example:orders:v1"`. Never change the namespace merely because the server or metadata URL moved.

## 5. Contract-First XSD for GetOrder

Standalone XSD example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified"
    attributeFormDefault="unqualified">

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId">
                    <xs:simpleType>
                        <xs:restriction base="xs:string">
                            <xs:minLength value="1"/>
                        </xs:restriction>
                    </xs:simpleType>
                </xs:element>
                <xs:element name="includeHistory"
                            type="xs:boolean"
                            minOccurs="0"/>
            </xs:sequence>
            <xs:attribute name="correlationId"
                          type="xs:string"
                          use="required"/>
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
~~~

According to the XSD:

- Request root is `{urn:example:orders:v1}GetOrderRequest`.
- `orderId` is required and at least one character long.
- `includeHistory` is optional, but if present must be `xs:boolean`.
- `correlationId` is a required, unqualified attribute.
- Response root is `GetOrderResponse`, with child `orderId` before `status`.
- All child elements in the example belong to namespace v1 because `elementFormDefault="qualified"`.

**DOM allows creating any tree even if it violates the XSD.** Therefore, building valid nodes and validating against the schema are two separate steps.

## 6. Parsing XML into a Namespace-Aware DOM

To parse XML from a string:

~~~java
import java.io.StringReader;

import javax.xml.parsers.DocumentBuilderFactory;

import org.w3c.dom.Document;
import org.xml.sax.InputSource;

DocumentBuilderFactory factory =
    DocumentBuilderFactory.newInstance();

factory.setNamespaceAware(true);

Document document =
    factory.newDocumentBuilder().parse(
        new InputSource(new StringReader(xml))
    );
~~~

`setNamespaceAware(true)` is vital: it ensures DOM populates `namespaceURI` and `localName` properly. However, the snippet above **is not yet securely configured** for untrusted input.

### 6.1. Secure DOM Parser: Blocking DTDs and External Entities

Illustrative helper:

~~~java
import java.io.StringReader;

import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;

import org.w3c.dom.Document;
import org.xml.sax.InputSource;

public final class SafeDomReader {

    private SafeDomReader() {
    }

    public static Document parse(String xml) throws Exception {
        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );

        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );

        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );

        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );

        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD,
            ""
        );

        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA,
            ""
        );

        DocumentBuilder builder = factory.newDocumentBuilder();

        return builder.parse(
            new InputSource(new StringReader(xml))
        );
    }
}
~~~

Security principles:

1. Disallow `DOCTYPE` and external entities if the contract does not need them. This mitigates XXE and entity expansion.
2. `setExpandEntityReferences(false)` does not replace other entity-blocking controls.
3. Some XML parsers/providers may not support the features/attributes above. When the security policy cannot be enforced, **fail closed** instead of silently falling back to a default factory.
4. Beyond XXE, enforce request size limits, XML depth, node count limits, timeouts, and concurrency bounds.
5. Other pipeline components such as the SOAP message factory, `Transformer`, and `SchemaFactory` must also be hardened individually.

When using `@RequestPayload Element` in Spring-WS, the framework has usually already parsed the SOAP request before passing `Element` to your method. You do not need to re-parse the Envelope just to inspect the payload root. The helper above is useful when the application explicitly reads an XML string or file.

### 6.2. Checking the Root QName

~~~java
import org.w3c.dom.Element;

Document document = SafeDomReader.parse(xml);
Element root = document.getDocumentElement();

if (root == null) {
    throw new IllegalArgumentException(
        "XML has no root element"
    );
}

boolean correctRoot =
    "urn:example:orders:v1".equals(root.getNamespaceURI())
    && "GetOrderRequest".equals(root.getLocalName());

if (!correctRoot) {
    throw new IllegalArgumentException(
        "Payload root QName does not match contract"
    );
}
~~~

When a request is handled via `@PayloadRoot`, Spring-WS likewise dispatches by payload QName. Knowing how to check QNames directly remains valuable for XML adapters, gateways, or DOM flows outside endpoint mappings.

## 7. Traversing Child Nodes: Avoiding Accidental Descendant Matches

DOM offers:

~~~java
NodeList matches = root.getElementsByTagNameNS(
    "urn:example:orders:v1",
    "orderId"
);
~~~

This API searches all matching **descendant elements**, not just direct children. If XML contains an `orderId` nested inside `filter` and another `orderId` directly under the request, taking `matches.item(0)` can be semantically wrong. Mentioning `filter` here would only satisfy XSD if declared in the schema; the point is distinguishing DOM traversal behavior.

### 7.1. Helper to Find a Direct Child by QName

~~~java
import org.w3c.dom.Element;
import org.w3c.dom.Node;

public final class DomFields {

    private DomFields() {
    }

    public static Element directChild(
            Element parent,
            String namespaceUri,
            String localName) {

        for (Node node = parent.getFirstChild();
             node != null;
             node = node.getNextSibling()) {

            if (node.getNodeType() != Node.ELEMENT_NODE) {
                continue;
            }

            Element child = (Element) node;

            if (namespaceUri.equals(child.getNamespaceURI())
                    && localName.equals(child.getLocalName())) {
                return child;
            }
        }

        return null;
    }

    public static Element requiredChild(
            Element parent,
            String namespaceUri,
            String localName) {

        Element found = directChild(
            parent,
            namespaceUri,
            localName
        );

        if (found == null) {
            throw new IllegalArgumentException(
                "Missing required field: " + localName
            );
        }

        return found;
    }
}
~~~

Usage:

~~~java
Element orderId = DomFields.requiredChild(
    root,
    "urn:example:orders:v1",
    "orderId"
);

String orderIdValue = orderId.getTextContent();
~~~

This helper only picks **the first element matching the QName**. It does not verify occurrence counts, `xs:sequence` order, or data types. XSD validation must verify the validity of the entire payload.

### 7.2. getTextContent Does Not Return Only Direct Text Nodes

For `<ord:orderId>ORD-2048</ord:orderId>`, `getTextContent()` works well because XSD defines simple-type content. However, for an element with nested elements or mixed content, the method concatenates text from all descendants and loses structure. Never use it on a complex element and assume all XML structure was preserved.

Do not blindly `trim()` every value. `xs:string` and `xs:token` have different whitespace rules; trimming outside the contract can alter user data.

## 8. Reading Attributes with Correct Namespaces and Distinguishing Missing vs. Empty

In the example XSD, `correlationId` is an unqualified attribute:

~~~xml
<ord:GetOrderRequest
    xmlns:ord="urn:example:orders:v1"
    correlationId="REQ-2026-001">
    <ord:orderId>ORD-2048</ord:orderId>
</ord:GetOrderRequest>
~~~

Getting the value:

~~~java
String correlationId =
    root.getAttribute("correlationId");
~~~

However, `getAttribute` returns `""` when the attribute is absent, the same as when it is present with an empty value. To distinguish them:

~~~java
if (!root.hasAttribute("correlationId")) {
    throw new IllegalArgumentException(
        "Missing correlationId"
    );
}

String correlationId = root.getAttribute("correlationId");
~~~

For qualified attributes, use `hasAttributeNS(namespaceUri, localName)` and `getAttributeNS(namespaceUri, localName)`.

Note that `xmlns:ord` is a namespace declaration in `XMLConstants.XMLNS_ATTRIBUTE_NS_URI`. It is not a regular business attribute. When counting attributes to validate a contract, never treat namespace declarations as business fields.

## 9. DOM Returns Strings; XSD Types Must Be Converted Properly

### 9.1. xs:boolean Differs from Boolean.parseBoolean

XSD allows `xs:boolean` lexical values `true`, `false`, `1`, and `0`. However:

~~~java
Boolean.parseBoolean("1")  // false
~~~

Because Java does not treat `"1"` as true. A helper for XSD-validated text:

~~~java
public static boolean parseXsdBoolean(String value) {
    return switch (value) {
        case "true", "1" -> true;
        case "false", "0" -> false;
        default -> throw new IllegalArgumentException(
            "Invalid xs:boolean value"
        );
    };
}
~~~

If the schema/adapter requires whitespace normalization, handle it according to the actual datatype. Never relax parsing by treating every string other than `"true"` as false.

### 9.2. Use BigDecimal for xs:decimal

For monetary values:

~~~java
BigDecimal amount =
    new BigDecimal(amountElement.getTextContent());
~~~

Avoid converting via `double` when decimal precision matters. DOM does not check `totalDigits`, `fractionDigits`, or min/max bounds; enforce XSD and business constraints.

### 9.3. xs:dateTime and Offsets

An `xs:dateTime` element may include an offset like `2026-11-27T09:30:00+07:00` or omit a timezone depending on valid values. DOM preserves the lexical text; if converting to `Instant`, `OffsetDateTime`, or `XMLGregorianCalendar`, define an explicit policy for offsets, precision, and missing timezones. Never silently assume every timestamp is UTC.

## 10. Distinguishing Absent, Empty, and xsi:nil

An update request might declare:

~~~xml
<xs:element name="deliveryNote"
            type="xs:string"
            minOccurs="0"
            nillable="true"/>
~~~

Three messages carry distinct meanings:

**Absent element:**

~~~xml
<!-- No deliveryNote -->
~~~

**Present and empty element:**

~~~xml
<ord:deliveryNote xmlns:ord="urn:example:orders:v1"/>
~~~

**Present element with nil:**

~~~xml
<ord:deliveryNote
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

Example reading with DOM:

~~~java
import javax.xml.XMLConstants;
import org.w3c.dom.Element;

Element note = DomFields.directChild(
    requestRoot,
    ORDERS_NS,
    "deliveryNote"
);

if (note == null) {
    // Element is absent.
} else {
    String nilText = note.getAttributeNS(
        XMLConstants.W3C_XML_SCHEMA_INSTANCE_NS_URI,
        "nil"
    );

    boolean isNil =
        "true".equals(nilText) || "1".equals(nilText);

    if (isNil) {
        // Element is present and marked nil.
    } else {
        String value = note.getTextContent();
        // May be "" or non-empty text.
    }
}
~~~

In this example, `ORDERS_NS` stands for the constant `urn:example:orders:v1`. XSD validation should confirm the element is nillable and contains no invalid child content when `xsi:nil` is true.

Never use `getTextContent().isEmpty()` to conclude an element is nil: empty text and nil are distinct states. In update semantics, a contract might specify absent = keep unchanged, nil = clear, empty = set empty string. This is a **business rule of the contract**, not an automatic meaning imposed by DOM.

## 11. Creating a Document and XML Elements with Proper Namespaces

Creating a new DOM document:

~~~java
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

DocumentBuilderFactory factory =
    DocumentBuilderFactory.newInstance();

factory.setNamespaceAware(true);

Document document =
    factory.newDocumentBuilder().newDocument();
~~~

Because `newDocument()` only creates an empty `Document`, it does not parse XML from an untrusted source. That still does not exempt other parse/import/transform steps in the pipeline from security requirements.

### 11.1. Why Can createElement Produce the Wrong QName?

Wrong if the contract requires namespace v1:

~~~java
Element response =
    document.createElement("GetOrderResponse");
~~~

The node's local name looks right, yet **it has no v1 namespace URI**. Clients validating against XSD may reject `{}GetOrderResponse` instead of `{urn:example:orders:v1}GetOrderResponse`.

Correct:

~~~java
String ordersNs = "urn:example:orders:v1";

Element response = document.createElementNS(
    ordersNs,
    "ord:GetOrderResponse"
);
~~~

Creating children with proper QNames:

~~~java
Element id = document.createElementNS(
    ordersNs,
    "ord:orderId"
);

id.setTextContent("ORD-2048");

Element status = document.createElementNS(
    ordersNs,
    "ord:status"
);

status.setTextContent("PAID");
~~~

### 11.2. Explicit Namespace Declarations

If using prefix `ord`, you can declare:

~~~java
import javax.xml.XMLConstants;

response.setAttributeNS(
    XMLConstants.XMLNS_ATTRIBUTE_NS_URI,
    "xmlns:ord",
    ordersNs
);
~~~

You can also create elements with a default namespace:

~~~java
Element response = document.createElementNS(
    ordersNs,
    "GetOrderResponse"
);

response.setAttributeNS(
    XMLConstants.XMLNS_ATTRIBUTE_NS_URI,
    "xmlns",
    ordersNs
);
~~~

Both approaches yield the same root QName. Prefix choice only affects serialization, not the contract, provided the URI and local name match.

### 11.3. appendChild Order Must Follow xs:sequence

~~~java
document.appendChild(response);
response.appendChild(id);
response.appendChild(status);
~~~

The XSD defines `orderId` followed by `status`. Reversing the order can make the response invalid even when both elements have the right namespace.

Expected output:

~~~xml
<ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-2048</ord:orderId>
    <ord:status>PAID</ord:status>
</ord:GetOrderResponse>
~~~

If an unqualified attribute is needed:

~~~java
response.setAttribute("correlationId", "REQ-2026-001");
~~~

If a qualified attribute is needed:

~~~java
response.setAttributeNS(
    ordersNs,
    "ord:messageType",
    "STATUS"
);
~~~

However, **only add attributes if declared in the response XSD**. Having the right namespace does not by itself guarantee XSD validity.

## 12. Importing Nodes from Another Document and Preserving Owner Document

Every DOM node has an `ownerDocument`. If you read data from XML document A and want to copy a subtree into response document B, never blindly call `appendChild` with a node from A inside B: DOM may throw `WRONG_DOCUMENT_ERR`.

Use `importNode` to copy:

~~~java
import org.w3c.dom.Node;

Node copied = responseDocument.importNode(
    sourceElement,
    true
);

responseParent.appendChild(copied);
~~~

The `true` argument requests a deep import including child nodes. If you want to transfer ownership instead of copying, DOM provides `adoptNode`, though you should understand implementation behavior and node state.

**Caution:** Copying an XML fragment from a request into a response does not guarantee that fragment conforms to the response XSD. Check namespaces, order, cardinality, attributes, and values that must not be echoed back to partners. Never copy an entire request just to save response-building code.

Never rewrite prefixes using string search-and-replace like `replace("ord:", "x:")`. If prefixes or namespaces must change, use DOM namespace APIs and verify QNames afterward. For WS-Security-signed XML, changing content or namespace declarations can invalidate the signature.

## 13. Serializing DOM to XML

In unit tests and adapters, DOM can be serialized via JAXP `Transformer`:

~~~java
import java.io.StringWriter;

import javax.xml.XMLConstants;
import javax.xml.transform.OutputKeys;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamResult;

public static String toXml(Document document)
        throws Exception {

    TransformerFactory factory =
        TransformerFactory.newInstance();

    factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING,
        true
    );

    factory.setAttribute(
        XMLConstants.ACCESS_EXTERNAL_DTD,
        ""
    );

    factory.setAttribute(
        XMLConstants.ACCESS_EXTERNAL_STYLESHEET,
        ""
    );

    Transformer transformer = factory.newTransformer();

    transformer.setOutputProperty(
        OutputKeys.OMIT_XML_DECLARATION,
        "yes"
    );

    StringWriter writer = new StringWriter();

    transformer.transform(
        new DOMSource(document),
        new StreamResult(writer)
    );

    return writer.toString();
}
~~~

Here `newTransformer()` creates an **identity transformer** to write the DOM tree out as text. In production, verify the XML provider supports these security attributes; otherwise fail closed or use a policy-compliant provider/mechanism.

### 13.1. Why Not Compare XML Byte-for-Byte?

Two outputs:

~~~xml
<ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-2048</ord:orderId>
</ord:GetOrderResponse>
~~~

and:

~~~xml
<x:GetOrderResponse xmlns:x="urn:example:orders:v1">
    <x:orderId>ORD-2048</x:orderId>
</x:GetOrderResponse>
~~~

have identical QNames. Prefixes, attribute order, indentation whitespace, empty-element syntax, and namespace declaration placement can all vary while remaining contract-valid.

In tests, parse output with a namespace-aware parser, verify QNames and values, and validate against the XSD. **Never use byte-for-byte string equality as a substitute for XML semantic comparison.** When messages carry XML signatures, canonicalization/signature verification is a separate concern and cannot be inferred from matching business fields.

### 13.2. Avoiding XML Injection When Setting Text

If status or note contains:

~~~text
PAID & CLOSED
~~~

then:

~~~java
statusElement.setTextContent("PAID & CLOSED");
~~~

lets the serializer escape `&` into valid XML like `&amp;`. Never build XML by concatenating raw input:

~~~java
// Error-prone and can produce unintended markup.
String output =
    "<ord:status>" + userSuppliedStatus + "</ord:status>";
~~~

Even though DOM avoids direct markup concatenation, input data must still be validated against XSD and business rules.

## 14. Using DOM in a Spring-WS @Endpoint

Spring-WS supports DOM payload types in its argument/return value processors once annotation endpoint infrastructure is enabled. With Java Config, `@EnableWs` (or equivalent configuration) and component scanning covering `@Endpoint` classes are required.

An endpoint reading a DOM request and returning a response element:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;

import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.w3c.dom.Document;
import org.w3c.dom.Element;

@Endpoint
public class GetOrderDomEndpoint {

    private static final String NS = "urn:example:orders:v1";

    private final OrderApplicationService service;

    public GetOrderDomEndpoint(OrderApplicationService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public Element getOrder(
            @RequestPayload Element request)
            throws ParserConfigurationException {

        Element idElement = DomFields.requiredChild(
            request,
            NS,
            "orderId"
        );

        String orderId = idElement.getTextContent();

        if (orderId.isEmpty()) {
            throw new IllegalArgumentException(
                "orderId cannot be empty"
            );
        }

        String correlationId =
            request.getAttribute("correlationId");

        String status = service.findStatus(orderId);

        DocumentBuilderFactory domFactory =
            DocumentBuilderFactory.newInstance();

        domFactory.setNamespaceAware(true);

        Document document =
            domFactory.newDocumentBuilder().newDocument();

        Element response = document.createElementNS(
            NS,
            "ord:GetOrderResponse"
        );

        response.setAttributeNS(
            XMLConstants.XMLNS_ATTRIBUTE_NS_URI,
            "xmlns:ord",
            NS
        );

        document.appendChild(response);

        Element id = document.createElementNS(
            NS,
            "ord:orderId"
        );
        id.setTextContent(orderId);

        Element state = document.createElementNS(
            NS,
            "ord:status"
        );
        state.setTextContent(status);

        response.appendChild(id);
        response.appendChild(state);

        return response;
    }
}
~~~

This example assumes:

- Spring-WS has registered `@Endpoint` and argument/return value processors supporting DOM `Element` in your version.
- `OrderApplicationService` is a business service exposing `findStatus(String)`.
- The XSD/WSDL declares the request and response as shown.
- A validator is configured at the SOAP boundary if schema-invalid payloads are to be rejected.
- Endpoint exceptions are mapped to appropriate SOAP Faults; the example does not yet declare a resolver.

The `correlationId` variable illustrates reading an unqualified attribute; the snippet does not use it further. In production, propagate it into correlation/logging per policy or remove the unused read.

Most importantly: **`@RequestPayload Element` receives the payload tree**, and `@ResponsePayload Element` lets Spring-WS place the returned element into the SOAP Body. Here we create a brand-new response `Document` instead of mutating the request DOM in place.

### 14.1. When to Use DOMSource or Source?

Some XML processing APIs accept `javax.xml.transform.Source`:

~~~java
import javax.xml.transform.dom.DOMSource;

DOMSource source = new DOMSource(document);
~~~

This wraps a DOM tree for a `Source`-accepting API. However, a Spring-WS `Source` parameter may arrive as a `DOMSource`, `SAXSource`, or another implementation depending on configuration; never blindly cast it to `DOMSource`.

If you need DOM from a non-DOM `Source`, transform it into a `DOMResult` using a hardened transformer. Keep in mind that this adds memory overhead, so consider streaming for large payloads.

### 14.2. DOM vs. JAXB in Endpoint Signatures

A typical JAXB endpoint might look like:

~~~java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request) {
    // Based on JAXB classes generated from XSD.
}
~~~

A DOM endpoint uses `Element` instead of generated JAXB classes. For complex requests, JAXB/OXM models XSD types, lists, and nil/optional semantics more cleanly. DOM is handy when you need direct tree manipulation or want to avoid converting the entire payload into an object graph.

Neither approach skips XSD verification. If a DOM response has the wrong QName, clients will still reject it even though the server threw no exception while building the `Document`.

### 14.3. Do Not Assume DOM Payload Lets You Modify the SOAP Header

If a client sends a WS-Security `UsernameToken`, `BinarySecurityToken`, or XML Signature in the SOAP Header, receiving a DOM payload in the endpoint does not mean those tokens live in that tree. Use security interceptors or `SoapMessage` APIs to process Headers and verify tokens/certificates per policy.

Never mutate a signed request DOM without understanding signature verification. If a gateway genuinely needs to transform XML, explicitly design the verify/transform/re-sign order and protected elements.

## 15. XSD Validation Must Not Be Skipped When Using DOM

DOM reads and creates XML trees, yet does not enforce XML Schema rules automatically:

- QNames, `minOccurs`, `maxOccurs`.
- `xs:sequence` ordering.
- `xs:choice` branches.
- Datatypes like `xs:boolean`, `xs:decimal`, `xs:dateTime`.
- Facets such as enumeration, pattern, `minLength`, `maxLength`.
- `xsi:nil` values and nillability.
- `default` and `fixed` value constraints.

### 15.1. Validating a Document Directly with JAXP

Illustrative example:

~~~java
import java.io.File;

import javax.xml.XMLConstants;
import javax.xml.transform.dom.DOMSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

SchemaFactory factory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);

factory.setFeature(
    XMLConstants.FEATURE_SECURE_PROCESSING,
    true
);

factory.setProperty(
    XMLConstants.ACCESS_EXTERNAL_DTD,
    ""
);

factory.setProperty(
    XMLConstants.ACCESS_EXTERNAL_SCHEMA,
    ""
);

Schema schema = factory.newSchema(
    new File("src/main/resources/xsd/orders-v1.xsd")
);

Validator validator = schema.newValidator();
validator.validate(new DOMSource(document));
~~~

The `File` path above works when running from the project root; for packaged JAR/WAR deployments, load schemas via classpath resources or trusted URIs and configure an `LSResourceResolver` for imports/includes if used.

Reuse `Schema` per API thread-safety guarantees and create a separate `Validator` per validation or per thread—never share a mutable `Validator` across concurrent requests. Restrict external schema access; never let an untrusted XML payload direct the validator to arbitrary URLs/files.

### 15.2. PayloadValidatingInterceptor at the Spring-WS Layer

Example Java configuration:

~~~java
import java.util.List;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class OrdersValidationConfig implements WsConfigurer {

    private final XsdSchema schema;

    public OrdersValidationConfig(
            @Qualifier("ordersSchema") XsdSchema schema) {
        this.schema = schema;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {

        PayloadValidatingInterceptor validator =
            new PayloadValidatingInterceptor();

        validator.setXsdSchema(schema);
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);

        interceptors.add(validator);
    }
}
~~~

This assumes bean `ordersSchema` is registered from an XSD covering both request and response, with any imports/includes properly resolved. The validator checks XML structure before/after the endpoint as configured, but **does not authenticate callers or verify WS-Security signatures**.

Verify through tests that an invalid request triggers no business side effects. If the endpoint returns a DOM response missing `status` or with reversed child order, response validation must catch it instead of sending a contract-violating message.

### 15.3. Publishing WSDL/XSD Is a Separate Responsibility

`DefaultWsdl11Definition` and `XsdSchema` beans can publish metadata via `MessageDispatcherServlet`. However, a client being able to fetch `orders.wsdl` does not guarantee requests/responses are validated. Conversely, passing schema validation locally does not prove external network clients can fetch every XSD import/include.

Always test both **GET metadata** and **POST SOAP requests**.

## 16. SOAP Faults and Error Classification

A DOM endpoint can encounter different categories of errors:

| Category | Example | Recommended Outcome |
|---|---|---|
| XML parsing | Unclosed tags, non-well-formed data | XML/SOAP processing error |
| SOAP version | SOAP 1.2 Envelope sent to 1.1-only server | Fault/HTTP response per binding |
| XSD validation | Missing `orderId`, wrong QName, bad sequence | SOAP Fault for non-conforming request |
| Domain validation | Order not found or caller unauthorized | Stable business SOAP Fault |
| Infrastructure | Database/queue failure | Server/receiver Fault without leaking internals |

SOAP 1.1 uses `faultcode`, `faultstring`, and `detail`. SOAP 1.2 uses `Code`, `Reason`, and `Detail`. In Spring-WS, `EndpointExceptionResolver` or `@SoapFault` annotations map errors to Faults when configured properly.

Never return HTTP 200 with a success-looking payload merely because code caught a DOM exception. Also never expose stack traces, SQL, file paths, tokens, or certificate details in Fault Detail.

## 17. Standalone Unit Testing DOM with JUnit

Write XML fixtures independently from the XSD/WSDL. If you only test XML generated by your own DOM-building code and read it back with your own helper, both sides may share a namespace bug that tests miss.

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.w3c.dom.Document;
import org.w3c.dom.Element;

class DomNamespaceTest {

    private static final String NS = "urn:example:orders:v1";

    @Test
    void prefixChangeDoesNotChangeQName() throws Exception {
        String xml = """
            <x:GetOrderRequest
                xmlns:x="urn:example:orders:v1"
                correlationId="REQ-001">
                <x:orderId>ORD-2048</x:orderId>
            </x:GetOrderRequest>
            """;

        Document doc = SafeDomReader.parse(xml);
        Element root = doc.getDocumentElement();

        assertEquals(NS, root.getNamespaceURI());
        assertEquals("GetOrderRequest", root.getLocalName());

        Element orderId = DomFields.requiredChild(
            root,
            NS,
            "orderId"
        );

        assertEquals("ORD-2048", orderId.getTextContent());
        assertEquals("REQ-001", root.getAttribute("correlationId"));
    }

    @Test
    void defaultNamespaceAlsoMatches() throws Exception {
        String xml = """
            <GetOrderRequest
                xmlns="urn:example:orders:v1"
                correlationId="REQ-002">
                <orderId>ORD-2049</orderId>
            </GetOrderRequest>
            """;

        Element root = SafeDomReader.parse(xml)
            .getDocumentElement();

        assertEquals(NS, root.getNamespaceURI());
        assertEquals("GetOrderRequest", root.getLocalName());
    }
}
~~~

This example reuses the helpers above. A real project needs JUnit 5 dependencies, test configuration, and helper classes. It does not prove full XSD compliance without invoking a validator; add separate validation tests.

### 17.1. Checking Output by QName and XSD

For a newly built response:

~~~java
Element root = document.getDocumentElement();

assertEquals(
    "urn:example:orders:v1",
    root.getNamespaceURI()
);

assertEquals("GetOrderResponse", root.getLocalName());

Element status = DomFields.requiredChild(
    root,
    "urn:example:orders:v1",
    "status"
);

assertEquals("PAID", status.getTextContent());
~~~

Then validate the whole `Document` to catch missing `orderId`, wrong sequence, invalid types, or undeclared attributes. Never rely solely on raw XML string equality: serializers are free to choose different prefixes while keeping QNames valid.

### 17.2. Important Boundary Test Matrix

| Case | Data | Expected Outcome |
|---|---|---|
| N1 | Prefix `ord`, namespace v1 | Read accurately |
| N2 | Prefix `x`, namespace v1 | Read identically to N1 |
| N3 | Default namespace v1 | Read identically to N1 |
| N4 | Namespace v2 | Rejected, not treated as v1 |
| N5 | Missing `orderId` | Rejected by XSD |
| N6 | Empty `orderId` | Rejected by XSD (`minLength` 1) |
| N7 | Missing `correlationId` | Rejected by XSD |
| N8 | Unqualified attribute `correlationId` | Read properly via `getAttribute("correlationId")` |
| N9 | `includeHistory` value `1` | Valid per `xs:boolean` |
| N10 | `includeHistory` absent | Valid (`minOccurs` 0) |
| N11 | `orderId` nested inside wrong branch | Not mistakenly picked as a valid direct child |
| N12 | Response root/child built via `createElement` | Rejected by XSD for missing namespace |
| N13 | Response puts `status` before `orderId` | Rejected by XSD sequence |
| N14 | XML with `DOCTYPE`/external entity | Secure parser rejects/blocks external access |
| N15 | Oversized or overly deep payload | Bounded by resource policy |

For negative tests, verify the failure stems from the **intended contract violation**, not from a missing XSD file or misconfigured test.

## 18. Testing a Spring-WS Endpoint with MockWebServiceClient

`spring-ws-test` lets you send payloads to an application context containing endpoints without starting a real HTTP server:

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

class GetOrderEndpointTest {

    private final MockWebServiceClient client;

    GetOrderEndpointTest(ApplicationContext context) {
        client = MockWebServiceClient.createClient(context);
    }

    @Test
    void domEndpointReturnsContractResponse() {
        String request = """
            <x:GetOrderRequest
                xmlns:x="urn:example:orders:v1"
                correlationId="REQ-001">
                <x:orderId>ORD-2048</x:orderId>
            </x:GetOrderRequest>
            """;

        String response = """
            <x:GetOrderResponse xmlns:x="urn:example:orders:v1">
                <x:orderId>ORD-2048</x:orderId>
                <x:status>PAID</x:status>
            </x:GetOrderResponse>
            """;

        client.sendRequest(
                withPayload(new StringSource(request))
            )
            .andExpect(
                payload(new StringSource(response))
            );
    }
}
~~~

This is a **test skeleton**: running it requires configuring the Spring test extension, `ApplicationContext`, `@EnableWs`, component scan, and a test `OrderApplicationService` bean returning status `PAID`. Choose XML matchers that respect namespace semantics rather than comparing arbitrary prefixes.

Additional integration cases:

- Requests missing `orderId` or `correlationId` must be rejected by XSD validation.
- A v2 QName must never be routed or accepted as v1.
- The SOAP response must have the exact root QName and child ordering.
- On business errors, return a SOAP Fault without exposing internal details.
- If WS-Security is enabled, test signatures/tokens/certificates through the real pipeline.

`MockWebServiceClient` does not verify HTTP `Content-Type`, servlet mapping, gateways, TLS, or WSDL address. Cover those with real HTTP SOAP tests and at least one independent client (e.g., a SOAP tool or .NET client) during interoperability testing.

## 19. Securing DOM in Enterprise Services

### 19.1. XXE Is a Parser Risk, Not Specific to DOM

If an XML parser permits DTDs and external entities, an untrusted request can trigger unintended local file or external URL access. Configuring a secure parser as in Section 6 is necessary, but you must also check the SOAP message factory, `Transformer`, `SchemaFactory`, and any other XML parsing libraries in use. Never assume one safe helper secures the whole pipeline.

### 19.2. Memory Management and Input Limits

DOM keeps the entire XML tree in memory. When item counts are large or payloads are complex, object node overhead can significantly exceed raw XML size. Enforce limits on:

- HTTP/SOAP body size and node count.
- XML depth and XSD occurrence counts.
- Timeouts and concurrency.
- Logging verbosity—avoid logging full messages containing sensitive data.
- StAX/streaming instead of DOM when payloads can grow very large.

### 19.3. WS-Security and XML Signatures

XML Signatures protect referenced regions via canonicalization rules. Once a message is signed, changing namespace declarations, element structure, or content can invalidate the signature; matching business fields alone does not keep a signature valid.

The system must verify trust, certificates, signatures, and caller authorization at the proper layers before trusting data. DOM only manipulates trees; it does not verify identity or message integrity.

## 20. Choosing DOM vs. JAXB/OXM, XPath, or StAX?

| Criterion | DOM | JAXB/OXM | XPath | StAX |
|---|---|---|---|---|
| Reading a few fields | Direct | May generate many classes | Very well suited | Requires event handling |
| Building structured responses | Explicit node creation | Generated from Java objects | Not an XML builder | Sequential writing |
| Namespace handling | Explicit via NS APIs | Driven by binding/XSD | Via `NamespaceContext` | Via reader/writer namespaces |
| Very large payloads | Holds tree, high memory | Builds object graph | May materialize many nodes | Generally better for streaming |
| XSD validation | Configured separately | Configured separately | Does not validate itself | Configured separately |
| Schemas with complex choice/lists | Verbose traversal code | Usually cleaner | XPath can get brittle | Requires streaming state logic |
| Mutating the XML tree | Well suited | Round-trip via objects | Mainly selects nodes | No default tree model |

Use DOM when you need tree-level control on moderate payloads. Use JAXB when the contract has many data types, lists, or complex mapping logic. Use XPath when you only need to extract a few clear nodes. Use StAX when streaming matters more than tree navigation.

Tool choice must never alter the contract: QNames, XSD constraints, WSDL bindings, SOAP Faults, and security policies remain binding commitments.

## 21. Real-World Scenario: Response Looks Right but Client Rejects It

A development team returns this XML:

~~~xml
<GetOrderResponse>
    <orderId>ORD-2048</orderId>
    <status>PAID</status>
</GetOrderResponse>
~~~

To the eye, every element name looks right. However, the WSDL/XSD requires namespace `urn:example:orders:v1`. Because the code called:

~~~java
document.createElement("GetOrderResponse");
document.createElement("orderId");
document.createElement("status");
~~~

none of those nodes carry the v1 namespace. Clients generated from the XSD throw unexpected-element errors or fail to unmarshal the response.

The fix is creating elements via:

~~~java
document.createElementNS(
    "urn:example:orders:v1",
    "ord:GetOrderResponse"
);

document.createElementNS(
    "urn:example:orders:v1",
    "ord:orderId"
);
~~~

and declaring the namespace if prefix `ord` is used. Then validate against the XSD rather than merely eyeballing the XML output.

Another common bug is using `getElementsByTagNameNS` to grab the first `orderId` across all descendants, accidentally picking a value from a nested object. Fix it by reading direct children per the schema and rejecting invalid input with validation—never "fix" it by disabling XSD or ignoring namespaces.

## 22. Comprehensive Practice Exercise

Design the `GetShipmentStatus` SOAP operation:

~~~text
targetNamespace: urn:example:shipping:v1
request element: GetShipmentStatusRequest
response element: GetShipmentStatusResponse
~~~

Requirements:

- Request has a required, qualified `shipmentId`.
- Optional `includeEvents` of type `xs:boolean`.
- Required, unqualified attribute `correlationId`.
- Response has `shipmentId` before `status`.
- `status` is an enum of `CREATED`, `IN_TRANSIT`, `DELIVERED`.

Tasks:

1. Create the XSD and determine QNames for all root and child elements.
2. Use a namespace-aware, secure DOM parser to read sample payloads.
3. Test two XML inputs with the same QName: one using `sh:`, one using a default namespace.
4. Read `shipmentId` with a direct-child helper, independent of prefix.
5. Read `correlationId` and distinguish missing from empty.
6. Parse `includeEvents`, supporting XSD lexical forms `true`, `false`, `1`, `0`, and distinguish absent.
7. Use `createElementNS` to build a properly namespaced response.
8. Build a response with intentionally reversed child order and verify the XSD validator rejects it.
9. Use a Spring-WS endpoint accepting `@RequestPayload Element` and returning `@ResponsePayload Element`.
10. Send an XSD-invalid request and verify business logic does not execute and a policy-compliant SOAP Fault is returned.
11. Test the parser with `DOCTYPE` and external entities and confirm no external resource access occurs.
12. Test the response with an independent client to prove compatibility does not depend on prefix formatting.

**Acceptance criteria:** Identical QNames behave identically regardless of prefix; wrong namespaces or schema violations are caught; the response DOM has contract QNames and ordering; the parser never accesses untrusted external resources.

## 23. Checklist Before Shipping DOM to Production

- [ ] Clearly distinguish whether you are handling the SOAP payload or the full Envelope.
- [ ] Parsers reading untrusted XML have namespace awareness enabled and XXE blocked.
- [ ] Match using `namespaceURI` + `localName`, never hardcoded prefixes.
- [ ] Do not confuse element default namespaces with unqualified attributes.
- [ ] Traverse direct children when the XSD specifies direct children.
- [ ] Use `hasAttribute` when distinguishing absent vs. empty attributes.
- [ ] Distinguish absent, empty, and `xsi:nil` when required by the contract.
- [ ] Use `createElementNS` and `setAttributeNS` appropriately when building XML.
- [ ] Never build XML by concatenating untrusted input strings.
- [ ] Preserve ordering and cardinality required by XSD.
- [ ] Validate both requests and responses, not just well-formed parsing.
- [ ] Never arbitrarily mutate the DOM of signed messages.
- [ ] Enforce resource limits for large XML and consider streaming.
- [ ] Test alternate prefixes, default namespaces, v2 namespaces, attributes, and schema errors.
- [ ] Test SOAP Faults, security controls, and independent clients.

## 24. Key Takeaways

- **DOM represents XML as a tree**, well suited when explicit node reading/building is needed.
- **QName = namespace URI + local name**. Prefixes are just syntax in the serialized XML.
- **`setNamespaceAware(true)`** is essential for reading namespaces accurately when parsing DOM.
- **`createElementNS` and `setAttributeNS`** build accurate QNames; `createElement` does not attach the XSD namespace automatically.
- **DOM does not automatically harden the XML parser or validate XSD**: both require dedicated configuration and tests.
- **Spring-WS can accept/return DOM payloads**, yet the endpoint must still uphold the XSD/WSDL, SOAP version, and Fault contract.
- **DOM does not replace JAXB, WS-Security, or domain authorization**. Pick the tool based on message structure, data volume, and maintenance risk.

**Self-check question:** A Spring-WS endpoint reads `GetOrderRequest` with DOM, yet the client rejects `GetOrderResponse`. The code calls `document.createElement("GetOrderResponse")` even though the XSD requires namespace `urn:example:orders:v1`. Why does the name look right while the QName is wrong? Fix it using `createElementNS`, explain how `xmlns:ord` is used, and propose three tests to prevent similar bugs.
