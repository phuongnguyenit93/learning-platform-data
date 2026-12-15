# Entity Expansion: Understanding XML Entity Expansion Mechanisms and Preventing XXE and XML Bombs

> **Chapter:** XML and XXE  
> **Lesson:** Entity expansion  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — exploring injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax. Coverage spans SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defenses.

## Learning Objectives

After completing this lesson, learners can:

1. Explain **XML entities**, **entity references**, and **entity expansion** in XML parsers; distinguish predefined entities, numeric character references, general entities, and parameter entities.
2. Understand the role of **DOCTYPE/DTD**, external subsets, and how an XML parser can load external content or multiply internal content.
3. Distinguish **XXE** (XML External Entity), **entity expansion denial of service (DoS)**, exponential/linear amplification variants, XInclude, and related XML mechanisms.
4. Design a policy **disallowing custom DTDs/entities when unneeded**, or maintaining a tightly bounded parser/processing pipeline if a protocol mandates DTDs.
5. Configure and test safely with **Python `defusedxml`/`lxml`**, **Java JAXP**, and **.NET `XmlReader`**, without confusing "no network calls" with "no expansion DoS".
6. Build **small, controlled test fixtures** to verify parser settings, errors, resource limits, and network/filesystem privileges without creating payloads that exhaust the machine.
7. Connect entity expansion to authorization, XML schema validation, XPath/XQuery, file uploads, SOAP/SAML, queue processing, and other injection boundaries.

## 1. What Is Entity Expansion?

In XML, an **entity** represents a unit of content that can be referenced wherever XML grammar allows. When an XML parser encounters an **entity reference**, it can **replace that reference with the content the entity represents**, depending on entity type, context, and parser configuration.

Basic XML example with predefined entities:

```xml
<note>
  <text>Tom &amp; Jerry</text>
</note>
```

Inside text content, `&amp;` represents the `&` character. This is an example of a **routine, valid entity reference** in XML.

XML also allows **general entities defined by the document/DTD**:

```xml
<!DOCTYPE note [
  <!ENTITY greeting "Hello">
]>
<note>
  <text>&greeting;, friend!</text>
</note>
```

If the parser **allows DTDs and expansion** in this context, the text value can become:

```text
Hello, friend!
```

That explains the mechanism. However, for applications accepting untrusted XML, a more appropriate policy is usually to **reject DOCTYPE and custom entities upfront**. The example above is not a recommendation to enable DTDs when processing user data.

**Entity expansion becomes a security issue** when a document can make the parser process content/resources far exceeding the input data, or load/reference resources that the XML source should not be allowed to control.

## 2. An XML Parser Is an Interpreter with Its Own Structure

An XML document follows a specified syntax, including:

- **Elements:** `<invoice>...</invoice>`.
- **Attributes:** `<item code="A1">`.
- **Text content:** content between tags.
- **Character references:** `&#65;` or `&#x41;` can represent a character.
- **Predefined entities:** `&lt;`, `&gt;`, `&amp;`, `&quot;`, `&apos;`.
- **DOCTYPE/DTD:** can describe structure, entity declarations, and external subsets.
- **General entities:** referenced as `&name;` in valid positions.
- **Parameter entities:** referenced as `%name;` inside a **DTD**, not in ordinary XML text content.

In a real pipeline, a document may be:

1. Received via HTTP, queue, upload, or third-party API.
2. Decoded from bytes/charset per XML declaration and parser.
3. Read for XML declaration, DOCTYPE, and DTD if permitted.
4. Substituted for entity references and built into SAX events/a DOM tree or another representation.
5. Schema-validated, queried via XPath/XSLT, mapped to objects, and persisted.
6. Used to generate a response for the user or written to logs/artifacts.

Entity expansion risk occurs **inside the parsing step**, potentially arising **before the application obtains a DOM or validates against a schema**. Therefore, checking field lengths only after parsing can already be too late.

## 3. Trust Boundaries: From XML Bytes to Process Resources

```text
Untrusted XML
(upload / API / queue / partner document)
                 |
                 v
          XML parser configuration
                 |
         +-------+--------+
         |                |
         v                v
      DTD/entities     DTD/entities
      allowed          banned/restricted
         |                |
         v                v
 Internal expansion    Policy-compliant
   / external load         parsing
         |                  |
    +----+-----+            |
    |          |            |
    v          v            v
CPU/memory   File/network   XML object
 exhaustion  access         within contract
    |          |            |
    +----+-----+------------+
         |
         v
  Application / schema / XPath /
  report / API response
```

**Who decides entity definitions?** If the XML sender can inject `DOCTYPE` or reference external entities, they can influence far more than XML element data.

**What privileges does the parser process hold?** If the parser runs with permissions to read sensitive files, internal networks, or secret-bearing credentials, an overly permissive external entity policy can cross privilege boundaries.

**How many resources does the parser consume?** If a small XML document expands into massive content, memory/CPU can be exhausted before business logic ever notices.

This is why parser settings, resource quotas, and authorization must be placed at the **XML ingress**, rather than relying on post-checks in a controller.

## 4. Types of Entities to Distinguish

| Type | Conceptual Example | Security Characteristics |
|---|---|---|
| **Predefined entity** | `&amp;`, `&lt;` | Part of core XML; normally requires no custom DTD |
| **Numeric character reference** | `&#65;` / `&#x41;` | Represents a character; not a mechanism for creating DTD entities |
| **Internal general entity** | `<!ENTITY hello "Hello">` | Can cause expansion and amplification when nested |
| **External general entity** | `<!ENTITY x SYSTEM "URI">` | Capable of accessing URI content if permitted by parser |
| **Internal parameter entity** | `<!ENTITY % p "...">` | Used in DTD; can contribute to expanding/defining DTD structure |
| **External parameter entity** | `<!ENTITY % p SYSTEM "URI">` | Can cause the parser to fetch external DTD content if allowed |
| **External DTD subset** | `<!DOCTYPE root SYSTEM "URI">` | Parser may fetch schema/entity declarations externally |
| **Unparsed entity** | Entity with notation/NDATA | Not expanded like ordinary parsed text; still requires source/app handling controls |

Certain types have constraints per the XML specification and parser APIs. For example, **external general entities cannot be used directly inside attribute values** per XML well-formedness grammar, whereas internal entities or character references inside attributes have their own processing rules.

**Do not equate every `&...;` with XXE.** XML will always contain standard notations like `&amp;`; defensive policies focus on **DOCTYPE, custom entity declarations, external resource resolution, and limiting amplification**.

## 5. What Are DOCTYPE and DTD Used For?

DTD (Document Type Definition) is a longstanding XML mechanism for declaring document structure/content types. XML can contain:

- **Internal subset** inside the document's DOCTYPE.
- **External subset** specified by a URI, which can contain declarations.
- **Entity declarations** enabling content reuse.
- Constraints on elements/attributes in the DTD language.

Small internal DTD example:

```xml
<!DOCTYPE catalog [
  <!ELEMENT catalog (item*)>
  <!ELEMENT item (#PCDATA)>
  <!ENTITY brand "Demo">
]>
<catalog>
  <item>&brand;</item>
</catalog>
```

If a system needs to accept simple documents matching a contract like:

```xml
<catalog>
  <item>Demo</item>
</catalog>
```

then **there is no reason to allow DOCTYPE** from untrusted sources. A sound design decision is that **any document containing DOCTYPE is rejected**, rather than attempting to parse and "filter out entities that look dangerous".

**DTD is not synonymous with XML Schema (XSD).** XSD validates structure/data types, yet **loading XSDs/imports/includes** has its own resource policy. Switching from DTD to XSD does not automatically make all external resource access safe.

## 6. Internal Entity Expansion: The Content Multiplication Mechanism

An internal entity can reference other entities, allowing a short XML snippet to represent much longer content.

**Very small** example, strictly for illustration:

```xml
<!DOCTYPE data [
  <!ENTITY a "ha">
  <!ENTITY b "&a;&a;">
  <!ENTITY c "&b;&b;">
]>
<data>&c;</data>
```

If expansion is enabled, `&c;` corresponds to four repetitions of `ha`. This is not a destructive payload and should not be scaled up across many layers to test uncontrolled systems.

Conceptual model:

```text
a -> "ha"           (2 characters)
b -> a + a          (4 characters)
c -> b + b          (8 characters)
```

Each layer can multiply the content of the preceding layer. With a branching factor `k` over `n` layers, theoretical expanded length can scale as `k^n`, even while the original DTD size grows far more slowly.

Distinguish **raw XML input bytes** from **expanded text/DOM/objects after expansion**. A 1 MB upload cap is insufficient if the parser still allows uncontrolled expansion.

## 7. Exponential Entity Expansion and "Billion Laughs"

The name **Billion Laughs** commonly describes a class of **XML entity expansion bombs** in which multiple nested internal entities produce **massive amplification** when expanded.

Mechanism:

1. The DTD defines a small base entity.
2. Entities at subsequent levels reference the previous entity multiple times.
3. The number of generated characters/text segments grows exponentially with depth.
4. The parser or downstream DOM builder consumes huge amounts of CPU and memory.
5. The system can slow down, run out of resources, time out, or impact other requests.

The difference from an ordinary long XML input: **the submitted payload can be small**, yet the resulting processing cost can be vastly larger.

In defensive testing, **there is no need to build a massive-amplification bomb**. A two-level DTD like the one above is sufficient to verify whether the parser **accepts DOCTYPE and expansion**. Resource limits can be tested with **small, pre-calculated fixtures inside a quota-enforced sandbox**, not data intentionally designed to hang the server.

**The preferred solution is disallowing unneeded DTD/entity declarations**, rather than hoping generic memory limits will rescue a parser forced to expand entities.

## 8. Quadratic Blowup: Amplification Does Not Require Many Levels

Another variant is **declaring one long internal entity** and referencing that entity **many times** in the document. Cost can rise sharply through repeated content even without deeply nested entity chains.

Concept:

```text
Entity "block" = a large string
Document text  = &block; &block; &block; ... many times
Expanded text  = N times block size
```

With an entity of `L` characters and `N` references, generated text can be roughly `N × L`, not counting the cost of DOM objects, copying, normalization, and downstream processing.

The name "quadratic" stems from choosing both the declaration size and repetition count to scale together within an input budget in certain attack patterns. Not every entity-repeating document has strictly `O(n²)` complexity across all parsers.

Countermeasures:

- Limit **total characters after expansion**.
- Limit the number of entity references/replacements.
- Limit depth/nesting and DTD/entity declarations.
- Limit total XML size, parse time, memory, and concurrency.
- Prefer **prohibiting DTDs** if documents do not require custom entities.

## 9. XML Bomb Is Not Synonymous with XXE

**XXE** is the risk arising when a parser processes **external entity/resource references** from untrusted XML, potentially causing file reads, SSRF, data leaks, or DoS.

**Entity expansion DoS** can occur using only **internal entities**, requiring no file or network access.

| Property | Internal Expansion DoS | XXE / External Entity |
|---|---|---|
| Requires external URI? | No | Typically has external entity/DTD reference |
| Primary risk | CPU, memory, request starvation | File/network access, SSRF, info disclosure, DoS |
| Is network disabled enough? | **No** | Reduces external network, not necessarily local files |
| Does prohibiting DOCTYPE help? | **Yes** | **Yes** for many DTD-based XXE vectors |
| Is disabling external entities alone enough? | **No** | Can block some XXE paths, not internal expansion |
| Are quotas important? | **Very important** | Also important |
| Is post-parse schema validation enough? | No | No |

An application can **block outbound HTTP requests and still suffer entity expansion DoS**. Conversely, an application with memory limits can still **leak files** if external resolution is allowed.

Defenses must address **parser capabilities** and **process privileges**, not only a network firewall.

## 10. External General Entity: A URI Becomes an Access Capability

Conceptual example, **not for accessing real resources**:

```xml
<!DOCTYPE message [
  <!ENTITY externalInfo SYSTEM "https://example.invalid/demo.txt">
]>
<message>&externalInfo;</message>
```

If a parser is configured to **resolve external general entities**, it may attempt to fetch the URI content and substitute the result at the reference site, depending on the XML processor, protocol handler, and validation mode.

Risks to evaluate:

- Accessing internal files out of scope if the resolver permits local files.
- Issuing network requests from the server to unauthorized destinations.
- Injecting sensitive resource content into the XML tree/output/logs/errors.
- Slowing down the parser via unresponsive resources or large payloads.
- Differences across local/staging/production environments and network privileges.
- Resolver redirects/protocol handlers altering the effective destination scope.

**The example URI uses the domain `example.invalid`** strictly to explain semantics, without assuming every parser issues a network request; behavior depends on configuration.

Simple mitigation when external references are not a business requirement: **disable DTD/external entity resolution and test that it is genuinely rejected**.

## 11. External Parameter Entities and External DTD Subsets

DTDs provide **parameter entities** referenced as `%name;` within the DTD, and a document can point to an **external DTD subset**.

Syntax-recognition example, requiring no fetch:

```xml
<!DOCTYPE message SYSTEM "https://example.invalid/message.dtd">
<message>Hello</message>
```

A parser might load an external DTD because:

- Validation requires DTD declarations.
- The parser is configured to load external subsets.
- A parameter entity inside the DTD points to an external resource.
- A library/template/framework has different default features than expected.

A common defensive mistake is disabling only **external general entities** while still allowing **external parameter entities or external DTD loading**. Conversely, disabling external references while permitting internal ones can leave **expansion DoS** open.

When designing an XML entrypoint, decide **all three**:

1. Should **DOCTYPE** be accepted?
2. Should **internal/custom entities** be accepted?
3. Should **external general, parameter entities, and external DTD subsets** be permitted?

For typical XML data APIs, the recommended answer is **none of these three capabilities are needed**.

## 12. Parameter Entities Differ from General Entities

Distinguishing contexts accurately prevents false-positive or false-negative tests and configs:

| Characteristic | General Entity | Parameter Entity |
|---|---|---|
| Reference syntax | `&name;` | `%name;` |
| Primary context | XML content / DTD in permitted spots | DTD |
| Has internal/external variants? | Yes | Yes |
| Related to expansion? | Yes | Yes, during DTD processing |
| Related to XXE? | External general entities | External parameter entities |
| Primary control | Parser policy on DTD/entities | Parser policy on DTD/parameter/external DTD |

Some parser APIs expose separate settings for `external-general-entities` and `external-parameter-entities`. **Disabling only one setting** is insufficient when policy demands zero external resource resolution.

Depending on XML standards and declaration positions, parameter entities have specific grammar constraints. Never assume from one short XML sample that a parser handles all references under identical rules.

## 13. XML Predefined Entities Must Still Work in Basic Documents

Even when an application **prohibits DOCTYPE**, XML normally needs to accept standard entities:

```xml
<person>
  <name>A &amp; B</name>
  <note>3 &lt; 5</note>
  <quote>&quot;Approved&quot;</quote>
</person>
```

Target behavior:

- Input without DOCTYPE using `&amp;` or numeric character references parses properly.
- Sender-injected custom entity declarations are rejected per policy.
- Undeclared custom entities like `&unknown;` typically trigger an XML well-formedness error in appropriate XML modes, rather than silently behaving like arbitrary HTML entities.
- Invalid XML 1.0/1.1 characters, encoding errors, or malformed references are handled per contract.

**Do not use regex to replace `&amp;` with `&` before parsing** to "avoid entities". That can corrupt XML and does not genuinely control entity expansion.

A standards-compliant XML parser handles standard references properly; the application's job is **controlling DTD/custom entities and resource amplification**.

## 14. Numeric Character References Are Not Infinite DTD Macros

References like:

```xml
<data>&#65; &#x42; &amp;</data>
```

normally correspond to the characters `A`, `B`, and `&` in text content.

Unlike nested custom entities, a direct numeric character reference represents only a single valid XML Unicode character. It does not define a macro capable of repeatedly referencing **other entities**.

However:

- Input can contain **huge numbers** of character references; total XML length and parse resource limits remain necessary.
- A decoded string may later enter another interpreter such as HTML, XPath, or SQL; it still needs sink-specific encoding/binding.
- Never feed decoded text into a **second** XML parser as raw source without controls.
- XML character constraints and normalization should be handled by a maintained parser.

Entity expansion defense does not mean banning all `&` characters, as that breaks valid XML data.

## 15. CDATA Does Not Automatically Grant Entity Expansion

CDATA allows containing characters as literal text without being interpreted as regular markup:

```xml
<message><![CDATA[&custom; <tag>literal</tag>]]></message>
```

Inside a CDATA section, `&custom;` is preserved as literal content per XML rules, not substituted as an entity during CDATA parsing like ordinary content.

However:

1. CDATA **does not prevent DOCTYPE** elsewhere in the document.
2. CDATA does not disable external entity resolution if the parser still allows DTDs.
3. An application may extract text from CDATA and **feed it into another XML/HTML/template parser** later.
4. CDATA inside XML source requires proper `]]>` delimiter handling if the application constructs XML itself.

Do not rely on a trick like "wrapping all input in CDATA" as a patch for an XML endpoint accepting DOCTYPE/external entities. Fix the **parser configuration and data flow** where the risk originates.

## 16. Not Every XML Injection Is Entity Expansion

XML presents multiple distinct surfaces:

- **XXE:** external entity/DTD resource resolution.
- **Entity expansion DoS:** custom entities generating massive content.
- **XPath/XQuery injection:** user input concatenated into XML query expressions.
- **XSLT injection/unsafe stylesheet loading:** stylesheet sources or extension functions granted out-of-contract capabilities.
- **XInclude:** loading XML/text content via include directives when enabled and executed.
- **XML schema import/include resolution:** validator fetching definition documents from URLs.
- **XML signature wrapping:** logic flaws selecting nodes/objects after signature validation.
- **XML parser bugs:** implementation defects outside standard entity models.

**Disabling DTDs/entities does not prevent XPath injection** if the application subsequently concatenates XML text into expressions; likewise, XPath variable binding does not disable XXE.

Each parser and processing stage has its own **capabilities and input contract**. Harden every place where XML/URIs/expressions are interpreted.

## 17. XInclude: A Separate Mechanism, Not Synonymous with Entities

XInclude is a mechanism for combining XML content from other sources when the application/parser **performs XInclude processing**.

Data may contain an include element (illustrative syntax):

```xml
<document xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="https://example.invalid/chapter.xml" />
</document>
```

Key points:

- An ordinary XML parser **does not necessarily execute XInclude automatically** just upon seeing `xi:include`.
- A program may invoke a **separate XInclude step after parsing**.
- When enabled, `href` can involve file/network access and data integrity risks.
- Disabling DTDs/external entities **does not always disable** XInclude.
- In Java DOM, `setXIncludeAware(false)` is a defense-in-depth setting when supported by the parser; independent XInclude processing steps still require review.

If the application does not need XInclude, do not enable it. If needed, provide an **allowlisted resolver with least privilege** rather than allowing arbitrary URIs.

## 18. XSD Validation and XML Transformations Can Load External Resources

A pipeline might disable external entities in the initial parse yet accidentally fetch external sources in a subsequent step:

```text
Parse XML with safe settings
            |
            v
Validate XSD
            |
        schemaLocation/import/include?
            |
            v
Load external schema if policy allows
            |
            v
XSLT transform
            |
         import/include/document()?
            |
            v
XPath/XQuery/business logic
```

These steps require **API/library-specific configuration**:

- XSD validators should use only **configured trusted schemas**; never extract raw `schemaLocation` from documents to auto-fetch external URIs.
- XSLT stylesheets must come from trusted sources; inspect external imports/includes, `document()` functions, and extensions.
- XML catalogs can map URIs to pinned/approved resources.
- Processes run with minimal filesystem/network permissions.
- Resource quotas and logging/redaction apply across the entire pipeline.

Seeing one safe `DocumentBuilderFactory` is insufficient to conclude **all XML parse/validate/transform steps** are safe.

## 19. Why Is "No Network" Insufficient?

Disabling network egress restricts certain external reference/SSRF vectors, but:

- **Internal entity expansion needs no network**.
- External resolvers can support **local file paths**.
- Data can leak via **logs, API responses, or artifacts** without direct outbound connections from the parser.
- The parser can exhaust CPU/memory purely from document structure.
- Libraries may use different caches/resource handlers or run in different environments.
- Blocking a network request does not necessarily occur **before the parser has already spent heavy resources**.

Therefore, **parser policies**, filesystem/network permissions, quotas, and practical testing are all needed together.

**Least privilege reduces blast radius, but does not replace rejecting DTDs/entities when unneeded.**

## 20. Defense Hierarchy: Prioritize Eliminating DTDs at the Boundary

A helpful implementation order:

1. **Avoid XML if unneeded**: JSON/schema-typed protocol payloads may suit some APIs better, though they still require input limits/schema validation.
2. **If XML is needed without DTDs**: configure the parser to **prohibit DOCTYPE**; disable resolving external entities/DTDs.
3. **If a subset of DTDs from trusted sources is required**: never let users specify arbitrary DTDs; supply controlled DTDs/catalogs and block external network/file resolution outside policy.
4. **Bound the parser**: total bytes, entities, expansion chars, depth, node count, attributes, time, memory.
5. **Bound the process**: low-privilege account, network deny, CPU/memory quotas, concurrency/rate limiting.
6. **Protect downstream**: validate XML schema and authorization; output encoding, XPath binding, never treat parsed data as code.
7. **Test and observe**: verify real config, parser behavior, HTTP/queue/upload paths, and re-verify on library upgrades.

**This ordering matters.** Prohibiting DTDs at the parser eliminates most of the entity expansion surface at the source, whereas capping request size alone is a weaker supplementary layer.

## 21. Parser Configuration: Which Settings Must You Know?

There is **no universal flag shared across all XML parsers**. Capabilities that typically must be checked:

| Capability | Policy for XML Not Needing DTDs |
|---|---|
| Accept DOCTYPE | **Disable / reject** |
| Process internal general entities | Disallow custom declarations |
| Resolve external general entities | **Disable** |
| Resolve external parameter entities | **Disable** |
| Load external DTD | **Disable** |
| XInclude processing | **Disable** if unneeded |
| Load external XSD/schema | **Disable or allowlist trusted schemas** |
| XSLT external imports/stylesheets | **Disable or trusted resolver** |
| Entity expansion count/size | Bound if provided by parser |
| Document depth/nodes/attributes | Bound per business rules |
| Timeout, CPU, memory, output | Bound outside the parser |

Some APIs expose options named `resolve_entities`, `load_dtd`, `no_network`, `DtdProcessing`, `XMLConstants.ACCESS_EXTERNAL_DTD`, or SAX feature URIs. Each option has **distinct semantics and scope**.

**Fail closed:** if the runtime/parser does not support a mandatory protective setting, the application must never silently swallow the exception and continue parsing untrusted documents.

## 22. Python: Using `defusedxml` for Untrusted XML

In Python, standard XML APIs and extension libraries vary by version and parser backend. For untrusted XML, `defusedxml` provides wrappers with explicit policies against DTDs/entities/external resolution.

ElementTree example:

```python
from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

MAX_XML_BYTES = 128_000

class InvalidXml(ValueError):
    pass

def parse_product_xml(raw: bytes):
    if type(raw) is not bytes:
        raise InvalidXml("Expected XML bytes")
    if not (1 <= len(raw) <= MAX_XML_BYTES):
        raise InvalidXml("XML size is out of range")

    try:
        root = SafeET.fromstring(
            raw,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True
        )
    except (DefusedXmlException, ParseError) as exc:
        raise InvalidXml("Invalid or unsupported XML") from exc

    if root.tag != "product":
        raise InvalidXml("Unexpected root element")

    return root
```

**Key points:**

- `forbid_dtd=True` rejects DOCTYPE when supported by the current library/API flags.
- `forbid_entities=True` rejects custom entity declarations.
- `forbid_external=True` rejects external entity references.
- `MAX_XML_BYTES` limits input size, **without replacing parser hardening**.
- `ParseError` and security errors map to a generic message; never return raw parser exceptions or XML content to clients.
- Post-parse checks still need **node count, depth, and text size limits**, plus schema/authorization per use case.
- Illustrative code requires installing and pinning/testing `defusedxml`.

Never assume all Python built-in parsers behave identically regarding XXE. Inspect **the exact library, version, and XML path**. Using an API designed for untrusted data avoids relying on hard-to-verify defaults.

## 23. Python/`lxml`: `resolve_entities=False` Is Not the Whole Policy

With `lxml`/libxml2, the XML parser exposes numerous options. Example **restricting external entity resolution**:

```python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False
)

root = etree.fromstring(xml_bytes, parser=parser)
```

Understand carefully:

- `resolve_entities=False` restricts entity reference replacement; **it does not necessarily mean all DOCTYPEs are rejected**.
- `load_dtd=False` avoids automatically fetching external DTDs in this parser context; does not replace XSD/XInclude/XSLT checks.
- `no_network=True` restricts network resource fetching; **it is not a policy blocking all local file references**.
- `huge_tree=False` avoids enabling limit-bypass mode for huge trees; **does not itself supply full business quotas**.
- The parser may **retain entity-reference nodes** or raise errors depending on content/settings, so application layers must not assume output equals expanded XML.
- If the contract forbids DTDs, ensure documents with DOCTYPE are **rejected per policy**, rather than hoping `resolve_entities=False` prevented everything.

For untrusted XML that **does not require `lxml`-specific capabilities**, prefer a parser blocking DTDs/entities directly like `defusedxml`. If `lxml` is required, test actual parser/DTD policy, forbid network/file resolution via a controlled resolver, and inspect all post-parse steps.

**Never enable `huge_tree=True` simply "to let large files parse"** without designing quotas and a threat model.

## 24. Java/JAXP: `DocumentBuilderFactory` Rejecting DOCTYPE

Java XML APIs expose separate factories per stage. DOM parser example under a **no-DOCTYPE policy**:

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class SafeXml {
    public static Document parse(byte[] xml) throws Exception {
        if (xml == null || xml.length == 0 ||
            xml.length > 128_000) {
            throw new IllegalArgumentException("Invalid XML size");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);

        // Specific feature commonly supported by Xerces/JAXP:
        // Reject any DOCTYPE from input.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );

        // Defense in depth; APIs/implementations may vary.
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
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

        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        DocumentBuilder builder = factory.newDocumentBuilder();

        // Do not provide an EntityResolver that opens arbitrary files/networks.
        return builder.parse(new ByteArrayInputStream(xml));
    }
}
```

**Important explanation:**

1. `disallow-doctype-decl` is a strong control when documents **need no DTD**; this is a common feature URI in compatible parsers, **not guaranteed across every JAXP provider**.
2. `external-general-entities`, `external-parameter-entities`, and `load-external-dtd` are additional defenses, while **prohibiting DOCTYPE** is the primary policy in this example.
3. `FEATURE_SECURE_PROCESSING` can activate provider limits; do not treat it as the sole defense against XXE/DoS.
4. `setExpandEntityReferences(false)` alters DOM representation behavior and **must not be treated as a complete anti-XXE measure** without the preceding settings.
5. `setXIncludeAware(false)` prevents XInclude processing when supported by the provider; inspect any other XInclude steps in the pipeline.
6. `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` forbid external DTD/schema access for APIs/providers honoring those attributes.
7. If a required `setFeature`/`setAttribute` **throws an unsupported exception**, **halt parser initialization** rather than catching and ignoring.
8. A secure `DocumentBuilderFactory` does not configure `SAXParserFactory`, `XMLInputFactory`, `SchemaFactory`, `TransformerFactory`, or third-party XML libraries.

The snippet assumes the Java runtime/provider supports those settings; real deployments must test on the target version and XML processing stack.

## 25. Java/SAX: Streaming Does Not Automatically Prevent XXE

SAX emits events during parsing rather than building a full DOM, saving memory for certain workloads. Yet if the SAX parser accepts DTDs/external entities, streaming **does not eliminate risk**.

Example SAX parser configuration when DTDs are unneeded:

```java
import javax.xml.XMLConstants;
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
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

// Create parser and parse size-bounded XML source.
// Never catch and ignore errors setting protective features.
```

An event handler can also accumulate all text in memory, so:

- Limit total events/nodes.
- Limit cumulative text length.
- Limit depth/attributes.
- Enforce timeouts/wall-clock budgets and rate limits.
- Reject DTDs even if the handler cares about only a few elements.

**Streaming is a memory-usage characteristic, not a substitute for XML parser policy.**

## 26. Java/StAX: Must Inspect `XMLInputFactory` Separately

StAX provides a pull-style streaming API, typically via `XMLInputFactory`. Properties may vary by provider/version.

Conceptual example:

```java
import javax.xml.stream.XMLInputFactory;

XMLInputFactory factory = XMLInputFactory.newFactory();

factory.setProperty(
    XMLInputFactory.SUPPORT_DTD,
    Boolean.FALSE
);
factory.setProperty(
    "javax.xml.stream.isSupportingExternalEntities",
    Boolean.FALSE
);

// Create XMLStreamReader only after required properties
// are verified to be supported in the actual runtime.
```

In deployment, you must:

- Verify the implementation **genuinely blocks DTD/external entities** across parse paths.
- Handle `IllegalArgumentException` for unsupported properties by failing closed.
- Set an `XMLResolver` rejecting external resource access if required by policy and supported by provider.
- Never assume DOM/SAX settings "carry over" to StAX.
- If separate validation/transforms are needed, configure and test those stages independently.

**Do not swap DOM for StAX and consider XXE solved**, since the sink remains an XML parser capable of DTD/external resource processing if enabled.

## 27. .NET: `XmlReaderSettings` Rejecting DTDs

In .NET, `XmlReaderSettings` can control parser behavior:

```csharp
using System;
using System.IO;
using System.Xml;

public static class SafeXmlReader
{
    public static XmlDocument Parse(byte[] raw)
    {
        if (raw == null || raw.Length == 0 ||
            raw.Length > 128_000)
        {
            throw new ArgumentException("Invalid XML size");
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersFromEntities = 1024,
            MaxCharactersInDocument = 200_000
        };

        using var input = new MemoryStream(raw);
        using var reader = XmlReader.Create(input, settings);

        var document = new XmlDocument
        {
            XmlResolver = null
        };

        document.Load(reader);
        return document;
    }
}
```

Key points:

- `DtdProcessing.Prohibit` rejects DTD/DOCTYPE within this `XmlReader` context.
- `XmlResolver = null` prevents the resolver from fetching external resources via this mechanism.
- `MaxCharactersFromEntities` limits characters generated from entity expansion per API semantics; when DTDs are prohibited this is a secondary defense.
- `MaxCharactersInDocument` bounds total processed characters, distinct from capping only input bytes.
- Constructing `XmlDocument` from a configured `XmlReader` is preferred over loading raw XML via an API with unverified defaults.
- Other .NET XML APIs or third-party serializers can behave differently; review all entrypoints.
- Runtime behavior can vary across .NET Framework/.NET versions; integration testing on the real target environment is mandatory.

The example uses modern C# syntax (`using var`). On older targets, adapt language/API syntax while maintaining the same **Prohibit DTD + no external resolver + limits** policy.

## 28. Parser Defaults Vary by Library and Version

A major risk in XML security is thinking: **"We use XML parser X, so XXE is off by default"**.

In reality, parameters also depend on:

- XML parser implementation / DOM / SAX / StAX backend.
- Runtime version and bundled XML libraries.
- Specific API options, including when hidden by wrappers.
- Validation modes, namespaces, and schema loaders.
- External entity resolvers, XML catalogs, and proxies.
- Post-parse transformation pipelines.
- Error handling and fallback logic.
- Behavior changes upon upgrading frameworks or deployment platforms.

**Configure explicitly and maintain regression tests**, rather than reading about "safe defaults" and extrapolating to every entrypoint.

If a parser does not support a critical requirement such as **reject DOCTYPE**, choose another parser or reject processing rather than silently dropping the setting.

## 29. Fetching XML from URLs and Resource Access: Two Distinct Layers

An application may receive a URL and fetch an XML document. That creates **two trust boundaries**:

```text
User-controlled URL
        |
        v
HTTP fetcher (SSRF risk)
        |
        v
Fetched XML bytes
        |
        v
XML parser (XXE/entity expansion risk)
        |
        v
Business logic
```

Even if the fetcher fetches only from an allowlisted domain, the XML response can still independently contain DOCTYPE/external entities. Conversely, a parser blocking XXE does not fix SSRF if the fetcher invokes out-of-policy URLs.

Defenses:

1. Avoid accepting arbitrary URLs when a resource ID can be used.
2. If fetching is required, enforce scheme/host/IP/redirect/DNS/network egress controls.
3. Bound response size, timeouts, and content types.
4. **Parse XML with a policy rejecting DTD/entities** as appropriate.
5. Control CPU/memory/concurrency.
6. Never pass data/paths from XML into another sink without validation.

An HTTP `200` status or `Content-Type: application/xml` does not prove the XML document is safe for the parser.

## 30. XML via Uploads, SOAP, and SAML

Entity expansion can appear in far more features than a `/parse-xml` endpoint:

- Uploading XML invoices, SVG diagrams, or metadata.
- SOAP messages / legacy enterprise integrations.
- SAML assertions or metadata.
- XML digital signatures and certificate-verification tools.
- RSS/Atom feeds.
- Office/document formats containing XML parts upon extraction.
- XML-based imports/exports or user configurations.
- Partner webhook payloads.
- Queues holding long-lived jobs containing XML.

### 30.1. SOAP/SAML

SOAP/SAML frameworks may hide internal parsers. Configuring one parser inside a controller **does not guarantee** the framework processes all XML under the same policy.

For SAML/XML Signature, additional requirements apply:

- Verify the **signature and exact signed element**.
- Prevent signature wrapping by binding identity/data strictly to the verified node.
- Check issuer, audience, destination, validity timestamps, and replay protection.
- Harden the parser **before** signature processing.
- Control XSD validation and external resources.

**XXE defense does not replace authentication/signature validation**, and a validly signed assertion does not mean the parser should be permitted to open external DTDs.

## 31. SVG and Browser XML Differ from Server XML Parsing

SVG is an XML-based language in many contexts, yet how a browser renders SVG differs from how a backend processes XML with a parser holding filesystem/network privileges.

If a system:

1. Accepts SVG files from users.
2. Parses SVG on the server with an XML parser.
3. Stores and renders the file/markup in a browser.

there are **multiple sinks**:

- **Server XML parser:** DTD/entities/XXE/entity expansion.
- **File/resource handling:** size, remote resources, embedded data.
- **Browser rendering:** active content, URLs, scripts/CSP, SVG sanitization, and context.

An XXE-free XML parser **does not automatically make SVG safe to embed inline in HTML**. Conversely, an HTML sanitizer does not resolve internal entity expansion if the backend already parsed the SVG earlier.

The design must select the right libraries and policies **at every step**, including if the system only rasterizes SVGs into images.

## 32. XML Input Size and Expanded Size Are Two Separate Budgets

Suppose an endpoint accepts at most **128 KB of XML bytes**:

```python
if len(raw_xml) > 128_000:
    reject()
```

This is a necessary input safeguard, yet **insufficient when entity expansion is permitted**.

Distinguish:

| Budget | Bounded Resource |
|---|---|
| Request bytes | Network upload/HTTP body |
| Decompressed XML bytes | Decompression prior to XML parser |
| Entity declaration count | Macro definitions inside DTD |
| Entity references | Number of parser entity substitutions |
| Expanded characters | Total generated content after expansion |
| Maximum nesting/depth | Entity and XML tree depth |
| DOM node count | Allocated objects |
| Attribute count/length | Per-element metadata size |
| Parse wall-time | CPU/blocking/I/O duration |
| Process memory/CPU/PIDs | Execution environment quotas |
| Concurrent jobs | System-wide impact |

When receiving compressed files containing XML, account for **both decompression expansion** and XML entity expansion. These are two independent mechanisms that can compound.

**No single metric like `Content-Length` can replace the entire budget table.**

## 33. Streaming Can Reduce Memory, But Is Not a Silver Bullet

SAX/StAX/streaming parsers avoid holding an entire DOM, especially for large XML. However:

- The parser can still process DTDs/entities before emitting events.
- The handler can accumulate all text/events in a list.
- Entity expansion can emit massive event/text streams.
- An external resolver can perform HTTP/file I/O before the handler gets a say.
- Depth, attributes, and node counts can still cause overload.
- Streaming does not enforce schemas/authorization.

A secure streaming pipeline must **reject DTDs** if unneeded, cap total text/element counts, enforce timeouts, and structure handlers to avoid unbounded state.

If the domain legitimately needs huge XML, separate **valid payload size** from **maximum tolerable resource consumption**, and test on representative datasets rather than arbitrarily loosening parser limits.

## 34. Entity Expansion and XML Data Canonicalization

An XML value can be represented using entities/character references, making post-parse text differ from raw bytes:

```xml
<name>A &amp; B</name>
```

In raw XML source, the string contains `&amp;`; post-parse, the text value is `A & B`. This impacts:

- Pre-/post-parse validation.
- String lengths/character counts.
- XML digital signatures/canonicalization.
- Logging/auditing.
- Comparisons of identifiers/URLs.
- Downstream use of XML text in XPath, SQL, or HTML.

**Do not compare raw XML source with regex** to decide business authorization. Parse using a secure policy and validate the **values returned by the XML parser**, after ensuring the parser cannot produce unbounded expanded content.

Simultaneously, parsed string content **must never become raw XML source** in a subsequent step. Concatenating it into templates/raw XML queries and re-parsing creates **second-order injection**.

## 35. Second-Order Entity Expansion via Stored Data

A document may be received, saved, and parsed only later by a background job:

```text
HTTP upload XML
       |
       v
Object storage / database
       |
       v
Scheduled import job
       |
       v
Different XML parser than initial check
       |
       v
Entity expansion / external load
       |
       v
Report, export, or API output
```

An anti-pattern is an upload endpoint checking only `Content-Type`/file extension before storing XML, while a later worker uses an XML library with DTDs/entities enabled.

Defenses:

1. Identify **every place XML is parsed**, including imports, previews, reports, and migrations.
2. Enforce identical security policies across different entrypoints.
3. Validate at **time of use**, including legacy data already stored in DBs/queues.
4. Never pass stored raw XML to a broader-privilege renderer/validator.
5. Isolate workers under low-privilege OS accounts with narrow network/FS scopes.
6. Add integration tests covering upload → queue → worker → output.
7. Record provenance and parser versions/settings to detect unexpected changes.

Data stored via SQL parameterization **does not automatically become trustworthy for an XML parser**.

## 36. Testing Entity Expansion: Safe and With Clear Oracles

A responsible test suite should use:

- Small XML fixtures without DTDs.
- A fixture with a **very small DOCTYPE** and simple internal entity.
- A fixture with an **external reference pointing to a dummy test resource** with network/file resolution monitored/blocked.
- Malformed XML variants.
- Document sizes right around input size/element count boundaries.
- A mock resolver recording if the parser **attempts** to open external resources.
- Runtimes/containers with quotas and no sensitive data.
- Timeout/memory tests on bounded payloads, never real bombs.

**Good oracle for APIs not needing DTDs:**

1. Basic XML without DTDs parses into expected data.
2. XML containing DOCTYPE/custom entities is **rejected prior to business logic**.
3. Zero callbacks or requests reach the external resolver.
4. Zero files outside the workspace are read.
5. Zero abnormal text amplification occurs.
6. Error responses leak no XML source, secrets, file paths, or stack traces.
7. Concurrency/resource quotas prevent one client from monopolizing the service.
8. Secondary parsers in schema validation/transforms do not re-enable external loading.

A test checking only that "the test file's contents did not appear" can miss **blind external fetches** or expansion DoS. Measure **behavior/capabilities**, not just string output.

## 37. Test Matrix by Input Group

| Test Case | Goal | Expectation Under DTD-Prohibiting Policy |
|---|---|---|
| Normal XML | Positive control | Parses and validates correctly |
| `&amp;`, `&lt;` | Predefined entities | Decodes into proper text |
| `&#65;` | Numeric character reference | Parses as `A` |
| Empty XML | Input validation | Rejected |
| Mismatched XML tags | Well-formedness | Controlled rejection |
| Empty DOCTYPE | DTD policy | Rejected |
| Small internal entity | Custom entity policy | Rejected |
| Small 2-level internal entity | Expansion policy | Rejected |
| Dummy external general entity | XXE policy | Rejected, no fetch |
| Dummy external parameter entity | DTD external access | Rejected, no fetch |
| Dummy external DTD subset | DTD loader | Rejected, no fetch |
| Undeclared entity | XML well-formedness | Rejected |
| XML with CDATA containing entity text | CDATA semantics | Parsed literally if no DOCTYPE |
| XML with many elements/depth | Structural limits | Rejected when exceeding quota |
| XML exceeding max bytes | Upload limit | Rejected prior to parse |
| Wrong charset/invalid XML chars | Encoding/well-formedness | Rejected |
| Compressed XML with huge decompressed size | Decompression budget | Rejected pre-parse or in pipeline |
| XML from queue/DB storage | Second-order path | Same parser policy applied |
| Schema import URL | Stage-specific resource policy | No fetch outside allowlist |
| XInclude element | Independent processing | Not auto-resolved if disabled |
| Output into HTML/SQL/XPath | Secondary sink | Encoded/bound per new context |

External fixtures **must never use URIs pointing to real/sensitive resources**. Use an instrumented mock resolver or a local test server holding no sensitive data inside an authorized environment.

## 38. Python `pytest`: Testing Parser DOCTYPE Rejection

Using `parse_product_xml` from Section 22:

```python
import pytest

def test_regular_xml_parses():
    root = parse_product_xml(
        b"<product><name>A &amp; B</name></product>"
    )

    assert root.tag == "product"
    assert root.findtext("name") == "A & B"

def test_dtd_is_rejected():
    xml = b"""<!DOCTYPE product [
      <!ENTITY label "demo">
    ]>
    <product><name>&label;</name></product>"""

    with pytest.raises(InvalidXml):
        parse_product_xml(xml)

def test_empty_and_oversize_are_rejected():
    with pytest.raises(InvalidXml):
        parse_product_xml(b"")

    with pytest.raises(InvalidXml):
        parse_product_xml(b"x" * 128_001)

def test_wrong_root_is_rejected():
    with pytest.raises(InvalidXml):
        parse_product_xml(b"<other />")
```

The DTD fixture contains only a tiny literal entity; the goal is confirming the **DTD rejection policy**, not creating resource pressure.

In unit tests, `fromstring` raising the right exception is a good signal. Still, **integration tests** are required to ensure real code does not invoke another parser at endpoints/workers.

## 39. Java JUnit: Testing DTD Blocking with Harmless XML

JUnit 5 example (assuming `SafeXml.parse` from Section 24):

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

class SafeXmlTest {
    private static byte[] utf8(String xml) {
        return xml.getBytes(StandardCharsets.UTF_8);
    }

    @Test
    void acceptsSimpleXml() throws Exception {
        var doc = SafeXml.parse(
            utf8("<product><name>Demo</name></product>")
        );
        assertEquals("product", doc.getDocumentElement().getTagName());
    }

    @Test
    void rejectsSmallDoctype() {
        String xml = "<!DOCTYPE product [" +
                     "<!ENTITY label 'Demo'>" +
                     "]><product>&label;</product>";

        assertThrows(Exception.class, () -> SafeXml.parse(utf8(xml)));
    }

    @Test
    void rejectsOversizedBytes() {
        byte[] bytes = new byte[128_001];

        assertThrows(
            IllegalArgumentException.class,
            () -> SafeXml.parse(bytes)
        );
    }
}
```

This illustrative test focuses on **DOCTYPE rejection**. In production projects, assert the specific exception class per wrapper contract and verify zero resource resolution, preventing a test from passing due to an unrelated error.

If a provider does not support required feature URIs, initialization/parse tests must fail clearly instead of switching to a less secure parser.

## 40. Integration Tests: Look Beyond Text Output

For an endpoint accepting XML:

```text
POST /imports/xml
Content-Type: application/xml
Body: untrusted XML
```

An integration test must confirm:

1. Body limits at the reverse proxy and server are actually enforced.
2. The service uses the hardened parser, with **no unsafe parse fallback branch**.
3. DOCTYPE/custom entities are rejected even when XML is otherwise business-valid.
4. Zero network/file resolver callbacks occur when input points to dummy test targets.
5. Errors map to generic responses per API contract (typically `400`/`422` for malformed/unsupported input), without leaking stack traces.
6. Zero **partial** records/artifacts are persisted after parse failure.
7. Post-parse validation/XSLT/XPath operations trigger no separate resource fetches.
8. Multiple concurrent malformed requests do not stall workers or exhaust memory.
9. Request IDs, metrics, and error classes are logged safely.
10. File uploads/queues/background imports apply identical handling to the endpoint.

To inspect abnormal resolver calls, use a **mock/stub resolver** or a local test harness with egress deny; never use production systems to test sensitive resource fetches.

## 41. Property-Based and Malformed XML Tests

Property-based/fuzz tests help uncover parser paths missed by manual fixtures:

- DOCTYPE with a small internal subset.
- Undeclared named entities.
- Valid/invalid character references.
- Attribute values containing predefined entities.
- XML declaration/encoding variants.
- Differing namespace prefixes.
- Deeply nested elements, kept **low-bounded** in tests.
- Many small attributes within quotas.
- Comments, CDATA, processing instructions.
- Whitespace/newlines/control chars per XML spec.
- XML 1.0/1.1 declarations if supported by API.
- Wrong input types, empty bytes, invalid UTF-8 when UTF-8 is declared.

A property for parsers **disallowing DTDs**:

```text
For every accepted document:
  no DOCTYPE / custom entity declarations are present
  no external resource is fetched by the parser
  output respects schema and resource budgets
  data remains data at downstream sinks

For every disallowed document:
  parsing fails safely before business side effects
```

Fuzzers require **seeds**, test-case/time limits, timeouts, and quotas. When a failing case appears, save a minimized version as a regression fixture.

**Never fuzz by attempting to create giant entity bombs** on shared hosts; testing DTD rejection with small samples is both more effective and safer.

## 42. Response Errors, Logging, and Observability

An XML parser exception can contain:

- DTD/entity/URI details.
- Absolute file paths, hostnames, or schemes.
- Portions of the XML document (potentially private data).
- Parser/library versions and stack traces.
- Error line/column numbers or implementation details.

Example never to return from a public API:

```python
try:
    return parse_product_xml(body)
except Exception as exc:
    return {"error": str(exc), "xml": body.decode()}, 400
```

Instead:

```json
{
  "error": {
    "code": "INVALID_XML",
    "message": "The XML document is invalid or unsupported.",
    "requestId": "opaque-request-id"
  }
}
```

Internal logs should record **error category, parser policy ID, endpoint, request ID, input size, elapsed time**, and quota metrics. Avoid writing raw XML, external URIs containing tokens, secrets, or stack traces into broadly accessible log channels.

**Logs are also an output sink.** If a dashboard renders raw parser messages as HTML or input feeds into an LLM/agent, contextual output encoding and privilege boundaries remain required.

## 43. Resource Limits, Timeouts, and Multi-Tenant Isolation

An overloaded parser can render an entire API node unavailable to other users. Alongside parser controls, maintain:

- Per-request body/attachment size limits.
- Time budgets across the XML parse/validation/transform pipeline.
- Worker/container memory/CPU quotas.
- Per-tenant rate and concurrency limits.
- Queue capacity, max retries, and dead-letter handling.
- Caps on XML document count inside a batch import.
- Ceilings on decompressed bytes when accepting ZIP/gzip.
- Cancellation/cleanup on timeout.
- Monitoring of error rates, CPU/memory, and anomalies in XML size/parse duration.

**HTTP-layer timeouts do not guarantee stopping parser CPU work** if the worker continues running. Design cancellation or process/container isolation when data is highly adversarial.

A job failing to parse after partial writes requires rollback/reconciliation. Entity expansion defense does not replace transaction semantics.

## 44. File Read Privileges, Network, and Blast-Radius Reduction

An XML parser does not need permission to read secret files or make arbitrary network calls just to process an XML invoice. Least-privilege design:

| Capability | Desired Default |
|---|---|
| Read XML input | Only data brokered for the job |
| Read local files | Only approved internal schemas/fixtures/assets |
| Outbound network | Deny if unneeded; allowlist when fetching is mandatory |
| Cloud/DB credentials | Omit from parser worker if unneeded |
| Workspace | Isolated temp path, read/write quotas |
| Process identity | Non-root, dedicated account |
| XML external resolver | Deny; or narrowly scoped trusted catalog |
| XML output | Schema/size validation, no raw internals leaked |
| Logs | Redaction, length limits, and access controls |

If a parser bug or XXE bypass exists, narrow privileges shrink impact. However, **sandboxing alone without fixing parser policy** still allows internal expansion DoS within quotas, causing worker unavailability.

A system may need to separate an **XML parsing service** from the web API process to keep one request from consuming all threads/memory of the main application.

## 45. Case Study: Importing Partner XML Invoices

### Background

A service receives XML invoices over HTTP from partners and inserts them into a database. Legacy flow:

```text
Partner upload XML
      |
      v
Reverse proxy receives body
      |
      v
Controller invokes default XML parser
      |
      v
Schema validation
      |
      v
Database insert
```

The team noticed small requests could still cause abnormal worker CPU/memory spikes when the parser processed custom DTDs. Meanwhile, validation occasionally fetched additional schemas using URIs extracted from documents.

### Root Causes

1. The parser had no explicit policy regarding DOCTYPE.
2. Internal entity expansion was unbounded.
3. External DTD/entity settings had not been thoroughly reviewed.
4. Network controls were inconsistent across environments.
5. Upload size was limited, without considering expanded size.
6. The schema resolver had privileges to fetch external sources.
7. Parsing and validation ran inside the shared web process without dedicated budgets.
8. Tests covered only valid XML invoices, lacking DTD/negative cases.

### Improved Design

- Invoice contracts **need no DTD**, so reject every DOCTYPE.
- Parser wrapper uses verified hardening settings; application code cannot instantiate arbitrary new XML parsers.
- Schemas are pinned in trusted deployment/registries and never load document-requested URIs.
- Cap body bytes, XML structure/field lengths, parse time, and worker resources.
- Separate parse/import workers from the request-handling process when isolation is needed.
- Database inserts occur only **after parse + schema/authorization succeed**, with transactions/rollbacks.
- Verify tenant/partner identity before accepting invoices; the parser never reads out-of-scope files/networks.
- Errors return `INVALID_XML`; details go to structured logs with access controls and redaction.
- Add unit/integration tests and regression fixtures targeting the runtime parser.

### Final Verification Suite

| Test | Expectation |
|---|---|
| Standard XML invoice without DTD | Parsed, validated, imported |
| `&amp;` in customer name | Text preserved accurately |
| Empty DOCTYPE | Rejected |
| Small literal internal entity | Rejected |
| External entity/DTD test URI | Rejected, zero resource fetches |
| XML exceeding body limit | Rejected before parsing |
| XSD import outside allowlist | Not fetched |
| Previously stored queue file | Enforces same parser policy as upload |
| Multiple concurrent bad requests | Other workers/tenants continue within quotas |
| Schema-invalid XML | Zero partial data written |
| Parser exception | No source/paths/secrets leaked |
| Runtime/parser library update | Regression tests continue passing |

**Case study takeaway:** the fix is not "give the parser more memory", but **restricting parser privileges, reducing capabilities, and metering processing costs across layers**.

## 46. Common Misconceptions

### "XML containing `&amp;` has dangerous entity expansion"

No. Predefined entities are part of standard XML. Danger lies in unpermitted **entity declarations/custom expansion/external resources**.

### "Disabling networking stops all XML bombs"

No. Internal entity expansion can cause DoS without touching the network.

### "Disabling external general entities is enough"

No. Internal expansions, external parameter entities, and external DTD loads still require separate policy/parser controls.

### "Enabling the secure processing flag finishes the job"

Not necessarily. `FEATURE_SECURE_PROCESSING` and similar flags vary in semantics and provider limits. When DTDs are unneeded, **rejecting DOCTYPE** is simple and strong; resource budgets remain necessary.

### "SAX/StAX streaming doesn't need DTD blocking"

False. Streaming does not eliminate DTD/entity syntax or external resolvers. Parsers/handlers can still exhaust resources.

### "XML under 100 KB cannot cause DoS"

False if custom expansion or resource-heavy XML structures are allowed. Input size and expanded size differ.

### "XSD validation will catch XXE"

No. Entity resolution can occur before schema validation; schema loaders also have their own external resource policies.

### "Just escape `&` in input"

No. XML entities have standard semantics; blindly modifying characters can break valid XML. Parser settings and data contracts are required.

### "XInclude is a type of entity"

No. XInclude is a separate processing mechanism. Disabling DTDs does not guarantee disabling XInclude/XSLT/schema resource loading.

### "If the parser returns no sensitive data in output, there is no XXE"

No. The parser may still probe network endpoints or local files without echoing output. Inspect external resolver behavior and effective permissions.

### "XML files from the DB are trusted"

No. Second-order XXE/entity expansion can occur in workers when previously stored data was saved without proper parser policies.

### "One safe parser in a controller suffices for the whole system"

No. Inventory parsers across uploads, queues, imports, XSLT, schema validation, SAML/SOAP frameworks, and downstream tools.

## 47. Entity Expansion Defense Implementation Checklist

- [ ] Identified every XML ingestion path: HTTP, uploads, queues, SOAP/SAML, SVG, imports/exports, background jobs.
- [ ] Confirmed whether business contracts genuinely require DTDs/custom entities.
- [ ] For XML not needing DTDs, the parser **rejects DOCTYPE**.
- [ ] Disabled external general entities, external parameter entities, and external DTD loading where supported by the API.
- [ ] Disabled XInclude if unneeded; audited post-parse XInclude steps.
- [ ] Parser configuration is applied **before parsing**, never after constructing a DOM/stream.
- [ ] Unsupported mandatory security settings are not silently ignored.
- [ ] Tested the actual parser/provider version; never relied on defaults or docs from another engine.
- [ ] Controlled external XSD/schema imports/includes, XSLT stylesheets/documents, and resolvers.
- [ ] Did not rely on `setExpandEntityReferences(false)` as the sole XXE protection.
- [ ] Enforced limits on XML bytes, decompressed bytes, and post-parse text sizes.
- [ ] Enforced limits on entity count/expanded characters/depth if protocol mandates DTDs.
- [ ] Enforced limits on element depth/node/attribute counts and field lengths.
- [ ] Configured timeouts, CPU/memory budgets, worker concurrency, and rate limits.
- [ ] Omitted unnecessary filesystem/network/DB secrets from parser workers.
- [ ] External resolvers cannot open arbitrary resources from XML-supplied URIs.
- [ ] Positive control tests: DTD-free XML, `&amp;`, and numeric character references still parse properly.
- [ ] Negative control tests: DOCTYPE, small internal entities, and external general/parameter DTDs are blocked.
- [ ] External resource tests use bounded mocks/local fixtures without reading real files or making unauthorized requests.
- [ ] Tested malformed XML, encodings, empty/oversized inputs, and error responses.
- [ ] Tested zero partial DB writes or artifact publication when parsers fail.
- [ ] Tested XML from queues/legacy DB records, import workers, and schema/XSLT stages.
- [ ] Parser errors never leak file paths, stack traces, DTD source, secrets, or raw XML.
- [ ] Parsed XML text entering SQL/XPath/HTML/templates is bound/encoded per sink context.
- [ ] For SOAP/SAML, separately verified signatures, identities, issuers/audiences, and replay protection.
- [ ] Regression tests run when upgrading JDK/.NET/Python/`lxml`/`defusedxml`/frameworks/libraries.
- [ ] For highly adversarial XML sources, considered isolated parser workers and OS limits.

## 48. Relationship to Other Injection Classes

Entity expansion is an example of **data controlling interpreter capabilities**. The mechanism resembles other trust boundaries, though defenses must fit the exact parser:

| Category | Parser/Sink | Primary Risk | Core Defense |
|---|---|---|---|
| **XML entity expansion** | XML DTD/entity processor | CPU/memory amplification, DoS | Reject DTDs, restrict expansion and quotas |
| **XXE** | XML external entity/DTD resolver | File/network access, SSRF, leaks | Disable external resolution, deny resolvers |
| **XPath/XQuery injection** | XML query evaluator | Data becomes expression | Variable binding, query templates |
| **XSLT/schema resource loading** | XML transform/validation pipeline | Out-of-policy resource fetches | Trusted resolvers/catalogs, restrict imports |
| **SQL injection** | SQL query parser | Alters query structure | Parameterized queries, identifier allowlists |
| **NoSQL injection** | NoSQL operator/aggregation DSL | Out-of-contract operator trees | Schema/DSL allowlists |
| **OS command injection** | Shell interpreter | Strings become commands | Separate executable/argv, avoid shell concatenation |
| **Argument injection** | CLI option parser | Data becomes options/subcommands | Fixed option grammar, operand validation |
| **LDAP injection** | LDAP filter/DN grammar | Alters filter/entry path | Filter arguments/escaping, DN builders |
| **Template injection/SSTI** | Server template engine | Data becomes template code | Trusted template sources, context data |
| **XSS/HTML injection** | Browser HTML/JS/DOM | Text becomes active markup/script | Output encoding, safe DOM APIs |
| **Prompt injection** | LLM/agent/tool orchestration | Untrusted content becomes instructions | Source separation, tool schemas, authorization |

Multi-step chains can occur: an XML entity expands into a string, that string is concatenated into an XPath expression, and then placed into an HTML response. **Blocking entity expansion does not automatically block XPath injection or XSS**; every downstream sink requires its own parameterization/output encoding.

## 49. Summary

**Entity expansion** is the XML parser mechanism that replaces entity references with corresponding content. By itself it is an XML feature, yet **custom internal entities can sharply inflate content**, and **external entities/DTDs can expose unintended file/network access** if the parser is configured insecurely.

For most XML APIs not needing DTDs, the clear and strong policy is **rejecting DOCTYPE**, disabling external entity/DTD resolution, and enforcing **limits on size, structure, time, CPU, memory, and concurrency**. If a protocol mandates DTDs, use trusted resolvers, restricted capabilities, and tighter limits/tests — never just a single "secure processing" flag.

When testing, prioritize **small fixtures, clear oracles, and isolated environments**: basic XML with predefined entities must succeed; out-of-contract DOCTYPE/custom expansion/external resolution must be rejected; errors must neither leak data nor produce side effects. Secure design must protect **initial parsing, schema/XSLT/XInclude stages, stored data, and downstream sinks**. That is how entity expansion is controlled as part of context-aware injection prevention.
