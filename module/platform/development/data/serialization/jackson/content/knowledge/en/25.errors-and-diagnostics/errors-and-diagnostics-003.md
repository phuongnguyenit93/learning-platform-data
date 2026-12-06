# Detecting Truncated Data or Unexpected Tokens

When reading JSON with Jackson, errors do not always stem from syntactically invalid data. Sometimes a request is cut off mid-stream due to a premature connection close; sometimes the JSON is complete, but code calls `nextToken()` at the wrong moment; and other times the syntax is valid, but the actual token does not match the type expected by a DTO or custom deserializer.

To diagnose accurately, distinguish three groups of situations:

- **Incomplete or truncated input:** the parser needs more bytes, but the source has ended, or the document is incomplete when EOF is reached.
- **Unexpected token:** the parser reads a valid token, but that token does not match the current processing state, such as code expecting `START_OBJECT` and receiving `START_ARRAY`.
- **Data mapping error:** the JSON is syntactically valid, but the value cannot be converted to the target Java type or violates the DTO structure.

Inspecting the exception type, parser location, current token, and property path will help determine whether the error lies in the data transport layer, JSON syntax, reading state, or Databind.

## 1. What are the boundaries of a complete JSON document?

A JSON document is typically a single root value: an object, array, or scalar. Example:

```json
{"id":"ORD-1001","total":125.50}
```

When the parser reads this document, the basic token flow is:

```text
START_OBJECT
  FIELD_NAME "id"
  VALUE_STRING "ORD-1001"
  FIELD_NAME "total"
  VALUE_NUMBER_FLOAT 125.50
END_OBJECT
```

The parser finishes the document when the root token closes and no more JSON content remains to be read. Trailing whitespace after the root value is allowed. However, if an object lacks `END_OBJECT`, an array lacks `END_ARRAY`, a string lacks a closing quote, or a number has an incomplete exponent, the input may be truncated or invalid.

Some examples:

| Input | Status |
| --- | --- |
| `{"id":"A"}` | Complete JSON object |
| `{"id":"A"` | Unclosed object; possibly truncated |
| `[1,2,3]` | Complete JSON array |
| `[1,2,` | Incomplete array |
| `{"name":"An}` | String missing closing quote in the right place |
| `1e` | Number with incomplete exponent |
| `{"id":}` | Invalid syntax: missing value after colon |

Do not conclude that every EOF error is a network error. Input can be truncated because the producer wrote incomplete data, a file was truncated, framing was wrong, or code read the wrong number of bytes.

## 2. EOF and JsonEOFException

With a blocking parser reading from an `InputStream`, if the source ends while the parser still needs more characters/bytes to finish a structure, Jackson typically throws a parse error describing an unexpected end-of-input. In certain situations, the specialized `JsonEOFException` is used to represent an EOF occurring while the parser is inside an incomplete structure.

Example of truncated input:

```java
String json = "{\"orderId\":\"ORD-1001\",\"items\":[1,2";

try (JsonParser parser = new JsonFactory().createParser(json)) {
    while (parser.nextToken() != null) {
        // Process token.
    }
}
```

The parser can read several initial tokens, but at the end of the source it is still inside an unclosed array and object. At that point, Jackson reports an error rather than treating the incomplete JSON as a valid document.

With `ObjectMapper.readValue()`, the error is typically wrapped within Jackson's exception hierarchy, such as `JsonParseException` or a corresponding `JsonProcessingException`. The message may indicate that the parser was expecting an additional brace, quote, or value.

### 2.1. Empty input differs from mid-stream truncated input

Empty input:

```text
<no JSON bytes>
```

There is no root token to map. When calling `ObjectMapper.readValue()` for a DTO type, Jackson usually reports an error indicating there is no content to map (for example, `MismatchedInputException`).

Mid-structure truncated input:

```json
{"id":"A"
```

The parser started a document but could not complete the structure. This is an EOF situation during parsing, typically resulting in a parse error about unexpected end-of-input.

Whitespace-only input also contains no JSON value. Therefore, distinguish an empty body, a whitespace-only body, and a document that started and was cut off.

## 3. Distinguishing NOT_AVAILABLE from EOF in a non-blocking parser

When using a non-blocking parser, `JsonToken.NOT_AVAILABLE` does not mean the JSON is truncated or syntactically invalid. It only means the parser has processed all currently available bytes and does not yet have enough data to form the next token.

For example, a JSON string split across multiple chunks:

```text
Chunk 1: {"message":"hel
Chunk 2: lo"}
```

After the first chunk, the parser may return `NOT_AVAILABLE` because the string is incomplete. Once the next chunk is fed, the parser resumes and emits the remaining tokens.

When the source truly ends, the application must call `feeder.endOfInput()`. Afterward:

- If the data formed a complete document, the parser can emit all remaining tokens and eventually return `null`.
- If a structure is still incomplete, the parser reports an EOF/parse error accordingly.

| Result | Meaning |
| --- | --- |
| Regular JSON token | Enough data was available to form a token |
| `JsonToken.NOT_AVAILABLE` | More input needed; the source may still continue |
| `null` after end of valid input | No more tokens; document was consumed to EOF |
| Parse exception after `endOfInput()` | Input ended while JSON structure was incomplete or syntax was invalid |

Do not treat `NOT_AVAILABLE` as a data error. Conversely, do not ignore a parse exception after the source has signaled EOF.

## 4. Identifying unexpected tokens

A parser may read completely valid JSON, yet the code expects a different token. Example:

```json
{"items":[{"id":"A"}]}
```

Code expects `items` to be an object, whereas it is actually an array. This is not a JSON syntax error; it is a mismatch between the data structure and the program's assumptions.

Example of checking tokens:

```java
JsonToken token = parser.nextToken();

if (token != JsonToken.START_OBJECT) {
    throw JsonMappingException.from(
            parser,
            "Root must be a JSON object, but received: " + token
    );
}
```

An error message that includes the actual token is more useful than a `NullPointerException` thrown later when code calls object-specific methods.

Common expected vs. actual pairs:

| Code expects | Actual token encountered | Problem |
| --- | --- | --- |
| `START_OBJECT` | `START_ARRAY` | Object replaced by array or wrong contract |
| `START_ARRAY` | `START_OBJECT` | Collection sent as an object |
| `FIELD_NAME` | `END_OBJECT` | Object has ended; no next field remains |
| `VALUE_STRING` | `VALUE_NUMBER_INT` | JSON type differs from expected type |
| `VALUE_NUMBER_INT` | `VALUE_STRING` | Client sent a number as a string |
| `END_ARRAY` | `END_OBJECT` | Wrong nesting state or structure assumption |

Before reading a value, check `parser.currentToken()` or the token just returned by `nextToken()`.

## 5. Checking token flow properly

In the Streaming API, `nextToken()` both advances the parser and returns the new token. One extra call can skip a token that needed to be processed.

Simple object example:

```java
JsonToken token = parser.nextToken();
if (token != JsonToken.START_OBJECT) {
    throw JsonMappingException.from(parser, "Expected START_OBJECT");
}

while ((token = parser.nextToken()) != JsonToken.END_OBJECT) {
    if (token == null) {
        throw JsonMappingException.from(parser, "Unexpected end of JSON object");
    }

    if (token != JsonToken.FIELD_NAME) {
        throw JsonMappingException.from(
                parser,
                "Expected FIELD_NAME but received " + token
        );
    }

    String fieldName = parser.currentName();
    JsonToken valueToken = parser.nextToken();
    if (valueToken == null) {
        throw JsonMappingException.from(
                parser,
                "Missing value for field " + fieldName
        );
    }

    // Process value according to fieldName and valueToken.
}
```

In a blocking parser, if EOF occurs while an object is unclosed, the parser usually throws a parse exception immediately in `nextToken()` instead of always returning `null`. Checking for `null` still helps express the termination condition, though it does not replace parse exception handling.

### 5.1. Do not call getText() before verifying the token

`getText()` returns the text of the current token. If the current token is `START_OBJECT` or `START_ARRAY`, the result is not the entire JSON subtree in the way code might expect. For numbers, strings, and field names, call the appropriate data-retrieval method.

Example:

```java
if (token == JsonToken.FIELD_NAME) {
    String name = parser.currentName();
} else if (token == JsonToken.VALUE_STRING) {
    String value = parser.getText();
} else if (token == JsonToken.VALUE_NUMBER_INT) {
    int value = parser.getIntValue();
} else if (token == JsonToken.VALUE_NUMBER_FLOAT) {
    BigDecimal value = parser.getDecimalValue();
} else if (token == JsonToken.VALUE_NULL) {
    // Handle null separately.
}
```

Handling code by token type catches errors right at the source rather than letting an implicit conversion produce unintended results.

## 6. JSON syntax errors vs. Databind mapping errors

Jackson has several exception groups. Distinguishing them helps find the exact layer causing the error:

| Exception | Layer | Example |
| --- | --- | --- |
| `JsonParseException` | Parser/syntax | Missing comma, unclosed quote, invalid token |
| `JsonEOFException` (when the parser uses the specialized type) | Parser/EOF | Source ended while string, object, or array was incomplete |
| `MismatchedInputException` | Databind/target type | JSON array read into a single DTO, or no content to map |
| `InvalidFormatException` | Databind/value conversion | Date or number string cannot be converted to target Java type |
| `UnrecognizedPropertyException` | Databind/property | JSON has a field not recognized by the DTO when strict unknown-property handling is enabled |
| `InvalidDefinitionException` | Configuration/type definition | No way to instantiate or handle the Java type under current configuration |

Invalid JSON syntax example:

```json
{"id":"A" "status":"PAID"}
```

A comma is missing between the two properties, so the parser cannot form a valid token for the next part.

Valid JSON with wrong target type example:

```json
{"items":[1,2,3]}
```

If the DTO declares `items` as a single object instead of a collection, the error happens at the Databind layer because the structure does not match the Java type.

Valid JSON with an unconvertible value example:

```json
{"createdAt":"not-a-date"}
```

If `createdAt` is an `Instant` and the date/time module/configuration cannot parse this string, the error is usually `InvalidFormatException` or a related mapping error, not a JSON syntax error.

## 7. Getting error locations with JsonLocation

When Jackson reports a parse or mapping error, location information identifies the input region where the error occurred. `JsonLocation` can provide:

- `getLineNr()`: line number, usually 1-based.
- `getColumnNr()`: column number.
- `getCharOffset()`: character offset if available.
- `getByteOffset()`: byte offset if available.
- Source information via source reference depending on version and configuration.

Example of catching the error:

```java
try {
    Order order = mapper.readValue(json, Order.class);
} catch (JsonProcessingException e) {
    JsonLocation location = e.getLocation();

    if (location != null) {
        System.err.printf(
                "JSON error at line %d, column %d, byte offset %d: %s%n",
                location.getLineNr(),
                location.getColumnNr(),
                location.getByteOffset(),
                e.getOriginalMessage()
        );
    } else {
        System.err.println("JSON error: " + e.getOriginalMessage());
    }
}
```

The byte offset may not hold a useful value in all cases, such as when the parser reads from a `Reader` or a source that does not provide byte offsets. In those cases, line/column or character offset may be more suitable.

Do not rely on exception message strings for programmatic parsing if exception types and the location API can be used instead. Message text can change across Jackson versions.

## 8. Inspecting property paths when errors occur in nested DTOs

Parse errors pinpoint syntax location, whereas Databind errors often require the property path as well. `JsonMappingException` stores the path of fields/indices traversed by Jackson.

DTO example:

```java
public class Order {
    private Customer customer;
}

public class Customer {
    private Address address;
}

public class Address {
    private int postalCode;
}
```

JSON:

```json
{
  "customer": {
    "address": {
      "postalCode": "not-a-number"
    }
  }
}
```

When converting `postalCode` to `int` fails, the exception can contain a path such as `Order["customer"] -> Customer["address"] -> Address["postalCode"]`.

You can retrieve the path:

```java
try {
    mapper.readValue(json, Order.class);
} catch (JsonMappingException e) {
    System.err.println(e.getPathReference());
    System.err.println(e.getOriginalMessage());
}
```

`getPathReference()` is useful for logging and diagnostics. For custom deserializers, create errors with `JsonMappingException.from(parser, message)` or the error-reporting APIs of `DeserializationContext` so Jackson can attach context/path as the exception bubbles through Databind.

## 9. Identifying truncated input at the data transport layer

Jackson sees only the bytes fed to the parser. If an HTTP request body is truncated by the network, a proxy, a client, or faulty stream-reading code, the parser usually only observes the symptom: unexpected EOF or incomplete JSON.

Common causes:

- The client closed the connection before sending the full request body.
- The server read the body once, and another filter/interceptor tried to read the same stream again.
- `Content-Length` or protocol framing does not match the actual data.
- Chunked transfer ended improperly or the stream was closed early.
- A JSON file was truncated during copying, uploading, or writing.
- Gzip decompression failed or the decompressed stream ended early.
- Code read only a partial buffer and mistook it for the entire content.
- A size limit at the gateway or application cut off the payload.

Therefore, when encountering EOF, inspect the transport layer as well:

1. Actual bytes received.
2. `Content-Length` or framing if provided by the protocol.
3. Connection status and reason the stream ended.
4. Decompression result if the request was compressed.
5. Producer code generating JSON and when output is closed.
6. Whether any component pre-read or consumed part of the stream.

Do not simply increase timeouts or parser limits if the real cause is the producer sending too few bytes.

## 10. Distinguishing truncated data from parser limits

Jackson can reject input for exceeding protective limits, such as excessive nesting depth, overly long strings, or overly long number tokens. This is different from unexpected EOF.

On versions supporting `StreamReadConstraints`, read limits can be configured:

```java
JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(
                StreamReadConstraints.builder()
                        .maxNestingDepth(100)
                        .maxStringLength(1_000_000)
                        .maxNumberLength(1_000)
                        .build()
        )
        .build();
```

If the input exceeds a limit, Jackson reports a constraint/read limit error. If the input is truncated, the parser reports EOF or a syntax error due to an incomplete structure. The two cases require different remedies:

- **Exceeded limit:** review size contracts, limit settings, and the possibility of abnormal payloads.
- **Truncated:** investigate the byte source, framing, and stream lifecycle.

Do not raise limits unconditionally just to make an error disappear. Limits are part of protecting resources against untrusted payloads.

## 11. Wrong tokens caused by out-of-sync reading code

Not every unexpected token is caused by the producer sending bad JSON. The parser code itself can shift out of sync.

Incorrect example:

```java
JsonToken token = parser.nextToken(); // START_OBJECT
token = parser.nextToken();           // FIELD_NAME
token = parser.nextToken();           // VALUE_STRING
token = parser.nextToken();           // Already moved to the next field/token

String value = parser.getText();      // No longer the initial value
```

Every call to `nextToken()` advances the parser. If code calls it an extra time to inspect something and forgets the token moved, it may read the next property by mistake.

Common state bugs:

- Calling `nextToken()` twice for a single value.
- Calling `skipChildren()` and still continuing as if the parser were on `START_OBJECT`/`START_ARRAY`.
- A helper method consumes the entire object, then the caller advances the token again and skips the following token.
- Sharing a single `currentField` variable across multiple nested objects.
- Confusing `FIELD_NAME` with the value token that follows it.
- Failing to distinguish `END_OBJECT`/`END_ARRAY` at different nesting levels.

Document the contract for every parser helper method: which token the parser is positioned on when entering, how far it consumes, and where the parser is positioned upon return. This reduces state bugs in streaming code.

## 12. Using the parsing context to see where the parser is

`parser.getParsingContext()` returns a `JsonStreamContext` describing the current context. It lets you observe whether the parser is in an object or array, the current field name, array index, and parent context.

Debugging example:

```java
while (parser.nextToken() != null) {
    JsonToken token = parser.currentToken();
    JsonStreamContext context = parser.getParsingContext();

    System.out.printf(
            "token=%s, object=%s, array=%s, field=%s, index=%d%n",
            token,
            context.inObject(),
            context.inArray(),
            context.getCurrentName(),
            context.getCurrentIndex()
    );
}
```

The context is especially helpful when the parser reports an unexpected token inside a deeply nested structure. It reveals the parsing position; the application must still manage its own business state.

Do not log the entire payload for debugging if the data contains personal information, tokens, payment info, or secrets. Token type, field path, line/column, and a request correlation ID are usually enough to isolate the issue.

## 13. Checking documents for trailing tokens after the root value

A standard JSON document has a single root value. A low-level parser can continue reading additional root values if the input contains them back-to-back, whereas an API usually expects exactly one document.

Example:

```text
{"id":"A"} {"id":"B"}
```

Each individual object is syntactically valid, but the overall string contains two root values. If the contract accepts only one JSON document, the second part is trailing data.

With Databind, you can enable:

```java
mapper.enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
```

This feature checks that no non-whitespace JSON tokens remain after the bound root value. With the Streaming API, you can check manually:

```java
try (JsonParser parser = factory.createParser(input)) {
    Order order = mapper.readValue(parser, Order.class);

    JsonToken trailing = parser.nextToken();
    if (trailing != null) {
        throw JsonMappingException.from(
                parser,
                "Trailing token found after JSON root value: " + trailing
        );
    }
}
```

Distinguish trailing tokens from trailing whitespace after the document. The parser automatically skips valid whitespace, so `nextToken()` returns `null` if no JSON tokens remain.

If the protocol allows multiple consecutive JSON records, do not blindly enable single-root-document enforcement. Use explicit framing such as NDJSON or length-prefixing and process each record according to the contract.

## 14. Enabling duplicate field detection when needed

An object may contain the same property name multiple times:

```json
{
  "role": "user",
  "role": "admin"
}
```

This is not necessarily a syntax error across all parsers, yet it can produce differing results across consumers. If the application needs to detect duplicate fields, enable strict duplicate detection on the factory/parser:

```java
JsonFactory factory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();
```

The parser then checks for duplicate field names within the same object and reports an error instead of silently continuing. The checking overhead may increase, so enable it based on security and data contract requirements.

Duplicate fields differ from unexpected tokens and truncated input. This is an additional structural validation rule.

## 15. Handling exceptions at the right layer

Do not catch every exception and return a generic "Invalid JSON" message. That discards information needed to distinguish client errors, producer errors, configuration errors, and code bugs.

One way to classify at the application layer:

```java
try {
    Order order = mapper.readValue(input, Order.class);
    process(order);
} catch (JsonParseException e) {
    // JSON syntax/EOF problem.
    reportInvalidJson(e.getOriginalMessage(), e.getLocation());
} catch (JsonMappingException e) {
    // Valid JSON, but could not map to model/configuration.
    reportMappingProblem(e.getPathReference(), e.getOriginalMessage());
} catch (IOException e) {
    // Source read failure or other I/O error.
    reportInputFailure(e);
}
```

Catch order matters because specialized exceptions may inherit from broader types. `JsonParseException` and `JsonMappingException` both belong to the JSON processing exception hierarchy; catch them before `IOException` if you want separate classification.

In HTTP APIs, request parse/mapping errors can be mapped to an appropriate client response, but stack traces or internal details should not be returned. I/O errors caused by dropped connections also do not necessarily warrant sending a JSON error response if the client has already closed the socket.

## 16. Should parsing continue after an error?

For a single JSON document, after the parser hits a serious syntax error or an EOF inside a structure, you usually should not try to continue from the next token. The parser may no longer be in a reliable state to determine the next value's boundaries.

If the protocol transmits multiple records, isolate each record with framing:

- **NDJSON:** each line is a separate JSON document per NDJSON rules.
- **Length-prefix:** a header specifies the exact byte length of one JSON payload.
- **Message frame:** each message from a broker/socket is an independent JSON unit.

When one record fails, handle/skip that record per policy and create a fresh parser for the next record. Do not arbitrarily scan bytes looking for the next `{` inside a broken JSON document; braces can appear inside strings or nested data, making recovery unreliable.

With a non-blocking parser, `NOT_AVAILABLE` is a state waiting for more input so the parser can continue. However, a parse exception after EOF is confirmed or due to invalid syntax is a failure for that document/frame; terminate and release the corresponding parser.

## 17. Step-by-step diagnostic workflow

When encountering a JSON read error, follow this sequence:

1. **Identify the exception type.** `JsonParseException` usually indicates syntax/tokens; `MismatchedInputException` or `InvalidFormatException` usually belongs to Databind; I/O errors may come from the source.
2. **Read the location.** Note line, column, and byte/character offset if available.
3. **Check parser state.** Identify current token, field name, and parsing context.
4. **Inspect actual input.** Compare bytes received, framing, EOF, and producer-generated payload.
5. **Distinguish EOF from NOT_AVAILABLE.** A non-blocking parser lacking enough bytes yet does not mean the document is corrupt.
6. **Check target type.** Is the JSON syntactically valid, yet does the object/array/scalar not match the DTO's expected type?
7. **Check token-reading code.** Look for extra `nextToken()`, `skipChildren()`, or helper calls that put the parser out of sync.
8. **Check read limits and features.** Distinguish constraint violations, duplicate fields, and trailing tokens from truncation errors.
9. **Create a small reproducer test.** Use the exact failing input and the exact production `JsonFactory`/`ObjectMapper`.
10. **Decide recovery policy.** Reject the document, request a resend, or skip the faulty record per protocol framing.

## 18. Diagnostic logging example without leaking payloads

A helper can record the error type and location without logging the entire JSON:

```java
static void logJsonFailure(JsonProcessingException exception, String requestId) {
    JsonLocation location = exception.getLocation();

    if (location == null) {
        logger.warn(
                "JSON processing failed; requestId={}, type={}, message={}",
                requestId,
                exception.getClass().getSimpleName(),
                exception.getOriginalMessage()
        );
        return;
    }

    logger.warn(
            "JSON processing failed; requestId={}, type={}, line={}, column={}, byteOffset={}, message={}",
            requestId,
            exception.getClass().getSimpleName(),
            location.getLineNr(),
            location.getColumnNr(),
            location.getByteOffset(),
            exception.getOriginalMessage()
    );
}
```

If it is a `JsonMappingException`, you can also log `getPathReference()` to pinpoint the property. Filter or sanitize the message if it might contain sensitive input data. Do not log raw bodies, access tokens, passwords, or document contents solely for parser diagnostics.

## 19. Quick distinction table

| Symptom | Likely error category | What to check |
| --- | --- | --- |
| `Unexpected end-of-input` when object/array/string is unclosed | Truncated input or incomplete JSON generated by producer | EOF, byte count, framing, and stream lifecycle |
| `NOT_AVAILABLE` from non-blocking parser | Not enough chunks received yet | Wait for more bytes; signal EOF only when source truly ends |
| Expected `START_OBJECT` but received `START_ARRAY` | Valid token but wrong expected shape | JSON contract and code state |
| Expected `FIELD_NAME` but received closing token | Current object ended or parser called out of sync | Token flow and nesting level |
| `InvalidFormatException` | Value cannot convert to Java type | JSON type, format, coercion, and DTO |
| `UnrecognizedPropertyException` | Field not recognized by DTO | Field name, version contract, and unknown-property policy |
| Nesting/string/number constraint error | Input exceeded protective limit | Payload size and `StreamReadConstraints` |
| Remaining tokens after root | Multiple root values or trailing data | Framing, `FAIL_ON_TRAILING_TOKENS` |
| Duplicate field detection failure | Property name appears multiple times | Producer and duplicate detection policy |

## 20. Takeaways

- EOF on incomplete JSON differs from empty input and differs from `JsonToken.NOT_AVAILABLE` in a non-blocking parser.
- `NOT_AVAILABLE` means more input is needed; after `endOfInput()`, an incomplete structure becomes an EOF/parse error.
- Tokens can be syntactically valid yet wrong for the state the code expects; check `JsonToken` before reading values.
- `nextToken()` advances the parser; extra calls or misusing `skipChildren()` can skip tokens.
- `JsonParseException` usually indicates syntax/parser errors; `MismatchedInputException`, `InvalidFormatException`, and `UnrecognizedPropertyException` usually indicate Databind errors.
- Use `JsonLocation` to get line, column, and offset; use `JsonMappingException.getPathReference()` to inspect the property path.
- When EOF appears, check the transport/framing layer too, not just Jackson.
- Distinguish `StreamReadConstraints` violations from truncated input.
- `FAIL_ON_TRAILING_TOKENS` helps reject trailing tokens after the root value; strict duplicate detection helps catch repeated field names.
- Do not attempt arbitrary recovery after a syntax error within a single document; use separate framing if you need to process multiple independent records.
- Log exception type, location, and path; avoid recording full sensitive payloads.

When diagnosing JSON errors, determine whether the parser is missing data, receiving a token different from code assumptions, or reading valid JSON that cannot map to Java types. Classifying the error layer accurately finds the root cause faster and avoids misguided fixes like loosening parser settings or silently ignoring invalid data.
