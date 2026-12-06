# Configuring the XML Parser to Restrict Resources and External Entities

Jackson XML lets you map XML to POJOs through XmlMapper. However, XmlMapper does not parse XML bytes with a completely standalone parser: it relies on StAX, specifically `XMLInputFactory` to create `XMLStreamReader`. Therefore, application protections must be placed at the exact parser layer used by XmlMapper.

A Jackson configuration that controls only Java types and property binding is not enough to prevent XML External Entity (XXE) attacks, DTDs, or entity expansion. You must configure StAX to disable DTDs and external entity resolution, reject external resource access, and limit input size and complexity. If the application also uses SAX, DOM, or XSD validation elsewhere, those parsers and factories must be hardened separately as well.

This lesson focuses on configuring a secure `XMLInputFactory`, wiring that factory into `XmlFactory`/`XmlMapper`, enforcing resource limits, handling schemas, and testing that malicious XML cannot read files or make network calls.

## 1. Jackson's XML Processing Flow

In Jackson Databind, `ObjectMapper` receives JSON through `JsonFactory`. For XML, `XmlMapper` uses `XmlFactory` and a StAX-based XML parser.

High-level read flow:

~~~text
HTTP body / file / InputStream
          |
          v
     XmlMapper
          |
          v
      XmlFactory
          |
          v
   XMLInputFactory
          |
          v
    XMLStreamReader
          |
          v
 Jackson XML parser adapter
          |
          v
   Databinding into POJO
~~~

`XMLInputFactory` determines the policy with which the StAX parser is created regarding DTDs, entities, resolvers, and certain XML-processing traits. If the mapper creates parsers using an unconfigured `XMLInputFactory`, security settings applied on another `SAXParserFactory` or `DocumentBuilderFactory` will not protect this read path.

Key point: **configure the exact XMLInputFactory passed into XmlFactory**. Do not just disable XXE on a different parser and assume XmlMapper is protected too.

### 1.1. XmlMapper Is Not an XML Parser Security Policy

`XmlMapper` handles mapping between XML tokens and Java objects. It does not automatically replace the underlying parser's security policy.

For example, annotations like `XmlElement`, `JacksonXmlProperty`, `JsonProperty`, or `XmlRootElement` primarily describe data structure. They are not mechanisms to forbid DTDs or block file access.

Similarly, `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` controls property mapping, not whether the parser loads external entities. Parser protection and model validation are two separate layers.

## 2. XML Risks That Must Be Restricted

XML has features useful for documents and legacy integrations that can be abused when input comes from external sources.

| Risk | How It Works | Potential Impact |
|---|---|---|
| External General Entity | Entity points to an external file or URL | Local file disclosure, SSRF, data exfiltration |
| External Parameter Entity | DTD references external resources during declarations | External resource loading, expanded XXE surface |
| External DTD | DOCTYPE references a DTD from a file or URL | External resource access, altered parsing |
| Entity Expansion | One entity expands into multiple nested entities | CPU or memory exhaustion |
| Billion Laughs | Multi-level entities generate exponentially growing text | DoS via expansion |
| Deep Nesting | XML has very deep element nesting | Stack, CPU, and memory exhaustion |
| Oversized Text/Attributes | A node or attribute holds huge character counts | Increased heap usage and processing time |
| Excessive Elements | Document has an enormous number of elements or attributes | CPU, object allocation, and memory exhaustion |
| External Schema/Include | XSD import/include or resolver fetches external schemas | Network access or external resource dependency |
| XInclude | A parser supporting XInclude inserts content from a URI | External resource read if enabled |

Not every StAX provider supports every XML feature the same way. For instance, XInclude appears more commonly in SAX/DOM pipelines than plain StAX. However, if the application has an XML preprocessing step using another parser, verify that pipeline too.

## 3. What Is XXE?

XML External Entity occurs when a document declares an entity referencing an external resource. The parser can substitute the entity with that resource's content while reading XML.

Example malicious document:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE user [
  <!ENTITY secret SYSTEM "file:///path/to/secret.txt">
]>
<user>
  <name>&secret;</name>
</user>
~~~

If the parser allows reading external general entities, the file content can be injected into the `name` value. If the system identifier points to a URL, the parser may issue network requests from the application server.

### 3.1. Local File Disclosure

An entity can reference local files that the server process has permission to read. When the parser replaces the entity with file contents, responses or logs may inadvertently leak that data.

Do not assume an attacker can only read files inside the application directory. The Java process may have permissions to read configurations, credentials, mounted files, or other files on the host.

### 3.2. Server-Side Request Forgery

If an external entity points to a URL, the parser can generate requests from the server's network. This can expose internal endpoints or trigger access to services that external clients cannot connect to directly.

A small XML request can cause the server to perform unexpected network activity. Therefore, blocking external entity resolution is an SSRF mitigation at the parser layer.

### 3.3. External Parameter Entities and DTDs

Parameter entities are used inside DTDs. A DTD can fetch additional declarations from external resources and then use those declarations to construct other entities. Blocking only one form of external general entity while leaving DTDs or parameter entities enabled can leave an attack path open.

If the application does not need DTDs, the simpler and safer policy is to disable DTD support completely.

## 4. Entity Expansion and Billion Laughs

XML allows defining entities that reference other entities. A maliciously crafted document can create multiple expansion layers, causing a tiny input to produce an enormous volume of text.

Condensed illustration of the idea:

~~~xml
<!DOCTYPE lolz [
  <!ENTITY a "ha">
  <!ENTITY b "&a;&a;&a;&a;">
  <!ENTITY c "&b;&b;&b;&b;">
]>
<root>&c;</root>
~~~

As depth and repetition counts grow, expanded content can grow rapidly. This attack is commonly called Billion Laughs.

Disabling DTDs prevents the parser from processing entity declarations in DOCTYPE under normal policy. If the system is forced to support an internal set of DTDs, a dedicated design using a catalog or resolver permitting only controlled resources is required, along with parser expansion limits. Do not enable unrestricted DTDs just to accommodate a legacy document.

## 5. Disabling DTDs and External Entities on XMLInputFactory

StAX defines two key properties:

- `XMLInputFactory.SUPPORT_DTD`: enables/disables DTD support.
- `XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES`: enables/disables external entity resolution.

For XML arriving from clients or untrusted sources, both should normally be set to `false`.

~~~java
XMLInputFactory inputFactory = XMLInputFactory.newFactory();

inputFactory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
inputFactory.setProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
        false
);
~~~

Do not disable only external entities while leaving DTDs active if the application has no need for DTDs. Disabling DTDs eliminates an entire class of unnecessary declarations and expansions.

### 5.1. Checking That the Provider Supports the Properties

`XMLInputFactory` can be supplied by the JDK or another StAX library such as Woodstox. Behavior and extended property sets can vary.

Check property support before configuring:

~~~java
if (!inputFactory.isPropertySupported(XMLInputFactory.SUPPORT_DTD)) {
    throw new IllegalStateException("StAX provider does not support disabling DTD");
}

inputFactory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
~~~

For the two core security properties, the application should fail startup if the provider does not support them or does not accept the desired values. Do not catch `IllegalArgumentException` and keep running as though the parser were secure.

### 5.2. Verifying Applied Values

Read the properties back after configuration:

~~~java
Object dtdValue = inputFactory.getProperty(XMLInputFactory.SUPPORT_DTD);
Object externalValue = inputFactory.getProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES
);

if (!Boolean.FALSE.equals(dtdValue)
        || !Boolean.FALSE.equals(externalValue)) {
    throw new IllegalStateException(
            "Unable to verify secure XML parser configuration"
    );
}
~~~

This checks the provider's configuration. It still needs to be complemented by real tests on `XmlMapper`, because what matters is that the mapper uses the exact configured factory.

## 6. Blocking External DTD Access with XMLConstants.ACCESS_EXTERNAL_DTD

Some JAXP providers support the `XMLConstants.ACCESS_EXTERNAL_DTD` property. An empty string value means no protocol is allowed to access external DTDs.

~~~java
if (inputFactory.isPropertySupported(XMLConstants.ACCESS_EXTERNAL_DTD)) {
    inputFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
}
~~~

This property is an additional defense layer. It does not replace `SUPPORT_DTD=false` and `IS_SUPPORTING_EXTERNAL_ENTITIES=false`. Support for the property in StAX depends on the provider; if unsupported, do not assume setting the property on another `SchemaFactory` or `DocumentBuilderFactory` affects `XmlMapper`.

For parser security, apply multiple compatible measures at the right parser boundary and test actual behavior rather than relying on a single property.

## 7. Using XMLResolver to Reject External Resources

`XMLInputFactory` allows attaching an `XMLResolver`. You can configure a resolver that rejects all external resource resolution attempts:

~~~java
inputFactory.setXMLResolver(
        (publicID, systemID, baseURI, namespace) -> {
            throw new XMLStreamException(
                    "External XML resource resolution is disabled"
            );
        }
);
~~~

A resolver provides an extra layer of defense if the parser tries to resolve resources. Combining it with disabling DTDs and external entities makes the policy clearer.

Do not return `null` expecting all providers to handle it identically. Some parsers may fall back to default resolution mechanisms. If the goal is forbidding external resources, throwing `XMLStreamException` provides clear fail-closed behavior.

### 7.1. If Certain Internal Resources Are Required

Some legacy systems require a controlled DTD or entity catalog. In that case, do not allow the resolver to access arbitrary URLs or files.

A restricted resolver should:

- Accept only allowlisted public/system IDs.
- Map IDs to internally packaged resources or fixed paths.
- Never fall back to the network when not found.
- Reject every ID outside the allowlist.
- Enforce size and version limits for served resources.

If there is no mandatory compatibility requirement, disabling DTDs and rejecting all external resources remains the simpler choice.

## 8. Creating XmlFactory and XmlMapper with the Hardened Factory

StAX configuration only takes effect if `XmlMapper` uses that exact `XMLInputFactory`.

Complete example for Jackson 2.x:

~~~java
import com.fasterxml.jackson.dataformat.xml.XmlFactory;
import com.fasterxml.jackson.dataformat.xml.XmlMapper;

import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

public final class SecureXmlMapperFactory {

    private SecureXmlMapperFactory() {
    }

    public static XmlMapper create() {
        XMLInputFactory inputFactory = XMLInputFactory.newFactory();

        setRequiredBoolean(
                inputFactory,
                XMLInputFactory.SUPPORT_DTD,
                false
        );

        setRequiredBoolean(
                inputFactory,
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
                false
        );

        if (inputFactory.isPropertySupported(
                XMLConstants.ACCESS_EXTERNAL_DTD
        )) {
            inputFactory.setProperty(
                    XMLConstants.ACCESS_EXTERNAL_DTD,
                    ""
            );
        }

        inputFactory.setXMLResolver(
                (publicID, systemID, baseURI, namespace) -> {
                    throw new XMLStreamException(
                            "External XML resources are disabled"
                    );
                }
        );

        XmlFactory xmlFactory = new XmlFactory(inputFactory);
        return new XmlMapper(xmlFactory);
    }

    private static void setRequiredBoolean(
            XMLInputFactory factory,
            String property,
            boolean expected
    ) {
        if (!factory.isPropertySupported(property)) {
            throw new IllegalStateException(
                    "StAX provider does not support property: " + property
            );
        }

        factory.setProperty(property, expected);

        Object actual = factory.getProperty(property);
        if (!Boolean.valueOf(expected).equals(actual)) {
            throw new IllegalStateException(
                    "StAX provider did not apply property: " + property
            );
        }
    }
}
~~~

Here:

1. Create `XMLInputFactory` using the provider available in the runtime.
2. Disable DTDs and external entities.
3. If supported by the provider, forbid external DTD protocols.
4. Attach a resolver rejecting external resources.
5. Pass the configured factory into `XmlFactory`.
6. Create `XmlMapper` using that `XmlFactory`.

Some constructors/builders may vary across Jackson XML versions. Use the API matching the project's dependency, while keeping the core principle: the configured factory must be the factory actually used by `XmlFactory`.

### 8.1. Do Not Create a Default XmlMapper Elsewhere

If the application has a secure `XmlMapper` bean yet another module manually creates `new XmlMapper()` to read file uploads, that second read path may bypass the security configuration.

Centralize mapper creation at the composition root or in a single factory. Dependency injection ensures services share the same controlled policy.

### 8.2. Complete Configuration Before Sharing the Mapper

A Jackson mapper can be reused once configuration is finished. Do not mutate factory properties or register extensions while the mapper is shared concurrently across requests.

`XMLInputFactory` and implementation providers may have their own thread-safety characteristics. Check the documentation of the provider in use; do not alter configuration after parsing begins. If a provider does not guarantee safe concurrent use, choose a reader/factory creation pattern supported by the provider and test concurrency.

## 9. XmlMapper with Normal DTOs

Example DTO:

~~~java
public class UserXml {
    private String id;
    private String name;

    public UserXml() {
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

XML:

~~~xml
<user>
  <id>U-100</id>
  <name>An</name>
</user>
~~~

Read with the hardened mapper:

~~~java
XmlMapper mapper = SecureXmlMapperFactory.create();

UserXml user = mapper.readValue(xml, UserXml.class);
~~~

Mapping continues working normally for XML that does not use DTDs or external entities. The parser policy does not alter databinding goals; it restricts XML features that could load external resources or consume excessive resources.

## 10. Limiting Input Size Before Parsing

Disabling XXE is not enough to protect against oversized XML. A document with no DTD can still contain millions of elements or a massive text node.

Limit input bytes at the HTTP/file boundary before passing to `XmlMapper`:

- Limit `Content-Length` if present.
- Limit actual bytes read because `Content-Length` can be absent or untrustworthy.
- If the request is compressed, limit the decompressed size as well.
- Apply timeouts for reading the body.
- Do not read an unbounded file entirely into `byte[]` or `String`.
- Apply separate batch/record limits if one document holds many items.

Example of a byte-limited `InputStream`:

~~~java
public final class LimitedInputStream extends FilterInputStream {
    private final long maxBytes;
    private long count;

    public LimitedInputStream(InputStream input, long maxBytes) {
        super(input);
        this.maxBytes = maxBytes;
    }

    @Override
    public int read() throws IOException {
        int value = super.read();
        if (value != -1) {
            count++;
            checkLimit();
        }
        return value;
    }

    @Override
    public int read(byte[] buffer, int offset, int length)
            throws IOException {
        int read = super.read(buffer, offset, length);
        if (read > 0) {
            count += read;
            checkLimit();
        }
        return read;
    }

    private void checkLimit() throws IOException {
        if (count > maxBytes) {
            throw new IOException("XML input exceeds configured size limit");
        }
    }
}
~~~

This bounded stream can be used when reading:

~~~java
try (InputStream raw = request.getInputStream();
     InputStream bounded = new LimitedInputStream(raw, 2_000_000)) {
    UserXml user = mapper.readValue(bounded, UserXml.class);
}
~~~

This is an illustrative example. In web applications, request body limits should be enforced early at the reverse proxy, server/container, and framework; the wrapper stream acts as an extra layer protecting data-reading code. Ensure the wrapper also handles `read(byte[])` and other overloads if the application uses `mark`/`reset` or `transferTo`.

## 11. Limiting Depth, Element Count, and Token Sizes

XML can exhaust resources even if total bytes are not huge. A document can contain:

- Many levels of nested elements.
- Huge numbers of sibling elements.
- Many attributes on a single element.
- Extremely long attributes or text nodes.
- Many namespace declarations.
- Repeated values causing the application to allocate massive numbers of objects.

Standard StAX does not offer a portable set of limits for all of these properties. Fine-grained limits usually depend on the provider.

If using Woodstox, check the input limits for your exact version, such as properties corresponding to:

- Maximum element depth.
- Maximum attributes per element.
- Maximum attribute size.
- Maximum children per element.
- Maximum element count.
- Maximum text length.

Properties typically reside under the `com.ctc.wstx` namespace, such as `com.ctc.wstx.maxElementDepth` or `com.ctc.wstx.maxTextLength`. Names, value types, defaults, and support vary by Woodstox version. Use constants from `WstxInputProperties` if provided by the dependency, check the documentation, and verify the property is applied.

Do not copy a list of properties onto any `XMLInputFactory` assuming they are standard StAX. The JDK StAX provider may not understand Woodstox extension properties.

### 11.1. Example of Provider-Specific Limit Configuration

With Woodstox, the configuration idea might look like:

~~~java
XMLInputFactory inputFactory = XMLInputFactory.newFactory();

// Extension properties depend on Woodstox and the version in use.
inputFactory.setProperty("com.ctc.wstx.maxElementDepth", 100);
inputFactory.setProperty("com.ctc.wstx.maxAttributesPerElement", 100);
inputFactory.setProperty("com.ctc.wstx.maxAttributeSize", 64_000);
inputFactory.setProperty("com.ctc.wstx.maxTextLength", 1_000_000);
~~~

The numbers above are only examples to illustrate setting limits, not thresholds suitable for every system. Choose values based on the schema and actual valid payload sizes. If a property is unsupported by the provider, the application must detect that at startup rather than silently ignoring it.

### 11.2. Multi-Layer Limits

A secure configuration should span multiple layers:

| Layer | Limits |
|---|---|
| Reverse proxy/API gateway | Request size, timeout, rate limit |
| Web server/framework | Body size, read timeout, decompression limit |
| InputStream wrapper | Actual byte count |
| StAX provider | Depth, element count, attribute/text size, entity limits |
| Jackson binding | Target types, unknown-property policy, collection handling |
| Application | Max item count, business limits, batch size |
| Runtime | Heap, CPU quota, concurrency, and request timeout |

No single property replaces all of these layers.

## 12. Configuring Woodstox and Choosing a StAX Provider

Jackson XML can use the JDK's built-in StAX provider or another provider on the classpath. Woodstox is commonly used in Jackson XML applications for performance and rich parser configurability.

If choosing Woodstox:

- Declare a dependency compatible with the Jackson XML version.
- Check the actual provider selected by `XMLInputFactory.newFactory()`.
- Set security properties before creating `XmlFactory`.
- Set provider-specific limits per the documentation of the version in use.
- Test on the exact production runtime, not just on a developer machine.
- Do not assume the JDK provider and Woodstox share the same extension properties.

You can check the provider:

~~~java
XMLInputFactory inputFactory = XMLInputFactory.newFactory();

System.out.println(inputFactory.getClass().getName());
~~~

This information is useful when investigating differences between local, test, and production environments. Avoid logging full configurations or internal paths unnecessarily.

## 13. Using XMLResolver with an Allowlist

If the application must load certain internal schemas or DTDs, you can build a resolver serving only controlled resources. Concept:

~~~java
inputFactory.setXMLResolver(
        (publicID, systemID, baseURI, namespace) -> {
            if ("urn:example:trusted-types".equals(systemID)) {
                return getClass()
                        .getResourceAsStream("/xml/trusted-types.dtd");
            }

            throw new XMLStreamException(
                    "XML external identifier is not allowed"
            );
        }
);
~~~

This example illustrates an allowlist by system ID. Check for null streams, close resources properly per lifecycle, and never fall back to the default resolver. If there are many resources, use an immutable allowlist map instead of scattered conditionals.

Do not rely on URL prefixes like `https://trusted.example/` as sufficient security if the URL could redirect, DNS could change, or the server could be compromised. Locally packaged resources are easier to control. If network resources are truly necessary, pre-fetch them through a controlled mechanism, validate content, and cache by version rather than letting the parser fetch them during deserialization.

## 14. XSD Validation Also Needs Its Own Security Policy

Some applications validate XML with XML Schema before passing it to `XmlMapper`. Schema validation is another parser/resource boundary. XSDs can contain imports/includes, and `SchemaFactory` can fetch referenced resources.

`SchemaFactory` configuration should restrict external access:

~~~java
SchemaFactory schemaFactory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI
);

schemaFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING,
        true
);

schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Schema schema = schemaFactory.newSchema(trustedSchemaSource);
~~~

Here:

- `FEATURE_SECURE_PROCESSING` asks the parser/schema processor to apply safe processing measures supported by the implementation.
- `ACCESS_EXTERNAL_DTD` blocks external DTD access.
- `ACCESS_EXTERNAL_SCHEMA` blocks external schema access over disallowed protocols.

If a schema requires imports/includes, supply controlled resources through a specific catalog or resolver. Do not reopen all protocols just to make the schema load succeed.

### 14.1. SchemaFactory Does Not Configure XMLInputFactory

Setting `ACCESS_EXTERNAL_SCHEMA` on `SchemaFactory` does not automatically configure the StAX factory used by `XmlMapper`. Conversely, disabling DTDs on `XMLInputFactory` does not replace `SchemaFactory` configuration.

Each component has its own responsibility. If the pipeline includes `SAXSource`, `DOMSource`, `Transformer`, or `Validator`, configure security on each corresponding factory.

### 14.2. XMLConstants.FEATURE_SECURE_PROCESSING Is Not a Universal StAX Property

`FEATURE_SECURE_PROCESSING` is typically used with JAXP factories such as `SchemaFactory`, `SAXParserFactory`, `DocumentBuilderFactory`, or `TransformerFactory` depending on implementation. Do not assume every `XMLInputFactory` supports this feature.

With StAX, use standard StAX properties for DTDs and external entities, `XMLResolver`, plus provider-specific limits. Check the actual API and provider.

## 15. If the Application Uses SAX or DOM Elsewhere

An application might use `XmlMapper` for one endpoint yet use `DocumentBuilderFactory` or `SAXParserFactory` to preprocess XML in another endpoint. Security settings must be applied along each path.

Example for a DOM parser:

~~~java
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
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);

factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

Feature URIs and attributes may vary by parser implementation. If a parser does not support a required security feature, fail startup or pick a supported provider; do not ignore the exception and proceed to parse untrusted XML.

This DOM code does not configure `XmlMapper`. It applies only if the application actually uses `DocumentBuilderFactory`. Jackson XML requires StAX configuration as shown in earlier sections.

## 16. XInclude and Transformer

XInclude is a mechanism that can insert content from other resources into XML when supported and enabled by the parser. StAX has no universal portable property equivalent to all XInclude settings in SAX/DOM. If the pipeline uses a parser supporting XInclude, disable that feature when unneeded.

Similarly, `TransformerFactory` can process external stylesheets or document functions in XSLT depending on implementation. If XML is transformed before entering `XmlMapper`, configure `TransformerFactory` separately:

- Enable secure processing.
- Restrict external DTD and stylesheet access.
- Do not let stylesheets freely access network or files.
- Use an allowlist resolver if mandatory dependencies exist.

Do not assume StAX settings will protect an earlier transform step.

## 17. Streaming and Processing Large XML

Reading XML with `XmlMapper` does not require holding the entire raw XML as a `String` before parsing. You can read from an `InputStream` to avoid creating a large string copy:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    UserXml user = secureXmlMapper.readValue(input, UserXml.class);
}
~~~

For large documents containing many independent records, consider streaming XML designs or processing element by element with `XMLStreamReader`. However, when driving StAX manually, the application must manage parser state and limit element counts.

Do not read an entire XML file into a `String` before parsing if size is unbounded:

~~~java
String xml = Files.readString(path);
UserXml user = mapper.readValue(xml, UserXml.class);
~~~

This creates large allocations and holds both the raw document and object graph in memory. If payloads are compressed, limit the decompressed size because a small compressed file can expand into massive XML.

### 17.1. One XML Document Can Contain Too Many Objects

Even when each element is small, a root can hold millions of records. Byte limits alone do not control how many objects get allocated. Enforce item count and batch size limits at the application layer, or use streaming to process records one by one and release references.

### 17.2. Do Not Let the Parser Read Indefinitely from the Network

For network streams, apply timeouts and read-duration limits. A client could send data very slowly or stall mid-tag, tying up threads and connections for a long time.

Parser limits control data structure; timeouts and concurrency limits control operational resources. These two groups complement each other.

## 18. Nulls, Encoding, and Other Input Rules

Parser security does not replace encoding and input-structure controls.

- Prefer UTF-8 XML if the contract permits.
- Verify encoding declaration and byte stream alignment.
- Do not silently ignore decode errors.
- Limit text/attribute length.
- Handle namespaces according to the defined schema.
- Explicitly validate the expected root element.
- Enable strict mapping if unknown fields must be rejected.
- Do not let the parser automatically load DTDs/schemas from input-controlled URIs.

If an API accepts only one specific XML schema, validate root name, namespace, and version before or inside the appropriate pipeline. Well-formed XML can still violate schemas or business rules.

## 19. Testing XXE on XmlMapper Itself

Do not only test that `XMLInputFactory` returns `false` for a property. Verify that `XmlMapper` actually uses that factory and does not disclose external data.

Example test using a temporary file containing a secret marker:

~~~java
@Test
void shouldNotExpandExternalFileEntity() throws Exception {
    Path secretFile = tempDir.resolve("secret.txt");
    Files.writeString(secretFile, "DO_NOT_DISCLOSE");

    XmlMapper mapper = SecureXmlMapperFactory.create();

    String xml = """
            <?xml version="1.0"?>
            <!DOCTYPE user [
              <!ENTITY secret SYSTEM "%s">
            ]>
            <user>
              <id>U-1</id>
              <name>&secret;</name>
            </user>
            """.formatted(secretFile.toUri());

    assertThrows(
            JsonProcessingException.class,
            () -> mapper.readValue(xml, UserXml.class)
    );
}
~~~

Depending on the StAX provider and how it reacts when DTDs are disabled, the parser may throw an error on DOCTYPE or undeclared entities. The security goal is that the marker inside the file never appears in the deserialized value. If a provider behaves differently, write an appropriate assertion while still confirming no file access occurs.

### 19.1. Testing SSRF with a Local Server

You can start a local HTTP server on a random port and craft an XML external entity pointing to that server. After parsing, verify the request counter remains 0.

There is no need to send requests out to the Internet in tests. A local server suffices to prove the parser performs no external fetches. Tests must run with the same provider and dependencies as production.

### 19.2. Testing DTDs and Entity Expansion

Add tests for:

- DOCTYPE with external general entity.
- External parameter entity.
- External DTD URL.
- Internal entity expansion.
- Excessively deep XML nesting.
- Text node exceeding limit.
- Too many elements or attributes.
- Input truncated mid-tag.
- Normal valid XML still reads properly.

Limit tests depend on the provider. Confirm the parser rejects inputs at the configured thresholds, not merely that properties were set.

## 20. Testing Factory Configuration

You can write a test checking core properties:

~~~java
@Test
void shouldDisableDtdAndExternalEntities() {
    XMLInputFactory factory = XMLInputFactory.newFactory();

    factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
    factory.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
            false
    );

    assertEquals(
            Boolean.FALSE,
            factory.getProperty(XMLInputFactory.SUPPORT_DTD)
    );

    assertEquals(
            Boolean.FALSE,
            factory.getProperty(
                    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES
            )
    );
}
~~~

This tests only factory configuration. The more important test remains parsing attack payloads through the `XmlMapper` built from that factory.

If the application selects Woodstox, add tests for extended properties and verify the actual provider class. Do not let local tests run with Woodstox while production runs a different JDK provider unchecked.

## 21. Error Handling When the Parser Rejects XML

When DTDs or external entities are blocked, the parser may throw `XMLStreamException`; Jackson XML typically wraps this error in a Jackson Core/Databind exception depending on when it occurs.

At the API layer, you should:

- Return a message stating the XML is invalid or contains unsupported constructs.
- Never return stack traces or internal file paths.
- Never expose full URLs/system IDs if they contain sensitive data.
- Log exception type, correlation ID, and parser location if available.
- Distinguish input errors from server parser configuration errors.
- Never automatically retry with a less secure mapper.

If a business-valid document is rejected because of a DTD, determine whether the DTD is truly mandatory. If so, use an allowlisted catalog/resolver and resource limits rather than re-enabling external access globally.

## 22. Secure Configuration by Data Boundary

An application can have multiple categories of XML:

| XML Source | Recommended Policy |
|---|---|
| User uploads | DTDs and external entities off; limit body, depth, text, element count |
| Partner webhooks | Disable external resolution; allowlist schema/version; timeouts and rate limits |
| Internal batch files | Disable DTDs if unneeded; limit size and record count |
| Legacy documents needing DTDs | Allowlist resolver/catalog, fixed local resources, parser limits, and separate tests |
| XML with XSD | `SchemaFactory` blocks external DTD/schema; managed schema imports/includes |
| XML via SAX/DOM/Transformer | Configure secure processing and external access on each separate factory |

Do not use a permissive parser policy just because one legacy source needs DTDs. Where possible, separate pipelines or mappers by trust boundary and purpose.

## 23. Common Configuration Mistakes

**Disabling external entities on SAXParserFactory while XmlMapper still uses default StAX.** Configuration must apply to the `XMLInputFactory` passed into `XmlFactory`.

**Disabling external entities while leaving unnecessary DTDs enabled.** Disable both `SUPPORT_DTD` and `IS_SUPPORTING_EXTERNAL_ENTITIES` for untrusted input.

**Swallowing IllegalArgumentException when setting security properties.** The parser may continue running with a weak configuration. For required properties, fail startup if the provider lacks support.

**Assuming ACCESS_EXTERNAL_DTD is supported by all StAX providers.** It is an additional defense layer; check `isPropertySupported` and use standard StAX properties.

**Assuming an XMLResolver returning null always blocks resources.** Fallback behavior depends on the provider. When forbidding external access, the resolver should reject explicitly.

**Treating FEATURE_SECURE_PROCESSING as a universal property for all factories.** That setting belongs to the corresponding JAXP processors; StAX needs dedicated properties and resolvers.

**Limiting only request bytes.** A small XML document can still be very deep or contain many entities/elements. Enforce structural limits at the provider and application layers.

**Configuring SchemaFactory while forgetting XmlMapper.** Schema validation and StAX databinding are two separate components.

**Testing the factory without testing the mapper.** Parse XXE fixtures through the exact `XmlMapper` used by the application.

**Using a default mapper in another code path.** Every endpoint reading untrusted XML must use the hardened factory.

**Enabling DTDs just to support one legacy file.** If necessary, isolate that flow and use an allowlist resolver rather than enabling external access for all inputs.

## 24. Implementation Workflow

When adding XML parsing to an endpoint or batch pipeline:

1. Identify the actual parsers: `XmlMapper`/StAX, SAX, DOM, XSD validator, or Transformer.
2. Choose the StAX provider and verify the production provider.
3. Disable `SUPPORT_DTD` and `IS_SUPPORTING_EXTERNAL_ENTITIES` on `XMLInputFactory`.
4. Configure `ACCESS_EXTERNAL_DTD` if supported by the provider.
5. Attach an `XMLResolver` rejecting external resources or serving only an internal allowlist.
6. Pass the configured factory to `XmlFactory` and create `XmlMapper`.
7. Limit request bytes, decompressed bytes, timeouts, and concurrency.
8. Set provider-specific limits for depth, element count, attribute size, and text size.
9. If using XSD, configure `SchemaFactory` separately with external access blocked.
10. If using SAX/DOM/XSLT elsewhere, configure each corresponding factory.
11. Write tests for XXE, SSRF, entity expansion, deep nesting, and oversized inputs on the production runtime.
12. Classify parser errors safely; never fall back to a less protective parser.

## 25. Conclusion

Jackson XML relies on StAX to read XML, so restricting DTDs and external entities must be configured on the `XMLInputFactory` used by `XmlFactory`. For untrusted inputs, disable `SUPPORT_DTD` and `IS_SUPPORTING_EXTERNAL_ENTITIES`, add `ACCESS_EXTERNAL_DTD` if supported by the provider, and set an `XMLResolver` rejecting all external resources. Then pass the configured factory into `XmlFactory` to build `XmlMapper`.

XXE protection is only one part of XML security. XML can still consume excessive resources via large documents, deep nesting, massive element counts, or oversized text/attributes. Combine transport-level body and decompression limits, StAX-provider parser limits, streaming where appropriate, and application-layer validation. If using XSD, SAX, DOM, or Transformer, configure security separately for each factory. Most importantly, test XXE payloads directly through the exact `XmlMapper` running in production to verify the parser truly neither reads files nor makes external network calls.

## References

- [Jackson Dataformat XML](https://github.com/FasterXML/jackson-dataformat-xml)
- [Jackson Dataformat XML — XmlFactory API](https://javadoc.io/doc/com.fasterxml.jackson.dataformat/jackson-dataformat-xml/latest/com/fasterxml/jackson/dataformat/xml/XmlFactory.html)
- [Jackson Dataformat XML — XmlMapper API](https://javadoc.io/doc/com.fasterxml.jackson.dataformat/jackson-dataformat-xml/latest/com/fasterxml/jackson/dataformat/xml/XmlMapper.html)
- [Java XMLInputFactory API](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html)
- [Java XMLResolver API](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLResolver.html)
- [Java XMLConstants API](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/XMLConstants.html)
- [OWASP XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html)
- [Woodstox StAX implementation](https://github.com/FasterXML/woodstox)
