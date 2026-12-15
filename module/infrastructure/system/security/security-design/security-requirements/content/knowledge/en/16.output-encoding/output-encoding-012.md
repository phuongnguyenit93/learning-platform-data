# Safe serialization

## 1. Safe serialization starts from the output contract

Serialization is converting structured data into a transmittable or storable representation, such as converting a Java object into JSON. In the Output encoding chapter, the problem to solve is keeping data in the role of data as it crosses an output boundary, rather than becoming unintended syntax or code.

For example, a course title may contain quotes, newlines, `<` symbols, or Vietnamese text. A JSON serializer handles those characters per JSON syntax. Yet if the entire JSON is then concatenated into an HTML page, another parser enters the picture. "Already serialized as JSON" does not prove "can be placed anywhere on a page."

In the security requirements module, a safe serialization contract must simultaneously answer:

- Which objects and fields are permitted for disclosure to the recipient?
- How are data types, value domains, and meanings of each field preserved?
- Will the representation go to a JSON parser, HTML parser, or another context?
- When serialization fails or data exceeds limits, how does the system behave?
- What evidence confirms the output has accurate structure, proper authorization, and proper usage location?

A serialization library solves an important part of this contract. Decisions on authorization, field selection, and usage destinations remain part of application design.

This lesson focuses on JSON outputs of Java web applications and delivering data to browsers. Native Java object serialization and reconstructing object graphs from untrusted sources are outside this scope; do not enable arbitrary deserialization mechanisms to serve the examples below.

## 2. Five properties of a verifiable serialization path

| Property | Question | Example flaw to prevent |
| --- | --- | --- |
| Syntactic correctness | Does output belong to the published format? | Quotes in title break hand-concatenated JSON |
| Semantic preservation | Can the receiver preserve critical types and values? | Large IDs get rounded when read as JavaScript Number |
| Disclosure authorization | Are only fields the viewer may see included? | Serializing entity leaks tokens or internal notes |
| Context appropriateness | Does the representation fit the next parser? | Valid JSON terminates a `script` element in HTML |
| Bounds and error behavior | Are size limits and explicit errors defined? | Half-sent response or fallback via `toString()` |

For instance, the contract for a course card may disclose only `courseId`, `title`, `summary`, `lessonCount`, and `publishedAt`. This is a data-authorization choice made before discussing escaping. Escaping a private field accurately does not make disclosing that field valid.

Likewise, JSON syntax does not describe the semantics of IDs, time zones, or counts. Design teams must finalize these semantics so Java, browsers, and other services do not interpret the same payload differently.

## 3. Use serializers for structure, never concatenate JSON strings

### 3.1. Why manual concatenation easily breaks structure?

```java
// Example to avoid.
String json = "{\"title\":\"" + title + "\"}";
```

If `title` contains quotes or backslashes, content can terminate the string being constructed. Adding a command to replace quotes fails to handle complete string syntax, control characters, nulls, and other data types.

Instead, create a DTO with explicit fields and pass the DTO to a serializer. Do not build JSON from `Map.toString()`, do not concatenate entity `toString()` results, and do not ask clients to pre-send an "escaped JSON" snippet for the server to copy verbatim into responses.

JSON has specific rules for strings, numbers, booleans, null, objects, and arrays. Its media type is `application/json`; JSON exchanged between systems must use UTF-8. Object member names should be unique, as parsers can handle duplicate names differently. [RFC 8259: The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html).

### 3.2. Select data before serializing

Suppose an internal entity has the following fields:

```text
CourseEntity
  id
  title
  summary
  lessonCount
  publishedAt
  tenantId
  authorPrivateEmail
  moderationNotes
  unpublishedLessonIds
```

A public catalog page does not need the entire entity. A small DTO lets reviewers immediately see which dataset can appear in responses while reducing the risk that a new entity getter accidentally becomes an API field.

The design flow should be:

```text
Identify recipient and objects authorized to view
→ select fields per response contract
→ validate types, domains, and limits
→ construct DTO
→ serialize for concrete destination
→ transmit or render via specified mechanism
```

A DTO does not replace course access authorization checks. It restricts fields after the application has properly resolved the target object and recipient permissions.

## 4. JSON over HTTP and JSON inside HTML are two different destinations

| Destination | First parser involved | Required output contract |
| --- | --- | --- |
| HTTP JSON API | Receiver's JSON parser | Valid JSON, UTF-8, proper media type, and explicit schema |
| `script type="application/json"` data block in HTML | HTML parser first, JSON parser second | Both valid JSON and non-breaking for HTML element boundary |
| JSON placed inside an HTML attribute | HTML attribute parser first | Proper HTML attribute representation, then parse JSON |
| Content assigned to text element via DOM | DOM text API | Use post-parse values as text, never build HTML |
| JavaScript code built from JSON | HTML and JavaScript may both participate | Avoid this design if only transferring data |

A standalone JSON API can contain literal `<` inside strings while remaining valid JSON. Yet when copying that same representation into HTML source, the application must also account for HTML boundaries. Choosing a library because it conforms to JSON does not mean it protects every nested position in HTML by default.

### 4.1. `application/json` type does not erase tag-closing boundaries

The pattern below is unsafe if `RAW_JSON` is generated only by an ordinary JSON serializer:

```html
<!-- Example insertion site requiring a serializer dedicated to HTML targets. -->
<script id="course-data" type="application/json">RAW_JSON</script>
```

The data block element does not execute content as JavaScript, yet the HTML parser still determines where the element ends. A string value containing a `script` closing tag sequence can alter the HTML tree if emitted verbatim in page source. JSON quotes do not stop the HTML parser from acting first. [WHATWG HTML: restrictions for contents of script elements](https://html.spec.whatwg.org/multipage/scripting.html#restrictions-for-contents-of-script-elements).

One control for this exact data block is configuring the serializer to represent every literal `<` in field names and string values as the JSON Unicode escape `\u003C`. When read via `JSON.parse`, the data value is restored; in HTML source, no literal `<` from data strings remains to open a tag. Escaping `>` and `&` can be added per application policy.

This is a contract for JSON inside data block content, not a generic encoder for HTML attributes, CSS, or URLs. Do not take a helper from this position and attach it elsewhere just because its output is "already escaped."

### 4.2. Do not HTML-encode all JSON inside data blocks

Inside a `script` data block, HTML character references are not processed like ordinary HTML text content. Turning every JSON quote into `&quot;` can prevent the content from parsing as intended JSON. Choose the representation mechanism matching the insertion position's parser rather than using HTML encoding for every data format.

The preferred option when architecturally suitable is having the browser call a separate JSON endpoint. That eliminates nesting JSON into HTML source. If initialization data is needed inside HTML to meet page-load requirements, use a helper with an explicit name, contract, and usage scope.

## 5. Java example: two writers for two contracts

The following example uses Java 17 and Jackson 2.x APIs in `com.fasterxml.jackson.*` packages. This is illustrative code for applications holding corresponding dependencies; it does not require changing build configuration of the learning module. Library versions must follow the project's approved list.

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.SerializableString;
import com.fasterxml.jackson.core.io.CharacterEscapes;
import com.fasterxml.jackson.core.io.SerializedString;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectWriter;

public final class CourseJson {
    public record CourseView(
            String courseId,
            String title,
            String summary,
            int lessonCount,
            String publishedAt
    ) {}

    private static final ObjectWriter API_WRITER =
            new ObjectMapper().writerFor(CourseView.class);

    private static final ObjectWriter HTML_DATA_WRITER = createHtmlDataWriter();

    public static String forApi(CourseView view) throws JsonProcessingException {
        return API_WRITER.writeValueAsString(view);
    }

    public static String forHtmlDataBlock(CourseView view)
            throws JsonProcessingException {
        return HTML_DATA_WRITER.writeValueAsString(view);
    }

    private static ObjectWriter createHtmlDataWriter() {
        JsonFactory factory = new JsonFactory();
        factory.setCharacterEscapes(new HtmlDataEscapes());
        ObjectMapper mapper = new ObjectMapper(factory);
        return mapper.writerFor(CourseView.class);
    }

    private static final class HtmlDataEscapes extends CharacterEscapes {
        private static final SerializableString LESS_THAN =
                new SerializedString("\\u003C");
        private static final SerializableString GREATER_THAN =
                new SerializedString("\\u003E");
        private static final SerializableString AMPERSAND =
                new SerializedString("\\u0026");

        private final int[] ascii;

        private HtmlDataEscapes() {
            ascii = CharacterEscapes.standardAsciiEscapesForJSON();
            ascii['<'] = ESCAPE_CUSTOM;
            ascii['>'] = ESCAPE_CUSTOM;
            ascii['&'] = ESCAPE_CUSTOM;
        }

        @Override
        public int[] getEscapeCodesForAscii() {
            return ascii;
        }

        @Override
        public SerializableString getEscapeSequence(int ch) {
            return switch (ch) {
                case '<' -> LESS_THAN;
                case '>' -> GREATER_THAN;
                case '&' -> AMPERSAND;
                default -> null;
            };
        }
    }

    private CourseJson() {}
}
```

`CharacterEscapes.standardAsciiEscapesForJSON()` provides a copy of the standard JSON escape table to extend with policy. Customization applies to field names and string values without rewriting the serializer algorithm. The factory is configured before creating the writer and is never mutated per request. [Jackson: CharacterEscapes](https://raw.githubusercontent.com/FasterXML/jackson-core/2.20/src/main/java/com/fasterxml/jackson/core/io/CharacterEscapes.java), [Jackson: JsonFactory](https://raw.githubusercontent.com/FasterXML/jackson-core/2.20/src/main/java/com/fasterxml/jackson/core/JsonFactory.java).

Example data that passed contract and authorization checks:

```java
CourseJson.CourseView view = new CourseJson.CourseView(
        "9007199254740993",
        "A < B & \"Java\"",
        "Two lines:\nVietnamese text and emoji 👩‍💻",
        12,
        "2026-11-27T01:00:00Z"
);

String apiBody = CourseJson.forApi(view);
String htmlData = CourseJson.forHtmlDataBlock(view);
```

`apiBody` is for standalone JSON responses. `htmlData` is strictly for the content of the fixed data block announced by the helper. The two representations may differ in bytes yet must recover identical field values after parsing.

The DTO in the example describes only output shape. It does not check how long `title` is, whether `lessonCount` is negative, or whether `publishedAt` follows timestamp rules. Services constructing DTOs must perform those checks per contract before calling writers.

Do not let request data control `CharacterEscapes`, class names, DTO types, or serializer selection. Choose writers by application-controlled destination, never by a client-sent "trusted" flag.

## 6. Delivering data to browsers while preserving data role

### 6.1. Separate JSON endpoint option

The example's success response has these characteristics:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Content-Type-Options: nosniff
Cache-Control: private, no-store

{"courseId":"9007199254740993","title":"Java Course","summary":"Fundamentals","lessonCount":12,"publishedAt":"2026-11-27T01:00:00Z"}
```

The cache policy here assumes responses are specific to authenticated users; this is a scenario choice, not a blanket rule for all JSON APIs. A genuinely public catalog may need a different cache policy once disclosed data is clearly defined.

`nosniff` enforces media-type checking for destinations like scripts or stylesheets per Fetch; it does not validate JSON schemas and does not protect cases where the application itself passes data into `innerHTML`. [Fetch Standard: X-Content-Type-Options](https://fetch.spec.whatwg.org/#x-content-type-options-header).

Client code uses parsed values as text:

```javascript
async function loadCourse(courseId, titleElement, summaryElement) {
  if (typeof courseId !== "string" || !/^[1-9][0-9]{0,18}$/.test(courseId)) {
    throw new TypeError("Invalid course ID");
  }

  const response = await fetch(
    `/api/courses/${encodeURIComponent(courseId)}/card`,
    { headers: { Accept: "application/json" } }
  );

  if (!response.ok) {
    throw new Error("Course data unavailable");
  }
  const mediaType = (response.headers.get("Content-Type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();
  if (mediaType !== "application/json") {
    throw new TypeError("Unexpected response type");
  }

  const data = await response.json();
  if (data === null || typeof data !== "object" || Array.isArray(data)
      || typeof data.title !== "string"
      || typeof data.summary !== "string"
      || data.courseId !== courseId
      || !Number.isInteger(data.lessonCount)
      || data.lessonCount < 0 || data.lessonCount > 10000) {
    throw new TypeError("Unexpected course payload");
  }
  if ([...data.title].length > 200 || [...data.summary].length > 2000) {
    throw new TypeError("Course text exceeds contract");
  }

  titleElement.textContent = data.title;
  summaryElement.textContent = data.summary;
}
```

ID domains, lesson counts, and lengths in the code are sample policies of this lesson. The client checks the contract subset needed to protect the display path; the server remains primarily responsible for data and access permissions. Checking string sizes after parsing does not replace server response limits or ingestion resource limits.

Never use `eval` to read JSON. Also never swap `textContent` for `innerHTML` to "keep formatting" on titles. After parsing, strings are original data values again; subsequent usage must still fit the target context.

### 6.2. In-HTML initialization data block option

If the application must send data directly inside the page, a narrow helper can construct a fixed element using output from the right writer:

```java
String dataBlock = "<script id=\"course-data\" type=\"application/json\">"
        + CourseJson.forHtmlDataBlock(view)
        + "</script>";
```

Only outputs from a helper with this contract may be inserted verbatim at the corresponding template position. Do not use it as an excuse to disable auto-escaping for other data, and do not let input control tag names or attributes of the data block.

Client reads data without executing it:

```javascript
const node = document.getElementById("course-data");
if (!(node instanceof HTMLScriptElement) || node.type !== "application/json") {
  throw new TypeError("Missing course data block");
}

const course = JSON.parse(node.textContent);
// Apply schema validation before using fields.
// When displaying title/summary, use textContent on text elements.
```

Never copy `node.textContent` into an executable script tag, never pass through `eval`, and never decode escapes with a separate helper prior to `JSON.parse`. The JSON parser handles restoring format escapes.

This pattern publishes only a data snapshot needed by the UI. Sensitive decisions such as whether a learner may enroll in or access a lesson must still be checked by the server on action requests; never treat client data blocks as sources of authorization.

## 7. Preserving data semantics between Java and JavaScript

### 7.1. Large IDs require a contract that preserves values

JSON numbers carry no metadata saying a number is a Java `long`. Browsers commonly use JavaScript `Number`, so large integers can lose precision. RFC 8259 notes the integer range `-(2^53)+1` to `(2^53)-1` for exact interoperability across implementations using binary64. [RFC 8259: numbers](https://www.rfc-editor.org/rfc/rfc8259.html#section-6).

For systems with IDs exceeding that range, specify IDs as decimal strings throughout APIs and clients. Do not serialize IDs as numbers and coerce to strings after the browser has already rounded them. In the example, `"9007199254740993"` is a string identifier, not an arithmetic value.

Requirements must cover both schema and client behavior: IDs stay strings during comparisons, request construction, and state storage. Fixing only the server serializer while letting the client call `Number(courseId)` still breaks the contract.

### 7.2. Do not let special values silently change meaning

In JavaScript, `JSON.stringify` has rules such as omitting object properties valued `undefined`, converting `NaN` and infinity to `null`, or throwing on `BigInt` by default without custom conversion. Thus, serializer success does not prove business data remains accurate. [ECMAScript: JSON.stringify](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.stringify).

For the course example, `lessonCount` cannot be `null` or a fractional number. Services must compute and validate it before constructing DTOs. If an intermediate JavaScript step yields a non-finite value, that is a contract failure to handle, not a value allowed to turn silently into missing data.

### 7.3. Dates, null, and missing fields must be defined

A sample contract may stipulate:

| Field | Example convention | Reason |
| --- | --- | --- |
| `courseId` | Digit-only string, value preserved | Avoids ID alteration via client numeric types |
| `title` | Required string, max 200 code points | Controls display data and size |
| `summary` | Required string, max 2000 code points; empty allowed | Distinguishes absent description from missing-field error |
| `lessonCount` | Integer 0–10000 | Domain for sample course card page |
| `publishedAt` | UTC-normalized timestamp string; unpublished uses another endpoint | Avoids guessing time zones or overloading null meanings |

Do not auto-normalize Unicode across all fields without examining business needs. For display content, retain Vietnamese characters and emojis per contract; for identifiers, apply dedicated rules. Serializers are not the place to silently alter names or rewrite IDs to look "prettier."

Thresholds in the table are choices illustrating how to specify. In real projects, align with storage limits, UI constraints, and existing consumers rather than copying a set of numbers and calling them universal standards.

## 8. Serialize only once at the exact boundary

A common integration bug is serializing a DTO into a string and passing that string to an HTTP layer that serializes automatically:

```text
DTO {title: "Java"}
→ serialized into JSON text
→ framework serializes that text as a JSON string
→ client receives a string instead of the expected object
```

In a framework with a JSON converter, typically return the DTO so the converter runs once. If writing JSON bytes explicitly, configure the response for raw JSON output so another converter does not wrap it again.

Similarly, do not HTML-encode `title` before putting it into an API DTO. Clients might receive literal `&lt;` instead of `<`. Each boundary has its own representation mechanism; stored data and business DTOs should not embed escapes meant for a single presentation target.

Do not loop decoding until "no escapes remain." For example, a user may genuinely want to write the six characters `\u003C` inside guide content. The JSON parser must restore the exact string in one parse; the application must not further transform that content into another character outside the contract.

## 9. Limits and error handling are part of the requirement

Safe serialization must define limits at the data model and output stream rather than relying solely on whether a library throws an exception. For the sample course-card page, one might cap responses at 100 cards, bound each field length, and cap post-UTF-8 body size per endpoint budget.

For small responses, the application can complete serialization inside a bounded buffer before committing a successful response. On error, return a unified error contract; never return half an object with an error message appended at the end. For large datasets requiring streaming, design format, incomplete-data detection, and client interruption behavior separately.

Avoid fallbacks like:

```java
// Example to avoid.
try {
    return writer.writeValueAsString(value);
} catch (Exception failure) {
    return value.toString();
}
```

This fallback breaks the published output format and can expose internal details to recipients. A serialization failure does not grant permission to disclose diagnostic object representations.

Error observability should record event code, endpoint, correlation ID, and necessary technical info per log policy. Never log entire DTOs containing personal info or secrets just to see which character caused the error. Error display paths must also use context-appropriate APIs or templates.

## 10. Specifying a security requirements set for the scenario

| ID | Sample requirement | Acceptance evidence |
| --- | --- | --- |
| SR-SER-01 | Each endpoint serializes only its defined DTO; never emits entities or arbitrary objects | Response schema and cross-check of actual field set |
| SR-SER-02 | All JSON output is created via project serializers; never concatenate JSON structure with data strings | Inspect response write paths and fixtures with special characters |
| SR-SER-03 | JSON APIs use UTF-8, `application/json`, and `nosniff` per endpoint policy | Inspect headers, body bytes, and client handling |
| SR-SER-04 | JSON in HTML data blocks uses a writer dedicated to that target; data emits no literal `<` in JSON source | Inspect page source, post-parse DOM, and recovered JSON |
| SR-SER-05 | Clients read via JSON parser and pass `title`/`summary` to text sinks; never `eval` or build HTML from those fields | Inspect path from response to DOM |
| SR-SER-06 | Large IDs are published and used as strings; no conversion through `Number` | Cases with IDs exceeding client exact integer range |
| SR-SER-07 | Lengths, numeric domains, element counts, and response sizes have agreed limits | Boundary and over-limit tests at service/endpoint |
| SR-SER-08 | Serialization errors never return fallback representations or internal data | Simulated writer failure and error contract verification |
| SR-SER-09 | Disclosed field set does not change when internal entities gain new getters | Regression test checking DTO field allowlist |
| SR-SER-10 | Serialized results are used only at destinations published by their helpers | Inventory of helpers, consumers, and template insertion points |

These requirements must link to the threat model. For example, SR-SER-01 and 09 address over-disclosure; SR-SER-04 and 05 keep data from becoming page structure; SR-SER-06 preserves identifiers across runtimes; SR-SER-07 and 08 limit impact when data or systems fail.

A requirement stating only "use Jackson" cannot replace the items above. The same library can be used with overly broad entities, wrong-target writers, or configurations mutating between requests.

## 11. Designing acceptance cases by properties to protect

This section describes how to verify a product implementation; it does not claim tests were executed in this lesson.

### 11.1. Content and data-type fixtures

| Data | Property tested | Expectation |
| --- | --- | --- |
| Title with `"` and backslash | JSON syntax and round-trip | Parses cleanly, recovers exact content |
| Description with newline, tab | String with valid control characters | Serializer escapes properly and parser recovers accurately |
| Vietnamese text, non-BMP emoji | Unicode and UTF-8 bytes | No character loss or split content |
| Literal string `\u003C` | No redundant decoding | Remains user-supplied string after a single parse |
| String containing `script` closing tag | HTML data block boundary | Creates no unexpected HTML elements |
| Strings with `<`, `>`, `&` | HTML data writer policy | JSON source follows agreed escapes, recovered values remain exact |
| ID `9007199254740993` | Identifier preservation | Received as exact string, not rounded |
| Negative or fractional `lessonCount` at source | Data domain | Blocked before producing successful response |
| Missing or null required field | Schema | Error behavior per contract, never auto-converted to `"null"` string |
| Summary exceeding 2000 code points | Example limit | Rejected or handled per defined policy; no silent truncation |

Code-executing payloads are unnecessary to prove HTML boundaries. Use fixtures like `</script><div id="serialization-marker">marker</div>` and verify no `serialization-marker` element is created from data. That string must appear as data after JSON parsing if permitted by the field's content domain.

### 11.2. Check semantics rather than byte comparisons alone

Two JSON strings may differ in escaping yet recover identical values. For the two-writer example, the key criterion is that post-parse DTOs share identical published fields. Do not require the API writer and HTML data writer to emit identical byte strings.

Conversely, comparing post-parse objects alone does not prove HTML containment. For data blocks, also inspect the post-HTML-parse document: right count of data blocks, no elements spawned from markers, no new scripts appearing, and the client reading JSON from the exact designated element.

For data authorization, fixtures should intentionally populate source entities with recognizable private emails, moderation notes, and internal fields. Response DTOs must contain neither names nor values of those fields. Perfect escaping is still a FAIL if unauthorized data is disclosed.

### 11.3. Test the entire integration path

A unit test of a writer will not catch reverse proxies altering media types, templates escaping an extra time, or frameworks wrapping JSON strings. Integration cases are needed for endpoints and pages using data blocks, with criteria:

- Actual headers and bodies conform to the endpoint's contract.
- Clients receive schema-compliant objects rather than double-serialized strings.
- Data reaches only designated UI sinks.
- Failures before a successful response leak no stack traces or internal DTOs.
- User-specific responses are not shared through caches against policy.

Each case must reference its matching requirement and observed outcome rather than merely logging "payload did not execute." Goals include both data integrity and disclosure authorization, not solely one XSS manifestation.

## 12. Assumptions that easily break design

**"JSON.stringify is also an HTML encoder."** It creates JSON representations per JavaScript semantics; output carries no contract for arbitrary HTML positions. Identify enclosing parsers or use separate JSON endpoints.

**"Once JSON is parsed, content is clean."** Parsers produce data values. Passing one of those strings into an HTML sink or execution context opens a new boundary requiring protection.

**"Hiding a UI button protects sensitive fields."** If a field is in the JSON response, the client already received it. Field exclusion must happen before serialization.

**"Base64 or compression makes serialization safe."** Those transformations grant no access rights and do not alter the target contract after decoding. Neither provides confidentiality or tamper protection by default.

**"Client-chosen field names are harmless data."** For projection or custom export endpoints, requested field names must be checked against an allowlist. Never let field names become arbitrary paths into internal objects.

**"Using JSON means all services understand it alike."** Align on ID types, nulls, timestamps, numeric domains, and unique field names. Valid JSON strings can still be interpreted differently at the business layer across runtimes.

**"Serialization fixes every injection."** A JSON string passed onward into SQL, CSS, URLs, or shells meets that consumer's contract. For instance, SQL queries still require parameter binding; JSON serialization does not replace it.

## 13. Practice exercise

A course-configuration endpoint directly serializes an entity containing `title`, `ownerEmail`, `previewToken`, `lessonCount`, and a large numeric ID. The frontend copies the JSON into a data block and then uses `title` to build course-card HTML.

Propose a complete design change:

1. Select a DTO for learners and specify which fields must not be disclosed.
2. Specify ID type, `lessonCount` domain, `title` length, and null behavior.
3. Choose either a separate JSON endpoint or a data block with a dedicated writer; describe the exact parsers along the chosen path.
4. Choose a sink to display `title` and explain why parsing JSON alone is insufficient to protect that sink.
5. Write three verifiable requirements, linking each to one risk and two test cases.
6. Specify behavior when the serializer fails so the endpoint never falls back to `toString()` or partial responses.

The outcome must clarify to whom data is disclosed, under what contract it is represented, and where it is used. A complete safe serialization path preserves structure, semantics, data permissions, and parser boundaries from service to display site.
