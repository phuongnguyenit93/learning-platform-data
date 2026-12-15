# Disable External Entities: Disabling XML External Entities to Prevent XXE

## 1. Why Must External Entities Be Disabled?

**XML (Extensible Markup Language)** is used in APIs, SOAP, office documents, configuration files, vouchers/invoices, integration messages, and many enterprise systems. An XML parser does not merely read tags and attributes: depending on its configuration, it can also process a **Document Type Definition (DTD)**, **entity** declarations, and references to external resources.

**XML External Entity (XXE)** is a class of risks that arise when a parser processes an untrusted XML document and is permitted to fetch or substitute content from an **external entity**. Consequences can include unauthorized file reading beyond business privileges, server-side network requests (SSRF), data leakage through error messages or side channels, and resource exhaustion. Specific outcomes depend on the parser, process permissions, operating system, network privileges, and how the application uses the parsed result.

For example, a service receives contract XML sent by a partner. If the service only needs elements such as `<contract>`, `<id>`, and `<amount>`, it has **no business reason** to allow the partner's XML to instruct the parser to load local files or access an arbitrary URL.

**Priority rule: if DTDs are not needed, reject DTDs and external entity resolution directly at the XML parser.** If DTDs are strictly required, you must design a dedicated policy covering resource sources, entity resolvers, resource limits, and compatibility testing; never toggle an arbitrary option and assume it is safe.

The lesson **"Disable external entities"** belongs to the **XML and XXE** chapter of the **Injection Prevention** module. The underlying problem mirrors SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection: untrusted data crosses a trust boundary and is interpreted as **active instructions**. In XML, those instructions can reside in DTDs, external entities, schema references, stylesheet imports, or other resource-loading mechanisms.

### Learning Objectives

After this lesson, the reader will be able to:

1. Distinguish XML elements/attributes, entities, DTDs, external general entities, and external parameter entities.
2. Understand why disabling **external entity resolution** and rejecting **DOCTYPE/DTD** reduces XXE risk.
3. Configure Java JAXP DOM, SAX, and StAX with a **fail-closed** policy for untrusted XML.
4. Recognize secondary processing paths via XSLT, XSD/schema, XInclude, XPath, JAXB, SOAP, and parser-wrapping libraries.
5. Understand the limitations of `FEATURE_SECURE_PROCESSING`, `setExpandEntityReferences(false)`, and network-level controls.
6. Build a test matrix verifying that the parser **does not read files, send network requests, or expand entities**.
7. Choose an appropriate design when the application genuinely needs to process DTDs or complex XML documents.

## 2. How Do Entities and DTDs Work in XML?

Ordinary XML can contain **predefined entities** such as `&amp;` to represent the `&` character or `&lt;` to represent `<`. The parser needs to process them to read valid XML text. These predefined entities **do not require file or network access**.

XML can also declare entities inside a DTD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE message [
  <!ENTITY greeting "Hello">
]>
<message>&greeting;</message>
```

Here `greeting` is an **internal general entity** with a literal value. If the parser allows DTDs and entity expansion, the text result of `message` may be `Hello`.

A larger issue is that DTDs allow an entity to reference an **external source**, depending on entity type and configuration:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE message [
  <!ENTITY sample SYSTEM "file:///tmp/xxe-lab-canary.txt">
]>
<message>&sample;</message>
```

This is an **illustrative lab test sample**: the dummy file `/tmp/xxe-lab-canary.txt` is created solely by the tester in an isolated environment. An insecure parser may attempt to read that path to substitute `&sample;`. A parser hardened under a "no DTD" policy must **reject the document immediately upon encountering `DOCTYPE`**, before reading any file.

Do not use real sensitive files, infrastructure metadata endpoints, or unauthorized network systems to "confirm XXE". A dedicated canary file and a fake HTTP endpoint in tests are sufficient.

### Key Concepts

| Component | Meaning | Relationship to XXE |
| --- | --- | --- |
| Element/attribute | Standard XML data structure | Tags themselves do not require resolving external entities. |
| Predefined entity | E.g., `&amp;`, `&lt;`, `&quot;` | Required for normal XML; not an external fetch. |
| Internal general entity | Entity defined in a DTD with an internal string | Can contribute to entity expansion DoS when nested/multiplied. |
| External general entity | Entity referencing an external resource, usable in content | Can lead to file read/SSRF if permitted by the parser. |
| External parameter entity | Entity used in DTD context, referenced with `%...;` | Can cause the parser to load additional DTDs or related resources. |
| External DTD | DTD declared via `SYSTEM`/`PUBLIC` | Parser may fetch external resources before or during parsing. |
| XInclude | `xi:include` mechanism handled by dedicated XML processing | Not a DTD entity; requires its own policy/options. |
| XSD/XSLT import | References to other schemas/stylesheets | Not an external general entity; an additional resource-loading surface. |

**Distinction:** "disable external entities" does not mean merely replacing `&file;` with an empty string. You must prevent the parser from **performing external fetches** and ensure no alternative path such as external DTDs/parameter entities remains active.

## 3. Exploitation Flow and Trust Boundaries

```mermaid
flowchart TD
    A["XML from HTTP, queue, file upload, partner"] --> B{"Parser allows DTD / external access?"}
    B -->|"Yes"| C["DTD / entity / resolver"]
    C --> D["Fetches external file or URL"]
    D --> E["SSRF, information disclosure, resource exhaustion"]
    B -->|"No: reject DOCTYPE + deny resolution"| F["Parse valid elements/attributes"]
    F --> G["Schema validation + authorization"]
    G --> H["Business processing with quotas"]
    A --> I["Input-size limit and timeout"]
```

Three points must be separated:

1. **Untrusted XML source:** client, uploaded file, database containing partner-submitted XML, queue, or integration system.
2. **XML parser sink:** `DocumentBuilder`, `SAXParser`, `XMLInputFactory`, SOAP libraries, or document-processing tools using an XML parser underneath.
3. **Effective privileges:** the parser holds the file read, network access, and resource privileges of the service process. The parser does not check whether "the XML sender is authorized to read this file" merely because the application authenticated the user.

If the service runs with broad permissions and can reach internal networks, XXE can reach beyond what the client is permitted to access through the API. **Reducing process privileges and restricting egress** provide defense in depth, but cannot replace parser configuration.

## 4. Preferred Security Policy: Reject DTDs and Block All External Resolution

For APIs that only need XML as data, the configuration should aim to:

- **Disallow `DOCTYPE`/DTD** if not required by business logic.
- **Disable loading external general entities**.
- **Disable loading external parameter entities**.
- **Disable loading external DTDs**.
- **Disallow XInclude from automatically reading resources** if unneeded.
- **Prevent schema/XSLT processors from fetching external resources** outside an approved policy.
- **Limit size, depth, element count, and processing time** according to actual requirements.
- **Fail closed** if the parser or library version does not support a mandatory security option.

| Policy | Benefit | Notes |
| --- | --- | --- |
| Reject DTD/DOCTYPE | Cuts off arbitrary entity declarations and many types of entity expansion | Preferred when business data does not need DTDs. |
| Disable external-general-entities | Reduces ability to expand external general entities | Does not alone block all parameter entities/external DTDs. |
| Disable external-parameter-entities | Reduces loading external parameter entities in DTDs | Must combine with DTD and external subset protections. |
| Disable load-external-dtd | Avoids loading external DTDs in non-validating parse, if supported by parser | Does not cover every resource-loading path. |
| Restrict ACCESS_EXTERNAL_DTD | Restricts allowed protocols when JAXP accesses DTDs/entities | Empty string typically indicates no external protocols allowed. |
| Disable XInclude | Prevents automatic include processing from documents | Separate option, distinct from DTD entities. |
| Secure processing + resource quotas | Reduces certain forms of resource exhaustion | Does not replace rejecting external resolution. |

**Crucial point:** feature support can vary by implementation, Java/JAXP version, runtime provider, or wrapping library. **Setting a property and ignoring exceptions is an anti-pattern.** If a mandatory safeguard cannot be applied, the system must refuse to use that parser or switch to a verified parser.

## 5. Java DOM: Configuring `DocumentBuilderFactory` Safely

In Java, much code uses `DocumentBuilderFactory` to obtain a `Document` from XML. This is a critical configuration point.

### 5.1. Anti-pattern: Default Parser for Untrusted XML

```java
// DO NOT use uncontrolled defaults for untrusted XML.
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
DocumentBuilder builder = factory.newDocumentBuilder();
Document doc = builder.parse(untrustedXmlInputStream);
```

On the surface, the code simply parses data. However, DTD, external entity, XInclude, and resource-limit behavior depends on the provider/runtime. Never **assume safety** simply because external requests were not observed on a developer machine.

### 5.2. Fail-Closed Pattern: Prohibit DOCTYPE and External Entities

Java 17 example using the JAXP API, appropriate when the application **does not need DTDs**:

```java
import java.io.IOException;
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;
import org.xml.sax.helpers.DefaultHandler;

public final class SafeDomXml {
    private SafeDomXml() {}

    private static DocumentBuilder newSafeBuilder() {
        try {
            DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();

            factory.setNamespaceAware(true);
            factory.setValidating(false);
            factory.setXIncludeAware(false);
            factory.setExpandEntityReferences(false);

            // Block DTD upfront: the most important policy
            // when business XML does not need DOCTYPE.
            factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true
            );

            // Additional layers in case configuration/parser changes.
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

            factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true
            );

            // JAXP: disallow external protocols from accessing DTD/schema.
            factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
            factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

            DocumentBuilder builder = factory.newDocumentBuilder();

            // Defense in depth: if the parser tries to resolve an external ID,
            // block it instead of selecting a file/network resource.
            builder.setEntityResolver((publicId, systemId) -> {
                throw new SAXException(
                    "External XML entity resolution denied"
                );
            });

            // Avoid printing parse errors to stderr by default;
            // handle errors consistently in the caller.
            builder.setErrorHandler(new DefaultHandler() {
                @Override
                public void fatalError(
                    org.xml.sax.SAXParseException error
                ) throws SAXException {
                    throw error;
                }
            });

            return builder;
        } catch (ParserConfigurationException
                 | IllegalArgumentException
                 | UnsupportedOperationException ex) {
            // Do not silently fall back to an unhardened parser.
            throw new IllegalStateException(
                "Secure XML parser configuration unavailable", ex
            );
        }
    }

    public static Document parse(InputStream xml)
            throws IOException, SAXException {
        if (xml == null) {
            throw new IllegalArgumentException("XML input missing");
        }
        // Caller must enforce byte cap and timeout before reaching here.
        return newSafeBuilder().parse(xml);
    }
}
```

### 5.3. Why Are Multiple Options Needed?

| Configuration in Example | Purpose |
| --- | --- |
| `disallow-doctype-decl = true` | Rejects documents containing DOCTYPE, including internal DTDs harmless to business logic. |
| `external-general-entities = false` | Prevents external general entities from being processed via normal expansion. |
| `external-parameter-entities = false` | Restricts external parameter entities within DTDs. |
| `load-external-dtd = false` | Prevents the parser from automatically fetching external DTDs in non-validating mode where applicable. |
| `ACCESS_EXTERNAL_DTD = ""` | Disallows external protocols when accessing DTDs/entities via JAXP. |
| `ACCESS_EXTERNAL_SCHEMA = ""` | Restricts external schema access if the parse path involves it. |
| `setXIncludeAware(false)` | Disables automatic XInclude processing. |
| `setExpandEntityReferences(false)` | Controls how DOM represents entity references in some parsers; **not a primary anti-XXE control**. |
| `FEATURE_SECURE_PROCESSING` | Requests parser-supported security limits/protections; DTD/external access must still be blocked explicitly. |
| Denying `EntityResolver` | Defense in depth if code attempts to resolve a public/system ID. |

**Do not "turn off" a configuration that failed.** If `setFeature` or `setAttribute` throws an error because it is unsupported, do not proceed to use `DocumentBuilderFactory.newInstance()` with defaults. A provider that does not support the application's policy must be excluded from parsing untrusted XML.

### 5.4. Remaining Limitations

- `setExpandEntityReferences(false)` does not guarantee blocking the parser from reading files/network before constructing the DOM; do not use it alone.
- `setValidating(false)` is not synonymous with "never fetch external DTDs" on every parser.
- `FEATURE_SECURE_PROCESSING` is not a universal "XXE off" switch; explicit policy for external access properties is still needed.
- `InputStream` can be very large or slow; timeouts/byte quotas must be enforced before/outside the parser.
- The XML parser does not verify whether the user is authorized to read business resources/records; authorization must still live at the service layer.
- In applications with multiple parse paths, a safe helper only protects the callsites that **actually use that helper**.

## 6. Java SAX: Blocking External Access in Event Streams

**SAX (Simple API for XML)** is an event-driven parser, useful when there is no need to hold an entire DOM in RAM. SAX is not automatically immune to XXE: if the parser still processes DTDs/external entities, the event stream can still originate from externally fetched data.

Java pattern using a DTD-rejection policy:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.XMLReader;
import org.xml.sax.helpers.DefaultHandler;

public final class SafeSaxXml {
    public static void parse(InputStream input) throws Exception {
        if (input == null) {
            throw new IllegalArgumentException("XML input missing");
        }
        SAXParserFactory factory = SAXParserFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setValidating(false);
        factory.setXIncludeAware(false);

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
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        XMLReader reader =
            factory.newSAXParser().getXMLReader();

        reader.setEntityResolver((publicId, systemId) -> {
            throw new SAXException(
                "External SAX entity denied"
            );
        });
        reader.setErrorHandler(new DefaultHandler() {
            @Override
            public void error(
                org.xml.sax.SAXParseException ex
            ) throws SAXException {
                throw ex;
            }

            @Override
            public void fatalError(
                org.xml.sax.SAXParseException ex
            ) throws SAXException {
                throw ex;
            }
        });
        reader.setContentHandler(new DefaultHandler());
        reader.parse(new InputSource(input));
    }
}
```

The example demonstrates **parser configuration**; `DefaultHandler` does not process business records here. In a real application, the handler must validate tags, attributes, element count/depth limits, and construct data only according to an approved schema.

**Implementation note:** `SAXParserFactory.setFeature(...)` may be unsupported by a provider. That must be treated as a **halting configuration error**, not a reason to drop the option. In SAX stacks where an `XMLReader` is created elsewhere, verify the final reader itself (and set external access restrictions on `SAXParser`/`XMLReader` where supported by the implementation), not just a factory that goes unused.

## 7. Java StAX: Do Not Assume Streaming Prevents XXE

**StAX (Streaming API for XML)** lets applications read events or tokens sequentially. Even though streaming avoids building a full DOM, the XML parser still decides whether to read DTDs/external entities.

Important properties in `XMLInputFactory`:

- `XMLInputFactory.SUPPORT_DTD`: set to `false` when the application does not need DTDs.
- `XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES`: set to `false` to block external entities.
- `XMLConstants.ACCESS_EXTERNAL_DTD`: when supported by the provider, set to the empty string to forbid external access protocols.
- `XMLResolver`: can be set to a resolver that actively rejects fetching external entities.

Fail-closed example with a provider supporting the required properties:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class SafeStaxXml {
    public static void parse(InputStream input)
            throws XMLStreamException {

        XMLInputFactory factory = XMLInputFactory.newFactory();

        try {
            factory.setProperty(
                XMLInputFactory.SUPPORT_DTD, Boolean.FALSE
            );
            factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
                Boolean.FALSE
            );
            factory.setProperty(
                XMLConstants.ACCESS_EXTERNAL_DTD, ""
            );
        } catch (IllegalArgumentException ex) {
            throw new IllegalStateException(
                "Secure StAX configuration not supported", ex
            );
        }

        factory.setXMLResolver(
            (publicId, systemId, baseURI, namespace) -> {
                throw new XMLStreamException(
                    "External StAX entity denied"
                );
            }
        );

        XMLStreamReader reader =
            factory.createXMLStreamReader(input);
        try {
            while (reader.hasNext()) {
                int event = reader.next();
                if (event == XMLStreamConstants.DTD) {
                    throw new XMLStreamException(
                        "DOCTYPE is not allowed"
                    );
                }
                // Process START_ELEMENT, CHARACTERS, etc. events
                // with dedicated schema and resource limits.
            }
        } finally {
            reader.close();
        }
    }
}
```

**Compatibility warning:** not every provider supports every property identically, and `SUPPORT_DTD = false` does not guarantee that every parser emits a DTD event for the application to reject. The code above checks the event when present, but **regression tests against the real parser are needed**: documents with DOCTYPE must be rejected per policy, or at minimum external access/entity expansion must be proven impossible if that is the accepted policy. If the requirement is strictly "all DOCTYPEs must be rejected", use a parser/preprocessor with verified DOCTYPE rejection; do not trust the two StAX properties alone.

If the parser does not support `ACCESS_EXTERNAL_DTD` and the service follows a fail-closed policy, change the provider/configuration or choose another verified parser; do not simply delete the configuration line and continue.

## 8. How Does XXE Differ from XPath Injection?

XML is often parsed and then queried using **XPath**. These two vulnerabilities lie at **two different trust boundaries**:

```text
Untrusted XML
    |
    v
[XML Parser] <-- XXE if DTD/external entities are enabled
    |
    v
DOM / event model
    |
    v
[XPath engine] <-- XPath injection if raw input is concatenated into expression
    |
    v
Business data / authorization
```

A parser hardened against XXE **does not automatically make a string-concatenated XPath expression safe**. Conversely, an XPath expression using safe variable binding **does not stop an earlier parser from reading an external DTD**.

Anti-pattern example at the XPath stage:

```java
// UNSAFE if rawUserId comes from the client.
String xpath = "/users/user[@id='" + rawUserId + "']";
```

Alternative approach: keep the XPath expression fixed and use an XPath variable resolver/parameter binding when provided by the API, or filter in Java over a safely parsed DOM. Also verify access permissions on the record, not just the expression value.

**Principle:** in a pipeline consisting of parser, validator, XPath, XSLT, and serializer, harden **every parser/evaluator** that has privileges to process untrusted data.

## 9. XSLT and `TransformerFactory`: Blocking `import`, `include`, and `document()`

**XSLT (Extensible Stylesheet Language Transformations)** can transform XML into HTML, text, or another XML document. A stylesheet can reference other stylesheets/resources via `xsl:include`, `xsl:import`, or the `document()` function depending on version and implementation. This is an external access surface **not limited to DTD entities**.

When an application uses Java JAXP `TransformerFactory`, external access protocols must be restricted:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.TransformerException;

public final class SafeXsltFactory {
    public static TransformerFactory newFactory() {
        TransformerFactory factory =
            TransformerFactory.newInstance();

        try {
            factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true
            );
            factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_DTD, ""
            );
            factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_STYLESHEET, ""
            );
        } catch (TransformerException
                 | IllegalArgumentException ex) {
            throw new IllegalStateException(
                "Secure XSLT configuration unavailable", ex
            );
        }

        factory.setURIResolver((href, base) -> {
            throw new TransformerException(
                "External stylesheet/document URI denied"
            );
        });
        return factory;
    }
}
```

**Do not confuse:** `ACCESS_EXTERNAL_STYLESHEET` restricts allowed protocols when the processor fetches external stylesheets/documents under JAXP policy. An actively denying `URIResolver` serves as an additional layer. Do not assume one XSLT engine behaves identically to another; check provider, version, extensions, and how stylesheets are supplied.

If an XML source is passed directly in a `StreamSource` for the transformer to parse, **the transformer may perform XML parsing itself**. Ensure restrictions actually apply to that parsing path. A clear alternative is to parse the input into a **DOM via `SafeDomXml`** and pass a `DOMSource` to the transformer, while using the hardened transformer to control XSLT.

**Do not allow users to submit raw XSLT stylesheets** to a high-privilege backend solely because external access is disabled: XSLT itself is a computationally capable and extensible language. For user-authored stylesheets, enforce separate policies on sources, extension functions, permissions, and resource limits.

## 10. XSD / `SchemaFactory`: Schema Sources Can Also Load Resources

**XML Schema (XSD)** supports `xs:include`, `xs:import`, and related references. In an XML validation system, schemas loaded from config files or URLs can result in **network/file access** if unrestricted.

Java JAXP provides `SchemaFactory`:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;
import org.xml.sax.SAXException;

public final class SafeXsdFactory {
    public static SchemaFactory newFactory() throws SAXException {
        SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI
        );

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );

        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        factory.setResourceResolver(
            (type, namespaceURI, publicId, systemId, baseURI) -> {
                throw new IllegalStateException(
                    "External schema resource denied"
                );
            }
        );

        return factory;
    }
}
```

With a **fixed, approved** schema stored by the server, the application can compile the schema from internal files/resources. If a schema needs imports/includes, consider a **catalog or allowlist resolver** that maps only approved identifiers to local resources, rejecting arbitrary URLs.

Consider the **validator** created from the schema: `Validator`/`ValidatorHandler` have their own properties and resource resolvers in JAXP. Do not assume restrictions on `SchemaFactory` cover every resource-loading path during validation. If validation accepts XML as a `StreamSource` and chooses a parser implicitly, inspect/harden that parser, or supply an already safely parsed source.

When an XML document carries `xsi:schemaLocation`, **never** treat the URL inside the document as an authorized directive to fetch a schema by default. Which schema is used must be decided by the application according to data type and approved version.

## 11. XInclude, JAXB, SOAP, and Wrappers: Inspect the Parser Actually Invoked

A system rarely has only a single call to `DocumentBuilder.parse`. XML is also read by:

- JAXB `Unmarshaller`, XML binding, and data serialization frameworks.
- SOAP/SAML/XML security stacks or web-service clients.
- SVG/document parsers, Office/XML processing tools, metadata extractors.
- XML-to-JSON converters, XPath/XQuery libraries, DOM traversal utilities.
- XSLT/Schema validation or plugins accepting `StreamSource`, `SAXSource`, or `DOMSource`.

For **JAXB**, configuring `Unmarshaller` does not automatically control every external fetch performed by the parser it creates implicitly. A more controllable approach is to create a securely configured `XMLStreamReader` or `SAXSource` and pass it into the unmarshaller, while also verifying library versions and all validation/attachment processing steps in the stack.

**XInclude** is a resource-loading mechanism independent of DTD external entities. On DOM/SAX factories, call `setXIncludeAware(false)` when unneeded. If another processor independently supports XInclude post-parse, that processor must also have an inclusion/resource-resolution policy.

A useful review principle:

> **Security configuration only takes effect on the parser/processor that actually processes the request bytes or source.**

It is insufficient for code to create a `SafeDomXml` and bypass it, letting a third-party library re-parse the original XML with default settings at a later stage.

## 12. Python and .NET: Same Principles, Different APIs

### 12.1. Python: Use `defusedxml` for Untrusted XML

Python has multiple XML parsers and wrappers with differing behavior. For low-trust XML, `defusedxml` provides replacement APIs suitable for many needs to reject dangerous DTDs/entities.

Example using `defusedxml.ElementTree`:

```python
from defusedxml.ElementTree import fromstring

def parse_partner_xml(raw_xml: bytes):
    if not isinstance(raw_xml, bytes):
        raise TypeError("XML body must be bytes")
    if len(raw_xml) > 1_000_000:
        raise ValueError("XML_TOO_LARGE")

    # Reject DTD, entity declarations, and external references.
    return fromstring(
        raw_xml,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True,
    )
```

This is not a reason to omit input limits or document structure validation. **Test against the exact deployed `defusedxml` version and XML backend**; parsing an extremely large or deeply nested document can still consume CPU/RAM in other processing layers.

If using `lxml` or another XML library, do not assume `defusedxml` parameters apply directly. Explicitly verify `resolve_entities`, `no_network`, `load_dtd`, validation, and resolvers in the actual parser's documentation. Enabling `no_network` alone does not automatically mean all local files are blocked.

### 12.2. .NET: `XmlReaderSettings` with DTDs Prohibited

C# example for an XML document that does not need DTDs:

```csharp
using System;
using System.IO;
using System.Xml;

public static class SafeXmlRead
{
    public static void Parse(string xml)
    {
        if (xml is null || xml.Length > 1_000_000)
            throw new ArgumentException("Invalid XML size");

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 1_000_000,
            MaxCharactersFromEntities = 10_000
        };

        using var reader = XmlReader.Create(
            new StringReader(xml), settings
        );

        while (reader.Read())
        {
            // Read or build bounded business data.
        }
    }
}
```

`DtdProcessing.Prohibit` rejects DTDs per policy. `XmlResolver = null` removes the resolver's ability to access external resources in this context. `MaxCharactersInDocument` and `MaxCharactersFromEntities` reduce resource exhaustion risk but do not replace prohibiting DTDs.

Default behaviors vary by API/.NET version; **explicit configuration and testing** are far more reliable than citing defaults from any given runtime. If using `XmlDocument`, `XDocument`, XSLT, or a wrapper API, inspect the actual XML reading path; a securely configured `XmlReader` can be passed to the corresponding API.

## 13. Resource Limits: Blocking Entity Expansion Is Not the Only DoS Risk

XXE is often discussed alongside **entity expansion attacks**. An XML document containing nested internal entities, or a massive XML structure, can exhaust CPU/RAM even without loading files or network resources.

If **DTDs are rejected completely**, many DTD-based entity expansion techniques will not work. However, the system must still consider other factors:

| Resource | Risk | Protection Mechanism |
| --- | --- | --- |
| XML byte count | Oversized request/file | Limit upload/request body/stream before the parser. |
| Element depth | DOM/business logic exhausts stack/RAM | Limit depth in parser/handler or validator. |
| Node/attribute count | Structure with excessive objects | Limit total nodes/attributes and record count. |
| Entity expansion | Content multiplication in DTD | Reject DTDs; if DTDs are mandatory, enforce expansion quotas. |
| External entity fetch | External file/network access | Deny resolution; supplementary network egress policy. |
| Parse time | Complex document or slow stream | Timeout, cancellation, worker quotas. |
| Schema/XSLT processing | Imports, recursion, complex transforms | Trusted sources only, quotas, and deadlines. |
| Concurrency | Many simultaneous parse tasks | Rate limits, queue/worker limits. |
| Logs/exceptions | Bloated error output or path leaks | Bounded logs and redaction. |

**No single flag solves all XML DoS.** Privilege reduction, quotas, and service/infra observability provide defense in depth. If XML is exceptionally complex or comes from adversarial sources, an isolated worker process/container with CPU, memory, file descriptor, and network limits may be required.

### Setting Limits Before and After the Parser

- **Before:** HTTP body/upload max size, read deadline, valid content type/schema, routing to the exact hardened XML parser.
- **During:** block DTDs, external access, entity expansion; limit event/element count/depth and processing rate per library capabilities.
- **After:** validate data structure/business values and record permissions; do not trust every parsed field as authorized.
- **Infrastructure:** restrict egress/network, file permissions, CPU/memory/concurrency, and alert on spikes in parse errors.

## 14. What If Business Logic Genuinely Needs DTDs?

Some legacy systems use DTDs to validate documents or support internal entities. In those cases, a "ban all DTDs" policy cannot be applied directly, yet **you should not enable all external entities by default** just to make the application run.

Priority order for handling this:

1. **Redesign the contract** if possible: migrate to server-managed XML Schema/JSON Schema, replacing document entities with explicit data or a newer format version.
2. If internal DTDs/entities are needed, evaluate whether the parser supports allowing a very narrow subset with **no external access** and entity expansion limits. Do not remove the DOCTYPE ban without thorough testing.
3. If **trusted** external DTDs/XSDs are needed, use an allowlist catalog/resolver mapping specific identifiers to local resources packaged with the application.
4. Never accept `SYSTEM`/`PUBLIC` URLs from user documents and fetch them externally.
5. Enforce quotas on DTD size, entity count, recursion, depth, CPU/RAM, and timeout; isolate processing in a low-privilege worker if needed.
6. Track which administrators may modify DTDs/catalogs and dependency update pipelines; protect files from user upload/overwrite.
7. Test both valid and rejected cases on the exact provider/version; do not extrapolate from dev environments.

**Do not return `null` from an `EntityResolver` to "reject" an external reference** if the API treats `null` as a signal for the parser to continue with default resolution. To fail closed, the resolver should throw an explicit exception or return a contract-controlled safe source, while underlying access properties remain restricted.

## 15. Test Matrix Against XXE and External Entity Resolution

Test using minimal XML documents in an **isolated QA environment**, with a canary file and a fake HTTP server owned by the test team. Never attempt to read real system files, cloud metadata resources, or unauthorized internal URLs.

| Test Case | XML/Condition | Expected Result |
| --- | --- | --- |
| Valid XML without DTD | `<order><id>42</id></order>` | Parses and passes business validation. |
| Predefined entity | `<name>A &amp; B</name>` | Parser reads text `A & B` accurately. |
| Internal DOCTYPE | DTD declaring a literal entity | **Rejected** if policy disallows DTDs. |
| External general entity | `SYSTEM` pointing to dummy canary file | Rejected; file is **not** read. |
| External parameter entity | DTD referencing a fake resource | Rejected; resource not fetched. |
| External DTD | DOCTYPE pointing to fake HTTP server | Rejected; server records zero requests. |
| File URI | `file:///tmp/xxe-lab-canary.txt` | File not opened; path absent from response. |
| HTTP URI | Test fake endpoint URL | Zero DNS/network requests generated. |
| Lookalike host URL | Syntactically valid DTD system ID test | Still rejected; do not rely on ambiguous string allowlists. |
| `PUBLIC` external ID | DOCTYPE with public/system identifiers | Not resolved. |
| Nested entity expansion | DTD with multiple internal entities | DTD rejected prior to expansion. |
| Unclosed XML tag | Malformed XML | Controlled parse error, no file/path leaks. |
| Deeply nested XML | Many nested elements | Blocked by depth quota; service does not hang. |
| Large node/attribute count | Bloated XML | Blocked by size/node limits. |
| Oversized body | Exceeds max bytes | Rejected before or during streaming. |
| Slow request stream | Byte-by-byte trickle | Blocked by timeout/read deadline. |
| XInclude | Document contains `xi:include` | Includes not auto-fetched per policy. |
| External XSD import | Schema attempts to fetch fake HTTP resource | No fetch; validation fails closed. |
| `xsi:schemaLocation` | Caller suggests external schema URL | Parser/validator uses only registry schemas. |
| XSLT include/import | Stylesheet references remote file | Blocked by `ACCESS_EXTERNAL_STYLESHEET`/resolver. |
| XSLT `document()` | Stylesheet attempts to read fake resource | No external access per policy. |
| SAX pipeline | Same XML file via SAX | SAX parser itself blocks, not only DOM. |
| StAX provider | Same DOCTYPE via StAX | No external access/expansion; rejects DTD if required by policy. |
| JAXB/serialization | XML passes through wrapper | No unhardened default parser present. |
| Different parser provider | Swap runtime/classpath provider | Tests verify mandatory features and properties apply. |
| Unsupported security property | Mock provider reports unsupported | Service fails closed; does not use default parser. |
| Data stored in DB | Client-submitted XML from earlier | Still untrusted when parsed later. |
| Valid offline XSD | Trusted schema in registry | Validates successfully, zero network. |
| Cross-tenant data | XML contains another tenant's ID | Authorization rejects despite safe XML parse. |
| Concurrent parse | Many XML documents simultaneously | Queue/concurrency limits take effect. |
| Logging | DTD payload contains dummy path | No stack trace or sensitive paths returned. |

### 15.1. Unit Tests for the DOM Parser

JUnit 5 example verifying that normal documents pass while DOCTYPE is rejected. This test **requires no network or file access**:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.xml.sax.SAXException;

class SafeDomXmlTest {
    private ByteArrayInputStream bytes(String xml) {
        return new ByteArrayInputStream(
            xml.getBytes(StandardCharsets.UTF_8)
        );
    }

    @Test
    void acceptsNormalXml() throws Exception {
        var doc = SafeDomXml.parse(
            bytes("<order><id>42</id></order>")
        );
        assertEquals(
            "42",
            doc.getElementsByTagName("id")
               .item(0).getTextContent()
        );
    }

    @Test
    void rejectsEvenInternalDoctype() {
        String xml = """
            <!DOCTYPE order [
              <!ENTITY demo "OK">
            ]>
            <order>&demo;</order>
            """;

        assertThrows(
            SAXException.class,
            () -> SafeDomXml.parse(bytes(xml))
        );
    }
}
```

This test proves **DOCTYPE is rejected** by the parser used, but does not yet prove the entire system makes no network calls. Supplement with integration tests using a fake network endpoint verifying **zero requests**, and confirm the canary file in the QA workspace is never opened.

### 15.2. Placing Tests at the Right Layer

Do not test only the DOM helper while ignoring other code paths:

- SAX/StAX parsers used by uploads or message queues.
- Validator/XSD compilers, transformers/XSLT, XInclude processors.
- JAXB, SOAP, framework XML deserializers, XML-to-JSON converters.
- Paths that save XML to a DB and have background jobs read and re-parse it.
- New parsers loaded due to dependency, Java runtime, or library provider upgrades.

**If an integration test detects an unexpected network request**, that is proof that an XXE or external-resource access path remains uncontrolled, even if safe-parser unit tests are passing.

## 16. Common Misconceptions

- **"Disabling validation disables XXE."** Non-validating parsers can still process external DTDs/entities depending on configuration.
- **"`setExpandEntityReferences(false)` blocks all file/network access."** No; it is not a reliable resolution-blocking boundary.
- **"`FEATURE_SECURE_PROCESSING` is a single anti-XXE switch."** No; appropriate DTD/entity/external access settings must be configured.
- **"Disabling only external general entities is enough."** External parameter entities and external DTDs require separate handling.
- **"StAX/streaming parsers never have XXE."** Streaming does not determine resource-loading privileges.
- **"Configuring `DocumentBuilderFactory` secures all XML in the app."** Wrapper libraries may instantiate separate parsers.
- **"Blocking DTDs automatically secures XSLT/XSD/XInclude."** Those mechanisms have separate resource-loading paths.
- **"Valid XML means safe XML."** Parsers/validators check syntax and schema, not system access permissions.
- **"When `EntityResolver` returns null, the parser does nothing."** Many APIs treat null as falling back to default resolution.
- **"`XmlResolver=null` or `no_network=true` is enough for any XML library."** You must inspect the actual parser, external file access, and other resource types.
- **"HTTP is blocked, so XXE is gone."** File URIs and other protocols still need policies; OS/network permissions remain defense in depth.
- **"Data from a DB or partner is unconditionally trusted."** Trust boundaries depend on edit permissions and how data enters sinks.
- **"Banning the string `<!DOCTYPE` with regex is enough."** XML grammars/encodings/parsers vary; parser configuration is the proper boundary.
- **"Timeouts solve entity expansion."** Resource exhaustion can occur before the deadline; quotas are required.
- **"Parse errors only affect functionality."** Error messages/logs can leak sensitive information or cause DoS.
- **"Blocking XXE blocks XPath injection."** XPath expressions are a separate language and trust boundary.

## 17. Implementation and Code Review Checklist

1. From which HTTP endpoints, SOAP services, file uploads, DBs, queues, partners, or plugins can XML data arrive?
2. Can **DTD requirements be eliminated entirely** from the business contract?
3. Does every parser handling low-trust XML **reject DOCTYPE** or thoroughly block external resolution per policy?
4. For Java DOM/SAX, have `disallow-doctype-decl`, external general/parameter entities, external DTDs, and `ACCESS_EXTERNAL_DTD` been checked?
5. Are `setExpandEntityReferences(false)`, `setValidating(false)`, or `FEATURE_SECURE_PROCESSING` mistakenly treated as sufficient against XXE?
6. For StAX, are `SUPPORT_DTD=false` and `IS_SUPPORTING_EXTERNAL_ENTITIES=false` set, and has the provider been verified not to fetch external resources?
7. For XSLT, are `ACCESS_EXTERNAL_STYLESHEET`/`ACCESS_EXTERNAL_DTD`, URI resolvers, and extension functions restricted?
8. For XSD, are `ACCESS_EXTERNAL_SCHEMA`, import catalogs/allowlists, and validator resource policies in place?
9. Do XInclude, JAXB, SOAP, XML binding, XML-to-JSON, and indirect parsing libraries use genuinely hardened parsers?
10. If a parser/provider does not support a security feature, does the code **fail closed** instead of falling back to defaults?
11. Are byte sizes, depth, node count, entity count, CPU/RAM, deadlines, concurrency, and outputs/logs bounded?
12. Does the parser process run with least-privilege file/network permissions, an egress policy, and no unnecessary secrets?
13. If business logic needs DTDs, are an allowlist resolver, offline catalog, source edit controls, quotas, and compatibility tests present?
14. Have tests verified that external general/parameter entities, external DTDs, fake network endpoints, canary files, internal DTDs, and entity expansion are blocked?
15. Are tests executed against the real DOM, SAX, StAX, XSLT, XSD, and wrapper callsites, not only an isolated helper?
16. Are all IDs/resources in XML authorized per user/tenant post-parse, without confusing XML schema validation for authorization?
17. Do Java runtime, parser provider, or dependency changes trigger XML security regression tests?
18. Do error responses, logs, and metrics avoid leaking internal paths, sensitive XML sources, or entity contents?

**Core principle:** **XML is business data, not a license for the parser to fetch sender-specified files and URLs.** For untrusted XML sources, prioritize **rejecting DTD/DOCTYPE, disabling external general/parameter entities, and blocking external DTDs and all unnecessary external-resource access**, while failing closed when security configuration is unsupported. Protect secondary processors such as XSLT/XSD/XInclude, enforce resource limits, and test for **zero actual file/network access** on the exact deployment stack.
