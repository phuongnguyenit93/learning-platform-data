# Limiting Entity Expansion and Document Size

This lesson belongs to the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** module, in the **XML context** chapter. It provides guidance on controlling resources when an application receives and parses untrusted XML. An XML document can be small on the wire yet produce huge amounts of data after the parser expands entities; it can also contain very deep nesting, excessive nodes, attributes, or long text that causes CPU, memory, and processing time to spike sharply.

Limits must be enforced inside the parser and on the incoming data stream before the application allocates large resources. The policy should cover entity expansion, input size, decoded/decompressed text size, XML structural depth and counts, parse time, and worker resources. Disabling external entities/DTDs when not needed is the foundational control; setting only a single file size threshold is not sufficient to prevent all forms of XML resource exhaustion.

## 1. Why Does XML Need Dedicated Limits?

XML is a structured format that can contain Document Type Declarations (DTDs), entities, namespaces, attributes, nested elements, and references to external resources. A parser may have to perform substantial work before the application sees the DOM tree or receives parser events.

Common risks:

- **Entity expansion:** one entity references another, causing the expanded text volume to grow exponentially or far exceed the original document size.
- **External entity resolution:** the parser accesses files or URLs declared in the XML, leading to internal resource reads, SSRF, or slow processing due to network I/O.
- **Deep nesting:** excessively deep element nesting increases memory usage, recursion overhead, or causes stack errors.
- **Excessive nodes/attributes:** a document containing too many elements, attributes, namespaces, or small nodes creates a huge number of objects in the DOM.
- **Huge text/attribute values:** a single very large text node or attribute causes the parser and business code to allocate large memory buffers.
- **Compressed XML:** a small compressed payload decompresses into massive data before the parser processes it.
- **Expensive validation/transformation:** schemas, XSLT, XPath, or business logic running over large and complex documents can consume significant CPU.

An XML document can be syntactically valid yet still exceed an endpoint's resource budget. Schema validation only checks structure and data rules; it does not automatically guarantee that a document has a safe size or complexity.

## 2. Understanding Entities and Entity Expansion

An entity is an XML mechanism that lets a name represent a string or defined content. XML provides predefined entities such as `&amp;`, `&lt;`, `&gt;`, `&quot;`, and `&apos;`. A document can also declare internal entities inside a DTD, or external entities referencing external resources.

Simple internal entity example:

~~~xml
<!DOCTYPE note [
  <!ENTITY product "Sample Product">
]>
<note>
  <title>&product;</title>
</note>
~~~

When the parser expands the entity, `&product;` is replaced with its declared content. For a single simple entity, the cost is small. However, if entities reference one another in nested chains, just a few declarations can cause the resulting character count after expansion to grow rapidly.

Conceptual illustration:

~~~text
ENTITY_A -> "a string"
ENTITY_B -> ENTITY_A + ENTITY_A
ENTITY_C -> ENTITY_B + ENTITY_B
ENTITY_D -> ENTITY_C + ENTITY_C
...
~~~

Each level can double the amount of generated data. A tiny document over the network can force the parser to generate enormous amounts of text. This is commonly referred to as an entity expansion attack, or "Billion Laughs" when the amplification factor is extreme.

Entity expansion is not even required to exhaust resources. A document with millions of small nodes, thousands of nesting levels, or a single giant text node can also overload the system. Therefore, entity limits must be paired with document size limits and structural limits.

### Two Entity Groups to Distinguish

| Group | Content Source | Primary Risk |
|---|---|---|
| Internal entity | Content declared inside the document's DTD. | Massive expansion, recursion, or complex reference chains. |
| External entity | External resource referenced via URI or path. | Unintended file/network access, SSRF, data leakage, and parse delays. |

External DTDs and external parameter entities can also cause the parser to fetch additional content. If the application does not need DTDs or external entities, disable them in the parser. Do not rely on merely inspecting URLs or blocking a few URI schemes inside XML content.

## 3. Default Safe Policy for Untrusted XML

For APIs receiving XML from users or external systems, start with a minimal baseline policy:

- Reject DTDs if the functionality does not need DTDs.
- Disable external general entities and external parameter entities.
- Prevent the parser from loading external DTDs or resolving external schemas from document-supplied URLs.
- Disable XInclude if the application does not use this feature.
- Enable secure processing and parser-supported limits.
- Enforce request byte limits before the parser and character limits after decoding.
- Limit entity expansion, depth, node/attribute counts, and individual value sizes.
- Prefer streaming parsers for large documents; avoid building a full DOM unless necessary.
- Limit time, CPU, memory, and concurrent parse tasks.

If the product strictly requires DTDs or entities, identify the exact purpose, trusted document sources, permitted declarations, and expansion budget. Do not enable DTDs globally just to support one rare file type. You can use a separate parser configuration for that special business flow, with strict resource allowlists and tight limits.

Do not strip `DOCTYPE` strings with regex to "disable" DTDs. XML has its own lexical and encoding rules; pre-parse string filtering can miss alternative representations or corrupt documents. Configure the parser itself to reject disallowed features.

## 4. Dimensions of Limits to Enforce

A complete policy must control incoming bytes, transformed content, and structures produced by the parser.

| Limit | Measurement | Purpose |
|---|---|---|
| Request body bytes | Actual bytes received from the HTTP stream. | Prevents large payloads from consuming bandwidth, buffers, and temporary storage. |
| Decompressed bytes | Bytes after gzip or other decompression. | Prevents compressed payloads from expanding excessively. |
| XML characters | Character count after decoding according to encoding. | Controls the volume of text processed by the parser. |
| Entity expansion count | Number of expansions or expanded entities, depending on parser. | Prevents excessive expansion. |
| Total entity expansion size | Total size of entity content after expansion. | Prevents amplification beyond budget. |
| Single entity size | Size of a single entity or substituted value. | Prevents an individual entity from being overly large. |
| Element depth | Maximum nesting depth. | Prevents stack/memory growth from deep nesting. |
| Element count | Total number of elements. | Bounds node count and traversal cost. |
| Attribute count/size | Number of attributes and length of each value. | Prevents elements with too many or overly large attributes. |
| Text node size | Size of each text node and total text. | Prevents huge nodes or excessive accumulated text. |
| Namespace count | Number of namespace declarations or prefixes used. | Controls metadata and complexity. |
| Parse time | Wall-clock and CPU time. | Prevents the parser from occupying workers too long. |
| Concurrent parses | Number of documents parsed concurrently. | Protects overall service memory and CPU. |

Not every parser exposes all of these limits as configuration properties. When a parser lacks a particular limit, consider a streaming parser with event counters, request limits at the gateway, quota-bounded workers, or rejecting unnecessary formats/structures. Do not assume a universal `maxDocumentSize` property exists across all libraries.

### Setting Limits Based on Resource Budgets

Practical thresholds must be grounded in business requirements and infrastructure capacity. For example, an endpoint accepting small XML metadata can have much tighter limits than a batch import endpoint. Do not apply a single default across every document type.

An illustrative policy:

| Parameter | Illustrative Threshold | Scope |
|---|---:|---|
| MAX_REQUEST_BYTES | 2 MiB | HTTP body before parsing. |
| MAX_DECOMPRESSED_BYTES | 4 MiB | Payload after decompression. |
| MAX_XML_CHARACTERS | 2,000,000 | XML characters after decoding. |
| MAX_ELEMENT_DEPTH | 64 | Maximum element depth. |
| MAX_ELEMENTS | 50,000 | Total number of elements. |
| MAX_ATTRIBUTES_PER_ELEMENT | 32 | Number of attributes per element. |
| MAX_ATTRIBUTE_CHARS | 8,192 | Length of a single attribute value. |
| MAX_TOTAL_TEXT_CHARS | 1,000,000 | Total text content. |
| MAX_ENTITY_EXPANSIONS | 0 when DTD is prohibited | Entity expansion not permitted. |
| MAX_PARSE_SECONDS | 5 seconds | Processing time inside worker. |

These figures are only examples illustrating how to express a policy. Measure typical valid documents, peak traffic, parser memory consumption, and business needs before choosing production thresholds. Thresholds should be centrally configured, specify units clearly, and be tested at boundary values.

## 5. Byte Limits Before Parsing

Enforce limits at both the reverse proxy/API gateway and the application. The gateway can reject oversized request bodies before they reach the application; the application must still count actual received bytes itself so it does not rely solely on proxy configuration.

Do not trust `Content-Length` alone. The header may be missing, inaccurate, or the request may use chunked transfer encoding. Count bytes directly in the stream and abort immediately when the threshold is exceeded.

Pseudocode:

~~~js
async function readXmlBody(stream, maxBytes) {
  const chunks = [];
  let totalBytes = 0;

  for await (const chunk of stream) {
    totalBytes += chunk.byteLength;

    if (totalBytes > maxBytes) {
      throw new Error("XML_REQUEST_TOO_LARGE");
    }

    chunks.push(chunk);
  }

  return concatenateBytes(chunks, totalBytes);
}
~~~

This example only illustrates byte counting. For large documents, avoid accumulating all chunks in RAM; pass the stream directly to the parser or a quota-bounded temporary area. If the parser supports incremental input, check limits while reading. If buffering the entire document is necessary, the memory budget must account for the buffer, data copies, DOM objects, and downstream processing steps.

### Encoding and Character Count

Byte count and character count are two different quantities. One Unicode character can occupy multiple bytes in UTF-8. A parser may also receive encoding declared inside the XML or specified by the transport layer. Specify accepted encodings, handle BOMs properly, and reject invalid byte sequences per the contract.

Byte limits should be checked before or during decoding. Character limits apply after decoding according to the encoding. Do not count a programming language's code units and assume that always equals Unicode code points or display characters; choose units aligned with parser limits and interfaces.

## 6. Limits on Decompressed Data

If an endpoint accepts compressed XML, check both the compressed input size and the decompressed output size. Limiting only the compressed file size does not stop a small payload from expanding into a massive XML document.

The workflow should include:

1. Limit compressed body bytes while receiving.
2. Decompress as a stream, counting output bytes and aborting when exceeding `MAX_DECOMPRESSED_BYTES`.
3. Limit compression layers or reject nested compression formats unless required by business logic.
4. Pass the decompressed stream to the XML parser with its own XML limits.
5. Apply timeouts and quotas to both decompression and parsing.

Do not decompress entirely into memory before checking size. Count output bytes continuously during decompression. If multiple compression layers exist, apply the total budget across all layers; do not reset the limit at each layer.

## 7. Limiting Entity Expansion and External Entities

### When DTDs Are Not Needed

Configure the parser to reject DTDs and not resolve external entities. This is the simplest and safest option for most XML APIs that only need element and attribute data.

When DTDs are forbidden, custom entity expansions declared in DTDs are also disallowed. Standard predefined XML entities and character references are still handled by the parser according to format rules.

### When Entities Must Be Supported

If business requirements genuinely need DTDs or entities, enforce limits at multiple layers:

- Allow DTDs or entities only from controlled, trusted sources.
- Disable external general/parameter entities if external access is unnecessary.
- Limit expansion count, total expanded size, and single entity size.
- Limit reference depth or detect entity cycles according to parser capabilities.
- Reject expansions exceeding the budget before generating large content.
- Prevent the parser from accessing the filesystem or network outside permitted resources.
- Log the type of limit exceeded without storing the entire document.

Do not set only an expansion count threshold. A single entity can hold a huge string; conversely, many small entities can accumulate into excessive total data. Limit both count and size.

### External Entities Are a Network and Filesystem Boundary

If a parser can resolve external URIs, XML is no longer just passive data. It can instruct the parser to read local files or access URLs. This creates XXE and SSRF risks. Disable the default resolver, reject external resources, or supply a resolver that reads only from a fixed, verified, quota-bounded resource repository.

Never let the document determine schema, DTD, or entity resolver URLs. If schema validation requires external resources, load trusted schemas from application configuration and use a closed resolver that cannot make arbitrary network connections.

## 8. Limiting Document Structure

Document size limits must accompany structural limits because a DOM carries much higher memory overhead than raw XML bytes. A document with many small nodes can allocate a huge number of objects and references in memory.

Controls to consider:

- **Element depth:** maximum tree depth.
- **Element count:** total number of elements.
- **Attributes per element:** number of attributes on each element.
- **Attribute value length:** maximum length of a single value.
- **Total attribute characters:** total character count across attributes.
- **Text node length:** maximum length of a single text node.
- **Total text characters:** total text after entity expansion.
- **Namespace declarations:** count and length of prefixes/URIs.
- **Comment/processing instruction count:** if unused by the application, limit or ignore them in the parser.
- **Name length:** limit element/attribute name length if supported by the parser.

Depth limits must be enforced as the parser descends the tree, before the application recursively traverses the DOM. Element/attribute/text limits should be counted as parser events arrive or through parser-level limits. If you only inspect the DOM after parsing finishes, most of the memory has already been allocated.

Do not substitute a node count limit for a depth limit, or vice versa. A document with few nodes but extreme nesting depth can cause stack errors; a flat document with millions of nodes can exhaust heap memory even at low depth.

## 9. DOM Parsers vs. Streaming Parsers

A DOM parser builds the document tree in memory. This is convenient when querying multiple locations or modifying the document, but it can allocate many objects and keep the entire content in RAM.

Streaming parsers such as SAX, StAX, or `XmlReader` emit events as reading progresses. The application can process each element and discard old data, reducing the need to keep the whole document in memory. However, streaming parsers are not automatically safe without limits:

- Total bytes/characters can still be excessive.
- Event/node counts can still be too high.
- A single text node or attribute can still be huge.
- Entity expansion or external resources still need to be disabled/limited.
- Application handlers might accumulate every record into a collection, defeating streaming benefits.
- CPU can still be exhausted by schema validation or per-event processing logic.

Choose DOM when documents are small, strictly bounded, and random access is genuinely needed. Choose streaming when data may be large or sequential processing suffices. Regardless of parser type, apply parser settings and resource limits from the start.

## 10. Java Configuration Example

With Java JAXP, configure `DocumentBuilderFactory` to enable secure processing, reject DOCTYPE, and block external access. The following example illustrates a DOM configuration for XML that does not need DTDs:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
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
factory.setFeature(
    "http://apache.org/xml/features/nonvalidating/load-external-dtd",
    false
);

factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

DocumentBuilder builder = factory.newDocumentBuilder();
builder.setEntityResolver((publicId, systemId) -> {
    throw new org.xml.sax.SAXException("External entities are disabled");
});
~~~

Supported feature URIs and attributes depend on the parser implementation. If a critical security setting is not supported, the application should fail startup or reject parsing; never swallow the exception and continue with a default parser. `setExpandEntityReferences(false)` should not be treated as a standalone control to block XXE/entity expansion. Keep DTD/external access settings closed and test with the actual parser in the deployment environment.

JAXP also provides implementation-specific limits for entity expansion, single entity size, total entity size, and element depth. You can configure the corresponding JAXP properties for your runtime version, such as the `jdk.xml.*` property group or equivalent parser properties. Names, configuration mechanisms, and defaults can vary; verify the documentation of your deployed JDK and parser. Do not treat an optional system property as a replacement for application-level request body and structural limits.

## 11. .NET XmlReader Configuration Example

In .NET, use `XmlReaderSettings` with DTD prohibited, resolver disabled, and character limits configured. Example:

~~~csharp
using System.Xml;

var settings = new XmlReaderSettings
{
    DtdProcessing = DtdProcessing.Prohibit,
    XmlResolver = null,
    MaxCharactersInDocument = 2_000_000,
    MaxCharactersFromEntities = 10_000,
    CheckCharacters = true
};

using var reader = XmlReader.Create(inputStream, settings);

while (reader.Read())
{
    // Process each node; do not accumulate unbounded data in memory.
}
~~~

`MaxCharactersInDocument` limits the number of document characters processed by the parser; `MaxCharactersFromEntities` limits characters originating from entity expansion. When DTDs are prohibited, custom entities in DTDs are not processed. `XmlResolver = null` prevents the resolver from accessing external resources. Also enforce stream byte limits before the parser, timeouts, depth/node limits in streaming logic, and worker quotas.

Do not raise `MaxCharactersInDocument` merely to make an abnormally large file parse. If business requirements legitimately need large documents, design a dedicated import endpoint with streaming, quotas, and concurrency controls instead of widening thresholds for all requests.

## 12. Schema Validation, XSLT, and XPath Also Need Limits

A document may be small, yet validating or transforming it can still be resource-intensive. Schemas and stylesheets are also inputs that must be trusted and managed.

- Use only application-managed schemas/XSLT; never load arbitrary schemas or stylesheets from URLs inside XML.
- Disable external DTD/schema access and unnecessary resolvers.
- Enforce time and memory limits for validation/transformation.
- Avoid user-supplied XPath expressions unless sandboxed, allowlisted, and execution-bounded.
- Never run XSLT with file/network access or arbitrary extension functions on untrusted documents.
- Cache compiled and verified schemas instead of recompiling from untrusted sources on every request.
- Enforce concurrency limits on validation/transformation tasks.

If an endpoint only needs to extract a few fields, consider a streaming parser rather than building a DOM, running full schema validation, and evaluating complex XPath expressions. Match the processing level to actual business requirements.

## 13. Handling Limit Exceedances

When any limit is exceeded, stop parsing and reject the entire document according to the API contract. Do not continue processing a partial document as though it were valid.

The procedure should include:

1. Stop reading the stream or abort the parser immediately upon detecting a threshold breach.
2. Close streams, readers, and parsers per API guidelines; cancel tasks if necessary.
3. Delete temporary files or free buffers; do not enqueue incomplete documents for downstream processing.
4. Release allocated quotas/reservations and update job state.
5. Return a structured error, such as `413 Payload Too Large` for oversized request bodies or a business error code for entity/depth/node limits.
6. Log reason codes such as `XML_ENTITY_LIMIT`, `XML_DEPTH_LIMIT`, or `XML_DOCUMENT_TOO_LARGE`.
7. Never write full XML payloads, secrets, entity contents, or personal data to logs.

Do not expose parser configuration details or internal resource paths to the client. External messages can be generic; internal logs should record the limit code, request ID, observed metrics, and parser version.

If the parser times out or a worker is canceled, verify that resources have been released. If processing in batches, clearly define whether the batch is atomic or each record is independent; prevent a rejected document from leaving partially committed records unintentionally.

## 14. Testing Entity Expansion and Document Size Limits

Tests must run against the exact parser, runtime version, and production configuration. A test that only checks regexes or raw input strings does not prove that the parser enforces limits.

### Entity Tests

- Valid document with no DTD and only standard predefined entities.
- Document with `DOCTYPE` when policy forbids DTDs; parser must reject it.
- Simple internal entity if the use case permits it; verify expansion limits.
- Nested entity reference chains; verify the parser stops before exceeding the budget.
- External general entities and external parameter entities; verify no file or network access occurs.
- External DTD and schema URIs; verify the resolver does not access external resources.
- Invalid entities, nonexistent references, or recursive declarations; verify errors are handled safely.

### Size and Structure Tests

- Body just below, equal to, and exceeding `MAX_REQUEST_BYTES`.
- Small compressed payload whose decompressed output exceeds the threshold.
- XML just below, equal to, and exceeding character limits.
- Element depth at the threshold and one level deeper.
- Total elements/nodes, attribute counts, and total text at and above thresholds.
- A single very long attribute or text node.
- Many namespace declarations, comments, or processing instructions if processed by the parser.
- Valid UTF-8 encoding, BOM, supported encodings, and malformed byte sequences.
- Flat documents with many nodes versus documents with few nodes but deep nesting.

### Operational Tests

- Multiple concurrent parse requests to verify concurrency limits.
- Slow-trickle requests or mid-stream disconnects.
- Parser timeouts or worker cancellations.
- Slow schema validation/XSLT or blocked external schema sources.
- Cleanup of temporary files, buffers, quotas, and queues after errors.
- Logs contain only necessary metadata, with no raw XML or sensitive data.

Each test should verify both functional outcome and resource usage: parse duration, heap/RAM, CPU, processed node counts, and cleanup state. Set test timeouts so regressions do not hang the CI pipeline.

## 15. Observability and Operations

Track metrics by endpoint and parser type:

- XML requests received, rejected, and parsed successfully.
- Rejections broken down by limit type: bytes, entity, depth, nodes, text, and timeout.
- Median and high-percentile body sizes and decompressed sizes.
- Parse and validation latencies.
- Heap/RAM usage, CPU, and concurrent active parsers.
- Blocked external resource resolution attempts.
- Canceled tasks, timeouts, or failed cleanups.

Logs should include parser implementation/version, policy configuration version, request ID, anonymized/minimized tenant/principal identifier, error code, and limit metrics. Avoid logging raw XML contents or URIs that may contain tokens/secrets. If samples must be stored for investigation, enforce redaction, access controls, and retention policies.

When upgrading the JDK, .NET runtime, or XML parser, re-run the limit test suite because defaults and security behaviors can change. Configuration must be verified in the actual startup environment; an unsupported feature must never silently weaken protections.

## 16. Common Mistakes

- **Only limiting file size:** entity expansion or high node counts can incur costs far exceeding the input size.
- **Only disabling external entities:** internal entity expansion still must be prohibited or bounded if DTDs are supported.
- **Only limiting entity count:** a single large entity or total expansion volume can still exceed the budget.
- **Checking limits only after building the DOM:** memory has already been consumed before the application counts nodes/depth.
- **Trusting `Content-Length`:** actual received stream bytes can differ or the header may be absent.
- **Limiting compressed bytes while forgetting decompressed bytes:** compressed payloads can expand dramatically.
- **Using streaming while accumulating all nodes into a collection:** the application recreates the exact memory issue streaming was meant to solve.
- **Using regex to strip `DOCTYPE`:** text filtering does not replace proper parser configuration.
- **Ignoring parser configuration errors:** the application falls back to unsafe defaults when a protection feature is unsupported.
- **Assuming schema validation acts as a resource limit:** validation and transformation can also exhaust CPU/memory.
- **Failing to clean up when the parser errors:** temporary files, quotas, and workers may remain leaked.
- **Logging raw XML for debugging:** logs can become a vector for leaking sensitive data or injecting harmful content into observability systems.

## 17. Implementation Checklist

- [ ] Identified all XML inputs accepted and which parser handles each type.
- [ ] DTDs, external general entities, external parameter entities, and external resources are disabled if not needed.
- [ ] If entity support is mandatory, count, per-entity size, and total expansion limits are enforced.
- [ ] Request body byte limit is enforced and actual bytes received from the stream are counted.
- [ ] Decompressed byte limit is enforced if endpoints accept compressed payloads.
- [ ] Character/document size limits are configured in the parser.
- [ ] Limits are enforced for element depth, element count, attribute count/size, text size, and namespaces.
- [ ] Parser is configured with secure processing; unsupported critical features fail safely.
- [ ] External DTD/schema/XInclude and network/file resolvers are blocked or restricted to trusted sources.
- [ ] DOM is used only for small, bounded documents; large documents are processed via streaming.
- [ ] Schema validation, XPath, and XSLT have resource limits and trusted input sources.
- [ ] Timeouts, CPU/memory budgets, concurrency limits, and queue quotas are in place.
- [ ] When thresholds are exceeded, the parser stops, streams close, and temporary files/quotas are cleaned up.
- [ ] Tests cover below-threshold, at-threshold, over-threshold, entity expansion, deep nesting, and compressed payloads.
- [ ] Logs and metrics record rejection reasons and necessary counts without raw XML or secrets.

## 18. Conclusion

Limiting entity expansion and document size is a mandatory resource control when processing untrusted XML. Disable DTDs and external entities if not required; if entities must be supported, limit both expansion count and total expanded size. At the same time, control actual received bytes, decompressed data, character counts, depth, nodes, attributes, text, execution time, and concurrency directly in the parser and stream. DOM is convenient for small, bounded documents; streaming is better suited for large documents but still requires counters and quotas. When thresholds are exceeded, stop parsing, clean up resources, and return a clear error.
