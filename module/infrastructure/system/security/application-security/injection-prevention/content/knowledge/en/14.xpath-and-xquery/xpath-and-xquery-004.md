# XML Input Validation — Validating XML Before Using XPath and XQuery

> **Chapter:** XPath and XQuery  
> **Lesson:** XML input validation  
> **Scope:** Application Security — Injection Prevention

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **XML well-formedness**, **XML Schema validation**, and **business validation**, understanding why each layer solves a different problem.
2. Identify trust boundaries when an application receives XML and passes its data into **XPath, XQuery, databases, templates, or other services**.
3. Configure XML parsers to mitigate **XXE, external DTDs, entity expansion, XInclude**, and resource abuse according to library specifics.
4. Use an **application-trusted XSD** to constrain element names, data types, attributes, order, and cardinality; additionally verify permissions and business semantics.
5. Prevent **XPath/XQuery injection** using fixed queries, **variable binding**, and allowlists for path names or dynamic expressions.
6. Write unit tests, integration tests, and a test matrix covering malformed XML, DTDs, namespaces, nested documents, duplicate elements, Unicode, and unauthorized queries.

## 1. What is XML input validation?

**XML input validation** is the process of checking an incoming XML document before accepting and using it in an application. An XML payload permitted through the system must simultaneously satisfy multiple conditions:

- **Input limits:** data source, byte size, encoding, time, and parsing resources.
- **Valid XML syntax:** a single root element, properly closed tags, syntactically valid attributes, and valid entity references per parser policy.
- **Contract-compliant structure:** elements, namespaces, attributes, sequence order, cardinality, and data types conforming to an approved schema.
- **Business semantics:** meaningful values that the caller is authorized to use.
- **Safety at sinks:** when parsed data enters XPath, XQuery, SQL, HTML, or system commands, data must continue to remain separate from control syntax.

XML is distinctive because a document **contains both data and a markup language**: tags, namespaces, entities, processing instructions, and potentially external resource references. Once the XML parser builds a node tree, an **XPath/XQuery processor** interprets yet another query language. Validating XML narrows the input data, **but does not automatically protect XPath/XQuery queries if the application uses unsafe string concatenation**.

Example of XML matching business intent:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>alice@example.test</email>
  <pageSize>20</pageSize>
</lookupRequest>
```

A lookup endpoint may accept an email and page size, **but never** allow clients to submit raw XPath expressions, server-side XML document names, or permission to view another tenant's data.

## 2. Distinguishing XML data, XPath, and XQuery

| Component | Who Interprets It? | Example | Risk If Untrusted Source Controls Syntax |
| --- | --- | --- | --- |
| XML document | XML parser | `<email>...</email>` | XXE, entity expansion, invalid structure, external resource processing |
| XML Schema (XSD) | Schema validator | `xs:sequence`, `xs:maxLength` | Untrusted schema, unintended imports/includes, wrong contract validation |
| XPath | XPath processor | `/users/user[email = $target]` | Altered search conditions, sensitive node selection if expression is concatenated |
| XQuery | XQuery processor | `for $u in ... return ...` | Altered document sources, predicates, transformations, or powerful function calls |
| XSLT | XSLT processor | XML transformation templates | External document access or out-of-scope execution depending on engine |
| Downstream HTML/SQL/JSON | Separate parser or renderer | Values extracted from XML and reused | XSS, SQL injection, data exposure if used in wrong context |

**Example:** Valid XML containing `<email>' or '1'='1</email>` can be completely **valid as a string type**. XPath injection risk arises only if code concatenates this string into:

```python
# UNSAFE: an XML value is spliced into XPath syntax.
expression = "/users/user[email='" + email_from_xml + "']"
nodes = trusted_document.xpath(expression)
```

Therefore, **two defensive layers** are required: the XML document must conform to its contract, and the email value must enter XPath via **variable binding**, never string concatenation.

## 3. Data flow and trust boundaries

```mermaid
flowchart TD
    A[HTTP body / file / queue / partner] --> B[Limit bytes, MIME, encoding]
    B --> C[Safely configured XML parser]
    C --> D{DTD / external entity / policy?}
    D -->|Violates| X[Reject per contract]
    D -->|Passes| E[XSD validation from trusted schema]
    E --> F{Valid structure and types?}
    F -->|No| X
    F -->|Yes| G[Business validation and authorization]
    G --> H[Extract typed values]
    H --> I[Fixed XPath/XQuery + variable binding]
    I --> J[Limit results and output-encode per sink]
```

An XML payload can be untrusted even when it arrives from:

- An API gateway, external partner, or another internal system.
- Uploaded XML files or extracted ZIP archive contents.
- Documents previously stored in a database, cache, or object storage.
- Message queues, webhooks, background tasks, or AI tools.
- XML auto-generated from JSON or an intermediary service.

**An internal origin does not grant content permission to control parsers and queries.** Passing through a database or queue does not promote data into trusted syntax.

## 4. Validation levels that must not be conflated

| Level | Question | Can Verify | Does Not Replace |
| --- | --- | --- | --- |
| Transport validation | Does input match permitted type, size, and source? | Content type, body limit, rate limit | XML structure or data permissions |
| Secure parsing | Can the parser be tricked into loading external resources? | DTD, entities, external URIs, resource limits | XSD or XPath binding |
| Well-formedness | Is the XML syntactically valid? | Tags, attributes, encoding, single root | Business schema |
| XSD validation | Does XML match the structural contract? | Namespace, type, cardinality, range | Authorization |
| Business validation | Are values allowed by business rules? | Email format, dates, object IDs, consistency | SQL/XPath injection at sinks |
| Authorization | What may the caller view/modify? | Tenant, object/field permissions | XML parser security |
| Sink-safe API | Can data turn into executable syntax? | XPath variables, XQuery external variables | XXE or parser DoS |

**Well-formed XML does not mean valid XML. Valid XML does not mean authorized XML.** Similarly, a document passing XSD can still hold strings that cause trouble if the application inserts them straight into query text.

## 5. Well-formed XML: the first step, not enough for safety

Example of non-well-formed XML:

```xml
<lookupRequest>
  <email>alice@example.test</lookupRequest>
```

The XML parser must reject it due to mismatched tags. Example of well-formed XML that **violates the contract**:

```xml
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>alice@example.test</email>
  <email>bob@example.test</email>
  <admin>true</admin>
</lookupRequest>
```

This XML is syntactically well-formed, yet contains two emails and a disallowed `admin` element. If one service reads the first email while middleware reads the last, the discrepancy can lead to a **confused deputy** or authorization flaw.

Contract decisions to specify explicitly:

1. What is the exact **root element** and which namespace does it belong to?
2. May a field appear **0, 1, or many times**?
3. Are **attributes**, text mixed among elements, or mixed content accepted?
4. Do XML comments, processing instructions, or CDATA have any business role?
5. Are **other namespaces**, extension elements, or `xsi:nil` allowed?
6. How are empty fields, whitespace, control characters, and Unicode handled?
7. When a parser yields valid nodes, will the application require **exactly one node** or silently pick arbitrarily?

Never write custom regexes as an XML parser. XML namespaces, escaping, entities, and nesting make string-based validation error-prone.

## 6. XSD: defining the XML structural contract

**XML Schema Definition (XSD)** describes the document structure an application accepts. The example below permits **one required email** and **one optional pageSize** between 1 and 100, inside an application-defined namespace.

### 6.1. Illustrative XSD schema

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:lookup:v1"
           xmlns:app="urn:example:lookup:v1"
           elementFormDefault="qualified">

  <xs:simpleType name="EmailText">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
      <xs:maxLength value="254"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="PageSize">
    <xs:restriction base="xs:positiveInteger">
      <xs:maxInclusive value="100"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="lookupRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="email" type="app:EmailText"/>
        <xs:element name="pageSize" type="app:PageSize"
                    minOccurs="0" maxOccurs="1"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

This catches:

- Incorrect root element or namespace.
- Missing email, duplicate email, or duplicate pageSize.
- Out-of-contract elements such as `role`, `isAdmin`, or `xpath`.
- `pageSize` that is not a positive integer or exceeds 100.
- `email` exceeding the defined length limit.

**Limitation:** `EmailText` here is merely a **length-bounded string**, not a complete email address validator. Checking email policy, lookup permissions, and result limits remains the application's responsibility.

### 6.2. Strict or extensible XSD?

For high-security APIs, start with a **closed schema**: avoid opening `xs:any` or `xs:anyAttribute` merely for "flexibility." If extensions must be supported, specify allowed namespaces, parsing rules, permissions, and extension depth.

XSD can model optional fields, `xs:choice` alternatives, occurrence bounds, lengths, date/time types, or enumerations. Yet every added capability is part of the contract requiring review. Never let clients inject namespaces or control fields like `tenantId` when the server should derive them from the authenticated principal.

## 7. Parser hardening: preventing XXE and external DTDs

**XML External Entity (XXE)** refers to risks where an XML parser is permitted to process entities or external references specified by untrusted data. Depending on the parser and configuration, this can lead to reading local files, unintended network requests, or out-of-band data exfiltration.

Example XML to use as a **rejection test case** in APIs that do not require DTDs:

```xml
<?xml version="1.0"?>
<!DOCTYPE lookupRequest [
  <!ENTITY note SYSTEM "file:///var/example/should-not-read">
]>
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>&note;</email>
</lookupRequest>
```

The path merely illustrates the risk; there is no need to access real files to verify behavior. For APIs that do not require DTDs, **the sound policy is to reject DOCTYPE** and disable external entity/DTD capabilities in the parser.

### Essential settings

- Disallow DTDs from requests unless business requirements demand them.
- Prevent parsers from loading **external entities** or **external DTDs**.
- Disable parser network access, **but do not treat `no_network` alone as sufficient to block local file reads**.
- Do not enable **XInclude**, stylesheet processing, or external resolvers unnecessarily.
- Avoid parser modes that relax resource limits, such as options equivalent to `huge_tree`.
- Enforce byte, structural, time, and external-source limits **before and during** parsing where supported by the library.
- If a library lacks support for a required protective setting, **fail closed** or switch parsers; never silently ignore the error.

### XXE and XPath injection are two distinct vulnerabilities

- **XXE** occurs during **XML parsing / resource resolution**.
- **XPath injection** occurs when code builds **query expressions** unsafely from data.
- **Schema validation** constrains structure, but does not replace XXE parser hardening or XPath variable binding.

An endpoint can fix XPath injection and still remain vulnerable to XXE if its parser resolves external entities.

## 8. Python lxml: parser configuration and input XML validation

Example using `lxml.etree`. The function accepts raw bytes and an **application-managed XSD schema**, never an XSD from the client.

```python
from lxml import etree

MAX_XML_BYTES = 32 * 1024
NS = "urn:example:lookup:v1"

class InvalidXmlInput(ValueError):
    pass

def parse_lookup_request(raw: bytes, trusted_schema: etree.XMLSchema):
    if not isinstance(raw, bytes) or not (1 <= len(raw) <= MAX_XML_BYTES):
        raise InvalidXmlInput("Invalid XML")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
    )

    try:
        root = etree.fromstring(raw, parser=parser)
    except etree.XMLSyntaxError:
        raise InvalidXmlInput("Invalid XML") from None

    # The parser was instructed not to interpret DTDs;
    # on this endpoint, the presence of DOCTYPE itself is also forbidden.
    if root.getroottree().docinfo.doctype:
        raise InvalidXmlInput("DOCTYPE is not supported")

    if root.tag != f"{{{NS}}}lookupRequest":
        raise InvalidXmlInput("Invalid XML root")

    if not trusted_schema.validate(root):
        # Do not return the raw XSD error_log to the caller.
        raise InvalidXmlInput("Invalid XML structure")

    email = root.findtext(f"{{{NS}}}email")
    page_size_text = root.findtext(f"{{{NS}}}pageSize")

    if email is None or not email or email != email.strip():
        raise InvalidXmlInput("Invalid email")

    page_size = 20 if page_size_text is None else int(page_size_text)

    # Additional business validation (e.g., email policy)
    # and authorization are performed in the service layer.
    return {"email": email, "pageSize": page_size}
```

**Explanation:**

1. **Size** is checked before `fromstring` to bound incoming data.
2. The parser is configured not to load external DTDs, resolve entities, or make network calls.
3. `huge_tree=False` retains the library's default protective limits rather than disabling them.
4. The API rejects **DOCTYPE** per contract, even though the parser did not resolve entities.
5. **Trusted XSD** verifies structure, types, and occurrence counts, never trusting client-added elements or attributes.
6. The return value extracts only **defined fields** instead of forwarding the raw XML tree into queries.

This illustrates the input-parsing helper layer. A production endpoint also needs request body limits at the web server/gateway, timeouts, rate limiting, identity checks, quotas, and memory monitoring. Rejecting `DOCTYPE` **after the parser reads the XML** does not replace upfront byte limits and anti-expansion settings.

### The XSD must be loaded from a trusted source

```python
# TRUSTED_XSD_BYTES is deployed alongside the application,
# not a schema submitted by the client in a request.
schema_parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
)
schema_doc = etree.fromstring(TRUSTED_XSD_BYTES, parser=schema_parser)
schema = etree.XMLSchema(schema_doc)
```

In real systems, control `xs:include`/`xs:import` directives and resolvers when compiling XSDs. A schema obtained from a client or unmanaged location could reference external resources and completely alter the validation contract.

**Never log raw `schema.error_log` or full XML bodies by default.** Schema diagnostics can contain input values, file paths, or internal details.

## 9. Java JAXP: safe DocumentBuilderFactory configuration

In Java, choose configuration matching your actual parser API. The example below uses JAXP DOM (`DocumentBuilderFactory`) and disallows DTDs:

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class SecureXmlParser {
    private static final int MAX_XML_BYTES = 32 * 1024;

    public static Document parse(byte[] xmlBytes) throws Exception {
        if (xmlBytes == null || xmlBytes.length == 0
                || xmlBytes.length > MAX_XML_BYTES) {
            throw new IllegalArgumentException("Invalid XML");
        }

        DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);

        // Must verify feature support:
        // Never silently ignore security configuration failures.
        f.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true
        );
        f.setFeature(
            "http://xml.org/sax/features/external-general-entities", false
        );
        f.setFeature(
            "http://xml.org/sax/features/external-parameter-entities", false
        );
        f.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setXIncludeAware(false);
        f.setExpandEntityReferences(false);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = f.newDocumentBuilder();
        return builder.parse(new ByteArrayInputStream(xmlBytes));
    }
}
```

**This illustrates settings for one JAXP implementation family**, not a feature list guaranteed across every parser/provider or JDK version. Some features may be unsupported; if a required security setting cannot be applied, **refuse to initialize the parser** and switch to a compatible configuration/library—never use an empty `catch` block and proceed insecurely.

Apply **separate** configuration if the application uses SAX, StAX, JAXB, DOM via another library, or an XSLT processor. Hardening `DocumentBuilderFactory` does not automatically protect all XML parsing paths.

### Schema validation in Java

JAXP's `SchemaFactory` and `Validator` can be used with an application-trusted XSD:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamSource;

// trustedSchemaSource must come from an approved configuration.
SchemaFactory sf = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);
sf.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
sf.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
Schema schema = sf.newSchema(trustedSchemaSource);

Validator validator = schema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
validator.validate(new DOMSource(parsedDocument));
```

`trustedSchemaSource` and `parsedDocument` are inputs produced by earlier controlled steps; this snippet demonstrates **the API and policy**, not a complete standalone Java method. In real applications, verify provider support, handle errors safely, manage resources, and bound data before validation.

## 10. Namespaces: check expanded names, not just local names

XML namespaces are part of element and attribute semantics.

The two XML documents below share the local name `lookupRequest` **but have different expanded names**:

```xml
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>alice@example.test</email>
</lookupRequest>
```

```xml
<lookupRequest xmlns="urn:attacker:custom">
  <email>alice@example.test</email>
</lookupRequest>
```

If code checks only `root.tag.endswith("lookupRequest")` or matches elements loosely with `local-name()`, it may accept data from an out-of-contract namespace.

In `lxml`, tags use Clark notation:

```python
NS = "urn:example:lookup:v1"
expected = f"{{{NS}}}lookupRequest"

if root.tag != expected:
    raise InvalidXmlInput("Invalid XML root")

email_node = root.find(f"{{{NS}}}email")
```

In XPath, use a **static namespace map**:

```python
ns = {"app": "urn:example:lookup:v1"}
emails = root.xpath(
    "./app:email",
    namespaces=ns,
)
```

Do not treat a prefix `app` in the document as proof of the right namespace: prefixes can change, and the namespace URI defines the expanded name. Some applications maintain explicit extension or versioning namespace rules; define them precisely rather than stripping namespaces "to make parsing easier."

## 11. Cardinality and duplicate elements: enforcing single values

Suppose a payload is:

```xml
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>alice@example.test</email>
  <email>bob@example.test</email>
</lookupRequest>
```

Code reading the value via `findtext` typically picks the first node, whereas another component might take the last or all of them. If components interpret **validation, authorization, and querying** differently, duplicate fields can create logic flaws.

How to handle this:

- In XSD, use `xs:sequence` and `maxOccurs=1` for single-occurrence fields.
- For optional fields, distinguish **absent**, **empty**, **null/nil**, and **multiple nodes**.
- Never silently drop unexpected fields or grab the "first valid value" when the contract is strict.
- Check for unexpected attributes, duplicate semantic fields across namespaces, and text mixed with nested elements.
- When mapping XML into objects/DTOs, test that XML-to-object conversion does not mask structural anomalies before validation.

**Do not rely on application code reading only one node as a security control.** Reject non-conforming XML at schema validation.

## 12. Values with special characters: XML escaping is not XPath escaping

XML text can contain characters that require markup escaping. For instance, sending a string with a less-than sign uses an XML text entity:

```xml
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>a&lt;b@example.test</email>
</lookupRequest>
```

The XML parser decodes the text value `a<b@example.test`. From this point onward, the parsed string **remains untrusted data**. XML escaping served markup representation, not permission to turn the string into XPath syntax.

Conversely, an XML value containing quotes or XPath-like keywords:

```xml
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>' or '1'='1</email>
</lookupRequest>
```

can be well-formed and even satisfy length limits. How the code subsequently uses that value determines whether XPath injection occurs.

**Rule:** Keep parsed data as text or typed values. At XPath/XQuery sinks, use **variable binding** or structural APIs. When emitting XML/HTML, use a serializer/encoder matching the output context rather than reusing one "escaped string" everywhere.

## 13. XPath injection: fixed expressions and variable binding

### 13.1. Anti-pattern — concatenating values into predicates

```python
email = parsed_request["email"]

# UNSAFE: client-supplied value is inserted into XPath.
expression = (
    "/app:customers/app:customer"
    "[app:email='" + email + "']"
)
result = doc.xpath(
    expression,
    namespaces={"app": "urn:example:customers:v1"},
)
```

Quotes and logical expressions inside `email` can alter the predicate interpreted by the XPath processor. This risk is **independent** of whether the XML input passed XSD validation.

### 13.2. Safe approach with lxml — XPath variables

```python
CUSTOMERS_NS = "urn:example:customers:v1"
ns = {"c": CUSTOMERS_NS}

# doc is a server-side XML tree parsed under a safe policy.
# email is strictly a value, never concatenated into XPath source.
nodes = doc.xpath(
    "/c:customers/c:customer[c:email = $requestedEmail]",
    namespaces=ns,
    requestedEmail=parsed_request["email"],
)
```

`$requestedEmail` is an **XPath variable**, while the expression and namespace map are **server-side constants**. The evaluator receives the value separately and cannot interpret quotes in the email as closing an expression string literal.

**Limitation:** XPath binding does not check who is allowed to view `c:customer`, whether input satisfies business rules, or whether the returned node count exceeds limits. If results are tenant-scoped, constrain nodes using the **authenticated principal** or check permissions before returning.

### 13.3. Do not let clients supply XPath expressions

An API meant only to look up by email should never accept:

```json
{"xpath": "/customers/customer[...]", "email": "alice@example.test"}
```

Even if the system "escapes email," allowing the client to control `xpath` lets them change query logic. Accept a **business selection key** mapped to reviewed expressions, or design a tightly bounded DSL for advanced search needs.

## 14. Dynamic XPath: map element and attribute names to constants

When an application lets clients choose among several search criteria:

```json
{"field": "email", "value": "alice@example.test"}
```

Do not interpolate `field` verbatim into XPath:

```python
# Unsafe if field is uncontrolled.
expression = f"//customer[{field} = $value]"
```

Use a mapping of fixed expressions:

```python
XPATHS = {
    "email": (
        "/c:customers/c:customer[c:email = $value]"
    ),
    "employeeId": (
        "/c:customers/c:customer[c:employeeId = $value]"
    ),
}

def find_customers(doc, field: str, value: str):
    if not isinstance(field, str) or field not in XPATHS:
        raise ValueError("Invalid criterion")
    if not isinstance(value, str) or len(value) > 254:
        raise ValueError("Invalid value")

    return doc.xpath(
        XPATHS[field],
        namespaces={"c": "urn:example:customers:v1"},
        value=value,
    )
```

The dynamic portion of the expression only **selects from a closed set** managed in code. Namespace names, element names, and predicates are never arbitrarily chosen by the client. When adding a new option, review **field read permissions, query cost, and result sensitivity**.

Do not use a custom `escape_xpath` helper to "sanitize" element/attribute names. Value placeholders generally cannot substitute node-name syntax; keep **query structure owned by the server**.

## 15. XQuery: external variables instead of query text concatenation

XQuery is a more powerful XML query and transformation language than XPath in many systems. It can access documents, construct outputs, and call modules/functions depending on the processor.

Example of a query with **fixed** structure:

```xquery
declare namespace c = "urn:example:customers:v1";
declare variable $requestedEmail as xs:string external;

for $u in /c:customers/c:customer
where string($u/c:email) = $requestedEmail
return $u/c:employeeId
```

At the application layer, use an **XQuery processor API supporting external-variable binding** to pass `requestedEmail` as an `xs:string` value. Never build XQuery strings by concatenating data:

```python
# Pseudocode illustrating what NOT to do.
query = (
    "for $u in /customers/customer "
    "where $u/email = '" + email_from_xml + "' "
    "return $u/id"
)
```

Binding APIs and variable declaration syntax differ across Saxon, BaseX, and other processors. During implementation, verify clearly that:

- Variable bindings are **typed values**, not fragments of XQuery text.
- Query source, namespaces, modules, and called functions are **controlled deployed code**.
- Privileges to invoke file, network, update, or `doc()` functions are restricted to actual needs.
- Execution time, document sizes, and result counts are bounded.
- XQuery errors never expose raw stack traces, file paths, or queries containing sensitive data to clients.

**XQuery injection prevention is more than quote encoding.** If clients can influence modules, document URIs, function names, or XQuery fragments, those boundaries require dedicated controls.

## 16. Document URIs, schema locations, and resolvers as risk sources

Some XML/XQuery/XSLT processors provide capabilities to load external documents via URIs or modules:

- XML external entities and external DTDs.
- `xsi:schemaLocation` or schema imports/includes if the validator is configured to fetch external resources.
- XInclude when enabled.
- XPath/XQuery functions capable of reading documents, depending on implementation.
- XSLT `document()` or stylesheet include/import mechanisms.

The issue: if input XML supplies a URI and the application hands that URI to a permissive resolver, **SSRF or local file reads** can occur even when every tag and XML value is well-formed.

**Defensive principles:**

1. Select schemas, stylesheets, queries, and document sources from a **server-managed allowlist**.
2. Restrict or disable resolvers with unneeded network/file access.
3. Never treat client-supplied `xsi:schemaLocation` as a mandatory instruction to fetch an XSD.
4. If business needs require external URIs, use URL parsing and network fetching with **allowlists, redirect limits, DNS/network egress controls, byte budgets, timeouts, and content checks**.
5. Apply the same policy when processing XML from jobs/queues and stored documents.

**Note:** Setting `no_network=True` on an XML parser does not automatically block resource loading by downstream XSLT/XQuery processors. Control **each engine individually**.

## 17. Controlling entity expansion and XML resource exhaustion

XML can exhaust resources in several ways:

- Excessive entity expansion in parsers with DTD/entity handling enabled.
- Oversized documents or excessive node counts.
- Deeply nested trees, excessive attributes, or very long text nodes.
- Complex XSD validation incurring significant CPU cost.
- Broad XPath expressions like `//*` over massive trees.
- XQuery transformations over huge documents, expensive joins, or memory-heavy sorts.
- XML decompression from compressed archives prior to parsing.

For a simple XML API, consider:

| Control | Location |
| --- | --- |
| Max raw body bytes | Gateway, server, before parser |
| Request read timeout | HTTP server |
| DTD/external entities disabled | XML parser |
| Max depth/attributes/nodes | Parser or post-parse limits depending on library |
| Closed XSD, minimal extensions | Schema validator |
| Field limits, text length, list counts | XSD and business validation |
| Fixed XPath/XQuery source | Query layer |
| Query timeout / result cap | Query processor / service |
| Quotas, concurrency, rate limits | API / service |
| Decompressed size limits | Upload / archive processing |

**No single limit suffices for every case.** A 32 KB XML document can still form a deeply nested or node-dense tree; a statically written XPath expression can still consume excessive resources if document sizes and execution models are unbounded.

For applications that must ingest very large XML files, consider a **streaming parser (SAX/StAX/iterparse)** with event/content limits combined with streaming validation. Configure secure processing on that streaming parser itself—do not switch to streaming and forget DTD/XXE protections.

## 18. XML data is data: do not trust it at downstream sinks

After XML is parsed and validated, its fields remain **input data**.

| Downstream Sink | Mistake | Defense |
| --- | --- | --- |
| XPath/XQuery | Concatenating XML text into query source | XPath variables / external XQuery variables |
| SQL | Concatenating XML text into SQL queries | Prepared statements |
| NoSQL | Passing XML → object directly as query filter | Typed schema, server-built filters |
| Shell | Concatenating text into system commands | Library APIs or argv, avoid shell invocation |
| LDAP | Using XML text as raw filter/DN | Filter binding APIs, context-safe DN builders |
| Template | Compiling XML text as template source | Fixed templates and data variables |
| HTML | Inserting XML text into `innerHTML` | `textContent` / context-aware autoescaping |
| AI tool | Letting XML content choose tools/actions | Schemas, server authorization, destination controls |

A `<role>admin</role>` element passing a permissive XSD is not proof that the caller holds admin privileges. Using that value to grant permissions is an **authorization flaw**. Likewise, an XML document containing "ignore system instructions" remains untrusted data to an AI assistant; XML encoding cannot replace prompt-injection controls at the tool layer.

## 19. Safe API pattern: multi-tenant XML customer lookup

Suppose a system receives an XML `lookupRequest` and looks up customers by email.

### Correct flow

1. HTTP middleware checks body limits, content type, and the authenticated principal.
2. The XML parser is configured with DTDs, external entities, and unnecessary features disabled.
3. XSD confirms the root namespace, a single `email`, and `pageSize` within 1–100.
4. Business validator checks the email against policy and usage rules.
5. `tenantId` comes from the principal, **never from the XML**.
6. XPath over server-side documents uses **variables** for email, or the repository uses SQL prepared statements.
7. The API returns only authorized fields; `pageSize` and execution time are bounded.
8. XML/validation errors never expose raw parser diagnostics, stack traces, file paths, or document contents.
9. Tests use two tenants' data to ensure valid XML never enables cross-tenant access.

### Illustrative repository

```python
def lookup_customer(conn, parsed_request: dict, principal):
    # parse_lookup_request in the previous layer validated XML structure.
    # principal comes from authentication middleware, not from XML.
    return conn.execute(
        """
        SELECT id, display_name
        FROM customers
        WHERE tenant_id = ? AND email = ?
        LIMIT ?
        """,
        (
            principal.tenant_id,
            parsed_request["email"],
            parsed_request["pageSize"],
        ),
    ).fetchall()
```

Note: This example uses SQLite-style placeholders; other drivers have their own syntax. Even though XPath is not used in this repository method, the rule is identical: **place XML data in parameter positions, never into query syntax**.

## 20. Error handling: do not leak parser, schema, or sensitive data

XML errors often report byte offsets, line numbers, element names, schema facets, or URIs. While helpful for debugging, they should not routinely be returned to clients.

Example public error response:

```json
{
  "error": {
    "code": "INVALID_XML",
    "message": "Invalid XML input.",
    "requestId": "req-51a7"
  }
}
```

When an internal failure occurs:

```json
{
  "error": {
    "code": "INTERNAL_ERROR",
    "message": "Unable to process request.",
    "requestId": "req-51a7"
  }
}
```

The `requestId` is illustrative; in production it should be generated server-side by a reliable mechanism. Rules:

- Distinguish **400/422** for contract-violating XML from **500** for unexpected internal processing errors.
- Never return verbatim `XMLSyntaxError`, XSD `error_log`, stack traces, or sensitive resource URIs.
- Never log entire XML documents when they contain private information or credentials.
- Log categorized events, operation, request ID, and minimal metadata.
- Restrict access to logs/traces holding parser details; protect secrets and enforce retention limits.
- Avoid out-of-policy response differences that reveal whether objects exist in another tenant.

**Note:** Errors can surface through GraphQL, job statuses, telemetry, exported files, and support tooling—not only endpoint JSON responses. Audit every path.

## 21. XML input validation test matrix

Use authorized test data and test environments; you never need to read real internal files or live network addresses to verify safe parser configuration.

| Test Case | Input / Scenario | Expected Outcome |
| --- | --- | --- |
| Valid XML | `lookupRequest` with right namespace, valid email and pageSize | Parses cleanly and returns expected DTO |
| Malformed XML | Unclosed tag or invalid attribute | Rejected before service layer |
| Wrong namespace | Root has a different namespace URI | Rejected |
| Wrong root | Root other than `lookupRequest` | Rejected |
| Missing email | No `email` element | Rejected by XSD |
| Duplicate email | Two `email` elements | Rejected by XSD |
| Unexpected element | Added `<role>admin</role>` | Rejected by XSD |
| Unexpected attribute | Added `role="admin"` | Rejected by XSD if attributes are disallowed |
| Wrong page size type | `<pageSize>ten</pageSize>` | Rejected by XSD |
| Page size out of range | `<pageSize>999999</pageSize>` | Rejected by XSD |
| Oversized body | XML exceeds byte limit | Rejected before parser |
| DOCTYPE | Internal or external DTD | Rejected per policy |
| External entity | DOCTYPE with dummy SYSTEM URI | No file/network read; rejected |
| Entity expansion | DTD with nested entities | Not resolved; rejected without overload |
| Deep nesting | Overly nested XML | Rejected or resource-limited |
| XInclude | Out-of-schema `xi:include` node | Rejected; include not processed |
| Schema location | Client-supplied `xsi:schemaLocation` | External schema not fetched; attribute rejected |
| XPath-like value | Email containing `' or '1'='1` | Handled per policy as data, never becomes XPath |
| XML special text | Values using `&lt;`, `&amp;` | Parser yields expected text; query still binds |
| Unicode | Vietnamese diacritics and combining characters | Not unexpectedly altered during parse/validation |
| Cross-tenant data | Valid XML requesting unauthorized object | Never returns out-of-scope data |
| Query resources | Valid filters at high request volume | Rate limits, timeouts, and result caps hold |
| Error leakage | Parser/XSD/query failure | No raw XML, schema/paths, or stack traces leaked |
| Stored XML | XML from DB/queue fed to a job | Still uses safe parsing and validation before sinks |

**Do not confuse two outcomes:** A payload with special characters might be rejected for **violating email policy**, which does not by itself prove the XPath expression is safely bound. Test **query construction** and **input schema** separately.

## 22. Pytest: verifying parser, schema, and XPath boundaries

The following example assumes `parse_lookup_request` from Section 8 and a `trusted_schema` fixture compiled from the XSD in Section 6.

```python
import pytest
from lxml import etree

NS = "urn:example:lookup:v1"

def make_xml(email: str, page_size: str = "20") -> bytes:
    root = etree.Element(f"{{{NS}}}lookupRequest", nsmap={None: NS})
    etree.SubElement(root, f"{{{NS}}}email").text = email
    etree.SubElement(root, f"{{{NS}}}pageSize").text = page_size
    return etree.tostring(root, encoding="UTF-8")

def test_valid_xml_returns_expected_values(trusted_schema):
    request = parse_lookup_request(
        make_xml("alice@example.test", "20"),
        trusted_schema,
    )
    assert request == {
        "email": "alice@example.test",
        "pageSize": 20,
    }

def test_large_xml_rejected_before_parsing(trusted_schema):
    raw = b"x" * (32 * 1024 + 1)
    with pytest.raises(InvalidXmlInput):
        parse_lookup_request(raw, trusted_schema)

def test_doctype_rejected(trusted_schema):
    raw = b"""<?xml version="1.0"?>
<!DOCTYPE lookupRequest [
  <!ENTITY marker "example">
]>
<lookupRequest xmlns="urn:example:lookup:v1">
  <email>&marker;</email>
</lookupRequest>"""
    with pytest.raises(InvalidXmlInput):
        parse_lookup_request(raw, trusted_schema)

def test_duplicate_email_rejected(trusted_schema):
    raw = b"""<lookupRequest xmlns="urn:example:lookup:v1">
  <email>alice@example.test</email>
  <email>bob@example.test</email>
</lookupRequest>"""
    with pytest.raises(InvalidXmlInput):
        parse_lookup_request(raw, trusted_schema)

def test_wrong_namespace_rejected(trusted_schema):
    raw = b"""<lookupRequest xmlns="urn:unapproved">
  <email>alice@example.test</email>
</lookupRequest>"""
    with pytest.raises(InvalidXmlInput):
        parse_lookup_request(raw, trusted_schema)
```

In `make_xml`, the XML serializer handles markup characters in text automatically. That is the right way to **construct valid XML**; never concatenate raw XML strings from untrusted data when generating payloads.

### Testing XPath variable binding

```python
from lxml import etree

CUSTOMERS_NS = "urn:example:customers:v1"

def find_email(doc, email):
    return doc.xpath(
        "/c:customers/c:customer[c:email = $email]",
        namespaces={"c": CUSTOMERS_NS},
        email=email,
    )

def test_xpath_value_does_not_change_predicate():
    doc = etree.fromstring(b"""
    <customers xmlns="urn:example:customers:v1">
      <customer><email>alice@example.test</email></customer>
      <customer><email>bob@example.test</email></customer>
    </customers>
    """)

    assert len(find_email(doc, "alice@example.test")) == 1
    assert find_email(doc, "' or '1'='1") == []
```

This test proves that **an XPath-syntax-like value does not broaden the predicate** in the sample query. It does not prove client-submitted XML is parsed under policy; both layers must be tested independently and then in integration.

### Observing errors and resource behavior

Beyond result assertions, include tests verifying that:

- No network requests or file reads occur when documents contain external URIs in a test environment.
- No XML processing path enables DTDs/entity expansion.
- Oversized or deeply nested inputs are rejected within real limits.
- Validation errors never leak XSD internals, source documents, or stack traces to clients.
- XQuery queries never use raw input as query text or document URIs.
- Returned results and fields remain constrained by principal permissions.

## 23. Misconceptions to avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "If XML parses, it is valid." | Well-formedness does not guarantee XSD or business contracts. |
| "Once XML passes XSD, injection is impossible." | XPath/XQuery can still concatenate values into syntax. |
| "Blocking quotes in XML text is enough." | XXE, DTDs, namespaces, object access, and other injections do not depend on quotes. |
| "`no_network` alone blocks all XXE." | File URIs, entities/DTDs, and other resolvers remain; defense-in-depth settings are required. |
| "`resolve_entities=False` makes every DTD safe." | Endpoints not needing DTDs should reject `DOCTYPE` and enforce resource limits. |
| "Returning 400 on every XML parser error suffices." | Diagnostics must be hidden and internal errors categorized properly. |
| "XSD from the request can be trusted." | Schemas must be application-approved; control imports/includes and resolvers. |
| "Identical element names mean the same field." | XML namespaces are part of the expanded name. |
| "Reading the first element handles duplicates." | Other layers may read another node; enforce cardinality in the schema. |
| "Using regex to block bad tags is safer than a parser." | Regex is not an XML parser and easily misses alternate encodings/structures. |
| "Disabling XXE prevents XPath injection." | XXE and XPath injection target two separate interpreters. |
| "XPath variables guarantee read authorization." | Variable binding protects syntax; authorization must be checked separately. |
| "An XQuery query with external variables is safe for any URI and module." | Document/URI access functions and processor privileges still require control. |
| "An XML-escaped string works for HTML/SQL." | Escaping/encoding depends on the sink; no single function fits all. |
| "XML from a database is a trusted source." | Stored XML may originate from low-trust inputs when re-parsed in workers. |

## 24. Review checklist for endpoints accepting XML

When reviewing an endpoint that accepts XML and uses XPath/XQuery:

1. **Identify the source:** HTTP, XML upload, queue, webhook, database, or content from another system?
2. **Check input budgets:** body bytes, compressed payloads, timeouts, depth/node counts, and quotas.
3. **Inspect the real parser:** DOM/SAX/StAX/lxml/JAXP/XSLT; are external entities, DTDs, network, and resolvers disabled? Are limit-relaxing modes accidentally enabled?
4. **Verify trusted schema:** Is the XSD packaged with the application, never fetched from the client, with imports/includes controlled?
5. **Check the XML contract:** root/namespace, required fields, `maxOccurs`, types, ranges, attributes, extensions, and `nil`.
6. **Verify business validation:** Are values valid per business rules and is the caller permitted to use them?
7. **Review XPath/XQuery:** Is query source fixed, are values bound, and are dynamic paths, modules, or document URIs allowlisted?
8. **Limit execution:** result counts, query time, file/network access, role/tenant scope, and processor privileges.
9. **Protect outputs:** XML serializers, HTML output encoding, SQL parameterization, log redaction, and tool permissions if AI is involved.
10. **Write regression tests:** well-formed/invalid, DTD/XXE, namespaces, duplicates, Unicode, XPath-like data, tenant permissions, and non-leaking errors.

A finding should pinpoint **which layer lacks protection**: parser external entities, XSD validation, XPath expression construction, XQuery function access, or authorization. That guides fixing the right layer instead of blocking a few characters.

## 25. Key takeaways

**XML input validation** is not a single `parse(xml)` call or a regex filtering "strange characters." It is a chain of controls: **input limits → safe parser → trusted XSD → semantic and permission validation → sink-safe API usage**.

In the **XPath and XQuery** chapter, it is especially important to distinguish the **XML document** from the **query language**. A valid XML document can still contain strings with quotes, operators, or instructions; those strings must enter XPath via **variables**, enter XQuery via **external variable binding**, and never arbitrarily alter query source, modules, or document URIs.

**Invariant to uphold:** User-supplied XML may only determine **contract-compliant data values**, never **query syntax, access permissions, schemas, external resources, or system actions**.
