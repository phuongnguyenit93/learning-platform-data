# Billion Laughs: Preventing Resource-Exhausting XML Entity Expansion

XML is used in SOAP, SAML, RSS/Atom, SVG, configuration files, office documents, and many integration systems. Beyond tags, attributes, and text, XML can also support **Document Type Definitions (DTDs)** and **entities**. In certain operating modes, parsers replace entity references with the content defined by those entities before the application receives a DOM tree or XML events.

**Billion laughs** is the common name for an **XML entity expansion denial-of-service** attack: a relatively small XML input describes multiple layers of mutually referencing entities, causing the amount of expanded data to grow exponentially. The parser can exhaust CPU, RAM, time, and worker capacity even though the initial HTTP request is tiny and no shell command is executed.

This lesson belongs to the **XML and XXE** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. Within injection prevention, Billion laughs demonstrates how untrusted data can control **the work performed by a syntax interpreter**. It relates to XML External Entity (XXE), yet **internal entity expansion** must be distinguished from **external entity resolution**: many Billion laughs cases require no network or file access.

> **Central principle:** If business logic does not require DTDs, **reject DOCTYPE/DTD directly at the XML parser**. Simultaneously disable external entity resolution, cap XML size and complexity, enforce resource quotas, and test using small fixtures. There is no need to construct an actual "bomb" to verify a safe configuration.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain DOCTYPE, DTD, internal general entities, external entities, parameter entities, and entity expansion.
- Describe how entity layers create exponential growth and distinguish input size from post-expansion size.
- Differentiate Billion laughs, quadratic blowup, XXE file disclosure/SSRF, deeply nested XML, oversized documents, and archive bombs.
- Understand why **blocking networking, small `Content-Length`, or streaming parsers** are insufficient to prevent entity expansion DoS.
- Configure parsers safely for Java/JAXP, Python/`defusedxml`, and .NET; recognize limitations of `lxml`/SAX/StAX configurations.
- Separate policies for **DTD prohibition**, **external resource denial**, and **entity expansion/resource limits**.
- Design an XML processing pipeline with a source-to-parser trust boundary, quotas, and fail-closed error handling.
- Write test oracles and regression tests using small XML payloads that do not exhaust real systems.
- Audit SOAP/SAML, SVG, XML inside ZIP/OOXML, XSLT, and XPath so indirect parsers are not overlooked.
- Build a test matrix, deployment checklist, and monitoring metrics for XML parsing.

## 2. What Are XML Entities and DTDs?

XML includes several predefined entities, such as:

~~~xml
<message>Minh &amp; Lan</message>
~~~

The parser decodes **&amp;** into the **&** character. This is standard XML syntax, not evidence of a vulnerability.

XML can also declare document-defined entities inside a DTD:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE greeting [
  <!ENTITY displayName "Minh">
]>
<greeting>Hello &displayName;!</greeting>
~~~

If the parser allows DTDs and general entity expansion, the text value can become **Hello Minh!**.

| Component | Meaning |
| --- | --- |
| **DOCTYPE** | Document type declaration, which may contain a DTD |
| **DTD** | Set of XML structure, entity, and related rule declarations |
| **Internal subset** | DTD declarations placed directly inside the XML |
| **External subset** | DTD portion referenced from an external resource |
| **General entity** | Entity referenced in XML content via `&name;` syntax |
| **Parameter entity** | Entity used within DTDs via `%name;` syntax |
| **Entity expansion** | Replacing a reference with entity content per parser semantics |
| **External entity resolution** | Accessing an external resource to retrieve entity or DTD content |

### 2.1. Internal Entities vs. External Entities

An **internal entity** has its content directly inside the document, for example:

~~~xml
<!ENTITY statusLabel "Processed">
~~~

An **external entity** contains a reference to another resource. Depending on configuration, the parser may attempt to read a file or URL; thus enabling the resolver can lead to file disclosure, SSRF, or blocking I/O.

Risk paths:

- **Internal entity expansion**: the parser evaluates nested references, multiplying character counts or processing steps.
- **External entity resolution**: the parser performs unnecessary file/network access.
- **External DTD**: an external source can supply entity declarations and additional rules.
- **Parameter entity**: the DTD parser can evaluate a separate layer of entity references within DTD context.

Crucial point: **no external entity is required to perform a Billion laughs attack based on internal entities**. Consequently, disabling networking does not substitute for rejecting DTDs.

### 2.2. Predefined Entities vs. Self-Declared Entities

XML predefined entities include **&amp;**, **&lt;**, **&gt;**, **&quot;**, and **&apos;**. A parser can allow them while still rejecting **DOCTYPE**. You do not need to break basic XML text decoding to prevent Billion laughs.

A typical policy for business XML APIs is:

~~~text
Allow:
  Elements and attributes per schema
  Unicode text
  XML predefined entity escaping
  Namespaces required by contract

Reject:
  Input DOCTYPE/DTD
  Input custom entity declarations
  External DTD/entity resolution
  Unnecessary XInclude/remote resource loading
~~~

If a special business case truly requires DTDs, use a dedicated policy (Section 13) rather than relaxing the global default parser for every XML source.

## 3. The Billion Laughs Amplification Model

To understand the mechanism safely, use a **very small** XML snippet with two entity levels that causes no overload:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE greeting [
  <!ENTITY a "ha">
  <!ENTITY b "&a;&a;&a;">
  <!ENTITY c "&b;&b;&b;">
]>
<greeting>&c;</greeting>
~~~

If the parser accepts DTDs:

- Entity **a** equals **ha**, 2 ASCII characters long.
- Entity **b** contains three copies of **a**, 6 characters long.
- Entity **c** contains three copies of **b**, 18 characters long.
- The content contains nine copies of **ha**.

This is a **small-scale educational fixture**, not a destructive payload.

### 3.1. Growth Formula

Let:

- **L0**: character length of the base entity content;
- **b**: number of references to the previous layer's entity at each layer;
- **k**: number of amplification layers.

In the simple model:

\[
L_k = L_0 \times b^k
\]

With **L0 = 2**, **b = 3**, and **k = 2**, we obtain:

\[
L_2 = 2 \times 3^2 = 18
\]

To see where the name **Billion laughs** comes from, consider the theoretical calculation: a two-character base string and a branching factor of ten across nine layers can represent **2 × 10^9 ASCII characters**. There is no need to generate giant XML for testing; modern parsers may reject early via entity limits, and actual CPU/RAM usage depends on the implementation.

### 3.2. Why Is the Initial Input So Small?

Each entity definition contains short **reference syntax**, without pre-copying all text from lower layers. When the parser performs multi-layer substitution, the small number of declared references represents a massive amount of work.

~~~text
Original XML: a few lines of DTD
       |
       v
Parse and read entity definitions
       |
       v
Replace references with entity content
       |
       v
Content and operation counts multiply across layers
       |
       v
CPU, RAM, or time exceeds budget
~~~

**`Content-Length` or pre-parse file size does not represent post-expansion character count.** A tiny request can still trigger immense work.

### 3.3. Memory Usage Can Exceed Post-Expansion Character Count

Parsers can allocate:

- Intermediate strings and copies;
- DOM nodes;
- Encoding conversion buffers;
- Entity tables/caches;
- Validation structures;
- Downstream artifacts (JSON, indexes, reports, database objects).

Therefore, **1 MB of expanded text** cannot be assumed to consume exactly **1 MB of RAM**. Resource behavior depends on the DOM/SAX/StAX parser, runtime, encoding, allocator, garbage collector, and application.

Conversely, a streaming parser may not retain an entire DOM tree yet still burn CPU expanding millions of references or pushing huge output to callbacks.

## 4. Comparing XML DoS and XXE Variants

| Variant | Amplification or Abuse Source | Consequence |
| --- | --- | --- |
| **Billion laughs** | Multi-layer nested internal entities | CPU/memory/time DoS |
| **Quadratic entity expansion** | One long entity referenced many times | Huge expanded text |
| **XXE file disclosure** | External entity reads local file | Data exposure |
| **XXE SSRF** | External entity fetches remote resource | Unauthorized network requests |
| **Deeply nested XML** | Deeply nested tags | Stack/CPU/memory exhaustion |
| **Oversized XML** | Huge raw document | CPU/RAM/network DoS |
| **Large attributes/text** | Huge attribute or text node | Memory pressure |
| **XML Schema/XSLT cost** | Complex validation/transformation | CPU/I/O/memory exhaustion |
| **XPath/XQuery complexity** | Complex XML queries | High CPU/memory usage |
| **ZIP/OOXML amplification** | Small archive decompresses huge then parses XML | Multi-stage resource exhaustion |

### 4.1. Quadratic Blowup Does Not Require Many Layers

Suppose an entity has length **L** and is referenced **N** times. A simple model of expanded text:

\[
L_{\mathrm{expanded}} \approx N \times L
\]

Some parsers enforce a depth limit while allowing a long entity to be repeated many times. Risk remains in that case. **A depth limit alone does not substitute for total expanded size and replacement count limits.**

### 4.2. XXE and Billion Laughs Are Both Related and Distinct

Their commonality is the **XML parser's DTD/entity surface**.

Their differences:

- Typical Billion laughs requires no network or external files.
- XXE can read files, call internal networks, fetch metadata, or load resources.
- Prohibiting DTDs when unneeded blocks a large swath of both.
- Under DTD exceptions, **external access** and **internal expansion resource budgets** must be controlled independently.

Never disable only `external-general-entities` and declare safety against Billion laughs.

## 5. Trust Boundary: XML Entering the Parser

~~~mermaid
flowchart TD
    A["XML from API, SOAP/SAML,<br/>partner, upload, queue, ZIP"] --> B["Check permissions, type,<br/>byte limit, and rate"]
    B --> C{"Are DTDs needed?"}
    C -->|"No"| D["Parser rejects DOCTYPE,<br/>external entities/DTDs"]
    C -->|"Approved exception"| E["Trusted catalog +<br/>entity expansion quotas"]
    D --> F["XML parsed within CPU/RAM/<br/>time/depth limits"]
    E --> F
    F --> G["Schema validation and<br/>business authorization"]
    G --> H["Output / DB / downstream<br/>with quotas and escaping"]
    F --> I{"Parse error or quota exceeded?"}
    I -->|"Yes"| J["Reject and fail closed;<br/>no weak-parser fallback"]
~~~

XML inputs may not enter solely through a direct application endpoint. Places to inventory:

- SOAP requests/responses and integration gateways;
- SAML assertions/metadata;
- SVG uploads or image conversion;
- RSS/Atom imports;
- Document imports (DOCX/XLSX/PPTX/EPUB, XML in archives);
- XML configurations from partner systems;
- XSLT, XPath, schema validation;
- Background jobs, message queues, ETL;
- Hidden XML-processing dependencies inside other APIs.

**Secure parser design must cover every place XML is re-parsed.** If the primary service uses a safe parser but a secondary library takes raw bytes and parses again, the first configuration does not protect the remaining path.

## 6. Prioritize Prohibiting DOCTYPE/DTD When Unneeded

For most APIs accepting XML solely to transport data, custom entity declarations are unnecessary. Proper choices:

1. Select a parser supporting **disallow DOCTYPE declaration** or **forbid DTD**.
2. Disable external general and parameter entities.
3. Prohibit external DTD/schema resolution when unneeded.
4. Disable XInclude or related external resource loading.
5. Enforce input/expanded size, depth, and CPU/memory/time quotas.
6. Test with XML containing a small DTD.
7. Fail closed if a protective configuration feature is unsupported.

### 6.1. Do Not Rely on Regex to Block DOCTYPE

A pre-check searching for literal text:

~~~text
<!DOCTYPE
~~~

is not a substitute for parser-level configuration. XML data has different encodings, declaration forms, and decode pipelines. Hand-written regex cannot model full DTD and XML parser semantics.

If the policy **prohibits all DOCTYPEs**, configure the parser to reject immediately upon recognizing that syntax. Pre-checks can act as secondary optimizations, not primary barriers.

### 6.2. Prohibiting DTDs Does Not Mean Prohibiting Standard XML Entities

XML containing:

~~~xml
<customer>Minh &amp; Lan</customer>
~~~

can still be accepted. **&amp;** is an XML predefined entity; it requires no client-supplied DTD.

Tests should assert both: **ordinary valid XML still works**, while **DOCTYPE with a small custom entity is rejected**.

### 6.3. Unsupported Features Must Cause a Configuration Error

If code enables a parser security feature and the provider throws or reports unsupported, do not swallow the exception and parse with defaults.

~~~text
Parser hardening unsupported
    -> fail deployment/startup or fail request
    -> record server-side reason code
    -> never parse untrusted XML with weaker config
~~~

The goal is to **fail closed**, not turn security settings into unverified best-effort hints.

## 7. Supplementary Resource Budgets

| Guardrail | Mitigated Risk | Limitation of Mechanism |
| --- | --- | --- |
| **Input byte limit** | Oversized raw XML | Does not measure expanded text |
| **Entity replacement count** | Excessive entity substitutions | Does not replace size limits |
| **Total expanded entity size** | Huge post-expansion text | Depends on parser implementation |
| **Max entity depth** | Deeply nested entity references | Does not stop single-level quadratic expansion |
| **Total document chars** | Massive XML text | API-dependent |
| **Element depth/node count** | Deep XML nesting/huge DOM | Distinct from entity limits |
| **Attribute count/value size** | Attribute explosion | Does not replace DTD prohibition |
| **Wall-clock timeout** | Slow-parsing worker | May not preempt native parser |
| **CPU/memory quota** | Worker resource exhaustion | Reduces blast radius; does not fix input trust |
| **Queue/concurrency limits** | Burst request floods | Does not replace per-request limits |
| **Decompressed bytes/file count** | Archive bomb before XML | Does not replace parser security |
| **Output size limit** | Downstream generating huge output | Does not stop parser from already spending cost |

### 7.1. Distinguish Three Layers: Input, Expanded, and Runtime

~~~text
Raw request bytes:      within HTTP body limit
Expanded entity text:   can be far larger if DTD is enabled
Runtime memory/CPU:     depends on representation and parser
~~~

A 12 KiB request easily fits under a 64 KiB body limit yet can generate huge expanded text in an unbounded parser. Conversely, even with DTDs forbidden, XML with hundreds of thousands of elements can exhaust DOM memory. Hence **multiple simultaneous limits** are needed.

### 7.2. Timeouts Do Not Guarantee the Parser Stops

An HTTP gateway returning a timeout may simply stop **waiting for a result**, while the backend worker keeps parsing XML. A CPU-bound task may not check cancellation or stop when the caller disconnects.

Infrastructure handling high-risk untrusted XML should:

- Enforce parser limits first;
- Run inside dedicated worker processes/quotas;
- Enforce CPU/memory/process-count limits;
- Enforce overall deadlines and cleanup;
- Enforce queue and concurrency limits;
- Monitor lingering jobs and worker liveness.

Never use timeouts as an excuse to leave DTDs freely enabled.

## 8. Java/JAXP: DOM Parser Rejecting DTDs

Java has multiple XML APIs: **DOM**, **SAX**, **StAX**, **`SchemaFactory`**, **`TransformerFactory`**, XPath, and framework wrappers. They do not share all settings automatically.

DOM/JAXP example for APIs **not needing DTDs**:

~~~java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class SafeXmlDom {
    private static final int MAX_XML_BYTES = 128 * 1024;

    public static Document parse(byte[] xmlBytes) throws Exception {
        if (xmlBytes == null ||
            xmlBytes.length == 0 ||
            xmlBytes.length > MAX_XML_BYTES) {
            throw new IllegalArgumentException("Invalid XML size");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setValidating(false);
        factory.setXIncludeAware(false);

        // Most important policy when DTDs are unnecessary.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );

        // Additional defense against external entity resolution.
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );

        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        // Do not treat this option as the primary barrier.
        factory.setExpandEntityReferences(false);

        DocumentBuilder builder = factory.newDocumentBuilder();

        return builder.parse(
            new ByteArrayInputStream(xmlBytes)
        );
    }
}
~~~

### 8.1. What Does Each Flag Address?

**`disallow-doctype-decl`**: instructs the parser to reject DOCTYPE. When effective, internal subsets containing entity definitions are refused, directly blocking DTD-based Billion laughs for this use case.

**`external-general-entities`** and **`external-parameter-entities`**: control certain external entity read paths. They **do not substitute** for `disallow-doctype-decl` against internal entities.

**`ACCESS_EXTERNAL_DTD/SCHEMA`**: restricts the parser from accessing external DTDs/schemas per the JAXP API.

**`FEATURE_SECURE_PROCESSING`**: requests secure processing mode per the parser provider, which may bound resources. Never assume enabling this single flag suffices across every JDK/provider and XML API.

**`setExpandEntityReferences(false)`**: relates to how DOM represents entity references; implementations vary. Do not treat it as standalone proof the parser blocks expansion.

### 8.2. Handling Different Providers

Feature names can depend on the parser implementation. A provider may not support a needed feature or may behave differently in older versions.

Security integration tests must verify **actual behavior**, not just that calling `setFeature` threw no error:

- XML without DOCTYPE: accepted;
- XML with a small DOCTYPE: rejected;
- External entity: not resolved;
- Unsupported parser feature: fails closed;
- JDK/library upgrade: re-test.

In production, separate parser **configuration errors** from **invalid XML input** so operations never accidentally fall back to a weaker config.

### 8.3. Java Parser Security Does Not Replace Business Validation

A successfully parsed document still needs:

- XML schema/structure validation;
- Field types, ranges, sizes;
- Authentication and authorization;
- Tenant/owner checks;
- Contextual output encoding if content flows to HTML, SQL, or shell.

Preventing Billion laughs does not solve other injection classes.

## 9. Java SAX, StAX, XSLT, and XML Schema

### 9.1. SAX Parser

SAX emits events instead of building a full DOM. It can use less RAM for large documents, yet still requires prohibiting DOCTYPE and external entity resolution per provider when business logic does not use DTDs.

Do not configure a DOM factory and assume a library using SAX elsewhere is protected. Test with the same small fixture against the **actual parser used by the dependency**.

### 9.2. StAX `XMLInputFactory`

Baseline StAX configuration example:

~~~java
import javax.xml.stream.XMLInputFactory;

XMLInputFactory factory = XMLInputFactory.newFactory();

factory.setProperty(
    XMLInputFactory.SUPPORT_DTD, false
);
factory.setProperty(
    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false
);
~~~

Property support and behavior can vary by implementation. Check relevant external access policies and verify whether the parser rejects DTDs per contract or merely ignores DTDs. Never swallow provider errors.

### 9.3. XSLT and Schema Validation

When using **`TransformerFactory`** or **`SchemaFactory`**, parsers/transformers can have separate paths for reading stylesheets, schemas, or external DTDs.

Therefore:

- Configure external DTD/stylesheet/schema access on the exact factory;
- Never let user-supplied URLs pick arbitrary stylesheet or schema sources;
- Never enable extension functions or over-privileged resource resolvers;
- Limit transform CPU, memory, output, and recursion;
- Test indirect paths, not only the first parse API.

**A safe DOM parser does not automatically secure separate XSLT/XPath engines or schema validators.**

## 10. Python: `defusedxml` for Untrusted XML

Python offers several XML APIs. For untrusted XML sources where business logic does not need DTDs, **`defusedxml`** provides options reducing DTD/entity/external reference risks.

Example:

~~~python
from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

MAX_XML_BYTES = 128 * 1024

def parse_untrusted_xml(data: bytes):
    if not isinstance(data, bytes):
        raise ValueError("XML must be bytes")
    if len(data) == 0 or len(data) > MAX_XML_BYTES:
        raise ValueError("Invalid XML size")

    try:
        return fromstring(
            data,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (DefusedXmlException, ParseError) as exc:
        raise ValueError("XML rejected by parser policy") from exc
~~~

### 10.1. Meaning of Settings

- **`forbid_dtd=True`**: rejects DTDs when unneeded by the API.
- **`forbid_entities=True`**: rejects entity declarations/references controlled under this option.
- **`forbid_external=True`**: restricts external entity access.

These flags partially overlap to **fail closed**, and should be verified against your exact `defusedxml` version.

### 10.2. `defusedxml` Does Not Solve Oversized XML by Itself

A document without DTDs containing huge numbers of elements or long text can still consume CPU/RAM. Systems need input byte caps, DOM size/depth limits, resource quotas, and concurrency limits.

Do not equate "already using `defusedxml`" with "safe to accept unbounded XML".

### 10.3. If Using `lxml`

Example configuration reducing surface area:

~~~python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
)

root = etree.fromstring(xml_bytes, parser=parser)
~~~

**Warning:** This does not equal a policy **forbidding all DOCTYPEs**. **`no_network=True`** does not block all file access; **`resolve_entities=False`** and **`load_dtd=False`** have specific semantics that must be tested. If the contract mandates rejecting DTDs, choose an API with verified `forbid_dtd` behavior or explicit parser-level controls prior to passing XML downstream.

When using `lxml` with XSLT, XInclude, or external resolvers, review each API individually. Never rely on one parser setting to protect all components.

## 11. .NET `XmlReaderSettings`: `DtdProcessing.Prohibit`

In .NET, create a reader configured to reject DTDs:

~~~csharp
using System;
using System.IO;
using System.Xml;
using System.Xml.Linq;

public static class SafeXml
{
    private const int MaxXmlBytes = 128 * 1024;

    public static XDocument Parse(byte[] xmlBytes)
    {
        if (xmlBytes == null ||
            xmlBytes.Length == 0 ||
            xmlBytes.Length > MaxXmlBytes)
        {
            throw new ArgumentException("Invalid XML size");
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = MaxXmlBytes,
            MaxCharactersFromEntities = 1024
        };

        using var stream = new MemoryStream(xmlBytes);
        using var reader = XmlReader.Create(stream, settings);

        return XDocument.Load(reader, LoadOptions.None);
    }
}
~~~

### 11.1. Interpreting the Limits

- **`DtdProcessing.Prohibit`**: rejects DTDs.
- **`XmlResolver = null`**: provides no resolver to read external resources through that mechanism.
- **`MaxCharactersInDocument`**: limits characters in the document per `XmlReader` semantics.
- **`MaxCharactersFromEntities`**: supplementary limit if entity expansion were allowed in another context.

Numbers are illustrative for a small endpoint. Avoid setting limits to **0** if the property in your .NET version treats 0 as **unlimited**. Verify your exact .NET version and API during implementation.

### 11.2. One Safe `XmlReader` Does Not Replace All XML APIs

If code has multiple call paths via **`XmlDocument.Load`**, **`XDocument.Parse`**, serializers, XML schema validators, XSLT, or third-party libraries, review each path. Never assume every factory shares `XmlReaderSettings`.

## 12. Why Are Streaming Parsers Not Immune?

**SAX** and **StAX** process events or data streams, often advantageous for large XML. Yet streaming does not inherently prevent:

- Internal entity expansion;
- Excessive callbacks or character counts;
- High parser CPU usage;
- Callbacks allocating unbounded objects;
- External DTD/entity resource loading;
- Unbounded output transformations.

A secure streaming parser still requires a DTD policy, expansion limits, input budgets, time/memory quotas, and downstream consumer controls.

### 12.1. HTTP Timeouts Differ from Parser Cancellation

When a client or gateway times out, the worker may keep running. An XML parser executing native code or CPU-bound work may not cooperate with cancellation signals.

For strong bounds, isolate parser worker processes, enforce CPU/memory/time quotas, and use a supervisor to clean up process/task groups. Resource quotas **reduce impact**, without replacing DTD prohibition.

### 12.2. Do Not Use `no_network` as Proof Against Billion Laughs

Internal DTDs operate without networking. A parser lacking egress privileges can still expand internal entities if configured to allow them.

| Control | Primary Purpose |
| --- | --- |
| **Disallow DOCTYPE** | Blocks DTD-based internal entity definitions |
| **Disable external entity resolution** | Prevents file/network resource resolution |
| **No network egress** | Restricts process's ability to make network calls |
| **Entity count/size/depth limits** | Caps cost when DTDs must be supported |
| **Input byte limit** | Caps the raw document |
| **CPU/memory/time quotas** | Reduces impact on workers/hosts |

## 13. When Is DTD Support Unavoidable?

Some legacy applications or specialized document standards use DTDs to validate structure, define entities, or maintain compatibility with historical data. Not every product can turn off DTDs without assessing business impact.

When an exception is needed, do not switch the entire service to allow arbitrary client DTDs. Define a **separate use case with its own threat model**.

### 13.1. Policy for Trusted DTDs

An exception design may include:

1. **DTD pinning:** know in advance exactly which DTDs and versions are permitted.
2. **Trusted local catalog:** map approved identifiers to deployed, controlled resources.
3. **No arbitrary URIs:** clients cannot pick file paths or DTD URLs.
4. **External access control:** resolver fetches only allowlisted resources, with no arbitrary network access.
5. **Expansion budgets:** entity count, expanded size, and nesting depth have finite thresholds.
6. **Whole-document quotas:** cap input bytes, document characters, element depth, and result size.
7. **Isolation:** low-privilege worker with CPU/memory/time and concurrency limits.
8. **Versioning and testing:** every parser/DTD upgrade passes security tests.

**An allowlisted external resolver still requires size and content checks on fetched resources.** Permitting a fixed identifier does not guarantee the DTD remains cheap to parse if altered.

### 13.2. Never Enable DTDs Based on Client Parameters

Anti-pattern:

~~~text
POST /parse?allowDtd=true
  -> parser enables DTD feature for that request
~~~

A client-chosen boolean is not a security policy. If the system has a trusted use case genuinely needing DTDs, the server must select the parser policy based on **authorized route/identity/contract**, not arbitrary parameters.

Avoid mutating global parser settings per request; a concurrent request could accidentally inherit the broader policy.

### 13.3. XML Writers and Unnecessary Entities

If an application uses DTDs solely to substitute variable names, simplify by placing data directly in XML:

~~~xml
<invoice>
  <customerName>Minh</customerName>
  <totalCents>125000</totalCents>
</invoice>
~~~

When generating XML, use an XML writer/serializer to create elements and text values; never concatenate user input into **DOCTYPE** or XML syntax. If business values need reuse, handle it at the application layer rather than enabling a macro/entity language inside input documents.

### 13.4. Keep the Exception List Small

Every exception needs documentation:

| Attribute | Example Information to Record |
| --- | --- |
| Use case | Importing a legacy document type |
| Data owner | Integration team |
| Allowed DTD | Approved catalog entry/version |
| Parser | API/provider and version |
| Access | No network; allowlisted local resources only |
| Expansion quota | Bounded count/size/depth |
| Runtime quota | CPU/memory/time |
| Validation | Schema and business checks |
| Tests | Valid fixture, unknown DTD, over-limit expansion |
| Review date | On library/DTD upgrades or data-source changes |

An undocumented exception easily becomes an uncontrolled global config and introduces vulnerabilities when new XML sources arrive.

## 14. XML Passing Through Multiple Stages: Never Miss a Second Parser

An XML document may be read multiple times:

~~~text
HTTP request
  -> gateway/validator
  -> service handler
  -> XML parser A
  -> raw XML forwarded
  -> library B / XSLT / XPath
  -> XML parser B
  -> business data
~~~

If parser A rejects DTDs but parser B is called on **raw bytes** along another code path, the policy has been bypassed.

Review questions:

- Do dependencies instantiate their own parsers?
- Is XML data serialized and re-parsed?
- Do XSLT/XPath engines read files/URLs through separate APIs?
- Does the schema validator have an external resource resolver?
- Do SVG/document import libraries accept DTDs or XInclude?
- Is XML inside ZIPs parsed across multiple package parts?
- Is cached XML marked trusted simply because it passed an earlier parser?

**Never label raw strings "trusted XML" simply because an upstream component checked one field.** If upstream checked only size, downstream must still enforce parser policies.

### 14.1. SOAP

SOAP routinely receives XML over the network. The SOAP stack's XML parser must block unused DTDs and external resource resolution, while enforcing input size/rate/concurrency limits.

A gateway might block oversized request bodies while the backend parser still hits entity expansion. Test small DTD fixtures **through real endpoints or the SOAP stack**, not solely unit tests on an uncalled helper.

### 14.2. SAML

SAML uses XML to carry assertions and metadata. Controls beyond parser security remain essential:

- Verify signatures per strict policy;
- Verify issuer, audience, recipient, and validity period;
- Prevent XML signature wrapping;
- Enforce replay checks, session binding, and ownership;
- Enforce DTD rejection and XML resource limits.

**Billion laughs is not identical to signature wrapping.** A system blocking entity expansion can still grant wrong privileges if SAML verification is flawed.

### 14.3. SVG and Image Assets

SVG is XML-based and may pass through multiple renderers/converters. Processing untrusted SVG requires:

- XML parser blocking out-of-policy DTDs/entities;
- Input byte and render resource budgets;
- Denying unneeded file/network access to converters;
- Reviewing scripts, URLs, and active content when serving SVG to browsers;
- Considering rasterization when only static images are needed.

**Do not infer "no Billion laughs" means "SVG is safe from XSS".** Those are two distinct threat boundaries.

### 14.4. Office Documents, EPUB, and ZIP

Office formats and e-books store XML parts inside ZIP-like archives. What can happen:

~~~text
Original archive: small
   -> decompress many entries or huge entries
   -> parse XML with excessive elements or dangerous entities
   -> build document model / PDF / preview
~~~

Blocking archive bombs requires limiting **file count, compressed/uncompressed sizes, expansion ratios, path traversal, and recursion** per format. Blocking XML bombs requires **DTD policies and XML resource budgets**. Both layers complement one another.

### 14.5. Configuration Files and Integration Partners

An XML file sent by a partner over TLS is not automatically safe. Upstream data may be malformed, non-compliant, or altered at another link in the chain.

Even XML residing in a trusted repository could have been generated earlier from user input. Classify by **provenance and write permissions**, not just storage location.

## 15. Decompression, Parsing, and Mapping Policies

A secure pipeline should clearly define each stage:

| Stage | Control |
| --- | --- |
| Request/upload ingress | Authentication, authorization, byte limit, rate limit |
| Decompression (if any) | File-count, expanded-byte, path, and depth limits |
| Parser selection | Fixed parser policy per use case |
| Parse XML | DTD rejection/external access/entity budgets |
| XML schema | Schema/namespace/element validation |
| Data mapping | Types, ranges, item counts |
| Business authorization | Tenant/owner and action permissions |
| Output | Size caps, sink-appropriate escaping |
| Cleanup | Do not retain hung tasks/temp files/workers |

### 15.1. Do Not Parse Before Checking Size

If XML arrives as a byte array, check size before calling the parser. For large input streams, use a bounded stream or request-limiting mechanism at the gateway/framework layer.

**Not all size limits use the same unit.** `Content-Length` measures network transfer bytes, decoded text has a different size, and DOM trees have yet another memory footprint.

### 15.2. Choosing SAX/StAX vs. DOM by Use Case

- **DOM** is convenient when full-tree access is needed, but can consume significant memory.
- **SAX/StAX** fits sequential reading, filtering, or partial processing.
- **Streaming** avoids retaining the full DOM, yet does not automatically forbid DTDs/entities.
- For small XML with strict schemas, a hardened DOM parser may suffice.
- For large XML, use streaming and application quotas to avoid accumulating all data.

Correctness of the security policy matters more than the parser model name.

### 15.3. XML Parser Output Can Still Lead to Other Injections

After parsing, XML data may flow into:

- HTML: requires contextual output encoding/sanitization;
- SQL/NoSQL: requires parameterization and query structure controls;
- Shell: avoid shells and use argument arrays;
- XPath/XQuery: use expression templates and variable binding;
- Template engines: never compile user text as template source.

**DTD rejection addresses one class of XML parser vulnerabilities, not all downstream sinks.**

## 16. Timeouts, Worker Isolation, and Resource Impact

An XML parser allowed to expand many entities can exhaust resources before the application sees the document. Therefore, the proper defensive order is:

1. Prohibit unneeded DTDs/entities directly at the parser;
2. Set limits on input, expanded chars, and complexity;
3. Enforce CPU/memory/time limits;
4. Isolate heavy workloads into low-privilege workers;
5. Limit concurrency/rate/queues;
6. Monitor and terminate jobs exceeding budgets.

### 16.1. Why Request Timeouts Are Insufficient

An HTTP server or reverse proxy may return a timeout error when a caller waits too long. The backend XML parsing worker may keep executing, holding CPU and memory until it finishes on its own.

When processing high-risk untrusted XML, verify:

- Does the parser genuinely stop when the request is canceled?
- Are blocking native libraries failing to cooperate with cancellation?
- Can worker processes be terminated when needed?
- Do descendant processes or temporary files linger?
- Does the task release queue slots and resources?
- Could retries cause the same XML to be parsed repeatedly?

Never promise a "hard timeout" merely because an API throws `TimeoutException`.

### 16.2. Workers Should Not Hold Broad Privileges

If a parser or XML library is exploited in another way, the worker should not inherently be able to read secrets, call administrative cloud APIs, or write to code directories.

Defense in depth:

- Dedicated low-privilege service account/UID;
- Read-only filesystem except scratch/output;
- Omit unneeded DB/cloud/admin tokens;
- Closed or allowlisted network egress;
- CPU/memory/process/file quotas;
- Secure cleanup of temporary files;
- Return results strictly as validated data models.

Least privilege does not directly stop entity expansion, yet shrinks blast radius when another flaw coexists.

### 16.3. Admission Control and Queues

If every request occupies a worker until parser timeout, an attacker can saturate the entire pool using multiple requests small enough to pass body limits.

Recommended flow:

~~~text
Authenticated ingress
  -> rate/concurrency limits
  -> bounded queue
  -> finite worker pool
  -> parser policy + resource limits
  -> result or controlled rejection
~~~

Under overload, reject early rather than growing an unbounded queue.

## 17. Test Oracle: No Need to Create an Actual Bomb

A **test oracle** is a predefined criterion for determining whether the parser passes or fails.

For endpoints **not supporting DTDs**, the strongest oracle is:

~~~text
Input: Small XML containing DOCTYPE declaring one entity

Expected:
  Parser rejects DOCTYPE
  No accepted document is passed to business logic
  External resolver is never invoked
  No fallback to a broader-privilege parser
  No abnormal CPU/memory spike
~~~

You do not need a document expanding to gigabytes to prove **DTD rejection**. Testing rejection of a tiny DTD suffices to verify this policy.

### 17.1. Valid Fixture

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<record>
  <id>42</id>
  <name>Minh &amp; Lan</name>
</record>
~~~

Expectation: parser succeeds and application mapping reads `id`/`name` accurately. XML predefined entity support continues working.

### 17.2. Rejected Fixture

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE record [
  <!ENTITY label "sample">
]>
<record>&label;</record>
~~~

Expectation: a parser with a **prohibit DTD** policy rejects it, even though the entity is only a few characters long.

### 17.3. Lightly Nested Fixture for Testing Expansion Policy

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE record [
  <!ENTITY a "ha">
  <!ENTITY b "&a;&a;">
]>
<record>&b;</record>
~~~

This is also a small fixture causing no DoS. Under a DTD-prohibition policy, the result is **reject**. For exception use cases allowing DTDs, test expanded size/count/depth policies against **very low test-environment thresholds**.

### 17.4. Malformed XML Fixture

~~~xml
<record><name>Minh</record>
~~~

Expectation: controlled syntax error, returning no partial result to business logic.

### 17.5. Never Run Overload Payloads in Production

Do not "test by forcing the parser to OOM" on shared servers or CI. Instead:

- Lower quotas in the test environment;
- Use node/char counts slightly above the quota;
- Use mock workers to simulate timeouts;
- Use fake resolvers counting invocations;
- Enforce real CPU/RAM limits in the test sandbox;
- Test both valid and rejected documents;
- Measure metrics rather than waiting for a host to hang.

A good test proves **the policy is enforced**, without breaking real infrastructure.

## 18. Billion Laughs and XML Parser Test Matrix

| ID | Category | Scenario | Expected Result |
| --- | --- | --- | --- |
| BL-01 | Valid | Basic XML without DTD | Parses successfully |
| BL-02 | Valid | XML containing `&amp;` | Decodes accurately |
| BL-03 | DTD | DOCTYPE + simple entity | Rejected under DTD-prohibiting policy |
| BL-04 | DTD | Small 2-level nested internal DTD | Rejected |
| BL-05 | DTD | DOCTYPE with unused entity | Still rejected |
| BL-06 | DTD | External DTD identifier | Rejected, not resolved |
| BL-07 | External | External general entity | Zero file/URL reads |
| BL-08 | External | External parameter entity | Zero file/URL reads |
| BL-09 | Syntax | Malformed tags | Controlled error |
| BL-10 | Encoding | Valid UTF-8 Unicode | Parses accurately |
| BL-11 | Encoding | Invalid bytes/encoding | Rejected |
| BL-12 | Input | XML exceeding byte limit | Rejected before parsing |
| BL-13 | Input | XML right at byte limit | Matches boundary contract |
| BL-14 | Complexity | Element nesting exceeding quota | Rejected |
| BL-15 | Complexity | Many small elements | Count/resource limit triggers |
| BL-16 | Complexity | Very long text node | Character limit triggers |
| BL-17 | Complexity | Too many attributes | Limit or schema rejection |
| BL-18 | Entity | Expansion count exceeding small test quota | Rejected under DTD exception |
| BL-19 | Entity | Total expanded size exceeding small quota | Rejected |
| BL-20 | Entity | Entity nesting depth exceeding small quota | Rejected |
| BL-21 | Java DOM | Prohibit DOCTYPE on exact provider | Rejects DTD fixture |
| BL-22 | Java SAX | Independent configuration | Same policy |
| BL-23 | Java StAX | `SUPPORT_DTD`/external policy | Verified |
| BL-24 | Python | `defusedxml` `forbid_dtd` | Rejected |
| BL-25 | .NET | `DtdProcessing.Prohibit` | Rejected |
| BL-26 | lxml | Dedicated parser config | Matches verified contract |
| BL-27 | Config | Unsupported security feature | Fails closed |
| BL-28 | Dependency | Library re-parses raw XML | No bypass |
| BL-29 | XSLT | External stylesheet/DTD access | Blocked/allowlisted |
| BL-30 | Schema | External schema resolver | Blocked/allowlisted |
| BL-31 | SOAP | Request containing DOCTYPE | SOAP stack rejects |
| BL-32 | SAML | Assertion containing DOCTYPE | Parser rejects; auth stays separate |
| BL-33 | SVG | Uploaded SVG with DTD | Rejected per policy |
| BL-34 | Archive | ZIP decompression exceeding quota | Rejected before parsing |
| BL-35 | OOXML | XML part containing DTD | Rejected |
| BL-36 | Queue | XML sent by partner | Still uses safe parser |
| BL-37 | Worker | Parse timeout | Does not hold job indefinitely |
| BL-38 | Worker | CPU/memory exceeding quota | Worker is isolated |
| BL-39 | Concurrency | Many simultaneous XML jobs | Queue/backpressure operates |
| BL-40 | Error | Parser rejects DTD | No permissive fallback |
| BL-41 | Error | Parse error | Leaks no stack trace/secrets |
| BL-42 | Tenant | XML containing another tenant's record | Authorization rejects |
| BL-43 | Output | XML-to-JSON produces huge output | Output quota triggers |
| BL-44 | Logging | XML containing PII | Full payload not logged |
| BL-45 | Upgrade | JDK/library/parser version changes | Regression PASS |
| BL-46 | Legacy | Valid trusted DTD catalog | Parses within quotas |
| BL-47 | Legacy | Unknown DTD identifier | Rejected |
| BL-48 | Legacy | External URI outside catalog | Rejected |
| BL-49 | Legacy | Entity expansion exceeding quota | Rejected via small fixture |
| BL-50 | Policy | Valid XML rejected due to quota | Clear error; never auto-relaxes limits |

### 18.1. Every Test Must State Its Policy

There is no single expected result for every XML processor.

For example:

- On endpoints **disallowing DTDs**, every DOCTYPE is invalid.
- On legacy endpoints approving **one specific DTD**, DOCTYPE is accepted only if it matches the allowlist and limits.
- In XML output, `&` needs proper escaping, unrelated to client-defined DTDs.

Specify parser version, environment, route/use case, input size, identity, and expected behavior for every case.

### 18.2. Verifying the Resolver Is Never Called

A **fake resolver** in tests can count how often the parser tries to fetch external DTDs/entities. Under policies needing no external resolution, expected count is **0**. This is a critical check even when XML ultimately fails to parse.

There is no need to make real connections to internal systems to prove external access is blocked.

### 18.3. Testing Resource Quotas

In isolated staging/CI, you can configure:

- Small input limits;
- Low max document chars;
- Low parser-specific entity limits;
- Controlled low worker memory/CPU quotas;
- Short deadlines still ample for valid fixtures.

Then use XML slightly **above the threshold** to verify the application rejects properly without exhausting resources. Avoid ramping up payloads until the host hangs.

## 19. Monitoring and Error Handling

A parser may enforce policy properly while an endpoint still experiences high error rates or queue saturation. Collect metrics:

| Metric | Meaning |
| --- | --- |
| **xml_input_bytes** | Raw input size |
| **xml_parse_duration_ms** | Parse duration |
| **xml_rejected_doctype_total** | Frequency of DOCTYPE rejections |
| **xml_rejected_entity_limit_total** | Entity limit violations |
| **xml_rejected_size_total** | Byte/document quota violations |
| **xml_parser_errors_total** | XML syntax/config errors |
| **xml_worker_cpu_ms** | CPU per job |
| **xml_worker_peak_memory_bytes** | Peak memory |
| **xml_worker_timeout_total** | Worker timeouts |
| **xml_queue_depth** | Pending jobs |
| **xml_queue_wait_ms** | Queue wait time |
| **xml_archive_expanded_bytes** | Total bytes after decompression if applicable |
| **xml_output_bytes** | Output size |

### 19.1. Do Not Log Raw XML Payloads Intact

XML can carry personal data, secrets, assertions, or customer details. Logging full payloads on parser errors can cause data leaks or log amplification.

Instead log:

~~~json
{
  "requestId": "req-example",
  "parserPolicy": "xml-no-dtd-v1",
  "inputBytes": 2048,
  "reason": "doctype_rejected",
  "durationMs": 2
}
~~~

This is an illustrative example, not real measurements. Never return parser stack traces, local filesystem paths, or sensitive entity contents in responses.

### 19.2. Distinguish Security Errors from Data Errors

- **Malformed XML**: syntactically invalid.
- **DTD rejected**: violates XML acceptance policy.
- **Expansion/resource limit**: exceeds budgets.
- **Parser feature unsupported**: configuration/deployment error.
- **Schema/business validation**: parses cleanly yet violates contract.
- **Authorization**: lacks permission for the data or action.

This classification helps clients fix valid payloads while preventing operations teams from accidentally disabling security settings just to reduce 4xx errors.

### 19.3. Anomaly Signals

Alerts can monitor:

- Rising DOCTYPE rejection rates;
- Small input XML causing high CPU usage;
- Frequent worker timeouts/OOMs;
- Sudden spikes in queue depth;
- A partner repeatedly sending policy-violating documents;
- Small DTD fixtures suddenly accepted after a parser upgrade;
- SVG/OOXML file imports causing memory spikes.

**An HTTP 400 response does not prove the parser was protected** if the error returns only after heavy resource consumption. Measure latency, CPU, and worker liveness too.

## 20. Common Mistakes

### "Disabling external entities stops Billion laughs"

Incorrect. Internal general entity expansion can occur without network/file access. Prohibit DTDs when unused or enforce complete expansion limits.

### "The raw XML is only a few KiB, so it cannot cause DoS"

False. Raw bytes do not reflect expanded text size or parser work. Limits must exist at multiple layers.

### "Streaming parsers never OOM"

Not guaranteed. They can still expand entities, fire excessive callbacks, or cause downstream state accumulation. Resource quotas remain necessary.

### "Enabling `FEATURE_SECURE_PROCESSING` secures the entire parser"

No universal guarantee across every provider/API/version. Enforce explicit DOCTYPE-prohibition or matching policies and test real behavior.

### "`setExpandEntityReferences(false)` equals prohibiting DTDs"

No. It affects how DOM represents entity references on some providers; it does not replace parser-level DTD rejection.

### "Blocking network egress eliminates XML bombs"

No. Internal entity expansion uses no network. Moreover, a parser allowed to read local files still retains another XXE surface.

### "XML Schema validation handles everything"

No. The parser can process DTDs/entities before reaching the schema validator. Enforce protection directly at the parser.

### "When XML with DOCTYPE fails, retry with a permissive parser"

That is a **fail-open** anti-pattern. If DTDs are forbidden by contract, reject rather than changing policy based on input.

### "`defusedxml` allows accepting unlimited XML"

No. Prohibiting dangerous entities does not stop oversized or overly deep XML or excessive concurrency. Independent quotas are needed.

### "You must build a billion-character payload to test"

No. A tiny DTD fixture suffices to test DTD prohibition. Resource-exhausting tests are unnecessary and disruptive.

### "Memory usage always equals expanded bytes"

No. Parsers allocate objects, strings, and auxiliary buffers. Measure actual resource usage when setting quotas.

### "XML exists only in `application/xml` endpoints"

No. SOAP, SAML, SVG, RSS, office documents, XSLT, schemas, and integration libraries can all read XML.

### "Partner-sent XML is inherently trusted"

No. Partner data can still be malformed or tampered with. Trust relationships do not replace secure parser configuration.

### "Prohibiting DTDs fixes all XML injections"

No. XPath/XQuery injection, XML signature wrapping, XSLT extensions, authorization, and downstream HTML/SQL contexts require separate defenses.

### "HTTP timeouts guarantee the parser stopped running"

No. Callers may stop waiting while workers keep running. Verified cancellation and worker lifecycle/resource controls are needed.

## 21. Pull Request Review Checklist

- [ ] Inventoried all XML parser sites: APIs, SOAP/SAML, RSS, SVG, queues, files, archives, and dependencies.
- [ ] Determined whether business logic genuinely needs DTDs.
- [ ] When unneeded, the parser prohibits DOCTYPE via an explicit-semantics feature/API.
- [ ] External general/parameter entity resolution is disabled when unneeded.
- [ ] External DTD/schema/stylesheet access is prohibited or allowlisted per API.
- [ ] Did not rely on `no_network`, `Content-Length`, or regex pre-scans as primary barriers.
- [ ] Did not treat `setExpandEntityReferences(false)` or a single secure-processing flag as sufficient.
- [ ] Unsupported parser features **fail closed**.
- [ ] Byte limits enforced prior to parsing.
- [ ] Expansion size/count/depth limits verified if DTD support is mandatory.
- [ ] Document chars, element count/depth, attribute, and output limits set per workload.
- [ ] Workers have CPU/memory/time/process quotas and concurrency limits.
- [ ] Workers hold only necessary filesystem/network/credential privileges.
- [ ] Successfully parsed XML still undergoes schema/business validation and authorization.
- [ ] Raw XML is not re-parsed by weak parsers downstream.
- [ ] SAX/StAX/DOM/XSLT/`SchemaFactory` reviewed independently per provider.
- [ ] ZIP/OOXML/EPUB extraction limits enforced prior to XML parsing.
- [ ] No fallback to permissive parsers when forbidden XML errors occur.
- [ ] XML writer/serializer used when emitting XML from user data.
- [ ] Tested standard XML with predefined entities is accepted.
- [ ] Tested small DOCTYPE/entities are rejected under no-DTD policy.
- [ ] Tested external resolvers access no files/network outside policy.
- [ ] Tested malformed, oversized, and deeply nested XML against small quotas.
- [ ] Tested the exact parser/version/provider in the target environment.
- [ ] Regression tests still pass after JDK/Python/.NET/library upgrades.
- [ ] Metrics cover parse time, rejections, worker CPU/RAM, timeouts, and queues.
- [ ] No XML payloads with PII/secrets logged, and no sensitive stack traces exposed.
- [ ] Academic QA and deep downstream-stage checks are not confused with Step 4 write/readback verification.

## 22. Self-Assessment Questions

**Question 1.** Which XML feature does Billion laughs exploit?

**Answer:** Entity definitions and references inside DTDs expanded across multiple layers, potentially multiplying character counts or parser work far beyond input size.

**Question 2.** Why does disabling network access not automatically stop Billion laughs?

**Answer:** Internal entity definitions reside inside the XML itself and can expand without external files or URLs.

**Question 3.** Can a parser that disables external entities yet still accepts internal DTDs suffer entity-expansion DoS?

**Answer:** Yes. External entity controls and internal entity expansion limits are separate policies.

**Question 4.** If the base entity is 2 characters long and each layer repeats three times across two layers, how long is the result?

**Answer:** 2 × 3² = 18 characters under the simple model.

**Question 5.** Why cannot `Content-Length` replace total expanded entity size?

**Answer:** `Content-Length` measures pre-parse bytes, not the volume of text the parser generates via expansion.

**Question 6.** For an API prohibiting DTDs, is an XML fixture declaring a single entity a few characters long sufficient to test the policy?

**Answer:** Yes. Since the contract rejects all DOCTYPEs, massive expansion is unnecessary to prove the parser blocks DTDs.

**Question 7.** Can `setExpandEntityReferences(false)` replace parser-level DTD prohibition?

**Answer:** No. Its semantics relate to DOM entity references and depend on implementation; DOCTYPE must be controlled at the parser.

**Question 8.** Are SAX or StAX automatically immune to Billion laughs?

**Answer:** No. Even without holding a full DOM, streaming parsers can still expand entities and exhaust CPU/output if unrestricted.

**Question 9.** Why does `defusedxml` not replace input byte limits and memory quotas?

**Answer:** DTD/entity restrictions do not prevent oversized, overly deep XML or excessive concurrent requests from exhausting resources.

**Question 10.** If legacy DTDs must be supported, what policy should be applied?

**Answer:** Trusted catalog/pinned DTDs, external resource allowlists, entity count/size/depth limits, input/resource quotas, worker isolation, and tests on the exact parser version.

**Question 11.** Why is XML schema validation insufficient?

**Answer:** The parser can process DOCTYPE/entities before schema validation starts. Security policy must take effect at the parser itself.

**Question 12.** How does a DOCX/OOXML file relate to XML bombs?

**Answer:** The file can be an archive containing XML parts. Importers must bound decompression and enforce DTD/entity policies when parsing each part.

**Question 13.** Why does an HTTP timeout not prove the XML parser stopped running?

**Answer:** The gateway may merely stop waiting; the worker can continue processing and holding CPU/memory. Real cancellation and lifecycle controls must be verified.

**Question 14.** Is blocking Billion laughs sufficient to make all XML inputs safe?

**Answer:** No. Additional controls are required for XXE external access, XPath/XQuery, XSLT, schemas, input/output quotas, authorization, and downstream encoding.

**Question 15.** What testing approach is safer than generating a billion-character expansion payload?

**Answer:** Use small DTD/entity fixtures to test rejection; when testing quotas, lower thresholds in an isolated environment and use XML slightly above the limit.

## Conclusion

**Billion laughs is XML entity-expansion DoS**, where small initial XML data can specify enormous work when the parser expands nested DTD entity references. Never confuse **internal entity expansion** with **external entity resolution**, and never equate **raw XML bytes** with **expanded text and memory cost**.

For XML not needing DTDs, the priority defense is **rejecting DOCTYPE at the XML parser**, restricting external resources, and verifying with small DTD fixtures. For DTD exceptions, enforce trusted catalogs, count/size/depth limits, worker resource quotas, and clear policies. All XML parsing paths across SOAP, SAML, SVG, XSLT, and office documents require review. **Do not wait for resource exhaustion to discover vulnerabilities**: fail-closed configuration, small-scale rejection testing, and active monitoring form effective protection.
