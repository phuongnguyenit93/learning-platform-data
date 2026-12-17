# XML external entity and insecure XML processing

XML remains widespread in modern systems: SOAP, B2B exchanges, office documents, SVG, SAML, configurations, RSS/Atom feeds, and import/export files. An API accepting XML may look simple, yet can allow the application to read unintended resources if **the XML parser permits DTDs, external entities, or auxiliary resource loading** without trust boundaries.

**XML External Entity (XXE)** refers to risks arising when an XML processor resolves **external entity references** inside untrusted documents. Consequences can include **unauthorized file reads**, **server-side requests to out-of-policy destinations (SSRF)**, **out-of-band data exposure**, or **resource exhaustion**. Beyond XXE, XML processing carries distinct hazards such as **entity expansion**, **XInclude**, **XSLT external documents**, **schema imports**, **XPath injection**, **input file permissions**, and memory/CPU bounds.

This lesson belongs to the **Input Validation Testing** chapter of the **DEVSECOPS_SAST_DAST** module. The module aims to distinguish **SAST** (static source code analysis) from **DAST** (testing running applications), choose detection techniques, read and verify findings, reduce false positives, and integrate **Semgrep**, **CodeQL**, and **OWASP ZAP** into CI/CD. Here the focus is **identifying unsafe XML parsers, designing controlled verification tests, and configuring defenses at the right layer**.

**Learning objectives:**

- Explain XML entities, DTDs, external identifiers, internal/external entities, and how they relate to XXE.
- Identify **source → XML-processing sink** flows, even when parsers sit behind frameworks or file-handling libraries.
- Distinguish **XXE, entity expansion DoS, XPath injection, XSLT/XInclude external resource access**, and unrelated risks.
- Design safe test cases for **DOCTYPE rejection**, external resource blocking, parse errors, size limits, and async flows.
- Securely configure common Java APIs: **DocumentBuilderFactory, SAXParserFactory, XMLInputFactory, TransformerFactory, SchemaFactory, Validator**, and **Unmarshaller**.
- Understand **CodeQL java/xxe** findings and ZAP **XML External Entity Attack (90023)**, including OAST and coverage limits.
- Combine SAST, unit/integration tests, and DAST in CI/CD, classifying false positives, false negatives, and coverage gaps.

> **Safety scope:** all XML testing in this lesson uses synthetic files/strings, isolated staging endpoints, and an HTTP stub controlled by the testing team. Never query secret files, real metadata endpoints, unauthorized internal networks, or out-of-scope Internet services. XML examples with external references are strictly for egress-blocked test fixtures.

## 1. What does an XML parser process?

XML is a structured format of elements and attributes. Example order submitted to an API:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<order>
  <id>order-test-001</id>
  <customerId>customer-test-A</customerId>
  <quantity>2</quantity>
</order>
~~~

If the application only needs **id**, **customerId**, and **quantity**, it has no reason to let the XML parser contact the Internet or open files beyond the received payload. This should be the **default threat model**: incoming XML is data and must not be granted resource-loading privileges.

### 1.1. DOCTYPE declarations and DTDs

XML can contain a **Document Type Declaration (DOCTYPE)** referencing a **Document Type Definition (DTD)** or defining entities. In older systems, DTDs describe document structure and entities support content reuse.

~~~xml
<?xml version="1.0"?>
<!DOCTYPE order [
  <!ENTITY displayLabel "SAFE_TEST_LABEL">
]>
<order>
  <label>&displayLabel;</label>
</order>
~~~

This is an **internal entity**: **SAFE_TEST_LABEL** is defined inline within the document. It illustrates entity substitution, yet is **not an external entity** and does not prove XXE by itself.

XML can also use external identifiers:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE order [
  <!ENTITY displayLabel SYSTEM "https://xml-stub.test/fixture/label.txt">
]>
<order>
  <label>&displayLabel;</label>
</order>
~~~

The address **xml-stub.test** represents an illustrative HTTP stub inside a test sandbox. If the parser actually dereferences this entity, an outbound request can originate **from the app server** to the stub. This behavior must be blocked when the app has no business need to fetch external entities.

**Never send samples containing external references to systems or endpoints unapproved for active testing.** Ideally, tests confirm DOCTYPE is rejected **before any connection is attempted**.

### 1.2. Entity types to distinguish

| Concept | Function | Impact when processing untrusted data |
|---|---|---|
| **Predefined entity** | **&amp;**, **&lt;**, **&gt;**, **&quot;**, **&apos;** | Needed for normal character representation; not XXE |
| **Internal general entity** | Value defined inside internal DTD | Can cause **entity expansion DoS** if unbounded |
| **External general entity** | Value fetched via a system identifier | Can cause unintended file opens or network requests |
| **External parameter entity** | Entity used within DTD structure, potentially pointing externally | Can be processed while parsing the DTD, before the main body |
| **External DTD** | DTD loaded via URL/file | Can trigger network/file access even if body references no general entity |
| **XInclude** | Content inclusion via include elements | Can fetch resources **independently** of DTD processing |
| **XSLT import/include/document** | Loads stylesheets or auxiliary docs during transformation | Needs separate Transformer/URIResolver policy |
| **XSD include/import** | Loads schemas/auxiliary resources during validation | Needs SchemaFactory/Validator configuration |

**Merely "disabling external general entities" is insufficient** if the parser still fetches external parameter entities, DTDs, or network schemas/stylesheets. Defenses must cover **every stage that processes XML**.

## 2. How XXE differs from neighboring XML bugs

### 2.1. XXE: external dereferencing

XXE involves **external resources** fetched by a parser from untrusted XML input. A risky situation typically has:

1. An XML source influenced by a caller or external system.
2. A parser or XML pipeline component allowing external entities/external DTDs.
3. The parser reading the external reference during processing.
4. Access targets/returned values producing impact beyond the XML sender's permissions.

External data may enter the DOM, attribute values, or transformation output, or appear only via an outbound request observable through an **HTTP stub/egress log**.

### 2.2. Entity expansion DoS: requires no network access

Some XML documents nest internal entities so character expansion grows exponentially. The problem here is **CPU, memory, and entity-expansion limits**, even when the parser fetches zero URLs. Thus:

- Reject DTDs when business logic does not need them.
- Configure XML size, entity count, depth, expansion count, and processing time limits per parser/provider.
- Never treat network blocking alone as sufficient against **XML Entity Expansion (XEE)**.

This lesson does not construct resource-amplification payloads. Verify limits in CI using small bounded fixtures with time and memory caps.

### 2.3. XPath injection: query syntax, not entity resolution

Suppose an application concatenates untrusted data into an XPath expression:

~~~java
String query = "//account[name='" + userName + "']";
String result = xpath.evaluate(query, document);
~~~

Here the risk is **data altering XPath expression syntax**. It **differs from XXE**, even though both use XML libraries. Review how XPath queries are constructed, use variables/parameters or context-safe selector mapping; locking down DTDs does not fix XPath injection.

### 2.4. XML schema validation is not "XXE protection"

XML may be **XSD-valid**, yet the parser or validator may still fetch out-of-policy external DTDs/schemas. Conversely, an XSD-invalid document might be rejected only after some processing occurs. Distinguish:

- **Schema validation:** structure, types, and data constraints.
- **External resource controls:** whether the parser may read files, URLs, or external DTDs/schemas/stylesheets.
- **Business validation:** whether values satisfy business rules and authorization.

**`@Valid`** in Java/Spring does not securely configure **`DocumentBuilderFactory`** or **`XMLInputFactory`** by default.

## 3. XML input surfaces in real applications

| Source | Example | Where might the parser live? |
|---|---|---|
| Direct API | POST **Content-Type: application/xml** | Controller, message converter, XML library |
| SOAP | SOAP Envelope carrying XML data | SOAP runtime before service method executes |
| File upload | XML, SVG, sitemap, RSS, Atom | Upload processor, importer, image/document library |
| Office files | OOXML (DOCX/XLSX/PPTX) or XML-packaged formats | Third-party parser library |
| SAML | XML assertions, metadata | Identity middleware or SAML library |
| Background jobs | XML from queue, SFTP, or object storage | Worker parser and batch ETL |
| Database/cache | Previously saved XML | Second-order XXE when worker re-reads it |
| XSLT/XSD | Optional stylesheets or schemas | TransformerFactory, SchemaFactory |
| XML-to-JSON bridge | Gateway receiving XML and converting format | API gateway or adapter |
| XML config | Config files loaded at runtime | Framework bootstrap and plugins |

An endpoint may accept **JSON**, yet an underlying library **builds and parses XML** from a field inside it. Hence checking only **Content-Type: application/xml** misses significant attack surface.

### 3.1. When should an issue NOT be called XXE?

- The app only **stores XML as a string** without ever parsing or transforming it with an XML processor.
- A browser loads and parses XML purely client-side with no backend parser involved—requiring a separate client threat model.
- The bug is **XPath injection** with no external entity resolution.
- The parser rejects all DOCTYPEs prior to any resource loading and no secondary XML path exists.
- The response contains **&amp;** or **&lt;**—that is normal XML escaping.

Still, if no parser is visible in the controller, **do not assume XML is unparsed**: frameworks and file-import libraries often parse deeper in the stack.

## 4. Analyzing source → parser → external resource

In SAST, trace the **data path**; in DAST, verify **runtime behavior**.

~~~mermaid
flowchart LR
    A["Source: HTTP/XML upload/queue"] --> B["Parse / converter / wrapper"]
    B --> C{"DTD, entity, include, external access?"}
    C -- "Properly blocked" --> D["Internal XML data only"]
    C -- "Allowed or unclear" --> E["Parser / resolver / transformer"]
    E --> F["External file or network resource"]
    F --> G["File read, SSRF, leak, or side effect"]
    D --> H["Schema + business validation"]
~~~

**Questions when reviewing a finding:**

1. Is the XML actually influenced by users, partners, or untrusted files?
2. Which helpers or message converters does the source pass through?
3. Which parser API is used: **DOM, SAX, StAX, JAXB, JDOM, dom4j, XSLT, XSD**?
4. Is DTD/entity disabling configured **before creating the parser/reader**?
5. Is there a second parser or resolver after a hardened step?
6. Does the parser read from a **bounded InputStream** or receive a **String systemId/URL** and open files/network itself?
7. Do validation, transformation, or include steps afterward trigger another external fetch?
8. Is there runtime evidence showing zero outbound requests or unauthorized file opens?
9. Might the scanner lack source/sink models?
10. Do the runtime JDK, XML provider, and config flags match the released build?

**A taint path does not prove exploitability**, yet it pinpoints where parser configuration and flow conditions must be verified.

## 5. Understanding impacts without testing on live systems

### 5.1. Unauthorized file reading

An XML parser with local resource access can dereference files or resources the caller lacks permission to access directly. When returned in responses or logs, the privilege gap creates exposure.

**Verification method:** use a **harmless fixture file** and parser unit tests inside a sandbox; never attempt to read OS files, secrets, or real credentials.

### 5.2. SSRF via XML parser

When external references fetch over HTTP/HTTPS, requests originate **from the server**. They may reach services unreachable to a test browser.

**Verification method:** use a **tester-controlled HTTP stub** and block egress to all destinations outside the sandbox; check whether the stub receives a request. Never target cloud metadata endpoints or real internal networks.

### 5.3. Blind or out-of-band XXE

An endpoint may process XML without reflecting entity values in the response. Inbound requests/responses then look normal even when the parser made an outbound request. This is why **OAST** (out-of-band application security testing) checks are commonly used in authorized test environments.

**Absence of a callback does not guarantee safety**: egress filtering may block it, the resolver may not speak HTTP, callbacks may be misconfigured, or the code path may not have executed. Inspect code and server/egress logs.

### 5.4. DoS or service degradation

Beyond entity expansion, oversized XML, deep nesting, excessive attributes, complex XSLT, or unbounded schema validation can spike CPU/memory.

In CI, use only **small, bounded files** to verify policies and fail-fast behavior; never send resource-amplifying payloads to staging or production.

## 6. Safe verification environment

Design an XML/XXE test **before sending requests**. At minimum, have:

- **Mock app or isolated staging** with test APIs and zero customer data.
- **HTTP stub** as the sole reachable destination if a misconfigured parser resolves externally.
- **Egress firewall** blocking DNS/IP/ports outside the test network.
- **Valid XML files** plus invalid/DOCTYPE fixtures.
- **Test accounts** authorized for the target endpoint.
- **Parser, outbound HTTP, and API logs** linked via correlation ID.
- **Rate limits, timeouts, memory caps, and rollback/reset** as needed.
- Rules preventing tokens or sensitive contents from being written into reports/HARs.

~~~mermaid
flowchart LR
    T["Unit/DAST test client"] --> A["Test Spring XML endpoint"]
    A --> P{"Parser hardened?"}
    P -- "Yes" --> R["Reject DOCTYPE or parse valid data"]
    P -- "No" --> X["May try loading external resource"]
    X --> S["HTTP stub inside test network"]
    N["Egress policy"] -. "Block all out-of-sandbox targets" .-> A
    S --> E["Log outbound request count"]
    R --> E
~~~

**The HTTP stub exists to observe behavior**, not harvest sensitive data. In a properly hardened setup, **the stub must receive 0 requests** for XML carrying external references.

### 6.1. Do not rely on status codes alone

- Returning **400** may stem from malformed XML, missing headers, or controller validation, not necessarily blocked DTDs.
- Returning **200** does not prove the parser loaded an external entity; entities might simply be ignored.
- Returning **500** does not prove XXE succeeded; it could be a config error or exception.
- **No outbound request in browser proxy** is insufficient because backend requests rarely pass through a client-side ZAP proxy.

**Collect at least two layers of evidence:** response/error **plus** test environment parser/network logs.

## 7. Minimal XML testing matrix

Suppose a test endpoint **POST /api/import/orders** receives untrusted XML, needs only order fields, and **never requires DTDs**.

| Test case | Input | Expectation | Evidence to collect |
|---|---|---|---|
| Basic valid XML | Order fixture without DOCTYPE | Processed per business logic | Status, test record, parse result |
| Unclosed tag | Malformed structure | Controlled rejection | 4xx per contract, no side effects |
| Schema mismatch | Missing quantity or wrong type | Rejected at validation | Invalid order not persisted |
| Small internal DOCTYPE | Harmless internal entity | Reject DOCTYPE | DTD error, no entity substitution |
| External reference to stub | SYSTEM entity pointing to test stub | Rejected before resolution | Stub receives **0 requests** |
| External DTD | DOCTYPE pointing to test stub | Rejected before DTD fetch | Stub receives **0 requests** |
| XInclude | Include element pointing to test stub | Not loaded when XInclude unused | Stub receives **0 requests** |
| Oversized XML | File slightly over configured limit within safe test bounds | Rejected early | No RAM exhaustion; quota enforced |
| Deeply nested XML (small) | Nested tags exceeding app limit | Rejected per policy | Bounded timeout/memory; no crash |
| Alternate Content-Type | JSON/text carrying XML body | Handled per contract, no ambiguous parsing | Verified status and parser path |
| Invalid auth role | Valid XML from unauthorized user | Rejected before side effects | No order created |
| Queue/worker XML | Content from synthetic message | Same parser policy as HTTP | Worker makes no unauthorized outbound calls |

**You never need resource-amplification payloads** or sensitive file reads to verify these baseline defenses.

### 7.1. Baseline request sample

~~~http
POST /api/import/orders HTTP/1.1
Host: xml-api.staging.example.test
Content-Type: application/xml; charset=UTF-8
Authorization: Bearer [TEST_TOKEN]
X-Request-ID: xxe-safe-001

<?xml version="1.0"?>
<order>
  <id>order-test-001</id>
  <quantity>2</quantity>
</order>
~~~

This is a **valid request** to establish the baseline. Accounts and tokens are synthetic; never paste real tokens into examples or reports.

### 7.2. Harmless DOCTYPE test sample

~~~http
POST /api/import/orders HTTP/1.1
Host: xml-api.staging.example.test
Content-Type: application/xml; charset=UTF-8
Authorization: Bearer [TEST_TOKEN]
X-Request-ID: xxe-safe-002

<?xml version="1.0"?>
<!DOCTYPE order [
  <!ENTITY marker "SAFE_FIXTURE_ONLY">
]>
<order>
  <id>&marker;</id>
  <quantity>2</quantity>
</order>
~~~

**For apps that do not need DTDs**, the expectation is that the parser **rejects DOCTYPE**, even for harmless internal entities. This test generates no network traffic, making it ideal as a **first regression test** before considering sandbox external-reference tests.

### 7.3. Sandbox-only external reference check

~~~xml
<?xml version="1.0"?>
<!DOCTYPE order [
  <!ENTITY probe SYSTEM "https://xml-stub.test/fixtures/marker.txt">
]>
<order>
  <id>&probe;</id>
  <quantity>2</quantity>
</order>
~~~

**Never use this sample outside environments where the team owns the HTTP stub, DNS, and egress.** With a properly hardened parser, the document is rejected or external resources disabled **before any request is sent**, leaving the stub at **0**. If the stub receives a request, record **external resource resolution occurred** and inspect data flows to gauge impact—without escalating to sensitive files or other systems.

## 8. Unsafe Java example: parsing input with default settings

The snippet below shows a **pattern needing review**, not a claim that every JDK/provider default shares identical XXE behavior:

~~~java
import java.io.InputStream;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

class XmlImportService {
    Document importOrder(InputStream untrusted) throws Exception {
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        return factory.newDocumentBuilder().parse(untrusted);
    }
}
~~~

The issue is that the code **does not assert that DTDs/external access are forbidden** before processing untrusted XML. Defaults vary by JDK, XML provider, framework, and deployment settings. During review, verify the real parser implementation and policy at every XML processing stage.

**Do not treat format validation in a controller as XXE protection** if underlying code calls a parser permitted to dereference entities.

### 8.1. Why switching `parse(String)` to `parse(InputStream)` is still insufficient

Parser APIs taking a **String** can interpret it as a **system ID/file path/URL** and open the resource themselves; passing an untrusted path to a parser creates a separate risk. Passing an **application-opened, bounded InputStream** controls the primary input source, **yet does not automatically forbid external entities** inside the XML content. Both controls are needed.

## 9. Hardening DOM: DocumentBuilderFactory

In modern Java/JAXP, the **preferred strategy is rejecting DOCTYPE** when the app needs no DTDs. Example using JDK 9+ and the JDK's built-in JAXP processor:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class SafeDomXml {
    private SafeDomXml() {}

    public static Document parse(InputStream untrustedXml) throws Exception {
        // JDK 9+: prefer built-in provider when appropriate for the application.
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newDefaultInstance();

        // Block DTDs before creating DocumentBuilder.
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true
        );

        // Processing limits; do not use alone to block external access.
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        // Disable external access at corresponding stages.
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        factory.setXIncludeAware(false);
        // Controls entity representation in DOM;
        // NOT a primary XXE defense.
        factory.setExpandEntityReferences(false);

        DocumentBuilder builder = factory.newDocumentBuilder();
        return builder.parse(untrustedXml);
    }
}
~~~

**Preconditions for this example:**

- **InputStream** must come from a size-bounded source; the caller manages closing the stream.
- **newDefaultInstance()** requires JDK 9+; on Java 8 or alternate providers, use equivalent APIs and verify features are genuinely supported.
- Never catch **ParserConfigurationException** or `setFeature`/`setAttribute` errors and **continue parsing with an unhardened parser**. If a required security feature is unsupported, the application must **fail closed** or pick another provider.
- **FEATURE_SECURE_PROCESSING** constrains certain processing limits; it **does not replace** external-access attributes.
- **setExpandEntityReferences(false)** governs DOM representation/expansion; it is **not proof the parser avoids fetching external resources**.
- Apply settings before **newDocumentBuilder()**; modifying a factory after building a parser does not retrofit the existing parser.
- If **JAXB, XSLT, schema validation**, or other parsers run downstream, harden each component independently.

### 9.1. Never swallow configuration errors

Anti-pattern:

~~~java
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
} catch (Exception ignored) {
    // Do NOT do this and continue parsing!
}
return factory.newDocumentBuilder().parse(untrustedXml);
~~~

If the parser does not recognize the feature, this code **proceeds with an unverified security policy**. Rule: **if hardening cannot be configured, do not process untrusted XML**.

### 9.2. Enforce size limits before parsing

If a controller reads the entire request body into a byte array before checking **`bytes.length`**, memory has **already been consumed before checking**. Enforce limits across layers:

- Cap `Content-Length`/request body at the reverse proxy/server.
- When streaming directly, wrap with a byte-counting limit **before handing to the parser**.
- Set provider timeouts, entity/attribute/depth limits.
- Bound decompressed size for compressed/archive inputs.
- Configure memory/thread pools, monitoring, and rejection policies when quotas trigger.

Never trust client-sent `Content-Length` as absolute truth; enforce actual read limits at ingestion.

## 10. SAX, StAX, and other parsers

### 10.1. SAXParserFactory / XMLReader

SAX is event-driven. For untrusted XML, disallow DOCTYPE on the factory before creating the reader:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.InputSource;
import org.xml.sax.XMLReader;
import org.xml.sax.helpers.DefaultHandler;

final class SafeSaxXml {
    static void parse(InputStream input, DefaultHandler handler)
            throws Exception {
        SAXParserFactory factory =
                SAXParserFactory.newDefaultInstance();
        factory.setNamespaceAware(true);
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true
        );
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        XMLReader reader = factory.newSAXParser().getXMLReader();
        reader.setContentHandler(handler);
        reader.parse(new InputSource(input));
    }
}
~~~

**Note:** If the app swaps readers or parses via another helper, check the config actually applied to the active reader. When DTDs cannot be disallowed completely, disable **external general entities**, **external parameter entities**, and **external DTD loading** using the proper features, and install a resolver rejecting unapproved external references.

### 10.2. XMLInputFactory (StAX)

StAX streams XML; configure both distinct properties and a fail-closed resolver:

~~~java
import java.io.InputStream;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

final class SafeStaxXml {
    static XMLStreamReader open(InputStream input)
            throws XMLStreamException {
        XMLInputFactory factory = XMLInputFactory.newDefaultFactory();

        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
                false
        );

        factory.setXMLResolver((publicId, systemId, baseURI, namespace) -> {
            throw new XMLStreamException(
                    "External XML references are disabled");
        });

        return factory.createXMLStreamReader(input);
    }
}
~~~

**Key point:** Disabling DTD processing in StAX may ignore DOCTYPE rather than **necessarily throwing an error immediately upon encountering DOCTYPE**. Tests should therefore verify **zero external resource access**, without mandating HTTP 400 across every provider unless the business contract explicitly requires rejection.

StAX **does not apply `FEATURE_SECURE_PROCESSING` in the same way as DOM/SAX**. If DTDs are genuinely required, inspect provider processing limits and exact resolver policies.

### 10.3. Comparing DOM, SAX, and StAX

| API | Processing model | Key protections |
|---|---|---|
| **DOM** | Builds full XML tree in memory | Disallow DOCTYPE, external access, XInclude; bound size |
| **SAX** | Fires events while reading | Disallow DOCTYPE and external entities; proper reader/resolver |
| **StAX** | App pulls stream events | `SUPPORT_DTD=false`, `IS_SUPPORTING_EXTERNAL_ENTITIES=false`, blocking resolver |
| **JAXB Unmarshaller** | Binds XML to Java objects | Feed hardened parser/reader as input; never rely on annotations alone |
| **JDOM/dom4j** | Third-party parser libraries | Inspect corresponding security APIs/providers/versions |
| **Dependency XML parsers** | Hidden in upload, SOAP, SAML, office/XML libs | Audit libraries and actual data paths |

**No single global static setting secures every XML parser across a project.** Each layer and dependency must be verified.

## 11. XSLT, XSD, XInclude, and JAXB: secondary resource-loading paths

Blocking external entities in DOM does not stop `Transformer` or `SchemaFactory` from fetching other resources. A pipeline might be:

~~~text
HTTP XML → DOM parser → schema validation → XSLT transform → JAXB → database
~~~

Each step can have independent external resource policies and limits.

### 11.1. TransformerFactory and XSLT

**XSLT `import`/`include`/`document()`** can fetch external stylesheets or auxiliary documents independently of XML input entities.

When the app uses **server-owned stylesheets**, external loading is unnecessary:

~~~java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.TransformerException;

final class SafeXslt {
    static TransformerFactory createFactory() throws Exception {
        TransformerFactory factory =
                TransformerFactory.newDefaultInstance();

        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

        factory.setURIResolver((href, base) -> {
            throw new TransformerException(
                    "External XSLT resources are disabled");
        });
        return factory;
    }
}
~~~

**Never allow users to upload arbitrary XSLT and execute it as transformation programs** simply because external access is disabled. XSLT has provider-dependent execution features and extension functions; stick to trusted stylesheets, clear policies, and resource limits.

### 11.2. SchemaFactory and Validator

XSD schemas can use **`include`/`import`**; schemas/validators may attempt to fetch auxiliary resources via URL. Ensure:

- Use only **owner-approved schemas**, preferring local artifacts.
- Set **`ACCESS_EXTERNAL_DTD`** and **`ACCESS_EXTERNAL_SCHEMA`** to empty string on **`SchemaFactory`** and, where needed, on **`Validator`**.
- Enable **`FEATURE_SECURE_PROCESSING`** and appropriate provider limits.
- If external references are required by business logic, use an **XML Catalog** or an **`LSResourceResolver` with strict allowlisting**, blocking all other resources.
- Never treat the **`https`** URI scheme as an allowlist for specific hosts/resources.
- Never return **`null`** from a resolver for forbidden references if the API falls back to default network loading.

### 11.3. XInclude

XInclude inserts content at the XML processing stage. Keep **XInclude disabled** when unused. Disabling DTDs **does not block all XInclude paths**, as it is a separate mechanism.

### 11.4. JAXB Unmarshaller

Calling **`Unmarshaller.unmarshal(...)`** may invoke a library-created or provider-selected parser. For untrusted input, pass a **hardened `XMLStreamReader`** or a **`SAXSource` backed by a controlled `XMLReader`** per the JAXB API/implementation. Never label JAXB "safe" just because code never calls `DocumentBuilderFactory` directly.

### 11.5. Initial resource input also requires policy

If an API takes a **`String` `systemId`, URL, or file path** and reads that resource directly, disabling entity resolution **does not forbid opening the initial resource**. Pass a server-opened, allowlisted, bounded stream instead of letting user-selected URLs trigger arbitrary file/network opens.

## 12. Verifying with repeatable unit and integration tests

A good test suite proves **the parser does not resolve external resources**, not merely "no exception thrown." Use two fixture types:

1. Valid XML without DOCTYPE: **must parse successfully**.
2. XML with DOCTYPE/internal entity: **must be rejected** for apps not needing DTDs.

Then, in an authorized sandbox, add an external-reference fixture targeting the HTTP stub to confirm **0 outbound requests**.

### 12.1. Illustrative JUnit 5 test for DOM hardening

Example testing **`SafeDomXml.parse(InputStream)`** from Section 9:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class SafeDomXmlTest {
    private ByteArrayInputStream xml(String value) {
        return new ByteArrayInputStream(
                value.getBytes(StandardCharsets.UTF_8));
    }

    @Test
    void acceptsOrdinaryXml() throws Exception {
        String safe = "<order><id>order-test-001</id></order>";
        assertEquals("order",
                SafeDomXml.parse(xml(safe))
                        .getDocumentElement().getTagName());
    }

    @Test
    void rejectsDoctypeEvenWhenEntityIsHarmless() {
        String withDoctype =
                "<!DOCTYPE order ["
              + "<!ENTITY marker 'SAFE_FIXTURE'>"
              + "]>"
              + "<order><id>&marker;</id></order>";

        assertThrows(Exception.class,
                () -> SafeDomXml.parse(xml(withDoctype)));
    }
}
~~~

**Test limitation:** **`assertThrows(Exception.class)`** demonstrates "the parser rejected the document" without distinguishing the cause. Production tests should assert the **provider's specific exception type/message/diagnostic** to ensure rejection came from forbidden DOCTYPE rather than an accidental error. Use an error handler or wrapper emitting controlled business error codes.

### 12.2. External-reference test using HTTP stub

In a sandbox, use only a host/IP/port owned by the testing team. Scenario:

1. Reset the HTTP stub request counter to **0**.
2. Send an XML fixture with **`SYSTEM`** referencing **`stub/fixture/marker`**.
3. Invoke the XML parser/import endpoint.
4. Verify the parser rejects or refuses to resolve entities per policy.
5. Verify the stub **received zero requests**.
6. Verify egress logs show **zero out-of-policy connections**.
7. Record commit, JDK, XML provider, test ID, and results.

Any case where DOCTYPE is rejected yet a request still hits the stub requires immediate investigation, as the boundary check may sit **after** resource fetching.

### 12.3. Resource limit tests

Never create "billion laughs" or explosive payloads. Use small fixtures safely exceeding application thresholds:

- Byte size a few bytes above the test threshold.
- Element nesting depth above the design limit.
- Element/attribute lists exceeding a small cap.
- Malformed/truncated streams.
- Compressed inputs in sandbox with verified uncompressed-size limits.

The goal is proving **clean rejection, fail-fast behavior, and zero side effects**—never exhausting real resources.

## 13. DAST with OWASP ZAP: what does the XXE scanner do?

ZAP provides the **XML External Entity Attack** rule, **Alert ID 90023**, under **Active Scan Rules**. It probes XML-accepting endpoints for external entity processing. Per ZAP documentation, the rule **depends on the OAST add-on being available and operational**, and you should confirm the callback service can actually receive connections from the test target.

**Important implications:**

- **ZAP Baseline Scan** performs only spidering and passive scanning, so **it does not run active rule 90023**.
- **ZAP Full Scan / active scan** can run the XXE rule when add-ons, policies, and targets match, requiring permission to test XML inputs.
- If the **OAST add-on is unavailable or unconfigured**, the XXE rule may **not execute**.
- If egress policies block the app from reaching callbacks, **callbacks will not arrive** even if the parser is unhardened.
- If endpoints are undiscovered by crawling or lack valid XML bodies, the rule cannot exercise the path.
- **Alert 90023** is a signal requiring triage; do not infer secret files were read or the system was exploited.

### 13.1. Safe ZAP setup for XXE testing

Before permitting XML rule tests:

1. Verify approved **host/path/method** and XML request types.
2. Use **isolated staging** and test identities/roles; never scan production.
3. Ensure crawling/API import/tests hit the exact **XML endpoints**.
4. Prepare **valid baseline XML requests** and data fixtures.
5. Use an **organization-controlled OAST callback/stub** without transmitting sensitive data.
6. Enable the active XXE rule in the scan policy only when approved.
7. Cap request rate, scan duration, concurrency, and replays.
8. Monitor **outbound DNS/HTTP** from the server for evidence outside inbound ZAP traffic.
9. Reject out-of-scope redirects/hosts and block egress to unapproved networks.
10. Save reports with cookies/tokens redacted, correlation IDs, and scanner/OAST status.

**Never open staging egress to the broad Internet** just "to make OAST work." If the environment blocks external callbacks, use an **internal test-network HTTP stub** and self-managed integration tests, then document the ZAP scan limitations.

### 13.2. Interpreting outcomes

| Outcome | Possible meaning | Further checks |
|---|---|---|
| Parser rejects DOCTYPE, stub has 0 requests | Strong evidence for no-DTD rule on this flow | Other parsers/entry points |
| ZAP 90023 receives callback from staging | External resource access occurred on test path | Inspect config and impact; do not probe sensitive data |
| ZAP has no alert yet OAST is broken | **INCOMPLETE** | Fix scan preconditions; never report PASS |
| API returns 400 on XML with DTD | Could be DTD policy or malformed XML | Check logs and unit tests |
| API returns 200 yet stub has 0 requests | No external access observed | Entity might be ignored; inspect code/provider |
| Server returns 500 on XML | Input processing error | Do not conclude XXE automatically; check logs |
| ZAP misses endpoint | Coverage gap / auth gap | Import spec or run valid workflow |
| XXE blocked by egress | Network defense worked in test env | Parser code might still be configured unsafely |

### 13.3. Why avoid uncontrolled active scanning?

Active scans send mutated requests that can hit update/import APIs, spawn jobs, or overload parsers. Out-of-scope OAST probes may touch external infrastructure. Run only within approved test programs; for fast configuration checks, **DOCTYPE-rejection unit tests** and **SAST reviews** are lower-impact options.

## 14. What do Semgrep and CodeQL detect?

### 14.1. CodeQL `java/xxe`

CodeQL includes the query **java/xxe — Resolving XML external entity in user-controlled data**. This is a **path-problem** query attempting to trace XML data from untrusted sources to parse APIs with weak or missing XXE hardening.

When reviewing an alert:

- Verify the real XML source and parser sink.
- Check whether **DOCTYPE/external access is disabled prior to parsing**.
- Identify the JDK, XML provider, and whether the framework uses custom factories.
- Check for parsers at secondary **schema/XSLT/JAXB** stages.
- Look for guards in helpers, bootstrap configs, or `XMLResolver` that the query may have missed.
- Check query version and scan/extraction scope.
- Record source–sink paths and lines for triage.

A CodeQL path **is not proof that the parser accessed secret files at runtime**. Yet a grounded alert demands checking config and adding regression tests—never dismiss it simply because ZAP Baseline stayed silent.

### 14.2. Initial Semgrep rule to inventory DOM parser creation

Example **review-point rule**, not a detector claiming every match is XXE:

~~~yaml
rules:
  - id: java-xml-dom-factory-review
    languages: [java]
    severity: INFO
    message: >
      Review whether this XML factory forbids DTD, external entities,
      schema access and XInclude before parsing untrusted input.
    pattern-either:
      - pattern: DocumentBuilderFactory.newInstance()
      - pattern: DocumentBuilderFactory.newDefaultInstance()
~~~

This rule **flags properly hardened factories too**, because it matches factory instantiation syntax alone. Its purpose is **inventorying** XML processing sites rather than declaring vulnerabilities. For higher precision, use official Semgrep XXE rulesets or custom taint rules tracing XML ingestion to parser sinks, paired with positive/negative tests.

### 14.3. Illustrative Semgrep taint rule following flow

If a project reads XML via Servlet **`getInputStream()`** and parses with DOM, a minimal rule might look like:

~~~yaml
rules:
  - id: java-servlet-xml-to-dom-parser-review
    languages: [java]
    severity: WARNING
    message: >
      Untrusted request XML reaches a DOM parser.
      Verify fail-closed XXE hardening of the actual parser.
    mode: taint
    pattern-sources:
      - pattern: $REQ.getInputStream()
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $BUILDER.parse($XML)
          - focus-metavariable: $XML
~~~

**Limitations:**

- The rule observes only one source and one parser sink; it misses **`@RequestBody`**, SOAP/JAXB, message queues, parser wrappers, and intermediate storage.
- It **can produce false positives** when parsers already lock down DOCTYPE/external access properly; triage must inspect real config.
- Conversely, it can miss XML parsed by the framework before the controller or inside dependency libraries.
- Interprocedural/cross-file tracking depends on engine and edition; 0 alerts never means 0 XXE.
- Run **`semgrep --validate`** and **`semgrep --test`** on the exact CI version before setting quality gates.

### 14.4. Testing the rule

| Code fixture | Inventory expectation | Security assessment |
|---|---|---|
| Servlet stream → `DocumentBuilder.parse` | Taint rule may fire | Inspect factory config |
| Untrusted XML → hardened DOM parser | May fire for review | Do not automatically mark confirmed XXE |
| Trusted XML literal → parse | May not trigger taint | Confirm source |
| Request XML → JAXB/Unmarshaller | Sample rule may miss | Coverage gap; needs another model |
| Queue XML → XSLT/SchemaFactory | Sample rule may miss | Review entire pipeline |
| Factory calls `setFeature` yet swallows exception | Residual risk | Test fail-closed behavior |
| Factory hardened yet another parser runs later | Residual risk possible | Check secondary processing paths |

**A finding has value when it drives concrete verification.** Inventory rules should carry appropriate severity rather than blocking every PR simply because a project uses an XML parser.

## 15. How DAST and SAST complement each other for XML

| Question | SAST (Semgrep/CodeQL) | DAST/Integration tests |
|---|---|---|
| Does untrusted XML reach a parser? | Traces source→sink/model | Sends fixtures to exact endpoints |
| Is the parser configured safely? | Inspects features, resolvers, factories | Verifies rejection / 0 outbound |
| Do XSLT/XSD load auxiliary resources? | Finds Transformer/SchemaFactory | HTTP stub / egress logs |
| Does runtime provider honor settings? | Not always known statically | Tests on deployed JDK/provider |
| Does the endpoint require auth? | Inspects code/security config | Tests roles/sessions |
| Is blind XXE present? | May spot code path | Callbacks/egress in sandbox |
| Is entity expansion DoS possible? | Inspects config/limits | Small bounded monitored tests |
| False positive from hardened helper? | Inspects helper and control flow | Regression tests |
| False negative from dependency parser? | Queries/models may lack coverage | Integration tests along real paths |

Correlate results by **build/commit, JDK/provider, request fixture, and environment**. A clean ZAP scan does not refute a CodeQL finding if the endpoint was never reached or OAST failed to operate.

## 16. Triaging false positives, false negatives, and coverage gaps

### 16.1. False positive

An SAST alert may fire when user data reaches `DocumentBuilder.parse`, overlooking a helper that **disallows DOCTYPE, external DTD/schema, and XInclude before creating the parser**, backed by runtime tests showing zero outbound calls.

**Evidence to record:**

- Exact parser instance used.
- Security features, values, and order applied.
- Confirmation of fail-closed behavior on config errors.
- JDK/provider version and external-access policy.
- Test showing DOCTYPE rejected while valid XML parses.
- HTTP stub/egress logs showing **0 requests**.

Never accept "we have `sanitizeXml()`" or "the framework cleans it" without inspecting the implementation.

### 16.2. False negative

A real flaw may go undetected because:

- XML is parsed by **SOAP/JAXB/libraries** outside the rule's tracked APIs.
- Sources arrive via file uploads, queues, databases, or XML inside archives.
- Parsers are created inside dependency factories/wrappers.
- Hardening config is **ignored on exception**, overwritten, or active only in test profiles.
- Secondary **XInclude/XSLT/XSD** steps load external resources untouched by DOM XXE rules.
- DAST lacked the right role/endpoint/state.
- ZAP active rule 90023/OAST was disabled or unable to reach callbacks.
- Staging egress blocked outbound traffic while another deployment lacks that block.
- Scanner timeouts, skipped files, missing schemas/imports, or disabled policy rules.

**Handling:** write a minimal test reproducing the missed path, identify broken models or untested states, and add regressions rather than trusting alert counts.

### 16.3. Clear triage labels

| Label | Evidence | Action |
|---|---|---|
| **Confirmed XXE / external resource access** | Out-of-policy external resolution observed in test flow | Harden parser, retest |
| **Parser configured secure** | Verified hardening and runtime tests | Record evidence, optionally tune SAST |
| **Mitigated by egress** | Parser can resolve, yet network blocks it | Do not call code safe; fix root cause |
| **Needs investigation** | Actual parser/provider/path unknown | Keep finding open |
| **Coverage gap** | SOAP/worker/schema/role untested | Add to test plan |
| **Scanner incomplete** | OAST/tool/auth/scan error | Never issue a false PASS |
| **Accepted risk** | Real risk with approved exception | Owner, expiration, compensating controls |

**Never convert "no callback" into a false positive** without proving the rule/OAST and network path actually functioned.

## 17. CI/CD pipeline for controlling XML processing

A pipeline should verify **before deployment** (hardening/source) and **after staging deployment** (actual behavior).

~~~mermaid
flowchart TD
    A["Pull request / XML parser change"] --> B["Compile, unit tests"]
    B --> C["SAST Semgrep + CodeQL java/xxe"]
    C --> D["Test DOCTYPE rejection + valid XML"]
    D --> E{"Hardening tests PASS?"}
    E -- "No" --> F["Fix parser/config, fail closed"]
    F --> A
    E -- "Yes" --> G["Deploy isolated staging"]
    G --> H["Integration test: stub + egress log"]
    H --> I{"External resource loaded?"}
    I -- "Yes" --> F
    I -- "No" --> J["Authorized DAST/ZAP + coverage check"]
    J --> K["Triage alerts, store clean evidence"]
    K --> L["Release quality gate"]
~~~

### 17.1. Quality gates to keep separate

| Gate | Check | Status on failure |
|---|---|---|
| **Parser hardening unit tests** | DOCTYPE rejected; valid XML parses | FAIL |
| **Resource policy tests** | Zero unexpected external DNS/HTTP/file access | FAIL |
| **SAST scanner health** | Right version, full code, queries/rules ran cleanly | INCOMPLETE on error |
| **SAST finding triage** | Source→sink and configs reviewed | REVIEW/FAIL by severity |
| **Staging integration tests** | Stub 0 requests, right role/endpoint/fixtures | FAIL if external access occurs |
| **ZAP active XXE scan** | Run only if authorized, OAST ready, target appropriate | INCOMPLETE if OAST missing |
| **Coverage** | XML endpoints, SOAP, workers, transforms tested per policy | COVERAGE_GAP |
| **Release** | Owners, evidence, exceptions, and regressions present | PASS/FAIL per policy |

### 17.2. Illustrative SAST commands

In an environment with custom Semgrep rules:

~~~bash
semgrep --validate --config rules/xml-parser-review.yml
semgrep --test rules/
semgrep scan --config rules/xml-parser-review.yml \
  --json --output semgrep-xml.json src/
~~~

**Note:** filenames here are **illustrative examples**; do not create extra files outside lesson scope. Exit codes and JSON outputs must be evaluated by CI per policy. A failing or rule-missing scanner must never count as "no XXE."

For CodeQL, confirm the active suite includes **`java/xxe`**, the database holds the right Java code, and build/extraction succeeded. Alerts guide code review rather than replacing integration tests.

### 17.3. Responsible DAST in CI

- **PR:** prioritize DOCTYPE-rejection unit tests, SAST, and small parser tests; avoid network active scans on every commit.
- **Nightly staging:** integration tests with XML fixtures, mocks/HTTP stubs, and egress logs; ZAP passive checks on valid traffic if available.
- **Pre-release:** run authorized ZAP active XML rules/OAST with scope, rate, duration, test data, and network controls.
- **Before publishing:** verify scanner/OAST health, coverage, finding owners, and secret-redacted reports.

Never run **`zap-full-scan.py`** solely to test XXE without active-testing approval. A **Baseline Scan** with passive rules is not equivalent to active XXE rule 90023.

### 17.4. When upgrading JDK or XML libraries

Re-run regression tests on these changes:

- Upgrading the JDK/JAXP provider.
- Switching DOM to SAX/StAX or swapping JAXB providers.
- Updating SOAP/SAML/Office/XML import libraries.
- Changing schemas/XSLT or enabling XInclude.
- Switching from stream parsing to URL/file-path parsing.
- Modifying gateways/proxies or egress policies.
- Enabling new parser features in a different environment.
- Adding XML ingestion workflows from queues, DB, or storage.

Settings that worked on an older JDK **do not prove** a new provider behaves identically. Conversely, new SAST alerts after upgrading a query pack do not mean the app suddenly broke—inspect both the model and reality.

## 18. Scenario exercises and solutions

### Scenario A — Is `@Valid` enough?

A Spring API accepts XML, binds a DTO, and uses **`@Valid`** to assert **`quantity > 0`**, without knowing how the XML message converter configures its parser.

**Question:** Is that sufficient proof of XXE prevention?

**Answer:** **No.** `@Valid` checks DTO/data constraints and does not block external entities in the parser running earlier. Identify the converter and actual parser, then test DOCTYPE and external resource access.

### Scenario B — XML body with internal entity

A unit test submits an internal DOCTYPE and the parser rejects it.

**Question:** What verification value does this give?

**Answer:** Proof that the parser **rejects DTDs** on that path—a strong defense against entity resolution when business logic needs no DTDs. Still check other parsers, XInclude/XSLT/schemas, and runtime configuration.

### Scenario C — No OAST callback

ZAP runs against staging and receives zero callbacks, yet the egress policy blocks all Internet traffic.

**Question:** Can you declare there is no XXE?

**Answer:** **No.** Missing callbacks can result from egress blocking. Inspect the app/provider, test with an internal stub, and classify ZAP results per actual OAST conditions.

### Scenario D — DOM hardened, TransformerFactory not

Code reads XML via a DOCTYPE-disallowing DOM parser, then applies a third-party XSLT stylesheet.

**Question:** Is it safe?

**Answer:** Insufficient evidence. XSLT can load stylesheets/auxiliary documents independently of DTDs. Enforce `TransformerFactory` external-access restrictions, a URIResolver, and trusted-stylesheet policies.

### Scenario E — Parser takes no URLs yet opens resources via schema

The app invokes `SchemaFactory` on a schema containing **`xs:include`** pointing to an external URL.

**Question:** Is blocking external entities on `DocumentBuilderFactory` enough?

**Answer:** **No.** `SchemaFactory`/`Validator` must disable external schemas/DTDs or use a local catalog/allowlisting resolver per policy.

### Scenario F — XML saved in DB then parsed by worker

An HTTP endpoint only stores XML as a string; the next day a worker reads it and parses with SAX.

**Question:** Can XXE be ignored because the HTTP request doesn't parse XML immediately?

**Answer:** **No.** That is a **second-order** path: untrusted input still reaches a parser later. Harden the worker and test the queue/DB flow.

### Scenario G — Quick ZAP scan reports 0 alerts

Only a Baseline Scan ran, with no active scan or OAST.

**Question:** Does this confirm XXE immunity?

**Answer:** **No.** Baseline does not execute active XXE rule 90023; use SAST, unit tests, and proper integration tests.

### Scenario H — `setExpandEntityReferences(false)` is set

Code sets **`DocumentBuilderFactory.setExpandEntityReferences(false)`** without disallowing DOCTYPE or external DTDs.

**Question:** Does this prevent XXE?

**Answer:** **No.** It is no substitute for **`disallow-doctype-decl`** and external-access restrictions.

### Scenario I — Simulated XML file parses very slowly

A large XML file with no external entities causes slow parsing.

**Question:** Is this definitely XXE?

**Answer:** No. It could be **resource exhaustion** from size/depth/schema complexity, or entity expansion if DTDs are enabled. Determine the mechanism, bound inputs, and avoid running destructive load tests.

### Scenario J — Scanner reports XXE on a locked-down parser

CodeQL traces user XML to `DocumentBuilder.parse`, yet the factory helper disallows DTDs and tests on the deployed JDK prove zero outbound calls.

**Question:** How should the alert be handled?

**Answer:** Re-verify the factory/instance and all call sites; with sufficient evidence, classify as **false positive/mitigated by parser config** per process, add regression tests, and optionally tune the rule. Never disable all of `java/xxe` because of one resolved alert.

## 19. Self-assessment questions

**Question 1.** Why is DOCTYPE related to XXE?

**Answer:** DOCTYPE/DTD can declare external entities or external DTDs. If a parser dereferences untrusted data, it can fetch external resources.

**Question 2.** Do internal entities automatically create network requests?

**Answer:** Not necessarily. Internal entities hold inline content inside the DTD; however, unbounded entity expansion can still cause DoS.

**Question 3.** Why is `setExpandEntityReferences(false)` insufficient?

**Answer:** It is not a policy preventing the parser from fetching external DTDs/entities; you need DOCTYPE rejection and external-access controls.

**Question 4.** Which StAX properties should be checked?

**Answer:** `SUPPORT_DTD=false`, `IS_SUPPORTING_EXTERNAL_ENTITIES=false`, a resolver rejecting external references, and appropriate provider limits.

**Question 5.** An app uses safe DOM yet runs XSLT. Is extra configuration required?

**Answer:** Yes. `TransformerFactory` and stylesheets load resources independently; restrict external DTDs/stylesheets and set a `URIResolver`.

**Question 6.** Does ZAP Baseline actively test XXE?

**Answer:** No. XXE rule 90023 is an active scan rule depending on OAST per ZAP docs.

**Question 7.** No callback hit the stub—can you claim safety?

**Answer:** Not yet. Confirm the parser reached the tested branch, stub/DNS/egress functioned properly, and combine with SAST/unit tests.

**Question 8.** What is the safest first check for an endpoint that needs no DTDs?

**Answer:** Unit/integration tests proving normal XML parses while a document with a harmless DOCTYPE is rejected with zero external requests.

**Question 9.** Why does XPath injection differ from XXE?

**Answer:** XPath injection alters XPath query syntax via input concatenation; XXE involves external resource dereferencing during XML processing.

**Question 10.** When should you report `INCOMPLETE` instead of `PASS`?

**Answer:** When the parser/config is unverified, tool/OAST fails, endpoints/roles are missing, tests lack network observability, or scans did not finish.

## 20. XML testing and hardening checklist

- [ ] Enumerated all XML sources: HTTP, file uploads, SOAP, SAML, queues, DB, office documents.
- [ ] Identified actual parsers in use, including frameworks and transitive libraries.
- [ ] Established a threat model covering file/network access, resource exhaustion, and sensitive data.
- [ ] Configured DOCTYPE rejection whenever the app needs no DTDs.
- [ ] Disabled external general/parameter entities and external DTD loading when DTDs are mandatory.
- [ ] Disabled XInclude when unused.
- [ ] Blocked external stylesheet/schema access on `TransformerFactory`/`SchemaFactory`/`Validator`.
- [ ] Resolvers return only approved resources and never silently fall back to the network.
- [ ] All security features applied before creating parsers/transformers.
- [ ] Unsupported settings fail closed rather than catching and continuing.
- [ ] Used bounded `InputStream`s rather than letting users select URL/file `systemId`s.
- [ ] Capped body size, nesting depth, entity expansion, CPU/memory, and timeouts.
- [ ] Verified normal XML parses cleanly without breaking business flows.
- [ ] Verified harmless internal DOCTYPE is rejected per policy.
- [ ] Ran external-reference tests solely against isolated stubs and egress controls.
- [ ] Confirmed the stub received 0 requests when the parser is hardened.
- [ ] Checked SOAP/JAXB/XSLT/XSD and worker XML flows.
- [ ] Considered XML inside archives/nested files and enforced extraction limits.
- [ ] Reviewed CodeQL `java/xxe` findings and relevant Semgrep rules.
- [ ] When using ZAP XXE 90023, obtained active-test permission and verified OAST readiness.
- [ ] Distinguished false positives, false negatives, scanner incomplete, and coverage gaps.
- [ ] Redacted tokens, sensitive data, and out-of-scope URLs from evidence logs/reports.
- [ ] Tagged results with commit, runtime JDK, provider, and ZAP/CodeQL/Semgrep versions.
- [ ] Implemented regression tests and CI/CD quality gates.
- [ ] Never used active scans to read secret files or contact unauthorized networks.

## References

- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html) — parser-specific guidance, DOCTYPE, external access, XInclude, and resource limits.
- [OWASP Web Security Testing Guide — XML Injection](https://owasp.github.io/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/07-Injection/07-XML_Injection) — XML test planning and source review.
- [MITRE CWE-611 — Improper Restriction of XML External Entity Reference](https://cwe.mitre.org/data/definitions/611.html) — definition of XXE weakness.
- [MITRE CWE-776 — Improper Restriction of Recursive Entity References in DTDs](https://cwe.mitre.org/data/definitions/776.html) — entity expansion risks.
- [Oracle — Java API for XML Processing (JAXP) Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html) — features, external-access properties, processing limits, and JAXP providers.
- [CodeQL — Resolving XML external entity in user-controlled data (java/xxe)](https://codeql.github.com/codeql-query-help/java/java-xxe/) — Java XXE query and path explanation.
- [Semgrep — XML External Entity Prevention](https://semgrep.dev/docs/) — rule registry, YAML rules, and dataflow/taint analysis.
- [OWASP ZAP — XML External Entity Attack (Alert 90023)](https://www.zaproxy.org/docs/alerts/90023/) — XXE active scan rule, risk, and CWE-611.
- [OWASP ZAP — Active Scan Rules](https://www.zaproxy.org/docs/desktop/addons/active-scan-rules/) — OAST requirements for the XXE rule and testing bounds.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — managing Context, Scope, scan policies, and jobs in CI/CD.

**Takeaway:** for untrusted XML, **reject DOCTYPE when unnecessary**, disable external entities/DTDs, restrict XInclude/XSLT/XSD dependencies, and cap resources across all parsers involved. **SAST** reveals risky XML-to-parser paths; **DAST/integration tests** confirm real behavior, particularly using harmless fixtures and isolated HTTP stubs. A ZAP report lacking XXE alerts **is not proof of safety** if endpoints, active rules/OAST, or secondary parser flows remain untested. Ensure evidence, scope, false positives/negatives, and coverage are managed explicitly before CI/CD quality gates.
