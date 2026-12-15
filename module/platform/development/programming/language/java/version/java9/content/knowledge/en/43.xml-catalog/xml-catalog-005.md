# Integrating XML Catalog with SAX, DOM, StAX, XSLT, and XML Schema in Java 9+

## 1. Why Integrate XML Catalog?

An XML document, XSD file, or XSLT stylesheet may reference other resources by URI, such as a DTD, external entity, `xs:include`, `xs:import`, or `xsl:include`. If the parser fetches that URI over the network itself, the program depends on network connectivity, external servers, and runtime security policies.

An **XML Catalog** is a table mapping identifiers/URIs to known resources, usually packaged alongside the application. For example, a document references `https://example.invalid/note.dtd`, while the catalog maps it to `dtd/note.dtd` on disk. The parser uses the local copy without needing to fetch the external address.

Java has included the standard `javax.xml.catalog` API in the `java.xml` module since Java 9; this API still works on modern JDKs. No third-party resolver library is needed for common JAXP cases. XML Catalog solves **resource location**; it does not validate XML/XSD itself and does not replace XXE protections.

Processing flow:

```text
XML / XSD / XSLT with external reference
             |
       JAXP Processor
             |
      CatalogResolver
             |
   Look up system/public/uri
       /              \
    Found           Not found
      |                  |
  Local URI        strict: throw error
      |            continue: continue processing
Read resource      ignore: skip if supported
```

## 2. Components and Corresponding Attachment Points

- `CatalogFeatures`: configures catalog paths, matching policy, and handling of missing references.
- `CatalogManager.catalogResolver(...)`: creates a `CatalogResolver` from one or more catalog files.
- `CatalogResolver` implements **four current resolver interfaces**: SAX `EntityResolver`, StAX `XMLResolver`, XSLT `URIResolver`, and XML Schema `LSResourceResolver`. DOM uses `EntityResolver` via `DocumentBuilder`.

| Processor | Direct Integration Point | Typical Reference Type |
| --- | --- | --- |
| SAX | `XMLReader.setEntityResolver(resolver)` | DTD, external entity |
| DOM | `DocumentBuilder.setEntityResolver(resolver)` | DTD, external entity when building DOM |
| StAX | `XMLInputFactory.setXMLResolver(resolver)` | DTD/entity while reading stream |
| XSLT | `TransformerFactory.setURIResolver(resolver)`; when needed, `Transformer.setURIResolver(resolver)` | `xsl:import`, `xsl:include`, `document()` function |
| XML Schema (XSD) | `SchemaFactory.setResourceResolver(resolver)`; when needed, `Validator.setResourceResolver(resolver)` | `xs:include`, `xs:import`, schemas referenced during validation |

**Choosing how to attach:** **Direct** integration with a `CatalogResolver` is convenient when you only want it to apply to specific processors. **Declaring `javax.xml.catalog.files`** on a factory or system property is convenient if you want JAXP to use the catalog automatically; see Section 5. For transformers, set the resolver on `TransformerFactory` **before** compiling the stylesheet to handle `xsl:include`/`xsl:import`. For XSD, set it on `SchemaFactory` **before** `newSchema(...)`.

### Catalog Syntax

An XML Catalog uses the `urn:oasis:names:tc:entity:xmlns:xml:catalog` namespace. Common entries:

- `<system systemId="..." uri="..."/>`: maps a system identifier, commonly used for DTDs and external entities.
- `<public publicId="..." uri="..."/>`: maps a public identifier when the document declares `PUBLIC`.
- `<uri name="..." uri="..."/>`: maps a URI, commonly used for XSD, XSLT, and related resources.
- `<rewriteSystem>`, `<rewriteURI>`, or `<systemSuffix>`/`<uriSuffix>`: useful when rule-based handling of multiple URIs is needed, though prefixes/suffixes must be sufficiently specific.

The resolver searches matching `system` entries first; then it may consider `public` according to `prefer`; finally it checks `uri`. A relative `uri` in the catalog is resolved against the catalog file's location or `xml:base`, not an arbitrary working directory. The URI used as the lookup key must match the URI requested by the processor; relative references are sometimes normalized by parsers into absolute URIs.

## 3. Complete Example: All Five Processors Using One Catalog, Offline

The following example uses the standard API of **Java 17+**, compatible with the XML Catalog feature introduced in Java 9. The `example.invalid` URI is an intentionally non-functional illustrative address: the example's success proves the reference is mapped to a local resource. The XML file with a DTD merely demonstrates a real integration case; for new XML data, prefer XSD when structure and type validation are needed.

Create the directory structure:

```text
xml-catalog-demo/
├── catalog.xml
├── note.xml
├── CatalogDemo.java
├── dtd/
│   └── note.dtd
├── xsd/
│   ├── root.xsd
│   └── types.xsd
└── xsl/
    ├── main.xsl
    └── common.xsl
```

### 3.1. Declaring Mappings in `catalog.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog" prefer="public">
  <system systemId="https://example.invalid/note.dtd" uri="dtd/note.dtd"/>
  <uri name="https://example.invalid/types.xsd" uri="xsd/types.xsd"/>
  <uri name="https://example.invalid/common.xsl" uri="xsl/common.xsl"/>
</catalog>
```

The first mapping serves SAX/DOM/StAX, the second serves XSD, and the third serves XSLT. All three target URIs are relative to `catalog.xml`.

### 3.2. XML Document and Local DTD

**`note.xml`**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE note SYSTEM "https://example.invalid/note.dtd">
<note><text>&greet;</text></note>
```

**`dtd/note.dtd`**

```dtd
<!ELEMENT note (text)>
<!ELEMENT text (#PCDATA)>
<!ENTITY greet "Xin chào XML Catalog">
```

When the XML parser encounters `&greet;`, it needs the DTD content. The resolver supplies `dtd/note.dtd`, thereby resolving the `greet` entity into the string in the output.

### 3.3. Two XSD Files: `xs:include` Needs the Catalog

**`xsd/root.xsd`**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:include schemaLocation="https://example.invalid/types.xsd"/>
  <xs:element name="note">
    <xs:complexType>
      <xs:sequence><xs:element name="text" type="TextType"/></xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

**`xsd/types.xsd`**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:simpleType name="TextType">
    <xs:restriction base="xs:string"><xs:minLength value="1"/></xs:restriction>
  </xs:simpleType>
</xs:schema>
```

`SchemaFactory` loads `types.xsd` via the catalog mapping when compiling `root.xsd`; afterwards `Validator` validates elements `note` and `text` against `TextType`. Both XSDs here omit `targetNamespace`, following the rule for `xs:include` between no-namespace schemas.

### 3.4. Two XSLT Files: `xsl:include` Needs the Catalog

**`xsl/main.xsl`**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform" version="1.0">
  <xsl:include href="https://example.invalid/common.xsl"/>
  <xsl:output method="text" encoding="UTF-8"/>
  <xsl:template match="/"><xsl:call-template name="line"/></xsl:template>
</xsl:stylesheet>
```

**`xsl/common.xsl`**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform" version="1.0">
  <xsl:template name="line"><xsl:value-of select="/note/text"/></xsl:template>
</xsl:stylesheet>
```

When `TransformerFactory.newTransformer(...)` compiles `main.xsl`, `URIResolver` maps the URI in `xsl:include` to `xsl/common.xsl`. The example uses XSLT 1.0, within the scope supported by JAXP in the JDK.

### 3.5. Complete Java Program `CatalogDemo.java`

```java
import java.io.InputStream;
import java.io.StringWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.catalog.CatalogFeatures;
import javax.xml.catalog.CatalogManager;
import javax.xml.catalog.CatalogResolver;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.SAXParserFactory;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamReader;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.w3c.dom.Document;
import org.xml.sax.XMLReader;
import org.xml.sax.helpers.DefaultHandler;

public class CatalogDemo {
    public static void main(String[] args) throws Exception {
        Path xml = Path.of("note.xml").toAbsolutePath();
        CatalogFeatures features = CatalogFeatures.builder()
                .with(CatalogFeatures.Feature.RESOLVE, "strict")
                .build();
        CatalogResolver resolver = CatalogManager.catalogResolver(
                features, Path.of("catalog.xml").toAbsolutePath().toUri());

        // SAX: receives events and resolves external DTD via EntityResolver.
        SAXParserFactory saxFactory = SAXParserFactory.newInstance();
        saxFactory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        XMLReader saxReader = saxFactory.newSAXParser().getXMLReader();
        saxReader.setEntityResolver(resolver);
        saxReader.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        StringBuilder saxText = new StringBuilder();
        saxReader.setContentHandler(new DefaultHandler() {
            @Override public void characters(char[] ch, int start, int length) {
                saxText.append(ch, start, length);
            }
        });
        saxReader.parse(xml.toUri().toString());
        System.out.println("SAX: " + saxText.toString().trim());

        // DOM: builds tree and resolves DTD during parse().
        DocumentBuilderFactory domFactory = DocumentBuilderFactory.newInstance();
        domFactory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        domFactory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        DocumentBuilder builder = domFactory.newDocumentBuilder();
        builder.setEntityResolver(resolver);
        Document dom = builder.parse(xml.toFile());
        System.out.println("DOM: " + dom.getDocumentElement()
                .getElementsByTagName("text").item(0).getTextContent());

        // StAX: example with known DTD; DO NOT enable external entities for untrusted XML.
        XMLInputFactory staxFactory = XMLInputFactory.newFactory();
        staxFactory.setProperty(XMLInputFactory.SUPPORT_DTD, true);
        staxFactory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, true);
        staxFactory.setProperty(XMLInputFactory.IS_REPLACING_ENTITY_REFERENCES, true);
        staxFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        staxFactory.setXMLResolver(resolver);
        StringBuilder staxText = new StringBuilder();
        try (InputStream in = Files.newInputStream(xml)) {
            XMLStreamReader stax = staxFactory.createXMLStreamReader(xml.toUri().toString(), in);
            try {
                while (stax.hasNext()) {
                    if (stax.next() == XMLStreamConstants.CHARACTERS) {
                        staxText.append(stax.getText());
                    }
                }
            } finally {
                stax.close();
            }
        }
        System.out.println("StAX: " + staxText.toString().trim());

        // XSLT: resolver must be set before compiling xsl:include.
        TransformerFactory xsltFactory = TransformerFactory.newInstance();
        xsltFactory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        xsltFactory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
        xsltFactory.setURIResolver(resolver);
        Transformer transformer = xsltFactory.newTransformer(
                new StreamSource(Path.of("xsl/main.xsl").toFile()));
        StringWriter transformed = new StringWriter();
        transformer.transform(new DOMSource(dom), new StreamResult(transformed));
        System.out.println("XSLT: " + transformed.toString().trim());

        // XSD: resolver handles xs:include when creating Schema.
        SchemaFactory schemaFactory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);
        schemaFactory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        schemaFactory.setResourceResolver(resolver);
        Schema schema = schemaFactory.newSchema(Path.of("xsd/root.xsd").toFile());
        Validator validator = schema.newValidator();
        validator.setResourceResolver(resolver);
        validator.validate(new DOMSource(dom));
        System.out.println("XSD: hợp lệ");
    }
}
```

Commands to run in the `xml-catalog-demo` directory:

```bash
javac -encoding UTF-8 CatalogDemo.java
java CatalogDemo
```

Exact output for the dataset above:

```text
SAX: Xin chào XML Catalog
DOM: Xin chào XML Catalog
StAX: Xin chào XML Catalog
XSLT: Xin chào XML Catalog
XSD: hợp lệ
```

Verified against compiling and running on JDK 24; the code only uses APIs present in Java 17. In SAX, the `characters(...)` callback may be invoked multiple times so chunks must be appended; DOM retrieves text after the parser substitutes the entity; StAX reads `CHARACTERS` events; XSLT receives the already-parsed `DOMSource`; XSD validates the same DOM tree. All five steps use the exact same catalog mapping.

## 4. Integration Mechanics and API Selection in Real Applications

### SAX and DOM

`XMLReader.setEntityResolver` and `DocumentBuilder.setEntityResolver` are called **before** `parse(...)`. The resolver receives `publicId`/`systemId` and returns an `InputSource` for the local copy. SAX suits event-based processing of large data; DOM suits accessing/modifying the document tree. If using `SAXParser.parse(...)` with a handler rather than `XMLReader` directly, ensure the resolver is attached to the actual parser/reader being used.

### StAX

`XMLInputFactory.setXMLResolver` attaches the resolver for a pull parser; StAX can additionally pass `baseURI` and namespace, though `CatalogResolver` primarily matches the system identifier. The example **deliberately enables DTD and external entity support for a controlled file** to demonstrate mapping; this configuration is **unsuitable for untrusted XML data**. When external DTDs/entities are not needed, disable them (`SUPPORT_DTD=false` and `IS_SUPPORTING_EXTERNAL_ENTITIES=false`) instead of trying to resolve them.

### XSLT

`TransformerFactory.setURIResolver` handles references while compiling a stylesheet (`xsl:include`, `xsl:import`). If the stylesheet also calls `document(...)` at runtime, attach the resolver to the corresponding `Transformer` if needed. `URIResolver` handles stylesheet/XSLT resource URIs; parsing the input XML is a separate task, so the example supplies a `DOMSource` already resolved by the DOM parser. When the input is a `StreamSource` containing a DTD, you must also configure the corresponding parser or a shared catalog policy.

### XML Schema

`SchemaFactory.setResourceResolver` resolves `xs:include`/`xs:import` during the **`Schema` creation** phase. `Validator.setResourceResolver` resolves additional resources needed during the **validation** phase, depending on the source and configuration. Attaching the resolver only after `newSchema(...)` is too late for imports/includes inside the XSD files themselves. Set `namespaceAware=true` on DOM if processing XML with namespaces; also check that `targetNamespace`/`namespace` of imported/included schemas conform to W3C XML Schema rules.

### Lifecycle and Multithreading

`CatalogResolver` can be reused to unify mappings across multiple processing steps. However, do not assume parser, `DocumentBuilder`, `XMLStreamReader`, `Transformer`, or `Validator` instances are thread-safe across multiple threads; create/configure them per task according to the provider's thread-safety contract. Keep the catalog and accompanying resources in the deployment package, generating absolute URIs from `Path.toUri()` to avoid depending on the working directory.

## 5. Configuring JAXP to Use the Catalog Automatically Without Creating a Resolver Manually

When using the JDK's standard JAXP processors, you can declare the catalog file directly on the factory. DOM example:

```java
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setAttribute(
    CatalogFeatures.Feature.FILES.getPropertyName(),
    Path.of("catalog.xml").toAbsolutePath().toUri().toString()
);
DocumentBuilder builder = factory.newDocumentBuilder();
// Matching references will be looked up by JAXP via the catalog.
```

The snippet above is illustrative code requiring imports from `javax.xml.parsers`, `javax.xml.catalog`, and `java.nio.file`, followed by calling `builder.parse(...)` in your program. For SAX you can also set the `CatalogFeatures.Feature.FILES.getPropertyName()` property on `SAXParser`; for XSLT on `TransformerFactory`; and for XSD on `SchemaFactory`/`Validator` per their respective APIs.

A process-wide option is to pass the **absolute URI** of the catalog via JVM arguments (replace the path with your deployment machine's URI):

```bash
java -Djavax.xml.catalog.files=file:///opt/app/catalog.xml -Djavax.xml.catalog.resolve=strict CatalogDemo
```

`XMLConstants.USE_CATALOG` defaults to `true` on JDK JAXP processors; if the application disabled it, it must be re-enabled. Property-based configuration only takes effect when a valid catalog is supplied and the processor uses JAXP's catalog mechanism. The manual resolver approach in Section 3 is more self-contained and explicit when you want a separate catalog per pipeline. A custom resolver registered on a processor takes precedence over JAXP's automatic catalog resolver.

## 6. URI Miss Modes and Security

| `CatalogFeatures.Feature.RESOLVE` | When No Entry Is Found | Considerations |
| --- | --- | --- |
| `strict` | Throws `CatalogException` (may be wrapped by the parser API in another exception) | Recommended to catch missing dependencies and prevent unexpected fallback |
| `continue` | Lets the processor continue its default resolution mechanism | May result in network requests or file access if unrestricted |
| `ignore` | Attempts to skip the resource for some resolver interfaces | May leave data/DTD missing; with `LSResourceResolver`, `ignore` behaves like `continue` |

Prefer `strict` together with a controlled mapping list. JAXP external access restriction properties include:

- `XMLConstants.ACCESS_EXTERNAL_DTD`: controls protocols for reading external DTDs and entities.
- `XMLConstants.ACCESS_EXTERNAL_SCHEMA`: controls external schema references.
- `XMLConstants.ACCESS_EXTERNAL_STYLESHEET`: controls external stylesheet references.

The value `""` allows no **direct** access protocols; the example sets this value on each corresponding processor. **Very important point:** When a custom resolver returns a **non-null** source, `ACCESS_EXTERNAL_*` restrictions may no longer block that source itself. Therefore, include only trusted catalog files in the application, map only to permitted internal resources, never accept catalogs supplied by unknown users, and block networking at the system level when strict offline environments are required.

Safe settings depend on the data source:

1. **Untrusted XML, DTD not needed:** disable DTD/external entity processing; do not enable `IS_SUPPORTING_EXTERNAL_ENTITIES` just to use a catalog.
2. **Known XML needing a DTD:** use an allowlist catalog + `strict` and external access restrictions; limit entity size/count to prevent expansion attacks.
3. **XSD/XSLT with import/include:** map exact URIs, use `ACCESS_EXTERNAL_SCHEMA/STYLESHEET`, restrict file read permissions, and verify checksums/sources of distributed schema/stylesheet copies.

`XMLConstants.FEATURE_SECURE_PROCESSING` enables JAXP security limits, but **does not replace** the settings and checks above. For JAXP providers other than the JDK default, verify which properties/features are supported because a provider may throw an exception if it does not recognize them.

## 7. Diagnosing Common Errors

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `CatalogException` or URI not found error | Catalog key does not match `systemId`/`href`; wrong catalog path; missing entry | Print/log the actual URI requested by the processor; compare absolute/relative forms; check `xml:base` |
| Parser still attempts a network connection | Resolver not attached to the processor actually used; `RESOLVE=continue`; custom resolver returns `null` | Attach resolver **before** parse/compile; switch to `strict`, configure `ACCESS_EXTERNAL_*` |
| SAX/DOM reports undefined entity | DTD not loaded or entry does not match | Check `DOCTYPE`, `system` entry, local DTD read permissions |
| StAX does not expand `&greet;` | DTD/entity disabled, or entity references not replaced | For trusted XML only: check `SUPPORT_DTD`, `IS_SUPPORTING_EXTERNAL_ENTITIES`, and `IS_REPLACING_ENTITY_REFERENCES` |
| `xsl:include` still fails despite setting resolver | Set `URIResolver` on `Transformer` after `newTransformer(...)` | Register on `TransformerFactory` before compiling XSLT |
| `xs:include`/`xs:import` fails | Resolver set too late; invalid `namespace`/`targetNamespace` | Set on `SchemaFactory` before `newSchema`; verify URI and namespace |
| Works in IDE, fails when packaged as JAR | `file:` URI / working directory changed; resource files not distributed | Compute URI from deployment location; package catalog and dependencies with the app |

**Self-check exercise:** Change the `uri` of the `types.xsd` entry to a non-existent filename: the `Schema` creation step must fail. Restore the original file; change the `text` element's type in the XSD to a type that rejects the example string to demonstrate that `Validator` checks data independently of the catalog merely locating resources. Finally, test a new URI with no catalog entry under `strict` to verify the pipeline does not silently make external requests.

## 8. Applicable Standard References

- Oracle Java SE 17: [`javax.xml.catalog`](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/catalog/package-summary.html), [`CatalogResolver`](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/catalog/CatalogResolver.html), [`CatalogFeatures`](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/catalog/CatalogFeatures.html).
- Oracle JDK: [Use Catalog with XML Processors](https://docs.oracle.com/en/java/javase/24/core/use-catalog-xml-processors.html).
- Oracle JDK: [Java API for XML Processing (JAXP) Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html).