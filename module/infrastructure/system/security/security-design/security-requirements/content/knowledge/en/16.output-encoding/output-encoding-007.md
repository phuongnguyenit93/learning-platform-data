# JSON encoding

## 1. Why is JSON encoding a security requirement?

An API returning JSON often must include user-controlled data in responses: display names, comment bodies, product names, error messages, or search values. Those values can contain double quotes, backslashes, newline characters, and strings resembling JSON or HTML syntax.

The security requirement is not to prohibit all special characters. The right requirement is that data must continue to be interpreted as **data**, never becoming part of document structure or unintended executable code.

In the security requirements module, JSON encoding should be specified through three questions:

1. Which context is data placed into: a standalone HTTP JSON response or JSON embedded inside an HTML document?
2. Which component is responsible for converting objects into JSON and preserving data types?
3. What evidence shows difficult values retain their original meaning after the receiver parses them?

A requirement like "escape data to prevent injection" is too vague. A good specification states output points, how JSON is produced, response content type, error behavior, and acceptance test cases.

## 2. Distinguish JSON documents, JSON strings, and program strings

Consider a business object with two properties:

```text
displayName = An "Blue"
department  = Security
```

A JSON document representing that object may be:

```json
{
  "displayName": "An \"Blue\"",
  "department": "Security"
}
```

The `\"` belongs to JSON syntax. After the parser reads the document, `displayName`'s value is still `An "Blue"`, not a string containing an extra backslash before each quote.

Three representation layers are often confused:

| Layer | Role | Question to verify |
| --- | --- | --- |
| Business object or value | Holds the data and types the application intends to transmit | Is this field a string, number, boolean, list, or object? |
| JSON text | Represents data according to JSON syntax | Does the parser read the expected structure and values? |
| Literal in Java, JavaScript, or another language | How data is written directly in source code | Which escapes exist solely for the syntax of the language being written? |

For example, a JSON snippet appearing inside Java may require more `\` characters when displayed as source code. Do not count backslashes on screen and conclude the HTTP response was double-encoded. Determine whether you are looking at a source literal, a debugger string, log content, or actual bytes sent over the wire.

### Character encoding and escaping are not the same task

In this lesson, JSON encoding covers serializing values into JSON and emitting bytes per contract. Separate two operations:

- **Escaping in JSON:** representing quotes, backslashes, and control characters inside a JSON string.
- **Character encoding:** converting text to bytes, normally UTF-8 when exchanging JSON across systems.

A serializer producing valid JSON can still corrupt Vietnamese names if the application subsequently converts the string to bytes using an unsuitable charset. Conversely, UTF-8 does not make manually concatenated JSON strings safe.

## 3. Primary threat: data alters JSON structure

The Java snippet below builds a response via string concatenation:

```java
String body = "{\"displayName\":\"" + displayName + "\"}";
```

If `displayName` is simply `Lan`, the result looks fine. But if the input value is:

```text
An","role":"admin
```

the resulting document becomes:

```json
{"displayName":"An","role":"admin"}
```

The original data became two properties. The issue here is loss of structural integrity: the programmer intended to create one field, yet the output contains an additional field.

The appearance of `role` in the response does not automatically grant an account admin privileges. Actual impact depends on the consuming component and how it uses that field. Authorization must still be enforced by an authoritative side. However, do not use that to excuse faulty JSON generation: data broke out of the boundary it was permitted to occupy.

When a serializer receives an object with only the `displayName` property, the proper output is:

```json
{"displayName":"An\",\"role\":\"admin"}
```

After parsing, the object still has only one property. The entire string `An","role":"admin` resides inside that property's value.

From this threat, a verifiable requirement can be drawn:

> Every untrusted value in a JSON response must be placed into a data model and serialized by an approved serializer; values must never be concatenated directly into JSON document syntax.

The requirement's scope includes dynamic property names, strings inside arrays, error message content, and values nested deep inside objects.

## 4. Escaping rules to understand

JSON strings are enclosed in double quotes. Certain characters must be escaped so they do not break string boundaries or create invalid control characters in JSON text.

| Character inside string | A representation in JSON string | Meaning after parse |
| --- | --- | --- |
| Double quote `"` | `\"` | A single double quote |
| Backslash `\` | `\\` | A single backslash |
| Newline LF | `\n` | Newline character |
| Carriage return CR | `\r` | CR character |
| Tab | `\t` | Tab character |
| Backspace | `\b` | Backspace character |
| Form feed | `\f` | Form feed character |
| Other control characters in U+0000–U+001F | E.g., `\u0000` | Corresponding character if permitted by data contract |

Do not implement these rules manually with a chain of `replace` calls. Replacing only `"` while forgetting `\`, handling order incorrectly, or missing control characters easily introduces bugs.

Points to distinguish:

- `/` may appear directly or as `\/`; not all serializers pick the same form.
- Single quotes do not close JSON strings. Escaping only single quotes does not address JSON injection.
- Vietnamese and many Unicode characters can remain raw in UTF-8 or use appropriate Unicode escapes. Turning every character into `\uXXXX` is unnecessary for safe JSON.
- Two JSON texts differing in whitespace or escaping style can represent the same data. Normal tests should compare post-parse values rather than enforcing one presentation form unless the protocol requires fixed bytes.

Escaping ensures syntax, not whether data is valid for business rules. For instance, a username containing a NUL character may be validly represented by a serializer yet still rejected by data rules. These two conditions must be specified separately.

## 5. Designing serialization boundaries

The desired processing flow for a typical API is:

```text
Incoming data
    → validate type, size, and business rules
    → construct DTO or permitted output data structure
    → JSON serializer
    → UTF-8 bytes and appropriate HTTP headers
    → receiver's JSON parser
    → use values per subsequent target context
```

Each step has a concrete responsibility:

1. Input validation determines accepted values. It does not replace escaping during output.
2. Output DTOs define which properties may be disclosed. Serializers do not automatically know which fields are secrets.
3. Serializers keep data inside JSON structure. They do not grant access permissions or automatically produce safe HTML.
4. The HTTP layer declares the representation type and converts text to bytes consistently.
5. The receiver parses JSON and then applies rules for the final usage site.

At each boundary, identify which component owns the conversion. If a controller returns an object to the framework, the framework may own serialization. If a client SDK accepts a `String` that is already a JSON document, the SDK must have a different contract than a method accepting an object to serialize.

Variable names like `data`, `body`, or `result` often obscure this distinction. Names such as `profileDto`, `jsonDocument`, and `jsonBytes` help reduce confusion between representation layers.

## 6. Java example: build structure first, serialize afterward

The example below uses Jackson to illustrate the mechanism. Actual library versions and configuration must follow project dependency policy; the key point is not concatenating data into JSON syntax.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.LinkedHashMap;
import java.util.Map;

public final class ProfileJsonWriter {
    private final ObjectMapper mapper;

    public ProfileJsonWriter(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public String writeProfile(String displayName, boolean active)
            throws JsonProcessingException {
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("displayName", displayName);
        payload.put("active", active);

        return mapper.writeValueAsString(payload);
    }
}
```

Here:

- `displayName` is always placed in a string value position, or `null` if the contract permits and input is `null`.
- `active` is a boolean, not the string `"true"` or `"false"`.
- Property names are controlled by the application.
- The serializer handles representing special characters.

For input values containing quotes and newlines, the receiver's parser must recover those exact values. Never strip valid characters solely to avoid handling JSON syntax.

### Returning an object vs. returning a JSON string?

In a framework that automatically serializes returned objects, the normal approach is returning a DTO or data structure. Do not invoke the serializer manually and accidentally let the framework serialize the resulting string a second time.

These two contracts differ:

```text
writeObject(profileDto)
    Input is an object; the HTTP layer will serialize it.

writeJsonDocument(jsonDocument)
    Input is already JSON text; the HTTP layer sends it verbatim under that contract.
```

These are responsibility-illustrating names, not mandatory API names of any framework. During implementation, inspect the actual response converter rather than inferring behavior solely from a `String` return type.

### Do not insert user-supplied "raw JSON"

Libraries may offer raw JSON writing features, custom serializers, or annotations to bypass escaping. Those features alter the safety assumptions of the flow above.

A user-sent field like the following must not automatically be treated as trusted structure:

```text
{"approved":true,"limit":999999}
```

If the contract defines it as a text note, it must be serialized as a string. If the contract genuinely allows a JSON object, the application must parse it, validate types and schema, restrict allowed properties, and re-serialize the accepted structure. Do not use raw-write features just to avoid `\` characters appearing in the output.

## 7. Double encoding: syntactically valid JSON that breaks the contract

Suppose an API is specified to return an object:

```json
{"displayName":"Lan"}
```

The application serializes the object into a string, then serializes that string again. The response can become:

```json
"{\"displayName\":\"Lan\"}"
```

The second response is still valid JSON. However, its root element is a string, not an object.

An acceptance criterion checking only "the parser threw no error" will miss this issue. Check both root element type and expected structure. For the profile API, a single parse must yield an object with a `displayName` field; the client should not need to parse a second time to obtain that object.

Do not fix this by arbitrarily calling `replace` to strip `\`, or by making the client parse in a loop until "the right data comes out." Those workarounds can corrupt backslashes that are genuine data.

JSON inside a string field can be intentional in a specialized protocol, such as a field storing an expression as text. In that case, the schema must state so explicitly and the second-layer parse must have a specific purpose. Never apply this as an implicit convention across the entire API.

## 8. JSON in HTTP responses

For a standalone JSON endpoint, the minimum contract should include:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Content-Type-Options: nosniff

{"displayName":"Lan","active":true}
```

Body bytes are emitted in UTF-8 without a BOM. The UTF-8 claim must reflect how the application actually generates bytes, not merely an assumption based on development machine configuration.

`Content-Type` tells the receiver the body is JSON. `nosniff` is a supplementary control to restrict browser content-type sniffing in applicable contexts; it does not replace serializers, CSP, or safe client-side data handling.

Error branches are also within scope. If a success endpoint returns JSON yet on error concatenates input into an HTML page, the error path entered a different context. Specify media type, error schema, and encoding for that branch as well.

A system may use a JSON media type specialized for errors, such as `application/problem+json`. When used, follow the chosen error contract rather than assuming all responses share the success branch structure.

### Do not use JSONP as normal JSON retrieval

JSONP creates a JavaScript call wrapping the data; it is no longer a pure JSON document. A JSON-returning endpoint should not prepend a callback from a request parameter. If a legacy system truly requires this mechanism, it needs a dedicated design for the JavaScript context and data access permissions.

CORS, authentication, authorization, caching policy, and CSRF protection for state-changing operations remain independent requirements. Producing valid JSON does not prove a resource is protected from unauthorized reading or invocation.

## 9. Valid JSON is not safe enough when placed in HTML

Consider the value:

```text
</script><p>Notice not from original page</p>
```

This value can reside inside a valid JSON string. When loaded as an `application/json` response and parsed by a JSON parser, it remains data.

However, if the JSON document is inserted directly into a `<script>` element of an HTML page, the HTML parser can recognize the closing `</script>` sequence before a JSON parser ever gets a chance to process the content. This also applies to data blocks with `type="application/json"`: the type attribute does not make the HTML parser ignore element end boundaries.

Therefore, the claim "since a JSON serializer was used, it can be inserted anywhere" is false. A JSON serializer handles JSON syntax; the container holding JSON may have another parser acting first.

| Where data is placed | Mechanism to apply |
| --- | --- |
| Standalone HTTP JSON body | Serialize JSON and emit bytes per HTTP contract |
| JSON data block inside HTML `script` element | Serialize JSON, then use an output mechanism safe for this HTML data block |
| HTML attribute containing JSON text | Serialize JSON, then HTML-attribute-encode and quote the attribute properly |
| Executable JavaScript snippet | Design specifically for JavaScript context; avoid interpolating data into source code |
| Text displayed after parsing JSON | Assign to a text sink such as `textContent` |

In particular, `\"` does not protect HTML attribute boundaries. HTML does not treat backslashes as quote escape characters the way JSON does.

### One way to handle controlled HTML data blocks

For the specific case of JSON placed inside the content of a data `script` element, the output mechanism can replace literal `<` characters in the serialized document with the JSON escape `\u003c`. Upon parsing, the data value is restored, while no literal `<` remains in the HTML source to start an element-closing sequence from data.

Example illustrating a function dedicated to this context:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class HtmlJsonDataWriter {
    private final ObjectMapper mapper;

    public HtmlJsonDataWriter(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public String writeScriptData(Object value)
            throws JsonProcessingException {
        String jsonDocument = mapper.writeValueAsString(value);

        return jsonDocument
                .replace("<", "\\u003c")
                .replace(">", "\\u003e")
                .replace("&", "\\u0026");
    }
}
```

In this example, escaping `<` addresses the ability to form an element-closing sequence from data. Consistently representing `>` and `&` as well is a choice of the writer. The function accepts an object, serializes first, and then converts literal characters in the JSON text; it is not a serializer replacement.

This function illustrates only the stated data-block context. Do not take its output and assume it inserts safely into HTML attributes, URLs, event handlers, or JavaScript strings. In a template engine, use a helper with an explicit contract for JSON in HTML and check interaction with the engine's auto-escape mechanism.

HTML entity encoding also cannot be mechanically applied to script data content. In that context, turning `"` into `&quot;` can prevent JSON from parsing as intended. What must be verified is the page's actual parser chain, not whether the output "looks escaped."

## 10. After parsing JSON, data has still not become trusted

A client reading JSON safely yet passing the value into `innerHTML` creates a new HTML interpretation point.

Example with an API returning `displayName` as a string:

```javascript
async function showProfile(targetElement) {
  const response = await fetch("/api/profile", {
    headers: { Accept: "application/json" }
  });

  if (!response.ok) {
    throw new Error("Could not load profile");
  }

  const profile = await response.json();

  if (typeof profile.displayName !== "string") {
    throw new Error("Response violates contract");
  }

  targetElement.textContent = profile.displayName;
}
```

`response.json()` parses JSON data. `textContent` places the value into a text context. These two operations carry different responsibilities and both must be right.

Do not use `eval` to read JSON. If the application truly allows a field to contain formatted HTML, that field requires a separate contract for permitted content and HTML handling; do not generalize from ordinary text fields.

Similarly, a string extracted from JSON and used as a URL still needs a URL policy. An object parsed from JSON must not be automatically merged into trusted configuration or used as an authorization decision merely because parsing succeeded.

## 11. Type and value preservation is part of the requirement

Safety is not merely avoiding syntax errors. A JSON document can parse cleanly yet carry incorrect semantic data.

### 11.1. Booleans, null, missing fields, and empty strings

The following values are not equivalent:

```json
{"active":false}
```

```json
{"active":"false"}
```

In many languages, a non-empty string evaluates as truthy if consuming code skips type checks. Therefore, the API must declare `active` as boolean and never convert it into a string.

Similarly, distinguish:

- Omitted property: value not provided, absent from this representation, or not authorized for disclosure, depending on contract.
- Property with value `null`: represents an explicitly defined null state.
- Property with value `""`: an existing but empty string.

Do not let null-omission settings or custom serializers silently change API semantics without a schema decision.

### 11.2. Large numbers and precision

JSON has numeric syntax, but exact representation depends on the receiver's parser and numeric type. A large integer identifier can lose precision when read into JavaScript's standard `Number` type.

For instance, if the contract chooses identifiers to be strings, keep them as strings:

```json
{
  "transactionId": "9007199254740993",
  "amount": "1234567890.12",
  "currency": "VND"
}
```

This is an example of a contract choosing strings to preserve identifiers and decimal values. Not every API must represent money as strings; choices must match schema, units, and participants' numeric types. What matters is not letting an implicit conversion alter monetary amounts or transaction references.

Values like `NaN` and infinity are not valid JSON numbers. The application must have an explicit policy: reject invalid data or convert to another schema-defined representation. Do not rely on differing library defaults.

### 11.3. Property names and duplicate properties

Output should have unique property names within each object. If a document contains duplicate keys, parsers or mapping layers may interpret them differently, creating discrepancies between validation and usage.

When business data is a set of user-defined name–value pairs, consider an explicit model such as a list of entries instead of mixing user-controlled keys with administrative object fields.

A serializer helps produce valid syntax for dynamic property names; it does not decide whether a property name is permitted to govern application behavior.

## 12. Unicode and UTF-8

ASCII-only examples often miss real bugs. Acceptance suites should include Vietnamese names, non-BMP characters such as emojis, combining marks, and control characters permitted by the contract.

Requirements to specify include:

1. The JSON pipeline uses UTF-8 consistently from writer to response body.
2. Values recovered after parsing equal the values accepted prior to serialization.
3. Unicode normalization, if any, occurs at an intentional, documented step; the JSON output layer does not alter strings for cosmetic reasons.
4. Data containing lone UTF-16 surrogates or Unicode sequences violating the contract is handled under an explicit policy rather than expecting all receivers to behave identically.

A Java `String` can hold UTF-16 data that does not form a valid Unicode sequence. That a serializer still emits an escape does not ensure every consumer accepts and restores the value identically. For high-interoperability data, contracts should require valid Unicode strings and define behavior on invalid input.

Do not replace unfamiliar characters with `?` while still reporting success if doing so alters names, transaction codes, or matching values. If policy permits character replacement in a display field, that behavior must be separately specified and tested.

## 13. Behavior when serialization fails

Serialization can fail due to unsupported types, failing custom serializers, out-of-bounds data, or contract-violating fields. Specify behavior rather than writing "catch exception."

For endpoints returning ordinary JSON documents, design should ensure:

- Never report success with an empty body or a truncated document.
- Never return stack traces, server paths, secrets, or entire internal objects to explain a serialization error.
- Use published HTTP status codes and error schemas when the response has not yet been committed.
- Record errors via the system's observability mechanism using permitted data.
- Separately define the case where the response has already started streaming and cannot be replaced by a complete error document.

For moderately sized responses, building the full body before committing the response simplifies error handling. For large streaming data, design an appropriate protocol and error policy; do not assume you can revise the status code or append an error object to the end of half-sent JSON.

Formats like NDJSON have different record boundaries than a standard JSON array. If used, specify that format and corresponding media type; do not loosely call any sequence of concatenated objects a valid JSON document.

Size, element count, and depth limits should derive from risk and receivers' capabilities. There is no single default number fitting every system. Those limits support availability and interoperability, while the serializer remains responsible for valid syntax within accepted bounds.

## 14. Sample security requirements specification

The example below applies to a profile API returning JSON objects and a page with an embedded JSON data block. Projects may adjust identifiers, but each requirement must have a concrete verification point.

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| JSON-01 | All JSON responses containing untrusted values are built from DTOs or data structures using an approved serializer | Inspection of body generation paths and inputs with quotes, backslashes, control characters |
| JSON-02 | Data is never concatenated directly into JSON object, array, property name, or value syntax | Response paths use no string concatenation to build syntax from input; post-parse structure never shifts with test data |
| JSON-03 | Standalone responses have the contracted media type and UTF-8 bytes without BOM | Compare headers and actual body bytes on success and error branches |
| JSON-04 | A single parse of the profile response yields a schema-compliant object | Check root element type, properties, and per-field types; no extra nested string parse required |
| JSON-05 | Accepted value sets are preserved across serialize–parse | Compare strings, booleans, nulls, and numbers per contract, including Vietnamese and non-BMP characters |
| JSON-06 | Output contains no duplicate property names in an object and no internal fields outside schema | Cross-check response structure against output schema and public field allowlist |
| JSON-07 | Raw JSON writing features never directly accept untrusted content | Inspect custom serializers and raw write sites; text inputs still transmit as strings |
| JSON-08 | JSON embedded in HTML passes through an output mechanism matching the embed position | Strings containing `</script>` do not terminate data block from within; parse restores exact value |
| JSON-09 | Client uses a JSON parser and places text fields into text sinks | Inspect data consumption flow; HTML-like content creates no new elements when displayed as text |
| JSON-10 | Serialization failure has deterministic error behavior and leaks no internal data | Trigger controlled failure, verify response code, error schema, and observable data |

Example scenario-based acceptance criterion:

```text
Given:
  The profile API defines displayName as string and active as boolean.
  The accepted displayName value is: An","role":"admin

When:
  The API produces a successful response.

Then:
  The body is a JSON document with the published media type.
  A single parse returns a schema-compliant object.
  displayName equals the exact accepted input value.
  No role property is spawned from the displayName string.
  active retains boolean type.
```

This criterion clearly links a threat to the behavior to protect. It does not depend on whether the serializer preserves raw Unicode or outputs Unicode escapes, provided data and context contracts are met.

## 15. Verification test suite to design

The cases below are inputs for requirement acceptance, not a fixed string-blocking filter. The system need not prohibit these values across every field; it must preserve structure and apply corresponding business rules.

| Group | Value or scenario | What to observe |
| --- | --- | --- |
| Delimiters | Strings with `"`, `\`, `{`, `}`, `[`, `]`, `,`, `:` | Characters remain inside string value; no added fields or elements |
| Property injection | `An","role":"admin` | Post-parse object has no new field created by string |
| Control characters | LF, CR, tab, and NUL if permitted by field | Valid JSON and post-parse value matches contract |
| Unicode | `Nguyễn Ánh`, emojis, and combining marks | No character loss, mojibake, or unintended normalization |
| HTML boundary | Strings with `</script>` and tag-like content | Test JSON API and HTML embed location separately; do not treat as one context |
| Data types | `false`, `"false"`, `null`, `""`, missing field | Schema accurately distinguishes types and meanings |
| Numbers and IDs | Large transaction IDs, decimals needing precision | No precision loss or out-of-contract type change |
| Double encoding | Object serialized to string then serialized again | Single parse yields original schema root type |
| Nested structures | Challenging strings inside arrays or deep objects | Serializer protects every level, not just top-level fields |
| Error paths | Error messages containing input or serialization failure | No manual syntax concatenation, no internal info leak |
| Limits | Values at and exceeding published limits | Stable behavior, never returning success with broken body |

Observe responses at the actual HTTP level as well as post-parse values. Looking only at a log snippet can mislead because log viewers often display an extra escape layer. Conversely, a UI displaying data seemingly accurately does not prove the body has the right types or structure.

For HTML embedding, inspect the rendered page in a browser context: data block boundaries, resulting DOM, and parsed values. Standalone JSON syntax checks are insufficient to conclude the HTML boundary is safe.

## 16. Approaches that easily create a false sense of security

### Stripping only double quotes

Removing quotes alters valid data and still fails to capture complete JSON rules. Serializers exist to handle syntax consistently; validation decides which characters are business-valid.

### HTML-encoding every value before serialization

For a standalone JSON API, `A&B` does not need to become `A&amp;B` to be safe JSON. Doing so causes clients to receive wrong content. When JSON is placed in HTML, handle the final output position properly rather than pre-storing HTML entities in business data.

### URL-encoding or Base64 instead of JSON escaping

Those two mechanisms have their own purposes. Using them arbitrarily alters data contracts, while the enclosing JSON still needs proper serialization. Base64 is not security encryption, nor does it solve decoded content entering dangerous sinks.

### Stripping backslashes before returning

`\` can be a required part of JSON syntax or genuine data. Stripping them after serialization can turn a valid response into a malformed one or reopen string boundaries.

### Assuming JSON serializers strip secrets automatically

A serializer will faithfully serialize fields containing tokens, passwords, or internal information. Output data minimization and access control requirements must be expressed in response models and authoritative logic.

### Assuming parsed data can be used everywhere

After parsing, values can still flow into HTML, URLs, OS commands, queries, or configurations. Each usage site has its own rules. JSON encoding only protects the JSON boundary in that processing chain.

## 17. Applying to system design

When analyzing an endpoint, start with data fields and where they will be used. For example, `displayName` is entered on a profile page, stored in a database, returned via a JSON API, and displayed on an admin page. Requirements must trace the value across the entire path:

- The field is checked against display name rules upon data acceptance.
- The response DTO contains only information permitted for disclosure.
- The serializer keeps the name inside a JSON string.
- The HTTP layer outputs UTF-8 with the published media type.
- The client parses the response once and displays the name as text.
- If a server-rendered page embeds the same data into HTML, that embedding path has a dedicated output mechanism for its context.

From this concrete path, the team can identify enforcement points, accountable owners, and acceptance evidence for each requirement. The desired outcome is that valid data preserves its meaning, JSON structure remains application-controlled, and every transition to another context is explicitly designed.
