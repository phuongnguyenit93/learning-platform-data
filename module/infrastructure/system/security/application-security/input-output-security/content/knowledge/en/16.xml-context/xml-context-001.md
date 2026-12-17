# Parsing XML with Secure Configuration

XML is a structured format, but an XML document contains more than just tags and text. It can declare entities, reference external resources, or use DTD, XInclude, or schemas to instruct the parser to load additional content. If a parser handles these features with overly permissive defaults, an XML request can cause the application to read local files, send requests to internal networks, or consume excessive CPU and memory.

Therefore, when receiving XML from users, partners, webhooks, SOAP, or file uploads, the application must configure the parser according to a deny-by-default principle. Disable DTDs and external entities if the functionality does not require them; prevent the parser from accessing the network or filesystem; limit size, depth, and processing cost; and validate the business structure after parsing. Successful parsing only means the document is syntactically valid according to the parser—it does not mean the content is trustworthy.

## 1. Risks of Insecure XML Parsing

### XXE: XML External Entity

XML External Entity (XXE) occurs when a parser processes external entity declarations and retrieves the referenced resource. That resource can be a file on the server or a network URL. If an application parses untrusted XML with external entities enabled, an attacker can cause the server to read out-of-scope data or send requests to services the user cannot access directly.

Example illustrating an XML structure with an external entity:

~~~xml
<!DOCTYPE profile [
  <!ENTITY external SYSTEM "file:///path/to/sensitive-file">
]>
<profile>
  <name>&external;</name>
</profile>
~~~

If the parser allows and resolves this entity, the resource content may be included in the XML tree or in a parse error. Depending on the parser and how the application returns results, the data may be exposed via responses, logs, or error channels.

XXE can also lead to SSRF. Instead of reading a file, an entity can point to an internal HTTP address, an administrative service, or a metadata endpoint. Simply blocking a few schemes or hostnames in XML content is not enough; the parser itself must be prevented from fetching external resources.

### Entity Expansion and XML Bombs

A DTD can define entities that reference other entities. A small document can produce a massive amount of text when the parser expands repeated or deeply nested references. This attack pattern is commonly called entity expansion or Billion Laughs.

Consequences may include:

- High CPU usage as the parser expands and processes a large number of references.
- Rapid memory growth as the XML tree or resulting strings expand.
- Workers, threads, or requests being held for a long time, degrading availability for legitimate users.
- Many small concurrent requests exhausting resources across the entire service.

Disabling external entities does not automatically resolve all forms of internal entity expansion. If DTDs are not needed, forbid DTDs completely. If the business logic strictly requires partial DTD support, limit entity expansion and size according to parser capabilities, and test against the actual configuration.

### Other Resource Loading Mechanisms

Besides external entities, some XML libraries or pipelines can load resources via:

- **XInclude:** inserting content from another document by URI reference.
- **External DTD or parameter entities:** loading definitions from external resources.
- **Schema resolution:** loading XSDs via `schemaLocation`, `import`, or `include`.
- **XSLT:** stylesheets can read other documents or resources depending on the processor and configuration.
- **XML catalogs or custom resolvers:** mapping URIs to files or other data sources.

Disabling a single external entity flag does not guarantee all of the above features are disabled. Check subsequent post-parse steps—such as invoking XInclude, validating schemas, or running XSLT transforms—and configure resolvers for each component.

## 2. Principles of Secure Parser Configuration

A secure configuration typically includes the following decisions:

| Control | Recommended Setting When Advanced XML Features Are Not Needed | Purpose |
|---|---|---|
| DTD | Reject `DOCTYPE` | Eliminates the source of entity declarations and external DTDs |
| External general entities | Disable | Prevents resolving entities pointing to files or URLs |
| External parameter entities | Disable | Prevents DTDs from loading external parameter entities |
| External DTD loading | Disable | Prevents loading DTDs via `SYSTEM` or `PUBLIC` identifiers |
| XInclude | Do not enable or invoke XInclude processing | Prevents inserting external documents |
| Schema resolution | Use only trusted schemas packaged or preconfigured | Avoids loading XSDs from document-controlled URLs |
| External access | Block file and network access by the parser/transformer | Creates an isolation boundary independent of XML content |
| Secure processing | Enable if supported by the parser | Applies library-level secure processing limits |
| Resource limits | Limit bytes, depth, node count, text, and time | Mitigates DoS via large or complex documents |

Apply configuration before parsing any bytes. Do not parse first and then inspect whether the document contains `DOCTYPE` or entities, because the parser may have already fetched resources or consumed excessive resources during parsing.

If a library does not support a mandatory protection feature or its configuration cannot be verified, fail closed: reject processing or switch to another parser with explicit controls. Never silently ignore configuration errors and continue parsing.

## 3. Resource Limits and Content Validation

A secure parser still needs size limits. An XML document without DTDs or external entities can still contain millions of nodes, very long text nodes, deep nesting, or excessive attributes.

Set appropriate limits for:

- Total bytes of the XML request or file before parsing.
- Number of nodes, elements, attributes, and nesting depth.
- Length of text nodes, attribute values, and element names if supported by the library.
- Parse time, CPU, memory, and number of concurrent parse requests.
- Size of schemas, stylesheets, or referenced documents if business requirements permit those sources.

Count input bytes while receiving the stream; do not only measure string length after decoding. For uploads, store in an isolated area, apply quotas, and proceed to further processing only after passing the limits. If the framework buffers the entire body before calling the XML parser, limits must be enforced at the HTTP server or stream-reading middleware.

After parsing, validate against the business schema: expected root element, namespace, required fields, data types, element counts, lengths, and cross-field relationships. Do not trust data solely because the parser built a DOM. If using XSD, load schemas from a trusted source managed by the application and block documents from specifying schema URLs themselves.

## 4. Java Example: DOM Parser

For Java DOM, configure `DocumentBuilderFactory` before creating the builder. The example below forbids DTDs, disables external entities, disables XInclude, and blocks external DTD/schema access:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;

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
builder.setEntityResolver((publicId, systemId) ->
    new org.xml.sax.InputSource(new java.io.StringReader("")));

try (InputStream input = requestBodyStream) {
    var document = builder.parse(input);
    // Continue validating root, namespace, and business schema.
}
~~~

These features and attributes depend on the parser provider. A provider that does not support a setting may throw an exception. For untrusted XML, do not catch the exception and fall back to a default factory; reject the request or use a provider that supports the required configuration.

`setExpandEntityReferences(false)` is not a standalone control and does not replace forbidding DTDs or disabling external entities. The entity resolver in the example acts as an additional defense layer; do not allow a resolver to arbitrarily fetch URIs. Test the configuration against the actual parser provider in the deployment environment.

## 5. Java Example: StAX Streaming Parser

StAX is suitable when processing XML as a stream without building a full DOM. However, streaming does not automatically mean safe; DTDs and external entities must still be disabled:

~~~java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
    "javax.xml.stream.isSupportingExternalEntities", false);
factory.setXMLResolver((publicID, systemID, baseURI, namespace) -> {
    throw new XMLStreamException("External XML resource is disabled");
});

try (InputStream input = requestBodyStream) {
    var reader = factory.createXMLStreamReader(input);
    // Read events from the stream and enforce depth/node/text limits.
}
~~~

If the provider does not support a required property, treat it as a configuration error and do not parse with default settings. When writing a StAX loop manually, track element depth, total events, text length, and processing time. Streaming reduces the need to hold the entire XML tree in memory, but it does not replace total byte or complexity limits.

## 6. Python Example: Choosing a Safe Parser

For untrusted XML in Python, you can use `defusedxml` to block common dangerous constructs:

~~~python
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

def parse_untrusted_xml(xml_bytes):
    if len(xml_bytes) > 1_000_000:
        raise ValueError("XML document is too large")

    try:
        root = ElementTree.fromstring(
            xml_bytes,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (DefusedXmlException, ElementTree.ParseError) as exc:
        raise ValueError("Invalid or unsafe XML") from exc

    if root.tag != "{urn:example:profile}profile":
        raise ValueError("Unexpected XML root element")

    return root
~~~

The example assumes the application has `defusedxml` installed and kept up to date. Checking `len(xml_bytes)` only bounds bytes if the input is already `bytes`; when receiving a stream, count bytes while reading instead of buffering without bounds. After parsing, continue enforcing node count, depth, and field size limits according to the business schema.

If using `lxml`, configure the parser explicitly rather than relying on defaults:

~~~python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
    recover=False,
)

root = etree.fromstring(xml_bytes, parser=parser)
~~~

Do not enable `huge_tree` for untrusted input because this option relaxes several protective limits. `no_network=True` does not replace disabling entity resolution and DTD loading. Do not call `tree.xinclude()` on untrusted documents unless there is a dedicated policy for included resources.

## 7. .NET Example: XmlReaderSettings

In .NET, use `XmlReader` with DTDs prohibited, a null resolver, and character limits:

~~~csharp
var settings = new XmlReaderSettings
{
    DtdProcessing = DtdProcessing.Prohibit,
    XmlResolver = null,
    MaxCharactersInDocument = 1_000_000,
    MaxCharactersFromEntities = 10_000
};

using var reader = XmlReader.Create(inputStream, settings);
var document = new XmlDocument
{
    XmlResolver = null
};
document.Load(reader);
~~~

`DtdProcessing.Prohibit` causes documents containing a DTD to be rejected; `XmlResolver = null` prevents the resolver from loading external resources. Character limits provide an additional layer for the document and entities. Tune values according to the API contract, while also enforcing byte limits at the HTTP or file layer before creating the reader.

## 8. Schema Validation, XInclude, and XSLT

XSD validation can be useful for verifying structure, but schemas can also reference other schemas via `include` or `import`. Do not let an XML document decide where the server fetches schemas from. Configure the schema resolver to read only from a trusted set of schemas packaged with the application or from a controlled internal repository.

XInclude is a separate processing step; if not needed, do not enable or invoke XInclude processing APIs. If business logic requires includes, allow resources only from a fixed set of sources, validate paths after canonicalization, and disallow arbitrary URIs.

XSLT also requires its own policy. Depending on the processor, stylesheets may read files, fetch URLs, or call extension functions. Never run user-supplied stylesheets with application privileges. When transformation is needed, use trusted stylesheets, enable secure processing, and block external document access and unnecessary extension functions.

## 9. XML Namespaces, XPath, and Post-Parse Data

A namespace is part of an XML expanded name. When checking the root or critical elements, compare both the namespace URI and local name per the contract, not just the prefix. Prefixes can be changed without altering the namespace URI.

If an application constructs XPath queries from input via string concatenation, XPath injection can occur. Use variable binding if the library supports it; otherwise, map user choices through an allowlist and never concatenate arbitrary expressions. Safe XPath does not replace a safe XML parser: the two are separate layers.

After parsing, treat all text and attribute values as untrusted data. Never insert them directly into HTML, JavaScript, SQL, or shell commands. When returning XML, use an XML serializer to escape text and attributes according to XML syntax; never concatenate strings to build tags or attributes manually. When converting to JSON or HTML, serialize or encode for the target format.

Do not directly deserialize XML into objects that can trigger arbitrary constructors, type metadata, or behavior if the library supports polymorphic type resolution. Map XML to a DTO or constrained data structure, then validate fields and business permissions.

## 10. Error Handling and Operations

When XML is invalid or violates limits, return a generic error sufficient for the client to fix the request, such as an error code and field location if safely determinable. Never return stack traces, file paths, system identifiers, entity contents, or parser configuration details to the client.

Logs should record the endpoint, correlation ID, parse error type, byte size, processing time, and violated limit. Avoid logging full XML payloads because they may contain personal data, tokens, or sensitive content. Restrict log read access and retention periods.

Monitor parse error rates, requests rejected due to DTD/entities, parse latency, CPU, memory, document sizes, and concurrent parse requests. These metrics help detect resource attacks as well as thresholds set too low that impact legitimate traffic.

Keep XML parsers and libraries updated regularly. Default behaviors can change across versions or providers; security configurations must be retested after upgrades. Ideally, maintain automated tests proving that the parser cannot access files or the network and rejects out-of-policy DTDs and entities.

## 11. Common Configuration Mistakes

| Incorrect Practice | Risk | Proper Mitigation |
|---|---|---|
| Using default parser settings for untrusted XML | External entities or DTDs may be processed unexpectedly | Explicitly configure DTD, entity, and resolver settings before parsing |
| Only disabling external general entities | Parameter entities or DTD loading may still function | Disable DTDs and all external entities; block external access |
| Only setting `no_network` | May not block local file access or internal entity expansion | Combine disabling entities/DTDs, locking down resolvers, and setting resource limits |
| Only disabling entity expansion | Parser may still fetch external resources or process expensive structures | Disable DTDs, external access, and limit size/depth |
| Catching configuration errors and falling back to defaults | Parser may run with weaker settings than expected | Fail closed if mandatory features cannot be applied |
| Assuming a streaming parser is inherently safe | Input can still contain DTDs, entities, or too many events | Configure parser and count bytes, depth, events, and time |
| Trusting an XSD referenced by the input document | Parser may fetch schemas from user-controlled URLs | Use only trusted schemas and restricted resolvers |
| Disabling XXE while invoking XInclude/XSLT freely | Post-parse processing steps may still load resources | Configure XInclude, schemas, and transformers separately |

## 12. Secure XML Parsing Checklist

- [ ] Identify XML sources and treat content as untrusted, even from partners or internal data stores.
- [ ] Enforce byte limits and timeouts before the parser receives the full input.
- [ ] Reject DTDs if the functionality does not require DTDs.
- [ ] Disable external general entities, external parameter entities, and external DTD loading.
- [ ] Block parser access to the filesystem and network; configure resolvers to reject or map only trusted sources.
- [ ] Keep XInclude disabled; if needed, enforce a separate allowlist for included sources.
- [ ] Use trusted schemas; block schema `import`/`include` from unauthorized URLs.
- [ ] Configure XSLT separately, blocking external document access and unnecessary extension functions.
- [ ] Enable secure processing and preserve safe default limits; never enable relaxed-limit modes for untrusted input.
- [ ] Limit depth, node/event count, attributes, text length, CPU, memory, and concurrency.
- [ ] Fail closed if the parser does not support required protection features.
- [ ] Validate root element, namespace, business schema, fields, and authorization after parsing.
- [ ] Use an XML serializer on output; re-encode appropriately for the target context when converting to HTML, JSON, SQL, or shell.
- [ ] Test against file/network XXE, external parameter entities, entity expansion, XInclude, schema fetching, deep/large documents, and parser upgrades.
- [ ] Do not return or log raw XML payloads, entity content, credentials, or unnecessary stack traces.

Secure XML parsing combines parser configuration, resource limits, and business validation. Disabling DTDs/external entities and locking down resolvers prevent XML from driving the server to fetch resources; limiting bytes, depth, and time prevents resource exhaustion; validating schemas and permissions ensures parsed data matches the intended functionality. Verify these controls on the exact parser provider and version running in production, because a single configuration flag cannot substitute for understanding the entire XML processing pipeline.
