# Resource Limits When Processing Untrusted XML

## 1. Why Does Untrusted XML Need Resource Limits?

XML is a structured format, yet parsing an XML document can consume memory, CPU, time, and I/O resources. A document that is not large in byte count can still contain very deeply nested structures, many elements, long attributes, or repeatedly referenced entities.

Risks to control include:

- **Entity expansion:** the parser expands entities, causing content size to grow sharply.
- **External entities and DTDs:** the parser can read local files or access the network if external resources are allowed.
- **Deep nesting:** deeply nested structures consume stack, memory, or processing time.
- **Oversized text/attributes:** a single node contains very large text or attributes.
- **Document amplification:** DOM creates many objects for a small amount of input bytes.
- **Compressed input expansion:** compressed data is small but decompresses into very large content.
- **XPath workload:** expressions or selected documents can make queries CPU-intensive and produce large results.

This lesson belongs to the **XPath** chapter of the **JAVA_VERSION_JAVA5** module. The content focuses on resource limits when parsing XML and evaluating XPath in modern Java: limiting bytes before parsing, secure JAXP configuration, blocking external resources, structural and text limits, choosing DOM/SAX/StAX, controlling XPath, timeouts, and testing abnormal data. APIs introduced in Java 5 are still used; features added in Java 6, 7, 8, and modern JDKs have their versions noted explicitly.

## 2. Identifying Which Resources Need Limits

No single limit protects every layer. An application processing untrusted XML should define budgets for each resource type:

| Resource | Risk | Control measure |
|---|---|---|
| Input byte count | Oversized document | Limits at HTTP/upload and bounded stream |
| Decompressed byte count | Compression bomb | Limit both compressed and decompressed bytes |
| Element depth | Deeply nested structure | JAXP parser limit or counter in SAX/StAX |
| Element/node count | Bloated DOM | Limits during streaming and byte limit for DOM |
| Attribute count | Many attributes on one element | Parser limit and checks in event handler |
| Text/attribute length | Oversized single value | Character and byte limits |
| Entity expansion | Content amplification | Disable DTD/external entities and set entity limits |
| File/network access | Reading external resources | Block external access, allowlist resolver |
| CPU and time | Prolonged parse/query | Structural limits, deadlines, and task isolation |
| Result memory | Large DOM/NodeList | Streaming, input limits, and result limits |

Specific numbers must be based on valid XML sizes, heap, concurrency, and system response times. Do not use an arbitrary threshold as the default for every service.

Application-layer limits need to coordinate with limits at the reverse proxy, API gateway, message broker, or file ingestion point. If limits are only applied after the entire request has been loaded into a byte array, memory may already be exhausted before the parser begins.

## 3. Limiting Input Size Before Parsing

This is the first layer of defense. Do not read an entire request into an unbounded String or byte array and check length only afterward.

The processing flow should be:

~~~text
HTTP request / file / message
          |
          v
Kiểm tra Content-Length nếu có
          |
          v
Bounded InputStream
          |
          v
XML parser
          |
          v
DOM / SAX / StAX
          |
          v
XPath và nghiệp vụ
~~~

Content-Length may be absent or untrustworthy in any protocol. Therefore, you still need to limit the actual number of bytes read from the stream.

A simple bounded stream can be written in Java 5:

~~~java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;

public final class LimitedInputStream extends FilterInputStream {

    private final long limit;
    private long count;

    public LimitedInputStream(InputStream input, long limit) {
        super(input);

        if (limit < 0L) {
            throw new IllegalArgumentException("limit phải không âm");
        }

        this.limit = limit;
        this.count = 0L;
    }

    public int read() throws IOException {
        if (count >= limit) {
            int extra = in.read();

            if (extra == -1) {
                return -1;
            }

            throw new IOException("XML vượt giới hạn byte");
        }

        int value = in.read();

        if (value != -1) {
            count++;
        }

        return value;
    }

    public int read(byte[] buffer, int offset, int length)
            throws IOException {

        if (buffer == null) {
            throw new NullPointerException("buffer");
        }

        if (offset < 0 || length < 0 || length > buffer.length - offset) {
            throw new IndexOutOfBoundsException();
        }

        if (length == 0) {
            return 0;
        }

        if (count >= limit) {
            int extra = in.read();

            if (extra == -1) {
                return -1;
            }

            throw new IOException("XML vượt giới hạn byte");
        }

        long remaining = limit - count;
        int allowed = (int) Math.min((long) length, remaining);

        int read = in.read(buffer, offset, allowed);

        if (read > 0) {
            count += read;
        }

        return read;
    }

    public long getCount() {
        return count;
    }

    public long skip(long amount) throws IOException {
        if (amount <= 0L) {
            return 0L;
        }

        byte[] buffer = new byte[8192];
        long skipped = 0L;

        while (skipped < amount) {
            int requested = (int) Math.min(
                (long) buffer.length,
                amount - skipped
            );

            int read = read(buffer, 0, requested);

            if (read == -1) {
                break;
            }

            skipped += read;
        }

        return skipped;
    }

    public int available() throws IOException {
        if (count >= limit) {
            return 0;
        }

        return (int) Math.min(
            (long) in.available(),
            limit - count
        );
    }

    public boolean markSupported() {
        return false;
    }

    public synchronized void mark(int readLimit) {
        // Không hỗ trợ mark/reset vì reset có thể làm sai bộ đếm byte.
    }

    public synchronized void reset() throws IOException {
        throw new IOException("mark/reset không được hỗ trợ");
    }
}
~~~

When the parser reaches the limit and requests more data, the stream signals an error instead of allowing further reads. Even so, limits at the request-receiving layer remain necessary because a parser may stop after the document element without reading trailing data. The protocol layer should reject bodies exceeding the threshold independently of the parser.

In production implementations, the limiting class must obey the InputStream contract, handle length 0, valid offset and length, and close streams with proper ownership. If using a battle-tested bounded stream library, configure explicit thresholds and test inputs whose length equals the exact limit.

## 4. Limiting Decompressed Data as Well

An XML file may be sent in gzip or another compressed format. Limiting compressed file size is not enough because the decompressed content can be far larger.

Two limits must be applied:

1. Limit compressed bytes read from the network or file.
2. Limit decompressed bytes fed into the XML parser.

Example of stream ordering:

~~~java
InputStream compressed = openUploadStream();

InputStream limitedCompressed =
    new LimitedInputStream(compressed, MAX_COMPRESSED_BYTES);

InputStream decompressed =
    new GZIPInputStream(limitedCompressed);

InputStream limitedXml =
    new LimitedInputStream(decompressed, MAX_XML_BYTES);

Document document = builder.parse(limitedXml);
~~~

MAX_COMPRESSED_BYTES and MAX_XML_BYTES are application-defined constants per policy. Do not use the same threshold if the two layers have different characteristics.

All streams must be closed in a finally block or try-with-resources on Java 7+. If data is decompressed by middleware, set limits in that middleware and verify that the parser only receives an already-limited stream.

Do not trust client-declared size metadata. Counting actual bytes after decompression is an essential control.

## 5. Disabling DTDs and External Entities When Not Needed

XML can declare DTDs and entities. When a parser allows external entities, a document can request reading external resources, such as local files or network URLs. This risk category is commonly called XXE (XML External Entity).

If business logic does not need DTDs, the safe choice is to reject or disable DTD and external entity processing.

Commonly used SAX features:

| Feature URI | Setting | Purpose |
|---|---|---|
| http://xml.org/sax/features/external-general-entities | false | Do not expand external general entities |
| http://xml.org/sax/features/external-parameter-entities | false | Do not process external parameter entities |
| http://apache.org/xml/features/nonvalidating/load-external-dtd | false | Do not load external DTDs in Xerces parsers |
| XMLConstants.FEATURE_SECURE_PROCESSING | true | Enable JAXP secure processing mode |

The load-external-dtd feature belongs to the Xerces feature family and may depend on the provider. The two external entity features are common SAX URIs. Check support in the parser being used and fail closed if a required security setting is not accepted.

The DOM factory's setExpandEntityReferences(false) does not replace disabling external entities or DTDs. It controls how entity references are represented in the DOM, rather than being a complete barrier against XXE.

Disabling external entities does not necessarily mean rejecting all DOCTYPE declarations or all internal entities. If the business format does not allow DTDs, you can enable the DOCTYPE-rejection feature of the provider in use, such as the Xerces feature with URI http://apache.org/xml/features/disallow-doctype-decl. This is not a portable feature across every provider; check support and fail closed if policy requires rejecting DOCTYPE but the parser cannot enforce it.

## 6. Configuring DocumentBuilderFactory Securely

Core JAXP APIs exist since Java 5:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;

public final class SecureXmlFactory {

    public static DocumentBuilderFactory create()
            throws ParserConfigurationException {

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setExpandEntityReferences(false);
        factory.setXIncludeAware(false);

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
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

        return factory;
    }
}
~~~

If the provider does not support a required feature, the call can throw ParserConfigurationException or UnsupportedOperationException. Do not catch the exception and ignore it to continue parsing as if the parser were protected.

The example above is a foundational configuration. In production systems, add byte limits, JAXP external access policies on supported runtimes, parser limits, and a resolver rejecting external resources.

Do not reuse a factory or builder of unknown configuration origin from another library. Create parsers from application-controlled configurations.

## 7. Using EntityResolver to Reject External Resources

Even when external entities are disabled, you can also set an EntityResolver to reject external resource resolution:

~~~java
import java.io.IOException;
import org.xml.sax.EntityResolver;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

builder.setEntityResolver(new EntityResolver() {
    public InputSource resolveEntity(
            String publicId,
            String systemId) throws SAXException, IOException {

        throw new SAXException(
            "External XML entity is not allowed"
        );
    }
});
~~~

This resolver rejects every external entity request. If the system needs certain internal DTDs/schemas, do not allow arbitrary URLs; map allowlisted identifiers to packaged or managed local resources.

Do not return null from the resolver intending to reject. Under the SAX contract, returning null normally lets the parser handle the entity via its default mechanism. To block it, throw an exception or return controlled empty content per a specific policy.

A resolver is an additional layer of defense, not a replacement for disabling external entity features and resource limits.

## 8. Blocking External DTDs and Schemas on Java 7+

Java 7 added JAXP properties to control which protocols are allowed to access external resources:

- XMLConstants.ACCESS_EXTERNAL_DTD
- XMLConstants.ACCESS_EXTERNAL_SCHEMA
- XMLConstants.ACCESS_EXTERNAL_STYLESHEET for the corresponding stylesheet-processing APIs.

With DocumentBuilderFactory, you can forbid external DTD and schema access:

~~~java
factory.setAttribute(
    XMLConstants.ACCESS_EXTERNAL_DTD,
    ""
);

factory.setAttribute(
    XMLConstants.ACCESS_EXTERNAL_SCHEMA,
    ""
);
~~~

An empty string means no external protocols are allowed. If the application needs access to specific resources, use a controlled resolver and allowlist rather than opening all protocols.

These properties do not exist in Java 5. When targeting Java 5 or older runtimes, use SAX features, EntityResolver, and provider-appropriate parser configurations. On Java 7+, if a required property is unsupported, treat it as a configuration error and do not proceed with processing untrusted XML.

Do not confuse ACCESS_EXTERNAL_SCHEMA with completely disabling validation. The application can still validate against schemas supplied locally and trusted.

## 9. Limiting Entity Expansion and Parser Structure on Modern JDKs

Modern JDKs provide JAXP properties to limit certain resource-intensive operations. Common property names:

| Property | Purpose |
|---|---|
| jdk.xml.entityExpansionLimit | Limit number of entity expansions |
| jdk.xml.totalEntitySizeLimit | Limit total entity size |
| jdk.xml.maxGeneralEntitySizeLimit | Limit size of a single general entity |
| jdk.xml.maxParameterEntitySizeLimit | Limit size of a parameter entity |
| jdk.xml.maxElementDepth | Limit element depth |
| jdk.xml.elementAttributeLimit | Limit number of attributes on an element |
| jdk.xml.maxXMLNameLimit | Limit XML name length |
| jdk.xml.entityReplacementLimit | Limit number of nodes created by entity replacement |

These properties belong to the JAXP protection mechanism of modern JDKs; do not assume every Java 5 version or third-party provider supports the same names and defaults. Consult the documentation of the deployed JDK/provider.

They can be configured at JVM startup via system properties or a JAXP configuration file supported by the runtime. Illustrative example:

~~~text
-Djdk.xml.entityExpansionLimit=1000
-Djdk.xml.totalEntitySizeLimit=1000000
-Djdk.xml.maxElementDepth=64
-Djdk.xml.elementAttributeLimit=100
~~~

The values in the example only illustrate how to configure them. Choose thresholds suited to valid data and test before deployment. Do not set thresholds so low that valid documents are rejected, nor so high that protection becomes ineffective.

JVM-wide configuration can affect multiple libraries in the same process. If an application has multiple distinct XML workloads, align budgets or isolate workloads with different requirements.

## 10. Limiting Depth, Element Count, and Text Size

Entity limits do not replace structural limits. XML can use no DTD at all and still contain millions of elements or a very deeply nested element.

Limits an application should consider:

- Maximum element depth.
- Maximum element count.
- Maximum attributes per element and total attributes.
- Maximum text characters for a single node and the entire document.
- Maximum namespace declarations.
- Maximum result nodes accepted by business logic.

DOM typically creates objects for each element, attribute, text node, and parent/child relationship. Therefore, the actual object count can be much larger than the input byte size.

If you only need to read and process records one by one, use a streaming parser and stop immediately when limits are exceeded. If using DOM, input byte limits must be chosen low enough relative to heap size and concurrent request count.

Do not wait until DOM parsing finishes and only then count nodes to decide whether a document is too large. By then, the memory cost has already been incurred.

## 11. DOM, SAX, and StAX: Choosing the Appropriate Model

| Model | Processing approach | Resource characteristics |
|---|---|---|
| DOM | Loads the entire document as an object tree | Easy to query and use with XPath, but consumes large memory |
| SAX | Parser emits events sequentially | No need to hold the entire tree; application manages state itself |
| StAX | Application pulls events in a pull style | Streaming, application actively controls reading progress |

DOM fits when documents are small and need repeated querying or tree manipulation. SAX/StAX fits when data is large, needs sequential processing, and you want to control record count or depth right during parsing.

SAX is in Java SE and remains a standard API. StAX was introduced into Java SE in Java 6, not Java 5. If targeting a Java 5 runtime, SAX can be used for streaming; on modern runtimes, StAX is a common pull-based choice.

Do not choose DOM solely because you want to use XPath. You can keep XML small, or use SAX/StAX to validate/preprocess data before building a DOM for the accepted portion of the document.

## 12. Structural Limits in a SAX Handler

SAX lets you count depth, element count, and text volume as the parser emits events:

~~~java
import org.xml.sax.Attributes;
import org.xml.sax.SAXException;
import org.xml.sax.helpers.DefaultHandler;

public final class XmlLimitHandler extends DefaultHandler {

    private final int maxDepth;
    private final long maxElements;
    private final long maxTextCharacters;
    private final long maxAttributeCharacters;

    private int depth;
    private long elements;
    private long textCharacters;
    private long attributeCharacters;

    public XmlLimitHandler(
            int maxDepth,
            long maxElements,
            long maxTextCharacters,
            long maxAttributeCharacters) {

        this.maxDepth = maxDepth;
        this.maxElements = maxElements;
        this.maxTextCharacters = maxTextCharacters;
        this.maxAttributeCharacters = maxAttributeCharacters;
    }

    public void startElement(
            String uri,
            String localName,
            String qName,
            Attributes attributes) throws SAXException {

        depth++;
        elements++;

        if (depth > maxDepth) {
            throw new SAXException("XML vượt giới hạn depth");
        }

        if (elements > maxElements) {
            throw new SAXException("XML có quá nhiều element");
        }

        if (attributes.getLength() > 100) {
            throw new SAXException("Element có quá nhiều attribute");
        }

        for (int i = 0; i < attributes.getLength(); i++) {
            attributeCharacters += attributes.getValue(i).length();

            if (attributeCharacters > maxAttributeCharacters) {
                throw new SAXException(
                    "XML vượt giới hạn ký tự attribute"
                );
            }
        }
    }

    public void endElement(
            String uri,
            String localName,
            String qName) {

        depth--;
    }

    public void characters(char[] ch, int start, int length)
            throws SAXException {

        textCharacters += length;

        if (textCharacters > maxTextCharacters) {
            throw new SAXException("XML vượt giới hạn text");
        }
    }

    public void ignorableWhitespace(char[] ch, int start, int length)
            throws SAXException {

        characters(ch, start, length);
    }
}
~~~

This handler counts elements and text during parsing. The threshold of 100 attributes is only an example; it should be made configurable if different document types vary in scale.

characters() can be invoked multiple times for the same text node. Therefore, accumulate length rather than assuming one callback corresponds to one complete node.

This example does not yet count comments or processing instructions. If those components also need limits, use appropriate callbacks/extensions such as LexicalHandler and count them toward the budget. Parser-level byte/entity/depth limits still need to be configured separately.

## 13. Configuring a SAX Parser Securely

You can create a SAX parser with secure processing enabled and external entities disabled:

~~~java
SAXParserFactory factory = SAXParserFactory.newInstance();

factory.setNamespaceAware(true);
factory.setXIncludeAware(false);

factory.setFeature(
    XMLConstants.FEATURE_SECURE_PROCESSING,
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

XMLReader reader = factory.newSAXParser().getXMLReader();

reader.setEntityResolver(new EntityResolver() {
    public InputSource resolveEntity(
            String publicId,
            String systemId) throws SAXException, IOException {

        throw new SAXException("External entity is disabled");
    }
});

reader.setContentHandler(new XmlLimitHandler(
    64,
    100000,
    2000000L,
    500000L
));

reader.parse(new InputSource(limitedInput));
~~~

The example uses the corresponding standard imports such as SAXParserFactory, XMLReader, EntityResolver, InputSource, and XMLConstants.

If setFeature() or setXIncludeAware() is not supported by the provider, handle it as a configuration error. Do not ignore it and continue parsing as if the limits were active.

The depth, element, and text numbers in the example are merely illustrative thresholds. Choose them according to actual data formats and the service's resource budget.

## 14. StAX and Streaming Limits in Java 6+

StAX lets applications read XML via pull events. You can disable DTDs and external entities on XMLInputFactory:

~~~java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLResolver;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

XMLInputFactory factory = XMLInputFactory.newInstance();

factory.setProperty(
    XMLInputFactory.SUPPORT_DTD,
    Boolean.FALSE
);

factory.setProperty(
    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
    Boolean.FALSE
);

factory.setXMLResolver(new XMLResolver() {
    public Object resolveEntity(
            String publicID,
            String systemID,
            String baseURI,
            String namespace) throws XMLStreamException {

        throw new XMLStreamException("External entity is disabled");
    }
});

XMLStreamReader reader = factory.createXMLStreamReader(limitedInput);
~~~

These constants belong to StAX, available since Java 6. Do not use this snippet when compiling and running on Java 5.

When iterating events, the application can count depth and element count:

~~~java
int depth = 0;
long elementCount = 0L;
long textCharacters = 0L;
long attributeCharacters = 0L;

try {
    while (reader.hasNext()) {
        int event = reader.next();

        if (event == XMLStreamConstants.START_ELEMENT) {
            depth++;
            elementCount++;

            if (depth > MAX_DEPTH || elementCount > MAX_ELEMENTS) {
                throw new XMLStreamException("XML vượt giới hạn cấu trúc");
            }

            if (reader.getAttributeCount() > MAX_ATTRIBUTES_PER_ELEMENT) {
                throw new XMLStreamException("Quá nhiều attribute");
            }

            for (int i = 0; i < reader.getAttributeCount(); i++) {
                attributeCharacters += reader.getAttributeValue(i).length();
            }

            if (attributeCharacters > MAX_ATTRIBUTE_CHARACTERS) {
                throw new XMLStreamException(
                    "XML vượt giới hạn ký tự attribute"
                );
            }

            if (reader.getNamespaceCount() > MAX_NAMESPACES_PER_ELEMENT) {
                throw new XMLStreamException(
                    "Quá nhiều namespace declaration"
                );
            }
        } else if (event == XMLStreamConstants.END_ELEMENT) {
            depth--;
        } else if (event == XMLStreamConstants.CHARACTERS
                || event == XMLStreamConstants.CDATA
                || event == XMLStreamConstants.SPACE) {
            textCharacters += reader.getTextLength();

            if (textCharacters > MAX_TEXT_CHARACTERS) {
                throw new XMLStreamException("XML vượt giới hạn text");
            }
        }
    }
} finally {
    reader.close();
}
~~~

StAX providers can differ in property support. Check required properties and fail closed if DTD/external entities cannot be disabled. Input byte limits and processing time controls are still needed.

## 15. Limiting XPath Expressions and Query Results

XPath can introduce additional cost after XML has been parsed. A complex query expression on a large document can consume CPU or return a very large NodeList.

Principles:

- Only allow application-defined or allowlisted expressions.
- Do not accept raw XPath expressions from untrusted users without dedicated sandboxing/limits.
- Limit document size before evaluating XPath.
- Choose the narrowest context node suitable for business logic.
- Use count() or BOOLEAN if only a count or existence check is needed, instead of materializing a NodeList when nodes are not needed.
- If using NODESET, check element count before converting to a collection or batch processing.
- Compile fixed expressions to avoid repeatedly parsing expressions, though do not treat compilation as a CPU limit.

Example when only checking whether records exist:

~~~java
Boolean hasRecords = (Boolean) xpath.evaluate(
    "boolean(/catalog/book)",
    document,
    XPathConstants.BOOLEAN
);
~~~

If a count is needed:

~~~java
Double count = (Double) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);
~~~

count() avoids creating a NodeList as the return result for the caller, but if the context is a DOM then the whole tree has already been loaded into memory beforehand and the engine still has to traverse matching nodes. If all nodes are needed, define a business threshold and stop processing when the threshold is exceeded. XPathConstants.NODESET does not automatically limit the number of returned nodes.

Do not use XPathConstants as a parser protection mechanism. It only selects the result type; resource limits must be applied at the reading, parsing, and evaluation layers.

## 16. Do Not Let Users Control Arbitrary XPath Expressions

If users can submit arbitrary expressions, they can request broad or complex queries beyond business intent. XPath 1.0 provides no portable timeout mechanism for a single evaluate() call.

Instead of accepting expressions directly, provide structured business filters such as document ID, status, date range, or record type. The application maps those fields to predefined expressions and passes values via XPathVariableResolver.

Example:

~~~java
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("recordId".equals(name.getLocalPart())) {
            return requestedRecordId;
        }

        return null;
    }
});

Node record = (Node) xpath.evaluate(
    "/records/record[@id = $recordId]",
    document,
    XPathConstants.NODE
);
~~~

The resolver separates data from expression syntax. It does not make a user-supplied XPath expression safe; expressions must still be controlled by the application.

If the product genuinely needs arbitrary queries, dedicated limits must be designed for expression length, allowed functions, data size, CPU time, and isolation. Do not rely on thread interruption as a guaranteed timeout for the parser or XPath provider.

## 17. Timeouts and Canceling Parse Tasks

Synchronous DOM/SAX/StAX parsing APIs do not provide a general portable timeout for an entire parse call. Thread.interrupt() also does not guarantee that every parser/provider stops immediately upon receiving an interrupt.

Therefore, multiple control layers are needed:

1. Limit bytes and structure to cap the maximum amount of work.
2. Set timeouts at the request-receiving and task-orchestration layers.
3. Use an executor with bounded threads and queue; avoid spawning unbounded threads per document.
4. If the parser or XPath may process untrusted data of high complexity, consider isolating it in a separate process/container with CPU and memory quotas.
5. On timeout, stop the task per policy, close streams, and release resources.
6. Do not assume canceling a Future means the parser has stopped consuming CPU.

An HTTP server timeout only limits client wait time; it does not automatically stop parsing work running in the background. Request cancellation must be wired to task lifecycle, with limits at the execution layer.

## 18. Schema Validation and External Resources

If the application validates XML with XSD, the parser may need to load schemas or import/include other schemas. Do not let untrusted documents dictate which schema URLs are accessed.

Principles:

- Use schemas packaged or managed by the application.
- Block external DTDs and schemas per policy.
- Configure SchemaFactory with secure processing.
- On Java 7+, configure ACCESS_EXTERNAL_DTD and ACCESS_EXTERNAL_SCHEMA appropriately.
- If using LSResourceResolver, return only resources from an allowlist.
- Limit the count, size, and complexity of loaded schemas.
- Do not enable validation merely because the document declares schemaLocation.

SchemaFactory and JAXP validation can add CPU/memory overhead. Large schemas, many imports/includes, or complex structures also need control. Even a trusted schema can cause a resource-heavy workload if it is too large or applied to huge data.

Do not fetch schemas over the network for every request. Compile/cache trusted schemas per application lifecycle, while explicitly defining update policies and thread safety of shared objects.

## 19. Failing Closed When Security Configuration Is Unsupported

A dangerous implementation bug is attempting to configure a parser securely, encountering an exception, and ignoring it:

~~~java
try {
    factory.setFeature(EXTERNAL_ENTITY_FEATURE, false);
} catch (ParserConfigurationException ignored) {
    // tiếp tục parse
}
~~~

If a required feature is unsupported, the application does not know what behaviors the parser still allows. Continuing to parse turns security configuration into unverified best-effort.

Proper handling:

- Explicitly list required features/properties.
- Verify provider support for those features at initialization.
- Halt component initialization if required security configuration fails.
- Log the provider name and unsupported feature without logging sensitive XML content.
- Test on the exact JDK/provider of the deployment environment.

Configurations may differ by Java version or provider. Use runtime-specific adapters, but every branch must have clear security criteria. Do not silently downgrade to a parser allowing external access.

## 20. Practical Example: Parsing DOM with Byte Limits and External Entity Blocking

The following example illustrates Java 5 API configuration and input byte limits:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.EntityResolver;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

public final class LimitedXmlParser {

    private static final long MAX_XML_BYTES = 2L * 1024L * 1024L;

    public static Document parse(InputStream input) throws Exception {
        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setExpandEntityReferences(false);
        factory.setXIncludeAware(false);

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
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

        DocumentBuilder builder = factory.newDocumentBuilder();

        builder.setEntityResolver(new EntityResolver() {
            public InputSource resolveEntity(
                    String publicId,
                    String systemId) throws SAXException {

                throw new SAXException("External entity is disabled");
            }
        });

        InputStream limited =
            new LimitedInputStream(input, MAX_XML_BYTES);

        return builder.parse(limited);
    }
}
~~~

The example demonstrates defense layers:

- Limiting input bytes with LimitedInputStream.
- Enabling FEATURE_SECURE_PROCESSING.
- Disabling external general and parameter entities.
- Disabling XInclude.
- Setting an EntityResolver that rejects external entities.

In production code, add appropriate parser/provider limits, feature configuration error handling, timeouts, and an explicit stream-closing policy. The example is not a universal configuration for every provider; verify required features on the target runtime and fail closed when they are unsupported.

## 21. Testing Overload Resilience

Security testing should verify both valid documents and over-budget documents. Do not only check whether the parser throws an exception; observe time, memory, bytes read, and resource release.

| Test case | Expectation |
|---|---|
| Valid XML within limits | Parses successfully |
| Body exceeding byte limit | Rejected before or during reading |
| Compressed XML whose output exceeds limit | Stopped at the decompressed stream |
| DTD/external entity | Rejected or not resolved |
| Large entity expansion | Blocked by parser configuration |
| Deeply nested elements | Stops when exceeding depth limit |
| Very many elements | Stops when exceeding element limit |
| Oversized single text node | Stops when exceeding text limit |
| Single element with too many attributes | Stops when exceeding attribute limit |
| Namespace or schema outside allowlist | Not loaded |
| XPath expression outside allowlist | Rejected before evaluate |
| XPath returning an oversized NodeList | Bounded per result policy |
| Parse timed out/canceled | Task and streams are cleaned up; no orphaned work left behind |

Test suites can use synthetic documents generated in the test environment with controlled sizes and depths. Do not use production data or external endpoints for load testing.

Measure parse time and memory under multiple concurrent requests. A limit reasonable for a single isolated request can still cause overload if the system permits too many concurrent requests at once.

## 22. Common Mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Checking only Content-Length | Misses bodies without or with inaccurate Content-Length | Count actual bytes |
| Limiting compressed file without limiting after decompression | Content expands vastly | Limit compressed and decompressed bytes |
| Enabling only secure processing | Still depends on provider and external access settings | Disable entities/DTD and configure explicit access policies |
| Calling only setExpandEntityReferences(false) | Does not fully block external entities | Configure features and resolver |
| Catching setFeature error and ignoring it | Parser may run with unsafe configuration | Fail closed |
| Using DOM for unbounded data | Heap grows sharply | Limit bytes or switch to SAX/StAX |
| Counting nodes after DOM is already built | Detected too late | Limit before parsing or via streaming |
| Setting only an HTTP timeout | Parser continues running in the background | Wire cancellation and execution limits |
| Trusting Thread.interrupt to stop the parser | Work may continue | Limit data and isolate tasks when needed |
| Allowing arbitrary schemaLocation | Network or external file access | Local schemas and allowlist resolver |
| Letting users send arbitrary XPath | Broad or CPU-heavy queries | Expression allowlist and XPath variables |
| Using NODESET without result limits | Processing too many nodes | Use BOOLEAN/NUMBER if appropriate or apply limits |
| Setting JDK properties without checking version | No effect on other providers | Verify support on deployed runtime |
| Sharing mutable parsers across requests | Races and cross-configuration | Create builder per task or manage threads explicitly |

## 23. Self-Check Exercises

### Exercise 1 — Input Limits

Why should bytes be limited before passing XML into a DOM parser?

**Answer:** DOM creates many objects from XML data, so memory can be significantly larger than input size. Limiting before parsing prevents oversized documents from exhausting the heap.

### Exercise 2 — XXE

When an application does not need DTDs, how should external general and parameter entities be handled?

**Answer:** Disable both features, reject external resolution with EntityResolver, and control external DTD access per JAXP/provider.

### Exercise 3 — Entity References

Is setExpandEntityReferences(false) enough to prevent XXE?

**Answer:** No. That is a setting for how entities are represented in the DOM, not a replacement for disabling external entities/DTDs and a resolver.

### Exercise 4 — Compressed XML

Why must decompressed data be limited?

**Answer:** Compressed data can be small yet produce huge amounts of XML after decompression. Limits are needed at both layers.

### Exercise 5 — DOM and SAX

If a large XML file needs to be processed record by record, which model is usually more memory-efficient than DOM?

**Answer:** SAX or StAX because they process via streaming without holding the entire DOM tree.

### Exercise 6 — Parser Limits

Is jdk.xml.maxElementDepth a portable property for every Java 5 parser?

**Answer:** No. This is a property of modern JDK XML processing; version and provider must be checked.

### Exercise 7 — XPath

If you only need to check whether matching nodes exist, which XPath result type avoids retrieving an entire NodeList?

**Answer:** BOOLEAN, often combined with the boolean(path) expression.

### Exercise 8 — Timeout

Why can't you just call Thread.interrupt() to guarantee stopping an XML parse?

**Answer:** Parsers/providers are not required to stop immediately when a thread is interrupted. Data limits, deadlines, cleanup, and potentially task isolation are needed.

## 24. Key Takeaways When Applying in Modern Java

**Processing untrusted XML must have a resource budget before parsing and during parsing.** Limit actual bytes, also limit decompressed data, disable DTDs/external entities when unneeded, reject external resolution, enable secure processing, and configure provider-appropriate parser limits.

DOM is convenient for XPath but holds the entire tree in memory. For large documents or sequential processing needs, choose SAX or StAX and count depth, elements, attributes, and text right during reading. If DOM is still used, set input limits low enough relative to heap and concurrency.

XPathConstants only selects the result type, not the query cost. Use application-controlled expressions, pass data via XPathVariableResolver, limit result counts, and do not let users control arbitrary expressions. Request-layer timeouts do not automatically stop parsers; explicit task and resource management is required.

Core JAXP APIs exist since Java 5; StAX exists since Java 6; external access attributes exist since Java 7; jdk.xml parser limits apply according to modern JDKs/providers. Verify required features on the actual runtime and fail closed if security configuration is unsupported.
