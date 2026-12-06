# Skipping Unneeded Branches with skipChildren

When reading JSON with the Jackson Streaming API, `JsonParser` moves sequentially through each token. Some documents contain very large data branches while the application only needs a few fields. For example, a service may only need `id` and `status`, while the JSON also includes `debug`, `history`, `attachments`, or a deeply nested `metadata` object.

If an object or array branch is not needed, we can call **`JsonParser.skipChildren()`** to skip all content inside that branch. The parser advances to the matching closing token of that object or array, and the application then continues reading the next field.

`skipChildren()` is a key operation when streaming JSON: it avoids allocating `JsonNode`, `Map`, `List`, or POJOs for unused data. As a result, the application can keep memory usage lower than reading the entire document into a tree and discarding unneeded branches afterward.

## 1. Parser Position in the Token Stream

Jackson Core breaks JSON down into a token sequence. Given the JSON:

```json
{
  "id": 42,
  "debug": {
    "trace": {
      "steps": ["validate", "load", "calculate"]
    },
    "details": [1, 2, 3]
  },
  "status": "READY"
}
```

The parser sequentially sees tokens like:

```text
START_OBJECT
FIELD_NAME: id
VALUE_NUMBER_INT: 42
FIELD_NAME: debug
START_OBJECT
  FIELD_NAME: trace
  START_OBJECT
    FIELD_NAME: steps
    START_ARRAY
      VALUE_STRING: validate
      VALUE_STRING: load
      VALUE_STRING: calculate
    END_ARRAY
  END_OBJECT
  FIELD_NAME: details
  START_ARRAY
    VALUE_NUMBER_INT: 1
    VALUE_NUMBER_INT: 2
    VALUE_NUMBER_INT: 3
  END_ARRAY
END_OBJECT
FIELD_NAME: status
VALUE_STRING: READY
END_OBJECT
```

If the application does not need `debug`, it does not have to write loops to read `trace`, `steps`, `details`, and every element. When the parser is standing on the `START_OBJECT` token of `debug`'s value, calling `skipChildren()` moves the parser to the `END_OBJECT` matching `debug`. The next `nextToken()` call advances to `FIELD_NAME: status`.

## 2. How Does `skipChildren()` Work?

The API signature is:

```java
JsonParser skipChildren() throws IOException;
```

The method inspects the current token:

- If the current token is `START_OBJECT`, the parser reads forward until the matching `END_OBJECT`, including any nested objects/arrays inside.
- If the current token is `START_ARRAY`, the parser reads forward until the matching `END_ARRAY`.
- If the current token is a scalar such as string, number, boolean, or null, there are no child tokens to skip, so the method does nothing.
- If the current token is not an object/array start token, the method does not automatically seek the next value either.

After skipping an object or array successfully, **the current token is the matching closing token** (`END_OBJECT` or `END_ARRAY`). The parser remains open and can continue reading.

```mermaid
flowchart TD
    A[Parser is at START_OBJECT or START_ARRAY] --> B[Call skipChildren]
    B --> C[Parser reads past all child tokens, including nested branches]
    C --> D[Parser stops at matching END_OBJECT or END_ARRAY]
    D --> E[Call nextToken]
    E --> F[Read next field or element]
```

`skipChildren()` skips only the content of the current structure. It does not close the parser, skip the entire document, or automatically seek to a named field.

## 3. Basic Example: Skipping a Nested Object

Suppose the application only needs to read `id` and `status`, while `debug` can be very large.

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;

import java.io.IOException;

public class SkipChildrenExample {
    public static void main(String[] args) throws IOException {
        String json = """
                {
                  "id": 42,
                  "debug": {
                    "trace": {
                      "steps": ["validate", "load", "calculate"]
                    },
                    "details": [1, 2, 3]
                  },
                  "status": "READY"
                }
                """;

        JsonFactory factory = new JsonFactory();
        try (JsonParser parser = factory.createParser(json)) {
            if (parser.nextToken() != JsonToken.START_OBJECT) {
                throw new IOException("Expected a JSON object");
            }

            Long id = null;
            String status = null;

            JsonToken token;
            while ((token = parser.nextToken()) != JsonToken.END_OBJECT) {
                if (token == null) {
                    throw new IOException("Unexpected end of JSON object");
                }
                if (token != JsonToken.FIELD_NAME) {
                    throw new IOException("Expected a field name");
                }

                String fieldName = parser.currentName();
                JsonToken valueToken = parser.nextToken();
                if (valueToken == null) {
                    throw new IOException("Missing value for " + fieldName);
                }

                switch (fieldName) {
                    case "id":
                        if (valueToken == JsonToken.VALUE_NUMBER_INT) {
                            id = parser.getLongValue();
                        } else {
                            parser.skipChildren();
                        }
                        break;
                    case "status":
                        if (valueToken == JsonToken.VALUE_STRING) {
                            status = parser.getText();
                        } else {
                            parser.skipChildren();
                        }
                        break;
                    default:
                        // Includes debug and any unneeded fields.
                        parser.skipChildren();
                        break;
                }
            }

            System.out.println("id=" + id);
            System.out.println("status=" + status);
        }
    }
}
```

When the parser reaches the `debug` field, the `nextToken()` call places the parser on `START_OBJECT` of its value. `skipChildren()` skips `trace`, `steps`, `details`, and all nested tokens, stopping at `debug`'s `END_OBJECT`. The loop continues with `nextToken()` and reads `status`.

In the example, `skipChildren()` is also called if `id` or `status` has an unexpected token type. For scalars, the call is a no-op; for mistyped objects/arrays, it skips that structure so the parser remains positioned properly for the loop to continue. Applications can choose to throw an error immediately instead of skipping if the contract requires strict field types.

## 4. `skipChildren()` Must Be Called at the Right Position

A common mistake is calling `skipChildren()` while the parser is still on `FIELD_NAME`, instead of on the value's start token.

Example of the right sequence:

```java
JsonToken token = parser.nextToken(); // FIELD_NAME: metadata
String fieldName = parser.currentName();

JsonToken valueToken = parser.nextToken(); // START_OBJECT
if ("metadata".equals(fieldName)) {
    parser.skipChildren();
}
```

The token sequence is:

1. `nextToken()` moves the parser to `FIELD_NAME`.
2. `currentName()` retrieves the field name.
3. `nextToken()` moves the parser to the value's token.
4. If the value is an unneeded object/array, call `skipChildren()`.

If `skipChildren()` is called immediately while the parser is on `FIELD_NAME`, the method does not skip the following value because `FIELD_NAME` is neither `START_OBJECT` nor `START_ARRAY`. The subsequent loop may then misread child tokens as standalone fields, breaking traversal logic.

## 5. Skipping a Large Array

`skipChildren()` works the same way for objects and arrays. For example, a response contains a huge history list, but the application only needs `summary`:

```json
{
  "summary": "processed",
  "history": [
    {"time": "2026-11-10T10:00:00Z", "action": "CREATED"},
    {"time": "2026-11-11T10:00:00Z", "action": "UPDATED"},
    {"time": "2026-11-12T10:00:00Z", "action": "APPROVED"}
  ]
}
```

When the parser is at `START_ARRAY` of `history`, simply call:

```java
if ("history".equals(fieldName)) {
    parser.skipChildren();
}
```

Jackson walks past every object in the array and stops at the matching `END_ARRAY`. There is no need to allocate each `HistoryEntry`, `List<HistoryEntry>`, or `JsonNode` for this branch.

This is especially helpful for payloads containing Base64-encoded images, event histories, log lists, deeply nested metadata, or extensions not used by the current service.

## 6. Skipping Unknown Fields in an Object

When reading data from an extensible API, an object may contain new fields that the current application does not support yet. In a streaming loop, the `default` branch can skip all unneeded fields:

```java
switch (fieldName) {
    case "id":
        id = parser.getLongValue();
        break;
    case "name":
        name = parser.getValueAsString();
        break;
    default:
        parser.skipChildren();
        break;
}
```

For scalar fields, `skipChildren()` does nothing; the parser is already on the value token and the next loop iteration advances onward. For object or array fields, the entire branch is consumed. Thus, the same handler skips both scalars and nested structures.

However, skipping unknown fields is a data-contract decision. If the API must detect clients sending misspelled field names or incompatible schema versions, raise an error instead of silently skipping. `skipChildren()` is a parser movement mechanism; it does not decide the application's compatibility policy.

## 7. Reading Only Selected Branches While Keeping What Is Needed

A document can contain multiple branches where only one branch needs to be converted into a POJO. We can use streaming to locate the right field and hand that value over to databinding.

JSON example:

```json
{
  "requestId": "req-100",
  "debug": {"trace": [1, 2, 3]},
  "payload": {
    "userId": 42,
    "displayName": "An"
  },
  "attachments": ["large-1", "large-2"]
}
```

If only `payload` is needed, you can skip `debug` and `attachments`, then read `payload` into a DTO:

```java
public class UserPayload {
    private long userId;
    private String displayName;

    public long getUserId() {
        return userId;
    }

    public void setUserId(long userId) {
        this.userId = userId;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

```java
ObjectMapper mapper = new ObjectMapper();
try (JsonParser parser = mapper.getFactory().createParser(json)) {
    if (parser.nextToken() != JsonToken.START_OBJECT) {
        throw new IOException("Expected an object");
    }

    UserPayload payload = null;
    JsonToken token;
    while ((token = parser.nextToken()) != JsonToken.END_OBJECT) {
        if (token == null) {
            throw new IOException("Unexpected end of input");
        }
        if (token != JsonToken.FIELD_NAME) {
            throw new IOException("Expected a field name");
        }

        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();
        if (valueToken == null) {
            throw new IOException("Missing value for " + fieldName);
        }

        if ("payload".equals(fieldName)) {
            if (valueToken != JsonToken.START_OBJECT) {
                throw new IOException("payload must be an object");
            }
            payload = mapper.readValue(parser, UserPayload.class);
        } else {
            parser.skipChildren();
        }
    }

    if (payload == null) {
        throw new IOException("Missing payload");
    }
}
```

`mapper.readValue(parser, UserPayload.class)` uses the parser positioned on `payload`'s `START_OBJECT` to read exactly one value into the DTO. After databinding finishes reading that object, the parser sits at the value's closing position; the outer loop can continue with `nextToken()`. Other branches are consumed via `skipChildren()`.

This combines the Streaming API with Data Binding: streaming selects what to read, databinding builds the Java type for that part. If `payload` can be an array or generic type, supply an appropriate `JavaType` or `TypeReference` instead of just `Class`.

## 8. Skipping Multi-Level Nested Branches

There is no need to call `skipChildren()` recursively for each child level. A single call on the starting token of the outermost branch traverses the entire child structure.

Example:

```json
{
  "payload": {
    "metadata": {
      "source": {
        "system": "legacy",
        "attributes": [
          {"name": "a", "value": 1},
          {"name": "b", "value": 2}
        ]
      }
    }
  },
  "status": "OK"
}
```

If the parser is at `payload`'s `START_OBJECT` and the entire branch is unneeded, one call to `skipChildren()` takes the parser to `payload`'s `END_OBJECT`, without stopping at `metadata` or the first `source` object.

Similarly, if the parser is at `START_ARRAY` of an array containing nested objects, it skips up to the `END_ARRAY` matching that array. Jackson tracks nesting depth based on token structure.

## 9. Skipping a Branch Does Not Mean Skipping Data Reads

`skipChildren()` avoids constructing objects for an unused branch, yet the parser must still consume input to find the matching closing token.

That means:

- Data still has to be read from the `InputStream`/`Reader` source.
- The parser still has to recognize JSON syntax and step through child tokens.
- For compressed input, bytes still must be decompressed as the parser crosses the branch.
- A syntax error inside a skipped branch can still cause parsing to fail.
- Content is not mapped to POJOs or node trees, which typically reduces object allocations and memory usage.

Therefore, `skipChildren()` is not an O(1) byte-range seek operation, nor a way to eliminate I/O cost completely. Its main benefit is avoiding building in-memory data structures for branches that do not need processing.

## 10. Comparing skipChildren with Tree Model and Data Binding

Suppose JSON has a very large `audit` object, while the application only needs `id` and `status`.

| Approach | What Happens to `audit` Branch | Characteristics |
|---|---|---|
| `readTree()` whole document | Builds nodes for all of `audit` | Easy flexible access, but memory scales with tree size. |
| `readValue()` into DTO with `audit` field | Jackson creates corresponding objects/collections if DTO declares that field | Convenient when the schema is fully modeled. |
| Streaming + `skipChildren()` | Parser walks tokens without creating objects/nodes for `audit` | Suited when only part of the document is needed and allocation control matters. |
| Streaming + `readValue(parser, Type.class)` | Only the selected branch is databound to Java types; others can be skipped | Combines selective reading with typed DTOs. |

If the entire JSON is small and the schema is stable, direct Data Binding is usually simplest. If you need to modify or flexibly access many branches, Tree Model is easier. If the document is large and only part of it is needed, the Streaming API with `skipChildren()` generally saves memory.

## 11. Common Mistakes When Using `skipChildren()`

### 11.1. Calling Before Reading the Value Token

The parser is on `FIELD_NAME`, so `skipChildren()` does not skip the field's object/array. You must call `nextToken()` to reach the value first.

### 11.2. Calling `nextToken()` One Extra Time After Skipping Without Knowing Position

After `skipChildren()`, the parser is already at `END_OBJECT` or `END_ARRAY` of the skipped branch. The outer loop usually calls `nextToken()` to advance to the next field. Calling it extra times manually can drop the next field.

### 11.3. Assuming skipChildren Skips Scalars the Same Way

Scalars have no children. `skipChildren()` is a no-op if the current token is not `START_OBJECT` or `START_ARRAY`. The loop still needs to call `nextToken()` in the next step.

### 11.4. Using skipChildren to Hide Syntax Errors

Skipped branches must still be valid JSON structurally. If an object misses a `}` or a string has an invalid escape, the parser can still throw `JsonParseException` while traversing the branch.

### 11.5. Skipping Required Fields Without Checking

Successful skipping does not mean the document satisfies business contracts. If `id`, `payload`, or `status` is required, verify they were read before returning results.

### 11.6. Not Handling Unexpected EOF

In a token loop, `nextToken()` can return `null` if input ends before the expected closing token. Detect this case instead of proceeding as if the object/array finished normally.

## 12. Handling a Root Array and Skipping Individual Elements

A document can start with an array instead of an object. If the application only needs to process certain elements based on simple structure, it can iterate element by element and skip unneeded ones.

For example, an array contains objects, and the application only needs elements with a matching `type`. One implementation reads each object into a tree/DTO when needed; for unneeded elements, the parser must know the current token is at `START_OBJECT` to skip the entire element. Skeleton structure:

```java
if (parser.nextToken() != JsonToken.START_ARRAY) {
    throw new IOException("Expected a JSON array");
}

JsonToken token;
while ((token = parser.nextToken()) != JsonToken.END_ARRAY) {
    if (token == null) {
        throw new IOException("Unexpected end of array");
    }

    if (token == JsonToken.START_OBJECT) {
        // Read discriminator or decide whether to process the element.
        // If the element is not needed, call parser.skipChildren().
    } else {
        parser.skipChildren();
    }
}
```

If you need to inspect a field inside an object before deciding to discard the rest, you must write a loop for the child object and maintain proper token state. You cannot rewind a parser after passing tokens. When a discriminator appears near the end of an object, you may need to buffer partial data, use Tree Model per element, or design the schema so the discriminator appears early.

## 13. Resource Limits and Untrusted Data

Do not treat `skipChildren()` as complete protection against malicious or oversized JSON. Even without allocating nodes for skipped branches, the parser still reads through all content. An array with millions of scalar elements or a huge string still consumes I/O, CPU time, and can hit parser limits.

For external data, consider:

- Limiting request size at the HTTP server or ingestion layer.
- Limiting nesting depth and string/number lengths via `StreamReadConstraints` in supported Jackson versions.
- Timeouts and read rate limits when processing streams.
- Validating that required fields are present and properly typed.
- Avoiding logging entire sensitive payloads on error.

`skipChildren()` skips branches from a data-mapping perspective; it does not bypass structural constraints or input-reading costs.

## 14. When Should You Use `skipChildren()`?

| Scenario | Should Use? | Reason |
|---|---|---|
| JSON has a large metadata object but only a few top-level fields are needed | Yes | Avoids creating objects/nodes for metadata. |
| API adds nested fields that current client does not use yet | Yes, if contract permits ignoring | Keeps parser synchronized to read the next field. |
| Need to process one specific payload and skip attachments | Yes | Databinds only the necessary branch. |
| Small JSON, stable schema, and entire object is needed | Usually unnecessary | `readValue()` is simpler. |
| Need to search/edit arbitrary fields across the whole document | Tree Model may fit better | Trees provide easy random access and transformation. |
| Need to skip massive data from potentially unbounded sources | Needs additional controls | Skipping still reads every token and consumes resources. |
| Want to bypass syntax errors in unused branches | No | Parser must still parse JSON structure. |

`JsonParser.skipChildren()` is a small but important tool in streaming JSON processing. Call it when the parser is on the `START_OBJECT` or `START_ARRAY` token of an unneeded value. The parser walks through the entire nested branch and stops at its matching closing token; the next `nextToken()` call continues at the sibling. This avoids allocating POJOs or nodes for extra data, reduces memory pressure, and preserves sequential reading. Remember that data is still read and syntax-checked, so skipping does not replace resource limits, contract validation, or input error handling.
