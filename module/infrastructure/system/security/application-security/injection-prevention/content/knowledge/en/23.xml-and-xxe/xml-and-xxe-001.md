# XML External Entity (XXE): When an XML Parser Accesses Unintended Resources

> **Chapter:** XML and XXE  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Scope:** Understanding XML External Entity (XXE) vulnerabilities in systems that process untrusted XML, including DTD/entity resolution mechanisms, impacts such as file disclosure, SSRF, and resource exhaustion, platform-specific defensive parser configurations, input limits, testing, and trust boundaries in downstream processing steps.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain what an **XML External Entity** is, and distinguish entities declared in a DTD from text data inside XML elements/attributes.
2. Distinguish **external general entities**, **external parameter entities**, **internal entities**, DTDs, and resource reference mechanisms such as XInclude, XSLT, or XML Schema.
3. Identify potential consequences when a parser automatically loads external resources: **file disclosure**, **server-side request forgery (SSRF)**, data exposure, integrity compromise, and **denial of service**.
4. Design a policy that **forbids untrusted XML from defining/loading DTDs or resolving external entities**, enforced directly at the XML parser.
5. Configure parsers securely in **Python (`defusedxml`)**, **Java (JAXP DOM/SAX/StAX)**, and **.NET (`XmlReader`)**, and recognize the limitations of each API.
6. Build an XML processing pipeline with data type validation, byte/depth limits, business schema validation, authentication, and authorization.
7. Write tests proving that the parser **does not read files or issue network requests** when XML contains external entities, rather than checking only the response status.
8. Handle cases where a system is required to support DTD, XInclude, or XSLT without granting arbitrary resource access.

## 1. What is XXE?

**XML External Entity (XXE)** refers to a class of vulnerabilities that occur when an application processes untrusted XML with an XML parser or processor that **allows declaring and resolving external entities**, enabling the XML content to control access to resources that the application did not intend to expose to the sender.

Unlike an ordinary text value, an external entity can carry a **resource identifier** (such as a URI). When the parser performs entity expansion/resolution according to its configuration, the parser may read data from a file or another source, and in some situations network requests may originate from the **server**.

Basic conditions:

- There is an **XML input** or a component containing XML that an attacker can influence.
- The parser/processor used in that flow **allows declaring or fetching external entities/resources**.
- The processing process has access to files, networks, or data that the sender is not allowed to read directly.
- The result is returned in a response, log, or another system, or the resource fetch operation itself produces a side effect.

Encountering `<!DOCTYPE ...>` does not automatically mean XXE exists; nor do all parsers resolve external entities. **The vulnerability depends on configuration, library, version, and the actual data path.**

### An Example with Valid Input

```xml
<?xml version="1.0" encoding="UTF-8"?>
<invoice>
  <code>INV-1001</code>
  <memo>Deliver during business hours</memo>
</invoice>
```

The `memo` data is plain text. The backend typically only needs to read fixed elements, validate the business schema, and process the request.

If the sender can add a **DTD and entity declaration**, the processing flow is no longer just reading structured data. It can carry directives telling the parser how to substitute an entity reference with other content.

## 2. How Do DTDs and Entities Work?

**Document Type Definition (DTD)** is an XML mechanism that allows declaring document structure and **entities**. An entity is a name that can be referenced within the document; the parser can substitute a reference with the declared content.

### 2.1. Internal Entity

```xml
<?xml version="1.0"?>
<!DOCTYPE greeting [
  <!ENTITY company "Rental App Demo">
]>
<greeting>Hello &company;!</greeting>
```

In this example, `company` is declared **directly inside the XML input**, and `&company;` is the entity reference. If the parser supports/allows this DTD content, expansion may produce the text `Rental App Demo`.

Internal entities do not by themselves cause file or HTTP access. However, the ability to expand nested entities in large numbers can create **CPU/RAM exhaustion** risks, so "blocking only external entities" does not necessarily prevent all forms of XML entity expansion DoS.

### 2.2. External General Entity

```xml
<?xml version="1.0"?>
<!DOCTYPE invoice [
  <!ENTITY attachment SYSTEM "file:///tmp/xxe-test-fixture.txt">
]>
<invoice>
  <code>INV-1001</code>
  <memo>&attachment;</memo>
</invoice>
```

This is an **illustrative XML fixture for use in an isolated test environment**. The path `/tmp/xxe-test-fixture.txt` should only point to a dummy file created by the test, never a real sensitive file.

- `<!DOCTYPE invoice [...]>` begins an internal DTD declaration.
- `<!ENTITY attachment SYSTEM "...">` declares an **external general entity**, identifying the source with a `SYSTEM` URI.
- `&attachment;` is the entity reference position inside element content.
- If the parser allows resolution, it may attempt to fetch the resource content to replace the entity reference.

A well-defended system for APIs that do not need DTDs will **reject this XML** or **never access external resources**, depending on the policy and parser. Do not assume that "having `&attachment;` in XML" automatically proves file data was read; verify actual runtime behavior.

### 2.3. External Parameter Entity

DTDs also have **parameter entities**, referenced using `%name;` syntax inside the DTD, unlike `&name;` in ordinary XML content.

Example illustrating the syntax meaning:

```xml
<!DOCTYPE invoice [
  <!ENTITY % partnerDTD SYSTEM "https://example.invalid/partner.dtd">
  %partnerDTD;
]>
```

If a parser is configured to allow loading external DTDs, it may attempt to resolve a source like the above to process the DTD. `example.invalid` is used as an illustrative address, not a network endpoint to probe in practice.

**Defenses must not disable only external general entities while ignoring external parameter entities or external DTD loading.** Different parsers have separate feature flags for each type.

### 2.4. External DTD Subset

A DTD can also be referenced directly via an external subset:

```xml
<!DOCTYPE invoice SYSTEM "https://example.invalid/invoice.dtd">
<invoice>
  <code>INV-1001</code>
</invoice>
```

In the example above, no `&name;` is needed in the body for the parser to **potentially** attempt loading the DTD. If a library allows external DTD loading or validation, that alone creates an external resource access risk.

### Comparison of Entity Types

| Component | Illustrative Syntax | Content Source | Primary Risk If Allowed |
|---|---|---|---|
| Internal general entity | `<!ENTITY name "text">`, used as `&name;` | Current XML/DTD | Excessive expansion, altering text relative to original data |
| External general entity | `<!ENTITY name SYSTEM "URI">` | External file/URI | File disclosure, SSRF, or policy-violating resource access |
| Parameter entity | `<!ENTITY % name "...">`, used as `%name;` | DTD, possibly external source | Loading/expanding DTDs and leading to external resolution |
| External DTD subset | `<!DOCTYPE root SYSTEM "URI">` | DTD at another URI | Unexpected file/HTTP fetch immediately during parse/validate |

**Key takeaway:** XML **is not just a data structure** when the parser is allowed to interpret DTDs/external resource references. That interpretive capability itself creates the injection surface.

## 3. From XML Input to Impact: Trust Boundaries

An invoice import application might accept `application/xml` from a partner. The service reads the HTTP body, parses the XML into a DOM tree, extracts the `code` and `memo` fields, and writes them to a database.

### 3.1. Risky Flow

```mermaid
flowchart TD
    A["Client / partner sends XML"] --> B["Untrusted XML body"]
    B --> C["Parser allows DTD/external entities"]
    C --> D{"Entity/resource reference"}
    D --> E["File on server"]
    D --> F["HTTP or network resource"]
    D --> G["Repeated entity expansion"]
    E --> H["Parser inserts content into XML tree"]
    F --> H
    G --> I["CPU/RAM spike, slowdown, or hang"]
    H --> J["Response / log / database / output"]
```

Not every step occurs in a single attack. For instance, a parser may send a request to a network endpoint **even if the XML response does not display the fetched content**. Therefore, testing that "the API does not return secrets in the response" is insufficient to conclude there is no XXE.

### 3.2. Preferred Flow

```mermaid
flowchart TD
    A["XML Request"] --> B["Byte limit / Content-Type"]
    B --> C["Parser disallows DTD, entities, network"]
    C --> D["XML data tree"]
    D --> E["Schema + type/depth checks"]
    E --> F["Authentication + object authorization"]
    F --> G["Business processing with least privilege"]
    G --> H["Output encode/parameterize per downstream sink"]
```

The primary defense resides at the **parser**, not solely at post-parse validation. If the parser already accessed a file or network while constructing the DOM, inspecting the XML tree afterward is **too late** to prevent XXE side effects.

## 4. Potential Consequences

### 4.1. Local Resource Disclosure

When a parser allows an external entity to point to a file, XML input can cause the process to read files the sender is not authorized to read. If the content is inserted into the data tree and the application outputs that tree to a response or log, sensitive information may be exposed.

The severity depends on the **process's file read permissions**. A service running under a low-privilege account, with isolated storage directories and no mounted secrets, reduces the blast radius — but does not replace the requirement to block XXE at the parser.

### 4.2. SSRF via Entity Resolution

If a parser can fetch entities/DTDs over HTTP or another network protocol supported by the library, input can cause the server to issue **unintended requests**.

Consequence scenarios may include:

- Accessing internal services on behalf of the server.
- Contacting metadata endpoints or administrative systems that the sender cannot reach directly.
- Issuing requests to other systems from a parser position that has network privileges.
- Triggering side effects or observing timing/connection behavior.

**There is no need to include a real attack URL in this lesson.** In testing, use a mock resolver, an isolated internal listener, or a network-deny policy to verify the parser makes no unintended requests.

### 4.3. Blind XXE

Some flows do not echo entity content into the response. Nevertheless, file/network access or differences in errors/timing can still cause impact. This is why testing must observe **outbound I/O, resolvers, and the filesystem**, not only the response.

### 4.4. Denial of Service via Entity Expansion

Example of nested internal entity expansion:

```xml
<?xml version="1.0"?>
<!DOCTYPE sample [
  <!ENTITY a "X">
  <!ENTITY b "&a;&a;&a;">
  <!ENTITY c "&b;&b;&b;">
]>
<sample>&c;</sample>
```

This example is intentionally small, illustrating only content multiplication. When expansion is repeated across many layers or in large quantities, a small XML input can generate massive amounts of data, exhausting memory or CPU.

Common terms in security literature: **Billion Laughs** (exponential entity expansion) and **quadratic blowup**. There is no need to construct a huge payload to verify protection: use a small test document, enforce DTD policy, and configure parser limits upfront.

### 4.5. Chained Impacts

XML output or entity-expanded text can flow into other sinks:

- Concatenated SQL/NoSQL queries.
- Unencoded HTML/email output.
- XPath/XQuery source expressions.
- Re-rendered template engines.
- Concatenated shell commands.
- Prompts or AI tools that treat text as instructions.

Blocking XXE secures **one XML boundary**, and does not automatically prevent other injection flaws at subsequent sinks.

## 5. Where Does XXE Commonly Appear?

Do not look only for endpoints named `/xml`. XML can appear indirectly in:

| Input Source | Example | Why It Must Be Checked |
|---|---|---|
| HTTP XML body | `application/xml`, `text/xml` | Client directly sends content the parser will read |
| SOAP/XML-RPC | Business payloads or service responses | Legacy integrations may enable DTD/validation |
| RSS/Atom feeds | Reading content from external sources | Feeds are untrusted data; parsers may fetch resources |
| SAML/XML signatures | Assertions, metadata, and identity config | Sensitive data; parser/validator/signature stack must be hardened |
| SVG upload | SVG is XML | Image/document pipelines may invoke XML parsers or renderers with external resources |
| Office/OpenXML | XML content inside ZIP | Extraction/parsing libraries may invoke an XML parser internally |
| XML config import | Import files supplied by users/partners | Uploaded local files are still untrusted input |
| XSLT/XPath/XInclude | Document transformation pipelines | Have their own resource-loading mechanisms beyond entity resolution |
| Queue/DB | XML stored from an earlier stage | Second-order XXE when a worker parses stored data |
| XML in archives | ZIP containing an XML manifest | Risks include XXE as well as independent zip slip and zip bomb |

**Audit rule:** find every place where a system component **parses XML from an untrusted source**; this includes hidden parsers inside image, document, feed, authentication, and external tooling libraries.

## 6. Primary Control: Disallow DTDs and External Entities

For most APIs that only exchange business data, **DTDs are unnecessary**. The safest and simplest configuration is:

1. **Reject DOCTYPE/DTD** when there is no business need.
2. Disable **external general entities**, **external parameter entities**, and **external DTD loading** in parsers/processors that may support them.
3. Disable **XInclude** and other resource-loading mechanisms if unneeded.
4. Do not allow the parser to access files/HTTP via a resolver; use a **deny-all resolver** when the API allows.
5. Configure limits on bytes, entity expansion, XML tree size, node count/depth, and time according to parser/OS capabilities.
6. Do not ignore errors when a security feature **is not supported by the parser implementation**. Prefer **fail closed** or switch parsers.
7. Use maintained and updated parser/framework versions.
8. Run the service with least-privilege file/network permissions as a damage-reduction layer.

### Measures That Are Insufficient on Their Own

- **Stripping `<!DOCTYPE` strings with regex:** XML has encodings, whitespace variations, and grammar rules; external string filters do not replace locking down DTD/resolvers.
- **Using only a `no_network` flag:** some parsers can still read `file:` resources if entity resolution is enabled.
- **Enabling only secure processing:** helps set certain limits, but should not be assumed to disable all external resource access across every parser.
- **Blocking only external general entities:** parameter entities, external DTD subsets, and other processors remain.
- **Validating XML against a schema only:** the parser may have already loaded resources **before schema validation**.
- **Checking only that the response contains no file content:** blind XXE and SSRF can still occur.
- **Limiting file upload size only:** a small XML file can still trigger network requests or expand many times over.

**Verification goal:** Untrusted XML **cannot cause the parser or downstream processors to fetch any resource outside the allowlist**. If there is no reason to use DTDs, block them from the start.
## 7. Python: Prefer `defusedxml` for Untrusted XML

Python includes standard library modules `xml.etree.ElementTree`, `xml.dom.minidom`, `xml.sax`, and other parser tools. **Do not assume that all XML parsers/APIs share the same external entity policy across all versions.** For untrusted XML, the **`defusedxml`** library provides drop-in replacement APIs designed to block many dangerous XML exploits.

### 7.1. Parsing with `defusedxml.ElementTree`

Suppose an invoice import endpoint only needs fixed elements without a DTD:

```python
from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

MAX_XML_BYTES = 1_000_000

def parse_invoice(xml_data: bytes) -> dict[str, str]:
    if not isinstance(xml_data, bytes):
        raise TypeError("Expected XML bytes")
    if len(xml_data) == 0 or len(xml_data) > MAX_XML_BYTES:
        raise ValueError("Invalid XML size")

    try:
        root = SafeET.fromstring(
            xml_data,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (DefusedXmlException, ParseError) as exc:
        raise ValueError("Unsupported XML document") from exc

    if root.tag != "invoice":
        raise ValueError("Unexpected root element")

    code = root.findtext("code")
    memo = root.findtext("memo", default="")

    if code is None or not (1 <= len(code) <= 40):
        raise ValueError("Invalid invoice code")
    if memo is None or len(memo) > 2000:
        raise ValueError("Invalid memo")

    return {"code": code, "memo": memo}
```

What this means:

- `forbid_dtd=True`: rejects documents that declare a DTD (when the parser/function supports that option).
- `forbid_entities=True`: disallows entity declarations beyond the parser's built-in XML entities.
- `forbid_external=True`: prevents external references.
- The `MAX_XML_BYTES` and field-length limits are a **separate layer** against resource abuse, not a substitute for entity protection.
- `root.tag` and field names are server-determined; do not allow the caller to choose arbitrary XPath or code from strings.
- The snippet only parses/validates part of an illustrative business schema; a production system must enforce namespaces, element counts, data types, depth, node count, and required fields.

**Note on dependencies:** `defusedxml` is not included in the Python standard library; install a maintained version and test it on the deployment runtime. If `forbid_dtd` causes normal requests to fail, do not hastily flip it to `False`: investigate why the partner needs a DTD and apply an explicit exception policy.

### 7.2. Beware of Parsing XML Multiple Times

```python
# Step 1: parse safely.
parsed = parse_invoice(request_body)

# DO NOT: another library re-parses raw request_body
# with an unknown configuration that may resolve external entities.
legacy_service.consume_xml(request_body)
```

Protection at one parser does not transfer a "safe state" to **another parser** in the same pipeline. If a legacy component must receive XML, control the exact parser it uses. Whenever possible, pass validated **DTOs/plain values** rather than re-passing raw XML.

### 7.3. If You Must Use `lxml`

`lxml.etree` has different parser options than the Python standard library. An example configuration that restricts DTD loading and entity resolution:

```python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    dtd_validation=False,
    huge_tree=False,
)

root = etree.fromstring(xml_bytes, parser=parser)

# Reject DOCTYPE if business logic does not require DTDs.
if root.getroottree().docinfo.doctype:
    raise ValueError("DOCTYPE is not supported")
```

Key notes:

- `resolve_entities=False` prevents replacing external entities with content fetched by a resolver.
- `load_dtd=False` reduces external DTD processing; `no_network=True` restricts network fetches, **but should not be treated on its own as blocking `file:` URIs**.
- `huge_tree=False` avoids relaxing certain parser protection limits.
- Checking `docinfo.doctype` above is a **post-parse policy check**, not a substitute for disabling resolution **before parsing**.
- Verify actual behavior of your `lxml`/libxml2 version and downstream components (validation, XSLT, XInclude, serialization).

If a product only needs simple data XML, **`defusedxml` with DTDs forbidden** is generally easier to reason about and verify than a parser with many feature flags and extensions.

## 8. Java JAXP DOM: Disable DTDs, Entities, and External Access

Java commonly processes XML via **JAXP**: `DocumentBuilderFactory`/DOM, SAX, StAX, Transformer, Schema/Validator. **Each factory/processor must be configured individually**, because disabling external entities on a DOM parser does not automatically protect a separate XSLT transformer or schema validator.

### 8.1. Configuration Example for Business XML Without DTDs

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class SecureXml {
    private static final int MAX_XML_BYTES = 1_000_000;

    public static Document parse(byte[] xml) throws Exception {
        if (xml == null ||
            xml.length == 0 ||
            xml.length > MAX_XML_BYTES) {
            throw new IllegalArgumentException("Invalid XML size");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );

        // Disallow sender from including a DTD in XML.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );

        // Defense in depth for parsers supporting these features.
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

        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        // JAXP External Access Properties.
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        DocumentBuilder builder = factory.newDocumentBuilder();

        // Block any external resolution attempts as an additional layer.
        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException(
                "External entity resolution is forbidden"
            );
        });

        return builder.parse(new ByteArrayInputStream(xml));
    }
}
```

This example is **intentionally layered** because JAXP implementations vary. Key takeaways:

1. `disallow-doctype-decl` rejects DTDs if supported by the parser; this is the right choice when the application does not need DTDs.
2. Both external general and parameter entities are set to `false`; do not disable only one kind.
3. Disable external DTD loading and set `ACCESS_EXTERNAL_DTD`/`ACCESS_EXTERNAL_SCHEMA` to the empty string to deny external access through the corresponding APIs.
4. `setXIncludeAware(false)` avoids enabling XInclude; `setExpandEntityReferences(false)` is an additional layer, **not a standalone XXE solution**.
5. `FEATURE_SECURE_PROCESSING` helps restrict certain capabilities/resources, but must be combined with explicit flags.
6. If a required feature/attribute **is not supported by the implementation**, the code must not swallow the exception and parse with a weaker configuration. Let the exception fail the request or startup, then fix the provider/config.

**Test against the exact Java runtime, XML parser provider, and deployment version.** The feature URI names above are commonly used by supporting implementations; not every provider is required to accept them identically.

### 8.2. Why Is `setExpandEntityReferences(false)` Not Enough?

This flag controls how DOM represents `EntityReference` nodes in some implementations. It **does not guarantee** that the parser did not previously load an external DTD/entity before building the tree or did not generate network I/O.

Therefore, anti-XXE configuration must start with **DTD/external access features/resolvers**, not just how DOM represents nodes.

### 8.3. Do Not Ignore Parser Configuration Errors

```java
// DO NOT:
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
} catch (Exception ignored) {
    // Continues parsing with an unverified configuration.
}
```

If library installations or the Java runtime change, the snippet above can silently disable the security control.

Better option: **fail closed**, log the configuration error at an appropriate metadata level, inspect dependencies, and use a parser that provides the required security policy.

## 9. Java SAX and StAX: Each API Has Its Own Settings

### 9.1. SAX — Event-Driven Parser

SAX processes XML through parser callbacks/events without building a full DOM. However, SAX **is not automatically immune to XXE**; if entity resolution is enabled, the parser can still fetch resources before or during callbacks.

One configuration approach:

```java
import javax.xml.parsers.SAXParserFactory;

SAXParserFactory factory = SAXParserFactory.newInstance();
factory.setNamespaceAware(true);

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

// Use the hardened factory's SAXParser/XMLReader,
// and check resolver and external-access properties if available.
```

If a SAX provider does not support the configuration, do not silently use that parser on untrusted XML. Set a deny-all resolver and configure external access/limits according to the specific API/provider.

### 9.2. StAX — Streaming/Pull Parser

```java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

XMLInputFactory factory = XMLInputFactory.newFactory();

factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false
);

factory.setXMLResolver(
    (publicID, systemID, baseURI, namespace) -> {
        throw new XMLStreamException(
            "External resolution is forbidden"
        );
    }
);

// Create XMLStreamReader using this factory, close the reader, and
// limit event count, depth, data size, and time per business rules.
```

In StAX, the two properties `SUPPORT_DTD` and `IS_SUPPORTING_EXTERNAL_ENTITIES` control different capabilities. Providers may have different defaults/limits; verify **both that the properties are accepted and runtime behavior**.

A streaming parser can reduce the need to hold an entire XML tree in memory, but **does not automatically enforce** limits on total event count, depth, document length, or external resource access.

### 9.3. Do Not Arbitrarily Reuse Parser Instances Across Requests

Some parser/factory/configuration objects have thread-safety characteristics or mutable settings depending on the library. Define clear ownership, initialization, and scope of use; avoid letting another request or code path re-enable DTD/external entities on an instance used to process untrusted data.

## 10. .NET: `XmlReaderSettings` with DTDs Prohibited

In .NET, a design can use `XmlReader` as the entry point and pass the configured reader to LINQ to XML or an appropriate serializer.

```csharp
using System;
using System.IO;
using System.Xml;
using System.Xml.Linq;

public static class SafeXmlParser
{
    public static XDocument Parse(string xml)
    {
        if (xml == null || xml.Length > 1_000_000)
            throw new ArgumentException("Invalid XML size");

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 1_000_000,
            MaxCharactersFromEntities = 1024
        };

        using var input = new StringReader(xml);
        using var reader = XmlReader.Create(input, settings);
        return XDocument.Load(reader, LoadOptions.None);
    }
}
```

What this means:

- `DtdProcessing.Prohibit` rejects DTDs; appropriate when business XML does not need DTDs.
- `XmlResolver = null` provides no resolver for fetching external resources.
- `MaxCharactersInDocument` limits the number of characters the parser processes per policy.
- `MaxCharactersFromEntities` provides an additional entity expansion limit; with DTDs prohibited, the primary goal remains **rejecting DTDs**.
- `XDocument.Load(reader)` uses the configured reader rather than letting another API create its own reader with unknown defaults.

**Verify the actual .NET/framework version and overload.** A convenience API like `XDocument.Load(path)` takes a different path than `XDocument.Load(XmlReader)` that has been hardened; do not assume overloads and parser defaults are equivalent.

### 10.1. Why Not Use `DtdProcessing.Parse` with a Broad Resolver?

If the use case does not require DTDs, allowing `DtdProcessing.Parse` creates unnecessary DTD processing surface. If an internal DTD is genuinely required, there must be strict policies on entities, resolvers, quotas, and specific runtime verification; do not treat "can read valid XML" as proof of security.

### 10.2. XML Document Limits and Post-Parse Authorization

Restricting DTDs only blocks a specific class of XXE/DTD issues. An XML document with millions of nested elements or extremely long fields can still exhaust resources. Beyond reader limits, the service must:

- Limit HTTP body bytes.
- Block parsers from exceeding context-appropriate depth/node count/collection length.
- Use a published business schema and namespace.
- Never trust fields like `tenantId` or `userId` inside the XML to grant permissions.
- Limit concurrency and timeouts at the request/job layer.

## 11. JavaScript/Node.js and Other Parsers

Node.js has many XML parsing packages, with no single set of anti-XXE flags **applicable across all libraries**. APIs may be DOM-based, SAX-like, native bindings, or text processors; DTD/entity resolution capabilities vary.

### Checklist for Integrating an XML Parser in Node.js

1. Identify the **exact package, version, and parser backend** in use.
2. Read the library's documentation on DTDs, external entities, external resource resolution, and default entities.
3. If the business case does not need DTDs, choose a parser that **rejects DOCTYPE/DTD** and write tests proving it.
4. Do not enable custom resolvers or remote schema fetching based on values from the request.
5. Limit bytes, nodes/depth, attribute count, text length, and output size.
6. If the library only "ignores external entities" while preserving entity references or DTDs, verify whether downstream components re-parse or resolve them.
7. For XML in SVGs, Office imports, or subprocess integrations, inspect the **parser inside the library or external tool**, not only the endpoint parser.
8. Map parsed XML into DTOs and process according to business rules; avoid passing raw XML elsewhere where it might be parsed with different settings.

### Does Browser `DOMParser` Replace Backend Protection?

No. Although browser `DOMParser` behavior for DTDs/external resources differs from many server parsers, **the server must still harden its own parser**. Do not claim "the client already parsed the XML safely" as a reason for the backend to re-parse raw XML with entity resolution enabled.

Malicious XML can also be crafted directly using an HTTP client, bypassing the frontend entirely.

## 12. XInclude, XSLT, and XML Schema: Resource-Loading Channels Beyond XXE

**Disabling DTDs/external entities does not automatically lock down every API in the XML ecosystem.** Several XML technologies are specifically designed to reference external files, stylesheets, schemas, or other resources.

### 12.1. XInclude

XInclude allows an XML document to **request inclusion of XML or text content from another resource**, if the application/processor explicitly enables XInclude processing.

Illustrative syntax example:

```xml
<document xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="file:///tmp/xxe-test-fixture.txt"
              parse="text"/>
</document>
```

This does not mean any arbitrary parser will automatically perform the inclusion. However, if the pipeline invokes an XInclude processor, that URI can become a **resource access** that must be controlled.

- Do not use XInclude on untrusted XML if unneeded.
- In Java DOM, `setXIncludeAware(false)` is one configuration layer.
- If support is mandatory, provide an allowlist resolver and a specific resource scope.
- Do not trust a user-supplied `href` as a permitted file path/URL.

### 12.2. XSLT

XSLT is an XML transformation language. Depending on the engine, stylesheets can use `xsl:include`, `xsl:import`, resource functions like `document()`, or extension functions. This is **a different execution/resource-loading boundary** from the initial XML input parser.

Java example:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;

TransformerFactory factory = TransformerFactory.newInstance();
factory.setFeature(
    XMLConstants.FEATURE_SECURE_PROCESSING, true
);

// Prevent XSLT from fetching DTDs/stylesheets from external URIs.
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(
    XMLConstants.ACCESS_EXTERNAL_STYLESHEET, ""
);

// Let the application own trusted stylesheets.
// Never turn a client-supplied XSLT string into a program
// running with backend privileges.
```

Attributes and support must be verified per provider. If a required policy cannot be set, **do not continue with weaker defaults**.

When using a `URIResolver`, never return arbitrary streams/files for an input-controlled `href`. A custom resolver is only safe when it enforces an allowlist and actual privilege limits.

### 12.3. XML Schema/XSD Validation

A schema validator may be asked to access `schemaLocation`, schema includes/imports, or DTDs; behavior depends on the API and configuration. To restrict external access in JAXP:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

SchemaFactory schemaFactory =
    SchemaFactory.newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI);

schemaFactory.setProperty(
    XMLConstants.ACCESS_EXTERNAL_DTD, ""
);
schemaFactory.setProperty(
    XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
);

// Use only XSDs supplied/approved by the application.
// Validator instances must also have external access configured
// when the API/provider exposes corresponding properties.
```

For partner documents containing `xsi:schemaLocation`, do not treat the URI supplied by the XML itself as a trusted directive to fetch a file/HTTP resource. The server must select an **approved schema**, controlling version and resource resolvers.

### 12.4. XML Signatures and Canonicalization

In systems such as SAML or XML Digital Signature, signature verification has its own constraints regarding **reference URIs, canonicalization, transforms, schemas, and trust anchors**. A parser free of XXE can still suffer from signature wrapping vulnerabilities or verifying the wrong element.

Therefore, **XXE parsing**, **reference resolution**, **signature validation**, and **authorization** must all be controlled together. Do not confuse "signed XML" with "every entity/path in the XML is allowed".

## 13. If DTD Is Truly Required: Exceptions Must Have Their Own Policy

Some legacy systems exchange XML adhering to a partner's DTD. In that case, a "ban all DOCTYPEs" policy can break functionality. **Do not respond by re-enabling default external entity resolution for all requests.**

### 13.1. Isolate the Legacy Flow

If DTDs must be supported:

1. Verify this is a **genuine requirement** of the format in use; prefer negotiating a move to DTD-free XML or an application-selected schema.
2. Isolate a **dedicated parser/service** for that format rather than relaxing the application-wide parser.
3. Do not allow client-supplied XML to specify **arbitrary URIs** to fetch DTDs.
4. Map approved DTD identifiers to a **local, immutable copy** that the sender cannot modify.
5. The resolver must **reject all other identifiers**; provide no fallback to arbitrary file/HTTP access.
6. Still limit entity expansion, depth, CPU/RAM resources, and execution time.
7. Do not grant unnecessary filesystem/network permissions to the process.
8. Test the exception flow separately, as this capability increases the attack surface.

### 13.2. Example Allowlist-Based Resolver

The Java example **illustrates an allowlist design**, not a general DOM XXE configuration. In ordinary XML flows, **DOCTYPE should still be banned completely**.

```java
import java.io.StringReader;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

// Only inside an approved legacy flow.
// TRUSTED_DTD_TEXT resides in a trusted deployment artifact.
builder.setEntityResolver((publicId, systemId) -> {
    if ("urn:partner:invoice-dtd:v1".equals(systemId)) {
        return new InputSource(
            new StringReader(TRUSTED_DTD_TEXT)
        );
    }

    throw new SAXException("DTD reference is not allowed");
});
```

**Important:** for this resolver code to actually process a valid DTD, the dedicated factory will have a different policy than the `disallow-doctype-decl=true` pattern in Section 8. The difference must be **intentionally configured and tested**, not created by copying a resolver line into an existing parser.

Additionally, an allowlist resolver only controls the DTD source it is queried for. Other paths such as XInclude, XSLT `document()`, or schema imports may have their own resolvers/mechanisms requiring independent policies.

### 13.3. Do Not Use Regex to "Allow Only Safe DTDs"

DTD is a language with its own syntax and entity-referencing capabilities. Regex filtering certain characters or keywords cannot replace parser policy. If a partner mandates DTDs, use defined grammar, resolvers, quotas, and file/network permissions rather than blacklisting `SYSTEM` or `file:` strings.

## 14. From XML Parser to Business Logic: Must Authenticate and Authorize

XXE is a parse-time injection class. Immediately after XML is parsed into a DOM/object, the data must still be treated as **untrusted input to business logic**.

Suppose a service exposes an API:

```text
POST /api/invoices/import
Content-Type: application/xml
Authorization: Bearer ...
```

Valid body:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<invoice>
  <code>INV-1001</code>
  <customerId>96f6843b-247c-46fd-89c1-177215d5e06e</customerId>
  <totalCents>150000</totalCents>
  <memo>Deliver during business hours</memo>
</invoice>
```

First, the parser must prohibit DTDs/external entities. Then:

- `code`: string with bounded length and format.
- `customerId`: a UUID is only an identifier, **not proof of authorization** to act.
- `totalCents`: integer within valid range; do not evaluate client-written mathematical expressions.
- `memo`: text; do not pass into HTML, SQL, or template sources as code.
- `tenantId`: must be derived from verified identity/session or authorization checks, never trusted from a raw field sent in XML.
- Extra elements/attributes or unknown namespaces must be handled per the published schema, never auto-mapped into entities containing administrative fields.

### 14.1. Layered Request-Handling Pseudocode

```text
HTTP request
  -> Authenticate identity, determine tenant
  -> Validate Content-Type + limit body bytes
  -> Configured XML parser: reject DTD/entities/external resources
  -> Validate XML structure, namespace, depth, node count
  -> Parse numbers/dates/IDs/enums within valid domains
  -> Verify customerId and import permission within tenant
  -> Construct server-controlled business DTO
  -> Write to database using parameterized query/ORM
  -> Return errors and results without exposing files/paths/secrets
```

**If the parser is secure but the business layer uses `customerId` to read another tenant's data, that is an independent authorization vulnerability.** Do not conflate these two problems into a single conclusion that "XML is safe".

### 14.2. Downstream XPath/XQuery

An application might parse XML safely and then use a client value to concatenate XPath:

```python
# DO NOT: customer name from XML becomes XPath source.
xpath = "//customer[name='" + parsed_name + "']"
```

That is **XPath injection**, not XXE. Bind XPath variables or keep expression structure static per the specific API.

Similarly, writing `memo` to SQL requires parameter binding; displaying `memo` in HTML requires output encoding; invoking a shell requires separated executable/argv; passing content to an AI tool still requires a data/instruction boundary.

### 14.3. Output and Error-Handling Principles

- Do not echo the raw XML body or entity-expanded text into error responses.
- Do not write sensitive raw XML content to production logs unnecessarily.
- Do not return exception details containing internal paths, resolver URLs, credentials, or stack traces to the client.
- Record the error category (`DOCTYPE_FORBIDDEN`, `INVALID_XML`, `SIZE_LIMIT`, `SCHEMA_ERROR`) and correlation ID for investigation.
- Ensure parse errors do not leave half-written business records or side effects before returning the error.

## 15. XML External Entity Test Matrix

XXE testing must verify **that no external resources are accessed**, in addition to verifying that XML is rejected or not expanded. Some parsers may omit file content from the response while still attempting to read the file or open a network connection.

| Test Group | Input/Condition | Expectation |
|---|---|---|
| Minimal XML | Valid XML, no DTD | Parses successfully and extracts expected fields. |
| Internal DOCTYPE | Contains `<!DOCTYPE ...>` | Rejected if the application does not need DTDs. |
| Internal entity | Contains `<!ENTITY a "text">` | Expansion disallowed if policy bans DTDs. |
| External file entity | `SYSTEM "file:///tmp/xxe-test-fixture.txt"` | File not read; request rejected/not expanded. |
| External HTTP entity | `SYSTEM "https://example.invalid/ext"` | No network request sent. |
| External DTD subset | DOCTYPE references external DTD | DTD not fetched. |
| External parameter entity | DTD has `%name;` pointing to external source | Parameter entity not resolved. |
| Nested entities | Multiple layers of very small entities | Rejected or blocked by limits; no unbounded amplification. |
| Different encodings | UTF-8, UTF-16 if supported by format | Parser policy still applies; does not rely on byte-level regex. |
| Unknown namespace | Root/element in another namespace | Rejected per schema; validation not skipped. |
| Many elements | XML with large node count | Triggers quota/depth limit. |
| Long text/attribute | Field exceeds limit | Rejected; huge data not retained. |
| Duplicate element | Two `<code>` tags or non-contract children | Schema handles explicitly; does not pick arbitrarily. |
| XInclude | Contains `xi:include` pointing to external file | Inclusion not executed when feature is disallowed. |
| XSLT import | Stylesheet requests external include/import | Resources outside allowlist not fetched. |
| XSLT `document()` | Stylesheet references external URI | Disallowed external access not performed. |
| XSD schemaLocation | XML contains client-suggested schema URI | Schema not automatically fetched from XML input. |
| SVG/Office XML | XML inside indirect file upload | Secondary parser/renderer enforces the same policy. |
| XML from DB/queue | Previously stored record contains DOCTYPE | Not re-parsed with a weaker parser. |
| Parser misconfiguration | Provider does not support flag forbidding DTD | **Fail closed**, do not continue with defaults. |
| Blind XXE | No file text in response | Still verify zero network/filesystem reads. |
| Cross-tenant ID | XML contains another tenant's customerId | API rejects per authorization. |
| Downstream SQL/XPath | Text contains syntax of another sink | Parameterized/bound; not re-interpreted. |
| Logs/responses | Unexpected parse error | No path/secret/raw XML leaked; appropriate audit recorded. |

### 15.1. Unit Test with `defusedxml`

Python example assuming `parse_invoice` from Section 7 and `pytest` in a test environment:

```python
import pytest

VALID_XML = b"""
<invoice>
  <code>INV-1001</code>
  <memo>Deliver during business hours</memo>
</invoice>
"""

EXTERNAL_FILE_XML = b"""
<!DOCTYPE invoice [
  <!ENTITY demo SYSTEM "file:///tmp/xxe-test-fixture.txt">
]>
<invoice>
  <code>INV-1001</code>
  <memo>&demo;</memo>
</invoice>
"""

EXTERNAL_DTD_XML = b"""
<!DOCTYPE invoice SYSTEM "https://example.invalid/demo.dtd">
<invoice>
  <code>INV-1001</code>
  <memo>Hello</memo>
</invoice>
"""

INTERNAL_ENTITY_XML = b"""
<!DOCTYPE invoice [
  <!ENTITY greeting "hello">
]>
<invoice>
  <code>INV-1001</code>
  <memo>&greeting;</memo>
</invoice>
"""

def test_valid_xml_without_dtd():
    result = parse_invoice(VALID_XML)
    assert result["code"] == "INV-1001"

@pytest.mark.parametrize("payload", [
    EXTERNAL_FILE_XML,
    EXTERNAL_DTD_XML,
    INTERNAL_ENTITY_XML,
])
def test_any_dtd_is_rejected(payload):
    with pytest.raises(ValueError):
        parse_invoice(payload)
```

**Note:** the fixtures above are strictly **safe test data**, with `file:///tmp/xxe-test-fixture.txt` pointing to a dummy file and `example.invalid` as an illustrative domain. The test above verifies the function's DTD-rejection behavior. It **does not prove** that another parser in the system does not access the network or filesystem.

### 15.2. Testing for Zero External I/O

To check side effects in an integration environment:

1. Enable **network egress deny** on the XML parsing worker in the test environment, or supply a mock resolver with a call counter.
2. Use an XML fixture referencing a non-sensitive test-created file and a dummy URI in an isolated environment.
3. Send the XML through the real endpoint or worker; do not call only a helper function.
4. Confirm **no unauthorized file opens or connections to XML-specified URIs occurred**.
5. Verify responses and logs do not contain the fixture file's contents.
6. If the pipeline includes XSLT/XSD/XInclude, test each processor separately.
7. Test both schema validation and error handling paths, as those paths may use different parsers/resolvers.

**Distinction:** if the parser rejects a DTD immediately upon encountering `<!DOCTYPE`, the resolver might **never be invoked at all**. That is the desired outcome; do not write tests expecting the resolver to be invoked before rejecting. Simply prove **no external I/O occurs and the document is blocked per policy**.

### 15.3. Resource Limit Tests

- XML larger than the body limit is rejected before parsing.
- XML with excessive elements/attributes/depth fails cleanly without hanging the application.
- Each request has an appropriate timeout/concurrency limit.
- Malformed or wrongly encoded XML fails clearly without causing the server to re-parse with a more permissive parser.
- Parse errors leave no partially updated DB state or uncleaned temporary files.

For resource exhaustion cases, use only **small and tightly bounded** fixtures; never generate heavy payloads on shared environments.

## 16. Practice Exercise: Improving an XML Invoice Import Service

### Initial Scenario

A backend allows partners to submit invoices as XML. The developer reads the raw body, parses it using an XML library with unknown defaults, and extracts `code`, `customerId`, and `memo`.

```text
HTTP XML Input
  -> Default parser without DTD checks
  -> Extract fields from DOM
  -> Write to database
  -> Return HTML preview
```

### Improvement Requirements

1. Prevent partners from defining external entities, DTDs, or schema sources to be loaded.
2. Block oversized XML and unnecessarily deeply nested XML structures.
3. Accept only published element names and data types.
4. Verify the customer and invoice belong to the partner's tenant/permissions.
5. Write to the database using prepared statements/ORM with parameterization.
6. When rendering the memo in HTML, use output encoding instead of rendering raw markup.
7. Log errors without exposing internal files/paths.
8. Write tests proving the parser does not access files or the network even when XML contains external entities.

### 16.1. Architecture Sketch

```mermaid
flowchart TD
    A["Partner HTTPS XML request"] --> B["Authentication / tenant context"]
    B --> C["Body size, timeout, content type"]
    C --> D["Hardened parser: DTD/external entities disabled"]
    D --> E["Schema + type + depth validation"]
    E --> F["Object-level authorization"]
    F --> G["Business DTO, do not keep raw XML"]
    G --> H["Parameterize database writes"]
    G --> I["HTML output encoding on display"]
    H --> J["Audit metadata, no secrets"]
    I --> J
```

### 16.2. Review Scenarios

Answer the following:

- If the API already uses `defusedxml` but a "PDF generation" library called afterward re-parses the **raw XML**, is the initial protection sufficient?
- If the parser disables `external-general-entities` but allows `external-parameter-entities` or external DTD loading, is the policy complete?
- If the code only disables networking while the process has file read permissions, how should the parser be adjusted?
- If XML contains a valid UUID `customerId` that belongs to another tenant, what is the issue?
- If `memo` is inserted into HTML via `innerHTML`, once XXE is blocked, what vulnerability remains?
- If a partner requires a DTD for validation, how should a safe exception be designed?

**Solution direction:** Each parser/resolver/processor must be hardened individually; block DTD/external resolution wherever parsing actually occurs. XML values must be validated and authorized. HTML requires output encoding. DTD exceptions must go through an isolated flow with an allowlist resolver, immutable DTDs, quotas, and least privilege, never enabled API-wide.

## 17. Common Misconceptions to Avoid

### "XML input is text, not commands"

XML is structured data, but DTD/external entities have semantics that instruct the parser to access resources. That is precisely the injection boundary that must be examined.

### "Disabling the network is enough"

Not necessarily: a parser may access `file:` or other implementation-supported schemes. Block entities/DTDs and resolvers, not just network egress.

### "A DTD with a valid schema is harmless"

DTD/schema validation can cause the parser to load resources **before** business checks run. A valid schema does not prove external access was permitted.

### "Just enable `FEATURE_SECURE_PROCESSING`"

Do not rely solely on a generic flag. Explicit features/properties are needed for DTDs, entities, and external access, and you must test the exact parser/provider.

### "`setExpandEntityReferences(false)` guarantees no XXE"

This flag may relate to how DOM represents entities; it does not replace disabling external resource loading.

### "XML received internally is trustworthy"

Database records, queues, partner files, or data passing through another service can still be manipulated at the original source. Trust boundaries depend on **who controls the content**, not just where the system currently stores it.

### "If the response contains no file content, there is no XXE"

Blind XXE/SSRF and resource exhaustion can still occur. Observe I/O, resource usage, and errors.

### "Blocking XXE means no more XML injection"

Insufficient: XPath/XQuery injection, XSLT source injection, XML signature wrapping, path traversal, output XSS, and authorization remain distinct risks.

## 18. Code Review Checklist

- [ ] Inventoried every XML parsing point, including in SVGs, Office imports, RSS/SOAP/SAML, queues, and secondary libraries.
- [ ] Identified the actual parser/provider/version and its DTD/external entity handling capabilities.
- [ ] XML from external sources **is forbidden from having DTDs** if not needed by business logic.
- [ ] Disabled external general entities and external parameter entities where supported by the API/parser.
- [ ] Disabled external DTD loading and configured a deny-all resolver.
- [ ] Disabled XInclude if unneeded, and prevented auto-fetching schemas/stylesheets from client-supplied URIs.
- [ ] Parsers, XSLT transformers, XSD validators, and other processors each have separate external access policies.
- [ ] Unsupported features/properties **fail closed**, with no catch/ignore leading to parsing with weak defaults.
- [ ] Configured appropriate limits for body bytes, depth/node count, attribute/text length, CPU/RAM/time, and concurrency.
- [ ] Parsed data is mapped into business DTOs/schemas rather than re-parsing raw XML with an unknown library.
- [ ] Raw `tenantId`, `userId`, or `customerId` are never trusted for authorization; object-level authorization is enforced.
- [ ] XML fields are not concatenated into XPath/XQuery/SQL/shell/template sources; binding/parameterization or allowlists are used.
- [ ] Output encoding is applied when XML fields go into HTML/emails, and URL policies are applied when creating links.
- [ ] Processes run with least-privilege file/network permissions; secrets are not placed where parsers can arbitrarily read them.
- [ ] If legacy DTDs are required, an isolated flow, immutable local DTDs, allowlist resolver, and quotas are in place.
- [ ] Tested external file/HTTP entities, external DTDs, parameter entities, internal expansion, and resource limits.
- [ ] Tests verify **zero unauthorized outbound I/O**, not just that the response leaks no data.
- [ ] Tested XML re-parsed in workers/PDF/SVG/XSLT/XSD, as well as provider failures when flags are unsupported.
- [ ] Logs/responses omit sensitive raw XML, paths, tokens, and parser stack traces.
- [ ] QA and XML library version updates are tracked in the security lifecycle.

## Key Takeaways

**XML External Entity (XXE) occurs when an XML parser or processor allows untrusted data to control entity/DTD resolution toward external resources**, potentially causing file disclosure, SSRF, information leakage, or DoS. For standard business XML, the preferred approach is to **reject DTDs and disable external entities and external resource access directly at the parser**, followed by enforcing resource limits.

Inspect every parser and processor in the pipeline — DOM, SAX, StAX, XInclude, XSLT, XSD — rather than assuming one top-level configuration protects them all. After parsing, data still requires schema validation, object-level authorization, and defenses tailored to **subsequent sink contexts** such as SQL, XPath, HTML, or shell.

Core conclusion: **XML data must never grant itself permission to read files, issue network requests, or become executable instructions.**
