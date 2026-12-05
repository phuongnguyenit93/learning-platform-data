# Bounding Size, Complexity, and External Resource Access

## 1. Why enforce limits when processing XML?

XML is a structured text format. A small document can contain many nested element layers, very many attributes, long text content, entity declarations, or references to external resources. If an application parses and validates every input without setting budgets, a single request can consume more CPU, memory, file descriptors, or network connections than expected.

In Java, JAXP provides standard APIs to parse XML and validate XML Schema. Common components include `DocumentBuilderFactory`, `SAXParserFactory`, `SchemaFactory`, `Schema`, and `Validator`. These APIs are still used in modern JDKs. They provide security configuration points and processing limits, but do not automatically decide appropriate resource budgets for the application.

This lesson focuses on three groups of controls:

- **Size:** limiting byte counts, post-decompression size, content lengths, and input data volume.
- **Complexity:** limiting depth, entity expansion, attribute counts, schema complexity, and concurrency levels.
- **External resources:** preventing XML or XSD from causing the application to arbitrarily read files, call URLs, download DTDs, or access external schemas.

In module `JAVA_VERSION_JAVA5`, content prioritizes JAXP and practices still applicable today. The goal is to build a validation pipeline with clear budgets, diagnosable errors, and safely closed unnecessary access paths.

After this lesson, you will be able to:

1. Define budgets for bytes, depth, node count, and processing time.
2. Distinguish limits at the HTTP, stream, parser, and schema processor layers.
3. Enable secure processing and configure appropriate JAXP limits.
4. Block DTDs, external entities, and external schema access when unnecessary.
5. Use an allowlist resolver for valid schema includes/imports.
6. Choose StreamSource, SAX, or StAX instead of always building a DOM.
7. Bound concurrency, output, and runtime at the application layer.
8. Test cases of oversized XML, excessive depth, entity expansion, and external access.

## 2. Common resource risks

An XML pipeline can face many types of attacks or operational failures:

| Risk | Mechanism | Impact |
| --- | --- | --- |
| Oversized XML | Abnormally large body or text node | Consumes memory, bandwidth, and parse time |
| Deeply nested XML | Many nested elements | Consumes stack, CPU, or memory; can cause parser errors |
| Too many elements/attributes | XML tree with huge node count | Consumes memory and validation time |
| Entity expansion | Entities referencing each other nestedly or repeatedly | Amplifies data and consumes CPU/memory |
| External entity | Parser reads referenced file or URL | Data disclosure, SSRF, or unintended network access |
| External schema | XSD import/include or schema hint pointing outside | Downloads disallowed files/URLs |
| Complex schema | Many types, choices, occurrences, patterns, or dependencies | Increases compile and validation cost |
| Concurrent requests | Many valid yet large documents simultaneously | Exhausts threads, heap, CPU, or connections |
| High-ratio compressed XML | Small compressed data decompresses hugely | Exceeds limits after decompression |

Not every case is solved by a single JAXP property. Limits must be placed across multiple layers: ingress, stream, parser, schema processor, and application runtime.

## 3. Designing layered processing budgets

A practical policy should explicitly specify each budget:

| Layer | Example limit | Purpose |
| --- | --- | --- |
| HTTP/API ingress | Maximum request size | Reject oversized bodies before parsing |
| Decompression | Post-decompression size and expansion ratio | Stop compression bombs |
| Input stream | Maximum total bytes read | Protects even when Content-Length is missing or untrusted |
| XML parser | Depth, entities, attribute count, XML names | Bounds structures the parser must process |
| Schema processor | Occurrences and compile cost | Limits overly complex schemas |
| Application | Request deadline, concurrency, queue | Prevents multiple tasks from exhausting resources together |
| OS/container | CPU, memory, process, and network | Creates hard limits for workloads needing isolation |

Numbers must be based on contracts and measurement. For example, an API accepting only small transaction messages might set a limit of a few MB; a bulk data import system may need different thresholds. There is no single set of values suitable for all applications.

Document units, default values, maximum values, and how to change limits. Reject early when budgets are exceeded so resources are not allocated further for a document that certainly cannot be accepted.

## 4. Bounding input size at the ingress and stream layers

Do not wait for the parser to read the entire document before checking size. Set request body limits at the HTTP server, API gateway, or upload handler. If requests can arrive chunked, still count actual bytes read; do not rely solely on the Content-Length header.

When data is compressed, apply limits to all of:

- Compressed payload size received from the network.
- Data size after decompression.
- Ratio between decompressed data and compressed data.
- Time and CPU spent on decompression.

Checking file size before opening can be useful for immutable staging files, but does not replace limits while reading if files may change. For streams, use a bounded/counting stream or framework body-limiting mechanism to stop when allowed bytes are exceeded.

Example checking a staging file before validation:

```java
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Validator;

private static final long MAX_XML_BYTES = 5L * 1024L * 1024L;

public static void validateFile(
        File stagedXml,
        Validator validator) throws Exception {

    if (!stagedXml.isFile()) {
        throw new IllegalArgumentException("XML file is unavailable");
    }

    if (stagedXml.length() > MAX_XML_BYTES) {
        throw new IllegalArgumentException("XML input exceeds size limit");
    }

    InputStream input = new FileInputStream(stagedXml);
    try {
        StreamSource source = new StreamSource(input);
        source.setSystemId(stagedXml.toURI().toString());
        validator.validate(source);
    } finally {
        input.close();
    }
}
```

The example assumes the staging file is not modified by another actor while processing. For data arriving directly from the network, bound the stream while reading instead of checking only a pre-known size. If the framework already provides body limits and bounded streams, there is no need to make an additional full byte-array copy of the entire document.

## 5. Bounding depth and node counts

An XML document can be tiny yet nested many element levels deep. Another document may be only a few levels deep yet contain millions of elements or attributes. These two forms need different controls.

Measures to combine:

- Set a maximum depth appropriate for the schema.
- Limit total bytes and element counts at the parser or event stream layer.
- Limit attribute count per element.
- Limit element/attribute name lengths.
- Limit text node or data field lengths per contract.
- Reject unnecessary repetitive or deeply nested structures.

DOM holds the entire XML tree in memory. Therefore, heap cost is usually larger than the source file size. If only structural checks or sequential processing are needed, SAX, StAX, or validating directly from StreamSource can reduce the need to hold a DOM tree.

There is no single standard JAXP property setting a total node limit across all providers. If event counts need to be bounded, use a SAX/StAX handler with a counter or application-level counting mechanism and stop when the threshold is exceeded.

## 6. Entity expansion and Billion Laughs risks

XML can declare entities in a DTD. One entity can reference another; nested structures can cause expanded content to grow very rapidly relative to the source document. This is a form of XML denial of service commonly known as *Billion Laughs*.

If the application does not need DTDs or custom entities, the safe policy is to disallow DOCTYPE and disable external general/parameter entities. Setting `setExpandEntityReferences(false)` alone is insufficient to protect the parser.

If the system has a mandatory contract requiring entity support, limits on expansion count, total entity size, and individual entity size must be set according to the parser provider's documentation. Enable only necessary features, use trusted DTD sources, and test on the exact deployment JDK/provider.

Do not treat entity expansion limits as total XML size limits. They control only one group of entity-processing operations; body size, depth, node count, and runtime still need separate budgets.

## 7. Enabling secure processing

JAXP defines the feature `XMLConstants.FEATURE_SECURE_PROCESSING` to request the processor to apply secure processing mode. It can be enabled on the corresponding factory before creating parsers or compiling schemas:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.validation.SchemaFactory;

DocumentBuilderFactory documentFactory =
        DocumentBuilderFactory.newInstance();
documentFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING,
        true);

SchemaFactory schemaFactory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
schemaFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING,
        true);
```

Secure processing is an important layer of defense, but does not replace request limits and external access policies. Specific limit levels can depend on the JAXP provider and JDK. Applications must verify target runtime behavior rather than assuming this feature automatically sets all business thresholds.

Enable the feature before creating processing objects. For untrusted data, configure parser, schema factory, and validator at the appropriate stage; do not enable it on only one component and assume all remaining components are protected.

## 8. JAXP limits on modern JDKs

The JDK has implementation XML processing limit properties, usually prefixed with `jdk.xml.`. These properties are useful for setting thresholds on the JDK's built-in parser and schema processor.

| Property | Controls |
| --- | --- |
| `jdk.xml.maxElementDepth` | Maximum element depth |
| `jdk.xml.elementAttributeLimit` | Maximum attributes on an element |
| `jdk.xml.maxXMLNameLimit` | Maximum XML name length |
| `jdk.xml.entityExpansionLimit` | Number of entity expansions |
| `jdk.xml.totalEntitySizeLimit` | Total entity size |
| `jdk.xml.maxGeneralEntitySizeLimit` | Maximum size of a general entity |
| `jdk.xml.maxParameterEntitySizeLimit` | Maximum size of a parameter entity |
| `jdk.xml.entityReplacementLimit` | Number of nodes created during entity replacement |
| `jdk.xml.maxOccurLimit` | Limit on nodes generated from occurrence structures in schemas |

Names, scope of application, default values, and configurability of these properties depend on the JDK/provider. They are not an independent Java SE API guaranteeing identical behavior across all third-party implementations.

System properties can be configured at JVM startup, for example:

```text
-Djdk.xml.maxElementDepth=64
-Djdk.xml.elementAttributeLimit=128
-Djdk.xml.maxXMLNameLimit=256
-Djdk.xml.entityExpansionLimit=1000
-Djdk.xml.totalEntitySizeLimit=1000000
```

These numbers merely illustrate a limit policy; adjust according to real valid documents and testing. Set properties on the command line before JAXP factories/parsers are initialized for process-wide consistent configuration.

Some properties can also be configured via provider-specific APIs on the corresponding factory/parser. Property URIs and support must be looked up in the deployed JDK's JAXP documentation. If an important property is rejected, do not silently ignore it and proceed with untrusted data using a weaker configuration.

## 9. Configuring DOM parser to block DTDs and external entities

When DOM is genuinely needed, configure DocumentBuilderFactory before creating the builder:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();

factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

// Không cho phép truy cập external DTD hoặc schema qua protocol.
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

// Các feature này được hỗ trợ bởi parser Xerces thường dùng trong OpenJDK.
factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true);
factory.setFeature(
        "http://xml.org/sax/features/external-general-entities",
        false);
factory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities",
        false);
factory.setFeature(
        "http://apache.org/xml/features/nonvalidating/load-external-dtd",
        false);

DocumentBuilder builder = factory.newDocumentBuilder();
```

The final feature URIs are features of common parsers, not mandatory for every XML provider to support. Check the actual provider. If a required setting is unsupported, treat it as a configuration error and do not proceed with an unprotected parser.

`ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` are JAXP properties restricting allowed access protocols. An empty string means no external protocols are permitted. `setExpandEntityReferences(false)` is only an additional setting, not a replacement for blocking DOCTYPE and external entities.

## 10. Restricting external DTDs and schemas in JAXP validation

If the application uses XSD, both SchemaFactory at compile time and Validator when checking XML instances must be configured:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Schema schema = factory.newSchema(trustedSchemaSource);

Validator validator = schema.newValidator();
validator.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

JAXP's external access properties were added in JAXP 1.5 (Java 7). When maintaining older runtimes, support capabilities must be clearly identified; this module prioritizes modern Java runtimes. For providers not supporting a required property, fail closed or select a verified provider.

When external schema imports/includes are unnecessary, leaving empty strings is the strictest option. If valid schema dependencies exist, use an allowlist resolver rather than opening all protocols or trusting URLs from input documents.

## 11. Schema include/import and allowlist LSResourceResolver

XSD can reference other schemas via `xs:include` or `xs:import`. Blocking external access can cause valid schemas to fail compilation if dependencies are not supplied. The solution is to package schema dependencies or use `LSResourceResolver` to map known identifiers to trusted resources.

The resolver policy should:

1. Accept only registered namespace URIs and system IDs.
2. Map identifiers to resources located in the classpath or a protected schema directory.
3. Not open arbitrary URLs taken from XML or XSD.
4. Reject identifiers not in the allowlist.
5. Not fall back to the default resolver for unknown identifiers.
6. Set a sensible system ID for returned resources if child schemas have relative imports/includes.

Example resolver skeleton:

```java
import org.w3c.dom.ls.LSInput;
import org.w3c.dom.ls.LSResourceResolver;

public final class TrustedSchemaResolver
        implements LSResourceResolver {

    private final TrustedSchemaCatalog catalog;

    public TrustedSchemaResolver(TrustedSchemaCatalog catalog) {
        this.catalog = catalog;
    }

    public LSInput resolveResource(
            String type,
            String namespaceURI,
            String publicId,
            String systemId,
            String baseURI) {

        LSInput input = catalog.find(
                namespaceURI, systemId, baseURI);

        if (input == null) {
            throw new SecurityException(
                    "Schema resource is not in the trusted catalog");
        }
        return input;
    }
}
```

`TrustedSchemaCatalog` is an application component looking up only packaged or approved resources. Do not implement it by concatenating baseURI with systemId and calling arbitrary URLs. URIs, paths, and access permissions must be checked inside the catalog itself.

Attach the resolver to SchemaFactory before compiling. If the validator may need to resolve resources during validation, configure the resolver on Validator under the same policy. Do not let `xsi:schemaLocation` in XML instances dictate which schema is loaded.

## 12. Do not trust schemaLocation sent by XML

XML instances can contain `xsi:schemaLocation` or `xsi:noNamespaceSchemaLocation` attributes suggesting schema locations. These are document-supplied data, not trusted directives for the application to download URLs.

In services receiving XML:

- Select schemas from application configuration, a contract registry, or registered versions.
- Do not automatically download schema locations from requests.
- Restrict external access on Validator.
- Use an allowlist resolver if the contract needs dependencies.
- Record the schema version used for diagnostics and reproducing errors.

Schemas are part of a managed contract. XML senders should not be given the ability to alter the very rules used to validate a request by injecting a different schema URL.

## 13. Choosing streaming parsers or DOM

DOM builds an object tree representing the entire document. This is convenient when random access is needed, but memory grows with node count and retained content.

SAX and StAX allow streaming processing:

| Approach | Characteristics | When suitable |
| --- | --- | --- |
| DOM | Keeps document tree in memory | Small documents needing repeated access or node relationships |
| SAX | Emits sequential events, does not retain full tree | Sequential processing, node counting, stream validation |
| StAX | Application pulls sequential events actively | Pull-based pipelines, record-by-record processing |
| Validator with StreamSource | JAXP reads XML from stream for validation | Need schema validation without building a DOM manually |

Streaming reduces memory pressure but does not automatically bound size or time. Limits on bytes, depth, event count, entities, and concurrency are still required. Some schema constraints such as identity constraints can also require the processor to hold significant state.

If events need to be counted, use a SAX handler or StAX loop and stop when exceeding defined element, attribute, or text length limits. Do not build a DOM just to count nodes if data can be large.

## 14. Bounding XSD complexity

Not only XML instances can consume excessive resources. XSDs are also inputs needing management, especially when loaded from external sources or supplied by tenants.

Factors making a schema complex:

- Many import/include files and nested dependencies.
- Many global elements, types, and substitution groups.
- Content models with many choice/sequence branches.
- Large occurrence values or complex repeating structures.
- Many identity constraints requiring key/keyref tracking.
- Complex patterns and facets.
- Recursive types or hard-to-control dependencies.

Compile only trusted schemas from reviewed artifacts. Compile once at startup or when releasing a new schema version; do not recompile on every request.

If business requirements genuinely allow users to submit XSDs, treat those schemas as separate untrusted data: limit bytes/depth/dependencies, block external access, bound compile time, and execute in an isolated environment. Do not let an XSD upload request alter the shared schema for all tenants.

`jdk.xml.maxOccurLimit` can limit certain occurrence structures when using JDK implementations supporting this property. It is not a general bound for all forms of schema complexity; schema size and dependencies still must be limited.

## 15. Bounding time, concurrency, and memory

JAXP does not provide a single standard parameter like "timeout validation after N milliseconds" applying across all providers. Therefore, time and concurrency must be managed at the application or OS layer.

Common measures:

- Set request deadlines at the API gateway and service.
- Limit concurrent running validations with a bounded executor or semaphore.
- Use bounded queues; reject or apply back-pressure when queues are full.
- Limit process/container heap and CPU per the deployment platform.
- Isolate untrusted XML processing into worker processes/containers if hard timeouts are required.
- Limit retry counts and do not retry infinitely on payload errors.
- Use compiled schemas and create a separate Validator for each validation.

Do not assume calling `Future.cancel(true)` always stops a working parser or validator immediately. Interruption might not be treated by the provider as an instant abort command. When hard limits are needed for untrusted workloads, process isolation and OS resource limits are more reliable than soft timeouts inside the same JVM.

## 16. Distinguishing parser, SchemaFactory, and Validator configurations

Each object has its own configuration scope:

| Component | Main controls |
| --- | --- |
| DocumentBuilderFactory | How DOM parsers are created, namespaces, DTD/entities, and secure processing |
| SAXParserFactory/XMLReader | SAX parser configuration and parser features/properties |
| SchemaFactory | Compiling XSD, secure processing, external DTD/schema, and resolver |
| Schema | Compiled schema, reusable |
| Validator | Instance validation, external access, resolver, and ErrorHandler |
| HTTP/framework ingress | Request bytes, decompression, and data receipt deadlines |
| Application runtime | Concurrency, queues, deadlines, and quotas |

Configuration at one layer does not automatically replace configuration at another layer. For example, if an application parses DOM beforehand and passes a DOMSource to Validator, XXE may have already occurred in DocumentBuilder before Validator receives the data tree.

Create a shared security configuration per provider, verify it at startup, and have tests confirming behavior. Do not rely on copying a snippet into one factory while forgetting another parser in the same application.

## 17. Diagnostics and logging when limits are exceeded

When XML exceeds limits, the application needs to return clear errors without disclosing internal information. Classify:

- Payload exceeds byte limit.
- Depth or structure count exceeds threshold.
- Entity expansion rejected.
- External resource blocked.
- Schema failed to compile or dependency not in allowlist.
- XML invalid against schema.
- I/O error, timeout, or provider configuration error.

Metrics containing no XML content can be recorded:

| Metric | Meaning |
| --- | --- |
| Bytes received/decompressed | Detect abnormal requests |
| Parse/validate duration | Track latency and workload |
| Limit breach count by limit type | Detect abuse patterns |
| Concurrent validations/queue depth | Track resource pressure |
| Schema version | Reproduce validation results |
| Error type and line/column location | Assist diagnostics |

Do not log full XML, secrets, system paths, or internal URLs when validation fails. Client messages can mention the invalid field or line/column; internal logs can keep error codes and correlation IDs. Limit parser message length to avoid log injection or log flooding.

## 18. Example validation pipeline with limits and blocked external access

The example below illustrates configuring a trusted schema once, then creating a separate Validator for each document. The XML file is a staging file already size-bounded and protected from modification by other actors during processing.

```java
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

public final class SafeXmlValidation {
    private static final long MAX_XML_BYTES =
            5L * 1024L * 1024L;

    private final Schema schema;

    public SafeXmlValidation(File trustedXsd) throws Exception {
        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);

        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        StreamSource xsdSource = new StreamSource(trustedXsd);
        xsdSource.setSystemId(trustedXsd.toURI().toString());

        this.schema = factory.newSchema(xsdSource);
    }

    public void validate(File stagedXml) throws Exception {
        if (!stagedXml.isFile()
                || stagedXml.length() > MAX_XML_BYTES) {
            throw new IllegalArgumentException(
                    "XML input is unavailable or too large");
        }

        Validator validator = schema.newValidator();
        validator.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        InputStream input = new FileInputStream(stagedXml);
        try {
            StreamSource source = new StreamSource(input);
            source.setSystemId(stagedXml.toURI().toString());
            validator.validate(source);
        } finally {
            input.close();
        }
    }
}
```

The example needs stream limits added at ingress in real applications; checking `File.length()` is suitable only for immutable staging files. If the schema has valid imports/includes, replace the deny-all policy with an allowlist resolver supplying only approved resources. Required properties and features must be verified on the deployed provider; if unsupported, do not continue with a weaker configuration.

## 19. Testing limits and access paths

Do not test only one valid XML and one schema-invalid XML. Both resource boundaries and external access policies must be tested.

| Case | Expectation |
| --- | --- |
| XML just under byte limit | Passed to validation |
| XML exceeding byte limit | Rejected before or during reading |
| Chunked body without reliable Content-Length | Stream counter still blocks when exceeding threshold |
| Decompressed XML exceeding limit | Rejected after decompression |
| Excessively deep nested elements | Parser rejects per depth policy |
| Single element with too many attributes | Bounded or rejected |
| Abnormal entity expansion | DOCTYPE/entities blocked or limit triggered |
| External DTD pointing to file/URL | No access outside policy |
| External schema pointing to arbitrary URL | Blocked |
| Import/include inside catalog | Resolved from trusted resource |
| Unknown import/include | Resolver rejects, no network fallback |
| Schema with excessively large occurrences | Bounded per provider policy |
| Many concurrent requests | Concurrency/queue stays within budget |
| Provider lacking support for required property | Startup/configuration test fails clearly |

Use a test harness or mock HTTP server to test outbound network access. There is no need to call a real internal address to prove SSRF is blocked. A resolver recording requested identifiers can be used to assert that only valid catalog IDs are served.

Test with the exact production JDK and JAXP provider. Changing JDK/provider can alter default values or property support; security checks must be part of runtime upgrade testing.

## 20. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking only Content-Length | Misses chunked bodies or untrusted headers | Count actual bytes read |
| Limiting only compressed file size | Decompressed payload can be huge | Limit both compressed and decompressed bytes |
| Using DOM for very large documents | Heap grows with node count | Use streaming when suitable and set byte/event limits |
| Enabling only secure processing | Lacks full business budgets | Combine parser limits, ingress limits, and runtime quotas |
| Setting only entityExpansionLimit | Misses depth, bytes, and external access | Set multiple independent limits |
| Using only setExpandEntityReferences(false) | Insufficient to prevent XXE | Block DOCTYPE/external entities and external protocols |
| Allowing all external schemas | Enables SSRF or file reading | Deny-by-default and allowlist resolver |
| Trusting xsi:schemaLocation from client | Client chooses which schema is loaded | Select schema from trusted registry/configuration |
| Compiling XSD on every request | Wastes CPU and increases latency | Compile trusted Schema once, reuse |
| Accepting user-submitted XSD in main process | Malicious schema can exhaust resources | Bound and isolate compilation |
| Allowing unbounded concurrency | Many valid requests still exhaust heap/CPU | Bounded executor, queue, and back-pressure |
| Relying on Future.cancel to abort parser instantly | Provider may not stop immediately | Use process isolation for hard timeouts |
| Swallowing unsupported property errors | Parser runs with weaker configuration than expected | Fail closed and check provider |
| Logging entire XML on error | Leaks data and floods logs | Log error code, correlation ID, and bounded location |

## 21. Production implementation checklist

1. Do request bodies have byte limits at ingress?
2. Do streams count actual bytes read instead of trusting only Content-Length?
3. Do compressed payloads bound both decompressed size and expansion ratio?
4. Are element depth, attribute count, name length, and event count budgeted?
5. Is DOCTYPE disallowed for XML not needing DTDs?
6. Are external general/parameter entities disabled when unnecessary?
7. Is FEATURE_SECURE_PROCESSING enabled on relevant parsers and schema processors?
8. Are ACCESS_EXTERNAL_DTD and ACCESS_EXTERNAL_SCHEMA restricted per policy?
9. Are JAXP implementation limits configured and verified on the real JDK/provider?
10. Is XSD obtained from a trusted source and compiled once?
11. Do includes/imports have an allowlist resolver without fallback to arbitrary URLs?
12. Are XML instances prevented from choosing schemas via schemaLocation?
13. Is DOM used only when sizes are appropriate?
14. Are concurrency, queues, CPU, memory, and deadlines bounded?
15. Is process isolation in place if hard timeouts are needed for untrusted data?
16. Do error messages and logs avoid containing XML/secrets/internal URLs?
17. Do tests cover oversized payloads, excessive depth, entity expansion, external access, and unsupported provider properties?
18. Are limit policies reviewed when schemas or workloads change?

## 22. References

- [Java SE 26 API — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): configuring DOM parsers, features, attributes, and namespace awareness.
- [Java SE 26 API — SchemaFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/validation/SchemaFactory.html): compiling schemas, secure processing, external access, and resource resolvers.
- [Java SE 26 API — Validator](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/validation/Validator.html): validation, ErrorHandler, ResourceResolver, and external access properties.
- [Java SE 26 API — XMLConstants](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/XMLConstants.html): FEATURE_SECURE_PROCESSING, ACCESS_EXTERNAL_DTD, and ACCESS_EXTERNAL_SCHEMA.
- [Java XML Processing (JAXP) Security Guide](https://docs.oracle.com/en/java/javase/26/security/java-api-xml-processing-jaxp-security-guide.html): JAXP security properties, processing limits, and JDK secure processing configuration.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): preventing XXE and controlling external entities.
- [W3C XML Schema 1.0 Structures](https://www.w3.org/TR/xmlschema-1/): XSD structure and schema constraints.

**Remember:** Protecting XML requires budgets at multiple layers. Limit bytes and post-decompression data at ingress/stream; limit depth, entities, and structures at the parser; block external DTDs/schemas; resolve imports/includes only from trusted catalogs; bound concurrency and runtime at the application. Secure processing is the foundation, while specific policies must be tested on the deployed JDK/provider.
