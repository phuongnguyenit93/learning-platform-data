# JSON Data, null, Empty Strings, and Completely Absent Content

In HTTP communication, **“no data”** has multiple meanings. A zero-byte body, JSON `null`, an empty JSON string `""`, an empty JSON object `{}`, an empty JSON array `[]`, and a missing property can all lead to nothing showing on screen, yet they **differ in syntax, data type, and business semantics**. If a client treats a `204 No Content` response identically to a `200 OK` response with body `null`, it will easily hit JSON parser errors or update data erroneously.

This lesson belongs to the **Content and Formats** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Along the entire HTTP request–response journey across URL, method, status code, headers, body, protocol version, and connection, we will distinguish the presence of an **HTTP body**, the existence of a **JSON value**, and the presence of a **property inside an object**, then practice handling them with JavaScript, Java, and HTTP tools. Examples also tie into content negotiation, caching, redirects, and transport errors.

## 1. Three Levels of “Present or Absent” to Distinguish

Consider three independent questions:

1. **Does the HTTP message carry content?** A `204 No Content` response or a response to a `HEAD` method carries no body. Conversely, a `200 OK` response may carry JSON data.
2. **If the body contains bytes, do they form a valid JSON document?** The literal `null` is a valid JSON value; zero bytes or whitespace alone **do not form** a JSON value.
3. **If the JSON is an object, does the property being read exist?** `{}` has no `nickname` property; `{"nickname":null}` has that property and its value is null.

Diagram:

```mermaid
flowchart TD
    A["Receive HTTP response"] --> B{"Does status/method allow a body?"}
    B -->|No| C["Do not parse JSON: HEAD, 204, 304..."]
    B -->|Yes| D{"Are there content bytes?"}
    D -->|No| E["0-byte body: not a JSON document"]
    D -->|Yes| F["Check Content-Type, decoding, and JSON parser"]
    F --> G{"JSON parsed successfully?"}
    G -->|No| H["Report syntax/encoding/transport error"]
    G -->|Yes| I["Check value type and schema"]
    I --> J["null, string, object, array, number, boolean"]
```

**A `Content-Type: application/json` header cannot turn an empty body into JSON.** It announces the content representation format; the data itself must still exist and obey syntax rules.

## 2. Comparison Table of Easily Confused Cases

Below are **actual bodies**, assuming full transmission and UTF-8 encoding:

| Body (shown as characters) | UTF-8 bytes | Valid JSON? | Parsed value |
|---|---:|---|---|
| *(no bytes at all)* | 0 | **No** | No JSON value |
| `null` | 4 | Yes | Null |
| `""` | 2 | Yes | Empty string |
| `"null"` | 6 | Yes | Four-letter string |
| `{}` | 2 | Yes | Object with no properties |
| `[]` | 2 | Yes | Array with no elements |
| `0` | 1 | Yes | Number 0 |
| `false` | 5 | Yes | Boolean false |
| `" "` | 3 | Yes | String containing one space |
| *(three space bytes only)* | 3 | **No** | No JSON value |

Note that the byte counts apply to the ASCII segments in the table. JSON's double quotes **are real bytes in the body** for a string, whereas Markdown formatting markers sit outside the data.

A valid JSON document **does not have to be an object**. Top-level `null`, `"abc"`, `12`, `false`, or `[]` are all valid per JSON syntax. However, a specific endpoint may require a top-level object with particular fields; that is **the API contract**, not a global JSON parser rule.

### Non-Equivalent Values

```javascript
JSON.parse("null") === null;  // true
JSON.parse('""') === "";      // true
JSON.parse('"null"') === "null"; // true

JSON.parse("");        // SyntaxError
JSON.parse("   ");     // SyntaxError
JSON.parse(" \n null \t"); // null: valid value surrounded by whitespace
```

Whitespace is allowed before and after a JSON value, yet **whitespace alone is not a JSON document**.

## 3. JSON `null` Differs from a Nonexistent HTTP Body

A JSON `null` response can look like this:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 4

null
```

The four bytes of the body are `6E 75 6C 6C` (hex). The client can parse them as JSON null, then decide the meaning per the contract.

Conversely:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 0

```

This response has a **0-byte body**. There is no JSON value to parse. If the endpoint promises a JSON document on success, this may be an implementation bug or missing body. Do not silently convert it to `null` just to avoid a parser error.

Requests can encounter the same situation:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 0

```

If `POST /orders` requires JSON to create an order, the server can return `400 Bad Request` for lacking a valid representation. Yet a POST endpoint **designed without a body** may accept an empty request. **The POST method does not inherently require a JSON body.**

Compare requests with the same `Content-Type`:

```http
POST /demo HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 4

null
```

```http
POST /demo HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 2

{}
```

Both have **real bodies**, but one carries JSON null while the other carries an empty JSON object. The server may reject either depending on its schema.

### JSON `null` Does Not Mean “HTTP Resource Does Not Exist”

JSON `null` is a **data value**. If `GET /users/42` targets a nonexistent resource, APIs typically express that condition with `404 Not Found`, rather than defaulting to `200 OK` containing `null`. HTTP does not force all APIs into the same choice, yet the contract must state it explicitly.

## 4. Empty Strings, Whitespace, and a String Containing the Word `null`

Consider this JSON:

```json
{
  "displayName": "",
  "middleName": " ",
  "comment": "null"
}
```

All three properties have **the string type**, yet different values:

- `""`: string of length 0.
- `" "`: string of one space, length 1; considered blank if the application trims whitespace.
- `"null"`: four-character string `n`, `u`, `l`, `l`; **not JSON null**.

```javascript
const data = { displayName: "", middleName: " ", comment: "null" };

console.log(data.displayName.length);       // 0
console.log(data.middleName.length);        // 1
console.log(data.middleName.trim().length); // 0
console.log(data.comment === null);         // false
```

A system may require a nickname not to be empty or whitespace-only. That is **post-parse business validation**, not generic JSON decoder behavior.

A JSON string can contain escape sequences—for example, `"\n"` carries **a single newline character** when parsed, even though the JSON bytes in text form include quotes and the escape sequence. Do not use the post-parse string length to deduce the `Content-Length` of a JSON body.

## 5. Missing Property vs. Property Holding `null` or Empty String

Compare:

```json
{}
```

```json
{"nickname":null}
```

```json
{"nickname":""}
```

Table of **property presence**:

| JSON input | Has `nickname` field? | Type/value |
|---|---|---|
| `{}` | No | No value present for this property |
| `{"nickname":null}` | Yes | JSON null |
| `{"nickname":""}` | Yes | Empty string |
| `{"nickname":"An"}` | Yes | String `"An"` |

In a partial update API, a **missing** field might mean *keep unchanged*, a **`null`** field might mean *clear/delete*, and an **empty** field might be a value to store or a validation error. Those meanings **do not arise automatically from JSON or HTTP**; the API must define them.

### JavaScript: Check Presence Before Evaluating Value

```javascript
const missing = {};
const explicitNull = { nickname: null };
const emptyString = { nickname: "" };

Object.hasOwn(missing, "nickname");      // false
Object.hasOwn(explicitNull, "nickname"); // true
Object.hasOwn(emptyString, "nickname");  // true

missing.nickname === undefined;      // true
explicitNull.nickname === null;      // true
emptyString.nickname === "";         // true
```

The expression `if (!obj.nickname)` **cannot distinguish** `undefined`, `null`, `""`, `0`, and `false`. Using `value || fallback` replaces valid values like `0` and `false` with the fallback too. Check presence, type, and value in explicit order.

### `undefined` Is Not a JSON Token

```javascript
JSON.stringify({ nickname: undefined }); // "{}"
JSON.stringify({ nickname: null });      // '{"nickname":null}'
JSON.stringify([undefined]);             // "[null]"
JSON.stringify(undefined);               // undefined (not JSON text)
```

This is a common trap: the client has a property on a JavaScript object, yet after `JSON.stringify`, the `undefined` property **disappears from the JSON payload**. The server can process only **the data actually sent**, unaware of client-memory state.

## 6. Empty Objects and Empty Arrays Are Still JSON

`{}` and `[]` are both two UTF-8 bytes yet **different types**. A search API can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[],"total":0}
```

The response has a valid JSON representation: the result list is an empty array and the total count is 0. The client has enough information to render “No results” and validate structure.

Another response:

```http
HTTP/1.1 204 No Content
```

**returns no JSON document**. If an API needs a uniform schema with `items`, `total`, or pagination metadata, `200` with `{"items":[]}` is usually clearer. If an operation succeeds and needs to return no data, `204` may be reasonable.

No HTTP rule forces an empty array to become `204`, or restricts `200` only to when elements exist. That is a contract design choice based on the endpoint's purpose.

## 7. Statuses and Methods That Carry No Response Body

The following cases must be **identified before parsing**:

| Case | Has response body? | Right way to handle |
|---|---|---|
| `204 No Content` | **No** | Operation succeeded; do not call `JSON.parse` |
| `205 Reset Content` | **No content** | Handle client view-reset semantics |
| `304 Not Modified` | **No** | Handle conditional request/caching |
| Response to `HEAD` | **No** | Read status/headers only; do not parse body |
| `200 OK` with 0 bytes | May have empty body | Not JSON null |
| `200 OK` with literal `null` | Yes | Valid JSON null if media type is JSON |

### `204 No Content` After Update or Delete

```http
DELETE /users/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Response:

```http
HTTP/1.1 204 No Content
```

The client should treat status as success; **do not call `response.json()` expecting `{}` or `null`**. A `204` response may carry metadata headers, yet has no message content.

### `304 Not Modified` and Caching

```http
GET /products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "v7"
Accept: application/json
```

The server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "v7"
Cache-Control: max-age=60
```

`304` has no body. It reports the outcome of a cache conditional check, **not that the resource holds JSON null**. The client/cache can reuse the stored representation per caching rules. If the same URL has both HTML and JSON depending on `Accept`, `Vary: Accept` helps caches manage the right variant.

### `HEAD` Has Headers Without Sending Body Bytes

A `HEAD /products/42` response can return `200 OK` and `Content-Type: application/json`. `Content-Length`, if present, may describe how many bytes a corresponding `GET` response would send; the `HEAD` response **still contains no body**.

**Verification takeaway:** the presence of `Content-Type` does not guarantee content exists; `Content-Length` on `HEAD` does not mean the client received those bytes.

## 8. Distinguishing Content, Framing, and Actual Bytes

When receiving an HTTP response, length info can be misleading:

- `Content-Type: application/json`: declares the representation's media type.
- `Content-Length: 0`: in normal content-bearing contexts, indicates a 0-byte body; **it does not create a JSON `null` value**.
- **Absent `Content-Length`**: does not prove the body is absent; HTTP has other framing and message-termination mechanisms.
- `Content-Encoding: gzip`: describes content coding; the JSON parser must process bytes **after content coding is decoded**.
- `Content-Language: vi`: natural language; not media type, charset, or null value.

HTTP/1.1 can use `Transfer-Encoding: chunked`. Illustrative example of a response carrying **JSON null** as a 4-byte chunk:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: chunked

4
null
0

```

The example displays single line breaks; a real HTTP/1.1 message requires CRLF per syntax. Chunk `4` carries the four bytes `null`; chunk `0` terminates the body. If only the terminating chunk is sent with zero data bytes, **the body contains no JSON value**.

In HTTP/2 and HTTP/3, messages are sent using distinct frames rather than HTTP/1.1 chunked transfer coding. The rule **0 bytes ≠ JSON null** remains unchanged.

When a server declares JSON but the connection drops mid-way, the parser can throw an error from **truncated JSON**, such as a missing closing brace. Distinguish a transport failure from the server intentionally sending an empty body or invalid JSON syntax.

## 9. Partial Updates: `null` Can Mean Different Things

One of the hardest integration bugs to spot is when client and server disagree on what JSON `null` means during data updates.

Suppose the stored profile is:

```json
{
  "id": 42,
  "nickname": "An",
  "city": "Hà Nội"
}
```

Three different payloads:

```json
{}
```

```json
{"nickname":null}
```

```json
{"nickname":""}
```

If only `Content-Type: application/json` is declared, all three are valid JSON; **there are no mandatory universal update semantics** for these fields. A custom API might treat them respectively as unchanged, delete nickname, and set nickname to empty string. Another API might reject null or empty string as an error.

### JSON Merge Patch

When a request uses `application/merge-patch+json` per RFC 7396, a member with value `null` in the patch object means **remove the corresponding member** from the target object:

```http
PATCH /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json

{"nickname":null}
```

If the target had `nickname`, applying the merge patch yields:

```json
{"id":42,"city":"Hà Nội"}
```

Conversely, the patch `{"nickname":""}` sets nickname to the empty string, while `{}` modifies no members of the target object in this case.

Merge Patch **is not suited for every domain that wants to store JSON null as a real value**; inside a patch object, null carries deletion semantics.

### JSON Patch

With `application/json-patch+json` (RFC 6902), deletion is expressed via an explicit operation:

```http
PATCH /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json-patch+json

[{"op":"remove","path":"/nickname"}]
```

If the contract allows `nickname` to hold null, a different operation can replace the value with null:

```json
[{"op":"replace","path":"/nickname","value":null}]
```

**Same JSON syntax, different semantics.** The server must choose a parser and rule set matching the media type; do not apply Merge Patch logic to JSON Patch or to ordinary `application/json`.

## 10. JavaScript: Reading Responses Without Confusing Empty Bodies

A common mistake:

```javascript
const response = await fetch("/api/profiles/42", {
  method: "DELETE"
});

const data = await response.json();
// If the server returns 204 No Content, this line can throw SyntaxError.
```

`response.json()` reads the body and parses JSON; it does not turn `204` into `{}`. Check the status before calling it.

Example JSON reader for a **sample contract**: responses with content on success must use `application/json`, while certain statuses have no body:

```javascript
async function readJsonResponse(response, requestMethod = "GET") {
  if (
    requestMethod.toUpperCase() === "HEAD" ||
    response.status === 204 ||
    response.status === 205 ||
    response.status === 304
  ) {
    return { kind: "no-content" };
  }

  const contentType = response.headers.get("content-type") ?? "";
  const mediaType = contentType.split(";", 1)[0].trim().toLowerCase();

  if (mediaType !== "application/json") {
    throw new Error("Unexpected Content-Type: " + contentType);
  }

  // Response body is a single-read stream.
  const bodyText = await response.text();

  if (bodyText === "") {
    throw new Error("Empty body: expected JSON document");
  }

  return { kind: "json", value: JSON.parse(bodyText) };
}
```

Usage:

```javascript
const response = await fetch("/api/profiles/42", {
  headers: { Accept: "application/json" }
});

if (!response.ok) {
  throw new Error("HTTP " + response.status);
}

const result = await readJsonResponse(response, "GET");

if (result.kind === "no-content") {
  console.log("Response has no content");
} else if (result.value === null) {
  console.log("JSON document holds null");
} else if (result.value === "") {
  console.log("JSON document holds empty string");
} else {
  console.log("JSON value:", result.value);
}
```

The function illustrates **one JSON reading policy**, not a universal HTTP parser. An API may also return `application/problem+json` on errors or subtypes with a `+json` suffix; the client must read each response type per contract.

Do not wrap `JSON.parse` in `try/catch` and return `null` on every exception. That hides **0-byte bodies**, **malformed JSON**, **truncated bodies**, and **proxy HTML errors** behind one identical state.

### Checking Bytes When Exact Diagnostics Are Needed

`response.text()` converts body bytes into a string; meanwhile `response.arrayBuffer()` reveals the exact number of body bytes Fetch provides:

```javascript
const response = await fetch("/api/sample");
const bytes = await response.arrayBuffer();

console.log(bytes.byteLength); // Number of body bytes provided by Fetch
```

A response body containing three space bytes has `byteLength === 3`, distinct from a 0-byte body. However, Fetch or the browser may have already decompressed `gzip` before handing bytes to the application; to inspect raw wire bytes, use an appropriate network tool.

## 11. Java and Jackson: Checking Presence, `null`, and Empty Text

A Java DTO with only a `String nickname` field may **no longer distinguish** an absent JSON field from a field sent as null, depending on mapper rules. When the contract needs to distinguish them, you can read the JSON tree with Jackson:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public class JsonPresenceExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        JsonNode absent = mapper.readTree("{}");
        JsonNode nullField =
            mapper.readTree("{\"nickname\":null}");
        JsonNode emptyField =
            mapper.readTree("{\"nickname\":\"\"}");

        System.out.println(absent.has("nickname"));    // false
        System.out.println(nullField.has("nickname")); // true
        System.out.println(emptyField.has("nickname"));// true

        System.out.println(absent.get("nickname") == null); // true
        System.out.println(nullField.get("nickname").isNull()); // true
        System.out.println(emptyField.get("nickname").isTextual()); // true
        System.out.println(emptyField.get("nickname")
            .textValue().isEmpty()); // true
    }
}
```

Here `get("nickname")` on an object missing the property returns **Java null**, whereas JSON null is represented by a node whose `isNull()` is true. An empty string is a textual node whose `textValue().isEmpty()` is true. Jackson is external to the JDK and requires a compatible Jackson Databind dependency.

### Java HttpClient: Checking Bytes Before Mapping JSON

The Java 17+ example below illustrates reading an endpoint that **returns `200` with a JSON body or `204` when there is no content**:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Locale;

public class JsonHttpExample {
    public static void main(String[] args) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/api/sample"))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<byte[]> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofByteArray()
        );

        if (response.statusCode() == 204) {
            System.out.println("No Content: skip JSON parsing");
            return;
        }

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                "Unexpected status: " + response.statusCode()
            );
        }

        byte[] bytes = response.body();
        if (bytes.length == 0) {
            throw new IllegalStateException(
                "Expected JSON but response body is empty"
            );
        }

        String contentType = response.headers()
            .firstValue("Content-Type").orElse("");
        String mediaType = contentType.split(";", 2)[0]
            .trim().toLowerCase(Locale.ROOT);

        if (!mediaType.equals("application/json")) {
            throw new IllegalStateException(
                "Unexpected Content-Type: " + contentType
            );
        }

        JsonNode root = new ObjectMapper().readTree(bytes);
        if (root == null) {
            throw new IllegalStateException("No JSON value parsed");
        }

        if (root.isNull()) {
            System.out.println("JSON null value");
        } else if (root.isTextual() && root.textValue().isEmpty()) {
            System.out.println("Empty JSON string");
        } else {
            System.out.println("JSON type: " + root.getNodeType());
        }
    }
}
```

The code requires Jackson Databind and a real endpoint to run; `api.example.test` is illustrative. In production systems, add timeouts, byte limits, `Content-Encoding` handling if needed, separate-media-type error response handling, and controls for interrupted transfers. `BodyHandlers.ofByteArray()` should be used only when bodies are small enough to fit in memory.

**Successful deserialization does not mean a field is valid.** JSON `{"quantity":0}`, `{"quantity":null}`, and `{}` may all map to `0` on a Java DTO with primitive `int quantity` depending on configuration; validation per the contract remains mandatory.

## 12. Comparing JSON with Forms: Empty Strings Do Not Automatically Become `null`

Form data `application/x-www-form-urlencoded` differs from JSON in value types:

```http
POST /profiles HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded

nickname=
```

This is a name–value pair with an **empty string** value per form rules. It is not automatically equivalent to JSON `{"nickname":null}`.

Similarly:

- `nickname=` in a form: key is present with an empty text value.
- Absent `nickname` pair: key does not appear.
- `nickname=null` in a form: text value of the four letters `null`.
- `{"nickname":null}` in JSON: null value per JSON syntax.

When a framework maps forms or JSON into the same DTO, coercion steps can erase the difference. Unify them only if **the API contract explicitly specifies that behavior**.

With `multipart/form-data`, an empty text part, a 0-byte file part, and an absent field are likewise three distinct states. The top-level request `Content-Type` is multipart, while each part carries its own metadata and bytes.

## 13. Status Codes, Caching, Redirects, and Easily Confused Scenarios

| Symptom | Possible cause | How to check |
|---|---|---|
| `SyntaxError: Unexpected end of JSON input` | 0-byte body, whitespace-only, or truncated JSON | Check status, body bytes, framing, and actual data |
| `400 Bad Request` on JSON POST | Malformed syntax, missing document, or invalid input requirement | Read `Content-Type`, raw body, and contract |
| `422 Unprocessable Content` | Valid JSON that fails the endpoint's processing conditions | Check schema and business rules |
| `415 Unsupported Media Type` | Server does not support the request's media type/content coding | Check request `Content-Type` and actual bytes |
| `406 Not Acceptable` | Server rejects because it cannot serve a representation matching `Accept` | Check content negotiation |
| Parse error after `204` | Client tried to parse a nonexistent body | Handle `204` before the parser |
| `304` response has empty body | Cache validation; response carries no new representation | Use cached representation/validator per rules |
| JSON parser sees `<` at start of body | Response is HTML from redirect/login/proxy | Check status, final URL, `Content-Type`, and body |
| JavaScript drops a field | `JSON.stringify` strips properties set to `undefined` | Inspect raw sent payload |
| Null field deletes data | Merge Patch or contract-defined deletion logic applied | Check `PATCH` media type and update rules |

### Status Codes Do Not Determine JSON Values

For example, `200 OK` with body `null` is valid JSON null. `204 No Content` **has no JSON value**. An error response `400` or `422` may use `application/problem+json` to carry structured error info; a reverse proxy's error body may be `text/html`.

Therefore, do not merely ask “Did HTTP succeed?”—keep asking **“Is there a body, what is its media type, and what value type parses out?”**.

### Mistake When Debugging Redirects

A client sends `Accept: application/json` to `/api/me` but gets redirected to a login page. If the HTTP client follows redirects automatically, the final response can be HTML `200 OK` even though the initial URL was an API. Simply invoking a JSON parser and catching an error will not uncover the root cause. Inspect the **3xx status chain, `Location`, final URL, `Content-Type`, and actual response contents**.

### Mistake When Debugging Connections

A response advertised as `application/json` whose bytes are cut short by a connection reset can trigger an “Unexpected end” error identical to an empty body. Check indicators of truncated bodies, `Content-Length`/framing, timeouts, and upstream logs. Never convert a transport failure into `null` to avoid introducing bogus data.

## 14. Practicing with curl: Sending Three Different Bodies

The commands below use Bash quoting; adjust quoting when running in PowerShell. `api.example.test` is an illustrative host, not a live service.

### Case A: Body Is JSON `null`

```bash
curl -i 'https://api.example.test/demo' \
  -H 'Content-Type: application/json' \
  --data-binary 'null'
```

The body contains the four bytes `null`.

### Case B: Body Is an Empty JSON String

```bash
curl -i 'https://api.example.test/demo' \
  -H 'Content-Type: application/json' \
  --data-binary '""'
```

The body contains two double quotes. After parsing, you get an empty string.

### Case C: Body Is an Empty Object

```bash
curl -i 'https://api.example.test/demo' \
  -H 'Content-Type: application/json' \
  --data-binary '{}'
```

The body contains two bytes `{}`, a valid object with no properties.

### Case D: Sending Zero Content Bytes

```bash
curl -i 'https://api.example.test/demo' \
  -H 'Content-Type: application/json' \
  --data-binary ''
```

The body is 0 bytes long. Even though the header declares JSON, it is **not** a JSON document. The endpoint may accept or reject it per contract.

### Reading Actual Responses

Use `curl -i` to inspect response headers and body as text. In a browser, open **Developer Tools → Network** and inspect Method, Status, Request/Response Headers, Payload, and Response. Note that some tools automatically decompress/format JSON and may not show exact raw bytes; use byte-capture tools or safe logging when diagnosing exact lengths.

## 15. Designing Unambiguous API Contracts

An API doc stating “this field can be left blank” is insufficient. Define explicitly:

1. Can the field **be absent**?
2. Can the field **be JSON `null`**?
3. Can the string **be empty or whitespace-only**?
4. For a GET list with no results, does the server return **`[]`, `{"items":[]}`, `null`, or `204`**?
5. For POST/PATCH, is **a completely absent request body** valid?
6. For PATCH, which media type defines whether **null means delete, store null, or error**?
7. Which responses carry no body: `204`, `304`, `HEAD`, or custom rules?
8. On syntax/schema/validation errors, what **status and media type** does the server return?

Example of a nickname update contract (illustrative only, **not a rule for every API**):

| JSON request | Documented behavior |
|---|---|
| `{}` | Leave nickname unchanged |
| `{"nickname":"An"}` | Set nickname to `An` |
| `{"nickname":""}` | Reject because nickname cannot be empty |
| `{"nickname":null}` | Clear nickname if defined by the contract |
| 0-byte body | `400 Bad Request` for missing JSON document |
| Malformed JSON | `400 Bad Request` |

Do not assume this table for `application/merge-patch+json` if it conflicts with RFC 7396 semantics. Publishing media types and validation consistently helps clients distinguish every state.

### Security and Data Integrity

- **Do not accept sensitive fields** just because JSON parses. Fields like `role`, `ownerId`, or `isAdmin` require authorization and dedicated update rules.
- **Do not collapse all null/empty/missing cases** into a single value automatically; doing so can wipe or overwrite data unintentionally.
- **Limit size, nesting depth, and element count** of JSON to prevent parser resource exhaustion.
- **Do not log sensitive raw bodies** when debugging request–responses. Log only enough to classify errors under appropriate data-protection policies.
- For JSON objects with **duplicate property names**, different parsers can pick different values; avoid designing logic around ambiguous payloads or relying on first/last selection.

## 16. Knowledge Self-Check

**Question 1.** Is `HTTP/1.1 200 OK` with `Content-Type: application/json` and a 0-byte body equivalent to a `null` body?

**Answer:** No. JSON null is the four bytes `null`. A 0-byte body contains no JSON value; if the endpoint expects a JSON document, this is a contract or transport error to investigate.

**Question 2.** Do `{}` and `{"nickname":null}` have the same structure?

**Answer:** No. The first object lacks a `nickname` field; the second has that field with value JSON null.

**Question 3.** Does `{"nickname":""}` mean nickname was not sent?

**Answer:** No. The property is present with a zero-length string. The server decides whether to allow, reject, or normalize it per contract.

**Question 4.** Do `JSON.parse("")` and `JSON.parse("null")` produce the same result?

**Answer:** No. The first throws `SyntaxError`; the second returns JavaScript `null`.

**Question 5.** Does a `204 No Content` response after DELETE need a JSON `{}` body?

**Answer:** No. `204` has no response content. The client treats the status and relevant metadata as success.

**Question 6.** `HEAD` returns `Content-Type: application/json` and `Content-Length: 150`. Can you read 150 JSON bytes from the response?

**Answer:** No. A `HEAD` response sends no body; the headers may describe the corresponding `GET` response.

**Question 7.** What does JSON Merge Patch `{"nickname":null}` applied to an object with `nickname` do?

**Answer:** It removes the `nickname` member per Merge Patch semantics in the target-object case. Do not apply that rule automatically to every `application/json` request.

**Question 8.** Does `JSON.stringify({nickname:undefined})` produce `{"nickname":null}`?

**Answer:** No. The property is omitted from the JSON object, yielding `{}`.

**Question 9.** Are `{"active":false,"count":0}` two “no data” fields?

**Answer:** No. Both `false` and `0` are meaningful JSON values. Using a truthy check to infer missing data can break them.

**Question 10.** Why shouldn't `304 Not Modified` be passed directly to `JSON.parse` on its body?

**Answer:** `304` has no message body; it serves conditional requests and caching. The client uses the cached representation when valid per HTTP caching.

## Key Takeaways

- **A 0-byte body** is distinct from **JSON `null`**, **empty string `""`**, **empty object `{}`**, **empty array `[]`**, and **an absent property**.
- **`Content-Type` describes the format**, not whether a body exists. Check **method and status** too: `204`, `304`, `205`, and `HEAD` responses carry no content for a JSON parser to read.
- A JSON parser checks syntax; **the API contract** decides what business meaning null, missing, empty string, and empty list carry.
- For `PATCH`, check the **media type**: JSON Merge Patch and JSON Patch handle null/removal under different rules.
- When encountering JSON parse errors, investigate **actual bytes, `Content-Type`, `Content-Encoding`, redirects, caching, and transport state**. Never turn every failure into `null`.

### References

- [RFC 9110 — HTTP Semantics: Content-Type, HEAD, 204/205/304, status, and representation](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: conditional requests and 304](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 8259 — JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html)
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html)
- [MDN — Response.json()](https://developer.mozilla.org/en-US/docs/Web/API/Response/json)
- [MDN — JSON.parse()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/parse)
- [MDN — JSON.stringify()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/stringify)
- [Jackson Databind documentation](https://github.com/FasterXML/jackson-databind)
