# Managing State When Reading Nested Objects and Arrays

When JSON contains only a flat object, reading with the Jackson Streaming API is straightforward: the parser sequentially returns field names and their corresponding values. However, real-world payloads commonly have objects inside objects, arrays containing objects, or multi-level nested arrays. In these cases, the parser still emits tokens sequentially, while the program must track which container it is currently inside, which property it is reading, and when an object or array has ended.

This is the challenge of **managing state when reading nested JSON**. In Jackson Core, `JsonParser` provides the token stream and parsing context. An application can use recursion to follow the JSON structure, or use a stack to manage state explicitly when sequentially processing deep or large structures.

## 1. Nested JSON Is Read as a Flat Token Sequence

Suppose the input is an order:

```json
{
  "orderId": "ORD-1001",
  "customer": {
    "name": "An",
    "active": true
  },
  "items": [
    { "sku": "BK-01", "quantity": 2 },
    { "sku": "PN-02", "quantity": 5 }
  ]
}
```

JSON has a tree structure, but `JsonParser` reads as a stream. The parser does not return the whole tree at once; each `nextToken()` call advances to the next token.

The conceptual token sequence looks like:

```text
START_OBJECT
  FIELD_NAME "orderId"
  VALUE_STRING "ORD-1001"
  FIELD_NAME "customer"
  START_OBJECT
    FIELD_NAME "name"
    VALUE_STRING "An"
    FIELD_NAME "active"
    VALUE_TRUE
  END_OBJECT
  FIELD_NAME "items"
  START_ARRAY
    START_OBJECT
      FIELD_NAME "sku"
      VALUE_STRING "BK-01"
      FIELD_NAME "quantity"
      VALUE_NUMBER_INT 2
    END_OBJECT
    START_OBJECT
      FIELD_NAME "sku"
      VALUE_STRING "PN-02"
      FIELD_NAME "quantity"
      VALUE_NUMBER_INT 5
    END_OBJECT
  END_ARRAY
END_OBJECT
```

Opening and closing tokens (`START_OBJECT`, `END_OBJECT`, `START_ARRAY`, `END_ARRAY`) indicate container boundaries. `FIELD_NAME` indicates the property name of the current object. Value tokens indicate the actual data type.

Upon entering `customer`, the parser encounters `START_OBJECT`; once `customer` is read, the parser encounters `END_OBJECT` and returns to the parent object. Similarly, upon entering `items`, the parser encounters `START_ARRAY`; each `START_OBJECT` inside the array opens a new object element. Recognizing these boundaries accurately is the foundation for avoiding confusion between child object fields and parent object fields.

## 2. Basic Lifecycle of JsonParser

A parser is typically used with this pattern:

```java
try (JsonParser parser = factory.createParser(input)) {
    JsonToken token;
    while ((token = parser.nextToken()) != null) {
        // Process the current token.
    }
}
```

`nextToken()` both advances the parser and returns the new token. At the end of input, it returns `null`. `currentToken()` reports the token the parser is currently positioned on.

Key tokens when reading objects and arrays:

| Token | Meaning |
| --- | --- |
| `START_OBJECT` | Start of a JSON object `{` |
| `END_OBJECT` | End of an object `}` |
| `START_ARRAY` | Start of a JSON array `[` |
| `END_ARRAY` | End of an array `]` |
| `FIELD_NAME` | Name of a property in an object |
| `VALUE_STRING` | String value |
| `VALUE_NUMBER_INT` | Integer value |
| `VALUE_NUMBER_FLOAT` | Decimal or exponential number value |
| `VALUE_TRUE`, `VALUE_FALSE` | Boolean value |
| `VALUE_NULL` | JSON null |
| `VALUE_EMBEDDED_OBJECT` | Embedded value, depending on format/parser |

Inside an object, the sequence is normally `FIELD_NAME` followed by a token representing the value. The value can be a scalar, `START_OBJECT`, or `START_ARRAY`. Inside an array, there is no `FIELD_NAME`; each element starts with a value token or a container-opening token.

## 3. State Rules When Reading an Object

When the parser is inside an object, the program must track the current property. The basic steps:

1. Read the next token.
2. If the token is `END_OBJECT`, the current object has ended.
3. If the token is `FIELD_NAME`, retrieve the field name via `getCurrentName()`.
4. Call `nextToken()` again to reach the field's value.
5. If the value is a scalar, process it immediately.
6. If the value is `START_OBJECT` or `START_ARRAY`, transition to processing the child container.

Example reading a flat object:

```java
while (parser.nextToken() != JsonToken.END_OBJECT) {
    String fieldName = parser.getCurrentName();
    JsonToken valueToken = parser.nextToken();

    if ("orderId".equals(fieldName) && valueToken == JsonToken.VALUE_STRING) {
        String orderId = parser.getText();
        System.out.println(orderId);
    } else {
        parser.skipChildren();
    }
}
```

This snippet assumes the parser is currently standing at `START_OBJECT` and the object is structurally valid. `skipChildren()` skips all nested content if the current value is an object or array. It keeps the parser aligned on the proper boundary so the loop can continue with the next property.

Do not call `nextToken()` arbitrarily multiple times without verifying the current token, because a single extra call can skip a value or a container-closing token that needed processing.

## 4. State Rules When Reading an Array

Inside an array, the parser does not return field names. Each `nextToken()` moves to the next element. An element can be a scalar, an object, or another array.

Example reading an array of integers:

```java
if (parser.nextToken() == JsonToken.START_ARRAY) {
    while (parser.nextToken() != JsonToken.END_ARRAY) {
        if (parser.currentToken() == JsonToken.VALUE_NUMBER_INT) {
            int value = parser.getIntValue();
            System.out.println(value);
        } else {
            parser.skipChildren();
        }
    }
}
```

For an array containing objects, when `START_OBJECT` is encountered, switch to child-object reading logic. When the child object finishes, the parser is positioned at `END_OBJECT`; the array loop continues by calling `nextToken()` to read the next element.

For example, with `items` in the order payload, the sequence inside the array is:

```text
START_ARRAY
  START_OBJECT ... END_OBJECT
  START_OBJECT ... END_OBJECT
END_ARRAY
```

An array ends only when `END_ARRAY` is encountered at the current nesting level. Checking only `END_OBJECT` or failing to distinguish nesting depth can cause the program to stop at the wrong point.

## 5. Easiest Approach to Manage: Recursive Functions per Container

For nested JSON, a clean way to organize code is to separate functions for reading objects, arrays, and values. Each function has a state contract:

- `readObject()` is called when the parser is positioned at `START_OBJECT`; it reads up to and consumes the matching `END_OBJECT`.
- `readArray()` is called when the parser is positioned at `START_ARRAY`; it reads up to and consumes the matching `END_ARRAY`.
- `readValue()` is called when the parser is positioned at the starting token of a value; if the value is a container, it delegates to the appropriate function.

The following example traverses the entire structure and prints the path of every scalar value:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;

import java.io.IOException;

public class NestedJsonReader {
    public static void readValue(JsonParser parser, String path) throws IOException {
        JsonToken token = parser.currentToken();

        if (token == JsonToken.START_OBJECT) {
            readObject(parser, path);
        } else if (token == JsonToken.START_ARRAY) {
            readArray(parser, path);
        } else {
            printScalar(parser, path, token);
        }
    }

    private static void readObject(JsonParser parser, String path) throws IOException {
        while (parser.nextToken() != JsonToken.END_OBJECT) {
            if (parser.currentToken() == null) {
                throw new IOException("JSON ended before object was closed");
            }

            if (parser.currentToken() != JsonToken.FIELD_NAME) {
                throw new IOException("Expected token in object must be FIELD_NAME");
            }

            String fieldName = parser.currentName();
            JsonToken valueToken = parser.nextToken();
            if (valueToken == null) {
                throw new IOException("Missing value for field " + fieldName);
            }

            String childPath = path.isEmpty()
                    ? fieldName
                    : path + "." + fieldName;

            readValue(parser, childPath);
        }
    }

    private static void readArray(JsonParser parser, String path) throws IOException {
        int index = 0;

        while (parser.nextToken() != JsonToken.END_ARRAY) {
            if (parser.currentToken() == null) {
                throw new IOException("JSON ended before array was closed");
            }

            String childPath = path + "[" + index + "]";
            readValue(parser, childPath);
            index++;
        }
    }

    private static void printScalar(JsonParser parser,
                                    String path,
                                    JsonToken token) throws IOException {
        if (token == JsonToken.VALUE_STRING) {
            System.out.println(path + " = " + parser.getText());
        } else if (token == JsonToken.VALUE_NUMBER_INT
                || token == JsonToken.VALUE_NUMBER_FLOAT) {
            System.out.println(path + " = " + parser.getNumberValue());
        } else if (token == JsonToken.VALUE_TRUE || token == JsonToken.VALUE_FALSE) {
            System.out.println(path + " = " + parser.getBooleanValue());
        } else if (token == JsonToken.VALUE_NULL) {
            System.out.println(path + " = null");
        } else {
            throw new IOException("Unsupported value token: " + token);
        }
    }
}
```

The key point is that `readValue()` does not call `nextToken()` before processing the value. The caller has already moved the parser to the value's first token. If the value is an object or array, the child function is responsible for consuming the entire container, including its closing token. When the child function returns, the parser stands at `END_OBJECT` or `END_ARRAY` of the container just read; the caller continues with the next `nextToken()` call.

For the order JSON, the output paths look like:

```text
orderId = ORD-1001
customer.name = An
customer.active = true
items[0].sku = BK-01
items[0].quantity = 2
items[1].sku = PN-02
items[1].quantity = 5
```

Recursion directly mirrors the tree structure and is usually easy to follow for moderate nesting depths. For untrusted data or potentially very deep nesting, bound the nesting depth to avoid a stack overflow.

## 6. Managing State with an Explicit Stack

Recursion uses Java's call stack to remember parent containers while processing child containers. If you want to manage state manually, you can use a `Deque` as a stack of frames.

Each frame represents an open container and can hold:

- Container kind: object or array.
- Path to the container.
- Pending field name awaiting a value (for objects).
- Next element index (for arrays).

Example frame structure:

```java
enum ContainerKind {
    OBJECT,
    ARRAY
}

class Frame {
    final ContainerKind kind;
    final String path;
    String pendingField;
    int nextIndex;

    Frame(ContainerKind kind, String path) {
        this.kind = kind;
        this.path = path;
    }
}
```

When the parser encounters `START_OBJECT` or `START_ARRAY`, the program creates a matching frame and pushes it onto the stack. When it encounters `END_OBJECT` or `END_ARRAY`, the program pops the top frame. As a result, the top frame always represents the current container.

State diagram:

```text
Read token
   │
   ├── START_OBJECT ──> push OBJECT frame
   │
   ├── START_ARRAY  ──> push ARRAY frame
   │
   ├── FIELD_NAME   ──> store pendingField on OBJECT frame
   │
   ├── VALUE_*      ──> determine path from top frame, process value
   │
   ├── END_OBJECT   ──> verify OBJECT frame and pop
   │
   └── END_ARRAY    ──> verify ARRAY frame and pop
```

A stack implementation must carefully determine the path of child containers. When a parent object has `pendingField = "customer"` and the next token is `START_OBJECT`, the child frame's path is `customer`. When a parent array opens an object element, the child frame's path is `items[0]`, and then the parent array frame's index is incremented.

High-level state handling example:

```java
Deque<Frame> stack = new ArrayDeque<>();

while (parser.nextToken() != null) {
    JsonToken token = parser.currentToken();

    if (token == JsonToken.FIELD_NAME) {
        Frame current = stack.peek();
        if (current == null || current.kind != ContainerKind.OBJECT) {
            throw new IOException("FIELD_NAME is not inside an object");
        }
        current.pendingField = parser.currentName();
        continue;
    }

    if (token == JsonToken.START_OBJECT || token == JsonToken.START_ARRAY) {
        String childPath = nextValuePath(stack);
        ContainerKind kind = token == JsonToken.START_OBJECT
                ? ContainerKind.OBJECT
                : ContainerKind.ARRAY;
        stack.push(new Frame(kind, childPath));
        continue;
    }

    if (token == JsonToken.END_OBJECT || token == JsonToken.END_ARRAY) {
        // Verify matching frame type and pop.
        closeCurrentFrame(stack, token);
        continue;
    }

    // Scalar token: derive path from the top frame and process.
    String valuePath = nextValuePath(stack);
    processScalar(parser, valuePath, token);
}
```

`nextValuePath`, `closeCurrentFrame`, and `processScalar` are helper methods to implement according to the application's frame conventions; the snippet above illustrates the division of responsibilities. The essence of the stack is that each token is interpreted within the context of the currently open container rather than relying solely on a global field name.

## 7. Using JsonStreamContext to Observe Parser Context

Jackson maintains an internal parsing context and exposes it via `parser.getParsingContext()`. The current context describes the parser's position in the JSON structure, such as whether it is in an object or array, the current field name, array index, and parent context.

Example of observing context:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonStreamContext;
import com.fasterxml.jackson.core.JsonToken;

while (parser.nextToken() != null) {
    JsonToken token = parser.currentToken();
    JsonStreamContext context = parser.getParsingContext();

    System.out.printf(
            "token=%s, inObject=%s, inArray=%s, name=%s, index=%d%n",
            token,
            context.inObject(),
            context.inArray(),
            context.getCurrentName(),
            context.getCurrentIndex()
    );
}
```

`JsonStreamContext` is useful for debugging or building position-dependent logic. However, do not confuse parser context with application business state. Context tells you where the parser is in the JSON structure; the application must still decide which fields to retain, which arrays to process, and which data to validate.

When the token is `FIELD_NAME`, the parser is inside an object and `getCurrentName()` returns the field name. When the token is a value or child container, the context may still report the field name that the value belongs to. For arrays, `getCurrentIndex()` provides the current index according to the context. Exact usage should be verified against the token flow of the structure your application handles.

## 8. skipChildren(): Skipping Child Containers Without Losing Sync

You do not always need to read an entire child object or array. If the parser is standing at `START_OBJECT` or `START_ARRAY`, `skipChildren()` skips all nested content and leaves the parser at the matching container-closing token.

Example reading only `orderId` and skipping other fields:

```java
if (parser.nextToken() == JsonToken.START_OBJECT) {
    while (parser.nextToken() != JsonToken.END_OBJECT) {
        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();

        if ("orderId".equals(fieldName) && valueToken == JsonToken.VALUE_STRING) {
            String orderId = parser.getText();
            System.out.println(orderId);
        } else {
            parser.skipChildren();
        }
    }
}
```

If an uninteresting field contains a deeply nested object or array, `skipChildren()` moves the parser past that entire branch. If the value is a scalar, the method does not drop the next token. This is a useful way to bypass large metadata blocks or payload sections that a consumer does not need.

Do not call `skipChildren()` before processing a value you intend to keep. After skipping a container, the parser is positioned at that container's closing token; the loop should continue calling `nextToken()` according to the parent structure.

## 9. Distinguishing Parser State from Application State

A common design mistake is using a single global `currentField` variable across all object levels. For example, both a parent object and a child object may have a field named `id`. If this variable is overwritten upon entering the child object, the application may no longer know which level that field name belongs to.

Given the JSON:

```json
{
  "id": "ORDER-1",
  "customer": {
    "id": "CUSTOMER-9"
  }
}
```

The two `id` fields share the same name but belong to different objects. Keeping only `currentField = "id"` is not enough to tell them apart. You need a path such as `id` and `customer.id`, or separate frames per object.

Distinguish between:

- **Parser state:** current token, stream position, parsing context, and container boundaries.
- **Application state:** data already read, business objects under construction, field paths, indices, and processing rules.

The parser manages the token stream. The application manages the business meaning of those tokens. Mixing both into a few simple variables often causes bugs when objects/arrays are nested.

## 10. Building Java Objects from Nested Streams

If the goal is to construct complete DTOs, you usually do not need to write a parser state machine manually. `ObjectMapper`/`ObjectReader` already provides databinding to handle nested objects and arrays.

DTO example:

```java
public record Customer(String name, boolean active) {}

public record OrderItem(String sku, int quantity) {}

public record Order(
        String orderId,
        Customer customer,
        List<OrderItem> items
) {}
```

Reading JSON:

```java
Order order = mapper.readValue(json, Order.class);
```

Jackson automatically handles object/array state and maps nested levels to matching properties. The Streaming API is a better fit when payloads are very large, structures are dynamic, or the application only needs to process part of the data without constructing the entire object graph.

## 11. Processing Very Large Arrays Element by Element

An important case is JSON containing an array with hundreds of thousands or millions of objects. If read all at once into `List<Order>`, the entire object graph must reside in memory. With streaming, you can read each object and process it immediately.

Example where the root JSON is an array:

```json
[
  { "id": "ORD-1", "amount": 10.50 },
  { "id": "ORD-2", "amount": 20.00 },
  { "id": "ORD-3", "amount": 30.00 }
]
```

You can use `ObjectReader.readValue(parser)` to bind each element when the parser is positioned at `START_OBJECT`:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.ObjectReader;

ObjectReader orderReader = mapper.readerFor(Order.class);

try (JsonParser parser = mapper.getFactory().createParser(input)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new IOException("Root must be an array");
    }

    while (parser.nextToken() != JsonToken.END_ARRAY) {
        if (parser.currentToken() != JsonToken.START_OBJECT) {
            throw new IOException("Each element must be an object");
        }

        Order order = orderReader.readValue(parser);
        processOrder(order);
    }
}
```

`readValue(parser)` reads a single value starting at the current token. If the value is an object, databind consumes that object completely; upon return, the parser is ready for the loop to read the next element. This combines array-level streaming with per-element databinding, avoiding holding the entire list in memory.

## 12. Common Mistakes When Managing State

### 12.1. Forgetting That FIELD_NAME Is Not Yet the Value

After `FIELD_NAME`, the parser is not yet positioned on the value. Call `nextToken()` to move to the value before calling `getText()`, `getIntValue()`, or a child-container reading function.

### 12.2. Calling nextToken() Twice and Skipping Data

If you call `nextToken()` to reach the value and then call it again before processing, the value token may be skipped. Define clearly which function is responsible for advancing the parser.

### 12.3. Stopping at an END_OBJECT from the Wrong Level

Nested JSON has multiple `END_OBJECT` tokens. A child-object reader must consume the child object's closing token; the parent loop only stops when encountering the closing token at its own level. Recursion or a stack helps separate levels.

### 12.4. Forgetting to Increment the Array Index

When constructing paths like `items[0]`, `items[1]`, the index must be incremented after each element—whether the element is an object, array, or scalar. Incrementing at the wrong time causes duplicate or shifted paths.

### 12.5. Not Handling VALUE_NULL

JSON null is a value token. Not every field can be converted into a string or number. Handle `VALUE_NULL` explicitly when null has business meaning.

### 12.6. Skipping a Container Token Without Resynchronizing the Loop

When using `skipChildren()` or a recursive function, remember the parser has been moved to the container's closing token. The caller must continue from that position rather than assuming the parser is still at `START_OBJECT` or `START_ARRAY`.

## 13. Depth Limits and Untrusted Input

JSON may be sent from external clients or systems. An overly deeply nested payload can cause recursive functions to consume excessive call stack or cause the parser to exhaust resources. In Jackson versions supporting `StreamReadConstraints`, you can set nesting depth limits and appropriate read limits:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;

JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(
                StreamReadConstraints.builder()
                        .maxNestingDepth(100)
                        .build()
        )
        .build();
```

Limit values should be based on your data contract and Jackson version. Besides nesting depth, systems should limit request size, string/number length, and element counts if payloads can cause excessive resource consumption. Do not raise limits merely to accept abnormal payloads without understanding why.

## 14. Choosing Recursion, a Stack, or Databinding?

| Requirement | Appropriate Approach |
| --- | --- |
| Moderately deep nested JSON, all nodes need processing | Recursive functions per object/array |
| Need explicit control over paths and per-level state | Explicit frame stack with `Deque` |
| Only need to skip an object/array branch | `skipChildren()` |
| Need complete DTOs with a clear schema | `ObjectMapper`/`ObjectReader` |
| Very large array, processing element by element | Streaming parser combined with per-element databinding |
| Need to inspect parser position for debugging | `getParsingContext()` / `JsonStreamContext` |

No single approach fits every payload. Recursion is readable, an explicit stack is flexible, databinding reduces boilerplate, and per-element streaming controls memory.

## 15. Takeaways

- `JsonParser` reads JSON as a token sequence; `nextToken()` moves to the next token.
- Inside an object, `FIELD_NAME` precedes the value token; the value can be a scalar, object, or array.
- `START_OBJECT`/`END_OBJECT` and `START_ARRAY`/`END_ARRAY` mark container boundaries at each level.
- When reading nested structures, keep separate state per level; do not use a single global field-name variable to represent all objects.
- Recursion works well when traversing tree structures naturally; a stack works well when managing frames explicitly.
- `JsonStreamContext` reports the parser's current position; `skipChildren()` skips a child container while keeping the parser synchronized.
- You can combine streaming with `ObjectReader` to read each element of a large array as a DTO without retaining the whole list.
- For untrusted JSON, limit nesting depth and payload size to prevent resource exhaustion.

When writing streaming code for nested JSON, clearly define which token each function starts on, which token it consumes up to, and who is responsible for calling the next `nextToken()`. Clear state conventions prevent dropped values, stopping at the wrong level, and mixing up parent and child object fields.
