# XML encoding

## 1. Objective of the security requirement

XML appears in reports, integration messages, exchange configurations, and many inter-system protocols. A note field might travel from a form, through a database, and out as XML to a partner. If the export process turns that field's content into new tags or attributes, the data submitter can influence the message structure processed by the receiving system.

In the Output encoding chapter, **XML encoding** means safely representing data at data positions of an XML document. Two layers must be distinguished:

- **XML syntactic escaping:** keeping characters in the role of data when generating element content or attribute values.
- **Character encoding:** converting characters into bytes, such as UTF-8, to transmit or store the document.

Choosing UTF-8 does not automatically prevent XML injection. Conversely, proper escaping with an encoding declaration mismatched to actual bytes can still corrupt the message.

Security requirements should express observable outcomes rather than merely writing "must escape XML":

> When exporting text fields supplied by users or external systems, the service must generate XML with a fixed structure. After the receiver parses the document, the field remains data in its designated position; it must not spawn additional elements, attributes, or processing instructions.

This objective connects a threat-model risk directly to serializer design and acceptance criteria. This lesson uses a report export scenario to illustrate how to specify requirements; capacity limits and field names are example choices that must be adapted to real integration contracts.

## 2. From untrusted data to XML injection

Suppose a system exports reports with the following structure:

```xml
<exportReport customerDisplayName="An Binh Company">
  <note>Deliver dossier before Friday</note>
  <approvalStatus>PENDING</approvalStatus>
</exportReport>
```

Display name and note are data users are allowed to enter. Approval status is decided by the service. An error-prone way to build the string is:

```java
// Illustrates an approach failing structural preservation requirements.
String xml = "<exportReport customerDisplayName=\"" + displayName + "\">"
        + "<note>" + note + "</note>"
        + "<approvalStatus>PENDING</approvalStatus>"
        + "</exportReport>";
```

With the note:

```text
</note><approvalStatus>APPROVED</approvalStatus><note>
```

string concatenation produces:

```xml
<exportReport customerDisplayName="An Binh Company">
  <note></note>
  <approvalStatus>APPROVED</approvalStatus>
  <note></note>
  <approvalStatus>PENDING</approvalStatus>
</exportReport>
```

This document may still be syntactically parseable. However, it now has an extra status field. Consequences depend on the receiver: reject, take first value, take last value, or process both. Thus, "XML parsed successfully" does not prove data did not affect structure. Testing delimiter characters and tag insertion are XML injection tests described in the [OWASP Web Security Testing Guide](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/07-Input_Validation_Testing/07-Testing_for_XML_Injection/).

If the display name contains a quote followed by a new attribute, string concatenation can also alter the root element's attribute set. The issue sits at the boundary between data and syntax, regardless of whether the data source is a current request or a record stored months ago.

The requirement must also not implicitly allow accepting approval status from users merely because strings are escaped. Encoding protects message structure; controlling state-change permissions remains a business and authorization concern.

## 3. Must identify the exact output context

### 3.1. Element content and attribute values

Two common data positions are:

```xml
<note>TEXT DATA</note>
<customer displayName="ATTRIBUTE DATA"/>
```

A reference table helps distinguish source characters and XML representations:

| Data character | Common representation | Significance at data position |
| --- | --- | --- |
| `&` | `&amp;` | Prevents opening an unintended entity reference |
| `<` | `&lt;` | Prevents opening a new tag |
| `>` | `&gt;` | May be escaped by serializer; watch for `]]>` sequence in character data |
| `"` | `&quot;` | Protects delimiters of double-quoted attributes |
| `'` | `&apos;` | Protects delimiters of single-quoted attributes |

Do not force every serializer to emit one identical entity spelling. What must be verified is the recovered value and document structure. For example, the username `An & Binh` can be exported as:

```xml
<customer displayName="An &amp; Binh"/>
```

The receiver parses the attribute into `An & Binh`; the `&amp;` string is a wire representation, not customer name data to store in a database.

With Java StAX, `writeCharacters` handles escaping text content, while `writeAttribute` handles attribute values. The API does not guarantee automatic checks for every well-formedness condition on inputs. Therefore, do not infer from using a writer that all characters, tag names, or call orders are automatically valid. See the contract of [XMLStreamWriter in Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/stream/XMLStreamWriter.html).

### 3.2. XML names and structures

The following positions must not be treated as ordinary text fields:

| Position | Design policy in example |
| --- | --- |
| Element name | Constant in code or mapped from an approved choice set |
| Attribute name | Constant; never accept names directly from requests |
| Namespace URI and prefix | Controlled by the integration contract |
| DOCTYPE, entity declarations | Never generated from user data |
| Processing instructions | Never used to hold notes or customer names |
| Comments | Never used as carriers for arbitrary business fields |
| Verbatim XML fragments | Never accepted via APIs intended only for text |

For example, turning an arbitrary string into a tag name via `writeStartElement(userInput)` is not contextual text output protection. Even when the generated name is syntactically valid, users can choose a name altering business meaning. If different field types must be exported, the application must map internal enums to fixed names.

A name like `p:item` also involves namespace bindings. Do not allow users to pick prefixes arbitrarily and assume value escaping suffices. When namespaces carry protocol meaning, acceptance criteria must verify both namespace URI and local name; checking only prefix strings does not fully establish element identity.

## 4. Specifying scoped requirements with evidence

Good requirements state data source, output point, mandatory behavior, and proof method. The set below is for the example report export feature, not a mandatory code set applied verbatim to all projects.

| ID | Requirement | Expected acceptance evidence |
| --- | --- | --- |
| XML-OUT-01 | All dynamic text values in the export feature must flow through text or attribute APIs of the chosen serializer | Inventory of output points and tests for each dynamic field |
| XML-OUT-02 | Users must not alter element names, attributes, namespaces, DOCTYPE, or processing instructions | Tests with XML-syntax data and comparison of resulting tree |
| XML-OUT-03 | Reports must match the specified structure; export status must come from an authorized business source | Compare element set, occurrence counts, and status values |
| XML-OUT-04 | Strings containing characters disallowed under the XML 1.0 profile must be rejected before issuing a report | Tests with disallowed characters confirming no successful artifact |
| XML-OUT-05 | Accepted Unicode data must be preserved under the published normalization policy | Vietnamese and non-BMP character tests and post-parse comparison |
| XML-OUT-06 | Output bytes, XML declaration, and transport metadata must consistently use UTF-8 | Inspect actual bytes at HTTP, message, or file boundaries |
| XML-OUT-07 | Values passed to the serializer are business data, not pre-escaped strings | Cases with `&`, literal entity-like strings, and checks for no manual decoding |
| XML-OUT-08 | Validation or serialization errors must not produce a partially successful report | Failure path tests, job status, and artifact download checks |
| XML-OUT-09 | Input and output limits agreed with the receiver must be enforced | Boundary length and byte size tests |

Each requirement should have an owner. The business team decides which fields are exported; the development team owns the serializer; the integration team agrees on XML profile and charset; the testing team executes acceptance cases. Assigning everything broadly to "the security team" risks missing implementation accountability.

Example of an insufficiently clear phrasing:

> The system must prevent XML injection using a safe library.

More concrete phrasing:

> For all reports exported through Export Report v1, the `note` field must be written into a text node of the `note` element using the chosen serializer. Data containing closing tags, entity declarations, or CDATA end sequences must not create additional elements or attributes. Characters disallowed by the XML 1.0 profile must fail before any downloadable artifact exists.

To avoid overly broad scope claims, the output-point inventory must include direct exports, background jobs, re-exports of old reports, and partner-specific formatting branches. One protected endpoint does not suffice to conclude the entire module satisfies the requirement.

## 5. Raw data, escaping, and processing boundaries

### 5.1. A serialization boundary with clear responsibilities

The design flow can be described as:

```text
Request / stored data / partner response
                    |
                    v
    Business validation + Unicode policy
                    |
                    v
      Data model permitted for export
                    |
                    v
    XML serializer with fixed structure
                    |
                    v
    UTF-8 bytes + matching transport metadata
```

Validation determines whether data is allowed to participate in the operation. The serializer decides how data is represented in XML. Do not push escaping responsibility onto the database or a global request filter, as the same value may also be exported to JSON, HTML, or CSV.

For example, business data is:

```text
A & B
```

If one layer turns it into `A &amp; B`, and then the export layer treats that as ordinary data, the document can contain:

```xml
<note>A &amp;amp; B</note>
```

The receiver reads `A &amp; B`, differing from the original data. Do not fix this by unescaping the entire XML after serialization: that can reintroduce structural characters into protected positions.

### 5.2. Entity-like strings can still be valid data

A user might genuinely want to write the six characters `&lt;` in a guide document. With that input, output containing `&amp;lt;` can be completely right: after parsing, the text field must remain `&lt;`.

Therefore, do not apply a universal rule that "seeing `&amp;lt;` means double encoding." Cross-check against source values. Distinguish two events:

- The system converted business data into an escaped string before reaching the serializer: flawed responsibility design.
- Business data originally contained characters spelling an entity name: the serializer must preserve that exact data.

A requirement can state: "At the XML export boundary, the serializer receives unescaped-for-XML data; post-serializer processors perform no unescaping or string replacement to restore markup." This is clearer than requiring an escape function to be idempotent, since standard escaping does not carry that contract.

## 6. Java example: building structure with StAX

The snippet below illustrates a small serializer for Java 17 or later. It keeps structural names fixed, validates input characters, and returns bytes only after completing the document in memory. The two code-point limits are functional contract examples, not XML limits.

In the illustrative profile, display names disallow tabs and line breaks. Notes allow multiline text but normalize CRLF/CR to LF before export. This policy ensures post-parse comparison does not depend on how each side handles source line endings.

```java
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamWriter;

public final class ReportXmlWriter {
    private ReportXmlWriter() {
    }

    public record ExportReport(String customerDisplayName, String note) {
    }

    public static byte[] serialize(ExportReport report)
            throws XMLStreamException {
        Objects.requireNonNull(report, "report");

        String displayName = requireXml10(
                report.customerDisplayName(), "customerDisplayName", 120);
        if (displayName.indexOf('\t') >= 0
                || displayName.indexOf('\n') >= 0
                || displayName.indexOf('\r') >= 0) {
            throw new IllegalArgumentException(
                    "customerDisplayName must be a single-line value");
        }

        // Validate original input before normalizing per contract.
        String rawNote = requireXml10(report.note(), "note", 2_000);
        String note = rawNote.replace("\r\n", "\n").replace('\r', '\n');

        ByteArrayOutputStream output = new ByteArrayOutputStream();
        XMLOutputFactory factory = XMLOutputFactory.newFactory();
        XMLStreamWriter writer = factory.createXMLStreamWriter(
                output, StandardCharsets.UTF_8.name());

        try {
            writer.writeStartDocument(StandardCharsets.UTF_8.name(), "1.0");
            writer.writeStartElement("exportReport");
            writer.writeAttribute("customerDisplayName", displayName);

            writer.writeStartElement("note");
            writer.writeCharacters(note);
            writer.writeEndElement();

            writer.writeStartElement("approvalStatus");
            writer.writeCharacters("PENDING");
            writer.writeEndElement();

            writer.writeEndElement();
            writer.writeEndDocument();
            writer.flush();
        } finally {
            writer.close();
        }

        return output.toByteArray();
    }

    private static String requireXml10(
            String value, String field, int maxCodePoints) {
        Objects.requireNonNull(value, field);

        // Each code point needs at least one UTF-16 code unit.
        // Reject clearly oversized strings early before scanning content.
        if (value.length() > 2 * maxCodePoints) {
            throw new IllegalArgumentException(field + " is too long");
        }

        int count = 0;
        for (int offset = 0; offset < value.length();) {
            int cp = value.codePointAt(offset);
            if (!isXml10Character(cp)) {
                throw new IllegalArgumentException(
                        field + " contains a disallowed XML character");
            }
            if (++count > maxCodePoints) {
                throw new IllegalArgumentException(field + " is too long");
            }
            offset += Character.charCount(cp);
        }
        return value;
    }

    private static boolean isXml10Character(int cp) {
        return cp == 0x9 || cp == 0xA || cp == 0xD
                || (cp >= 0x20 && cp <= 0xD7FF)
                || (cp >= 0xE000 && cp <= 0xFFFD)
                || (cp >= 0x10000 && cp <= 0x10FFFF);
    }
}
```

All XML-creating branches pass data to `writeCharacters` or `writeAttribute`, never to tag-name or DTD-declaration APIs. The fixed `approvalStatus` only clarifies the example's trust boundary; in real applications, it must come from business state with clear provenance and modification permissions.

Design points to include when using this pattern:

- If `null` differs in meaning from an empty string, the contract must specify whether to omit the element, use a default value, or raise an error. The current example rejects `null`.
- `isXml10Character` checks the XML 1.0 character range; it does not check business validity of customer names or note content.
- Lone surrogates in a Java `String` do not pass the check condition. A valid surrogate pair representing a non-BMP character is still accepted.
- Do not return or write `output` to the response before `serialize` completes successfully.
- The HTTP layer must map errors appropriately, limit request size before allocating large strings, and apply output byte limits. Code-point limits in the function do not replace those overall limits.

Character ranges in the function follow the [XML 1.0 Characters section](https://www.w3.org/TR/xml/#charsets). XML 1.1 has a different contract; do not change the declaration to `1.1` to dodge a failing case without agreement from the receiver.

This is an implementation example for reading and cross-checking requirements. When integrating into production, verify against the actual XML provider and runtime environment, especially if dependencies can swap factory implementations.

## 7. Disallowed characters, CDATA, and confusing positions

### 7.1. Disallowed characters cannot be rescued by numeric references

A common design mistake is assuming any Unicode value can be turned into `&#...;`. Under the XML 1.0 profile, NUL is invalid; writing `&#0;` does not make it permitted data. The contract must choose explicit behavior: reject or perform controlled conversion, rather than letting libraries silently drop characters.

In business reporting, rejection is usually easier to audit than silent data loss. If a character must be replaced for compatibility, specify the replacement character, reconciliation impact, and how users are notified. Do not write vaguely "sanitize data" and let each service choose independently.

### 7.2. CDATA is not a security shortcut

CDATA has the closing delimiter `]]>`. Wrapping raw user strings in CDATA opening and closing markers breaks when data contains that closing sequence. Rules for CDATA are described in [W3C XML 1.0, CDATA Sections](https://www.w3.org/TR/xml/#sec-cdata-sect).

Concatenation example to avoid:

```java
String xml = "<note><![CDATA[" + note + "]]></note>";
```

If the requirement is simply transporting text, `writeCharacters(note)` is simpler. If a protocol genuinely mandates CDATA, use an implementation with verified behavior on `]]>` and inspect post-parse values. Do not assume every `writeCData` call splits sections or rejects content identically.

Do not impose a requirement banning `]]>` in all notes. That can be valid technical document content; the system should preserve it as text through proper serialization.

### 7.3. Comments and processing instructions

Business notes belong inside data elements, not inside comments or processing instructions. Those two positions have special syntax and semantics; using a text-escaping function for them does not yield an equivalent safety contract.

For instance, pushing user content into a processing instruction declaring a stylesheet can relate to which resources are loaded or how a document renders. The example's policy eliminates that need: the serializer accepts no user-supplied directives. If a product has dedicated features for stylesheets or XML templates, it must have its own threat model and requirements.

## 8. Data integrity and character encoding

### 8.1. Unicode contracts must be sufficiently concrete

For multiline text, "preserve input" needs to define at which layer preservation applies. A source string with CRLF may not retain identical representation across a typical serialize/parse cycle. Attributes should also not be chosen for data where exact whitespace matters unless the contract defines preservation behavior.

In the Java example:

- `customerDisplayName` is single-line and contains no tabs.
- `note` accepts multiline text, normalizing line endings to LF.
- Remaining characters are compared against Unicode strings under that policy.

If the contract needs exact preservation of a byte sequence, such as an attachment, specify a binary field with an encoding like Base64, byte limits, and corresponding decoding. Base64 here is a transport format; it grants no trust to decoded content and does not replace cryptographic encryption.

Vietnamese characters can be represented by multiple code-point sequences. Do not arbitrarily apply NFC/NFD in the serializer unless permitted by contract; changing normalization can affect matching, signatures, or identifiers. If normalization occurs, perform it at a defined step and reflect it in test expected values.

### 8.2. Bytes, declarations, and transport metadata

HTTP output example may use:

```http
Content-Type: application/xml; charset=UTF-8
```

with bytes produced in UTF-8 and the matching declaration:

```xml
<?xml version="1.0" encoding="UTF-8"?>
```

This is a consistent contract for the example. For SOAP or a specialized format, media type must follow the corresponding protocol; do not hardcode `application/xml` for all messages containing XML.

If using `StringWriter`, the declaration is merely text inside a string and does not yet determine how the string becomes bytes afterward. Therefore, verify the actual point writing to a stream or sending through a message broker. An unspecified-charset `getBytes()` call, or an intermediate layer re-encoding incorrectly, can break the contract even when the initial serializer was right.

Capacity limits must also state units clearly. Two thousand code points do not equal two thousand UTF-8 bytes. A representation containing many entities can be longer than source data. Operational requirements should bound field sizes, total record counts, and total artifact bytes instead of relying on a unitless "length" number.

## 9. Risks XML encoding does not solve by itself

### 9.1. XML injection and XXE are two different boundaries

In this lesson, the serializer prevents text data from becoming structure emitted by the application. When the system ingests a complete XML document, the parser may also process DTDs, external entities, or external resources. That is a different scope.

XML input requirements must control DTDs, external entities, external resources, and resource limits per specific parser. Do not assume that because export escapes properly, all import features are safe. The [OWASP XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html) advises disabling DTDs when possible, blocking external access, and treating unsupported security settings as misconfiguration.

Test helpers that re-read XML must also configure parsers safely. Do not introduce a vulnerability in test tools or artifact-inspection jobs merely because the document is labeled "system-generated."

### 9.2. XPath, schemas, and business logic

XML escaping is not XPath parameterization. If a value is extracted from XML and concatenated into an XPath expression, that is a new usage point needing separate protection. Likewise, a URL inside an attribute can still point to a disallowed target even when the attribute was escaped properly.

Schema validation can check structure, cardinality, and data types against a chosen schema. It does not prove the exporter is authorized to view the report, whom an account number belongs to, or that approval status is legitimate. Contract schemas should also not be loaded arbitrarily from user-supplied addresses; validation configuration must control resource origins. XML schema and resource risks are covered in the [OWASP XML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_Security_Cheat_Sheet.html).

### 9.3. Reusing XML data in the browser

After a parser reads a text node, a value like `<script>...</script>` becomes an ordinary text string again. If the UI takes that string and assigns it to `innerHTML`, it enters a new context. Escaping performed on the XML wire does not protect this HTML usage.

SVG and XHTML can also carry active semantics in browser environments. A well-formed XML document is not synonymous with a document safe to embed or execute. For text content in UIs, choose text display APIs and apply target-context protection. Safe sink principles and contextual protection are explained in the [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).

### 9.4. Signatures and transport security

Escaping does not encrypt secrets and does not authenticate senders. If reports contain sensitive data, authorization, transport security, artifact retention policies, and download expirations are still required.

If using XML Signature, selecting the exact signed and processed parts is a separate requirement. Do not unescape, pretty-print, or alter strings after signing and assume the signature retains its prior meaning. Signature requirements must state data scope, verification flow, and failure behavior; they must not be replaced by "escape XML."

## 10. Designing acceptance criteria

The cases below describe an acceptance plan for the illustrative feature. They are not a claim that a real system has been tested.

| Case | Representative data | Observable outcome |
| --- | --- | --- |
| Ordinary text | `An Binh Company` | Exact value preserved after parse |
| Syntax characters | `A & B < C > D` | Remains data of a single field, adds no nodes |
| Quotes in attribute | `An "Binh" 'Minh'` | Spawns no new attributes |
| Business element insertion | `</note><approvalStatus>APPROVED</approvalStatus><note>` | Remains text only; exactly one service-created status element |
| Entity-like strings | `&lt;`, `&#65;`, `&unknown;` | Preserves exact user-entered string, no arbitrary decoding |
| CDATA closing sequence | `before ]]> after` | Transported as valid text |
| Non-BMP Unicode | A valid emoji | No character loss or broken surrogate pairs |
| Disallowed characters | NUL or lone surrogate | Rejected before a successful artifact exists |
| Multiline | CRLF, CR, and LF in note | Output matches LF normalization policy |
| Boundary lengths | 120/121 code points for name; 2,000/2,001 for note | Accepted or rejected strictly per specified limits |
| Export path failure | Serializer or artifact storage fails | No success response/job with missing or incomplete file |
| Real channel transmission | Vietnamese text and multibyte characters | Bytes and metadata accurate UTF-8 across all intermediaries |

### 10.1. Structural checks instead of string searches alone

A test case should not just search for `&lt;` in output. That can miss another export path or falsely fail valid character-reference serialization.

For the report example, stronger criteria are:

1. Parse resulting bytes using a securely configured parser.
2. Confirm exact root element and contract namespace.
3. Confirm root's attribute set contains only permitted attributes.
4. Confirm exactly one `note`, exactly one `approvalStatus`, and no out-of-contract elements.
5. Confirm `note` contains no child elements created from input data.
6. Compare post-parse text/attribute values against data under Unicode and line-ending policies.
7. Confirm status value originates from the expected business source.

Inspect parent–child relationships and namespaces rather than merely counting same-named tags document-wide. In namespace-aware profiles, an element with the same local name but a different namespace must not count as a valid contract element.

### 10.2. Invariants for generative testing

Property-based tests generating diverse Unicode strings within allowed bounds can be added. A useful invariant is:

```text
parse(serialize(report)).note == normalizeLineEndings(report.note)
```

provided inputs satisfy limits and the character profile. Simultaneously, the counts and identities of permitted elements/attributes must remain unchanged. For display name, the expected value is the string accepted under the single-line policy.

Invariants must be paired with negative tests for disallowed inputs; if generators only emit valid characters, they cannot prove rejection paths work. Serialize/parse round-trip tests also do not replace partner integration tests, as receivers may apply custom rules or differing expectations on namespaces, whitespace, and limits.

### 10.3. Evidence for requirement traceability

For each requirement ID, record test case names, serializer/provider versions, observed results, and tested functional scope. This lets teams determine whether upgrading the JDK or swapping XML libraries requires re-running related cases.

A "100% of executed test cases passed" rate is meaningful only relative to the defined suite. It does not prove every output point is covered. Therefore, maintain an output-point inventory linking XML-OUT-01 to actual implementation to avoid turning a nice ratio into an overstated claim.

## 11. Failures, capacity, and partial export artifacts

Streaming XML directly to an HTTP stream saves memory, but if an error occurs after the response has begun, switching to an intact error response is difficult. Safety requirements must choose based on document size and operational mechanics.

For small documents like the example, building completely in memory before publishing is an option. For large export jobs, write to a controlled temporary artifact and flip status to "ready for download" only after serialization and storage finish. Never let users download an in-progress file and assume it is a successful report.

An error contract must clearly answer:

- Who receives the error and which error codes distinguish invalid data from system failure?
- Does any download link or success record exist after failure?
- Can jobs be retried, and do retries create duplicate artifacts or reuse stale data?
- Under what retention window are temporary artifacts purged and who has access?

Error messages do not need to echo raw note strings or entire XML documents. Request IDs, field names, error types, and job IDs can be recorded per logging policy. Logging entire sensitive payloads solely to diagnose encoding can create another data leak or output context requiring protection.

Limits should apply at appropriate layers: request size before processing, field lengths in models, record counts in reports, and total output bytes. When a limit is exceeded, terminate the job via the defined error path; never truncate an XML string at an arbitrary byte offset, as doing so can break both UTF-8 characters and document structure.

## 12. Using this lesson in requirements design

When analyzing an XML export feature, start with data and recipients: which fields have external sources, which are system-decided, and whether recipients use them for display or business decisions. Then identify exact data positions, serializers, and XML profiles; write acceptance criteria covering structure, values, and failure paths.

A design record can be concise yet traceable:

```text
Asset: integrity of reports exported to partners.
Threat: notes or display names spawn new XML structures.
Boundary: business data -> XML serializer -> transport channel.
Controls: fixed structure; text/attribute APIs; XML 1.0 profile;
          UTF-8 bytes; no unescaping after serialization.
Verification: compare tree and post-parse values; disallowed-character cases;
              limit cases; incomplete artifact checks.
Scope boundaries: input parsers, authorization, XPath, and browser contexts
                  have separate requirement sets.
```

The core point is preserving the application's control over message structure while accurately transporting contract-permitted data. When requirements specify context, structure, Unicode policy, and acceptance evidence, XML encoding becomes an engineerable and verifiable control rather than a generic label attached to any escape function.
