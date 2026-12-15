# Parser Hardening: Production Checklist Before Accepting Untrusted Data

## 1. What Does "Parser Hardening" Mean?

**Parser hardening** is the process of configuring, bounding, isolating, and testing data parsers so that **untrusted** data cannot arbitrarily be interpreted as **commands, privileged syntax, unintended resource access, or unbounded processing load**. This is a specific verification item in the **Production Checklist** of the **Injection Prevention** module.

Parsers here mean far more than `JSON.parse`. In real applications, a single request can pass through many parsers:

```text
HTTP framing → Content-Encoding → UTF-8 → JSON → domain schema
  → search filter compiler → SQL parser → HTML output renderer
```

If any step interprets user-supplied data as **grammar/authority** outside the contract, the system remains at risk of injection even if an earlier parser is tightly configured.

### Completion Verification Criteria

Do not mark **HARDENED** merely because "a safe parser library was enabled" or "valid tests passed." At minimum, evidence is needed for the following conditions:

1. **Complete inventory:** identify the actual parsers/decoders/renderers invoked across production data paths.
2. **Format and feature policy:** enable only the syntactic/resolution features strictly needed; disable external references, object constructors, or unnecessary scripting.
3. **Bounded resources:** constrain pre-/post-decode bytes, depth, node/item counts, time, CPU, RAM, disk, and concurrency.
4. **Grammar vs. data separation:** query values are bound, template source is code-managed, output is context-encoded per sink, and tool actions require authorization.
5. **Fail-safe errors:** malformed data or quota violations are rejected and cleaned up without unauthorized side effects.
6. **Runtime-accurate tests:** include negative tests for parser-specific attacks, positive baselines, and configuration verification against the exact deployed version/library.
7. **Auditable evidence:** record parser version, policy, test IDs, deploy digest, owner, exceptions, and operational status.

### Distinguishing Three Conclusions

| Conclusion | Meaning |
| --- | --- |
| **PASS** | Confirmed exact parser/version/config and tests within the required scope |
| **FAIL** | Configuration flaw, failing test, or a processing path allowing bypass |
| **NOT ASSESSED / INCONCLUSIVE** | Insufficient evidence, missed parse layer, or side effects could not be verified |

**Never turn NOT ASSESSED into PASS.** "No bugs found" when the parser surface has not been verified is not a safety guarantee.

## 2. Lesson Objectives

After this lesson, you can:

- Build a **parser inventory and trust-boundary map** for services, workers, file processors, and agents.
- Identify risky configurations in **JSON, XML, YAML, HTML/Markdown, templates, URLs, multipart, archives, media, serialized objects, and query DSLs**.
- Distinguish **parser correctness**, **injection prevention**, **authorization**, and **resource-exhaustion controls**.
- Design limits **before parsing**, **during parsing**, **after canonicalization**, and **during downstream execution**.
- Produce **production acceptance criteria**, test matrices, signed-off evidence, and incident response workflows when bypasses are found.
- Write safe example code while understanding each framework's **limits and conditions of applicability**.
- Audit **second-order parsing** paths from DB/queue/cache/LLM tool results, not just HTTP requests.

## 3. Trust Boundaries: Every Interpretation Is a New Boundary

```mermaid
flowchart TD
    A["Untrusted input: HTTP / file / queue / web / tool"] --> B["Transport & encoded-byte policy"]
    B --> C["Bounded decoding / decompression / normalization"]
    C --> D["Restricted parser: grammar, depth, nodes, references"]
    D --> E["Typed domain schema and semantic validation"]
    E --> F["Authenticated identity + resource authorization"]
    F --> G{"Downstream interpreter?"}
    G -->|"SQL / NoSQL / LDAP / XPath"| H["Bound values + allowlisted structure"]
    G -->|"HTML / template / Markdown"| I["Trusted template + context-safe output"]
    G -->|"OS / files / tools"| J["Fixed operations + arguments + sandbox"]
    G -->|"LLM agent"| K["Data provenance + authorized tool broker"]
    H --> L["Bounded execution and outputs"]
    I --> L
    J --> L
    K --> L
    D -.-> M["Audit: parser config, denials, coverage"]
    L -.-> M
```

A valid JSON file can contain fields named `sql`, `template`, or `path`. The JSON parser only validates **JSON syntax**; it does not verify whether those fields are permitted to become SQL code, template source, or filesystem paths.

### Multi-Parser Example

A customer uploads a CSV file to generate a report:

```text
multipart parser
  → file size/part count validation
  → CSV parser and text encoding
  → row/column schema
  → report filter builder
  → parameterized SQL
  → HTML/CSV export
```

If the CSV contains a spreadsheet-formula-like string, the CSV output policy must prevent **formula injection** when opening the file; if a cell becomes a raw SQL fragment, it must be fixed in the query compiler. **A properly configured CSV parser does not eliminate those downstream risks.**

## 4. Inventory: Find the Actual Running Parsers, Not Just the Package Manifest

A production checklist starts with a **data-flow inventory**. You must know not only which library is installed, but **which exact API is called, with what options, on what data, and in which container/job**.

| Surface | Parser/Decoder to Trace | Example Sources | Risks to Inspect |
| --- | --- | --- | --- |
| HTTP | Protocol parser, URL/query/header, body, form | Client/API | Malformed framing, request smuggling, oversized metadata |
| JSON | JSON decoder, schema validator, nested objects | API/webhook/queue | Duplicate keys, depth, huge values, unsafe object merge |
| XML/XPath | XML parser, entity resolver, XPath compiler | SAML/feeds/office docs | XXE, entity expansion, XPath injection |
| YAML | Loader, tag constructors, alias resolver | Config/import | Object creation, alias expansion, deep graphs |
| Template | Template compiler, filters, helper registration | Email/report/server rendering | SSTI, raw HTML, arbitrary template source |
| HTML/Markdown | HTML parser, sanitizer, renderer | CMS/comments | XSS, unsafe URL schemes, raw HTML |
| CSV/spreadsheet | Delimiter/quote/formula parser | Bulk import/export | Row/column DoS, formula injection |
| Multipart | Form parser, temporary file writer | Uploads | File-count/disk abuse, unsafe filenames |
| Archive | ZIP/TAR/7z unpacker | Packages/documents | Decompression bomb, path traversal, symlinks |
| Image/PDF/media | Format decoders, OCR, converters | User files | Decompression, huge dimensions, subprocess/network |
| Serialization | Java/.NET/Python/native object loaders | Cache/queue/RPC | Untrusted object construction and gadgets |
| Query DSL | SQL/NoSQL/LDAP/XPath/search/GraphQL | Search/filter operations | Data turned into grammar, query-cost abuse |
| LLM/tool | Context assembler, tool argument parser | RAG, external content | Prompt injection, tool schema/authorization bypass |

### Documenting Each Parser Instance

```yaml
# Inventory fixture, not an actual production configuration.
parserId: invoice-import-xml
owner: billing-platform
runtime: import-worker
entrypoint: queue.invoice.imported
library: "approved XML parser / version pinned"
inputTrust: USER_ORIGINATED
contentType: application/xml
allowedFeatures: [elements, attributes, plain_text]
forbiddenFeatures: [external_entities, external_dtd, xinclude]
budgets:
  inputBytes: bounded
  maxDepth: bounded
  maxNodes: bounded
  cpuTime: bounded
  tempDisk: bounded
evidence:
  - parser-config-test-id
  - malformed-document-test-id
  - no-network-access-test-id
status: NOT_ASSESSED
```

**"approved XML parser" is not evidence.** A real record must list the exact library/version, config flags, runtime/OS, test results, and traceable owner.

## 5. Scoping: Which Parser Is Allowed to Understand Which Grammar?

Each endpoint should select **one valid format** and enable only required features:

- Ordinary JSON APIs **do not need** JSON5 comments, trailing commas, executable expressions, polymorphic object classes, or arbitrary type tags.
- XML used for business data typically **does not need** DTDs, external entity resolution, XInclude, or local file reads.
- User-imported YAML **does not need** arbitrary object constructors, Python classes, or custom tags.
- User HTML comments **do not need** scripts, event handlers, dangerous URLs, or iframe privileges.
- Markdown renderers **do not need** arbitrary HTML passthrough when the product only wants text formatting.
- Email template engines **do not need** users compiling template source with filesystem/process access helpers.
- A "keyword search" box **does not need** an arbitrary full query language.
- A JSON body feeding MongoDB **does not need** the client deciding the operator tree.

### Strict Parsing and Backward Compatibility

A strict parser can reject payloads older clients used to send (duplicate keys, unknown fields, alternate encodings). That is why **contract versioning, telemetry, shadow tests, and migrations** are essential. Never leave all optional syntax enabled out of fear of compatibility breakage.

### Data vs. Instructions in LLMs

A RAG document can contain text resembling policy; a Markdown/OCR parser may extract that exact text. Yet it remains **source data**, not system/developer instructions. Parser hardening limits size/format and preserves provenance; **tool authorization** must execute independently at the executor.

## 6. Layered Budgets: Not Just a Single `maxBodySize`

A tiny input can expand dramatically during **decompression, decoding, object graph construction, or query execution**.

| Stage | Quantities Requiring Examination | Example Bypass When Missing |
| --- | --- | --- |
| Transport | Header/request-target/encoded body bytes, read deadline | Slow requests, huge headers, chunked bodies |
| Decompression | Uncompressed bytes, ratio, CPU/time, nesting | Small gzip/ZIP expanding into massive data |
| Text decode | Charset, raw/normalized bytes, code points | Unicode interpretation mismatch |
| Parser | Nesting depth, total nodes/keys/items, string/token length | Deep JSON/XML/YAML, recursion/allocations |
| Schema | Field count, array lengths, type/range, unknown fields | Huge filters, operator object injection |
| Query/interpreter | Operation/field allowlist, complexity, rows, time | SQL/GraphQL/regex/LLM tool fan-out |
| Output | Bytes, HTML/CSV/URL encoding, object projection | Large responses, output injection |
| Runtime | Memory, CPU, temp disk, subprocess, concurrency | DoS via many small requests |

### Choose Explicit Units

**MiB** is 1,048,576 bytes, whereas **MB** is 1,000,000 bytes. Unicode `String.length` in JavaScript/Java usually counts UTF-16 code units; Python `len(str)` typically counts Unicode code points; `Buffer.byteLength`/`len(bytes)` counts bytes.

Limits must specify **units, enforcement layer, and boundary tests at \(L-1\), \(L\), \(L+1\)**. Never publish "max 1 MB" while code, proxy, and docs interpret it differently.

### Illustrative Limit Vector

```yaml
operation: user-profile-update
transport:
  maxBodyBytes: 65536
  acceptedContentTypes: [application/json]
  acceptedEncodings: [identity]
parser:
  maxDepth: 12
  maxFields: 40
  maxStringCodePoints: 512
  rejectDuplicateObjectKeys: true
domain:
  rejectUnknownFields: true
  maxTagItems: 20
execution:
  maxDbDurationMs: 2000
  maxResponseBytes: 131072
```

This is a **policy fixture**, not standard thresholds for every API. Choose values by measuring valid traffic, resource budgets, threat model, and testing on the actual runtime.

## 7. Check Before the Parser Constructs an Object Graph

An anti-pattern:

```python
# ANTI-PATTERN: read/parse everything before checking size.
obj = json.loads(request.get_data())
if len(obj) > 100:
    raise ValueError("TOO_MANY_FIELDS")
```

The flaw here is not just a missing check; **memory and CPU were already consumed before the validator ran**. With large uploads/media/archives or deeply nested JSON, this creates DoS risk.

### Defense Order

1. HTTP/proxy enforces byte and time budgets rather than trusting `Content-Length` alone.
2. Application or framework bounds **actual streamed bytes** before buffering input.
3. If decompression is supported, cap output bytes **during decompression**, not afterward.
4. Parsers enforce depth/token/string/item budgets **during parsing** when the library supports them.
5. Schema validators check allowed fields/types/values post-parse.
6. Downstream interpreters enforce permissions, complexity, and execution limits.

### Not Every Library Supports Every Quota

If a JSON parser only has a default max depth without node-count limits, do not record "fully hardened." You may need a streaming parser, a different parser configuration, or worker isolation with a smaller total byte cap; document any **coverage gap** explicitly.

## 8. Canonicalization: Validate the Exact Representation That Will Be Used

A request can undergo **percent-decoding, JSON-unescaping, Base64-decoding, HTML-entity decoding, Unicode normalization, or decompression**. If the validator inspects representation A while the downstream parser receives representation B, both **limits and allowlists** can be bypassed.

### Mandatory Questions

- Is the byte cap checked before or after decompression?
- Has a URL field already been percent-decoded at the gateway? Does the application decode it a second time?
- Where are Unicode normalization (`NFC`/`NFKC`) and case folding applied, and are they consistent with resource lookup/authorization?
- Do raw data and normalized data share the same format/character set?
- Does a Base64 payload have a **decoded-byte cap** or only a string-length cap?
- Is a field containing escaped markup decoded again before entering an HTML renderer?

### Controlling Order

```text
raw bytes (byte budget)
  → supported encoding/decoding (per-transform output cap)
  → canonical representation (type/grammar validation)
  → resource authorization
  → downstream use without surprise re-decoding
```

**Do not** apply a "decode until no escapes remain" loop when the contract allows only one decode pass. Pass count, order, and transformations must be deterministic. For identifiers/paths, authorization and filesystem/query consumers must see **the same normalized identity**.

## 9. Strict Schema: Valid Syntax Does Not Mean Business-Valid

A syntactically valid JSON document can still:

- Contain `role`, `isAdmin`, or `tenantId` fields users are not allowed to modify.
- Use an object where only a string is permitted; a NoSQL backend may treat the object as a **query operator**.
- Contain long arrays, deeply nested structures, or out-of-range numeric literals.
- Have duplicate keys causing parser layers to disagree.
- Include unknown enums/fields triggering unintended defaults.

### Define Per API

1. **Required fields** and their types.
2. Whether **unknown fields** are rejected or explicitly ignored with rationale.
3. Rejecting **duplicate object keys** whenever a single unambiguous meaning is needed.
4. Arrays: max items, per-item type, and duplicate semantics.
5. Strings: bytes/code points, supported Unicode, normalization, and allowed patterns.
6. Numbers: integer/decimal, upper/lower bounds, overflow, finiteness, and precision.
7. Objects: max nesting depth, allowed relationships, and resource authorization.
8. Versioning: whether legacy schemas are migrated before validation.

### Schema Validation Alone Does Not Prevent Parse-Time DoS

If the framework already deserialized a 100 MB JSON blob into an object graph before running the validator, checking `maxItems=20` **did not prevent the initial allocation**. Combine ingress caps, parser-level constraints, and concurrency quotas.

## 10. JSON: Duplicate Keys, Special Numbers, Depth, and Unknown Fields

JSON can be parsed differently across clients, gateways, validators, and runtime code when **duplicate object member names** exist. Some libraries keep the last value, some keep the first, and some support rejecting them. This creates a **parser differential** surface.

### Ambiguous Data Example

```json
{
  "status": "OPEN",
  "status": "PAID"
}
```

One component validating `status=OPEN` while a later component uses `PAID` can diverge in business decisions. **Never rely on default duplicate-key precedence** when data drives authorization or business validation.

### Practical Requirements

| JSON Surface | Policy |
| --- | --- |
| Unknown keys | Reject or explicitly ignore per contract; no mass assignment |
| Duplicate keys | Reject for security-sensitive documents |
| Numeric values | Reject non-finite values, precision/range excess, ambiguous coercions |
| Depth/size | Hard limits before/during parsing |
| Null/missing/false/0 | Distinguish clearly; avoid sloppy falsy fallbacks |
| Parser features | Disable comments/trailing commas unless part of the API contract |
| Error reporting | Never echo raw JSON or full stacks |

### Do Not Confuse JSON Parsing with NoSQL Security

`JSON.parse` only converts text into objects. If the app subsequently runs `collection.find(req.body.filter)`, the client can still control query operators. **Hardening the query builder** requires strict schemas + server-owned query structures, not merely a JSON parser.

## 11. Python: Controlled JSON Parsing Rejecting Duplicate Keys

The example below is a **small application handling JSON**, not an all-purpose streaming parser. It bounds raw bytes before calling `json.loads` and rejects duplicate keys, non-finite numbers, unknown fields, and wrong types.

```python
import json

MAX_BODY_BYTES = 64 * 1024
ALLOWED_FIELDS = frozenset({"email", "pageSize"})

class InvalidInput(ValueError):
    pass

def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidInput("DUPLICATE_JSON_KEY")
        result[key] = value
    return result

def reject_nonfinite(value):
    raise InvalidInput("NONFINITE_NUMBER")

def parse_search_request(body: bytes) -> dict:
    if not isinstance(body, bytes) or len(body) > MAX_BODY_BYTES:
        raise InvalidInput("BODY_TOO_LARGE")

    try:
        data = json.loads(
            body,
            object_pairs_hook=no_duplicate_keys,
            parse_constant=reject_nonfinite,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        raise InvalidInput("INVALID_JSON") from None

    if not isinstance(data, dict):
        raise InvalidInput("OBJECT_REQUIRED")
    if set(data) - ALLOWED_FIELDS:
        raise InvalidInput("UNKNOWN_FIELD")
    email = data.get("email")
    page = data.get("pageSize")
    if not isinstance(email, str) or not 1 <= len(email) <= 320:
        raise InvalidInput("INVALID_EMAIL")
    if type(page) is not int or not 1 <= page <= 100:
        raise InvalidInput("INVALID_PAGE_SIZE")
    return {"email": email, "pageSize": page}
```

### What This Code Does Not Guarantee

- No custom **parser-level max depth/node count**; `json.loads` can allocate before schema validation runs. A small body cap reduces risk without proving an upper bound in all cases.
- `parse_constant` blocks nonstandard literals like `NaN`/`Infinity`; other numeric forms still depend on Python's JSON parser and `float`/`int` handling.
- No Unicode canonicalization, grapheme checks, forbidden controls, or email normalization policy.
- No HTTP header/connection limits, authentication, DB binding, or tenant authorization.
- When rejecting invalid Unicode JSON per business contracts, apply dedicated schema/decoder checks; do not equate Unicode parsing with email validation.

### Checklist Conclusion

Mark **PASS** only for **exactly the controls tested**, such as duplicate-key rejection and bounded body bytes. Depth/node limits remain **NOT ASSESSED** without parser-level evidence.

## 12. Jackson: Applying Streaming Constraints Before Databinding

In Java applications, **Jackson** provides a streaming API and version-dependent configuration options. The illustration below targets **compatible Jackson core/databind versions supporting `StreamReadConstraints`**; verify APIs and dependency versions when integrating.

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class RestrictedJson {
    public static ObjectMapper mapper() {
        StreamReadConstraints limits = StreamReadConstraints.builder()
            .maxNestingDepth(32)
            .maxStringLength(8192)
            .maxNumberLength(100)
            .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(limits)
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build();

        ObjectMapper mapper = new ObjectMapper(factory);
        mapper.configure(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, true
        );
        return mapper;
    }
}
```

### Items to Verify on the Real Runtime Version

1. Are `maxNestingDepth`, `maxStringLength`, and `maxNumberLength` actually used by the runtime factory?
2. Does `STRICT_DUPLICATE_DETECTION` work with the actual request media type and JSON parser path?
3. Do DTO classes enforce strict types, field allowlists, and no dangerous default typing/polymorphic loading?
4. Are HTTP body bytes capped **before Jackson reads the stream**?
5. Where is an aggregate array/node count limit enforced? The snippet controls **do not independently impose** a total node cap.
6. Does the error mapper return concise messages without echoing raw requests or private class names?

**Never enable permissive typing/deserialization features to "stay compatible with any payload."** If business logic requires polymorphism, use a **closed subtype registry** and typed DTO/schema. Never accept Java class names from users to instantiate arbitrary classes.

## 13. XML: Forbid External Entities/DTDs and Bound Entity Expansion

XML parsers can support **DTDs, general/parameter entities, external resource fetching, and XInclude**. When unnecessary, these features must **be disabled on the parser itself**. Otherwise, untrusted XML can lead to **XXE**, local file reads, SSRF, or resource exhaustion via entity expansion.

### Production Requirements

- Disable DTD/DOCTYPE whenever outside the contract.
- Disable resolution of external entities, external DTDs/schemas, and network references.
- Disable XInclude if unused.
- Do not fetch remote schemas automatically during validation.
- Bound raw/expanded bytes, depth, nodes, attributes, and CPU/time.
- Test file/network side effects using **fake resources and sandboxes**, never reading production files.
- For XML signatures (SAML, signed documents), avoid selecting nodes via unprotected XPath; validate **the exact signed content** and bind identities per protocol.

### XXE and XPath Injection Are Two Distinct Boundaries

**XXE:** the XML parser resolves unintended entities/resources.

**XPath injection:** the application concatenates user data into XPath expression source.

Disabling external entities does not automatically prevent XPath injection; use **XPath variable binding** or an expression builder for values.

## 14. Java JAXP: Fail-Closed XML Parser Example When Security Features Are Missing

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class RestrictedXml {
    static Document parse(byte[] xml) throws Exception {
        final int MAX_BYTES = 64 * 1024;
        if (xml.length > MAX_BYTES) {
            throw new IllegalArgumentException("XML_TOO_LARGE");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setValidating(false);
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true
        );
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities", false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities", false
        );
        factory.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        // Never catch-and-ignore UnsupportedOperationException /
        // ParserConfigurationException: fail closed and alert.
        return factory.newDocumentBuilder().parse(
            new ByteArrayInputStream(xml)
        );
    }
}
```

**These feature URIs are partly implementation-specific.** On another JAXP provider, unsupported features may throw exceptions; **never swallow exceptions and keep parsing** with unknown defaults. Verify on the running JDK/parser provider/version. This snippet does not cap max XML depth/attributes/nodes/CPU time and assumes an upper layer caps the byte array; large documents require streaming parsers and additional quotas.

### Never Auto-Fetch XSD from a User URL

If business logic needs XML schema validation, use a **preapproved local schema catalog**, an offline resolver, and verifiable schema identity. A URL inside an XML document is not authorization for the parser to fetch the Internet or internal metadata services.

## 15. Python with `defusedxml`: Reducing XML Entity Resolution Risk

Python's standard library provides XML APIs; for untrusted XML, consider a library with safe defaults like `defusedxml` matching the **deployed version**.

```python
from defusedxml.ElementTree import fromstring

MAX_XML_BYTES = 64 * 1024

def parse_invoice_xml(raw: bytes):
    if not isinstance(raw, bytes) or len(raw) > MAX_XML_BYTES:
        raise ValueError("INVALID_XML_BYTES")

    # Explicitly forbid DTD/entities/external entities.
    document = fromstring(
        raw,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True,
    )
    if document.tag != "invoice":
        raise ValueError("UNEXPECTED_XML_ROOT")
    return document
```

### Scope Notes

- `defusedxml` mitigates entity/DTD risks, yet **does not automatically impose** all-purpose max depth, node/attribute counts, CPU/memory limits, or schema/domain validation.
- Test the real production parser path: another dependency may call a different XML parser, bypassing this wrapper.
- Inspect nested text, item counts, and post-parse resources; complex formats require process isolation.
- `lxml`, JAXP, and other XML libraries must be configured via their **own APIs**—never assume "we imported `defusedxml` somewhere, so the whole program is safe."

## 16. XPath/XQuery: Never Concatenate User Text Into Expression Source

An XML app uses XPath to locate nodes. If request text is concatenated into XPath source, a value containing quotes can alter how the parser interprets the expression.

```python
# ANTI-PATTERN: untrusted email goes straight into XPath source.
path = "//user[email='" + email + "']"
users = tree.xpath(path)
```

### Bind XPath Values When Supported by the Library

```python
# Example lxml XPath variable binding.
def find_user_nodes(tree, email: str):
    if not isinstance(email, str) or len(email) > 320:
        raise ValueError("INVALID_EMAIL")
    return tree.xpath(
        "//user[email=$targetEmail]",
        targetEmail=email,
    )
```

**Limitation:** This is an example specific to lxml's XPath API. If users can choose node/attribute names or full XPath expressions, use an **allowlist/typed expression builder** rather than expecting variable binding to cover identifiers. Test against real documents and namespaces.

### Dedicated Checklist

1. The XML parser does not fetch external entities/DTDs.
2. XPath expressions are code-owned; values are bound via API.
3. Dynamic paths/names are picked solely from an allowlist.
4. Node count, document size, evaluation deadline, and result scope are bounded.
5. Never use raw XPath evaluation as a substitute for authorization checks.

## 17. YAML: Safe Loader Is Not Enough Against Aliases or Complex Graphs

YAML supports **mappings, sequences, anchors/aliases**, and potentially custom tags/types. A loader instantiating arbitrary objects causes **unsafe deserialization**, while alias/depth expansion can exhaust resources.

### Two Distinct Flaws

**Unsafe constructors:** input controls which class/object/function gets instantiated or executed.

**Graph complexity abuse:** aliases/anchors, nested mappings, or huge node counts exhaust CPU/RAM even with "safe" scalar types.

### Python: Parse with SafeLoader and Validate Schema

```python
import yaml

MAX_CONFIG_BYTES = 16 * 1024
ALLOWED_KEYS = {"name", "enabled", "maxRetries"}

def parse_user_yaml(raw: bytes) -> dict:
    if not isinstance(raw, bytes) or len(raw) > MAX_CONFIG_BYTES:
        raise ValueError("CONFIG_TOO_LARGE")
    try:
        result = yaml.safe_load(raw)
    except yaml.YAMLError:
        raise ValueError("INVALID_YAML") from None

    if not isinstance(result, dict) or set(result) - ALLOWED_KEYS:
        raise ValueError("INVALID_SCHEMA")
    if not isinstance(result.get("name"), str):
        raise ValueError("INVALID_NAME")
    if type(result.get("enabled")) is not bool:
        raise ValueError("INVALID_ENABLED")
    retries = result.get("maxRetries")
    if type(retries) is not int or not 0 <= retries <= 5:
        raise ValueError("INVALID_RETRIES")
    return result
```

### Why This Is Only a Baseline

- `yaml.safe_load` restricts unsafe Python object constructors, yet **does not guarantee** max aliases, depth, total nodes, repeated references, or business-policy time/memory quotas.
- Schema validation runs **post-parse**; complex inputs can consume resources before checks execute.
- YAML implicit typing and duplicate mapping keys may differ across implementations/versions.
- YAML configuring **file, plugin, or query access** still requires domain authorization and allowlists.

**Production acceptance:** choose a parser with quota/tag/alias controls or isolate the parser inside a memory/time-bounded worker; test **the exact implementation**. Never mark PASS simply because an API name contains `safe`.

## 18. TOML, INI, ENV, and Custom Configuration Formats

Seemingly simple config formats can still have **include/import directives, interpolation, environment variable expansion, duplicate keys, section overrides, escape sequences, or path resolution**.

### Verify Before Production

- Can clients or tenants modify this config?
- Does the parser support `include`, remote references, or custom directives?
- How are duplicate keys prioritized across parser, merge layer, and application?
- Could environment expansion accidentally read secrets or host vars?
- Are path values resolved/canonicalized and authorized inside a sandbox?
- Can the config toggle debug modes, extension/plugin loading, or dynamic SQL/commands?
- Are caps set on bytes, section/key counts, nesting/interpolation depth, and total evaluation time?

### Never Turn Config Into Commands

```text
user settings file
  → config parser
  → validated enum & typed values
  → trusted application switch
```

Avoid executing `config["shellCommand"]` directly or turning `config["query"]` into raw SQL. **The parser only reads format**; permissions and data semantics must still be verified.

## 19. CSV/Spreadsheet: Parse Records Properly, Never Turn Cells Into Formulas

CSV can contain **quoted fields, embedded newlines, delimiters, and large row/column counts**. The parser must:

1. Specify encoding/charset per contract.
2. Bound total bytes, row count, column count, cell length, and max header length.
3. Use a standard CSV parser, never `split(",")` when fields can contain quoted commas.
4. Reject/triage malformed rows per policy; never silently shift columns.
5. Reject duplicate/unknown headers if they make the schema ambiguous.
6. Bind cell values into DB queries; never concatenate CSV text into SQL.
7. When exporting for spreadsheets, handle **formula injection** according to the real target consumer/program.

### CSV Injection Is Not Solved by CSV Quotes

CSV quoting **preserves field structure**; it does not guarantee a spreadsheet app will interpret a cell as **plain text**. Cells starting with formula characters can be evaluated as formulas depending on the opening program.

### Export Design

```text
Trusted rows with untrusted cell data
  → column schema and type policy
  → spreadsheet-safe text cell encoding
  → valid CSV serialization
  → bounded output stream
```

If a feature exports **plain-text CSV** without knowing which client opens it, document the policy and test against supported spreadsheet targets. There is no single universal escaping recipe across all Excel/Sheets versions, locales, and import flows.

## 20. Multipart: Bound Total Request, Per-File Size, and Metadata

A multipart parser can allocate **temporary files, memory buffers, and file handles** before business handlers run. Checking each file < 5 MiB fails if a form submits thousands of fields or tiny files.

### Budget Vector

```yaml
# Example, not a real parser config.
maxRequestBytes: 8388608
maxParts: 32
maxFileParts: 4
maxFileBytes: 5242880
maxTextFieldBytes: 4096
maxPartHeaderBytes: 1024
maxFilenameBytes: 255
maxTemporaryDiskBytes: 16777216
maxProcessingSeconds: 30
```

### Conditions to Verify

- Bound **before buffering**; count actual stream bytes even when `Content-Length` is missing.
- Cap max parts/fields/files and per-part metadata.
- Write temp files into a **job-scoped directory** with quotas and cleanup after reject/cancel.
- Never let raw filenames decide filesystem paths or tenant storage keys.
- Never trust declared MIME types/extensions to select risky parsers or skip validation.
- Never publish files before upload completion, scanning, and authorization.
- Resumable/chunked upload sessions must enforce a **cumulative byte cap** and expiry.

### Easily Missed Flaw

A 500 KiB file might be an archive, PDF, or image invoking a resource-heavy decoder. **Multipart size PASS does not mean file-format parser PASS.**

## 21. URLs, HTTP Headers, Paths, and Canonicalization

URL parsing involves **schemes, hostnames, percent-encoding, Unicode domains, redirects, and relative URLs**. A parser library splits URL syntax cleanly yet does not verify destination authorization.

### Outbound Fetch URL Policy

1. Allow only defined schemes/methods, typically `https` when applicable.
2. Parse the URL via a standard library and validate **canonical host/port/path**.
3. Never trust raw string prefixes like `startsWith("https://trusted.example")` to verify origin.
4. When fetching user-supplied URLs, inspect **DNS resolution/addresses, redirects, and network egress policy** per the SSRF threat model.
5. Never permit credentials in URLs or sensitive query params inside logs.
6. For OAuth callbacks/redirect targets, use exact allowlists/registration policies and state/callback binding.
7. Cap URL length, redirect hops, response bytes, and total fetch duration.

### HTTP Framing and Request Smuggling

**Do not parse conflicting `Content-Length`/`Transfer-Encoding` headers with custom app regexes.** Use updated HTTP stacks and ensure **proxy/gateway/app agree** on framing/normalization to avoid desynchronization. Test against real staging ingress and exact versions.

### Path Parsing

A path like `foo/../bar` may normalize differently across gateway, app, and filesystem. Ensure you:

- Decode per contract, never double-decode.
- Resolve paths **after establishing a trusted base directory**, blocking traversal/symlink escapes.
- Never use raw paths/filenames to dynamically pick templates, commands, or DB tables.
- Use server-generated storage keys instead of raw client paths.

**Size limits do not stop path traversal or SSRF.** They only reduce resource consumption.

## 22. HTML: Parser, Sanitizer, and Output Sink Are Three Distinct Tasks

HTML does not have to be malformed to cause XSS if an app places untrusted content into **active HTML/DOM**.

### Distinctions

| Component | Goal | What It Cannot Do Alone |
| --- | --- | --- |
| HTML parser | Build DOM/tree from markup | Does not authorize scripts/URLs |
| HTML sanitizer | Strip or transform unsafe constructs per policy | Does not context-encode every JS/CSS/URL sink |
| Contextual output encoder | Encode values placed into HTML text/attribute/JS/CSS/URL | Does not make intentional rich HTML safe per policy |
| CSP/browser policies | Reduce certain XSS exploitation paths | Does not replace sanitizers and safe DOM sinks |

### Valid HTML Input Still Is Not Safe Everywhere

A string like `<b>Username</b>` may render as rich text if the product permits an HTML subset, yet must never be put raw into:

- `innerHTML` unless sanitized per policy.
- Unquoted/unencoded HTML attributes.
- JavaScript source strings, CSS styles, or URL attributes.
- Email template helpers deliberately marked raw/safe.

### Parser/Sanitizer Checklist

- Use a maintained sanitizer with **tag/attribute/URL-scheme allowlists**.
- Inspect the rendered browser DOM, not only server-side output strings.
- If sanitized content is later **decoded/transformed** by a downstream renderer, test final output.
- Separate **raw HTML allowed** and **plain text** into distinct content types/fields with explicit policies.
- Never let untrusted content configure sanitizer rules or `mark_safe` flags.
- Cap document size/depth, sanitization CPU/time, and output size.

## 23. Markdown: Renderers Can Open Additional HTML and URL Contexts

Markdown parsers can support **raw HTML, autolinks, images, nested tables, plugins, custom directives, and embedded media**. A user's Markdown comment can render DOM with external links, image fetches, or active HTML if enabled by plugins/config.

### Config Fields to Review

1. Is raw HTML enabled? If so, where does the **sanitizer** run?
2. Are link URLs constrained by scheme and redirect target policies?
3. Can image embeds force the browser/server to fetch external resources?
4. Does the renderer support custom directives/includes/file reads?
5. Are input bytes, nesting/AST nodes, render time, and output bytes capped?
6. Who owns parser plugins, and are advisories tracked?
7. Is rendered HTML rehydrated by client JavaScript in a way that causes DOM XSS?

### A Safer Contract

If the product only needs **formatting**, establish the policy: "Markdown renders to sanitized HTML, no arbitrary raw HTML, no unsafe URL schemes, no scripts, no includes." Then **verify in browser/DOM** with both permitted examples and blocked cases.

**Markdown does not need to be banned wholesale.** It requires the right feature set and output-sink enforcement.

## 24. Template Engines: Data Differs from Template Source

**Server-Side Template Injection (SSTI)** arises when user-controlled text becomes **template source** instead of data passed to a trusted template.

### Anti-Pattern

```python
# ANTI-PATTERN: user text compiled as template source.
template_source = request.json["emailBody"]
return render_template_string(template_source, user=user)
```

### Better Design

```python
# Template name/path is a trusted constant; data is passed separately.
return render_template(
    "notifications/email.html",
    message=request.json["message"],
)
```

This follows Jinja/Flask-style APIs; using a static template does not replace validating `message` or **HTML contextual escaping** at rendering sites.

### Remaining Risks

- Autoescape does not stop SSTI if the app still compiles **user template source**.
- A sandboxed template engine may still allow CPU/memory DoS; enforce limits/quotas.
- Custom filters/functions with file/network/DB access expand blast radius.
- Dynamic includes/extends/template paths can cause out-of-scope file access.
- `safe`/`raw` helpers disable HTML escaping and can create XSS.

**Production gate:** Confirm template sources and helper registries come from protected code/configs; user data stays strictly data, and outputs are encoded/sanitized per final context.

## 25. Query Language Parsers: SQL, NoSQL, LDAP, XPath, and Search DSLs

Database and search engine parsers **are designed to interpret grammar**. Applications must avoid letting users modify grammar when business logic only permits editing values.

| Interpreter | Anti-Pattern | Primary Control |
| --- | --- | --- |
| SQL | Concatenating email/id into SQL source | Prepared statements / bound values |
| Dynamic identifiers | Concatenating `ORDER BY`/table names from raw input | Trusted enum -> identifier mapping |
| NoSQL | Passing raw JSON objects as query operator trees | Type-checked schemas + server-owned operators |
| LDAP | Concatenating `uid` into filter expressions | Proper filter encoding/builder |
| XPath | Concatenating email into XPath literals | Variable binding / allowlisted expressions |
| Full-text search | Passing raw `query_string` for plain-text search | Plain-text APIs or restricted grammar |
| GraphQL/OData | Arbitrary fields/depth/filters and resolver fan-out | Field authz + depth/complexity budgets |

### Never Accept "JSON Validated" as Query Safety

`{"filter":{"$where":"..."}}` is valid JSON yet **violates** business query schemas. Never pass `collection.find(req.body.filter)` if clients can construct operators. Use validated typed filters, tenant scoping, and limits.

### Even a Bound String Can Carry Query-Language Syntax

For example, input bound as a parameter to a full-text search parser that still interprets operators. SQL binding prevents **SQL injection**, yet the full-text parser still interprets its **search language**. Pick a parser/grammar matching UX needs and enforce allowlists/complexity limits; never treat one binding layer as immune to every injection type.

## 26. GraphQL, OData, and Expression Languages: Budgeting Grammar

A tiny GraphQL payload can pack **aliases, fragments, nested relations, or repeated resolvers** triggering thousands of DB calls. OData or custom expression languages can expose operators or field paths outside business policy.

### Verification Checklist

- Max depth and max fields/aliases/fragments.
- Complexity scoring tied to **actual resolver cost**, not just query character length.
- Pagination and caps on **every nested collection**.
- Schema field authorization and filtering per principal/tenant.
- Introspection/query operations restricted by environment and business need.
- Batch limits, per-request resolver concurrency, timeouts, and cancellation.
- Query variables typed/bounded; GraphQL variables do not replace DB parameterization inside resolvers.
- For persisted queries, `variables` must still be validated and costed.

### Avoid Arbitrary Parsers Calling `eval`

An admin search box accepting `age > 20` may need an expression grammar. Never call `eval(userExpression)` in Python/JavaScript or arbitrary runtime compilation. Use a **restricted parser + typed AST + allowlisted operators/fields + bounded interpreter** with zero file/network/process access.

### Execution Proof

A query exceeding depth limits must fail **before resolver execution**; tests assert DB calls/worker jobs = 0. Valid queries within budget must continue returning expected data, avoiding blunt rules that break legitimate features.

## 27. Archive Parsers: ZIP/TAR, Symlinks, and Decompression Bombs

An archive is not just "file bytes." A 2 MiB ZIP can contain **huge entry counts** or expand into massive extracted content, carry **symlinks, hardlinks, sparse files, traversal paths**, or nested archives.

### Mandatory Hardening

| Control | Reason |
| --- | --- |
| Uploaded archive byte cap | Prevent network/disk exhaustion |
| Actual extracted byte cap | Prevent decompression bombs |
| Max single-entry size and total entries | Prevent giant entries / inode exhaustion |
| Max recursion/nested archive depth | Prevent nested unpack recursion |
| Max filename/path length | Prevent metadata/memory/log issues |
| Reject/handle symlinks/hardlinks/special files | Prevent host path escape and privilege abuse |
| Job-scoped extraction root | Reduce path traversal impact |
| CPU/time/memory/temp-disk quotas | Prevent expensive decompression |
| Canonical path containment | Prevent writes outside trusted base |
| Cleanup on failure | Leave no partial extracted content behind |

### Never Trust Declared Uncompressed Size Metadata

Count **bytes actually written** during extraction. If header metadata underreports actual uncompressed size, quota enforcement must still abort extraction.

### Path Traversal and Size Bombs Are Separate Issues

Rejecting `../`/absolute paths and checking symlinks handles **file confinement**; actual output bytes/depth/time caps handle **resource safety**. Never treat one check as covering both.

### Processing Pattern

```text
Untrusted archive (bounded encoded bytes)
  → isolated extractor with no host secrets
  → per-entry name/type policy
  → stream output counting exact written bytes
  → verify final file list + ownership
  → quarantine until downstream file scanners pass
  → publish an opaque artifact ID, not raw extracted path
```

## 28. Images, PDF, Office, Audio, and Video: Parsers Can Amplify Resources

An image with small compressed size can decode into **vast pixel arrays**. PDFs can pack huge page/resource/font trees starving CPU; Office files contain ZIP entries, embedded media, formulas, or macros.

| Format | Budgets Beyond Raw File Size |
| --- | --- |
| Image | Width × height, pixels, frames, decoded byte budget, ICC metadata |
| PDF | Pages, resource objects, rendering DPI, OCR time, embedded items |
| Office | ZIP expansion, worksheet rows/cells, attachments, macro policy |
| Audio | Duration, sample rate, channels, decoded PCM bytes |
| Video | Duration, frame count, resolution, simultaneous decoders |
| OCR output | Text length, pages/tiles, generated files/CPU time |

### Check Pixel Multiplication Before Allocation

For standard RGBA images, raw byte size is approximately:

\[
\text{estimated bytes} \approx \text{width}\times\text{height}\times4.
\]

This is not an absolute upper bound: decoder buffers, multiple frames, color transforms, and overhead can push memory higher. Guard against **integer overflow** when multiplying dimensions and enforce max pixel counts prior to allocation.

### Parser Sandboxes for Complex Formats

- Run PDF/image/video processors in **least-privilege** workers without unnecessary cloud secrets or DB credentials mounted.
- Disable external URL/file includes where the parser supports them.
- Cap CPU, RSS/memory, time, output bytes, subprocess counts, and temp disk.
- Terminate the entire process tree on timeout rather than only returning an HTTP timeout.
- Never render active HTML/JavaScript inside previews without sanitizer/origin restrictions.
- Quarantine outputs; downstream scanners must keep treating content as **untrusted**.

### Safe Thumbnails Require More Than Resizing

A tiny upload can request many thumbnails or transforms at extreme dimensions. Enforce **max output count** and fixed server-owned transformation presets instead of trusting arbitrary client dimensions.

## 29. Deserialization and Typed Binary Formats

**Deserialization** can parse data directly into **object graphs**. Formats permitting arbitrary object constructors, custom read hooks, classes, or executable gadget chains carry distinct risks.

### Avoid Untrusted Object Deserialization

Never use indiscriminately:

- Python `pickle.loads` on bytes from untrusted users/queues.
- Java native object deserialization on arbitrary classes from untrusted streams.
- .NET binary object deserialization APIs known to be unsafe.
- YAML arbitrary object tags/constructors.
- Custom plugin payloads carrying `className` fields instantiated via reflection.

### Prefer Data Contracts

Choose JSON/Protobuf/MessagePack/CBOR or corresponding binary formats with **strict schemas and controlled types**, verifying implementation details:

- Are max message bytes, nesting depth, and repeated-field/array lengths bounded?
- Are unknown fields rejected, ignored, or preserved for round-trip?
- What semantics govern duplicate map keys or type coercion?
- Do compression/network framing layers have independent caps?
- Can byte arrays/strings allocate before quotas are checked?
- Can inputs control unknown type/plugin/message dispatch?

**Schema-based binary formats do not guarantee resource safety automatically.** A small Protobuf payload with massive repeated fields or nested messages still requires parser and business budgets.

### Backward Compatibility

If a format permits unknown fields for rolling upgrades, separate **schema compatibility** from **security-sensitive business fields**. Never let privileged fields slip past validators yet get honored by downstream services with differing semantics.

## 30. Regular Expressions and ReDoS in Parsers/Validators

Regexes frequently appear in **validators, route matchers, log parsers, and search DSLs**. Input length caps help but fail if patterns suffer from **catastrophic backtracking**.

### Necessary Controls

1. For plain-text input, prefer string equality/substring APIs or literal regexes.
2. Never allow users to supply arbitrary regex source unless required by business logic.
3. Audit patterns for nested ambiguous quantifiers or pathological branching.
4. Pick regex engines with bounded time/complexity guarantees where possible.
5. Enforce max pattern length, max input length, match count, and execution deadlines.
6. Where engines lack reliable timeouts, run regex evaluation in an **isolated worker** with resource/time caps.
7. Test against short and long **bounded safe fixtures** without inducing CPU spikes in production.

### Short Regexes Can Still Cause DoS

Do not claim `maxRegexLength=128` suffices. Short patterns can still exhibit exponential CPU cost. Inspect **algorithmic behavior** and business grammar.

### Regexes Do Not Replace Parameterization

An input passing `^[a-z0-9_]+$` may be a valid username, yet SQL queries still require bound values. When inputs select identifiers, enforce a **code-owned identifier allowlist**, not merely a syntactic name regex.

## 31. LLM, RAG, and Tool Argument Parsers

LLMs read documents, web pages, emails, and OCR output. JSON/Markdown parsers convert these into model-visible inputs, yet **do not control whether the model obeys forged instructions**.

### Separate Two Boundaries

**Content parsing:** bound bytes/tokens, extract text, normalize formats, preserve source provenance/trust tier.

**Tool execution:** validate typed tool-call arguments, and verify principal/tenant/resource/action and destination/approval independently of model output.

### Anti-Pattern

```python
# ANTI-PATTERN: treating model output as a trusted raw query/command.
# action = json.loads(model_response)
# admin_tool.execute(action["command"])
```

### Replacement Pattern

```json
{
  "operation": "list_orders",
  "filters": {"status": "PAID"},
  "pageSize": 20
}
```

The backend validates against a **closed schema**, allowing only permitted operations/fields before invoking an authorized query builder. Never allow the model to choose `principal`, `adminMode`, or policy overrides solely via JSON fields.

### LLM Budgets

- Max bytes/tokens for user, retrieved, and tool messages.
- Max chunks and context window size.
- Max model/tool iterations, cost, and duration.
- Max tool output bytes re-injected into context.
- Max memory writes plus TTL/scope.
- Human approval mapped to action risk tiers.

### Do Not Declare "Parser Hardened" Simply Because JSON Tool Schemas Match

Structured tool arguments can be **valid in shape yet unauthorized**. Executor authorization is an independent gate that must never be delegated to the parser or model.

## 32. Default-Deny and Parser Failure Handling

A hardened parser must have **well-defined behavior** when encountering malformed input, quota violations, or unsupported features.

### Recommendations

| Situation | Expected Behavior |
| --- | --- |
| Unsupported media type | Reject before invoking an unintended parser |
| Truncated/malformed payload | Reject without publishing partial results |
| Input exceeding byte/depth/node budgets | Reject prior to downstream side effects |
| Unsupported security feature flag | Fail startup/config validation on protected paths |
| Disallowed external resource reference | Do not fetch; return bounded error |
| Invalid Unicode / duplicate keys | Enforce documented strict policy |
| Scanner/parser timeout | Cancel/cleanup; never fall back to raw/unlimited parser |
| Schema mismatch | Clear error code; never mass-assign unknown fields |
| Ambiguous parser interpretation | Reject or canonicalize consistently prior to authz |
| Downstream execution timeout | Reconcile side effects rather than merely returning generic 500 |

### Never "Try Strict; Catch; Parse Lenient"

```python
# ANTI-PATTERN
try:
    data = parse_strict(body)
except Exception:
    data = parse_with_permissive_defaults(body)
```

If the strict parser rejected input due to depth, duplicate keys, or external references, falling back to a lenient parser **breaks the hardening policy**. Allow fallback/migration paths only with an explicit contract, independent testing, and **no reduction in security controls**.

## 33. Error Responses, Logging, and Sensitive Data

A parser can block malicious requests properly while the **logger dumps the entire raw payload**, filling disk/SIEM or leaking PII/secrets.

### Sample Event

```json
{
  "event": "parser.input.rejected",
  "service": "document-import",
  "parserId": "invoice-xml-v2",
  "parserVersion": "pinned-in-deploy-manifest",
  "sourceTrustTier": "USER_ORIGINATED",
  "reasonCode": "DTD_FORBIDDEN",
  "policyVersion": "parser-policy-v4",
  "traceRef": "trace-fixture-014",
  "decision": "REJECT",
  "sideEffectStatus": "NONE_VERIFIED"
}
```

### Do Not Log Raw Data

- XML content containing external URLs, secrets, or embedded PII.
- JSON authorization headers, cookies, or database connection strings.
- Raw file bytes or PDF/document bodies.
- Unbounded stack traces including parser buffers.
- User-provided filenames as high-cardinality metric labels.
- Attack payload samples pasted verbatim into dashboards lacking output escaping.

### Concise Error Responses

```json
{
  "code": "INVALID_DOCUMENT_FORMAT",
  "message": "The document does not match a supported format.",
  "requestId": "req-fixture-014"
}
```

If business requirements call for explaining validation errors, cap **error count, message length, and allowed field names**; never echo raw file content or system paths.

### Be Careful Claiming "No Side Effects"

Only emit `NONE_VERIFIED` when DB/network/filesystem instrumentation or test harnesses prove it. If observability is insufficient, record `UNKNOWN` rather than assuming parser rejection guarantees zero side effects (e.g., if a job was already enqueued before parsing).

## 34. Deadlines, Cancellation, Memory, and Isolation

An input smaller than max bytes can still cause a parser to **burn CPU, hold file descriptors, open network connections, or spawn subprocesses**. Production hardening therefore requires execution controls:

| Budget | Verification |
| --- | --- |
| Header/body read timeout | Slow clients cannot hold connections indefinitely |
| Parse wall-clock limit | Parsers/jobs terminate upon deadline |
| CPU/memory quota | Containers/workers stay within shared resource bounds |
| Disk/temp quota | Unpack/upload/OCR cannot fill the host |
| FD/process limit | Cannot open files/processes unboundedly |
| Concurrency | One tenant cannot starve the entire parser pool |
| Output bytes | Renderers cannot produce oversized responses |
| External fetch | No-network or explicit allowlist + timeouts |
| Queue retries | Poison messages cannot trigger infinite retry loops |

### Timeouts Do Not Stop Every Side Effect Automatically

A converter might write files or invoke remote services prior to timeout. Ensure job-directory cleanup, process-tree cancellation, transactional persistence, or operation-level reconciliation. Test **actual resource state** after failures.

### Never Run Privileged Parser Workers

An image/PDF/Office parser processing untrusted bytes must not run with cloud admin tokens, host mounts, or database owner credentials. Sandboxing and least privilege contain blast radius if a parser library contains a flaw.

## 35. Dependency/Version and Runtime Config: Truth Lives in the Running Build

A PR may merge secure configuration while production still runs:

- An older image digest.
- A different parser provider than tests.
- An integration client calling the default parser rather than the shared wrapper.
- Different feature flags in one worker/region.
- A library/plugin upgrade altering defaults.
- An un-redeployed serverless function.

### Required Evidence

```text
service and deployment digest
parser library name/version/build
effective runtime flags/configuration
feature allowlist / disabled features
input size and resource budget policy
scan/SBOM/provenance references
integration and negative test reports
owner, exception and expiry
runtime monitoring/canary release
```

### Code Config Does Not Equal Effective Config

**Verify effective runtime behavior.** For example, a JAXP provider in production may differ from build/test and lack support for a flag; Spring MVC and WebFlux follow different code paths; a reverse proxy may decompress bodies before the app sees them.

### When Upgrading Dependencies

Review parser advisories and release notes—especially **defaults for entity loading, aliases, regexes, canonicalization, duplicate keys, and decoding**. Re-run the full test corpus, not just "happy path" unit tests.

## 36. Testing Principles: Oracles and Observable Side Effects Required

A parser negative test is more than "got HTTP 400." It must prove:

1. Policy-violating requests are **rejected before sensitive work runs**.
2. Zero unintended **DB writes, queue publishes, emails, file publishes, network fetches, or tool actions** occur.
3. The parser/service **stays within memory/CPU/time/disk quotas**.
4. Zero raw payloads/secrets leak into logs or error responses.
5. Parser/process cleanup completes without wedging workers.
6. Valid inputs continue succeeding so controls don't simply disable features.

### Three Testing Layers

| Layer | Examples | What It Cannot Verify |
| --- | --- | --- |
| Parser wrapper unit tests | Duplicate-key rejection, schema validation, size cap | Proxy/framing, real filesystem/network |
| Integration tests | HTTP server + decoder + DB/queue mocks | Full CDN/cluster permissions |
| Staging E2E | Real ingress/proxy, parser image, broker, sandbox | All production traffic and future vulnerabilities |

### Include `INCONCLUSIVE` Results

If tests cannot observe external network or DB changes, never mark "zero side effects." Mark **INCONCLUSIVE** and add instrumentation: mock servers, DB snapshots, fake mail sinks, or staging egress logs.

### Positive Baselines

Test legitimate inputs frequently broken by over-eager filtering:

- Vietnamese diacritics and Unicode combining marks.
- JSON strings with valid quotes and escape sequences.
- XML namespaces/attributes used by business flows.
- CSV cells with quoted commas/newlines.
- Multi-page PDFs/images and valid metadata within quotas.
- Valid Markdown links under permitted schemes.

**The goal is functional security, not making parsers reject everything.**

## 37. Python `pytest`: Negative Tests for JSON and XML

Using `parse_search_request` (Section 11) and `parse_invoice_xml` (Section 15). This illustrative test suite assumes approved pinned versions of `pytest` and `defusedxml`.

```python
import pytest

def test_valid_json_passes():
    body = b'{"email":"o\\u0027reilly@example.invalid","pageSize":20}'
    parsed = parse_search_request(body)
    assert parsed["email"] == "o'reilly@example.invalid"
    assert parsed["pageSize"] == 20

def test_duplicate_json_key_is_rejected():
    body = b'{"email":"one","email":"two","pageSize":20}'
    with pytest.raises(InvalidInput, match="DUPLICATE_JSON_KEY"):
        parse_search_request(body)

def test_unknown_json_field_is_rejected():
    body = b'{"email":"a","pageSize":20,"isAdmin":true}'
    with pytest.raises(InvalidInput, match="UNKNOWN_FIELD"):
        parse_search_request(body)

def test_nonfinite_number_is_rejected():
    body = b'{"email":"a","pageSize":NaN}'
    with pytest.raises(InvalidInput, match="NONFINITE_NUMBER"):
        parse_search_request(body)

def test_body_over_limit_is_rejected():
    body = b"x" * (MAX_BODY_BYTES + 1)
    with pytest.raises(InvalidInput, match="BODY_TOO_LARGE"):
        parse_search_request(body)

def test_wrong_type_is_rejected():
    body = b'{"email":{"$ne":null},"pageSize":20}'
    with pytest.raises(InvalidInput, match="INVALID_EMAIL"):
        parse_search_request(body)

def test_valid_small_xml_passes():
    doc = parse_invoice_xml(b"<invoice><id>1</id></invoice>")
    assert doc.tag == "invoice"

def test_dtd_is_rejected():
    from defusedxml.common import DTDForbidden
    xml = b'<!DOCTYPE invoice><invoice />'
    with pytest.raises(DTDForbidden):
        parse_invoice_xml(xml)

def test_external_entity_is_never_fetched():
    from defusedxml.common import DTDForbidden
    xml = (
        b'<!DOCTYPE invoice ['
        b'<!ENTITY external SYSTEM "file:///nonexistent/test">'
        b']><invoice>&external;</invoice>'
    )
    with pytest.raises(DTDForbidden):
        parse_invoice_xml(xml)
```

### Suite Limitations

- Verifies only the wrapper, **not every XML/JSON parser instance** across the application.
- Does not observe actual DNS/network activity directly; in E2E tests, pair with a mock endpoint / egress audit in a sandbox asserting **0 outbound fetches**.
- Does not verify parse-time depth/node quotas. Pair with tests on supporting implementations or CPU/memory/time-bounded worker sandboxes.
- Avoid brittle assertions on exact error wording that libraries change across versions; assert **exception class/behavior** and zero side effects.

### Test Runners Must Never Log Real Secrets

Use synthetic canary fixtures only. Never point tests at production passwords or private files to prove external entities are blocked.

## 38. Testing Parsers Across Real Network/Storage Boundaries

A unit test calling `parse_search_request(body)` cannot verify:

- Oversized request headers processed ahead of the controller.
- Absent `Content-Length` or real chunked transfer encoding.
- Proxies decompressing bodies prior to the application.
- Multipart parsers buffering temp files before handlers run.
- CDN vs. application header/URL decoding differentials.
- Workers running a different parser version than unit tests.

### Minimum Staging Test Flow

```text
Given:
  approved staging endpoint and fake tenant/data
  known parser config + image digest
  proxy/ingress metrics
  fake DB/queue/network/file observability

When:
  valid request at allowed boundary
  malformed request
  one-byte-over-limit request
  streaming request without known length
  unsupported encoding/type
  duplicate/deep JSON or forbidden XML DTD

Then:
  status/reason conforms to policy
  no unauthorized downstream action
  CPU/memory/temp disk remain bounded
  logs contain no raw sensitive content
  normal requests continue to succeed
```

### Reproducibility Against Deployed Configuration

Record:

- Exact container/function digest.
- Parser dependency & runtime versions.
- Effective feature flags across ingress, app, and workers.
- Per-route limits and timeouts.
- Test fixture hashes/IDs without dumping full sensitive payloads.
- DB/queue/mock-network receipts.
- PASS / FAIL / INCONCLUSIVE.

**If unit tests PASS yet staging ingress FAILS, production status must be FAIL / NOT ASSESSED**—never let unit tests override real-path evidence.

## 39. Acceptance Matrix by Parser Type and Trust Boundary

| Parser Type | Negative Test | Positive Baseline | Required Evidence |
| --- | --- | --- | --- |
| HTTP framing | Malformed framing / oversized headers | Valid headers/URI | Ingress policy and zero app-side effects |
| HTTP body | \(L+1\), missing length, chunked | \(L\) valid bytes | Actual streamed bytes, 413/contract |
| Compression | Small input, huge decoded output | Valid compressed request if allowed | Bounded decompressor, CPU/memory |
| Unicode | Invalid charset, unexpected normalization | Vietnamese accents/emoji | Consistent decode/canonical rules |
| JSON | Duplicate keys, unknown fields | Known schema values | Strict parser + schema version |
| JSON | Deep nesting / huge arrays | Normal nested object | Parser-level and post-parse limits |
| JSON | Non-finite / overflow values | Valid ints/decimals | Numeric type/range semantics |
| XML | External DTD/entity | Valid XML with namespaces | Zero external file/network reads |
| XML | Entity expansion / deep tree | Small valid document | Expansion/depth/resource quotas |
| XPath | Quote in user value/path | Bound value lookup | XPath variable binding |
| YAML | Unsafe object tags | Plain allowed mappings | Safe constructors/tag policy |
| YAML | Alias / deep graph | Normal anchors if allowed | Alias/node/time limits |
| CSV | Too many rows/columns | Quoted commas/newlines | Row/column/byte caps |
| CSV export | Formula-like text cells | Literal spreadsheet text | Spreadsheet consumer behavior |
| Multipart | Many files, huge headers | Small file upload | Part/file/temp quotas |
| Archive | Traversal/symlink entry | Valid nested archive within quota | Zero escaped filesystem writes |
| Archive | Expansion beyond cap | Small archive | Actual extracted bytes, cleanup |
| Media | Extreme dimensions/pages | Supported file within quota | Decoder bounded resources |
| Template | User data as template source | Data into trusted template | Zero arbitrary template compiles |
| HTML/Markdown | Raw script / unsafe URL | Safe rich text | Final DOM sanitizer/URL checks |
| SQL | Quote in bound value | Authorized lookup | Template/values separated |
| NoSQL | Operator object in scalar field | Typed value filter | Server-owned query operators |
| LDAP | Reserved filter chars in `uid` | Valid user lookup | Accurate filter encoding |
| Full-text | Operator text in plain-search box | Literal phrase search | Restricted query language |
| GraphQL | Deep alias/fan-out | Permitted query | Complexity enforced before resolvers |
| Serialization | Untrusted class/type tag | Typed schema message | Zero arbitrary object construction |
| Regex | Expensive input/pattern | Normal literal match | Bounded CPU/time |
| LLM/tool parser | Model requests unauthorized op | Allowed scoped tool call | Broker authorization/receipts |
| Output serializer | Huge response | Normal result | Bounded response bytes and safe encoding |

### No Single Scanner Suffices

SAST/DAST/fuzzers catch certain parser bugs, yet **configuration assertions, runtime checks, safe defaults, and actual side-effect tests** remain mandatory. "Zero scanner findings" does not prove safety when the scanner lacks awareness of a parser format or running configuration.

## 40. CI/CD Release Gate: Evidence Must Bind to the Deployed Artifact

A pre-production evaluation pipeline can be modeled as:

```mermaid
flowchart TD
    S["Code + parser dependency/version"] --> B["Trusted build: immutable digest"]
    B --> I["Parser inventory + effective config"]
    B --> T["Unit & integration negative/positive tests"]
    I --> G{"Parser hardening gate"}
    T --> G
    G -->|"FAIL / INCOMPLETE"| Q["Block or approved scoped exception"]
    G -->|"PASS"| A["Attestation/release approval for exact digest"]
    A --> D["Deploy pinned digest"]
    D --> E["Staging/prod runtime conformance"]
    E --> M["Monitoring & triggered regression"]
    E -->|"config drift / bypass"| Q
```

### Gate Verifications

1. Does the released artifact digest match the exact version tested and audited?
2. Does the parser inventory cover all **HTTP/app/worker/plugin paths** needing protection?
3. Are any security flags unsupported or silently ignored at runtime?
4. Do required negative tests and positive baselines pass?
5. Are byte/complexity/time/memory limits enforced at the right layers?
6. Are there any unresolved high-risk findings?
7. Do exceptions specify **scope, owner, evidence, expiry, and approval**?
8. Does admission/deployment verify the exact digest rather than mutable tags?

### Four States Per Control

```yaml
controlId: XML_EXTERNAL_ENTITY_RESOLUTION
status: PASS  # PASS | FAIL | INCOMPLETE | NOT_APPLICABLE
subjectDigest: "sha256:<verified-artifact>"
parserId: invoice-import-xml
policyVersion: parser-policy-v4
testEvidence:
  - xml-dtd-negative-test
  - no-external-network-test
approvedBy: appsec-reviewer-role
```

**Never allow an untrusted PR script to mark itself `PASS` and trigger production deployment.** Attestations and approvals require a proper trust root, exact subject digest, and policy-verifier enforcement.

## 41. Observability: Track Parser Failures Without Recording Raw Data

### Sample Metrics

| Metric | Meaning | Notes |
| --- | --- | --- |
| `parser_requests_total` | Parse attempts by type/operation | Count per workflow |
| `parser_rejections_total` | Rejections by reason code | Do not treat every reject as an attack |
| `parser_limit_exceeded_total` | Size/depth/node/time quota hits | Group by `limitType` |
| `parser_external_reference_denied_total` | Blocked XML/URL external fetches | Requires parser/network layer evidence |
| `parser_timeout_total` | Parse/decode jobs exceeding time | Separate from business timeouts |
| `parser_coverage_gap_total` | Unsupported formats / uninstrumented paths | Must not be treated as clean |
| `parser_temp_cleanup_fail_total` | Leftover temp files | Both disk and security risk |
| `parser_sandbox_violations_total` | Process sandbox access denials | Runtime evidence |
| `parser_regression_fail_total` | Post-upgrade test corpus failures | Release quality gate |
| `parser_policy_drift_total` | Effective config diverges from approved policy | Prioritize alerts by risk |

### Metrics Alone Cannot Prove Exploitation

Malformed XML may originate from a buggy client or an attacker. An external-entity attempt blocked per policy is a **working control**, not a confirmed compromise. Impact evaluation must rely on **file/network/DB receipts and data-exposure evidence**.

### Logging and Sampling

- Never place raw user content, filenames, URLs, or arbitrary keys into metric labels.
- Structured events log `parserId`, version, operation, source trust tier, reason code, and digest/policy ref.
- Secrets, PII, and untrusted markup must not automatically enter APM traces.
- For security-critical denials and side effects, avoid aggressive sampling that breaks incident reconstruction.
- Monitor observability pipeline health: dropped events, collector errors, schema drift.

### Owned Alerts

Route alerts across **app/parser teams** (schemas/grammars), **platform/ingress teams** (HTTP/decompression), **file-processing teams** (archives/media), and **security/incident response** (confirmed unauthorized effects). Set severity by **impact + evidence confidence**, not raw rejection count alone.

## 42. Incident Response When Parser Hardening Is Bypassed

Incidents can stem from malformed inputs causing OOM, unauthorized XML external fetches, user-controlled template source, PDF decoder crashes, archive traversal, or query operator injection. Distinguish **suspected parser attempt** from **confirmed side effect**.

### Eight Recommended Steps

1. **Triage:** identify affected service, parser/version, operation, input source, and symptoms.
2. **Contain:** temporarily disable the risky format/feature, lower concurrency, isolate workers, block egress, or restrict endpoints based on business impact.
3. **Verify evidence:** inspect effective parser config, redacted logs, egress/DB/file receipts, runtime CPU/memory, and deployed digest.
4. **Scope impact:** find all services, tenants, queues, cached documents, or background jobs sharing the same parser/library/config.
5. **Protect secrets/data:** if the parser could read local files/tokens, rotate/revoke per incident policy and check exposure; keep secrets out of tickets.
6. **Fix root cause:** remediate parser config/library or fix data->grammar/authorization boundaries rather than blacklisting a single input payload.
7. **Add regressions:** build harmless deterministic fixtures at the failed boundary, verifying positive functionality and zero side effects.
8. **Recover:** deploy pinned digests, verify runtime flags/quotas, monitor canary rollouts, tune alerts, and close the incident on evidence.

### Evidence-Driven Investigation

| Observation | Hypotheses to Verify |
| --- | --- |
| App OOM before returning 413 | Body buffered/decompressed ahead of byte cap |
| XML parse triggers outbound DNS/HTTP | External DTD/entity/schema fetch still enabled |
| YAML safe loader pegs CPU | Aliases/deep graphs lack quotas |
| PDF/thumbnail worker spawns many child processes | Missing subprocess/time/resource cap |
| Duplicate JSON keys alter meaning | Parser differential or lenient fallback |
| File written outside extraction root | Path traversal/symlink confinement failure |
| Markdown preview runs active content | HTML sanitizer/URL policy/sink failure |
| Query response leaks another tenant | Authorization failure, possibly paired with query injection |
| Valid model tool JSON performs unauthorized action | Tool broker authorization failure |
| Telemetry shows no events | Observability gap; never assume zero impact |

### When Root Cause Is Unclear

Mark unverified side effects **INCONCLUSIVE**; never claim "zero data leak" merely because the HTTP call returned an error. Likewise, avoid labeling every malformed payload a successful exploit. **Target-system evidence** outweighs explanations from a parser or model.

## 43. Twenty-Six Scenarios A–Z: Determining Whether a Parser Is Truly Hardened

### A — JSON with Duplicate Keys on a Sensitive Request

The gateway picks the first value while the service takes the last. **Conclusion:** FAIL due to parser differential. **Fix:** reject duplicates in parsers or enforce identical semantics at all boundaries; test actual ingress and service.

### B — Small `Content-Length` Yet Streaming Body Exceeds Quota

Middleware checks only the header before buffering the body. **Conclusion:** FAIL on streaming byte budget. **Fix:** count actual bytes while reading; test chunked and missing-length streams.

### C — Tiny gzip Expanding Into Massive Output

The edge caps compressed bytes, yet the app decompresses unboundedly. **Conclusion:** FAIL. **Fix:** enforce decoded byte/CPU/time caps inside the decompressor, not solely on compressed size.

### D — Jackson Config Applied Only to New Controllers

The service defines a strict shared `ObjectMapper`, while a legacy consumer constructs `new ObjectMapper()` with defaults. **Conclusion:** incomplete inventory/config coverage. **Fix:** enforce a shared factory, test every entrypoint, and verify runtime versions.

### E — Python JSON Parser Rejects Unknown Fields Yet Parses Deep Graphs

Schema validation runs after `json.loads` with no parse-depth guard. **Conclusion:** partial hardening; parse-time DoS remains unproven. **Fix:** use streaming/constraints or bounded isolated workers.

### F — XML External DTD Still Fetched When Validation Is Enabled

The parser applies local restrictions, while the schema validator fetches an external URL. **Conclusion:** FAIL. **Fix:** preapproved local schema catalog, deny external resolvers, run no-network tests.

### G — `setExpandEntityReferences(false)` Used as the Sole Flag

A developer assumes it always blocks XXE while DTD/external features remain active. **Conclusion:** insufficient evidence. **Fix:** disable DTDs, external entities/DTDs, XInclude, and external schema access; fail on unsupported flags.

### H — Valid Namespaced XML Rejected

Hardening blocks namespaces required by business flows. **Conclusion:** false positive / misconfigured contract. **Fix:** enable permitted features explicitly with positive tests rather than blindly disabling all XML features.

### I — YAML `SafeLoader` Blocks Object Tags Yet Lacks Alias Quotas

Documents with heavy alias references cause resource pressure. **Conclusion:** incomplete hardening. **Fix:** add parser alias/depth/node limits or time/sandbox quotas; never equate `safe_load` with bounded parsing.

### J — YAML Config Lets Users Pick an Executable Helper

YAML syntax/schema passes, yet the server passes `toolCommand` to a shell. **Conclusion:** semantic authorization failure. **Fix:** fixed tool allowlist + argv validation; never execute code from data.

### K — CSV Import Calls `line.split(",")`

Company names with quoted commas shift columns into wrong fields. **Conclusion:** parser correctness failure. **Fix:** use a standard CSV parser and schema mapping; test quoted commas/newlines.

### L — Exported CSV Contains Cells Interpreted by Spreadsheets as Formulas

CSV quoting is valid, yet user-controlled cells execute under spreadsheet semantics. **Conclusion:** insufficient output sink policy. **Fix:** adopt spreadsheet-safe text cell policy, consumer tests, and column typing.

### M — Multipart Allows Thousands of Tiny Files

Per-file byte caps pass, yet temp directories/inodes fill up. **Conclusion:** incomplete budgets. **Fix:** cap part/file counts, aggregate bytes, temp disk, cleanup, and active upload sessions.

### N — ZIP Entry Uses a Symlink Escaping Extraction Directory

The extractor checks path strings yet follows a symlink outside the root. **Conclusion:** path confinement FAIL. **Fix:** enforce symlink/hardlink policies, safe open/extract APIs, sandboxing, and real filesystem tests.

### O — Small Image File Declaring Huge Dimensions

The decoder allocates memory exceeding quota before resizing. **Conclusion:** media budget FAIL. **Fix:** validate dimensions/pixels/frames pre-allocation and cap worker memory.

### P — PDF Converter Times Out While Child Processes Keep Running

The API returns 504 while OCR subprocesses retain CPU/FDs and write temp files. **Conclusion:** cancellation/cleanup FAIL. **Fix:** kill process trees, enforce job quotas, quarantine outputs, and test cleanup.

### Q — Markdown Renderer Allows Raw HTML Without Sanitization

User comments render active HTML inside previews. **Conclusion:** XSS boundary FAIL despite syntactically valid Markdown parsing. **Fix:** restrict raw HTML or sanitize final HTML and verify safe DOM sinks.

### R — Template Engine Enables Autoescape Yet Compiles User Template Source

Users write template expressions invoking privileged helpers. **Conclusion:** unresolved SSTI risk. **Fix:** keep template source trusted, treat user text strictly as values, and restrict/sandbox helpers with time quotas.

### S — URL Parser Checks Hostnames via Raw String Prefix

Clients craft URL structures or redirects targeting unintended origins. **Conclusion:** SSRF/destination policy FAIL. **Fix:** parse canonical URLs, validate scheme/host/address/redirects, and enforce egress policies.

### T — Small GraphQL Query Triggers Thousands of Resolver Operations

Byte caps pass, yet aliases and nested fan-outs explode cost. **Conclusion:** query complexity budget FAIL. **Fix:** enforce depth/alias/resolver-cost/iteration quotas prior to execution.

### U — NoSQL JSON Schema Permits Objects in the Email Field

The backend feeds the object directly into a Mongo query operator tree. **Conclusion:** query-structure injection. **Fix:** enforce strict string types, server-owned operators, tenant filters, and query budgets.

### V — Python `pickle` Used on an "Internal" Queue

An upstream producer enqueues user-derived bytes deserialized by a consumer as arbitrary objects. **Conclusion:** unsafe deserialization boundary. **Fix:** typed message schemas, zero arbitrary object loading, producer/consumer validation, and broker controls.

### W — Regex Validator Uses a Short Pattern That Runs Too Long

Input length is capped, yet regex backtracking spikes CPU. **Conclusion:** parser/validator algorithmic complexity gap. **Fix:** safe patterns/engines, time/CPU budgets, and bounded regression fixtures.

### X — LLM Tool-Call JSON Matches Schema Yet Queries Another Tenant

JSON parsing passes, while the model targets resource B when the user only owns A. **Conclusion:** executor authorization failure, not a JSON syntax bug. **Fix:** principal/resource verification at the tool broker and effect auditing.

### Y — Parser Config Fixed in Source While Production Runs Stale Images

CI passes on updated code while an async worker still runs the old parser. **Conclusion:** release evidence and runtime inventory FAIL. **Fix:** pin image digests, audit effective configs across workloads/regions, and re-run conformance tests.

### Z — Strict Parser Failure Falls Back to a Permissive Parser

The app catches broad exceptions and re-parses with permissive defaults "so requests aren't dropped." **Conclusion:** hardening bypassed by fallback. **Fix:** reject/fail closed per policy; never re-parse with looser unguarded grammars.

## 44. Production Checklist: 100 Criteria Confirming Parsers Are Hardened

This checklist is a **technical review instrument**, not default hardcoded thresholds. Every item needs an accountable owner, evidence, and status **PASS / FAIL / INCOMPLETE / NOT_APPLICABLE**; `NOT_APPLICABLE` requires justification and approval.

### A. Inventory, Scope, and Provenance

1. Are **all parsers/decoders/renderers** processing user/webhook/queue/file/tool data listed?
2. Are service, owner, entrypoint, source trust tier, and parser ID attached?
3. Are parsers inside HTTP gateways and reverse proxies included, not just app code?
4. Are batch jobs, schedulers, workers, serverless functions, sidecars, and migrations covered?
5. Are effective parser libraries/providers/versions and deployment digests recorded?
6. Is source-code parser configuration distinguished from what actually runs in production?
7. Are reads from DB/cache/queues prevented from being trusted as safe syntax merely because they were stored?
8. Is it identified where parser output turns into **SQL/NoSQL, XPath, commands, templates, HTML, or LLM tool actions**?
9. Are allowed and forbidden features documented per format?
10. Are unassessed parser paths clearly recorded as **INCOMPLETE**?

### B. Transport, Encoding, and Representation

11. Do request target/URI, query strings, headers, and cookies have dedicated limits?
12. Are body bytes bounded **prior to full buffering**?
13. Are **actual streamed bytes** counted even when `Content-Length` is absent?
14. Are HTTP/1.1 chunked and HTTP/2/3 paths tested per deployed stack?
15. Are compressed vs. uncompressed size budgets separated?
16. Is decoded output capped **during decompression**?
17. Are compression ratio, nesting depth, CPU/time, and memory capped where formats require?
18. Are unsupported charsets/content-encodings rejected before expensive parsing?
19. Is the sequence of percent-decode, JSON-unescape, Base64-decode, and Unicode normalization deterministic?
20. Is double decoding outside the contract avoided, with authorization checked on the final representation?
21. Are bytes, Unicode code points, UTF-16 code units, and grapheme clusters distinguished in validation?
22. Is resource/identity canonicalization consistent across gateway, cache, app, and filesystem/DB?

### C. JSON and Structured Schemas

23. Does the JSON parser cleanly reject malformed/truncated documents?
24. Do security-sensitive JSON documents reject duplicate object keys per policy?
25. Are unknown fields rejected or controlled under explicit schema versioning?
26. Do numeric values enforce type/range/finiteness checks without silent overflow/coercion?
27. Do `null`, missing, `false`, zero, and empty strings have clear semantic rules?
28. Are parser-level depth/string/token/node limits configured, or gaps formally recorded?
29. Are array items, object fields, and aggregate sizes capped by business schema?
30. Are permissive syntaxes like comments/trailing commas disabled unless part of the contract?
31. Are JSON objects prevented from turning into unfiltered NoSQL operators or mass assignment?
32. Is arbitrary polymorphic class/type instantiation from user values prevented?
33. Are parser configs tested effectively across **all** JSON request/queue code paths?
34. Do positive tests verify valid Unicode and quoted text succeed without false rejection?

### D. XML, XPath, and Schema Resolution

35. Are XML DTD/DOCTYPE disabled when unneeded?
36. Are external general/parameter entities disabled?
37. Is external DTD/schema fetching disabled or restricted to a trusted local catalog?
38. Is XInclude disabled unless permitted?
39. Do JAXP/lxml/other parser providers fail closed when security flags are unsupported?
40. Are XML depth/attribute/node/expanded-byte/time budgets enforced?
41. Are no-external-file/no-network tests run using mock resources?
42. Do XPath values use variable binding or grammar-accurate escaping?
43. Do dynamic XPath node names/paths enforce an allowlist?
44. Is XML signature verification protected against wrong-node/identity selection where signed protocols are used?
45. Do tests ensure valid business XML namespaces/schemas are not broken by over-strict hardening?

### E. YAML, Configuration, and Deserialization

46. Do YAML loaders forbid custom tags and arbitrary object constructors?
47. Do YAML anchors/aliases/depth/node counts have quotas or sandboxes?
48. Are duplicate mapping keys and implicit typing semantics documented and tested?
49. Are TOML/INI/env interpolation and `include` features strictly constrained?
50. Are user-editable configuration values prevented from becoming executable commands/query fragments?
51. Are Python `pickle`, Java native deserialization, and unsafe .NET deserializers avoided on untrusted bytes?
52. Do typed binary formats like Protobuf/MessagePack enforce message size/depth/repeated-field quotas?
53. Is it verified that unknown fields and schema evolution do not cause cross-service privilege mismatches?
54. Are malformed binary inputs and complex object graphs tested in isolated environments?

### F. File, Archive, and Media Processing

55. Does multipart parsing bound total bytes, per-file size, file/part counts, and header metadata?
56. Do file upload sessions enforce per-tenant quotas, cumulative bytes, and expiries?
57. Do parsers avoid trusting raw filenames, extensions, or declared MIME types to determine paths or permissions?
58. Do archive extractors count actual extracted bytes and max entry counts?
59. Are archive nesting depth and single-entry sizes bounded?
60. Are symlinks/hardlinks/traversal/special files governed by policy and sandbox confinement?
61. Is integer overflow prevented when computing image width × height / pixel bytes?
62. Do PDF/Office/video/audio decoders enforce page/frame/duration/object/time/memory quotas?
63. Do workers operate with minimal network, secret, and filesystem permissions?
64. Are parser subprocesses/process trees terminated and cleaned up on timeout?
65. Are temp disks, files, and file descriptors bounded and cleaned up upon rejection/cancellation?
66. Are output artifacts quarantined and validated for type/schema/ownership prior to publication?

### G. HTML, Markdown, Templates, and Query Languages

67. Does the HTML sanitizer enforce tag/attribute/URL-scheme allowlists matching the UX contract?
68. Is final DOM/browser behavior tested rather than raw HTML text alone?
69. Do Markdown raw HTML, links, images, includes, and plugins have an explicit feature policy?
70. Are server template sources managed by code/trusted configs rather than user text?
71. Does autoescaping/contextual output encoding match exact sinks (HTML/attr/JS/CSS/URL)?
72. Do custom template helpers/functions operate under least privilege with time/output quotas?
73. Are SQL values bound via prepared statements/driver APIs rather than string concatenation?
74. Do dynamic SQL tables/columns/operators/sorts enforce a code-owned allowlist?
75. Do Mongo/NoSQL filters, updates, and aggregations enforce typed schemas and resource authorization?
76. Do LDAP filter values use builders/escaping matching LDAP filter grammar rather than DN escaping?
77. Do XPath variables and search DSLs stop user values from altering parser grammar arbitrarily?
78. Does full-text search separate literal search from advanced query operators?
79. Do GraphQL/OData APIs enforce field authorization, max depth/alias/complexity, and resolver costs?
80. Do regexes use restricted syntax / safe engines and CPU/time budgets where applicable?
81. Do CSV/spreadsheet exports enforce formula-safe text policies and consumer tests?
82. Does the LLM/tool-call parser rely on independent policy/authz rather than trusting model output for privileges?

### H. Error Handling, Monitoring, and Runtime Budgets

83. Do parsers fail safe on invalid input without falling back to permissive parsers?
84. Do parser errors return bounded responses free of raw stack traces, payloads, and secrets?
85. Are parse-time memory/CPU/deadline/temp-disk quotas verified on the live runtime?
86. Do rate/concurrency quotas prevent many small requests from exhausting the parser pool?
87. Does cancellation clean up resources without creating unauthorized side effects?
88. Is there an audit/event taxonomy for parser rejections, denied external references, timeouts, and coverage gaps?
89. Are metric labels bounded and free of raw payloads, filenames, and PII?
90. Are alerts configured for config drift, scanner/parser failures, and unexpectedly permissive behavior?
91. Does the monitoring pipeline monitor its own health (dropped events, errors, coverage)?
92. Are incident runbooks and owners defined for parser bypasses and media/ZIP/XML abuse?

### I. Tests, Release, and Continuous Hardening

93. Are positive fixtures tested for valid data across formats and languages?
94. Are negative tests executed for malformed, oversized, deeply nested, duplicate, and unsupported inputs?
95. Are boundaries tested at \(L-1\), \(L\), and \(L+1\) for each exact constrained metric?
96. Is staging E2E tested across real gateways and workers rather than solely via unit tests on parser helpers?
97. Do rejection tests assert **zero unauthorized DB/file/network/queue/tool side effects**?
98. Are exact deployed digests, parser/config versions, and platform differences verified?
99. Is the regression corpus re-run after dependency, parser, or provider upgrades?
100. Are sign-offs backed by **evidence, reviewers, owners, and expiring exceptions**, never silently turning INCOMPLETE into PASS?

### Short Pull Request / Release Self-Check

```text
[ ] Exact parsers known across every ingress and worker.
[ ] Configurations enable only required formats/features.
[ ] Pre-parse bytes and post-decompression decoded size checked.
[ ] Appropriate depth/node/item/time/memory quotas in place.
[ ] DTD/entities/external fetches and object construction controlled.
[ ] JSON/YAML duplicate/unknown/alias semantics evidenced.
[ ] Multipart/archive/media have resource and path confinement controls.
[ ] User text cannot become SQL/NoSQL/XPath/template/command syntax.
[ ] HTML/Markdown/CSV outputs enforce sink-appropriate policies.
[ ] LLM tool calls enforce independent schema validation and authorization.
[ ] Parser failures do not fall back leniently or cause side effects.
[ ] Positive + negative tests, staging E2E, and no-secret logs verified.
[ ] Test results and effective config bound to deployed artifact digest.
[ ] FAIL/INCOMPLETE/NOT_APPLICABLE handled strictly per policy.
```

## 45. Production Acceptance Record: Minimum Evidence and Approvers

A sign-off record can be stored alongside release artifacts/attestations or in a protected configuration change system. It must **never** be a file written by an untrusted PR job marking itself `PASS`.

### Sample Acceptance Record

```yaml
# Illustrative sample, not a real approval.
reviewId: PARSER-RELEASE-FIXTURE-046
service: document-import
operation: xml-invoice-import
artifactDigest: "sha256:<approved-subject>"
parser:
  id: invoice-import-xml
  libraryVersion: "pinned-runtime-version"
  configPolicy: parser-policy-v4
  sourceTrust: USER_ORIGINATED
controls:
  - id: XML_EXTERNAL_ENTITIES_DISABLED
    status: PASS
    evidence: [xml-no-external-fetch-test]
  - id: XML_DEPTH_AND_NODE_BUDGET
    status: INCOMPLETE
    evidence: [coverage-gap-ticket]
  - id: TEMP_FILE_CLEANUP
    status: PASS
    evidence: [job-cleanup-integration-test]
releaseDecision: BLOCK
ownerTeam: file-processing
securityReviewer: "approved-role"
exceptions: []
reviewedAt: "2026-11-30T00:00:00Z"
```

### Why `releaseDecision: BLOCK`?

In this fixture, **XML depth/node budget lacks evidence**, so a strict policy blocks release until the risk is controlled. Some organizations permit **scoped exceptions** based on risk tier and compensating controls; where allowed, an exception requires:

- Specific **artifact digest and parser instance** subjects.
- Explicit control/finding ID.
- Deployment/workflow scope.
- Evidence, rationale, and testable compensating controls.
- Authorized owner and approver.
- Expiration date and re-evaluation trigger.

There is no mechanism to "waive all parser risks forever" merely because a customer demands an urgent release.

### When Can Sign-Off Be Granted?

Only when **required checks PASS** (or hold policy-approved exceptions) and evidence proves:

1. **Effective runtime configuration** matches what was reviewed.
2. **Negative tests** for forbidden parser features pass.
3. **Positive tests** for permitted business flows pass.
4. **Resource budgets** are enforced at the exact intended stages.
5. **No unauthorized side effects** have been adequately verified.
6. **Artifact identity** remained immutable from testing to production deployment.
7. Monitoring, on-call ownership, and rollback/containment paths exist.

### Never Expand Sign-Off Scope Implicitly

A sign-off for API A's JSON parser **does not cover** the XML import worker, Markdown renderer, or LLM tool executor. A new parser version or newly enabled feature/plugin requires re-evaluation.

## 46. Summary

**"Parser hardened"** is a claim demanding **verifiable technical evidence**, never a ceremonial checkbox. In real applications, untrusted data traverses **multiple interpretation layers**: HTTP framing, decoding, JSON/XML/YAML, multipart, archives/media, templates, query DSLs, HTML output, or LLM tools. Each layer carries its own grammar, resource costs, and access boundaries.

Core principles to uphold:

1. **Inventory before configuring:** know which parser, which version, on which data path, and on which live deployment.
2. **Define minimal grammar:** disable DTD/entities/XInclude, arbitrary constructors, raw HTML/template source, and query operators outside the business contract.
3. **Bound before and during parsing:** body/decompressed bytes, depth, nodes, aliases, entries, media dimensions, CPU/time/RAM, and concurrency; post-parse validation alone does not stop parse-time DoS.
4. **Canonicalize consistently:** validators, authorization, and consumers must agree on data post-decoding/normalization.
5. **Separate data from source code / query grammar:** SQL/NoSQL/LDAP/XPath bindings/allowlists, trusted templates, contextual HTML/CSV encoding, and safe file/URL handling.
6. **Keep authorization independent of syntax:** valid JSON/tool arguments do not authorize operations on someone else's resource.
7. **Fail safe and clean up:** malformed/oversized inputs must be blocked without lenient fallbacks, raw logging, external fetches, or unauthorized side effects.
8. **Sandbox complex parsers:** PDF, images, archives, office docs, regexes, and model tools need least privilege alongside resource quotas.
9. **Test real runtimes and boundaries:** unit, integration, and staging E2E suites need both negative and positive baselines, side-effect verification, and effective-config checks.
10. **Keep auditable evidence:** parser/version/policy, tests, artifact digests, owners, expiring exceptions, and monitoring; mark unassessed areas INCOMPLETE rather than PASS.

**Remember:** *Parser hardening is complete only when you can prove untrusted data **is interpreted strictly according to permitted grammar, within permitted resource budgets, and under permitted privileges**—on the exact version running in production.* Everything unverified must be clearly recorded as **unverified**, never self-certified as safe.
