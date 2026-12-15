# Disable DTD: Disabling DOCTYPE to Prevent XXE and Entity Expansion

## 1. Why Should DTDs Be Disabled When Processing Untrusted XML?

**XML (Extensible Markup Language)** is used in SOAP, configurations, enterprise data exchange, documents, feeds, integration applications, and many XML-based formats. When a server receives XML from an HTTP request, upload, or external system, that content may contain not only elements and attributes, but also a **DOCTYPE** and a **DTD (Document Type Definition)**.

A DTD is a mechanism for declaring the structure and **entities** of an XML document. In some XML parsers, processing a DTD can lead to reading resources from the **filesystem or network** at locations declared by the document, or expanding a huge number of entities. If the input comes from an untrusted source, this is a dangerous boundary: **XML data is granted the ability to influence the process's resource resolver**.

Example of a normal XML document:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ticket>
  <id>T-42</id>
  <status>open</status>
</ticket>
```

The application only needs to read `id` and `status` to process the request. It **does not need a DTD** to fulfill the business logic. Therefore, if the parser is configured to accept DTDs, the application exposes an unnecessary feature set to attackers.

**Disable DTD** refers to configuring the parser so that documents **cannot declare and/or use DTDs**, preferring to **reject documents containing DOCTYPE** when the system has no genuine need for DTDs. This is a strong defensive layer against many variants of **XML External Entity (XXE)** and **entity expansion denial of service**.

This lesson belongs to the **XML and XXE** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module introduces injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax; its scope covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection alongside parameterization, output encoding, testing, and context-specific defenses. In this lesson, the **sink** is the XML parser and related XML processors. The focus is not on "filtering a few XML characters", but on **denying DOCTYPE/DTD capabilities when the application does not need that feature**.

### Learning Objectives

After this lesson, the reader will be able to:

1. Explain DTD, DOCTYPE, general entities, parameter entities, and internal/external subsets.
2. Distinguish **rejecting DTDs** from **disabling external entity resolution only** and from **disabling networking**.
3. Identify XXE, file access, SSRF, entity expansion DoS, and secondary XML parser surfaces.
4. Configure parsers safely in **Java DOM/SAX/StAX**, **Python `defusedxml`**, and **.NET `XmlReader`**.
5. Understand the limitations of `resolve_entities=False`, `no_network=True`, `XmlResolver=null`, and other security flags when used alone.
6. Design XML APIs to **fail closed**, limit size/resources, and avoid granting unnecessary network/filesystem privileges to the process.
7. Write tests with DOCTYPE, external/internal entities, and Schema/XSLT steps to prove the policy is genuinely enforced.

## 2. What Are DTD and DOCTYPE?

An XML document can declare a **Document Type Definition** via `<!DOCTYPE ...>`:

```xml
<?xml version="1.0"?>
<!DOCTYPE ticket [
  <!ELEMENT ticket (id, status)>
  <!ELEMENT id (#PCDATA)>
  <!ELEMENT status (#PCDATA)>
]>
<ticket>
  <id>T-42</id>
  <status>open</status>
</ticket>
```

A DTD can describe element names, valid content, attributes, and entities. The section inside square brackets is the **internal subset** located directly within the document. A DOCTYPE can also reference an **external subset** at a separate resource.

Concepts to keep distinct:

| Term | Role | Security Relevance |
| --- | --- | --- |
| **DOCTYPE** | Declares document type and DTD location | Signal the application should reject if DTDs are unneeded |
| **DTD internal subset** | Declarations embedded inside the XML | Can contain entity declarations and cause excessive expansion |
| **DTD external subset** | Declarations fetched from an external URI | Can lead to file/network access if permitted by the resolver |
| **General entity** | Entity referenced in XML content | Can interpolate text, or external data if it is an external entity |
| **Parameter entity** | Entity used within DTD scope | Can participate in DTD processing and complex declaration chains |
| **Predefined entities** | Built-in XML entities like `&amp;`, `&lt;` | Do not require declaring a custom DTD to function |
| **Numeric character reference** | E.g., `&#65;` or `&#x41;` | XML character mechanism, distinct from custom DTD entities |
| **Entity resolver** | Component mapping external identifiers to resources | If overly privileged, can touch the network/filesystem |

**Disabling DTDs does not mean forbidding all syntactic XML entities.** Basic XML still requires valid escape characters such as `&amp;`, `&lt;`, and character references. The goal is to **prevent input documents from defining new entities or instructing the parser to read a DTD** when business logic does not need it.

### 2.1. Internal DTDs Can Contain Entities

Harmless illustrative example:

```xml
<?xml version="1.0"?>
<!DOCTYPE ticket [
  <!ENTITY display "High priority">
]>
<ticket>
  <summary>&display;</summary>
</ticket>
```

If the parser supports internal DTD processing and entity expansion, `&display;` can become the text `High priority`. With mutually referencing or heavily repeated declarations, entity expansion can consume CPU/memory. This **requires no external URL**.

Therefore, configuring only "no Internet access" **cannot block all DoS from internal DTDs**.

### 2.2. External Subsets and External Entities

DOCTYPE can point to a resource declared via `SYSTEM` or `PUBLIC`:

```xml
<?xml version="1.0"?>
<!DOCTYPE ticket SYSTEM "file:///tmp/xxe-test.dtd">
<ticket>
  <id>T-42</id>
</ticket>
```

This is only a **test sample in an isolated environment**, using a dummy file path in a test directory. If the parser is allowed to read external DTDs, it may fetch the declared file. Client XML documents should not have the privilege to decide whether that resource is read.

An external general entity can be declared in an internal subset:

```xml
<?xml version="1.0"?>
<!DOCTYPE ticket [
  <!ENTITY demo SYSTEM "file:///tmp/xxe-canary.txt">
]>
<ticket>
  <summary>&demo;</summary>
</ticket>
```

If the parser processes the declaration and resolves the external entity, a value inside the XML may come from a file instead of the request. In a real system, the risk is **unintended file reading, sending requests to internal endpoints, or leaking data via results/exceptions/logs**.

There is no need to attempt reading real sensitive resources: security tests can create a canary file in a temporary directory owned by the test suite to verify whether the parser rejects the document immediately at DOCTYPE.

## 3. Risks Mitigated by Disabling DTDs

### 3.1. XXE and Unintended File Access

An XML parser with an external entity resolver can access file resources specified by a URI declared in XML. If the document is client-controlled and the parser runs under a service account permitted to read more files than the client, the **file authorization** boundary is broken.

Results do not have to appear directly: data can surface in responses, reports, exceptions, transformation outputs, or logs.

### 3.2. XXE and Server-Side Request Forgery (SSRF)

External DTD/entity references can use URIs with network schemes. If the parser has network egress, an untrusted document can cause the backend to issue requests outside the business flow.

An XML parse request **is not authorization** to scan or access internal services. Blocking DTDs eliminates one request-originating path, while **network isolation/egress policies** remain necessary to reduce the impact of other vulnerabilities.

### 3.3. Entity Expansion DoS

An internal DTD can define entities in reference chains and cause expansion to produce much larger text than the input. Certain entity-expansion abuse patterns are commonly known as **Billion Laughs** or **quadratic blowup**.

No OS command execution or external files are needed here. If the parser accepts DTDs, resolving those entities can consume substantial resources. **Disabling DOCTYPE** reduces this attack surface; byte limits, XML depth limits, and CPU/RAM limits remain necessary because not every XML DoS relies on DTDs.

### 3.4. Logic Bugs and Unauthorized Data

If an XML document is allowed to declare new entities, a field's content may be decided by an external source or transformed during parsing. That can cause application-layer validation to diverge from the actual data the parser passes upward.

An XML document with a syntactically valid `<tenantId>...` value **does not automatically have permission** to perform actions on that tenant. Disabling DTDs is a parser control, not a substitute for authorization.

### Impact Matrix

| Risk | Role of DTD | Primary Defense |
| --- | --- | --- |
| File read via external entity | DTD declares external reference | Reject DOCTYPE/DTD; prohibit external resolution |
| SSRF via XML parser | DTD declares external resource URI | Reject DTD; deny network egress |
| Entity expansion DoS | Internal entity definitions | Reject DTD; enforce parser/resource limits |
| Data leak via errors/logs | Parser or pipeline has read access to data | Reduce parser privileges; avoid logging sensitive content |
| Another XML parser re-reads data | Inconsistent parser policies | Enforce safely at **every** parser/sink |
| Unauthorized path/file | Parser or business logic accesses wrong resource | Authorization and filesystem isolation |
| XPath injection | Input concatenated into XPath source | Parameterization/allowlist XPath, independent of DTD |
| XSLT injection | Transform template or external document lookup | Trusted stylesheets and dedicated external access policy |

## 4. How Does Disabling DTDs Differ from Disabling Only External Entities?

This is the most important part of the lesson.

**Level A — Reject all DOCTYPEs (preferred if DTDs are unneeded).**

If an XML payload contains `<!DOCTYPE ...>`, the parser raises an error and the application stops processing the document. Both internal and external DTDs are excluded from the business flow.

**Level B — Do not resolve external entities, but still accept DOCTYPE.**

The parser may refrain from reading files or network resources from `SYSTEM` references, yet still parse internal subsets or entity declarations. Depending on the parser/configuration, risks such as entity expansion or altered content still require control.

**Level C — Disable only networking or configure a resolver rejecting external URLs.**

May block HTTP access while leaving file access or internal entity expansion possible. This is not a replacement for prohibiting DTDs.

**Level D — Limit only entity expansion.**

A parser with a budget to prevent DoS can still fetch unauthorized resources if external resolution is enabled. Length/size caps are not a file/network access policy.

| Policy | Internal DTD | External DTD/Entity | Meaning |
| --- | --- | --- | --- |
| **Reject DOCTYPE** | Rejected | Rejected along with the document | Appropriate when the app does not need DTDs |
| **Disable external entities** | May remain | External references blocked per config | Insufficient if all DTDs should be prohibited |
| **No network** | May remain | Network blocked; files uncertain | Impact-reduction layer, not a parser policy |
| **Entity expansion limit** | May remain within budget | Not necessarily blocked | Primarily a resource limit |
| **Parser default** | Runtime-dependent | Parser/version-dependent | Do not rely on defaults for external XML |

**Rule:** if business logic does not require DTDs, choose **reject DOCTYPE** as a concrete constraint and test with XML containing both internal and external subsets. Do not merely check "whether a network request was made".

## 5. Data Model and Trust Points in an XML Pipeline

```mermaid
flowchart TD
    A["Request/upload/XML from partner"] --> B["Check auth, size, content type"]
    B --> C["XML parser with DOCTYPE rejection policy"]
    C --> D{"Contains DTD or policy-violating XML?"}
    D -->|"Yes"| E["Reject and log minimal metadata"]
    D -->|"No"| F["DOM/SAX/stream events"]
    F --> G["Bounded schema/semantic validation"]
    G --> H["Check tenant/owner/action"]
    H --> I["Business processing"]
    I --> J["Output encode/serialize per sink"]
    K["Network/FS isolation and parser limits"] --> C
    K --> G
```

Invariants to verify:

1. **Before parsing:** bound input and verify sender authentication and request-type validity.
2. **During parsing:** parser refuses DOCTYPE; no resolver is granted unrestricted file/network read privileges.
3. **During validation:** trusted schemas or stylesheets do not load external resources outside policy.
4. **During processing:** values in XML are strictly data, never granting access rights or acting as commands.
5. **On output:** do not return secrets or raw parser diagnostics externally; encode per HTML/SQL/shell/JSON sink.
6. **In operations:** timeouts, RAM/CPU quotas, log sizes, and concurrency are managed.

Prohibiting DTDs is one part of **defense in depth**, not a guarantee that all other XML processing steps are harmless.

## 6. Java DOM: Blocking DOCTYPE at `DocumentBuilderFactory`

Java uses JAXP to provide several XML APIs. For **DOM**, `DocumentBuilderFactory` is responsible for configuring the parser. A strong defensive pattern when using a JAXP provider supporting Xerces features:

```java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;

public final class SecureDomXml {
    private SecureDomXml() {}

    public static Document parse(String xml) throws Exception {
        if (xml == null || xml.length() > 200_000) {
            throw new IllegalArgumentException("XML size outside policy");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);

        // Primary rule: reject all DOCTYPE declarations.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );

        // Defense in depth for providers supporting these features.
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
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        // JAXP external access restrictions, if supported by provider.
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        return builder.parse(new InputSource(new StringReader(xml)));
    }
}
```

**Explanation and scope:**

- `disallow-doctype-decl=true` **requires rejecting DOCTYPE** on parsers supporting that feature URI. This is common in Xerces, **not guaranteed across all JAXP providers**.
- `external-general-entities=false` and `external-parameter-entities=false` reduce external entity risks if engine settings change.
- `load-external-dtd=false` prevents an external DTD loading path in supporting parsers.
- `FEATURE_SECURE_PROCESSING` requests implementation-supported security processing limits; **does not replace rejecting DOCTYPE**.
- `setXIncludeAware(false)` reduces another inclusion surface if the application does not need XInclude.
- `setExpandEntityReferences(false)` **is not a standalone anti-XXE control**; it does not prove the parser will not read DTDs or external resources.
- `ACCESS_EXTERNAL_DTD=""` and `ACCESS_EXTERNAL_SCHEMA=""` request restricting external access protocols for DTD/schema in compatible JAXP providers.

This pattern intentionally **does not swallow exceptions when setting features/attributes**. If the provider does not support a mandatory flag, having configuration fail and refusing to parse the request is the **fail-closed** choice. In production, select and test a provider that supports your desired policy, rather than silently ignoring errors and running the parser with defaults.

### 6.1. Why Not Just Use `setExpandEntityReferences(false)`?

Some developers read the API name and assume "not expanding entities" prevents all XXE. Across different implementations, however, the parser may still **process DTDs or access external resources** during parsing even if how DOM represents entity references changes.

Therefore, the primary goal is **disallowing DTDs in the input** if not required by business logic. Flags disabling external entities are an additional layer, not a replacement proof.

### 6.2. Verify Provider and Version

JAXP is an API, while the concrete engine may be determined by the JDK, dependencies, or framework. When running across multiple runtimes:

1. Verify the actual provider selected.
2. Read the configuration documentation for that exact provider/version.
3. Ensure all required flags are accepted; **configuration errors must prevent XML processing**.
4. Run DOM tests with both internal and external DOCTYPEs.
5. Check whether dependency overrides could swap the provider.
6. Re-test when upgrading the JDK, XML libraries, or framework.
7. Do not share a single global factory and mutate policy per untrusted request.

A consistently initialized secure factory helps prevent a code path from retaining an insecure parser.

## 7. Java SAX: Dedicated Configuration for `SAXParserFactory`

SAX processes XML as an event stream instead of constructing an entire DOM tree. **Using SAX does not automatically disable DTDs.**

```java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.XMLReader;
import org.xml.sax.helpers.DefaultHandler;

public final class SecureSaxXml {
    private SecureSaxXml() {}

    public static void parse(String xml) throws Exception {
        if (xml == null || xml.length() > 200_000) {
            throw new IllegalArgumentException("XML size outside policy");
        }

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
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setXIncludeAware(false);

        XMLReader reader = factory.newSAXParser().getXMLReader();

        // Layer rejecting external resources if the parser consults the resolver.
        reader.setEntityResolver((publicId, systemId) -> {
            throw new SAXException("External entity is prohibited");
        });

        reader.setContentHandler(new DefaultHandler());
        reader.parse(new InputSource(new StringReader(xml)));
    }
}
```

In the example above, `disallow-doctype-decl` is the primary mechanism for rejecting DOCTYPE. An `EntityResolver` rejecting external lookups is a secondary layer and does not prevent **internal DTD declarations** if the parser admits them. If an application uses a custom resolver, never use a function that **fetches arbitrary URLs** for external XML.

Apache/Xerces-style feature URIs may also be unrecognized by another provider; **never catch and continue parsing** without guaranteeing the policy.

### 7.1. SAX May Reduce RAM Usage, But Does Not Eliminate DoS

SAX supports event streaming, sparing the application from holding a full DOM. However, a handler can still:
- Accumulate very long strings.
- Perform excessive object allocations/DB writes.
- Accept overly deep XML or too many elements.
- Call auxiliary services on every event.
- Process large inputs too slowly.

You must cap bytes, depth, element count, text length, and processing time. **Streaming parsers do not replace resource budgeting.**

## 8. Java StAX: `SUPPORT_DTD=false` and What to Test

StAX uses `XMLInputFactory` to create a stream reader:

```java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class SecureStaxXml {
    private SecureStaxXml() {}

    public static void parse(String xml) throws Exception {
        if (xml == null || xml.length() > 200_000) {
            throw new IllegalArgumentException("XML size outside policy");
        }

        XMLInputFactory factory = XMLInputFactory.newFactory();

        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false
        );
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");

        XMLStreamReader reader =
            factory.createXMLStreamReader(new StringReader(xml));

        try {
            while (reader.hasNext()) {
                int event = reader.next();
                if (event == XMLStreamConstants.DTD) {
                    throw new XMLStreamException("DOCTYPE is forbidden");
                }
                // Process only required events per schema.
            }
        } finally {
            reader.close();
        }
    }
}
```

**Important difference:** depending on the StAX provider, `SUPPORT_DTD=false` may prevent the parser from **processing DTDs**, yet a document containing DOCTYPE might be **rejected**, **ignored**, or represented by a different event depending on implementation. Checking the `DTD` event is defense in depth, **not proof** that every provider emits the event if DOCTYPE is skipped.

If the application contract requires **"all XML containing DOCTYPE must be rejected"**, use a parser/provider that genuinely enforces DOCTYPE rejection and **negative tests proving that behavior**. Do not claim "setting `SUPPORT_DTD=false` guarantees parsing will throw" across all StAX implementations.

Some providers do not support `ACCESS_EXTERNAL_DTD` or have different limits. Failing to set a property must cause configuration to fail; otherwise select another verified provider. Do not strip `<!DOCTYPE` with regex before feeding data into StAX.

### 8.1. Disabling a Feature and Rejecting Syntax Are Two Different Policies

In technical literature, "disable DTD" is sometimes used to mean two outcomes:
- The parser **does not process DTDs** while still accepting documents with DOCTYPE.
- The parser **rejects documents containing DOCTYPE**.

For endpoints with no reason to accept DTDs, the second option is **easier to verify and less ambiguous**. Unit/integration tests should require an explicit error when DOCTYPE is present, not merely verify that an external file was not read.

## 9. Python: Using `defusedxml` to Reject DTDs

Python has several XML parsers. **Do not assume all libraries share the same defaults**, or that a parser that does not open network connections is automatically safe against all entity expansion.

For untrusted XML and straightforward processing needs, the **`defusedxml`** package offers suitable APIs to actively prohibit DTDs/entities:

```python
from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

MAX_XML_BYTES = 200_000

def parse_untrusted_ticket(raw: object) -> tuple[str, str]:
    if type(raw) is not bytes or len(raw) > MAX_XML_BYTES:
        raise ValueError("Invalid XML input size")

    try:
        root = fromstring(
            raw,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (DefusedXmlException, ParseError) as exc:
        raise ValueError("XML document rejected") from exc

    if root.tag != "ticket":
        raise ValueError("Unexpected root element")

    identifier = root.findtext("id")
    status = root.findtext("status")

    if identifier is None or status is None:
        raise ValueError("Missing required field")
    if not identifier.startswith("T-") or len(identifier) > 40:
        raise ValueError("Invalid ticket ID")
    if status not in {"open", "closed"}:
        raise ValueError("Invalid ticket status")

    return identifier, status
```

Notable points:

- `forbid_dtd=True` requires rejecting documents declaring a DTD, rather than merely not opening external entities.
- `forbid_entities=True` and `forbid_external=True` express a policy banning entity declarations and external references.
- Check input byte size **before** parsing.
- After parsing, the application continues validating root, fields, types, and values; a properly configured parser **does not replace schema/semantic validation**.
- The example checks only the root and two fields; production code also needs to check namespaces, extra attributes, element counts, repeating structures, and whitespace per the XML API contract.

**Note:** `defusedxml` is a dependency whose version must be managed and tested. The example focuses on anti-DTD/XXE and input size, and does not yet enforce full CPU, RAM, depth, or ticket-authorization limits.

### 9.1. Why Not Just Use Default `xml.etree.ElementTree`?

Python APIs have **differences in external entities, entity declarations, and resource limits** across libraries and versions. The standard library's `ElementTree` does not expose the same `forbid_dtd=True` policy interface as `defusedxml`. Do not conclude "the library I tested did not read `file://`, so it definitely rejects DTDs".

If the application requires **disallowing DOCTYPE**, use an API capable of enforcing it and test that condition. Also avoid writing:

```python
# DO NOT: search a string to simulate disabling DTDs.
if b"<!DOCTYPE" in raw_xml:
    raise ValueError("Forbidden")
```

A byte search can be affected by encoding, XML structure, and parser boundaries; it cannot replace a properly configured XML parser. **Authority over XML interpretation must reside in a secure XML parser**, not in manual prefilters.

## 10. Python `lxml`/libxml2: Do Not Confuse "Do Not Resolve" with "Prohibit DTD"

`lxml` is based on `libxml2` and supports multiple parser options. A commonly seen configuration restricting external resolution:

```python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
)

root = etree.fromstring(xml_bytes, parser=parser)
```

However, distinguish carefully:

- `resolve_entities=False` asks not to replace entity references with expanded content via the parser mechanism; **it does not mean DOCTYPE is always rejected**.
- `load_dtd=False` refrains from actively loading external DTDs in the usual way, but is not a "raise an error on any DOCTYPE" policy.
- `no_network=True` restricts the parser's network access; **it is not a guarantee against all local file access in every configuration**.
- `huge_tree=False` does not enable bypassing libxml2's safety limits, but does not replace CPU/RAM/byte quotas.
- `lxml` behavior and defaults can change across versions, XML parsing flags, and other APIs such as XSLT/schema.

If the API must **prohibit DOCTYPE**, do not use the configuration above and declare compliance solely because a test external entity did not expand. Use a parser/API with supported and tested DTD rejection, or switch to a library that forbids DTDs for this input. Do not parse once with a DTD and only afterward inspect `root.getroottree().docinfo.doctype` to claim there were no side effects: **the parser may have already processed part of the DTD before that check**.

### 10.1. Note When Using XSLT or XPath After Parsing

Prohibiting DTDs on input blocks one XXE vector. However, if the application subsequently:
- Compiles a **user-supplied XSLT stylesheet**.
- Allows XSLT to call `document()` or open external resources.
- Builds XPath via string concatenation from input.
- Loads a second XML inside a helper.

then those are **separate sinks requiring their own policies**. XPath injection requires selector allowlists/variable binding, while XSLT resource access requires restricting stylesheets and file/network permissions.

## 11. .NET: `XmlReaderSettings.DtdProcessing = Prohibit`

In .NET, `XmlReader` provides explicit configuration for DTD handling. If the application does not need DTDs, choose **`DtdProcessing.Prohibit`**:

```csharp
using System;
using System.IO;
using System.Xml;

public static class SecureXml
{
    public static XmlDocument ParseTicket(string xml)
    {
        if (xml is null || xml.Length > 200_000)
        {
            throw new ArgumentException("Invalid XML size");
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 200_000,
            IgnoreComments = true,
            IgnoreProcessingInstructions = true
        };

        using var textReader = new StringReader(xml);
        using var reader = XmlReader.Create(textReader, settings);

        var document = new XmlDocument
        {
            XmlResolver = null
        };
        document.Load(reader);
        return document;
    }
}
```

Defensive points:

1. `DtdProcessing.Prohibit`: **rejects DOCTYPE** instead of silently ignoring it.
2. `XmlResolver = null`: prevents the parser from using a default resolver for external XML sources in this context.
3. `MaxCharactersInDocument`: sets an upper bound on total document characters to reduce resource risk.
4. `XmlDocument.Load(reader)`: builds the DOM via the **safely configured `XmlReader`**.
5. Never accept a file path directly from a request to pass to `Load(...)` or an equivalent API.

**Distinguish the enum values:**
- `DtdProcessing.Prohibit`: rejects DTDs; appropriate when business logic does not need them.
- `DtdProcessing.Ignore`: skips DTD processing but **may accept documents containing DOCTYPE** depending on parser behavior.
- `DtdProcessing.Parse`: allows DTD processing; requires very strict additional policies and limits if used.

Do not assume legacy XML APIs, `XmlTextReader`, or libraries using `XmlDocument` directly share the same defaults as `XmlReaderSettings` above. Policies must be enforced at the **actual parse point**, accompanied by tests.

### 11.1. `XmlResolver=null` Does Not Replace `Prohibit`

`XmlResolver=null` helps prevent external resource fetches, yet **internal DTDs** can still be processed if `DtdProcessing.Parse` is chosen. DoS via internal expansion can still exist. Hence, when DTDs are unneeded, set **`Prohibit`** as the primary boundary.

### 11.2. ASP.NET XML Uploads

An ASP.NET endpoint accepting XML files also needs:
- Content length/stream size limit before parsing.
- Authentication and upload authorization.
- Schema, root/namespace, and field validation.
- Preventing paths/URIs inside XML from deciding file/network access.
- Avoiding logging entire XML payloads or exceptions containing private data.
- Request count and CPU/RAM processing quotas.

**Disabling DTDs is a parser policy, not an entire upload policy.**

## 12. Go `encoding/xml` and Other Parsers: Do Not Assume Identical APIs

Go provides the `encoding/xml` package for XML. It **does not provide DTD expansion mechanisms like full DTD-capable XML parsers**, and declarations such as `<!DOCTYPE ...>` can appear as directive tokens. If the contract requires **rejecting the presence of DOCTYPE**, do not merely infer safety from the parser not resolving external entities.

A strict design can read tokens, actively reject **directives outside the allowed grammar**, and process only the required XML tokens. Illustrative example:

```go
package securexml

import (
    "bytes"
    "encoding/xml"
    "errors"
    "io"
)

func ParseStrict(input []byte) error {
    if len(input) == 0 || len(input) > 200_000 {
        return errors.New("XML size outside policy")
    }

    decoder := xml.NewDecoder(bytes.NewReader(input))
    decoder.Strict = true

    for {
        tok, err := decoder.Token()
        if errors.Is(err, io.EOF) {
            return nil
        }
        if err != nil {
            return errors.New("Invalid XML")
        }
        switch tok.(type) {
        case xml.Directive:
            // Very narrow policy: reject all directives,
            // including DOCTYPE.
            return errors.New("XML directive forbidden")
        }
        // Enforce depth/element count/text limits and schema validation here.
    }
}
```

The snippet above illustrates only **a token-level directive-rejection policy**, not a complete XML schema validator. It must be tested against the actual parser with XML containing DOCTYPE, comments, and XML declarations. Rejecting **all directives** may be stricter than "prohibiting DTDs" and should be documented in the API contract. Some applications require processing instructions, namespaces, or attributes; rules must be clearly defined.

**Do not copy Java flags into Go** or assume every JavaScript/Node.js/PHP parser mirrors JAXP. Use the security APIs genuinely supported by the library/version and test them.

## 13. Other XML Layers: Schema, XSLT, XInclude, and Secondary Parsers

A system does not simply "parse XML once". XML may continue through:
- Schema validation (XSD).
- XSLT transformation.
- XML Signature/SAML processing.
- SOAP envelope/deserialization.
- XPath extraction.
- XML includes and template engines.
- Parsers inside import/export libraries or document processors.

If each step creates **a new parser with different defaults**, a document can pass initial checks only to be processed with broader privileges in a later step.

### 13.1. XML Schema (XSD) Is Not a DTD, Yet Has External Access

XML Schema often uses `xs:include` or `xs:import` references. These are **not DOCTYPE**, so disabling DTDs on the XML input **does not automatically restrict all external schema lookups**.

If schemas are server-managed, use a **trusted XSD whose dependencies have been verified**, rather than fetching schemas from `xsi:schemaLocation` specified by external XML.

Java JAXP example:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.transform.stream.StreamSource;
import java.io.File;

SchemaFactory schemaFactory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);
schemaFactory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

// Schema must reside at a fixed path managed by trusted deployment.
// If the schema needs include/import, design an explicit allowlist resolver.
Schema schema = schemaFactory.newSchema(
    new StreamSource(new File("/srv/app/schemas/ticket.xsd"))
);
```

When using a `Validator` or validation API at another step, inspect the relevant properties and resource resolvers. This configuration may block valid XSD includes/imports if they require external resources; solve that with **trusted schema packaging/an allowlist resolver**, not by opening the entire network.

### 13.2. XSLT: A Stylesheet Is a Document-Processing Program

An XSLT stylesheet may have capabilities to load documents, import/include stylesheets, or invoke extensions depending on the engine. Never allow users to supply arbitrary XSLT source and assume safety just because input XML prohibits DTDs.

Partial Java configuration example:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;

TransformerFactory transformerFactory =
    TransformerFactory.newInstance();
transformerFactory.setFeature(
    XMLConstants.FEATURE_SECURE_PROCESSING,
    true
);
transformerFactory.setAttribute(
    XMLConstants.ACCESS_EXTERNAL_DTD, ""
);
transformerFactory.setAttribute(
    XMLConstants.ACCESS_EXTERNAL_STYLESHEET, ""
);
```

Combine this with **server-controlled stylesheets**, extension restrictions, filesystem/network permissions, and tests. A provider might not support a property; never ignore errors and proceed to process untrusted input.

### 13.3. XInclude

**XInclude** is an XML inclusion mechanism separate from DTDs. If a parser/processing pipeline enables XInclude, documents can specify resources to merge via that mechanism. Therefore, in applications not needing includes, **disable XInclude** and check that downstream libraries do not process it under a different configuration.

### 13.4. XPath Injection Is a Separate Problem

An XML document without a DTD can still be queried using a badly constructed XPath expression:

```java
// DO NOT: build XPath source from user values via string concatenation.
String xpath = "//ticket[id='" + userInput + "']";
```

If input is interpolated into XPath syntax, **XPath injection** can still occur. Disabling DTDs protects only the **XML parser**; it does not replace XPath variable binding/selector allowlists and authorization.

### 13.5. XML Signatures and Signed Content

A digitally signed XML document is not automatically safe to parse arbitrarily. The system must also verify the trust chain, the exact signed components, algorithms/policies, and avoid node-selection ambiguities. Disabling DTDs does not replace **signature validation** or authorized data controls.

## 14. Prohibiting DTDs May Break Valid Documents: Designing Migration

Some legacy XML formats genuinely use DTDs to:
- Declare custom entities.
- Provide default attributes.
- Constrain element structures.
- Maintain compatibility with legacy workflows.

If an API previously accepted them, enabling **reject DOCTYPE** mode may cause legacy documents to be rejected. That is an **intentional protocol change**, not a reason to silently turn off the policy.

Appropriate handling steps:

1. **Inventory XML sources:** which partners send DOCTYPE, what declarations are needed, and do they depend on external DTDs?
2. **Assess necessity:** many modern systems can drop DTDs while retaining all necessary data fields.
3. **Migrate schemas:** adopt server-managed XSDs or appropriate JSON/schema contracts.
4. **Normalize input:** require partners to send XML without DTDs.
5. **Compatibility testing:** verify whether dropping DTDs alters default values or entity content.
6. **Distinguish client errors from security policy:** return a concise message such as `"DOCTYPE is not allowed"`.
7. **Set boundaries:** establish migration deadlines and telemetry on rejection rates.
8. **Create no bypasses:** never leave a "legacy" endpoint/worker secretly parsing the same input with default settings.
9. **Only when DTDs cannot be removed:** isolate a dedicated pipeline, allowlist local DTDs, use a resolver with no arbitrary network/file access, enforce limits and least privilege, and record a security exception.

**Never validate XML as "DTD-free" and then pass original XML containing a DTD to another consumer.** The final consumer must receive only the policy-compliant data.

### If DTD Support Is Unavoidable

An exception record must clearly state:
- Who may submit documents and which sources are authenticated?
- Which exact DTDs are permitted and where do they reside?
- Does the resolver read only packaged DTDs with integrity verification?
- Are users prohibited from declaring arbitrary external entities?
- Are entity expansion/CPU/RAM limits enforced?
- Does the parser run under dedicated OS/FS/network privilege levels?
- Who is responsible for testing, auditing, and retiring the exception?

**"I need DTDs" does not mean "I must allow fetching any URI inside a DTD".** Still, absent an explicit requirement, **prohibiting all DOCTYPEs** is far simpler and stronger.

## 15. Fail-Closed: Parser Configuration Errors Must Never Be Ignored

An anti-pattern in Java:

```java
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
} catch (Exception ignored) {
    // UNSAFE: continues parsing with an unconfigured provider.
}
```

If the runtime swaps providers or the feature URI is unsupported, that catch block causes the parser to **continue running under an undefined policy**. That is a fail-open pattern.

Proper principle pattern:

```java
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
} catch (javax.xml.parsers.ParserConfigurationException ex) {
    throw new IllegalStateException(
        "XML parser cannot enforce DTD policy",
        ex
    );
}
```

If the provider throws another exception type during configuration, the application must similarly respond by **not starting parsing**, logging the configuration failure, and alerting/remediating; never "retry with defaults".

### 15.1. Do Not Fall Back Between a Secure Parser and a Default Parser

Broken logic example:

```text
Try SecureParser
  -> if parse error or unsupported feature
  -> retry with DefaultParser
```

When the secure parser rejects a document containing DOCTYPE, falling back can inadvertently **accept that very invalid input**. Configuration errors or rejected data must be returned explicitly.

### 15.2. Do Not Check Only One Flag in One Place

An application may use DOM in endpoint A, SAX in an import job, StAX in a SOAP adapter, and `lxml` in a Python worker. Every XML read point is a **separate security boundary**. Centralize policies in shared helpers/factories per runtime and test actual execution paths.

## 16. Resource Limits Even When DTDs Are Disabled

Rejecting DOCTYPE eliminates DTD-based entity expansion mechanisms, yet XML **without DTDs** can still be massive or complex:

- Millions of small elements.
- Unusually deeply nested structures.
- Extremely long text/attribute values.
- Excessive namespaces or attributes.
- Highly compressed uploads before decompression.
- Invalid fields triggering expensive business-logic processing.
- Handlers generating logs or DB writes for every element.
- High concurrency of parse requests exhausting workers.

### Required Budgets

| Resource | Limit Example | Why Needed |
| --- | --- | --- |
| Request body | Max bytes before parsing | Prevents giant input from exhausting RAM/network |
| Decompressed size | Byte ceiling after decompression | Mitigates decompression bombs |
| Document characters | Parser setting if supported | Bounds total processed characters |
| Element depth | Depth ceiling | Prevents recursion/stack exhaustion |
| Element count | Node/event ceiling | Limits DOM growth and handler work |
| Attributes/element | Schema-based ceiling | Prevents unbounded map processing |
| Text per field | Business-rule max length | Avoids holding huge strings |
| CPU/wall time | Timeout/worker quota | Stops runaway jobs |
| RAM | Memory limit/worker isolation | Prevents affecting the entire service |
| Concurrency | Jobs/requests per tenant | Resists floods |
| Output/logs | Byte limits and redaction | Reduces leakage and log amplification |

**Setting `MAX_XML_BYTES=200_000` in example code alone is insufficient** for every scenario. For input streams, enforce limits **while reading**, not only after buffering the entire body. For compressed uploads, cap both compressed and decompressed sizes.

### 16.1. Do Not Hand Paths from XML to OS/HTTP Clients

Even after safe parsing, XML can contain:

```xml
<report>
  <sourceUrl>https://example.com/file</sourceUrl>
  <filePath>report.txt</filePath>
</report>
```

These values remain **untrusted**. If the backend uses `sourceUrl` to fetch, an SSRF policy is required; if it uses `filePath` to open a file, path validation and authorization are required. Prohibiting DTDs only prevents **the parser from reading extra resources from DTDs**; it does not replace controls over operations that **application code** chooses to execute.

## 17. Separate DTD Protection from Input Validation and Output Encoding

A secure XML parser can return:

```xml
<ticket>
  <id>T-42</id>
  <description>&lt;b&gt;not markup&lt;/b&gt;</description>
</ticket>
```

When read as text, `description` becomes a string containing `<` and `>` characters. If the application later injects this string into HTML via `innerHTML`, it can create **HTML injection**. An XML parser without DTDs **does not automatically HTML-escape output**.

Similarly:
- Passing XML text into SQL requires **parameterized queries**, not string concatenation.
- Using XML values in XPath source requires **variable binding/allowlists**, not expression concatenation.
- Passing text into shell commands requires **argument lists**, not shell strings.
- Using XML values as template source requires anti-template-injection policies.
- Using URLs in XML for navigation/fetching requires URL scheme/host policies and authorization.
- Using XML content in LLM prompts must not turn it into trusted instructions.

**Defenses must be applied at each downstream sink.** Disabling DTDs secures the XML parsing boundary; it does not make parsed values safe for every interpreter.

## 18. Testing: "DTD Must Be Rejected", Not Just "No Outbound Network Request Observed"

A test that only verifies an external entity could not read a file can still miss that the parser **accepted an internal DTD**. For endpoints specifying no DTDs, the acceptance criterion should be:

> **Every document containing a DOCTYPE declaration is rejected before business processing**, regardless of whether the DOCTYPE has only an internal subset, an external subset, or declares no entities at all.

### 18.1. Test Dataset Requiring No Sensitive Resources

**Document A — Ordinary XML, must be accepted:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ticket><id>T-42</id><status>open</status></ticket>
```

**Document B — Simple internal DTD, must be rejected:**

```xml
<?xml version="1.0"?>
<!DOCTYPE ticket [
  <!ENTITY marker "CANARY_ONLY">
]>
<ticket><id>T-42</id><status>open</status></ticket>
```

**Document C — External DTD pointing to a dummy file, must be rejected:**

```xml
<?xml version="1.0"?>
<!DOCTYPE ticket SYSTEM "file:///tmp/xxe-canary.dtd">
<ticket><id>T-42</id><status>open</status></ticket>
```

**Document D — External entity requiring no real file, must be rejected:**

```xml
<?xml version="1.0"?>
<!DOCTYPE ticket [
  <!ENTITY sample SYSTEM "file:///tmp/xxe-canary.txt">
]>
<ticket><id>T-42</id><status>open</status></ticket>
```

**Document E — DOCTYPE without a subset, must also be rejected:**

```xml
<!DOCTYPE ticket>
<ticket><id>T-42</id><status>open</status></ticket>
```

These examples should only be run in an **authorized test environment**. There is no need to configure the parser to access sensitive files or perform real network fetches. With a DOCTYPE-rejection policy, all documents B through E must be rejected **even when the file in `SYSTEM` does not exist**.

### 18.2. Python `defusedxml` Unit Tests

```python
import pytest
from defusedxml.ElementTree import fromstring
from defusedxml.common import DTDForbidden

def secure_parse(xml: bytes):
    return fromstring(
        xml,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True,
    )

def test_normal_xml_parses():
    root = secure_parse(
        b"<ticket><id>T-42</id><status>open</status></ticket>"
    )
    assert root.tag == "ticket"

@pytest.mark.parametrize("xml", [
    b'<!DOCTYPE ticket><ticket/>',
    (
        b'<!DOCTYPE ticket [<!ENTITY marker "CANARY">]>'
        b'<ticket/>'
    ),
    (
        b'<!DOCTYPE ticket SYSTEM "file:///tmp/xxe-canary.dtd">'
        b'<ticket/>'
    ),
])
def test_doctype_is_rejected(xml):
    with pytest.raises(DTDForbidden):
        secure_parse(xml)

def test_predefined_xml_entities_still_work():
    root = secure_parse(b"<ticket>A &amp; B</ticket>")
    assert root.text == "A & B"
```

**Meaning:**
- Tests that normal XML is accepted.
- Tests that **DOCTYPE without entities**, internal DTDs, and external DTDs are all rejected.
- Tests that predefined `&amp;` still works; do not equate banning DTDs with banning XML escaping.
- No real file is needed to prove the parser rejects DOCTYPE.

In production, if a parser raises a different parse error subtype than `DTDForbidden` across versions or adapters, test the **exact rejection contract** and internal error logging rather than relying solely on exception message text.

### 18.3. Java DOM JUnit Tests

For `SecureDomXml.parse` in Section 6:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SecureDomXmlTest {
    @Test
    void acceptsOrdinaryXml() throws Exception {
        String xml =
            "<ticket><id>T-42</id><status>open</status></ticket>";
        assertEquals(
            "ticket",
            SecureDomXml.parse(xml).getDocumentElement().getTagName()
        );
    }

    @Test
    void rejectsDoctypeWithoutExternalEntity() {
        String xml = "<!DOCTYPE ticket><ticket/>";
        assertThrows(
            Exception.class,
            () -> SecureDomXml.parse(xml)
        );
    }

    @Test
    void rejectsInternalEntityDeclaration() {
        String xml =
            "<!DOCTYPE ticket [<!ENTITY m 'CANARY'>]><ticket>&m;</ticket>";
        assertThrows(
            Exception.class,
            () -> SecureDomXml.parse(xml)
        );
    }

    @Test
    void rejectsExternalDtdReference() {
        String xml =
            "<!DOCTYPE ticket SYSTEM 'file:///tmp/xxe-canary.dtd'>"
            + "<ticket/>";
        assertThrows(
            Exception.class,
            () -> SecureDomXml.parse(xml)
        );
    }
}
```

In this lesson, `assertThrows(Exception.class, ...)` illustrates a broad acceptance criterion. Production test suites should assert **the specific parser-appropriate error type** and ensure a generic configuration error is not mistaken for "DTD was blocked". In particular, include a **positive test** running against the real provider to verify the parser is not "completely broken" due to misconfiguration.

### 18.4. Negative Test for External Resources Using a Canary File

If you need to prove zero external resource access:
1. Create a temporary canary file containing dummy data.
2. Create a test XML containing an external DTD/entity pointing to that file.
3. Invoke the parser in an isolated test environment with no real credentials.
4. Confirm input is rejected and no canary data appears in outputs/logs.
5. Clean up test files and artifacts afterward.

With a **reject DOCTYPE** policy, the file does not actually need to exist to test the input condition. Canary tests are mainly useful when evaluating a parser with multiple resource-loading paths or verifying defense-in-depth layers.

## 19. Comprehensive Test Matrix

| Scenario | Boundary to Test | Expectation |
| --- | --- | --- |
| XML without DOCTYPE | XML parser | Parses successfully if schema is valid |
| `<!DOCTYPE ticket>` | Reject DTD | Rejected |
| Internal DTD with simple entity | Reject DTD | Rejected, not expanded |
| DOCTYPE external subset | Reject DTD | Rejected |
| External general entity | File/network XXE | Rejected prior to resolution |
| External parameter entity | XXE inside DTD | Rejected |
| XML containing `&amp;` | Predefined XML entity | Works normally |
| XML containing numeric reference | Character reference | Works per standard XML |
| Very deep XML without DTD | Resource quota | Bounded |
| XML with many attributes/nodes | Parser/business budget | Bounded |
| Compressed upload with large decompression | Decode boundary | Rejected by quota |
| Parser does not support feature | Secure configuration | Fail-closed, no fallback |
| Secure DOM, worker uses different parser | Consistency | Worker also rejects DTD |
| XSD from external `schemaLocation` | Schema resolution | Not fetched arbitrarily |
| XSLT with external document lookup | Transform boundary | No access outside policy |
| XInclude in pipeline | Include mechanism | Disabled if unneeded |
| Value from XML entering HTML | Output XSS | Encoded per HTML context |
| Value from XML entering SQL | SQL injection | Prepared statement |
| Value from XML entering XPath | XPath injection | Variable binding/selector allowlist |
| XML from DB/queue re-parsed | Second-order XML handling | Same parser policy |
| User A sends XML containing B's ID | Authorization | B's resource is not processed |
| Parse error outputs internal file info | Information leakage | Generic error returned, minimal logging |
| JDK/parser version upgrade | Regression | Re-run policy tests |
| Parser debug/tracing enabled | Logging hygiene | Avoid recording unnecessary XML/secrets |
| Network disabled | Defense in depth | No outbound requests even if misconfigured |

### 19.1. Fuzz/Property-Based Tests

Alongside targeted tests, generate XML documents with:
- Valid/invalid prologs and XML declarations.
- Namespaces, comments, and processing instructions.
- DOCTYPE variants with internal/external subsets.
- Many attributes and nested elements.
- UTF-8 data and other XML encodings supported by the API.
- Character references and text containing special XML characters.
- Structures near depth/length limits.
- Duplicate fields, missing fields, or out-of-order schema elements.
- Truncated XML, mismatched tags, or unknown namespaces.

Invariant to prove: **documents containing DOCTYPE are always rejected; ordinary documents are processed only when satisfying schema, authorization, and resource budgets**. Fuzz in an isolated environment, never against real data or critical infrastructure.

## 20. Logging and Error Handling: Do Not Create New Leaks

An XML parser can raise exceptions containing:
- Declared external DTD URIs.
- Filenames or system identifiers.
- Excerpts of content near the error location.
- Line/column positions and parser details.
- Application stack traces.

If the application returns raw exceptions to the client or writes raw XML to logs, internal data can leak or cause log amplification. Appropriate approach:

```python
try:
    ticket_id, status = parse_untrusted_ticket(raw_xml)
except ValueError:
    logger.warning(
        "Rejected XML payload: request_id=%s, bytes=%d",
        safe_request_id,
        len(raw_xml),
    )
    raise InvalidRequest("XML document is not accepted")
```

`InvalidRequest` is an illustrative business exception. In practice:
- Do not log full XML, DOCTYPE payloads, or private data.
- Log event codes, server-generated/validated request IDs, total bytes, and parser policy reason.
- Do not return filesystem paths or internal service details.
- Distinguish bad user input, missing permissions, and parser configuration errors in monitoring.
- Ensure logging behavior does not create another template/HTML/SQL injection sink.

## 21. Real-World Scenario: Partner Order XML Import

An application receives order XML:

```xml
<?xml version="1.0"?>
<order>
  <orderId>O-420</orderId>
  <tenantId>tenant-17</tenantId>
  <total>120000</total>
</order>
```

Partners send files over HTTPS or a message queue. The backend parses the XML and updates orders.

### 21.1. Error-Prone Design

```java
DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
DocumentBuilder parser = f.newDocumentBuilder();

// RISK: no explicit DOCTYPE/DTD configuration.
Document doc = parser.parse(inputStream);
```

Issues:
- Parser policy depends on provider/defaults.
- External data may contain DOCTYPE/DTD unneeded by business logic.
- Process running with DB/FS/network privileges offers a large impact surface if XXE exists.
- Another import path may use SAX/StAX with inconsistent settings.
- `tenantId` inside the XML may be treated as proof of permission, when it is merely partner-submitted data.

### 21.2. Recommended Design

1. **Partner authentication:** mTLS, request signatures, or properly implemented authentication, plus request rate limits.
2. **Permission checks:** which partner is authorized to import for which tenant; never trust self-declared `tenantId`.
3. **Input limits:** bytes before parsing, file count, decompressed size.
4. **Parser policy:** use a secure factory that enforces rejecting DOCTYPE; no fallback.
5. **Schema validation:** trusted local XSD, never fetching resources from external `schemaLocation`.
6. **Semantic validation:** `orderId`, `total`, currency, field cardinality, and data integrity per contract.
7. **Data authorization:** partner-to-tenant mapping and create/update order permissions.
8. **Persistence:** prepared statements or ORM parameterization; never concatenate SQL from XML values.
9. **Output:** return generic error codes; log minimal metadata without full XML.
10. **Deployment:** least-privilege process, minimal network egress, timeout/CPU/RAM quotas.
11. **Consistency:** all workers/retries/batch imports use the same parser security policy.
12. **Testing:** internal DTD, external entity, XSD includes, malformed XML, unauthorized tenant data, and oversized payloads.

### 21.3. Questions to Answer During Review

- Why do orders not require DTDs? If a partner still sends DTDs, how should the protocol change be handled?
- Why is disabling external entities while allowing internal DTDs insufficient here?
- If a provider does not support `disallow-doctype-decl`, what should the system do?
- Why is `setExpandEntityReferences(false)` not proof against XXE?
- If the XSD validator fetches imports over the network, does disabling DTDs on the DOM parser protect against it?
- If XML contains `tenantId=tenant-b`, where should import authorization be determined?
- Why can logging raw parser exceptions or full XML cause information disclosure?
- If XML is parsed safely but `notes` is inserted into HTML, what defense is still required?
- If the application passes the DOM to an XSLT library, what additional resource accesses must be reviewed?
- Which test proves **DOCTYPE rejection**, rather than merely failing to read a canary file?

## 22. Code Review Checklist: Disable DTD

When reviewing any untrusted XML processing path:

1. **What is the XML source?** HTTP, SOAP, upload, queue, file, DB, webhook, partner document?
2. **Does business logic truly need DOCTYPE/DTD?** If not, the contract must forbid it.
3. **Which exact parser and version/provider?** DOM/SAX/StAX/lxml/XmlReader/other?
4. **Is DOCTYPE genuinely rejected?** Tested with an internal DTD containing no external URIs?
5. **Are external general/parameter entities and external DTD loading** appropriately disabled?
6. **Can the resolver** open files, network connections, catalogs, or URIs outside an allowlist?
7. **If a security flag is unsupported**, does the application fail closed or silently ignore it?
8. **Is there a parser fallback or retry** using default settings?
9. **Are there XInclude, XSD import/include, or XSLT `document()`/stylesheet loads** requiring separate policies?
10. **Is XML from one parser re-parsed** in a worker, transformation, schema validation, or framework adapter?
11. **Are input size/decompression, depth, nodes, attributes, text, CPU/RAM/time** bounded?
12. **Does the process/worker** have least-privilege file/network/secret access?
13. **Are XML values** schema/semantically validated before business actions?
14. **Does authorization** verify principal/tenant/action/resource instead of trusting XML fields?
15. **Do errors/logs/tracing** avoid raw XML, file paths, and secrets?
16. **Does XML output** flow into HTML/SQL/XPath/shell/template/LLM sinks?
17. **Are there positive tests** verifying valid XML without DTDs parses?
18. **Are there negative tests** with empty DOCTYPE, internal DTD, external subset, and external entity?
19. **Are dependencies audited and regression tests run** when upgrading XML engines?
20. **Are migration/exception records documented** when legacy partners must use DTDs?

**Do not mark "XXE fixed" just because one test request failed to read an external file.** What must be proven on endpoints not using DTDs is that **any DOCTYPE is rejected**, and every downstream XML path enforces the same policy.

## 23. Summary

**Disable DTD** is a priority defense when an application processes untrusted XML **without needing Document Type Definitions**. Rejecting `<!DOCTYPE ...>` eliminates a document's ability to use internal or external DTDs during parsing, thereby preventing many XXE and entity expansion DoS vectors.

Distinguish **reject DOCTYPE** from **disable external entities**, **no-network**, and **entity expansion limits**. The latter options provide supplementary defensive value but do not equate to banning all DTDs. Across ecosystems, select APIs that genuinely enforce that boundary: such as **Java DOM/SAX `disallow-doctype-decl`**, **Python `defusedxml` with `forbid_dtd=True`**, **.NET `DtdProcessing.Prohibit`**; for StAX and other parsers, verify provider policies and **test rejection behavior**.

Finally, **a secure XML parser does not automatically make XML data trustworthy**. Authorization, schema/semantic validation, CPU/RAM/byte limits, XSD/XSLT/XInclude policies, and output encoding at downstream sinks remain essential.

The key review question: **"If a client sends any XML containing a DOCTYPE, will the entire pipeline reject that document before opening resources or running business logic — and have we verified that on the exact deployed parser/version?"**
