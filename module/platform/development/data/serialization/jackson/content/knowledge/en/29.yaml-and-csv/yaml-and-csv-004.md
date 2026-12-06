# Resource Limits When Reading Untrusted YAML Data

YAML is often chosen for configuration files, manifests, import data, and inter-system exchange because it is easier to read than JSON. However, a YAML file supplied by a user or external system is still untrusted input. A document can be syntactically valid yet contain extremely long strings, overly deep nesting, massive element counts, numerous anchors/aliases, or multiple consecutive documents. If an application reads all data into memory without limits, even a small or moderate payload can consume abnormal CPU, heap, and processing time.

The Jackson XML module is unrelated to YAML; to read YAML with Jackson, you need `jackson-dataformat-yaml` and `YAMLMapper`/`YAMLFactory` (or an `ObjectMapper` built from `YAMLFactory`). This module uses a SnakeYAML-based parser to translate YAML into tokens that Jackson Databind can map to Java types. Therefore, it is necessary to understand limits at the YAML/SnakeYAML parser level, Jackson Core token limits, and application-layer limits.

This lesson focuses on controlling resources when reading untrusted YAML. Examples use Jackson 2.x and SnakeYAML 2.x; builder APIs and limits may vary by version. Align Jackson versions via a BOM and check the actual SnakeYAML version in the dependency tree before applying configurations.

## 1. Sources of resource consumption in YAML

YAML has several features that make reading data more complex than a simple JSON document:

- **Large scalars:** a string, block scalar, or number can be very long.
- **Deep nesting:** mappings and sequences can be nested many levels deep.
- **Large collections:** a sequence can contain millions of items; a mapping can have very many keys.
- **Anchors and aliases:** a node can be anchored and then referenced multiple times.
- **Recursive references:** aliases can create cyclic reference structures in certain YAML forms.
- **Multiple documents:** a stream can contain multiple YAML documents separated by `---`.
- **Data types and tags:** YAML has scalar resolution and tag metadata; applications may apply custom binding or polymorphic typing after the parser emits tokens.

Example of a syntactically valid YAML document containing a large sequence:

```yaml
items:
  - id: 1
    name: first
  - id: 2
    name: second
  # Could continue with very many items.
```

Or deep nesting:

```yaml
root:
  child:
    child:
      child:
        child:
          value: deep
```

Or anchors/aliases:

```yaml
defaults: &defaults
  timeout: 10
  retries: 3

serviceA:
  <<: *defaults

serviceB:
  <<: *defaults
```

Anchors/aliases are a valid YAML feature and useful for avoiding repeated configuration. However, without limiting the number of aliases and data size, the parser may have to process a node graph far more complex than its raw textual appearance.

## 2. Dividing the limit layers

No single Jackson option limits the entire cost of reading YAML. Multiple layers must be combined:

| Layer | Limits to set | Example mechanism |
|---|---|---|
| HTTP/API ingress | Total body bytes, timeout, send rate | Gateway, HTTP server, framework request limit |
| YAML parser | Total code points, collection aliases, nesting depth, duplicate keys | SnakeYAML `LoaderOptions` |
| Jackson Core | Token depth, string/number length | `StreamReadConstraints` if module/version supports |
| Jackson Databind | Target type, subtypes, trailing tokens, unknown properties | Concrete DTOs and `DeserializationFeature` |
| Application | Record count, key count, batch size, processing time | Streaming, counters, backpressure, and validation |
| Runtime infrastructure | Heap, CPU, concurrency, quota | Container limits, thread pool, rate limit |

These layers complement one another. For instance, `@Size(max = 500)` validates a list after Jackson creates it; it does not prevent the parser from building a list of millions of elements before validation runs. To limit before materializing, you must bound the body or read via streaming and stop when the record count is exceeded.

## 3. Configuring SnakeYAML's `LoaderOptions`

Jackson YAML uses SnakeYAML to parse YAML syntax. `LoaderOptions` provides critical parser limits.

```java
import org.yaml.snakeyaml.LoaderOptions;

LoaderOptions loaderOptions = new LoaderOptions();
loaderOptions.setCodePointLimit(1_000_000);
loaderOptions.setMaxAliasesForCollections(20);
loaderOptions.setNestingDepthLimit(60);
loaderOptions.setAllowDuplicateKeys(false);
loaderOptions.setAllowRecursiveKeys(false);
```

Meaning of the options:

- `setCodePointLimit(...)`: limits the number of Unicode code points processed by the parser in the stream. This is not an HTTP body byte limit.
- `setMaxAliasesForCollections(...)`: limits the number of aliases referencing collections accepted by the parser. Smaller values reduce the attack surface via anchors/aliases; choose based on the application's valid files.
- `setNestingDepthLimit(...)`: limits YAML nesting depth in SnakeYAML versions that provide this API.
- `setAllowDuplicateKeys(false)`: rejects mappings with duplicate keys.
- `setAllowRecursiveKeys(false)`: disallows recursive keys in YAML mappings.

Setters like `setNestingDepthLimit` depend on the SnakeYAML version. If a project uses an older version lacking the corresponding API, upgrade to a version supported by Jackson YAML or apply alternative limits at the parser/application layer; do not silence compile errors by removing all limits.

### 3.1. Why a code point limit does not replace a body byte limit

`codePointLimit` counts text content by Unicode code points at the parser layer. HTTP bodies are transmitted in bytes and may use UTF-8 or other encodings. One million code points is not synonymous with one million bytes; a Unicode character can occupy multiple bytes in UTF-8.

Furthermore, if the server has already buffered the body into a `byte[]` or `String` before Jackson reads it, parser limits do not prevent the initial buffering cost. Therefore, always enforce byte limits at ingress/server first, and then use `codePointLimit` to protect the parser.

### 3.2. Choosing an alias limit based on real needs

Aliases are a normal YAML feature. It is not strictly necessary to ban them entirely if valid configuration files use anchors/aliases. However, set a threshold low enough to cover actual needs.

For example, an internal config file with only a few anchors can use a small threshold. An import file sent by a partner might not need aliases; in that case, set a very low threshold or zero according to the semantics of the SnakeYAML version in use. Verify the behavior of zero in your specific version with a test, as you should not assume 0 always means "no aliases" in every API.

## 4. Attaching `LoaderOptions` to `YAMLFactory`

Jackson YAML lets you provide `LoaderOptions` when building `YAMLFactory`:

```java
import com.fasterxml.jackson.dataformat.yaml.YAMLFactory;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.yaml.snakeyaml.LoaderOptions;

LoaderOptions loaderOptions = new LoaderOptions();
loaderOptions.setCodePointLimit(1_000_000);
loaderOptions.setMaxAliasesForCollections(20);
loaderOptions.setNestingDepthLimit(60);
loaderOptions.setAllowDuplicateKeys(false);

YAMLFactory yamlFactory = YAMLFactory.builder()
        .loaderOptions(loaderOptions)
        .build();

ObjectMapper yamlMapper = new ObjectMapper(yamlFactory);
```

From here, `yamlMapper` reads YAML through the configured factory:

```java
ImportManifest manifest = yamlMapper.readValue(yamlText, ImportManifest.class);
```

The important point is that `LoaderOptions` must be attached to the exact `YAMLFactory` that the mapper actually uses. Creating a separate `LoaderOptions` without passing it to the factory will not change parser behavior.

### 4.1. Using `YAMLMapper.builder()` if provided by the version

Some Jackson YAML versions have a dedicated builder for `YAMLMapper`. Equivalent configuration can be done via the factory or mapper builder depending on API version. If unsure whether the project's version builder supports `loaderOptions`, the clear approach is creating a `YAMLFactory` with options and passing it to `ObjectMapper` as shown above.

### 4.2. Finish configuration before sharing the mapper

`ObjectMapper` is designed to be reused after configuration is complete. Create the factory, attach `LoaderOptions`, and configure modules and features at startup. Do not change parser options per request on a shared mapper.

If two integrations have different limits, create separate mappers/factories for each boundary or use separate readers for Databind features configurable per read. Do not reuse the same mapper while continually swapping factories/options.

## 5. Combining Jackson Core's `StreamReadConstraints`

SnakeYAML `LoaderOptions` controls YAML-specific characteristics. Jackson Core has `StreamReadConstraints` to limit token depth and string/number lengths at the parser layer in supporting versions.

```java
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.dataformat.yaml.YAMLFactory;

StreamReadConstraints readConstraints = StreamReadConstraints.builder()
        .maxNestingDepth(60)
        .maxStringLength(200_000)
        .maxNumberLength(1_000)
        .build();

YAMLFactory yamlFactory = YAMLFactory.builder()
        .loaderOptions(loaderOptions)
        .streamReadConstraints(readConstraints)
        .build();
```

Meaning of the limits:

- `maxNestingDepth`: limits nesting in the Jackson token parser.
- `maxStringLength`: limits string token length.
- `maxNumberLength`: limits number token length.

Both SnakeYAML and Jackson limits should be used when supported by the version/module. The two sit at different layers; some YAML constructs may be stopped by SnakeYAML before becoming Jackson tokens. Test on the exact `YAMLFactory` and version in use to confirm limits are enforced as expected.

Do not confuse `maxStringLength` with total document size. A YAML document can contain thousands of strings, each smaller than the limit, while total bytes remain very large.

## 6. Limiting body bytes at ingress

The parser only starts protecting data after the application hands the stream to Jackson. To prevent oversized payloads from consuming memory before parsing, enforce limits at:

- Reverse proxy or API gateway.
- HTTP server and request-handling framework.
- Multipart/file upload handler if YAML comes from a file.
- Message consumer if YAML arrives via a broker.
- Bounded stream when the application reads files or streams directly.

Do not rely solely on `Content-Length`: requests can be sent using chunked encoding or through an intermediary that does not provide a reliable length. The server must enforce a limit on the actual bytes received/read.

Example ingress policies might be:

| Data type | Example limit to decide |
|---|---|
| Small API config | A few hundred KB or threshold per schema |
| Import file | Explicit MB limit per business requirement |
| Event message | Per-message size limit at producer/broker/consumer |
| Large batch | Split into smaller batches or use a streaming protocol |

Numbers must derive from the largest valid payload, concurrent request volume, and the application's memory budget. No single byte threshold fits every system.

## 7. Anchors and aliases: limiting before graph processing

YAML allows defining anchors with `&name` and referencing them with `*name`:

```yaml
defaults: &defaults
  timeout: 10
  retries: 3

workerA:
  config: *defaults

workerB:
  config: *defaults
```

This is a valid way to reuse nodes. However, an untrusted payload can exploit aliases to force the parser to process numerous references and complex repeated structures.

SnakeYAML provides `maxAliasesForCollections` in `LoaderOptions` to limit aliases referencing collections. Configuration:

```java
LoaderOptions options = new LoaderOptions();
options.setMaxAliasesForCollections(10);
```

This threshold should be chosen according to real needs. If valid YAML files do not use aliases, consider forbidding aliases per the documented semantics of the SnakeYAML version in use. If internal configuration files need anchors, allow a small number and cover them with tests.

### 7.1. Alias limit is not a total node limit

The alias limit controls only one aspect of YAML. It does not limit total mapping entries, total scalars, or total items in a sequence. A file using no aliases can still contain a massive collection.

Therefore, combine body byte limits, code point limits, nesting depth, and application-layer record limits.

### 7.2. Recursive aliases and cyclic graphs

YAML can describe circular references through anchors/aliases in structures allowed by the parser. Do not assume every cyclic object graph fits DTOs or domain models.

If the application does not need recursive structures, reject inappropriate structures or switch to a schema that disallows cycles. If support is needed, explicitly define node limits, depth limits, and how Jackson binding represents references; do not allow arbitrary graphs to penetrate deep into business logic.

## 8. Limiting nesting depth

Deep nesting can increase parser, binder, and validator overhead. A YAML payload can nest mappings/sequences many levels deep even when total bytes are not large.

Set the limit in SnakeYAML:

```java
options.setNestingDepthLimit(50);
```

And, when supported by the parser version, set the Jackson Core limit:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
        .maxNestingDepth(50)
        .build();
```

The two limits should not be treated as the exact same internal measurement. SnakeYAML controls nesting during YAML syntax analysis; Jackson Core controls token nesting during reading. YAML constructs such as anchors/aliases, document boundaries, and how the parser emits tokens can make the two measurements not strictly equivalent.

Choose a threshold sufficient for valid schemas and test both a payload just below the threshold and one exceeding it. If a business structure only needs 4–5 levels, there is no reason to allow thousands of levels.

## 9. Limiting strings and numbers

YAML scalars can be plain scalars, quoted scalars, or block scalars. A text field can span many lines:

```yaml
description: |
  This is multiline content.
  It could continue for a very long time.
```

Jackson's `maxStringLength` and SnakeYAML's `codePointLimit` help curb some large scalar cases. `maxNumberLength` helps prevent numbers with hundreds of thousands of digits from exhausting parser/binder resources.

Example:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
        .maxStringLength(100_000)
        .maxNumberLength(500)
        .build();
```

Beyond parser limits, DTOs should carry business constraints:

```java
public record ImportRow(
        @NotBlank @Size(max = 80) String code,
        @Size(max = 2_000) String description,
        @PositiveOrZero Long amount) {
}
```

Parser limits protect general reading; Bean Validation ensures fields have valid sizes for the use case. The two layers serve different goals.

## 10. Rejecting duplicate mapping keys

YAML mappings can contain duplicate keys:

```yaml
role: user
role: admin
```

If the parser allows duplicate keys, which value is kept can depend on implementation or configuration. A gateway, validator, and service might interpret the payload differently if each component handles duplicate keys differently.

Set:

```java
options.setAllowDuplicateKeys(false);
```

With that, the parser rejects mappings with duplicate keys per the behavior of the SnakeYAML version in use. This is suitable for many configurations and business payloads where each key has a unique meaning.

Do not rely on "first value" or "last value" ordering to decide data. If a schema genuinely needs to represent multiple values under one name, use a sequence:

```yaml
roles:
  - user
  - admin
```

## 11. Multi-document YAML: limiting document count

A YAML stream can contain multiple documents separated by `---`:

```yaml
---
name: first
---
name: second
```

An endpoint might accept strictly one document; an import file might intentionally contain multiple record documents. An explicit contract must be defined.

If only one document is accepted, use a reader/feature that checks trailing content appropriate for your Jackson YAML version and test with multiple documents. `FAIL_ON_TRAILING_TOKENS` can help detect extra tokens after the read value when the parser exposes them as trailing tokens; verify behavior with multi-document YAML on the specific version.

If multiple documents are accepted, read them sequentially and set a limit on the number of documents:

```java
ObjectReader documentReader = mapper.readerFor(ImportDocument.class);

int documentCount = 0;
try (MappingIterator<ImportDocument> documents =
             documentReader.readValues(inputStream)) {
    while (documents.hasNextValue()) {
        if (++documentCount > MAX_DOCUMENTS) {
            throw new PayloadLimitException("Too many YAML documents");
        }

        ImportDocument document = documents.nextValue();
        process(document);
    }
}
```

Whether `readValues()` splits YAML documents as intended depends on the parser/module version; write integration tests with `---` separators, empty documents, and `...` end markers. If a protocol requires strict framing, use explicit YAML parser/StAX-like event boundaries rather than relying on assumptions about sequences.

## 12. Limiting total elements in a sequence

A YAML sequence can be very large:

```yaml
items:
  - code: A
  - code: B
  - code: C
```

`@Size(max = 500)` on `List<Item>` is only checked after Jackson has constructed the list. For large files, stream item by item or process in batches.

Example of a top-level YAML sequence:

```yaml
- code: A
  quantity: 1
- code: B
  quantity: 2
```

Items can be read individually via `JsonParser`:

```java
try (JsonParser parser = yamlFactory.createParser(inputStream)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new InvalidYamlShapeException("Expected a top-level sequence");
    }

    int count = 0;
    while (parser.nextToken() != JsonToken.END_ARRAY) {
        if (++count > MAX_ITEMS) {
            throw new PayloadLimitException("Too many YAML items");
        }

        ImportItem item = mapper.readValue(parser, ImportItem.class);
        validate(item);
        process(item);
    }
}
```

When the parser is positioned at the start token of an item, `readValue(parser, ImportItem.class)` reads the current item. The loop continues with the next token. The example illustrates a top-level sequence; if YAML has a root mapping with an `items` property, handle the field name and START_ARRAY accordingly.

Streaming avoids holding the entire list in the heap. However, `process()` must also have backpressure or batch limits. If every item is appended to an unbounded accumulator list, the application can still run out of memory.

## 13. Limiting the number of keys in a mapping

A mapping can have very many keys even when each key/value is small. SnakeYAML's `LoaderOptions` code point limit bounds total text, but does not replace a business limit on entry counts.

With a fixed DTO, Jackson only binds declared properties; a strict unknown-property policy can reject unknown keys. However, if a model uses `Map<String, Object>` or `Map<String, JsonNode>`, every key may be retained.

For extension maps, check after binding:

```java
if (metadata.size() > MAX_METADATA_KEYS) {
    throw new PayloadLimitException("Too many metadata entries");
}
```

If a map can be huge, checking after binding is still too late. Stream mapping entries or use a custom deserializer with a counter that stops immediately upon exceeding the limit. Do not accept unbounded dynamic maps merely because the parser has a code point limit.

## 14. Using concrete DTOs and avoiding overly broad target types

Reading YAML into `Object`, `Map<String, Object>`, or a model with unnecessary properties reduces schema control and increases object allocation.

Prefer DTOs that express the contract:

```java
public record ServiceConfig(
        @NotBlank @Size(max = 60) String name,
        @Min(1) @Max(30) int timeoutSeconds,
        @Size(max = 20) List<@NotBlank String> endpoints) {
}
```

Deserialize:

```java
ServiceConfig config = mapper.readValue(yamlInput, ServiceConfig.class);
```

A concrete DTO tells Jackson the target types and lets the application control accepted properties. After binding, run Bean Validation and business rule checks.

If flexible YAML is required, use `JsonNode` or `Map<String, JsonNode>` within a bounded extension region. Avoid letting the payload decide which Java class to instantiate.

## 15. Controlling polymorphic typing when reading YAML

YAML has tag syntax such as `!custom` or URI-based tags. Jackson YAML translates parser data into Databind tokens; do not mistake YAML tags for a safe mechanism for selecting Java classes.

If a model uses polymorphic deserialization, use logical type IDs with a subtype allowlist:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = HttpSource.class, name = "http"),
        @JsonSubTypes.Type(value = FileSource.class, name = "file")
})
public interface SourceConfig {
}
```

YAML:

```yaml
kind: http
url: https://example.test/data
```

Do not enable broad default typing or allow arbitrary class names from untrusted YAML. Keep `FAIL_ON_INVALID_SUBTYPE` enabled so unsupported type IDs are rejected.

If the application uses SnakeYAML directly to construct objects rather than just via Jackson's YAML parser, choose a safe constructor like `SafeConstructor` for untrusted data and do not use constructors that allow arbitrary Java class tags. Using SnakeYAML directly differs from Jackson Databind; evaluate the exact code path running.

## 16. Distinguishing the YAML parser from SnakeYAML object construction

`jackson-dataformat-yaml` uses SnakeYAML at the parser layer to read YAML structure, and then Jackson Databind maps tokens to target Java types. This is not the same as calling `new Yaml().load(...)` directly so SnakeYAML builds objects via its own constructors.

If the codebase uses both approaches, evaluate them separately:

**Jackson YAML:**

```java
YAMLFactory factory = YAMLFactory.builder()
        .loaderOptions(options)
        .build();
ObjectMapper mapper = new ObjectMapper(factory);
Config config = mapper.readValue(input, Config.class);
```

**Direct SnakeYAML:**

```java
LoaderOptions options = new LoaderOptions();
options.setCodePointLimit(1_000_000);
options.setMaxAliasesForCollections(20);

Yaml yaml = new Yaml(new SafeConstructor(options));
Object data = yaml.load(input);
```

With direct SnakeYAML, `SafeConstructor` restricts built objects to the library's safe set. After receiving an `Object`/map/list, the application must still check types and schema. Do not replace `SafeConstructor` with a general constructor for external data just to instantiate arbitrary classes.

Do not mix the two APIs in the same example or assume configuring `LoaderOptions` on a `Yaml` instance automatically affects another `YAMLFactory`. Each parser instance must receive its own options.

## 17. Controlling duplicate keys and merge keys

YAML can use the merge key `<<` to inherit mappings from an anchor:

```yaml
defaults: &defaults
  timeout: 10
  retries: 3

service:
  <<: *defaults
  timeout: 20
```

Merge keys can produce a final mapping result that differs from simply reading lines of text. When using merge keys, understand how your parser version handles precedence and duplicate keys.

`setAllowDuplicateKeys(false)` helps reject duplicate mapping keys per the parser. However, merge key semantics may have specific rules in SnakeYAML; test cases where a key is inherited and then overridden.

If the application does not need merge keys or anchors, consider rejecting those structures via parser policy or schema. A simple YAML subset is usually easier to validate and operate safely than an unnecessary full dialect.

## 18. Controlling YAML scalar resolution

YAML can interpret plain scalars according to the parser's resolver rules. Strings like `true`, `false`, certain number forms, dates, or YAML 1.1-style values may be recognized differently than expected if unquoted.

Example:

```yaml
enabled: yes
code: 0012
date: 2026-11-12
```

Depending on the YAML version/resolver and SnakeYAML version, plain scalars may be tokenized as booleans, numbers, or other scalar types instead of plain strings. If a field is an identifier, quote it to explicitly indicate a string:

```yaml
enabled: true
code: "0012"
date: "2026-11-12"
```

Do not rely on the default resolver to safeguard data types. DTOs, coercion policies, and tests must verify that tokens map properly. In particular, codes with leading zeros should usually be strings, not integers.

## 19. Limiting time and concurrency

Parser limits do not prevent every form of CPU consumption. Some payloads with many small nodes, many mappings, or expensive custom validation can still take a long time to process.

Combine:

- HTTP/read timeouts and request deadlines.
- Rate limits per client/tenant.
- Limits on concurrent YAML parses.
- Thread pools with bounded queues.
- Record/batch size limits.
- Limits on database queries or external calls after parsing.
- Circuit breakers and downstream quotas if needed.

Do not run unbounded file parsing on critical request threads if data can be large. For import jobs, use worker pools with explicit concurrency and queue sizes; reject or quarantine files that exceed limits.

## 20. Avoid materializing the entire file unnecessarily

For small files, `readValue()` into a DTO can be simple and appropriate. For large files, read via streaming by record/document and process in chunks.

Compare:

```java
List<ImportRow> rows = mapper.readValue(
        input,
        new TypeReference<List<ImportRow>>() {}
);
processAll(rows);
```

With this approach, the entire list and object graph are held in the heap.

Streaming:

```java
try (JsonParser parser = yamlFactory.createParser(input)) {
    // Read tokens and deserialize item by item, then process/write in batches.
}
```

Streaming reduces the amount of data kept simultaneously, but requires designing per-record error handling, transactions/batches, and backpressure. If the application stores all results or all errors in an unbounded list, heap usage can still grow uncontrollably.

## 21. Limiting accumulated validation errors

A large import file can contain very many invalid records. If the application stores every `ConstraintViolation` and every raw value in a collection, the error report itself can become a source of memory exhaustion.

Set limits on:

- Maximum errors stored in a response or report.
- Maximum records processed in a batch.
- Error message size.
- Number of input characters retained for diagnostics.

For example, the application can count total errors while retaining only the first 100 errors:

```java
long totalErrors = 0;
List<ImportError> firstErrors = new ArrayList<>();

for (ImportRow row : rows) {
    List<ImportError> errors = validateRow(row);
    if (!errors.isEmpty()) {
        totalErrors += errors.size();
        if (firstErrors.size() < 100) {
            firstErrors.addAll(errors.stream()
                    .limit(100 - firstErrors.size())
                    .toList());
        }
    }
}
```

In a streaming pipeline, update counters and reports per batch instead of keeping all records/errors. Never write raw secret content into error reports.

## 22. Do not let post-binding validation be the sole limit

Bean Validation is useful for constraints on DTOs:

```java
public record ImportConfig(
        @NotBlank @Size(max = 80) String name,
        @Size(max = 100) List<@Valid EndpointConfig> endpoints) {
}
```

However, these constraints run after Jackson creates objects. Therefore:

- `@Size(max = 100)` does not stop the parser from reading a sequence of one million items before validation.
- `@Size(max = 80)` does not replace parser string limits if a scalar can be huge.
- `@Max` does not limit digit counts before a number is parsed if the parser lacks `maxNumberLength`.
- Nested validation does not replace a nesting depth limit.

Enforce limits as early as possible at the byte-ingestion and parser layers; use Bean Validation to check data rules after binding.

## 23. Strict YAML mapper configuration for external data

An illustrative configuration combining parser and Databind layers:

```java
LoaderOptions loaderOptions = new LoaderOptions();
loaderOptions.setCodePointLimit(1_000_000);
loaderOptions.setMaxAliasesForCollections(20);
loaderOptions.setNestingDepthLimit(50);
loaderOptions.setAllowDuplicateKeys(false);
loaderOptions.setAllowRecursiveKeys(false);

StreamReadConstraints readConstraints = StreamReadConstraints.builder()
        .maxNestingDepth(50)
        .maxStringLength(100_000)
        .maxNumberLength(500)
        .build();

YAMLFactory factory = YAMLFactory.builder()
        .loaderOptions(loaderOptions)
        .streamReadConstraints(readConstraints)
        .build();

ObjectMapper yamlMapper = new ObjectMapper(factory)
        .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
        .enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE)
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);
```

This is a starting point, not a one-size-fits-all default configuration. Values like `1_000_000`, `20`, `50`, `100_000`, and `500` are examples; tune them based on schema, largest valid file, and resource budget.

`FAIL_ON_TRAILING_TOKENS` is appropriate when the contract requires a single root value. With multi-document YAML, verify how the parser represents document boundaries and use an appropriate sequence reader. Do not enable a single-document policy and reuse it for a multi-document protocol without testing.

## 24. Managing Jackson and SnakeYAML versions

Jackson YAML depends on SnakeYAML. When updating versions, check:

- Whether the `jackson-dataformat-yaml` version is compatible with `jackson-core`, `jackson-databind`, and `jackson-annotations`.
- Whether the actual SnakeYAML version matches what the module expects.
- Whether the `LoaderOptions` API provides all setters in use.
- Whether alias, duplicate key, merge key, and multi-document behaviors have changed.
- Whether `StreamReadConstraints` is enforced by the YAML parser of that version.
- Whether malformed/large YAML tests continue to be rejected at the exact limits.

Use the Jackson BOM or framework dependency management to avoid module drift. Inspect the dependency tree to catch unexpectedly overridden transitive SnakeYAML versions.

Do not treat upgrading dependencies as sufficient if the mapper enables dangerous features or lacks payload limits. Dependency patches and runtime configuration are complementary protective layers.

## 25. Handling errors when limits are exceeded

When a payload exceeds limits, the parser may throw an exception from SnakeYAML or Jackson. Never return raw stack traces or internal exception messages to clients.

Errors can be grouped as follows:

| Error group | Example | Handling in API/import |
|---|---|---|
| Syntax | Invalid YAML indentation, unclosed quotes | Report malformed YAML |
| Parser limit | Code points, nesting, or aliases exceeded | Report payload limit exceeded |
| Mapping | Scalar cannot bind to Java type | Report invalid field/type |
| Schema/validation | Missing field, list too long, wrong format | Report validation error with field path |
| Business | Reference ID does not exist, disallowed state | Report specific business error |
| Infrastructure | Timeout, interrupted stream, storage failure | Log correlation ID and retry per policy |

Do not expose detailed security thresholds if unnecessary for the client. Return a code such as `PAYLOAD_LIMIT_EXCEEDED` with a generic message and correlation ID.

## 26. Testing parser limits

Do not test only valid payloads. Create inputs just under the limit and inputs exceeding the limit for every critical setting.

### 26.1. Testing the code point limit

```java
@Test
void rejectsYamlBeyondCodePointLimit() {
    String yaml = "description: '" + "x".repeat(20_000) + "'";

    assertThrows(Exception.class,
            () -> mapper.readValue(yaml, ImportConfig.class));
}
```

The test mapper must configure `setCodePointLimit()` lower than the generated input length. In real tests, catch the specific parser exception of the version in use to verify the exact cause rather than only catching `Exception`.

### 26.2. Testing nesting depth

Create YAML nested deeper than `setNestingDepthLimit()` and confirm the parser rejects it before service processing. Include a payload just below the threshold to prevent overly strict limits from breaking valid data.

### 26.3. Testing the alias limit

Create a document using collection anchors/aliases exceeding `maxAliasesForCollections` and confirm the parser rejects it. Also test a valid file using an alias count within the limit.

### 26.4. Testing duplicate keys

```java
@Test
void rejectsDuplicateMappingKeys() {
    String yaml = """
            role: user
            role: admin
            """;

    assertThrows(Exception.class,
            () -> mapper.readValue(yaml, Map.class));
}
```

The mapper needs `allowDuplicateKeys(false)`. Catch the specific exception for your SnakeYAML/Jackson version if checking the exact error type.

### 26.5. Testing maximum item count

With a streaming reader, test that a sequence of exactly `MAX_ITEMS` is processed; a sequence of `MAX_ITEMS + 1` stops and does not call `process()` for the excess portion. Spies/fakes can confirm the processed record count.

## 27. Testing streaming and backpressure

Streaming tests should verify:

- The parser does not materialize the entire list into a large collection.
- Each item is deserialized and processed in contract order.
- Counters stop immediately upon exceeding the limit.
- Exceptions on one item are handled per policy: abort file, skip record, or add to a bounded error report.
- Batch size and queue size do not exceed thresholds.
- Input streams/parsers are closed under proper ownership.

For file imports, a consumer can receive individual records and write in batches. If processing is asynchronous, queues must be bounded; if a queue is unbounded, a streaming producer can still push data faster than the consumer and cause heap usage to grow continuously.

## 28. Do not log the entire YAML when the parser fails

YAML configs can contain passwords, tokens, private keys, internal endpoints, or personal data. When the parser reports an error at a position, avoid logging the entire document.

Prefer logging:

- Correlation ID/import ID.
- File source or tenant permitted to be logged.
- Byte size and number of documents/records read.
- Exception type and line/column if it does not leak secrets.
- Error code and the exceeded limit.

If retaining the file for investigation is required, store it in a restricted-access quarantine with explicit retention and suitable encryption. Do not put raw YAML in log lines because it can contain secrets, control characters, or very large content.

## 29. Common design mistakes

| Practice | Risk | Remedy |
|---|---|---|
| Limiting only `Content-Length` | Chunked bodies or buffers may not be properly bounded | Enforce actual byte count at server/stream |
| Relying only on `@Size` | Collection is already allocated before validation | Stream and count before materializing |
| Not limiting aliases | Parser must process complex reference graphs | Set appropriate `maxAliasesForCollections` |
| Not limiting nesting | Deeply nested payloads spike CPU/stack pressure | SnakeYAML nesting limit and Jackson constraints |
| Setting only `maxStringLength` | Total document or element count can still be huge | Code point/body byte/record limits |
| Allowing duplicate keys | Components may interpret the payload differently | `allowDuplicateKeys(false)` |
| Deserializing large files into a List | Heap grows with total records | Streaming and batch processing |
| Using only the default mapper | Parser options do not reflect application policy | Configure `YAMLFactory` explicitly |
| Mixing direct SnakeYAML with Jackson YAML | Options on one parser do not apply to the other | Configure each instance properly |
| Enabling broad polymorphic typing | YAML can influence runtime classes instantiated | Concrete DTOs and subtype allowlist |
| Storing all import errors | Error collection can grow unbounded | Cap stored error count and message size |
| Logging raw YAML | Exposes secrets and causes log injection/high volume | Redact, sanitize, and log metadata |

## 30. Pipeline for reading untrusted YAML

A pipeline can be organized as follows:

```text
YAML from client / file / message
             |
             v
Ingress
- authenticate source
- limit body bytes
- timeout / rate limit
             |
             v
SnakeYAML LoaderOptions
- code point limit
- alias limit
- nesting depth
- duplicate key policy
             |
             v
Jackson Core constraints
- token nesting
- string/number length
             |
             v
Jackson Databind
- concrete DTO
- subtype allowlist
- unknown/trailing token policy
             |
             v
Application
- item/key/document limits
- Bean Validation
- business rules
- batch/backpressure
             |
             v
Storage / downstream processing
- log redacted metadata
- bounded error report
```

Each step needs a measurable limit and error handling. If a payload exceeds the body limit, stop before parsing. If it exceeds parser limits, do not proceed to binding. If it exceeds record limits, stop the stream. If the DTO is valid but violates business rules, return the corresponding domain error.

## 31. Configuration checklist

- [ ] Limit body bytes at gateway/HTTP server/file upload.
- [ ] Do not rely solely on `Content-Length`.
- [ ] Set SnakeYAML `codePointLimit` based on the largest valid payload.
- [ ] Set `maxAliasesForCollections` according to anchor/alias needs.
- [ ] Set `nestingDepthLimit` on supporting SnakeYAML versions.
- [ ] Reject duplicate mapping keys if the contract does not need duplicates.
- [ ] Disable recursive keys unless there is a clear use case.
- [ ] Set Jackson `StreamReadConstraints` for depth/string/number when supported by the YAML parser version.
- [ ] Specify single document vs. multiple documents; limit document count.
- [ ] Limit item/key counts and use streaming for large files.
- [ ] Use concrete DTOs; do not accept arbitrary class names.
- [ ] Maintain a polymorphic subtype allowlist and fail on unknown type IDs.
- [ ] Do not use custom deserializers to call databases/networks or perform side effects.
- [ ] Run Bean Validation and business validation after binding.
- [ ] Cap the number of errors accumulated in import reports.
- [ ] Limit timeouts, concurrency, queues, and batch sizes.
- [ ] Never log raw YAML or secrets.
- [ ] Test payloads exceeding every threshold on the actual library versions.

## 32. Takeaways

Reading untrusted YAML requires resource limits across multiple layers. SnakeYAML `LoaderOptions` controls code points, aliases, nesting, and duplicate keys; Jackson Core `StreamReadConstraints` can limit token depth, strings, and numbers; ingress must limit bytes; the application must limit documents, keys, items, batches, and accumulated errors.

Do not rely on Bean Validation to stop the parser from building oversized collections, do not deserialize large files into a single list when streaming is possible, and do not let payloads choose arbitrary Java classes. Configure `YAMLFactory` with explicit options, use DTOs and subtype allowlists, test payloads exceeding limits, and log sanitized metadata. When every layer has clear thresholds, the application can read YAML flexibly while keeping memory, CPU, and processing time under control.
