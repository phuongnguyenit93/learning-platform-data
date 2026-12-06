# Relationship Between `JsonFactory`, `JsonParser`, and `JsonGenerator`

In Jackson Core, `JsonFactory`, `JsonParser`, and `JsonGenerator` are three components that cooperate to read and write JSON using the streaming model. They have distinct responsibilities yet form a unified pipeline: **the factory creates objects that work with data streams; the parser reads JSON into tokens; the generator writes tokens into JSON**.

Understanding this boundary helps you choose the right API when processing large JSON payloads, transforming data incrementally, or integrating with Jackson Databind.

## 1. Position of the Three Components in Jackson

These three types belong to Jackson Core and are typically imported from the `com.fasterxml.jackson.core` package:

| Component | Primary Responsibility | Works Directly With |
|---|---|---|
| `JsonFactory` | Creates parsers and generators; holds shared configuration for reading/writing JSON | Data source or write target when creating objects |
| `JsonParser` | Reads JSON and sequentially provides tokens describing the content | `InputStream`, `Reader`, byte arrays, JSON strings, or supported sources |
| `JsonGenerator` | Receives token write commands and serializes them into JSON | `OutputStream`, `Writer`, or supported write targets |

Their relationship can be visualized as follows:

```text
                         Jackson Core

                    +------------------+
                    |    JsonFactory   |
                    | configures &     |
                    | creates          |
                    +--------+---------+
                             |
                +------------+------------+
                |                         |
         createParser(...)         createGenerator(...)
                |                         |
                v                         v
       +----------------+        +------------------+
       |   JsonParser   |        |  JsonGenerator   |
       | JSON -> tokens |        | tokens -> JSON   |
       +-------+--------+        +---------+--------+
               |                           ^
               v                           |
        InputStream / Reader       OutputStream / Writer
```

`JsonFactory` does not read the entire document and return a JSON tree on its own. It creates specialized objects for each stream. `JsonParser` and `JsonGenerator` are also not mandatory two ends of a single connection: an application can use only a parser to read, only a generator to write, or both when transforming data.

## 2. `JsonFactory`: Entry Point for Creating Parsers and Generators

`JsonFactory` is the object that creates JSON read and write streams. Instead of instantiating parsers or generators directly via constructors, applications typically ask the factory to create them from an input source or output target.

```java
import com.fasterxml.jackson.core.JsonFactory;

JsonFactory factory = new JsonFactory();
```

After creating the factory, the same instance can be used to create multiple parsers and generators:

```java
JsonParser parser = factory.createParser(inputStream);
JsonGenerator generator = factory.createGenerator(outputStream);
```

Other overloads allow reading from a `Reader`, `String`, `File`, or byte data, and writing to a `Writer` or `OutputStream`. Choose the overload matching the source/target type your application already has to avoid unnecessary manual conversions.

### 2.1. What Is the Factory Responsible For?

The factory centralizes settings that affect parser and generator creation, such as:

- JSON read and write features that are enabled or disabled.
- Rules handling stream limits such as nesting depth or content size, depending on the Jackson version and configuration.
- Codec configuration used when integrating with the object mapping layer.
- Creating a parser/generator suited to the data source or target type.

The factory does not hold the current read position of individual documents. Read position, current token, and structural state belong to each `JsonParser`; write state belongs to each `JsonGenerator`. Therefore, creating two parsers from the same factory still produces two independent reading sessions.

### 2.2. Reusing the Factory

Typically, a `JsonFactory` is configured at startup and then reused to create many parsers/generators. The factory is designed to be shared across processing threads once configuration is complete. Meanwhile, each parser or generator should be bound to a specific task flow; do not share a single parser/generator concurrently across multiple threads.

If different read/write configurations are needed, you can create separate factories or finish configuring the factory before putting it into use. Avoid mutating configuration while other processing threads are creating or using parsers/generators from that factory.

## 3. `JsonParser`: Reading JSON Token by Token

`JsonParser` is a pull-model streaming read API. The application actively asks the parser to advance to the next token via `nextToken()`. The parser does not have to materialize the entire JSON into objects in memory.

For example, with the document:

```json
{
  "name": "An",
  "active": true,
  "scores": [8, 9]
}
```

The parser sequentially sees tokens representing structure and values, such as:

```text
START_OBJECT
FIELD_NAME       "name"
VALUE_STRING     "An"
FIELD_NAME       "active"
VALUE_TRUE
FIELD_NAME       "scores"
START_ARRAY
VALUE_NUMBER_INT 8
VALUE_NUMBER_INT 9
END_ARRAY
END_OBJECT
```

Token types are represented by the `JsonToken` enum. The parser maintains the current position; after each `nextToken()` call, the application inspects the current token and retrieves the corresponding value.

### 3.1. Sequential Reading Example

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;

import java.io.IOException;
import java.io.InputStream;

public class ReadJsonExample {
    public void read(InputStream input) throws IOException {
        JsonFactory factory = new JsonFactory();

        try (JsonParser parser = factory.createParser(input)) {
            JsonToken token;

            while ((token = parser.nextToken()) != null) {
                if (token == JsonToken.FIELD_NAME) {
                    System.out.println("Field: " + parser.getCurrentName());
                } else if (token == JsonToken.VALUE_STRING) {
                    System.out.println("String: " + parser.getText());
                } else if (token == JsonToken.VALUE_NUMBER_INT) {
                    System.out.println("Integer: " + parser.getIntValue());
                } else if (token == JsonToken.VALUE_TRUE) {
                    System.out.println("Boolean: true");
                } else if (token == JsonToken.VALUE_FALSE) {
                    System.out.println("Boolean: false");
                }
            }
        }
    }
}
```

Key points to remember:

- `nextToken()` advances the parser to the next token and returns `null` when the content ends.
- `getCurrentName()` retrieves the field name when the current token is a field name or when in a context with an active field.
- `getText()` reads the textual content of the current token.
- Methods like `getIntValue()`, `getLongValue()`, or `getDecimalValue()` retrieve numeric values in the desired type.
- Only call value-getter methods appropriate for the current token. For example, do not call `getIntValue()` when the parser is on `START_OBJECT`.

### 3.2. Structural Tokens and Value Tokens

Common tokens fall into two groups:

| Group | Representative Tokens | Meaning |
|---|---|---|
| Structural | `START_OBJECT`, `END_OBJECT` | Start/end of an object |
| Structural | `START_ARRAY`, `END_ARRAY` | Start/end of an array |
| Structural | `FIELD_NAME` | Property name inside an object |
| Value | `VALUE_STRING` | String |
| Value | `VALUE_NUMBER_INT`, `VALUE_NUMBER_FLOAT` | Integer, floating-point number |
| Value | `VALUE_TRUE`, `VALUE_FALSE`, `VALUE_NULL` | Boolean and null |

For nested objects or arrays, the parser emits the opening token, child tokens, and then the matching closing token. If the application does not need to process the contents inside an object/array, it can call `skipChildren()` when the parser is on the opening token to skip that entire child structure.

### 3.3. Why Is the Parser Suitable for Large Data?

The parser reads progressively on demand. The application can process a portion of data, write results, or update state and then continue reading. This approach generally uses less memory than building the entire document into a JSON tree or many Java objects.

In return, the application must manage control flow itself: knowing which token the parser is on, how to handle nested structures, and when to skip a branch. Streaming offers strong control but requires careful token-handling code.

## 4. `JsonGenerator`: Writing JSON from Token Commands

`JsonGenerator` is a push-model streaming write API. The application invokes `write...()` methods in the desired order; the generator is responsible for producing the corresponding JSON syntax, including brackets, commas, quotes, and necessary character escaping.

### 4.1. Example Creating JSON

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.core.JsonEncoding;

import java.io.IOException;
import java.io.OutputStream;

public class WriteJsonExample {
    public void write(OutputStream output) throws IOException {
        JsonFactory factory = new JsonFactory();

        try (JsonGenerator generator =
                 factory.createGenerator(output, JsonEncoding.UTF8)) {
            generator.writeStartObject();
            generator.writeStringField("name", "An");
            generator.writeBooleanField("active", true);

            generator.writeArrayFieldStart("scores");
            generator.writeNumber(8);
            generator.writeNumber(9);
            generator.writeEndArray();

            generator.writeEndObject();
        }
    }
}
```

The resulting JSON has an equivalent structure to:

```json
{
  "name": "An",
  "active": true,
  "scores": [8, 9]
}
```

Whitespace formatting may differ depending on pretty-printer configuration. The important point is that the generator produces valid JSON from the sequence of write commands.

### 4.2. The Generator Manages Write Structure

Some commonly used methods:

| Method | Effect |
|---|---|
| `writeStartObject()` / `writeEndObject()` | Open/close an object |
| `writeStartArray()` / `writeEndArray()` | Open/close an array |
| `writeFieldName(name)` | Write a field name |
| `writeString(value)` | Write a string value |
| `writeNumber(value)` | Write a numeric value |
| `writeBoolean(value)` | Write a boolean |
| `writeNull()` | Write `null` |
| `writeStringField(name, value)` | Write a string field inside an object |
| `writeNumberField(name, value)` | Write a numeric field inside an object |
| `writeObjectFieldStart(name)` | Write a field name and open a nested object |
| `writeArrayFieldStart(name)` | Write a field name and open a nested array |

The generator tracks the current context to handle separators and structure. For example, after `writeStartObject()`, a field must be written with a name and value; once a nested object is finished, it must be closed at the matching level with `writeEndObject()`. Calling commands out of order can lead to invalid JSON generation or generator state errors.

The generator also handles string escaping. When passing strings containing double quotes, backslashes, or control characters, the application should pass the raw value to `writeString()` rather than manually concatenating JSON strings and escaping them itself.

## 5. How Do the Three Components Cooperate?

Their relationship is clearly shown across three common task patterns.

### 5.1. Reading JSON Only

```text
InputStream / Reader
        |
        v
JsonFactory.createParser(...)
        |
        v
    JsonParser
        |
        v
  nextToken() -> application processes each token
```

The application needs a factory to create a parser. The parser then reads the input source independently of the factory. When finished, the application closes the parser according to its resource-ownership rules.

### 5.2. Writing JSON Only

```text
application decides data and write order
        |
        v
JsonFactory.createGenerator(...)
        |
        v
   JsonGenerator
        |
        v
OutputStream / Writer
```

The application creates a generator from the factory and issues write commands. The generator translates those commands into JSON and sends them to the output target.

### 5.3. Reading, Transforming, and Writing Back

This is the case where both a parser and a generator are used. The parser reads tokens from a source; the application can inspect, filter, or transform the data; the generator writes the result to another target.

```text
Input JSON
     |
     v
JsonParser -- tokens --> Application / transformation logic
                                  |
                                  v
                         JsonGenerator
                                  |
                                  v
                            Output JSON
```

The two objects are created independently from the factory. The parser does not automatically forward tokens to the generator; the application itself decides which tokens are processed and how results are written.

## 6. Example: Copying a JSON Document Using Streaming

Jackson provides helper methods for copying the current token. `copyCurrentEvent(parser)` copies a single current event; `copyCurrentStructure(parser)` copies the entire structure starting at the current token, including child tokens of an object or array.

The following example reads the first token of a document and copies the entire JSON structure to the generator:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonEncoding;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public class CopyJsonExample {
    public void copy(InputStream input, OutputStream output) throws IOException {
        JsonFactory factory = new JsonFactory();

        try (JsonParser parser = factory.createParser(input);
             JsonGenerator generator =
                 factory.createGenerator(output, JsonEncoding.UTF8)) {

            if (parser.nextToken() != null) {
                generator.copyCurrentStructure(parser);
            }
        }
    }
}
```

This example illustrates coordinating a parser and generator without converting the entire document into a `Map`, `List`, or `JsonNode` tree. The generator re-serializes the content, so whitespace and textual formatting may differ from the original source while the JSON structure and values are preserved.

For a multi-part processing stream or when field-by-field transformation is needed, the application can traverse tokens itself and call corresponding write commands. When copying a single event, remember that an object/array opening event does not automatically include child tokens; use `copyCurrentStructure()` when you want to copy an entire structural branch.

## 7. Lifecycle and Resource Management

Parsers and generators typically hold resources tied to the data source/target. Therefore, they should be closed deterministically, usually via `try-with-resources` as shown in the examples above.

- Closing a parser ends the read session and, depending on auto-close settings, may close the input source.
- Closing a generator completes writing, flushes buffered data, and, depending on auto-close settings, may close the output target.
- If the application needs to keep using the `InputStream`, `Reader`, `OutputStream`, or `Writer` after closing the parser/generator, check and configure the appropriate auto-close features, and manage the stream's lifecycle yourself.
- Do not hold onto a parser/generator longer than necessary; one object should be tied to a specific read or write operation.

`JsonFactory` typically outlives parsers/generators and is reused. Closing a parser does not mean the factory must be recreated.

## 8. How Do `JsonFactory` and `ObjectMapper` Relate?

`JsonFactory`, `JsonParser`, and `JsonGenerator` belong to Jackson Core's streaming layer. `ObjectMapper` belongs to Jackson Databind and provides mapping between JSON and Java objects.

`ObjectMapper` uses the streaming infrastructure underneath. When `readValue(...)` is called, Databind reads tokens from a parser to create objects; when `writeValue(...)` is called, Databind writes objects through a generator. You can pass a `JsonFactory` to `ObjectMapper` to use the corresponding Core configuration:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = new JsonFactory();
ObjectMapper mapper = new ObjectMapper(factory);
```

Thus, the two layers solve two different kinds of tasks:

| Jackson Core | Jackson Databind |
|---|---|
| Reads/writes JSON tokens | Maps JSON with Java objects |
| Direct control over streaming order and structure | Works with POJOs, collections, data types, and mapper configuration |
| Suitable when partial processing or stream optimization is needed | Suitable when convenient data-to-object conversion is desired |

Do not confuse `JsonParser` with `ObjectMapper`: the parser provides tokens, whereas the mapper uses tokens to perform higher-level mapping.

## 9. When Should Each Component Be Used?

| Need | Suitable Component / Approach |
|---|---|
| Reading JSON sequentially, processing each field or record | `JsonFactory` creates `JsonParser` |
| Writing JSON in a structure decided by the application | `JsonFactory` creates `JsonGenerator` |
| Reading, filtering/transforming, and writing back without building a full data tree | Use `JsonParser` and `JsonGenerator` together |
| Converting JSON to DTOs/POJOs or vice versa | Use `ObjectMapper`; this layer builds on Core |
| Needing flexible in-memory access to a JSON structure | Consider the Jackson Tree Model (`JsonNode`) |

Streaming is especially useful when data is large, memory must be bounded, or only part of a document is of interest. For small data with a stable structure, `ObjectMapper` usually keeps application code shorter and easier to maintain.

## 10. Common Misconceptions

**Confusing `JsonFactory` with a parser.** The factory only creates parsers/generators and supplies initial configuration. Token reading happens on a `JsonParser` instance.

**Assuming the parser automatically creates Java objects.** The Core parser provides tokens and values at the current position. Mapping into POJOs is the responsibility of Databind or custom application logic.

**Assuming the generator accepts any object and automatically turns it into JSON.** The Core generator provides token write commands. To write POJOs directly, `ObjectMapper` or a suitable `ObjectCodec` is typically used.

**Assuming the parser and generator automatically link to each other.** They are two independent objects. When transferring data, the application or Jackson's token-copying methods handle moving events from the parser to the generator.

**Sharing a single parser across multiple concurrent tasks.** The read position is mutable state. Each task should have its own parser; the same rule applies to generators.

**Forgetting to close parsers/generators.** This can cause resources or buffered data not to be released/flushed in time. Using `try-with-resources` makes the lifecycle clearer.

## 11. Conclusion on Their Relationship

The three components form the streaming foundation of Jackson Core:

1. `JsonFactory` is where read/write objects are created and configured.
2. `JsonParser` reads JSON and sequentially provides `JsonToken`s to the application.
3. `JsonGenerator` accepts token write commands and produces JSON at the output target.

The factory can be reused; parsers and generators represent individual read/write sessions. By understanding these three roles clearly, you can combine them into efficient JSON processing pipelines or use them as the foundation for Jackson Databind's object mapping layer.
