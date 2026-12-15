# XML entity limit — limiting XML entity expansion to prevent DoS and injection

> **Chapter:** Performance and DoS  
> **Lesson:** XML entity limit  
> **Module:** SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION  
> **Scope:** Resource-exhaustion attacks when XML parsers process entities and DTDs; preventing XML Entity Expansion (XEE), related XXE risks, parser configuration, byte/character/depth/time limits, testing, and safe operations. This sits within application security for injection prevention: untrusted input must not decide the syntax, resources, or privileged actions of an interpreter.

## Learning objectives

After this lesson, you will be able to:

1. Explain **XML entities**, **entity declarations**, **entity references**, **DTDs**, and general, parameter, internal, and external entities.
2. Describe how **entity expansion** works and why a small XML payload can generate massive intermediate output and cause **CPU/memory exhaustion**.
3. Distinguish XML Entity Expansion DoS from **XML External Entity (XXE)**, SSRF, file disclosure, quadratic expansion, input-size DoS, and depth DoS.
4. Identify **layered limits**: raw request bytes, decompressed bytes, entity count, expanded character count, max entity size, document chars, tree depth, node count, time, and concurrency.
5. Prefer **disabling DTD/custom entity processing** when unneeded; enforce resolver policies and safe parsing APIs.
6. Recognize the difference between **entity expansion limits** and **document-size limits**, and why one limit alone is insufficient.
7. Review version-specific configuration across Java/JAXP, .NET `XmlReader`, Python/`defusedxml`, `lxml`, Go `encoding/xml`, Node XML libraries, and libxml2/PHP.
8. Design non-destructive tests covering valid predefined entities, rejected DTDs, boundary inputs, nested XML, compressed payloads, and parser concurrency.
9. Measure performance/DoS effects safely and integrate telemetry, alerting, and regressions into CI/CD.
10. Prepare an incident-response playbook when an XML parser is abused or protective settings regress.

## 1. What is an XML entity?

XML supports **entity references** to represent characters or text fragments within a document. Five familiar **predefined entities**:

| Reference | Decoded value | Example |
| --- | --- | --- |
| `&amp;` | `&` | `A &amp; B` |
| `&lt;` | `<` | `&lt;tag&gt;` |
| `&gt;` | `>` | Text containing closing brackets |
| `&quot;` | Double quote | Quoted XML attribute |
| `&apos;` | Single quote | Quoted XML attribute |

Beyond predefined entities, an XML document can contain a **DTD** declaring custom entities. For example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE greeting [
  <!ENTITY team "Engineering Team">
]>
<greeting>Hello, &team;!</greeting>
```

In a parser supporting DTD/entity expansion, `&team;` can be replaced with `Engineering Team`. That is an intentional XML feature, not an attack by itself.

**The security issue** arises when an untrusted source is allowed to define or reference entities that multiply parser work or direct the parser toward external resources.

## 2. What role does an XML DTD play?

A **Document Type Definition (DTD)** defines element/attribute structure and entities. A DTD can reside in:

- **Internal subset:** directly inside `<!DOCTYPE ... [ ... ]>`.
- **External subset:** the document references an external DTD source.
- **Combined:** both internal and external subsets.
- **Parameter entities:** used inside DTD processing itself, distinct from general entities used in document content.

Systems accepting XML for invoices, webhooks, configurations, or SOAP payloads **rarely need callers to supply custom DTDs**. Without a clear business requirement, **rejecting DTDs is a strong starting point**: it eliminates both entity expansion bombs and many XXE paths.

**Not all XML parsers support DTDs identically.** Some ignore DTDs, some partially process them, and some fetch external DTDs depending on configuration. Consult official documentation for your **exact library version and API**, not just the programming language.

## 3. General, parameter, internal, and external entities

| Category | Description | Risk if parser allows unchecked |
| --- | --- | --- |
| General entity | Referenced in document content | Inflates text/nodes after expansion |
| Parameter entity | Referenced inside the DTD | Can amplify work during DTD parsing |
| Internal entity | Value declared inside the document/DTD | Nested expansion, CPU/memory exhaustion |
| External entity | Value references a URI/external resource | XXE, SSRF, local file read, slow network |
| Predefined entity | The five standard XML references | Needed for basics, yet decoded document chars still need limits |
| Numeric character reference | `&#65;`, `&#x41;` | Each reference decodes to a character, affecting decoded text size |

These categories **are not mutually exclusive**: a general entity can be internal or external, and parameter entities can live in internal or external DTDs.

A defense that only **"blocks external entities" is not enough** if internal entities can still expand excessively. Conversely, disabling expansion while allowing external DTD resolution can still create network/file access risks.

## 4. How does XML entity expansion work?

Starting from a single entity:

```xml
<!DOCTYPE note [
  <!ENTITY topic "Security">
]>
<note>Topic: &topic;</note>
```

The parser transforms the document text into:

```text
Topic: Security
```

An entity can reference another entity:

```xml
<!DOCTYPE sample [
  <!ENTITY a "x">
  <!ENTITY b "&a;&a;">
]>
<sample>&b;</sample>
```

This is a **tiny illustrative example** showing the mechanism. When nested references span multiple levels, generated characters can become **orders of magnitude larger** than the raw input bytes.

### Resource consequences

- The parser must resolve references and declarations.
- Expanded content can grow huge.
- DOM/tree builders allocate objects and buffers.
- Validators, XPath, transformers, and serializers re-process expanded text.
- Applications may write bloated output into logs, caches, or databases.

**A 64 KiB cap on the HTTP request does not guarantee only 64 KiB of data after XML expansion.**

## 5. XML Entity Expansion (XEE) attacks

**XML Entity Expansion (XEE)** abuses entity resolution to multiply operations or text far beyond the input payload size. Once CPU/memory budgets are exceeded, the application slows down, aborts requests, loses availability, or degrades neighboring users.

A classic family of examples is called **"Billion Laughs"** to illustrate how nested expansion can grow output rapidly. This lesson **does not provide large-scale expansion payloads**; the key is understanding exponential growth and stopping it at the parser boundary.

Attack conditions typically require:

1. The system accepts XML from a low-trust caller.
2. The parser processes DTDs and internal entity declarations.
3. Entity references are decoded/expanded without effective bounds.
4. The sender can trigger enough parse duration or concurrency to exceed budgets.

**The mere presence of `<!DOCTYPE` does not mean exploitation succeeded**: the parser may reject DTDs before expansion or enforce effective caps.

## 6. Exponential growth: why short XML becomes huge data

Suppose an entity at level \(k\) references an entity at level \(k-1\) **\(r\)** times. With base length \(L_0\):

\[
L_k=r \times L_{k-1}=r^k L_0
\]

If \(r=4\) and \(k=5\), one entity produces \(4^5=1,024\) copies of the base string before overhead. Adding just a few more levels expands output far faster than DTD lines grow.

### Two things to separate

- **Original file size** grows slightly per added declaration level.
- **Post-expansion work/memory** can grow with the total resolved references.

In practice, parser caps, lazy expansion, caching, or lack of entity support may cause the app to **reject early**. Thus the formula models the risk rather than predicting exact memory usage of a particular parser.

```mermaid
flowchart TD
  A[Base entity: L0 chars] --> B[Each level references previous r times]
  B --> C[Level k: r^k x L0 chars]
  C --> D[CPU, heap, and downstream output grow]
  E[DTD disabled] --> F[Rejected before expansion]
  G[Entity count/total character quota] --> H[Rejected inside parser before resource exhaustion]
  F -. prevents .-> D
  H -. bounds .-> D
```

## 7. How quadratic blowup differs from nested expansion

A variant needs no deep nesting: declare **one entity containing relatively long text**, then reference it repeatedly.

Model:

\[
\text{expanded chars} \approx \text{entity size} \times \text{reference count}
\]

With both a large entity and many references, cost grows steeply even though **entity nesting depth is low**. Hence limiting **entity depth alone** is incomplete protection.

Useful knobs:

- Maximum individual entity size.
- Maximum number of entity expansions/references.
- Maximum total expanded characters.
- Maximum document characters.
- CPU/time/resource limits.
- DTD disabled altogether when unneeded.

**Do not block only one known nested entity pattern.** Cap total work regardless of which expansion topology a payload picks.

## 8. XML Entity Expansion vs XML External Entity (XXE)

| Topic | XEE / entity expansion DoS | XXE / external entity |
| --- | --- | --- |
| Mechanism | Amplifies text/work | Parser loads or includes external resources |
| Can source be internal DTD only? | Yes | External resource is central |
| Primary impact | CPU/memory/availability | File disclosure, SSRF, internal data, sometimes DoS |
| First defense | Disable DTD/entity expansion when unneeded | Disable external DTD/entities/resolvers |
| Additional limits | Total expansions/chars/size/depth/time | Network/file resolver policy, egress controls |
| One shared fix? | Rejecting DTD blocks many paths of both | Rejecting DTD blocks many paths of both |

XXE can **also** cause DoS—for instance, fetching slow network endpoints or huge files. However, **blocking network access** does not stop an internal DTD from triggering an entity expansion bomb.

**Protection must cover both internal entity limits and external resource resolution.**

## 9. Typical trust boundaries

```mermaid
flowchart TD
  A[Untrusted XML request / file / message] --> B[Ingress raw byte limit]
  B --> C[Decompression byte + ratio limits]
  C --> D{DTD needed?}
  D -->|No| E[DTD disabled + external resolution denied]
  D -->|Yes, approved profile| F[Strict DTD/entity budgets + resolver allowlist]
  E --> G[XML parser with resource constraints]
  F --> G
  G --> H[Schema / semantic validation]
  H --> I[Business logic]
  I --> J[DB / DOM / transform / log / response]
  K[CPU, memory, time, concurrency quotas] --> G
  L[AuthN/AuthZ + monitoring] --> I
```

**Source:** XML can arrive via HTTP, SOAP, file uploads, message queues, webhooks, stored database text, or tool outputs.

**Sink:** An XML parser is only one interpreter. Parsed results may flow into XPath/XSLT/HTML/SQL/processes/AI tools; downstream boundaries still require binding, encoding, and authorization.

## 10. Choosing a policy: do you really need DTDs?

Before tuning limits, ask:

1. Does the protocol or schema actually require `DOCTYPE`?
2. Do senders need **custom entities**, or only `&amp;`/`&lt;` and numeric references?
3. Is the app relying on an external DTD for validation?
4. Can local XML Schema/XSD packaged with the application replace external fetches?
5. Is there a trusted supplier with a fixed document profile/version?
6. Can documents be normalized/converted to a DTD-free format before reaching downstream parsers?
7. Does any pipeline stage automatically enable XInclude or external XSLT documents?
8. What happens when the parser **rejects** a previously accepted document?

**Default recommendation:** When business logic does not require it, **reject DTDs**, disable external entities/resolvers, and apply input/runtime quotas. Disabling DTDs does not break XML's five predefined entities or numeric character references.

If business workflows genuinely require DTDs, design a **bounded exception profile** and test it on the exact runtime.

## 11. Safe parser configuration cannot rely on a single flag

Several flags sound equivalent yet control different behaviors:

- `resolve_entities`: are entity references replaced with content?
- `load_dtd`: is an external DTD fetched/loaded?
- `no_network`: is network access blocked?
- `external_general_entities`: are external general entities processed?
- `external_parameter_entities`: are external parameter entities processed?
- `secure_processing`: which implementation-specific limits does it apply?
- `huge_tree` or similar: does it relax parser safety limits?
- `expandEntityReferences`: how DOM represents entity references—**not sufficient protection on its own**.

Each parser and version has distinct semantics. **Safe configuration requires a target policy, exact APIs, and regression tests**—never copy a list of flags assuming every library honors them identically.

## 12. Limit measurement units must be defined explicitly

| Limit | Common unit | Pitfall if confused |
| --- | --- | --- |
| Raw request limit | Bytes | Does not measure output expansion |
| Decompressed body limit | Post-decompression bytes | HTTP compression bomb |
| Entity expansion count | Number of expansions/references | A single entity can still be huge |
| Individual entity limit | Characters/bytes per parser | One giant declaration |
| Total entity size | Total expanded chars/bytes | Must know what the limit actually counts |
| Document character limit | Characters read/produced by parser | Not identical to UTF-8 bytes |
| XML element depth | Nested element levels | Differs from entity reference depth |
| Nodes/attributes count | Element/attribute counts | DOM memory consumption |
| Parse timeout | Time | Synchronous parsers may be hard to cancel immediately |
| CPU/memory quota | CPU time, memory bytes | Caps per-process/tenant impact |
| Concurrency | Simultaneous requests/parsers | Aggregate DoS |
| Downstream output | Transformed XML bytes/nodes | Post-parse inflation |

**Library-enforced limits may count UTF-16 code units, code points, bytes, or "replacement nodes."** Verify the documentation and test at boundaries.

## 13. A size cap on the XML file alone is not enough

Suppose a system caps request bodies at 1 MiB:

```text
Raw XML request bytes   <= 1 MiB
XML entity-expanded text >> 1 MiB (if unbounded)
DOM / XPath / serializer  can consume even more memory
```

Therefore you need at least:

- **Ingress layer:** reject oversized bodies before unbounded buffering.
- **Decompression layer:** cap inflated bytes and ratios where applicable.
- **XML parser layer:** DTD/entity policy and expanded document limits.
- **Application layer:** schema, node/depth limits, timeouts.
- **Worker/process layer:** memory/CPU/concurrency budgets.
- **Output layer:** cap result sizes, logs, and cached representations.

**Layers reinforce one another**; one layer's limit does not make another redundant.

## 14. Expansion ratio is not a sufficient blocking metric

A rule checking only:

```text
expanded_size / raw_size < threshold
```

has two flaws:

1. **Large valid inputs** can consume excessive memory even at low ratios.
2. To learn the expanded size, the parser may already have done heavy work or exhausted memory.

Prefer **absolute budgets enforced before/during parsing**, using ratios as telemetry signals when measured safely. Never make the parser expand every entity before deciding to reject.

## 15. Entity depth and element depth are two different metrics

A document can have:

- A **deep entity graph** with a shallow element tree.
- A **deep element tree** with no DTD or entities.
- Huge sibling counts at shallow depth.
- One element with excessive attributes or namespaces.
- Massive text nodes.

Controlling entity expansion stops XEE, but **does not replace general XML resource limits**. A parser rejecting DTDs can still receive an XML document with millions of elements if the body/stream lacks bounds.

**Design multi-dimensional performance budgets** rather than one vague `maxDepth` knob.

## 16. Post-expansion character strings are the critical resource

XML supports multiple representations of text:

```xml
<message>A &amp; B &#65; &#x41;</message>
```

References decode into text consumed by the application. Lengths measured in:

- **UTF-8 bytes** of the payload.
- **Unicode code points** after decoding.
- **UTF-16 code units** in some runtimes.
- **Characters counted by the XML parser**.
- **String/DOM memory** in the implementation.

can all differ. If a rule specifies "max 4,096 characters," define **which character unit applies and where it is checked**.

### Easy-to-miss mistake

A validator checks only `rawXml.length` before parsing, while the XML contains character references or custom entities. After parsing, a text node can exceed business field limits. Conversely, post-parse validation does not replace parser expansion budgets: **it is too late to stop parse-time DoS**.

## 17. Attribute values can also undergo entity expansion

Not only text between tags expands:

```xml
<!DOCTYPE item [
  <!ENTITY note "Sample content">
]>
<item description="&note;" />
```

Depending on XML rules/parser, **general entity references inside attribute values** may be expanded. Quotas therefore cannot measure only element `textContent`.

Check:

- Total expanded chars across the **entire document**, including attribute values.
- Attribute count per element.
- Maximum attribute value length.
- Attribute name/value normalization.
- Parser rules for external entity references inside attributes (XML imposes stricter rules than in element content).
- Post-parse business schema constraints.

**Limiting element counts alone is insufficient** if an attribute can hold bloated expanded text.

## 18. Entity count differs from declaration count

A DTD may have very few `<!ENTITY ...>` declarations while the document references them thousands of times. Conversely, a DTD with huge numbers of declarations creates parser overhead even if few references execute.

Hence consider independent limits:

- Maximum declarations.
- Maximum references/expansions.
- Maximum replacement text per entity.
- Maximum total replaced characters.
- Maximum entity nesting/recursion.
- Maximum internal/external DTD bytes.
- Maximum overall parse complexity/time.

These configuration names are conceptual; **not every parser exposes every knob**. If an API lacks quotas, shrink the attack surface by rejecting DTDs or switching to a parser with stronger resource guarantees.

## 19. Fail closed when parser settings are unsupported

A common operational bug:

```text
Try set secure parser option
  → parser reports unsupported feature
  → application logs warning and continues
  → XML processed with unsafe defaults
```

For mandatory controls like **disallowing DTDs/external entities**, never swallow an exception and continue parsing. Instead:

1. Apply settings when initializing the parser.
2. If unsupported, **refuse to start the XML feature** or select a compliant parser.
3. Run known-negative fixtures at startup/CI.
4. Emit sanitized errors for unsupported configurations.
5. Record parser/library/runtime versions in release evidence.
6. Never auto-fallback to a "permissive" parser for compatibility.

**Configuration security only holds when the parser actually enforces it.**

## 20. Java JAXP DOM: rejecting DTDs and external entities

Example for Java runtimes/JAXP implementations that **support the feature names below**:

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class SafeXmlDom {
    private static final int MAX_RAW_BYTES = 64 * 1024;

    public static Document parse(byte[] xmlBytes) throws Exception {
        if (xmlBytes == null || xmlBytes.length > MAX_RAW_BYTES) {
            throw new IllegalArgumentException("XML_TOO_LARGE");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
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
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException("EXTERNAL_ENTITY_DENIED");
        });

        return builder.parse(new ByteArrayInputStream(xmlBytes));
    }
}
```

### Explanation

- `disallow-doctype-decl` is the **primary control** when documents need no DTD.
- External-entity flags and a deny-all `EntityResolver` provide defense in depth.
- `setXIncludeAware(false)` prevents XInclude from acting as an external fetch path.
- `FEATURE_SECURE_PROCESSING` applies implementation-dependent limits; **never treat it as standalone proof**.
- `ACCESS_EXTERNAL_DTD/SCHEMA` restricts external access per JAXP.
- `setExpandEntityReferences(false)` mainly controls DOM representation; **it is not a complete guarantee against all DTD-based attacks on its own**.
- The raw byte check is an additional cap, not a replacement for entity restrictions.

**Never catch and ignore** `ParserConfigurationException`, `SAXNotRecognizedException`, or exceptions thrown while setting features: if the parser does not support a required setting, fail closed. Feature support varies across JDKs and XML providers; test on your **exact build/runtime**.

## 21. Java: JAXP limits when internal DTDs are genuinely required

Some legacy systems rely on internal DTDs or XML profiles with legitimate entity expansion. You cannot merely set "no network" and allow infinite internal expansion.

JAXP implementations often provide **XML processing limits** under similar property names:

| Group | Example JAXP-ecosystem property | Meaning |
| --- | --- | --- |
| Entity count | `jdk.xml.entityExpansionLimit` | Caps entity expansion count |
| Total size | `jdk.xml.totalEntitySizeLimit` | Caps total replacement text |
| General entity size | `jdk.xml.maxGeneralEntitySizeLimit` | Caps individual general entities |
| Parameter entity size | `jdk.xml.maxParameterEntitySizeLimit` | Caps parameter entities |
| Replacement node budget | `jdk.xml.entityReplacementLimit` | Caps replacement nodes per implementation |
| Element nesting | `jdk.xml.maxElementDepth` | Protects against deep element nesting |
| Attribute count | `jdk.xml.elementAttributeLimit` | Caps attributes per element |
| XML name length | `jdk.xml.maxXMLNameLimit` | Caps XML name lengths |

**These names are examples from the JAXP ecosystem; support, defaults, units, scopes, and setter APIs vary across JDKs and XML providers.** Never assume every parser recognizes every property or sets them identically. Always:

1. Document exact JDK version/vendor and parser provider.
2. Check framework documentation for **actual property names and default values**.
3. Set **positive numeric limits** aligned with workload/baseline; avoid values meaning unlimited.
4. Still block external DTDs/entities via resolvers and policies even when internal DTDs are allowed.
5. Test that small legitimate internal DTDs succeed while nested/multi-reference inputs fail cleanly.
6. Verify memory and CPU budgets independently.

**If business logic does not need DTDs, do not tune all these knobs—simply forbid DTDs.**

## 22. Java SAX: streaming does not stop entity bombs on its own

SAX emits events instead of building an in-memory DOM tree, saving memory. Still, a SAX parser must **read, parse, and potentially expand entities** before invoking callbacks.

Minimum policy:

- Configure `SAXParserFactory` or `XMLReader` to forbid DTDs if unneeded.
- Disable external general and parameter entities.
- Disable external DTD loading.
- Use a deny-by-default `EntityResolver`.
- Enforce implementation XML processing limits.
- Keep handler text, attributes, and element depth bounded.
- Enforce parse duration, CPU, and concurrency budgets.
- Never accumulate unbounded `characters()` events into a `StringBuilder`.

**"Using SAX" is not a fix for XEE** if entity expansion stays enabled or consumers accumulate unbounded text.

## 23. Java StAX: verify entity-replacement behavior by provider

With StAX (`XMLInputFactory`), common properties include:

```java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

XMLInputFactory factory = XMLInputFactory.newFactory();

// Verify the actual provider supports these properties.
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
    "javax.xml.stream.isSupportingExternalEntities",
    false
);
factory.setProperty(
    XMLInputFactory.IS_REPLACING_ENTITY_REFERENCES,
    false
);

factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("EXTERNAL_RESOURCE_DENIED");
});
```

Creation of `XMLStreamReader` and the event loop are omitted because this snippet focuses on **configuration points**. When integrating:

- Never swallow `IllegalArgumentException`/unsupported property errors and keep parsing.
- Because provider support varies, test DTD rejection at runtime.
- Enforce raw/decompressed byte limits before the reader.
- Enforce caps on loop events, depth, and text buffers.
- Check XML namespace and attribute counts.
- Verify wrappers such as JAXB/Jakarta XML Binding **actually use the hardened reader**.

**Do not assume StAX "builds no DOM" so CPU expansion is automatically safe.**

## 24. Java: XSLT, SchemaFactory, and external imports are separate interpreters

A program may parse XML safely, then pass it to:

- XSD validation via `SchemaFactory`.
- XSLT transforms via `TransformerFactory`.
- XPath expression evaluation.
- XInclude processing.
- Loading imported/included schemas or stylesheets.

Each component has its **own external resource controls**, such as JAXP `ACCESS_EXTERNAL_SCHEMA`/`ACCESS_EXTERNAL_STYLESHEET` and custom resolvers.

Verify:

- Users cannot supply arbitrary stylesheet or expression sources unless explicitly authorized.
- XSLT `document()` or import/include cannot fetch arbitrary network/local files.
- External schema loading uses a trusted catalog/allowlist.
- XPath expressions bind data via variables instead of concatenating raw user text.
- Output nodes, recursion, transformation time, and memory are bounded.
- Exceptions never expose file paths, URI tokens, or raw XML.

**XML entity limits protect only one stage.** An entity-safe document can still cause DoS during transformation/recursion if the next stage lacks quotas.

## 25. .NET XmlReader: DTD defaults must be decided explicitly

In .NET, `XmlReaderSettings` configures parsing policy:

```csharp
using System;
using System.IO;
using System.Xml;

public static class SecureXmlReader
{
    private const int MaxInputBytes = 64 * 1024;

    public static int CountElements(byte[] xmlBytes)
    {
        if (xmlBytes == null || xmlBytes.Length > MaxInputBytes)
        {
            throw new InvalidDataException("XML_TOO_LARGE");
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 1_000_000,
            MaxCharactersFromEntities = 10_000
        };

        using var stream = new MemoryStream(xmlBytes, writable: false);
        using var reader = XmlReader.Create(stream, settings);

        int depthLimit = 64;
        int maxElements = 10_000;
        int elements = 0;

        while (reader.Read())
        {
            if (reader.NodeType == XmlNodeType.Element)
            {
                if (reader.Depth > depthLimit)
                    throw new XmlException("XML_TOO_DEEP");
                if (++elements > maxElements)
                    throw new XmlException("TOO_MANY_ELEMENTS");
            }
        }
        return elements;
    }
}
```

### Explanation and caveats

- `DtdProcessing.Prohibit` is the primary control when DTDs are unneeded.
- `XmlResolver = null` disables external resolution in this API.
- `MaxCharactersInDocument` caps **total document characters**.
- `MaxCharactersFromEntities` caps entity expansion **when the parser processes entities**.
- **A value of `0` on several `XmlReaderSettings` limits means "unlimited," not "forbid all."** Whenever DTDs are permitted, set a **positive, tested limit**, never `0` by guesswork.
- `reader.Depth` tracks element nesting (distinct from nested entity depth); `elements` is an application quota.
- `using` ensures the reader and stream dispose properly.

This snippet reads only a bounded byte array. A real API also requires AuthN/AuthZ, cancellation/timeouts, error mapping, collection bounds, and verification on your target .NET runtime version.

## 26. .NET when DTDs are legitimate: `Parse` is not automatically safe

If business logic requires internal DTDs:

```csharp
var settings = new XmlReaderSettings
{
    DtdProcessing = DtdProcessing.Parse,
    XmlResolver = null,                  // Never fetch external resources
    MaxCharactersFromEntities = 4_096,  // Positive expansion quota
    MaxCharactersInDocument = 65_536
};
```

However, **this is a relaxed profile** compared to `Prohibit`, not a general recommendation. Test:

1. Legitimate internal DTD/entity references work within limits.
2. External DTDs/entities cannot be loaded.
3. Entity amplification past the quota is rejected.
4. Combined predefined and numeric references match business behavior.
5. Parser limits take effect on the exact .NET version.
6. Source XML depth, node counts, and text fields stay within budget.
7. Downstream XML processing does not trigger a second expansion.

For new applications, it is almost always simpler and safer to **redesign the data contract so DTDs are unnecessary**.

## 27. .NET `XmlDocument`, LINQ to XML, and `XmlSerializer`

Note: If a wrapper loads XML **before** quotas are attached, configuring a hardened reader later is too late.

- For `XmlDocument`, use `Load(XmlReader)` with a hardened reader rather than relying on default resolvers.
- For `XDocument`/LINQ to XML, use `XDocument.Load(XmlReader)` when reader settings must be enforced.
- For `XmlSerializer`, supply a bounded reader/stream per version semantics.
- For `XPathDocument`, `XslCompiledTransform`, and resolvers, restrict external access and transformation budgets independently.
- In ASP.NET Core, request size limits belong **before the parser**; reverse proxies also impose caps.
- Measure DOM builder allocations, not just `MaxCharactersFromEntities`.

**A hardened reader helps only if every code path actually uses that reader.**

## 28. Python: `defusedxml` for untrusted XML data

In Python, `defusedxml` provides wrappers designed to block XML entity/DTD/external-reference risks. Example:

```python
from defusedxml import ElementTree as SafeET
from defusedxml.common import (
    DTDForbidden,
    EntitiesForbidden,
    ExternalReferenceForbidden,
)
from xml.etree.ElementTree import ParseError

MAX_RAW_XML_BYTES = 64 * 1024

def parse_untrusted_xml(raw: bytes):
    if not isinstance(raw, bytes):
        raise ValueError("INVALID_XML_TYPE")
    if len(raw) > MAX_RAW_XML_BYTES:
        raise ValueError("XML_TOO_LARGE")

    try:
        return SafeET.fromstring(
            raw,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (
        DTDForbidden, EntitiesForbidden,
        ExternalReferenceForbidden, ParseError
    ) as exc:
        # Keep client error neutral; log class/route ID internally.
        raise ValueError("INVALID_XML") from exc
```

### Meaning

- `forbid_dtd=True`: policy rejects DOCTYPE/DTD.
- `forbid_entities=True`: rejects custom entity declarations.
- `forbid_external=True`: blocks external references.
- Raw size cap: independent budget before parsing.
- Exception handling: avoids exposing raw parser details to clients.

**Do not mistake `defusedxml` for protection against every XML DoS.** You still need depth/node caps, upstream decompression budgets, timeouts/concurrency caps, and memory isolation; protections vary by specific module, API, and version.

## 29. Python standard library: do not assume all XML APIs behave identically

`xml.etree.ElementTree`, `xml.dom.minidom`, `xml.sax`, `xml.parsers.expat`, and third-party libraries handle DTDs and entities differently across Python, Expat, and configuration versions.

Rules to uphold:

- Choose a parser **explicitly suited for untrusted input**; never rely on a blanket claim that "Python XML is safe."
- Never enable arbitrary external entity callbacks or resolvers.
- Reject custom entities and arbitrary DTDs unless required by business logic.
- Cap raw bytes before parsing.
- Cap document depth, nodes, text, and concurrency.
- Never re-parse the same raw XML through a second unprotected parser.
- Never pass extracted XML values to `eval`, dynamic templates, or raw SQL.
- Re-test whenever upgrading Python, Expat, or XML libraries.

**Use verified safe wrappers for required APIs**, rather than writing keyword regex filters and calling it done.

## 30. Python `lxml`/libxml2: verify options by exact semantics

Example `lxml` configuration for a path **requiring no DTD/entity resolution**:

```python
from io import BytesIO
from lxml import etree

def parse_lxml_limited(raw: bytes):
    if len(raw) > 64 * 1024:
        raise ValueError("XML_TOO_LARGE")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
        recover=False,
    )
    root = etree.parse(BytesIO(raw), parser)

    # Reject documents declaring DOCTYPE per application policy.
    if root.docinfo.doctype:
        raise ValueError("DTD_NOT_ALLOWED")

    return root
```

**Critical limitation:** `root.docinfo.doctype` is checked **after the parser has already read the XML**. Thus this snippet **does not prove every DTD/parameter entity is rejected prior to processing**. For untrusted XML requiring strict "no DTD before parse," use an API/implementation able to **forbid DTDs during parsing** (such as `defusedxml`) or a tested, bounded pre-validator/streaming parser. Never rely on `no_network=True` as sufficient against internal entity amplification.

### Options to pay attention to

- `resolve_entities=False` disables entity reference substitution under that config, but does not eliminate all DTD parsing.
- `load_dtd=False` avoids actively loading external DTDs; verify exact external resolution behavior for your version.
- `no_network=True` blocks network fetching in libxml2 paths, **not necessarily all local file accesses**.
- `huge_tree=False` retains parser safety limits that large-tree mode relaxes.
- `recover=False` prevents turning malformed XML into a "repaired" unvalidated tree.

**Validate with tests covering internal/external entity cases on your exact `lxml`/libxml2 version.**

## 31. Go `encoding/xml`: do not build custom DTD-based entity resolution

In Go's standard library, `encoding/xml` is not a full DTD-capable general-entity processor. `xml.Decoder` holds a predefined entity table and accepts custom mappings via `Decoder.Entity`. Therefore:

- Never populate `Decoder.Entity` from untrusted documents.
- Keep `Strict` appropriate for required XML syntax.
- Treat entity declarations/DTDs as unsupported or explicitly rejected per application policy.
- Cap raw bytes, element depth, node counts, attribute counts, and total character data.
- Never rely on default non-expansion of custom DTDs as an excuse to ignore DoS from huge XML payloads.
- Inspect downstream XML consumers called after `encoding/xml`, such as SOAP adapters, libxml wrappers, or XSLT processors.

**Saying "Go is immune to XML entity expansion" is too broad** if your system invokes other libraries, implements custom entity resolvers, or delegates XML to external tools.

## 32. Go: a parser loop enforcing raw byte, depth, and node budgets

The example below omits business schema logic to highlight limits enforced **while streaming tokens**.

```go
package xmlsafe

import (
    "bytes"
    "encoding/xml"
    "errors"
    "io"
)

const (
    MaxXMLBytes   = 64 * 1024
    MaxDepth      = 64
    MaxElements   = 10_000
    MaxAttributes = 32
    MaxTextBytes  = 64 * 1024
)

var ErrXMLLimit = errors.New("XML_LIMIT_EXCEEDED")
var ErrDTD = errors.New("DTD_NOT_ALLOWED")

func ValidateXML(r io.Reader) error {
    raw, err := io.ReadAll(io.LimitReader(r, MaxXMLBytes+1))
    if err != nil {
        return err
    }
    if len(raw) > MaxXMLBytes {
        return ErrXMLLimit
    }

    decoder := xml.NewDecoder(bytes.NewReader(raw))
    decoder.Strict = true
    // Never define decoder.Entity from untrusted input.

    depth, elements, textBytes := 0, 0, 0
    for {
        token, err := decoder.Token()
        if err == io.EOF {
            break
        }
        if err != nil {
            return err
        }

        switch x := token.(type) {
        case xml.Directive:
            // Disallow DOCTYPE/DTD; this policy also
            // rejects any other xml.Directive.
            return ErrDTD
        case xml.StartElement:
            depth++
            elements++
            if depth > MaxDepth || elements > MaxElements {
                return ErrXMLLimit
            }
            if len(x.Attr) > MaxAttributes {
                return ErrXMLLimit
            }
        case xml.EndElement:
            depth--
        case xml.CharData:
            textBytes += len(x)
            if textBytes > MaxTextBytes {
                return ErrXMLLimit
            }
        }
    }

    if depth != 0 {
        return errors.New("MALFORMED_XML")
    }
    return nil
}
```

### Meaning and limitations

- `LimitReader` + `ReadAll` caps bytes fed to the parser; this example is for small inputs, not huge documents.
- Rejecting `xml.Directive` blocks `DOCTYPE` (and other directives, which may be stricter than some business schemas require).
- Counts elements, attributes, and text chunks across the token stream.
- Here `MaxTextBytes` counts **UTF-8 bytes of decoded character data** returned in `xml.CharData`, not an entity quota of a DTD-enabled parser.
- Element/attribute names, attribute values, and memory allocations may still need dedicated budgets, especially for larger XML or complex schemas.
- Runtime memory/CPU/concurrency limits provide the next defense layer.

**Do not call this a complete universal XML filter.** Pair streaming decoding with strict business schemas and audit all downstream XML consumers.

## 33. Go XML streaming does not mean zero memory usage

A program using `xml.Decoder.Token()` can still:

- `io.ReadAll` the entire request first.
- Accumulate `CharData` into an unbounded `strings.Builder`.
- Append every element into an unbounded map or slice.
- Allocate structs for every record without caps.
- Pass parsed data into a second DTD-enabled parser.
- Serialize huge output responses.
- Run thousands of decoders concurrently.

For legitimately large documents, read from a **bounded streaming source**, enforce message caps at the HTTP server/proxy, and enforce limits inside the event consumer. Never open an "unlimited body" stream just because you avoided DOM.

## 34. Node.js: no single XML entity setting applies to every package

Node applications use widely differing XML packages: SAX parsers, DOM parsers, JSON-to-XML converters, SOAP clients, and native libxml bindings.

You cannot claim "Node.js blocks entity expansion by default" across all packages.

Parser selection process:

1. Record package name, version, transitive dependencies, and native bindings.
2. Check whether the package **supports DTDs, custom entities, or external resolvers**.
3. If so, find how to **forbid DTDs before expansion**.
4. If the package lacks such controls, switch parsers instead of relying on regex guards.
5. Enforce raw/decompressed byte caps at the web server.
6. Enforce business schema, element, attribute, and depth limits.
7. Test small internal DTDs, external references, and malformed XML on the exact version.
8. Verify no secondary code path fetches network/file resources.
9. Ensure parser exceptions never echo raw XML into responses or logs.
10. Track upstream parser/library security updates.

Options named `processEntities` or `resolveEntities` in one library **do not guarantee identical semantics in another**. Test actual behavior.

## 35. Node/Express: body limits must execute before the parser

An XML route should accept only bounded bytes rather than auto-parsing XML via unconfigured middleware.

Architectural skeleton example:

```javascript
import express from "express";

export function makeXmlApp(secureXmlParser) {
  const app = express();

  app.post(
    "/api/xml",
    express.raw({
      type: "application/xml",
      limit: "64kb",
      inflate: false
    }),
    (req, res, next) => {
      const raw = req.body;
      if (!Buffer.isBuffer(raw)) {
        return res.status(415).json({
          code: "UNSUPPORTED_MEDIA_TYPE"
        });
      }

      try {
        // secureXmlParser must enforce no-DTD/XXE policy and
        // independently verified XML complexity limits.
        const record = secureXmlParser(raw);
        return res.json({ code: "OK", recordId: record.id });
      } catch (error) {
        // Real parser must emit typed, server-owned error codes.
        // Never map unexpected programming/IO bugs to client 400.
        const clientErrors = new Set([
          "INVALID_XML", "DTD_NOT_ALLOWED", "XML_LIMIT_EXCEEDED"
        ]);
        const code = error?.code;
        if (!clientErrors.has(code)) return next(error);
        const tooComplex = code === "XML_LIMIT_EXCEEDED";
        return res.status(tooComplex ? 413 : 400).json({
          code: tooComplex ? "XML_TOO_COMPLEX" : "INVALID_XML"
        });
      }
    }
  );

  app.use((error, _req, res, _next) => {
    const tooLarge = error?.type === "entity.too.large";
    const encodingRejected = error?.type === "encoding.unsupported";
    res.status(tooLarge ? 413 : encodingRejected ? 415 : 500)
      .json({
        code: tooLarge ? "BODY_TOO_LARGE"
          : encodingRejected ? "UNSUPPORTED_ENCODING"
          : "INTERNAL_ERROR"
      });
  });

  return app;
}
```

### This pattern intentionally leaves the parser package unnamed

What matters is the `secureXmlParser` **interface**:

- Accepts only bounded bytes.
- Rejects DOCTYPE/DTD per policy.
- Never resolves external resources.
- Rejects XML exceeding depth, node, or text budgets.
- Returns an object validated against schema.
- Never returns or logs raw parser error details.
- Never triggers arbitrary network, filesystem, or tool calls from XML content.

**Express's raw parser is not responsible for stopping entity expansion**; the app must test the XML parser directly. `inflate: false` rejects compressed requests per middleware semantics, though edge/proxies might decompress upstream; test across all layers.

## 36. Node: should you scan for `<!DOCTYPE` with regex?

A common pattern:

```javascript
if (xmlText.includes("<!DOCTYPE")) {
  throw new Error("DOCTYPE_NOT_ALLOWED");
}
```

It can serve as an **early signal in a narrow profile**, but must never be the **sole control** because:

- Parsers can interpret different character encodings.
- Case, whitespace, or byte representations can evade simple checks.
- Comments or CDATA blocks can contain `<!DOCTYPE`-like text without a DTD.
- XML declarations and parsing rules have specialized grammar semantics.
- Downstream layers may decode or normalize again after the check.
- Converting bytes to strings just to scan can itself spike memory.
- Downstream parsers could still enable external resolution.

**The XML parser itself must enforce the DTD policy**; if that cannot be proven, pick a parser with explicit controls or disable the XML feature.

## 37. libxml2: avoid flags that expand entity handling privileges

In the libxml2 ecosystem, flags directly impact resource usage and entity behavior:

- `XML_PARSE_NOENT`: instructs the parser to **substitute entity references**, expanding attack surface on untrusted XML.
- `XML_PARSE_DTDLOAD`: loads external DTDs.
- `XML_PARSE_DTDVALID`: validates against the DTD and can load external resources.
- `XML_PARSE_NONET`: blocks network fetching on supported paths; **not a complete policy against all local file access**.
- `XML_PARSE_HUGE`: relaxes safety caps meant for huge documents/trees.

**Never enable `NOENT`, `DTDLOAD`, or `HUGE` just to parse untrusted files**, and never treat `NONET` as a standalone defense against internal entity bombs.

Parser defaults, network callbacks, catalogs, and flags change across libxml2 versions. If business logic needs DTDs, build strict resource policies, URI allowlists, and budgets, and test them.

## 38. PHP DOMDocument/XMLReader: do not rely on deprecated tricks as shields

In PHP, DOM/XMLReader typically wraps libxml. Review:

- `DOMDocument::loadXML`/`load` flags.
- `DOMDocument::resolveExternals` and `substituteEntities`.
- `XMLReader` parser properties for DTD loading, entity substitution, and validation.
- `LIBXML_NONET`, `LIBXML_NOENT`, `LIBXML_DTDLOAD`, `LIBXML_PARSEHUGE`, and version-specific behavior.
- External resource loads through XSLT, XInclude, or other libraries.
- HTTP upload and decompressed byte caps.
- Parser error handling, memory limits, and execution time limits.
- Output serialization and document node budgets.

**Never build new defenses around `libxml_disable_entity_loader` as a "magic switch"**; it was deprecated in PHP 8+ and behavior varies across versions. Use explicit parser configuration/safe libraries verified on the live runtime.

An XML parser configured with only `LIBXML_NONET` **must not be assumed to block DTDs or internal expansion**.

## 39. SOAP and XML web services: check both transport and XML stacks

SOAP/WS-* stacks often parse XML across multiple layers:

```text
HTTP/SOAP request
  → proxy/body decoder
  → SOAP envelope parser
  → XML deserializer
  → schema validation
  → business method
  → SOAP response serializer
```

Multiple parsers/deserializers may run, not just one.

Minimum safeguards:

- Cap HTTP bytes and decompressed bytes.
- Disable custom DTDs/external entities unless required by protocol.
- Enforce strict SOAP schemas and envelope sizes.
- Cap header counts, body depth, attachment sizes, and MIME parts.
- Never auto-resolve external schemas or imports.
- Enforce timeouts and concurrency quotas on endpoints.
- Never log raw envelopes containing credentials or PII.
- Inspect parsers on **both inbound and outbound transformations**.
- Assess XML signature/canonicalization cost if using WS-Security.

**Even a "normally safe" SOAP library must have its version-specific defaults and options verified.**

## 40. SAML and XML signatures: stay safe without breaking protocols

SAML and signed XML protocols rely on complex canonicalization and signature verification. Never alter signed documents carelessly before verification:

- Does the actual profile require DTDs?
- Where does signature verification occur?
- Are canonicalization transforms or external references allowed?
- Can an attacker wrap or substitute the signed assertion object used after verification?
- Do the parser and signature library inspect the exact same document/tree scope?
- Are signature transforms, references, nodes, and processing time bounded?
- Is object-level validation enforced on audience, issuer, recipient, and timestamps?
- Are metadata fetches and certificate trust governed by policies and bounded caches?

**XML entity limits are necessary but insufficient** for XML-signed authentication protocols. Test DTD rejection against protocol compatibility; never loosen entity budgets globally to "fix" an integration error.

## 41. XInclude and XSLT are not XML entities, yet are easily missed

Even when custom entities are prohibited:

- XInclude can pull external content into an XML document.
- XSLT can import/include stylesheets and in some engines fetch external documents.
- XPath selectors can burn CPU across large trees.
- XML Schema imports can trigger external URI resolution.
- Application code might read an `href` attribute and fetch a URL.

**Do not lump all these under XEE.** They are **related interpreter/resource-boundary risks** requiring their own guardrails.

Combined control stack:

```text
XML input:
  entity / DTD controls
  size / depth / node budgets

XML transformations:
  external resolution disabled/allowlisted
  stylesheet/expression source trusted
  CPU/memory/output budgets

Application sinks:
  SQL/LDAP/XPath parameterization
  URL/filename policy
  HTML contextual encoding
```

## 42. XML Schema validation can also consume heavy resources

A common fallacy is "I validate with XSD after parsing, so bad XML is harmless." XML parsers must already process significant content **before schema validation begins**.

Furthermore:

- XSD imports/includes involve external resolution rules.
- Schema compilation is expensive and should use trusted/cached schemas where appropriate.
- Validating over a large DOM spikes memory.
- Repeated invalid requests cause CPU amplification.
- Detailed validation error lists can bloat logs or echo PII.
- Recursive schema content models need parser/validator limits.

**Enforce input and parser limits before or during parsing**, never waiting for XSD to reject invalid content.

## 43. DTD catalogs/allowlists in legacy systems

Legacy systems that cannot drop DTDs immediately can use a **trusted local catalog** mapping known public/system identifiers to packaged local assets instead of fetching arbitrary URLs.

Constraints required:

1. Server-owned fixed list of allowed DTD IDs.
2. Reject arbitrary `SYSTEM "file://..."` or network URIs.
3. External resolvers serve only allowlisted local resources.
4. DTD files are versioned, hashed, and reviewed.
5. Entity expansion count and size budgets still apply.
6. Both parameter and general entity handling are tested.
7. Cap max includes/imports, depth, and parse time.
8. Never grant broad filesystem permissions to the parser.
9. Maintain regression tests and a migration plan to retire DTD dependency.

**A local catalog restricts external resolution; it does not automatically guarantee safe DTD content or bounded entity expansion.**

## 44. Parsed XML results still require business validation

A completely valid XML document with zero DTDs can still contain:

- Too many invoice line items.
- Invalid file names or paths.
- Private-network URLs.
- Query filters or XPath fragments.
- Rich HTML destined for web rendering.
- Unauthorized user IDs or tenant IDs.
- Strings too long for database columns.
- Metadata affecting logging or CSV exports.
- Prompt injection text targeting an AI agent.

Thus **XML entity limits protect parser availability**, not replacing input validation, AuthZ, output encoding, or safe downstream interpreter APIs.

## 45. Combining parser limits with service-level resource budgets

One request may peak at 50 MiB, while 100 concurrent requests consume multiple GiB.

Budget thinking:

\[
\text{aggregate peak memory}
\approx \text{per-request peak}\times\text{concurrent parses}
+\text{baseline service memory}
\]

This model is only an estimate; shared/cached memory and runtime overhead vary, so verify with actual profiling.

Mechanisms:

- Per-user/per-tenant rate limits.
- Request size limits with early rejection.
- Bounded XML parser pool/concurrency.
- Timeouts/deadlines from gateway to worker.
- Container/process memory and CPU quotas.
- Queue length/age limits and backpressure.
- Cost-based admission for heavy XML workloads.
- Failing fast under overload instead of unbounded queueing.
- Priority lanes for critical internal traffic per policy.

**A parser with proper entity limits can still suffer aggregate DoS** when attackers send many valid but costly documents.

## 46. HTTP timeouts do not necessarily stop a running parser

An HTTP client or reverse proxy returning 504 does not guarantee the backend **stopped parsing XML**. When the parser is synchronous and CPU-bound:

- The caller deadline expires while the worker keeps parsing.
- Closing the request socket does not automatically cancel the parser.
- Worker threads stay tied up while new requests queue up.
- Automatic retries spawn duplicate parsing of the same payload.
- Timer callbacks fail to run if the event loop is blocked.
- Thread interruption/cancellation depends on parser and runtime support.

Defenses:

1. **Reject DTDs/unsafe entities** first.
2. Set parser complexity budgets capable of failing early.
3. Use dedicated bounded worker/process pools for risky workloads.
4. Enforce CPU/memory/process limits and terminate workers past budget per runbook.
5. Propagate cancellation tokens/deadlines where parser APIs genuinely support them.
6. Prevent infinite retries and duplicate work via idempotency.
7. Monitor "active parses after client disconnect."

**Timeouts only bound caller wait time unless actual workload cancellation exists.**

## 47. Memory isolation, OOMs, and blast radius

When XML expansion exhausts the heap, consequences include:

- Severe GC pressure and latency spikes.
- Allocation or limit exceptions in the parser.
- Worker OOM or process crashes.
- Pods getting OOMKilled and restarted.
- Co-located requests on the same instance failing.
- Background tasks losing transient state.

A deployment should evaluate:

| Layer | Mechanism | Goal |
| --- | --- | --- |
| Parser | Entity/depth/char limits | Stop amplification before OOM |
| Worker | Bounded queues/concurrency | Avoid piling up requests |
| Process/container | Memory/CPU limits | Contain blast radius |
| Gateway | Rate/body caps | Reduce malicious volume |
| Service | Graceful overload shedding | Protect other users |
| Orchestrator | Autoscale/restart safeguards | Avoid restart storms |
| Monitoring | Memory/GC/CPU/queue alerts | Detect before wide outages |

**Adding RAM or autoscaling does not fix parser root causes.** Without per-request work bounds, autoscaling only increases cost and attack surface.

## 48. HTTP compression and double-decode: two amplification layers

A request may be compressed via `Content-Encoding: gzip` or uploaded inside an archive. This can chain:

```text
Compressed transfer bytes
  → HTTP decompression produces larger XML bytes
  → XML parser expands entities again
  → downstream DOM / transform builds more objects
```

Therefore verify three caps:

1. **Compressed bytes:** network/gateway cap.
2. **Inflated bytes:** absolute cap on decompressed body.
3. **Expanded XML:** parser entity/document budgets.

If a proxy decompresses before the app, the app-level raw-body cap measures the **post-proxy representation**. Document which layer enforces which limit.

Never verify entity safety by **inflating unboundedly first and measuring afterward**; decompression itself can be abused.

## 49. Content-Encoding, Content-Type, and parser selection

An XML API needs a clear contract:

- Are `application/xml` and `text/xml` supported?
- Are `application/soap+xml` or `+xml` suffixes permitted?
- Which `Content-Encoding` values are supported?
- Which parser handles each route/media type?
- Is there fallback sniffing of XML from `text/plain` or attachments?
- What status/media type is returned on rejection?
- Do different Accept headers, feature flags, or client versions select different parsers?

A dangerous failure mode:

```text
JSON-only endpoint → unsupported XML body
  → fallback parser tries XML with permissive defaults
```

This is an unexpected path. **Never auto-parse XML on routes that do not require XML.** Content negotiation must also restrict external resource resolution.

## 50. Parser error paths must be cheap

When a parser rejects XML:

- Never pretty-print the entire rejected XML.
- Never echo raw DTD/entity declarations into an HTML error page.
- Never capture the whole request body in every warning log.
- Never serialize huge exception cause chains.
- Never retry parsing with a more permissive fallback library.
- Never fetch external resources to "explain the error."
- Never create incident tickets containing giant raw payloads.
- Return server-owned error codes and bounded request IDs.

Example API response:

```json
{
  "code": "INVALID_XML",
  "message": "XML document does not conform to allowed format or limits.",
  "requestId": "req-test-017"
}
```

### Statuses

- `400` fits malformed XML or forbidden DTDs.
- `413` fits bodies exceeding HTTP byte limits.
- `415` fits unsupported `Content-Type` or `Content-Encoding`.
- `422` fits well-formed XML violating business schemas.
- `429` fits rate/quota breaches.
- `500` only for unexpected internal faults.

**Map explicitly per API contract** rather than letting parser libraries set public responses via `exception.message`.

## 51. Logging and privacy when detecting XML entity abuse

Logs should be informative without amplifying volume:

```json
{
  "event_type": "xml.parse_rejected",
  "reason_code": "DTD_NOT_ALLOWED",
  "service_id": "document-importer",
  "route_id": "POST /api/import",
  "request_id": "req-test-017",
  "raw_body_bytes_bucket": "32-64KiB",
  "parser_profile": "no-dtd-v2",
  "outcome": "rejected"
}
```

Avoid logging:

- Raw XML containing tokens or PII.
- Full entity declarations.
- External URIs containing credentials.
- Internal paths leaked by parser exceptions.
- Serialized DOMs or expanded text.
- Unbounded stacks or error payloads.
- Per-request raw text as metric labels.

**Structured logs separate fields, yet viewers/exports must still treat untrusted text as data**, never compiling it into HTML, CSV formulas, or AI instructions.

## 52. Safe metrics for detecting DoS

Key indicators:

| Metric | Meaning | Cardinality policy |
| --- | --- | --- |
| `xml_parse_requests_total` | XML request volume | Bounded route/status |
| `xml_parse_rejected_total` | Rejections by reason | Reason enum |
| `xml_parse_duration_seconds` | Parser latency | Histogram |
| `xml_raw_bytes` | Raw XML bytes entering parser | Histogram |
| `xml_inflated_bytes` | Post-decompression bytes | Histogram |
| `xml_active_parses` | Current concurrency | Gauge |
| `xml_parser_queue_depth` | Backpressure indicator | Gauge |
| `xml_parser_worker_restarts_total` | Availability signal | Bounded reason |
| `xml_entity_budget_exceeded_total` | Rejections from entity policy | Profile/rule label |
| `xml_cpu_seconds` | CPU consumed where measurable | Aggregate |
| `xml_dom_nodes` | Nodes built in bounded parses | Histogram |
| `xml_parsed_text_chars` | Post-parse text size when safe | Histogram |

**Never add raw XML, arbitrary URLs, or request IDs as metric labels** due to high cardinality and privacy. Request IDs belong in access-controlled traces/logs with defined retention.

## 53. Alerting and combining signals

An alert on "INVALID_XML spike" does not automatically mean an attack:

- A client deploying a broken schema causes a 400 spike.
- Legacy valid DTDs get rejected after an upgrade.
- Bots send malformed XML.
- A parser library changes default behavior.
- A gateway/body limit was tightened.
- A new integration sends unsupported gzip.

Correlate signals:

1. Rising rejection ratio and distribution across routes/tenants.
2. P95/P99 parse latency, CPU, and heap.
3. Worker pool saturation and queue depth.
4. Gateway 413/415/429 vs parser 400 counts.
5. Ratio of inbound compressed vs inflated bytes.
6. Recent agent/parser version changes.
7. Impact on legitimate users.
8. Request volume from a given principal or network (per privacy policy).
9. Memory/OOM/restart events.
10. Status of canary/known-safe XML probes.

**Keep "suspicious inputs" distinct from "confirmed resource exhaustion"** in incident reports.

## 54. Per-endpoint XML input profiles

Instead of one vague global XML cap, define profiles:

| Profile | Example workload | DTD | Key constraints |
| --- | --- | --- | --- |
| Minimal notification | Small notification webhook | Prohibited | Small raw bytes, low depth/nodes |
| Order payload | Business SOAP/XML | Prohibited if unneeded | Schema, fields/arrays, body cap |
| Document metadata | XML metadata | Prohibited | Attributes, text lengths, no externals |
| Legacy internal DTD | Controlled trusted profile | Restricted | Explicit entities, positive quotas, resolver denied |
| Bulk import | Permitted large XML file | Prohibited/explicit | Streaming, quotas, worker isolation |
| SAML assertion | XML authentication protocol | Per profile | Trusted parser/signature verification, limits |
| XSLT workflow | Approved transformation | XML input DTD policy | Trusted stylesheet, external resolver off, output cap |

**This table gives no fixed cap numbers** because workloads and capacity vary per app. Derive numbers from contracts, profiling, worst-case valid inputs, and risk appetite.

## 55. Selecting limits: from baseline to verified thresholds

Process:

1. Profile **legitimate XML shapes** (sizes, depth, node counts, attributes) without storing raw PII beyond policy.
2. Define the "largest valid input" per schema/business logic.
3. Add approved headroom—never blindly multiply by 100x.
4. Pick caps so parsers reject before hitting SLO/memory budgets.
5. Test `max−1`, `max`, and `max+1` in the exact unit the parser uses.
6. Test controlled concurrency with synthetic inputs.
7. Test compressed content/decompression if supported.
8. Test small valid DTDs or explicit DTD rejection per policy.
9. Version and record profiles per service and route.
10. Monitor legitimate rejection rates post-rollout and tune under review.

**Never treat a "default limit" as universal for every app.** When raising a limit after errors, verify why the input should be accepted and its resource cost.

## 56. Security budgets across three phases

A document consumes resources at:

### Before the parser

- HTTP body buffering.
- TLS termination and decompression.
- Multipart/form upload parsing.
- MIME/content-type sniffing.
- Queueing and materialization.

### Inside the parser

- DTD/entity declarations and expansions.
- Charset decoding and Unicode normalization.
- Namespace and attribute processing.
- DOM allocation or SAX/stream callbacks.

### After the parser

- XSD validation, XPath/XSLT.
- Schema-to-object deserialization.
- DB writes and HTML rendering.
- JSON/XML output serialization.
- Search indexing, caching, and logging.

**A proper entity limit covers only part of the middle stage.** When evaluating DoS, profiling must inspect costs across all three stages.

## 57. Backpressure: capping concurrent parsers

Conceptual policy example:

```text
Per-process:
  active XML parses <= bounded worker count
  queue depth <= bounded capacity
  parse deadline <= service-approved budget
  max input bytes <= endpoint contract

Per tenant/user:
  rate budget and concurrency budget

Overload response:
  429 or 503 according to API contract
  no unbounded queue or body buffering
```

Never wrap a request in a semaphore **after reading/decompressing an unbounded body**. Enforce caps as early as possible and prevent unbounded waiter buildup.

Across multiple replicas, global/tenant quotas may need a shared gateway layer; local semaphores do not bound cluster-wide concurrency.

## 58. Retry amplification: XML errors must not be retried forever

A client may retry 400/413 without fixing its payload. A job queue may retry parser exceptions repeatedly.

Distinguish:

- **Permanent input error:** forbidden DTD, malformed XML, schema reject → never retry indefinitely.
- **Transient infrastructure error:** unavailable worker, temporary storage glitch → retry with backoff and idempotency.
- **Resource budget exceeded:** never auto-raise caps for the same payload; route via explicit policy if another profile applies.
- **Timeout after side effects:** reconcile commit outcome before retrying.

Design dead-letter queues to store **minimal metadata and restricted evidence links**, never copying huge raw XML into every alert or ticket.

**Retry policy is part of DoS defense** because uncontrolled retries multiply expensive parses of a rejected payload.

## 59. Enforcing controls on file uploads and XML archives

XML does not arrive only in direct HTTP bodies:

- `.xml` file uploads.
- ZIP files containing multiple XML records.
- Office file formats built on XML inside ZIPs.
- SAML or document attachments.
- Batch imports from object storage.
- Workers downloading XML from URLs.

Enforce independent limits:

1. Upload/remote download bytes.
2. Compression ratio and total extracted bytes.
3. Archive entry counts/depth and path traversal.
4. Per-entry XML bytes.
5. Parser DTD/entity policies.
6. Nodes, text fields, arrays, and document depth.
7. Aggregate batch cost and concurrency.
8. Storage/IO quotas and cleanup.
9. Output and transformation budgets.
10. Access controls on file IDs and tenants.

**Blocking XML DTDs does not stop ZIP bombs**, and ZIP limits do not stop XML entity expansion inside a small extracted XML file.

## 60. DOM vs streaming: deciding by requirements and limits

| Approach | Advantages | Risks / caveats |
| --- | --- | --- |
| DOM/tree | Easy random access, XPath | Memory typically scales with document tree |
| SAX/event | Avoids materializing full tree | Handlers may still buffer unboundedly |
| Pull streaming | Easier loop/cancellation control | More complex business logic, still needs quotas |
| Model binding | Convenient schema/object APIs | Can materialize large object graphs |
| Full XML-to-JSON conversion | Easy JS/data pipeline integration | Can generate huge objects/arrays |
| XSLT transform | Powerful document transforms | Recursion, output, and external refs carry separate costs |

**No parser style inherently prevents XEE/DoS.** Pick what fits business needs and enforce DTD/entity/resource policies at the right layers.

## 61. Test matrix for XML entity limits

| Case | Input shape | Expectation |
| --- | --- | --- |
| Basic XML | One element + short text | Parses successfully |
| Predefined entities | `&amp;`, `&lt;` in text | Decoded as characters |
| Numeric references | `&#65;`, `&#x41;` | Returns characters per XML spec |
| Small internal DTD | Single entity declaration | **Rejected** under no-DTD profile |
| External DTD | `DOCTYPE` with system ID | Rejected, zero fetch |
| Small parameter entity | Inside DTD | Rejected under no-DTD profile |
| Unknown entity | `&notdeclared;` | Parse error |
| Invalid XML | Missing closing tag | 400 / per contract |
| Raw byte cap | Size 1 byte above limit | Rejected before parser |
| Max depth | Nested XML at max+1 | Rejected by depth budget |
| Attribute count | Element with excess attributes | Rejected by schema/parser |
| Many sibling nodes | Total nodes above cap | Rejected boundedly |
| Very long text | Text exceeds field cap | Rejected |
| Compressed body | Unsupported encoding or inflated > cap | Rejected safely |
| Concurrency | Many small valid XMLs | Resource quotas/rates enforced |
| Unsupported feature | Parser lacks no-DTD option | Fails closed |
| Transformation | Valid XML with costly XSLT/Schema | Downstream budgets enforce |
| Logging path | Parser error with test canary | No raw payload echoed/logged |

**Use small fixtures and resource-capped test processes.** A full-scale "Billion Laughs" payload is unnecessary to verify DTD rejection and can disrupt CI or developer machines.

## 62. Python/Pytest: testing that the parser rejects a small DTD

Assuming `parse_untrusted_xml` from section 28:

```python
import pytest

from xml_secure import parse_untrusted_xml

def test_basic_xml_is_accepted():
    root = parse_untrusted_xml(b"<note>Hello</note>")
    assert root.tag == "note"
    assert root.text == "Hello"

def test_predefined_and_numeric_entities_work():
    root = parse_untrusted_xml(
        b"<note>A &amp; B &#65;</note>"
    )
    assert root.text == "A & B A"

def test_internal_dtd_is_rejected():
    small_dtd = (
        b'<!DOCTYPE note [<!ENTITY word "ok">]>'
        b"<note>&word;</note>"
    )
    with pytest.raises(ValueError, match="INVALID_XML"):
        parse_untrusted_xml(small_dtd)

def test_external_dtd_is_rejected():
    xml_bytes = (
        b'<!DOCTYPE note SYSTEM "https://example.invalid/test.dtd">'
        b"<note>demo</note>"
    )
    with pytest.raises(ValueError, match="INVALID_XML"):
        parse_untrusted_xml(xml_bytes)

def test_input_above_raw_limit_is_rejected():
    with pytest.raises(ValueError, match="XML_TOO_LARGE"):
        parse_untrusted_xml(b"x" * (64 * 1024 + 1))
```

### Why are these tests valuable?

- Ordinary XML is not over-blocked.
- XML predefined and numeric references still work.
- Even a **small DTD** is rejected: sufficient to verify the no-DTD policy.
- No need to generate massive blowup payloads or call real HTTP endpoints.
- The raw byte cap is verified independently of the parser.

**These tests do not prove memory/depth/concurrency limits on their own**; add targeted tests and run against the exact target `defusedxml`/Python/Expat versions.

## 63. Java JUnit: testing the no-DTD policy

Using `SafeXmlDom.parse` from section 20:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.w3c.dom.Document;

class SafeXmlDomTest {
    @Test
    void ordinaryXmlWorks() throws Exception {
        byte[] input = "<root>A &amp; B</root>"
            .getBytes(StandardCharsets.UTF_8);
        Document doc = SafeXmlDom.parse(input);
        assertEquals("A & B",
            doc.getDocumentElement().getTextContent());
    }

    @Test
    void evenSmallDtdIsRejected() {
        String xml = "<!DOCTYPE root [<!ENTITY a 'ok'>]>"
            + "<root>&a;</root>";
        assertThrows(Exception.class,
            () -> SafeXmlDom.parse(
                xml.getBytes(StandardCharsets.UTF_8)
            )
        );
    }

    @Test
    void rawByteCapIsEnforced() {
        byte[] bytes = new byte[64 * 1024 + 1];
        assertThrows(IllegalArgumentException.class,
            () -> SafeXmlDom.parse(bytes));
    }
}
```

### Notes

- `assertThrows(Exception.class)` is broad in the DTD test to illustrate policy rejection; in production tests, assert the **specific exception class/code** of your parser/provider and verify it is not an accidental startup error.
- If a JAXP feature is unsupported on the runtime, parsing must fail closed; that is a **configuration failure to fix**, not a passing security rejection test.
- Run the suite on the exact deployment JDK and parser provider.
- Never point external system IDs at real secret-bearing endpoints in tests.

## 64. .NET xUnit: XML with DTD must be rejected

Using `SecureXmlReader.CountElements` from section 25:

```csharp
using System;
using System.IO;
using System.Text;
using System.Xml;
using Xunit;

public class SecureXmlReaderTests
{
    [Fact]
    public void SimpleXmlWorks()
    {
        byte[] raw = Encoding.UTF8.GetBytes(
            "<root><item>one</item></root>"
        );
        Assert.Equal(2, SecureXmlReader.CountElements(raw));
    }

    [Fact]
    public void SmallDtdIsRejected()
    {
        byte[] raw = Encoding.UTF8.GetBytes(
            "<!DOCTYPE root [<!ENTITY a 'ok'>]>" +
            "<root>&a;</root>"
        );
        Assert.ThrowsAny<XmlException>(
            () => SecureXmlReader.CountElements(raw)
        );
    }

    [Fact]
    public void RawBodyTooLargeIsRejected()
    {
        byte[] raw = new byte[64 * 1024 + 1];
        Assert.Throws<InvalidDataException>(
            () => SecureXmlReader.CountElements(raw)
        );
    }
}
```

This test represents an app requiring no DTDs. If business logic uses `DtdProcessing.Parse`, test positive entity limits in **actual character counts** and verify external entity resolution stays prohibited.

**Never set `MaxCharactersFromEntities=0` thinking 0 means "allow zero entities."** In reader settings, `0` can mean **unlimited**, so use a no-DTD policy or a tested positive quota.

## 65. Go tests: DTD, bytes, and depth must all be checked

Based on `ValidateXML` in section 32:

```go
package xmlsafe

import (
    "errors"
    "strings"
    "testing"
)

func TestOrdinaryXML(t *testing.T) {
    err := ValidateXML(strings.NewReader(
        "<root><item>A &amp; B</item></root>",
    ))
    if err != nil {
        t.Fatalf("valid XML rejected: %v", err)
    }
}

func TestSmallDTDIsRejected(t *testing.T) {
    value := "<!DOCTYPE root [<!ENTITY a 'ok'>]>" +
        "<root>&a;</root>"
    if err := ValidateXML(strings.NewReader(value)); err != ErrDTD {
        t.Fatalf("expected DTD rejection, got %v", err)
    }
}

func TestRawBytesLimit(t *testing.T) {
    raw := strings.Repeat("x", MaxXMLBytes+1)
    err := ValidateXML(strings.NewReader(raw))
    if !errors.Is(err, ErrXMLLimit) {
        t.Fatalf("expected byte limit, got %v", err)
    }
}

func TestElementDepthLimit(t *testing.T) {
    value := strings.Repeat("<a>", MaxDepth+1) +
        strings.Repeat("</a>", MaxDepth+1)
    err := ValidateXML(strings.NewReader(value))
    if !errors.Is(err, ErrXMLLimit) {
        t.Fatalf("expected depth limit, got %v", err)
    }
}
```

These tests avoid large entity amplification; they verify policy using a tiny DTD and structural bounds.

**Test processes can still hang if parser implementations or app code regress badly**; run inside CI sandboxes with timeouts and resource caps.

## 66. Node/Supertest: testing the HTTP boundary separately from the XML parser

For `makeXmlApp(secureXmlParser)` in section 35, create a test double strictly to verify the **Express route and raw body limit**:

```javascript
import request from "supertest";
import { describe, expect, it } from "vitest";
import { makeXmlApp } from "./xml-app.js";

const mockParser = raw => {
  if (raw.includes(Buffer.from("<!DOCTYPE"))) {
    // This is a mock for route testing, NOT a secure XML parser.
    const error = new Error("DTD_NOT_ALLOWED");
    error.code = "DTD_NOT_ALLOWED";
    throw error;
  }
  return { id: "test-record" };
};

describe("XML HTTP contract", () => {
  it("allows small XML with valid content type", async () => {
    const app = makeXmlApp(mockParser);
    const response = await request(app)
      .post("/api/xml")
      .set("Content-Type", "application/xml")
      .send(Buffer.from("<root>ok</root>"));

    expect(response.status).toBe(200);
    expect(response.body.code).toBe("OK");
  });

  it("rejected DTD does not echo raw input", async () => {
    const app = makeXmlApp(mockParser);
    const body = '<!DOCTYPE r [<!ENTITY a "ok">]><r>&a;</r>';
    const response = await request(app)
      .post("/api/xml")
      .set("Content-Type", "application/xml")
      .send(Buffer.from(body));

    expect(response.status).toBe(400);
    expect(response.body).toEqual({ code: "INVALID_XML" });
    expect(response.text).not.toContain("<!ENTITY");
  });

  it("blocks raw payload exceeding cap", async () => {
    const app = makeXmlApp(mockParser);
    const response = await request(app)
      .post("/api/xml")
      .set("Content-Type", "application/xml")
      .send(Buffer.alloc(128 * 1024, 120));

    expect(response.status).toBe(413);
    expect(response.body.code).toBe("BODY_TOO_LARGE");
  });
});
```

### Test limitations

`mockParser` only searches a substring and **is unsafe for real use**. These tests verify the route contract and error handling. To verify the XML parser itself, run tests against the **real hardened implementation** covering DTD rejection, external resolution, and entity/resource budgets on the exact pinned dependency version.

## 67. Boundary tests: `max−1`, `max`, `max+1`

Suppose a profile defines:

```text
Max raw XML bytes: B
Max depth: D
Max elements: N
Max character data: T
Max allowed concurrent parses: C
```

Test at minimum:

| Dimension | Below limit | At limit | Over limit |
| --- | --- | --- | --- |
| Bytes | B−1 | B | B+1 |
| Element depth | D−1 | D | D+1 |
| Node count | N−1 | N | N+1 |
| Text characters | T−1 | T | T+1 |
| Concurrency | C−1 | C | C+1 |

Verify XML fixtures **remain valid** at each boundary: a payload of `B+1` `'x'` characters exercises the byte cap, not parser depth. For body-limit tests, that is intentional.

**Do not confuse limit testing with syntax testing.** To verify depth, build well-formed XML at the target nesting depth within the raw byte cap.

## 68. Contrast testing when DTDs are prohibited

A solid suite needs both positive and negative cases:

### Positive

```xml
<?xml version="1.0" encoding="UTF-8"?>
<invoice id="42">
  <note>A &amp; B</note>
</invoice>
```

### Negative: tiny non-amplifying DTD

```xml
<!DOCTYPE invoice [
  <!ENTITY marker "test">
]>
<invoice id="42">
  <note>&marker;</note>
</invoice>
```

Under a no-DTD policy:

- The positive XML must parse cleanly.
- The negative XML must reject **due to parser policy**, not because the test runner lacks network.
- Zero external resolver invocations occur.
- Public responses contain no raw DTD text.
- Logs contain no raw test body.
- Parser resource metrics remain within budget.

If business logic legitimately requires legacy DTDs, replace the negative case with **positive tiny-DTD acceptance + safely bounded rejection tests**, still avoiding actual expansion bombs.

## 69. Testing external references without a real HTTP server

Tests can use a **dummy system identifier**:

```xml
<!DOCTYPE invoice SYSTEM "https://example.invalid/not-used.dtd">
<invoice id="42"/>
```

Under a no-DTD profile, the parser must reject **before external resolution**.

To prove zero network or file access:

- A fake resolver counts invocations (must remain 0).
- Instrumented HTTP client/network sandbox blocks egress.
- Assert the parser rejects prior to fetching.
- Never place metadata endpoints, internal cloud addresses, or real secrets in fixtures.
- Confirm zero outbound attempts were dispatched by the resolver in that test case.
- If internal DTDs are permitted, ensure external DTDs remain denied.

**An `example.invalid` URL in a fixture is only a placeholder**; security proof comes from parser/resolver settings and event evidence, not from an unresolvable domain.

## 70. Fuzzing XML: increase diversity, not destructiveness

Safe fuzzing targets in isolated tests:

- Small well-formed XML with varying names and attributes.
- Unicode and character references.
- Whitespace, comments, and CDATA.
- XML declaration and encoding variants.
- Namespace prefixes and attribute counts.
- Moderately nested elements testing boundary limits.
- Small DTDs with single general and parameter entities.
- Unknown entity references.
- Malformed closing tags and quotes.
- Boundary byte sizes.
- MIME types and compressed input variants.
- Interleaved requests under bounded concurrency.

**Never generate multi-GiB exponential expansion payloads** or run unbounded fuzzers against live systems. Enforce timeouts, memory caps, per-case budgets, and cleanup.

### Clear oracles

A fuzz test does not merely ask "did it crash?"—it checks:

```text
Expected:
  accepted XML produces correct data
  disallowed DTD rejects deterministically
  oversized/deep inputs reject within budget
  external resolver never executes
  no secret/stack/raw body leaks
  process remains healthy after rejection
```

## 71. Measuring resource usage without causing DoS

A legitimate benchmark uses **small and medium documents** scaled in controlled increments:

- Measure cold/warm parser startup.
- Record peak RSS/heap allocation inside a process sandbox.
- Record P50/P95/P99 parse latency under low load.
- Track CPU per parse where instrumented.
- Measure parsed node and text counts.
- Monitor GC frequency and pause durations.
- Scale concurrency enough to locate queue thresholds without exceeding test SLOs.
- Compare identical builds/configs when changing parser flags.
- Never send raw payloads/PII to telemetry.
- Record parser/runtime versions and container limits.

**You do not need a giant entity bomb to prove DTD rejection or entity budgets are enforced.** Test tiny DTD rejection and measure resources across valid profiles.

```mermaid
flowchart LR
  A[Small/synthetic valid input] --> B[Sandbox test runner]
  B --> C[Parser and quotas]
  C --> D[Assert status/DTD rejection]
  C --> E[Observe CPU/memory/latency]
  D --> F[Regression evidence]
  E --> F
  G[No production traffic or real secrets] --> B
```

## 72. Property-based testing for parser contracts

An invariant:

> For any XML within body byte caps, without DTD declarations, matching schema, and within element depth/count budgets, the parser either succeeds or returns a bounded syntax/semantic error, without producing out-of-policy data or initiating network calls.

Example properties:

1. Data without `DOCTYPE` or unsupported features parses consistently.
2. Custom entity declarations are rejected.
3. Predefined XML entities preserve exact text values.
4. Inputs exceeding raw caps are rejected **before parsing**.
5. Nested elements exceeding depth are rejected safely.
6. XML documents trigger zero outbound requests.
7. Unknown fields never flow into SQL/XPath source.
8. Error responses never echo raw XML.
9. Parser recovery never falls back to an unsafe permissive mode.
10. Every test finishes within time and memory budgets.

**Property generators must emit bounded data** so the generator itself does not exhaust CI memory.

## 73. Testing parsers after upgrades and config changes

Whenever upgrading JDK, .NET, Python, Expat, libxml2, Node packages, or Go runtimes:

- Re-run known-small DTD rejection tests.
- Re-run external resolver deny tests.
- Verify no-DTD options remain supported.
- Check positive numeric limit semantics, including `0`.
- Re-run body and decompression caps.
- Re-run element, attribute, and text limits.
- Re-run parser error mapping and log redaction.
- Re-run streaming, XSLT, and XSD paths.
- Compare performance and memory baselines.
- Check security advisories and incompatibilities for exact versions.
- Audit code paths using default parsers in new libraries.

**A parser "safe in an earlier release" does not guarantee the new release keeps the same behavior**, especially when switching providers/adapters or enabling legacy compatibility flags.

## 74. Incident response when XML parsing causes DoS

When facing XML-related CPU/heap spikes or parsing errors:

1. **Triage:** Distinguish parser CPU amplification, OOM, queue backlogs, network timeouts, and legitimate large client files.
2. **Identify ingress:** Route, media type, source/tenant, and time window from trusted logs.
3. **Preserve evidence:** App build, parser/runtime versions, route config, reject reasons, request IDs, metrics, and redacted/safe samples per policy.
4. **Assess containment:** Lower XML concurrency/rate, disable DTD/feature support, or isolate workers per runbook.
5. **Never replay suspicious payloads on production:** Use small/lab fixtures if reproduction is needed.
6. **Check adjacent systems:** Proxy decompression, XML validators, XSLT, DB/queues, file imports.
7. **Fix root cause:** Disable DTDs or enforce parser-level positive quotas and external-resolution denial.
8. **Verify negative/positive tests:** Confirm no-DTD rejection while legitimate XML succeeds.
9. **Roll out monitoring SLOs:** Watch CPU, memory, and rejections with rollback criteria if false rejections spike.
10. **Postmortem:** Document detection gaps, versions, limits, affected users, and follow-up actions.

**Alerts showing XEE-like payloads do not prove DoS occurred**; correlate with actual parser/process impact.

## 75. Case study 1 — small body yet abnormal DOM memory growth

### Context

An XML import endpoint accepts DTDs. Raw bodies are tens of KiB, yet heap usage climbs steeply and latency spikes in the DOM builder branch.

### Hypothesis

Internal general entities are expanding repeatedly, generating far more text than raw input bytes.

### What to verify

- Actual parser DTD/entity settings.
- Parser framework/library version.
- CPU/heap traces in an authorized measurement environment.
- Request size vs expanded text limits.
- Whether the DOM builder allocates all nodes upfront.
- Whether concurrent requests multiply aggregate memory.
- Whether stacks/logs leaked customer content or secrets.

### Remediation

- If DTDs are unneeded: reject `DOCTYPE`.
- Enforce body/decompressed bytes and parser quotas.
- Bound the XML worker pool and memory caps.
- Add small-DTD rejection and no-DTD positive tests.
- Never merely increase heap size while leaving the parser permissive.

**Lesson:** Body size limits do not control data volume generated by entity expansion.

## 76. Case study 2 — external entities blocked, yet internal XEE remains

### Context

A team enables `no_network` and disables external resolvers; an XXE check sending an external URL shows zero outbound requests, so the endpoint is marked "XML safe." However, the parser still expands internal entities.

### Root cause

Two separate controls were conflated:

- **External resource access** was blocked.
- **Internal entity expansion budgets** were never checked.

### Verification and fix

1. Inspect exact parser flags and version.
2. Verify whether a no-DTD policy is enforced.
3. Use a small DTD test to verify rejection without sending a bomb payload.
4. If internal DTDs must stay allowed, verify positive count/size quotas.
5. Check public API errors do not echo DTD fragments.
6. Keep both XXE and XEE tests in the regression suite.

**Lesson:** `no_network` does not substitute for `disallow DTD` or entity expansion caps.

## 77. Case study 3 — legacy DTD required, but quota set to 0

### Context

A legacy XML integration genuinely needs short internal entities. The team sets `MaxCharactersFromEntities=0` intending "no expansion," but in that specific API/config `0` means **unlimited**.

### Root cause

- Semantics of the config property were not verified.
- Positive-quota boundary tests were missing.
- Only normal valid XML was tested.
- Entity expansion counters and resource usage went unmonitored.

### Fix

- Verify runtime/parser version and unit/default definitions.
- Set a positive entity limit paired with a document character cap.
- Keep external resolvers denied.
- Test both a tiny valid DTD and a bounded over-limit fixture.
- Monitor rejection ratios and latency after rollout.
- Plan migration away from legacy DTD formats.

**Lesson:** **Setting names and `0` semantics vary across libraries**; testing actual runtime behavior is mandatory.

## 78. Case study 4 — Node XML library upgrade alters entity handling

### Context

A Node app upgrades an XML package. An option that previously handled entities one way changes semantics or switches underlying XML adapters in the new release.

### Symptoms

- Previously rejected inputs now parse.
- Decoded DOM/text output changes.
- Parser security regression tests are absent.
- HTTP happy-path tests still pass.
- A new fallback parser activates on parse errors.

### Approach

1. Pin the package and its transitive/native dependencies.
2. Run no-DTD and external-resolver regressions against the actual package.
3. Verify generated object/array budgets.
4. Compare runtime/resource metrics before and after.
5. Do not blindly downgrade to an older parser with other known vulnerabilities without assessment.
6. Test via real API routes through gateway/Express middleware.
7. Codify XML parsing policies in security tests.

**Lesson:** Upgrades can change interpreter security behavior, not just API syntax.

## 79. Case study 5 — ZIP import containing XML triggers two-stage amplification

### Context

A worker pulls ZIP archives from object storage. Compressed archives contain multiple XML documents. The worker caps compressed file size but omits extracted-byte and entity budgets.

### Two-stage amplification

```text
ZIP compressed bytes
  → many / large extracted XML documents
  → XML entity expansion or huge DOM
  → object materialization / indexing
```

### Fix

- Cap archive entry counts, extracted bytes, and directory depth/paths.
- Reject zip-slip/path traversal and symlinks per policy.
- Cap raw bytes per extracted XML file.
- Forbid DTDs/custom entities when unneeded.
- Enforce aggregate batch CPU/memory/time budgets.
- Enforce per-tenant quotas and bounded queues.
- Monitor output/indexing size and cleanup.
- Test every cap with small synthetic ZIP fixtures.

**Lesson:** A single "file size" check fails when data can inflate across independent stages.

## 80. Case study 6 — SOAP service uses multiple parsers with mismatched policies

### Context

The API gateway validates SOAP payloads and rejects DTDs. A downstream worker later pulls the XML string from a message queue and re-parses it with a different library where DTDs are enabled.

### Mistakes

- Testing only the gateway parser.
- Treating queued messages as trusted.
- Client-controlled content surviving serialization.
- Dropping source provenance across the queue.
- Worker running with different privileges and resources.

### Remediation

1. Enforce safe XML policies at **every parser boundary**.
2. Forbid DTDs in both API and worker contracts.
3. Preserve source/tenant/request IDs for auditing.
4. Enforce queue payload size and dead-letter retry caps.
5. Test the worker parser independently with synthetic fixtures.
6. Audit XSD/XSLT/XInclude stages.
7. Enforce worker-pool resource quotas.

**Lesson:** Passing through a gateway or queue never upgrades untrusted data into trusted input for another parser.

## 81. Case study 7 — SAX stream parser whose handler accumulates text unboundedly

### Context

A team migrates from DOM to SAX to save memory, yet the handler appends all `characters()` events into one giant string to build a report.

### Causes

- Streaming parsers build no tree, yet consumers buffer manually.
- Inputs can contain huge numbers of valid nodes/text.
- No total decoded text cap exists.
- Concurrent requests multiply memory consumption.
- Tests used only tiny documents.

### Fix

- Enforce total text/node quotas inside the consumer handler.
- Flush/batch bounded output or reject when business caps are exceeded.
- Reject DTDs directly in the SAX parser if unneeded.
- Test resource usage with synthetic multi-node/text documents.
- Add deadlines, bounded worker pools, and metrics.

**Lesson:** Streaming is a memory-management technique, not a substitute for post-parse data resource policies.

## 82. Case study 8 — browser XML handling differs from the server parser

### Context

The frontend receives XML responses and renders them via browser DOM APIs while the backend uses a separate XML parser.

### Risks

- Browser `DOMParser`, XSLT, or XML serializers behave differently from server parsers.
- Clients may receive unexpected XML via media-type or API mismatches.
- XML text can flow into HTML via unsafe sinks.
- Content-Type sniffing or MIME confusion can alter interpretation.
- Raw XML may embed URLs or text processed by later steps.

### Defenses

- Parse XML client-side only when required by functionality.
- Cap response/input bytes, document depth, and UI rendering cost.
- Never inject XML text into raw `innerHTML`.
- If using client-side XSLT, audit stylesheets, sources, and outputs.
- Servers must never rely on client guards to protect endpoints.
- Test target browser versions with small synthetic fixtures.

**Lesson:** Server-side XML entity limits do not automatically secure browser-side XML parsing or rendering contexts.

## 83. Case study 9 — 413 at the proxy, yet backend CPU keeps climbing

### Context

The gateway enforces a body cap, yet an internal integration posts XML directly to a backend port bypassing the gateway. The backend lacks matching input/parser quotas.

### Root cause

- An alternate ingress path exists.
- No app-level byte cap is enforced.
- False assumption that "the gateway sits in front of all requests."
- Liveness restarts mask parser resource abuse.
- Error logging floods disk when rejecting.

### Fix

1. Restrict network exposure to authorized ingress paths only.
2. Enforce app-level byte, DTD, and resource limits independently.
3. Require mTLS/service identity for internal callers where appropriate.
4. Test both public and direct internal paths in authorized environments.
5. Align 413/415 error mappings.
6. Record service-level overload metrics, not only gateway 4xx counts.
7. Maintain network-policy/ingress topology evidence.

**Lesson:** Never rely on a single edge layer to protect a backend interpreter reachable via alternate paths.

## 84. Case study 10 — timeouts fail to halt synchronous XML parsers

### Context

A server runs a synchronous parser; clients time out after a few seconds while workers keep parsing and burning CPU. Retries worsen saturation.

### Root cause

- Timeouts applied only to HTTP responses/callers.
- No parser-level entity limits exist.
- Workers lack CPU deadline isolation.
- Retries treat client timeouts as transient errors.
- Queues are unbounded.

### Fix

- Disable DTDs or bound entity expansions at the parser.
- Use bounded worker pools/processes with memory and CPU quotas.
- Use true parser cancellation or process isolation with kill support.
- Never retry malformed or forbidden-DTD errors as transient.
- Alert on active parses persisting after client disconnect.
- Test with small synthetic documents and controlled time budgets without running bombs.

**Lesson:** A clean timeout graph on a dashboard does not prove the workload actually terminated.

## 85. Case study 11 — WAF alerts "Billion Laughs," yet the parser already rejected DTDs

### Context

A WAF rule detects `<!ENTITY` in a request and flags high severity. Application logs record `DTD_NOT_ALLOWED`, with no notable CPU or memory spike.

### Separating evidence

- WAF event: **suspicious input observed** (could be real or a false positive).
- App parser event: **DTD rejected**, provided tests confirm actual config enforcement.
- Entity expansion: **not observed**, when the parser rejects upfront and instrumentation is complete.
- DoS impact: **unconfirmed** if latency and resources stayed flat.
- Protection working: supported by parser policy and test evidence.

### Actions

1. Preserve relevant metadata plus app build and parser version.
2. Correlate request IDs and time windows.
3. Check for false-positive signatures if a request merely **quotes** XML DTD syntax (e.g., documentation/learning content).
4. Stay alert if rejection traffic spikes enough to flood logs.
5. Enforce rate limits and low-cardinality telemetry.
6. Report accurately as "attempt rejected" rather than "DoS exploited."

**Lesson:** The severity of an input pattern differs from actual realized impact.

## 86. Case study 12 — raising limits to "fix" a legacy document error

### Context

A partner sends a large XML document that hits a quota error. The team raises `entityExpansionLimit` or enables large-tree mode to make the transaction succeed.

### Risks

- Widens attack surface for every client.
- Unclear whether the legitimate payload needed DTDs or was simply large XML.
- Unclear whether the quota counts expansions, characters, or nodes.
- Missing concurrency and memory headroom testing.
- Risk of accidentally enabling external entity resolution.
- No rollback plan or profile-scoped quota.

### Safer process

1. Collect input statistics under data-privacy policies.
2. Determine whether the input uses real DTDs or is simply a large DTD-free XML document.
3. Test parsing without DTDs on positive user flows.
4. If legacy DTDs are mandatory, create an isolated profile scoped by caller/format.
5. Set positive unit-verified quotas with external resolvers denied.
6. Measure memory and CPU in staging using synthetic data.
7. Scope by route/tenant/resource budget rather than global unlimited settings.
8. Canary roll out while monitoring rejections and latency.
9. Record owner and expiration for the DTD exception.
10. Schedule migration off unnecessary DTD formats.

**Lesson:** Never fix compatibility issues by infinitely loosening parser safeguards before understanding root causes.

## 87. Code review workflow: tracing from XML input to every parser

Reviewers can trace:

```text
HTTP/queue/file input
  → body decompression/normalization
  → XML parser A
  → XML object/DOM/text
  → optional XSD/XSLT/XPath
  → parser B / SOAP adapter / worker
  → business sinks and output
```

At **every parse boundary**, ask:

- Who controls the input?
- Are DTDs or custom entities supported?
- Is external entity/schema/stylesheet resolution disabled?
- What entity count, size, and document limits apply?
- Are raw and decompressed bytes bounded?
- Does the parser materialize an oversized DOM/object graph?
- Does error handling fall back to a permissive parser?
- Can async/queue retries amplify parse cost?
- Are parse workloads instrumented with metrics?
- Does error handling avoid leaking raw XML or flooding logs?

**A wrapper named `SafeXmlParser` does not prove safety**; read its implementation/config and check regression tests.

## 88. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Normally XML is a few KB so it cannot DoS." | Entity expansion can amplify data dramatically |
| "A 64 KiB body cap is enough." | Expanded text and DOM memory can be far larger |
| "Limiting entity depth is sufficient." | Quadratic blowup depends on reference counts and entity sizes |
| "Only external entities are dangerous." | Internal entities cause XEE DoS |
| "Blocking XXE blocks XEE." | Internal DTD/expansion budgets are also needed |
| "Blocking network makes it safe." | `no_network` does not stop internal XEE |
| "Forbidding DTD blocks `&amp;` too." | Predefined entities and numeric refs still work |
| "Every entity reference is injection." | Valid references are not attacks by themselves |
| "SAX streaming cannot OOM." | Application handlers can buffer unboundedly |
| "Node/Go/Python XML defaults are the same." | Behavior varies by parser, library, version, and flags |
| "`huge_tree=True` improves safety." | It relaxes parser safety limits |
| "`XML_PARSE_NOENT` is harmless for valid XML." | It substitutes entity references and widens attack surface |
| "`NONET` blocks all local file access." | It is only a network control on specific paths |
| "`MaxCharactersFromEntities=0` bans entities." | `0` often means unlimited |
| "One generic sanitizer protects every interpreter." | Context-specific controls are needed |
| "Rejecting after expansion is fine." | Resources may already be exhausted before rejection |
| "XSD validation stops parser DoS." | Parsers work before/during schema validation |
| "Syntactically valid XML is always safe." | Depth, nodes, XSLT, or business sinks can still fail |
| "Adding RAM/autoscaling fixes entity bombs." | Does not replace parser-level budgets |
| "HTTP timeouts stop CPU-bound parsers." | Backend parsers can keep running |
| "No-DTD at the gateway is enough." | Workers or alternate ingress paths may use different parsers |
| "No WAF alerts means no XEE." | Signature detection has blind spots |
| "A WAF alert means DoS succeeded." | Requires CPU/memory/availability evidence |
| "Testing requires sending giant XML bombs." | Tiny DTDs and boundary fixtures usually suffice |
| "One parser test passing secures every route." | Other routes may invoke different parsers |
| "A JDK update cannot alter XML security." | Providers, defaults, and configs can shift |
| "No DTD means no XML DoS." | Huge documents, depth, attributes, and concurrency remain risks |
| "A safe XML parser makes downstream safe." | XPath/XSLT/SQL/HTML/tool sinks still need protection |
| "Logging full XML helps security." | Risks PII/secret leaks and log amplification |
| "Zero parser errors is a perfect metric." | Logging or telemetry agents may simply be broken |
| "Once parser limits pass, AuthZ can be skipped." | Parser availability differs from business authorization |

## 89. Pre-release XML entity limit checklist

### Data and DTD policy

- [ ] Are all endpoints accepting XML explicitly inventoried?
- [ ] Does the business contract genuinely require DTDs/custom entities?
- [ ] If not: are DOCTYPE/DTD declarations rejected **at the parser**?
- [ ] Are external general and parameter entities disabled/denied?
- [ ] Is external DTD/schema/stylesheet resolution blocked or strictly allowlisted?
- [ ] Do XInclude/XSLT/XPath handle external resources under their own policies?
- [ ] Are predefined entities and numeric character references handled properly?
- [ ] Are permissive parser fallbacks avoided when the safe parser rejects?
- [ ] Do legacy DTD exceptions carry scope, owner, expiry, and positive quotas?
- [ ] Does the app avoid building custom entity maps from untrusted documents?

### Resource limits

- [ ] Are raw HTTP bytes capped at both edge and app?
- [ ] Are compressed bodies and inflated bytes capped separately?
- [ ] Does the parser enforce entity expansion count/size/total-char quotas if DTDs are allowed?
- [ ] Are limits verified not to be set to `0`/unlimited through misunderstood semantics?
- [ ] Are XML document characters, depth, nodes, and attributes bounded?
- [ ] Do long text and attribute fields have business caps?
- [ ] Do DOM conversion, object binding, XSD, and XSLT have output/memory/time budgets?
- [ ] Are CPU and heap quotas measured on realistic parser workloads?
- [ ] Are concurrency, queues, and per-tenant quotas bounded?
- [ ] Is cancellation/termination of CPU-bound parsers tested?
- [ ] Does retry policy avoid infinitely retrying malformed or forbidden-DTD payloads?
- [ ] Are XML payloads in ZIPs, SOAP, queues, file uploads, and tool outputs capped consistently?
- [ ] Are there zero direct internal routes bypassing edge protections?

### Framework and implementation

- [ ] Are parser, library, JDK, .NET, Python, Expat, libxml2, Node, and Go versions documented?
- [ ] Are no-DTD/external-disabled flags verified active, failing closed if unsupported?
- [ ] Is `FEATURE_SECURE_PROCESSING` not relied on as standalone proof?
- [ ] Do Java DOM/SAX/StAX and downstream JAXB/XSLT use hardened configurations?
- [ ] Does .NET `XmlReaderSettings` enforce DTD policy, null resolver, and positive budgets when needed?
- [ ] Does Python use APIs suited to untrusted XML rather than assuming stdlib is uniformly safe?
- [ ] Do `lxml`/libxml2 avoid enabling `NOENT`/`DTDLOAD`/`HUGE` without justification?
- [ ] Are Node XML packages reviewed by exact version and semantics?
- [ ] Does Go `encoding/xml` avoid unsafe custom entity mappings?
- [ ] Do SOAP/SAML/XML-signature parsers have security regression tests?
- [ ] Do file/XML readers avoid fetching unapproved URLs/files?
- [ ] Do XML parsers avoid returning raw exceptions or stack traces to clients?

### Testing

- [ ] Do ordinary XML and predefined entities still pass?
- [ ] Is a small internal DTD rejected under the no-DTD profile?
- [ ] Is an external DTD rejected without resolver or network calls?
- [ ] Are small parameter entities and unknown entities tested per contract?
- [ ] Are `max−1`, `max`, and `max+1` tested for bytes, depth, nodes, and chars?
- [ ] Are malformed XML and invalid encodings rejected cleanly?
- [ ] Are compressed payloads and multipart/archive XML covered by tests?
- [ ] Do unsupported parser settings fail cleanly rather than silently ignoring?
- [ ] Do safe tests avoid triggering massive real exponential blowups?
- [ ] Do concurrency tests include resource sandboxes, timeouts, and cleanup?
- [ ] Do regressions run against exact deployed framework/parser versions?
- [ ] Do client error responses match expected status, code, and content type?
- [ ] Are logs, APM, and alerts verified free of raw XML containing secret canaries?
- [ ] Does the parser stay healthy after bursts of rejected requests?
- [ ] Are downstream XSD, XSLT, XPath, DOM, and DB paths tested independently?

### Observability and operations

- [ ] Do metrics for parse duration, CPU, memory, queue depth, and reject reasons have bounded cardinality?
- [ ] Are raw XML strings kept out of metric labels?
- [ ] Are collector and logging failures monitored?
- [ ] Are WAF attempts distinguished from parser rejections and confirmed DoS?
- [ ] Is there an assigned owner for parser/library security updates?
- [ ] Are SLOs and rollback thresholds defined before changing parser budgets?
- [ ] Is there a playbook to isolate XML endpoints or workers during DoS?
- [ ] Does incident evidence capture versions, configs, timestamps, and resource metrics?
- [ ] Is sensitive data restricted in telemetry and forensics?
- [ ] Is urgent containment never delayed solely to capture a full reproduction payload?
- [ ] Do quota increases go through formal review rather than automatic inflation?

## 90. Glossary

| Term | Meaning |
| --- | --- |
| **XML** | Extensible Markup Language, a hierarchical data format |
| **DTD** | Document Type Definition, describing structure and entity declarations |
| **Entity** | Construct representing a character or text fragment |
| **Entity declaration** | Declaration of an entity's value and type |
| **Entity reference** | Syntax invoking an entity, such as `&name;` |
| **General entity** | Entity referenced inside XML document content |
| **Parameter entity** | Entity used within DTD processing |
| **Internal entity** | Entity whose value is declared inline in the DTD |
| **External entity** | Entity referencing an external URI or resource |
| **Predefined entity** | The five built-in XML entities such as `&amp;` and `&lt;` |
| **Numeric character reference** | Character encoded by numeric code point |
| **XEE** | XML Entity Expansion, expansion that can cause DoS |
| **XXE** | XML External Entity, unintended processing of external entities |
| **Billion Laughs** | Common name for nested XML entity expansion bombs |
| **Quadratic blowup** | Amplification via referencing a large entity many times |
| **Parser** | Component reading and interpreting XML syntax |
| **Resolver** | Component locating and opening referenced resources |
| **DOM** | Document Object Model, an XML/HTML node tree |
| **SAX** | Event-driven XML parsing |
| **StAX** | Streaming API for XML in Java |
| **JAXP** | Java API for XML Processing |
| **libxml2** | Widely used C XML parsing library |
| **XmlReader** | Streaming XML reader API in .NET |
| **defusedxml** | Python package hardening standard XML parsers |
| **XInclude** | Mechanism for merging external documents into XML |
| **XSLT** | XML Stylesheet Language Transformations |
| **XPath/XQuery** | XML query/path selection languages |
| **XSD** | XML Schema Definition |
| **Expansion count** | Number of entity references/expansions counted by a parser |
| **Expanded characters** | Number of characters generated after entity resolution |
| **Byte cap** | Limit on raw or decompressed input bytes |
| **Depth limit** | Limit on element nesting or entity nesting depth |
| **Concurrency budget** | Maximum simultaneous parses allowed |
| **Backpressure** | Mechanism preventing unbounded queue growth |
| **Fail closed** | Refusing to process when a mandatory control cannot apply |
| **Resource exhaustion** | Depletion of CPU, RAM, IO, or service capacity |
| **DoS** | Denial of Service, disruption of system availability |
| **SSRF** | Server-Side Request Forgery, forcing the server to request unintended URLs |
| **Taint source/sink** | Untrusted data origin and sensitive interpretation point |
| **Synthetic fixture** | Safe mock data for testing without real-world impact |

## 91. Takeaways

**XML entity limits** are a suite of controls preventing XML parsers from turning small inputs into massive text or computation that exhausts CPU, RAM, or availability. They support injection and DoS prevention, yet **do not replace** protecting downstream interpreters or business logic.

Ten core principles:

1. **Forbid DTDs when unneeded.** This is usually the simplest way to eliminate both entity expansion and XXE paths.
2. **Distinguish XEE from XXE.** Internal entity amplification remains dangerous even when network access and external entities are blocked.
3. **Layer multiple bounds.** Raw/inflated bytes, entity count/total size, document chars, nodes, depth, CPU/time, and concurrency complement one another.
4. **Understand exact parser semantics.** Flags, defaults, units, and `0` meanings vary by implementation and version.
5. **Reject early.** Never parse or expand everything before checking size.
6. **Do not rely on streaming or timeouts alone.** SAX/Go/token readers can still buffer, and backend parsers can keep running after client timeouts.
7. **Protect every parse boundary.** Audit gateways, apps, workers, SOAP, XSD/XSLT, and archive/XML-to-JSON pipelines.
8. **Test safely with explicit oracles.** Small DTDs, boundary fixtures, positive/negative tests, and sandboxes verify key security invariants.
9. **Operate with metrics and budgets.** Monitor parser CPU, memory, queues, and rejections without logging raw payloads or raising limits blindly.
10. **Keep post-parse boundaries safe.** Extracted XML text may flow to SQL/NoSQL, commands, LDAP/XPath, templates, HTML/DOM, URLs, or LLM tools; sinks still need safe APIs, encoding, and AuthZ.

**Most important invariant:** **An untrusted XML document must never dictate how many resources a parser consumes or which external resources it accesses. If business logic does not need DTDs, reject them; if it does, enforce verified positive limits on entity expansion and isolate all external resource access. Every processing stage must also carry CPU, memory, time, depth, and concurrency budgets to prevent DoS even on valid XML.**
