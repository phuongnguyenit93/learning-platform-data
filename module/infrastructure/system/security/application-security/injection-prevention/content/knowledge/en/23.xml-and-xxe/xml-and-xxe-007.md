# XInclude: Preventing Untrusted XML Documents from Controlling External Resource Loading

## Learning Objectives

After completing this lesson, learners will be able to:

1. Explain **XML Inclusions (XInclude)** and how `xi:include` references content from another resource into an XML tree.
2. Distinguish **XInclude** from **XML External Entities (XXE)**, DTDs, XML Schema imports/includes, XSLT `document()`, and application file reads.
3. Recognize key components: the XInclude namespace, `href`, `parse="xml"`, `parse="text"`, `xpointer`, `xi:fallback`, `xml:base`, and URI resolvers.
4. Analyze risks of **unauthorized file reading, server-side request forgery (SSRF), data disclosure, content alteration, and resource exhaustion** when an XInclude processor is enabled for untrusted XML.
5. Distinguish **parsing XML** from **executing the XInclude processing step**; understand why disabling external entities, DTDs, or setting `no_network` does not prove XInclude is safe.
6. Establish secure boundaries in Python `lxml`/`xml.etree` and Java JAXP, prioritizing **not processing XInclude** when the feature is unneeded.
7. When business logic genuinely requires document assembly, build a **resource registry/allowlist**, validate scheme/path/tenant/owner, bound depth and size, and test the real loading path rather than only checking an XML string.

This lesson belongs to the **XML and XXE** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax, covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection alongside parameterization, output encoding, testing, and context-aware defenses. The focus here is **XInclude**: a legitimate XML document assembly mechanism that can become a dangerous security boundary when XML senders are permitted to specify files or URLs for the system to fetch and insert into a document.

## 1. What Problem Does XInclude Solve?

An XML document can be split into multiple parts for reuse. Instead of duplicating a section into every document, the XML author places an **include directive** pointing to another resource; an XInclude-compatible processor can fetch that content and replace the directive with the result.

Main document example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<manual xmlns:xi="http://www.w3.org/2001/XInclude">
  <title>User Guide</title>
  <xi:include href="chapters/introduction.xml" parse="xml"/>
</manual>
~~~

Approved resource `chapters/introduction.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<chapter>
  <heading>Introduction</heading>
  <paragraph>Content from a separate document.</paragraph>
</chapter>
~~~

When **an XInclude processor is genuinely enabled** and has file read permissions, the result can become:

~~~xml
<manual>
  <title>User Guide</title>
  <chapter>
    <heading>Introduction</heading>
    <paragraph>Content from a separate document.</paragraph>
  </chapter>
</manual>
~~~

This is valid behavior in trusted document-authoring workflows. **The problem arises when the main document, `href` path, base URI, or loaded resource is controlled by an untrusted party**, while the program executes with the backend's file/network privileges.

**Not every XML parser automatically processes XInclude.** A document containing `xi:include` is merely XML with an element in a special namespace until a component invokes an XInclude step or enables the corresponding setting. Identifying the exact **processing step** is the first condition for assessing risk.

## 2. Trust Boundaries in the Processing Chain

~~~mermaid
flowchart TD
    A["HTTP/XML upload, queue, database, partner feed"] --> B["XML parser"]
    B --> C["XML tree containing xi:include nodes"]
    C --> D{"Is XInclude processed?"}
    D -->|No| E["Keep as data / reject include per policy"]
    D -->|Yes| F["Resolve href + base URI + xpointer"]
    F --> G{"Is the resource authorized?"}
    G -->|No| X["Fail closed"]
    G -->|Yes| H["Read file / HTTP / other resource"]
    H --> I["Parse XML or load text"]
    I --> J["Insert content into document tree"]
    J --> K["Business logic / transform / export"]
    E --> K
~~~

Each step poses a distinct security question:

| Step | Question |
|---|---|
| Receiving XML | Who is the sender? Are they authorized to pick this document and operation? |
| Parsing XML | Are DTDs, external entities, entity expansion, and parser limits controlled? |
| XInclude decision | Is file assembly truly needed? Who is allowed to enable the feature? |
| Resolving URI | Under which base URI is `href` interpreted? Which schemes and sources are allowed? |
| Reading resource | What OS/network privileges does the backend account have? Which tenant owns the resource? |
| Merging content | Are depth, include count, size, time, and nesting bounded? |
| Using results | Can merged content affect authorization, templates, XPath, HTML, or other outputs? |

**An input passing the XML parser successfully does not mean the resources it references are authorized.** Likewise, an authorized resource does not guarantee its contents are safe for downstream steps.

## 3. The XInclude Namespace and Proper Detection

The standard XInclude namespace is:

~~~text
http://www.w3.org/2001/XInclude
~~~

An XInclude element has the **expanded name**:

~~~text
{http://www.w3.org/2001/XInclude}include
~~~

Example:

~~~xml
<document xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="chapter.xml"/>
</document>
~~~

The following carries the exact same meaning because the prefix can change:

~~~xml
<document xmlns:load="http://www.w3.org/2001/XInclude">
  <load:include href="chapter.xml"/>
</document>
~~~

Therefore, scanning raw XML strings for `"<xi:include"` is **unreliable**. An attacker or external system can use a different namespace prefix and still express the same element. Detect by **namespace URI and local name** after safely parsing the XML.

### Do Not Confuse with Similarly Named Elements

~~~xml
<document>
  <include href="chapter.xml"/>
</document>
~~~

If not in the XInclude namespace, `<include>` above is just an ordinary XML element to an XInclude processor. It might still be interpreted specially by a **custom application**, so application logic must still be reviewed; however, it is not standard XInclude.

## 4. Key Attributes and Elements

| Component | Role in XInclude | Security Question |
|---|---|---|
| `xi:include` | Requests inserting another resource | Is it permitted for this document source? |
| `href` | URI reference of the resource to fetch | What are the scheme/path/host and resource rights? |
| `parse="xml"` | Reads content as XML and inserts XML structure | How is the secondary XML parser configured securely? |
| `parse="text"` | Reads resource content as text | Could it read unauthorized text files or leak data? |
| `xpointer` | Specifies a portion of XML content to select; implementation-dependent support | Are allowed expressions/syntaxes restricted? |
| `encoding` | Encoding info when loading text in text mode | Are decoding and size bounded? |
| `xi:fallback` | Replacement content when inclusion fails per processor rules | Does it hide errors or contain nested includes? |
| `xml:base` | Affects base URI used to resolve relative references | Can it alter the fetch path/destination? |

**Not every library implements all features or handles errors identically.** Inspect the API and behavior of your actual version, especially `xpointer`, URL schemes, fallback, and custom resource resolvers.

## 5. `parse="xml"`: Inserting XML Structure

Example:

~~~xml
<report xmlns:xi="http://www.w3.org/2001/XInclude">
  <title>Quarterly Report</title>
  <xi:include href="approved/summary.xml" parse="xml"/>
</report>
~~~

If `approved/summary.xml` contains:

~~~xml
<summary>
  <status>approved</status>
</summary>
~~~

then the post-include document can contain a real `summary` element. This alters **the structure seen by business logic and XPath/DOM readers**.

Risks beyond file reading:

- An element can alter fields used by the application for decisions.
- If the system checks digital signatures or schemas **before** inclusion yet processes data **after** inclusion, the approved object may differ from the consumed object.
- Loaded XML fragments can contain additional external references, DTDs, or structures handled differently by secondary parsers.
- A sufficiently large or deep XML structure can incur heavy parsing/memory costs.

Never use XInclude to merge XML data from different users without resource authorization, schema checks, provenance, and strict processing order rules.

## 6. `parse="text"`: Reading Non-XML Content

`parse="text"` allows merging text content into a document:

~~~xml
<manual xmlns:xi="http://www.w3.org/2001/XInclude">
  <note>
    <xi:include href="approved/notice.txt" parse="text"/>
  </note>
</manual>
~~~

With a `notice.txt` file containing:

~~~text
Document update notice.
~~~

The content can be inserted as text inside `note`. This is useful for genuinely authorized data, yet can also **expose the contents of text files the application must not disclose to the sender** if `href` can be chosen arbitrarily.

An important distinction: `parse="text"` **does not turn file contents into XML elements by parsing XML markup** at this step. Nevertheless, if a consumer later reads the merged text and feeds it into `innerHTML`, a template engine, a command string, or another language, **downstream sink injection** can occur.

### Do Not Equate File-Read Conditions with Disclosure

An include successfully reading a file does not automatically mean the attacker receives the contents. **Information disclosure** requires an exfiltration path, such as the backend returning the expanded XML in an HTTP response, copying fields into responses, logs, PDFs, or another observable API. When assessing risk, verify both **read capability** and **outbound exposure paths**.

## 7. XPointer: Selecting Portions of a Loaded XML Document

XInclude can use `xpointer` to target part of an XML resource rather than the whole document.

Example **illustrating syntax depending on processor support**:

~~~xml
<guide xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include
    href="chapters.xml"
    xpointer="element(/1/2)"
    parse="xml"/>
</guide>
~~~

Support for XPointer/XPath subsets varies across libraries. Never claim a specific `xpointer` snippet works on every XInclude processor without testing on the actual library/version.

Why care?

1. `xpointer` can change the exact **data slice** merged in.
2. Permission to access a URI **does not mean every node inside that document is permitted to be disclosed**.
3. An XPointer processor can evaluate expressions or namespace references, creating another boundary between **values** and **data-selection syntax**.
4. Complex selectors or large documents can consume substantial resources.

If the feature does not need fragment selection, **reject `xpointer`** at the policy layer and accept only approved include patterns. If selection is needed, prefer having the backend map **authorized logical IDs/fields** to fixed selections rather than accepting raw client expressions.

## 8. `xi:fallback` and Behavior When Inclusion Fails

Example:

~~~xml
<manual xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="approved/optional.xml" parse="xml">
    <xi:fallback>
      <notice>No supplementary content yet.</notice>
    </xi:fallback>
  </xi:include>
</manual>
~~~

`xi:fallback` provides replacement content when an include cannot retrieve a resource per XInclude processor rules. It is useful for valid documents, yet you must not rely on fallback for policy enforcement:

- Never let an authorization failure silently turn into "no problem, use the fallback" when the API should raise a security error.
- Never use fallback to mask unauthorized network/file accesses that were attempted.
- Fallback content itself can contain nodes that must obey the contract.
- Parse/pointer/content errors do not necessarily share identical fallback behavior.

**Application policy must decide upfront which includes are permitted**, rather than waiting for the processor to try fetching and observing the outcome.

## 9. `xml:base` and Relative Path Resolution

When `href` is a relative URI, the processor requires a **base URI** to locate the target resource. In XML, `xml:base` can influence this mechanism.

Example:

~~~xml
<manual
    xmlns:xi="http://www.w3.org/2001/XInclude"
    xml:base="https://docs.example.com/approved/">
  <xi:include href="chapter.xml" parse="xml"/>
</manual>
~~~

The relative URI `chapter.xml` can resolve to a URL under the base URI. A file loaded from disk may also carry a **system ID/base URL** assigned by the parser or application; that URL affects how relative references resolve.

Common design-level attack path:

~~~text
Application permits relative href = "chapter.xml"
  -> Input XML sets xml:base or parse source changes base
  -> Resolved URI leaves the intended region
  -> XInclude processor accesses another file/host
~~~

Therefore:

1. **Validate the final resolved URI**, not merely raw `href`.
2. Never assume relative paths are safe if the base URI can change.
3. Check percent-decoding, path normalization, dot segments, and `file:` URLs per library/OS.
4. If files inside a server-controlled directory are needed, look up by **resource ID** and verify ownership instead of letting users shift the base path.
5. Never use string prefixes like `path.startsWith(root)` alone to validate directories; check path components, symlinks, and file changes after validation.

If the application **does not support XInclude**, neither `href` nor `xml:base` should trigger resource reads merely by appearing in ordinary XML documents.

## 10. Are XInclude and XXE the Same Thing?

Both mechanisms can result in **reading external resources**, yet they rely on different syntax and processors.

### XML External Entity (XXE)

An XML parser supporting DTDs/external entities may encounter a declaration:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE sample [
  <!ENTITY approvedNotice SYSTEM "file:///opt/demo/public-notice.txt">
]>
<sample>&approvedNotice;</sample>
~~~

In this illustrative example, `&approvedNotice;` is an **entity reference** in XML/DTD grammar. File-loading behavior depends on parser config, entity resolvers, DTD processing, and filesystem permissions; a secure parser can reject or refuse to resolve external entities.

### XInclude

~~~xml
<?xml version="1.0"?>
<sample xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include
    href="file:///opt/demo/public-notice.txt"
    parse="text"/>
</sample>
~~~

The XInclude example **needs no `DOCTYPE` or external entity declaration**. Resource reading occurs if the application enables or calls an XInclude processor with an appropriate resolver/permissions.

| Aspect | External Entity / XXE | XInclude |
|---|---|---|
| Trigger syntax | `DOCTYPE`, entity declarations, and `&name;` | `xi:include` in the XInclude namespace |
| Processing stage | Parser's DTD/entity expansion | XInclude processing, potentially a separate step |
| Requires DOCTYPE? | Usually required for external entity definitions | **No** |
| Can reference files/URLs? | Depends on entity resolver/config | Depends on include resolver/config |
| Can lead to file read/SSRF? | Yes if config permits | Yes if XInclude permits external sources |
| Is disabling external entities enough? | Can block corresponding XXE path | **Does not guarantee** blocking XInclude |
| Is disabling XInclude enough to stop XXE? | No | Blocks the corresponding include path |

Both mechanisms can appear in the **same pipeline**. A fix for external entities does not automatically handle `xi:include`, and disabling XInclude does not replace secure DTD/entity configuration.

## 11. Do Not Confuse XInclude with Other XML Resource-Loading Mechanisms

The XML ecosystem has several reference mechanisms:

| Mechanism | Example | Execution Step Requiring Control |
|---|---|---|
| XInclude | `<xi:include href="..."/>` | XInclude processor |
| External DTD/entity | `<!ENTITY ... SYSTEM "...">` | XML parser and entity resolver |
| XML Schema import/include | `xs:import`, `xs:include` | XSD/schema processor and resource resolver |
| XSLT import/include | `xsl:import`, `xsl:include` | XSLT stylesheet loader |
| XSLT `document()` | URI in XSLT expression | XSLT runtime/document loader |
| XPath/XQuery doc functions | `doc("...")`, `collection(...)` | Query engine and URI resolver |
| Application fetch logic | Fetching `href` via custom HTTP/file API | Business code/API client |

They **do not share one universal configuration flag**. For example, in JAXP, `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` govern DTD/schema access, and should not be assumed to serve as a complete XInclude resource policy. For XSLT, transformer attributes and settings have their own scope.

During code review, identify **which component actually reads the resource**. Looking at an XML string and labeling everything "XXE" can miss sinks like `tree.xinclude()` or a custom include resolver.

## 12. Risk 1: Reading Files Outside Business Scope

Suppose a service imports XML to build reports. It has permission to read certain internal template documents for operations. If the sender can craft XML with `xi:include`, the processor might be instructed to read **another file the sender has no right to view**.

Research example using solely a non-sensitive fixture file:

~~~xml
<report xmlns:xi="http://www.w3.org/2001/XInclude">
  <title>Include Test</title>
  <xi:include
    href="file:///opt/demo/fixture/notice.txt"
    parse="text"/>
</report>
~~~

In the lab, `notice.txt` contains only:

~~~text
PUBLIC_FIXTURE_NOTICE
~~~

If after XInclude processing the application returns the expanded XML in the HTTP response, the fixture string can appear in the response. That proves both a **file-read path and an output path** exist for the chosen resource. There is no need to test against sensitive configuration files or production servers to verify a design flaw.

### Impact Depends on Permissions and Feedback Channels

- The XInclude processor must be enabled.
- The URI scheme/path must be supported by the resource loader.
- The process/service account must have file read permissions.
- The application must consume or expose merged content along an observable channel.
- If a sandbox/authorization check blocks the path upfront, supplying an `href` alone is insufficient to exploit.

**Running the process with low privileges** limits impact, yet does not replace resource-ID and user authorization checks inside the application.

## 13. Risk 2: SSRF and Network Access via Include URIs

An `href` can point to a URL if the processor and resource loader allow network fetches:

~~~xml
<report xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include
    href="https://docs.example.com/approved/chapter.xml"
    parse="xml"/>
</report>
~~~

The snippet above illustrates legitimate functionality if the URL belongs to an approved catalog. However, an app letting users enter **arbitrary URLs** can open up SSRF: the backend issues requests with the **server's network privileges**, potentially reaching services inaccessible to browsers/clients.

When designing network includes, enforce checks on:

1. **Scheme:** only required protocols, typically `https:` with approved hostnames.
2. **Host/port:** exact allowlists; never use naive suffix matching like `endsWith("example.com")` that ignores DNS label boundaries.
3. **DNS/IP:** inspect actual resolved destinations, block loopback/link-local/private/internal ranges outside contract, and protect against DNS rebinding.
4. **Redirects:** redirect policy must be checked at **every hop**, not only the initial URL.
5. **Proxies and credentials:** never forward cookies, tokens, or internal headers to unapproved sources.
6. **Timeouts, size, content type, redirect count:** avoid infinite downloads, RAM/CPU exhaustion, or parsing non-XML responses.
7. **Egress policy:** use network isolation/firewalls to block out-of-allowlist paths.
8. **Request logging:** record logical resource, policy outcome, and correlation ID without logging sensitive secrets/response content.

In particular, **checking only the hostname inside the `href` string while letting the library handle all redirects/DNS** can leave the application's rules unenforced against the actual destination address.

### `file:` URIs and HTTP URLs Are Two Distinct Policy Groups

`file:` or relative filesystem paths must be governed by a file-resource policy. `http:`/`https:` belong to a network-resource policy. Never pass all URI schemes into a **generic URL opener** and expect a hostname check to protect filesystem paths.

If the application does not need network includes, the simplest path is **never giving the processor network-fetching capability in the pipeline**; there is no need to build a complex SSRF policy for a feature that does not exist.

## 14. Risk 3: Altering Structure, Content, and Business Decisions

XInclude does more than read extra bytes. With `parse="xml"`, inserted content can become **nodes that the application treats as part of the primary document**.

Example workflow check:

~~~xml
<request>
  <userId>user-42</userId>
  <status>pending</status>
</request>
~~~

If the application allows an include to add nodes like `status`, `role`, `approval`, or `filePath` before business logic reads them, the parser or mapper can receive different data than the sender originally submitted.

### Do Not Validate One Document and Process Another

A flawed pattern:

~~~text
Validate/schema-check original XML
  -> XInclude expansion
  -> Business logic reads post-merge XML
~~~

The post-expansion document can contain **nodes the initial validation never saw**. If the feature genuinely needs XInclude, establish explicitly:

- Schema/structural validation **after merging** on the final document.
- Authorization on **every** resource consumed, not just the root document.
- Provenance policies for inserted content.
- Ordering of digital signature verification, canonicalization, validation, and processing; merging can change the scope of signed/verified data.
- Duplicate-handling and node-ordering rules to avoid prioritizing an untrusted field.

Never treat a successfully parsed XML document or a signature on another section as permission to load arbitrary resources.

## 15. Risk 4: Include Counts, Nesting, and Resource Cost

One document can reference another document, which itself contains includes, or the same resource can be referenced repeatedly.

~~~text
main.xml
  -> a.xml
      -> b.xml
          -> c.xml
  -> a.xml (second time)
  -> a.xml (third time)
~~~

Without limits:

- Merged data size can grow much faster than the initial XML size.
- Many file/network requests can exhaust descriptors, sockets, or time budgets.
- Nested include chains can exceed stack/depth limits or inflate DOM size.
- Cycles can cause errors or DoS if the implementation fails to detect and handle them properly.
- `parse="text"` can pull in a massive file even if the initial XML is only a few bytes.
- Secondary parsers can encounter DTD/entity expansion issues if configured insecurely.

### Set Clear Budgets

| Resource | Illustrative Policy |
|---|---|
| Include count | Cap total references across the entire graph |
| Depth | Cap nesting per business logic; possibly allow only 1 level |
| Size per resource | Cap bytes before parsing |
| Total bytes read | Cumulative budget including repeated fetches |
| Total node count | Budget for the post-merge DOM/XML tree |
| Time | Whole-task deadline and per-I/O-step timeouts |
| Network redirects | Reject or cap hops, re-checking each target |
| Concurrent jobs | Quotas per user/tenant and service |

Specific numbers depend on the product. Even a processor with a default recursion limit requires evaluating **content cost** and fetched resource counts, not just recursion depth.

## 16. Disabling External Entities Is Not Enough: Separate Two Config Sets

Many XXE guides focus on:

~~~text
disallow DOCTYPE
disable external general entities
disable external parameter entities
disable external DTD loading
set secure processing features
~~~

These are vital layers for **XML entity/DTD processing**, yet **XInclude is a separate feature**.

Flawed logic example:

~~~text
Application disables external entities
  -> assumes all XML resource-reading mechanisms are blocked
  -> continues calling XInclude expansion on client XML
~~~

Control **both paths**:

1. **XML parser configuration:** DTDs, external entities, external resource access, size limits.
2. **XInclude processing policy:** whether enabled, who may choose `href`, which resource loader runs, and how permissions/allowlists/budgets are checked.

`FEATURE_SECURE_PROCESSING` in Java or `no_network=True` in Python has specific scope, not a blanket "block all external resources" switch across all libraries. In particular, **file access** and **network access** may use different mechanisms.

## 17. Python `lxml`: XInclude Does Not Run Automatically Just by Parsing XML

With `lxml.etree`, you can parse XML **without invoking XInclude expansion**. Example:

~~~python
from lxml import etree

xml_data = b'''<?xml version="1.0"?>
<manual xmlns:xi="http://www.w3.org/2001/XInclude">
  <title>Demo</title>
  <xi:include href="chapter.xml" parse="xml"/>
</manual>'''

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
)

root = etree.fromstring(xml_data, parser=parser)

# Still an element in the XInclude namespace; no expansion step yet.
includes = root.findall(
    ".//{http://www.w3.org/2001/XInclude}include"
)
assert len(includes) == 1
~~~

In this example, `etree.fromstring` does not automatically fetch `chapter.xml` simply because `xi:include` appears. The include element remains in the XML tree until another component processes it.

### API That Can Trigger the Include Step

~~~python
# API illustration only; do not run on user-supplied documents.
# tree = etree.ElementTree(root)
# tree.xinclude()
~~~

`ElementTree.xinclude()` is a separate step that can read and merge referenced resources, with access privileges depending on libxml2/lxml, loaders, and the environment. Never call it on untrusted XML without a genuinely enforced XInclude policy.

### About the Parser Flags in the Example

- `resolve_entities=False` restricts entity substitution; it is **not** directly an XInclude `href` policy.
- `load_dtd=False` avoids fetching DTDs under this config; it does **not** prevent `xinclude()` if called later.
- `no_network=True` restricts certain parser/libxml2 network accesses in the configured context; **it does not mean forbidding local files**, and you should not assume all custom resolvers/XInclude loaders obey an identical policy.
- `huge_tree=False` avoids relaxing libxml2 safety limits; it does not replace I/O/depth budgets in a complex XInclude workflow.

**The surest approach when XInclude is unneeded is never calling the expansion step and rejecting include directives if disallowed by the schema.**

## 18. Python `lxml`: Rejecting `xi:include` by Expanded Name

A service might accept only self-contained XML reports without includes. It can parse safely and reject `xi:include` elements in the tree:

~~~python
from lxml import etree

XI_NS = "http://www.w3.org/2001/XInclude"
XI_INCLUDE = f"{{{XI_NS}}}include"


def parse_self_contained_report(xml_bytes: bytes):
    if type(xml_bytes) is not bytes:
        raise TypeError("XML input must be bytes")
    if not xml_bytes or len(xml_bytes) > 256 * 1024:
        raise ValueError("XML payload size outside policy")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
    )

    root = etree.fromstring(xml_bytes, parser=parser)

    if any(element.tag == XI_INCLUDE for element in root.iter()):
        raise ValueError("XInclude is not supported")

    # Must add XML Schema/structural validation and business authorization.
    return root
~~~

Strengths of this check:

1. Matches **namespace URI + local name**, independent of the `xi` prefix.
2. Needs no regex scanning over raw XML with namespace/whitespace/encoding variations.
3. Contains no `xinclude()` calls on any branch.
4. Caps input size before parsing.
5. Treats entity/DTD and network settings as a **separate layer**.

Limitation: this function detects only `xi:include` elements present **in the just-parsed tree**. If another component later loads additional XML files and runs XInclude, that component needs its own policy. If the schema bans DTDs, the application can add DOCTYPE rejection per supported parser/API; `load_dtd=False` does not mean every DOCTYPE declaration is forbidden.

## 19. Python Stdlib: `ElementTree` and `ElementInclude` Are Two Stages

The Python standard library provides `xml.etree.ElementTree` for XML parsing and the `xml.etree.ElementInclude` module for a subset of XInclude features.

~~~python
from xml.etree import ElementTree as ET

raw = b'''<document xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="parts/public.xml" parse="xml"/>
</document>'''

root = ET.fromstring(raw)
assert root[0].tag == (
    "{http://www.w3.org/2001/XInclude}include"
)

# Do not call ElementInclude.include(...).
# In this flow, "parts/public.xml" has not been fetched.
~~~

If the application subsequently calls:

~~~python
from xml.etree import ElementInclude

# Only for documents/cases approved by policy:
# ElementInclude.include(root)
~~~

then the XInclude module processes the references. **`ElementInclude`'s default loader can read local files** at the supplied path depending on version/processing scope; never use the default for user-supplied `href` values lacking resource limits.

`ElementInclude.include()` accepts parameters such as `loader`, `base_url`, and `max_depth` on modern Python versions. Some advanced XInclude capabilities are not as fully supported as in dedicated implementations; verify features such as fallback and `xpointer` against the library in use.

### When Assembly Is Truly Needed: An Injected Loader Accepting Only Resource IDs

Suppose all includable parts are **packaged inside the application**. Instead of reading files from arbitrary `href`s, supply a loader with an exact allowlist:

~~~python
from xml.etree import ElementTree as ET
from xml.etree import ElementInclude

# Demo data: static, never taken from XML sender.
APPROVED_RESOURCES = {
    "parts/header.xml": (
        "xml",
        b"<header><title>Approved Template</title></header>",
    ),
    "parts/notice.txt": (
        "text",
        "Public notice",
    ),
}


def allowlisted_loader(href, parse, encoding=None):
    if type(href) is not str or href not in APPROVED_RESOURCES:
        raise ValueError("XInclude resource is not allowed")

    expected_parse, content = APPROVED_RESOURCES[href]
    if parse != expected_parse:
        raise ValueError("XInclude parse mode is not allowed")

    if parse == "xml":
        # Parse XML already packaged and approved by the application.
        return ET.fromstring(content)

    # For text, loader returns a text string without reading the filesystem.
    if encoding not in (None, "utf-8", "UTF-8"):
        raise ValueError("Unsupported encoding")
    return content


TRUSTED_TEMPLATE = b'''<manual
    xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="parts/header.xml" parse="xml"/>
  <message>
    <xi:include href="parts/notice.txt" parse="text"/>
  </message>
</manual>'''

root = ET.fromstring(TRUSTED_TEMPLATE)
ElementInclude.include(
    root,
    loader=allowlisted_loader,
    max_depth=2,
)
~~~

In this example:

1. The input XML is an **application-owned template**, not arbitrary XML from the Internet.
2. `href` must match a key in the registry exactly; `file:`, `http:`, `..`, or altered URIs are rejected by the loader.
3. `parse` must match the mode permitted for that entry.
4. The loader never calls `open()`, an HTTP client, or a generic URL opener on user-chosen paths.
5. `max_depth` bounds recursion per the API; **total include count and byte budgets** are still needed, especially if extended for large templates.
6. The merged result may still require XML Schema/structural validation per application rules.

If users may choose a **fragment from server-managed fragments**, have them submit a logical fragment ID like `"public-notice"` and let the backend **generate the include template** or merge DOMs from the registry, rather than letting them submit `xi:include` directly.

## 20. Why Are String-Prefix Path Checks Error-Prone?

A common check:

~~~python
# SECURITY FLAW: never use raw string prefixes to grant access.
if raw_href.startswith("/srv/app/approved"):
    return open(raw_href, "rb").read()
~~~

Issues can include:

- `/srv/app/approved-other` shares the prefix without residing inside `approved`.
- `..` and path normalization can escape the directory.
- `file:` URIs differ from raw filesystem paths; percent-encoding or base URIs can alter the target.
- Symlinks inside an approved directory can point elsewhere.
- Files/directories can swap between check time and open time (**TOCTOU**).
- On Windows, drive letters, UNC paths, alternate separators, and case semantics differ from Unix.

### If Handling Local Paths Is Unavoidable

Implementation must:

1. Define a **server-owned root directory** with restricted write permissions.
2. Accept only a **relative path** under a narrow schema or, better yet, a **file ID**.
3. Normalize and resolve using OS path APIs, checking boundaries by **path components**, not raw text prefixes.
4. Check caller authorization on the resolved resource.
5. Mitigate symlinks/file swaps using open-time constraints, or use a **filesystem sandbox** so the process cannot read outside the root.
6. Bound file types, sizes, depth, counts, and execution account privileges.

`Path.resolve()` or `realpath()` helps, yet does not eliminate race conditions if users can still modify directories/links. File access policy must pair with OS permissions and file lifecycle controls.

### Avoid Exposing `file:` in Public XML APIs

If an API only needs to assemble application-owned content fragments, there is no reason to expose the **`file:` URI scheme** to callers. A `fragmentId → server-managed resource` mapping is far easier to control than a general `file://` filter.

## 21. Java JAXP DOM: Disable XInclude When Unneeded

In Java, `DocumentBuilderFactory` provides `setXIncludeAware(boolean)`. For applications receiving untrusted XML that **do not need includes**, explicitly set it to `false`.

~~~java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class SecureXmlReports {
    private static final String XI_NS =
        "http://www.w3.org/2001/XInclude";

    public static Document parseSelfContained(byte[] xml)
            throws ParserConfigurationException, IOException, SAXException {

        if (xml == null || xml.length == 0 ||
                xml.length > 256 * 1024) {
            throw new IllegalArgumentException("Invalid XML size");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);

        // XInclude policy: do not process includes from input.
        factory.setXIncludeAware(false);

        // Separate policy for external entities / DTDs.
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );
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
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException("External entity is not allowed");
        });

        Document document =
            builder.parse(new ByteArrayInputStream(xml));

        // Report schema does not support XInclude directives.
        if (document.getElementsByTagNameNS(
                XI_NS, "include").getLength() > 0) {
            throw new IllegalArgumentException(
                "XInclude is not supported"
            );
        }

        // Add schema validation/authorization before use.
        return document;
    }
}
~~~

**Configuration must fail closed.** Apache/Xerces-style feature URIs and certain attributes may be unsupported by an XML parser provider on the JVM; `setFeature`, `setAttribute`, or `setXIncludeAware` may throw exceptions. Never silently catch exceptions and continue parsing with an unprotected factory. Test every flag and runtime policy on the actual provider.

### Key Java Details

- `setNamespaceAware(true)` enables matching expanded names by namespace URI, independent of the `xi` prefix.
- `setXIncludeAware(false)` controls the **XInclude step**, distinct from external entity flags.
- `disallow-doctype-decl` rejects DOCTYPE on parsers supporting the feature; if unsupported, switch providers or parsing mechanisms rather than assuming safety.
- `FEATURE_SECURE_PROCESSING` applies certain provider-defined limits, yet **does not replace full resource and inclusion limits**.
- `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` restrict those respective external accesses; they do not make an arbitrary XInclude processor safe.
- `setEntityResolver` is an extra block for DTD/entity lookups, not a callback guaranteed to intercept every XInclude loader.
- Post-parse, `getElementsByTagNameNS` inspects the **XML tree**, unlike regex searching for literal `<xi:include`.

If another library processes XInclude **after** the DOM is constructed or re-parses the content, configuring `DocumentBuilderFactory` here does not automatically apply to that library. Trace the entire flow.

## 22. Java SAX, StAX, Validation, and Transformers: Never Assume Shared Flags

A Java system may use several XML APIs:

~~~text
DocumentBuilderFactory / DOM
SAXParserFactory / SAX reader
XMLInputFactory / StAX
SchemaFactory / Validator
TransformerFactory / XSLT
DocumentBuilder from dependency
~~~

Each API has **its own flags, resolvers, and resource-loading paths**. For instance:

- `SAXParserFactory` exposes `setXIncludeAware` on its API, though actual support depends on the parser provider.
- `XMLInputFactory` has properties for external entities/DTD support, yet you **cannot infer** an identical XInclude flag from DOM.
- `SchemaFactory` or `Validator` can process `xs:include` and `xs:import`; those are not `xi:include`.
- `TransformerFactory` has XSLT stylesheet/import/`document()` boundaries that are not automatically protected by configuring a separate DOM builder.
- Dependencies can instantiate their own XML parsers and enable include processing without the application noticing directly.

During review, identify **the exact instance/factory processing request data**, along with provider/version and runtime config. Never rely on "secure flags were set in one place" to assume every parser across the application is safe.

## 23. Node.js and Other XML Libraries: Verify Real Behavior

In Node.js, popular XML parsers differ in mechanisms and APIs. Some turn XML into JavaScript objects; some build a DOM; some have plugins/features for includes or resource resolution.

There is no universal rule that:

~~~text
parse XML in Node.js = automatically executes XInclude
~~~

Nor is there a guarantee that:

~~~text
parse XML in Node.js = completely unable to load resources in a later step
~~~

To verify accurately:

1. Identify the package/version and parser API in use.
2. Check whether **explicit inclusion calls, resolvers, or post-processing** exist.
3. Check whether the `http://www.w3.org/2001/XInclude` namespace is treated as directives or data nodes.
4. Assess file/URL-loading dependencies and process permissions.
5. Use an `xi:include` fixture pointing to a **test resource you own**, verifying whether any request/file read occurs.
6. Test external entities/DTDs, XML schemas, and XSLT **separately**, without conflating them with XInclude.

Do not name a package and assume all configurations/versions share identical XInclude capabilities. What must be protected is the **actual execution path in code**.

## 24. Never Mistake a `no_network` Flag for a Resource Allowlist

In an XML parsing pipeline, `no_network` may block network requests via the default parser yet still leave open:

- `file:` URLs or local file paths.
- Custom resolvers with their own code using filesystem/HTTP clients.
- A post-parse XInclude step using a different loader.
- Resources loaded from internal caches/storage outside the user's permissions.
- An XSLT transformer/validator using its own configuration.

Therefore distinguish **blocking networking**, **blocking files**, **blocking all external references**, and **permitting only specified resources**.

| Goal | Control Approach |
|---|---|
| Do not use XInclude | Do not invoke expansion; `setXIncludeAware(false)`; reject `xi:include` per schema |
| Do not fetch from network | Provide no network resolver; network sandbox; relevant parser flags |
| Do not read arbitrary files | Avoid raw paths; file IDs/allowlists; OS permissions |
| Merge only approved content | Internal registry + constrained custom loader |
| Limit XInclude recursion | Max depth + max total includes + bytes + deadlines |
| Prevent DTD/entity XXE | Configure parser DTD/entity policies **independently** |

**Important:** a file outside business permissions can still be read in `parse="text"` mode even when networking is completely blocked, if the file loader is unrestricted.

## 25. Recommended Architecture When XInclude Is Unneeded

Many systems only need to receive a **self-contained XML document**. In that case, do not introduce XInclude into the pipeline simply because an `xi:include` element might appear in a request.

### Secure Flow

~~~text
HTTP/XML upload
  -> authn + body size/content-type limits
  -> XML parser with safe DTD/entities, no XInclude
  -> reject xi:include by namespace if forbidden by schema
  -> check schema/structural constraints
  -> check tenant/resource authorization
  -> process plain data
  -> context-appropriate output (XML/HTML/JSON/SQL...)
~~~

Advantages:

- No `href` in XML can directly trigger file/network access.
- No need to support schemes, redirects, `xpointer`, `xml:base`, or recursive includes.
- Simpler XML schemas: every node used by business logic is present at parse/validation time.
- Clearer auditing: zero file or network I/O caused by XInclude in the XML processing path.
- Reduced impact of library updates if parsers later add advanced XML processing features.

### What to Do Upon Seeing `xi:include`?

Two consistent strategies:

1. **Reject:** return a schema error such as `XInclude not supported`; makes out-of-contract XML easy to spot and suits APIs accepting self-contained documents.
2. **Treat as ordinary data:** only when business logic genuinely wants to store general XML and never expands XInclude on any downstream path. Ensure no other component quietly processes the directive.

For import pipelines processing documents into reports, **rejecting by expanded namespace name** is usually clearer and easier to verify.

## 26. When XInclude Is Mandatory: Trusted Documents and Resource Catalogs

If a product manages multi-chapter documents, template inclusion is a legitimate feature. Still, both the input document and resource sources should be **server-controlled**.

Recommended design:

~~~mermaid
flowchart TD
    A["Client sends documentId + fragmentIds"] --> B["Validate schema and ID catalog"]
    B --> C["Authorize each ID per user/tenant"]
    C --> D["Server builds document/template from pre-approved structure"]
    D --> E["Registry: fragmentId → approved resource"]
    E --> F["Resource loader accepts only registry entries"]
    F --> G["Merge XML within depth/bytes/count budgets"]
    G --> H["Validate final XML tree"]
    H --> I["Business logic / export"]
~~~

Example request:

~~~json
{
  "documentId": "manual-2026",
  "fragmentIds": [
    "public-introduction",
    "public-faq"
  ]
}
~~~

**Do not** design a request like:

~~~json
{
  "xml": "<document>...</document>",
  "includeUrls": ["file:///any/path", "https://any-host.invalid/..."],
  "xpointer": "..."
}
~~~

unless the application genuinely requires user-controlled markup documents and has built a sufficiently strong parser/resource sandbox. Usually, logical IDs satisfy content assembly needs while drastically shrinking the attack surface.

### Per-Resource Access Control

The backend must not just confirm that `fragmentIds` "look valid". It must verify:

- The ID exists in the permitted registry/tables.
- The user has permission to read or insert the fragment.
- The fragment belongs to the matching tenant/organization.
- The fragment is currently in a publishable state.
- Fragment type and parse mode fit the insertion point.
- Permissions are re-checked at **job execution time**, especially for scheduled exports.

A fragment created by an administrator may be permitted in internal reports yet forbidden in public documents. **A global allowlist does not replace per-user/resource authorization.**

## 27. Designing a Deny-by-Default Resource Resolver

A secure resolver can operate as a **logical lookup** API rather than a generic URL fetcher:

~~~text
Input: fragment ID ("public-introduction")

Policy:
  is authenticated principal authorized to include fragment?
  is fragment ID in approved registry?
  are resource version and tenant valid?
  is parse mode permitted?

Output:
  approved bytes/parsed nodes

Never:
  open(rawHref)
  urlopen(rawHref)
  fetch(rawHref)
  arbitrary request classpath:*, file:*, http:*
~~~

If an XInclude library requires an `href` string, the server can supply an internal **synthetic URI/alias** used only in the catalog:

~~~text
catalog://approved/public-introduction
catalog://approved/public-faq
~~~

This is an **illustrative internal URI scheme**, not a standard scheme supported by every XInclude processor. To use it, provide a resolver that **actually intercepts** references and rejects anything not matching the catalog; never rely on the library understanding `catalog://` by itself.

### Avoid Default Fallbacks Re-Opening I/O

A custom resolver might contain logic like:

~~~text
if known(resource):
    return approved_data
else:
    return default_resolver(resource)
~~~

The `default_resolver` branch can nullify the allowlist if it reads arbitrary files/URLs. For untrusted sources, **unknown resources must fail closed**, never handed off to a generic loader.

### Do Not Validate First and Delegate to Another Loader

Even after running `validateHref(href)`, the actual file-open step might be performed by another library with different base URI, redirect, encoding, or symlink semantics. A stronger design has the **authorized resolver perform the load directly**, rather than returning a boolean and letting a generic loader resolve on its own.

## 28. Network Includes Require a Complete SSRF Policy

If an organization genuinely hosts XML document repositories across systems over HTTPS, treat network includes as a **server-side fetch** with dedicated permissions.

### Recommended Procedure

1. The API accepts only a **document/resource ID**, never a direct URL.
2. The backend maps the ID to an admin-approved origin.
3. URLs must match exact scheme/hostname/port policies.
4. DNS resolution and IP ranges must obey egress policy; avoid connecting to internal/loopback/link-local addresses unless part of the function.
5. Never automatically forward user cookies, service tokens, or authorization headers to unapproved hosts.
6. Block or re-validate every redirect, not just the first.
7. Cap timeouts, response bytes, content types, encodings, and fetch counts.
8. Verify TLS and hostnames using a supported HTTP library; never disable certificate validation.
9. Isolate processes/network policies where possible; permit egress only to truly required resources.
10. Record audits by resource ID, requester, and policy decision; never log sensitive data.

A URL with hostname `docs.example.com` is not automatically safe if DNS resolution points to an out-of-policy address or the backend has special proxy settings. Never hand-roll an SSRF filter checking only `hostname.endsWith(...)`.

If DNS/redirects and egress cannot be controlled at the loader layer in use, consider **disabling network XInclude**. Replace it with a trusted resource-import step proactively handled by the backend beforehand.

## 29. Filesystem Includes Require Sandboxing and Path Permissions

An XML processor may run under an account permitted to read many files on the server. XML senders must not leverage that account as a "file reader service".

### Local File Include Design

| Component | Measure |
|---|---|
| Resource ID | Business key, not raw absolute path |
| File mapping | Maps only to server-managed files |
| Directory ownership | Prevents other users from swapping files or symlinks |
| Filesystem sandbox | Process lacks read permissions outside serving zone |
| File types | XML/text per catalog; no arbitrary file modes |
| Size/time budget | Cap reads per file and whole task |
| Lifecycle | Never use files after permissions/ownership changed without re-checking |
| Output | Never return entire documents with sensitive fields outside permissions |

A **filename allowlist** is necessary, yet if a directory can be overwritten or have symlinks replaced by others, files opened under approved names can still point to different data. Combine **filesystem permissions and file-opening practices** with application policy.

### Rules for `parse="text"`

Because text mode can read non-XML content, do not grant it permission to open arbitrary files. For schema-driven documents, pin the `parse` mode for each fragment ID inside the registry, such as `public-notice → text` and `chapter-one → xml`. Clients cannot switch `parse` to bypass policy.

## 30. Post-Expansion Validation and Digital Signature Boundaries

If a document requires a digital signature or drives critical decisions, XInclude is a **document structure transformation** step. Whether validation happens before or after transformation must be explicitly designed.

### A Flawed Model

~~~text
Application receives XML
   -> Checks schema and signature on original document
   -> Expands XInclude from input-determined URI
   -> Uses post-expansion document for billing/authorization/export
~~~

Here the actually processed content can differ from the verified scope. Whether a signature covers expanded documents depends on the system's **exact canonicalization, reference transforms, and signature rules**. There is no universal rule that "XInclude always breaks signatures" or "signatures always cover includes" across all workflows.

### Principles

- Identify the **exact objects and bytes/nodes that are signed**.
- Specify explicitly where expansion occurs relative to canonicalization/validation.
- Never allow post-verification resource references to alter decision-making data unless permitted by policy.
- Apply schema validation to the **final XML tree** if business logic consumes the final tree.
- Verify provenance and permissions for each merged source.
- For XML Signature/Encryption or legal documents, evaluate against your threat model and actual library suite rather than relying on intuition about parse order.

## 31. Exercise Caution with Merged XML Output

Suppose an application permits including an approved file and then renders an HTML dashboard from the XML content:

~~~text
XML + XInclude
   -> expanded XML tree
   -> extract <title> and <notice>
   -> HTML/template/DOM
~~~

Text merged into XML is not automatically safe in other contexts. For example:

- Inserting `title` into `element.textContent`: keeps it as text in that DOM sink.
- Concatenating `title` into raw `innerHTML`: opens XSS/HTML injection risk.
- Concatenating a field into an SQL string: opens SQL injection if unparameterized.
- Using a field as XPath expression source: opens XPath injection without binding.
- Using a field as a new filename or URL: opens path/SSRF boundaries.
- Passing merged XML content to an LLM/agent: never let document text decide tool permissions.

**XInclude policies do not replace defenses at downstream contexts.** Valid file provenance does not guarantee output is safe to render or authorized to disclose.

## 32. Second-Order XInclude: Stored Documents Expanded Later

An API might store an XML document with **includes not yet enabled**:

~~~xml
<manual xmlns:xi="http://www.w3.org/2001/XInclude">
  <title>Draft</title>
  <xi:include href="parts/approved.xml" parse="xml"/>
</manual>
~~~

The save step may be completely safe against SQL injection because data is stored via parameters. Later, a background worker generates a PDF/HTML, fetches the XML from the database, and **invokes an XInclude processor**.

If validation/allowlisting at save time ignored includes, the vulnerability can trigger **days later** during export.

### Rules for Scheduled Jobs

1. Treat data read from databases, caches, queues, and object storage as **still potentially untrusted**.
2. Re-parse under current secure XML settings and schemas.
3. If XInclude is unneeded, do not expand and reject `xi:include`.
4. If permitted, resolve through an approved registry/loader, never raw `href`.
5. Re-verify permissions **at job execution time**, since ownership, tenants, or resource status can change.
6. Never fall back to generic URL/file loaders when a fragment ID is no longer valid.
7. Enforce size/depth/deadline budgets and auditing.

This is **second-order external-resource inclusion**: data initially only stored is later interpreted as resource-loading directives.

## 33. Monitoring, Logging, and Error Handling

Key events to observe:

- Whether XInclude is requested on an unsupported API.
- Which resource IDs are resolved, under which versions/tenants.
- How many resources are read, total bytes, depth, and duration.
- Whether any DNS/HTTP/file access was blocked by policy.
- Whether fallbacks were triggered and why.
- Any schema/DTD/entity or XInclude resolution errors.
- Anomalies in include call counts or failed references.

**Never log full sensitive file contents** or XML containing credentials just for debugging. Log correlation IDs, logical resource IDs, and policy outcomes; avoid logging raw paths/URIs if they carry tokens or private info.

### Error Handling

A secure API should:

1. Reject disallowed includes **before opening files or sending requests**.
2. Return stable application errors such as `Unsupported XInclude` or `Resource not allowed`.
3. Never return stack traces, local absolute paths, DNS/private IPs, file contents, or internal headers to senders.
4. Distinguish data/authorization errors from system errors; never fall back to less-controlled I/O just to "try completing".
5. If retries exist, keep all limits and never widen permissions across attempts.

An `include not found` error can inadvertently become an **oracle** probing local file existence if the API differentiates messages or timing by file state. Design errors and telemetry carefully without exposing unnecessary details.

## 34. XInclude and XXE Test Matrix

Tests should verify **what is actually fetched, merged, and output**, not merely HTTP status codes or whether the XML parser accepted input.

| Scenario | Input/Condition | Expectation for API Not Supporting XInclude |
|---|---|---|
| Self-contained XML | Document with no `xi:include` | Parses successfully if schema/permissions valid |
| XML include | `xi:include href="part.xml" parse="xml"` | Rejected; `part.xml` is not read |
| Text include | `xi:include href="notice.txt" parse="text"` | Rejected; text file is not read |
| Different prefix | `p:include` in XInclude namespace URI | Rejected just like `xi:include` |
| Non-XInclude prefix | `x:include` in another namespace | Handled per XML schema; XInclude not invoked |
| No namespace | `<include>` | Handled per XML schema; not treated as XInclude |
| Relative href | `href="chapter.xml"` | Not resolved/read |
| File URI | `href="file:///opt/demo/fixture/notice.txt"` | Not read |
| Network URL | `href="https://docs.example.com/a.xml"` | Zero network calls |
| Modified `xml:base` | Different base URI than main document | Not resolved/read |
| XPointer | `xpointer="element(/1/2)"` | XPointer not evaluated |
| Fallback | `xi:fallback` inside include | Include/fallback not processed as XInclude feature |
| Nested include | A includes B | Not expanded |
| Circular include | A → B → A | Reference loop never entered |
| DTD external entity | DOCTYPE references external entity | Parser rejects/does not resolve per separate policy |
| Internal DTD | DOCTYPE with internal entity | Per schema; e.g., Java blocks DOCTYPE |
| DTD off, XInclude on | XML with XInclude, no DOCTYPE | Test catches misconfigured XInclude path |
| Oversized XML | Input exceeds limit | Rejected before parsing |
| Deep XML | Nesting exceeds budget | Rejected per parser/application limits |
| Signed document | Include alters tree | Does not alter verified scope outside contract |
| Stored document | Job reads XML from DB | Does not auto-enable expansion in job |
| XML exported to HTML | Text contains HTML characters | Output encoding/DOM text, zero XSS |

### When the Application Supports Controlled XInclude

| Scenario | Expectation |
|---|---|
| Valid logical fragment ID, matching tenant | Resolver returns approved resource |
| Unknown ID | Fails closed; no fallback to generic loader |
| Valid ID but unauthorized user | Rejected prior to I/O |
| `href` like `file:`, `http:`, `https:` outside registry | Rejected per exact allowlist |
| `parse` mode mismatches catalog entry | Rejected |
| Unsupported XPointer | Rejected |
| Modified resource failing provenance | Not used |
| Symlink target outside directory | Not read outside sandbox/root |
| Network redirect to external host | Blocked before connecting to external target |
| Out-of-policy DNS/IP | Blocked by egress policy |
| Overly deep nested include | Blocked before exceeding depth budget |
| Repeated includes of same file | Counted toward total count/byte budget |
| Oversized resource | Blocked by byte budget |
| Stored job after permission revocation | Rejected at job execution time |
| Post-merge output fails schema | Not passed to business logic |

**Testing evidence to gather:** verify the resource loader is **never invoked** for unapproved URIs, file/network fixtures are **never accessed**, and output documents **contain no unauthorized data**.

## 35. Python Unit Tests: Prohibiting `xi:include` Across Prefixes

Example using `unittest`, assuming `parse_self_contained_report` from Section 18 is imported into the test module:

~~~python
import unittest

# from app.xml_processing import parse_self_contained_report


class SelfContainedXmlTests(unittest.TestCase):
    def test_plain_xml_is_accepted(self):
        xml = b"<report><status>ok</status></report>"
        root = parse_self_contained_report(xml)
        self.assertEqual(root.findtext("status"), "ok")

    def test_xinclude_xml_is_rejected(self):
        xml = b'''<report
            xmlns:xi="http://www.w3.org/2001/XInclude">
            <xi:include href="part.xml" parse="xml"/>
        </report>'''

        with self.assertRaisesRegex(
            ValueError, "XInclude is not supported"
        ):
            parse_self_contained_report(xml)

    def test_xinclude_text_is_rejected(self):
        xml = b'''<report
            xmlns:xi="http://www.w3.org/2001/XInclude">
            <xi:include href="file:///opt/demo/fixture/notice.txt"
                        parse="text"/>
        </report>'''

        with self.assertRaises(ValueError):
            parse_self_contained_report(xml)

    def test_different_prefix_same_namespace_is_rejected(self):
        xml = b'''<report
            xmlns:load="http://www.w3.org/2001/XInclude">
            <load:include href="part.xml"/>
        </report>'''

        with self.assertRaisesRegex(
            ValueError, "XInclude is not supported"
        ):
            parse_self_contained_report(xml)

    def test_oversized_input_is_rejected(self):
        xml = b"<report>" + b"x" * (256 * 1024) + b"</report>"
        with self.assertRaises(ValueError):
            parse_self_contained_report(xml)

    def test_wrong_input_type_is_rejected(self):
        with self.assertRaises(TypeError):
            parse_self_contained_report(
                "<report/>"  # str instead of bytes.
            )


if __name__ == "__main__":
    unittest.main()
~~~

### Strengths and Limitations

These tests verify that **XML input accepted by the API** cannot contain XInclude nodes. They do not by themselves prove no other library in the entire system holds another XInclude loader. Test the **entire pipeline** and paths that reprocess documents from databases or queues.

A unit test can use mocks/spies to assert **zero calls to `tree.xinclude()` or generic resource loaders** on untrusted XML paths. In Python, rather than monkey-patching arbitrary libraries, structure code so all XML imports pass through one controlled function and test that function directly.

## 36. Python Unit Tests: Custom Loader Failing Closed

For the allowlisted loader in Section 19, test the **loader's decisions**:

~~~python
import unittest
from xml.etree import ElementTree as ET
from xml.etree import ElementInclude

# from app.safe_includes import allowlisted_loader, TRUSTED_TEMPLATE


class ApprovedXIncludeTests(unittest.TestCase):
    def test_known_xml_fragment_is_returned(self):
        node = allowlisted_loader(
            "parts/header.xml",
            "xml",
        )
        self.assertEqual(node.tag, "header")
        self.assertEqual(node.findtext("title"),
                         "Approved Template")

    def test_known_text_fragment_is_returned(self):
        result = allowlisted_loader(
            "parts/notice.txt",
            "text",
            "utf-8",
        )
        self.assertEqual(result, "Public notice")

    def test_unknown_local_path_is_rejected(self):
        with self.assertRaises(ValueError):
            allowlisted_loader(
                "../other-folder/notice.txt", "text"
            )

    def test_file_scheme_is_not_accepted(self):
        with self.assertRaises(ValueError):
            allowlisted_loader(
                "file:///opt/demo/fixture/notice.txt", "text"
            )

    def test_network_scheme_is_not_accepted(self):
        with self.assertRaises(ValueError):
            allowlisted_loader(
                "https://docs.example.com/unknown.xml", "xml"
            )

    def test_wrong_parse_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            allowlisted_loader(
                "parts/header.xml", "text"
            )

    def test_trusted_template_can_include_approved_parts(self):
        root = ET.fromstring(TRUSTED_TEMPLATE)
        ElementInclude.include(
            root,
            loader=allowlisted_loader,
            max_depth=2,
        )
        self.assertEqual(
            root.findtext("./header/title"),
            "Approved Template"
        )
        self.assertEqual(
            root.findtext("./message").strip(),
            "Public notice"
        )


if __name__ == "__main__":
    unittest.main()
~~~

This tests an **internal resource catalog**. A database-backed registry may need per-requester/tenant authorization logic; unit tests should add cases with valid IDs lacking permission. Never run tests against real secret files or internal URLs.

### Testing with a Counting Mock Loader

~~~python
calls = []

def counting_loader(href, parse, encoding=None):
    calls.append((href, parse))
    return allowlisted_loader(href, parse, encoding)

root = ET.fromstring(TRUSTED_TEMPLATE)
ElementInclude.include(
    root,
    loader=counting_loader,
    max_depth=2,
)

assert calls == [
    ("parts/header.xml", "xml"),
    ("parts/notice.txt", "text"),
]
~~~

In a real system, check the **total budget** across the loader and parse pipeline. With nested includes or repeated references, a loader can be invoked multiple times; budgets must accumulate rather than resetting per file.

## 37. JUnit: Testing Java DOM Blocking XInclude and DTD

JUnit 5 example for `SecureXmlReports.parseSelfContained` in Section 21:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.w3c.dom.Document;

class SecureXmlReportsTest {
    private static byte[] xmlBytes(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    @Test
    void acceptsSelfContainedDocument() throws Exception {
        Document document = SecureXmlReports.parseSelfContained(
            xmlBytes("<report><status>ok</status></report>")
        );
        assertEquals(
            "ok",
            document.getDocumentElement()
                .getElementsByTagName("status")
                .item(0)
                .getTextContent()
        );
    }

    @Test
    void rejectsXIncludeWithOrdinaryPrefix() {
        String xml =
            "<report xmlns:xi='http://www.w3.org/2001/XInclude'>" +
            "<xi:include href='part.xml' parse='xml'/>" +
            "</report>";

        assertThrows(
            IllegalArgumentException.class,
            () -> SecureXmlReports.parseSelfContained(xmlBytes(xml))
        );
    }

    @Test
    void rejectsXIncludeWithDifferentNamespacePrefix() {
        String xml =
            "<report xmlns:p='http://www.w3.org/2001/XInclude'>" +
            "<p:include href='part.xml'/>" +
            "</report>";

        assertThrows(
            IllegalArgumentException.class,
            () -> SecureXmlReports.parseSelfContained(xmlBytes(xml))
        );
    }

    @Test
    void rejectsDoctypeIndependentlyFromXInclude() {
        String xml =
            "<!DOCTYPE report [<!ENTITY x 'demo'>]>" +
            "<report>&x;</report>";

        assertThrows(
            org.xml.sax.SAXException.class,
            () -> SecureXmlReports.parseSelfContained(xmlBytes(xml))
        );
    }
}
~~~

These tests assume the provider supports all secure configuration flags used in `SecureXmlReports`. If the provider does not support them and initialization fails, that is **a configuration error requiring resolution**, not a reason to drop flags and proceed with an insecure parser.

### Do Not Check Only `IOException`

A blocked XInclude might produce no network/file error because **the processor never ran**. That is the desired behavior for APIs not needing includes. Verify the parser performs zero I/O using fixtures/spies when needed, rather than expecting every strange URI input to cause a connection failure.

## 38. Integration Tests: Proving Zero Unauthorized File/Network Access

A security test that merely sends an XInclude string and observes a `400` response is insufficient to prove all I/O paths are blocked. The application might have attempted fetching the resource before hitting an error at a later stage. Integration tests should collect **evidence from loaders, filesystem/network isolation, or mock HTTP servers**.

### Scenario A — API Does Not Support XInclude

1. Create a public fixture file in the test area, such as `/opt/demo/fixture/notice.txt`, containing `PUBLIC_FIXTURE_NOTICE`.
2. Send XML with `xi:include` pointing to that fixture.
3. The API must reject **per policy** without triggering an XInclude step.
4. Verify zero file loader calls triggered by the XML; with filesystem instrumentation or a mock resolver, verify the call count equals 0.
5. Verify the response does not contain `PUBLIC_FIXTURE_NOTICE`.
6. Repeat with `parse="xml"`, `parse="text"`, alternate namespace prefixes, and `xml:base`.

This test needs no sensitive files. Using **resources authorized for the test environment** suffices to prove the source-to-sink boundary.

### Scenario B — Application Supports Only an Internal Catalog

1. Configure two logical resources: `public-introduction` and `private-staff-note`.
2. User A is permitted to select the first resource but not the second.
3. User A sends a document creation request with only the first ID: expansion succeeds with expected content.
4. User A sends the second ID: authorization rejects before the loader reads data.
5. User A sends a `file:` or `https:` URI instead of an ID: validation rejects; zero fallback.
6. Disable or revoke a previously stored resource, then run the job later: the worker must not use stale policy.
7. Test nested/repeated resource graphs exceeding the budget: blocked at the configured cap.
8. Verify the final output passes schema validation and business rules.

### Scenario C — Network Include Permitted by Policy

If a product genuinely permits network includes, use an **internal test HTTP server managed by the test team**. Have an allowlisted URL return an XML fixture, plus an unapproved URL and a redirect to a forbidden target. Use network interception or an egress sandbox to verify:

- Only approved hosts/ports are connected to.
- Redirects cannot escape policy.
- DNS/IP resolution obeys rules.
- No service secrets are sent to external destinations.
- Oversized or overly slow responses are bounded.
- Zero unexpected requests occur when includes are rejected.

There is no need to scan internal networks or touch real sensitive endpoints to verify missing controls; use test endpoints/counters you own.

## 39. Common Implementation Mistakes

| Mistake | Why Incorrect | Fix |
|---|---|---|
| "Disabling DTDs blocks all includes" | XInclude needs no DOCTYPE | Disable/control the XInclude step separately |
| "XML parser succeeded, so it's safe" | I/O can happen in post-processing | Trace `xinclude()` and resolvers |
| "`no_network` blocks all external resources" | Files and custom loaders use different paths | Separate file/network resource policies |
| "Just block the string `<xi:include`" | Namespace prefix can vary | Inspect expanded name URI + local name |
| "Relative href is always safe" | Base URI/`xml:base` and path normalization | Validate final resolved URI/registry |
| "`startswith(approvedDir)` is enough" | Traversal, prefix collision, symlink/TOCTOU | Canonical paths + sandbox or resource IDs |
| "Just block `file:`" | Network resources/SSRF can still remain | Exact resource catalog, not generic URL loader |
| "Just block `http:`" | `https:` and other schemes vary by loader | Explicit scheme and destination policies |
| "Checking hostname before redirect is enough" | Final destination can change | Re-verify every redirect and egress |
| "`parse=text` is harmless since there's no XML" | Can still read sensitive text files | Enforce authorization and mode allowlists |
| "Just check URLs, not content" | `parse=xml` injects nodes into business tree | Validate final XML and data permissions |
| "Signature on original XML covers merged XML" | Scope/transformations must be defined | Explicit signature/transform order |
| "Fallback will handle security errors" | Fallback is not authorization | Reject prior to I/O |
| "Used a custom resolver, so all URIs are blocked" | Resolver may fall back to default loader | Deny by default, no fallback |
| "Recursion limit exists, so no DoS" | Repetition/large text/network still spend resources | Total byte/count/time budgets |
| "Data from DB is already trusted" | May be user XML stored earlier | Revalidate when jobs read it |
| "DTD/XInclude share one JAXP setting" | Factories/transformers have separate flags | Configure each component/provider |
| "Validating schema before XInclude is enough" | Post-expansion tree can change | Validate final data |
| "File was read means it's definitely leaked" | Still requires output/observable effect | Verify both source and exfiltration path |
| "Testing only needs HTTP 400" | I/O may occur before returning the error | Spy loader/network, assert zero reads |

## 40. XInclude Code Review Checklist

1. Does the API genuinely need to accept XML with `xi:include`?
2. Where is `setXIncludeAware(true)`, `tree.xinclude()`, `ElementInclude.include()`, or a custom include processor called?
3. Does any dependency/framework perform expansion automatically after parsing XML?
4. Is XInclude distinguished from DTD/external entities, schema imports, and XSLT references?
5. When includes are unneeded, is **processing disabled and directives rejected by namespace URI**?
6. When needed, do XML templates/include directives come from trusted sources or a constrained registry?
7. Are clients permitted to supply raw `href`, `xml:base`, `xpointer`, `parse` mode, or arbitrary URLs/file paths?
8. Is there an exact allowlist/authorization check for each logical resource ID?
9. Is the resolver designed deny-by-default with no fallback to a generic loader?
10. Are resources verified by user, tenant, owner, version, and status at time of use?
11. For relative hrefs, are base URIs and `xml:base` resolved and checked accurately?
12. For file paths, are traversal, symlink swaps, prefix collisions, and TOCTOU mitigated within the threat model?
13. For URLs, are scheme, host, port, DNS/IP, redirects, credentials, and egress policies enforced?
14. Does network I/O enforce timeouts, byte caps, content-type/encoding policies, and redirect limits?
15. Are `parse="xml"` and `parse="text"` distinguished per resource?
16. Is `xpointer` rejected when unneeded, and verified by implementation support if needed?
17. Are total include count, depth, bytes, nodes, time, and concurrency bounded?
18. Do XML parsers for both the main document and secondary resources block external entities/DTDs per policy?
19. Are feature flags verified on the actual parser provider, **failing closed** when unsupported?
20. Do schema validation and authorization apply to the post-expansion tree if business logic uses that tree?
21. If XML signatures exist, is the order of signature verification, canonicalization, expansion, and consumption specified?
22. Is data from databases/caches/queues still treated as untrusted when jobs run again?
23. Do all HTML/SQL/XPath/template outputs have dedicated defenses after merging?
24. Do error messages avoid leaking absolute paths, private endpoints, and file contents?
25. Do tests prove disallowed includes **cause zero I/O**, not just return an HTTP error?
26. Are cases included for alternate namespace prefixes, `xml:base`, fallbacks, xpointer, file URLs, network URLs, and nested includes?
27. Are tenant/resource permissions and permission revocation tested for scheduled jobs?
28. Are network/file access and budgets measured during integration tests on the real library/version?

## 41. Scenario Exercise: Importing XML Documents and Exporting PDFs for Multiple Tenants

A platform provides an API to export PDFs from XML documents. Users may select published document chapters to assemble into a report.

### Business Requirements

- Each tenant has its own document repository.
- Document `public-introduction` is shared organization-wide.
- Document `private-audit` is restricted to administrators.
- The system supports saving drafts and running scheduled exports.
- The PDF contains content after XML assembly; some fields are also shown in an HTML preview.

Recommended input:

~~~json
{
  "tenantReportId": "rpt-2048",
  "sections": [
    "public-introduction",
    "public-faq"
  ],
  "output": "pdf"
}
~~~

Users do not need to send:

~~~xml
<report xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="file:///arbitrary/path" parse="text"/>
</report>
~~~

### Design to Implement

1. **API schema:** `tenantReportId` is a resource ID, `sections` is a bounded-length array with each item belonging to the valid ID catalog, `output` is enum `pdf`.
2. **Authorization:** check tenant membership, report read access, permission to include each section, and export rights. Users must not include `private-audit` simply by guessing the ID name.
3. **Data source:** backend constructs structured XML/templates from approved section IDs, never taking raw `href` from requests.
4. **Resource loader:** allow only the verified `section ID → XML bytes/nodes` catalog, never arbitrary filesystem paths/URLs.
5. **XML parser:** block out-of-contract DTD/entity access; never enable XInclude automatically on untrusted XML.
6. **XInclude:** if library expansion is genuinely used, use a bounded loader with depth/byte/count budgets and reject uncataloged references; where feasible, merging DOM nodes directly from the registry is even clearer.
7. **Validation:** validate schemas before and/or after per architecture, especially validating the **final document received by the PDF generator**.
8. **Output:** contextually encode HTML previews; avoid `innerHTML` for merged text fields.
9. **Scheduled jobs:** re-check owner permissions and section publication status at runtime rather than using stale permissions from scheduling time.
10. **Observability:** log resource IDs, include counts, bytes, deadlines, and user/tenant/correlation IDs; never log private content.

### Suggested Test Dataset

~~~text
Tenant A:
  public-introduction -> permitted
  public-faq          -> permitted
  private-audit       -> admin only

Tenant B:
  public-introduction -> not the same resource as Tenant A
  public-faq          -> permissions distinct from Tenant A
~~~

Verify these cases:

1. User A authorized to select `public-introduction`: export succeeds.
2. User A submits `private-audit`: system rejects before reading bytes.
3. User A submits `file:` or `https:` instead of a section ID: API rejects.
4. A section contains an out-of-policy nested include: loader rejects.
5. A section repeats beyond the budget: job halts cleanly.
6. A section is revoked after scheduling: job refuses to use it at export time.
7. HTML preview receives text containing `<b>demo</b>`: browser renders it as literal text if contract is plain text.
8. Tests confirm zero requests to out-of-catalog hosts and zero file opens outside the sandbox.

### Discussion

If the development team argues `no_network=True` is sufficient because all includes use local files only, explain why **a user can still lack authorization to read a file that the service account can read**. Clearly distinguish **OS privileges**, **tenant-level business permissions**, and **the XInclude resolver's ability to perform file I/O**.

A strong solution defines explicit **trust boundaries and loader policies**, rather than proposing "sanitize XML strings" with regex.

## 42. Self-Check Questions

1. What is XInclude? Why is an `xi:include` not automatically processed merely because an XML parser sees it?
2. What is the standard XInclude namespace URI?
3. Why is searching for the string `<xi:include` insufficient to detect all include directives?
4. How does `parse="xml"` differ from `parse="text"` in the resulting merged XML tree?
5. Where can included text data cause injection downstream?
6. What role does `xpointer` play, and why must it be checked per implementation?
7. Does `xi:fallback` replace authorization for `href`?
8. How can `xml:base` change the target of a relative href?
9. How do XInclude and external DTDs/entities differ in syntax and processing steps?
10. Does disabling DOCTYPE or external entities automatically block XInclude?
11. Does disabling XInclude automatically block XML Schema imports or XSLT `document()`?
12. In Python `lxml`, what can happen when calling `ElementTree.xinclude()`?
13. Why are `resolve_entities=False` and `no_network=True` not an allowlist policy for XInclude?
14. What kind of loader does Python `xml.etree.ElementInclude.include` need when processing templates with references?
15. Why must a custom loader never fall back to a generic URL/file opener?
16. In Java DOM, what two different things do `setXIncludeAware(false)` and `setFeature(disallow-doctype-decl, true)` protect against?
17. Why must an unsupported JAXP feature fail closed rather than being ignored?
18. For `file:` URLs, what risks relate to symlinks, path traversal, and TOCTOU?
19. For `https:` URLs, why must DNS/IP and redirects be checked rather than only the initial hostname?
20. When including many files or large text, which resource budgets are required?
21. A file might be read without leaking immediately in the response; which other paths must be checked?
22. Why might schema validation before XInclude be insufficient after expansion?
23. When XML digital signatures are present, the ordering of which processing steps must be clarified?
24. Why must XML stored in a database still be re-checked before scheduled export?
25. Can an included document cause XSS in an HTML preview? Where do you defend against it?
26. Does a logical resource ID in an allowlist prove the user is authorized to read that fragment?
27. Why should you avoid string prefix checks for filesystem paths?
28. When testing, why must you assert the loader **did not read resources** instead of checking only HTTP status?
29. Can XInclude be used safely for trusted content? What conditions must hold?
30. If business logic does not genuinely need includes, what is the simplest and strongest design?

## Conclusion

**XInclude** is a valid mechanism for merging resources into XML documents, yet it creates an explicit boundary: from **XML data** to **the ability to read files, access URLs, and alter content trees** under the processor's privileges. `xi:include` is neither a DTD nor an external entity; hence **mitigating XXE via DTDs does not automatically block XInclude**. When the application does not need includes, **do not enable expansion** and reject XInclude directives by namespace. When document assembly is genuinely needed, use **resource IDs, deny-by-default registries/loaders, tenant/resource authorization, sandboxing, and depth/byte/count/time limits** instead of accepting arbitrary `href`s. Every subsequent stage — XInclude, XML Schema, XSLT, XPath, HTML output, and resource access — requires its own policy. Verify solutions by testing **both zero unauthorized I/O and permitted processing of the final XML content**. Keeping reference sources and resource-loading authority on the backend sustainably prevents XInclude risks and XXE-related variants.
