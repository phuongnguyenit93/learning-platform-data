# Anti-Pattern: Enabling External Entities in XML Processing — Why It Is Dangerous and How to Eliminate It

> **Chapter:** Anti-patterns  
> **Lesson:** Enabling External Entities  
> **Module:** SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION  
> **Scope:** Identifying misconfigurations allowing XML parsers to fetch and expand external entities (XML External Entity, XXE); understanding the data-to-resource boundary, file-read/SSRF/leakage/DoS mechanics, and safe replacement designs across web apps, APIs, SOAP, XML imports, SAML, schema validation, XSLT, and tool-using workflows.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what an **external entity** is and when an XML parser can reach outside document contents to access a URI.
2. Distinguish **internal DTDs/entities**, **external general/parameter entities**, **external DTD subsets**, **XInclude**, **XML Schema imports/includes**, and **XSLT document/import** mechanisms.
3. Identify the anti-pattern of **enabling external entities for compatibility convenience** when XML arrives from untrusted sources.
4. Trace **attacker-controlled XML -> parser resolver -> file/network resource -> output/side effect**, along with preconditions turning exposure into an incident.
5. Distinguish **file disclosure**, **SSRF**, **blind interaction**, **resource exhaustion**, and **entity expansion DoS**—never equating detection of an attempt with confirmed exploitation.
6. Enforce a secure default policy **forbidding DTDs and external resolution**, alongside safer alternatives when business workflows genuinely require approved XML DTDs/schemas.
7. Spot commonly misconfigured flags across Java/JAXP, .NET, Python, lxml/libxml2, PHP, Node.js, and Go.
8. Layer byte caps, entity expansion bounds, depth/time limits, network egress restrictions, and least privilege as defense in depth.
9. Design **safe tests avoiding sensitive files or hosts** to prove parsers never invoke resolvers on untrusted documents.
10. Prepare XXE code review checklists, regression tests, operational monitoring, and incident response plans.

## 1. What Is the "Enabling External Entities" Anti-Pattern?

This **anti-pattern** occurs when an XML parser is allowed to **read contents from resources specified inside an XML document**, even though the document comes from a source the application does not trust to choose files or network targets.

For instance, a user-submitted document includes an entity declaration referencing a URI. If configured to **resolve external entities**, the parser attempts to open that URI using the **process/service's privileges**, not the sender's permissions.

Broken invariant:

> **Being permitted to submit XML data does not grant permission to instruct the server which local files to read, network endpoints to call, or external resources to load.**

A parser may follow XML syntax strictly while **violating application security policy**: product, invoice, or webhook data becomes an instruction to fetch resources.

## 2. What Is an External Entity?

In XML, an entity declaration defines either internal replacement text or an external reference via a **system identifier** or public identifier.

**Internal** example, safe regarding external resources when kept bounded (though expansion still needs limits):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE message [
  <!ENTITY team "Operations Team">
]>
<message>Hello &team;.</message>
```

Illustrative **external reference to a harmless URI**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE message [
  <!ENTITY remote SYSTEM "https://example.invalid/example.txt">
]>
<message>&remote;</message>
```

The second snippet merely illustrates **where the resource target sits** (`SYSTEM "...URI..."`). Never fire this against real systems to probe networking, and never treat `example.invalid` as a defense. Safe parsers handling untrusted XML must **reject DTDs or external entities before calling any resolver**.

**Reminder:** Entity declarations are valid XML syntax; they become a vulnerability when apps let **untrusted sources trigger external resource access**.

## 3. DTDs Are the Usual Entry Door

A **Document Type Definition (DTD)** can appear:

- Inside `<!DOCTYPE ... [ ... ]>` as an *internal subset*.
- Via an external DTD in `<!DOCTYPE ... SYSTEM "...">`.
- Inside documents or templates loaded indirectly by another library.
- Through validation or parser configs auto-fetching external declarations.

DTDs define general/parameter entities and XML validation rules. **Most business XML APIs have zero need for DTDs**: webhooks, standardized SOAP calls, or metadata files can validate schemas while disallowing DOCTYPE outright.

Safe baseline:

```text
Untrusted XML payload
  → reject DOCTYPE / DTD when unneeded
  → never resolve external general/parameter entities
  → never fetch external DTDs/schemas from payload URIs
  → parse XML under byte and complexity caps
```

Enable any relaxed capability solely for **documented business requirements**, vetted sources, tight bounds, and verified tests.

## 4. General, Parameter, and External DTDs: Distinct Paths

| Concept | Where Used? | Configuration Mistake |
| --- | --- | --- |
| General entity | Document content/attribute contexts | Allowing external references to resolve from the body |
| Parameter entity | Inside the DTD itself | Blocking general entities while leaving parameter entities able to reach outside |
| External DTD subset | DOCTYPE declaration | Letting parsers fetch external resources to read/validate DTDs |
| Public identifier/catalog | DTD resolver | Using resolvers that fall back to arbitrary URLs |
| Internal entity | Internal DTD declaration | Assuming "no network means safe" and ignoring expansion DoS |
| Predefined entity | `&amp;`, `&lt;`, `&gt;`, `&quot;`, `&apos;` | Blocking every `&...;` and breaking valid XML |

**These mechanisms are not interchangeable.** Disabling external general entities while leaving external parameter entities or external DTD loading active leaves paths open. Equally, blocking network access fails to prevent internal-DTD entity expansion.

## 5. External Entity Trust Boundary

```mermaid
flowchart TD
  A[Untrusted XML: upload / API / webhook / queue] --> B[XML parser]
  B --> C{DTD/entity policy?}
  C -->|Reject DTD, no resolver| D[Parse bounded data only]
  C -->|Permissive| E[External entity / DTD URI]
  E --> F[Resolver uses service credentials]
  F --> G[Local filesystem]
  F --> H[Network / internal services]
  G --> I[Response / log / result / transform]
  H --> I
  J[AuthN/AuthZ + resource policies] --> D
  K[Resource budgets + outbound restrictions] --> D
```

The **source** is XML controlled by callers, partners, or uploads. The **sink** is the resolver, filesystem/network API, or downstream renderer consuming fetched results.

The core danger is not the keyword `SYSTEM` itself—it is **passing an externally controlled resource identifier straight into a privileged resource-access API**.

## 6. Why Is This a Design Flaw Rather Than a Formatting Bug?

XML documents **cannot confer server permissions**. Callers authorized solely to send *invoice data* gain control, via permissive resolvers, over:

- Which resources open.
- Under which OS/service identity.
- Whether network or filesystem calls occur.
- Whether external contents merge into the parsed tree.
- How much time/memory the resolver blocks on.
- Whether fetched content propagates to responses or logs.

A syntactically valid document can still breach **access authority and resource budgets**. This shares the exact **data-to-command promotion** pattern of SQL/OS/template injection: data steers privileged execution.

## 7. File Disclosure: Parsers Are Not File Servers

When resolvers can read local filesystems, external entities tell the parser to open `file:` URIs. **Successful reads depend on parser, configuration, process permissions, entity type, and output paths.**

Risks include:

- Confidential internal config files.
- Secrets mounted inside containers.
- Other tenants' logs or reports.
- Local metadata or template files.
- Files readable by the API service yet outside the sender's authorization.

A log entry showing "valid XML" proves nothing about file disclosure. Confirming disclosure requires **evidence the resource opened and contents leaked via responses, logs, files, or tools**.

**Primary defense:** block DTD/external entity resolution; reinforce with OS/process least privilege and keep unneeded secrets away from parser hosts.

## 8. SSRF: XML Parsers as Unintended HTTP Clients

When resolvers fetch URLs from documents, apps suffer **Server-Side Request Forgery (SSRF)**—outbound requests steered by untrusted data.

Potential effects:

- Reaching unintended internal endpoints.
- Pivoting into private networks inaccessible to the sender directly.
- Triggering side effects on weakly protected internal APIs.
- Latency/timeout spikes against slow URLs.
- Internal details leaking in error messages or logs.
- User-steered DNS/proxy traffic.

Impact depends on actual resolver capabilities, DNS/redirect rules, egress controls, network segmentation, and target-endpoint auth.

**External entities are not restricted to HTTP; "disabling HTTP clients" never substitutes for blocking external resolution.**

## 9. Blind XXE: Outbound Effects Without Reflected Responses

Many endpoints omit entity values from responses. Silence inside HTTP 200/400 bodies **never proves the parser skipped the resource**.

Blind activity appears in:

- Resolver callback counters.
- Filesystem access telemetry where enabled.
- DNS, proxy, and egress logs.
- Parser error codes and timeouts.
- Process-level network events.
- Service-account resource audit trails.

Still, a **DNS lookup** alone does not confirm HTTP body transfer, and an **outbound connect** alone does not confirm data exfiltration. Separate attempted access, resolution, connection, read, and content disclosure.

In tests, use **in-memory fake resolvers** or egress-denied sandboxes measuring *zero resolver calls*, never targeting sensitive live endpoints.

## 10. XXE vs XML Entity Expansion DoS

| Risk | Mechanism | Core Defense |
| --- | --- | --- |
| XXE | Entities/DTDs referencing file/network resources | No DTD/external resolver; egress/FS isolation |
| Internal entity expansion (XEE) | Nested internal entities generating huge text | No DTD; positive expansion budgets |
| Quadratic entity amplification | Repeatedly referencing a large entity | Cap total expansion size and reference count |
| Document size/depth DoS | Massive elements/attributes/text without DTDs | Cap raw/inflated bytes, depth, nodes, and time |
| XSLT/XInclude access | Other XML features fetching external resources | Dedicated resolver/import policies |
| XML -> SQL/HTML downstream | Parsed values reaching downstream interpreters | Parameterization, encoding, AuthZ |

**Turning off external entities closes only one class of resource abuse.** Keep bounding entity counts/sizes, tree depth, concurrency, and every downstream sink.

## 11. XInclude Is Not an External Entity

**XInclude** merges external documents directly into an XML tree. Because it operates outside DTD entity declarations, code disabling external entities can still leak if **downstream code evaluates XInclude**.

Review questions:

- Does the app invoke XInclude processing?
- Can senders control `href` attributes?
- Which resolver loads the target URI?
- Are URL/file schemes, redirects, and local file reads blocked?
- Are include depth, counts, and total output bytes capped?
- Can untrusted XML trees inject unauthorized content downstream?

**Never cite "XXE disabled" as proof XInclude is disabled.** Test XInclude explicitly whenever enabled.

## 12. XSLT and XSD Also Fetch External Resources

An XML pipeline frequently chains multiple interpreters:

```text
Untrusted XML
  → XML parser
  → XSD validator / schema importer
  → XSLT transformation
  → XPath query
  → serializer/output
```

Even when the first parser blocks external entities:

- Schema imports/includes can fetch remote URIs.
- XSLT imports/includes or document-reading functions can load external files/URLs.
- Concatenated XPath expressions create independent XPath injection.
- User-controlled XSLT source expands transform engine capabilities.
- XML signature validation can process external references and transforms.

**Every transformer, validator, and resolver needs its own security policy**, not just one input-parser flag.

## 13. "Valid XML" Is Not "Safe XML"

All of these claims fall short:

- "XML passed syntax validation."
- "Client sent `Content-Type: application/xml`."
- "File is signed/hashed."
- "XSD validated after parsing."
- "Arrived from an internal queue."
- "Came straight from our database."
- "WAF logged zero alerts."

Why: **resource loading fires during parsing**, before post-parse validation or inside downstream stages. Hashes prove byte integrity, never that contents are trustworthy directives for local file or network access.

**Evaluate trust by actor, provenance, privileges, and executed APIs**, not XML appearance.

## 14. Stored / Second-Order XXE: Persisted XML Remains Untrusted

An app might save uploaded XML straight to object storage, then hours later:

```text
Uploaded XML (untrusted)
  → stored in object storage
  → admin/reporting worker reads it
  → legacy XML parser resolves DTD
  → privileged file/network access
```

If uploads store raw bytes without parsing, gateway DTD checks never run. Meanwhile, privileged batch workers run permissive parsers later.

Defenses:

1. Enforce XML policies and quotas at **every parse boundary**.
2. Track source provenance, tenant, and file ID.
3. Ban permissive parsers inside admin/background workers.
4. Restrict file/process/egress rights per worker.
5. Test both ingestion and deferred processing paths.
6. Enforce retention, quarantine, and safe viewing during triage.

**Persisted data never becomes trusted syntax merely by entering internal storage.**

## 15. "Enabling Briefly for Compatibility" Is an Operational Anti-Pattern

A frequent incident pattern:

```text
Partner submits XML with DTD
  → parser rejects it
  → developer enables external DTD loading / entity resolution
  → happy-path integration tests pass
  → security tests and risk reviews get skipped
```

This is an anti-pattern because **compatibility with a rare legacy document** gets solved by **expanding server resource-access rights for all untrusted inputs**.

Better handling:

- Confirm whether DTDs are genuinely mandated by the business contract.
- Separate predefined entities from custom/external DTDs.
- Bundle local trusted copies of fixed schemas.
- Enforce strict allowlisted catalogs/resolvers without arbitrary fallbacks.
- Restrict any exception solely to approved flows, callers, and profiles.
- Block arbitrary external entity URIs and cap resource budgets.
- Assign owners, expiry dates, and regression tests to every exception.

## 16. Default Defensive Principles

**When untrusted XML does not need DTDs**, enforce a profile that:

1. **Forbids DOCTYPE/DTDs** prior to entity processing.
2. **Disables external general entities.**
3. **Disables external parameter entities.**
4. **Disables external DTD loading.**
5. **Enforces a deny-by-default resolver** rejecting arbitrary network/file URIs.
6. **Keeps unnecessary entity substitution modes off.**
7. Caps raw/decompressed bytes and XML tree complexity.
8. Caps execution time, memory, and concurrency.
9. Never falls back to permissive parsers on error.
10. Runs positive/negative fixtures on the exact runtime version.

If a parser fails to support mandatory restrictions, **fail closed**: never continue with permissive defaults.

## 17. Safe Design: Apps That Need No Resolver

```mermaid
flowchart TD
  A[Untrusted XML bytes] --> B[HTTP/file size cap]
  B --> C[XML parser no-DTD profile]
  C --> D{DOCTYPE present?}
  D -->|Yes| E[Reject: DTD_NOT_ALLOWED]
  D -->|No| F[Parse with external resolution disabled]
  F --> G[Schema/semantic validation]
  G --> H[AuthZ and safe downstream APIs]
  I[CPU/memory/depth/time quotas] --> C
  J[Network egress default deny] --> F
```

This eliminates malicious resolver paths while still requiring output encoding and authorization across downstream SQL, LDAP, template, or browser DOM interpreters.

## 18. Prohibiting DTDs ≠ Prohibiting the Five Predefined Entities

A common myth driving unsafe DTD configs: "Without DTDs, the parser breaks on `&amp;`."

Valid XML needing zero custom DTDs:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<message>
  <name>A &amp; B</name>
  <operator>&lt;=</operator>
  <quote>&quot;hello&quot;</quote>
</message>
```

The five predefined XML entities and numeric character references (`&#65;`, `&#x41;`) are built into XML itself. A parser configured with **DTD prohibited** continues supporting standard XML text references per contract.

**Never relax external resource access simply because test data mishandled XML escaping.** Distinguish data-escaping bugs, custom entity declarations, and genuine external DTD requirements.

## 19. Why `no_network` Alone Is Insufficient

Options like `no_network` or `LIBXML_NONET` generally curb **built-in network fetches**. They do not guarantee:

- Local `file:` URIs stay blocked.
- In-memory/custom resolvers stay uncalled.
- Internal entities are disabled.
- Both external general and parameter entities stay disabled.
- XInclude/XSLT/XSD imports cannot load resources elsewhere.
- Native extensions/plugins lack separate fetch callbacks.
- Redirects and DNS resolution stay confined everywhere.

**Network egress controls and parser policies are independent layers.** True defense stops documents from **specifying external resources at all**, rather than relying solely on transport blocks.

## 20. Fail-Closed Configuration: Never Swallow Unsupported-Feature Errors

Dangerous pattern:

```text
Try disabling external entities
  → parser throws unsupported-feature error
  → app logs a warning
  → app keeps parsing with permissive defaults
```

Developers assume XXE is blocked while production silently ignores the setting. Do instead:

1. Initialize parser/security profiles once with explicit settings.
2. Abort startup or disable XML ingestion whenever **mandatory** security features fail.
3. Record parser provider and version in build/diagnostic metadata.
4. Verify via runtime tests sending a **tiny DTD and fake resolver**, not by reading config lines alone.
5. Never silently swap parser implementations upon errors.
6. Return controlled "XML feature unavailable" errors instead of permissive fallbacks.
7. Never echo raw exceptions or provider internals publicly.

**Calling a security setter does not prove the setting took effect.**

## 21. Java JAXP DOM: Blocking External Entities and DTDs

Implementation when business logic needs no DTDs:

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class XmlReaderPolicy {
    private static final int MAX_XML_BYTES = 64 * 1024;

    public static Document parse(byte[] raw) throws Exception {
        if (raw == null || raw.length > MAX_XML_BYTES) {
            throw new IllegalArgumentException("XML_TOO_LARGE");
        }

        DocumentBuilderFactory f =
            DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);
        f.setXIncludeAware(false);

        // Feature names must be supported by the selected JAXP provider.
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

        DocumentBuilder builder = f.newDocumentBuilder();
        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException("EXTERNAL_RESOURCE_DENIED");
        });

        return builder.parse(new ByteArrayInputStream(raw));
    }
}
```

Key notes:

- **`disallow-doctype-decl`** is essential whenever DTDs are unneeded.
- Disable both external **general** and **parameter** entities plus external DTD loading.
- `ACCESS_EXTERNAL_DTD/SCHEMA` enforce JAXP-level access limits.
- Explicit resolvers reject instead of opening payload-supplied URIs.
- `FEATURE_SECURE_PROCESSING` applies provider-dependent resource limits **without replacing** DTD bans.
- Raw byte caps curb memory spikes without substituting for parser policy.

**Verify against your exact JDK, JAXP provider, and version.** Never catch unsupported-feature exceptions only to fall back to defaults.

## 22. Java DOM: Do Not Rely Solely on `setExpandEntityReferences(false)`

A common mistake adds only:

```java
factory.setExpandEntityReferences(false);
```

This primarily adjusts **how DOM represents entity references**, never guaranteeing:

- DTDs go unread.
- External DTDs stay unloaded.
- External parameter entities stay blocked.
- Entity resolvers stay uncalled.
- Internal entity DoS is stopped.
- XInclude and XSLT are disabled.

Block at the gate: forbid DOCTYPE/DTDs, lock down resolvers, and block external access. `setExpandEntityReferences(false)` can stay as complementary defense in depth where compatible, never as the sole defense.

## 23. Java SAX: Streaming Does Not Replace Resolver Policies

In Java SAX:

- `SAXParserFactory`/`XMLReader` expose feature flags for external general and parameter entities.
- External DTD loading can be configured separately.
- `EntityResolver` supplies content for external identifiers.
- SAX handlers see events only; **DTD processing can fire before handler events**.
- Handlers themselves can still buffer excessive text in memory.

Reference policy configuration:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;

SAXParserFactory sax = SAXParserFactory.newInstance();
sax.setNamespaceAware(true);
sax.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl",
    true
);
sax.setFeature(
    "http://xml.org/sax/features/external-general-entities",
    false
);
sax.setFeature(
    "http://xml.org/sax/features/external-parameter-entities",
    false
);
sax.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
```

After instantiating the SAX parser/`XMLReader`, configure external DTD loading and a denying resolver per provider and **test at runtime**. Do not treat this snippet as a full production SAX service.

## 24. Java StAX: Disable Both DTD Support and External Entities

For StAX, configure `XMLInputFactory`:

```java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false
);
factory.setProperty(
    XMLInputFactory.IS_REPLACING_ENTITY_REFERENCES, false
);
factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("EXTERNAL_RESOURCE_DENIED");
});
```

**Never set only `IS_REPLACING_ENTITY_REFERENCES=false` assuming external references are disabled.** Set `SUPPORT_DTD=false`, disable external entities, and lock the resolver per provider.

Providers may reject properties or alter semantics—**fail closed**. Frameworks like JAXB/SOAP may instantiate their own readers, so audit the **actual runtime readers** in production.

## 25. Java JAXP: When Legacy Systems Must Accept DTDs

Some signed/legacy XML profiles require DTDs. Govern exceptions with:

1. Confirmed business owner necessity and explicit data contract.
2. Internal DTDs or a **strict local fixed catalog** only.
3. External general/parameter entities blocked per source policy.
4. Resolvers barred from arbitrary URI fallbacks.
5. Restricted JAXP `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA`.
6. Positive entity-expansion budgets matched to JDK/parser behavior.
7. Byte, depth, node, time, and concurrency caps.
8. Targeted tests confirming accepted profiles pass and external URIs fail.
9. Independent external-access policies across XSLT/XSD stages.
10. Rollback, expiry, and migration plans to retire the exception.

JDKs expose security properties such as `jdk.xml.entityExpansionLimit`, `jdk.xml.totalEntitySizeLimit`, and `jdk.xml.maxGeneralEntitySizeLimit`. **Limits and property names vary across JDKs/providers**—check exact version documentation, units, and defaults, avoiding "unlimited" settings.

## 26. .NET XmlReader: No-DTD Profile

Safe small-XML parser example:

```csharp
using System;
using System.IO;
using System.Xml;

public static class SafeXml
{
    private const int MaxInputBytes = 64 * 1024;

    public static int CountElements(byte[] raw)
    {
        if (raw == null || raw.Length > MaxInputBytes)
            throw new InvalidDataException("XML_TOO_LARGE");

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 1_000_000,
            MaxCharactersFromEntities = 10_000
        };

        using var input = new MemoryStream(raw, writable: false);
        using var reader = XmlReader.Create(input, settings);

        int elements = 0;
        while (reader.Read())
        {
            if (reader.NodeType == XmlNodeType.Element)
            {
                if (reader.Depth > 64 || ++elements > 10_000)
                    throw new XmlException("XML_COMPLEXITY_LIMIT");
            }
        }
        return elements;
    }
}
```

- **`DtdProcessing.Prohibit`** rejects DTDs per reader policy.
- **`XmlResolver = null`** blocks external resource fetches.
- **`MaxCharactersInDocument`** caps character budgets.
- **`MaxCharactersFromEntities`** bounds entity expansion in profiles permitting DTDs.
- Depth/element counts check complexity alongside pre-parse byte limits.
- Never return raw `XmlException.Message` publicly.

**`0` does not always mean "zero expansion"**—in `XmlReaderSettings`, `0` can mean unlimited. Always set positive tested quotas when DTDs are enabled rather than guessing `0`.

## 27. .NET Wrappers: Pass Hardened Readers Explicitly

Applications frequently call:

- `XmlDocument.Load(...)`
- `XDocument.Load(...)`
- `XmlSerializer.Deserialize(...)`
- `XPathDocument`
- `XslCompiledTransform`
- SOAP/WCF or XML framework adapters.

If wrappers construct default internal readers, **hardened `XmlReader` policies elsewhere do not protect them**. Pass configured **`XmlReader`** instances explicitly whenever supported, and audit schema/transform resolvers separately.

Document clearly:

- XML runtime/.NET version.
- Effective `DtdProcessing` at each call site.
- Trusted schemas/catalogs and resolvers.
- Process file/network permissions.
- Raw/decompressed input and output caps.
- Real-path small-DTD rejection test results.

**One legacy import helper using a default parser breaks security even when the main endpoint is hardened.**

## 28. Python: `defusedxml` Instead of Permissive External Entity Handling

Example when inputs need no DTDs:

```python
from defusedxml import ElementTree as SafeET
from defusedxml.common import (
    DTDForbidden,
    EntitiesForbidden,
    ExternalReferenceForbidden,
)
from xml.etree.ElementTree import ParseError

MAX_XML_BYTES = 64 * 1024

def parse_xml_untrusted(raw: bytes):
    if not isinstance(raw, bytes):
        raise ValueError("INVALID_TYPE")
    if len(raw) > MAX_XML_BYTES:
        raise ValueError("XML_TOO_LARGE")

    try:
        return SafeET.fromstring(
            raw,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (
        DTDForbidden,
        EntitiesForbidden,
        ExternalReferenceForbidden,
        ParseError,
    ) as exc:
        raise ValueError("INVALID_XML") from exc
```

Key takeaways:

- Block DTDs, custom entities, and external references at the parser wrapper.
- Raw size caps do not replace parser/semantic limits.
- Keep raw exceptions and XML out of public responses.
- Still bound depth, node count, processing time, and worker concurrency.
- Verify exact `defusedxml` version/module APIs and the underlying XML parser.

**Never assume every Python XML module shares identical protections**, especially across SAX/DOM, `lxml`, custom loaders, or third-party wrappers.

## 29. Python `lxml`: Three Options That Can Create False Confidence

A commonly proposed profile:

```python
from io import BytesIO
from lxml import etree

def parse_lxml_restricted(raw: bytes):
    if len(raw) > 64 * 1024:
        raise ValueError("XML_TOO_LARGE")

    parser = etree.XMLParser(
        load_dtd=False,
        resolve_entities=False,
        no_network=True,
        huge_tree=False,
        recover=False,
    )
    tree = etree.parse(BytesIO(raw), parser)
    if tree.docinfo.doctype:
        raise ValueError("DTD_NOT_ALLOWED")
    return tree
```

**Critical warning:** `tree.docinfo.doctype` runs **after the parser has already processed the document**. That is not pre-processing DTD blocking, and those flags do not constitute strict parser-level *no-DTD* enforcement. Hence this code **merely illustrates the limits of options plus post-parse checks**—do not adopt it as a complete solution where untrusted XML requires pre-parse DTD prohibition.

For strict no-DTD enforcement, pick APIs capable of rejecting DOCTYPE during parsing and prove it with tests. Track `lxml`/`libxml2` versions, resolver hooks, and downstream XPath/XSLT/XInclude paths; `no_network` does not block local file access in every resolver.

## 30. libxml2: Avoid Enabling `NOENT`, `DTDLOAD`, or `HUGE`

Watch closely in `libxml2` and its wrappers:

| Option | Primary Effect | Risk on Untrusted XML |
| --- | --- | --- |
| `XML_PARSE_NOENT` | Substitutes entity references | Can trigger expansion/external resolution depending on path |
| `XML_PARSE_DTDLOAD` | Loads external DTDs | Expands external resource access |
| `XML_PARSE_DTDVALID` | DTD validation | Can trigger DTD loading |
| `XML_PARSE_NONET` | Limits built-in network fetches | Does not stop internal XEE or guarantee local-file blocking |
| `XML_PARSE_HUGE` | Relaxes parser bounds | Raises memory/CPU amplification risk |

**Never add `NOENT` just "to decode `&` correctly," and never add `DTDLOAD` merely to appease legacy files.**

Behavior varies by `libxml2` version and custom resolver callbacks—test against the actual runtime. Prefer APIs explicitly forbidding DTDs before parsing untrusted inputs.

## 31. PHP `DOMDocument` and `XMLReader`: Avoid Outdated Advice

PHP exposes multiple `libxml`-backed XML APIs whose defaults and behaviors vary across PHP versions.

When reviewing, check:

- `DOMDocument::loadXML` / `DOMDocument::load`
- `DOMDocument::resolveExternals`
- `DOMDocument::substituteEntities`
- `XMLReader` properties controlling DTD loading, entity substitution, and validation
- `LIBXML_NOENT`, `LIBXML_DTDLOAD`, `LIBXML_NONET`, `LIBXML_PARSEHUGE`
- `XSLTProcessor`, XInclude, and schema validation
- Custom wrappers invoking XML parsers indirectly.

**Never treat `libxml_disable_entity_loader` as a magic switch**: it is deprecated in PHP 8+ and semantics/requirements differ across versions. On modern runtimes, apply parser-specific policies rejecting unneeded DTDs, denying external fetches, and verifying downstream paths.

If the library cannot **forbid DTDs before processing**, switch libraries/profiles rather than relying on regex checks.

## 32. Node.js: Which XML Package Matters Most?

Node has no single built-in XML security config spanning packages. Projects mix SAX readers, DOM adapters, XML-to-JSON converters, SOAP clients, and native `libxml` bindings.

Check:

1. Exact package name, version, and dependency tree.
2. Actual DTD and external entity behavior.
3. Whether any API uses resolvers or fetches external resources.
4. What options like `processEntities`/`resolveEntities` **actually mean in that package**.
5. Whether DOCTYPE fails immediately inside the parser.
6. Whether fallback code calls a second parser.
7. Whether SOAP/XML-to-JSON materializes oversized objects.
8. Which routes ingest XML and what body caps apply.
9. Whether parser errors/logs leak raw XML source.
10. Whether negative fixtures pass against the exact installed version.

**Never copy config flags from one Node XML package to another.** If DTD rejection or external-resolution denial is unverified, swap parsers.

## 33. Node/Express: Guarding Bodies Before Calling an XML Parser

Endpoint injecting `secureXmlParser` as a mandatory dependency (whose implementation must be verified independently):

```javascript
import express from "express";

export function buildApp(secureXmlParser) {
  const app = express();

  app.post(
    "/api/xml",
    express.raw({
      type: "application/xml",
      limit: "64kb",
      inflate: false
    }),
    (req, res, next) => {
      if (!Buffer.isBuffer(req.body)) {
        return res.status(415).json({
          code: "UNSUPPORTED_MEDIA_TYPE"
        });
      }

      try {
        const parsed = secureXmlParser(req.body);
        return res.json({ recordId: parsed.id });
      } catch (err) {
        const inputCodes = new Set([
          "DTD_NOT_ALLOWED", "INVALID_XML",
          "EXTERNAL_ENTITY_DENIED", "XML_COMPLEXITY_LIMIT"
        ]);
        if (!inputCodes.has(err?.code)) return next(err);

        const tooComplex = err.code === "XML_COMPLEXITY_LIMIT";
        return res.status(tooComplex ? 413 : 400).json({
          code: tooComplex ? "XML_TOO_COMPLEX" : "INVALID_XML"
        });
      }
    }
  );

  app.use((err, _req, res, _next) => {
    const tooLarge = err?.type === "entity.too.large";
    const notEncoded = err?.type === "encoding.unsupported";
    const status = tooLarge ? 413 : notEncoded ? 415 : 500;
    const code = tooLarge ? "BODY_TOO_LARGE"
      : notEncoded ? "UNSUPPORTED_ENCODING"
      : "INTERNAL_ERROR";
    res.status(status).json({ code });
  });

  return app;
}
```

**No specific parser package is endorsed by name here.** `secureXmlParser` must independently prove no-DTD enforcement, external-resolver denial, complexity bounds, schema validation, and zero fallback.

`inflate: false` rejects compressed bodies at the raw parser; since reverse proxies may decompress upstream, enforce caps both pre- and post-decompression.

## 34. Go `encoding/xml`: Not a Full DTD-Aware External Resolver

Go's standard `encoding/xml` does not behave as a full external-DTD/entity processor like DTD-heavy libraries. This **reduces external-entity surface** in that specific API, yet never guarantees app-wide safety if:

- App code manually fetches URIs read from XML attributes.
- Custom entity mappings or parser extensions are wired up.
- Parsed XML passes to external tools or other libraries.
- Downstream steps run XSLT or native XML engines.
- SOAP envelopes flow through a different adapter.
- Decoded XML values trigger downstream file/URL injection.

Using `xml.Decoder`, a no-DTD policy can reject `xml.Directive` tokens alongside caps on bytes, depth, elements, text, and attributes.

**Never implement a custom file/network resolver just to "act like a full XML parser"** if business requirements do not demand it.

## 35. Go: Bounded XML Parsing Rejecting DTDs

```go
package xmlpolicy

import (
    "bytes"
    "encoding/xml"
    "errors"
    "io"
)

const (
    MaxBytes    = 64 * 1024
    MaxDepth    = 64
    MaxElements = 10_000
)

var (
    ErrLimit = errors.New("XML_LIMIT_EXCEEDED")
    ErrDTD   = errors.New("DTD_NOT_ALLOWED")
)

func Validate(raw io.Reader) error {
    input, err := io.ReadAll(io.LimitReader(raw, MaxBytes+1))
    if err != nil {
        return err
    }
    if len(input) > MaxBytes {
        return ErrLimit
    }

    decoder := xml.NewDecoder(bytes.NewReader(input))
    decoder.Strict = true

    depth, elements := 0, 0
    for {
        t, err := decoder.Token()
        if err == io.EOF {
            break
        }
        if err != nil {
            return err
        }
        switch t.(type) {
        case xml.Directive:
            // Strict policy: reject all Directives, including DOCTYPE.
            return ErrDTD
        case xml.StartElement:
            depth++
            elements++
            if depth > MaxDepth || elements > MaxElements {
                return ErrLimit
            }
        case xml.EndElement:
            depth--
        }
    }
    if depth != 0 {
        return errors.New("MALFORMED_XML")
    }
    return nil
}
```

This illustrates a DTD-rejecting validation pass. **Add** attribute counts, text-byte caps, name-length limits, AuthN/AuthZ, error mapping, and deadline/concurrency limits—and never populate `Decoder.Entity` from untrusted declarations to emulate external entity support.

## 36. Locking the First Parser While Reparsing Permissively Downstream

A subtle anti-pattern:

```text
HTTP endpoint
  → Safe parser A (no-DTD)
  → serialize XML/string
  → worker or report service
  → Parser B (DTD/external resolution enabled)
```

Even when the edge API blocks DTDs safely, persisted XML or re-serialized equivalents travel through queues, SOAP clients, or downstream converters.

Inventory across: HTTP middleware, XSD validators, SOAP/SAML components, XML-to-object mappers, XSLT/XPath, report renderers, queue consumers, cron jobs, document converters, and AI/tool pipelines.

**Apply identical policies at every site interpreting untrusted XML.** Every distinct parser call site needs independent security tests.

## 37. "Signed XML" Does Not Authorize External Entities

XML digital signatures verify bytes/structure under canonicalization rules; they do **not** mean:

- Arbitrary entity references are permitted.
- The parser may read local files or internal endpoints.
- The signer holds server-side resource authority.
- Signature verification ran prior to every resource access.
- External signature references/transforms are permitted.
- Resource budgets are unnecessary.

Especially in SAML and XML Signature verification, audit exact ordering of parsing, verification, and post-verify node selection. **Never relax external resolution merely because "the document is signed."**

## 38. SOAP Services and Default DTD Behavior

SOAP frameworks usually parse XML envelopes internally without controllers ever touching `DocumentBuilderFactory`.

Audit SOAP stack/parser versions, envelope/body limits, DTD defaults, external general/parameter entities, external DTD loading, WS-Security/XML signature transforms, XSD imports, MTOM attachments, fault serialization, retry/queue reparsing, and AuthN/AuthZ.

**Supporting SOAP does not require enabling DTDs.** Whenever protocols omit DTDs, enforce no-DTD profiles across all parser layers.

## 39. SAML and Metadata: Two Different Privilege Flows

Identity services handle SAML messages and fetch IdP metadata:

- Signed SAML assertions still need parser limits and audience/issuer/recipient/time checks.
- Metadata fetching is an administrative workflow requiring dedicated trust anchors, URI policies, and approvals.
- Entity/system identifiers inside incoming SAML XML never automatically become trusted metadata URLs.
- Signature references/transforms require auditing independently of DTDs.
- Parsers read XML before signature validation, so entity policies apply immediately.
- Never dump assertions carrying secrets/tokens into logs while debugging XXE.

**Admin features fetching approved metadata never justify letting arbitrary XML trigger URL fetches.**

## 40. Trusted XML Catalogs and Their Limits

Legacy integrations requiring DTDs can use catalogs mapping **known public/system identifiers** to server-bundled copies:

```text
Allowed profile: legacy-invoice-v1
DTD identifier: approved-id
Mapped resource: packaged and verified version
Arbitrary URL/file path: rejected
Network fallback: disabled
Expansion count/size: bounded
Parsing identity: least privilege
```

Catalogs require fixed mappings, zero user-steerable wildcards, disabled network fallbacks, hash/version-pinned local files, strict expansion/depth/time caps, targeted tests, and migration plans.

**Catalogs do not make untrusted DTDs trustworthy commands and do not automatically stop entity amplification.**

## 41. If Business Logic Needs "a Few Entities," Avoid Enabling Resolvers

If partners want placeholders like `&company;`, choose safer options:

- Use explicit XML elements like `<company>...</company>`.
- Carry typed fields instead of custom DTDs.
- Map allowlisted enums to server-owned constants.
- Substitute values **post-parse** using context-safe data binding.
- Use trusted templates with untrusted inputs bound as values.
- Negotiate clean data contracts instead of loosening service-wide parser privileges.

Never build a custom recursive entity expander accepting caller-supplied declarations—it recreates XEE/XXE under a new name.

## 42. Enabling DTD Validation to "Block Bad XML" Backfires

Validation enforces schemas, yet turning on DTD validation often triggers reading external subsets, processing parameter entities, and invoking resolvers—allowing:

- Callers to inject external URIs.
- Parsers to spend network/file I/O.
- Validation to run mid-parse without addressing authorization.
- Schema-valid documents to still fail business authorization.
- Logs/exceptions to leak internal filesystem paths.

Use preloaded trusted XSDs/schemas with external imports disabled and an independent strict entity policy.

## 43. Enabling Entity Substitution Just to "Get Plain Text" Breaks Boundaries

Anti-pattern:

```text
Enable entity replacement
  → expanded text looks convenient
  → developer assumes output is harmless plain data
```

Hidden flaw: **generating that text may have opened local files or network resources**, which the app then emits in HTTP responses or logs unknowingly.

Stick to standard predefined entities/numeric references and ban custom DTDs/external resolution. Never enable `NOENT`/entity substitution merely to decode `&` characters.

## 44. Egress and Filesystem Sandboxing as Defense in Depth

### Network

- XML worker network egress is deny-by-default.
- Permit connections solely to known dependencies.
- Validate schemes, hosts, IPs, and redirects on authorized HTTP clients.
- Isolate parsers from internal control planes.
- Enforce timeouts and outbound byte quotas.
- Audit blocked egress without logging secrets.

### Filesystem

- Run services under least privilege.
- Mount only required files.
- Omit unneeded credentials/secrets from worker mounts.
- Use read-only root filesystems where practical.
- Constrain host/container privileges and object-storage scopes.
- Enforce per-tenant isolation and AuthZ.

**Sandboxes shrink blast radius without replacing no-DTD policies**, and denying networks never blocks local file reads by itself.

## 45. Worker Privileges Matter More Than the Uploader's Permissions

A user authorized solely for Tenant A may submit XML to a worker whose service account reads multiple tenants, sees local secret mounts, or reaches internal networks.

When external resolvers inherit worker privileges, XML input commands authority far beyond the caller's.

Use **delegated/scoped worker identities** where appropriate, bind file/tenant IDs to verified principals, and never trust `tenantId` inside XML as authority. Give parsers only permissions required to read business data.

## 46. Parsed XML Still Feeds Downstream Injection Sinks

| XML Data | Downstream Sink | Control |
| --- | --- | --- |
| `username`, `name` | SQL/NoSQL | Parameterization / strict schemas |
| `sort` | Dynamic SQL identifiers | Trusted constant mappings |
| `fileId` | Filesystem / object storage | Server-owned keys, AuthZ |
| `url` | HTTP client | Scheme/host/IP/egress policies |
| `filter` | LDAP / XPath | Context-specific binding/escaping |
| `templateText` | Template compiler | Trusted source / data binding |
| `description` | HTML / DOM | Output encoding / safe DOM APIs |
| `arg` | OS process | Fixed executables, typed `argv` |
| `message` | Logs / CSV | Structured logging / formula policy |
| `promptText` | LLM context | Treat as data, backend tool authorization |

**XXE guards one boundary in the input -> interpreter chain**; closing it leaves SQL/XSS/OS/prompt sinks in need of their own protections.

## 47. API Authentication Does Not Replace Parser Policies

Authenticated users can still:

- Upload third-party XML documents.
- Hold upload rights without local host file-read rights.
- Accidentally submit files carrying external DTDs/parameter entities.
- Cause DoS via concurrent heavy requests.
- Operate via compromised credentials.

AuthN/AuthZ guard tasks and resources; XML parser policies guard **syntax and resource resolution**; rate/resource quotas guard availability. Keep all three distinct.

## 48. MIME Types and File Extensions Never Stop XXE

- `Content-Type` headers are client-supplied.
- `.xml` extensions can be spoofed.
- ZIP, Office, SVG, and SOAP payloads embed XML.
- XML can arrive wrapped in JSON/queues/files for deferred parsing.
- Syntactically valid XML files can still declare external entities.

**Picking parsers by media type is necessary yet insufficient.** Audit every actual parsing component, including document converters.

## 49. SVG, Office Documents, and Indirect XML

```text
Uploaded document
  → archive/media parser
  → XML subset
  → converter/thumbnail/previewer
  → output
```

Audit which parser/engine touches XML, its DTD/external policy, external images/fonts/stylesheets, archive extraction limits, converter network/file privileges, and HTML/output rendering.

"We don't expose an XML HTTP endpoint" does not mean "we don't parse untrusted XML."

## 50. Partner-Supplied Documents Remain Untrusted Data

mTLS, API keys, and digital signatures prove **who sent** a message—never that the message contents may tell your server which local files or URLs to open.

Partners often run legacy exporters inserting DOCTYPEs, or embed text uploaded by their own customers. Enforce **data contracts + strict parser policies** rather than allowlisting arbitrary URLs found in partner traffic.

## 51. Resource Limits Remain Essential After Blocking External Entities

Even without DTDs, XML payloads can supply:

- Huge raw byte sizes.
- Deep element nesting.
- Excessive node/attribute counts.
- Overlong text fields.
- ZIP/HTTP decompression amplification.
- Expensive XSD/XSLT transforms.
- High request concurrency.
- Worker queue and retry amplification.

Enforce raw/inflated byte caps, depth/node/text limits, parse deadlines, CPU/memory/concurrency/queue/retry budgets, and output/log caps. No-DTD protects **resolvers**, not DoS budgets.

## 52. Zero External Resolver Calls Is a Strong Test Invariant

For a no-DTD profile:

```text
Given XML containing an external DTD/entity:
  parser rejects document,
  external resolver callback count == 0,
  no XML-triggered file/network access,
  no raw XML/secret reflected in response,
  parser stays within resource budget.
```

Broken parsers can call resolvers **before** raising errors. Asserting HTTP 400 alone is insufficient; pair with fake resolvers or isolated sandbox telemetry proving zero resource hits.

## 53. External Entity Test Matrix

| Case | Fixture | Expectation |
| --- | --- | --- |
| Basic XML | `<root>ok</root>` | Succeeds |
| Predefined entities | `A &amp; B` | Decodes accurately |
| Numeric refs | `&#65;` | Decodes text |
| Tiny internal DTD | Short custom entity | Rejected |
| External general entity | Illustrative `SYSTEM` URI | Rejected, zero resolver calls |
| External DTD subset | `DOCTYPE SYSTEM` | Rejected, zero network calls |
| Tiny parameter entity | DTD parameter | Rejected |
| Undeclared entity | Unknown entity ref | Parse error |
| Oversized body | Cap + 1 byte | Rejected pre-parser |
| Deep/dense elements | Small well-formed XML | Rejected at complexity cap |
| XInclude marker | Illustrative URI | Never processed as include |
| External XSD import | Schema test fixture | Rejected/allowlisted per validator |
| External XSLT document | Transform test | No arbitrary fetch |
| Unsupported security feature | Feature unsupported by parser | Fails closed |
| Fallback parser | Parser A rejects | Never falls back to permissive parser |
| Stored XML | Queue/DB re-parse | Same policy as ingress |
| Concurrent requests | Many bounded fixtures | Rate/concurrency quotas hold |
| Public errors | Invalid XML | Zero raw DTDs/paths leaked |

**Use tiny benign DTDs; never target real sensitive files or live hosts to test policies.**

## 54. Pytest: Accept Regular XML, Reject Tiny DTDs

Using `parse_xml_untrusted` from section 28 inside `xml_policy.py`:

```python
import pytest
from xml_policy import parse_xml_untrusted

def test_regular_xml_ok():
    root = parse_xml_untrusted(
        b"<invoice><id>42</id></invoice>"
    )
    assert root.tag == "invoice"
    assert root.findtext("id") == "42"

def test_predefined_entities_ok():
    root = parse_xml_untrusted(b"<note>A &amp; B</note>")
    assert root.text == "A & B"

def test_internal_dtd_rejected():
    data = (
        b'<!DOCTYPE note [<!ENTITY value "demo">]>'
        b"<note>&value;</note>"
    )
    with pytest.raises(ValueError, match="INVALID_XML"):
        parse_xml_untrusted(data)

def test_external_dtd_rejected():
    data = (
        b'<!DOCTYPE note SYSTEM '
        b'"https://example.invalid/catalog.dtd">'
        b"<note>demo</note>"
    )
    with pytest.raises(ValueError, match="INVALID_XML"):
        parse_xml_untrusted(data)

def test_raw_size_cap():
    with pytest.raises(ValueError, match="XML_TOO_LARGE"):
        parse_xml_untrusted(b"x" * (64 * 1024 + 1))
```

These cases are intentionally small without real files/URLs. They verify the wrapper's API contract, not external resolver paths across unrelated libraries.

**If tests assert application-raised `ValueError`, ensure passes aren't caused by unrelated startup/config errors.** Record server-owned reason codes and parser versions.

## 55. Java JUnit: DTDs Must Be Rejected

Testing `XmlReaderPolicy.parse` from section 21:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.xml.sax.SAXException;

class XmlReaderPolicyTest {
    @Test
    void predefinedEntityWorks() throws Exception {
        byte[] xml = "<root>A &amp; B</root>"
            .getBytes(StandardCharsets.UTF_8);
        assertEquals("A & B",
            XmlReaderPolicy.parse(xml)
                .getDocumentElement().getTextContent()
        );
    }

    @Test
    void smallInternalDtdIsRejected() {
        String input = "<!DOCTYPE root [<!ENTITY x 'ok'>]>"
            + "<root>&x;</root>";

        assertThrows(SAXException.class, () -> {
            XmlReaderPolicy.parse(
                input.getBytes(StandardCharsets.UTF_8)
            );
        });
    }

    @Test
    void sizeCapIsEnforced() {
        byte[] oversized = new byte[64 * 1024 + 1];
        assertThrows(IllegalArgumentException.class,
            () -> XmlReaderPolicy.parse(oversized)
        );
    }
}
```

`SAXException` matches standard DTD rejection in many JAXP DOM providers; verify the exact exception class on your **actual provider**. If a parser lacks a security feature, it may raise a parser config exception instead of `SAXException`—never count that as a pass since safe parsing isn't active.

### Unit Tests Do Not Prove Total Egress Control

Pair with sandboxed integration/instrumented tests observing resolver calls and outbound network attempts—never hitting real cloud metadata endpoints or secret files.

## 56. .NET xUnit: Readers Must Reject DOCTYPE

Testing `SafeXml.CountElements` from section 26:

```csharp
using System;
using System.IO;
using System.Text;
using System.Xml;
using Xunit;

public class SafeXmlTests
{
    [Fact]
    public void RegularXmlWorks()
    {
        byte[] xml = Encoding.UTF8.GetBytes(
            "<root><item>value</item></root>"
        );
        Assert.Equal(2, SafeXml.CountElements(xml));
    }

    [Fact]
    public void DoctypeIsRejected()
    {
        byte[] xml = Encoding.UTF8.GetBytes(
            "<!DOCTYPE root [<!ENTITY x 'demo'>]>" +
            "<root>&x;</root>"
        );
        Assert.ThrowsAny<XmlException>(
            () => SafeXml.CountElements(xml)
        );
    }

    [Fact]
    public void LargeBodyIsRejected()
    {
        Assert.Throws<InvalidDataException>(
            () => SafeXml.CountElements(
                new byte[64 * 1024 + 1]
            )
        );
    }
}
```

Implementations needing `DtdProcessing.Parse` form a **separate profile** requiring positive entity budgets, disabled external resolvers, and matching tests—never guessing `MaxCharactersFromEntities = 0` bans entities.

## 57. Go Unit Tests for the No-DTD Token Loop

Testing `xmlpolicy.Validate` from section 35:

```go
package xmlpolicy

import (
    "errors"
    "strings"
    "testing"
)

func TestPlainXMLAccepted(t *testing.T) {
    input := "<root><item>A &amp; B</item></root>"
    if err := Validate(strings.NewReader(input)); err != nil {
        t.Fatal(err)
    }
}

func TestSmallDTDRejected(t *testing.T) {
    input := "<!DOCTYPE root [<!ENTITY x 'demo'>]>" +
        "<root>&x;</root>"
    if err := Validate(strings.NewReader(input)); err != ErrDTD {
        t.Fatalf("expected ErrDTD, got %v", err)
    }
}

func TestSizeCap(t *testing.T) {
    input := strings.Repeat("x", MaxBytes+1)
    err := Validate(strings.NewReader(input))
    if !errors.Is(err, ErrLimit) {
        t.Fatalf("expected limit error, got %v", err)
    }
}

func TestDepthCap(t *testing.T) {
    input := strings.Repeat("<x>", MaxDepth+1) +
        strings.Repeat("</x>", MaxDepth+1)
    err := Validate(strings.NewReader(input))
    if !errors.Is(err, ErrLimit) {
        t.Fatalf("expected depth limit, got %v", err)
    }
}
```

These cover the simple validation loop, not every XML complexity vector. Production code must bound attributes, decoded character data, namespace/text lengths, total resource cost, and downstream parsers.

## 58. Node/Vitest + Supertest: Separating XML Rejections from Server Errors

Testing `buildApp(secureXmlParser)` from section 33:

```javascript
import request from "supertest";
import { describe, expect, it } from "vitest";
import { buildApp } from "./xml-app.js";

// Synthetic mock used solely for route/error-contract testing.
const mockParser = raw => {
  if (raw.includes(Buffer.from("<!DOCTYPE"))) {
    const err = new Error("Input rejected by mock");
    err.code = "DTD_NOT_ALLOWED";
    throw err;
  }
  return { id: "sample" };
};

describe("XML boundary contract", () => {
  it("parses small XML through injected parser", async () => {
    const response = await request(buildApp(mockParser))
      .post("/api/xml")
      .set("Content-Type", "application/xml")
      .send(Buffer.from("<root>ok</root>"));

    expect(response.status).toBe(200);
    expect(response.body).toEqual({ recordId: "sample" });
  });

  it("does not echo DOCTYPE to client", async () => {
    const xml = '<!DOCTYPE root [<!ENTITY x "ok">]><root>&x;</root>';
    const response = await request(buildApp(mockParser))
      .post("/api/xml")
      .set("Content-Type", "application/xml")
      .send(Buffer.from(xml));

    expect(response.status).toBe(400);
    expect(response.body).toEqual({ code: "INVALID_XML" });
    expect(response.text).not.toContain("<!ENTITY");
  });

  it("rejects raw body above limit", async () => {
    const response = await request(buildApp(mockParser))
      .post("/api/xml")
      .set("Content-Type", "application/xml")
      .send(Buffer.alloc(128 * 1024, 65));

    expect(response.status).toBe(413);
    expect(response.body).toEqual({ code: "BODY_TOO_LARGE" });
  });
});
```

**`mockParser` is not a real security parser.** Substring detection must never enter production; this tests only **route, body-limit, and error-mapping contracts**. Test actual no-DTD security using your production parser proving DTDs reject pre-resolver.

## 59. Fake Resolvers: Count Invocations Instead of Fetching Real Resources

In test suites, instrument the resolver interface:

```text
TestResolver:
  callCount = 0

  resolve(publicId, systemId):
    callCount += 1
    raise ExternalResourceDenied

After parsing XML with external entity:
  assert parser rejects
  assert callCount == 0
```

Whenever the parser enforces DTD rejection **before calling the resolver**, `callCount` stays `0`—a crystal-clear invariant.

Where libraries forbid attaching custom resolvers, pair egress-denied sandboxes with telemetry and DTD rejection tests, while **stating clearly that resolver call counts could not be instrumented directly**.

## 60. Testing External File References Without Sensitive Files

Fixtures can point to **nonexistent synthetic URIs** or a fake resolver:

```xml
<!DOCTYPE note [
  <!ENTITY test SYSTEM "file:///nonexistent/test-fixture.txt">
]>
<note>&test;</note>
```

Expected under no-DTD:

- Reject immediately for containing DTD without resolving URIs.
- Attempt zero file opens, even on nonexistent paths.
- Keep URIs and parser stacks out of responses.
- Never fall back to another parser.

**Caution:** a missing file at the fixture path **does not prove safe configuration**—an unsafe parser still tries opening it and receives "not found." Rely on resolver instrumentation or isolated file-access telemetry.

## 61. Internal Entities vs External Entities Require Separate Tests

Parsers vary widely and may:

- Block network fetches yet still allow internal DTDs.
- Reject external general entities yet allow external parameter entities.
- Reject external DTDs yet expand custom internal entities.
- Reject DTDs entirely while supporting predefined/numeric refs.
- Trigger XInclude in a downstream processor.

Therefore verify separately:

1. **No-DTD profile:** every tiny DOCTYPE rejects.
2. **External resource policy:** zero resolver calls on external identifiers.
3. **Entity resource budgets:** where internal DTDs are required, enforce positive count/size/depth caps.
4. **Standard XML:** positive fixtures pass.
5. **Downstream imports:** dedicated XInclude/XSD/XSLT tests.

Never run a single XXE string and declare total immunity.

## 62. Positive and Negative Tests When DTDs Are Business-Required

Legacy profiles may permit:

```xml
<!DOCTYPE note [
  <!ENTITY approved "Short example">
]>
<note>&approved;</note>
```

while blocking arbitrary external URIs. Required invariants:

- Custom internal DTDs confined to approved profiles.
- External resolvers deny-by-default or locked to strict local catalogs.
- Positive count and total entity-size budgets.
- Text/document byte, depth, and node caps.
- Rejections on unknown public/system identifiers.
- Zero fallback parsers on errors.
- Zero network/file access outside approved catalogs.
- Versioned reviews for catalog edits.

**Never share one permissive parser across untrusted public APIs and legacy trusted imports.** Segregate profiles by task and privilege.

## 63. CI Tests Must Exercise the Real Parser Runtime

Reference CI pipeline:

```mermaid
flowchart LR
  A[Build + pin dependencies] --> B[Unit parser policy tests]
  B --> C[Integration with actual XML library]
  C --> D[Fake resolver + no-egress sandbox]
  D --> E[Route/worker end-to-end tests]
  E --> F{Security invariants pass?}
  F -->|Yes| G[Release review]
  F -->|No| H[Block / fix]
  H --> A
```

Verify:

- Exact JDK/parser provider, .NET runtime, Python/Expat/`lxml`, Node XML package, or Go version.
- Mandatory feature flags are supported.
- Tiny DOCTYPEs reject with **zero resolver calls**.
- Valid positive XML passes.
- Raw/decompressed/DTD complexity caps hold.
- Error redaction works.
- Alternate paths (SOAP/queues/uploads/workers) are tested.
- CI requires zero real networks or live secrets.

**Mocking the entire parser in unit tests proves nothing about production external-entity settings.**

## 64. Testing "No Network" Should Not Rely on Unreachable URLs

Avoid these testing traps:

- Using an unresolvable domain so DNS fails and the test passes accidentally.
- Checking only HTTP 400 without measuring resolver callbacks.
- Omitting `file:` URIs when testing network blocks.
- Skipping external parameter entities.
- Skipping downstream XSD/XSLT imports.
- Disabling internet in CI and concluding resolvers are off.
- Mocking both parser and resolver without running the real library.

Measure **attempted resolution** before network hits, or log blocked attempts via instrumented sandboxes. Where unmeasurable, state observed scope and limitations explicitly.

## 65. Re-Verify Parser Policies After Library Upgrades

After upgrading runtimes or XML dependencies:

1. Record old/new versions and providers.
2. Check release security notes and default-config shifts.
3. Re-run DTD rejection tests.
4. Check external general/parameter entities and DTD loading.
5. Verify resolver callback counts stay zero.
6. Check external XSD/XSLT/XInclude paths.
7. Check error handling and log redaction.
8. Benchmark memory/CPU on medium valid documents.
9. Confirm wrappers still pass hardened readers instead of spawning defaults.
10. Gate releases on mandatory security controls passing.

**"XML still parses after the upgrade" never proves security invariants survived.**

## 66. Monitoring Signs of External Entity Abuse

Useful telemetry signals:

| Signal | Possible Meaning | Distinguish Carefully |
| --- | --- | --- |
| Rising `DTD_NOT_ALLOWED` | Documents rejected by policy | Client misconfig vs probing attempt |
| `EXTERNAL_ENTITY_DENIED` | Resolver policy blocked hit | Attempt vs success |
| XML parser CPU/memory spikes | High parse cost | Document size/shape vs entity abuse |
| Egress blocks on XML workers | Outbound policy denial | Parser vs XSLT vs other code |
| File access anomalies | Odd paths accessed by worker | Parser resolution vs normal tasks |
| XML validation errors | Schema violations | Not automatically XXE |
| Rising SOAP faults | Integration/parser failures | Potentially rollout-induced |
| Queue retry spikes | Poison inputs or transient bugs | Prevent infinite retries |
| Large raw XML in logs/traces | Telemetry leak risk | Prevent PII sprawl |
| Resolver callbacks > 0 | External resolution attempt | Does not prove file read completed |

Events should emit typed reason codes, route/profile/build IDs, request IDs, and outcomes—never raw XML or secrets in alerts.

## 67. Sample Safe Logging Event

```json
{
  "event_type": "xml.policy_rejected",
  "reason_code": "DTD_NOT_ALLOWED",
  "service_id": "document-import",
  "route_id": "POST /api/import",
  "request_id": "req-example-17",
  "parser_profile": "no-dtd-v2",
  "external_resolver_calls": 0,
  "outcome": "rejected"
}
```

Emit `external_resolver_calls` **solely when real instrumentation measures it**—never hardcode `0` blindly. Omit the field or mark unknown per schema if uninstrumented.

Keep raw user XML, tokenized URIs, internal paths, and full parser stacks out of general logs; preserve detailed incident evidence strictly in restricted storage.

## 68. Distinguishing Attempts, Resolver Calls, and Side Effects

Evidence progression:

```text
ATTEMPT: XML carries external reference
RECEIVED: app/parser ingested XML
REJECTED: parser blocked pre-resolution
RESOLVER_CALLED: resolver callback invoked
RESOURCE_OPEN_ATTEMPT: file/network API requested
RESOURCE_READ: resource bytes read
CONTENT_DISCLOSED: output/log/tool exposed contents
```

Never lump everything under "successful XXE." WAF hits or `DTD_NOT_ALLOWED` confirm only **blocked attempts** within observed scope.

Outbound DNS proves an attempt without confirming file disclosure; file-open audits do not prove contents reached the sender.

**Accurate claims guide prioritization and preserve chain of custody.**

## 69. Case Study 1 — XML Import Enables `DTDLOAD` to Pass Partner Testing

### Context

An import endpoint receives partner XML. When files carry DOCTYPEs and fail parsing, developers enable DTD loading and external entity resolution to avoid changing partner formats.

### Dataflow

```text
Partner XML upload
  → server XML parser with external DTD enabled
  → resolver may open URI from document
  → local/network access under import worker identity
```

### Root Causes

- Compatibility error resolved by widening parser permissions.
- Failure to separate predefined entities from external DTDs.
- Tests covered happy paths only.
- Zero resolver-deny assertions.
- Import workers held broad file/network access.

### Fix

1. Verify whether DTDs are truly needed per contract.
2. Otherwise have partners drop DOCTYPEs or adjust data formatting.
3. Disable DTDs and external entity resolution.
4. For required legacy catalogs, map approved documents only.
5. Assert tiny DTDs fail while regular XML passes.
6. Tighten egress/FS rights and parser resource caps.

**"Making an integration work" never justifies letting uploaded XML choose server resources.**

## 70. Case Study 2 — Blocking HTTP Leaves Local File Reads Open

### Context

A team enables a network-blocking parser option. DAST sees zero HTTP callbacks to its probe server and marks "XXE fixed."

### Flaws

- Network blocks do not inherently block local `file:` schemes.
- External general/parameter entities may stay active.
- Internal XEE remains possible.
- Downstream parsers/resolvers may still fetch targets.

### Fix and Verification

- Default to no-DTD whenever unneeded.
- Deny-by-default external resolvers.
- Add fake-resolver counter tests.
- Check local file access **inside isolated tests** with proper telemetry/policy.
- Apply network egress and FS least privilege.
- Audit XSLT/XSD/XInclude call sites independently.

**Lesson:** "Saw zero HTTP requests" does not mean "external resource resolution is blocked."

## 71. Case Study 3 — Safe Gateway Parser, Permissive Queue Worker

### Context

The gateway adopts a no-DTD parser. Later, a batch-conversion worker reads persisted XML using a library default allowing external DTDs.

### Flow

```text
HTTP upload
  → object storage / queue
  → privileged worker (different parser)
  → document conversion
```

### Root Causes

- Stored data treated as trusted.
- No inventory across all parser boundaries.
- Queue consumer lacked negative DTD tests.
- Worker identity held broad privileges.

### Fix

1. Attach source, tenant, and provenance to jobs.
2. Enforce no-DTD at every parse boundary.
3. Remove permissive parser fallbacks.
4. Test gateway and worker separately.
5. Cap file sizes, queues, retries, and concurrency.
6. Narrow worker/egress permissions and log config/version evidence.

**Lesson:** **Second-order XXE** strikes long after upload.

## 72. Case Study 4 — Input Parser Hardened, Yet XSLT Fetches URIs

### Context

XML parses safely via a no-DTD reader. Downstream, the app applies stylesheets supplied elsewhere allowing external document imports.

### Analysis

- Input parser likely stops XXE accurately.
- XSLT engines act as separate **interpreters**.
- Stylesheet source/imports steer external resource loads.
- Network/FS side effects arise outside DTD external entities.
- Output expansion and transform durations still need bounds.

### Fix

- Pin trusted stylesheet sources/versions.
- Disable or strictly catalog XSLT external document/import resolvers.
- Forbid arbitrary user-supplied transform code.
- Bound transform time, output size, and node counts.
- Test with fake stylesheets and external resource identifiers.
- Enforce per-stage security policies.

**Lesson:** Do not label every external XML access XXE—still enforce identical authority boundaries.

## 73. Case Study 5 — SAML Metadata Updated from Incoming Message URI

### Context

An auth service updates IdP metadata by reusing an incoming message's XML system identifier as the fetch URL.

### Mistake

A field inside authentication data became **administrative network-client configuration**.

### Better Design

- Configure metadata endpoints strictly via trusted admin workflows.
- Approve URI schemes, hosts, and issuer mappings explicitly.
- Manage signatures, trust anchors, caching, and versions.
- Never let incoming messages steer metadata URLs.
- Keep assertion XML parsers no-DTD with resource caps.
- Audit updates and separate admin actions from user-supplied traffic.
- Test that incoming document text cannot alter metadata URLs.

**Lesson:** A well-formed URL is never valid security-configuration authority.

## 74. Case Study 6 — Enabling Entity Substitution to "Fix Bare `&` Characters"

### Context

A document fails parsing due to unescaped `&`. Instead of fixing the producer, the team enables entity substitution/DTD support.

### Root Causes

- Confusing XML character escaping with external entity support.
- Confusing `&amp;` with custom entities `&name;`.
- Overly broad parser relaxation.
- Zero negative testing.

### Fix

- Have producers encode `&` as `&amp;` inside XML text/attributes per grammar.
- Keep DTDs disabled in consumer parsers.
- Rely on built-in handling of predefined entities and numeric refs.
- Keep malformed-XML errors distinct from external resource permissions.
- Never regex-rewrite every `&` in raw XML blindly, risking markup corruption.

**Lesson:** Never trade file/network security to patch serialization mistakes.

## 75. Case Study 7 — SVG Uploads Trigger Converter External Fetches

### Context

An SVG upload service rasterizes previews. The API's XML parser appears safe against external entities, yet the rasterizing converter fetches external images/URLs.

### Distinct Risks

- DTD external entities form one risk.
- Converter external asset fetching forms another.
- Raw SVG/XML carries XSS and content-type risks if served directly.
- Parser limits never bound converter memory/CPU.

### Controls

1. Lock down converter/renderer policies against network/file loads.
2. Quarantine/sandbox conversion processes.
3. Keep secrets and internal networks unreachable from converters.
4. Cap file bytes, dimensions, pixels, and runtime.
5. Serve/render SVGs under appropriate content/browser policies.
6. Test in labs using fake resource identifiers and no-egress policies.
7. Track parser/converter versions and tool privileges.

**Lesson:** "XML-based formats" expose broader surfaces than DTD entities alone—layer controls accordingly.

## 76. Case Study 8 — Parser Errors Leak Internal Paths Over HTTP

### Context

An app avoids reflecting expanded entities yet returns raw parser exceptions exposing local file URIs, stack traces, provider classes, internal directory names, and raw XML.

### Impact

- Discloses system internals even when resource reads fail.
- Aids reconnaissance without necessarily confirming file disclosure.
- Error logs and support tickets propagate raw payloads further.

### Fix

- Return typed, stable public error codes.
- Omit raw XML, error causes, and absolute paths from responses.
- Redact and size-cap restricted diagnostic logs.
- Emit server-assigned route/request/correlation IDs.
- Never retry rejected inputs with permissive parsers.
- Test error mapping via unit and integration suites.

**Lesson:** XXE defense covers **error and telemetry paths**, not just happy-path parsing.

## 77. Case Study 9 — WAF Alerts While Parser Blocks Pre-Resolver

### Context

A WAF flags an external DTD string. The app returns `DTD_NOT_ALLOWED`, and regression tests confirm `external_resolver_calls == 0` with flat CPU/memory.

### Assessment

- Attempt observed sending external reference XML.
- App parser policy rejected within observed scope.
- Zero evidence the parser opened external resources.
- Zero basis to claim data exfiltration occurred.
- WAF visibility complements rather than replaces parser hardening.

### Follow-Up

- Rate-limit high reject volumes and curb log amplification.
- Correlate request IDs, builds, and runtimes.
- Verify no unhardened alternate routes exist.
- Report claims proportional to evidence without inflating severity solely from signatures.

**Lesson:** **Attack attempt ≠ impact.** Incident reports demand precise scoping.

## 78. Case Study 10 — External DTDs Disabled, Yet Legacy Parser Fails Open

### Context

A library upgrade swaps XML providers; `setFeature` disabling external entities throws unsupported-feature. Code catches it, logs a warning, and parses anyway.

### Consequences

- Source code looks "hardened" while runtime protections are off.
- Config-reading audits miss the failure.
- Production silently runs permissively.
- Test suite lacked tiny-DTD + resolver instrumentation.

### Fix

1. Never swallow unsupported security features.
2. Fail startup or XML endpoints whenever mandatory policies fail to apply.
3. Pin providers and check supported flags explicitly.
4. Test DTD, parameter entity, and external references against the real runtime.
5. Alert on unhealthy XML config instead of reporting "0 findings."
6. Prepare migrations/safe alternatives whenever providers drop support.

**Lesson:** Security configuration failure **is a deployment-blocking failure**, never a soft warning.

## 79. Incident Response for Suspected XXE

Responsible playbook:

1. **Detect:** WAF hits, parser denies, unexpected worker egress/file access, SSRF alerts, CPU/heap spikes, or data leak signals.
2. **Scope:** endpoints, XML parsers/profiles, runtime/library versions, callers/tenants, and time windows.
3. **Preserve evidence:** request metadata, authorized redacted XML samples, resolver/egress logs, process identities, app configs/builds, access audits.
4. **Contain:** disable vulnerable XML features, enforce no-DTD, block worker egress/FS access, or pause queues per runbook; stop ongoing exposure first.
5. **Never replay on production:** reproduce solely in isolated labs using dummy URIs and synthetic accounts.
6. **Classify evidence level:** attempt, parser ingestion, resolver invocation, resource read, disclosed bytes, side effects.
7. **Check secrets:** if local files/credentials may have been read, coordinate rotation/revocation under authorization.
8. **Remediate:** harden all parse boundaries, delete permissive fallbacks, update libraries, enforce resource bounds.
9. **Regression:** positive XML + tiny DTD reject + zero fake-resolver calls + gateway/worker coverage.
10. **Recover/monitor:** monitor SLOs, reject rates, zero stray egress, alert quality, and privacy.
11. **Postmortem:** root causes, feature-flag history, missing tests, environment drift, owners.
12. **Document uncertainty:** never assert confirmed file disclosure or SSRF success solely from raw payloads.

**Preserve evidence without delaying urgent containment**; log every config/runtime change to separate pre- and post-containment states.

## 80. Code Review Checklist for the External Entity Anti-Pattern

### Sources and Privilege Boundaries

- [ ] Are all XML ingestion sources listed (HTTP, SOAP, SVG, ZIP, queues, DB, uploads, tools)?
- [ ] Is it clear which callers/tenants control content?
- [ ] Are all parsers, validators, and transformers across the pipeline inventoried?
- [ ] Is every DTD requirement justified by an explicit data contract?
- [ ] Can deferred workers reparse XML under higher privileges?
- [ ] Is user input prevented from selecting file URIs, HTTP URLs, or resolver targets?
- [ ] Do AuthN/AuthZ and object-level checks run independently of XML parsing?
- [ ] Do parser workers/service accounts adhere to least privilege?
- [ ] Are unneeded secrets excluded from worker filesystems and environments?

### Parser Configuration

- [ ] Are DOCTYPE/DTD declarations rejected when unneeded?
- [ ] Are external general entities disabled?
- [ ] Are external parameter entities disabled?
- [ ] Is external DTD loading disabled?
- [ ] Are external resolvers deny-by-default?
- [ ] Are unknown system/public IDs rejected with zero arbitrary fallbacks?
- [ ] Are `NOENT`/`DTDLOAD`/`DTDVALID`/`HUGE` kept off unless strictly justified?
- [ ] Is `no_network` avoided as the sole defense?
- [ ] Are Java JAXP features verified supported by the active provider?
- [ ] Are .NET `DtdProcessing` and `XmlResolver` properly set?
- [ ] Are Python parser/`defusedxml`/`lxml` options reviewed for the exact version?
- [ ] Are PHP/`libxml2` and Node XML package versions and defaults audited?
- [ ] Does Go XML parsing avoid untrusted custom entity resolvers?
- [ ] Does initialization fail closed if mandatory options are unsupported?
- [ ] Are permissive fallback parsers eliminated on error paths?
- [ ] Do legacy DTD exceptions carry allowlisted catalogs, quotas, and expiries?
- [ ] Are XSLT, XSD, XInclude, and XML signature controls audited separately?

### Resources and Downstream Sinks

- [ ] Are raw HTTP/upload/XML byte sizes capped?
- [ ] Are inflated/archive sizes capped separately?
- [ ] Where DTDs are required, are entity counts and total chars positively capped?
- [ ] Are XML depth, nodes, attributes, and text lengths capped?
- [ ] Are CPU, memory, time, concurrency, queues, and retries bounded?
- [ ] Are egress and filesystem rights restricted?
- [ ] Do XML-extracted values reaching SQL/LDAP/XPath/templates/HTML/OS use safe APIs?
- [ ] Are SSRF URL/redirect policies kept independent of XML directives?
- [ ] Do XML errors/logs avoid echoing raw payloads, file paths, or secrets?
- [ ] Are XML upload/response `Content-Type` headers and rendered HTML safety verified?

### Testing, CI, and Operations

- [ ] Do regular XML and predefined entities pass?
- [ ] Do tiny internal DTDs fail under no-DTD profiles?
- [ ] Do external general, parameter, and external DTDs fail?
- [ ] Is zero fake-resolver callback invocation proved?
- [ ] Are sensitive hosts/files excluded from test fixtures?
- [ ] Do unsupported security flags fail tests instead of silently falling back?
- [ ] Do positive/negative tests run against the real runtime/parser versions?
- [ ] Are gateways, workers, and import pipelines all covered?
- [ ] Are raw/decompressed/depth/concurrency limits boundary-tested?
- [ ] Are parser health and no-network rules monitored via telemetry?
- [ ] Do logs emit stable reason codes free of PII/secrets?
- [ ] Are WAF attempts, resolver calls, resource reads, and disclosures separated in reporting?
- [ ] Do library upgrades trigger security regression suites?
- [ ] Do XML profile changes carry owners, docs, and rollback plans?
- [ ] Is an incident runbook with evidence rules ready for XXE alerts?

## 81. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "External entities are just harmless XML syntax." | They can trigger file/network access under parser privileges |
| "API authentication makes incoming XML trustworthy." | Upload rights differ from server resource-access rights |
| "Blocking network access stops XXE completely." | Local files, custom resolvers, and downstream stages remain |
| "`NONET` stops internal entity bombs too." | Internal entity expansion is an independent DoS risk |
| "Disabling general entities is enough." | Parameter entities, external DTDs, and resolvers remain |
| "Forbidding DTDs breaks `&amp;`." | Predefined XML entities continue working normally |
| "DTD validation automatically secures XML." | It can trigger DTD loading and provides zero AuthZ |
| "Digitally signed XML may safely fetch external URIs." | Signatures do not confer file/network authorization |
| "Schema validation stops XXE pre-parse." | Parsers may resolve entities before/during validation |
| "DOM, SAX, and StAX share safe defaults." | APIs, providers, versions, and flags vary widely |
| "`setExpandEntityReferences(false)` fixes everything." | Does not independently block DTD/external loading |
| "`no_network=True` always stops local file reads." | Network and file policies are separate |
| "`LIBXML_NOENT` just decodes text cleanly." | Can trigger entity and external resource expansion |
| "All Node XML parsers share identical option flags." | Each package has distinct semantics and coverage |
| "Go XML parsers need no review." | Custom fetches, libraries, or downstream steps can still open URIs |
| "One hardened parser protects every worker." | Persisted XML may reparse elsewhere later |
| "Nothing in the response means no XXE." | Blind resolver interactions can still fire |
| "A DNS lookup proves data leaked." | Confirm actual reads, transfers, and disclosure |
| "WAF alerts prove successful compromise." | Traffic may have been blocked before apps/parsers |
| "Checking HTTP 400 alone is enough." | Resolvers can fire prior to throwing errors |
| "A regex checking `<!DOCTYPE` suffices." | Enforce policies inside the actual parser |
| "Raising entity budgets handles hard XML safely." | Widens DoS/amplification surface |
| "Storage ACLs replace parser policies." | Workers often hold broader backend rights |
| "SSL/TLS stops XML-driven SSRF." | TLS secures transport, not request intent |
| "We don't accept `.xml` so XXE cannot apply." | SVG, Office, SOAP, and converters parse XML |
| "Documents in our DB are trusted." | Stored XML can originate externally |
| "Never logging XML means zero need to monitor." | Emit safe typed reason codes, routes, and trace IDs |
| "Ignore unsupported parser flags." | Fail closed whenever mandatory controls fail |
| "No-DTD eliminates all injection." | Downstream SQL/XSS/OS/LLM sinks still need defenses |
| "Once XXE is fixed, testing is done." | Upgrades and new workers silently reintroduce risk |

## 82. Glossary

| Term | Meaning |
| --- | --- |
| **XML** | Extensible Markup Language for structured data |
| **DTD** | Document Type Definition specifying XML structure/entities |
| **General entity** | Entity referenced inside document content |
| **Parameter entity** | Entity used within DTD declarations |
| **External entity** | Entity referencing external content via an identifier |
| **External DTD** | DTD subset hosted in an external resource |
| **DOCTYPE** | Document-type declaration introducing a DTD |
| **System identifier** | URI/resource locator declared inside XML |
| **Public identifier** | Public ID optionally mapped by a resolver |
| **Entity resolver** | Component handling external entity/DTD load requests |
| **XXE** | XML External Entity vulnerability |
| **Blind XXE** | Resource interaction absent from direct responses |
| **XEE** | XML Entity Expansion causing CPU/memory DoS |
| **SSRF** | Server-Side Request Forgery |
| **DTD validation** | Schema checks driven by DTDs |
| **XML catalog** | Controlled mapping from identifiers to local resources |
| **JAXP** | Java API for XML Processing |
| **SAX/StAX** | Streaming/event-driven XML parser APIs |
| **XmlReader** | .NET streaming XML reader API |
| `defusedxml` | Python library providing hardened XML parsing wrappers |
| **lxml/libxml2** | Popular XML wrapper/C engine |
| **XInclude** | Mechanism merging external documents into XML |
| **XSLT** | Extensible Stylesheet Language Transformations |
| **XPath/XQuery** | XML query languages |
| **XSD** | XML Schema Definition |
| **SAML** | XML-based federated identity protocol |
| **SOAP** | XML-based messaging protocol |
| **Resolver callback** | Hook invoked when a parser requests an external resource |
| **No-DTD profile** | Parser configuration rejecting DTDs outright |
| **Fail closed** | Refusing to parse whenever required protections cannot apply |
| **Least privilege** | Granting minimal file and network rights |
| **Trust boundary** | Boundary separating trust tiers and authority |
| **Side effect** | External action beyond parsing, e.g., file/network access |
| **Provenance** | Origin and processing history of data |
| **Defense-in-depth** | Layered complementary controls |
| **Regression test** | Test guarding against reintroducing flaws |
| **Bounded fixture** | Test input strictly capped in size and impact |

## 83. Key Takeaways

**Enabling external entities** on untrusted XML is an anti-pattern because it lets **caller-controlled data dictate which files and network endpoints the parser accesses under server privileges**. Consequences span unauthorized file reads, SSRF, leakage via responses/logs, latency spikes, and DoS.

Ten core principles:

1. **If DTDs are unnecessary, forbid DTDs.** Never enable external entities merely to "make XML parse."
2. **Disable external general entities, parameter entities, and external DTDs together.** Never block only one path.
3. **Make resolvers deny-by-default.** Never fetch arbitrary URIs from untrusted source.
4. **Never trust one flag or a regex.** Verify exact parser/framework/provider behavior and fail closed when unsupported.
5. **Separate external resolution from internal expansion.** Address XXE, XEE, XInclude, XSLT, and XSD appropriately.
6. **Bound privileges and resources.** Raw/inflated bytes, depth/nodes, CPU/memory/time/concurrency, egress, and filesystem ACLs contain blast radius.
7. **Harden every parse boundary.** Workers, queues, SOAP, SAML, converters, and stored XML gain zero automatic safety from edge gateways.
8. **Audit legacy exceptions tightly.** Require fixed local catalogs, positive quotas, source scoping, owners, and retirement plans.
9. **Test with tiny fixtures and real evidence.** Confirm valid XML passes, tiny DTDs fail, and **external resolver calls equal zero**—never probing sensitive hosts/files.
10. **Report outcomes proportional to evidence.** Present external references, resolver calls, resource reads, and disclosed bytes as distinct steps.

**Highest-priority invariant:** **An XML document submitted for data ingestion must never grant the parser authority to read local files, call HTTP endpoints, or expand resources arbitrarily. Resource-access policy belongs strictly to the application, enforced before/during parsing, verified in runtime tests, and constrained at OS/network layers—and all parsed XML fields remain untrusted input toward downstream interpreters.**
