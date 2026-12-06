# DOM, SAX, StAX, and Choosing How to Process XML

## 1. The Problem: One XML Document, Multiple Ways to Read It

A sales system needs to exchange orders with an ERP via SOAP. The `Body` of a SOAP message is XML; some requests have only a few fields, whereas some responses contain tens of thousands of transaction lines. The team must read the data, validate it, convert it into Java objects, and return a SOAP Fault when the payload is invalid. Always loading the entire XML into RAM means a large response can increase latency, create memory pressure, and affect the whole service. Conversely, reading strictly sequentially makes arbitrary node modification or complex relationship lookups harder.

Java provides three common XML processing models:

- **DOM (Document Object Model):** parses XML into an object tree for traversal and modification.
- **SAX (Simple API for XML):** the parser pushes events sequentially as it reads XML.
- **StAX (Streaming API for XML):** the application actively pulls XML events sequentially.

These are three choices of **XML parsing approach**, not three XML versions or three SOAP standards. Within the **SPRING_WEB_SERVICES** module, choosing DOM, SAX, or StAX directly impacts how payloads are handled under XSD/WSDL contracts, JAXB mapping, SOAP endpoint/client scalability, XML testing, and security risk mitigation.

**Learning objectives:** understand the memory model and processing flow of each API; write basic Java examples for DOM, SAX, and StAX; choose the right tool for your data-access pattern; harden parsers against untrusted XML; and know when to let Spring-WS/JAXB handle XML instead of writing a custom parser.

## 2. XML Concepts to Understand Before Choosing a Parser

Consider the document `orders.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<o:orders xmlns:o="urn:example:orders:v1">
  <o:order id="A-1001">
    <o:status>PAID</o:status>
    <o:total>149.50</o:total>
  </o:order>
  <o:order id="A-1002">
    <o:status>PENDING</o:status>
    <o:total>75.00</o:total>
  </o:order>
</o:orders>
```

Each `order` has an `id` attribute and child elements `status` and `total`. Suppose the task is to print the ID and status of each order, and later extend it to validate XSD, filter records, or handle a very large XML file.

### 2.1. Well-Formedness, Namespaces, and Schema

- **Well-formed XML** has valid syntax: a single root element, properly nested closing tags, valid attribute values, and properly escaped special characters.
- **Namespaces** distinguish elements with the same local name belonging to different contracts. In the example, the QName of the order element is `{urn:example:orders:v1}order`. The prefix `o` is only an alias; changing it to `x` while keeping the namespace URI leaves the QName unchanged.
- **XSD validation** checks whether data conforms to the schema—element order, `xs:decimal` type, required fields, and namespaces. *Well-formed XML is not necessarily XSD-valid*.
- **JAXB** provides XML ↔ Java mapping according to the schema structure. JAXB can rely on underlying XML mechanisms; in typical JAXB usage, the application does not manually choose a parser per element.

Choosing an XML parsing API does not automatically provide schema validation, security, retries, or business rules. Those responsibilities must be designed separately.

### 2.2. Three Data Access Patterns

```mermaid
flowchart TD
    X["XML InputStream / Reader"] --> D["DOM parser"]
    X --> S["SAX parser"]
    X --> T["StAX parser"]
    D --> DT["Document: in-memory Node tree"]
    S --> SE["Callbacks: startElement / characters / endElement"]
    T --> TE["Application calls next(): reads next event"]
    DT --> DR["Traverse, search, modify nodes"]
    SE --> SR["Process as parser pushes events"]
    TE --> TR["Control read loop, skip, or stop early"]
```

Think of them as follows:

- **DOM** is like receiving an entire tree diagram and picking any node to inspect or edit.
- **SAX** is like someone reading the document aloud—"opening tag, text, closing tag"—and your application reacts immediately on each callback.
- **StAX** is like a reader whom the application asks "give me the next event"; the application decides when to continue and when to stop.

Because SAX and StAX typically do not retain the full tree, their memory footprint usually depends on nesting depth, buffers, and accumulated state; a handler that stores every record in a list can still consume as much RAM as DOM.

## 3. DOM: When You Need the Entire Document Tree

DOM represents XML using `Document`, `Element`, `Attr`, `Text`, and other `Node` types. Once parsed, the program can navigate to any element, inspect siblings/parents/children, update nodes, or construct new XML.

### 3.1. In-Memory Model

```text
Document
└── Element: {urn:example:orders:v1}orders
    ├── Element: order [id="A-1001"]
    │   ├── Element: status
    │   │   └── Text: PAID
    │   └── Element: total
    │       └── Text: 149.50
    └── Element: order [id="A-1002"]
        ├── Element: status
        │   └── Text: PENDING
        └── Element: total
            └── Text: 75.00
```

A DOM tree stores not only the raw characters, but also objects for many nodes and their relationships. For large documents, memory overhead can be substantially higher than the XML file size. In return, random access and multi-location transformations become straightforward.

### 3.2. DOM Example with JAXP

The following example reads each `order` and prints its `id` and `status`. The parser is configured to disallow DTDs and external entity access so it is safe for untrusted XML data:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

public class DomOrdersExample {
    private static final String NS = "urn:example:orders:v1";

    public static void main(String[] args) throws Exception {
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setFeature(
                "http://xml.org/sax/features/external-general-entities", false);
        factory.setFeature(
                "http://xml.org/sax/features/external-parameter-entities", false);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        Document document;
        try (InputStream input = Files.newInputStream(Path.of("orders.xml"))) {
            document = builder.parse(input);
        }

        NodeList orders = document.getElementsByTagNameNS(NS, "order");
        for (int i = 0; i < orders.getLength(); i++) {
            Element order = (Element) orders.item(i);
            String id = order.getAttribute("id");
            Element statusElement = (Element)
                    order.getElementsByTagNameNS(NS, "status").item(0);
            String status = statusElement.getTextContent().trim();
            System.out.println(id + " -> " + status);
        }
    }
}
```

Output:

```text
A-1001 -> PAID
A-1002 -> PENDING
```

**Why use `getElementsByTagNameNS`?** This method matches on namespace URI and local name, avoiding reliance on the `o` prefix. `getElementsByTagName("o:order")` breaks easily if a partner changes the prefix to `p` or uses a default namespace.

The example assumes the schema guarantees every `order` has exactly one `status`. If the input XML has not been validated, `item(0)` could return `null`; production code must check presence, cardinality, and data types, or validate against an XSD before accessing elements.

### 3.3. When DOM Is a Reasonable Choice

DOM fits well when you need to:

1. Edit several nodes across multiple locations and serialize back to XML.
2. Run complex XPath queries or compare parent/child relationships between elements.
3. Read a small/medium document repeatedly within the same business operation.
4. Build tools that manage or transform XML contracts with complex structures.

DOM is poorly suited for extracting a few fields from a multi-hundred-MB document, or when a system must handle many large payloads concurrently. Building the DOM tree also generally has to finish before the application accesses the full structure.

### 3.4. DOM Caveats

- `NodeList` objects returned by DOM methods can be *live*; modifying the tree while iterating can change indices and order.
- `getTextContent()` returns the concatenated text content of the element and its descendants. With nested structures, be careful to target the exact node you want to read.
- DOM retains text nodes representing whitespace between tags. When iterating `getChildNodes()`, never assume every node is an `Element`.
- If you need to serialize XML, use a securely configured transformer/serializer API, and keep in mind that line breaks, attribute ordering, or namespace prefixes may change while preserving XML semantics.

## 4. SAX: Parser Pushes Events

SAX reads XML from start to finish, firing events via callbacks such as `startDocument`, `startElement`, `characters`, `endElement`, and `endDocument`. Applications typically extend `DefaultHandler` to handle events while keeping **minimal state**.

### 4.1. SAX Event Stream

For the first record:

```text
startElement(orders)
  startElement(order, id="A-1001")
    startElement(status)
      characters("PAID")
    endElement(status)
    startElement(total)
      characters("149.50")
    endElement(total)
  endElement(order)
...
endElement(orders)
```

This is a **push** model: the parser invokes the handler as it reads, without waiting for the application to call `next()`. To process a record, the handler must track which element it is currently inside and the data accumulated so far.

### 4.2. SAX Example

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParser;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.Attributes;
import org.xml.sax.helpers.DefaultHandler;

public class SaxOrdersExample {
    private static final String NS = "urn:example:orders:v1";

    static class OrdersHandler extends DefaultHandler {
        private String currentId;
        private String currentStatus;
        private boolean insideStatus;
        private final StringBuilder text = new StringBuilder();

        @Override
        public void startElement(String uri, String localName,
                                 String qName, Attributes attrs) {
            if (NS.equals(uri) && "order".equals(localName)) {
                currentId = attrs.getValue("id");
                currentStatus = null;
            } else if (currentId != null && NS.equals(uri)
                    && "status".equals(localName)) {
                insideStatus = true;
                text.setLength(0);
            }
        }

        @Override
        public void characters(char[] chars, int start, int length) {
            if (insideStatus) {
                text.append(chars, start, length);
            }
        }

        @Override
        public void endElement(String uri, String localName, String qName) {
            if (NS.equals(uri) && "status".equals(localName)
                    && insideStatus) {
                currentStatus = text.toString().trim();
                insideStatus = false;
            } else if (NS.equals(uri) && "order".equals(localName)) {
                System.out.println(currentId + " -> " + currentStatus);
                currentId = null;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        SAXParserFactory factory = SAXParserFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setFeature(
                "http://xml.org/sax/features/external-general-entities", false);
        factory.setFeature(
                "http://xml.org/sax/features/external-parameter-entities", false);

        SAXParser parser = factory.newSAXParser();
        parser.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        parser.getXMLReader().setEntityResolver(
                (publicId, systemId) -> {
                    throw new org.xml.sax.SAXException(
                            "External entity resolution is forbidden");
                });

        try (InputStream input = Files.newInputStream(Path.of("orders.xml"))) {
            parser.parse(input, new OrdersHandler());
        }
    }
}
```

The code above prints the same output as DOM without constructing a `Document` tree. It assumes the XML structure matches the XSD: `order` elements do not nest, `status` belongs to the current `order`, and required fields are present. In production, you can emit a DTO/record to a downstream consumer instead of `System.out.println`; avoid accumulating every DTO into a `List` if your goal is streaming.

**Important pitfall:** the `characters()` callback is not guaranteed to be invoked only once for an element's entire text content. It can be called multiple times due to parser buffer splits, entities, or CDATA sections. Always `append` into a `StringBuilder` while reading and finalize the value only in `endElement()`. Assigning `status = new String(chars, start, length)` on each call can silently drop data.

### 4.3. SAX Strengths and Limitations

**Strengths:** sequential reading with generally low memory overhead; well suited for large XML ETL/imports, record counting, extracting a small subset of fields, inspecting metadata, or streaming records to a downstream system.

**Limitations:** callback state becomes complex with deeply nested XML; stopping cleanly, "peeking ahead", or backtracking to a previous element is awkward; multi-branch transformations are hard to maintain. SAX is a read-only parser; producing output XML requires another API.

## 5. StAX: Application Actively Pulls Events

StAX is also a streaming API, but follows a **pull** model: the program calls `next()` whenever it wants the next event. There are two variants:

- **Cursor API:** `XMLStreamReader`, reading events via a cursor; typically fewer intermediate objects and more direct control.
- **Event API:** `XMLEventReader`, creating `XMLEvent` objects; convenient for certain event transformations/reordering and supports lookahead via `peek()`.

The difference from SAX lies in who controls the loop: SAX invokes a handler, whereas StAX lets application code drive reading directly. Both primarily move forward in one pass and do not provide DOM-style random access.

### 5.1. StAX Example with `XMLStreamReader`

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public class StaxOrdersExample {
    private static final String NS = "urn:example:orders:v1";

    public static void main(String[] args) throws Exception {
        XMLInputFactory factory = XMLInputFactory.newFactory();
        factory.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("External entities are forbidden");
        });

        try (InputStream input = Files.newInputStream(Path.of("orders.xml"))) {
            XMLStreamReader reader = factory.createXMLStreamReader(input);
            try {
                String currentId = null;
                String currentStatus = null;

                while (reader.hasNext()) {
                    int event = reader.next();

                    if (event == XMLStreamConstants.DTD) {
                        throw new XMLStreamException("DOCTYPE is not allowed");
                    }

                    if (event == XMLStreamConstants.START_ELEMENT) {
                        if (NS.equals(reader.getNamespaceURI())
                                && "order".equals(reader.getLocalName())) {
                            currentId = reader.getAttributeValue(null, "id");
                            currentStatus = null;
                        } else if (currentId != null
                                && NS.equals(reader.getNamespaceURI())
                                && "status".equals(reader.getLocalName())) {
                            currentStatus = reader.getElementText().trim();
                        }
                    } else if (event == XMLStreamConstants.END_ELEMENT
                            && NS.equals(reader.getNamespaceURI())
                            && "order".equals(reader.getLocalName())) {
                        System.out.println(currentId + " -> " + currentStatus);
                        currentId = null;
                    }
                }
            } finally {
                reader.close();
            }
        }
    }
}
```

Here `getElementText()` is valid only when the cursor is positioned at `START_ELEMENT`, and reads subsequent events until the matching closing tag. If the element unexpectedly contains nested elements, it throws `XMLStreamException`. This makes the API convenient for text-only `status`, but unsuitable for arbitrary complex elements.

The code uses `getNamespaceURI()` and `getLocalName()` to avoid depending on namespace prefixes. Calling `reader.close()` closes the StAX reader, while `try-with-resources` closes the underlying `InputStream`; never assume every StAX implementation closes the underlying stream for you.

As with the SAX example, this StAX snippet illustrates the model; verifying that each `order` has all required fields, no unexpected nesting, and valid data types should be handled via XSD validation or dedicated checks.

### 5.2. Why StAX Is Easier to Control in Many Scenarios

Suppose a SOAP response contains 100,000 orders, yet the application only needs the first 20 matching a condition.

With **StAX**, the application loop can count and `break` once 20 orders are collected (then close the reader). With **SAX**, the parser normally keeps firing callbacks until EOF; stopping early requires a special mechanism or convention, such as a sentinel exception distinguished from parse errors. With **DOM**, the parser first builds the entire document tree before any query runs.

StAX is therefore well suited for line filtering, conditional extraction, reading a header to decide whether to read the rest, or managing sequential reading states within a single method.

**Note:** StAX does not guarantee "zero RAM usage". Calling `getElementText()` on a huge text element, collecting all records into a list, or reading a SOAP message already buffered by a framework can still consume large amounts of memory.

## 6. Comparing DOM, SAX, and StAX by Technical Criteria

| Criterion | DOM | SAX | StAX |
|---|---|---|---|
| Model | Object tree | Push events via callbacks | Pull events via cursor/iterator |
| Sequential reading | Yes, but must parse into a tree | Natural | Natural |
| Random access / re-traversal | Good while the tree stays in memory | Not built in | Not built in |
| Memory when extracting a few fields | Typically grows with document size and node count | Typically small, depending on retained state/data | Typically small, depending on retained state/data |
| Early termination control | Only after parsing the tree | Harder because parser pushes callbacks | Easy via `break` and closing the reader |
| Reading/writing XML | DOM supports tree edits; needs serializer to write | Primarily reading | Has `XMLStreamWriter`/`XMLEventWriter` for sequential writing |
| XPath / tree queries | Convenient | Must build custom state | Must build custom state |
| Code for deeply nested XML | Easy to read once tree exists, at memory cost | Callback/state logic can get complex | Loop-based state logic, often clearer |
| Typical use cases | Small config/contract XML, document editing | Large XML imports, event parsing, streaming rule checks | Filtering/early exit, sequential transforms, large payloads |

In terms of complexity, all three approaches read the entire input proportional to document size when parsing completely. DOM typically uses **O(N)** memory proportional to node count/document size, with object-allocation overhead; SAX/StAX can approach **O(depth + retained data + buffer)** if code genuinely processes and releases records incrementally. This is an architectural rule of thumb, not a guaranteed measurement across every parser/provider.

Actual runtime speed also depends on XML size, namespace count, validation, Java object creation, logging, I/O speed, GC, and the specific parser library. Never conclude StAX is always faster than SAX or vice versa without benchmarking on your system's workload.

## 7. How to Choose in a Spring Web Services Application

Spring-WS builds SOAP endpoints and SOAP clients following a **contract-first** approach: align XSD/WSDL, handle requests/responses, and use JAXB or an appropriate XML source. In most cases, **defaulting to JAXB + Spring-WS** for business payloads with a clear schema is preferable to manually parsing SOAP Envelopes with DOM/SAX/StAX.

### 7.1. Processing Pipeline Diagram

```mermaid
flowchart LR
    C["SOAP Client"] --> E["SOAP Envelope"]
    E --> F["Spring-WS: transport / message factory / interceptor"]
    F --> P["SOAP Body Payload"]
    P --> J["JAXB unmarshalling"]
    J --> B["Java DTO → business service"]
    P --> R["Process XML via DOM / SAX / StAX when specifically needed"]
    B --> O["JAXB marshalling / SOAP response"]
    R --> O
```

**Note:** a SOAP message may be touched by parsers, message factories, interceptors, or WS-Security libraries before reaching endpoint code. Using StAX for payload logic does not automatically mean the entire SOAP pipeline is streaming. Check the message factory, attachments, schema validation, XML signatures, logging, and payload size limits.

### 7.2. Scenario-Based Decision Matrix

| Scenario | Typically Appropriate Choice | Rationale |
|---|---|---|
| Small SOAP request/response, stable XSD, JAXB classes available | **JAXB via Spring-WS** | Eliminates manual parsing code and keeps mappings aligned with the contract. |
| Read a few fields from a small config XML, edit a node | **DOM** | Provides an in-memory tree for easy traversal and mutation. |
| Receive an XML batch of hundreds of thousands of records and stream to a pipeline | **SAX or StAX** | Processes records incrementally without holding the entire document. |
| Extract exactly the first N matching records then stop | **StAX** | Actively call `next()` and exit the loop cleanly. |
| Existing battle-tested SAX callback/handler library for a legacy format | **SAX** | Reuse existing event flow and tested handlers. |
| Need XPath across many locations, structural edits, and re-serialization | **DOM** | Tree access is much more convenient. |
| Large XML payload that also requires WS-Security signing/verification | **Evaluate the full Spring-WS pipeline first** | Signing and verification may require buffering/canonicalization of the message. |
| Generate XML sequentially from large datasets | **StAX writer** | Stream `START_ELEMENT`, text, and `END_ELEMENT` without building a DOM tree. |

The choices are not limited to DOM/SAX/StAX. Beyond JAXB, there are XPath, XSLT, schema validators, Apache XML libraries, and Spring-WS mechanisms. Write a custom parser only when XML reading/writing genuinely requires stream-level or node-level logic.

### 7.3. Two Architectural Examples for a Transaction History SOAP Service

**Case A — Returning details for a single transaction:**

1. XSD declares `GetTransactionRequest`/`GetTransactionResponse`.
2. Generate JAXB classes from the XSD compatible with the Jakarta/Java version in use.
3. Spring-WS endpoint receives the unmarshalled object, calls the business service, and returns a JAXB response.
4. Use interceptors/schema validation and SOAP Fault mapping for error handling.

This design is readable, avoids manual parsing, and fits moderate data sizes.

**Case B — Receiving a huge transaction report from a partner:**

1. Verify WSDL/XSD, SOAP version, and the partner's security policies.
2. Check whether the Spring-WS message factory supports a true streaming path; consider moving bulk files to attachments outside the SOAP Body if the contract permits.
3. When the payload truly streams, use StAX/SAX to process and persist records incrementally.
4. Ensure size limits, timeouts, validation, backpressure, retry/idempotency, and logging do not inadvertently buffer the whole message.

A "large XML" requirement alone is not enough reason to pick StAX; if the SOAP layer has already materialized the full tree upstream, you need to optimize at the message factory or data-exchange design layer.

## 8. Security When Parsing Untrusted XML

SOAP typically travels over HTTP(S), yet it is still XML supplied by a partner or client. **XML External Entity (XXE)** risk arises when a parser allows DTDs/external entities, which can lead to local file disclosure, network requests (SSRF), or data leaks. **Entity expansion** can also trigger excessive resource consumption. Other risks include deeply nested XML, excessive element counts, and huge text nodes.

Core hardening principles:

1. **Block DOCTYPE/DTD unless required by the contract.** Prevent the parser from fetching external DTDs/schemas or network resources.
2. **Disable external general/parameter entities and XInclude** where supported; never assume "secure processing" alone covers every provider.
3. **Use namespace-aware parsing**, validate XSDs against trusted schemas, and enforce size/depth limits from transport through application layers.
4. **Control schema loading.** XSD `include`/`import` directives should load only from allowed sources; never fetch arbitrary schemas from URLs embedded in a payload.
5. **Do not leak raw payloads or parser internals in SOAP Faults/logs**, as messages can contain sensitive data.
6. **If a parser does not support mandatory security settings, fail closed** or switch providers; never catch the exception and continue with an unhardened configuration.

### 8.1. Per-API Configuration Checklist

| API | Key Configuration Points | What to Verify |
|---|---|---|
| DOM | `DocumentBuilderFactory`: secure processing, disallow DOCTYPE, external entities, XInclude; empty `ACCESS_EXTERNAL_DTD`/`ACCESS_EXTERNAL_SCHEMA` | Does the provider actually enforce every feature/property? |
| SAX | `SAXParserFactory` + `XMLReader`: disallow DOCTYPE, external entities, safe entity resolver | Does it open external DTDs when validation mode is enabled? |
| StAX | `XMLInputFactory.SUPPORT_DTD=false`, `IS_SUPPORTING_EXTERNAL_ENTITIES=false`, and `XMLResolver` rejecting external access | How does the provider handle these properties, and can it still emit DTD events? |
| XSD validation | `SchemaFactory`/`Validator`: `ACCESS_EXTERNAL_DTD`, `ACCESS_EXTERNAL_SCHEMA`, restrict schema sources | Could `include/import` resolve unwanted external locations? |

The Java configurations shown earlier reflect common hardening goals for JAXP/StAX on modern JDKs. Different providers may throw exceptions when a feature is unsupported; production code must verify behavior with tests and never silently ignore failures.

### 8.2. XSD Validation Is a Separate Step

For example, you can validate a parsed DOM tree against an internally managed XSD:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.dom.DOMSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.w3c.dom.Document;

// document: DOM tree parsed using a hardened DocumentBuilderFactory.
SchemaFactory schemaFactory =
        SchemaFactory.newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI);
schemaFactory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
Schema schema = schemaFactory.newSchema(
        new java.io.File("orders.xsd"));

Validator validator = schema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
validator.validate(new DOMSource(document));
```

This example assumes `orders.xsd` is a self-contained internal schema with no external imports. If an XSD is split across multiple files, the application needs a controlled resolver or allowlisted schema source rather than enabling unrestricted network access.

**Validation is not business security:** XSD does not verify whether a caller is authorized to view a given `orderId`, nor does it prove a WS-Security signature is valid. Likewise, a hardened parser does not replace TLS/mTLS, X.509 certificate management, SOAP interceptors, and WS-Security policies. These layers must work together in Spring-WS.

## 9. Namespaces, Whitespace, and Data Errors: Three Common Pitfalls

### 9.1. Do Not Match by Prefix If You Want Interoperability

The following two snippets share the same QName for the `order` element:

```xml
<o:order xmlns:o="urn:example:orders:v1" id="A-1001"/>
<p:order xmlns:p="urn:example:orders:v1" id="A-1001"/>
```

With DOM use `getElementsByTagNameNS`, with SAX use `uri + localName`, and with StAX use `getNamespaceURI() + getLocalName()`. When using `@PayloadRoot` in Spring-WS, namespace and localPart likewise matter more than the XML prefix.

### 9.2. Text Is Not Always Simple

XML supports whitespace, entity references, and CDATA; SAX may split text across multiple callbacks. StAX may emit different event types depending on `IS_COALESCING`. DOM may contain adjacent text nodes. Call `trim()` only when the contract permits stripping leading/trailing whitespace; when whitespace is meaningful data, trimming can corrupt values.

### 9.3. Syntax Errors, Schema Errors, and Business Errors Are Three Distinct Categories

| Error Category | Example | How to Handle |
|---|---|---|
| Non-well-formed XML | Missing closing tag, unescaped character | Parser throws an exception; reject message and map to an appropriate Fault. |
| XSD-invalid XML | Missing required field, `total` is not a decimal | Validator rejects; return a contract error without leaking internal details. |
| Valid XML, invalid business data | `orderId` does not exist or caller lacks permission | Business service handles; return a business Fault or response per WSDL/XSD design. |

Never let an endpoint turn a syntax error into "order not found": distinct error layers require distinct codes and observability.

## 10. Measuring Performance and Memory Properly

Saying "DOM uses more RAM, SAX/StAX are lighter" is only a starting point. When choosing a parser for a SOAP service, benchmark against **representative real-world payloads**, including small documents, large documents, deep nesting, namespaces, validation, and malformed inputs.

Metrics to track:

| Metric | Question to Answer |
|---|---|
| End-to-end parse time | How long does it take from reading input to completing business logic? |
| Peak heap and GC | Does it allocate too many nodes/DTOs/strings or increase GC pause times? |
| Concurrent throughput | How many requests/payloads per second can one process sustain? |
| Time to first record | Can processing start before reading the entire XML? |
| XSD/WS-Security overhead | Do validation and signatures significantly alter memory and CPU costs? |
| Behavior on invalid input | Does the parser release streams, abort early, and emit an appropriate Fault? |

**Benchmarking tips:** use the same JVM, parser provider, input data, and environment; warm up the JVM first, run multiple iterations, and observe median/p95 latencies alongside heap/GC. Separate disk/network I/O time from pure parsing time if comparing parsers directly, then re-measure end-to-end inside Spring-WS because other layers may dominate total performance.

### 10.1. Streaming Requires Downstream Control

If SAX emits one record at a time yet the consumer appends every record into an `ArrayList` to send at the end, peak memory still grows linearly with record count. Likewise, if an application turns each StAX event back into a giant XML string before calling another endpoint, streaming gains are largely lost.

To sustain efficiency, process records incrementally, bound batch sizes, apply downstream backpressure, and close streams/readers promptly on error or early stop.

## 11. Common Bugs and How to Fix Them

| Symptom | Likely Cause | Fix |
|---|---|---|
| Cannot find `order` even though XML contains data | Matching by prefixed name instead of QName; namespace-awareness disabled | Match on namespace URI + local name. |
| SAX drops part of a text value | Only keeping one `characters()` invocation | Accumulate in a `StringBuilder` and finalize in `endElement()`. |
| StAX skips tags after `getElementText()` | Not realizing `getElementText()` consumes up to the end tag | Follow the API contract and adjust the state machine. |
| DOM throws `OutOfMemoryError` on large imports | Materializing the full tree with concurrent requests | Switch to SAX/StAX for sequential processing; review payload sizes and concurrency. |
| XPath/DOM selects the wrong element with the same name | Ignoring namespace or selecting all descendants | Specify the exact QName and verify schema structure and query scope. |
| XML parses fine, but JAXB fails | XML/schema/JAXB binding mismatch, or mixed `javax`/`jakarta` packages | Reconcile XSD with generated classes, namespaces, and JAXB runtime. |
| Unexpected network errors when parsing XML | Parser tries to download an external DTD/schema | Block external access and use a safe resolver. |
| Unit tests pass, but SOAP integration fails | Only tested Java logic, not Envelope, Fault, WSDL, or WS-Security | Use Spring-WS tests and interoperability tests with an independent client. |
| Very large data still uses heavy RAM under StAX | SOAP layer, interceptors, signatures, or downstream code buffers everything | Profile end-to-end and review the message factory and transport architecture. |

## 12. Hands-On Exercises

### Exercise 1 — Compare All Three Parsers on the Same XML

Create `orders.xml` using the example at the start of this lesson, and run DOM, SAX, and StAX in turn. Verify that all three print:

```text
A-1001 -> PAID
A-1002 -> PENDING
```

Next, change the namespace prefix `o` to `x` while keeping the same URI. The output must remain identical. If any version loses output, inspect where it depended on the prefix.

### Exercise 2 — Test Streaming Capability

Generate a large valid XML file with many records following the same structure; measure memory and latency for DOM, SAX, and StAX. In the StAX version, print only the first 10 records and then `break`. In the SAX version, process records inside callbacks without storing all records in memory. Compare both parser initialization time and peak memory during execution.

### Exercise 3 — Test Failure Cases

Prepare these inputs:

1. XML missing `</o:status>`, not well-formed.
2. `total` containing `abc`, invalid if the schema requires `xs:decimal`.
3. DTD with an external entity: the parser must reject it or never access external resources per policy.
4. XML with the right `order` local name but a different namespace: code must not mistake it for the current contract.
5. `status` containing CDATA and long text: SAX must concatenate all callbacks properly.

Test all three models with appropriate inputs, documenting how **parser errors**, **schema errors**, and **business errors** should be distinguished.

### Exercise 4 — Connect to Spring-WS

Design a `GetOrdersRequest`/`GetOrdersResponse` operation in XSD, generate JAXB classes, and implement a Spring-WS endpoint. Explain when to accept payloads as JAXB classes, when to process payloads sequentially via SAX/StAX, and what risks arise if the system uses WS-Security or produces huge responses. Include tests covering namespaces, schema validation, SOAP Faults, and an external SOAP client.

## 13. Summary of Choices

DOM, SAX, and StAX all parse XML, each with distinct strengths:

- **DOM:** choose when you need an **XML tree for multi-location access or editing**, accepting the memory cost in return.
- **SAX:** choose when you want **continuous event-driven processing** with convenient callbacks and controlled state.
- **StAX:** choose when you want **streaming while keeping loop control directly in application code**, especially for early termination or record filtering.

In **Spring Web Services**, the standard default for contract-first SOAP with well-defined XSD/WSDL remains **Spring-WS combined with JAXB**. DOM/SAX/StAX shine when an application has specialized XML manipulation needs—especially large payloads or complex structural processing. Whichever API you choose, handle namespaces accurately, validate XSDs where appropriate, harden parsers against unwanted XXE/DTD access, and test interoperability with partner systems across the full SOAP chain.
