# Streaming Reads, Multi-Pass Reads, and the Impact of Payload Caching

When building **contract-first** SOAP services with Spring Web Services (Spring-WS), not every payload needs to be converted into JAXB objects right away. Sometimes an endpoint handles `Source`, StAX, SAX, or DOM directly: forwarding an XML message, extracting a few fields from a huge document, checking signatures, tracing, or transforming XML. Yet **streaming** XML reads impose a critical constraint: **an already-consumed data source may not be re-readable**. An interceptor reading the SOAP Body to log it, followed by an endpoint trying to read the same payload, can encounter an empty stream or parser error even when the original XML was completely valid.

This lesson belongs to the **Direct XML Processing** chapter, focusing on **streaming reads, multi-pass reads, and the impact of payload caching**: identifying which XML sources are re-readable, explaining when Spring-WS may buffer payloads in memory, designing interceptors and endpoints that do not accidentally drain data, weighing performance/security trade-offs, and testing real behavior. This connects tightly with XSD/WSDL, JAXB/OXM, SOAP clients, SOAP Faults, WS-Security, and reliable enterprise integration.

## 1. Core Problem: One SOAP Body, Multiple Readers

An HTTP SOAP request can pass through several stages:

```mermaid
flowchart TD
    A["HTTP request with SOAP Envelope"] --> B["MessageDispatcherServlet + MessageFactory"]
    B --> C["EndpointInterceptor: logging / tracing"]
    C --> D["Interceptor: XSD validation / WS-Security"]
    D --> E["EndpointMapping + @Endpoint"]
    E --> F["@RequestPayload Source / JAXB / DOM"]
    F --> G["Application service"]
    G --> H["@ResponsePayload Source / JAXB"]
    H --> I["SOAP response"]
    C -. "May consume payload" .-> X["XML source exhausted?"]
    D -. "May consume payload" .-> X
    F -. "Needs to read payload" .-> X
```

The diagram shows XML access demands; **it does not assert that every interceptor always runs in this exact order**. The sequence of security checks, validation, endpoint selection, and response handling depends on interceptor types and Spring-WS configuration. The issue to solve is not "how many layers inspect XML", but **whether they are sharing a single-read data source**.

For example, an interceptor calls `getPayloadSource()` and runs a `Transformer` to log XML. Next, the endpoint receives `@RequestPayload Source` and tries to parse it. If the underlying `Source` wraps a forward-only `InputStream`/StAX reader without caching/replay, the first read moves the cursor to the end. The second read may return empty, throw "unexpected end of document", or fail differently depending on the implementation.

**There is no universal rule that "calling `getPayloadSource()` twice always fails" or "is always safe".** Outcome depends on the message factory, how it stores the SOAP Body, the `Source` type returned, reader state, and whether payload caching is active.

## 2. Distinguishing Three Commonly Conflated Concepts

| Concept | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **Streaming** | XML data is processed sequentially without necessarily building a full XML tree | Does not automatically guarantee a second read works |
| **Buffering / materialization** | Converting data into a byte array, `String`, DOM, or in-memory structure | Does not automatically guarantee XSD compliance |
| **Payload caching** | Mechanism by the message factory/application retaining the payload enough for supported re-access | Does not automatically mean caching the whole Envelope/attachments; not a uniform default across every SOAP stack |

A single-pass stream saves memory when payloads are huge. Caching/buffering enables repeated reads at the cost of memory, CPU, and sometimes latency.

Distinguish two forms of "re-reading":

1. **Re-reading the same `Source`/reader object.** Once a forward-only reader reaches the end, most implementations will not rewind to the start automatically.
2. **Asking the message factory for a fresh read source from retained payload data.** This *may* be supported when the payload is cached or backed by an XML tree; it is not a universal property of every `Source`.

Even when a message supports fetching a new `Source`, holding onto an old `XMLStreamReader` reference and calling `next()` again **will not rewind it**.

## 3. `Source` Types, Parsers, and Re-Readability

In Spring-WS, `WebServiceMessage#getPayloadSource()` returns a `javax.xml.transform.Source` representing the **SOAP Body payload**, not a promise of replayability. Common forms:

| Type / API | Access Model | Re-Readable? | Notes |
| --- | --- | --- | --- |
| `StreamSource(InputStream)` | Forward-only byte stream | **Usually no**, unless rewound/reopened | `Reader`/`InputStream` is stateful and may be closed |
| `StreamSource(Reader)` | Forward-only character stream | **Usually no** | Reopen `Reader` or retain a copy if re-reading is needed |
| `StAXSource` / `XMLStreamReader` | Pulls XML events via `next()` | **Does not auto-rewind** | Cursor advances after each read |
| `SAXSource` | Pushes events via `XMLReader`/`InputSource` | Depends on ability to recreate input | An `InputSource` wrapping a one-shot stream gets consumed too |
| `DOMSource` | In-memory DOM `Node` tree | **Usually re-traversable** | Mutating the tree alters subsequent reads |
| `StringSource` (Spring XML) | XML string stored in memory | Can create fresh sources from the string | Replayability depends on instance/implementation; creating a new `StringSource` is explicit |
| JAXB object | Java object graph | Can marshal multiple times if unmodified | Not a `Source`; each marshal still incurs conversion cost |

Never guess the runtime type of `getPayloadSource()` solely from the SOAP version or endpoint name. A DOM-based message factory stores the payload as an XML tree; a streaming-tuned factory may return a `StAXSource`/one-shot source. **Test with your actual Spring-WS version and message factory.**

### StAX and SAX Are Different Programming Models

- **StAX (pull):** the application calls `XMLStreamReader.next()` on demand and inspects `START_ELEMENT`, `CHARACTERS`, `END_ELEMENT`.
- **SAX (push):** the XML reader invokes handler callbacks as it encounters tags and text.
- **DOM (tree):** all XML nodes are materialized for random querying and editing.

StAX and SAX suit large documents because they process sequentially; DOM is handier when inspecting multiple locations or handling XML signatures, at a memory cost proportional to document size and node count.

## 4. Sample XSD/WSDL and SOAP Payload Used Throughout

Suppose a document-lookup service publishes an XSD with namespace `https://example.com/documents/v1`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:doc="https://example.com/documents/v1"
           targetNamespace="https://example.com/documents/v1"
           elementFormDefault="qualified">
    <xs:element name="ReadDocumentRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="documentId" type="xs:string"/>
                <xs:element name="includeMetadata" type="xs:boolean"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
    <xs:element name="ReadDocumentResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="documentId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

A matching SOAP 1.1 request:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:doc="https://example.com/documents/v1">
    <soap:Header/>
    <soap:Body>
        <doc:ReadDocumentRequest>
            <doc:documentId>D-1042</doc:documentId>
            <doc:includeMetadata>true</doc:includeMetadata>
        </doc:ReadDocumentRequest>
    </soap:Body>
</soap:Envelope>
```

Document/literal WSDL 1.1 references global elements `doc:ReadDocumentRequest` and `doc:ReadDocumentResponse` at `wsdl:part/@element`. Therefore, whether an endpoint uses JAXB or StAX, the output must remain a **valid XML payload with the exact QName**. Streaming must never alter namespaces, element order, or XSD validation logic.

## 5. Sequential Reading with StAX: Efficient Yet Strictly Forward-Only

To understand reader semantics clearly, step outside Spring-WS and read **an XML payload** from a known `InputStream`:

```java
import java.io.InputStream;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamReader;

public final class StreamingDocumentId {
    public static String readDocumentId(InputStream input)
            throws Exception {
        XMLInputFactory factory = XMLInputFactory.newFactory();
        // Reject DTDs and external entities in untrusted data.
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);

        XMLStreamReader reader = factory.createXMLStreamReader(input);
        try {
            while (reader.hasNext()) {
                int event = reader.next();
                if (event == XMLStreamConstants.START_ELEMENT
                        && "documentId".equals(reader.getLocalName())
                        && "https://example.com/documents/v1"
                            .equals(reader.getNamespaceURI())) {
                    return reader.getElementText();
                }
            }
            throw new IllegalArgumentException(
                    "documentId element not found");
        } finally {
            reader.close();
            // Caller owns input; this method does not close it.
        }
    }
}
```

This snippet illustrates *pull* reading independent of XML prefixes. Here `input` may be a payload XML fragment `<doc:ReadDocumentRequest>...` already unwrapped from the SOAP Envelope. **Never feed an entire SOAP Envelope and assume finding `documentId` validates the message**: the code reads a single field without checking root QName, element order, schema, or authorization. In production, verify root QName, structure, values, and use proper parsers and validation.

Key points to remember:

1. `next()` **mutates cursor state**; `getElementText()` likewise consumes XML events up through the matching end element.
2. After finding `documentId` and returning, the reader **is no longer at the beginning**; the upstream stream may also have buffered ahead.
3. `XMLStreamReader` has no standard `resetToStart()`; re-reading requires a new reader and fresh byte source.
4. `reader.close()` frees reader resources, while ownership and closing of the underlying `InputStream` must still be managed separately.
5. Some `XMLInputFactory` implementations may not support a given security property; when required by policy, **fail closed** instead of silently running with external entities enabled.

**This is a pure Java StAX example.** It does not mean Spring-WS always hands the raw HTTP `InputStream` directly to your endpoint. The SOAP message factory may have already parsed or materialized the Envelope before the endpoint runs.

## 6. What Happens on a First Read vs. a Second Read?

Consider code like:

```java
Source source = message.getPayloadSource();
Transformer transformer = TransformerFactory
        .newInstance().newTransformer();
transformer.transform(source, firstResult);
// ...
transformer.transform(source, secondResult);
```

This is an **anti-pattern**, not production-ready code. With a `StreamSource` backed by an exhausted `InputStream` or a `StAXSource` whose cursor advanced, the second `transform` can fail. With a `DOMSource`, the second call may succeed. Behavior also depends on the transformer and runtime state.

Moreover, **calling `message.getPayloadSource()` twice** is not guaranteed to return the same `Source` object. If the backend retains payload content and yields a fresh source, re-reading works; if it holds a single forward-only reader, it will not. Evaluate **the replay capability of your message backend**, not just API syntax.

Safe rule of thumb: **assume an incoming XML source is one-shot unless the message factory interface and configuration explicitly prove otherwise**.

## 7. How Spring-WS Retains Payloads: SAAJ, Axiom, and Payload Caching

Across different Spring-WS versions and setups, you encounter distinct message factories and backends:

| Backend Type | General Characteristics | Impact on Repeated Reads |
| --- | --- | --- |
| **SAAJ** (`SaajSoapMessageFactory`) | Uses SAAJ SOAP message model, typically holding XML structure in memory | Multiple payload reads are often supported, though each API must be verified; never assume identical semantics for every `Source` |
| **Apache Axiom** (`AxiomSoapMessageFactory`, *where supported by version*) | Aimed at lazy/streaming XML processing; provides payload caching options on supported branches | Caching configuration directly governs re-readability and memory cost |
| **Other message factory integrations** | May use byte buffers, DOM, streams, or custom parsers | Check docs, classpath, extensions, and actual runtime behavior |

### `payloadCaching` on `AxiomSoapMessageFactory`

In Spring-WS versions providing `AxiomSoapMessageFactory`, the `payloadCaching` setting controls whether the payload is retained for repeated access:

```java
// API illustration for Spring-WS branches with AxiomSoapMessageFactory.
// Not a universal configuration guaranteed across every Spring-WS release.
AxiomSoapMessageFactory factory = new AxiomSoapMessageFactory();
factory.setPayloadCaching(true);  // Favor repeatable access
// factory.setPayloadCaching(false); // Favor sequential reads, less caching
```

If your project uses a Spring-WS version that **no longer ships this class or cannot configure Axiom**, treat this snippet as historical/architectural reference rather than copy-paste code. In a modern project, verify your **actual SOAP message factory**, its streaming/replay capabilities, and resource-limit strategy instead of hunting for a non-existent setter.

Behaviorally:

- **Caching enabled:** multiple stages can re-read retained payload data, helping tracing, XSD validation, and endpoint execution—at the cost of memory/intermediate structures and sometimes extra CPU.
- **Caching disabled:** suits pipelines intentionally consuming the payload **once**, avoiding retention of huge payloads. However, an interceptor reading the full Body upstream can starve the endpoint.
- **Caching is not unbounded:** memory caps, request size limits, attachments/MTOM, raw stream APIs, and lifecycle rules still require strict control.

**There is no universal `payloadCaching=true` property covering every Spring-WS/SAAJ/DOM implementation.** Never copy configuration snippets blindly without verifying your exact version, classes, and test suite.

## 8. Caching, Replay, and Memory Resources

Compare the two architectures:

```mermaid
flowchart LR
    subgraph Streaming["No payload retention for replay"]
      I1["HTTP XML bytes"] --> P1["Single-pass parser"]
      P1 --> B1["Business logic"]
    end
    subgraph Buffered["Snapshot / cached payload"]
      I2["HTTP XML bytes"] --> C2["Buffer/DOM/cache"]
      C2 --> V2["Validate"]
      C2 --> L2["Trace (redacted)"]
      C2 --> E2["Endpoint"]
    end
```

For instance, a **5 MiB message on the wire** does not mean a DOM tree takes only 5 MiB of heap. DOM trees store node objects/metadata, UTF-16 characters, or parser structures; multiple `String`, DOM, and byte-array copies amplify memory consumption considerably.

Under concurrent load, what matters is **simultaneously retained memory**, not just one message's size. Approximate mental model:

```text
memory pressure ~ concurrent in-flight messages
                × retained bytes/DOM size per message
                × number of copies/materializations
```

This is a conceptual model, **not an exact heap formula**; actual usage also depends on the parser, object graphs, GC, responses, and attachments.

| Goal | One-Pass Streaming | Cached / Buffered Payload |
| --- | --- | --- |
| Reading huge documents | Can lower peak memory | Risk of high heap / GC pressure |
| Accessing XML multiple times | Needs single-pass pipeline or reopenable source | Easier if cache provides replay |
| XSD validation + business processing | Must coordinate single-pass validation & logic or replay | Can run separate passes |
| Full payload logging | Still drains stream and risks data leaks | Easy to do, yet carries data & cost risks |
| Debugging latency | Fewer copies when designed well | Adds materialization overhead |
| WS-Security / XML Signatures | Must verify actual streaming support in security stack | Usually aligns better with multi-node signature checks |

**Design conclusion:** never turn caching on solely "for easier debugging", and never turn caching off merely "to save memory" when validation, logging, or signature verification still read the payload multiple times.

## 9. Interceptors Are Where Payloads Get Accidentally Consumed Most Often

Suppose an interceptor logs the body:

```java
// Pseudocode: dangerous logging style with a one-shot Source.
Source payload = messageContext.getRequest().getPayloadSource();
Transformer transformer = transformerFactory.newTransformer();
transformer.transform(payload, logBuffer);
return true; // Endpoint proceeds, yet the stream may already be exhausted.
```

This illustrates an **anti-pattern**, not standalone runnable code: `messageContext`, `transformerFactory`, and `logBuffer` come from the app. If the message backend streams without caching, the downstream `@RequestPayload Source` endpoint can receive empty data.

Other common hazards:

1. **Two interceptors reading the Body:** an independent tracer and validator both transform `Source` into XML.
2. **Debug interceptor reading the whole message:** triggers DOM copies, drains streams, and risks exposing SOAP Headers containing tokens/signatures.
3. **Reading before WS-Security verification:** incompatible parsing/transforming can interfere with signature verification or XML resource limits.
4. **Reading `Source` and passing it onward to the endpoint:** unless the interceptor replaces it with a readable copy, it hands over an already-drained stream.
5. **Logging exceptions containing payloads:** besides replay issues, logs risk storing PII and secrets.

### Safer Alternatives

- Prefer logging **metadata** such as correlation ID, operation, root QName, size, duration, and fault category; avoid logging full SOAP Bodies in production.
- If multiple stages truly must read the body, choose a message factory/cache strategy supporting replay and **explicitly test** behavior before/after interceptors.
- When the application owns the input source, **retain a bounded snapshot** before parsing and provide fresh `InputStream`/readers to each consumer. However, in Spring-WS you cannot arbitrarily swap `getPayloadSource()` with a raw byte array outside the message factory's API.
- Use Spring-WS and backend-supported validation instead of "parse and return the old source" inside a custom interceptor.
- Mask/allowlist sensitive fields in logs, enforce length caps, and disable body logging on high-sensitivity routes.

**Caching and logging are independent decisions.** Enabling caching so validation and the endpoint can both read the payload **does not mean** you should dump the entire payload into logs.

## 10. `@RequestPayload Source` Endpoints: Controlled Single-Pass Reading

Spring-WS supports `Source` parameters in compatible endpoint adapter setups. Two patterns are common:

1. **True streaming:** use sequential parser APIs on a reader/stream-backed source, keeping processing single-pass.
2. **Intentional materialization:** convert `Source` into DOM once, then query the DOM tree multiple times. This is **no longer pure streaming** and requires load-based memory sizing.

The example below uses the **second** pattern to show explicitly where data moves from a one-shot source into a tree. It accepts `ReadDocumentRequest` as a `Source` and returns a `DOMSource` response payload:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.Source;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMResult;
import javax.xml.transform.dom.DOMSource;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class DocumentsXmlEndpoint {
    private static final String NS =
            "https://example.com/documents/v1";

    @PayloadRoot(namespace = NS, localPart = "ReadDocumentRequest")
    @ResponsePayload
    public Source read(@RequestPayload Source payload) throws Exception {
        // 1. Convert Source to DOM ONLY ONCE.
        DocumentBuilderFactory dbf =
                DocumentBuilderFactory.newInstance();
        dbf.setNamespaceAware(true);
        Document in = dbf.newDocumentBuilder().newDocument();

        TransformerFactory tf = TransformerFactory.newInstance();
        tf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        tf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        tf.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
        Transformer transformer = tf.newTransformer();
        transformer.transform(payload, new DOMResult(in));

        // 2. From here on, read repeatedly from DOM; never re-read Source.
        Element root = in.getDocumentElement();
        if (root == null
                || !NS.equals(root.getNamespaceURI())
                || !"ReadDocumentRequest".equals(root.getLocalName())) {
            throw new IllegalArgumentException("Unexpected payload QName");
        }
        NodeList ids = root.getElementsByTagNameNS(NS, "documentId");
        if (ids.getLength() != 1) {
            throw new IllegalArgumentException("Invalid documentId");
        }
        String documentId = ids.item(0).getTextContent();

        // 3. Build a new response with the exact response root QName from XSD.
        Document out = dbf.newDocumentBuilder().newDocument();
        Element response =
                out.createElementNS(NS, "doc:ReadDocumentResponse");
        out.appendChild(response);
        append(out, response, "documentId", documentId);
        append(out, response, "status", "FOUND");
        return new DOMSource(response);
    }

    private static void append(Document doc, Element parent,
                               String name, String value) {
        Element child = doc.createElementNS(NS, "doc:" + name);
        child.setTextContent(value);
        parent.appendChild(child);
    }
}
```

This is an **illustration of single-pass consumption**, not a complete production template:

- A real service must validate `documentId`, enforce authorization, fetch real data, and emit business SOAP Faults when appropriate; `FOUND` is hardcoded to keep focus on `Source` semantics.
- `getElementsByTagNameNS` matches descendants, not just direct children; for untrusted inputs, add **XSD validation** and verify structure, counts, and field lengths.
- `TransformerFactory` security properties must be supported by the active implementation; otherwise fail configuration cleanly rather than suppressing security errors.
- Because the full payload is materialized as DOM, this approach **uses heap memory**; never advertise it as streaming for multi-hundred-MiB documents.
- Once `transformer.transform(payload, ...)` completes, **never call `transform` on the original source again**. Read from the resulting `in` DOM tree instead.

### When to Prefer JAXB over Source?

When the XSD stably defines `ReadDocumentRequest`, JAXB/XJC is usually easier to maintain: Java beans model fields, Spring OXM handles marshalling/unmarshalling, and validators check the XSD. Choose `Source` when XML-level transforms, payload forwarding, or streaming requirements genuinely demand it—**never choose it merely to skip generating JAXB classes**.

## 11. Outbound Streaming Also Has Lifecycle and Replay Constraints

An endpoint can return `@ResponsePayload Source`. With `DOMSource`, the DOM tree typically survives until the framework serializes the response. With a `StreamSource` wrapping a `Reader` or `InputStream`, pay close attention to source ownership:

```java
@ResponsePayload
public Source response() {
    // Illustrative example: StringReader lives on the heap and stays open.
    return new StreamSource(new StringReader(
        "<doc:ReadDocumentResponse " +
        "xmlns:doc=\"https://example.com/documents/v1\">" +
        "<doc:documentId>D-1042</doc:documentId>" +
        "<doc:status>FOUND</doc:status>" +
        "</doc:ReadDocumentResponse>"));
}
```

This illustrates the **return type and XML source**, not a full endpoint (it omits `@PayloadRoot`, class, and imports). Build XML strings via proper serializers rather than concatenating untrusted data. `StringReader` is only an example; for file/network streams, clearly manage **resource ownership**.

**Common bug:** opening a stream inside `try-with-resources` in the endpoint method and returning `new StreamSource(stream)`. When the method returns, `try` closes the stream even though the framework **has not yet serialized the SOAP response**. This triggers "stream closed", truncated Bodies, or conversion errors. Never close a source before the final consumer finishes reading; prefer Spring-WS-supported resource/streaming mechanisms.

An outbound response stream consumed by a logging interceptor before HTTP transmission suffers the same issue as inbound streams. Consider caching/redaction **at the outbound stage too**, not just on requests.

## 12. Payload Caching Does Not Mean Everything Is Re-Readable

When a message factory allows re-accessing the payload, clarify **the exact scope of caching**:

| Item | Verify Separately |
| --- | --- |
| Root element and nodes inside SOAP Body | Does the message backend retain all data needed to re-parse? |
| SOAP Headers | Does the message store and allow repeated header access identically? |
| MTOM / XOP attachments | Attachments may live outside the Body; are attachment streams replayable? |
| WS-Security-signed data | Are verification and downstream usage operating on the exact signed nodes and canonical form? |
| Initial HTTP `InputStream` | May already be drained by the message factory even if the SOAP payload is cached |
| Endpoint-returned `Source` | Return-value handler serializes once; does an interceptor read it earlier? |
| Log/tracing snapshot | May be a separate copy without making the original resource replayable unless configured |

Specifically with **MTOM**, the XML payload may hold `xop:Include` pointing to binary attachments. Re-reading the XML payload does not automatically make the binary `DataHandler`/attachment stream replayable. Test how marshallers, attachment resolvers, and transport handle large binaries.

With **WS-Security**, certain XML Signature verification mechanisms require DOM or multi-node access, making them incompatible with naive one-shot streaming. Never disable signature verification or schema validation just to preserve streaming; pick message factories, parsers, and caching strategies compatible with security requirements.

## 13. Security: Limiting XXE, Entity Expansion, and Oversized Payloads

Streaming does not automatically make XML safe. Whenever the application creates parsers or transformers directly:

1. **Block external entities/DTDs** unless a controlled, trusted use case demands them. Section 5's StAX snippet disables `SUPPORT_DTD` and `IS_SUPPORTING_EXTERNAL_ENTITIES`.
2. **Restrict external resources** on JAXP/`TransformerFactory` where supported, such as setting `XMLConstants.ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_STYLESHEET` to `""`.
3. **Limit request size**, processing time, node counts/XML depth, and concurrent messages at transport/parser layers.
4. **Never load schemas from client-supplied paths**; XSDs must be application-managed artifacts. `xsi:schemaLocation` in an XML instance is not permission to fetch arbitrary URLs.
5. **Check QNames with namespaces**, not just `getLocalName()`, to avoid matching elements from forged namespaces.
6. **Never log tokens or sensitive data** when inspecting streams; enforce log-length caps.
7. **Distinguish schema validation from security**: XSD catches type/structure violations; WS-Security protects identity, signatures, encryption, and timestamps; authorization is another layer.

When processing signed SOAP messages, avoid mutating or rebuilding nodes in ways that cause post-verification data to **differ** from what the endpoint consumes. Guard against XML Signature Wrapping variants by binding verification strictly to the processed nodes.

**Disabling caching is not a complete DoS defense.** A stream parser still consumes CPU and text/event buffers, and a huge slow request still ties up connections and worker threads. Conversely, caching must never be unbounded merely because multiple stages read the payload.

## 14. Failures Caused by Pre-Consumed Streams and How to Diagnose Them

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Endpoint hits EOF/empty payload despite valid HTTP body | Interceptor/transformer drained the stream earlier | Temporarily disable body-reading interceptors in tests; check cache/message factory |
| Works in debug, fails in production | Logging interceptor or message factory config differs | Compare interceptor order, Spring-WS version, and caching settings |
| Fails only on very large payloads | Memory pressure, timeouts, or parser resource limits | Measure size, heap, GC, timeouts, and buffering |
| `Transformer` succeeds first time, fails second time | One-shot `StreamSource`/`StAXSource` | Create a fresh source or perform bounded materialization |
| `XMLStreamReader` runs out of expected events | Cursor moved past element or `getElementText()` consumed them | Redesign single-pass traversal or open a fresh reader |
| `Stream closed` when writing response | Endpoint closed stream before framework serialized | Fix `StreamSource` ownership/lifecycle |
| XSD validation only works when caching is enabled | Validator and endpoint both read the payload | Pick a pipeline supporting both without dropping validation |
| SOAP Fault returned instead of business response | XML parse/validation/marshalling failed | Check root cause and phase; do not misclassify as business error |
| Tracing leaks passwords/tokens | Logging full SOAP Headers/Body | Mask/allowlist; disable body logging for sensitive data |
| WS-Security verification fails after transform | Nodes/canonical form/signature altered | Review parsing and mutations; never modify signed payloads arbitrarily |
| MTOM attachment returns 0 bytes on second read | Separate binary stream was consumed | Manage attachment caching and lifecycle separately |
| Client cannot parse response | Response `Source` has wrong namespace/order or closed early | Validate output XSD and run real HTTP tests |

Never conclude the XSD is broken solely from an "XML parse error". If the exact same request XML succeeds when tracing interceptors are **disabled** and fails when tracing is enabled, premature payload consumption is far more likely than an XSD mistake.

### Controlled Reproduction Workflow

1. Freeze **one SOAP request** and XSD/WSDL; record payload length, endpoint QName, and service version.
2. Run **without body-reading interceptors**; verify the endpoint reads/validates the request cleanly.
3. Enable the body-reading interceptor; compare outcomes and exact errors.
4. Identify the actual message factory, runtime `Source` class, reader creation, and `payloadCaching` if applicable.
5. Re-run with supported caching enabled; measure memory, GC, latency, and WS-Security/XSD validation behavior.
6. Test small messages, large messages, concurrent requests, and XML/XSD error cases.
7. Lock down one strategy with regression tests so debug flags never alter business behavior.

## 15. Testing One-Shot vs. Multi-Pass Reading

To avoid testing only with `DOMSource` (which easily allows re-reads), explicitly include test cases for **one-shot sources**.

| ID | Setup / Scenario | Outcome to Verify |
| --- | --- | --- |
| S01 | `StreamSource` from fresh `InputStream`, single transform | Reads cleanly with accurate data |
| S02 | Transform the **same** `StreamSource` a second time | Do not assume success; test records backend behavior |
| S03 | Create two fresh `InputStream`s from the **same valid `byte[]`** | Both independent reads succeed |
| S04 | `XMLStreamReader` reads up to `documentId` | Cursor advances forward without auto-rewinding |
| S05 | Re-read unmodified `DOMSource` | Structurally equivalent XML results |
| S06 | Interceptor reads Body before endpoint receives one-shot `Source` | Reproduces stream-exhaustion bug or verifies safeguard |
| S07 | Interceptor logs metadata only without reading Body | Endpoint receives full payload |
| S08 | Backend configured with supported payload caching/replay | Both validator and endpoint read per API guarantees |
| S09 | Backend with caching disabled on supported branch | Single-pass pipeline verified with no extra consumers |
| S10 | `Source` materialized once into DOM | DOM is reusable; old `Source` is never reused |
| S11 | Return `StreamSource` backed by a stream closed before serialization | Test catches outbound lifecycle bug |
| S12 | Return `DOMSource` with valid root QName | Response is XSD-valid and readable by client |
| S13 | Return `DOMSource` missing namespace | XSD response validation rejects it |
| S14 | Payload violates `xs:sequence` | Validation rejects even though parser accepts XML |
| S15 | Payload contains DTD/external entity | Parser/security policy blocks external access |
| S16 | Payload exceeds size limit | Rejected per published resource bounds |
| S17 | Concurrent large requests with caching enabled | Monitor heap/GC; stays within memory budget |
| S18 | SOAP with WS-Security Signature | Valid messages verify; tampered signatures fail |
| S19 | SOAP using MTOM attachment | Test attachment stream independently of Body caching |
| S20 | WSDL-generated SOAP client calls endpoint | Contract and SOAP Faults interoperate from partner's view |

**Technical note:** S02 detects a **non-replayable** source rather than requiring every implementation to throw an exception on the second pass; some implementations return empty output or behave differently. S08/S09 must run against a message factory with a well-defined caching policy, not merely unit tests using in-memory `StringSource`.

### Test Layers to Include in the Pipeline

- **XML/parser unit tests:** build payloads via `ByteArrayInputStream`, test StAX/SAX/DOM individually, verify resource ownership and parse limits.
- **Spring-WS endpoint tests:** use `MockWebServiceClient` to verify interceptors, argument handling, responses, and Faults.
- **Spring-WS client tests:** use `MockWebServiceServer` or integration tests for `WebServiceTemplate` send/receive behavior.
- **HTTP integration:** exercise the real `MessageDispatcherServlet`, message factory, reverse proxy/security in a production-like setup with small, large, and concurrent payloads.
- **Interoperability:** invoke a client generated from the published WSDL with all XSD imports, certificates, and required WS-Security profiles.

With `MockWebServiceClient`, many request creators pre-buffer XML in a replayable source. If your goal is catching HTTP streaming one-shot bugs, **mock endpoint tests cannot substitute for real transport/message factory testing**.

## 16. Decision Tree for Selecting an XML Reading Strategy

```mermaid
flowchart TD
    A["SOAP payload to process"] --> B{"Need to read Body multiple times?"}
    B -->|"No"| C{"Require multi-pass XSD/WS-Security?"}
    C -->|"No"| D["Controlled single-pass streaming"]
    C -->|"Yes"| E["Pick pipeline/backend supporting validation/security"]
    B -->|"Yes"| F{"Does message factory explicitly support replay?"}
    F -->|"Yes"| G["Configure caching + resource limits"]
    F -->|"No"| H{"Can snapshot within memory limits?"}
    H -->|"Yes"| I["Buffer once, create fresh sources per consumer"]
    H -->|"No"| J["Redesign for single-pass processing"]
    D --> K["Test with real backend and client"]
    E --> K
    G --> K
    I --> K
    J --> K
```

Decision guidelines:

1. If the SOAP Body is small and multiple interceptors genuinely inspect content, **bounded caching/replay** is pragmatic.
2. If payloads are large and you only extract a few fields, consider **one-pass streaming** and drop full-XML logging.
3. If XML Signatures or strict XSD validation are required, never disable them for streaming; pick a backend and processing model supporting integrity and contracts.
4. If the endpoint uses XSD-generated JAXB objects, never manually convert payloads to DOM/Source solely to read twice; control boundary consumers and let OXM do its job.
5. With large attachments, manage **binary stream lifecycles/caching separately** instead of applying one XML Body policy across the whole message.

## 17. Hands-On Exercise: Diagnosing a Payload-Consuming Interceptor

**Context:** The `ReadDocument` service runs an `@RequestPayload Source` endpoint. Operations adds an interceptor logging the entire SOAP Body before the endpoint runs. After deployment, several requests fail with EOF/empty payload, while small test requests keep passing.

**Task:** Propose an investigation plan, at least two fixes, and how to verify the fix.

**Solution guide:**

1. First identify the **actual message factory** and runtime `Source` received by the endpoint; check whether the backend supports payload caching and how the interceptor reads the payload.
2. Disable or update the interceptor to log **metadata only** (operation/QName, correlation ID, duration). If the endpoint stabilizes, it confirms the interceptor consumed a one-shot source.
3. If business rules strictly require reading the Body twice, configure **backend-supported payload caching/replay**, test alongside XML validation and WS-Security, and enforce size limits.
4. If full-message caching is impossible due to size, redesign for **single-pass XML processing**—extracting needed info while executing logic—or retain a bounded snapshot of an application-owned source and supply fresh sources to each consumer.
5. Test one-shot `StreamSource` vs. `DOMSource` in unit tests to isolate replay behavior, then run HTTP integration tests with the **real factory** under large and concurrent loads.
6. Verify response XSD, SOAP Faults, latency/heap/GC, TLS/WS-Security, and sensitive-data masking before re-enabling tracing in production.

An **unacceptable fix** is removing `PayloadValidatingInterceptor` or disabling WS-Security so the endpoint gets an unread stream; that merely trades an operational bug for a contract/security vulnerability.

## 18. Pre-Deployment Checklist for Direct XML Processing

1. **Know which sources are one-shot:** `InputStream`, `Reader`, `StAXSource`, and `XMLStreamReader` do not auto-replay.
2. **Distinguish `Source` from its backing data:** `DOMSource` holds a tree, whereas `StreamSource` wraps a raw stream.
3. **Verify your active message factory,** Spring-WS version, and actual caching/replay behavior; never assume every release shares the same setters.
4. **Preserve single-pass consumption when streaming:** keep logging/validators from reading ahead of an endpoint that needs the stream.
5. **Define an explicit re-read strategy** if multiple consumers are unavoidable: backend-supported replay, bounded snapshots, or pipeline redesign.
6. **Manage inbound/outbound lifecycles carefully:** never close a `StreamSource` before the framework finishes serializing the response.
7. **Measure memory and latency with caching enabled** under concurrency and large payloads; never equate wire XML size with heap usage.
8. **Never log raw SOAP Bodies/Headers** containing PII, certificates, signatures, or tokens.
9. **Harden parsers and transformers** against XXE, external DTDs/schemas, entity expansion, and oversized inputs.
10. **Keep XSD/WSDL as the source of truth:** always verify QNames, ordering, data types, and SOAP Faults on invalid XML.
11. **Test WS-Security/TLS/MTOM separately:** never mistake Body XML caching for full attachment replayability.
12. **Include single-pass, two-pass, and consuming-interceptor tests**—not just in-memory DOM or `StringSource` tests.
13. **Run real HTTP integration/client tests** after finalizing message factory, schema validation, and logging to prevent test-vs.-production surprises.

**Conclusion:** Streaming reads XML sequentially and can reduce memory footprints, yet an exhausted `Source` or `XMLStreamReader` usually **cannot be re-read intact**. Payload caching lets multiple pipeline stages inspect the SOAP Body, depending on the message factory and at the cost of memory, CPU, and data exposure risks. In contract-first Spring-WS, the right approach is **knowing exactly who reads the payload, how many times, on which backend, and via which mechanism**—then testing together with XSD validation, JAXB, SOAP Faults, WS-Security, and real clients.
