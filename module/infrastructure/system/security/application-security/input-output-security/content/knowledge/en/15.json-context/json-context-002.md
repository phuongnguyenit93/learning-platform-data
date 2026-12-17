# Serialize Using a Library Instead of String Concatenation

JSON is a data format with strict syntax. A valid JSON string must follow rules for double quotes, backslashes, control characters, numbers, booleans, null, arrays, and objects. When an application manually concatenates strings to build JSON, input data can inadvertently become part of the syntax. Quotes, backslashes, or newline characters can corrupt the document; a deliberately controlled string can alter the field structure the program receives.

The correct approach is to construct an object or typed data structure and then use the language's or framework's standard JSON serializer. The serializer is responsible for converting values into syntactically valid JSON. When receiving data, use a standard JSON parser and then validate against schemas and business rules. Do not use a JSON serializer as a substitute for validation, authorization, or output encoding in other contexts such as HTML, JavaScript, URLs, or SQL.

This lesson covers the risks of string concatenation, how to serialize and parse safely, data type edge cases prone to discrepancies, how to construct API responses, how to manage exportable fields, and testing workflows for untrusted data.

## 1. JSON Is Data Syntax, Not an Arbitrary String

A JSON document has a defined structure. The root value can be an object, array, string, number, boolean, or null. Field names and string values must use double quotes; single quotes are not a valid delimiter for strings in JSON.

Example of valid JSON:

~~~json
{
  "displayName": "Mia & Sons",
  "active": true,
  "roles": ["reader", "editor"],
  "quota": 12,
  "manager": null
}
~~~

Key rules:

- Strings use double quotes.
- Double quotes inside a string must be escaped.
- Backslashes must be escaped.
- Control characters U+0000 through U+001F must be escaped inside strings.
- Numbers must not be written as NaN or Infinity.
- JSON does not support comments, trailing commas, or undefined.
- Objects and arrays must have delimiters in the proper positions.
- JSON text must be encoded with an appropriate charset, typically UTF-8 when transmitted over HTTP.

A string that looks like JSON is not necessarily valid JSON. For instance, using single quotes around field names, adding comments, or leaving trailing commas can all be rejected by standard parsers. Do not rely on a debug tool being able to display content to conclude that an API is emitting valid JSON.

## 2. Why Does String Concatenation Cause Bugs and Injection?

Suppose an API wants to construct an object containing a display name and status:

~~~javascript
const body =
  '{"displayName":"' + displayName + '","active":true}';
~~~

This code assumes displayName contains no characters that affect JSON syntax. However, the data can contain double quotes, backslashes, or newlines. In that case, the JSON may fail to parse, or the value may break out of the string position and alter the object structure.

For example, suppose the display name string contains:

~~~text
Mia "Support" & Sons
~~~

If concatenated directly, the quotes in the data can terminate the JSON string prematurely. An input containing JSON structural characters can also cause the parser to receive unintended fields if the application manually concatenates data into an object fragment.

Common mistakes when manually assembling JSON:

1. Forgetting to escape double quotes in values.
2. Forgetting to escape backslashes, altering escape sequences.
3. Letting CR/LF or control characters slip into strings.
4. Concatenating numbers or booleans from unvalidated data, producing invalid JSON or wrong types.
5. Concatenating a JSON sub-fragment without knowing whether it is already serialized.
6. Joining optional fields with manual comma logic, causing missing or extra delimiters.
7. Believing input validation has removed all special characters and therefore a serializer is unnecessary.

Input validation cannot replace JSON serialization. A valid username may contain quotes, ampersands, Unicode, or backslashes. Those characters should not be stripped just to make string concatenation work. The serializer must accurately represent data according to JSON syntax.

## 3. Build an Object, Then Serialize

Instead of piecing together text fragments, create a structured object and pass it to a serializer:

~~~javascript
const payload = {
  displayName,
  active: true
};

const body = JSON.stringify(payload);
~~~

JSON.stringify handles placing double quotes and escaping the necessary characters within strings. The data becomes a valid JSON string value according to serializer rules.

At the HTTP layer, prefer framework APIs that serialize objects automatically:

~~~javascript
app.get("/api/profile", async (request, response) => {
  const profile = await loadProfile(request.user.id);

  response
    .status(200)
    .type("application/json")
    .send(JSON.stringify({
      displayName: profile.displayName,
      active: profile.active
    }));
});
~~~

If the framework provides a dedicated method such as **response.json(object)**, it is generally better to use that method:

~~~javascript
response.status(200).json({
  displayName: profile.displayName,
  active: profile.active
});
~~~

Do not serialize twice. For instance, if you have already called JSON.stringify to produce JSON text and then pass that string to a response API that automatically serializes objects, the framework may emit a JSON string containing the entire JSON text instead of emitting the intended object. Choose a single layer responsible for serialization and follow the framework's contract.

### Examples in Other Languages

Use the standard library or an officially supported serializer:

~~~python
import json

payload = {
    "displayName": display_name,
    "active": True,
}
body = json.dumps(payload, ensure_ascii=False)
~~~

~~~java
ObjectMapper mapper = new ObjectMapper();

ProfileResponse payload = new ProfileResponse(displayName, true);
String body = mapper.writeValueAsString(payload);
~~~

~~~csharp
var payload = new ProfileResponse(displayName, true);
string body = JsonSerializer.Serialize(payload);
~~~

Specific APIs and options depend on the library version. Regardless of language, the principle remains the same: build the data structure first, then use a standard serializer. Do not write your own JSON escaping function using regex or string replacements.

## 4. What Does a Serializer Do and Not Do?

A serializer transforms a structured value into valid JSON text. It handles syntactic representation, for example:

| Value in program | Illustrative JSON text |
|---|---|
| String with quotes | "He said \"hello\"" |
| String with backslashes | "C:\\docs\\report.txt" |
| String with newlines | "first line\nsecond line" |
| Boolean | true |
| Null value | null |
| String array | ["read","write"] |
| Nested object | {"profile":{"active":true}} |

A serializer does not automatically decide:

- Whether the caller is allowed to see that field.
- Whether the value matches the schema or business rules.
- Whether a URL has a safe scheme.
- Whether a string is safe when placed into HTML, JavaScript, CSS, or SQL.
- Which elements rich text content is permitted to contain.
- Whether data contains secrets that need to be excluded from the response.

For example, a JSON serializer will serialize even an **internalToken** field if the application includes that field in the object. The serializer does not know which fields are secret. Similarly, a serializer can represent a string containing valid HTML in JSON, but the client must still use a safe sink when rendering that string.

Therefore, responsibilities must be separated:

1. Validation checks types, structure, value ranges, and business rules.
2. Authorization determines which data the caller is permitted to access.
3. A DTO or response schema defines which fields are permitted to be output.
4. The JSON serializer converts the DTO into JSON text.
5. The client parses the JSON and uses values according to the target context.

## 5. Serialize DTOs with a Field Allowlist

Do not serialize an entire internal object or database model simply because it is already available. A model may contain password hashes, tokens, internal permissions, administrative flags, personal data, or backend-only fields.

Create a DTO or response object containing only the fields permitted for disclosure:

~~~javascript
function toProfileResponse(user) {
  return {
    id: String(user.id),
    displayName: user.displayName,
    avatarUrl: user.avatarUrl,
    createdAt: user.createdAt.toISOString()
  };
}

const responseBody = JSON.stringify(toProfileResponse(user));
~~~

This creates an explicit field allowlist. If a sensitive field is added to the internal model in the future, that field will not automatically appear in the API response.

Avoid excluding a few secret fields and serializing the rest. A denylist easily misses new fields. A DTO that lists only the permitted fields is easier to review and control.

For permission-dependent data:

- Check authorization before reading or placing fields into the DTO.
- Build a DTO tailored to the role or access permissions.
- Do not rely on the client to hide fields already sent down.
- Do not include tokens or credentials in responses merely for client convenience.
- Test actual responses to ensure no out-of-contract fields appear.

## 6. Data Types and Special Cases

Serializers can exhibit type-specific behaviors. Knowing these behaviors prevents data loss or API contract changes.

### Strings and Special Characters

JSON strings use double quotes. The serializer escapes double quotes, backslashes, and necessary control characters. Unicode can be written directly as UTF-8 or represented via Unicode escapes, depending on the library and configuration.

There is no need to convert all Unicode characters to ASCII just for JSON to be valid. Do not strip Vietnamese diacritics or valid characters yourself. Verify that parsers on both ends preserve the exact value across a round-trip.

### Numbers and Precision

JSON has a single number type, making no distinction between integers and floating-point numbers as many programming languages do. JavaScript commonly represents numbers as IEEE 754 double precision. Integers larger than the safe limit can lose precision when parsed.

For example, IDs or account numbers with many digits should not be transmitted by default as JSON numbers if JavaScript clients must preserve every digit. Consider representing them as strings per the API contract.

~~~javascript
const payload = {
  accountId: "9007199254740993",
  amount: 1250.75
};

const body = JSON.stringify(payload);
~~~

Do not pass high-precision monetary amounts through floating-point if business requirements demand decimal exactness. You can use integers in the smallest currency unit or decimal strings with an explicit schema.

### NaN and Infinity in JavaScript

JSON has no NaN or Infinity values. With JSON.stringify, these values inside objects or arrays are typically serialized as **null**. That can mask calculation errors if the application does not validate beforehand.

~~~javascript
JSON.stringify({
  valid: 12,
  notANumber: NaN,
  infinite: Infinity
});
~~~

Corresponding output:

~~~json
{"valid":12,"notANumber":null,"infinite":null}
~~~

Check **Number.isFinite(value)** before constructing the response if a field must be a finite number. Do not rely on the serializer to catch business errors.

### undefined, function, and symbol

In JavaScript:

- Properties with a value of undefined, function, or symbol are typically omitted from an object during serialization.
- Array elements with a value of undefined, function, or symbol typically become null.
- A property omitted from JSON differs from a property with a value of null.

This difference can affect the API contract. If the client needs to distinguish between "field not sent", "field not yet set", and "field set to null", define the schema clearly and construct DTOs intentionally.

### BigInt and Circular References

JSON.stringify throws an error by default when encountering a BigInt. It also throws an error for objects with circular references. Do not add a global monkey patch to turn every BigInt into a string without a consistent contract.

If you need to transmit BigInt or large integers, intentionally convert them to strings in the DTO and document the format. If an object has circular references, choose an acyclic representation, such as outputting only the ID of the related object instead of serializing the entire object graph.

### Date and toJSON

In JavaScript, Date is typically serialized via its toJSON method into an ISO 8601 string. This is convenient, though it should be specified in the schema. An invalid date can result in null or different behavior depending on value and API; validate dates before serializing.

Do not assume every object is plain data. JSON.stringify can invoke **toJSON()**, getters, or custom logic on objects. Therefore, serialize only application-controlled DTOs/plain objects; avoid directly serializing arbitrary objects supplied by plugins, requests, or external libraries.

## 7. Replacers and Serializer Customization

Some serializers allow replacers, custom converters, or annotations to alter how fields are represented. These mechanisms are useful when there is a clear contract, such as converting Date to an ISO string or converting decimal to a string.

However, customization must not turn into an ad-hoc security filter:

- A replacer does not replace schema validation.
- Custom converters must be tested with null, wrong types, boundary values, and malicious data.
- Do not strip sensitive fields using an error-prone blacklist.
- Do not manually escape JSON strings with replace before the serializer runs.
- Do not arbitrarily convert unfamiliar objects into strings and consider that safe JSON.

If using a replacer to select fields, it is still better to construct explicit DTOs. DTOs let reviewers see exactly what the response contains, whereas complex replacers can make it difficult to audit omitted or transformed fields.

## 8. JSON Serialization Is Not HTML or JavaScript Encoding

A standalone JSON response is typically sent with **Content-Type: application/json**. Browsers or API clients use a JSON parser to read the content. JSON serialization ensures JSON syntax, not HTML output encoding.

A common mistake is serializing an object to JSON and placing the JSON string directly into HTML without considering the HTML parser. Valid JSON does not mean content is safe when embedded inside a script element or attribute.

Specifically, if JSON is placed inside a script element, the string may contain less-than signs and the closing sequence of a script element. The HTML parser processes the script element according to its own rules before JavaScript calls JSON.parse. JSON.stringify does not necessarily escape less-than, greater-than, or ampersand characters as required by the HTML script context.

Prefer:

- Sending JSON via a standalone HTTP response with the correct Content-Type.
- Using a framework bootstrap-data helper that already handles the HTML script context if data must be embedded into the page.
- Or passing data via an endpoint/API and fetching it from the client.
- Not concatenating JSON.stringify directly into HTML source and assuming valid JSON suffices.
- If JSON resides in an HTML attribute, handling both JSON representation and the HTML attribute context; better yet, avoid such nested designs.

If embedding JSON in HTML is unavoidable, use a serializer explicitly designed for the HTML script context, which usually needs to represent characters that can affect the HTML parser using safe escapes, such as less-than signs as Unicode escapes. Do not write an untested string replacement yourself. CSP is a defense-in-depth layer, not a replacement for proper serialization and context handling.

## 9. Parse Input JSON, Then Validate

When receiving JSON from clients or external systems, use a standard parser instead of manual string splitting or regex. After parsing, validate the schema and business rules.

~~~javascript
let payload;

try {
  payload = JSON.parse(requestBody);
} catch (error) {
  throw new BadRequestError("Invalid JSON");
}

validateAgainstSchema(payload);

const command = {
  displayName: payload.displayName,
  enabled: payload.enabled === true
};
~~~

The parser handles JSON syntax. It does not verify that:

- The root value is an object rather than an array or string.
- Required fields are present.
- Fields have the correct type.
- Strings have valid lengths.
- Numbers fall within business ranges.
- Enums have permitted values.
- The caller is authorized to perform the action.
- Disallowed fields have been stripped or rejected.

Use an appropriate schema validator, bound body size before parsing, and limit depth/element count when supported by the parser. Do not parse an unbounded body into memory and check its size afterward.

### Rejecting Unsupported Fields

The API should have a clear policy for unfamiliar fields:

- Reject unsupported fields to catch clients violating the contract; or
- Ignore unfamiliar fields when backward compatibility requires it and that behavior is documented.

Do not let unfamiliar fields silently overwrite internal properties when transferring a payload into a model or ORM. Construct a new command/DTO from an allowlist of known fields rather than assigning the entire request object onto an entity.

### Duplicate Property Names

JSON text can contain repeated property names. Parsers typically retain one value per their own policy, usually the last occurrence, though behavior and detection capabilities vary across libraries. This can cause discrepancies among gateways, validators, signatures, and the application.

For fields related to permissions, payments, identities, or signatures, establish an explicit duplicate-key policy. Prefer a parser capable of detecting and rejecting duplicate names if the contract requires each field to appear only once. Do not let two layers parse the same body in two different ways.

## 10. Special JSON Keys and Safe Object Updates

JSON allows any string as a key. Certain names such as **__proto__**, **constructor**, or **prototype** can pose risks when a parsed object is deep-merged into a configuration object or prototype-bearing object.

JSON.parse does not execute JavaScript itself and does not automatically turn a JSON string into code. Risk usually appears in a subsequent step when the application merges or assigns untrusted keys onto another object using an unsafe library or algorithm.

Principles:

- Do not directly deep-merge untrusted payloads into configuration, session, permission, or internal model objects.
- Copy only fields confirmed by the schema.
- Use objects/maps with appropriate semantics for user-controlled keys.
- Update field-by-field via an allowlist.
- Use patched versions of merge libraries and test for prototype pollution.
- Do not run JSON.parse and then assume every key is safe to assign onto any object.

Example of converting a payload into a command using permitted fields:

~~~javascript
const command = {
  displayName: validateDisplayName(payload.displayName),
  enabled: validateBoolean(payload.enabled)
};

await updateProfile(currentUser.id, command);
~~~

This prevents the request from choosing internal property names or overwriting permission fields.

## 11. Errors and Responses on Parse or Serialize Failures

JSON errors must be handled in a controlled manner. Do not return stack traces, internal paths, or sensitive payload contents to the client.

For invalid requests:

- Return an appropriate status, typically 400 for invalid JSON syntax/schema requests.
- Keep messages concise, stable, and free of internal parser details.
- Log the error code, route class, correlation ID, and categorized error type.
- Do not log raw bodies, tokens, or credentials.
- Escape CR/LF if input data appears in logs to prevent log injection.

For response serialization errors:

- Identify the field or data type causing the error.
- Do not silently replace a failing object with an empty string or JSON null if that violates the contract.
- Log internal errors with a correlation ID without logging full secret data.
- Write tests for BigInt, circular references, invalid Dates, getters/toJSON, and non-finite values.
- Treat serialization failures as observable server errors, not normal input.

Do not return sensitive information just because the client requested JSON. JSON is a format; access control and data minimization must still be enforced before serialization.

## 12. Testing Serializers and Parsers

A good test suite must verify syntax, round-tripping, schema, field exposure, and how data is used after parsing.

| Test category | Payload or scenario | Expected outcome |
|---|---|---|
| Quote | String containing double quotes | JSON parses cleanly; parsed value matches input |
| Backslash | Path containing backslashes | Escaped properly; does not turn into unintended escape sequences |
| Control characters | Tab, CR, LF, and control codes | Valid JSON; values round-trip accurately through the parser |
| Unicode | Vietnamese, emoji, combining marks | No out-of-contract data loss or alteration |
| Ampersand/angle bracket | String containing &, <, > | JSON parses cleanly; client handles at dedicated sink |
| Null/optional | null and missing fields | Properly distinguished according to schema |
| Number boundary | Integers exceeding JavaScript safe limits | Uses string or defined exact representation |
| Non-finite | NaN, Infinity | Rejected by validation if field requires finite number |
| BigInt | BigInt value | Converted per schema or serializer fails cleanly |
| Circular reference | Object with circular reference | DTO eliminates cycles or serializer fails explicitly |
| Duplicate keys | JSON with repeated field names | Duplicate policy enforced consistently |
| Unknown fields | Payload with fields unsupported by schema | Rejected or ignored per contract |
| Sensitive fields | Model has token/passwordHash | Fields outside DTO allowlist are not emitted |
| Prototype-related keys | Keys such as __proto__ or constructor | Do not merge into sensitive objects |
| HTML embedding | JSON containing script-closing string | Script-safe helper protects HTML parser or data is not embedded inline |

### Round-Trip Testing

For appropriate data, serializing and then parsing back must yield an equivalent result per contract:

~~~javascript
const original = {
  displayName: 'Mia "Support" & Sons',
  note: "line one\nline two",
  enabled: true,
  tags: ["reader", "editor"]
};

const jsonText = JSON.stringify(original);
const parsed = JSON.parse(jsonText);

assert.deepEqual(parsed, original);
~~~

Not every JavaScript object can round-trip unchanged: Dates become strings, undefined may be omitted, BigInt throws errors, and prototypes are not preserved as a class object. Therefore, round-trip tests should use JSON-compatible DTOs and verify representations against the schema.

### Testing the API Contract

Test actual responses:

1. Call the endpoint with an appropriately authorized user/role.
2. Verify Content-Type is application/json.
3. Parse the body using a standard JSON parser.
4. Confirm only fields defined in the response schema appear.
5. Verify strings containing quotes, backslashes, ampersands, angle brackets, and Unicode preserve their exact values.
6. Confirm the client renders strings via safe sinks such as textContent.
7. Verify request errors do not leak bodies, tokens, or stack traces.

Do not only assert that the response body contains escaped quotes. Parse the JSON and compare the resulting object. JSON source text can use different equivalent escapes while still representing the same value.

## 13. Logging, Tracing, and Sensitive Data

Structured JSON logging separates fields from message text, but that does not mean every value is safe to log. Use a standard serializer/logger to produce records rather than assembling JSON logs manually.

A log event can be structured as:

~~~javascript
logger.info({
  event: "profile.updated",
  requestId,
  actorId: currentUser.id,
  result: "success"
});
~~~

Do not log passwords, session tokens, API keys, cookies, authorization headers, or full payloads without clear justification and controls. For diagnostic data, minimize or mask sensitive values; restrict access permissions and retention duration.

Do not embed raw JSON requests inside a log string assuming an outer serializer will solve everything. The structured logger should receive separate objects/fields. If part of a body must be logged for investigation, enforce size limits, schema-based redaction, and data policies.

## 14. Implementation Workflow and Checklist

Recommended workflow:

1. Parse requests using a standard JSON parser, bounding body size before parsing.
2. Validate schema, data types, lengths, value ranges, and business rules.
3. Check authorization before accessing or modifying data.
4. Build DTOs/commands from an allowlist of known fields; do not mass-assign request objects.
5. Use a standard JSON serializer or framework response API.
6. Set the proper Content-Type and avoid double serialization.
7. If JSON must be embedded in HTML, use a helper dedicated to the HTML script context or choose another data transport channel.
8. On the client, parse JSON with a standard parser and render each field via an appropriate sink.
9. Use structured logging, redaction, and correlation IDs.
10. Run unit, round-trip, schema, API contract, and regression tests.

Checklist:

- [ ] No manual string concatenation to construct JSON.
- [ ] Build structured objects/DTOs and use a standard serializer.
- [ ] Emit only permitted fields; do not serialize entire internal models.
- [ ] Validation and authorization happen before constructing responses.
- [ ] Explicit schema exists for null, missing fields, numbers, dates, IDs, and enums.
- [ ] Check for NaN/Infinity, BigInt, undefined, circular references, and toJSON/getters.
- [ ] Do not mass-assign JSON requests onto entities or permission objects.
- [ ] Policies exist for duplicate keys, unknown keys, and special keys.
- [ ] Limit request size and depth before or during parsing.
- [ ] Use Content-Type application/json for JSON responses.
- [ ] Do not treat JSON serialization as HTML/JavaScript/URL encoding.
- [ ] JSON embedded in HTML uses a script-context-safe serializer.
- [ ] Do not serialize twice or arbitrarily decode/encode JSON strings.
- [ ] JSON logs use a structured logger and exclude secrets.
- [ ] Round-trip, schema, API contract, and browser sink tests are in place.

Serializing with a library instead of string concatenation helps the application maintain the proper boundary between data and JSON syntax. Construct objects/DTOs with permitted fields, check types and permissions before output, use a standard serializer exactly once, and let clients parse and handle data according to the target context. This approach reduces syntax errors, JSON injection, and out-of-contract field leakage, while keeping APIs reliable when data contains quotes, backslashes, Unicode, or control characters.
