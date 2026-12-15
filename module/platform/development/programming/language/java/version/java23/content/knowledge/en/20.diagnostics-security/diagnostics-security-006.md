# Restricting External Resource Access When Processing XML

XML can reference external resources via DTDs, entities, XML Schema, and XSLT. If a parser automatically fetches those references from document-supplied URIs, untrusted XML can cause an application to read local files, send requests to internal services, or download unexpectedly large payloads. These scenarios are commonly associated with **XXE (XML External Entity)**, **SSRF (Server-Side Request Forgery)**, and denial of service via entity expansion.

JDK 27 provides standard External Access Properties (EAP) in **javax.xml.XMLConstants** to restrict allowed access protocols. The three key properties are **ACCESS_EXTERNAL_DTD**, **ACCESS_EXTERNAL_SCHEMA**, and **ACCESS_EXTERNAL_STYLESHEET**. You can set them directly on factories/parsers, via system properties, or in a JAXP configuration file. When an application needs only a known set of DTDs, schemas, or stylesheets, combine EAP restrictions with a resolver or XML Catalog in strict mode to map approved URIs to local files.

These properties have been stable JAXP APIs since Java 7; they are neither preview nor incubator features. This guide uses Java SE 27 APIs and JDK 27 behavior. Do not rely on the assumption that default secure processing already blocks all external connections.

## 1. Where Do External Resources Appear in XML?

XML, XML Schema, and XSLT offer multiple constructs capable of referencing external URIs. A parser or processor may automatically fetch referenced resources while parsing, validating, or transforming.

| Reference Type | Example | Restricting Property |
|---|---|---|
| External DTD | `DOCTYPE` with `SYSTEM` or `PUBLIC` identifier | `ACCESS_EXTERNAL_DTD` |
| External general entity | `ENTITY` pointing to an external file or URL | `ACCESS_EXTERNAL_DTD` |
| External parameter entity | Parameter entity loaded from a URI inside a DTD | `ACCESS_EXTERNAL_DTD` |
| XSD import/include | `xs:import` and `xs:include` | `ACCESS_EXTERNAL_SCHEMA` |
| XSD location in XML | `xsi:schemaLocation` pointing to an external schema | `ACCESS_EXTERNAL_SCHEMA` |
| XSLT import/include | `xsl:import` and `xsl:include` | `ACCESS_EXTERNAL_STYLESHEET` |
| XSLT document function | `document("https://example.test/data.xml")` | `ACCESS_EXTERNAL_STYLESHEET` |
| XML stylesheet processing instruction | `xml-stylesheet` `href` pointing to a stylesheet | `ACCESS_EXTERNAL_STYLESHEET` |

Example XML that can cause a parser to fetch an external DTD:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE order SYSTEM "https://schemas.example.test/order.dtd">
<order>
    <id>O-1001</id>
</order>
~~~

If an application parses untrusted documents without restricting external access, the parser may connect to that URI. That URI could point to an internal server, a metadata endpoint, or any file the Java process has permission to read.

### Common Risks

- **XXE:** external entities expand to inject file contents or URI responses into the XML tree.
- **SSRF:** the parser issues requests from the server's network to input-controlled addresses.
- **Data exfiltration:** sensitive data is embedded into outbound requests.
- **DoS:** entity expansion, complex DTDs, oversized schemas, or deeply nested XML exhaust CPU/memory.
- **External dependency:** a document valid today may fail to parse if an external DTD/schema server changes or becomes unreachable.

EAP restricts external resource access by protocol. It is an important defense layer, though it does not replace XML processing resource limits, resolver policies, and input source validation.

## 2. The Three External Access Properties

The constants are declared in **javax.xml.XMLConstants**:

| API Constant | System Property | Scope |
|---|---|---|
| `ACCESS_EXTERNAL_DTD` | `javax.xml.accessExternalDTD` | External DTDs and external entity references |
| `ACCESS_EXTERNAL_SCHEMA` | `javax.xml.accessExternalSchema` | External schemas referenced by `schemaLocation`, `import`, and `include` |
| `ACCESS_EXTERNAL_STYLESHEET` | `javax.xml.accessExternalStylesheet` | Stylesheet processing instructions, XSLT `import`/`include`, and the `document()` function |

Avoid hardcoding property URI strings when API constants are available. Each constant matches the property URI accepted by processors; system properties use the shorter names recognized by the JVM or configuration files.

### EAP Values

Values are comma-separated protocol schemes. Examples:

| Value | Meaning |
|---|---|
| Empty string | Allows no protocols |
| `file` | Allows URIs with the `file` scheme |
| `file, jar:file` | Allows direct files and file resources inside JARs |
| `http, https` | Allows HTTP and HTTPS |
| `all` | Allows all protocols |

Protocols are case-insensitive. JAR schemes take the form `jar:scheme`, such as `jar:file`. Whitespace in the list is ignored.

Example:

~~~java
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "file, jar:file");
~~~

The first line blocks all external DTDs/entities by protocol. The second permits schemas loaded from files and files within JARs.

**`file` is not a per-directory or per-file allow-list.** It allows any `file` URI readable by the process. Similarly, `https` allows arbitrary hosts and endpoints. To permit only approved resources, use a Catalog or resolver mapping exact URIs to local files, and reject every URI not on the list.

### JDK 27 Defaults

The JDK 27 JAXP Security Guide notes that the JDK's default EAP value is `all` when no restricting configuration is set. Never assume default XML parsers block external DTDs or schemas out of the box.

The JDK enables `FEATURE_SECURE_PROCESSING` by default for certain factories such as DOM, SAX, validation, and transformation. However, **default FSP does not mean external entity resolution is blocked**. For secure configurations, explicitly enable FSP via API and configure EAP as needed. StAX does not support FSP and must be configured with its own properties.

## 3. Where to Set EAP and Precedence Order

There are three primary places to configure EAP:

1. Directly on the factory or processor via API.
2. System properties at JVM launch or before factory creation.
3. A JAXP configuration file.

Precedence from highest to lowest:

| Order | Configuration Source | Scope |
|---:|---|---|
| 1 | Factory/parser/processor API | The configured factory or processor |
| 2 | System properties | Entire JVM invocation |
| 3 | User-defined JAXP configuration file | Processors using that configuration file |
| 4 | Default `JAVA_HOME/conf/jaxp.properties` | JDK defaults |
| 5 | Default value | Depends on API/provider and FSP |

The factory API holds highest precedence, allowing per-component XML policies without altering JVM-wide settings. This is usually the clearest choice for application code.

### Command-Line Configuration

To block all external DTDs, schemas, and stylesheets for a run:

~~~shell
java -Djavax.xml.accessExternalDTD="" -Djavax.xml.accessExternalSchema="" -Djavax.xml.accessExternalStylesheet="" -jar app.jar
~~~

The same values can reside in a JAXP configuration file:

~~~properties
javax.xml.accessExternalDTD=
javax.xml.accessExternalSchema=
javax.xml.accessExternalStylesheet=
~~~

JDK 27 includes a default file at `JAVA_HOME/conf/jaxp.properties`. You can point to a user-defined JAXP configuration file via the `java.xml.config.file` system property. Example:

~~~shell
java -Djava.xml.config.file=/etc/myapp/jaxp-secure.properties -jar app.jar
~~~

System properties and configuration files have broader scope than factory APIs. If only one parser needs to read a specific schema, configure that factory alongside a resolver instead of opening protocols application-wide.

## 4. Configuring DOM with DocumentBuilderFactory

DOM uses **DocumentBuilderFactory** to produce a **DocumentBuilder**. For untrusted XML, configure EAP before creating the builder and parsing documents:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

static Document parseXml(InputStream input) throws Exception {
    DocumentBuilderFactory factory =
            DocumentBuilderFactory.newDefaultNSInstance();

    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);

    factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, "");

    factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    DocumentBuilder builder = factory.newDocumentBuilder();

    return builder.parse(input);
}
~~~

Key steps:

- `newDefaultNSInstance()` creates the default DOM factory with namespace awareness enabled.
- Enabling FSP enforces XML processing limits.
- Empty `ACCESS_EXTERNAL_DTD` blocks opening external DTDs/entities.
- Empty `ACCESS_EXTERNAL_SCHEMA` blocks loading schemas from external references.
- Create `DocumentBuilder` only after configuring the factory.

If the application needs no DTDs at all, you can prohibit DTDs entirely with system property `jdk.xml.dtd.support=deny` before instantiating JAXP factories. This applies across multiple parsers/processors in the JVM. It also rejects documents containing `DOCTYPE`, even internal DTDs; use it only when business requirements need no DTDs.

If internal DTDs or approved local DTDs are still needed, do not enable global deny mode. Use EAP paired with a strict Catalog/resolver supplying only approved resources.

## 5. Configuring SAX with SAXParserFactory and SAXParser

SAX uses **SAXParserFactory** to create a **SAXParser**. Unlike DOM, EAP is configured on the parser via `setProperty` after creating the parser:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParser;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.helpers.DefaultHandler;

static void parseWithSax(
        InputStream input,
        DefaultHandler handler) throws Exception {

    SAXParserFactory factory = SAXParserFactory.newInstance();
    factory.setNamespaceAware(true);
    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);

    SAXParser parser = factory.newSAXParser();

    parser.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    parser.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    parser.parse(input, handler);
}
~~~

You may also obtain the `XMLReader` from `SAXParser` and set properties on the reader. Ensure settings are applied to the exact parser/reader actually parsing input.

`SAXParserFactory` does not provide a `setAttribute` method like DOM's factory for EAP. For SAX, call `SAXParser.setProperty` or `XMLReader.setProperty`. Do not copy DOM setup verbatim into SAX without adapting the API calls.

If no DTDs are needed, `jdk.xml.dtd.support=deny` can be used. For SAX/DOM, the JDK also supports the `http://apache.org/xml/features/disallow-doctype-decl` feature set to `true` to reject documents with `DOCTYPE`. When relying on parser-specific features, verify the deployed provider supports them and never ignore configuration errors.

## 6. Restricting Schemas When Compiling and Validating XSD

XML Schema can load external resources via:

- `xs:include` to include another schema in the same namespace.
- `xs:import` to reference a schema from another namespace.
- `xsi:schemaLocation` inside an XML instance hinting where to locate a schema.

Configure both **SchemaFactory** when compiling schemas and **Validator** when validating instances. Restricting only the DOM parser does not automatically protect standalone `SchemaFactory`/`Validator` calls.

~~~java
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

static Validator createSecureValidator(File localSchema)
        throws Exception {

    SchemaFactory schemaFactory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);

    schemaFactory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);

    schemaFactory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, "");

    schemaFactory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    Schema schema = schemaFactory.newSchema(localSchema);

    Validator validator = schema.newValidator();

    validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, "");

    validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    return validator;
}
~~~

`SchemaFactory` uses `setProperty` for DTD and schema access. `Validator` also uses `setProperty` to restrict external DTDs in schemas/sources and external schemas referenced during validation.

If a valid XSD must import/include a local schema, empty EAP values prevent the processor from opening that file directly. In that situation, use a Catalog or `LSResourceResolver` to map exact approved schema URIs to local content. Do not open `file` access broadly just to make one schema import work.

## 7. Restricting Stylesheets with TransformerFactory

XSLT can reference external resources via stylesheet processing instructions, `xsl:import`, `xsl:include`, and `document()`. Use **ACCESS_EXTERNAL_STYLESHEET** to restrict those references; also configure **ACCESS_EXTERNAL_DTD** if stylesheets or XML sources may contain DTDs.

~~~java
import javax.xml.XMLConstants;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stream.StreamSource;

static Transformer createSecureTransformer(StreamSource stylesheet)
        throws Exception {

    TransformerFactory factory = TransformerFactory.newInstance();

    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);

    factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, "");

    factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

    return factory.newTransformer(stylesheet);
}
~~~

`TransformerFactory` uses `setAttribute`, not `setProperty`. Per JDK 27 API docs, stylesheet EAP restricts external stylesheets referenced in processing instructions/imports/includes and external documents accessed via XSLT `document()`.

If shared stylesheets or approved XML documents are required, register a `URIResolver` on the factory or transformer. The resolver must return only allow-listed resources and reject unrecognized URIs.

## 8. StAX: No FEATURE_SECURE_PROCESSING

StAX uses **XMLInputFactory** to construct `XMLStreamReader` or `XMLEventReader`. The JDK 27 JAXP Security Guide confirms **StAX does not support FSP**. Therefore, configure StAX with its dedicated properties:

~~~java
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;

static XMLInputFactory createSecureStaxFactory() {
    XMLInputFactory factory = XMLInputFactory.newFactory();

    factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
    factory.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);

    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");

    return factory;
}
~~~

- `SUPPORT_DTD=false` instructs the parser not to process DTDs.
- `IS_SUPPORTING_EXTERNAL_ENTITIES=false` disables resolution of external parsed entities.
- Empty `ACCESS_EXTERNAL_DTD` blocks external protocols for external DTDs/entities where applicable.

If approved local DTDs or entities are needed, attach an `XMLResolver` to control resolution. Do not enable external entity resolution and have the resolver return `null` for unknown URIs; doing so may allow default resolution to continue looking up resources. Explicitly reject any URI absent from the allow-list.

## 9. Resolvers: Per-URI Resource Control

EAP filters solely by protocol scheme. When an application requires a few specific DTDs, XSDs, or XSLTs, resolvers enable finer-grained control.

Resolvers in JAXP:

| API | Used With | Purpose |
|---|---|---|
| `org.xml.sax.EntityResolver` | DOM/SAX | Resolves DTDs and external entities |
| `javax.xml.stream.XMLResolver` | StAX | Resolves external entities |
| `org.w3c.dom.ls.LSResourceResolver` | `SchemaFactory`/`Validator` | Resolves XSD imports/includes and schema resources |
| `javax.xml.transform.URIResolver` | `TransformerFactory`/`Transformer` | Resolves XSLT imports/includes and transformation URIs |

A resolver should enforce this policy:

1. Normalize and resolve the full URI relative to the base URI.
2. Match against an approved list of URIs or public/system identifiers.
3. Return controlled local content on a match.
4. Throw an error or return an explicit rejection on a mismatch.
5. Log the identifier of rejected resources while avoiding logging sensitive contents.

### Why Must a Resolver Not Return null for Unknown URIs?

The JAXP Security Guide explicitly states that EAP does not apply to references handled by a resolver that returns a non-null source. Conversely, if a resolver returns `null`, the processor may continue with its default resolution mechanism, at which point EAP applies.

Consequently, a resolver represents a security boundary. Under an allow-list policy, unknown URIs must be rejected. Never follow a "return `null` if not found" pattern if that permits the processor to fetch external resources automatically.

## 10. Using XML Catalogs for Allow-Listed Local Resources

The JDK provides the XML Catalog API in package `javax.xml.catalog`. A catalog maps known public/system identifiers or URIs to local resources. **CatalogResolver** implements `EntityResolver`, `XMLResolver`, `LSResourceResolver`, and `URIResolver` simultaneously, allowing shared reuse across DOM/SAX, StAX, validation, and transformation.

Example catalog file:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog"
         prefer="public">
    <system
        systemId="https://schemas.example.test/order.dtd"
        uri="file:///opt/myapp/xml/order.dtd"/>

    <uri
        name="https://schemas.example.test/order.xsd"
        uri="file:///opt/myapp/xml/order.xsd"/>

    <uri
        name="https://schemas.example.test/common.xsd"
        uri="file:///opt/myapp/xml/common.xsd"/>

    <uri
        name="https://schemas.example.test/order.xsl"
        uri="file:///opt/myapp/xslt/order.xsl"/>
</catalog>
~~~

Creating a `CatalogResolver` in strict mode:

~~~java
import java.net.URI;
import javax.xml.catalog.CatalogFeatures;
import javax.xml.catalog.CatalogManager;
import javax.xml.catalog.CatalogResolver;

CatalogFeatures features = CatalogFeatures.builder()
        .with(CatalogFeatures.Feature.RESOLVE, "strict")
        .build();

CatalogResolver resolver = CatalogManager.catalogResolver(
        features,
        URI.create("file:///opt/myapp/xml/catalog.xml")
);
~~~

With `RESOLVE=strict`, `CatalogResolver` throws `CatalogException` when no mapping exists. This is fail-closed behavior suited for allow-lists: undeclared resources will not be fetched from their original URIs.

Attach the resolver to processors:

~~~java
// DOM
DocumentBuilder builder = dbf.newDocumentBuilder();
builder.setEntityResolver(resolver);

// Schema validation
schemaFactory.setResourceResolver(resolver);
validator.setResourceResolver(resolver);

// XSLT
transformerFactory.setURIResolver(resolver);

// StAX
xmlInputFactory.setXMLResolver(resolver);
~~~

Here `dbf`, `schemaFactory`, `validator`, `transformerFactory`, and `xmlInputFactory` are factories/processors already created and configured with EAP earlier. Register `CatalogResolver` on the exact component performing resolution.

### Combining Catalogs with EAP

An allow-list setup can combine empty EAP to block protocol-based fallbacks with a strict `CatalogResolver` returning approved local files:

- URIs in the Catalog map to local files; the resolver returns a non-null source.
- URIs absent from the Catalog are rejected by the strict resolver.
- Should any reference go unhandled by a resolver and return `null`, empty EAP blocks the processor from fetching over any protocol.

Do not treat setting `ACCESS_EXTERNAL_DTD="file"` alone as an allow-list. It grants read access to any `file` URI accessible by the process. Catalogs narrow access down to specific resource identifiers.

### Built-In Catalog vs. Application Catalog

The JDK includes a built-in catalog for selected Java platform and W3C DTDs/XSDs. Fallback behavior of the built-in catalog has its own property `jdk.xml.jdkcatalog.resolve`, defaulting to `continue` when no mapping is found. When an application relies on the built-in catalog and needs fail-closed behavior, set:

~~~shell
-Djdk.xml.jdkcatalog.resolve=strict
~~~

Do not confuse this property with `CatalogFeatures.Feature.RESOLVE` on application-created `CatalogResolver` instances. For application catalogs, configuring `RESOLVE=strict` directly keeps policy explicit and independent of the built-in catalog's fallback.

## 11. FEATURE_SECURE_PROCESSING and XML Processing Limits

`XMLConstants.FEATURE_SECURE_PROCESSING` (FSP) activates XML processing safeguards such as entity expansion caps and limits on resource-heavy constructs. FSP is a foundational defense, though its scope must be understood:

- The JDK enables FSP by default for DOM, SAX, validation, and transformation factories.
- Default FSP configuration still does not block external entity resolution.
- Explicitly invoke `setFeature(FEATURE_SECURE_PROCESSING, true)` to require an explicit secure-processing policy.
- StAX does not support FSP; configure DTDs, external entities, EAP, and resolvers directly.

If an application does not need DTDs, consider `jdk.xml.dtd.support=deny`. JDK 27 supports `allow`, `ignore`, and `deny`: `deny` rejects documents with DTDs; `ignore` skips DTDs; `allow` processes DTDs normally. This property can be set via system property or JAXP configuration file.

FSP and EAP do not replace processing limits. For untrusted XML, evaluate caps on entity expansion, total entity size, element depth, attribute count, and schema constraints tailored to your workload. Set thresholds according to the largest legitimate document your application supports.

## 12. Handling Errors When a Provider Does Not Support a Property

JAXP supports pluggable implementations via factory lookup. Never assume every third-party provider supports the exact same properties as the JDK's built-in provider.

Common exceptions when applying configuration:

| API | Possible Exceptions |
|---|---|
| `DocumentBuilderFactory.setAttribute` | `IllegalArgumentException` if the attribute is unrecognized |
| `SAXParser.setProperty` | `SAXNotRecognizedException` or `SAXNotSupportedException` |
| `SchemaFactory.setProperty` | `SAXNotRecognizedException` or `SAXNotSupportedException` |
| `Validator.setProperty` | `SAXNotRecognizedException` or `SAXNotSupportedException` |
| `TransformerFactory.setAttribute` | `IllegalArgumentException` if the attribute is unrecognized |
| `XMLInputFactory.setProperty` | `IllegalArgumentException` if the property is unsupported |

If a mandatory security property is unsupported by the provider, never swallow the exception and continue parsing untrusted XML. Fail pipeline initialization, switch to a compatible provider, or alter the processing design. Logging a warning while continuing with unrestricted parsing defeats the security configuration.

## 13. Policy Configurations by Use Case

| Requirement | Recommended EAP and Resolver |
|---|---|
| XML needing no external DTD/schema | Empty DTD and schema EAP; consider `jdk.xml.dtd.support=deny` |
| Requires only an approved internal DTD | Empty DTD EAP + strict Catalog/`EntityResolver` |
| XSD with local imports/includes | Empty schema EAP + strict Catalog/`LSResourceResolver` |
| XSLT using local stylesheets | Empty stylesheet EAP + strict Catalog/`URIResolver` |
| Allowing selected controlled HTTP schemas | EAP may permit `https`, yet a resolver/catalog is still needed to restrict specific hosts and URIs |
| StAX reading untrusted XML | Disable DTD/external entities, empty DTD EAP, and strict `XMLResolver` if using a resource allow-list |

If an application has multiple XML pipelines, apply settings on every factory/processor rather than hardening only an initial parser. For instance, a properly configured DOM parser might feed data into a separate `TransformerFactory` lacking EAP, leaving the pipeline exposed to external access.

## 14. XML External Access Review Checklist

- [ ] Identify whether XML may contain DTDs, external entities, `schemaLocation`, XSLT imports/includes, or `document()`.
- [ ] Explicitly determine which external resources, if any, are genuinely required.
- [ ] Set `ACCESS_EXTERNAL_DTD`, `ACCESS_EXTERNAL_SCHEMA`, and `ACCESS_EXTERNAL_STYLESHEET` appropriately.
- [ ] Use empty strings to deny all protocols when no external resources are needed.
- [ ] Never treat `file` or `https` as a per-file or per-host allow-list.
- [ ] Explicitly enable FSP on DOM, SAX, validation, and transformation factories.
- [ ] For StAX, disable DTDs and external entities; do not rely on FSP.
- [ ] Configure `SchemaFactory` and `Validator` separately, not just the parser.
- [ ] Configure `TransformerFactory` for both external DTDs and stylesheets.
- [ ] Use strict Catalog/resolvers for approved local resources.
- [ ] Never let a resolver return `null` for non-allow-listed URIs if fallback could fetch external resources.
- [ ] Verify the provider supports required security properties; fail if mandatory settings are rejected.
- [ ] Add processing limits to mitigate entity expansion and XML bombs.
- [ ] Test both permitted URIs and rejected URIs.

## References

- [Java API for XML Processing (JAXP) Security Guide — Java SE 27](https://docs.oracle.com/en/java/javase/27/security/java-api-xml-processing-jaxp-security-guide.html)
- [XMLConstants — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/XMLConstants.html)
- [DocumentBuilderFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html)
- [SAXParserFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/parsers/SAXParserFactory.html)
- [SchemaFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/validation/SchemaFactory.html)
- [Validator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/validation/Validator.html)
- [TransformerFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/transform/TransformerFactory.html)
- [XMLInputFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html)
- [CatalogFeatures — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/catalog/CatalogFeatures.html)
- [CatalogManager — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/catalog/CatalogManager.html)
- [CatalogResolver — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/catalog/CatalogResolver.html)
