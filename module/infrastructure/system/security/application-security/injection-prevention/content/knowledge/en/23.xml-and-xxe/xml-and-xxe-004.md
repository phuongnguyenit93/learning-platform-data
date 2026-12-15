# Secure XML Parser — Configuring XML Parsers Against XXE and Resource Abuse

> **Chapter:** XML and XXE  
> **Lesson:** Secure XML parser  
> **Scope:** Application Security — Injection Prevention

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **well-formed XML**, **DTD**, **entity**, **external entity**, **XML schema**, **namespace**, and post-parse processing layers.
2. Explain why a misconfigured XML parser can cause **XML External Entity (XXE)**, unintended resource reading, SSRF, and **entity-expansion denial of service**.
3. Enforce a policy **forbidding DTDs/external entities** when not needed by business logic, rather than relying on string filtering or network-only restrictions.
4. Configure Java **JAXP DOM, SAX, StAX, JAXB, `SchemaFactory`, `TransformerFactory`** with proper boundaries; understand the difference between APIs and parser implementations.
5. Select defensive libraries and settings in **Python**, **.NET**, **PHP**, and **Go**, understanding the limits of each library and parse path.
6. Design a **parse → validate → authorize → query/transform → output** pipeline without allowing XPath/XQuery/XSLT, XInclude, or schema loading to re-open resource access.
7. Set limits on **input bytes, depth, node count, attribute/text size, entity expansion, CPU, and memory**, while handling errors and logs safely.
8. Write unit/integration tests confirming the parser rejects DTDs and external resource loading, runs on the exact runtime/version, and causes no unintended file/network access.

## 1. Why Can "Just Reading XML" Be Dangerous?

Many applications accept XML from APIs, SOAP, SAML, configurations, manifests, office documents, imports/exports, SVGs, feeds, and integration partners. XML looks like text-based data, yet the XML language includes mechanisms to **define and reference entities**, **DTDs**, **external subsets**, and related processing features.

An application might simply want to extract values:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<invoice>
  <id>INV-481</id>
  <total currency="VND">150000</total>
</invoice>
```

If the parser is configured to automatically load external entities/DTDs or resources via a resolver, external XML can cause the parser to **access data unintended by the API** right at the stage of building DOM trees or SAX events.

Notably, the following code looks completely ordinary:

```java
DocumentBuilder builder = DocumentBuilderFactory
        .newInstance()
        .newDocumentBuilder();

Document document = builder.parse(inputStream);
```

However, **actual capabilities** depend on the JDK, XML provider, factory configuration, entity resolver, and subsequent APIs. Never assume safety solely because a parser ships in the standard library.

A **Secure XML parser** is a **configured and verified policy**: the parser accepts only the XML syntax required by business logic, never reads arbitrary files or URLs, grants no unneeded execution capabilities, and enforces resource limits.

## 2. XXE, DTDs, and Entities: Core Concepts

In XML, an **entity** is a mechanism for naming a string or content that can be referenced. Predefined entities like `&amp;` or `&lt;` represent characters.

A simple internal DTD can define an entity:

```xml
<?xml version="1.0"?>
<!DOCTYPE note [
  <!ENTITY greeting "Hello">
]>
<note>&greeting;</note>
```

A parser with DTD/entity processing enabled can turn the `&greeting;` reference into the string `Hello`.

An **external entity** references another resource, such as a file or URL. In an isolated test fixture:

```xml
<?xml version="1.0"?>
<!DOCTYPE note [
  <!ENTITY external SYSTEM "file:///fixtures/marker.txt">
]>
<note>&external;</note>
```

The example above illustrates syntax only and **does not require accessing a real file**. If the parser has privileges to load external entities, it may attempt to open the specified path. In a real system, the target resource could be a sensitive file or an unauthorized network address.

### Distinguishing the Terms

| Component | Role | Security Relevance |
| --- | --- | --- |
| XML document | Data containing elements/attributes/text | Requires size, schema, and content limits |
| Internal entity | Entity defining a value inside the document | Can cause excessive entity expansion |
| External general entity | Entity referencing an external resource | Can cause file read/SSRF if resolved |
| External parameter entity | Entity used within a DTD | Can access resources during DTD processing |
| External DTD subset | DTD loaded via SYSTEM/PUBLIC identifier | Can trigger network/file I/O |
| XSD schema | Defines XML structure/types | Can include/import schemas if permitted |
| XInclude | Mechanism inserting other documents into XML | A processing layer that can load files/URLs |
| XSLT | Transforms XML | Engine may have privileges to read extra documents |
| XPath/XQuery | Queries/expressions over XML | Separate injection and resource-access risks |

**Do not confuse "DTD is unused by business logic" with "DTD is safe because the parser is only validating".** DTDs are also a mechanism for loading external resources and require an explicit policy.

## 3. Potential Impacts of Over-Privileged Parsers

| Risk | Commonly Associated Condition | Consequences to Consider |
| --- | --- | --- |
| File read via external entity | Parser allows external entity/file resolution | Exposure of configs, tokens, internal info |
| SSRF | Parser or resolver fetches URLs | Calls to internal services, cloud metadata, unintended endpoints |
| External DTD loading | Parser fetches external subset | Network/file I/O before the app inspects content |
| Entity expansion DoS | Repeated/nested entity processing without limits | Heavy CPU/memory spike, hung requests |
| Large XML / deep nesting | No size/depth/node limits | Resource exhaustion, stack overflow, slow processing |
| Schema/XInclude/XSLT loading | Post-parse stage allows URI fetches | Re-opens file/network read channels |
| XPath/XQuery injection | Input concatenated into query syntax | Alters query logic/data access scope |
| Cross-tenant data exposure | Missing authorization on documents/XML resources | Returns data not belonging to the principal |
| Error disclosure | Returning raw parser exceptions | Exposes paths, backend structure, schemas |
| Unsafe XML-to-HTML output | Missing context-appropriate encoding | Can cause XSS even when XML parsing is safe |

**Non-uniform impact:** One parser may reject external entities yet accept an enormous XML document; another may cap size yet retain a resource-fetching resolver. Defense in depth across multiple layers is needed.

## 4. Secure Flow: From Request to XML Result

```mermaid
flowchart TD
    A[HTTP / SOAP / queue / uploaded XML] --> B[Input byte limit and content policy]
    B --> C[Securely configured parser]
    C --> D{Out-of-contract DTD/external entity?}
    D -->|Yes| X[Reject before business processing]
    D -->|No| E[XML structure/namespace/schema validation]
    E --> F[Authorization and tenant scope]
    F --> G[XPath query/transform via safe APIs]
    G --> H[Output encode/serialize per sink]
    H --> I[Response + audit/quota]
    J[External file/network/schema resolver] --> K[Denied by default]
```

At each step, establish:

1. **XML source:** user, partner, uploaded file, storage, or internal application?
2. **Parser/provider:** which DOM/SAX/StAX implementation is actually running?
3. **Necessary features:** is processing DTD, XInclude, or schema imports genuinely required?
4. **File/network privileges:** which resources can the parser read under the process's OS identity?
5. **Post-parse stages:** does code instantiate a second parser/validator/transformer?
6. **Budgets:** are size, time, and concurrent document limits enforced?
7. **Testing:** have you verified the parser does not access fixture files/servers when input contains external references?

The most effective defense is usually **denying the parser capabilities that do not serve business needs upfront**, rather than trying to filter payloads after the parser has already fetched resources.

## 5. Recommended Default Policy: Reject DTDs

For APIs that only need to exchange XML data according to a schema, **disallowing DTDs** is a simple and easily verifiable configuration.

A contract can require:

- Data is well-formed XML, UTF-8 or an explicitly permitted encoding.
- Only one root element belonging to the defined namespace.
- **No DOCTYPE**, internal/external DTD, or document-defined entities.
- No automatic external resource fetching during parsing, schema validation, or transformation.
- Limits on bytes/depth/nodes and field sizes.
- No XInclude/XSLT or extension I/O beyond requirements.
- Schema, object-permission, and tenant checks before use.

**Benefit of rejecting DTDs:** eliminates both external entities that depend on DTDs and many forms of entity expansion via entity definitions. When DTDs are genuinely required, `disallow-doctype-decl=true` cannot be used blindly; a **restricted DTD design** with a trusted resolver, pinned sources, and dedicated resource limits is needed.

### Two Policy Levels

| Level | DTD | External Entity/DTD | When to Use |
| --- | --- | --- | --- |
| **Strict XML data** | Rejected | Disallowed | API/JSON equivalents, SOAP/SAML if protocol needs no DTD |
| **Legacy DTD-compatible** | Only when needed and controlled | Offline allowlist resolver; no arbitrary URL access | Legacy formats mandating DTD |

Prefer the first level. Never open the second mode merely to let a contract-violating XML file "parse through".

## 6. Security Flags Cannot Be Interpreted by Generic Names

In Java and other XML libraries, options have differing names or URIs. Distinguish:

| Flag/Property | Primary Meaning | Limitation |
| --- | --- | --- |
| Disallow DOCTYPE | Prevents documents from declaring DTDs | Parser/provider-dependent |
| Disable external general entities | Does not resolve external general entities | Does not guarantee disabling external parameter entities |
| Disable external parameter entities | Does not fetch external parameter entities | Does not guarantee blocking external DTD subsets |
| Disable external DTD loading | Does not fetch external DTDs | Does not guarantee disabling internal entities |
| Disable entity expansion | Reduces/changes how entities expand | Does not replace DTD bans or access controls |
| Secure processing | Limits certain processing per provider | Does not by default guarantee blocking all files/networks |
| Access external DTD/schema | Restricts protocols for external resources | Must be applied at the right factory and validator |
| XInclude off | Does not process includes in parser | XInclude may still be run in a separate stage |
| No-network mode | Blocks certain network fetches | Does not automatically block local-file access |
| Resource/depth limits | Prevents resource abuse | Does not replace resource access controls |

**There is no universal `"safe=true"` flag** protecting all XML processing. An option unsupported by a provider **must be detected**, never silently ignored to continue parsing with a weak configuration.

## 7. Java/JAXP DOM: Configure Before Parsing

Java provides the DOM API via `DocumentBuilderFactory` and `DocumentBuilder`. For untrusted XML data, configure the factory **before** building the parser and never ignore configuration errors.

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class SecureDomReader {
    public static Document parse(InputStream xml)
            throws Exception {
        DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);
        f.setValidating(false);
        f.setXIncludeAware(false);
        f.setExpandEntityReferences(false);

        // For strict XML contracts: reject all DOCTYPEs.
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

        // Any setFeature/setAttribute failure => do not parse.
        DocumentBuilder builder = f.newDocumentBuilder();
        return builder.parse(xml);
    }
}
```

### Why Layer Multiple Settings?

- `disallow-doctype-decl=true` enforces the **reject DTD** policy.
- External-general/parameter and load-external-dtd flags reduce surface area across other providers/contracts.
- `ACCESS_EXTERNAL_DTD=""` and `ACCESS_EXTERNAL_SCHEMA=""` restrict external resource access under JAXP.
- `setXIncludeAware(false)` blocks the inclusion path if supported by the provider.
- `FEATURE_SECURE_PROCESSING` applies additional limits supported by the provider.
- `setExpandEntityReferences(false)` is **not** a primary XXE control; never rely on this flag alone.

**Fail closed:** If the provider does not support a mandatory feature/attribute, the factory may throw an exception. Let the request or component initialization **fail safely**; never catch the error and continue using a default parser. In production apps, build the parser factory at service startup with health/startup tests and safe logging.

**Not yet production-complete:** The example assumes the XML stream already has an ingress **byte cap**. DOM holds the XML tree in memory; size/depth/node limits and concurrency controls are also required.

## 8. Java DOM: Limit Bytes Before the Parser Builds a Tree

Even when DTDs are rejected, a massive valid XML document can cause DOM to consume large amounts of memory.

An illustrative approach in Java 11+:

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;

public final class BoundedXmlInput {
    private static final int MAX_XML_BYTES = 1_000_000;

    public static ByteArrayInputStream readLimited(InputStream in)
            throws IOException {
        byte[] bytes = in.readNBytes(MAX_XML_BYTES + 1);

        if (bytes.length > MAX_XML_BYTES) {
            throw new IOException("XML exceeds limit");
        }
        return new ByteArrayInputStream(bytes);
    }
}
```

Usage flow:

```java
try (InputStream upload = getAuthorizedUploadStream()) {
    ByteArrayInputStream limited =
        BoundedXmlInput.readLimited(upload);
    Document xml = SecureDomReader.parse(limited);
    // Proceed to schema/namespace/authorization.
}
```

`getAuthorizedUploadStream()` is an illustrative application function that must be implemented. Limits must also be applied at the HTTP gateway, decompression, and file download stages to avoid reading huge compressed payloads before reaching `readLimited`.

**A byte cap does not automatically limit DOM depth or complexity.** Test with deep trees, many attributes, many text nodes, and your real-world formats.

## 9. Java SAX: Event-Based Parsing with External Entities Disabled

**SAX** emits events while reading XML rather than always building a DOM. It can reduce memory usage in many streaming workloads, yet **is not automatically immune to XXE**.

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import javax.xml.parsers.SAXParser;
import org.xml.sax.helpers.DefaultHandler;

public final class SecureSaxReader {
    public static void parse(
            InputStream xml, DefaultHandler handler) throws Exception {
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

        SAXParser parser = f.newSAXParser();
        parser.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        parser.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        parser.parse(xml, handler);
    }
}
```

**Limitations:** SAX parser factories/providers may not support certain flags/properties. Those cases must **raise a configuration error**, not fall back. The handler must also bound element count, depth, text/attribute sizes, and in-memory state.

A SAX handler that appends every text chunk into an unbounded `StringBuilder` can still suffer DoS, even if the parser builds no DOM.

## 10. Java StAX: Do Not Use Defaults for Untrusted XML

**StAX** (`XMLInputFactory`) is a pull-style XML reading API. StAX XXE configuration differs from DOM/SAX:

```java
import java.io.InputStream;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.XMLConstants;

public final class SecureStaxReader {
    public static XMLStreamReader create(InputStream xml)
            throws Exception {
        XMLInputFactory f = XMLInputFactory.newFactory();

        // Reject/restrict DTD processing and external entities.
        f.setProperty(XMLInputFactory.SUPPORT_DTD, Boolean.FALSE);
        f.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
            Boolean.FALSE
        );
        f.setProperty(
            XMLInputFactory.IS_REPLACING_ENTITY_REFERENCES,
            Boolean.FALSE
        );
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");

        return f.createXMLStreamReader(xml);
    }
}
```

Usage:

```java
XMLStreamReader reader = SecureStaxReader.create(stream);
try {
    while (reader.hasNext()) {
        int event = reader.next();

        // Additional defense: do not accept DTD events.
        if (event == XMLStreamConstants.DTD) {
            throw new IllegalArgumentException("DTD is not supported");
        }
        // Count depth/nodes and enforce business schema.
    }
} finally {
    reader.close();
}
```

**Provider-specific note:** Different StAX implementations vary in whether they emit a DTD event or immediately throw upon encountering DOCTYPE even when `SUPPORT_DTD=false`. Run integration tests on the exact deployed provider. Unsupported `setProperty` calls must fail closed; never assume JAXP DOM flags apply verbatim to StAX.

If an API returns an `XMLStreamReader` to a caller, the caller must maintain clear ownership/cleanup of both the input stream and reader. Confirming that the parser does not expand external entities still requires testing with fixture resources, not just asserting a property was set.

## 11. Java: XML Schema Validation Must Protect Its Own Resolver

An XML document may have no DTD yet require **XSD validation**. XSD has `include`/`import` and schema lookup mechanisms. This is **an independent resource-access path** separate from external entities in the document parser.

If schemas are deployed by developers alongside the app, load only approved schemas and restrict external access:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

public final class SecureSchemaValidator {
    public static Schema compileTrustedSchema(InputStream trustedXsd)
            throws Exception {
        SchemaFactory f = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI
        );
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        // Schema source is a deployment-managed resource;
        // never take raw URLs/paths from the request.
        return f.newSchema(new StreamSource(trustedXsd));
    }

    public static void validate(
            Schema trustedSchema, InputStream alreadyBoundedXml)
            throws Exception {
        Validator v = trustedSchema.newValidator();
        v.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        v.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        v.validate(new StreamSource(alreadyBoundedXml));
    }
}
```

**Important:** Two separate parses can happen if the application both parses a DOM and passes a stream to the validator. When calling `Validator.validate(StreamSource)`, check which parser the validator uses internally and apply appropriate external access restrictions. A simpler pipeline can be:

1. Limit bytes.
2. Parse with a **secure parser** with DTDs prohibited.
3. Validate a **`DOMSource`** against a securely compiled schema.
4. Check namespace/root/cardinality/authorization before use.

Example with a controlled DOM:

```java
import javax.xml.transform.dom.DOMSource;

Validator validator = trustedSchema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
validator.validate(new DOMSource(secureDocument));
```

**Never trust `xsi:schemaLocation` inside the document** as a directive permitting fetching a schema from the Internet. An external document must not choose which schema the backend fetches and validates against. If an XSD has valid includes/imports, use an **offline catalog/resolver managed by deployment**.

## 12. Java/JAXB: Unmarshalling Still Depends on the Parse Layer

JAXB converts XML into objects. It does not automatically guarantee external entity processing is disabled in every invocation form.

Anti-pattern:

```java
// Do not pass a raw InputStream if you do not know how the underlying
// parser/provider handles DTDs/external entities.
Object result = unmarshaller.unmarshal(untrustedInputStream);
```

A clearer approach is to create a configured XML reader and pass it to JAXB:

```java
import javax.xml.bind.JAXBContext;
import javax.xml.bind.Unmarshaller;
import javax.xml.stream.XMLStreamReader;

JAXBContext context = JAXBContext.newInstance(Invoice.class);
Unmarshaller unmarshaller = context.createUnmarshaller();

XMLStreamReader safeReader =
    SecureStaxReader.create(alreadyBoundedInput);

try {
    Invoice invoice = (Invoice) unmarshaller.unmarshal(safeReader);
    // Validate schema, fields, and permissions at the business layer.
} finally {
    safeReader.close();
}
```

`Invoice` is a hypothetical data class; in newer versions using Jakarta XML Binding, the package may be `jakarta.xml.bind` instead of `javax.xml.bind`.

**Control point:** Configure **the exact parser that actually reads the bytes**, not just the mapper/unmarshaller. Avoid re-parsing an XML string or another input stream downstream with an API that has weak defaults.

When mapping XML to objects, also validate types, collection/cardinality limits, and field permissions. XXE prevention does not replace schema validation or authorization.

## 13. Java XSLT: A Safe Parser Does Not Automatically Lock Down the Transformer

XSLT is an XML transformation language capable of referencing related resources depending on the engine/extensions. Safely parsing an input document **does not prove** the transformation step will not load external documents or stylesheets.

Defensive configuration pattern:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;

TransformerFactory f = TransformerFactory.newInstance();
f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
f.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

// Compile only developer/deployment-managed stylesheets.
// Never accept raw XSLT source or stylesheet URLs from requests.
```

Requirements:

- XSLT sources belong to trusted templates/transformations.
- Do not allow users to pick `document()` targets or arbitrary loaders.
- Restrict external stylesheets/imports/includes.
- Do not register extension functions with unnecessary file/network/DB privileges.
- Enforce output size limits, timeouts, and concurrency caps on transforms.
- If output is serialized further into HTML/JS/XML, apply **sink-appropriate output encoding**.

**Important distinction:** `ACCESS_EXTERNAL_STYLESHEET` applies to the transformer factory, while `ACCESS_EXTERNAL_SCHEMA` applies to schema validation. Setting a flag on a DOM parser does not propagate to subsequent APIs.

## 14. Java: Secure Processing, Entity Limits, and Fail-Closed Startup

JAXP includes `XMLConstants.FEATURE_SECURE_PROCESSING` and XML processing limit mechanisms depending on JDK/provider. Properties limiting entity expansion, element depth, total entity size, and total memory may exist per version.

**Configuration principles:**

1. Enforce **input byte limits** at the gateway/application.
2. Reject DTDs if the contract does not require them.
3. Disable external entities/DTD/schema access on **every factory used in the pipeline**.
4. Enable secure processing and any limits verified to be supported by the runtime.
5. Limit depth/nodes/text at the processing layer when the API lacks direct flags.
6. Limit concurrency, timeouts, and process memory.
7. If a required security flag is unsupported, **do not silently ignore**.
8. Include XML parser configuration in startup integration tests and deployment reviews.

### Avoid Accidental Fallbacks

```java
// UNSAFE:
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl", true
    );
} catch (Exception ignored) {
    // Still parses using defaults after the error.
}
```

Replace with:

```java
// Let configuration errors prevent parser usage.
factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl", true
);
```

If a provider does not support a flag and the system must support that provider, **design a verified alternative path** rather than silently relaxing policy.

## 15. Python: `defusedxml` for Untrusted XML

In Python, `defusedxml` is a defensive option used to mitigate entity/DTD risks when reading untrusted XML. ElementTree example:

```python
from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

MAX_XML_BYTES = 1_000_000

def parse_invoice_xml(xml_bytes: object):
    if not isinstance(xml_bytes, bytes):
        raise ValueError("XML data must be bytes")
    if not (1 <= len(xml_bytes) <= MAX_XML_BYTES):
        raise ValueError("Invalid XML size")

    try:
        root = SafeET.fromstring(
            xml_bytes,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (DefusedXmlException, ParseError):
        raise ValueError("Unsupported XML") from None

    if root.tag != "invoice":
        raise ValueError("Invalid XML root")

    return root
```

**Protective points:**

- `forbid_dtd=True`: rejects DTDs under a strict XML policy.
- `forbid_entities=True`: forbids entity definitions.
- `forbid_external=True`: rejects external references.
- Byte cap prevents oversized input at the application layer.
- Root element is checked against the contract.

**Limitations:** `defusedxml` does not automatically cap every resource vector. If a document has hundreds of thousands of elements or attributes, the application still needs depth/node limits and quotas. Using a safe library also does not replace field-level validation or authorization.

The example uses namespace-free XML for clarity; if a protocol defines namespaces, check the **expanded name** rather than comparing raw local names and ignoring namespaces.

## 16. Python `lxml`: `no_network` Does Not Replace Prohibiting DTDs

The `lxml` library (based on libxml2) exposes granular parser configuration. For ordinary data XML, configure:

```python
from lxml import etree

MAX_XML_BYTES = 1_000_000

def parse_untrusted_lxml(xml_bytes: object):
    if not isinstance(xml_bytes, bytes):
        raise ValueError("XML must be bytes")
    if not (1 <= len(xml_bytes) <= MAX_XML_BYTES):
        raise ValueError("XML exceeds limit")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        dtd_validation=False,
        huge_tree=False,
        recover=False,
        remove_comments=False,
    )

    try:
        root = etree.fromstring(xml_bytes, parser=parser)
    except etree.XMLSyntaxError:
        raise ValueError("Invalid XML") from None

    # Strict policy: do not accept DOCTYPE even though the parser
    # is set not to automatically resolve external entities.
    docinfo = root.getroottree().docinfo
    if docinfo.doctype:
        raise ValueError("DOCTYPE is not permitted")

    return root
```

Understand each flag accurately:

- `resolve_entities=False`: disables normal entity-reference expansion.
- `load_dtd=False`: does not actively fetch DTDs.
- `no_network=True`: restricts network access; **does not automatically block filesystem access**.
- `dtd_validation=False`: does not require DTD validation.
- `huge_tree=False`: keeps parser safety limits active without enabling limit-bypass mode.
- `recover=False`: refuses to continue parsing malformed documents as if valid.
- Inspect `docinfo.doctype` to enforce a policy rejecting DTDs.

**Important limitation:** Detecting DOCTYPE **after** parsing is not the sole strategy to block external access. Primary protection lies in **disabling all resolution/loading** before parsing and verifying the libxml2/lxml version, custom resolvers, and subsequent APIs. If the system requires rejecting DOCTYPE **prior to any DTD processing**, use a parser/API with a verified DTD-disallow mechanism.

Never use `no_network=True` as an excuse to enable `resolve_entities=True` or `load_dtd=True` on user input.

## 17. Python Stdlib: Do Not Equate All XML APIs

Python includes multiple XML APIs in its standard library:

- `xml.etree.ElementTree`.
- `xml.dom.minidom`.
- `xml.sax` and SAX parsers.
- `xml.parsers.expat`.
- Other APIs with built-in parsers/serializers.

They **do not have identical DTD/external-entity capabilities** across all versions and runtimes. For instance, Python's `ElementTree` generally does not expand external general entities like a full DTD parser, but that does not prove immunity to all XML DoS or malicious inputs.

### Review Approach

1. Standardize on **one approved parser/entrypoint** for external input.
2. Use `defusedxml` or an equivalent safe mechanism where appropriate.
3. Do not enable SAX external entity features for "data compatibility".
4. Do not serialize a safely parsed XML tree back to text and re-parse it with a library using different defaults.
5. Track Python/Expat versions, packages, and dependency security updates.
6. Test in a production-like environment; do not extrapolate from examples of other library versions.

**Warning:** "From the standard library" is not a guarantee that all XML inputs are handled safely in every scenario.

## 18. .NET: `XmlReaderSettings` with DTDs Prohibited

In .NET, `XmlReader` lets you configure DTD processing and resolvers. For ordinary data XML:

```csharp
using System;
using System.IO;
using System.Xml;

public static class SecureXmlReader
{
    public static XmlDocument Parse(Stream xmlStream)
    {
        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 1_000_000,
            MaxCharactersFromEntities = 1_000,
            IgnoreComments = true,
            IgnoreProcessingInstructions = true
        };

        using var reader = XmlReader.Create(xmlStream, settings);

        var doc = new XmlDocument
        {
            XmlResolver = null
        };
        doc.Load(reader);

        if (doc.DocumentElement?.LocalName != "invoice" ||
            doc.DocumentElement.NamespaceURI != "")
        {
            throw new XmlException("Invalid XML root");
        }

        return doc;
    }
}
```

**Meaning:**

- `DtdProcessing.Prohibit` tells the parser to reject DTDs.
- `XmlResolver = null` prevents the resolver from fetching external resources through this mechanism.
- `MaxCharactersInDocument` and `MaxCharactersFromEntities` supply additional reading limits.
- `XmlDocument.XmlResolver = null` provides defense in depth at the DOM document.
- Byte caps/timeouts must exist at request/file ingress; `MaxCharactersInDocument` does not limit compressed upload size.
- Root name/namespace is only the first check; schema, content, and authorization remain.

Safe policy depends on the **exact .NET version and API used**. Do not set `XmlResolver=null` in one place and switch to another API with different default parser settings. In particular, if the application uses XSLT/XPath, `XmlSchemaSet`, legacy `XmlValidatingReader`, or custom resolvers, review them separately.

## 19. PHP/libxml: Do Not Enable Entity Substitution Arbitrarily

PHP commonly uses `DOMDocument`/`SimpleXML` backed by libxml. Certain libxml flags enable DTD loading or entity expansion, so configuration must be appropriate.

Illustrative approach for request XML when **DTDs are unneeded**:

```php
<?php

function parseInvoiceXml(string $xml): DOMDocument
{
    if ($xml === '' || strlen($xml) > 1_000_000) {
        throw new InvalidArgumentException('Invalid XML');
    }

    $doc = new DOMDocument();

    // LIBXML_NONET restricts network access, but is NOT a standalone
    // defense against XXE or local-file access.
    if (!$doc->loadXML($xml, LIBXML_NONET)) {
        throw new InvalidArgumentException('Invalid XML');
    }

    // Application contract forbids DOCTYPE.
    if ($doc->doctype !== null) {
        throw new InvalidArgumentException('DOCTYPE is not permitted');
    }

    if ($doc->documentElement?->localName !== 'invoice') {
        throw new InvalidArgumentException('Invalid XML root');
    }

    return $doc;
}
```

**Note the limitations of the PHP example:**

- Do not enable `LIBXML_NOENT`, `LIBXML_DTDLOAD`, `LIBXML_DTDVALID`, or options that load entities/DTDs without a proven requirement.
- `LIBXML_NONET` only restricts networking; it **does not automatically block `file:` URIs**.
- Rejecting `doctype` post-parse must be paired with a policy **not enabling entity substitution or external DTD loading** beforehand; verify the libxml/PHP version and options enabled elsewhere.
- On some systems, parser warnings may leak into responses or logs. Production must capture errors with a proper error handler without exposing content or local paths, and avoid mutating global error state carelessly.
- Large/deep DOMs still require quotas even without XXE.

If business logic mandates rejecting DTDs **before any processing**, prefer an XML parser/entrypoint that can be configured and tested to do so explicitly, rather than relying solely on checking `$doc->doctype` after parsing.

## 20. Go `encoding/xml`: Controlling Directives and Resource Limits

Go's `encoding/xml` package differs from full DTD-supporting engines; it **does not automatically fetch external entities** like a general XML resolver. However, that does not replace resource limits and input policies.

Example token-based parser with a policy **rejecting XML directives**, checking depth and element count:

```go
package securexml

import (
    "bytes"
    "encoding/xml"
    "errors"
    "io"
)

const (
    maxBytes    = 1_000_000
    maxDepth    = 32
    maxElements = 10_000
)

func ParseTokens(r io.Reader) error {
    data, err := io.ReadAll(io.LimitReader(r, maxBytes+1))
    if err != nil {
        return err
    }
    if len(data) == 0 || len(data) > maxBytes {
        return errors.New("XML size invalid")
    }

    decoder := xml.NewDecoder(bytes.NewReader(data))
    decoder.Strict = true

    depth := 0
    elements := 0

    for {
        token, err := decoder.Token()
        if err == io.EOF {
            if depth != 0 {
                return errors.New("XML unbalanced")
            }
            return nil
        }
        if err != nil {
            return errors.New("XML invalid")
        }

        switch token.(type) {
        case xml.Directive:
            // Reject DOCTYPE and directives in contracts
            // that do not require DTDs.
            return errors.New("XML directive forbidden")

        case xml.StartElement:
            depth++
            elements++
            if depth > maxDepth || elements > maxElements {
                return errors.New("XML too complex")
            }

        case xml.EndElement:
            depth--
            if depth < 0 {
                return errors.New("XML unbalanced")
            }
        }
    }
}
```

**Limitations of the example:**

- Focuses on size/depth/node/directive limits; the application still needs root/schema/namespace checks, attribute size, text size, content semantics, and authorization.
- An XML declaration is `xml.ProcInst`, not `xml.Directive`; the code above rejects directives such as DOCTYPE but does not yet enforce a specific policy for all processing instructions.
- `encoding/xml` does not automatically provide full XSD validation. If passing XML to another schema library or C library, apply secure settings on the new parser.
- An `io.LimitReader` prior to decompression **does not block a zip bomb**: bound data after decompression.
- Do not populate custom `Decoder.Entity` mappings from unverified data or fetch external resources to "fix" malformed XML.

For legitimately large XML payloads, a streaming decoder with a byte counter and quotas can be used instead of holding `data` in RAM; always prioritize an **explicit resource contract**.

## 21. JavaScript/Node and Browsers: Know Which Parser Actually Runs

Browsers provide `DOMParser`:

```javascript
const parser = new DOMParser();
const document = parser.parseFromString(xmlString, "application/xml");
```

Its behavior differs from server-side `DocumentBuilderFactory` or libxml2. Even so, **never treat `DOMParser` as a sanitizer by default**, or assume all URIs/traversals in a document are trustworthy.

When XML must be read in the frontend:

- Do not use parsed results to construct raw HTML via `innerHTML` if they contain untrusted text.
- Bound input bytes/chars and check parser errors per browser behavior.
- Do not process XInclude/XSLT/transformers or external resources unless required by the app.
- Never use client-side checks in place of server authorization.
- If passing XML DOM to another API that can fetch URLs, review that sink.

In **Node.js**, XML libraries (SAX-like, DOM implementations, libxml wrappers) vary in DTD/entity policies. You should:

1. Identify the package and version.
2. Read the package's documentation on entity resolution and external DTDs.
3. Disable external resolution and unnecessary features.
4. Bound size/depth/CPU.
5. Test file/network access on the exact package, not only syntax.
6. Avoid chaining a safe package A into a package B with different defaults.

**Never make a blanket claim that "JavaScript XML parsers are safe by default"** for all Node/browser libraries, as they do not share the same engine or capabilities.

## 22. Schema, Namespace, and Root: A Safe Parser Does Not Validate Content

**Secure parsing** ensures only that XML is read using permitted features. An XML document can still be well-formed while **violating the business contract**.

Example with identical local name `invoice` but different namespaces:

```xml
<invoice xmlns="urn:example:invoices:v1">
  <id>INV-481</id>
  <total>150000</total>
</invoice>
```

```xml
<invoice xmlns="urn:untrusted:format">
  <id>INV-481</id>
  <total>150000</total>
</invoice>
```

If an application compares only the string `"invoice"` while ignoring the namespace, it may mistakenly accept a document from another protocol.

Verify:

- **Root expanded name:** namespace URI + local name.
- Schema version, required elements/attributes.
- Data types, enums, patterns, lengths, and ranges.
- Cardinality of `id`, `total`, `lineItem`, and repeating elements.
- Element order or choices when specified by the schema.
- Permitted namespaces and proper prefix handling.
- Never use an XPath matching "the first node with that name" and ignore remaining nodes.
- Limit collections and nested depth even when XML conforms to the schema.

Python example checking expanded name:

```python
EXPECTED_ROOT = "{urn:example:invoices:v1}invoice"

def verify_invoice_root(root):
    if root.tag != EXPECTED_ROOT:
        raise ValueError("Invalid XML namespace or root")
```

Use a **server-owned XSD** when performing schema validation; never let input XML arbitrarily request fetching `schemaLocation`.

### Do Not Infer Authorization from Validated XML

Schema-valid XML can still declare someone else's `tenantId` or `invoiceId`. Authorization policies must derive the principal/tenant from authenticated context, never from client-supplied fields.

## 23. Entity Expansion DoS Does Not Necessarily Require Network Fetches

XXE draws attention to file URIs and HTTP URLs. However, XML entities can also create **complexity when expanding content**.

A small internal entity:

```xml
<?xml version="1.0"?>
<!DOCTYPE greeting [
  <!ENTITY word "Hello">
]>
<greeting>&word;</greeting>
```

When an engine permits many nested/multiplied entities, the text the parser must process can vastly exceed the original input. This class of issue is often called an **XML entity expansion bomb**.

**There is no need to run a resource-exhausting test** to understand the mechanism. In test suites, a small fixture with a DTD suffices to confirm the strict XML policy **immediately rejects DOCTYPE**.

### Why Is Blocking Networking Insufficient?

- Internal entities require zero network requests.
- External entities can reference **local files**.
- Valid DTD-free XML can still be extremely deep/wide.
- Schema validation or XSLT can consume CPU/RAM without external resources.

Combine **DTD prohibition**, disabled external access, byte limits, depth/node/text caps, time budgets, and OS/process quotas.

## 24. XInclude: A Separate Inclusion Layer Can Re-Open Risk

**XInclude** is a mechanism for inserting content from another document into XML. A parser may ignore it, yet a subsequent processing step may enable inclusion.

Illustrative XInclude markup:

```xml
<report xmlns:xi="http://www.w3.org/2001/XInclude">
  <title>November</title>
  <xi:include href="relative-report.xml" parse="xml"/>
</report>
```

An XML parser with external entities disabled **does not guarantee** that a separate XInclude processor will not load `relative-report.xml`.

Policy should be:

1. **Do not use XInclude** if business data does not need it.
2. Disable XInclude at the XML parser if supported.
3. Do not invoke `xinclude()`/include processors on user XML without a threat model.
4. If genuinely required, restrict the resource resolver, allowed sources, file root, symlinks, depth, include count, and total bytes.
5. Never grant the parser out-of-scope network or file permissions.
6. Test that documents containing `xi:include` **are not fetched** when policy disallows it.

**Entity resolution and XInclude are two distinct mechanisms.** Never use an external-entity flag to conclude all inclusion mechanisms are disabled.

## 25. XPath/XQuery: Query Injection Is a Post-Parse Issue

After reading XML safely, an application may use XPath or XQuery to select data.

Anti-pattern:

```python
# UNSAFE if userId is interpolated into XPath source.
expression = "//user[@id='" + user_id + "']"
matches = root.xpath(expression)
```

The bug here is not DTD handling, but **data becoming XPath syntax**. A safe XML parser does not fix query injection in the expression layer.

With `lxml`, use XPath variable binding:

```python
from lxml import etree

xpath = etree.XPath(
    "//u:user[@id=$requested_id]",
    namespaces={"u": "urn:example:users:v1"}
)

matches = xpath(root, requested_id=user_id)
```

**Note:** Constant XPath expressions and variable binding do not replace authorization checks on the user or selected XML document. When XML uses namespaces, bind the exact namespace URI; never rely on external string prefixes to determine node identity.

For XQuery, look for the engine's **external variable binding** API rather than concatenating raw text into query source. If the expression engine exposes `doc()` or a URI-fetching resolver, enforce a dedicated resource access policy.

## 26. XSLT and Transforms: A Trusted Stylesheet Is Not Data

XSLT can transform XML into XML, HTML, or text. Complex stylesheets can contain includes/imports, functions, document loading, or runtime-supported extensions.

Principles:

- Templates/stylesheets are **deployed and reviewed by developers**, never submitted by ordinary users.
- Never select a stylesheet URL/path from raw input.
- Disable external DTD/stylesheet access on `TransformerFactory`.
- If the transformer accepts unparsed XML input, **use a secure XML parser on that input**.
- Never expose extension functions with unnecessary file/network/DB privileges.
- Bound output size, template invocation count, and execution time.
- If the output is HTML, apply **output encoding and XSS policies** per browser sink.

### Why Review the Entire Pipeline?

```text
XML upload
   ↓
Secure DOM parser           [DTD/external entities off]
   ↓
XSD validation              [separate schema import resolver]
   ↓
XSLT transformation         [separate stylesheet/document access]
   ↓
Serialize HTML
   ↓
Browser DOM                 [separate HTML/JS sinks]
```

One securely configured step does not make **downstream interpreters** automatically safe. Every place capable of reading URIs or interpreting syntax requires a context-appropriate policy.

## 27. XML Signatures, SAML, and Signed Documents

Protocols such as **SAML** and **XML Digital Signature** apply digital signatures over XML structures. For these protocols, secure parser configuration is necessary but not the entire verification flow.

Also required:

- Verify the signature and key/certificate trust chain per the protocol.
- Verify **which node was actually signed** and **which node the application uses**.
- Ensure ID references/attributes resolve unambiguously; never pick the first node matching a tag in a document containing multiple similar nodes.
- Validate issuer, audience, destination, timestamps, replay, and protocol conditions.
- Prohibit DTD/external entity/resource loading if the protocol does not require it.
- Limit size, depth, and number of signed objects/claims.
- Never trust an entire document simply because **one part** has a valid signature.

Another vulnerability class called **XML Signature Wrapping** can occur when the signature verifier validates node A while business logic reads node B. **Blocking XXE does not prevent this flaw**; validate structure/IDs and bind the verified node directly to the data consumed.

Do not hand-roll authentication/signature protocols from low-level XML parsers when maintained, standards-compliant libraries exist. Even with a library, review security settings, replay prevention, and authorization.

## 28. Mandatory Legacy DTDs: Offline Allowlist Resolvers

Some legacy formats require DTDs. Here, a "reject all DOCTYPEs" policy cannot apply, yet **allowing the parser to load any DTD via `SYSTEM` ID** is a dangerous expansion.

Alternative design:

1. Accept only a **specific reviewed business format**.
2. Map allowlisted `PUBLIC ID`/`SYSTEM ID` values to a **local DTD packaged with the application**.
3. The resolver must not access the network, arbitrary files, or client-supplied search paths.
4. When an ID does not match the allowlist, **throw an error and fail closed**.
5. Enforce limits on entity count, expansion size, nesting, and bytes.
6. Restrict DTD versions and sources; apply appropriate hash/packaging review.
7. Test with valid DTDs, unknown IDs, external general/parameter entities, and nested includes.
8. Consider migrating legacy formats to DTD-free schemas/XML data if feasible.

Illustrative pseudocode, **not a specific library API**:

```text
resolveExternal(publicId, systemId):
    if (publicId, systemId) == TRUSTED_LEGACY_DTD_ID:
        return bundledResource("dtd/trusted-format-v1.dtd")
    else:
        raise UnsupportedExternalResource
```

**Key point:** The resolver must not "return null to let the parser try the network". In many APIs, returning null triggers default fallback. Understand the resolver contract and enforce **explicit rejection** whenever a URI is unapproved.

Even when the parser enables partial DTD processing for legacy support, it **must never be granted permission to fetch arbitrary external entities**. This design requires in-depth review and testing on the exact provider.

## 29. XML Catalogs and Schema Resolvers: Pinning Trusted Resources

An **XML Catalog** maps public/system identifiers or schema locations to managed local resources, reducing reliance on the network.

Directional example:

```text
Format-permitted Public/System ID
       |
       v
Deployment-owned catalog
       |
       +--- identifier X -> /app/resources/dtd/x-v1.dtd
       +--- namespace Y  -> /app/resources/schema/y-v2.xsd
       |
       +--- other identifier -> REJECT
```

Notes:

- Never allow clients to modify catalogs or map identifier → file path.
- Supply only required resources; never expose the entire application directory.
- When an entry is missing from the catalog, do not fall back to the network if the policy is offline.
- Schema imports/includes must be approved and versioned.
- Restrict write permissions on packaged DTD/XSD files.
- Log resource codes/versions, avoiding absolute paths in public errors.
- Test when catalogs are missing/corrupted and when the parser/provider lacks required security flags.

**A catalog does not replace XML size limits or authorization**, and guarantees nothing if the resolver is configured to fall back to the filesystem/network.

## 30. Size, Compression, and Pre-Parse Stages

XML can arrive as:

- Raw HTTP request body.
- Multipart upload.
- ZIP containing one or more XML files.
- SOAP message with attachments.
- Office/OpenXML document or packaged format.
- GZIP-compressed feed.
- Object storage downloaded by a worker.
- Webhook or message queue.

A byte cap applied to **compressed bytes** does not bound **decompressed XML bytes**. If the application decompresses before parsing, protect the decompression step as well.

### Recommended Resource Budgets

| Layer | Control |
| --- | --- |
| HTTP/gateway | Max request bytes, rate limits, request timeout |
| Upload/storage | File type, quota per principal/tenant, extensions are not proof |
| Decompression | Total decompressed bytes, file count, archive depth, compression ratio, CPU/time |
| XML input | Decompressed byte size, encoding, well-formedness |
| Parser | DTD/entity access off, depth, elements, attributes, text budget |
| Validation | XSD size, schema resolution, cardinality/field limits |
| Business logic | Tenant scope, field permissions, imported record count |
| Transformation | Time/resource cap, output bytes, external access off |
| Job orchestration | Concurrency, cancellation, idempotency, cleanup |
| Output/logs | No secret leaks, safe encoding, retention |

**An XML file without DOCTYPE can still cause DoS** if it contains excessive nodes/attributes/strings or triggers expensive post-processing queries.

## 31. Streaming Parsers, Depth, and Memory Protection

DOM typically holds the entire XML tree, suited for size-bounded documents. SAX/StAX/Go token decoders support **streaming**, yet event-handling code must still bound state.

A SAX-like handler can count:

```text
onStartElement:
    depth += 1
    elementCount += 1
    if depth > MAX_DEPTH: reject
    if elementCount > MAX_ELEMENTS: reject

onCharacters:
    totalText += length
    if totalText > MAX_TOTAL_TEXT: reject

onEndElement:
    depth -= 1
```

Also limit:

- Number of attributes per element.
- Length of element/attribute names.
- Length of attribute values.
- Number of repeated items in business collections.
- Individual text node size and total text.
- Namespace declaration count if the parser accepts many.
- Nested object depth when mapping XML into models.
- Concurrent documents and validation counts.

**Streaming does not mean automatic quotas.** If a handler buffers all text or stores all events in RAM, it recreates DoS in another form.

## 32. Encoding, XML Declarations, and Parsing from Bytes

XML supports encoding declarations:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<message>Hello</message>
```

When an application receives bytes, a compliant XML parser can normally handle the XML declaration/BOM per library rules. Avoid **ambiguous multiple decoding/encoding passes**.

Questions to check:

1. Does policy support UTF-8 only or multiple encodings?
2. Are HTTP `Content-Type`/charset headers reconciled with the XML declaration correctly?
3. Does data contain BOMs, invalid Unicode, or control characters?
4. Are bytes decoded to strings before the XML parser runs, stripping declaration context?
5. Do frontend and backend layers **normalize differently**?
6. Do logs capture XML containing secrets or personal data?
7. Are byte caps enforced **before parsing** and after decompression?
8. If XML continues to XPath/SQL/HTML, are separate validation/encoding layers applied?

**Never "fix" malformed XML by arbitrarily stripping unusual characters.** That can cause two layers to interpret content differently. Reject malformed input or apply a well-specified normalization step.

## 33. Making the "Safe XML Parser" a Centralized Component

A common architectural flaw is each team/route calling parsers with differing defaults:

```text
/api/invoices   -> secure DocumentBuilder
/api/saml       -> library default parser
/jobs/import    -> different SAX parser
/email/preview  -> XML-to-HTML library
```

Even if one endpoint is safe, another may suffer XXE or XML DoS.

Organizational approach:

1. Build a shared **parser factory component** organized by **input type**.
2. Configure policy before creating parsers; fail closed.
3. Attach size/depth/complexity limits at the entrypoint.
4. Do not expose raw parsers where unneeded.
5. Maintain separate policies when protocols require XSDs or legacy DTDs.
6. Assign policy owners/versions, reviewing before any relaxation.
7. Write integration tests for each real **library/entrypoint**.
8. Inventory every XML parsing API across the codebase and third-party libraries.

**A shared component does not mean applying one configuration blindly across all protocols.** Each use case needs an explicit profile, such as `strictDataXml`, `trustedSchemaXml`, `legacyOfflineDtdXml`, with distinct privileges and dedicated tests.

## 34. Parser Errors and Logging: Avoiding Information Disclosure

A parser may raise errors containing:

- Absolute file paths, `SYSTEM` IDs, schema locations.
- Line/column numbers and XML content excerpts.
- Internal element/namespace names.
- Stack traces and implementation class/provider names.
- Attempted URLs or network error messages.
- Personal data inside the XML request.

Public APIs should return a simple error:

```json
{
  "error": {
    "code": "INVALID_XML",
    "message": "The XML document is invalid or unsupported.",
    "requestId": "req-7e42"
  }
}
```

For transient execution failures:

```json
{
  "error": {
    "code": "XML_PROCESSING_FAILED",
    "message": "Unable to process the document.",
    "requestId": "req-7e42"
  }
}
```

In internal logs:

- Record request/job ID, parser profile, logic version/source, outcome, and duration.
- Do not log entire XML payloads if they contain PII, tokens, or secrets.
- Avoid logging raw client-supplied `systemId`/external URIs if secrets might leak via URLs.
- Apply appropriate log access control, retention, and redaction.
- Track metrics for rejected DTDs, parser errors, and resource-limit violations.
- Never return raw exceptions/stack traces to clients.

**Hiding errors does not fix XXE.** A parser can access external resources and still succeed, so protect from the factory upward and test side effects.

## 35. Test Matrix: Verifying Valid Behavior and Blocked Capabilities

| Input or Scenario | Expectation |
| --- | --- |
| Simple XML, valid root/namespace | Parses and validates successfully |
| Not well-formed XML | Rejected |
| XML with internal DOCTYPE | Rejected under strict policy |
| XML with external general entity | Rejected, zero file/network reads |
| XML with external parameter entity | Rejected, zero file/network reads |
| XML with external DTD subset | Rejected, zero URI fetches |
| XML with undeclared entity references | Rejected |
| XML with nested entity definitions | Rejected before expansion |
| XML with many elements/large depth | Rejected per resource cap |
| Very long XML, excessive text/attributes | Rejected per quota |
| Small compressed input decompressing too large | Rejected per decompression cap |
| XML using disallowed encoding | Rejected |
| Root with matching local name, wrong namespace | Rejected |
| Required element count 0 or > 1 | Rejected per schema/cardinality |
| Numeric field wrong type/range | Rejected |
| `xsi:schemaLocation` pointing to network | Does not auto-fetch external schema |
| XSD with import outside allowlist | Compile/validation fails safely |
| `xi:include` inside XML | Not loaded if XInclude off |
| XSLT stylesheet outside allowlist | Not compiled/accessed |
| XPath input with quotes/operators | Held as variable, query unchanged |
| XML belonging to another tenant | Cannot be read/processed without permission |
| Parser/provider lacks secure feature | Startup/request fails closed |
| Error contains file URI or path | Sensitive info absent from client response |
| Concurrent heavy XML requests | Rate/concurrency/memory limits take effect |
| Dependency or JDK/XML provider upgrade | Full regression suite passes |

**Tests must verify actual behavior.** Asserting only that code called `setFeature` does not prove zero file/network I/O, as the parser provider or a downstream processing layer may have another access path.

## 36. JUnit: Testing a DOM Parser Rejecting DTD Before Reading Content

With `SecureDomReader.parse` from Section 7, a JUnit 5 test can verify normal XML parses and DOCTYPE is rejected.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;

class SecureDomReaderTest {
    private ByteArrayInputStream xml(String source) {
        return new ByteArrayInputStream(
            source.getBytes(StandardCharsets.UTF_8)
        );
    }

    @Test
    void acceptsSimpleXmlWithoutDtd() throws Exception {
        var doc = SecureDomReader.parse(
            xml("<invoice><id>INV-481</id></invoice>")
        );
        assertEquals(
            "invoice",
            doc.getDocumentElement().getTagName()
        );
    }

    @Test
    void rejectsInternalDoctype() {
        String source =
            "<!DOCTYPE invoice [<!ENTITY word 'hello'>]>" +
            "<invoice>&word;</invoice>";

        assertThrows(
            Exception.class,
            () -> SecureDomReader.parse(xml(source))
        );
    }

    @Test
    void rejectsExternalEntityDocument() {
        // Fixture references only a dummy test resource.
        String source =
            "<!DOCTYPE invoice [" +
            "<!ENTITY external SYSTEM 'file:///fixtures/marker.txt'>" +
            "]><invoice>&external;</invoice>";

        assertThrows(
            Exception.class,
            () -> SecureDomReader.parse(xml(source))
        );
    }
}
```

**Test meaning:** Confirms the parser **rejects DOCTYPE** functionally. To test **zero file/network access**, add fixtures/spy resolvers/isolated test servers and monitor side effects. Never run payloads attempting to access sensitive host files.

A regression suite should also cover actual SAX/StAX/JAXB/XSD/XSLT entrypoints and alternative providers if deployment supports multiple JDK/XML implementations.

## 37. Pytest: Rejecting DOCTYPE While Accepting Valid Data XML

For `parse_invoice_xml` using `defusedxml` in Section 15:

```python
import pytest

def test_accepts_simple_invoice():
    xml_bytes = b"<invoice><id>INV-481</id></invoice>"
    root = parse_invoice_xml(xml_bytes)

    assert root.tag == "invoice"
    assert root.findtext("id") == "INV-481"

@pytest.mark.parametrize("xml_bytes", [
    b"<!DOCTYPE invoice><invoice/>",
    b"<!DOCTYPE invoice [<!ENTITY x 'hi'>]>"
    b"<invoice>&x;</invoice>",
    b"<!DOCTYPE invoice ["
    b"<!ENTITY x SYSTEM 'file:///fixtures/marker.txt'>"
    b"]><invoice>&x;</invoice>",
])
def test_rejects_doctype(xml_bytes):
    with pytest.raises(ValueError):
        parse_invoice_xml(xml_bytes)

def test_rejects_document_over_byte_limit():
    large = b"<invoice>" + b"a" * 1_000_000 + b"</invoice>"
    with pytest.raises(ValueError):
        parse_invoice_xml(large)

def test_rejects_wrong_root():
    with pytest.raises(ValueError):
        parse_invoice_xml(b"<config/>")
```

**Test limits:** This verifies the `forbid_dtd` policy and size/root checks, not namespace/cardinality/authorization. For `lxml`, test the parse configuration separately and verify external resources are not read even via custom resolvers or XSLT/XInclude steps.

### Testing Zero Network/File Access

In integration tests, you can use:

- An **HTTP server fixture** listening strictly on permitted loopback inside the test environment.
- A spy/mock resolver with an invocation counter.
- A temporary fixture file with non-sensitive marker content.
- A network policy test blocking egress outside fixtures.
- Asserting resolver/file/network invocation counts **equal 0** when the strict XML profile receives external references.

No real system secrets are required to prove XXE prevention.

## 38. .NET and PHP: Corresponding Test Approaches

### .NET xUnit (Sketch)

```csharp
using System;
using System.IO;
using System.Text;
using Xunit;

public class SecureXmlReaderTests
{
    [Fact]
    public void RejectsDtd()
    {
        string xml =
            "<!DOCTYPE invoice [<!ENTITY x 'hello'>]>" +
            "<invoice>&x;</invoice>";

        using var stream = new MemoryStream(
            Encoding.UTF8.GetBytes(xml)
        );

        Assert.ThrowsAny<Exception>(() =>
            SecureXmlReader.Parse(stream));
    }
}
```

### PHP (Test Pseudocode)

```text
test("plain XML accepted"):
    parseInvoiceXml("<invoice/>") == DOMDocument

test("DOCTYPE forbidden"):
    parseInvoiceXml("<!DOCTYPE invoice><invoice/>") throws

test("input too large"):
    parseInvoiceXml(oversized fixture) throws

test("no external resource side effect"):
    no file/network resolver invocation occurs
```

**Testing on real runtimes:** In PHP, test the exact PHP/libxml version, flags passed at every call site, and how errors/warnings are handled. In .NET, test the exact `XmlReaderSettings` and DOM API used by production code.

## 39. Integration Tests: Verify Network, Files, and Parser Chains

A unit test checking only an exception from one parser is insufficient to prove the whole pipeline is safe. An integration test should traverse the full path:

```text
HTTP upload
  ↓
decompression + byte limit
  ↓
DOM/SAX/StAX/etc. secure parser
  ↓
XSD validator
  ↓
XPath/XSLT or mapping
  ↓
DB/API/output
```

Verify:

1. **Zero out-of-policy network I/O** during parse/schema/include/transform.
2. Zero file access outside granted scopes.
3. Input with DTD/external URIs is rejected prior to business operations.
4. Oversized/over-deep files fail within quotas and resources are released.
5. Wrong namespace/cardinality/schema inputs are rejected.
6. Cross-tenant data is blocked by authorization.
7. XSD/DTD comes from pinned catalogs if genuinely required by protocol.
8. Parser profiles behave consistently after restarts or provider swaps.
9. Public responses/logs do not leak local paths, schema internals, or secrets.
10. Concurrent uploads stay within memory/process quotas without cross-request contamination.

### Note on Byte Counts and File Streams

In tests, if a parser reads from a previously used stream, ensure stream position and ownership are correct. Never "safely test-parse once" and accidentally **re-parse raw input with a default parser** in the subsequent mapping step.

## 40. Case Study: Partner XML Invoice Import

A service lets partners upload XML invoices via an API, stores results in a database, and generates PDFs.

### Business Contract

- Partners send XML conforming to the deployed v1 namespace/schema.
- Neither DTD nor XInclude is accepted.
- Accepts only up to the published line-item count and size limits.
- Invoices belong to the authenticated partner's tenant.
- PDFs are generated from validated data, never executing partner-submitted raw XSLT.
- URLs inside XML are treated as data, never triggering outbound requests.

### Recommended Pipeline

1. **Authentication:** identify partner, tenant, and import permission.
2. **Ingress:** cap request bytes, rate, and concurrent jobs.
3. **Secure parser:** DTD forbidden, external general/parameter entities disabled, XInclude off, external access properties empty.
4. **Schema:** validate against trusted XSD, with offline schema includes/imports via catalog if needed.
5. **Data validation:** root/namespace/version, unique invoice ID, currency types, line counts, field lengths, and narrow mapping.
6. **Authorization:** match partner against tenant and import rights; never trust self-declared XML tenant IDs.
7. **Persistence:** transactions/idempotency, quotas, and error boundaries.
8. **PDF:** use fixed templates/stylesheets; disallow external resource access and bound output.
9. **Audit:** record ID, principal, result code, duration; never log raw XML/credentials.
10. **Tests:** DTD, external marker URI, deep XML, wrong namespace, schema import, tenant mismatch, PDF transformation, and concurrency.

```mermaid
flowchart LR
    A[Partner XML] --> B[AuthN + byte limits]
    B --> C[Secure XML parser]
    C --> D[Trusted XSD validation]
    D --> E[Field/namespace/cardinality checks]
    E --> F[Tenant AuthZ]
    F --> G[Data-only invoice DTO]
    G --> H[DB + trusted PDF template]
    H --> I[Output + audit]
    J[DTD / external entity / include] --> K[Reject]
```

**Lesson:** The parser is the first layer preventing XML from exercising unintended capabilities, while **schemas, authorization, and downstream interpreters** ensure outputs are valid and properly scoped.

## 41. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "XML is just text, so injection is impossible." | DTD/entity/schema/XInclude/XSLT have interpretive and resource-loading capabilities. |
| "Standard-library default parsers are always safe." | Depends on provider, version, flags, and entrypoint. |
| "Enabling secure processing is enough." | External access, DTD policy, limits, and other APIs remain. |
| "Disabling external general entities is enough." | Parameter entities, external DTDs, schemas/includes/transforms remain. |
| "Disabling networking stops all XXE." | Local `file:` URIs or internal entity expansion still exist. |
| "`setExpandEntityReferences(false)` is the main XXE control." | Must block DOCTYPE/external resources on the factory before parsing. |
| "XML parsed without error means it is safe." | May be well-formed XML yet violate schema, permissions, or resource caps. |
| "Internal DTDs are always safe because there is no URL." | Entity expansion can still cause DoS. |
| "JAXB/XPath/XSLT automatically inherit DOM security flags." | Each API/parser/resolver requires its own policy. |
| "XSD from client `schemaLocation` is trustworthy." | Schema loading is a separate external access vector. |
| "`lxml`'s no-network mode also blocks local files." | No-network mode is not a filesystem sandbox. |
| "A single byte limit solves all XML DoS." | Depth/node/text/attribute counts and decompression/transform costs remain. |
| "Streaming SAX/StAX automatically bounds memory." | Handlers can still accumulate unbounded state. |
| "Validator rejecting bad schemas equals authorization." | Principal/tenant authorization is a separate check. |
| "Signed XML means all nodes are trustworthy." | Must verify exactly which node was signed and consumed. |
| "Suppressing parser errors fixes XXE." | External access can succeed without raising an error. |
| "XML in the database is trusted." | Stored XML can cause second-order injection upon re-parsing. |
| "One DOM parser test covers the whole app." | SAX/StAX/JAXB/schema/XSLT and other libraries use distinct parse paths. |

## 42. Secure XML Parser Review Checklist

- [ ] Inventoried all XML ingress/parse points: HTTP, SOAP/SAML, file uploads, queues, DBs, XSLT, PDF, third-party libraries?
- [ ] Selected a **parser profile per use case** and managed it centrally?
- [ ] If business logic does not use DTDs, does the parser **reject DOCTYPE**?
- [ ] Are external general entities and external parameter entities disabled?
- [ ] Is external DTD loading blocked?
- [ ] Are `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` or equivalents restricted on the exact factory?
- [ ] Is XInclude disabled if unneeded?
- [ ] Are secure processing and parser/provider quotas enabled and tested?
- [ ] Do unsupported configurations **fail closed** instead of falling back?
- [ ] Does XML input have byte caps at ingress and post-decompression?
- [ ] Are limits placed on depth, node count, attributes, text, schema complexity, and concurrency?
- [ ] If using DOM, have memory footprint and streaming options been evaluated?
- [ ] Do Java DOM/SAX/StAX/JAXB use proper secure readers and lifecycle cleanup?
- [ ] Do `SchemaFactory`/`Validator` use only trusted XSDs and offline resolvers when needed?
- [ ] Does XSLT `TransformerFactory` block external stylesheet/document access and unneeded extension functions?
- [ ] Do XML Catalogs/`EntityResolver` for legacy DTDs enforce allowlists with **no fallback**?
- [ ] Do Python `defusedxml`/`lxml` disable DTDs/external entities and set `huge_tree=False` where appropriate?
- [ ] Does .NET `XmlReaderSettings` have explicit DTD policy, `XmlResolver`, and character limits?
- [ ] Does PHP/libxml avoid arbitrary `NOENT`/`DTDLOAD`/`DTDVALID` and avoid relying solely on `NONET`?
- [ ] Do Go/Node/browser parsers match the running package/version's policies?
- [ ] Are expanded root names, namespaces, schemas, cardinality, and field types/ranges checked?
- [ ] Are XPath/XQuery queries protected with variable binding instead of raw expression concatenation?
- [ ] Do XML Signatures/SAML verify the exact signed node, claims, audience, and replay?
- [ ] Are principal/tenant/field permissions checked before using parsed data?
- [ ] Are file/network I/O paths blocked in include/schema/transform/HTTP client stages?
- [ ] Are internal DTDs, external entities, parameter entities, external DTDs, and zero file/network side effects tested?
- [ ] Are large XML, deep nesting, compressed content, and concurrent requests tested?
- [ ] Are regressions run after upgrading JDK/.NET/PHP/libxml/Python/Expat/XML packages?
- [ ] Do errors/logs/APM avoid leaking raw XML, paths, URLs, and secrets?
- [ ] If XML output is transformed into HTML/JS/SQL/templates, are sink-specific defenses applied?

## 43. Key Takeaways

A **Secure XML parser** is an XML reader designed around **least privilege**: accepting only the XML needed by business logic, never arbitrarily resolving **DTDs/external entities**, never fetching **files/networks** or out-of-contract resources, and enforcing resource limits.

For ordinary data XML, the simplest approach is to **reject DTDs**, disable external entity/DTD access, disable XInclude, enforce byte/depth/node/resource caps, and check schemas/namespaces. In Java, separately harden **DOM, SAX, StAX, `SchemaFactory`, `Validator`, JAXB, and XSLT** per parser provider. In Python/.NET/PHP/Go and other packages, use appropriate configurations/libraries and **test real behavior**.

XXE prevention does not replace **XPath/XQuery variable binding**, **XSD validation**, **XML signature verification**, **authorization**, **SSRF egress controls**, or **output encoding**. A secure pipeline must maintain data/syntax boundaries and access controls at **every step**, not only in the initial parse function.

**Key invariant:** **XML from untrusted sources may only describe data according to the contract; it must never decide for itself that the parser will read external resources, evaluate additional languages, or exercise process privileges beyond the permitted function.**
