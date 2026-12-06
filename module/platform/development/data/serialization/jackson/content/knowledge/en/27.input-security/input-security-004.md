# Configuring StreamReadConstraints and StreamWriteConstraints by Version

JSON can contain very long strings, numbers with thousands of digits, or objects nested many levels deep. Although such payloads are sometimes syntactically valid, they still consume substantial application memory, CPU, or stack. When reading data from clients, message brokers, or external files, checking JSON syntax alone is not enough; the parser needs limits for structures that can cause abnormal resource growth.

Jackson Core provides two related configuration groups:

- **`StreamReadConstraints`** limits certain JSON characteristics when the parser reads input.
- **`StreamWriteConstraints`** limits certain JSON characteristics when the generator writes output.

The two groups were introduced at different points in the Jackson 2.x line. Therefore, configuration code must match the project's actual `jackson-core` version. This lesson covers version milestones, attaching constraints to `JsonFactory`, sharing the factory with `ObjectMapper`, choosing thresholds, and testing read/write limits.

## 1. Why Limit Reading and Writing JSON?

A small JSON document can contain a very deep structure:

```json
{
  "node": {
    "node": {
      "node": {
        "node": {
          "value": "end"
        }
      }
    }
  }
}
```

Another payload might contain a huge string or an unusually long numeric literal:

```json
{
  "description": "a string that could be millions of characters long...",
  "largeNumber": 123456789012345678901234567890
}
```

Cases to watch for:

- Overly deep nested objects/arrays can increase parser cost and risk stack exhaustion in other processing layers.
- Overly long string tokens can trigger large allocations when materialized as a `String`.
- Very long property names can increase memory and key-processing overhead.
- Overly long numeric literals can burn CPU when parsed into numbers.
- When writing output, an overly deep object graph forces the generator to maintain deep nesting state.
- Syntactically valid data can still exceed the resource limits acceptable to the application.

`StreamReadConstraints` and `StreamWriteConstraints` establish limits at the Jackson Core layer, close to where tokens are read or structures are written. They complement request, file, message, and timeout limits at other layers.

## 2. Distinguishing Read Constraints and Write Constraints

The two configuration groups have distinct responsibilities:

| Group | Applies When | Example Limits |
| --- | --- | --- |
| `StreamReadConstraints` | Reading JSON via parser | Nesting depth, string length, number length; some versions add property name limits |
| `StreamWriteConstraints` | Writing JSON via generator | Nesting depth of written structures |

Read flow:

```text
Input bytes / Reader
       │
       ▼
JsonFactory
       │
       ▼
JsonParser + StreamReadConstraints
       │
       ▼
JsonToken
       │
       ▼
ObjectMapper / ObjectReader
       │
       ▼
Java object
```

Write flow:

```text
Java object
       │
       ▼
ObjectMapper / ObjectWriter
       │
       ▼
JsonFactory
       │
       ▼
JsonGenerator + StreamWriteConstraints
       │
       ▼
Output bytes / Writer
```

Read configuration does not automatically limit writes and vice versa. If an application both receives and emits JSON, define both policies explicitly.

## 3. Version Milestones in Jackson 2.x and 3.x

An important detail is that not all minor versions of Jackson expose the same APIs.

| Version Line | Read Constraints | Write Constraints | Notes |
| --- | --- | --- | --- |
| Jackson 2.14 and earlier | No `StreamReadConstraints` API like newer releases | No `StreamWriteConstraints` | Examples using these two classes will not compile; upgrade or enforce controls at other layers |
| Jackson 2.15.x | Has `StreamReadConstraints` | No `StreamWriteConstraints` | Can configure read parsers via `JsonFactory` |
| Jackson 2.16.x and later in 2.x | Yes | Yes | Can configure both parser and generator |
| Jackson 3.x | Corresponding APIs in the new line | Corresponding APIs in the new line | Package namespaces and artifact coordinates change; consult documentation for that major version |

These milestones refer to Jackson Core. `jackson-databind` depends on `jackson-core`, so inspect the runtime version of Core rather than looking only at the version declared for Databind.

Minor releases can add new limit types or change builder APIs. For example, property name limits are not present in every older release. If you need a builder method beyond the basic limits in the examples, check the Javadoc for your exact version and let the compiler confirm the API exists.

**Do not mix `jackson-core`, `jackson-databind`, `jackson-annotations`, or datatype modules from incompatible versions.** Use the Jackson BOM or your project's dependency management to keep artifacts on the same release train.

## 4. Configuring StreamReadConstraints on Jackson 2.15+

`StreamReadConstraints` is built with a builder and attached to `JsonFactory`. The example below uses basic read limits available in Jackson 2.15:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

StreamReadConstraints readConstraints =
    StreamReadConstraints.builder()
        .maxNestingDepth(100)
        .maxNumberLength(128)
        .maxStringLength(1_000_000)
        .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(readConstraints)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

Meaning:

- `maxNestingDepth(100)`: limits the nesting depth of objects and arrays.
- `maxNumberLength(128)`: limits the length of numeric tokens.
- `maxStringLength(1_000_000)`: limits the length of string values read by the parser.

The numbers in the example are illustrative only. Real systems must choose limits based on the largest valid payload, data usage patterns, and resource budgets.

### 4.1. Attach Constraints Before Creating the Mapper

`ObjectMapper` uses the `JsonFactory` passed to its constructor. Therefore, configure the factory first, then construct the mapper:

```java
JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(readConstraints)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

Do not create a mapper with the default factory and assume calling a method on `ObjectReader` will alter parser limits. Constraints belong to the Core factory/parser layer, not a regular feature toggled for a single Java property.

If the mapper is shared across multiple requests, finish configuring the factory before exposing the mapper to concurrent use.

### 4.2. Using the Same Factory for Direct Parsers

If the application creates parsers directly instead of calling `ObjectMapper.readValue`, the configured factory still applies:

```java
try (JsonParser parser = factory.createParser(inputStream)) {
    while (parser.nextToken() != null) {
        // Consume tokens
    }
}
```

Likewise, an `ObjectMapper` created from that factory uses the same policy. That is why placing constraints on a shared factory for a protocol is preferable to ad-hoc configuration at call sites.

## 5. Limiting Property Names When Supported by Version

Property names are also input strings. Certain minor releases of Jackson 2.x add property name length configuration, typically exposed via a builder method such as `maxNameLength(...)`.

When the version's API supports it, it can be configured as:

```java
StreamReadConstraints readConstraints =
    StreamReadConstraints.builder()
        .maxNestingDepth(100)
        .maxNumberLength(128)
        .maxStringLength(1_000_000)
        .maxNameLength(256)
        .build();
```

Do not copy `maxNameLength(...)` into a project running a minor version that does not provide this method. Check Javadoc or verify with your IDE/compiler that the method is present.

Property name limits are especially helpful when the parser reads objects with many client- or partner-controlled keys. It does not limit the count of properties in an object; property count limits must be enforced at the schema, streaming/application logic layer, or via suitable payload limits.

## 6. Configuring StreamWriteConstraints in Jackson 2.16+

`StreamWriteConstraints` was added in the Jackson 2.x line starting in 2.16. Example:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamWriteConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

StreamWriteConstraints writeConstraints =
    StreamWriteConstraints.builder()
        .maxNestingDepth(100)
        .build();

JsonFactory factory = JsonFactory.builder()
    .streamWriteConstraints(writeConstraints)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

A key limit in write constraints is nesting depth when the generator writes objects/arrays. It prevents emitting output whose nesting exceeds the permitted threshold.

For example, a deeply nested object graph can exceed the limit during serialization:

```java
Map<String, Object> root = new LinkedHashMap<>();
Map<String, Object> child = new LinkedHashMap<>();

root.put("child", child);
child.put("child", Map.of("child", Map.of("value", "end")));

String json = mapper.writeValueAsString(root);
```

If the structure exceeds `maxNestingDepth`, the generator throws a constraint error instead of writing deeper.

`StreamWriteConstraints` does not cap total output bytes, property counts, the length of every string, or file sizes. Those limits must be enforced at serialization/application layers or the output destination.

## 7. Configuring Read and Write Together

With Jackson 2.16+, both constraint groups can be attached to the same `JsonFactory`:

```java
StreamReadConstraints readConstraints =
    StreamReadConstraints.builder()
        .maxNestingDepth(100)
        .maxNumberLength(128)
        .maxStringLength(1_000_000)
        .build();

StreamWriteConstraints writeConstraints =
    StreamWriteConstraints.builder()
        .maxNestingDepth(100)
        .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(readConstraints)
    .streamWriteConstraints(writeConstraints)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

All parsers/generators created from this factory use the corresponding policies.

You can register additional Databind modules after creating the mapper:

```java
mapper.registerModule(new JavaTimeModule());
```

Whether using `JsonMapper.builder(...)`, the `ObjectMapper` constructor, or a framework-injected factory, the principle stays the same: configure constraints on the exact `JsonFactory` the mapper actually uses.

## 8. Version Alignment: Avoid Calling Non-Existent APIs

A common build error is copying examples from newer Jackson docs into a project using an older Core version.

For example, a project using 2.15.x calling:

```java
StreamWriteConstraints.builder()
    .maxNestingDepth(100)
    .build();
```

will fail to compile because the 2.15 line does not provide `StreamWriteConstraints`.

Another situation is declaring a newer `jackson-databind` while dependency resolution brings an older `jackson-core` onto the runtime classpath. Code may compile against the IDE classpath yet run with mismatched class versions, causing `NoSuchMethodError`, `NoClassDefFoundError`, or inconsistent behavior.

Resolution checklist:

1. Check the actual `jackson-core` version.
2. Check the `jackson-databind` and `jackson-annotations` versions.
3. Inspect the dependency tree for dependencies pulling in older versions.
4. Use a BOM or dependency constraints to align versions.
5. Call only builder methods available in the chosen minor version.
6. Run tests on the real runtime classpath, not just compiled in the IDE.

### 8.1. Maven: Using the Jackson BOM

Example BOM declaration for the Jackson 2.x line:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.x.y</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

Replace `2.x.y` with a Jackson 2.x release selected and tested by the project. The BOM manages versions across the corresponding Jackson artifacts; do not declare unaligned individual versions for Core and Databind.

Check the dependency tree:

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core
```

### 8.2. Gradle: Using Platform

Example:

```kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.x.y"))
    implementation("com.fasterxml.jackson.core:jackson-databind")
}
```

If the project uses Groovy DSL, the corresponding syntax:

```groovy
dependencies {
    implementation platform("com.fasterxml.jackson:jackson-bom:2.x.y")
    implementation "com.fasterxml.jackson.core:jackson-databind"
}
```

Check the selected dependency:

```bash
./gradlew dependencyInsight --dependency jackson-core --configuration runtimeClasspath
```

If a framework manages the Jackson BOM, prefer following the version set supported by the framework. Do not upgrade `jackson-core` alone without verifying compatibility with Databind and related modules.

## 9. Global Default Constraints vs. Per-Factory Constraints

Jackson 2.x provides APIs to alter the default constraints used when creating new factories. API names may include:

- `StreamReadConstraints.overrideDefaultStreamReadConstraints(...)`
- `StreamWriteConstraints.overrideDefaultStreamWriteConstraints(...)`

These APIs exist only in the version lines corresponding to each constraint group. Verify your Core version before using them.

Illustrative example for a runtime having both APIs:

```java
StreamReadConstraints.overrideDefaultStreamReadConstraints(
    readConstraints
);

StreamWriteConstraints.overrideDefaultStreamWriteConstraints(
    writeConstraints
);
```

Global configuration has broad impact. It can affect `JsonFactory` instances created elsewhere in the same process, including mappers belonging to libraries or frameworks. It also makes results sensitive to initialization order if factories were created before defaults were overridden.

Therefore, prefer **per-factory configuration**:

- Public APIs have a dedicated factory with appropriate limits.
- Large file imports have a dedicated factory matching their format and budget.
- Message consumers have a dedicated factory if message contracts differ from HTTP.
- Tests create dedicated factories to verify limits without affecting other mappers.

Only use global defaults when the entire process genuinely needs the same policy and configuration is applied early during bootstrap.

## 10. How to Choose Thresholds

No single set of numbers suits every application. Thresholds should be grounded in valid data and actual resources.

| Constraint | Questions When Choosing Thresholds |
| --- | --- |
| `maxNestingDepth` | How many levels deep can a valid schema be? Are there tree-like nested objects/arrays? |
| `maxStringLength` | What is the largest valid string? Are there descriptions, text content, or encoded payloads? |
| `maxNumberLength` | How many characters long is the largest supported decimal or integer? |
| `maxNameLength` if present | How long is the longest property name in the schema? |
| `StreamWriteConstraints.maxNestingDepth` | How many levels deep can an object graph be when written? |

Guidelines:

- Start from the schema and real payloads; do not pick overly tiny thresholds just to feel "safe."
- Leave reasonable headroom for valid data growth.
- Avoid setting extremely large limits without justification.
- Apply the same policy across services sharing a protocol to avoid compatibility errors.
- Separate public input limits from internal import limits if the two flows have different needs.
- Monitor constraint exceptions to tell whether limits are blocking valid data; do not log raw sensitive payloads.

For example, an API receiving names, descriptions, and small metadata can use lower string limits than a document-ingestion service. A document-upload endpoint should not expand JSON string limits to hundreds of megabytes just because files are large; files should be transferred through a suitable upload mechanism.

## 11. Nesting Depth Is Not Element Count

`maxNestingDepth` controls the depth of object/array structures, not total node count or total property count.

Example A has shallow depth yet many elements:

```json
{
  "items": [
    1, 2, 3, 4, 5
  ]
}
```

Example B has few elements yet many nested levels:

```json
{
  "a": {
    "b": {
      "c": {
        "d": {
          "value": 1
        }
      }
    }
  }
}
```

The two payloads create different kinds of pressure. Nesting limits do not replace element count limits. If an API needs to limit item counts, check collection size in schema/application logic or process via streaming and stop when the threshold is exceeded.

Likewise, `maxStringLength` does not limit the combined length of all strings in a document. An object with thousands of small strings can still consume substantial memory. Total body size, property count, array element count, or message size must be limited at the appropriate layers.

## 12. StreamReadConstraints Does Not Replace HTTP Body Limits

`StreamReadConstraints` controls token/structure characteristics read by Jackson Core. It is not a total byte cap for an HTTP request.

A web application should enforce limits at multiple layers:

```text
HTTP / reverse proxy
  ├── request body byte limit
  ├── read timeout
  └── decompressed size limit if applicable
          │
          ▼
Jackson JsonFactory
  ├── maxNestingDepth
  ├── maxStringLength
  ├── maxNumberLength
  └── maxNameLength if supported by version
          │
          ▼
Application validation
  ├── element count
  ├── field count
  ├── domain rules
  └── authorization
```

Examples:

- A request can contain millions of small properties without violating string length.
- Each JSON string can fit within token limits while total body size remains huge due to many fields.
- If input is decompressed before reaching the parser, consider the post-decompression size.
- Parser constraints do not replace network timeouts, concurrent request caps, or memory budgets.

Configure limits at each layer matching the exact resource that layer controls.

## 13. StreamWriteConstraints Does Not Replace Output Size Limits

Write constraints mainly protect the generator from overly deep nesting. They do not automatically prevent a massive collection from producing JSON with millions of elements.

If output can grow very large:

- Paginate data before serializing.
- Use streaming instead of materializing the entire result into one large object graph.
- Limit element counts per the contract.
- Write to a destination with size limits or quota controls.
- Write to a temporary file and publish/rename upon completion if atomic output is required.

When the generator throws an exception partway through writing to an `OutputStream`, the file or network stream may already contain partial JSON. Do not assume output rolls back automatically.

For critical file exports, write to a temporary file on the same filesystem, close and verify success, and only then rename it to the final path. If serialization fails, remove the temporary file according to application policy.

## 14. Catching and Handling Constraint Errors

When a limit is exceeded, Jackson reports a stream constraint error. In Jackson 2.x, you may encounter `StreamConstraintsException` in package `com.fasterxml.jackson.core.exc`.

Example:

```java
import com.fasterxml.jackson.core.exc.StreamConstraintsException;

try {
    JsonNode root = mapper.readTree(json);
} catch (StreamConstraintsException ex) {
    // Convert to a controlled input/output error.
}
```

Do not catch every `JsonProcessingException` and return the same "invalid JSON" message. Distinguish:

- Malformed JSON syntax.
- Incorrect data types.
- Stream constraint violations.
- Source I/O errors.
- Mapping errors from constructors or custom deserializers.

In HTTP APIs, input constraint violations can be mapped to an appropriate request error, typically a 4xx response per application convention. For write errors during a response, the request may already be accepted and the output stream already started; handle it at the server/logging layer rather than attempting to write a second JSON error into an already broken stream.

Do not include stack traces or entire payloads in client responses. Log the constraint type, configured threshold, endpoint/message type, and correlation id; avoid logging sensitive content.

## 15. Testing Read Constraints

Test at least:

- JSON with depth within limits.
- JSON exceeding depth limits.
- String values within and above limits.
- Numeric tokens within and above limits.
- Overly long property names if the version supports `maxNameLength`.
- That the production factory/mapper actually enforces the expected constraints.

String test example:

```java
@Test
void rejectsStringLongerThanReadLimit() {
    StreamReadConstraints constraints =
        StreamReadConstraints.builder()
            .maxStringLength(8)
            .build();

    JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(constraints)
        .build();

    ObjectMapper mapper = new ObjectMapper(factory);

    assertThrows(
        StreamConstraintsException.class,
        () -> mapper.readTree("""
            {"value": "123456789"}
            """)
    );
}
```

Numeric length test example:

```java
@Test
void rejectsNumberLongerThanReadLimit() {
    StreamReadConstraints constraints =
        StreamReadConstraints.builder()
            .maxNumberLength(5)
            .build();

    ObjectMapper mapper = new ObjectMapper(
        JsonFactory.builder()
            .streamReadConstraints(constraints)
            .build()
    );

    assertThrows(
        StreamConstraintsException.class,
        () -> mapper.readTree("""
            {"value": 123456789}
            """)
    );
}
```

### 15.1. Testing Depth

Generate JSON nested deeper than the limit and confirm the parser rejects it. When testing exact boundary counts, verify how your specific Jackson version counts root/container depth; do not write tests based purely on guesses about off-by-one behavior.

You can write a small test helper to generate nested JSON to a fixed level, keeping the test input small and readable.

## 16. Testing Write Constraints

Test output with an object graph nested deeper than the limit:

```java
@Test
void rejectsObjectGraphDeeperThanWriteLimit() {
    StreamWriteConstraints constraints =
        StreamWriteConstraints.builder()
            .maxNestingDepth(2)
            .build();

    ObjectMapper mapper = new ObjectMapper(
        JsonFactory.builder()
            .streamWriteConstraints(constraints)
            .build()
    );

    Map<String, Object> root = Map.of(
        "a",
        Map.of(
            "b",
            Map.of("c", "value")
        )
    );

    assertThrows(
        StreamConstraintsException.class,
        () -> mapper.writeValueAsString(root)
    );
}
```

This test only applies in Core versions providing `StreamWriteConstraints`.

Also include tests for structures within limits to avoid overly strict settings breaking valid data. Do not test only rejection cases.

### 16.1. Output Streams May Contain Partial Data

When using `StringWriter`, `ByteArrayOutputStream`, or files, partial output may already exist after an exception. Verify the behavior the application needs to handle, especially for file exports or streaming responses.

Do not expect production code to write another JSON error payload into the same output stream after the generator has failed. Use temporary files, bounded buffers, or error handling before sending the body if complete output guarantees are needed.

## 17. Choosing Factories Per Data Flow

An application may require multiple policies:

```java
JsonFactory publicApiFactory = JsonFactory.builder()
    .streamReadConstraints(
        StreamReadConstraints.builder()
            .maxNestingDepth(80)
            .maxNumberLength(128)
            .maxStringLength(256_000)
            .build()
    )
    .build();

JsonFactory importFactory = JsonFactory.builder()
    .streamReadConstraints(
        StreamReadConstraints.builder()
            .maxNestingDepth(150)
            .maxNumberLength(256)
            .maxStringLength(2_000_000)
            .build()
    )
    .build();
```

This pattern illustrates separating policies. Import limits do not inherently have to be higher; set different values only when requirements and resource budgets are confirmed.

Create corresponding mappers:

```java
ObjectMapper publicApiMapper = new ObjectMapper(publicApiFactory);
ObjectMapper importMapper = new ObjectMapper(importFactory);
```

Do not use an import mapper with very loose limits to parse public HTTP requests just because sharing is convenient. Bind each mapper/factory to a clear trust boundary and data contract.

## 18. Using JsonFactory, ObjectMapper, and ObjectReader Directly

The APIs operate at different layers:

| API | Role | Changes Stream Constraints? |
| --- | --- | --- |
| `StreamReadConstraints.builder()` | Creates read policy | Yes, constructs configuration |
| `StreamWriteConstraints.builder()` | Creates write policy | Yes, constructs configuration |
| `JsonFactory.builder()` | Attaches policies to the factory | Yes |
| `ObjectMapper(JsonFactory)` | Creates a mapper using that factory | Uses the factory's policies |
| `ObjectReader` | Configures how a type is bound/read | Does not replace factory constraints |
| `ObjectWriter` | Configures how a type is serialized/written | Does not replace factory constraints |
| `JsonParser` | Reads tokens | Uses read constraints of the factory that created it |
| `JsonGenerator` | Writes tokens | Uses write constraints of the factory that created it |

This helps avoid the misconception that limits can be loosened for a single call via `ObjectReader.with(...)` or `ObjectWriter.with(...)` like some `DeserializationFeature`/`SerializationFeature` flags. Stream constraints belong to the factory.

If two flows need different policies, create two separately configured factories/mappers rather than mutating global defaults on each request.

## 19. Common Configuration Errors and Limitations

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `StreamReadConstraints` not found | `jackson-core` is too old | Use Core 2.15+ or upgrade Jackson consistently |
| `StreamWriteConstraints` not found | Using Core earlier than 2.16 | Use Core 2.16+ or validate structure before writing |
| Builder method does not exist | Method belongs to a newer minor version | Check Javadoc for the exact Core version |
| Configuration present but ineffective | Mapper uses a different `JsonFactory` | Verify the exact factory passed into the mapper |
| Compiles in IDE but runtime fails with class/method error | Core and Databind version mismatch | Use the BOM and inspect the dependency tree |
| Only direct parsers are limited, other mappers are not | Parsers created from different factories | Use uniformly configured factories per flow |
| Input with many small elements is still huge | Nesting/string/number limits do not cap total document | Limit body bytes, element counts, and total resources at other layers |
| Large JSON output can still be written | Write constraints do not limit total output bytes | Paginate, stream, and enforce output size controls |
| Partial output file left after exception | Generator wrote data before failing | Write to a temp file then publish on success |
| Global config alters other mappers | Default override affects factories broadly | Prefer per-factory configuration |
| Upgrading Jackson changes behavior | Defaults or constraints API differ across minor versions | Pin the BOM, read release notes, and run contract/security tests |

## 20. Version-Aware Rollout Process

When adding constraints to a project:

1. Identify the compile-time and runtime major/minor version of `jackson-core`.
2. Verify `jackson-databind`, `jackson-annotations`, and related modules are on the same release train.
3. If Core is below 2.15, `StreamReadConstraints` is not yet available; plan an upgrade or apply limits at the transport/application layer in the meantime.
4. For Core 2.15, configure read constraints on `JsonFactory`.
5. For Core 2.16+, also configure write constraints if nesting depth must be bounded during serialization.
6. Use extra builder methods only when supported by the specific version.
7. Prefer per-factory configuration; change global defaults only for process-wide reasons.
8. Select thresholds based on schemas and the largest valid payloads.
9. Add limits on total body size, element counts, timeouts, and output sizes at appropriate layers.
10. Test both within-limit and out-of-limit inputs and outputs.
11. Verify exception mapping and partial output handling.
12. Confirm the application actually uses the configured factory.

If upgrading from Jackson 2.x to 3.x, consult the migration guide for that major version. The `com.fasterxml.jackson.*` imports in this lesson are for Jackson 2.x; do not retain package imports mechanically when moving to a new major version.

## 21. Comprehensive Practice Exercise

Build a small application that reads and writes JSON with Jackson.

### Part A — Read Configuration

1. Verify the `jackson-core` version.
2. Create `StreamReadConstraints` with suitable nesting, string, and number limits.
3. Attach them to a `JsonFactory`.
4. Create an `ObjectMapper` from that factory.
5. Read valid JSON and confirm success.
6. Read JSON with an overly long string and verify `StreamConstraintsException`.
7. Read an overly long numeric literal and verify rejection.
8. Construct JSON nested past the limit and check the error.
9. If your version supports `maxNameLength`, test overly long property names.

### Part B — Write Configuration

1. Use Jackson Core 2.16+.
2. Create `StreamWriteConstraints` with a nesting limit.
3. Attach them to `JsonFactory`.
4. Serialize an object graph within the limit.
5. Serialize an object graph exceeding the limit and verify the error.
6. Inspect that the output destination may hold partial data after the exception.
7. For file exports, write to a temporary file and rename only after serialization succeeds.

### Part C — Version and Dependency Verification

1. Declare the Jackson BOM.
2. Inspect the dependency tree to confirm Core and Databind alignment.
3. Compile the read constraints code against 2.15+.
4. Test write constraints against 2.16+.
5. Document which builder methods are supported by the project's version.
6. If testing a new major version, update package imports and migrate per its documentation.

### Part D — Multi-Layer Defense Verification

1. Set HTTP body byte limits.
2. Set request read timeouts.
3. Keep read constraints for nesting, strings, and numbers.
4. Limit element counts at the application/schema layer.
5. Limit output sizes or paginate results.
6. Log the constraint exception type and correlation id without logging full sensitive payloads.

The exercise is complete when you can explain which limits are enforced at JsonFactory, which belong to HTTP/application layers, and how to pick the right APIs for the actual Jackson version.

## 22. Key Principles to Remember

- `StreamReadConstraints` protects JSON reading; `StreamWriteConstraints` controls certain aspects when writing JSON.
- Jackson 2.15+ includes read constraints; write constraints arrive in Jackson 2.16 in the 2.x line.
- Check the actual `jackson-core` version, not only the directly declared Databind version.
- Configure constraints on `JsonFactory` before creating `ObjectMapper`.
- Every parser/generator created from a factory inherits that factory's corresponding policies.
- `maxNestingDepth`, `maxStringLength`, and `maxNumberLength` bound different characteristics.
- Additional builder methods, such as property name limits, depend on minor versions.
- `ObjectReader`/`ObjectWriter` do not override factory constraints.
- Prefer per-factory configuration; global defaults have broad side effects.
- Use the Jackson BOM to avoid Core, Databind, and module version skew.
- Nesting limits do not bound element counts or total body bytes.
- Read constraints do not replace HTTP body limits, timeouts, decompression limits, or validation.
- Write constraints do not bound total output size; streaming, paging, and quotas remain necessary.
- When writing fails, the output stream/file may already contain partial data.
- Test valid cases, out-of-limit cases, the real runtime factory, and post-exception behavior.

Determine the Jackson version first, then apply read/write constraints on the exact `JsonFactory` for each data flow. Combine parser/generator limits with HTTP, application, and output-destination limits to control resources right where they are consumed.
