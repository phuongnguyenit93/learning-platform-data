# Charset, UTF-8, and JSON Processing Rules

## 1. Objectives and real-world scenario

In the **Data Representations** chapter of the `INTEGRATION_API_REST` module, a REST API contract must describe both data structure and how data is converted into bytes. The URI and HTTP method can be right and the status code reasonable, yet a customer's name still gets corrupted if client and server decode bytes differently.

Suppose a client sends a request to change a customer's display name:

```http
PUT /customers/cus-204/profile HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "displayName": "Nguyễn Thị Hồng 😀",
  "bio": "Tôi thích cà phê."
}
```

The contract must answer concrete questions:

- Which bytes represent Vietnamese characters and emoji in the body?
- Can a JSON string contain raw unescaped newlines?
- How does the server handle an object with two keys sharing the same name?
- How does `null` differ from a missing field?
- Does a JavaScript client preserve a very large numeric identifier intact?
- Is invalid data rejected at decoding, syntax parsing, or business validation?

After this lesson, learners can design JSON rules for a resource, implement them in Java/Spring or equivalent technology, and propose tests from HTTP bytes down to stored data. These rules also keep pagination representations, caching, and idempotent request matching consistent.

## 2. Distinguishing Unicode, charset, and UTF-8

### 2.1. Frequently confused concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| Unicode | Character encoding standard with code points | `é` has code point `U+00E9` |
| Code point | Code value of an element in the Unicode codespace | `😀` is `U+1F600` |
| Charset / character encoding | Rule mapping text to bytes and back | UTF-8, UTF-16 |
| UTF-8 | Encodes Unicode in 8-bit units; each Unicode scalar value uses 1–4 bytes | `é` becomes `C3 A9` |
| Code unit | Basic unit of an encoding form | UTF-8 uses 8-bit units; UTF-16 uses 16-bit units |
| Grapheme cluster | Character cluster usually corresponding to one user-perceived unit | A precomposed/decomposed accented letter or compound emoji can span multiple code points |

Unicode is not synonymous with "every character takes two bytes." UTF-8 and UTF-16 are different ways of encoding Unicode. See the [Unicode Consortium FAQ on UTF](https://www.unicode.org/faq/utf_bom.html).

The UTF-8 byte examples below count only the text itself, excluding quotation marks or JSON syntax:

| Text | Code point | UTF-8 bytes in hex | Byte count |
| --- | --- | --- | --- |
| `A` | `U+0041` | `41` | 1 |
| `é` | `U+00E9` | `C3 A9` | 2 |
| `ế` | `U+1EBF` | `E1 BA BF` | 3 |
| `😀` | `U+1F600` | `F0 9F 98 80` | 4 |

A "100-character" limit must be clearly defined: 100 bytes, 100 code points, or 100 grapheme clusters. Those limits produce different results for Vietnamese text and emoji.

### 2.2. JSON is text; HTTP transports bytes

```mermaid
flowchart LR
    A["DTO or object"] -->|serialize JSON| B["JSON text"]
    B -->|encode UTF-8| C["HTTP body bytes"]
    C -->|decode UTF-8| D["Text on receiver side"]
    D -->|parse JSON| E["JSON value"]
    E -->|map and validate| F["Business data"]
```

The diagram shows the conceptual steps. Libraries may combine decoding and parsing when reading directly from a stream.

Identify the right error layer:

| Layer | Error example | Handling in the example API |
| --- | --- | --- |
| Bytes → text | Truncated UTF-8 byte sequence | Reject the request; do not silently corrupt the name |
| Text → JSON | Missing quotation mark or trailing comma | Return syntax error |
| JSON → DTO | `displayName` is an object instead of a string | Return data contract error |
| DTO → business | Name contains only whitespace | Return validation error |

A body that decodes validly as UTF-8 is not guaranteed to be valid JSON. Valid JSON is also not guaranteed to satisfy the resource schema.

## 3. HTTP rules for JSON bodies

### 3.1. Foundational encoding rules

JSON exchanged between systems outside a closed ecosystem must use UTF-8. Senders must not add a BOM at the start of JSON sent over the network; parsers may ignore a BOM for compatibility. The `application/json` registration defines no `charset` parameter. See [RFC 8259, Sections 8.1 and 11](https://www.rfc-editor.org/rfc/rfc8259.html#section-8.1).

The contract in this lesson adopts simple headers:

```http
Content-Type: application/json
Accept: application/json
```

The client encodes the body in UTF-8. The server returns JSON in UTF-8. Omitting `charset` in these headers does not mean the server may choose an arbitrary environment-dependent code page.

Some systems still send `application/json; charset=UTF-8`. When integrating with them, verify real-world compatibility and document the API's policy. Adding that parameter does not turn a Windows-1258 or UTF-16 body into UTF-8.

### 3.2. Headers that do not substitute for each other

| Header | Role | What it does NOT do |
| --- | --- | --- |
| `Content-Type: application/json` | Describes content type of the body being sent | Does not fix wrongly encoded bytes |
| `Accept: application/json` | States the response type accepted by the client | Does not declare request encoding |
| `Content-Encoding: gzip` | States compression applied to content | Does not indicate charset |
| `Content-Length` | Content length in bytes when used | Must not be taken from Java character count |

If JSON is sent gzipped, the receiver must decompress before processing the JSON bytes. Size-limit policies must account for the risk of decompressed payloads becoming too large.

Do not set `Content-Length` manually using `String.length()`. The HTTP client or framework should compute length from the bytes actually transmitted. A `204 No Content` response has no body; do not add `{}` or `null` just to "make it valid JSON."

### 3.3. BOM policy

A UTF-8 BOM consists of the three bytes `EF BB BF` at the start of a stream. The example API specifies:

- Responses and requests generated by the system never include a BOM.
- Requests containing a BOM are rejected under a strict input policy.
- If compatibility with a partner sending a BOM is needed, document the exception explicitly and test the full path through any gateway.

Rejecting a BOM here is an API policy choice; it must not be interpreted as a claim that every JSON parser is required to reject a BOM.

## 4. JSON syntax rules to standardize

JSON has objects, arrays, strings, numbers, booleans, and `null`. Syntax does not define the business model or Java class mapping; those semantics must reside in the API contract. This distinction is noted in [ECMA-404](https://ecma-international.org/publications-and-standards/standards/ecma-404/).

### 4.1. Use standard syntax instead of parser extensions

| Rule | Valid | Avoid |
| --- | --- | --- |
| Property names are double-quoted strings | `{"name":"An"}` | `{name:"An"}` |
| Strings use double quotes | `{"name":"An"}` | `{'name':'An'}` |
| Lowercase booleans and null | `true`, `false`, `null` | `True`, `NULL`, `undefined` |
| No trailing commas | `["a","b"]` | `["a","b",]` |
| No comments in standard JSON | `{"page":1}` | `{"page":1 /* first page */}` |
| No leading zeros on numbers | `0`, `12` | `01` |
| Decimals have required digits | `0.5`, `1.0`, `1e3` | `.5`, `1.` |
| No special numeric literals | `12.5` | `NaN`, `Infinity` |

`01` can be a valid business code if represented as the string `"01"`. Choosing a string also preserves leading zeros in phone numbers or postal codes.

Whitespace allowed outside strings in JSON consists of space, tab, LF, and CR. A Unicode whitespace character that looks like a space is not automatically valid whitespace between tokens.

A JSON text can have `"ok"`, `42`, `true`, or `null` as its root value. The example API deliberately requires a root object so schemas can evolve easily; that is an endpoint rule, not a general limitation of JSON.

### 4.2. Property order and naming

Objects serve as name → value maps. Clients should not require servers to emit `id` before `displayName`. Arrays are ordered; when element order represents a ranked list or paginated results, document that meaning explicitly.

Property names are case-sensitive. `displayName` and `displayname` are two distinct names. APIs should choose one naming convention and apply it consistently across requests, responses, and OpenAPI.

JSON has no native date, money, or binary types. `"2026-11-17T09:30:00Z"` is still a string; the contract must specify format and timezone semantics.

## 5. Escaping, Vietnamese diacritics, and emoji

### 5.1. JSON escaping differs from UTF-8 encoding

The following two documents yield the same `name` value after parsing:

```json
{"name":"Hồng"}
```

```json
{"name":"H\u1ed3ng"}
```

`\u1ed3` is an escape sequence in JSON syntax. The bytes for `\`, `u`, and the four hex digits are still transmitted as UTF-8. This is not a different charset.

It is unnecessary to escape all Vietnamese characters to send JSON safely. Conversely, never run an extra "Unicode unescape" step after the parser has already processed escapes, as that could alter text the user intended to keep literal.

### 5.2. Characters that must be escaped inside strings

Double quotes, backslashes, and control characters U+0000–U+001F must be escaped. Common escapes:

| Desired in value | Written in JSON |
| --- | --- |
| Character `"` | `\"` |
| Character `\` | `\\` |
| Newline | `\n` |
| Tab | `\t` |
| Carriage return | `\r` |

Valid JSON example:

```json
{
  "message": "He said: \"Hello\"",
  "path": "C:\\reports\\thang-11",
  "note": "First line\nSecond line"
}
```

In the example, `\n` consists of two characters in JSON text; after parsing it becomes a single newline character in the value. Placing a literal LF inside quotes makes the JSON invalid.

A serializer must perform escaping. Never construct JSON by concatenating user input as strings, because quotes, backslashes, or newlines in a name can break the structure.

### 5.3. Emoji and surrogate pairs

The emoji `😀` can be emitted directly in UTF-8 JSON or escaped:

```json
{"reaction":"\uD83D\uDE00"}
```

This is a UTF-16 surrogate pair representing code point U+1F600. An unpaired surrogate escape such as `"\uD83D"` is not reliably interchangeable Unicode data.

This lesson's contract rejects lone surrogates, even if a parser accepts such text syntactically. Strict UTF-8 decoding alone does not catch this case: the escape sequence contains only ASCII bytes, and the error surfaces only when interpreting the string value.

Do not truncate strings arbitrarily by byte count or by a single Java `char`; doing so can split a multi-byte character or a surrogate pair.

## 6. Choosing JSON policies so all parties interpret the same data

### 6.1. Reject duplicate keys at parse time

The following body is ambiguous:

```json
{
  "role": "reader",
  "role": "admin"
}
```

If a gateway inspects the first value while the application keeps the last value, the same body can be interpreted differently by two security layers.

The example API chooses to **reject duplicate keys within the same object**, even when one name uses escaping:

```json
{
  "role": "reader",
  "\u0072ole": "admin"
}
```

After unescaping, both names are `role`. Detection must occur in the parser; once converted to an ordinary `Map` where one value is overwritten, DTO validation is too late.

I-JSON imposes additional constraints for interoperability, including unique member names and restrictions on certain Unicode and numeric values. The contract here adopts some similar policies without claiming full I-JSON compliance. See [RFC 7493, Section 2](https://www.rfc-editor.org/rfc/rfc7493.html#section-2).

### 6.2. Distinguish missing field, null, and empty string

| Request | Actual information | Example policy for `bio` |
| --- | --- | --- |
| `{}` | Property `bio` absent | For a separately defined PATCH: keep current value |
| `{"bio":null}` | Property present, value null | For that PATCH: clear the value |
| `{"bio":""}` | Property present, 0-length string | Store empty string if permitted |
| `{"bio":" "}` | String containing one space | Apply published trim/validation rules |

The table illustrates a specific PATCH contract. Plain JSON does not inherently create "keep" or "clear" semantics. If using JSON Merge Patch, follow that format's exact media type and semantics.

For `PUT /customers/{id}/profile` at the start of the lesson, the API requires both `displayName` and `bio`; `bio` may be null. Omitting `bio` is missing data in a replacement operation, not implicitly "keep unchanged."

A DTO using only reference fields may bind both an omitted field and `null` to `null`. When distinguishing them is required, track field presence, use an appropriate input model, or read a JSON tree before mapping.

### 6.3. Do not round identifiers and money

JavaScript clients using standard `Number` cannot represent every large integer accurately. The example API chooses:

```json
{
  "id": "9007199254740993",
  "amount": "125000.50",
  "currency": "VND",
  "quantity": 2
}
```

`id` is a string because it is an identifier, not a quantity for arithmetic. `amount` is a decimal string under the example contract, while `quantity` is an integer with small bounds.

With IEEE 754 binary64 numbers, the common safe integer range is `-9007199254740991` to `9007199254740991`. If a contract chooses decimal strings, specify the decimal point character, digit counts, and forbid locale-dependent formats like `"125.000,50"`.

On the Java side, convert the decimal string to `BigDecimal` after format validation. Do not convert via `double` before creating `BigDecimal`, as the value may already be approximated.

### 6.4. Unknown fields and coercion require explicit decisions

The example API requires `displayName` to be a string and does not coerce `123` to `"123"`. Profile update input also rejects unpublished fields to catch typos like `displayNmae`.

This is a design choice. Another API may ignore unknown fields to support contract evolution. Decide separately for requests and responses, configure the mapper accordingly, and test impact on older clients. Do not treat a library's default behavior as the public contract.

## 7. Unicode normalization is not encoding repair

The following two strings can display the same letter `é` yet have different code point sequences:

- `"\u00E9"`: a single precomposed code point.
- `"e\u0301"`: letter `e` followed by a combining acute accent.

NFC can bring canonically equivalent sequences into the same form. Normalization does not happen automatically just because JSON is UTF-8 encoded. See [Unicode UAX #15](https://www.unicode.org/reports/tr15/).

Java example:

```java
import java.text.Normalizer;

String composed = "\u00E9";
String decomposed = "e\u0301";

boolean sameBefore = composed.equals(decomposed); // false
boolean sameAfter = Normalizer.normalize(composed, Normalizer.Form.NFC)
        .equals(Normalizer.normalize(decomposed, Normalizer.Form.NFC)); // true
```

If an API chooses NFC for display names, the contract must specify when normalization happens, how length is checked, and which value is stored or returned. Do not automatically apply normalization to tokens, signatures, or byte-sensitive data.

Normalization is also not accent stripping, case folding, or making visually similar characters identical. Search and identifier requirements need separate rules.

## 8. Applying in Java

### 8.1. Count code units, code points, and bytes separately

```java
import java.nio.charset.StandardCharsets;

String text = "A😀";

int javaLength = text.length();                    // 3 UTF-16 code units
int codePoints = text.codePointCount(0, text.length()); // 2 code points
int utf8Bytes = text.getBytes(StandardCharsets.UTF_8).length; // 5 bytes
```

`String.length()` counts UTF-16 code units. `codePointCount` does not count grapheme clusters; compound emoji or combining marks still need separate handling if limits are based on user-perceived characters. The contract must name the unit rather than saying "string length" generically. See [Java String API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html).

### 8.2. Specify charset at byte boundaries

```java
import java.nio.charset.StandardCharsets;

byte[] outbound = jsonText.getBytes(StandardCharsets.UTF_8);
String inbound = new String(outbound, StandardCharsets.UTF_8);
```

Do not rely on `getBytes()` or `new String(byte[])` when an explicit encoding contract is needed. The runtime default charset does not substitute for agreement between systems.

Creating a `String` as above works conveniently for round-trips on valid bytes you generated yourself. For untrusted requests, check the error-handling policy of the API you call; do not assume every decoding method rejects malformed bytes.

### 8.3. Strict UTF-8 decoding when reading bodies manually

The example below is a standalone utility illustrating reporting errors instead of replacing corrupted bytes:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class StrictUtf8 {
    private StrictUtf8() {
    }

    public static String decode(byte[] bytes)
            throws CharacterCodingException {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes))
                .toString();
    }
}
```

For example, the two bytes `C3 28` do not form valid UTF-8:

```java
byte[] invalid = {(byte) 0xC3, (byte) 0x28};
String text = StrictUtf8.decode(invalid); // throws CharacterCodingException
```

Creating a dedicated decoder per call as shown avoids sharing a stateful decoder across threads. Error-reporting behavior and concurrency constraints are described in [Java CharsetDecoder API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/CharsetDecoder.html).

This utility only decodes bytes. It does not parse JSON, detect duplicate keys, check surrogate escapes, enforce schemas, or apply size limits. When reading a body as a stream, preserve decoder state across chunks because a character can span two chunks.

## 9. Applying in Spring MVC

### 9.1. Let message converters handle DTOs

The minimal controller below illustrates the request/response boundary; it does not implement persistence, authentication, and contract validation:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProfileController {
    public record ReplaceProfileRequest(String displayName, String bio) {
    }

    public record ProfileResponse(String id, String displayName, String bio) {
    }

    @PutMapping(
            value = "/customers/{id}/profile",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    public ProfileResponse replace(
            @PathVariable("id") String id,
            @RequestBody ReplaceProfileRequest request) {
        return new ProfileResponse(id, request.displayName(), request.bio());
    }
}
```

`@RequestBody` uses `HttpMessageConverter` to read and deserialize the body. `@RestController` enables serializing the return value via the response body mechanism. See [Spring documentation on @RequestBody](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestbody.html) and [@ResponseBody](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/responsebody.html).

In an application with a properly configured JSON converter, accept DTOs and return DTOs. Do not build JSON responses by string concatenation. A filter that merely alters headers or sets an encoding cannot repair values already misread earlier.

### 9.2. Additions needed to fulfill the contract

The controller above does not enforce the lesson's full policy on its own. In a real implementation, wire the following requirements to the appropriate processing layers:

| Requirement | Where to enforce |
| --- | --- |
| Accept only UTF-8 bodies, BOM policy | Body reader / converter boundary and HTTP tests |
| Reject duplicate keys | JSON parser before key information is lost |
| Reject comments, trailing commas, or multiple root values | Parser configuration and verifying the entire document was consumed |
| Reject lone surrogate escapes | String value check post-parse when parser does not enforce it |
| Reject unknown fields, wrong types, or out-of-contract coercion | Mapping configuration and schema validation |
| Distinguish omitted `bio` from null `bio` | Input model tracking field presence |
| Validate `displayName`, permission to update resource | Validation and service/authorization layer |
| Limit body size, JSON depth, string length | Gateway, server, and parser per limit type |

Option names and default behaviors can vary across Jackson/Spring versions. Check the exact versions used by the project and configure the converter actually handling requests; do not merely instantiate a secondary mapper and assume the endpoint uses it.

If a filter needs to read the body for inspection or logging, it must replay the body for downstream steps. Consuming the stream and discarding it can leave the controller with an empty body. Never log full profiles or tokens when debugging encoding.

## 10. Contract and errors for the example endpoint

### 10.1. Published rule set

For `PUT /customers/{id}/profile`, suppose the API agrees on:

| Component | Rule |
| --- | --- |
| Media type | Request and success response use `application/json` |
| Encoding | UTF-8 without BOM |
| Root value | Single object; no trailing second document |
| Properties | Only `displayName` and `bio`; no duplicate keys |
| `displayName` | Required, non-null string, not whitespace-only |
| `bio` | Presence required; string or null |
| Length | `displayName` max 100 code points; `bio` max 1,000 code points |
| Payload size | Body after decompression max 16 KiB |
| Unicode | Reject lone surrogates; do not silently replace invalid data |
| Normalization | No automatic normalization in this example; preserve valid received strings |

The thresholds 100, 1,000, and 16 KiB are illustrative choices, not limits of JSON or HTTP. If NFC is added later, assess its impact on existing data and length measurement.

OpenAPI can describe media types, required fields, data types, and bounds. Policies such as BOM handling, duplicate keys, length units, and invalid byte handling must be documented explicitly and verified at runtime. Having an OpenAPI document does not make a parser enforce those policies automatically.

### 10.2. Useful error classification for clients

| Situation | Status code chosen in example | Meaning |
| --- | --- | --- |
| Corrupted UTF-8 bytes, forbidden BOM, or invalid JSON syntax | `400 Bad Request` | Document cannot be read per contract |
| Valid JSON but wrong type, missing field, or length violation | `400 Bad Request` | Request fails input rules |
| Request uses an unsupported media type | `415 Unsupported Media Type` | No matching input representation |
| Body exceeds size limit | `413 Content Too Large` | Payload too large |
| Cannot produce a response matching `Accept` | `406 Not Acceptable` | No matching output representation |

This is the example API's error policy. If a system selects `422 Unprocessable Content` for a subset of validation errors, document and implement it consistently.

A custom JSON error body might be:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "code": "INVALID_JSON",
  "message": "Request body is invalid.",
  "requestId": "req-7f32"
}
```

Client-facing messages should be stable, while internal logs can record error category and byte offset when determinable. Do not return stack traces, server paths, or echo back the entire malformed body. If using a standard error format, choose its corresponding media type and schema.

## 11. Recommended test scenarios

Tests must traverse the application's actual HTTP path when verifying converters, filters, or gateways. Serializing an object in a unit test alone does not verify the endpoint's encoding.

| Input / scenario | Expected outcome per example contract |
| --- | --- |
| Name `Nguyễn Thị Hồng` and emoji `😀` | Returned and stored values preserve exact code points |
| `"Hồng"` and `"H\u1ed3ng"` | Identical value after parsing |
| Escaped `"`, `\`, and newlines | Parsed accurately, re-serialized into valid JSON |
| Bytes `C3 28` | `400`; string with replacement character is not stored |
| Truncated UTF-8 character at end of body | `400`; partial data is not accepted |
| UTF-8 BOM at start of body | `400` per chosen policy |
| Duplicate key, including escaped equivalent | `400` |
| Lone surrogate escape | `400` |
| Comments, single quotes, trailing commas | `400` |
| `{} {}` | `400`; do not parse only the first object and ignore the rest |
| `displayName` as number or object | `400`; no out-of-contract coercion |
| Missing `bio` vs `bio: null` | Missing rejected; null accepted |
| Name over 100 code points or body over 16 KiB | Error matching the violated limit |
| Unsupported input media type | `415` |
| Decomposed string and equivalent precomposed string | Each preserved intact under no-normalization policy |

Include checks on data read back from storage; databases, drivers, or queues can also corrupt Unicode.

When constructing request bytes manually in Java, use `StandardCharsets.UTF_8`. To test invalid bytes, send the prepared `byte[]` directly rather than going through a string that might alter or replace bytes before the request leaves the client.

Do not compare raw JSON text to check whether two objects are equivalent when key order or escaping style is not part of the contract. Parse and compare values instead; for encoding, BOM, or byte-level signature tests, inspect the actual bytes.

## 12. Diagnosing issues and impact on REST APIs

### 12.1. When Vietnamese text displays incorrectly

If `é` turns into `Ã©`, a common hypothesis is that UTF-8 bytes were decoded using another encoding and then re-encoded. This is an investigative clue, not the sole proof.

Steps to pinpoint the fault:

1. Determine the source content by code points or known values.
2. Inspect bytes at the sending and receiving boundaries using non-sensitive test data.
3. Check headers and the converter actually invoked.
4. Compare values immediately after parsing, before storage, and after reading back.
5. Identify the first step that alters the value; fix it at that step.

If `�` appears, a prior decoder may have replaced invalid bytes with U+FFFD. However, U+FFFD can also be legitimately sent by a user; its presence alone is not proof that the current body has invalid UTF-8.

Never apply a blanket ISO-8859-1 to UTF-8 conversion to "fix Vietnamese text." That can corrupt already valid data and cannot recover information that was lost. Fixing encoding configuration also does not automatically repair old records.

### 12.2. Caching, signatures, and idempotency

Two bodies can produce the same object after parsing yet differ in bytes due to whitespace, key order, or escaping. For example:

```json
{"name":"Hồng","active":true}
```

```json
{"active": true, "name": "H\u1ed3ng"}
```

Therefore, caches or idempotent request-matching mechanisms must define whether they compare raw bytes or data under a canonical model. Do not hash an arbitrary body and assume it represents business equivalence.

If a signature covers HTTP body bytes, the verifier must use the exact specified bytes. Parsing and re-serializing can cause the signature to no longer match. If signing a canonicalized JSON form, choose a fully specified algorithm; merely "sorting keys" is not enough to handle numbers, escaping, and Unicode.

### 12.3. Decisions to bring into API design

Before publishing an endpoint, designers must lock down UTF-8 usage, BOM policy, strict parsing rules, per-field data types, and error reporting. Then test the real path using Vietnamese text, combining marks, and emoji.

A clear contract connects data representation with resources, HTTP methods, status codes, OpenAPI documentation, and testing. That is the basis for Java/Spring and clients in other technologies to exchange the same data without depending on default charsets or implicit parser behaviors.
