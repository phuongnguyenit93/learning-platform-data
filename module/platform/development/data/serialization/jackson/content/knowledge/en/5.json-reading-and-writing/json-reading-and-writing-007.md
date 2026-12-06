# Choosing Between Compact JSON and Pretty-Printed JSON

Jackson can write the same Java object as compact JSON or as human-readable formatted JSON (pretty-printed JSON). Both forms represent the exact same JSON data; the main difference is whitespace, line breaks, and indentation added around objects, arrays, and separators.

Compact JSON is suitable for inter-system data exchange, storage, and places where minimizing content size is a priority. Pretty-printed JSON is useful for manual inspection, viewing logs in development environments, creating fixtures, or exporting configuration files for humans to edit. With Jackson, you can choose the format directly on `ObjectWriter`, or configure `SerializationFeature.INDENT_OUTPUT` at the `ObjectMapper` level.

## 1. Two ways of presenting the same JSON data

Suppose the application has the following objects:

```java
public record Address(String city, String country) {
}

public record User(
        Long id,
        String name,
        boolean active,
        Address address,
        List<String> roles
) {
}

User user = new User(
        101L,
        "An",
        true,
        new Address("Ho Chi Minh City", "Vietnam"),
        List.of("STUDENT", "AUTHOR")
);
```

Compact JSON can be written as follows:

```json
{"id":101,"name":"An","active":true,"address":{"city":"Ho Chi Minh City","country":"Vietnam"},"roles":["STUDENT","AUTHOR"]}
```

Pretty-printed JSON:

```json
{
  "id" : 101,
  "name" : "An",
  "active" : true,
  "address" : {
    "city" : "Ho Chi Minh City",
    "country" : "Vietnam"
  },
  "roles" : [ "STUDENT", "AUTHOR" ]
}
```

The two payloads above have the exact same structure and values: the same root object, the same properties, the same data types, and the same element order in the array. The second form adds spaces and line breaks to show the nested structure more clearly.

According to JSON syntax, whitespace outside strings can appear around braces, brackets, colons, and commas without changing the parsed values. Whitespace inside strings remains data. For example, `"Ho Chi Minh City"` cannot be turned into `"HoChiMinhCity"` just to make compact JSON.

## 2. Jackson writes compact JSON by default

When creating a standard `ObjectMapper` without enabling pretty printing, Jackson writes JSON without unnecessary formatting whitespace:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

String json = mapper.writeValueAsString(user);
```

`writeValueAsString(...)` returns a JSON string. The `writeValue(...)` methods can write the result to a `File`, `OutputStream`, `Writer`, or `JsonGenerator`.

Example writing to a file:

```java
try (OutputStream output = Files.newOutputStream(Path.of("user.json"))) {
    mapper.writeValue(output, user);
}
```

With a mapper where `SerializationFeature.INDENT_OUTPUT` is not enabled, output is typically compact. This is the right choice for API responses or data read by another program, because there is no need to carry formatting characters meant solely for display.

Note: compact JSON does not mean Jackson strips all whitespace characters from data. Jackson must still escape characters requiring escaping inside strings according to JSON rules, such as double quotes, backslashes, and control characters. It only avoids adding formatting whitespace around the JSON structure.

## 3. Writing pretty JSON with ObjectWriter

When only some operations need readable output, the flexible approach is to create an `ObjectWriter` with the default pretty printer:

```java
ObjectWriter prettyWriter = mapper.writerWithDefaultPrettyPrinter();

String prettyJson = prettyWriter.writeValueAsString(user);
```

`writerWithDefaultPrettyPrinter()` creates a writer using Jackson's default pretty printer. That writer can be reused for multiple objects sharing the same writing policy:

```java
ObjectWriter prettyUserWriter = mapper.writerFor(User.class)
        .withDefaultPrettyPrinter();

String first = prettyUserWriter.writeValueAsString(firstUser);
String second = prettyUserWriter.writeValueAsString(secondUser);
```

In this example, `writerFor(User.class)` declares the root type the writer uses during serialization; `withDefaultPrettyPrinter()` selects indentation and line-break formatting. You can use `mapper.writerWithDefaultPrettyPrinter()` if you do not need to fix the root type.

### 3.1. Using ObjectWriter to choose formatting per purpose

An application may need both output forms for the same object:

```java
ObjectWriter compactWriter = mapper.writer();
ObjectWriter prettyWriter = mapper.writerWithDefaultPrettyPrinter();

String apiPayload = compactWriter.writeValueAsString(user);
String diagnosticPayload = prettyWriter.writeValueAsString(user);
```

`compactWriter` uses the mapper's current serialization configuration. With a default mapper without indent output enabled, the result is compact JSON. `prettyWriter` has its own pretty printer for that write. Creating a writer does not alter the mapper's configuration.

If the underlying mapper might have `INDENT_OUTPUT` configured elsewhere and compact output must be explicitly guaranteed, disable the feature on the writer:

```java
ObjectWriter compactWriter = mapper.writer()
        .without(SerializationFeature.INDENT_OUTPUT);
```

This expresses the compact policy directly on the writer. Another writer can still use a pretty printer without toggling features on the shared mapper.

## 4. Enabling INDENT_OUTPUT on ObjectMapper

Jackson provides `SerializationFeature.INDENT_OUTPUT` to enable pretty printing as the default configuration for the mapper's serialization operations:

```java
ObjectMapper prettyMapper = new ObjectMapper()
        .enable(SerializationFeature.INDENT_OUTPUT);

String json = prettyMapper.writeValueAsString(user);
```

When this feature is enabled, write operations using the mapper's configuration will use the default pretty printer unless a specific writer or operation supplies a different policy.

You can also disable the feature:

```java
prettyMapper.disable(SerializationFeature.INDENT_OUTPUT);
```

However, you should not enable/disable the feature on a shared `ObjectMapper` per request:

```java
// Avoid mutating a shared mapper's configuration per call.
mapper.enable(SerializationFeature.INDENT_OUTPUT);
String pretty = mapper.writeValueAsString(user);
mapper.disable(SerializationFeature.INDENT_OUTPUT);
```

If threads run concurrently, one request may observe the configuration that another request just changed. Moreover, mutating a mapper after it is already in use makes configuration lifecycles hard to control.

Choose one of two approaches:

- Configure `INDENT_OUTPUT` once during initialization if all output from the mapper needs pretty printing.
- Keep the mapper with a stable general policy and create separate `ObjectWriter` instances for compact or pretty output if different processing flows have different requirements.

## 5. Creating a custom pretty printer

The default pretty printer suffices for most needs. When custom indentation rules are required, Jackson allows passing a `PrettyPrinter` to a writer. The example below uses `DefaultPrettyPrinter` and `DefaultIndenter` to set two-space indentation for objects and arrays:

```java
import com.fasterxml.jackson.core.util.DefaultIndenter;
import com.fasterxml.jackson.core.util.DefaultPrettyPrinter;
import com.fasterxml.jackson.databind.ObjectWriter;

DefaultPrettyPrinter printer = new DefaultPrettyPrinter();
DefaultIndenter indenter = new DefaultIndenter("  ", "\n");

printer.indentObjectsWith(indenter);
printer.indentArraysWith(indenter);

ObjectWriter customPrettyWriter = mapper.writer(printer);
String json = customPrettyWriter.writeValueAsString(user);
```

This configuration affects how Jackson inserts line breaks and indentation within objects/arrays. It does not change property names, values, data types, or deserialization rules.

If an application needs special formatting, encapsulate the configured writer as a clearly named component, such as `prettyAuditWriter` or `prettyExportWriter`. Avoid creating a different pretty printer everywhere, which leads to inconsistent output formatting.

## 6. Comparing compact JSON and pretty JSON

| Criterion | Compact JSON | Pretty JSON |
|---|---|---|
| Formatting whitespace | Minimal | Includes spaces, line breaks, indentation |
| Text size | Typically smaller | Typically larger |
| Parseability | Yes | Yes |
| Data representation capability | Unchanged | Unchanged |
| Ease of manual inspection | Harder for large/nested objects | Easier |
| Best suited for | APIs, machine-to-machine exchange, compact storage | Debugging, fixtures, human-readable exports |

Actual size depends on content. Pretty printing adds formatting characters, though the difference can be small for short JSON or substantially reduced when content is compressed with gzip/Brotli. If bandwidth optimization is an important requirement, measure actual payloads after compression rather than inferring solely from line count.

Pretty printing also does not automatically make output safer. It does not mask passwords, tokens, personal information, or internal fields. If output is logged, a policy for stripping or masking sensitive data is needed independently of presentation format.

## 7. Choosing formatting by usage context

### 7.1. API responses and inter-service exchange

For responses sent over HTTP, compact JSON is usually the sensible choice because the consumer is another program. For example:

```java
ObjectWriter apiWriter = mapper.writer()
        .without(SerializationFeature.INDENT_OUTPUT);

byte[] responseBody = apiWriter.writeValueAsBytes(response);
```

If a web framework automatically serializes objects returned from controllers, configure Jackson at the framework's integration point rather than manually serializing to strings inside every controller. The example above only illustrates when the application explicitly constructs a byte payload.

### 7.2. Logs and diagnostic data

In development environments, pretty JSON helps quickly spot wrong fields or nested structures. A dedicated writer can be used:

```java
private final ObjectWriter diagnosticWriter =
        mapper.writerWithDefaultPrettyPrinter();

public String toDiagnosticJson(Object value) throws JsonProcessingException {
    return diagnosticWriter.writeValueAsString(value);
}
```

In production, consider log size, storage cost, searchability, and sensitive data. Pretty printing makes logs span multiple lines, which can cause difficulties for log collection systems expecting one event per line. In that case, compact JSON in structured logging style is usually a better fit.

### 7.3. Configuration files or data requiring manual editing

If JSON is saved for humans to view and edit, pretty printing makes the structure clear:

```java
Path configPath = Path.of("export", "settings.json");

try (OutputStream output = Files.newOutputStream(configPath)) {
    mapper.writerWithDefaultPrettyPrinter().writeValue(output, settings);
}
```

Clearly determine the charset and file-writing workflow according to application requirements. The API writing to `OutputStream` writes bytes; for interchangeable JSON files, UTF-8 is the standard choice.

### 7.4. Test fixtures and documentation examples

Pretty JSON is convenient when storing fixtures in a repository, because reviewers can read diffs property by property. If fixtures are generated automatically, use the exact same writer configuration to avoid diffs caused purely by line-break or indentation changes.

For tests that only need to verify data, do not depend on formatted JSON strings if whitespace is not the requirement under test. You can parse both strings into `JsonNode` and compare structures:

```java
JsonNode compactTree = mapper.readTree(compactJson);
JsonNode prettyTree = mapper.readTree(prettyJson);

assertEquals(compactTree, prettyTree);
```

Comparing JSON trees keeps tests focused on structure and values. Element order in arrays remains significant, while formatting whitespace outside strings is not part of the JSON tree data.

## 8. Formatting is not synonymous with property order or canonical JSON

A pretty printer governs how structure is presented, not a complete JSON canonicalization mechanism.

The following choices are independent concerns:

- **Indentation:** line breaks and indentation of objects/arrays.
- **Property order:** order of properties during serialization.
- **Null inclusion:** whether properties with `null` values are written.
- **Value formatting:** how dates/times, numbers, enums, or custom types are represented.
- **Canonicalization:** rules for normalizing JSON bytes for digital signatures or stable hashing.

For example, enabling pretty printing does not guarantee that `Map` keys are sorted alphabetically. If key ordering is required, configure it specifically for the relevant data type, such as `SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS` for maps. POJO property ordering also has its own configuration mechanism.

Similarly, do not use pretty JSON as input to a digital signature or hash assuming every serialization produces identical bytes. Two JSON payloads with the same data can differ in whitespace, key order, number representation, or escaping. If stable signatures/hashes are needed, a clearly defined canonical JSON rule must be used and applied consistently by both producer and verifier.

## 9. Avoid mutating mapper configuration to switch between formats

An `ObjectMapper` is typically shared across the entire application. Mapper configuration should be completed before starting serialization/deserialization and kept stable afterward.

Do not write a helper that changes `INDENT_OUTPUT` and then restores it on every call. That approach creates shared state that other requests can observe. Instead, create separate writers:

```java
public final class JsonWriters {
    private final ObjectWriter compactWriter;
    private final ObjectWriter prettyWriter;

    public JsonWriters(ObjectMapper mapper) {
        this.compactWriter = mapper.writer()
                .without(SerializationFeature.INDENT_OUTPUT);

        this.prettyWriter = mapper.writerWithDefaultPrettyPrinter();
    }

    public String compact(Object value) throws JsonProcessingException {
        return compactWriter.writeValueAsString(value);
    }

    public String pretty(Object value) throws JsonProcessingException {
        return prettyWriter.writeValueAsString(value);
    }
}
```

`ObjectWriter` is an immutable configuration object and can be safely reused across multiple threads. Each method selects the proper writing policy without mutating the underlying mapper. The example assumes the mapper has been fully configured before being passed into `JsonWriters`.

## 10. Common misconceptions

### 10.1. Thinking compact JSON has no whitespace anywhere

Whitespace inside strings is part of the value. Compact output only omits formatting whitespace around JSON tokens; it must never alter string content.

### 10.2. Thinking pretty JSON is more readable and therefore always better

Pretty JSON is convenient for humans, but makes output longer and multi-line. For APIs, centralized logs, or high-volume data exchange, consider payload size and how downstream systems process it.

### 10.3. Toggling INDENT_OUTPUT on the mapper per request

A shared mapper should not have its configuration changed per request. Create separate `ObjectWriter` instances to choose compact or pretty output.

### 10.4. Thinking pretty printing sorts properties

Indentation does not determine key order. If stable ordering is needed, configure property/map ordering separately; if canonical bytes are needed, use an appropriate canonicalization standard.

### 10.5. Comparing JSON strings in tests when only data matters

Two strings can differ in whitespace yet parse into the same structure. If the test is not verifying text formatting, compare `JsonNode` or deserialized Java objects. Only compare raw strings verbatim when whitespace, line breaks, or output order are truly part of the contract.

## 11. Jackson API selection table

| Need | Approach |
|---|---|
| Quickly write compact JSON with default mapper | `mapper.writeValueAsString(value)` |
| Write pretty JSON for a single call | `mapper.writerWithDefaultPrettyPrinter().writeValueAsString(value)` |
| Reuse a pretty output policy | Create an `ObjectWriter` using `writerWithDefaultPrettyPrinter()` |
| Reuse an explicit compact policy | `mapper.writer().without(SerializationFeature.INDENT_OUTPUT)` |
| All output from the mapper needs indentation | Enable `SerializationFeature.INDENT_OUTPUT` before the mapper is used |
| Need custom indentation | Create a `PrettyPrinter` and pass it to `mapper.writer(prettyPrinter)` |
| Need key ordering or canonical bytes | Configure ordering/canonicalization separately; a pretty printer does not solve this |

## 12. Takeaways

Compact JSON and pretty-printed JSON represent the same data, differing mainly in formatting whitespace. By default Jackson usually writes compact JSON; `writerWithDefaultPrettyPrinter()` creates a writer for readable output, while `SerializationFeature.INDENT_OUTPUT` can enable a pretty printing policy at the mapper level.

When an application needs both formats, keep the `ObjectMapper` configuration stable and create separate `ObjectWriter` instances for each purpose. Use compact JSON for machine-to-machine flows when small payloads are prioritized; use pretty JSON for fixtures, file exports, or diagnostics when humans need to inspect the structure. Do not confuse indentation with property ordering, sensitive data protection, or canonicalization for digital signatures.
