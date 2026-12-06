# DOMSource, StreamSource, StAXSource, and Data Access Characteristics

In **contract-first** SOAP services, not every payload needs to be converted into JAXB classes before processing. Sometimes an endpoint must read a partner-provided XML document, preserve extension elements, use XPath to locate nodes, or process a large list without building an entire DOM tree. Java and Spring Web Services (Spring-WS) provide direct XML handling through the **`javax.xml.transform.Source`** abstraction and implementations such as **`DOMSource`**, **`StreamSource`**, and **`StAXSource`**.

This lesson belongs to the **Direct XML Processing** chapter of the **SPRING_WEB_SERVICES** module. The goal is to understand **these three source representations**, pick the right access model, manage reader/parser lifecycles, and use them safely in SOAP services built from XSD/WSDL. The material connects with JAXB/Spring OXM, endpoints and SOAP clients, schema validation, SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing.

The examples use JAXP/StAX APIs included in modern Java SE alongside Jakarta-based Spring-WS. **`javax.xml.transform.*`, `javax.xml.parsers.*`, and `javax.xml.stream.*` remain Java SE XML API namespaces**, and do not change to `jakarta.xml.transform` or `jakarta.xml.stream` just because JAXB/SAAJ moved to Jakarta.

## 1. What `Source` Is and What It Is Not

`Source` is an **abstract input to an XML processor**, such as a `Transformer`, `Validator`, or XML mapper. It **does not parse XML by itself**, is not inherently a DOM tree, and does not guarantee the data can be read multiple times. The `Source` type indicates how the data is supplied or via which reading mechanism.

Key interfaces/classes:

```java
import javax.xml.transform.Source;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamSource;
import javax.xml.transform.stax.StAXSource;
```

Transformation output is represented by **`Result`**, not `Source`:

```java
import javax.xml.transform.Result;
import javax.xml.transform.dom.DOMResult;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stax.StAXResult;
```

| Type | Meaning | Used For |
| --- | --- | --- |
| `DOMSource` | References an already-built DOM node/tree | Analyzing and transforming XML when a DOM tree exists |
| `StreamSource` | References a byte stream, character stream, or system URI | Passing XML for a parser/transformer to read sequentially |
| `StAXSource` | Wraps an `XMLStreamReader` or `XMLEventReader` | Feeding a StAX event stream into an API accepting `Source` |
| `DOMResult` | Target receiving a DOM tree | Writing transformer output into DOM |
| `StreamResult` | Target receiving bytes/characters/file | Serializing XML to a stream or writer |
| `StAXResult` | Target receiving a StAX writer | Writing XML events via the StAX API |

**Sources and results are not interchangeable.** A `StreamSource` built from an `InputStream` lets a processor **read** data; a `StreamResult` built from an `OutputStream` lets a processor **write** data.

```mermaid
flowchart LR
    X["SOAP Body payload / external XML"] --> S["Source"]
    S --> D["DOMSource: node tree"]
    S --> R["StreamSource: byte/char stream"]
    S --> T["StAXSource: event cursor"]
    D --> P["Transformer / Validator / OXM"]
    R --> P
    T --> P
    P --> O["Result or Java object"]
```

The diagram simply groups ways to supply XML; it does not imply a single `Source` automatically converts into all three forms. Converting between forms requires running a processor and paying its parsing/buffering cost.

## 2. Decision Comparison Table

| Characteristic | `DOMSource` | `StreamSource` | `StAXSource` |
| --- | --- | --- | --- |
| Data held | An existing DOM `Node`/`Document` | `InputStream`, `Reader`, or `systemId` | StAX reader at its current cursor/position |
| Access model | Node tree; can navigate parent–child–sibling and search | No built-in node traversal API; consumer decides how to parse | Event stream, read strictly forward |
| Random access | Yes, on the DOM tree | Not directly | No; cannot rewind past already-read events |
| Re-reading the source | Can iterate over DOM while alive and unmodified | Usually requires a fresh stream/reader or reopening the URI | Usually requires creating a new StAX reader from the origin data |
| Representation memory | Typically proportional to document size | Lightweight wrapper itself; consumer may still buffer everything | Generally suited for sequential processing, though consumer may buffer |
| Lifecycle | Keep DOM node/tree alive long enough | Manage stream/reader and consumption timing | Manage reader state and close event/stream reader |
| Best-fit problems | XPath, tree edits, reading multiple branches | Passing source XML to transformer/validator | Element-by-element parsing, large documents, event reading |
| Key risks | RAM usage, accidental tree mutation, thread safety | Single consumption, charset/URI handling, external entities | Cursor advancing past target, premature close, non-rereadable |

**Memory behavior is a tendency, not a guarantee.** `StreamSource` only describes stream input; if the consumer materializes the whole content into DOM, total cost stays close to parsing DOM upfront. Nor does `StAXSource` guarantee end-to-end streaming if the transformer, JAXB, validation, or WS-Security materializes the document in memory.

## 3. SOAP/XSD Contract Used Throughout Examples

Suppose an order-lookup service accepts a request with an order ID and an optional line-items flag:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/orders/v1"
           xmlns:o="https://example.org/orders/v1"
           elementFormDefault="qualified">

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="includeLines" type="xs:boolean"
                            minOccurs="0"/>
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

Valid `GetOrderRequest` payload:

```xml
<o:GetOrderRequest xmlns:o="https://example.org/orders/v1">
    <o:orderId>ORD-1001</o:orderId>
    <o:includeLines>true</o:includeLines>
</o:GetOrderRequest>
```

In SOAP 1.1, this element sits **inside the SOAP Body**:

```xml
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:o="https://example.org/orders/v1">
    <s:Header/>
    <s:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
            <o:includeLines>true</o:includeLines>
        </o:GetOrderRequest>
    </s:Body>
</s:Envelope>
```

When Spring-WS invokes `WebServiceMessage#getPayloadSource()`, the returned `Source` typically represents **the payload inside the Body**, not necessarily the full `Envelope` and `Header`. Do not look for `s:Envelope` inside a payload `Source`; to read headers or security metadata, use `SoapMessage` or the appropriate interceptor.

The identifier of `GetOrderRequest` is the QName `{https://example.org/orders/v1}GetOrderRequest`. The `o` prefix is arbitrary; the namespace URI and local name are what matter to XSD and `@PayloadRoot`.

## 4. `DOMSource`: Accessing the DOM Tree

### 4.1. DOM Is a Tree of XML Nodes

**DOM (Document Object Model)** represents XML as nodes such as `Document`, `Element`, `Text`, and `Attr`. Once you have a DOM, you can traverse it repeatedly, access child nodes, look up expanded names, and mutate the tree if permitted.

```text
Document
└── Element: GetOrderRequest
    ├── Element: orderId
    │   └── Text: ORD-1001
    └── Element: includeLines
        └── Text: true
```

`DOMSource` **does not build a tree**. It merely wraps an existing DOM node, for example:

```java
Document document = /* safely parsed DOM */;
DOMSource entireDocument = new DOMSource(document);
DOMSource payloadOnly = new DOMSource(document.getDocumentElement());
```

Choosing `Document` vs. `Element` matters if the document contains processing instructions, document-level comments, or sibling nodes to preserve. For SOAP payloads, working with the business root element is usually enough; if the contract requires inspecting the entire document, define that scope explicitly.

### 4.2. Safely Parsing XML into DOM

Example helper building a DOM from an **untrusted** XML string. In production, select a parser/provider that enforces the security features below; if unsupported, **fail initialization** rather than disabling protections to proceed:

```java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;

public final class SecureDom {
    private SecureDom() { }

    public static DocumentBuilderFactory factory()
            throws ParserConfigurationException {
        DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl", true);
        f.setFeature(
                "http://xml.org/sax/features/external-general-entities",
                false);
        f.setFeature(
                "http://xml.org/sax/features/external-parameter-entities",
                false);
        f.setXIncludeAware(false);
        f.setExpandEntityReferences(false);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        return f;
    }

    public static Document parse(String xml) throws Exception {
        try (StringReader reader = new StringReader(xml)) {
            return factory().newDocumentBuilder().parse(
                    new InputSource(reader));
        }
    }
}
```

`setNamespaceAware(true)` is critical: XSD and Spring-WS route by QName, not just prefix strings. With parsers that vary in JAXP property support, `setAttribute` or `setFeature` may throw an exception; the system should treat that as a **security configuration failure** and handle it explicitly.

This illustrates baseline parser hardening; it does not replace **payload size limits, tree depth caps, parse timeouts**, or gateway security controls.

### 4.3. Reading Child Elements by Namespace URI

```java
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;

public final class DomOrderReader {
    private static final String NS = "https://example.org/orders/v1";

    public static String orderId(Document doc) {
        Element root = doc.getDocumentElement();
        if (!NS.equals(root.getNamespaceURI())
                || !"GetOrderRequest".equals(root.getLocalName())) {
            throw new IllegalArgumentException("Unexpected payload QName");
        }

        // Iterate direct children only so a deeply nested orderId is not matched accidentally.
        for (Node child = root.getFirstChild();
                child != null; child = child.getNextSibling()) {
            if (child.getNodeType() == Node.ELEMENT_NODE
                    && NS.equals(child.getNamespaceURI())
                    && "orderId".equals(child.getLocalName())) {
                return child.getTextContent();
            }
        }
        throw new IllegalArgumentException("Missing orderId");
    }
}
```

This example only extracts one field; it **does not perform XSD validation** to verify `xs:sequence`, `includeLines`, duplicate elements, or the `xs:boolean` type. If using `getElementsByTagNameNS`, keep in mind that it searches **all descendants**, which can mistakenly match a deeper element with the same name. For strict XSD data, validate before business processing.

### 4.4. When Is DOM Truly Suitable?

DOM shines when you need to:

- Read multiple branches of the same XML without re-parsing.
- Run XPath queries, compare nodes, or perform complex XML manipulations.
- Modify part of a tree and produce a `DOMSource` for a transformer or serializer.
- Integrate with a library that requires DOM input.

In exchange, DOM keeps nodes and parent/sibling links in memory, which is costly for very large XML documents. A DOM tree is **mutable**; never share it across multiple threads for concurrent reads/writes without proper synchronization or immutability guarantees. For SOAP messages with XML signatures, **never arbitrarily mutate the DOM of signed elements**.

## 5. `StreamSource`: Feeding a Byte/Character Stream into a Processor

`StreamSource` wraps an XML source in one of these common forms:

```java
import java.io.InputStream;
import java.io.Reader;
import java.io.StringReader;
import javax.xml.transform.stream.StreamSource;

StreamSource fromText = new StreamSource(
        new StringReader("<root><value>42</value></root>"));

InputStream bytes = /* stream from a resource or request */;
StreamSource fromBytes = new StreamSource(bytes);

Reader chars = /* character stream created by the application */;
StreamSource fromChars = new StreamSource(chars);

StreamSource bySystemId =
        new StreamSource("file:/opt/contracts/orders.xml");
```

**The URI example here illustrates the API only, not a recommendation to access arbitrary files/URLs**. When `systemId` is used without a stream/reader, the processor may open that resource itself. For untrusted data, restrict external resource access and guard against SSRF, XXE, or unintended file reads.

### 5.1. No Built-in Tree or Node Cursor

`StreamSource` has no `getFirstChild()` like DOM and no `next()` like StAX. It only hands the source to a **consumer** to read. Example converting a `StreamSource` to DOM via an identity transformer:

```java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMResult;
import javax.xml.transform.stream.StreamSource;
import org.w3c.dom.Document;

public final class StreamToDom {
    public static Document convert(String xml) throws Exception {
        TransformerFactory factory = TransformerFactory.newInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

        DOMResult output = new DOMResult();
        try (StringReader input = new StringReader(xml)) {
            factory.newTransformer().transform(
                    new StreamSource(input), output);
        }
        return (Document) output.getNode();
    }
}
```

Here the input is a **`StreamSource`, yet the output is a DOM**. This proves you cannot infer that "using `StreamSource` definitely saves memory": the actual processor materialized the entire DOM tree. Elsewhere, `Validator`, JAXB, XSLT, or security code may read the source with different buffering behaviors.

### 5.2. InputStream, Reader, and Encoding

| Passed to `StreamSource` | Who Resolves Encoding? | Notes |
| --- | --- | --- |
| `InputStream` (bytes) | XML parser inspects bytes and XML encoding/BOM as appropriate | Use when preserving raw XML bytes and letting the parser detect charset |
| `Reader` (characters) | Encoding was already decoded where the Reader was created | An `encoding` attribute in XML cannot fix a charset decoded wrongly upstream |
| `systemId` | Processor may open URL/resource | Protect external resources and define base URI carefully |

For instance, if the raw data is UTF-8 but Java code constructs an `InputStreamReader` with another charset, Vietnamese characters may already be corrupted **before** `StreamSource` reaches the validator. Over SOAP transport, decoding must also follow HTTP/SOAP media-type headers and the stack's parser behavior.

### 5.3. `systemId` Is Not Just a "File Download Address"

`Source#setSystemId(...)` can supply the **base URI** for resolving relative paths in certain XML/XSLT operations. For example, if an XML document or stylesheet references relative resources, the processor may resolve them relative to `systemId`. Therefore:

- For trusted sources, set `systemId` when relative URI resolution is needed.
- For external data, restrict or block external resource access on parser/transformer/schema factories.
- Never pass a client-controlled `systemId` to a processor that can access the network or filesystem.

Do not assume every `Source` has a `systemId` or that every consumer uses it identically.

### 5.4. Single Read and Stream Ownership

A `StreamSource` wrapping an `InputStream`/`Reader` is typically a **forward-only consumable source**. Once a `Transformer` reads to the end, passing the **same** `StreamSource` to a `Validator` may fail or see EOF.

```java
// Avoid reusing the same consumed reader across two passes:
StringReader reader = new StringReader(xml);
StreamSource source = new StreamSource(reader);
transformer.transform(source, output);
// validator.validate(source);  // reader may already be exhausted!
```

Instead, use a **fresh source per pass**:

```java
try (StringReader first = new StringReader(xml);
     StringReader second = new StringReader(xml)) {
    validator.validate(new StreamSource(first));
    transformer.transform(new StreamSource(second), output);
}
```

The example assumes `xml` is already in memory and `validator`, `transformer`, and `output` are properly configured. If the XML is very large, keeping the entire string in memory is not optimal; reopen a trusted repeatable resource or design a single-pass pipeline.

**Who closes the stream?** When the application opens an `InputStream`/`Reader`, the application must generally ensure it is closed after the consumer finishes, unless a specific API explicitly transfers ownership. Never close the reader before the transformer/validator consumes it, and never assume a processor will close a stream you created.

## 6. `StAXSource`: XML Pull Parser with a Stateful Cursor

**StAX (Streaming API for XML)** lets the application **actively pull events** from XML in order. Java offers two main reader styles:

- `XMLStreamReader`: **cursor** API exposing the current event and `next()` to advance.
- `XMLEventReader`: **iterator** API returning `XMLEvent` objects, supporting `peek()` without consuming.

`StAXSource` wraps **either reader** so components accepting `Source` can consume it. It cannot rewind back to the start of a file.

```java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.XMLEventReader;
import javax.xml.transform.stax.StAXSource;

XMLInputFactory factory = XMLInputFactory.newFactory();

// Two ways to build a StAXSource, illustrative; create readers from real input.
XMLStreamReader cursor = factory.createXMLStreamReader(reader1);
StAXSource fromCursor = new StAXSource(cursor);

XMLEventReader events = factory.createXMLEventReader(reader2);
StAXSource fromEvents = new StAXSource(events);
```

`reader1` and `reader2` are **two independent inputs**. In real code, close both the StAX reader and underlying stream/reader according to proper lifecycle ownership. Do not build two readers from a single consumed stream and expect both to read from the beginning.

### 6.1. Hardening `XMLInputFactory`

External XML inputs must be processed with an explicit policy for DTDs and external entities:

```java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

public final class SecureStax {
    private SecureStax() { }

    public static XMLInputFactory factory() {
        XMLInputFactory f = XMLInputFactory.newFactory();
        f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        f.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        f.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException(
                    "External XML entities are not allowed");
        });
        return f;
    }
}
```

A provider may not support certain properties or may behave differently; verify configuration via **dedicated XXE tests** and reject configurations that fail security requirements. Also enforce resource and document size limits, since disabling DTDs alone does not stop all CPU/RAM-exhausting payloads.

### 6.2. Reading Event-by-Event with `XMLStreamReader`

Example extracting `orderId` without building a DOM:

```java
import java.io.StringReader;
import javax.xml.namespace.QName;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamReader;

public final class StaxOrderReader {
    private static final String NS = "https://example.org/orders/v1";

    public static String orderId(String xml) throws Exception {
        XMLStreamReader r = SecureStax.factory()
                .createXMLStreamReader(new StringReader(xml));
        try {
            boolean inRequest = false;
            int depth = 0;

            while (r.hasNext()) {
                int event = r.next();
                if (event == XMLStreamConstants.START_ELEMENT) {
                    depth++;
                    QName name = r.getName();
                    if (depth == 1) {
                        if (!new QName(NS, "GetOrderRequest").equals(name)) {
                            throw new IllegalArgumentException(
                                    "Unexpected payload root");
                        }
                        inRequest = true;
                    } else if (inRequest && depth == 2
                            && new QName(NS, "orderId").equals(name)) {
                        // getElementText() reads up to the END_ELEMENT of orderId.
                        return r.getElementText();
                    }
                } else if (event == XMLStreamConstants.END_ELEMENT) {
                    depth--;
                }
            }
            throw new IllegalArgumentException("Missing orderId");
        } finally {
            r.close();
        }
    }
}
```

The example uses `StringReader` and closes the `XMLStreamReader` when done; with an `InputStream` or reader holding external resources, close that source according to clear ownership. This snippet **extracts one field and stops**—it does not validate the whole XSD or check whether `orderId` repeats, `includeLines` is properly ordered, or extra elements appear. For business use, apply appropriate schema/business validation.

Key specifics of `XMLStreamReader`:

- `next()` advances the cursor; events already passed **cannot be revisited** with the cursor API.
- `getElementText()` **consumes** the event sequence up through the end of the current element; do not call it and expect the cursor to remain on `START_ELEMENT`.
- `nextTag()` skips whitespace/comments/processing instructions appropriately, but throws an error on non-whitespace text; do not use it where *mixed content* is significant.
- Always check `getEventType()` and the proper event QName; never call `getLocalName()` or `getText()` in an unsupported state.

### 6.3. `StAXSource` Through an Identity Transformer

When an API only accepts `Source`, you can wrap a StAX reader:

```java
import java.io.StringReader;
import java.io.StringWriter;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLStreamReader;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stax.StAXSource;
import javax.xml.transform.stream.StreamResult;

public final class StaxSourceExample {
    public static String transform(String xml) throws Exception {
        StringWriter output = new StringWriter();
        try (StringReader input = new StringReader(xml)) {
            XMLStreamReader cursor =
                    SecureStax.factory().createXMLStreamReader(input);
            try {
                // Fresh reader is at START_DOCUMENT, a valid position
                // to construct StAXSource; START_ELEMENT is also accepted.
                StAXSource source = new StAXSource(cursor);
                TransformerFactory tf = TransformerFactory.newInstance();
                tf.setFeature(
                        XMLConstants.FEATURE_SECURE_PROCESSING, true);
                tf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
                tf.setAttribute(
                        XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

                tf.newTransformer().transform(
                        source, new StreamResult(output));
                return output.toString();
            } finally {
                cursor.close();
            }
        }
    }
}
```

`StAXSource` uses the **reader at its current position**: for `XMLStreamReader`, the constructor expects the reader to be positioned at `START_DOCUMENT` or `START_ELEMENT`. Once the reader has moved past the root into `CHARACTERS` or an unmatched `END_ELEMENT`, you cannot expect the constructor to accept it as a complete document. Verify API preconditions before handing the reader to a processor.

The transformer consumes the reader and produces new XML output; it **does not generate a SOAP Envelope** if the input is only a payload. Re-serializing XML can alter prefixes, the XML declaration, or line breaks, which matters for XML Signatures and message comparison tools.

### 6.4. Cursor vs. Event Reader Differences

| StAX API | Access Pattern | Typical Usage |
| --- | --- | --- |
| `XMLStreamReader` | Cursor at a single event; has `next`, `getName`, `getText` | Fewer event allocations, linear traversal |
| `XMLEventReader` | Iterator returning `XMLEvent` objects; `peek` inspects upcoming event | Event-type dispatch, forwarding events to consumers |
| `StAXSource` | Adapter wrapping either reader as a `Source` | Passing an event stream into JAXP/Spring OXM |

Both reader types must be closed. `StAXSource` does not copy events into memory; it references the live reader. Never share a mutable reader across multiple threads or concurrent consumers.

## 7. Data Access Capabilities: Peeking, Rewinding, and Multiple Reads

### 7.1. Three Models to Distinguish

```text
DOMSource
  root → child → sibling → parent → root → ...
  (tree exists; can traverse repeatedly)

StreamSource
  InputStream/Reader → consumer reads → EOF
  (wrapper provides no node API)

StAXSource
  START_DOCUMENT → START_ELEMENT → CHARACTERS → END_ELEMENT → ...
  (reader advances forward; cannot rewind)
```

This leads to an architectural consequence: when **the same payload must be read twice**, explicitly choose between caching a valid DOM/buffer or having a re-openable source. Do not consume the payload in a logging interceptor and expect the endpoint or JAXB unmarshalling to still find events left.

### 7.2. Re-reading `Source` After Validation

Suppose a service wants to:

1. Validate against XSD.
2. Extract `orderId`.
3. Log a normalized payload for debugging.

With DOM, you can parse/validate once, hold the DOM within request scope, and inspect it multiple times. With `StreamSource`/`StAXSource`, consuming in one pass usually leaves no data for the next pass. Options include:

- **Controlled DOM parsing** if documents are small/medium and multi-pass access is intentional.
- **Reopening the source** if the XML comes from a re-readable, integrity-verified resource—though re-reading a network resource risks data changing between reads.
- **Single-pass pipeline**: validate and extract while the stream advances, if libraries and design allow.
- **Bounded buffering** in memory or secure temporary storage when business requirements genuinely demand multiple passes. For signed SOAP messages, preserve signed content per policy.

Never assume a `StreamSource` with a `systemId` can always be reopened with identical content: the URI target may change or become unavailable.

### 7.3. DOM Mutability and Impact on XML Signatures

DOM is convenient to edit, yet adding, removing, or reordering nodes **changes the document**. If an XML Signature was verified over a specific region, mutating the DOM afterward can mean the processed data no longer matches the signed data. In WS-Security systems, rely on the verification result and signed-parts policy of your security library; never re-parse and pick another node with the same name outside the verified region.

## 8. Integrating with Spring-WS: `@RequestPayload Source`

Spring-WS can pass the XML payload to an endpoint method via `@RequestPayload` as a `Source`, instead of a JAXB object:

```java
import javax.xml.transform.Source;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class XmlOrdersEndpoint {
    private static final String NS = "https://example.org/orders/v1";
    private final OrderXmlProcessor processor;

    public XmlOrdersEndpoint(OrderXmlProcessor processor) {
        this.processor = processor;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public Source getOrder(@RequestPayload Source payload) {
        return processor.handle(payload);
    }
}
```

Here `OrderXmlProcessor` is an XML processing service that must be implemented separately. Spring-WS configuration requires an adapter/resolver supporting `Source` for request/response. When an endpoint receives `Source`, **do not assume the runtime class is definitely `DOMSource`, `StreamSource`, or `StAXSource`**; the message factory and Spring-WS adapter determine which representation is supplied.

Important points:

- `@PayloadRoot` still routes by the **payload root QName**, not by Java class name.
- `Source` typically represents the **SOAP Body payload**, and does not automatically include SOAP Headers.
- `@ResponsePayload` writes the returned XML `Source` as the payload when a matching adapter is configured.
- An upstream callback or interceptor reading the same payload may affect subsequent consumption depending on the implementation. Test with your actual message factory.

### 8.1. Building Response XML Without Concatenating Untrusted Strings

If you receive `orderId` and want to return a response:

```xml
<o:GetOrderResponse xmlns:o="https://example.org/orders/v1">
    <o:orderId>ORD-1001</o:orderId>
    <o:status>CONFIRMED</o:status>
</o:GetOrderResponse>
```

Avoid building XML like this:

```java
// DO NOT DO THIS: orderId could contain special XML characters.
String xml = "<o:orderId>" + orderId + "</o:orderId>";
```

Instead, build DOM safely and let the serializer handle escaping:

```java
import javax.xml.transform.Source;
import javax.xml.transform.dom.DOMSource;
import org.w3c.dom.Document;
import org.w3c.dom.Element;

public final class OrderResponseXml {
    private static final String NS = "https://example.org/orders/v1";

    public static Source confirmed(String orderId) throws Exception {
        Document doc =
                SecureDom.factory().newDocumentBuilder().newDocument();

        Element root = doc.createElementNS(NS, "o:GetOrderResponse");
        doc.appendChild(root);

        Element id = doc.createElementNS(NS, "o:orderId");
        id.setTextContent(orderId);
        root.appendChild(id);

        Element status = doc.createElementNS(NS, "o:status");
        status.setTextContent("CONFIRMED");
        root.appendChild(status);

        return new DOMSource(doc);
    }
}
```

This is a response XML helper; it does not yet perform business lookups, authorization, or SOAP Fault handling. With response XML in a DOM, Spring-WS uses the appropriate adapter/serializer to write it into the SOAP Body. A JAXB-based application can certainly return a JAXB object instead of `DOMSource`; choose direct XML when there is a clear technical reason.

### 8.2. Obtaining `Source` via `MessageContext`

An endpoint or interceptor can access:

```java
import javax.xml.transform.Source;
import org.springframework.ws.context.MessageContext;

public Source currentPayload(MessageContext context) {
    return context.getRequest().getPayloadSource();
}
```

This helper returns a `Source` bound to the active request. **Never retain the `Source`/`Reader` for another thread or background job after the message lifecycle ends**, because the message, stream, or cursor may already be closed or consumed. If asynchronous processing is needed, copy the data into an application-owned format/storage with proper resource limits and security controls.

## 9. How `Source`, JAXB, and Spring OXM Work Together

**JAXB/`Jaxb2Marshaller`** handles Java object ↔ XML conversion. **`Source`** supplies the XML representation for unmarshalling/transformation:

```java
import javax.xml.transform.Source;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

public GetOrderRequest unmarshal(
        Source payload,
        Jaxb2Marshaller marshaller) {
    Object value = marshaller.unmarshal(payload);
    if (value instanceof GetOrderRequest request) {
        return request;
    }
    throw new IllegalArgumentException("Unexpected JAXB root");
}
```

`GetOrderRequest` is an illustrative JAXB class that must be generated/mapped from XSD. For schemas where JAXB generates roots via `ObjectFactory`, `unmarshal` may return `JAXBElement<GetOrderRequest>` instead of the object directly; handle according to the actual binding.

A `Source` passed to JAXB may be consumed. Do not call `marshaller.unmarshal(payload)` and then reuse the **same source** a second time for a schema validator or transformer without knowing whether it supports re-reading.

### 9.1. When to Skip JAXB?

Direct XML processing can make sense when:

- Payloads contain many extension elements or schemas vary per partner.
- XPath, XML signatures, or structural-level manipulation is required.
- Large documents need sequential StAX reading without building a full object graph.
- The application acts as a transformer or router between XML contracts.

Conversely, JAXB cuts down manual parsing code for stable business contracts, brings type safety, and aligns closely with XSD. Both approaches still require **proper SOAP routing, validation, security, and contract tests**.

## 10. XSD Validation: `Source` Does Not Guarantee Contract Compliance

The XSD in Section 3 specifies `orderId` before `includeLines`. Well-formed XML with the reversed order can still parse into DOM or emit normal StAX events, yet it is **invalid per the XSD**:

```xml
<o:GetOrderRequest xmlns:o="https://example.org/orders/v1">
    <o:includeLines>true</o:includeLines>
    <o:orderId>ORD-1001</o:orderId>
</o:GetOrderRequest>
```

With Java XML Validation:

```java
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.transform.dom.DOMSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.w3c.dom.Document;

public final class OrderSchemaValidator {
    public static void validateDom(
            Document document, File trustedXsd) throws Exception {
        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);
        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        Schema schema = factory.newSchema(trustedXsd);
        Validator validator = schema.newValidator();
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        validator.validate(new DOMSource(document));
    }
}
```

`trustedXsd` must come from a controlled source. The example disables all external schema imports; if a real contract uses valid imports/includes, design an **offline resolver/allowlist** instead of opening general network access just to load schemas. Some parsers/providers differ in feature/property support; fail closed if security policies cannot be enforced.

`Schema` can be managed/reused appropriately; `Validator` is normally used **per validation** if it holds processing state. With `StreamSource` or `StAXSource`, the validator consumes the source according to the provider's implementation; if further reading is needed, supply a separate source or design the pipeline accordingly.

In Spring-WS, `PayloadValidatingInterceptor` can validate payloads against an XSD when configured and registered. **XSD validation does not verify WS-Security signatures or business authorization.** Furthermore, schema-valid XML can still reference a non-existent `orderId`.

## 11. XML Source Errors, SOAP Faults, and Security

### 11.1. Different Error Layers

| Situation | Typical Detection Layer | Classification |
| --- | --- | --- |
| Malformed XML | Parser, SOAP message factory, or transformer | Syntax/message error |
| SOAP 1.2 sent to SOAP 1.1-only endpoint | SOAP parser/message factory/transport | Protocol version error |
| `Source`/reader already consumed | Transformer, JAXB, validator, or XML processing code | Lifecycle/pipeline design error |
| `StAXSource` created at invalid cursor position | `StAXSource` API / reader | Cursor state error |
| Wrong payload namespace | Endpoint mapping or XSD validation | QName/contract error |
| Element order violates XSD | Schema validator | Data contract error |
| Order not found | Business service | Business error |
| Invalid WS-Security signature | Security interceptor | Message security error |
| Untrusted TLS certificate | Transport/TLS | Connection security error |

The message factory may reject the SOAP Envelope before the `@Endpoint` method runs. If the XML payload violates the schema, an interceptor can generate a configured SOAP Fault; if business code throws an exception, an exception resolver can map it to a business Fault.

**Do not turn every exception into the exact same SOAP Fault.** SOAP 1.1 normally distinguishes `Client`/`Server`; SOAP 1.2 uses `Sender`/`Receiver`. Exact Fault codes and HTTP statuses also depend on the stack, version, and error configuration. Never include raw XML with sensitive data or internal stack traces in Fault responses.

### 11.2. XML Security in Direct Processing

Using XML as a `Source` does not automatically make data safe. Risks to control:

- **XXE/SSRF and file reads:** parsers, transformers, schema factories, or stylesheets can access external resources unless restricted.
- **DTD/entity expansion:** content can trigger excessive resource consumption if permitted by the parser.
- **Memory:** DOM for large messages, or buffering inside transformers/WS-Security, can create RAM pressure.
- **XML Signature wrapping:** never select a node solely by matching QName if that element is not the verified signed content.
- **Logging:** never dump full SOAP Body/Headers containing personal data, tokens, or signatures.
- **Certificates:** TLS trust/hostname verification and WS-Security trust policies are distinct checks.

The `SecureDom`, `SecureStax`, and `TransformerFactory` setups in this lesson **are only starting baselines**. Run malicious-XML and resource-limit tests against your actual parser provider, JVM runtime, and policy; never treat a single flag as a complete defense.

### 11.3. WS-Security and XML Transformations

WS-Security may sign part of the SOAP Header, SOAP Body, or attachments. If after verifying a signature the application marshals/transforms the XML into new content and makes sensitive decisions from that copy, you must prove the processed region corresponds to **the exact signed/verified region**. Do not assume semantic XML equivalence across parse/re-serialization satisfies every XML Signature check.

A `DOMSource` serves DOM-based signature libraries, whereas `StAXSource` fits certain streaming flows. Ultimately, security depends on the **WS-Security library, signed-part policy, and representations supported by that library**, not just the `Source` type.

## 12. Performance: Distinguishing "Streaming Input" from "Full-Pipeline Streaming"

Qualitative comparison:

| Aspect | DOM | StreamSource + consumer | StAX cursor |
| --- | --- | --- | --- |
| Builds full node tree | Yes | Depends on consumer | Not required at parse step |
| Repeated random element access | Easy | Requires re-parsing/buffering | Rewinding not supported |
| Initialization cost | Full document parse | Lightweight wrapper | Create parser and read sequentially |
| Cost on large XML | Can grow significantly with node count | Depends on transformer/JAXB/validator | Advantageous for single-pass logic |
| Full XPath integration | Natural with DOM | Usually needs an appropriate representation | Requires custom logic or switching models |
| WS-Security impact | May require DOM/canonicalization | May buffer | May buffer or use a streaming-capable security stack |

Do not cite fixed speedups like "StAX is N times faster than DOM" without measuring on your real workload. Assess payload size, nesting depth, number of fields accessed, validation, signing/verification, and transport/message factory behavior before choosing.

A sound strategy:

1. Small/medium payloads, repeated access, complex XPath → consider DOM with size limits.
2. Simply forwarding/passing XML to another JAXP processor → `StreamSource` is a simple adapter when ownership and security are controlled.
3. Large documents, reading fields in sequence, minimal backtracking → consider `XMLStreamReader` and `StAXSource`.
4. Stable data contracts, Java-centric business logic → consider JAXB/Spring OXM rather than forcing manual XML processing.

## 13. Testing `Source` Choices in Spring-WS

### 13.1. Essential Test Matrix

| Test Case | Goal |
| --- | --- |
| `DOMSource` from namespaced `Document` | Read QName and child elements accurately |
| `DOMSource` from `Element` | Handle root element scope properly without relying on XML declaration |
| `StreamSource` from UTF-8 `InputStream` | Preserve Vietnamese characters and namespaces |
| `StreamSource` from `Reader` | Verify charset was decoded accurately before parsing |
| Empty `StreamSource` | Detect EOF / missing data cleanly |
| Reusing an exhausted `StreamSource` | Avoid silently relying on a re-readable source |
| `StAXSource` at `START_DOCUMENT` | Processor accepts and consumes reader cleanly |
| `StAXSource` at `START_ELEMENT` | Clarify subtree-only handling if supported by API/provider |
| `StAXSource` at invalid position | Catch cursor state errors |
| Reader closed before consumption | Test clearly exposes ownership and lifecycle bugs |
| Wrong payload namespace | Endpoint mapping/schema rejects properly |
| Element order violates `xs:sequence` | XSD validation catches it |
| XML with DTD/external entity | Parser rejects per policy |
| Extremely large or deeply nested payload | Resource limits prevent uncontrolled memory exhaustion |
| SOAP Header containing WS-Security | Handled by security interceptor, not treated as ordinary payload |
| SOAP Fault from invalid XML | Client receives error matching SOAP version and configuration |
| Concurrent requests | Mutable DOM or StAX readers are never shared across requests |
| Interceptor reads payload before endpoint | Endpoint does not receive an already-consumed payload |

### 13.2. Comparing Three Sources via the Same Transformation

A simple verification builds **three independent fresh sources**, passes each through an identity transformer, and checks **structural XML equivalence** (without byte-for-byte prefix/string comparison):

```java
// Assumes document, xml, and secure StAX factory are already prepared.
Source dom = new DOMSource(document);
Source stream = new StreamSource(new StringReader(xml));
XMLStreamReader cursor = SecureStax.factory()
        .createXMLStreamReader(new StringReader(xml));
Source stax = new StAXSource(cursor);

// Use a fresh Transformer or lifecycle-managed mechanism
// for each transformation pass.
// Close cursor and Readers after all processing finishes.
```

Do not treat this snippet as a standalone program: it outlines **how to prepare the three `Source` types**. For an exact comparison, tests need proper imports, variables, transformers, outputs, parser security, and cleanup; when comparing SOAP payload XML, compare by QName/structure rather than assuming prefixes remain unchanged.

### 13.3. Testing Spring-WS End-to-End

With Spring-WS, `MockWebServiceClient` tests how endpoints handle incoming XML payloads, while `MockWebServiceServer` tests how a `WebServiceTemplate` client creates/sends messages. However, mock tests do not replace end-to-end tests covering HTTP, SOAP version, message factory, TLS, proxies, and WS-Security.

Specifically test:

- Which runtime representation `@RequestPayload Source` receives under your active message factory configuration.
- Whether the endpoint can still read the payload after `EndpointInterceptor` or validators run.
- Whether the returned `@ResponsePayload Source` serializes into a schema-valid SOAP Body.
- Whether SOAP Faults generated when a reader/transformer fails match your exception resolver policy.

## 14. Common Errors and Diagnostics

| Symptom | Common Cause | First Check |
| --- | --- | --- |
| `ClassCastException: StreamSource cannot be cast to DOMSource` | Assuming runtime `Source` is always DOM | Use the general `Source` API or convert explicitly |
| Second XML read comes back empty | Reader/stream already reached EOF | Create a fresh source, or intentionally use DOM/buffering |
| `StAXSource` construction fails | Reader is at an unsupported event | Verify cursor is at `START_DOCUMENT`/`START_ELEMENT` |
| `getElementText()` makes parser skip next element | API already consumed through `END_ELEMENT` | Redesign loop around the updated reader state |
| Parser finds root but namespace is null | Forgot namespace-aware on DOM parser | Enable `setNamespaceAware(true)` |
| Matching field name but wrong namespace | Comparing only local name/prefix | Match full QName (URI + local name) |
| SAX/DOM errors on external entities | Properly hardened parser rejecting DTD | Check if contract needs DTD; never relax protections casually |
| `TransformerException` converting XML | Source exhausted, malformed XML, or unsupported provider feature | Check root cause and lifecycle |
| JAXB unmarshal fails with `StAXSource` | Root mismatches schema, wrong reader position, or provider quirk | Inspect QName, JAXB classes, and cursor state |
| SOAP Fault before endpoint runs | Wrong SOAP Envelope/version or transport/parser error | Inspect wire format and message factory |
| Validation fails even though direct XML parses | Payload violates XSD or wrong schema version | Check actual schema and namespace |
| Memory spikes with `StreamSource` | Consumer materializes DOM/object graph | Profile the whole pipeline, not just the wrapper |
| WS-Security signature fails after transform | Signed content/region altered | Check signed parts and verify order of steps |

**Isolation workflow:** first determine whether the failure occurs while reading the SOAP Envelope, parsing XML, converting `Source`, running XSD validation, or executing business logic. Do not edit an XSD just because `StAXSource` was read past its position, and do not blame the message factory when a transformer was configured to allow external entities.

## 15. Self-Check Exercises

**Q1.** A method receives a `StreamSource` from Spring-WS, calls `validator.validate(source)`, and then `jaxb.unmarshal(source)`. Why can this fail?

**Answer:** `StreamSource` may wrap a stream/reader already consumed by the validator, leaving no data for unmarshalling. Supply a fresh source or intentionally design a pipeline/DOM strategy.

**Q2.** Can `DOMSource` be used to navigate backward from a child node to its parent?

**Answer:** `DOMSource` wraps a DOM node; DOM APIs like `Node#getParentNode()` allow upward traversal when the node has a parent. `DOMSource` itself adds no navigation methods, but provides a random-access representation.

**Q3.** Why isn't `StreamSource` guaranteed to save RAM?

**Answer:** Because the consuming transformer, JAXB unmarshaller, XSD validator, or security stack may build a DOM, buffer, or large object graph. `StreamSource` only represents the input source.

**Q4.** Why is `StAXSource` unsuitable when multiple components must traverse arbitrary positions of the same document?

**Answer:** A StAX reader is a forward-only cursor/iterator; consumed events cannot be re-read directly. You would need to reopen the reader or choose another representation.

**Q5.** Does `XMLStreamReader#getElementText()` keep the cursor at the start of the element?

**Answer:** No. It consumes the element's content up to its matching end event; subsequent traversal logic must account for the new cursor position.

**Q6.** XML contains `<a:orderId>` and `<b:orderId>` with the same namespace URI but different prefixes. Do they have the same QName?

**Answer:** Yes, if the local name and namespace URI match. Prefixes do not define the expanded name.

**Q7.** Does an endpoint with `@RequestPayload Source` automatically receive the WS-Security SOAP Header inside that same `Source`?

**Answer:** Not by default. The payload `Source` represents Body data, whereas SOAP Headers must be accessed via `SoapMessage` or security interceptors at the appropriate layer.

**Q8.** Why shouldn't you build XML by concatenating `"<orderId>" + userInput + "</orderId>"`?

**Answer:** Input containing `&` or `<` can break XML well-formedness or alter structure unexpectedly. Use DOM `setTextContent`, JAXB, or an XML serializer for proper escaping.

**Q9.** Does `DOMSource` guarantee that a document is safe from XXE?

**Answer:** No. XXE occurs when the DOM is parsed or when another component resolves external resources. Harden the parser and restrict external resources before creating the DOM.

**Q10.** Should you modify a DOM whose WS-Security signature has been verified and treat the modified data as still signed?

**Answer:** No. Ensure the content actually used for business decisions matches what was verified under the signed-part policy. Any transformation must undergo explicit security design and review.

## Key Takeaways

- **`DOMSource`** wraps an existing DOM tree: convenient for repeated access, XPath, and node edits, at the cost of RAM, mutability, and risks with signed XML.
- **`StreamSource`** passes a byte/character stream or `systemId` to a processor: a simple wrapper, yet typically single-use and **not a guarantee of end-to-end streaming**.
- **`StAXSource`** wraps an `XMLStreamReader`/`XMLEventReader`: suited for forward event-by-event processing, does not support rewinding, and depends on reader position/lifecycle.
- **`Source` is neither `Result` nor a SOAP Envelope**. In Spring-WS, payload `Source` usually represents Body content only; message factories and transport handle SOAP messages.
- **Parseable XML is not automatically XSD-valid or secure**: verify QNames, schemas, XXE/resource limits, SOAP Faults, WS-Security, and certificate trust at their proper layers.
- **Pick the access model based on real needs and test the entire pipeline**: DOM for multi-pass access, stream for processor handoff, StAX for forward processing—never choose based on class name alone.
