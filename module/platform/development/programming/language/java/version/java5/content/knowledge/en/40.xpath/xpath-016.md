# Controlling XML Parsing, External Entities, and Resource Access

XPath only queries an already-constructed XML tree. Before XPath can read nodes, the parser must parse the XML source; at that step the parser may encounter a DTD, entity, XInclude, or schema reference and attempt to access files or the network. If the parser automatically resolves external resources from untrusted data, the application may suffer XXE (XML External Entity), local file disclosure, SSRF, or excessive resource consumption.

In Java, JAXP provides standard APIs to configure parsers and control resource access. For DOM, you must harden the exact `DocumentBuilderFactory` used to create the `DocumentBuilder`; for SAX or StAX, you must configure the corresponding parser. Configuring one factory does not automatically protect other parsers in the application. The foundational examples in this lesson are Java 5 compatible; external access restriction attributes introduced in Java 7 are noted separately.

## 1. The Security Boundary Lies Before the XPath Step

An XML processing flow typically consists of these steps:

1. Receive XML bytes or characters from a request, file, message queue, or another service.
2. The parser parses syntax, processes entities, and produces DOM/SAX/StAX events.
3. The application runs XPath on the DOM tree or processes events.
4. The application converts the results into business data.

If step 2 is allowed to load external resources, impact can occur before the XPath expression ever runs. Therefore, access restrictions must be placed on the parser and XML components capable of resolving URIs.

XPath 1.0 in JAXP does not load external entities from an already-parsed DOM tree on its own. However, running XPath after an unsafe parse can still expose data that the parser already read into the tree. Protect the XML source right at the parse step rather than relying on whether the XPath expression filters out sensitive nodes.

## 2. Risks When Allowing External Resources

XML can declare a document type and entities:

```xml
<!DOCTYPE note [
  <!ENTITY company "Example">
]>
<note>&company;</note>
```

Internal entities like the one above can be a valid part of XML. Risk increases when an entity points to an external resource or is nested many times to expand into a huge amount of data.

| Risk | How it occurs | Possible impact |
| --- | --- | --- |
| XXE file read | External entity references a file URI | Contents of files readable by the process may be included in results |
| SSRF | External entity points to HTTP or an internal service | The parser issues requests from the application server's network |
| External DTD | The parser fetches a DTD from a URI in DOCTYPE | Unintended network access, dependency on external content |
| Entity expansion | Nested entities expand into a large amount of data | CPU, memory, or parse time spikes sharply |
| XInclude | The parser processes include directives and fetches referenced resources | Reading additional content outside the original document |
| Schema import/include | A schema references another schema via URI | Parser/schema compiler accesses external resources |
| XSLT import/document | A transformer loads another stylesheet or document | File reading, network access, or external resource consumption |

The severity of impact depends on process permissions, parser configuration, resolvers, network egress, and how the application returns errors or results to callers.

## 3. External General Entities and Parameter Entities

External general entities are typically referenced inside XML content. External parameter entities are used inside DTDs and can pull in additional declarations from an external source. Disabling only one of the two types is insufficient if the parser still processes the other.

Example illustrating a document that must not be parsed with a configuration allowing external entities:

```xml
<!DOCTYPE data [
  <!ENTITY external SYSTEM "file:///path/to/sentinel.txt">
]>
<data>&external;</data>
```

If the parser resolves this entity, it can read resources with the permissions of the process. An HTTP URI instead of a file URI can cause the parser to send a request over the network.

In applications processing user-supplied XML, the safe policy is usually to reject DOCTYPE completely. If business requirements mandate a DTD, allow only a controlled set of resources using an allowlist resolver; do not enable arbitrary URI loading.

## 4. Principles of Secure Configuration

A defensive parser configuration should perform all of the following simultaneously:

- Enable secure processing to instruct the provider to apply safe processing limits.
- Disable external general entities and external parameter entities.
- Disable loading external DTDs.
- Reject DOCTYPE if the application does not need a DTD.
- Disable XInclude if there is no explicit business requirement.
- Install an EntityResolver that rejects or explicitly maps permitted resources.
- On JAXP Java 7 or higher, restrict protocols for DTD/schema access using ACCESS_EXTERNAL attributes.
- Limit input size and processing time at the application layer.

`FEATURE_SECURE_PROCESSING` is one layer of defense, not a single switch replacing disabling external entities and external access. Provider defaults can vary; configuration must be set explicitly and tested on the actual provider.

## 5. Hardening DOM with the Java 5 API

`DocumentBuilderFactory` can configure features before creating a builder. The following example uses common JAXP/Xerces feature URIs to reject DOCTYPE and disable loading external entities:

```java
import java.io.IOException;

import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;

import org.xml.sax.EntityResolver;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

public final class SecureXml {

    private SecureXml() {
    }

    public static DocumentBuilder newSecureDocumentBuilder()
            throws ParserConfigurationException {
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);

        // Xerces feature: reject every DOCTYPE declaration.
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true);

        // Disable both kinds of external entities.
        factory.setFeature(
                "http://xml.org/sax/features/external-general-entities",
                false);
        factory.setFeature(
                "http://xml.org/sax/features/external-parameter-entities",
                false);

        // Do not fetch an external DTD.
        factory.setFeature(
                "http://apache.org/xml/features/nonvalidating/load-external-dtd",
                false);

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setEntityResolver(new EntityResolver() {
            public InputSource resolveEntity(
                    String publicId, String systemId)
                    throws SAXException, IOException {
                throw new SAXException(
                        "External entity resolution is disabled");
            }
        });
        return builder;
    }
}
```

Xerces feature URIs are used by many JDK providers, though not every XML provider is required to support every URI. If an important feature is unsupported, the factory may throw `ParserConfigurationException` or `IllegalArgumentException`; `setXIncludeAware()` may also throw `UnsupportedOperationException` if the provider does not support it. When processing untrusted data, fail closed: do not continue parsing with default settings after hardening fails.

`setXIncludeAware(false)` and `setExpandEntityReferences(false)` add control, but do not replace disabling external entities and external DTDs. In particular, `setExpandEntityReferences(false)` only affects how entity nodes are represented in the DOM; it should not be viewed as a measure preventing the parser from accessing the network or files.

The resolver in the example rejects every external entity with an exception. If a document has no DOCTYPE, the resolver does not need to access external resources. This policy is suitable when the application has no need for DTDs.

## 6. Parsing XML with a Hardened Builder

After configuring the factory, only use builders created from that configuration:

```java
import java.io.StringReader;

import javax.xml.parsers.DocumentBuilder;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;

String xml = "<books><book id='b1'>Java</book></books>";

DocumentBuilder builder =
        SecureXml.newSecureDocumentBuilder();
Document document = builder.parse(
        new InputSource(new StringReader(xml)));
```

If `DocumentBuilderFactory.newInstance()` is called elsewhere and parsed with a new builder, the secure configuration in `SecureXml` has no effect on that other builder. Create a clear pathway so that all untrusted XML sources go through hardened parsers.

Do not assign a user-supplied system ID to `InputSource` unnecessarily. A system ID can be used to resolve relative URIs in DTDs, entities, or schemas. If a base URI is needed for a valid document, obtain it from a trusted source and keep the resolver/ACCESS_EXTERNAL policy in place.

## 7. ACCESS_EXTERNAL Attributes Since Java 7

JAXP 1.5 added attributes to restrict protocols for external access. The constants `XMLConstants.ACCESS_EXTERNAL_DTD` and `XMLConstants.ACCESS_EXTERNAL_SCHEMA` exist since Java 7; therefore this code requires Java 7 or higher:

```java
DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();

factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

An empty string value means no external protocols are allowed to be accessed through the corresponding mechanism. Protocols such as `file` or `https` can be listed, but allowing an entire protocol is not equivalent to allowlisting a specific file. When specific local resources are needed, a resolver mapping approved URIs to packaged resources is generally safer and easier to control.

Providers that do not support an attribute may throw `IllegalArgumentException`. Do not ignore the error and proceed with a weaker configuration when parsing untrusted data. Verify the deployed JDK/provider and confirm that the attribute is applied successfully.

Java 5 and Java 6 do not have the ACCESS_EXTERNAL constants in `XMLConstants`. On those baselines, use compatible features, a rejecting resolver, and accept only tested parsers/providers. When running on modern Java, also keep the ACCESS_EXTERNAL attributes to provide an explicit protocol-control layer.

## 8. When Some Trusted DTDs or Schemas Are Needed

Some applications must read managed DTDs or schemas, such as internal XML documents following a contract version. There is no need to open full external resource access to handle this case.

Design an allowlist resolver:

1. Accept only known public IDs or system IDs.
2. Map each ID to a resource packaged inside the application or a controlled internal repository.
3. Reject any ID not in the allowlist.
4. Do not fetch URIs supplied by the input document itself.
5. Test both valid IDs and spoofed IDs.

For DTDs, use `EntityResolver` to return trusted content or throw `SAXException`. For XML Schema, use `LSResourceResolver` in `SchemaFactory`/`Validator` to map imports/includes to approved resources. The resolver should not forward input URIs to an HTTP client or open arbitrary files.

If the application does not truly need a DTD, the simplest policy is to reject DOCTYPE. If only XSD is needed, compile the schema from a trusted source ahead of time, restrict external access, and attach the created `Schema` to the parser instead of letting the input document choose an arbitrary schema.

## 9. Protecting SAX Parsers Separately

`SAXParserFactory` creates event-driven parsers independent of `DocumentBuilderFactory`. Therefore, you cannot assume DOM hardening automatically applies to SAX. Configure equivalent features on the exact SAX factory and install the resolver on `XMLReader`:

```java
SAXParserFactory factory = SAXParserFactory.newInstance();
factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true);
factory.setFeature(
        "http://xml.org/sax/features/external-general-entities",
        false);
factory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities",
        false);

XMLReader reader = factory.newSAXParser().getXMLReader();
reader.setEntityResolver(denyExternalEntities);
```

The code snippet uses the variable `denyExternalEntities`, an EntityResolver that rejects external entities as in the DOM section. In real code, import `javax.xml.parsers.SAXParserFactory`, `org.xml.sax.XMLReader`, and handle the corresponding configuration/parser exceptions.

If using SAX directly through an `XMLReader` obtained from another library, you must configure that exact reader. Do not configure one factory and then parse using a parser created from a different factory or provider.

## 10. StAX and Java Version Limitations

StAX is a pull parsing API, introduced to Java SE in Java 6; it is not part of the Java 5 baseline. If a modern application uses `XMLInputFactory`, the StAX provider's properties must be configured:

```java
XMLInputFactory factory = XMLInputFactory.newInstance();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, Boolean.FALSE);
factory.setProperty(
        "javax.xml.stream.isSupportingExternalEntities",
        Boolean.FALSE);
```

These two properties disable DTDs and external entities in StAX providers that support them. If the provider does not recognize a property, treat it as a configuration error and do not parse untrusted data. You can combine `XMLConstants.ACCESS_EXTERNAL_DTD` on JAXP 1.5/Java 7+ if supported by the provider.

Do not use this StAX snippet in source code that must compile on Java 5. Choose a parser matching the baseline and verify all security features on the actual implementation.

## 11. Schema Validation Can Also Access Resources

Enabling validation does not automatically make XML safe. DTD validation can trigger DTD loading; XSD can use import/include to reference other schemas. Create `Schema` from a trusted source and restrict external access on `SchemaFactory`:

```java
SchemaFactory schemaFactory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

schemaFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);

// JAXP 1.5 properties: Java 7+
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Schema schema = schemaFactory.newSchema(trustedSchemaSource);
DocumentBuilderFactory documentFactory =
        DocumentBuilderFactory.newInstance();
documentFactory.setNamespaceAware(true);
documentFactory.setXIncludeAware(false);
documentFactory.setExpandEntityReferences(false);
documentFactory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
documentFactory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true);
documentFactory.setFeature(
        "http://xml.org/sax/features/external-general-entities",
        false);
documentFactory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities",
        false);
documentFactory.setFeature(
        "http://apache.org/xml/features/nonvalidating/load-external-dtd",
        false);
documentFactory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
documentFactory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
documentFactory.setSchema(schema);
```

The ACCESS_EXTERNAL attributes in the example require Java 7+. The instance-parsing factory must still be hardened separately, even if SchemaFactory is already configured; a compiled schema does not automatically make the parser safe. `SchemaFactory` and `DocumentBuilderFactory.setSchema()` belong to JAXP available since Java 5. On Java 5/6, strict resolvers and tested providers are needed; do not omit controls merely because protocol attributes are not yet available.

The provided schema must be a trusted source managed by the application. Do not take arbitrary schema locations from input XML and load them directly. If the contract requires resolving import/include, use a resolver that maps approved URIs to local schemas.

## 12. XSLT and External Stylesheets Are a Separate Boundary

If the application uses XSLT, `TransformerFactory` can also load stylesheet imports/includes or documents via extension functions such as `document()`. Hardening the XML parser does not automatically lock down the transformer's access permissions.

On JAXP 1.5/Java 7+, restrict it separately:

```java
TransformerFactory factory =
        TransformerFactory.newInstance();
factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
```

Only allow external stylesheets and documents through a controlled resolver when genuinely needed. Do not treat `ACCESS_EXTERNAL_DTD` on DocumentBuilderFactory as a global setting for all XML APIs in the process.

## 13. Relation to XPath in Applications

A safe workflow should clearly separate two responsibilities:

- Parse XML with a hardened parser that restricts resource access.
- Compile and evaluate XPath on the constructed DOM.

Example:

```java
Document document = SecureXml.newSecureDocumentBuilder()
        .parse(inputSource);

XPath xpath = XPathFactory.newInstance().newXPath();
XPathExpression expression =
        xpath.compile("/library/book[@status='active']");

NodeList result = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);
```

XPath here only reads the DOM tree. It cannot undo the parser having already read an external file or sent a network request beforehand. If dynamic data is needed in predicates, use `XPathVariableResolver` instead of concatenating input into the expression; this is a separate XPath syntax defense complementing XML parser hardening.

For untrusted XML, avoid calling the `XPath.evaluate(expression, InputSource, returnType)` overload if you cannot control the internal parser that the XPath provider uses to build the tree. Parse the `InputSource` using a hardened `DocumentBuilder`, then evaluate on the `Document` object as shown in the example. This makes explicit which parser enforces the security policy.

## 14. Resource Limits and Error Handling

Disabling external entities does not eliminate all risks from large XML or deeply nested structures. Applications should:

- Set request/body size limits before parsing.
- Limit processing time at the request/job layer and have proper cancellation mechanisms.
- Use secure processing and entity/depth limits supported by the provider.
- Do not hold the entire DOM if only sequential reading is needed; consider hardened SAX or StAX.
- Do not log full sensitive XML or entity contents.
- Do not return stack traces, file paths, or internal parser details to clients.
- Monitor parse errors, parse duration, input sizes, and memory usage.

Some limits on entity counts, element depth, or token sizes are JDK/provider-specific properties and can change across versions. Verify the documentation for the deployed runtime; do not rely on property names unsupported by the provider.

If security configuration cannot be applied, stop parsing and report a clear operational error. Do not catch exceptions and continue with a default parser.

## 15. Testing Security Configuration

Tests must verify actual parser behavior, not merely verify that code calls setFeature. Use controlled test fixtures:

| Case | Expected result |
| --- | --- |
| Valid XML, no DOCTYPE | Parses successfully |
| XML with DOCTYPE when policy forbids DTD | Parse is rejected |
| External general entity pointing to sentinel file | File content is not read; parse is rejected or entity is unresolved per policy |
| External parameter entity | External DTD/entity is not fetched |
| HTTP URI in entity | No network request is issued |
| XInclude to external URI | Included content is not retrieved |
| Schema import to non-allowlisted URI | URI is not accessed |
| Large entity expansion | Blocked by policy/processing limits |
| Security feature unsupported by provider | Parser initialization fails closed |

Example fixture testing that DOCTYPE is rejected:

```java
String xmlWithDoctype =
        "<!DOCTYPE data [<!ENTITY x 'blocked'>]>" +
        "<data>&x;</data>";

try {
    SecureXml.newSecureDocumentBuilder().parse(
            new InputSource(new StringReader(xmlWithDoctype)));
    throw new AssertionError("DOCTYPE should have been rejected");
} catch (SAXException expected) {
    // Policy worked: parser rejected the document.
}
```

External file test fixtures should point to a harmless test-created sentinel file, not real configuration files or secrets. SSRF tests should use a mock server in the test environment and verify no request arrives. There is no need to send requests to real services to test the policy.

## 16. Common Mistakes

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Only enabling FEATURE_SECURE_PROCESSING | The provider may still permit some external access | Disable entities/DTD, restrict ACCESS_EXTERNAL, and test |
| Only calling setExpandEntityReferences(false) | Does not guarantee the parser will not load external entities | Configure external entity features and a resolver |
| Only disabling external general entities | Parameter entities or external DTDs may still be processed | Disable general, parameter, and external DTDs |
| Configuring DOM but using another SAX/StAX parser | The actual parser may still access resources | Harden every factory/reader used |
| Catching unsupported feature errors and ignoring them | The parser proceeds with an unknown configuration | Fail closed or select a tested provider |
| Allowing all file URIs because schemas reside on disk | XML can request reading other files under process permissions | Allowlist resolver for specific resources |
| Believing XInclude disables external entities | The two mechanisms have separate processing paths | Disable and test both |
| Enabling schema validation without restricting import/include | Schema compiler can access external URIs | SchemaFactory properties and LSResourceResolver |
| Only hardening the parser, ignoring XSLT | Transformer can still load external stylesheets/documents | Configure TransformerFactory separately |
| Parsing XML first and filtering with XPath later | External resources may already have been read during parse | Protect the parser before building the DOM |
| Allowing unbounded XML sizes | Can exhaust CPU/memory even when XXE is disabled | Limit input, time, depth, and entities |
| Using user-controlled systemId | Relative URIs can resolve unexpectedly | Only set a trusted base URI and use a resolver |

## 17. Practice Exercises

### Exercise 1 — Identifying the Right Boundary

An application parses XML into a DOM and then runs XPath. When must anti-XXE configuration be applied?

**Answer:** before parsing, on the DocumentBuilderFactory/DocumentBuilder that builds the DOM. XPath running afterward cannot undo external entities already read by the parser.

### Exercise 2 — External Entities

Why is disabling only external general entities insufficient?

**Answer:** the parser can still process external parameter entities or external DTDs. All external resolution paths must be disabled and appropriate resolvers/policies applied.

### Exercise 3 — DOCTYPE

An API does not need DTDs. What should the parser policy do?

**Answer:** reject DOCTYPE using the tested provider's disallow-doctype-decl feature; also disable external entities/DTDs and install a rejecting resolver.

### Exercise 4 — ACCESS_EXTERNAL

Since which Java version do the constants ACCESS_EXTERNAL_DTD and ACCESS_EXTERNAL_SCHEMA exist?

**Answer:** JAXP 1.5, available in Java 7 and later. Java 5/6 requires compatible features and a controlled resolver.

### Exercise 5 — Schema Import

A trusted XSD needs to import a local schema. Should the entire file protocol be opened?

**Answer:** no. Use an LSResourceResolver that maps the exact allowlisted schema; avoid granting broad file permissions for arbitrary URIs in XML/schemas.

### Exercise 6 — Multiple Parsers

DocumentBuilderFactory has been hardened, but the application also parses with SAX. What needs to be done?

**Answer:** separately configure SAXParserFactory/XMLReader and EntityResolver. Every actual parser must be controlled.

### Exercise 7 — Fail-Closed Testing

The provider does not support the disallow-doctype-decl feature. Should the application ignore the error and proceed?

**Answer:** no for untrusted data. Stop parser initialization or switch to a tested provider with an equivalent policy.

### Exercise 8 — Java and StAX

Can XMLInputFactory be used in a Java 5 baseline source?

**Answer:** no. StAX belongs to Java 6 and later; if used on a suitable runtime, disable SUPPORT_DTD and external entities on the exact StAX provider.

## Key Takeaways

- External entity risks occur while the parser parses XML, before XPath runs on the DOM.
- XXE can lead to file reading, SSRF, or external resource access; entity expansion can cause DoS.
- For DOM, configure DocumentBuilderFactory before creating the builder: secure processing, disable external general/parameter entities, disable loading external DTDs and XInclude.
- If DTDs are not needed, reject DOCTYPE; use an EntityResolver that rejects all external entities and fail closed when critical features are unsupported.
- setExpandEntityReferences(false) does not replace disabling external entities or DTDs.
- ACCESS_EXTERNAL_DTD/SCHEMA/STYLESHEET belong to JAXP 1.5, available since Java 7; Java 5/6 require compatible features and resolvers.
- Hardening DOM does not automatically protect SAX, StAX, SchemaFactory, or TransformerFactory; configure each actual parser/processor.
- Schema import/include and XSLT document/import are also resource access paths; use allowlist resolvers and restrict protocols.
- Limit size, depth, time, and test the parser on the exact deployed JDK/provider.
- Only run XPath after the XML source has been parsed with a secure configuration; use XPathVariableResolver for dynamic values.
