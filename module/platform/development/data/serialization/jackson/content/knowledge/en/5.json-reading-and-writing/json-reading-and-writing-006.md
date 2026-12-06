# Distinguishing Empty JSON Documents, `null` Values, and Missing Input

## 1. Why distinguish the three states?

When an application receives JSON data, there are cases that look similar at first glance—like "no data": the request sends no body, the body has zero length, the body contains only whitespace, or the body contains the JSON `null` value. However, these are different states at different layers of the program.

In Jackson, this distinction is especially important when using `ObjectMapper.readTree(...)` to read JSON into a `JsonNode`. If you collapse every case into a single Java `null`, the program might ignore a missing request, mistake an empty JSON document for a JSON `null` value, or lose the meaning of a property explicitly sent with the value `null`.

Three concepts need to be separated:

1. **Missing input:** the application layer did not receive any data to parse, such as a request with no body or an unprovided input variable. This is a communication or program state, not a value in JSON syntax.
2. **Empty JSON document:** an input string exists, but it contains no JSON tokens. The string may have zero length or consist solely of valid JSON whitespace.
3. **JSON `null` value:** the document's content is the `null` token. This is a valid JSON value, and Jackson represents it as `NullNode`.

Beyond those three states, there are other easily confused cases such as an empty object `{}`, empty array `[]`, empty string `""`, a property absent from an object, and malformed JSON documents. These must be identified separately.

## 2. Looking from JSON syntax

A JSON text must contain a JSON value. That value can be an object, array, string, number, boolean, or `null`. Whitespace may appear before or after the value, but whitespace by itself does not form a value.

| Input content | Is it a JSON text containing a value? | Root value |
|---|---|---|
| Zero-length string: `` | No | No root value |
| Only spaces or line breaks | No | No root value |
| `null` | Yes | `null` value |
| `{}` | Yes | Empty object |
| `[]` | Yes | Empty array |
| `""` | Yes | Empty string |
| `0` | Yes | Number equal to 0 |
| `false` | Yes | Boolean false |
| `{` | No | Invalid document, missing the rest |

The key point to remember is that **textually empty is not synonymous with an empty JSON value**. An empty object and an empty array are still complete values. Conversely, a document with no tokens has not provided a value for Jackson to construct a root node.

JSON also allows scalar values at the root level. Therefore, `null`, `"hello"`, `42`, and `true` can all be the entire content of a JSON document; the root is not required to be an object.

## 3. How does Jackson represent these states?

With the Tree Model, `ObjectMapper.readTree(...)` returns the root node of the document. The important behavior to remember in Jackson Databind is:

- If the parser finds no JSON content at all, such as empty or whitespace-only input, `readTree(...)` returns Java `null` because there is no root node.
- If the content is the JSON `null` token, `readTree(...)` returns a `NullNode` object.
- If the content is `{}`, Jackson returns an `ObjectNode` with no properties.
- If the content is `[]`, Jackson returns an `ArrayNode` with no elements.
- If the content is `""`, Jackson returns a `TextNode` containing a zero-length string.
- If the content is syntactically invalid JSON, Jackson throws an exception in the `JsonProcessingException` hierarchy rather than treating malformed data as an empty document.

The following table summarizes typical results:

| Input | Result from `readTree` | How to detect |
|---|---|---|
| `""` in the sense of a Java string with no characters | Java `null` | `root == null` |
| `"  \n\t"` | Java `null` | `root == null` |
| `"null"` | `NullNode` | `root.isNull()` |
| `"{}"` | `ObjectNode` | `root.isObject()` and `root.size() == 0` |
| `"[]"` | `ArrayNode` | `root.isArray()` and `root.size() == 0` |
| `"\"\""` | `TextNode` | `root.isTextual()` and `root.asText().isEmpty()` |
| `"{"` | Parse exception | Catch `JsonProcessingException` |

In the table, Java strings are written in escaped form to clearly distinguish the Java string from the JSON content it holds. For example, the Java string `"null"` contains four characters `n`, `u`, `l`, `l`, which is a document with the JSON null value. The Java string `""` contains no characters, meaning there is no JSON document.

### Java `null` and `NullNode` are not the same

This is the most important difference when reading JSON into a tree:

```java
JsonNode absentRoot = mapper.readTree("");
JsonNode nullRoot = mapper.readTree("null");

System.out.println(absentRoot == null); // true
System.out.println(nullRoot == null);   // false
System.out.println(nullRoot.isNull());  // true
```

`absentRoot` does not reference any node. `nullRoot` is a concrete node object representing the JSON null value. Therefore, the conditions `root == null` and `root.isNull()` answer two different questions.

You should not call `root.isNull()` before checking `root != null`, because if the document has no root node, the `root` variable is a Java null reference and the method call will cause a `NullPointerException`.

## 4. Which layer does missing input belong to?

Jackson parses the content supplied to the parser. Whether a data source supplied content at all must usually be determined beforehand, at the calling function layer, file-reading layer, or HTTP communication layer.

For example, an API may distinguish:

- Request sends no body: the HTTP layer or framework represents the body as absent.
- Request sends a zero-length body: a body exists, but has no content bytes.
- Request sends a body containing `null`: JSON content exists and the root value is null.
- Request sends a body containing `{}`: JSON content exists and the root value is an empty object.

You should not automatically assume every framework maps these situations to the same Java type. Depending on the API, an absent body may be represented by `null`, `Optional.empty()`, a dedicated status, or a request object with no entity. Check the contract of the receiving layer to determine the actual state.

When writing a function that accepts a string, a `null` `String` reference is also unprovided input at the Java layer. It differs from a string containing the four characters `null`. You should check the reference before calling Jackson and clearly decide how the application handles that state.

For example, if an endpoint requires a mandatory body, a request without a body may need to be rejected at the API layer. If the body is optional, the application can skip the parsing step and keep the "not provided" state. Jackson does not decide that business rule on its own.

## 5. Writing a clear input classification function

A safe approach is to represent the parse result with a dedicated state, instead of returning only `JsonNode` and forcing the caller to guess the meaning of `null`.

The example below uses Java 17. The `classifyInput` function distinguishes unprovided input, empty document, JSON null, and a normal JSON value:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

enum InputKind {
    MISSING_INPUT,
    EMPTY_DOCUMENT,
    JSON_NULL,
    JSON_VALUE
}

record ParseOutcome(InputKind kind, JsonNode root) {
}

public class JsonInputClassifier {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static ParseOutcome classifyInput(String input)
            throws JsonProcessingException {

        // null here is a Java reference, meaning the caller did not provide a string.
        if (input == null) {
            return new ParseOutcome(InputKind.MISSING_INPUT, null);
        }

        // There are no JSON tokens if the string is empty or contains only JSON whitespace.
        if (containsOnlyJsonWhitespace(input)) {
            return new ParseOutcome(InputKind.EMPTY_DOCUMENT, null);
        }

        JsonNode root = MAPPER.readTree(input);

        // Keep this check to make readTree's contract explicit when there is no root.
        if (root == null) {
            return new ParseOutcome(InputKind.EMPTY_DOCUMENT, null);
        }

        if (root.isNull()) {
            return new ParseOutcome(InputKind.JSON_NULL, root);
        }

        return new ParseOutcome(InputKind.JSON_VALUE, root);
    }

    private static boolean containsOnlyJsonWhitespace(String input) {
        for (int i = 0; i < input.length(); i++) {
            char c = input.charAt(i);
            if (c != ' ' && c != '\t' && c != '\n' && c != '\r') {
                return false;
            }
        }
        return true;
    }

    public static void main(String[] args) throws Exception {
        String[] samples = {
                null,
                "",
                "  \n\t",
                "null",
                "{}",
                "[]",
                "\"\"",
                "false"
        };

        for (String sample : samples) {
            ParseOutcome outcome = classifyInput(sample);
            System.out.printf(
                    "input=%s -> kind=%s, root=%s%n",
                    sample,
                    outcome.kind(),
                    outcome.root()
            );
        }
    }
}
```

`containsOnlyJsonWhitespace` checks the exact four whitespace characters allowed by JSON syntax: space, tab, line feed, and carriage return. This check keeps the example faithful to JSON syntax. If `String.isBlank()` were used, Java also recognizes certain Unicode characters as whitespace; some of those are not valid whitespace in JSON and should be left for the parser to reject.

In `ParseOutcome`, the `root` field can be Java null in two states: `MISSING_INPUT` and `EMPTY_DOCUMENT`. The `kind` field preserves the information to distinguish the two causes. For `JSON_NULL`, `root` is a `NullNode`; for `JSON_VALUE`, `root` is the node corresponding to the parsed JSON value.

If the string is non-empty yet syntactically invalid, `MAPPER.readTree(input)` throws `JsonProcessingException`. The function does not catch and convert the exception into `EMPTY_DOCUMENT`, because doing so would hide corrupted data. The caller can catch the exception to log it, return an invalid-input error, or apply an application-appropriate policy.

## 6. Distinguishing a missing property from a property with value `null`

Once you have an `ObjectNode`, a similar issue appears at the property level. For example:

```json
{
  "name": "Lan",
  "middleName": null
}
```

In the object above, the `middleName` property exists and has the JSON null value. The `phone` property does not appear. These two states differ even though without careful checking, a program might accidentally handle them identically.

Jackson provides several APIs to tell them apart:

| API | Property does not exist | Property exists with JSON `null` | Property has a value |
|---|---|---|---|
| `get("field")` | Returns Java `null` | Returns `NullNode` | Returns the corresponding node |
| `path("field")` | Returns `MissingNode` | Returns `NullNode` | Returns the corresponding node |
| `has("field")` | `false` | `true` | `true` |
| `hasNonNull("field")` | `false` | `false` | `true` |

Example:

```java
JsonNode user = MAPPER.readTree("""
        {
          "name": "Lan",
          "middleName": null
        }
        """);

JsonNode missingByGet = user.get("phone");
JsonNode missingByPath = user.path("phone");
JsonNode explicitNull = user.get("middleName");

System.out.println(missingByGet == null);          // true
System.out.println(missingByPath.isMissingNode()); // true
System.out.println(explicitNull.isNull());         // true
System.out.println(user.has("middleName"));       // true
System.out.println(user.hasNonNull("middleName"));// false
```

`MissingNode` is a special node used by the tree API as a marker for a nonexistent path. It is not the `null` token in JSON. `NullNode` is the node representing a JSON null value.

This distinction matters when updating data. In a profile update API, for instance:

- Omitting `middleName`: can be interpreted as requesting no change to this field.
- Sending `"middleName": null`: can be interpreted as requesting to clear the current value.
- Sending `"middleName": "An"`: requests updating to a specific value.

This is only a common business convention; the application must define its own contract explicitly. Jackson helps identify the data state, while the decision to update or clear belongs to business logic.

## 7. Reading data safely when the root can be any JSON type

Not every JSON document starts with an object. If the program expects a root object, check the node type before accessing properties:

```java
JsonNode root = MAPPER.readTree(input);

if (root == null) {
    throw new IllegalArgumentException("JSON document is empty");
}

if (root.isNull()) {
    throw new IllegalArgumentException("Root JSON value must not be null");
}

if (!root.isObject()) {
    throw new IllegalArgumentException("Root JSON value must be an object");
}

JsonNode nameNode = root.path("name");
if (nameNode.isMissingNode()) {
    System.out.println("name was not provided");
} else if (nameNode.isNull()) {
    System.out.println("name was explicitly set to null");
} else if (nameNode.isTextual()) {
    System.out.println("name = " + nameNode.asText());
} else {
    throw new IllegalArgumentException("name must be a string or null");
}
```

The code above shows three distinct layers of checks:

1. Check whether a root node exists.
2. Check whether the root value's type matches the input contract.
3. Check whether a specific property is missing, explicitly sent as null, or has a valid data type.

You should not call `asText()` immediately on an unchecked node if the program needs to distinguish wrong types from valid values. The `as...` methods can coerce types or return default values; that is convenient in some cases, but does not replace input validation.

## 8. Writing JSON: null values, empty objects, and omitted fields

The difference between null and no data also matters on the write side. Jackson can write several cases as follows:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

ObjectMapper mapper = new ObjectMapper();

String nullJson = mapper.writeValueAsString((Object) null);
String emptyObjectJson = mapper.writeValueAsString(mapper.createObjectNode());
String emptyArrayJson = mapper.writeValueAsString(mapper.createArrayNode());

System.out.println(nullJson);        // null
System.out.println(emptyObjectJson); // {}
System.out.println(emptyArrayJson);  // []
```

Here, `nullJson` is a four-character string `null`, meaning a valid JSON document containing a null value. It is neither a Java null string nor a zero-length body.

To build an object with one null property and one nonexistent property:

```java
ObjectNode response = mapper.createObjectNode();
response.put("name", "Lan");
response.putNull("middleName");
response.remove("phone");

String json = mapper.writeValueAsString(response);
System.out.println(json);
```

The output looks like:

```json
{"name":"Lan","middleName":null}
```

`putNull("middleName")` creates a present property with a JSON null value. `remove("phone")` ensures the `phone` property does not appear in the object. There is no `phone` property in the result because the object does not contain a corresponding node.

If the application has no input data, that does not automatically mean calling `writeValueAsString(null)`. That call actively generates the JSON text `null`. Whether to send a body is a communication-layer decision. For instance, one endpoint may return a response with no entity, while another returns JSON `null`; those two contracts are not equivalent.

## 9. Handling policies at the API boundary

An application should explicitly specify how each state is handled before invoking business logic. For example, an update endpoint might choose the following policy:

| Received state | Example | A possible policy |
|---|---|---|
| No body | Framework provides no content | Return missing-body error if body is required; ignore if body is optional |
| Empty or whitespace-only body | No JSON bytes/tokens | Return empty-JSON-document error or apply published empty-body rule |
| Body is `null` | `null` | Accept or reject according to endpoint schema/contract |
| Body is `{}` | Object with no fields | Can treat as valid request with no fields to update, or reject for missing required fields |
| Body contains property with null | `{"middleName":null}` | Can interpret as request to clear value if the contract specifies so |
| Malformed body | `{"name":` | Return invalid-JSON error; do not treat as empty body |

The key is not to use a single branch for all `null` or "empty" cases. A clear API design should answer:

- Is the body required?
- Must the root JSON be an object, or are scalar/array/null allowed?
- Does an omitted field differ from a field sent with null?
- Is an empty object accepted?
- What error is returned for malformed JSON?

These rules should be enforced at the input boundary before data is passed deep into business logic. That way, inner layers do not have to guess whether a Java `null` came from the user sending JSON null, missing body, or an absent property.

## 10. Situations to watch out for when using Jackson

### Do not use `root == null` to conclude JSON contains null

`root == null` after `readTree` indicates there is no root node, typically a document with no content. The JSON literal `null` is represented by `NullNode`, so `root.isNull()` is needed after verifying `root` is not Java null.

### Do not use `isEmpty()` as a substitute for input state checking

Checking object or array size only makes sense once you already have a node. `{}` and `[]` are two valid nodes with size 0. They are not equivalent to a document without a root node.

### Do not turn syntax errors into empty data

A string like `{` or `{"name":` has content, yet is not complete JSON. Preserve the parse exception so the calling layer recognizes corrupted data, instead of catching all errors and returning an empty state.

### Do not pass a Java null reference as if it were JSON text

If a body string variable is Java null, handle it as missing input according to the application's contract. Only invoke Jackson when you have content text to parse.

### Do not equate a missing field with a null field

When working with a JSON object, use `get`, `path`, `has`, or `hasNonNull` according to the question you need to answer. If business logic needs to distinguish "do not update" from "clear value", this information must be preserved during conversion.

## 11. Conclusion

In Jackson, a JSON document with no content and a document containing the JSON `null` value are represented differently: `readTree` returns Java null when there is no root node, whereas the `null` token produces `NullNode`. Unprovided input also belongs to the calling or communication layer, so it must be identified before parsing. At the object level, `MissingNode` represents a nonexistent path, while `NullNode` represents a property present with a null value. On the write side, `null`, `{}`, `[]`, a null field, and an omitted field also produce different JSON outputs. Keeping these states separate helps programs handle requests, update data, and design API contracts accurately.
