# XML Error Handling: Safe, Consistent, and Non-Leaking XML Error Processing

> **Chapter:** XML and XXE  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Focus:** How applications detect, classify, respond to, log, and recover from invalid or dangerous XML structures; specifically errors involving DTDs, XML External Entities (XXE), resource resolution, XML Schema, resource limits, and data flowing to downstream sinks.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **XML syntax errors**, **parser security policy violations**, **schema errors**, **business data errors**, **authorization failures**, and **system errors**.
2. Explain why parser-stage errors must never trigger **fallback to a weaker configuration**, and why post-parse checks are usually too late to block XXE.
3. Design XML/API error responses with **stable error codes, safe messages, request IDs**, and appropriate HTTP statuses without echoing raw input, parser traces, file paths, or sensitive URIs.
4. Log/emit telemetry for XML errors with enough detail for investigation without leaking **secrets, PII, raw XML, internal URIs, or stack traces** to clients.
5. Implement a **fail-closed** flow with size and resource limits, ordered validation, and zero partial writes when XML fails.
6. Implement safe exception-handling examples in **Python `defusedxml`**, **Java JAXP**, and **.NET `XmlReader`**.
7. Understand error specifics in XML Schema, XSLT, XInclude, XML signatures, and nested parsers.
8. Write **unit/integration tests** verifying responses, logging, zero unauthorized I/O, timeouts, and business integrity.

## 1. Why Is XML Error Handling Part of Injection Defense?

An XML-importing application typically has a pipeline like this:

```mermaid
flowchart TD
    A["HTTP XML / file upload / queue"] --> B["Permission checks and byte limits"]
    B --> C["Securely configured XML parser"]
    C --> D["XML structure / schema validation"]
    D --> E["Object-level authorization + business validation"]
    E --> F["Persist data / emit events / return result"]
    C --> G["Parser exception"]
    D --> H["Schema error"]
    E --> I["Business / permission error"]
    G --> J["Controlled error mapping"]
    H --> J
    I --> J
    J --> K["Safe response + data-minimized logs/audit"]
```

XML is not merely a string. Depending on the parser and configuration, reading XML can interpret **DTDs, entity declarations, external resources**, schemas, or transformations. When untrusted input activates those paths, it can trigger HTTP requests or file reads **during parsing itself**.

Consequence: **errors caught after parsing do not guarantee side effects have not already occurred**. If a parser fetched an external entity and then reported "invalid XML", returning HTTP 400 does not undo the outbound request or file read.

**Core principle:** enforcement happens **before and during parsing**; error handling is the layer ensuring **safe rejection, no weaker retries, no information leakage, and no partial state**.

### 1.1. Three Simultaneous Goals

- **Confidentiality:** never put entity contents, file paths, server configs, tokens, personal data, or stack traces into responses.
- **Integrity:** rejected XML must not create records, alter permissions, emit events, or perform partial updates.
- **Availability:** oversized XML, excessive node counts, entity expansion, or hung processors must be rejected/resource-bounded.

### 1.2. What Error Handling Cannot Do Alone

A `try/catch` around a parser does not by itself prevent XXE, SSRF, or DoS; it only catches exceptions **if raised**. If external entities remain enabled, malicious XML can parse cleanly after reading a sensitive file while **throwing zero errors**. Therefore, "we catch all parser exceptions" is never proof of safety.

## 2. Classifying XML Errors by Boundary

The most useful classification is based on **which stage detected the error and what action is required**, not just the library's exception name.

| Category | Example | Appropriate Handling |
|---|---|---|
| **Transport / request** | Unsupported Content-Type, body over limit, disallowed encoding | Reject before the parser is instantiated or run. |
| **XML syntax / well-formedness** | Unclosed tags, bad quotes, undeclared entity references, malformed XML | Generic message `"Invalid XML document"`; do not forward raw parser message. |
| **Security policy** | Prohibited DOCTYPE, entity declaration, requested external resource, entity limit | Reject; never retry with a DTD-allowing parser. |
| **XML structure / schema** | Wrong root, missing field, wrong namespace, fails server-selected XSD | Return business error with stable code; expose only permitted fields. |
| **Business value** | Negative numbers, out-of-range dates, duplicate order IDs | Do not mutate data; report per API contract. |
| **Authentication / authorization** | Missing token, lacks invoice-import rights, cross-tenant object | Return 401/403 or existence-hiding response per policy; leak no internal XML. |
| **Parser configuration / dependency** | `disallow-doctype-decl` unsupported, external access flag fails | **Operational/security failure**; fail closed; never treat as "client sent bad XML". |
| **Resource / infrastructure** | Out-of-memory pressure, timeout, internal disk/network unavailable | Stop job per quota, clean up, return non-leaking response. |
| **Downstream processor** | XSLT import fails, schema resolver error, re-parsed by another library | Enforce per-processor policy; never switch to unrestricted mode. |

### 2.1. One Exception Class Can Represent Multiple Causes

For instance, `SAXParseException` in Java can report malformed XML, prohibited DTDs, validation errors, or resource limits. `XmlException` in .NET similarly covers many cases. **Do not classify security causes solely by substring-searching `exception.getMessage()`.**

Parser messages vary across versions/providers/locales and sometimes contain **XML snippets, URIs, filenames, or positions**. They belong in controlled investigation channels rather than public API responses.

### 2.2. Policy Violations Differ from System Errors

- If a client sends DOCTYPE to an endpoint **prohibiting DTDs**, rejecting the document is the proper policy outcome.
- If the application **fails to apply** the DTD-prohibiting flag at startup, that is a **system configuration error**. Do not blame the XML input, and never let the app parse with weak defaults.
- If a server-managed internal schema is missing, that is a dependency/deployment failure, not automatically a user data error.

Error taxonomies must help operators detect **security configuration failures**, rather than masking them under a generic "bad XML" code.

## 3. Error Handling Must Start Before the Parser Receives Data

Safe processing sequence for an XML endpoint:

1. **Authentication / trust boundary:** identify the sender, job owner, and tenant policy.
2. **Transport size limit:** cap bytes at the reverse proxy/web framework/stream reader; never read an unbounded upload into memory before checking length.
3. **Content-Type/encoding policy:** accept only supported media types and encodings; never guess and treat arbitrary bodies as XML.
4. **Fail-closed parser config:** disallow DTDs/entities/external resources if unneeded; attach a deny-all resolver and resource limits.
5. **Controlled parse execution:** timeouts, memory/depth/node/event limits where supported; close streams/readers on failure.
6. **Structure/schema validation:** root, namespace, elements, attributes, cardinality, and data types per contract.
7. **Business authorization + validation:** object ID/tenant/role, quotas, transaction state.
8. **Controlled commit:** write data/emit events only after all mandatory checks PASS.
9. **Response/logs:** safe caller messages; telemetry with correlation IDs and zero secrets/raw XML.

### 3.1. Do Not Check Size Only After Buffering/Parsing

```python
# DO NOT: the application already read the entire, potentially huge body.
xml_bytes = request.stream.read()
if len(xml_bytes) > MAX_XML_BYTES:
    return error(413)
```

In practice, unbounded reads can exhaust memory before the check runs. Enforce caps right at proxy/ASGI/WSGI middleware and stream-read at most `MAX_XML_BYTES + 1` bytes before rejecting.

### 3.2. Do Not Use Regex as an XXE Firewall

```python
# INSUFFICIENT: keyword substring checks do not replace parser config.
if b"<!DOCTYPE" in xml_bytes:
    raise ValueError("Rejected")
```

There are multiple encodings and lexical variations; on malformed XML, parsers can behave differently. The goal is ensuring the **parser cannot resolve external entities** regardless of whether pre-checks catch a string. If adding early detection as an optimization, keep secure parser configuration as the mandatory boundary.

### 3.3. Do Not "Fix Data" with a Fallback Parser

```python
# UNSAFE: strict parser fails -> retry with permissive parser.
try:
    document = strict_parse(xml_bytes)
except Exception:
    document = legacy_unsafe_parse(xml_bytes)
```

This is a **security downgrade**: XML rejected due to DOCTYPE/DTD/encoding gets fed into a second parser with external resolution enabled.

The right approach is returning an error under a stable taxonomy, logging metadata for compatibility fixes, or asking partners to resend conforming XML. If a legacy flow genuinely must support DTDs, that flow must be **explicitly designed, intentionally authenticated/routed, and resolver-restricted**, never triggered merely because the secure parser threw an exception.

## 4. Defining Safe, Consistent API Error Responses

An API often needs to tell callers **roughly where submitted data failed**, without revealing parser internals.

Example response for malformed XML:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "https://docs.example.invalid/problems/xml-invalid",
  "title": "Invalid XML document",
  "status": 400,
  "code": "XML_INVALID",
  "requestId": "req-demo-001",
  "detail": "The XML document could not be processed in a supported format."
}
```

`docs.example.invalid` is an illustrative error-documentation URL, not a live endpoint. Applications can use their existing response schema instead of Problem Details; what matters is a **consistent, safe, testable** contract.

### 4.1. Reference HTTP Status Mapping Table

| Condition | Typical Appropriate HTTP Status | Suggested Public Code |
|---|---|---|
| Unsupported non-XML Content-Type | `415 Unsupported Media Type` | `UNSUPPORTED_MEDIA_TYPE` |
| Payload exceeds quota | `413 Content Too Large` | `PAYLOAD_TOO_LARGE` |
| XML not well-formed | `400 Bad Request` | `XML_INVALID` |
| Prohibited DOCTYPE/entity | `400 Bad Request` | `XML_UNSUPPORTED_FEATURE` |
| Syntactically valid XML failing business schema/structure | `422 Unprocessable Content` or `400` per contract | `XML_SCHEMA_INVALID` |
| Invalid business field | `422` or `400` per contract | `INVALID_BUSINESS_DATA` |
| Missing authentication | `401 Unauthorized` | `AUTH_REQUIRED` |
| Unauthorized | `403 Forbidden` or `404` if existence-hiding policy | `FORBIDDEN` |
| Business state conflict | `409 Conflict` | `BUSINESS_CONFLICT` |
| Rate/concurrency limit exceeded | `429 Too Many Requests` or `503` per quota type | `RATE_LIMITED` |
| Parser/security feature fails to initialize | `500/503` per operations | `SERVICE_UNAVAILABLE` |
| Temporary downstream dependency error | `503 Service Unavailable` when appropriate | `SERVICE_UNAVAILABLE` |

**Never apply HTTP statuses mechanically across every system.** Status codes must follow your API contract and framework conventions; the core rule is never turning a **security configuration failure** into a "client sent bad XML" error or continuing with a weaker parser.

### 4.2. Data Never to Return to Callers

Never return directly:

- Raw `SAXParseException.getMessage()` / `XmlException.Message` / parser tracebacks.
- `systemId` or URIs of external DTDs/entities the parser attempted to resolve.
- Paths like `C:\service\config\...` or `/srv/app/...`.
- File contents, entity-expanded text, or XML fragments containing PII.
- Java stack traces, internal library versions, or config file contents.
- Database table names, secrets, tokens, or other tenants' resource lists.
- Internal validator errors revealing non-public schema details.

Some APIs may expose a **controlled field path** (such as `invoice.code`), a **schema error code**, and relative document position if fitting their threat model. Emit only values **normalized from an allowlist**, never echoing raw exceptions to produce "detailed" messages.

## 5. Logging XML Errors: Investigable Without Leaking Data

Useful logs answer: *which stage failed, which request, which tenant/service, which error category, which policy version, and did unintended external I/O occur?* They do not need the full XML input.

### 5.1. Structured Log Example

```json
{
  "event": "xml_import_rejected",
  "requestId": "req-demo-001",
  "component": "invoice-import",
  "phase": "xml_parse",
  "errorCode": "XML_INVALID",
  "parserPolicy": "deny-dtd-v2",
  "contentLength": 428,
  "durationMs": 12,
  "accepted": false
}
```

`requestId` must be server-generated/controlled or sanitized; never log raw newline-bearing strings from clients as log IDs. When logging tenants/users, comply with data-classification and log-access policies.

### 5.2. Risky Logging Practices

```python
# DO NOT: log raw XML and uncontrolled parser exceptions.
logger.error("parse failed: %s; body=%s", exc, raw_xml)
```

This log can cause:

- Exposure of PII, customer data, XML signatures, tokens, or secrets in the body.
- Exposure of internal file paths/URIs embedded in exceptions by parsers/validators.
- **Log injection / log forging** if XML contains newlines/control characters and the log pipeline does not escape properly.
- Inflated log/storage costs on huge inputs.
- Stored XSS in admin log dashboards if viewers render log strings as unsafe HTML.

### 5.3. Log Metadata, Not Payloads

Prioritize stable `errorCode`, `phase`, and correlation IDs. If hashing for correlation, assess data-linkage risks and privacy policies: hashing small-value spaces does not anonymize them.

Stack traces and exception details should be stored only **in access-controlled operational channels with appropriate retention and redaction** when truly needed. Never copy full error objects containing URIs/request bodies into widely readable telemetry events.

### 5.4. Avoid Turning Logs into a New Parser or Sink

When forwarding logs to search/indexing tools, web dashboards, or AI triage, **log text remains untrusted data**. Never render raw XML logs via `innerHTML` or turn parser errors into privileged prompt instructions. Enforce sink-specific defenses at each boundary.

## 6. Schema Errors Differ from Parser Errors and Permission Errors

XML can be **well-formed** yet fail the contract:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<invoice>
  <code>INV-1001</code>
  <totalCents>not-a-number</totalCents>
</invoice>
```

The parser builds the DOM cleanly. The error lies in **business type validation** or schema: `totalCents` must be an integer in the allowed value domain.

### 6.1. Layer Separation

- Parser: XML is syntactically valid and obeys DTD/entity/resolver policies.
- Schema: elements, namespaces, cardinality, attributes/types match the format.
- Business: prices, currencies, dates, statuses, and domain logic.
- Authorization: is the sender allowed to import orders or affect that customer ID?

**XSD-valid XML does not prove the sender has permission to manipulate every object** inside it. Conversely, an unauthorized request can be rejected before parsing to avoid unnecessary compute cost.

### 6.2. Schemas Also Have External Resource Sources

XSD features such as `schemaLocation`, includes/imports, or external DTDs can trigger resource resolution if permitted by validator configuration. **Choose schemas server-side**, never letting clients pick arbitrary URIs; configure external access restrictions and resolvers on the validator itself.

If a schema validator reports an error, never "fix" it by fetching whatever schema URL the XML suggested. That turns **error handling** into **SSRF**.

### 6.3. Line/Column Numbers Require Classification

Some parsers report line/column numbers for well-formedness errors. Returning line/column can help developer-facing import tools, provided:

- No raw line text is included unless covered by a strict content-control policy.
- No internal `systemId`/resource path is returned.
- Line/column is never treated as trusted data for permission decisions.
- Security logic never depends on exception text/position, as different parsers report positions differently.

## 7. Python: Safe Error Handling with `defusedxml`

When XML arrives via HTTP bodies, file uploads, or partner integrations, Python can use `defusedxml` to reject DTDs, entity declarations, and external references per policy. The parser must be configured **before receiving input**; error handling governs how policy violations are reported.

### 7.1. Separating Parser Errors from Business Validation

```python
import re
from dataclasses import dataclass
from xml.etree.ElementTree import ParseError

from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException


MAX_XML_BYTES = 100_000


class XmlClientError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class InvoiceInput:
    code: str
    customer_id: str
    total_cents: int
    memo: str


def parse_invoice_xml(body: bytes) -> InvoiceInput:
    if not isinstance(body, bytes) or len(body) == 0:
        raise XmlClientError("XML_INVALID")
    if len(body) > MAX_XML_BYTES:
        raise XmlClientError("PAYLOAD_TOO_LARGE")

    try:
        root = SafeET.fromstring(
            body,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except DefusedXmlException:
        # DOCTYPE/entity/external policy violation.
        raise XmlClientError("XML_UNSUPPORTED_FEATURE") from None
    except (ParseError, UnicodeError):
        raise XmlClientError("XML_INVALID") from None

    if root.tag != "invoice" or root.attrib:
        raise XmlClientError("XML_SCHEMA_INVALID")

    children = list(root)
    allowed = {"code", "customerId", "totalCents", "memo"}
    names = [child.tag for child in children]

    if (len(children) > 4 or
        len(names) != len(set(names)) or
        any(name not in allowed for name in names) or
        any(len(child) > 0 or child.attrib for child in children)):
        raise XmlClientError("XML_SCHEMA_INVALID")

    values = {child.tag: (child.text or "") for child in children}
    code = values.get("code", "")
    customer_id = values.get("customerId", "")
    amount_text = values.get("totalCents", "")
    memo = values.get("memo", "")

    if not re.fullmatch(r"[A-Z0-9-]{1,40}", code):
        raise XmlClientError("INVALID_BUSINESS_DATA")
    if not re.fullmatch(
        r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-"
        r"[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
        r"[0-9a-fA-F]{12}",
        customer_id,
    ):
        raise XmlClientError("INVALID_BUSINESS_DATA")
    if not re.fullmatch(r"[0-9]{1,12}", amount_text):
        raise XmlClientError("INVALID_BUSINESS_DATA")

    amount = int(amount_text)
    if amount > 1_000_000_000 or len(memo) > 2000:
        raise XmlClientError("INVALID_BUSINESS_DATA")

    return InvoiceInput(
        code=code,
        customer_id=customer_id,
        total_cents=amount,
        memo=memo,
    )
```

**Limitations of the example:**

- Input length is checked pre-parse, yet real web apps must enforce **body limits at transport**, since bytes are allocated before this function runs.
- `forbid_dtd=True` blocks DTDs; `forbid_entities` and `forbid_external` add entity/external resolution blocks. `DefusedXmlException` maps to a **stable public code** without forwarding raw text.
- `ParseError` and Unicode errors map to `XML_INVALID`. If `defusedxml` is missing or fails to initialize, **never fall back** to another XML parser.
- The parser performs zero DB side effects, returning `InvoiceInput` only after every check passes.
- The example intentionally **does not support namespaces**; real formats using namespaces must verify fully qualified names rather than skipping namespaces and comparing only local names.
- The UUID check validates format only; the app must still authorize the **exact customer resource and tenant**. Valid XML schema/format never grants permissions.

### 7.2. Mapping Errors to Responses Without Echoing Exceptions

```python
def public_xml_problem(err: XmlClientError, request_id: str) -> dict:
    codes = {
        "XML_INVALID": (400, "Invalid XML document"),
        "XML_UNSUPPORTED_FEATURE": (
            400, "XML contains an unsupported feature"
        ),
        "XML_SCHEMA_INVALID": (
            422, "XML does not match required structure"
        ),
        "INVALID_BUSINESS_DATA": (
            422, "Invalid business data"
        ),
        "PAYLOAD_TOO_LARGE": (
            413, "Submitted payload exceeds limit"
        ),
    }

    status, title = codes.get(
        err.code, (400, "Unable to process XML")
    )
    return {
        "status": status,
        "code": err.code,
        "title": title,
        "requestId": request_id,
    }
```

This is a response model; the framework must set HTTP status and headers appropriately. `request_id` must be application-generated or sanitized. Never include `str(err.__cause__)`, raw `ParseError`, file paths, `systemId`, or XML fragments in the response.

### 7.3. Do Not Catch `Exception` and Treat It as "Client Sent Bad XML"

If a package is missing, the parser/provider reports a config failure, a resource quota is tripped, or a code bug occurs, report a **system error** separately from input errors. Writing `except Exception: return 400` can hide broken XML security configuration.

Separate cleanly:

- `XmlClientError`: 4xx per API contract.
- Unenforceable security configuration: fail startup/endpoint unavailable and alert operations.
- Unexpected system errors: generic 5xx response, cleanup, zero internal leaks.

## 8. Java JAXP: Prohibit DTDs First, Then Handle `SAXException`

JAXP provides factories for DOM, SAX, StAX, Transformers, and Schemas. A Java flow is secure only when the parser/provider **accepts and enforces** the configured policy. Catching parser errors while ignoring `setFeature` errors creates a **downgrade**.

### 8.1. Example DOM Parser Denying DTDs and External Resolution

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;
import org.xml.sax.helpers.DefaultHandler;

public final class HardenedXmlParser {
    private static final int MAX_BYTES = 100_000;

    public static Document parse(byte[] xml)
            throws ParserConfigurationException,
                   SAXException, IOException {
        if (xml == null || xml.length == 0 ||
            xml.length > MAX_BYTES) {
            throw new IllegalArgumentException("Invalid XML size");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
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
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        DocumentBuilder builder = factory.newDocumentBuilder();

        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException(
                "External resolution is forbidden"
            );
        });
        builder.setErrorHandler(new DefaultHandler() {
            @Override
            public void error(SAXParseException e)
                    throws SAXException {
                throw e;
            }

            @Override
            public void fatalError(SAXParseException e)
                    throws SAXException {
                throw e;
            }
        });

        return builder.parse(new ByteArrayInputStream(xml));
    }
}
```

Defensive layers shown: disallow DOCTYPE; disable external general/parameter entities and external DTD loading; set external access properties to empty strings; disable XInclude; attach a deny-all resolver. `FEATURE_SECURE_PROCESSING` adds resource restrictions without replacing explicit flags.

**Parser providers are not required to support every feature/attribute URI identically.** `setFeature` may throw `ParserConfigurationException`; `setAttribute` may throw `IllegalArgumentException` if unsupported. When mandatory policy cannot be verified, **fail closed** and do not parse.

### 8.2. Separating Configuration Failures from Bad Documents

Conceptual service orchestration snippet:

```java
// Pseudocode: parser configuration should be verified at startup.
try {
    Document doc = secureXmlService.parse(xmlBytes);
    return validateAndProcess(doc);
} catch (XmlInputException e) {
    // Document, schema, or policy error: stable public 4xx code.
    audit.info("XML_REJECTED", requestId);
    return invalidXmlProblem(requestId);
} catch (XmlParserUnavailableException e) {
    // Feature/security config could not apply: operational failure.
    securityAlert("XML_PARSER_UNAVAILABLE", requestId);
    return unavailableProblem(requestId);
}
```

`secureXmlService` and both exceptions are hypothetical application abstractions, not built-in JAXP classes. Adapters must emit meaningful exceptions **by stage**: initialization/provider configuration errors must not be lumped together with client XML parse errors.

### 8.3. `ErrorHandler` Does Not Replace Entity Lockdown

An `ErrorHandler` reports validation warnings/errors/fatalErrors, yet **does not guarantee** the entity resolver was not already called earlier. Under strict schema validation, unacceptable errors must reject the result — never just log a warning and use the DOM as valid.

Configuring an explicit `ErrorHandler` prevents some parsers from printing diagnostics to stderr; however, log handlers still must never expose full `SAXParseException.getMessage()` to users.

### 8.4. SAX/StAX Are Separate Parsers

XML accepted by a safe DOM parser might be re-parsed by SAX/StAX inside a worker. StAX example:

```java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
    false
);
factory.setXMLResolver(
    (publicId, systemId, baseUri, namespace) -> {
        throw new XMLStreamException(
            "External resolution is forbidden"
        );
    }
);
```

Verify the provider accepts the settings and **limit event counts, depth, text length, and time** during streaming reads. SAX has its own set of entity/DTD flags and does not inherit DOM policies. Any fallback to another parser on XML failure is a downgrade that must be eliminated.

## 9. .NET: `XmlReader`, `XmlException`, and Cleanup

For business XML needing no DTDs, a sound .NET pattern constructs a secure `XmlReaderSettings`, passes the reader to `XDocument.Load`, and maps `XmlException` strictly to a generic client error.

```csharp
using System;
using System.IO;
using System.Xml;
using System.Xml.Linq;

public sealed class XmlClientException : Exception
{
    public XmlClientException() : base("XML_INVALID") { }
}

public static class SecureInvoiceXml
{
    private const int MaxBodyBytes = 100_000;

    public static XDocument Parse(byte[] xmlBytes)
    {
        if (xmlBytes == null ||
            xmlBytes.Length == 0 ||
            xmlBytes.Length > MaxBodyBytes)
        {
            throw new XmlClientException();
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 100_000,
            MaxCharactersFromEntities = 1024,
            ValidationType = ValidationType.None
        };

        try
        {
            using var stream = new MemoryStream(
                xmlBytes, writable: false
            );
            using var reader = XmlReader.Create(stream, settings);
            return XDocument.Load(reader, LoadOptions.None);
        }
        catch (XmlException)
        {
            // Never expose XmlException.Message/SourceUri.
            throw new XmlClientException();
        }
    }
}
```

- `DtdProcessing.Prohibit` bans DTDs; `XmlResolver = null` avoids supplying a resource-fetching resolver.
- `MaxCharactersInDocument` and `MaxCharactersFromEntities` limit resources at the parser layer; an HTTP-layer body-byte cap is still required.
- `using` closes streams/readers on parse errors.
- `XDocument.Load(reader)` uses the exact configured reader; other overloads must not be assumed equivalent.
- `XmlException` can contain line/position/URI/fragment details in its message; never echo it.
- Request cancellations, I/O errors, or timeouts should be classified separately from malformed XML per layer.

**Points to verify:** overloads, behavior, and defaults of XML APIs vary by .NET/runtime version. Secondary components like XSD/XSLT also require dedicated resource policies.

## 10. Node.js: Standardizing Error Contracts at the XML Parser Adapter

Node.js has numerous XML parsing packages with differing defaults, feature flags, and exceptions; **there is no universal anti-XXE option across all npm libraries**. When choosing a package, verify that the library/version can reject DTDs, external entities, and resource loading as required. If unprovable, switch libraries or isolate processing.

An appropriate adapter clearly separates:

- Allowed XML bytes and media types.
- Initialized and verified security configuration.
- Schema-typed parsed data containing no parser internals.
- Input errors with stable codes.
- Config/provider errors treated as system failures that fail closed.

### 10.1. TypeScript: Separating Client Errors from Operational Errors

```ts
type XmlInputCode =
  | "XML_INVALID"
  | "XML_UNSUPPORTED_FEATURE"
  | "XML_SCHEMA_INVALID"
  | "PAYLOAD_TOO_LARGE";

class XmlInputError extends Error {
  constructor(readonly code: XmlInputCode) {
    super(code);
    this.name = "XmlInputError";
  }
}

class XmlParserUnavailableError extends Error {
  constructor() {
    super("XML_PARSER_UNAVAILABLE");
    this.name = "XmlParserUnavailableError";
  }
}

function mapXmlError(error: unknown, requestId: string) {
  if (error instanceof XmlInputError) {
    const status = error.code === "PAYLOAD_TOO_LARGE"
      ? 413
      : error.code === "XML_SCHEMA_INVALID" ? 422 : 400;

    return {
      status,
      body: {
        status,
        code: error.code,
        title: "Unable to process XML document",
        requestId
      }
    };
  }

  // Config/parser/internal error: never return raw errors.
  reportOperationalFailure({
    event: "xml_import_failed",
    requestId,
    category: "SERVICE_UNAVAILABLE",
  });

  return {
    status: 503,
    body: {
      status: 503,
      code: "SERVICE_UNAVAILABLE",
      title: "Service temporarily unavailable",
      requestId
    }
  };
}
```

`reportOperationalFailure` is an illustrative function requiring data minimization, log access controls, and alerting policies. `mapXmlError` **does not prove the parser is safe**: the underlying adapter must use an audited library and proper parser policy.

### 10.2. Middleware Must Never Echo Raw `Error` Objects

```js
// DO NOT: parser exceptions can contain paths/URIs/XML.
res.status(400).json({
  error: error.message,
  stack: error.stack,
  originalBody: req.body
});
```

Beyond controllers, review the framework's **global error handler**. Even if a controller maps errors safely, middleware that automatically serializes stack traces breaks the security contract.

### 10.3. Inspect Nested Parse Paths

A backend might validate XML with parser A and then pass the **raw XML body** to library B to build a PDF, render an SVG, read SOAP, or validate XML Schema. If B has different parser defaults, XXE can appear **in B**. Pass validated DTOs/plain values whenever possible; if XML must be passed, **each processor** needs its own policy and tests.

## 11. Errors from XInclude, XSLT, XSD, and XML Signatures

Stopping external entity resolution at the XML parser is necessary, yet does not lock down all **resource-loading** capabilities in the XML ecosystem.

### 11.1. XInclude

When an application intentionally enables XInclude, `xi:include` can be resolved by the processor to files/URIs. If inclusion fails, **never** "fix" it by granting filesystem or network read permissions for `href` in sender documents. Prohibit XInclude when unneeded, or use an allowlist resolver with dedicated quotas.

### 11.2. XSLT

An XSLT stylesheet can reference `xsl:include`, `xsl:import`, or external resources depending on the engine. If a transformer reports "stylesheet not found", **never fall back** to auto-fetching arbitrary URIs from documents or user-specified stylesheets.

In JAXP, transformer external access policies can be set via `XMLConstants.ACCESS_EXTERNAL_DTD` and `XMLConstants.ACCESS_EXTERNAL_STYLESHEET` when supported by the provider, verified against the implementation. Use only application-owned or deliberately reviewed stylesheets.

### 11.3. XML Schema/XSD

A validator may try resolving `schemaLocation`, schema includes/imports, or external DTDs. Never treat client-sent URIs as a "fix for schema errors". The server must select trusted XSDs, restrict `ACCESS_EXTERNAL_DTD`/`ACCESS_EXTERNAL_SCHEMA`, and supply an allowlist resolver for approved exceptions.

### 11.4. XML Digital Signatures / SAML

Signature validation, reference resolution, and canonicalization failures have their own mechanisms. Signed XML is not automatically immune to XXE, and signature-verification errors must never be handled by **skipping signature verification**.

Distinguish clearly:

- Parser security: data cannot cause the parser to load external files/URIs.
- Signature validation: accept only signed content and references per contract.
- Schema validation: structure/namespaces/fields match format.
- Authorization: the sender actually has permission to use the verified information.

When a step fails, handle the error of **that step** properly without lowering the policy of another step.

## 12. Mid-Stream XML Errors: Transactions, Idempotency, and Cleanup

An XML import can contain multiple records. For endpoints requiring **atomic imports**, never write records to the database incrementally while the parser is still reading the body, because an error on the final record can happen **after earlier records were already committed**.

### 12.1. Anti-Pattern

```python
# DO NOT for imports requiring atomicity:
for element in xml_stream:
    database.insert(convert(element))
    # If the final element errors, prior inserts may already be committed.
```

Consequence: the client gets 400 and retries, potentially creating duplicate data or emitting duplicate events even though the request was reported as "failed".

### 12.2. Atomic Design

```mermaid
flowchart TD
    A["XML body"] --> B["Parse safely with quotas"]
    B --> C["Validate entire structure/fields"]
    C --> D["Authorize all objects"]
    D --> E["Begin DB transaction"]
    E --> F["Write validated DTOs"]
    F --> G["Commit"]
    G --> H["Idempotent outbox/event job"]
    B --> X["Error: reject/cleanup"]
    C --> X
    D --> X
    E --> Y["Error: rollback transaction"]
    F --> Y
```

If business logic permits **partial imports**, specify per-record responses, auditing, idempotency keys, retry states, and per-object authorization upfront. That is a deliberate business contract, not an ad-hoc fallback when a parser errors.

### 12.3. Side Effects Do Not Roll Back Automatically with the Database

An XML import might send emails, call HTTP services, or generate PDFs. If those side effects execute before parse/validation completes, a DB rollback will not undo them.

Better pattern: persist validated data inside a transaction, create an **outbox event** in the same transaction when needed, and execute side effects post-commit via idempotent jobs.

### 12.4. Streaming XML and Timeouts

Streaming SAX/StAX avoids retaining a full DOM in RAM, yet must still bound:

- Total bytes and event counts.
- Element depth, text length, attribute counts.
- Parse duration, concurrent jobs, and memory.
- DTD/entity resolution right at the parser.
- Cancellation of readers/streams on client disconnect or job timeout.

**Timeouts do not prevent all resource exhaustion.** A tiny input can trigger entity expansion if the parser allows DTDs; parser policy is the primary defense, and timeouts/quotas are supplementary layers.

## 13. XML Error Handling and Downstream Injection

Data returned by the parser remains **untrusted data** for subsequent contexts. XXE is one boundary; SQL, XPath, HTML, shell, and templates are separate boundaries.

| Where XML Results Are Used | Risk If Mishandled | Mitigation |
|---|---|---|
| SQL query text | XML field concatenated into SQL | Bind parameters / prepared statements. |
| XPath/XQuery | XML value builds expression source | Bind variables; keep XPath structure fixed. |
| HTML/email | Memo/description inserted into raw HTML | Context-appropriate output encoding; sanitizer if rich HTML. |
| Shell | XML field builds command string | Fixed executable + separated argv, option allowlist. |
| Templates | XML text compiled as template source | Bind named values into trusted templates. |
| File path/URL | XML decides read/write resources | Server-managed IDs, allowlists, and permissions. |
| AI/tool pipelines | XML content interpreted as instructions | Separate instructions/data; independent tool/action controls. |
| Logs/observability | XML/exceptions carry markup, newlines, or secrets | Structured logs, redaction, viewer output encoding. |

### 13.1. Successfully Parsed XML Can Still Lack Authorization

```xml
<invoice>
  <customerId>5b0e6abe-f2ec-4ac7-93a0-cee2ea12ec5a</customerId>
  <memo>Deliver during business hours</memo>
</invoice>
```

Even a valid UUID `customerId` can belong to another tenant. Parsers and schemas do not grant object read/write permissions. Endpoints must verify **authentication, tenant, and object-level authorization** before performing side effects.

### 13.2. Do Not Let Parser Errors Become Information-Disclosure Channels

An attacker can probe with varied XML and observe differing errors. The more a response describes file paths, resolver URIs, internal rules, or sensitive XML structures, the more reconnaissance it enables.

You do not have to return the exact same code for **every error**. Provide a useful client taxonomy while keeping sensitive diagnostic details inside permissioned operational channels.

### 13.3. Never Build "Error Repair" by Trying Other Parsers Until One Succeeds

Actions such as:

- Parse failed due to DTD → enable external entities.
- XSD failed to load → open all network URLs.
- Invalid XML signature → skip verification.
- SAX error → try DOM parser with defaults.
- Sanitized XML failed to parse → use original raw XML.

...all turn **error recovery** into a **security policy bypass**. Compatibility exceptions must be pre-defined with isolated parsers, dedicated privileges, and explicit tests.

## 14. Case Study: XML Invoice Import API Encountering DOCTYPE

Suppose an API accepts partner invoices:

```http
POST /api/invoices/import
Content-Type: application/xml
Authorization: Bearer <access-token>
```

Valid document:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<invoice>
  <code>INV-1001</code>
  <customerId>96f6843b-247c-46fd-89c1-177215d5e06e</customerId>
  <totalCents>150000</totalCents>
  <memo>Deliver during business hours</memo>
</invoice>
```

Another input declares an entity:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE invoice [
  <!ENTITY memo SYSTEM "file:///tmp/xml-demo-fixture.txt">
]>
<invoice>
  <code>INV-1001</code>
  <customerId>96f6843b-247c-46fd-89c1-177215d5e06e</customerId>
  <totalCents>150000</totalCents>
  <memo>&memo;</memo>
</invoice>
```

`/tmp/xml-demo-fixture.txt` is a **dummy test fixture path**, not a sensitive system file. The endpoint **needs no DTD**, so the parser must reject the document.

### 14.1. Flawed Flow: Returns 400 Yet Causes Side Effects

```text
Request -> default parser allows DTD
        -> attempts to resolve external entity
        -> throws error after accessing resource
        -> controller returns raw exception message
        -> logs raw XML + stack trace
        -> DB already partially updated
```

Problem: HTTP 400 does not prove files/networks went untouched, secrets were not leaked via logs, or business state remained unchanged.

### 14.2. Proper Flow: Reject Early, Fail Closed

```text
Authentication + input byte limit
    -> parser denies DOCTYPE/external resources
    -> rejects before touching external entity
    -> XML_UNSUPPORTED_FEATURE
    -> skips schema/business/DB writes
    -> stable public response + requestId
    -> logs minimal metadata without XML/raw exceptions
```

Illustrative response:

```json
{
  "status": 400,
  "code": "XML_UNSUPPORTED_FEATURE",
  "title": "XML contains an unsupported feature",
  "requestId": "req-demo-002"
}
```

Audit event logged:

```json
{
  "event": "xml_import_rejected",
  "requestId": "req-demo-002",
  "phase": "xml_parse",
  "errorCode": "XML_UNSUPPORTED_FEATURE",
  "parserPolicy": "deny-dtd-v2"
}
```

Fields such as `externalIoAttempts: 0` or `dbWrites: 0` should only be emitted as metrics/evidence when the system **genuinely has instrumentation**. Never hardcode zero in logs and treat it as verification.

### 14.3. Cases Requiring Explicit Policy

- **Well-formed XML failing XSD:** public schema error; do not expose internal XSDs/URIs.
- **Cross-tenant Customer ID:** reject via object-level authorization even when XML is valid.
- **Unsupported security flag on parser provider:** service unavailable and alert; never retry with an insecure parser.
- **DB unavailable after parse PASS:** rollback, generic 5xx response, no connection string leaks.
- **Client disconnect/timeout during streaming:** cancel reading, close reader/stream, never commit out-of-contract data.
- **Legacy partner genuinely requiring DTD:** isolated endpoint/parser with local allowlist resolver and quotas, never opened API-wide.

## 15. XML Error Handling Test Matrix

Tests must inspect more than response codes: measure **I/O, logs, transactions, and exception fallbacks**.

| Test Case | Expected Public Response | Required Internal Checks |
|---|---|---|
| Valid XML | Success per contract | Writes exactly one transaction; authorized data only. |
| Empty body | `XML_INVALID`/400 | Zero side effects. |
| Body exceeds byte limit | `PAYLOAD_TOO_LARGE`/413 | Transport rejects without unbounded buffering. |
| Unknown media type | `UNSUPPORTED_MEDIA_TYPE`/415 | Does not attempt parsing arbitrary formats. |
| Malformed tags | `XML_INVALID`/400 | No XML snippets/stack traces leaked. |
| Encoding error | `XML_INVALID`/400 | No fallback to permissive parser. |
| Wrong root/namespace | `XML_SCHEMA_INVALID`/422 | No arbitrary field mapping. |
| Missing/mistyped field | Schema/business error | Zero DB writes. |
| Internal DOCTYPE | `XML_UNSUPPORTED_FEATURE`/400 | Parser rejects DTD. |
| Nested internal entities | `XML_UNSUPPORTED_FEATURE`/400 | No resource-exhausting expansion. |
| External file entity | `XML_UNSUPPORTED_FEATURE`/400 | **Zero reads of fixture file**. |
| External HTTP entity | `XML_UNSUPPORTED_FEATURE`/400 | **Zero network requests sent**. |
| External parameter entity | `XML_UNSUPPORTED_FEATURE`/400 | Parameter entity/DTD not resolved. |
| External DTD subset | `XML_UNSUPPORTED_FEATURE`/400 | DTD URI not fetched. |
| Unsupported parser feature | 5xx/service unavailable | **Fails closed** and alerts; no fallback. |
| External XSD `schemaLocation` | Appropriate validation error | Does not auto-fetch XML-supplied URI. |
| External XSLT/XInclude | Appropriate processor error | No out-of-allowlist stylesheet/file loads. |
| Invalid XML signature | Validation/signature error | Does not skip signature checks. |
| Excessive depth/nodes | Limit/422/413 per contract | CPU/RAM/quotas take effect. |
| Disconnect/timeout | Request/job canceled | Reader closed, rollback, no hung jobs. |
| DB error after parse | Generic 5xx without internals | Rollback, no duplicate events. |
| XML from DB/queue | Same policy applied | Worker does not re-parse with another parser. |
| SVG/Office XML | Workflow-appropriate error | Secondary parser also blocks external resources. |
| Cross-tenant Customer ID | 403/404 per policy | Does not leak existence/unauthorized data. |
| Parser exception contains file path | Generic public error | No raw paths/URIs in response. |
| XML with newlines/markup in logs | Structured logs | No log forging or stored XSS. |
| Malformed XML retried | 4xx | Queue does not retry infinitely. |

### 15.1. Unit Tests with `pytest`

The fixtures below target `parse_invoice_xml` from Section 7:

```python
import pytest

VALID_XML = b"""
<invoice>
  <code>INV-1001</code>
  <customerId>96f6843b-247c-46fd-89c1-177215d5e06e</customerId>
  <totalCents>150000</totalCents>
  <memo>ok</memo>
</invoice>
"""

INTERNAL_ENTITY_XML = b"""
<!DOCTYPE invoice [
  <!ENTITY greeting "hello">
]>
<invoice><code>INV-1001</code><memo>&greeting;</memo></invoice>
"""

EXTERNAL_FILE_XML = b"""
<!DOCTYPE invoice [
  <!ENTITY memo SYSTEM "file:///tmp/xml-demo-fixture.txt">
]>
<invoice><code>INV-1001</code><memo>&memo;</memo></invoice>
"""

EXTERNAL_DTD_XML = b"""
<!DOCTYPE invoice SYSTEM "https://example.invalid/demo.dtd">
<invoice/>
"""

def test_valid_xml():
    data = parse_invoice_xml(VALID_XML)
    assert data.code == "INV-1001"
    assert data.total_cents == 150000

@pytest.mark.parametrize(
    "payload",
    [INTERNAL_ENTITY_XML, EXTERNAL_FILE_XML, EXTERNAL_DTD_XML],
)
def test_doctype_is_rejected(payload):
    with pytest.raises(XmlClientError) as err:
        parse_invoice_xml(payload)
    assert err.value.code == "XML_UNSUPPORTED_FEATURE"

def test_malformed_xml_is_rejected():
    with pytest.raises(XmlClientError) as err:
        parse_invoice_xml(b"<invoice><code>x</invoice>")
    assert err.value.code == "XML_INVALID"

def test_body_size_limit():
    with pytest.raises(XmlClientError) as err:
        parse_invoice_xml(b"X" * (MAX_XML_BYTES + 1))
    assert err.value.code == "PAYLOAD_TOO_LARGE"
```

These are **small fixtures in an authorized environment**; never use sensitive files or live network endpoints. Unit tests verify one function's behavior, not that every parser/layer across the system is secure.

### 15.2. Testing Public Response Schemas

```python
def test_public_problem_does_not_leak_debug_data():
    err = XmlClientError("XML_INVALID")
    response = public_xml_problem(err, "req-demo-003")

    assert response["status"] == 400
    assert response["code"] == "XML_INVALID"

    # This is only an extra smoke test; schema allowlisting is the
    # primary barrier keeping raw exceptions out.
    public_text = str(response)
    assert "Traceback" not in public_text
    assert "file://" not in public_text
    assert "/srv/" not in public_text
```

Substring assertions alone **do not prove zero data leakage**. Validate the **allowed field list** in the response and run integration tests through the global error middleware.

### 15.3. Integration Tests for Zero Unauthorized I/O

1. Use dummy fixture files, a network sandbox, or a counting mock resolver.
2. Send requests through the **real HTTP endpoint** and secondary workers/processors.
3. Verify the parser rejects DTDs **before attempting to resolve resources**. Zero resolver calls is also a good outcome.
4. Verify **zero unauthorized file reads** and zero unexpected outbound HTTP/DNS traffic.
5. Verify responses and logs omit XML bodies, URIs, file contents, and stack traces.
6. Verify zero DB writes/outbox events/file artifacts for rejected requests.
7. Test a provider that does not support a security flag; verify service-unavailable / startup failure.
8. For streaming, test timeouts, disconnects, excess nodes/depth, and rollbacks.

**Zero network requests is insufficient if `file:` reads remain possible.** Measure filesystem behavior or test explicit external-resource denial configs.

### 15.4. Bounded Resource-Exhaustion Tests

Never run heavy payloads on shared infrastructure. Use tiny files and low test quotas to verify:

- DTDs/entity expansion are prohibited upfront.
- Body limits apply at transport, not only after buffering.
- Parser node/depth/attribute/text/time limits work.
- Concurrency caps, cleanup/rollbacks, and non-infinite retries work.
- Safe error responses return when a job times out or throws.

## 16. Telemetry and Operations When XML Errors Spike

Rising XML error rates can stem from partner format changes or XXE probing. Monitor enough to investigate without turning telemetry into an XML-disclosure channel.

| Metric | Meaning |
|---|---|
| `xml_requests_total` | Total XML requests per endpoint. |
| `xml_rejected_total{code}` | Rejected requests by stable error code. |
| `xml_parser_config_failure_total` | Security feature/provider failures — high-priority alert. |
| `xml_parse_duration_ms` | Parser latency, spotting anomalies. |
| `xml_input_bytes` | Input size. |
| `xml_job_timeout_total` | Jobs exceeding quotas/timeouts. |
| `xml_external_resolver_calls_total` | Resolver invocations, if instrumented. |
| `xml_import_rollback_total` | Transactions rolled back on import failure. |

Never use raw XML, arbitrary URIs, exception text, or client input as **metric labels**, which creates high cardinality and PII leaks. Keep `code`/`phase` as stable enums.

### 16.1. Responding to Alert Groups

- **High malformed XML:** check partner format/encoding; never enable DTDs to "accept more".
- **High DOCTYPE/entity errors:** investigate sender source, consider rate limits and contract outreach; never log raw payloads.
- **Security config failures:** fail closed, audit runtime/provider updates, alert immediately.
- **CPU/memory/time spikes:** review depth/size/streaming quotas, concurrency, and parser algorithms.
- **Unexpected external I/O:** follow incident investigation procedures, restrict affected paths, and assess impact.

Adding a fixed artificial delay to parser errors is not a defense against **blind XXE**. The right defense is **preventing the parser from accessing unapproved resources**.

## 17. Misconceptions That Turn Error Handling into a Vulnerability

### "Catching all exceptions is enough against XXE"

Incorrect. A parser can resolve an external entity successfully **without throwing an error**; `try/catch` does not replace prohibiting DTDs/external resources.

### "Returning HTTP 400 means zero side effects occurred"

Incorrect. The parser/validator may have already read a file or sent a network request; the service may also have written to the DB before hitting a bad element.

### "SAX `ErrorHandler` automatically prevents entity resolution"

Incorrect. `ErrorHandler` manages diagnostics, whereas **entity resolvers and parser features** control resource loading. Entity resolution can occur before the error handler is called.

### "Ignoring unsupported security flags helps availability"

When a mandatory flag fails to apply, parsing with weak defaults is a **security downgrade**. Fail closed, switch providers or fix the config, and test on the real runtime.

### "Not logging the XML body is enough for safety"

Insufficient. `exception.message`, `systemId`, URIs, file paths, stack traces, metric labels, or log dashboards can still leak data.

### "DTD and XSD are standards, so enable them by default"

A feature being part of the XML standard does not mean business APIs should let clients specify files/URIs. Prohibit what is unneeded; for legacy exceptions, maintain dedicated allowlist resolvers and quotas.

### "XML from queues or databases is trusted"

Its origin may still be user/partner input. Workers must harden **their own parsers**, never trusting XML simply because it was stored.

### "XML was parsed safely once, so no re-checks are needed"

A downstream parser in XSLT, XInclude, SVG, Office, XML signatures, or PDF pipelines can have different defaults. Every processor/resource resolver is a separate boundary.

### "Because line/column is helpful, expose the full exception to callers"

Positions can be useful without raw XML excerpts, URIs, internal paths, or stack traces. Use an allowlisted response schema with safe messages.

### "Malformed XML should be retried until it succeeds"

Syntax errors, prohibited DTDs, and bad schemas usually **cannot heal via retries**. In queues, separate non-retryable 4xx inputs from transient dependency errors; use backoff and idempotency when retrying.

## 18. Code Review and Operations Checklist

- [ ] Inventoried all XML parsers/processors in endpoints, workers, SOAP/RSS/SVG/Office, XSLT/XInclude/XSD, and secondary libraries.
- [ ] Tested actual parsers/providers/versions rather than relying on unverified defaults.
- [ ] XML not needing DTDs **rejects DOCTYPE**, external entities, and external resource loading.
- [ ] Unsupported mandatory settings **fail closed**; no catch/ignore or weak-parser retries.
- [ ] Enforced transport body-byte limits and appropriate node/depth/text/time/CPU/RAM/concurrency quotas.
- [ ] Error codes distinguish malformed, security policy, schema, business, authorization, and infrastructure errors.
- [ ] Responses contain only public allowlisted fields and stable status/code/requestId; zero raw XML, exceptions, file paths, URIs, or stack traces.
- [ ] Global error middleware adheres to the response contract without returning debug data if a controller misses an exception.
- [ ] Structured logs omit raw XML/user-provided URIs/exceptions from uncontrolled logs/metrics/dashboards.
- [ ] Instrumentation/tests verify **zero unauthorized file/network access**, not merely HTTP status codes.
- [ ] XSDs/stylesheets are server-selected; validation failures never auto-fetch XML-supplied URLs.
- [ ] Legacy DTD resolvers use allowlists with zero unrestricted fallback.
- [ ] Downstream parsers do not re-parse raw XML with unknown settings.
- [ ] Schema validation verifies namespaces, elements/attributes, cardinality, formats, and value ranges.
- [ ] Object-level authorization/tenant/permissions operate independently of XML validity.
- [ ] Atomic imports never commit mid-parse; rollbacks/outboxes/idempotency are in place.
- [ ] Readers/streams/jobs clean up on errors, client disconnects, or timeouts.
- [ ] XML values flowing into XPath/SQL/HTML/shell/templates/AI are defended per **downstream sink**.
- [ ] Unit tests cover malformed XML, DTDs, entities, external DTDs, schemas, body limits, public errors, and config failures.
- [ ] Integration tests run on real providers/runtimes and secondary processors, observing I/O and side effects.
- [ ] Telemetry alerts on parser configuration failures, violation spikes, and unexpected external I/O.
- [ ] Parser/framework versions, security defaults, and retry behavior are reviewed prior to deployment.

## 19. Self-Assessment Exercises

### Exercise A — Falling Back to Another Parser

```python
try:
    return secure_parse(xml_bytes)
except Exception:
    return legacy_parse(xml_bytes)
```

**Question:** Why is this a security vulnerability?

**Answer:** XML rejected due to DTDs/entities/quotas can be routed to a weaker parser. That is a **downgrade**. Classify errors properly and fail closed; if legacy formats must be supported, isolate a dedicated reviewed flow with an allowlist resolver and quotas.

### Exercise B — Exposing `SAXParseException`

```java
catch (SAXParseException e) {
    return response400(e.getMessage());
}
```

**Question:** What could leak?

**Answer:** The parser message can contain XML fragments, URIs, `systemId`/file paths, or runtime details. Return a stable code like `XML_INVALID` and a request ID; keep internal diagnostics permissioned and data-minimized.

### Exercise C — XSD Fails, So Fetch Client URL

XML has `xsi:schemaLocation` containing a client-chosen URI. The validator reports a schema error, and the developer proposes fetching that URI to retry.

**Answer:** That creates external resource access/SSRF via error recovery. Use only server-managed schemas, restrict external access, and use allowlist resolvers.

### Exercise D — 99 Records Written, Final Record Errors

In a 100-record XML batch, the service commits the first 99 records, hits a schema error on the last record, and returns 400.

**Answer:** State and response are inconsistent, and retries can cause duplicates. For atomic contracts, validate everything first and commit in a transaction; for partial imports, define per-record status and idempotency upfront.

### Exercise E — No File Content Returned, So Zero XXE?

The parser has external DTDs enabled, yet the API returns a generic error containing no file content.

**Answer:** Insufficient. **Blind XXE/SSRF** via file/network access may still have occurred. Lock down external resolution and verify zero unauthorized I/O.

### Exercise F — Secondary SDK Reports Missing DTD

An XML-processing SDK in report generation errors with "unable to resolve external DTD". A developer proposes catching it and running the SDK with broader network access.

**Answer:** Inspect the SDK/parser and DTD requirement, then configure a deny-all resolver or trusted DTD allowlist. Never open broad networking or skip security validation just to make the report succeed.

## Key Takeaways

**Secure XML error handling is more than `try/catch` around an XML parser.** Before parsing, enforce body limits and configure parsers/processors to **reject DTDs, external entities, and external resource access** when unneeded. When a mandatory security feature fails, **fail closed**; never retry with a weaker parser.

When errors occur, separate **syntax/policy/schema/business/authorization** errors from **infrastructure failures**. Responses should return only stable info, leaking no XML, URIs, file paths, or stack traces. Log minimal metadata, retain request IDs, and audit appropriately. Errors must leave zero unintended **external I/O**, database writes, or side effects.

Finally, parsed XML remains untrusted data at SQL, XPath, HTML, shell, template, or AI tool boundaries. **Invalid or policy-rejected XML must never weaken parser policies, leak internal data, or leave half-finished business state.**
