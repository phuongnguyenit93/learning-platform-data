# JAXP and Hardened XML Configuration for Untrusted Data

XML is not automatically safe merely because it is parsed with Java's standard library. XML can declare external entities, external DTDs, XInclude, schema imports/includes, or external stylesheets. If a parser automatically fetches and processes those references, input data can cause an application to read local files, reach internal services, send outbound requests, or consume excessive CPU/memory.

JAXP (Java API for XML Processing) provides factories and processors to configure XML parsing, validation, and transformation. When accepting XML/XSD/XSL from users, network services, message queues, or untrusted files, explicitly enable `XMLConstants.FEATURE_SECURE_PROCESSING`, lock down external resource access using the `ACCESS_EXTERNAL_*` properties, disable DTDs/entities when business logic does not require them, and verify that the active provider enforces the settings.

This guide uses standard APIs documented for Java SE 27. JAXP APIs in `java.xml` are stable; basic security hardening requires neither preview flags nor third-party parser libraries.

## 1. Risks When Processing Untrusted XML

Valid XML constructs can produce dangerous behavior if a parser is allowed to resolve external references automatically:

| Risk | XML Construct | Potential Consequence |
| --- | --- | --- |
| XXE (XML External Entity) | External general entity pointing to `file:`, `http:`, or another URI | Reads process-accessible files, reaches internal networks, leaks data into parsed content |
| External parameter entity | Parameter entity inside a DTD referencing an external resource | Fetches remote DTDs or chains multiple external references |
| External DTD | `DOCTYPE ... SYSTEM "..."` | Parser fetches a DTD from disk or network before/during content parsing |
| Billion Laughs / entity expansion | Nested internal entities, each expanding into multiple others | Exhausts CPU/memory, potentially causing denial of service |
| XInclude | `xi:include` element | Reads and merges external resources into the XML infoset |
| External XML Schema | `schemaLocation`, `xs:include`, `xs:import` | Downloads schemas from URIs specified by the document or another schema |
| External XSLT | `xsl:include`, `xsl:import`, `document()`, or `xml-stylesheet` | Reads external stylesheets/documents during transformation |

Minimal XXE example:

```xml
<?xml version="1.0"?>
<!DOCTYPE account [
  <!ENTITY secret SYSTEM "file:///path/to/private.txt">
]>
<account>
  <owner>&secret;</owner>
</account>
```

If the parser resolves `secret`, the file's contents can be injected into the DOM tree, SAX text, or application data. Another payload pointing to an internal URL can make the server issue requests on the sender's behalf. Java code does not need to call `Files.readString()` or `HttpClient` for these accesses to occur: the XML processor itself can perform them.

## 2. JAXP Defense Layers

No single flag fits every JAXP API. Combine defense layers according to processor type:

| Mechanism | Purpose | Scope |
| --- | --- | --- |
| `XMLConstants.FEATURE_SECURE_PROCESSING` (FSP) | Instructs processor to enforce limits and secure-processing controls | DOM, SAX, Schema validation, XSLT, XPath; StAX does not support FSP |
| `XMLConstants.ACCESS_EXTERNAL_DTD` | Restricts protocols allowed for external DTDs and external entities | DOM, SAX, StAX, Schema, XSLT, and related processors |
| `XMLConstants.ACCESS_EXTERNAL_SCHEMA` | Restricts external schemas from `schemaLocation`, `import`, `include` | DOM/validation and `SchemaFactory`/`Validator` |
| `XMLConstants.ACCESS_EXTERNAL_STYLESHEET` | Restricts stylesheet PIs, XSLT import/include, and `document()` | `TransformerFactory`/XSLT |
| SAX entity features | Disables external general entities, external parameter entities, and external DTD loading | SAX and DOM parsers backed by provider SAX features |
| DTD support | Disables or rejects DTDs entirely | JDK-specific property or per-parser DOM/SAX/StAX settings |
| Resolver / catalog | Maps only known URIs to permitted local resources | SAX, DOM, StAX, Schema, and XSLT |

### Enabling FSP Explicitly

FSP is represented by:

```java
XMLConstants.FEATURE_SECURE_PROCESSING
```

On the JDK, FSP is enabled by default for DOM, SAX, validation, and transformation factories. However, **FSP enabled by default does not mean external connections are blocked**. JDK 27 keeps the default value of external access properties as `all` unless the application configures restrictions. Call `setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true)` directly on the factory to demand an explicit secure-processing policy, then configure the necessary external access properties.

StAX (`XMLInputFactory`) does not support FSP. For StAX, disable DTDs/external entities and set external access properties directly.

### Blocking External Access with Empty Strings

Standard properties:

```java
XMLConstants.ACCESS_EXTERNAL_DTD
XMLConstants.ACCESS_EXTERNAL_SCHEMA
XMLConstants.ACCESS_EXTERNAL_STYLESHEET
```

Values are comma-separated protocol lists. Examples:

| Value | Meaning |
| --- | --- |
| `""` | Allows no external protocols |
| `"file"` | Allows only the `file` protocol |
| `"file, jar:file"` | Allows files and files inside JARs |
| `"http, https"` | Allows HTTP and HTTPS |
| `"all"` | Allows all protocols; unsuitable for untrusted XML |

For untrusted XML input, the safe default policy is an empty string for all three properties. If business logic requires schemas or stylesheets, place trusted resources in local storage and use a catalog/resolver allow-list rather than opening access to arbitrary URIs inside XML.

## 3. Hardening DOM

DOM uses `DocumentBuilderFactory` to create `DocumentBuilder`. On JDK 27, `newDefaultNSInstance()` returns the JDK's built-in default provider with namespace awareness enabled. The example below blocks DTDs completely, disables external entities, disables XInclude, and blocks external DTDs/schemas.

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;

public final class SecureDom {
    private static final String DISALLOW_DOCTYPE =
            "http://apache.org/xml/features/disallow-doctype-decl";
    private static final String EXTERNAL_GENERAL_ENTITIES =
            "http://xml.org/sax/features/external-general-entities";
    private static final String EXTERNAL_PARAMETER_ENTITIES =
            "http://xml.org/sax/features/external-parameter-entities";
    private static final String LOAD_EXTERNAL_DTD =
            "http://apache.org/xml/features/nonvalidating/load-external-dtd";

    public static DocumentBuilder newBuilder()
            throws ParserConfigurationException {
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newDefaultNSInstance();

        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(DISALLOW_DOCTYPE, true);
        factory.setFeature(EXTERNAL_GENERAL_ENTITIES, false);
        factory.setFeature(EXTERNAL_PARAMETER_ENTITIES, false);
        factory.setFeature(LOAD_EXTERNAL_DTD, false);

        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        return factory.newDocumentBuilder();
    }
}
```

Each setting has a distinct role:

- `DISALLOW_DOCTYPE=true` rejects documents containing `DOCTYPE`, including internal DTDs. This is the strictest choice when the format needs no DTD.
- `EXTERNAL_GENERAL_ENTITIES=false` prevents resolving external general entities.
- `EXTERNAL_PARAMETER_ENTITIES=false` prevents resolving external parameter entities inside DTDs.
- `LOAD_EXTERNAL_DTD=false` prevents the parser from loading external DTDs.
- `ACCESS_EXTERNAL_DTD=""` blocks external protocols for DTDs and entity references.
- `ACCESS_EXTERNAL_SCHEMA=""` blocks schemas referenced from XML.
- `setXIncludeAware(false)` prevents merging XInclude resources.
- `setExpandEntityReferences(false)` affects how entity references appear in the DOM; it is supplementary only and does not replace disabling DTDs and external access.

If the application requires a controlled internal DTD, `DISALLOW_DOCTYPE=true` cannot be used since it rejects internal DTDs too. In that case, omit the disallow-DOCTYPE feature while still disabling external general/parameter entities, external DTD loading, and setting `ACCESS_EXTERNAL_DTD=""`, while retaining FSP and entity processing limits. Permit internal DTDs only when the format and business logic genuinely require them.

### Parsing XML from `String` or `InputStream`

Do not pass user-supplied strings directly to `DocumentBuilder.parse(String)`, because that overload treats the string as a URI for the parser to open. For XML received from a request body, use an application-controlled `InputStream`/`InputSource`:

```java
import java.io.StringReader;
import javax.xml.parsers.DocumentBuilder;
import org.xml.sax.InputSource;
import org.w3c.dom.Document;

String xml = "<order><id>ORD-100</id></order>";
DocumentBuilder builder = SecureDom.newBuilder();
Document document = builder.parse(new InputSource(new StringReader(xml)));
```

## 4. Hardening SAX

SAX uses `SAXParserFactory` and `SAXParser`/`XMLReader`. Configure the factory before creating the parser, then set the external access property on the parser and install a resolver rejecting unauthorized references.

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.ParserConfigurationException;
import javax.xml.parsers.SAXParser;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.SAXException;
import org.xml.sax.XMLReader;

public final class SecureSax {
    private static final String DISALLOW_DOCTYPE =
            "http://apache.org/xml/features/disallow-doctype-decl";
    private static final String EXTERNAL_GENERAL_ENTITIES =
            "http://xml.org/sax/features/external-general-entities";
    private static final String EXTERNAL_PARAMETER_ENTITIES =
            "http://xml.org/sax/features/external-parameter-entities";
    private static final String LOAD_EXTERNAL_DTD =
            "http://apache.org/xml/features/nonvalidating/load-external-dtd";

    public static XMLReader newReader()
            throws ParserConfigurationException, SAXException {
        SAXParserFactory factory = SAXParserFactory.newDefaultNSInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(DISALLOW_DOCTYPE, true);
        factory.setFeature(EXTERNAL_GENERAL_ENTITIES, false);
        factory.setFeature(EXTERNAL_PARAMETER_ENTITIES, false);
        factory.setFeature(LOAD_EXTERNAL_DTD, false);
        factory.setXIncludeAware(false);

        SAXParser parser = factory.newSAXParser();
        parser.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");

        XMLReader reader = parser.getXMLReader();
        reader.setEntityResolver((publicId, systemId) -> {
            throw new SAXException("External XML resource is not allowed");
        });
        return reader;
    }
}
```

`EntityResolver` acts as an additional defense layer here. It rejects any external resolution if the parser reaches that step. Do not write a resolver that returns `null` expecting to "reject": in SAX, `null` instructs the parser to proceed with default resolution. If specific trusted DTDs are required, the resolver must map only exact allow-listed URIs to local resources and reject everything else.

`SAXParser.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "")` applies the external DTD restriction to the created parser. Configuring one factory while instantiating parsers elsewhere may miss protections; centralize parser creation in a single factory/helper and audit all creation sites.

## 5. Hardening StAX

StAX uses `XMLInputFactory` to create `XMLStreamReader` or `XMLEventReader`. StAX does not support `FEATURE_SECURE_PROCESSING`; do not call `setProperty` with the FSP URI, and do not assume FSP protects StAX simply because other parsers use FSP.

```java
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import java.io.Reader;

public final class SecureStax {
    public static XMLInputFactory newFactory() {
        XMLInputFactory factory = XMLInputFactory.newDefaultFactory();

        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException(
                    "External XML resource is not allowed: " + systemId);
        });

        return factory;
    }

    public static XMLStreamReader newReader(Reader input)
            throws XMLStreamException {
        return newFactory().createXMLStreamReader(input);
    }
}
```

Key properties:

- `SUPPORT_DTD=false`: instructs StAX not to process DTDs.
- `IS_SUPPORTING_EXTERNAL_ENTITIES=false`: disables resolution of external parsed entities.
- `ACCESS_EXTERNAL_DTD=""`: blocks external DTD/entity protocols at the JAXP layer.
- `XMLResolver`: rejects external references if the processor invokes the resolver.

Java SE documentation requires StAX implementations to support `SUPPORT_DTD`, `IS_SUPPORTING_EXTERNAL_ENTITIES`, and `ACCESS_EXTERNAL_DTD` per their JAXP contracts. Nevertheless, unsupported properties or rejected values throw `IllegalArgumentException`. Never catch that exception and continue parsing with a weaker configuration.

## 6. Hardening XML Schema and Validator

External schemas can be loaded via `xsi:schemaLocation`, `xs:include`, or `xs:import`. If the application uses only schemas packaged alongside it, block all external DTDs/schemas during both schema compilation and instance validation.

```java
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.xml.sax.SAXException;
import java.io.StringReader;

public final class SecureSchema {
    public static SchemaFactory newFactory() throws SAXException {
        SchemaFactory factory = SchemaFactory.newDefaultInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        return factory;
    }

    public static Schema compileTrustedSchema(String trustedXsd)
            throws SAXException {
        return newFactory().newSchema(
                new StreamSource(new StringReader(trustedXsd)));
    }

    public static Validator newValidator(Schema schema)
            throws SAXException {
        Validator validator = schema.newValidator();
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        return validator;
    }
}
```

Configuring `SchemaFactory` protects XSD compilation, including imports/includes. Configuring `Validator` protects instance validation, where input documents may declare schema locations. If using `LSResourceResolver`, restrict it to trusted schemas. A resolver returning a non-`null` `LSInput` supplies content directly and bypasses external access restrictions; the resolver must enforce its own allow-list.

When local schemas are required, do not open `ACCESS_EXTERNAL_SCHEMA` to `"file"` for arbitrary disk access. Use a catalog or resolver mapping only known URIs to packaged resources; allowing `"file"` broadly can turn a user-controlled URI into an arbitrary file read.

## 7. Hardening XSLT and TransformerFactory

XSLT stylesheets can load resources via `xsl:include`, `xsl:import`, the `xml-stylesheet` processing instruction, or the `document()` function. `TransformerFactory` is a composite processor and may spin up internal parsers for XML/XSL. Enable FSP on the factory and block both external DTDs and stylesheets:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerConfigurationException;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.TransformerException;
import javax.xml.transform.Transformer;

public final class SecureXslt {
    public static TransformerFactory newFactory() {
        TransformerFactory factory = TransformerFactory.newDefaultInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
        factory.setURIResolver((href, base) -> {
            throw new TransformerException(
                    "External stylesheet/document is not allowed: " + href);
        });
        return factory;
    }
}
```

If trusted stylesheets are needed, configure an allow-listing resolver mapping imports/includes to local resources. Never return `null` to reject; `null` instructs the transformer to fall back to default resolution. Keep `ACCESS_EXTERNAL_STYLESHEET=""` to prevent providers from opening non-approved protocols.

Never enable `jdk.xml.enableExtensionFunctions=true` for untrusted stylesheets. Extension functions can invoke Java or third-party code; if genuinely required, allow them only for trusted stylesheets and review exposed functions individually.

## 8. Configuration Matrix by API

Do not apply an identical `setFeature` pattern blindly across every factory. Configure each API properly:

| API | FSP | External DTD / Entity | External Schema | External Stylesheet |
| --- | --- | --- | --- | --- |
| DOM `DocumentBuilderFactory` | `setFeature(FSP, true)` | `ACCESS_EXTERNAL_DTD=""`; disable DOCTYPE/general/parameter/external DTD | `ACCESS_EXTERNAL_SCHEMA=""` | Not directly applicable |
| SAX `SAXParserFactory`/`SAXParser` | `setFeature(FSP, true)` | Disable DOCTYPE/general/parameter/external DTD; parser property `ACCESS_EXTERNAL_DTD=""` | When validating against schema, configure `SchemaFactory`/`Validator` | Not directly applicable |
| StAX `XMLInputFactory` | FSP unsupported | `SUPPORT_DTD=false`, `IS_SUPPORTING_EXTERNAL_ENTITIES=false`, `ACCESS_EXTERNAL_DTD=""` | No dedicated schema property on `XMLInputFactory` | Not directly applicable |
| `SchemaFactory`/`Validator` | `setFeature(FSP, true)` on factory | `ACCESS_EXTERNAL_DTD=""` | `ACCESS_EXTERNAL_SCHEMA=""` | Not directly applicable |
| `TransformerFactory` | `setFeature(FSP, true)` | `ACCESS_EXTERNAL_DTD=""` | Not directly applicable | `ACCESS_EXTERNAL_STYLESHEET=""` |
| `XPathFactory` | `setFeature(FSP, true)` | Depends on internal parser and input source; keep FSP, EAP, and resolver strict | Depends on source processor | Depends on expressions and extension functions |

Configuration must happen before instantiating the processor (`DocumentBuilder`, `SAXParser`, `Validator`, `Transformer`) so the factory propagates policies down. Where multiple code paths instantiate parsers, standardize them behind shared helpers/factories.

## 9. JAXP Providers and Implementation Differences

JAXP is designed for pluggable providers. `newInstance()` or `newFactory()` uses the JAXP lookup mechanism, which can be influenced by system properties, `jaxp.properties`, service providers, and class loaders. That flexibility means security behavior depends on the actual runtime implementation.

| Factory Creation Method | Behavior |
| --- | --- |
| `DocumentBuilderFactory.newInstance()` | Uses the JAXP lookup mechanism to locate a provider |
| `DocumentBuilderFactory.newDefaultInstance()` | Uses the JDK's built-in default implementation |
| `DocumentBuilderFactory.newDefaultNSInstance()` | Uses the JDK's built-in default implementation with namespace awareness enabled |
| `SAXParserFactory.newInstance()` | Uses the JAXP lookup mechanism |
| `SAXParserFactory.newDefaultNSInstance()` | Uses the JDK's built-in default implementation with namespace awareness enabled |
| `XMLInputFactory.newFactory()` / `newInstance()` | Uses the JAXP lookup mechanism |
| `XMLInputFactory.newDefaultFactory()` | Uses the JDK's built-in default implementation |
| `SchemaFactory.newDefaultInstance()` | Uses the JDK's built-in default implementation for W3C XML Schema 1.0 |
| `TransformerFactory.newDefaultInstance()` | Uses the JDK's built-in default implementation |

For services parsing untrusted XML, using `newDefaultInstance()`/`newDefaultNSInstance()`/`newDefaultFactory()` where appropriate avoids unexpected provider substitution. If architecture requires a third-party provider:

1. Specify the provider and version under strict control.
2. Apply all security features and properties supported by that provider.
3. Read back values after setting via `getFeature`, `getAttribute`, `getProperty`, or `isPropertySupported` where exposed.
4. Run security tests against the exact deployed provider and version.
5. Fail startup or reject XML processing if mandatory settings are rejected.

Never catch and ignore `ParserConfigurationException`, `SAXNotRecognizedException`, `SAXNotSupportedException`, `IllegalArgumentException`, or `TransformerConfigurationException` during security setup. An unrecognized property means the application has failed to prove the parser is locked down as required.

JDK 27 also includes `jdk.xml.overrideDefaultParser`. Defaulting to `false`, the JDK uses its built-in default parser for internal parsers inside Transformer, Validator, and XPath even if a third-party parser sits on the classpath. Set this property to `true` only when intentionally substituting a third-party parser whose security configuration has been verified.

## 10. Centralized Configuration via a JAXP Configuration File

JAXP accepts settings on factories, via system properties, or via configuration files. Precedence from highest to lowest is:

1. Factory/processor APIs.
2. System properties.
3. Application-specified JAXP configuration file.
4. Default file `<java.home>/conf/jaxp.properties`.
5. Implementation defaults.

Example `jaxp-strict.properties` for an application needing neither DTDs nor external resources:

```properties
jdk.xml.dtd.support=deny
javax.xml.accessExternalDTD=
javax.xml.accessExternalSchema=
javax.xml.accessExternalStylesheet=
```

Launch the application with the configuration file:

```bash
java -Djava.xml.config.file=/etc/myapp/jaxp-strict.properties -jar app.jar
```

Or deny DTDs at the JVM level:

```bash
java -Djdk.xml.dtd.support=deny \
     -Djavax.xml.accessExternalDTD= \
     -Djavax.xml.accessExternalSchema= \
     -Djavax.xml.accessExternalStylesheet= \
     -jar app.jar
```

`jdk.xml.dtd.support` is a JDK-specific property, not a cross-provider standard JAXP API property. Values:

| Value | Behavior |
| --- | --- |
| `allow` | Permits parsers to process DTDs; default |
| `ignore` | Ignores DTDs |
| `deny` | Rejects documents containing DTDs with an error |

JDK 27 recommends `jdk.xml.dtd.support=deny` when the application needs no DTDs. If parser-specific flags such as `disallow-doctype-decl` for DOM/SAX or `SUPPORT_DTD=false` for StAX are already set, those per-parser settings govern behavior and the global `jdk.xml.dtd.support` property no longer takes effect for that parser.

The JAXP configuration file is read when the JAXP implementation initializes; do not edit the file after the first factory is created expecting running factories to reload. Factory-level API configuration has the narrowest scope and highest precedence, making it suitable for a specific component to enforce stricter rules than JVM-wide defaults.

## 11. Resolvers and Catalogs: Allowing Only Known Resources

Some applications require shared DTD/XSD/XSLT definitions yet must not let XML pick arbitrary URIs. In those cases, a resolver or XML Catalog maps known logical identifiers to local resources.

Corresponding resolver APIs:

| Processor | Resolver |
| --- | --- |
| DOM/SAX | `org.xml.sax.EntityResolver` |
| StAX | `javax.xml.stream.XMLResolver` |
| Schema validation | `org.w3c.dom.ls.LSResourceResolver` |
| XSLT | `javax.xml.transform.URIResolver` |

Rules for safe resolvers:

- Match URIs or public identifiers against an explicit allow-list.
- Return only packaged or controlled local streams/resources.
- Reject all unrecognized URIs; never return `null` to let the parser perform default resolution.
- Never allow the resolver to open arbitrary HTTP/HTTPS or `file:` URLs derived from XML input.
- Keep EAP strict; EAP does not restrict sources returned non-`null` by a resolver because the resolver itself actively supplied the resource.

The JDK provides an XML Catalog API and a built-in catalog for certain standard Java platform and W3C DTDs/XSDs. Catalogs avoid fetching public definitions over the network when only known schemas are needed. However, catalogs are not a reason to open general external access; `ACCESS_EXTERNAL_*` and catalog miss behavior must still be tightly controlled.

## 12. Safety Testing with a Local XXE Canary

Never test XXE by pointing at `/etc/passwd`, real secrets, or internal endpoints. Create a temporary file holding a synthetic marker, then submit XML referencing that file. If the marker appears in parsed output, the parser read the external entity and the test must fail.

The example below verifies that DOM and SAX reject `DOCTYPE` and that StAX does not expose the marker. The test uses only a local temp file and makes zero network requests.

```java
import java.io.StringReader;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import javax.xml.XMLConstants;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.XMLReader;

public class JaxpXxeSafetyTest {
    private static final String MARKER = "XXE_CANARY_DO_NOT_DISCLOSE";

    public static void main(String[] args) throws Exception {
        Path canary = Files.createTempFile("jaxp-xxe-canary", ".txt");
        try {
            Files.writeString(canary, MARKER);
            String xml = """
                    <?xml version="1.0"?>
                    <!DOCTYPE root [
                      <!ENTITY xxe SYSTEM "%s">
                    ]>
                    <root>&xxe;</root>
                    """.formatted(canary.toUri());

            testDomRejectsDoctype(xml);
            testSaxRejectsDoctype(xml);
            testStaxDoesNotExpandExternalEntity(xml);

            System.out.println("All XXE safety checks passed.");
        } finally {
            Files.deleteIfExists(canary);
        }
    }

    private static void testDomRejectsDoctype(String xml) throws Exception {
        DocumentBuilder builder = SecureDom.newBuilder();
        try {
            builder.parse(new InputSource(new StringReader(xml)));
            throw new AssertionError("DOM accepted a forbidden DOCTYPE");
        } catch (SAXException expected) {
            System.out.println("DOM rejected DOCTYPE");
        }
    }

    private static void testSaxRejectsDoctype(String xml) throws Exception {
        XMLReader reader = SecureSax.newReader();
        try {
            reader.parse(new InputSource(new StringReader(xml)));
            throw new AssertionError("SAX accepted a forbidden DOCTYPE");
        } catch (SAXException expected) {
            System.out.println("SAX rejected DOCTYPE");
        }
    }

    private static void testStaxDoesNotExpandExternalEntity(String xml)
            throws Exception {
        XMLInputFactory factory = SecureStax.newFactory();
        StringBuilder text = new StringBuilder();

        try (StringReader source = new StringReader(xml)) {
            XMLStreamReader reader = null;
            try {
                reader = factory.createXMLStreamReader(source);
                while (reader.hasNext()) {
                    int event = reader.next();
                    if (event == XMLStreamConstants.CHARACTERS
                            || event == XMLStreamConstants.CDATA) {
                        text.append(reader.getText());
                    }
                }
            } catch (XMLStreamException expected) {
                // Provider may reject DTD/entity at reader creation or during read.
            } finally {
                if (reader != null) {
                    reader.close();
                }
            }
        }

        if (text.toString().contains(MARKER)) {
            throw new AssertionError("StAX expanded an external entity");
        }
        System.out.println("StAX did not expose external entity content");
    }
}
```

`SecureDom.newBuilder()` and `SecureSax.newReader()` correspond to the configuration helpers from earlier sections. In the same project, place those helpers in separate classes or inline them as methods in the test class. `SecureStax.newFactory()` likewise refers to the helper defined in the StAX section.

Expected output:

```text
DOM rejected DOCTYPE
SAX rejected DOCTYPE
StAX did not expose external entity content
All XXE safety checks passed.
```

The StAX test does not force every provider to throw an exception: a provider may ignore DTDs/entities rather than rejecting the whole document. The security invariant checked is that the canary content is neither resolved nor present in output.

### Verifying External Schemas Are Blocked

Create a valid external schema so that, if loaded, it could be included successfully. With `ACCESS_EXTERNAL_SCHEMA=""`, `SchemaFactory` must reject reading that file:

```java
import java.io.StringReader;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.SchemaFactory;
import org.xml.sax.SAXException;

Path externalXsd = Files.createTempFile("external-schema", ".xsd");
try {
    String includedSchema = """
            <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
              <xs:simpleType name="LocalOnlyType">
                <xs:restriction base="xs:string"/>
              </xs:simpleType>
            </xs:schema>
            """;
    Files.writeString(externalXsd, includedSchema);

    String mainSchema = """
            <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
              <xs:include schemaLocation="%s"/>
            </xs:schema>
            """.formatted(externalXsd.toUri());

    SchemaFactory factory = SecureSchema.newFactory();
    try {
        factory.newSchema(new StreamSource(new StringReader(mainSchema)));
        throw new AssertionError("External schema access was not blocked");
    } catch (SAXException expected) {
        System.out.println("External schema access rejected");
    }
} finally {
    Files.deleteIfExists(externalXsd);
}
```

`SecureSchema.newFactory()` matches the `SchemaFactory` helper shown earlier. A similar test using an XSLT stylesheet with `xsl:include` pointing to a local file confirms `ACCESS_EXTERNAL_STYLESHEET=""` is enforced.

## 13. Verifying Configuration and Handling Provider Errors

A security setting only protects the pipeline if the provider honors it. For example, with StAX you can check property support beforehand and read back values afterward:

```java
XMLInputFactory factory = XMLInputFactory.newDefaultFactory();

if (!factory.isPropertySupported(XMLInputFactory.SUPPORT_DTD)
        || !factory.isPropertySupported(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES)
        || !factory.isPropertySupported(XMLConstants.ACCESS_EXTERNAL_DTD)) {
    throw new IllegalStateException(
            "StAX provider lacks required XML security properties");
}

factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");

if (!Boolean.FALSE.equals(
        factory.getProperty(XMLInputFactory.SUPPORT_DTD))) {
    throw new IllegalStateException("StAX DTD support is still enabled");
}
```

For DOM/SAX, `getFeature()` and `getAttribute()` can confirm applied values. Certain vendor-specific features carry no cross-provider compatibility guarantees. If a required feature is unrecognized or cannot be applied, halt XML input processing rather than ignoring the failure and continuing.

Common configuration exceptions:

| API | Error When Setting Is Unsupported |
| --- | --- |
| `DocumentBuilderFactory.setFeature` | `ParserConfigurationException` |
| `DocumentBuilderFactory.setAttribute` | `IllegalArgumentException` |
| `SAXParserFactory.setFeature` | `ParserConfigurationException`, `SAXNotRecognizedException`, `SAXNotSupportedException` |
| `SAXParser.setProperty` | `SAXNotRecognizedException`, `SAXNotSupportedException` |
| `XMLInputFactory.setProperty` | `IllegalArgumentException` |
| `SchemaFactory.setFeature/setProperty` | `SAXNotRecognizedException`, `SAXNotSupportedException` |
| `TransformerFactory.setFeature` | `TransformerConfigurationException` |
| `TransformerFactory.setAttribute` | `IllegalArgumentException` |

Never wrap configuration code in `catch (Exception ignored) {}`. These are security initialization failures, not ordinary XML payload errors.

## 14. Processing Limits and Mitigating XML Bombs

Disabling external entities prevents XXE and SSRF, yet does not eliminate all denial-of-service vectors. XML may contain deeply nested internal entities, excessive attributes, extreme element depth, or complex schemas.

FSP activates the JDK's processing limits. The JDK XML parser also exposes limits such as:

- `jdk.xml.entityExpansionLimit`: maximum entity expansions.
- `jdk.xml.entityReplacementLimit`: total nodes produced by entity replacements.
- `jdk.xml.totalEntitySizeLimit`: total size across entities.
- `jdk.xml.maxGeneralEntitySizeLimit`: size of a single general entity.
- `jdk.xml.maxParameterEntitySizeLimit`: size of a parameter entity.
- `jdk.xml.maxElementDepth`: maximum element nesting depth.
- `jdk.xml.elementAttributeLimit`: maximum attributes per element.

Default values are defined by the JDK and can change across versions. Tune them to the largest legitimate XML document your application handles; never set `0` intending to restrict, because for these processing limits non-positive values denote unlimited.

Do not pick huge thresholds just to let an XML-bomb test "pass." If input formats require no DTDs, rejecting DTDs outright via `jdk.xml.dtd.support=deny` or the per-API equivalent eliminates an entire attack class rather than merely bumping entity limits.

## 15. Policy Selection Workflow for Untrusted Data

1. **Identify the actual APIs used:** DOM, SAX, StAX, Schema validation, XSLT, or XPath. Each API has its own properties; StAX does not support FSP.
2. **Select providers explicitly:** prefer built-in default factories when external providers are unnecessary; if using another provider, test all features/properties on the exact deployed version.
3. **Enable FSP explicitly:** call `setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true)` on DOM/SAX/Schema/Transformer/XPath factories.
4. **Lock external access:** set DTD, schema, and stylesheet access to empty strings; allow needed URIs solely through a resolver/catalog allow-list.
5. **Disable DTDs/entities when unneeded:** apply `jdk.xml.dtd.support=deny` globally or disallow DOCTYPE / `SUPPORT_DTD=false` per API.
6. **Disable XInclude and external entities:** never rely on `setExpandEntityReferences(false)` as a standalone control.
7. **Apply resource limits:** keep FSP active and size processing limits to the largest valid input.
8. **Run canary tests:** use local temp files to verify external entities/schemas/stylesheets are never read; avoid calling internal network endpoints in tests.
9. **Fail closed:** if a provider rejects a mandatory security property, refuse XML processing or fail component startup.
10. **Track configuration changes:** re-test whenever upgrading the JDK, XML provider, XML library, class loader, or JAXP configuration file.

## 16. API Status and Java SE 27 References

| Component | Status |
| --- | --- |
| `XMLConstants.FEATURE_SECURE_PROCESSING` and `ACCESS_EXTERNAL_*` | Standard JAXP APIs, not preview |
| DOM/SAX/StAX/Schema/XSLT factory APIs | Standard APIs in module `java.xml` |
| `jdk.xml.dtd.support` and `jdk.xml.*` processing limits | JDK-specific properties, not cross-provider standard APIs |
| `newDefaultInstance()` / `newDefaultNSInstance()` / `newDefaultFactory()` | Standard APIs to select built-in default implementations since JDK 9/13 depending on factory |

- [Java API for XML Processing (JAXP) Security Guide — Java SE 27](https://docs.oracle.com/en/java/javase/27/security/java-api-xml-processing-jaxp-security-guide.html) — XXE, FSP, EAP, DTD, resolvers/catalogs, and processing limits.
- [XMLConstants — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/XMLConstants.html) — `FEATURE_SECURE_PROCESSING`, `ACCESS_EXTERNAL_DTD`, `ACCESS_EXTERNAL_SCHEMA`, `ACCESS_EXTERNAL_STYLESHEET`.
- [DocumentBuilderFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html) — DOM factory, features, attributes, and default provider.
- [SAXParserFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/parsers/SAXParserFactory.html) — SAX factory, features, and provider lookup.
- [SAXParser — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/parsers/SAXParser.html) — parser properties and `XMLReader`.
- [XMLInputFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html) — StAX properties, DTD, external entities, resolvers, and providers.
- [SchemaFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/validation/SchemaFactory.html) — schema compilation and external access restrictions.
- [Validator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/validation/Validator.html) — properties and resource resolvers during validation.
- [TransformerFactory — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/transform/TransformerFactory.html) — FSP, external DTD/stylesheet access, and `URIResolver`.
- [Transformer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/transform/Transformer.html) — transform sources/results and `URIResolver`.

For untrusted XML input, security settings must accompany the exact processor parsing the data. Enable FSP explicitly, lock down external DTD/schema/stylesheet access, disable DTDs and external entities where unnecessary, enforce allow-listing resolvers, and verify with local canary tests. If a provider refuses mandatory restrictions, reject processing rather than silently degrading protection.
