# Validation and Encoding Requirements

## 1. Objective and Scope

Validation and encoding address two distinct questions:

- **Validation:** does the data satisfy the field and operation contract?
- **Context-aware encoding:** when data reaches an interpreter, does it continue to be treated as data rather than altering structure or code?

In the Verification framework chapter, the objective is to specify both requirement groups, pinpoint enforcement locations, and generate verification evidence.

A valid customer name can contain apostrophes. Valid support ticket text can contain less-than, greater-than, and ampersand characters. The system must store and display that exact content without altering queries or page structure.

ASVS 5.0.0 separates input validation requirements from controls where data is used. [Validation and business logic requirements](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0_release/5.0/en/0x11-V2-Validation-and-Business-Logic.md)

This lesson uses a ticket management system as an example. Lengths, limits, and internal IDs are illustrative product choices needing adjustment for real contexts.

## 2. Distinguishing Processing Operations

| Operation | Purpose | Example |
| --- | --- | --- |
| Parsing | Convert a representation into a data structure | Read JSON into an object |
| Decoding | Unpack a contract-permitted representation | Decode URL components at the right layer |
| Normalization | Bring data to canonical form per field rules | Choose NFC for storing and comparing a text field |
| Validation | Accept or reject by type, structure, and conditions | Limit must be an integer from 1 to 100 |
| Output encoding | Represent data safely for the output context | Encode for a quoted HTML attribute value |
| Sanitization | Strip or transform disallowed content | Filter user HTML per rich-text policy |
| Parameterization | Separate command structure from values | Bind values into an SQL query |
| Authorization | Determine if subject may perform action on resource | Check read rights for format-valid ticket ID |

A parseable string is not necessarily valid business-wise. A format-valid ID does not prove the caller has access rights.

Avoid using "sanitize input" as a catch-all phrase. That phrasing obscures key questions: which property does the operation protect and where does it take effect?

For example, stripping apostrophes from usernames corrupts valid data without proving queries are safe. HTML-encoding a string also creates no general safety contract for SQL, URLs, or JavaScript.

## 3. Turning Risks into Requirements

| Risk | Invariant to Specify | Verification Point |
| --- | --- | --- |
| Out-of-domain values accepted | Every field satisfies published type, range, and rules | API and service layer |
| Two individually valid fields combine improperly | Cross-field relationships checked prior to side effects | Service and relevant state |
| Decoders across layers interpret data differently | Checked representation matches processed representation | Gateway, parser, service, and worker |
| Stored content interpreted as HTML | Plain-text fields keep rendering as literal text | User UI, admin UI, and related emails |
| Data enters query structure | Values never alter command structure | Repository and query APIs |
| URLs or attributes harbor nested contexts | Each syntax layer has appropriate controls | URL builders and renderers |
| Rejection logs hold secrets or forge entries | Diagnostic outputs follow schema and data bounds | Loggers, audits, and log viewers |

Statements like "all input must be safe" are insufficient. Rewrite as:

> The ticket search API accepts only defined fields, validates data at a trusted service layer, and rejects invalid data before executing queries. Summaries are treated as plain text across all in-scope display sinks.

Supplement with per-field contracts, usage contexts, and evidence. Every clause in a requirement needs a concrete enforcement location.

## 4. Specifying Validation per Field and Operation

### 4.1. Illustrative Data Contract

Suppose an API receives a request to search or display tickets:

| Field | Illustrative Type and Conditions | Behavior on Failure |
| --- | --- | --- |
| `ticketId` | Required; exact ASCII pattern `TCK-` and 8 digits | Reject without running target operation |
| `summary` | Required; plain text; NFC; 1–120 Unicode code points; not whitespace-only | Reject with stable error code |
| `limit` | Required; integer from 1 to 100 | Never coerce strings or bad values to defaults |
| `sortBy` | If supported, from published allowlist | Never interpolate directly into query structure |
| unknown fields | Disallowed in illustrative contract | Parser/binder rejects prior to business handling |

Additionally, the product chooses:

- Request body max 16 KiB before parsing.
- Depth and element-count limits per schema.
- Reject duplicate JSON keys within the same object.
- Never bind payloads directly onto entities holding privilege or tenant fields.
- Invalid data never mutates business state.

These limits are examples. File-upload or large-document APIs need dedicated contracts rather than loosening limits across all endpoints.

### 4.2. Data Types Are Insufficient

Parsing a value into an integer does not prove it falls in the allowed range. A valid date does not prove the end date is not before the start date.

Clarify:

- How does a missing value differ from null?
- Is an empty string accepted?
- Is implicit type coercion allowed?
- What is the unit of numeric values?
- How are numbers exceeding representable bounds handled?
- Do arrays have element limits and per-element checks?
- Do nested objects follow the same rules?

When an input is provided but invalid, never silently replace it with a default unless the contract explicitly permits that behavior.

### 4.3. Checking at a Trusted Layer

Frontends can validate for quick feedback, yet the server must enforce the contract. Data arriving from queues, partners, or databases also needs assessment at the receiver's trust boundaries.

For state-dependent rules like quotas or ticket status, check at effect time. An earlier check alone does not prevent two concurrent operations from exceeding limits together.

OWASP emphasizes structural and semantic validation plus resource limits prior to or during parsing. [Input validation guidance](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)

## 5. Decoding, Normalization, and Checked Representations

### 5.1. Clarifying Transformation Pipelines

A reference flow:

```mermaid
flowchart LR
    A[Bounded input bytes] --> B[Parse and decode per protocol]
    B --> C[Normalize per field contract]
    C --> D[Structural and business validation]
    D --> E[Data used or stored]
    E --> F[Controls at output context]
```

Every layer must know which representation data is currently in. Never decode repeatedly until strings "contain no escape characters."

Valid requests may need URL and JSON decoding across distinct layers. Specify which representation is unpacked at which step, preventing out-of-contract decoding after validation finishes.

If a field is plain text, strings resembling HTML entities may be literal content users intend to keep. Never auto-decode entities just because they look familiar.

### 5.2. Agreement on Characters and Unicode

For the ticket example:

- Components use UTF-8 per communication contract.
- Malformed bytes are rejected per parser rules.
- `summary` is normalized to NFC before validation and storage.
- Length is counted in code points post-normalization.
- The field rejects control characters and listed line separators.

Bytes, UTF-16 code units, Unicode code points, and user-perceived grapheme clusters are not the same unit.

In Java, `String.length()` counts UTF-16 code units. If the contract chooses code points, validation code must count that exact unit. If business wants to bound display clusters, another policy and counting mechanism are required.

Unicode normalization does not solve all visually similar character issues. Never treat `summary` or display names as security identifiers merely because they were normalized.

### 5.3. Do Not Apply Blanket Transformations

Trimming, lowercasing, or compatibility normalization can alter data meaning.

Passwords, tokens, signatures, or byte-exact fields need separate contracts. Never apply one "normalize every string" filter system-wide.

For the same field, validation, storage, comparison, and integrated components must agree on rules. If one layer compares pre-normalization while another compares post-normalization, the system can hold two interpretations of identical data.

## 6. Specifying Encoding Where Data Is Consumed

ASVS 5.0.0 places requirements on encoding timing and consumption contexts within the data-handling group. [Encoding and sanitization requirements](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0_release/5.0/en/0x10-V1-Encoding-and-Sanitization.md)

Inventory sinks rather than only inventorying inputs. One `summary` may flow to detail pages, admin portals, emails, logs, and exports; each place carries a distinct contract.

### 6.1. Context Matrix

| Context | Control Direction | Pitfalls to Avoid |
| --- | --- | --- |
| Text inside standard HTML elements | Proper template escaping or DOM text nodes | Injecting strings through an HTML parser |
| Fixed-name text attributes | Attribute encoding during HTML generation; quoted attribute values | Letting input choose attribute names |
| URL components | URL builders and protocol/destination checks per contract | Encoding whole URLs and assuming any target is valid |
| URL inside HTML attribute | Process URL then encode for attribute layer | Using one encoder for two syntax layers |
| JSON responses | Proper serializer and Content-Type | Hand-concatenating JSON or serving as HTML |
| Data for JavaScript | Dedicated data channels or context-specific embedding | Interpolating inputs into code or expressions |
| Dynamic CSS | Fixed property names and allowlisted values | Concatenating input into arbitrary CSS source |
| SQL | Bind parameters and restrict dynamic structures | Using HTML escaping or string concatenation |

HTML, JavaScript, URL, and CSS contexts require separate protections; DOM APIs treating data as text avoid HTML interpretation. [XSS prevention guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)

### 6.2. Encode Near Point of Use

Store business-domain values per field contract rather than pre-storing HTML entities simply because an HTML page currently renders them.

For example, a summary containing `<b>Pending confirmation & review</b>` may be valid plain text. When displayed inside a text element, users must see the literal text without creating a new `<b>` element.

Storing pre-encoded HTML and encoding again corrupts display. Reusing pre-encoded values in another context leaves old protections mismatched.

### 6.3. Contexts That Should Not Accept Dynamic Code

Never specify "encode then place anywhere." Tag names, attribute names, script blocks, event handlers, or template structures must be design-controlled.

If a feature only needs a color choice, map choices to fixed allowlisted tokens. Do not accept arbitrary CSS snippets.

If a feature needs data for JavaScript, use a separate JSON response handled by controlled application code instead of injecting data into script sources.

## 7. Output Examples: Plain Text, URLs, and JSON

### 7.1. Displaying Plain Text via DOM

Suppose a page has a fixed element:

```html
<span id="ticket-summary"></span>
```

Client-side code:

```javascript
const summaryElement = document.querySelector("#ticket-summary");
summaryElement.textContent = ticket.summary;
```

In this standard element, `textContent` creates text content; it does not perform HTML encoding. Pass raw text values, never pre-encoded HTML entities.

Do not generalize that usage to contents of `<script>` or `<style>` elements, where data carries different semantics.

### 7.2. Building Links with Fixed Structure

Example using DOM and URL APIs:

```javascript
const destination = new URL("/tickets", window.location.origin);
destination.searchParams.set("q", ticket.summary);

const link = document.querySelector("#ticket-search-link");
link.href = destination.href;
link.textContent = "Open results";
```

Here, path and origin come from chosen application structure, while `summary` is only one parameter's value.

If replaced with a full user-supplied URL, define contracts checking permitted protocols and destinations. If the server fetches that URL outbound, add network destination controls for SSRF risks.

When rendering HTML server-side, a properly built URL still enters attributes via HTML-layer encoding. Assigning DOM properties as shown avoids manual markup string construction.

### 7.3. Valid JSON and Safe HTML Are Separate Contracts

Serializers produce syntactically valid JSON. JSON responses must be served with appropriate `Content-Type`.

A valid JSON string is not automatically safe when pasted verbatim into HTML or inline scripts. If embedding data, use mechanisms tailored to that embedding context and test with actual parsers.

Clients consuming JSON must also honor sink contracts. Parsing JSON and feeding a plain-text field into an HTML parser removes protections provided by prior serialization.

### 7.4. SQL and Other Interpreters

Values entering SQL must flow through proper query APIs. Validating usernames does not replace parameter binding.

Column names or dynamic sort structures must map from allowlisted options. Never drop inputs into query structures merely because they passed a generic escape helper.

Similarly, requirements for OS commands, headers, or export formats must state the exact interpreter and value domain. Valid CSV quoting alone does not prove spreadsheet clients will not evaluate values as formulas.

## 8. Rich Text Needs a Dedicated Sanitization Contract

If the product allows formatted HTML, define policies covering:

- Which tags are allowed.
- Which attributes are allowed per tag.
- Which protocols and URL types are allowed.
- Whether external images or resources are allowed.
- Size and complexity limits.
- Where sanitization occurs and policy version.
- Where results may be rendered as HTML.

ASVS includes requirements for untrusted HTML from editors; use maintained specialized libraries or mechanisms. [User HTML requirements](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0_release/5.0/en/0x10-V1-Encoding-and-Sanitization.md)

The ticket example currently accepts only plain text. Thus, enabling HTML rendering to preserve user formatting is unnecessary.

Adding rich text later is a contract change requiring risk assessment and re-verification. Never switch a plain-text sink to raw HTML just to make text "look nicer."

Sanitized output needs clear provenance and must be used only per matching policy. Appending untrusted markup post-sanitization introduces unchecked content.

A type name like `SafeHtml` holds value only when creation authority is controlled. Never allow arbitrary strings to be wrapped via an unjustified bypass helper.

## 9. Java Example: Contract-Based Field Validation

This snippet uses Java 17+ and the standard library. It illustrates validating three fields of the example without performing HTTP parsing or output encoding.

```java
import java.text.Normalizer;
import java.util.regex.Pattern;

public record TicketSearchInput(
        String ticketId,
        String summary,
        Integer limit) {

    private static final Pattern TICKET_ID =
            Pattern.compile("TCK-[0-9]{8}");

    public TicketSearchInput {
        if (ticketId == null
                || !TICKET_ID.matcher(ticketId).matches()) {
            throw new IllegalArgumentException("TICKET_ID_INVALID");
        }

        if (summary == null || hasUnpairedSurrogate(summary)) {
            throw new IllegalArgumentException("SUMMARY_INVALID_UNICODE");
        }

        summary = Normalizer.normalize(summary, Normalizer.Form.NFC);

        int codePoints = summary.codePointCount(0, summary.length());
        boolean forbiddenCharacter = summary.codePoints().anyMatch(
                cp -> Character.isISOControl(cp)
                        || cp == 0x2028
                        || cp == 0x2029);

        if (summary.isBlank()
                || codePoints > 120
                || forbiddenCharacter) {
            throw new IllegalArgumentException("SUMMARY_INVALID");
        }

        if (limit == null || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("LIMIT_OUT_OF_RANGE");
        }
    }

    private static boolean hasUnpairedSurrogate(String value) {
        return value.codePoints().anyMatch(
                cp -> cp >= 0xD800 && cp <= 0xDFFF);
    }
}
```

### 9.1. What Is Checked

- `ticketId` matches the entire published pattern.
- `summary` has valid Unicode representation per example rules.
- `summary` is normalized before measurement.
- `summary` is non-blank and does not exceed 120 code points.
- `summary` is single-line per the defined prohibited character set.
- `limit` is non-null and within range.

Apostrophes, less-than, greater-than, and ampersands are not globally banned. They stay as data under the plain-text contract.

### 9.2. Responsibilities in Other Layers

HTTP adapters must still check:

- Body size limits prior to object creation.
- Actual JSON types, rejecting out-of-contract string-to-number coercion.
- Required fields, duplicate keys, and unknown fields.
- Parse errors and structural limits.

After construction, the service still checks ticket access permissions, business relationships, and current state. Renderers, repositories, and sinks still apply their context-specific controls.

Exception messages in the example carry stable codes only, never interpolating raw input. Error handlers must translate them into safe responses without leaking stack traces.

Unicode rules here serve a single-line summary. Do not copy the exact same ban list onto multi-line comments, passwords, or identifiers having different contracts.

## 10. Writing Verifiable Requirements

| Internal ID | Requirement | Acceptance Criteria |
| --- | --- | --- |
| SEC-VE-01 | Each field must define type, length, value range, and missing/null semantics | Contract implemented with boundary tests |
| SEC-VE-02 | Inputs must be validated at a trusted service layer | Bypassing frontend never admits invalid data |
| SEC-VE-03 | Parsing and validation must enforce resource limits | Oversized inputs rejected safely before business processing |
| SEC-VE-04 | Layers must align on decoding and normalization | Checked representations cannot be altered by out-of-contract decodes |
| SEC-VE-05 | Cross-field relationships and states must be checked | Invalid combinations produce zero business effects, including in-scope concurrency |
| SEC-VE-06 | Plain text must render as literal data in all in-scope sinks | Content never creates out-of-contract nodes or code |
| SEC-VE-07 | Each output context must use an appropriate API or encoder | Never share one generic encoder across HTML, URLs, JSON, and SQL |
| SEC-VE-08 | Rich HTML renders only under managed sanitization policies | Content and bypass paths verified against chosen tag/attribute/URL sets |
| SEC-VE-09 | Stored and re-read data preserve the same contract | Admin pages and re-read paths never interpret plain text as HTML |
| SEC-VE-10 | Invalid inputs must not leak secrets via errors or logs | Stable error codes; zero tokens, sensitive content, or full requests out of policy |
| SEC-VE-11 | Evidence must tie to exact candidate and processing config | Linked to relevant revision, artifact, schema, renderer, or policy |
| SEC-VE-12 | Contract changes or new sinks trigger re-evaluation | Old results never auto-approve an untested new context |

Criteria must name exact scope. For example, list which customer, admin, and email views `SEC-VE-06` covers; saying "all outputs" does not substitute for a real inventory.

Valid values still require authorization. `SEC-VE-01` must never be cited as proof that any pattern-valid ticket ID is readable.

## 11. Linking to ASVS 5.0.0

IDs below are reference pointers for building a baseline; brief summaries do not replace full source requirement text.

| ID | Role in Specification |
| --- | --- |
| v5.0.0-2.1.1 | Document data-structure validation rules |
| v5.0.0-2.1.2 | Document logic and contextual consistency rules |
| v5.0.0-2.2.1 | Enforce validation per expected domain or structure |
| v5.0.0-2.2.2 | Enforce at a trusted service layer |
| v5.0.0-2.2.3 | Validate data combinations |
| v5.0.0-1.1.1 | Control decoding timing |
| v5.0.0-1.1.2 | Encode at appropriate step prior to interpreter |
| v5.0.0-1.2.1 | Context-aware output encoding |
| v5.0.0-1.2.2 | Handling data in URLs |
| v5.0.0-1.2.3 | Handling data in JavaScript and JSON |
| v5.0.0-1.2.4 | Protecting data queries |
| v5.0.0-1.3.1 | Sanitizing user HTML |

Reference sources: [V2 of 5.0.0](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0_release/5.0/en/0x11-V2-Validation-and-Business-Logic.md), [V1 of 5.0.0](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0_release/5.0/en/0x10-V1-Encoding-and-Sanitization.md).

When adopting into a baseline, read each requirement's conditions and levels. Some conditions vary by level; never infer purely from short titles.

Limits like 16 KiB, 120 code points, or `limit` 100 in this lesson are example specifications, not general ASVS mandates.

## 12. Designing Tests by Data and Context

| Scenario | What to Observe | Expected Outcome |
| --- | --- | --- |
| Missing field, null, or empty string | Response and business side effects | Matches per-field contract |
| `limit` as string, out-of-range, or unrepresentable number | Parser, binder, and service | No coercion or numeric wrap out of policy |
| `ticketId` matching only part of pattern | Validation outcome | Rejected |
| `summary` at 120 boundary and over boundary | Post-normalization measurement unit | Accepted or rejected accurately at boundary |
| Non-BMP characters and combining marks | Stored, read, and length values | Matches published Unicode rules |
| Malformed bytes or unpaired surrogates | Parser and validator | Rejected per contract |
| `summary` with apostrophes and HTML characters valid as plain text | Storage and UI | Preserves meaning, not stripped |
| Same content across gateway, API, and worker | Representation prior to point of use | No out-of-contract re-decoding |
| Request with duplicate keys or unknown fields | Parser and binding | No silent loss picking one value |
| Nested objects or arrays with invalid elements | Element-wise validation | Does not check only outer layer |
| Oversized or overly deep payloads | Resources and errors | Bounded rejection without further processing |
| Plain text re-read in admin portal | DOM and rendered data | Generates zero data-driven HTML structure |
| URL parameter containing special characters | Constructed URL and target request | Value stays a single parameter per contract |
| Full URL outside permitted set | Usage decision | Not accepted merely because HTML-encoded |
| JSON response with syntax-sensitive strings | Serializer, headers, and client usage | Valid JSON and proper client sink |
| Rich text with out-of-policy content | Sanitizer and renderer outputs | Prohibited elements unrendered |
| Changing serializer or template engine | Affected sinks | Rerun related verification suite |
| Validation failure carrying secret canary | Logs, telemetry, and responses | Canary never leaks out of policy |

### 12.1. Given/When/Then Criteria for Plain Text

```text
Given:
  Summary is specified as plain text.
  Test content includes <, >, &, apostrophes,
  and a harmless markup snippet.
  The ticket saves successfully.

When:
  An authorized user views the ticket on customer and admin pages.

Then:
  Displayed content preserves literal text meaning.
  Data creates no new HTML elements outside page structure.
  No raw-HTML rendering path exists for this field.
  Results are checked across all in-scope sinks.
```

Tests must observe the DOM or actual rendering mechanism. Finding an entity string inside an HTTP response may be insufficient to establish client-side behavior.

### 12.2. Criteria for Rejecting Invalid Inputs

```text
Given:
  Limit is specified as an integer from 1 to 100.
  An authenticated request sends an out-of-range value.

When:
  The API processes the request.

Then:
  Returns validation error per contract.
  Does not silently substitute a default value.
  Executes no business operation with invalid values.
  Does not dump full request into error logs.
```

Test direct endpoints as well, not just UI interactions.

### 12.3. Combining Verification Layers

- Unit tests verify field contracts and pure relationships.
- Parser/binder tests confirm types, duplicate keys, and structural limits.
- Reviews or SAST help trace data flows to sinks.
- Integration tests confirm transformations across components.
- Browser tests confirm content is interpreted accurately.
- Fault and resource tests confirm behavior when data cannot be processed.

Never extrapolate full multi-context coverage from a single evidence type.

## 13. Evidence, Failures, and Verification Decisions

An adequate report links:

- Risks and requirement IDs.
- Schemas or field contracts.
- Decoding and normalization steps.
- Sinks and protection mechanisms.
- Candidate, configuration, and policy under test.
- Boundary, rejection, and happy-path results.
- Remaining limitations.

Distinguish:

```text
PASS:
  Conditions tested and evidence satisfies the contract.

FAIL:
  Violation observed.

INCONCLUSIVE:
  Insufficient data or environment/tools prevent conclusion.

NOT_TESTED:
  Checks not yet executed.
```

An untested renderer or module must never count as PASS solely due to zero findings.

If errors happen post-validation yet pre-effect, define exact behavior. For stateful or multi-step ops, rejections must leave no out-of-contract business state.

Evidence may contain source, requests, or user content. Restrict data, read access, and retention appropriately; use synthetic data and unprivileged canaries for test cases.

## 14. Common Mistakes and Requirement Maintenance

| Mistake | How to Improve |
| --- | --- |
| Banning a character list to prevent all injection | Write field contracts and sink-specific controls |
| Trusting frontend validation | Enforce at server and data-intake boundaries |
| Checking only data types | Add ranges, units, combinations, and states |
| HTML-encoding every string before storage | Store domain values per contract, handle at consumption context |
| Decoding after validation | Specify transformation pipelines and validate exact consumed form |
| Using regex to parse or sanitize rich HTML | Use parsers and sanitizers suited to the task |
| Passing pre-encoded HTML entities to `textContent` | Pass literal text to plain-text sinks |
| Assuming valid JSON works everywhere | Check embedding contexts and client sinks |
| Using HTML encoders to protect URLs or SQL | Use mechanisms belonging to each interpreter |
| Disabling auto-escaping to fix display bugs | Find root cause of double encoding or mismatched contracts |
| Treating format-valid IDs as sufficient authorization | Enforce resource-level authorization |
| Checking data only on intake | Inventory and test re-read, export, and admin paths |

When adding fields, altering data types, or swapping parsers, serializers, template engines, or rich-text policies, re-evaluate related requirements and evidence.

The traceability chain to maintain is: risks, data contracts, checkpoints, consumption contexts, criteria, and evidence. Validation keeps data within defined functional domains; controls at point of use keep data playing its proper role inside every interpreter. When both are clearly specified, teams verify actual security behavior instead of relying on a vague notion that data has been "cleaned."
