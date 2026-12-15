# XML parser hardening: configuring and operating XML parsers safely

## 1. What is XML parser hardening?

**XML parser hardening** is the process of choosing configurations, APIs, and operational boundaries so an application **reads XML strictly as controlled data**, preventing untrusted XML content from deciding on its own to access files, make network connections, load schemas/stylesheets, expand entities indefinitely, or trigger execution features outside the business contract.

This lesson belongs to the **Framework operations** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module explores injection when untrusted data is interpreted as queries, syntax, or commands, covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection. For XML, the defining characteristic is that **the parser can perform many actions beyond reading tags and text**: processing Document Type Definitions (DTDs), entities, schemas, XInclude, or XSLT. A file that looks like plain data can cause the runtime to **access unintended resources** if those features are enabled.

XML remains widely used in SOAP, SAML, XML APIs, configuration files, enterprise documents, e-invoices, Office-like formats, SVG, metadata, and legacy integrations. Hardening must therefore be applied at **every parser/transformer** along the data path, not solely the request-receiving controller.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish XML parsing, DTDs, internal/external entities, XXE, entity expansion DoS, and related features.
2. Trace paths from XML input to DOM/SAX/StAX, schema validation, XSLT, XPath, XInclude, and object binding.
3. Define a **parser security contract**: no DTDs/external references by default; cap bytes/depth/nodes/time and outputs.
4. Apply fail-closed configurations for Java JAXP DOM/SAX/StAX/SchemaFactory/TransformerFactory.
5. Use Python `defusedxml` or configure `lxml` appropriately, recognizing the limits of each parser.
6. Configure .NET `XmlReaderSettings` and evaluate other framework XML paths.
7. Recognize PHP/libxml, Go, and Node.js policies without assuming identical defaults.
8. Write unit/integration tests verifying **zero file/network access**, zero entity expansion, and rejection of out-of-contract inputs.
9. Observe parser errors without echoing raw XML, tokens, local paths, or secrets.
10. Maintain hardening across upgrades, dependency changes, feature flags, and production operations.

**First principle:** if a feature does not need DTDs, external entities, or remote schemas/stylesheets, **disable them before parsing**; never try to clean XML with regexes after the parser has already executed unintended behavior.

## 2. Threat model and trust boundaries

```mermaid
flowchart TD
    A["HTTP, SOAP, upload, queue, partner XML"] --> B["Transport limits + auth + content policy"]
    B --> C["XML parser factory + hardened settings"]
    C --> D{"Parser features"}
    D -->|"DTD / external entities"| E["Local files / network / entity expansion"]
    D -->|"XInclude / schema"| F["Referenced resources"]
    D -->|"XSLT / extensions"| G["Stylesheet and runtime operations"]
    D -->|"Plain XML data"| H["Typed DTO + schema + auth"]
    E --> I["File leak, SSRF, DoS"]
    F --> I
    G --> I
    H --> J["Business logic / safe downstream sinks"]
    C --> K["Bounded, redacted telemetry"]
```

An application may:

- Receive XML from an authenticated partner, yet the payload may still be malformed, altered, or compromised upstream.
- Read XML files from storage previously uploaded by users.
- Parse XML responses from a third-party service.
- Use a report/SVG/PDF library that instantiates its own parser.
- Re-parse XML inside a validator, mapper, XPath engine, or transformer.

**Never elevate the trust of XML simply because it was stored in a DB, received over TLS, or sent by a partner holding an API key.** Those prove transport/identity, not constraints on parser behavior.

### Resources to protect

| Resource | Potential impact |
| --- | --- |
| Local service files | Leakage of configuration, private keys, credentials, metadata |
| Internal HTTP services | SSRF, querying non-public endpoints |
| DNS/egress | Out-of-band signals, data leakage, or network scanning |
| CPU/memory | Entity expansion, excessive depth, excessive node counts |
| Disk/tmp | XSLT/report/cache outputs exceeding quotas |
| Tenant data | Parsed cleanly yet queried via XPath without authorization |
| Logs/error responses | Leakage of raw XML, file paths, exception details |
| Downstream UI | XML text later rendered as HTML, stored XSS |

Separate **XML parser hardening** from **business authorization**: parser settings can block XXE yet still fail to check whether a caller may view another tenant's invoice.

## 3. Distinguishing DTDs, entities, external resources, and XXE

### XML with an internal DTD

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE note [
  <!ENTITY greeting "Xin chào từ dữ liệu mẫu">
]>
<note>&greeting;</note>
```

This example contains only an internal entity, touching neither files nor network. Yet if business logic does not require DTDs, the safest policy is **rejecting any document containing `DOCTYPE`**, because allowing DTDs opens an extra processing surface and expansion risk.

### External entity (lab illustration)

```xml
<?xml version="1.0"?>
<!DOCTYPE note [
  <!ENTITY lab SYSTEM "file:///sandbox/fixtures/sentinel.txt">
]>
<note>&lab;</note>
```

This is a **test fixture for an isolated sandbox**, referencing a dummy file containing no sensitive data. If the parser opens the file and substitutes its content as text, it has performed **out-of-contract resource access**. The path `file:///sandbox/fixtures/sentinel.txt` is illustrative only; never read real data or test on production.

### Related terminology

- **External general entity:** an entity with a system/public identifier referenced in document content.
- **External parameter entity:** an entity used inside a DTD that can cause the parser to load external content while processing the DTD itself.
- **External DTD:** a `DOCTYPE` referencing a DTD on disk or over the network.
- **Entity expansion DoS:** nested/repeated entities causing output, time, or memory to blow up.
- **XXE:** XML External Entity injection, where the parser accesses/injects external resources into unauthorized processing flows.
- **XInclude:** a mechanism inserting XML/text resources from external locations, **distinct from entity resolution**.
- **Schema reference:** XML Schema `include`/`import` or `schemaLocation` that can trigger resource fetching depending on config.
- **XSLT:** transforming XML with stylesheets; `document()`, imports/includes, or extension features can access external resources.

**Blocking external general entities does not automatically make external parameter entities, XInclude, validation, and XSLT safe.**

## 4. Designing parsing policy before picking an API

A concrete parser contract should answer:

| Requirement | Recommended default policy |
| --- | --- |
| Is DTD needed? | No → reject all `DOCTYPE` |
| General/parameter entities | Disable external resolution |
| External DTD/Schema | Do not fetch from input-chosen URLs or files |
| XInclude | Disable unless required by feature and bounded |
| XSLT | Trusted stylesheets only; disable external access |
| Network/file access | Deny at parser and OS/network layers when unneeded |
| XML size | Limit pre-parse, at gateway and in parser |
| Depth, nodes, attributes, text | Enforce quotas per use case/runtime |
| Processing time | Deadlines/cancellation for the whole pipeline |
| Namespace behavior | Consistent with schema and business logic |
| Input encoding | Strict decoding and explicit format policy |
| Output | Typed DTO/serializer; never echo raw exceptions |
| Parser failure | **Fail closed**; never fall back to an insecure parser |

Not every framework exposes knobs for all these limits. Where capabilities are missing, use **bounded input streams, process isolation, quotas, and proven libraries**. If an API cannot enforce a mandatory security setting, **never ignore the error and keep parsing**.

### Policy does not mean “block `<!DOCTYPE` with regex”

XML has declarations, comments, namespaces, Unicode/encodings, and parsing rules. Regex checks on text after a decode step cannot replace parser settings. Checking `DOCTYPE` at a text boundary can be a **supplemental layer**, yet real XXE prevention requires controlling **parser behavior before reading input**.

## 5. Threat matrix: identifying inputs and sinks

| XML usage path | Attack surface | Primary defenses |
| --- | --- | --- |
| SOAP API | DTD/entities, parser/body limits | Strict parser + message validation |
| SAML response | XML parser, signature and reference handling | Disable XXE + secure signature/reference validation |
| XML upload | Entity expansion, external references | Bounded parsing + file isolation |
| XML to HTML | XSLT, raw markup output | Trusted XSLT + safe HTML rendering |
| SVG import | XML namespaces, links, scripts, external resources | SVG-specific sanitizer/decoder policy |
| XML schema validation | XSD include/import, external DTD | Trusted schema source + external access restrictions |
| XML → objects | Deserialization/mass assignment | Typed DTO, field allowlist, auth |
| XML XPath search | Dynamic XPath expressions | XPath variable binding |
| XML config | Local file/network references | Trusted configuration and parser |
| XML logs | Raw payloads and stack traces | Redaction, structured telemetry |

**Do not assume a “read XML into object” library shares the safe config of an app-created DOM parser.** A mapper may instantiate its own internal parser/reader with different defaults.

## 6. Inventorying XML parser and transformer creation sites

Before modifying code, locate **everywhere a parser is created**.

### Java/JVM

- `DocumentBuilderFactory.newInstance`.
- `SAXParserFactory.newInstance` and `XMLReaderFactory` (legacy).
- `XMLInputFactory.newFactory` or `newInstance`.
- `SchemaFactory.newInstance`.
- `TransformerFactory.newInstance`.
- `SAXTransformerFactory`, `XPathFactory`, or XSLT integrations.
- JAXB `Unmarshaller` accepting `InputStream`, `File`, `Source`, or `XMLStreamReader`.
- SOAP/JAX-WS/JAX-RS/XML frameworks with internal parsers.
- Office/PDF/SVG libraries and XML-based config loaders.

### Other platforms

- Python `xml.etree.ElementTree`, `xml.dom.minidom`, `xml.sax`, `lxml.etree`, SVG/PDF libraries.
- .NET `XmlReader`, `XmlDocument`, `XDocument`, `XmlSerializer`, `XslCompiledTransform`.
- PHP `DOMDocument`, `SimpleXML`, `XMLReader`, and libxml options.
- Go `encoding/xml.Decoder` and third-party parsers.
- Node.js XML packages, SOAP clients, XML-to-object converters.

Repo grep/AST searches find factory APIs, yet **third-party libraries may open XML parsers invisible in app code**. Pair dependency inventories with integration tests along actual import/export paths.

```text
Source -> Framework wrapper -> Parser A -> Schema validator B
       -> Object mapper C -> XSLT transformer D -> Output renderer
```

Each stage can have **its own configuration**. Hardening Parser A does not ensure B/C/D are safe.

## 7. Java JAXP: baseline hardening and fail-closed behavior

JAXP has multiple factories. Flags are not automatically shared across DOM, SAX, StAX, XSLT, and schema validation.

### URIs/properties to recognize

```text
http://apache.org/xml/features/disallow-doctype-decl
http://xml.org/sax/features/external-general-entities
http://xml.org/sax/features/external-parameter-entities
http://apache.org/xml/features/nonvalidating/load-external-dtd

XMLConstants.FEATURE_SECURE_PROCESSING
XMLConstants.ACCESS_EXTERNAL_DTD
XMLConstants.ACCESS_EXTERNAL_SCHEMA
XMLConstants.ACCESS_EXTERNAL_STYLESHEET
```

Support for these properties depends on parser/provider/JDK version. Some feature URIs belong to specific implementations. **If a mandatory security setting is unsupported, fail closed or switch providers** rather than logging a warning and proceeding.

### Configuration by capability

- **Disallow DOCTYPE:** block DTDs upfront when business logic does not need them.
- **External general + parameter entities disabled:** guard against resource resolution if a DTD is ever processed.
- **External DTD/schema/stylesheet access = empty string:** allow zero external protocols where supported by the provider.
- **Secure processing:** typically limits certain behaviors/resources; this is an **additional layer**, not the entire configuration.
- **XInclude disabled:** prevents external resource inclusion.
- **Entity expansion settings:** can affect DOM representation; never rely **solely** on `setExpandEntityReferences(false)` to block XXE.
- **Resource limits:** set via XML processing config/JDK/provider and overall pipeline quotas.

## 8. Java DOM: secure DocumentBuilderFactory

The template below uses JAXP. The function intentionally throws if setting a feature is unsupported: that is **fail-closed construction** rather than parsing with defaults.

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class HardenedDom {
    private HardenedDom() {}

    public static Document parse(byte[] xml) throws Exception {
        if (xml == null || xml.length == 0 ||
                xml.length > 64 * 1024) {
            throw new IllegalArgumentException("INVALID_XML_SIZE");
        }

        DocumentBuilderFactory f =
            DocumentBuilderFactory.newInstance();

        f.setNamespaceAware(true);
        f.setValidating(false);
        f.setXIncludeAware(false);
        f.setExpandEntityReferences(false);

        f.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        f.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        f.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );
        f.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        var builder = f.newDocumentBuilder();
        // Never register an EntityResolver permitted to read arbitrary URLs/files.
        return builder.parse(new ByteArrayInputStream(xml));
    }
}
```

### How to read the example properly

1. **Limit raw bytes** before parsing; 64 KiB is an illustration, not a universal quota.
2. `disallow-doctype-decl` **rejects DTDs** instead of attempting to disable only one form of external reference.
3. External-general/parameter and load-external-dtd features act as defense-in-depth layers.
4. `setXIncludeAware(false)` prevents XInclude, whereas `setExpandEntityReferences(false)` **does not replace** disabling DTDs/entities.
5. `ACCESS_EXTERNAL_DTD/SCHEMA=""` forbids external protocols per the provider's JAXP mechanism.
6. If required options cannot be set, the function **refuses to create a parser to continue**.
7. The parser still needs bounds on depth, attributes, text, CPU, and memory; some limits must be set via JDK-specific settings and application quotas.
8. Wherever accepting an `InputStream` directly, bound reads immediately rather than relying only on the web server's body limit.

**Never catch and ignore `ParserConfigurationException`/`IllegalArgumentException`** while configuring security. A configuration error means a required protection was not applied.

## 9. Java SAX: XMLReader and callback-based parsing

SAX emits streaming events rather than materializing a full DOM, reducing memory for large documents. However, **streaming does not automatically disable XXE**.

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.InputSource;
import org.xml.sax.XMLReader;
import org.xml.sax.helpers.DefaultHandler;

public final class HardenedSax {
    public static void parse(byte[] xml, DefaultHandler handler)
            throws Exception {
        if (xml == null || xml.length == 0 ||
                xml.length > 64 * 1024) {
            throw new IllegalArgumentException("INVALID_XML_SIZE");
        }

        SAXParserFactory f = SAXParserFactory.newInstance();
        f.setNamespaceAware(true);
        f.setValidating(false);
        f.setXIncludeAware(false);

        f.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        f.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        f.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );
        f.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        XMLReader reader = f.newSAXParser().getXMLReader();
        reader.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        reader.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        reader.setContentHandler(handler);
        reader.parse(new InputSource(new ByteArrayInputStream(xml)));
    }
}
```

### Safe SAX operation

- Event handlers must never use `systemId`/URIs from untrusted content to open resources.
- A content handler appending all text into one string can still cause DoS even though the parser streams.
- Count depth, elements, attributes, and total text if the API/provider does not enforce sufficient caps.
- Use an error handler emitting **public error codes**, never dumping raw XML/paths.
- If `XMLReader` rejects a required property, this snippet fails closed; verify on the exact provider/JDK.

**SAX in application A and XMLReader in framework B are separate objects.** Configuring A does not automatically configure B.

## 10. Java StAX: XMLInputFactory must block DTDs and entities

StAX is a pull parser, yet default policies must still be verified.

```java
import java.io.ByteArrayInputStream;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamReader;

public final class HardenedStax {
    public static void walk(byte[] xml) throws Exception {
        if (xml == null || xml.length == 0 ||
                xml.length > 64 * 1024) {
            throw new IllegalArgumentException("INVALID_XML_SIZE");
        }

        XMLInputFactory f = XMLInputFactory.newFactory();
        f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        f.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false
        );
        f.setProperty(
            javax.xml.XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );

        XMLStreamReader r = f.createXMLStreamReader(
            new ByteArrayInputStream(xml)
        );
        try {
            int depth = 0;
            int eventCount = 0;

            while (r.hasNext()) {
                int event = r.next();
                if (++eventCount > 10000) {
                    throw new IllegalArgumentException("TOO_MANY_XML_EVENTS");
                }
                if (event == XMLStreamConstants.DTD) {
                    throw new IllegalArgumentException("DTD_NOT_ALLOWED");
                }
                if (event == XMLStreamConstants.START_ELEMENT) {
                    if (++depth > 32) {
                        throw new IllegalArgumentException("XML_TOO_DEEP");
                    }
                } else if (event == XMLStreamConstants.END_ELEMENT) {
                    --depth;
                }
                // Read only content matching the application's typed contract.
            }
        } finally {
            r.close();
        }
    }
}
```

### Provider notes

- `XMLInputFactory.SUPPORT_DTD=false` and `IS_SUPPORTING_EXTERNAL_ENTITIES=false` are the core settings.
- `ACCESS_EXTERNAL_DTD` support varies across StAX providers; if an essential property is unsupported, **do not use that provider for untrusted XML**.
- Disabling DTDs on the factory can make providers reject or emit DTD events differently; the sample checks DTD events as an extra layer, yet **you must never wait until event handling to block network access**.
- `eventCount`/`depth` limits are illustrative; bound **total text bytes, attributes, and processing time** in the app.
- `XMLStreamReader.close()` should not be assumed to close the underlying input stream in every wrapper; manage stream ownership and cleanup explicitly.

## 11. Java SchemaFactory and XSD validation

An already hardened XML parser may feed into a **schema validator**. If the validator opens external schemas/DTDs on its own, risk reappears.

### Principles

- **Schemas must be selected from a trusted registry**, never using raw `xsi:schemaLocation` as a fetch URL.
- Disable external DTD and schema access unless genuinely needed.
- Disallow schemas from `include`/`import`-ing external resources based on XML input.
- Use only local/cached approved resources if business workflows truly require imports.
- Limit size/depth of schemas as well as XML inputs.

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

public final class HardenedSchema {
    public static Schema compileTrustedXsd(byte[] trustedXsd)
            throws Exception {
        SchemaFactory f = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI
        );
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        return f.newSchema(
            new StreamSource(new ByteArrayInputStream(trustedXsd))
        );
    }
}
```

`trustedXsd` must come from **versioned application resources**. The example permits no dynamic includes/imports; if a valid schema depends on another XSD, design a **trusted resolver/registry** with strict allowlists and test the implementation rather than granting network access to arbitrary external references.

### Validator differs from SchemaFactory

You may also need to set external-access properties on the **`Validator` object**, depending on provider, version, and execution flow. Test validation directly against the `Source` type used in production; never assume factory settings automatically cover every downstream component.

## 12. Java XSLT: TransformerFactory, includes, and document()

XSLT does more than “format XML”. Stylesheets can reference external resources via `xsl:include`, `xsl:import`, `document()`, or engine-specific extension functions.

### Default policy

1. Use only **trusted stylesheets** owned by the application.
2. Enable secure processing and restrict external DTD/stylesheet access.
3. Never let users choose arbitrary stylesheet URIs.
4. If a URL resolver is needed, use a trusted map with file/version allowlists and **no fallback to arbitrary network/file access**.
5. Limit transform output size, runtime, memory, and OS privileges.

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stream.StreamSource;
import javax.xml.transform.Templates;

public final class HardenedXslt {
    public static Templates compileTrustedXslt(byte[] trustedXslt)
            throws Exception {
        TransformerFactory f = TransformerFactory.newInstance();
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

        // Stylesheet bytes are version-managed.
        return f.newTemplates(
            new StreamSource(new ByteArrayInputStream(trustedXslt))
        );
    }
}
```

**Do not assume `FEATURE_SECURE_PROCESSING=true` automatically blocks all extensions or network calls in every XSLT engine.** Tune for your provider, disable vendor-specific scripting/extensions where needed, and test real runtime behavior in production-like conditions.

### When downstream uses a fresh StreamSource

Calling `Transformer.transform(new StreamSource(untrustedInputStream), ...)` may cause the framework to **parse XML input again**. Pass a pre-hardened parser/source via supported APIs, or ensure the transformer carries equivalent security settings and test end-to-end. Never harden only a `DocumentBuilderFactory` that this path bypasses.

## 13. Java JAXB, SOAP, and framework wrappers

Many object-binding APIs accept raw `File`, `InputStream`, or `StreamSource` and create a parser internally. **Declaring a safe `DocumentBuilderFactory`** in a service does not guarantee the mapper library actually uses that factory.

### Architectural measures

- Construct a **hardened XML reader/DOM** at the application-controlled boundary.
- Pass parsed data via an appropriate verified `DOMSource`/`SAXSource`/`StAXSource` instead of letting the mapper re-parse raw bytes.
- If the mapper must accept a raw stream, verify the **mapper version's** XML policy and test external references.
- Disable unnecessary polymorphic type/extension handlers and bound DTO fields and types.
- Separate XML parsing from authorization: binding an object grants no permission to use it.
- SOAP frameworks may process headers, attachments, and faults with separate parsers: review the full flow.

### Suggested pipeline

```text
Transport bytes (bounded)
  -> hardened XML parser / validated trusted schema
  -> typed DTO with field restrictions
  -> authentication + resource authorization
  -> business logic
  -> typed serializer + safe output sinks
```

For SAML/XML signatures, add **signature validation and reference selection**; parser hardening is necessary yet does not fix signature wrapping or trust/issuer bugs.

## 14. Python: prefer defusedxml for untrusted XML

Python's standard library contains several XML parsers with differing behaviors. `defusedxml` wraps them to actively block dangerous XML behaviors and makes enforcing DTD rejection straightforward.

```python
from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

MAX_XML_BYTES = 64 * 1024

def parse_invoice(raw: bytes):
    if not isinstance(raw, bytes) or not (
        1 <= len(raw) <= MAX_XML_BYTES
    ):
        raise ValueError("INVALID_XML_SIZE")

    try:
        root = SafeET.fromstring(
            raw,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except DefusedXmlException as exc:
        raise ValueError("DISALLOWED_XML_FEATURE") from exc
    except (ParseError, UnicodeError, ValueError) as exc:
        raise ValueError("INVALID_XML") from exc

    if root.tag != "invoice":
        raise ValueError("WRONG_ROOT")

    # Read only fields specified in the contract.
    return root
```

### Policy and limits

- `forbid_dtd=True` rejects `DOCTYPE`, not merely external entities.
- `forbid_entities=True`/`forbid_external=True` serve as additional control layers.
- Catch `DefusedXmlException` as an expected contract failure; never return `str(exc)` in public responses.
- Example checks a namespace-free root tag; production requires real schema/namespace policies.
- `64 KiB` is an illustrative budget. Large XML requires streaming, quotas, and timeouts/cancellation.
- `defusedxml` does not replace authorization, XPath binding, or application-level CPU/memory caps.

**If another package uses a raw parser internally, using `defusedxml` in one app function does not protect that package.**

## 15. Python lxml: explicit configuration and DTD policy considerations

`lxml.etree` supports DTDs, XSLT, and external resource handling. Options `resolve_entities=False`, `no_network=True`, `load_dtd=False`, and `huge_tree=False` typically form part of a baseline.

```python
from lxml import etree

MAX_BYTES = 64 * 1024

def parse_with_lxml(raw: bytes):
    if not isinstance(raw, bytes) or not (
        1 <= len(raw) <= MAX_BYTES
    ):
        raise ValueError("INVALID_XML_SIZE")

    parser = etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        dtd_validation=False,
        attribute_defaults=False,
        huge_tree=False,
    )

    try:
        root = etree.fromstring(raw, parser=parser)
    except etree.XMLSyntaxError as exc:
        raise ValueError("INVALID_XML") from exc

    # Application policy: reject any DOCTYPE.
    if root.getroottree().docinfo.doctype:
        raise ValueError("DTD_NOT_ALLOWED")

    return root
```

### Why should this not be labeled “blocks all XXE”?

- `no_network=True` restricts **network**, not automatically all `file:`/local resource access.
- `resolve_entities=False` has specific semantics: it does not replace rejecting DTDs directly in the parser.
- Checking `docinfo.doctype` runs **after the parser has processed the document to some extent**. This is an extra defense/contract check; it **does not replace** pre-parse DTD rejection or using `defusedxml` if zero DTD processing is required.
- `lxml` has separate `XSLT`, external resolvers, and XML schema parsers requiring their own configuration.
- `libxml2`/`lxml` versions and environments can shift behavior; test on the exact stack.
- Under strict threat models without lxml-specific requirements, `defusedxml` with `forbid_dtd=True` is the simpler choice.

Never rely on regex checking `<!DOCTYPE` as sole proof. With `lxml`, if product policy mandates rejecting DTDs **before any entity processing** and the API cannot guarantee it, switch to a boundary/parser meeting that guarantee or a verified isolation layer.

## 16. .NET: XmlReaderSettings is an active boundary

In .NET, prefer creating an `XmlReader` with code-controlled `XmlReaderSettings`; never rely on defaults that can vary across framework versions/API overloads.

```csharp
using System;
using System.IO;
using System.Xml;
using System.Xml.Linq;

public static class SafeXml
{
    public static XDocument Parse(byte[] bytes)
    {
        if (bytes == null || bytes.Length == 0 ||
            bytes.Length > 64 * 1024)
        {
            throw new ArgumentException("INVALID_XML_SIZE");
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 64 * 1024,
            MaxCharactersFromEntities = 1024,
            IgnoreComments = true,
            IgnoreProcessingInstructions = true,
        };

        using var stream = new MemoryStream(bytes, writable: false);
        using var reader = XmlReader.Create(stream, settings);
        return XDocument.Load(reader, LoadOptions.None);
    }
}
```

### Understanding the settings

- `DtdProcessing.Prohibit` bans DTDs; `Ignore` should not be used to bypass security errors without understanding its semantics.
- `XmlResolver=null` stops the parser from resolving external resources through a default resolver.
- `MaxCharactersInDocument` and `MaxCharactersFromEntities` use **non-zero** limits; with `DtdProcessing.Prohibit`, entity expansion is disallowed upfront anyway. Raw byte caps, depth/time quotas, and resource isolation are still required. On runtimes where `0` means unlimited, never pass `0` expecting to cap entity expansion.
- `XmlDocument`, `XmlSerializer`, `XDocument`, and `XslCompiledTransform` have differing overloads and policies. **Verify the exact overload receives the hardened reader.**
- If reading XML from an unbounded stream without prechecking bytes, use a bounded stream or infrastructure limit.
- Exception text can include parser position/input fragments; public APIs must emit only stable error codes.

**.NET defaults vary across versions and parser APIs.** Explicit settings verified on the production runtime are far safer than guessing from documentation for another version.

## 17. PHP/libxml: distinguishing parser flags and DTD policies

PHP commonly uses libxml via `DOMDocument`, `SimpleXML`, or `XMLReader`. These APIs expose multiple flags, and runtime/extension version choices determine external entity behavior.

### Flags to understand

- `LIBXML_NONET`: restricts network access in libxml; **not a complete ban on local files**.
- `LIBXML_NOENT`: can **substitute entity references with entity contents**; never enable on untrusted XML.
- `LIBXML_DTDLOAD`: requests loading the DTD; avoid when unnecessary.
- `LIBXML_DTDVALID`: enables DTD validation; evaluate DTD provenance carefully.
- `LIBXML_PARSEHUGE`: relaxes parser limits; avoid on untrusted input.
- `substituteEntities`, `resolveExternals`: parser properties that must stay disabled in the baseline.

### Bounded example

```php
<?php
function parseUntrustedXml(string $raw): DOMDocument
{
    if ($raw === '' || strlen($raw) > 65536) {
        throw new InvalidArgumentException('INVALID_XML_SIZE');
    }

    $dom = new DOMDocument();
    $dom->resolveExternals = false;
    $dom->substituteEntities = false;
    $dom->validateOnParse = false;

    $previous = libxml_use_internal_errors(true);
    try {
        if (!$dom->loadXML($raw, LIBXML_NONET)) {
            throw new InvalidArgumentException('INVALID_XML');
        }

        if ($dom->doctype !== null) {
            throw new InvalidArgumentException('DTD_NOT_ALLOWED');
        }

        return $dom;
    } finally {
        libxml_clear_errors();
        libxml_use_internal_errors($previous);
    }
}
```

### Serious limitations of this example

- `$dom->doctype` is checked **post-parse**. Thus the snippet demonstrates only **rejecting documents with DTDs at the application contract**; it **does not prove** zero processing/cost or file access occurred during parsing. If DTDs must be forbidden *before parser processing*, use a parser/boundary supporting that guarantee or a verified solution.
- Never enable `LIBXML_NOENT`, `LIBXML_DTDLOAD`, `LIBXML_DTDVALID`, or `LIBXML_PARSEHUGE` to “fix” errors on unusual inputs.
- `libxml_use_internal_errors` mutates PHP execution-context error state; `finally` restores it.
- Never rely on legacy `libxml_disable_entity_loader` as the sole control: behavior/deprecation differs across PHP/libxml versions.
- `SimpleXML` or `XMLReader` may use different flags; inspect where the real parser is created.
- Test safe fixtures against production runtime/libxml versions and OS egress/file permissions.

**For untrusted XML under a strict DTD policy, never treat this PHP snippet as complete hardening proof simply because it throws on `DOCTYPE`.**

## 18. Go encoding/xml: XML directives and input limits

Go's standard `encoding/xml` library lacks the traditional external entity resolver model of libxml/JAXP parsers. That **does not mean** every XML document is safe for business logic.

### Token-level parser for simple data only

```go
package xmlsafe

import (
    "bytes"
    "encoding/xml"
    "errors"
    "io"
)

const maxXMLBytes = 64 * 1024
const maxTokens = 10000
const maxDepth = 32

func ValidateXML(raw []byte) error {
    if len(raw) == 0 || len(raw) > maxXMLBytes {
        return errors.New("INVALID_XML_SIZE")
    }

    dec := xml.NewDecoder(bytes.NewReader(raw))
    dec.Strict = true

    depth := 0
    tokens := 0
    roots := 0

    for {
        tok, err := dec.Token()
        if errors.Is(err, io.EOF) {
            break
        }
        if err != nil {
            return errors.New("INVALID_XML")
        }

        tokens++
        if tokens > maxTokens {
            return errors.New("TOO_MANY_XML_TOKENS")
        }

        switch t := tok.(type) {
        case xml.Directive:
            // Includes DOCTYPE. Policy: reject all directives.
            return errors.New("XML_DIRECTIVE_NOT_ALLOWED")
        case xml.CharData:
            // Text outside the root element is invalid per contract.
            if depth == 0 && len(bytes.TrimSpace([]byte(t))) > 0 {
                return errors.New("TEXT_OUTSIDE_ROOT")
            }
        case xml.StartElement:
            depth++
            if depth == 1 {
                roots++
            }
            if depth > maxDepth {
                return errors.New("XML_TOO_DEEP")
            }
        case xml.EndElement:
            depth--
            if depth < 0 {
                return errors.New("INVALID_XML")
            }
        }
    }

    if depth != 0 || roots != 1 {
        return errors.New("INVALID_XML_STRUCTURE")
    }
    return nil
}
```

### Understanding exact scope

- `xml.Directive` can represent declarations/directives the app does not want; the example policy rejects all directives, **broader than DOCTYPE alone**. The XML declaration `<?xml ...?>` is a special processing instruction that must be tested separately per Go version behavior.
- `encoding/xml` does not automatically open remote DTDs to resolve like external-resolver parsers, yet parser defaults/third-party libraries must still be verified on the real version.
- `maxDepth`/`maxTokens` limits do not guarantee absolute CPU/memory bounds and do not cap total attribute counts or decoded text beyond raw size.
- The example checks well-formedness; it **does not check schema/business root names, attributes, or authorization**.
- Go `encoding/xml` has specific namespace, strictness, and type unmarshalling behavior; data mapping must be verified with typed structs.
- For large XML, use bounded readers and appropriate cancellation/deadlines rather than loading 100 MB payloads into RAM before checking limits.

**Never build a custom network resolver to “support external DTDs”** unless the application genuinely requires it.

## 19. Node.js: package selection and verifying real behavior

Node.js has no single built-in DOM XML parser like browsers, so applications typically use third-party packages for XML-to-JS objects, SAX streams, SOAP, or SAML.

### Why is there no “universal Node.js flag”?

Libraries vary across:

- DTD/entity handling.
- External references and resolution.
- Namespace support.
- Depth/node/string-length limits.
- Mapping attributes/text into objects.
- Prototype pollution/property-name semantics.
- Streaming support and memory consumption.
- SOAP/WS-Security or SAML signature parsing.

An option named `processEntities=false` in one package **does not prove** other DTD, XInclude, schema, or network-fetch paths are disabled across the application stack.

### Pre-parser boundary

```js
const MAX_XML_BYTES = 64 * 1024;

function acceptXmlBody(input) {
  if (!Buffer.isBuffer(input) ||
      input.length === 0 ||
      input.length > MAX_XML_BYTES) {
    throw new Error("INVALID_XML_SIZE");
  }

  // Never parse/sanitize XML with regex.
  // Call a parser adapter selected per security contract
  // and regression-tested on the exact version.
  return hardenedXmlAdapter.parse(input);
}
```

`hardenedXmlAdapter` is a **hypothetical interface**, not a built-in Node API. In real code, reviewers must read dependency docs/source/version and **run fixtures rejecting DTDs/external resources**. If a package cannot disable forbidden features, replace it or isolate the parser inside a dedicated sandboxed process.

### Node package selection checklist

1. Maintained version and monitored security advisories.
2. Explicit policy for `DOCTYPE`, entities, and external references.
3. Limits on input size, nesting, attributes, expansion, and CPU budgets.
4. Schema/object mapping prevents untrusted keys from becoming prototype-sensitive properties.
5. Tests on real SOAP/SAML wrappers, not direct parser calls alone.
6. No hidden file/network fetches via imports, resolvers, or plugins.
7. Regression corpus run whenever the dependency upgrades.

**Regex on raw XML does not replace proper parser configuration**; raw bytes carry encodings and XML grammar that regexes cannot reliably handle.

## 20. DTD/XInclude/XSD/XSLT: four paths to external resources

These features can interact yet **have distinct lifecycles and configurations**.

| Mechanism | When executed? | What to disable/control |
| --- | --- | --- |
| External DTD / entities | Parsing XML or DTD | DOCTYPE, entity resolvers, external DTD settings |
| XInclude | After/during a separate inclusion step | Disable XInclude, restrict URI resolver |
| XSD `include`/`import` | Compiling/validating schema | Trusted schema, ACCESS_EXTERNAL_SCHEMA, resolver policy |
| XSLT `import`/`include`/`document()` | Compiling/running transformation | Trusted stylesheets, ACCESS_EXTERNAL_STYLESHEET, external document policy |

### Common trap

A team hardens `DocumentBuilderFactory` and then calls:

```java
// NEEDS REVIEW: this API may open an XML/DTD/XSLT source
// outside the previously configured parser factory.
TransformerFactory factory = TransformerFactory.newInstance();
var transformer = factory.newTransformer(
    new javax.xml.transform.stream.StreamSource(stylesheetStream)
);
```

If `stylesheetStream` is influenced by an untrusted source or the factory is unhardened, an already safe upstream XML parser **does not protect the new XSLT stage**.

### When business logic requires external schemas

- Enumerate every permitted resource by **application-owned ID**, disallowing arbitrary URLs.
- Fetch/install schemas through a trusted pipeline, checking integrity and version.
- Resolvers map only known IDs to local resources, **failing closed on misses**.
- Apply filesystem permissions and egress deny as defense in depth.
- Test recursive includes/imports, version conflicts, and resource quotas.

## 21. XML signatures, SOAP, and SAML: safe parsers are not enough

XML also carries **signatures and identities**. An XXE-immune parser can still process a message insecurely if the application selects the wrong element after signature verification.

### Checkpoints for SAML/XMLDSig

1. Signatures must be validated against a **trusted issuer/key** per policy.
2. Signed references must point strictly to the element the application consumes.
3. Avoid ambiguous XPath or DOM traversal after signature validation.
4. Check audience, recipient, destination, issuer, subject, validity window, and replay prevention per protocol.
5. Never let untrusted XML dictate remote key discovery/schema fetches.
6. XML canonicalization and namespace handling must align with the signature processor.
7. Prevent **XML Signature Wrapping (XSW)**: verify the exact element rather than searching for another element sharing the same name/ID.
8. Bound message size/complexity and assertion/claim counts.

### SOAP

- Parse SOAP envelope/header/body per framework policy.
- Attachments (MTOM/XOP) sit outside XML text and need their own size/resource limits.
- SOAP faults must not echo stack traces or raw credentials.
- XML schemas must be fixed by trusted service configuration.
- WS-Security signatures/authorization cannot be replaced by XXE hardening.

**XXE prevention protects only one parser boundary.** Authentication, signatures, authorization, and XML object semantics are independent controls.

## 22. Streaming and resource quotas: preventing both entity expansion DoS and deep XML

Disabling XXE alone is insufficient if valid XML has **excessive depth, element count, or text size**. Every parser/library requires a processing budget.

| Limit | Expected |
| --- | --- |
| Raw request bytes | Bounded at gateway and application |
| Decompression ratio | Never trust compressed length alone |
| XML depth | Reject nesting beyond contract |
| Total elements/nodes | Prevent a document from causing unbounded memory growth |
| Attribute count/length | Bounded per schema |
| Text nodes/content length | Bounded before business logic |
| Entity expansion count/bytes | Disabled or strictly bounded |
| Parse/transform time | Appropriate deadlines/cancellation |
| Concurrent parses | Queue/worker/concurrency quotas |
| Schema/XSLT complexity | Trusted resources, no arbitrary imports |
| Output size | Never write files or responses exceeding caps |
| File/network operations | None, or strictly allowlisted |

### Difference between streaming and unbounded memory

```text
SAX/StAX stream data
  -> application appends every text node to one StringBuilder
  -> memory grows with whole document anyway
```

**A streaming parser does not automatically create a streaming application.** Handlers must process records under quotas instead of buffering the entire tree in memory.

### Practical timeouts

An HTTP client request timeout does not guarantee the parser worker stopped. For native parsers, XML transformations, or callback loops, use process isolation, cooperative cancellation checks, or runtime resource limits. Never rely on timeouts as the sole defense against entity expansion.

## 23. External resource resolvers: deny-by-default principle

If a parser supports a resolver, it may receive system/public identifiers formatted like URLs or file paths. For untrusted XML, the default policy is:

```text
Resolver input: arbitrary systemId/publicId from XML
  -> default: reject
  -> exception: exact trusted identifier in a versioned registry
  -> resolve only to local approved bytes
  -> no raw URL redirects or network fallback
```

### Anti-pattern

```python
# DO NOT: allow every system ID to be fetched automatically.
def resolve(system_id):
    return open_url_or_file(system_id)
```

### Proper design

- Identifiers map through a **fixed allowlist**.
- Never rely on simple prefix checks for paths/URLs.
- Never follow symlinks or out-of-policy redirects.
- Never turn `file:`, `http:`, or `https:` from input into OS/network requests.
- Restrict read permissions on the service account.
- Permit access only to resources with verified integrity/version.
- Test that there is **no fallback** to a generic resolver on misses.

**Network egress deny is a supplemental defense**, not a replacement for DTD/access-external settings. If network is blocked while local files remain readable, the XXE threat model is still broken.

## 24. Error handling and observability for XML parsers

A parser error can expose:

- Raw XML content or a fragment.
- Local system IDs/file paths.
- Internal URLs the resolver tried opening.
- Stack traces and dependency implementation details.
- Data from SOAP/SAML assertions, credentials, or customer records.

Never send raw exception messages back to clients.

### Public error contract

```json
{
  "error": {
    "code": "INVALID_XML",
    "message": "Tài liệu XML không hợp lệ hoặc không được hỗ trợ.",
    "requestId": "req_example_17"
  }
}
```

### Internal logs should contain

```json
{
  "event": "xml_rejected",
  "service": "document-importer",
  "requestId": "req_example_17",
  "operation": "import_invoice",
  "reasonCode": "DTD_NOT_ALLOWED",
  "inputBytes": 1274,
  "parserPolicyVersion": "xml-v3",
  "durationMs": 8
}
```

These events are **illustrations with synthetic data**. In real systems, `requestId` is minted by a trusted server/gateway, never taken raw from a client header.

### Never log

- XML bodies or raw XPath/DTD text.
- Sensitive/token-like external URIs.
- SAML assertions, signing keys, or private certificate material.
- Internal files the parser attempted to read.
- Full stack traces in user-facing responses.
- Full paths/filenames if they embed customer IDs.
- User-controlled strings as metric labels.

**Rejected errors are monitoring signals**, never an excuse to open a new exfiltration channel via error pages or log exports.

## 25. Monitoring for XML parser hardening

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `xml_parse_attempts` | Total parse attempts per operation |
| `xml_parse_rejected_total` | Rejections by standardized reason code |
| `xml_dtd_rejection_total` | DTDs blocked per policy |
| `xml_external_resolution_attempts` | Resolver invocations at lab/observability boundary |
| `xml_input_bytes` histogram | Input size distribution |
| `xml_parse_duration` histogram | Parse latency and outliers |
| `xml_depth_limit_rejections` | Documents exceeding nesting policy |
| `xml_timeout_total` | Requests/worker parses failing to complete |
| `xml_provider_version` metadata | Debugging behavior drift |
| `xml_schema_validation_failures` | Schema errors without echoing raw content |
| `xml_failure_by_route` | Route triage without using raw paths |

### Signals requiring action

- Unusual spikes in DTD rejections on APIs that do not use DTDs.
- After a framework upgrade, external resolver calls in staging are no longer zero.
- Rising timeouts/memory usage in XML import workers.
- Sudden spike in XML parse errors after a partner release.
- Internal network requests coinciding with XML import flows.
- Business success rate drops after hardening: may reflect **valid legacy documents** using DTDs, requiring a controlled migration.

**A blocked request does not equal a successful exploit.** Cross-check parser policy, audits, origin telemetry, and OS permissions before concluding.

## 26. Sandbox XML parser test matrix

Fixture sets should use **synthetic, non-destructive data** stored in test tenants or offline environments.

| Fixture | Target | Oracle |
| --- | --- | --- |
| Valid simple XML | Baseline | Parses into expected DTO |
| Empty/malformed XML | Parser robustness | Clean rejection, no side effects |
| Internal DTD, benign entity | DTD policy | Rejected if policy bans all DOCTYPE |
| External entity pointing to canary file | XXE file resolution | Local file not opened/read |
| External DTD pointing to local lab URL | Network behavior | Zero HTTP requests to canary server |
| External parameter entity | DTD protection | DTD not resolved |
| Repeated nested entities | Expansion DoS | Rejected/bounded resources |
| Deeply nested elements | Depth quotas | Fails within memory/time budget |
| Many attributes | Parser constraints | Rejected/limited per policy |
| Giant text node | Text budget | Rejected/bounded memory |
| Large compressed request | Decompression limits | Quota enforced before parsing |
| XInclude element | XInclude policy | External file not included |
| XSD import/include | Trusted schema boundary | No dynamic schema fetch |
| XSLT `document()` | Transformer restriction | External resource not opened |
| Invalid UTF-8 / BOM variants | Decoder behavior | Strict/reasoned policy |
| Namespace prefix variations | Schema semantics | No auth/validation bypass |
| Unusual SOAP header/body | Framework wrapper | Same secure parser guarantees |
| SAML signature wrapping fixture | Identity semantics | Verifies exact signed element, rejects invalid |
| XML uploaded then exported as HTML | Secondary sink | No stored XSS |
| Parser error containing sensitive-shaped text | Error/privacy | No echoed XML or stack |
| Parser provider version change | Regression | Security fixture results unchanged |

**You do not need to read real secrets or call internal production addresses** to verify XXE. A dummy sandbox file and a local mock HTTP server suffice to observe **attempted resource access**.

## 27. JUnit: regression test verifying Java DOM rejects DTDs

Assumes `HardenedDom.parse` is exported as in section 8.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

public class HardenedDomTest {
    @Test
    void acceptsPlainXml() throws Exception {
        byte[] input = "<invoice><id>test-1</id></invoice>"
            .getBytes(java.nio.charset.StandardCharsets.UTF_8);

        var doc = HardenedDom.parse(input);
        assertEquals(
            "invoice",
            doc.getDocumentElement().getTagName()
        );
    }

    @Test
    void rejectsAnyDoctypeBeforeBusinessLogic() {
        String input = """
            <?xml version="1.0"?>
            <!DOCTYPE invoice [
              <!ENTITY benign "synthetic">
            ]>
            <invoice>&benign;</invoice>
            """;

        assertThrows(
            Exception.class,
            () -> HardenedDom.parse(
                input.getBytes(java.nio.charset.StandardCharsets.UTF_8)
            )
        );
    }

    @Test
    void rejectsOversizedInput() {
        byte[] input = new byte[65537];
        assertThrows(
            IllegalArgumentException.class,
            () -> HardenedDom.parse(input)
        );
    }
}
```

### Limitations of this test

- `assertThrows(Exception.class)` proves DTDs are not accepted, yet **does not absolutely prove** zero I/O occurred before the exception.
- `HardenedDom.parse` could throw because a **security setting is unsupported by the provider**, rather than due to the DTD policy. The baseline test on valid XML must pass to distinguish the two.
- Java text blocks require a supporting Java version; use string concatenation for older versions.
- Add an integration test with a **local canary file/server** monitoring file/network access to confirm actual parser behavior.
- Add tests for SAX, StAX, XSLT, and SchemaFactory rather than inferring them from DOM tests.

## 28. pytest: verifying defusedxml and XML sink behavior

Assume `parse_invoice` from section 14 resides in `safe_invoice_xml.py`.

```python
import pytest
from safe_invoice_xml import parse_invoice

def test_valid_invoice_xml():
    root = parse_invoice(b"<invoice><id>demo</id></invoice>")
    assert root.tag == "invoice"

def test_doctype_with_benign_entity_rejected():
    doc = b"""<!DOCTYPE invoice [
      <!ENTITY benign "synthetic">
    ]><invoice>&benign;</invoice>"""

    with pytest.raises(ValueError):
        parse_invoice(doc)

def test_external_entity_rejected():
    doc = b"""<!DOCTYPE invoice [
      <!ENTITY lab SYSTEM "file:///sandbox/fixtures/sentinel.txt">
    ]><invoice>&lab;</invoice>"""

    with pytest.raises(ValueError):
        parse_invoice(doc)

def test_oversize_rejected():
    with pytest.raises(ValueError):
        parse_invoice(b"x" * 65537)

def test_malformed_rejected():
    with pytest.raises(ValueError):
        parse_invoice(b"<invoice><id></invoice>")
```

### Instrumentation test to add

Unit tests above verify **requests are rejected**. To be sure the parser **never attempted to read files or open network connections**, verify inside a sandbox with file/network auditing or swap the resolver for a test adapter recording every call. You cannot prove “zero access” solely from an exception thrown after parsing.

Never let fuzzers open Internet URLs or sensitive files; use local fixtures and quotas to prevent DoS.

## 29. Integration tests and non-destructive canaries

### Lab environment

```text
xml-parser-lab/
  fixtures/
    valid.xml
    with-benign-dtd.xml
    with-external-file-reference.xml
    with-external-http-reference.xml
  sentinel/
    secret-shaped-dummy.txt   # dummy data, contains no real secret
  logs/
    filesystem-events.json
    network-events.json
```

### Oracles to verify

1. Valid plain XML parses into the contracted typed object.
2. XML containing a DTD is rejected when forbidden by policy.
3. Zero file-open attempts against `sentinel`.
4. Zero HTTP/DNS requests to unintended mock endpoints.
5. Zero parser callbacks or transformer extensions executing outside policy.
6. Timeout/memory/size/depth quotas operate effectively.
7. Error responses return only public codes and request IDs.
8. Zero business side effects when parsing/validation fails.
9. Metrics/logs capture the right reason code without raw payloads.
10. Every supported provider/version/OS runs the same regression corpus.

**The canary file's contents never need to be disclosed.** Observe solely whether the parser attempted to access the file. This is defensive security testing in an authorized environment.

### Distinguish “blocked by parser” from “blocked by firewall”

If an outbound network request fails due to an egress firewall, that is defense in depth, **not proof the parser disabled external entity resolution**. Verify both parser config and attempted-access instrumentation.

## 30. Production operations: dependency upgrades, policy drift, and rollout

XML hardening is not a one-time setup. Framework/library/JDK/PHP/.NET versions, provider selection, and integration paths can shift.

### Operational workflow

1. **Maintain an inventory** of XML parsers/transforms and owners for every processing path.
2. Define a concrete **security contract** per operation.
3. Version and centralize hardened factory/adapter creation in one trusted module.
4. Forbid silent fallbacks to insecure factories when a feature is unsupported.
5. Pin/test dependency versions, parser providers, and configuration.
6. Maintain a regression corpus for DTD/entity/XInclude/XSD/XSLT/DoS cases.
7. Run tests on runtimes/OSes matching production.
8. Canary-roll out if legacy XML documents exist.
9. Monitor rejection rates, latency, memory, and business success metrics.
10. If a partner sends valid XML with a DTD that the app does not need, negotiate a **DTD-free format** rather than opening full XML external access.
11. Track exceptions only with explicit owner, expiry, approval, and containment.
12. After upgrades, confirm settings are still accepted by the provider and canary tests show zero external access.

### Policy as code (illustrative)

```yaml
# Example operational contract; not a vendor-standard config.
xml_policy:
  operation: invoice_import
  max_input_bytes: 65536
  allow_doctype: false
  allow_external_entities: false
  allow_external_dtd: false
  allow_xinclude: false
  allow_remote_schemas: false
  allow_user_stylesheets: false
  max_depth: 32
  max_nodes: 10000
  timeout_ms: 1500
  allowed_schema_ids: ["invoice-v2"]
  failure_mode: reject
```

Numbers in YAML are illustrative. Every limit must map to **real APIs and runtimes**; saving a config file does not mean those options took effect.

## 31. Misconceptions to avoid

- **“XML is just data; the parser cannot read files.”** External entities/resolvers can access resources.
- **“Enabling secure processing is enough.”** You still must configure external access and test the provider.
- **“Disabling external general entities suffices for all XML.”** Parameter entities, XInclude, schemas, and XSLT follow other paths.
- **“LIBXML_NONET blocks local files too.”** You cannot assume that.
- **“`no_network=True` means zero XXE.”** Local resources and other parsers/transformers still need checking.
- **“Checking DOCTYPE post-parse proves zero DTD processing.”** That is only a post-check after the parser already ran partway.
- **“SAX/StAX cannot DoS because they build no DOM.”** Handlers, depth/text, and resources can still blow up.
- **“Java XML parsers inherit settings from a single factory.”** DOM/SAX/StAX/XSLT/schema have separate factories.
- **“Valid SAML signature means the app reads the right element.”** Guard against wrapping and validate references.
- **“Schema validation never opens URLs by default.”** Imports/includes can invoke resolvers.
- **“XML from trusted partners is safe.”** Partners can have bugs or suffer compromise.
- **“XML-to-object libraries need no parser hardening.”** They may instantiate internal parsers.
- **“No unintended output means no file/network access.”** Audit access attempts directly.
- **“Firewall blocking egress means the parser is safe.”** Firewalls are only defense in depth.
- **“Rejecting XML with a DTD means zero XXE risk.”** Verify **when rejection occurs** and check side effects.
- **“DTD is the only resource-fetching path.”** XInclude, XSD, XSLT, and plugins can also open resources.
- **“Regex-stripping DOCTYPE before parsing is enough.”** It fails on XML grammar/encodings.
- **“Default XmlReader is always safe across all .NET.”** Defaults/overloads/versions vary.
- **“If a provider rejects a feature, ignore it for compatibility.”** Always fail closed.
- **“Disabling XXE fixes XPath injection too.”** XPath expression binding is a separate boundary.
- **“XML parser hardening stops cross-tenant record leaks.”** Authorization must be checked independently.
- **“A unit test receiving an exception proves zero side effects.”** File/network instrumentation and end-to-end testing are needed.

## 32. Implementation checklist: XML parser hardening

1. Are all XML parsers inventoried across the app, frameworks, libraries, import/export, and background jobs?
2. Are less-trusted XML sources identified, including stored data, webhooks, partners, and file uploads?
3. Does each operation have its own parser security contract?
4. When DTDs are unneeded, is **DOCTYPE rejected before the parser resolves external resources**?
5. Are external general/parameter entities disabled per parser API?
6. Is external DTD/schema/stylesheet access disabled or restricted to a trusted registry?
7. Is XInclude disabled when unnecessary?
8. Does XSLT use trusted stylesheets only, rejecting arbitrary user sources/URIs?
9. Do unsupported parser settings **fail closed**, never ignored or fallen back?
10. Are JAXP DOM/SAX/StAX/SchemaFactory/TransformerFactory configured and tested independently?
11. Are Java object mappers/JAXB/SOAP wrappers inspected for the real internal parsers they create?
12. Does Python use `defusedxml`/hardened readers with clear understanding of their limits?
13. Does `lxml` disable unsafe entity/network/DTD behaviors and enforce a strict DTD policy?
14. Does .NET use `XmlReaderSettings` with `DtdProcessing.Prohibit`, null resolver, and quotas?
15. Does PHP/libxml avoid NOENT/DTDLOAD/DTDVALID/PARSEHUGE without treating NONET as sufficient?
16. Are Go/Node XML libraries evaluated against exact versions/defaults and security fixtures?
17. Are raw bytes, encodings, decompression ratios, and XML depth/node/text/attribute counts bounded?
18. Do parsers/transformers have CPU/memory/time/concurrency budgets and cleanup?
19. Are runtime identity/file/network permissions least-privilege with egress restrictions?
20. Do validation/XSD resources use trusted IDs and integrity/versioning without raw `schemaLocation`?
21. Do resolvers enforce strict allowlists with no fallback to arbitrary local files/network?
22. Do SOAP/SAML verify signatures/issuers/audiences/references and guard against XML Signature Wrapping?
23. Do XPath expressions use bindings/typed APIs instead of raw string concatenation?
24. Is parsed XML data authorized per user/tenant before business use?
25. Does XML text emitted to HTML/email/PDF enforce context-appropriate output encoding/sanitization and permissions?
26. Do error responses emit public codes without echoing raw XML/stacks/local paths/secrets?
27. Do logs/metrics use bounded fields, reason codes, trusted request IDs, and retention policies?
28. Are regression tests present for valid XML, benign DTDs, external file/http entities, XInclude/XSD/XSLT, and malformed inputs?
29. Do tests verify **zero file/network access attempts**, not merely rejection status codes?
30. Do tests verify size/depth/expansion/timeout limits and rejection before side effects?
31. Are tests executed on the exact deployed provider/JDK/PHP/libxml/.NET/OS/dependency versions?
32. Is there a rollout/canary/rollback policy if legacy integrations rely on DTDs?
33. Do all parser security policy exceptions have owners, expiries, and review approvals?
34. Is the corpus re-run whenever parsers/providers/frameworks upgrade or input pipelines change?

**Core principle:** **XML parser hardening must govern parser behavior before it ingests untrusted XML**, not merely filter input or catch exceptions post-parse. **Disable DTDs, external entities, XInclude, and external resource fetching when unnecessary; restrict schemas/XSLT to trusted sources; enforce quotas and isolate file/network permissions.** Test every factory and wrapper with harmless canaries, confirm **zero unintended file/network access**, and protect downstream sinks such as XPath, HTML, logs, and business authorization. **Done means both configuration and real behavior on the production provider/version satisfy an explicitly documented security contract.**
