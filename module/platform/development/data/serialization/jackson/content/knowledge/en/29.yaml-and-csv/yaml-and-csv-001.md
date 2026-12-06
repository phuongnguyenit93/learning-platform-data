# Role of the YAML Module and YAMLMapper

Jackson is commonly used to read and write JSON, but Jackson's data model is not limited to JSON text. Jackson is organized into parts with separate responsibilities: databind converts between Java objects and data structures, core provides the streaming API, annotations describe mapping rules, and dataformat modules connect that model to other formats.

The YAML module is an extension that enables Jackson to read and write YAML documents. The YAMLMapper class provides a familiar API similar to ObjectMapper, but works with YAML instead of JSON. As a result, applications can use the same DTOs, annotations, serializers, deserializers, and Tree Model to process both formats, while the YAML parser/generator handles YAML syntax.

What needs to be understood is that YAMLMapper does not turn YAML into a completely different Java model. It connects YAML syntax to the data model that Jackson databind understands. A YAML mapping typically becomes an object, a sequence becomes an array, and a scalar becomes a string/number/boolean/null according to the parser's resolution rules. From there, Jackson binds the data into POJOs, records, Maps, Lists, or JsonNodes.

The YAML module is suitable when a system needs to read configuration files, manifests, integration documents, or YAML payloads. If comments, quote styles, anchors, aliases, and original layout need to be preserved when editing a file, dedicated YAML processing tools should be evaluated; databind primarily preserves data semantics according to the model rather than every source text detail.

## 1. What parts is Jackson divided into?

To understand the role of the YAML module, it is first necessary to distinguish the main components:

| Component | Responsibility |
|---|---|
| jackson-core | Streaming API, parser, generator, and tokens |
| jackson-annotations | Annotations describing how to serialize/deserialize |
| jackson-databind | ObjectMapper, YAMLMapper integration, serializer/deserializer, Tree Model, and data binding |
| jackson-dataformat-yaml | YAML parser/generator and YAMLMapper |
| Datatype modules | Support for additional Java types such as Java Time, Optional |
| Other dataformat modules | Connects CSV, XML, CBOR, Smile, and other formats |

In this architecture, the YAML module is a format adapter. It provides Jackson with a way to read/write YAML, while most Java object conversion rules still come from databind.

For example, a DTO with @JsonProperty, @JsonIgnore, @JsonCreator, or a custom serializer can be used with YAMLMapper. Annotations still describe Java properties; the YAML parser/generator decides how that property is represented in YAML syntax.

~~~text
Java DTO / record / Map / JsonNode
                |
                v
          Jackson Databind
                |
                v
         YAMLFactory / YAMLMapper
                |
          +-----+------+
          |            |
          v            v
      YAMLParser   YAMLGenerator
          |            |
          v            v
       YAML text    YAML text
~~~

YAMLMapper is a convenient choice when an application primarily needs the databind API. YAMLFactory is useful when you want to configure or use the lower-level parser/generator directly.

## 2. The YAML module and required dependencies

The standard Jackson YAML artifact is jackson-dataformat-yaml, with the main package:

~~~java
com.fasterxml.jackson.dataformat.yaml
~~~

In Maven, the dependency looks like:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-yaml</artifactId>
</dependency>
~~~

In Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-yaml")
}
~~~

The declaration omits the version when the project manages versions via the Jackson BOM or dependency management. If a BOM is not used, an appropriate version must be declared according to the project's build policy.

### 2.1. Aligning Jackson versions

Jackson consists of multiple interdependent artifacts. The YAML module must be compatible with the core and databind versions used by the application. They should be managed using the BOM of the corresponding release line:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>...</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Then declare the modules without repeating the version:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.dataformat</groupId>
        <artifactId>jackson-dataformat-yaml</artifactId>
    </dependency>
</dependencies>
~~~

You should not upgrade only the YAML module to an arbitrary version while core/databind remain on a different release line. Inspect the dependency tree to confirm the actual resolved versions.

The YAML module uses a lower-level YAML parser library. The specific dependency graph depends on the Jackson YAML module version. Therefore, when there is a security advisory related to the YAML parser, you must check the transitive dependencies of the YAML module as well, not just artifacts with the jackson prefix.

### 2.2. Checking resolved dependencies

Maven:

~~~bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson.dataformat:jackson-dataformat-yaml
~~~

Gradle:

~~~bash
./gradlew dependencyInsight \
    --dependency jackson-dataformat-yaml \
    --configuration runtimeClasspath
~~~

If the application packages a fat JAR or container, inspect the final artifact to confirm that the module and parser dependency are actually present.

## 3. What is YAMLMapper?

YAMLMapper is a specialized mapper class for YAML, belonging to the com.fasterxml.jackson.dataformat.yaml package. It provides the familiar databind API:

- readValue() to read YAML into a Java type.
- writeValueAsString() to write a Java object as YAML text.
- readTree() to read YAML into a JsonNode.
- treeToValue() to convert a JsonNode into a Java type.
- valueToTree() to convert a Java value into a JsonNode.
- readerFor() and writerFor() to create readers/writers for specific types.

Initialization example:

~~~java
import com.fasterxml.jackson.dataformat.yaml.YAMLMapper;

YAMLMapper yamlMapper = new YAMLMapper();
~~~

After that, it can be used similarly to ObjectMapper:

~~~java
AppConfig config = yamlMapper.readValue(
    yamlText,
    AppConfig.class
);

String output = yamlMapper.writeValueAsString(config);
~~~

YAMLMapper is suitable when most operations involve binding between YAML and Java. The application does not need to read line by line or split keys/values using String operations.

### 3.1. Using ObjectMapper with YAMLFactory

Another way is to create an ObjectMapper with a YAMLFactory:

~~~java
ObjectMapper yamlObjectMapper =
    new ObjectMapper(new YAMLFactory());
~~~

This approach makes responsibilities clear: ObjectMapper provides databind, while YAMLFactory provides the YAML parser/generator.

YAMLMapper is a specialized, convenient API that expresses intent more clearly. YAMLFactory is useful when you need to configure the factory yourself or use the Streaming API directly.

Do not create a JSON ObjectMapper and expect it to read YAML automatically. A mapper uses the default JsonFactory to read JSON; to read YAML, you need a factory/mapper dedicated to YAML.

## 4. How YAML and JSON differ in syntax

YAML represents common data structures with a more human-readable syntax:

- Mapping corresponds to a JSON object.
- Sequence corresponds to a JSON array.
- Scalar corresponds to a string, number, boolean, or null.
- Indentation expresses nested relationships.
- Comments, block scalars, anchors, and aliases can be used.

JSON:

~~~json
{
  "server": {
    "host": "localhost",
    "port": 8080
  },
  "features": [
    "search",
    "export"
  ]
}
~~~

Equivalent YAML:

~~~yaml
server:
  host: localhost
  port: 8080
features:
  - search
  - export
~~~

Both can map to the same Java model:

~~~java
public record ServerConfig(String host, int port) {}

public record AppConfig(
    ServerConfig server,
    List<String> features
) {}
~~~

YAMLMapper handles the YAML syntax and then uses databind to create AppConfig. Business code can work with Java objects without caring whether the original data came from JSON or YAML.

## 5. Reading YAML into a POJO

Example file app-config.yaml:

~~~yaml
application:
  name: order-service
  environment: production

server:
  host: 0.0.0.0
  port: 8080

features:
  - order-search
  - invoice-export
~~~

DTO:

~~~java
public record ServerSettings(String host, int port) {}

public record ApplicationSettings(
    String name,
    String environment
) {}

public record AppConfig(
    ApplicationSettings application,
    ServerSettings server,
    List<String> features
) {}
~~~

Reading the file:

~~~java
YAMLMapper mapper = new YAMLMapper();

AppConfig config = mapper.readValue(
    Path.of("app-config.yaml").toFile(),
    AppConfig.class
);
~~~

It can be read from a String:

~~~java
AppConfig config = mapper.readValue(yamlText, AppConfig.class);
~~~

Or an InputStream:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    AppConfig config = mapper.readValue(input, AppConfig.class);
}
~~~

When using InputStream, the application must define stream ownership. The example above uses try-with-resources so the caller closes the stream after reading. If the parser/mapper is configured to auto-close the source, ownership must be agreed upon to avoid closing twice or closing a stream that the caller still needs.

### 5.1. Property names must match the contract

The YAML keys application, server, and features must correspond to the properties recognized by Jackson on the DTO. If the Java field is applicationName but YAML uses application-name, @JsonProperty or a naming strategy can be used.

~~~java
public record ApplicationSettings(
    @JsonProperty("application-name") String name,
    String environment
) {}
~~~

If the project uses the same DTO for JSON and YAML, Jackson annotations help maintain a consistent mapping contract. However, property names on the wire must be tested with both mappers if the two formats have different naming strategies.

## 6. Writing a Java object to YAML

YAMLMapper can serialize POJOs, records, Maps, and collections to YAML.

~~~java
AppConfig config = new AppConfig(
    new ApplicationSettings("order-service", "production"),
    new ServerSettings("0.0.0.0", 8080),
    List.of("order-search", "invoice-export")
);

YAMLMapper mapper = new YAMLMapper();

String yaml = mapper.writeValueAsString(config);
~~~

The YAML output might look like:

~~~yaml
application:
  name: "order-service"
  environment: "production"
server:
  host: "0.0.0.0"
  port: 8080
features:
- "order-search"
- "invoice-export"
~~~

Exact presentation details such as quotes, indentation, or document markers may depend on YAMLGenerator configuration and module version. The contract should focus on data semantics unless consumers require exact textual formatting.

Writing to a file:

~~~java
try (Writer writer = Files.newBufferedWriter(
        Path.of("app-config.yaml"),
        StandardCharsets.UTF_8)) {

    mapper.writeValue(writer, config);
}
~~~

YAMLMapper writes through Jackson's generator. There is no need to manually concatenate key/value strings or add spaces to represent indentation.

## 7. Using the same Jackson annotations with YAMLMapper

Because YAMLMapper uses databind, many familiar Jackson annotations continue to take effect.

For example:

~~~java
public class UserConfig {

    @JsonProperty("display-name")
    private String displayName;

    @JsonIgnore
    private String internalToken;

    @JsonInclude(JsonInclude.Include.NON_NULL)
    private String description;

    // Getters and setters
}
~~~

When serialized to YAML:

- displayName is written under the name display-name.
- internalToken is ignored.
- A null description may be omitted due to NON_NULL.

Some commonly used annotations:

| Annotation | Role |
|---|---|
| @JsonProperty | Sets the property name |
| @JsonIgnore | Excludes the property from mapping |
| @JsonInclude | Specifies the condition for including a property in output |
| @JsonCreator | Selects the constructor/factory to create an object |
| @JsonValue | Uses a single value as the representation of the object |
| @JsonUnwrapped | Flattens properties of a child object |
| @JsonTypeInfo | Identifies subtypes in polymorphic payloads |
| @JsonIdentityInfo | Represents object identity and references |

These annotations describe mapping, not JSON-specific syntax. Nevertheless, YAML output can still differ from JSON in scalar style or how the parser infers types. Test against actual YAML text if consumers depend on those details.

## 8. Configuring additional modules like JavaTimeModule

YAMLMapper supports registering additional databind modules just like ObjectMapper.

Example DTO with Instant and LocalDate:

~~~java
public record DeploymentInfo(
    String version,
    Instant deployedAt,
    LocalDate releaseDate
) {}
~~~

Configuration:

~~~java
YAMLMapper mapper = new YAMLMapper();

mapper.registerModule(new JavaTimeModule());
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
~~~

Serialization:

~~~java
DeploymentInfo info = new DeploymentInfo(
    "2.4.0",
    Instant.parse("2026-11-12T08:30:00Z"),
    LocalDate.of(2026, 11, 12)
);

String yaml = mapper.writeValueAsString(info);
~~~

With configuration to write dates/times as strings, the output might look like:

~~~yaml
version: "2.4.0"
deployedAt: "2026-11-12T08:30:00Z"
releaseDate: "2026-11-12"
~~~

A Java Time module dependency compatible with the Jackson release line must be added. Do not assume the YAML module automatically provides serializers for all Java types outside the basic JDK.

If the application already has an ObjectMapper configured with shared modules, you can build a YAMLMapper with the corresponding configuration or register the necessary modules for the YAML mapper. Do not mutate a shared mapper after request processing has started.

## 9. YAML scalars and type inference issues

YAML allows scalars without quotes:

~~~yaml
enabled: true
port: 8080
ratio: 0.75
name: order-service
description: null
~~~

The parser can infer these scalars as boolean, number, string, or null. Some text values are easily misinterpreted:

~~~yaml
enabled: yes
maintenance: no
release: on
code: 00123
date: 2026-11-12
~~~

Implicit scalar resolution rules can depend on the YAML specification and the underlying parser version. In particular, words like yes/no/on/off, strings with leading zeros, or date-like strings can be interpreted differently across YAML tools.

If a value must be a string, quote it explicitly:

~~~yaml
enabled: "yes"
maintenance: "no"
release: "on"
code: "00123"
date: "2026-11-12"
~~~

If a boolean or number is needed, use an unambiguous scalar syntax and test with the exact YAMLMapper running in production.

### 9.1. Identifiers should not be interpreted as numbers

Postal codes, account codes, product codes, or versions may contain only digits, yet are not quantities for arithmetic.

For example:

~~~yaml
postalCode: "00123"
accountCode: "0000456"
productCode: "000100"
~~~

If quotes are omitted, the parser may interpret the scalar as a number according to its rules and drop leading zeros when binding to a numeric type. Declare the Java type as String and quote the YAML value.

### 9.2. Date-like scalars

A scalar like 2026-11-12 may be recognized by the parser as a date or timestamp depending on the YAML version/parser configuration. If the contract requires a string, quote it. If the contract wants a LocalDate, verify JavaTimeModule and the specific parser's behavior.

Do not rely on how a YAML editor syntax-highlights a scalar to conclude what type Jackson will bind.

## 10. Null, missing, and empty in YAML

YAML can represent null in several ways:

~~~yaml
a: null
b: ~
c:
~~~

These forms typically represent null according to YAML rules. A completely omitted property is a different state:

~~~yaml
name: An
~~~

In this example, the description property is absent.

Empty values are also different from null:

~~~yaml
description: ""
tags: []
metadata: {}
~~~

| YAML | Meaning |
|---|---|
| Key absent | Missing property |
| key: null | Explicit null |
| key: ~ | Null shorthand |
| key: | Usually a null scalar |
| key: "" | Empty string |
| key: [] | Empty sequence |
| key: {} | Empty mapping |

The final meaning in Java also depends on the target type, constructor, default value, @JsonInclude, and deserialization configuration.

For configurations that need to distinguish missing from null, do not rely solely on a nullable Java field if both cases bind to null. A JsonNode, presence wrapper, or custom deserializer can be used to preserve the required semantics.

## 11. Reading YAML into JsonNode

YAMLMapper can read YAML into Jackson's Tree Model:

~~~java
String yaml = """
    server:
      host: localhost
      port: 8080
    features:
      - search
      - export
    """;

JsonNode root = mapper.readTree(yaml);
~~~

Accessing values:

~~~java
String host = root.path("server").path("host").asText();
int port = root.path("server").path("port").asInt();

JsonNode features = root.path("features");
~~~

If the tree needs to be modified:

~~~java
ObjectNode object = (ObjectNode) root;
object.put("environment", "test");

ArrayNode featureArray = (ArrayNode) object.path("features");
featureArray.add("metrics");
~~~

The Tree Model is suitable when the schema has dynamic parts or when keys need to be inspected before binding to a DTO.

### 11.1. The Tree Model is a data model, not a copy of the YAML text

When reading YAML into a JsonNode, the application works with Jackson's JSON-like structure. Presentation details such as comments, quote styles, block scalar styles, anchors/aliases, and indentation are not guaranteed to be preserved when writing back.

Example YAML:

~~~yaml
# Endpoint used by internal health checks
health:
  url: 'https://service.example/health'
~~~

After parsing and writing back with YAMLMapper, comments or quote styles may no longer match the source. If the goal is to edit user configuration files while keeping comments and formatting, choose a YAML parser/editor capable of round-tripping a syntax tree and preserving trivia/comments.

### 11.2. Using valueToTree() with YAMLMapper

valueToTree() creates a JsonNode from a Java value using the mapper's serializers. That node is a Jackson Tree Model, not a YAML-specific object.

~~~java
ObjectNode tree = mapper.valueToTree(config);
tree.put("generatedBy", "deployment-tool");
~~~

The tree can then be written as YAML:

~~~java
String yaml = mapper.writeValueAsString(tree);
~~~

This is a convenient way when metadata needs to be added to a payload before emitting YAML.

## 12. Streaming API via YAMLFactory

If you need to read token by token instead of binding the entire document, you can obtain the factory from YAMLMapper:

~~~java
YAMLMapper mapper = new YAMLMapper();
YAMLFactory factory = mapper.getFactory();

try (JsonParser parser = factory.createParser(inputStream)) {
    JsonToken token;

    while ((token = parser.nextToken()) != null) {
        // Process tokens according to the YAML structure normalized by the parser.
    }
}
~~~

Even though the source is YAML, the parser still exposes Jackson's JsonToken. Tokens such as START_OBJECT, FIELD_NAME, VALUE_STRING, VALUE_NUMBER_INT, START_ARRAY, and END_ARRAY allow reusing much Streaming API logic.

This does not mean every YAML syntax construct has a corresponding JSON token. YAML has tags, anchors, aliases, comments, and specific representations; the parser must translate them according to the module's capabilities and rules. If an application depends on YAML-specific details, check the dedicated API of the YAML module and the version in use.

### 12.1. When to use streaming?

Streaming is suitable when:

- The document is large and there is no need to keep the entire object tree.
- You want to process records incrementally.
- You need control over token ordering.
- You need to stop early once target information is found.
- You want to reduce memory compared to binding the entire document.

For small or medium configuration files, YAMLMapper.readValue() is usually easier to understand and maintain.

## 13. YAML documents, multiple documents, and separators

YAML allows a single stream to contain multiple documents, typically separated by markers:

~~~yaml
---
name: development
port: 8080
---
name: production
port: 8443
~~~

A normal readValue() call is designed to bind a single root value. If the input has multiple documents, do not assume a single readValue() call will automatically return a List of all documents.

If the application needs to process a multi-document YAML stream, check the capabilities of the YAML module version in use and choose an appropriate sequence/MappingIterator reading API or parser loop. Write tests with two documents, a truncated final document, and trailing content to verify actual behavior.

If the contract allows only one document, reject or detect extra content according to a clear policy. Do not silently ignore a second document.

## 14. YAMLMapper and YAMLFactory: which class to choose?

| Component | Use when | Example |
|---|---|---|
| YAMLMapper | Binding POJOs, records, Maps, Lists, and JsonNodes | readValue(), writeValueAsString() |
| YAMLFactory | Creating parsers/generators and configuring the format layer | createParser(), createGenerator() |
| JsonParser | Reading streaming tokens from YAML | nextToken(), getText() |
| JsonGenerator | Writing tokens via the streaming API | writeStartObject(), writeStringField() |
| ObjectReader | Immutable reader per target type/configuration | readerFor(AppConfig.class) |
| ObjectWriter | Immutable writer per source type/configuration | writerFor(AppConfig.class) |

ObjectReader example:

~~~java
ObjectReader reader = mapper.readerFor(AppConfig.class);

AppConfig config = reader.readValue(yamlText);
~~~

ObjectWriter example:

~~~java
ObjectWriter writer = mapper.writerFor(AppConfig.class);

String yaml = writer.writeValueAsString(config);
~~~

ObjectReader/ObjectWriter are useful when the same mapper serves multiple schemas or multiple serialization configurations. They help keep per-operation configuration without modifying a shared ObjectMapper.

## 15. Controlling unknown properties and validation

YAMLMapper uses the databind mechanism, so features like FAIL_ON_UNKNOWN_PROPERTIES remain meaningful.

Example YAML with a new field:

~~~yaml
server:
  host: localhost
  port: 8080
  experimentalMode: true
~~~

If the ServerSettings DTO does not have experimentalMode, a strict mapper may report an error. Tolerant mode can be configured:

~~~java
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
~~~

However, you should not disable it globally just to let a configuration file pass. For configurations controlling security, routing, or workflows, an unknown property could be a typo causing the application to behave incorrectly. Depending on the contract, strict behavior is often useful to catch typos.

After binding, validation is still needed:

~~~java
public record ServerSettings(
    @NotBlank String host,
    @Min(1) @Max(65535) int port
) {}
~~~

Jackson handles parsing and binding. Bean Validation checks field constraints. Business validation checks relationships between fields, environments, and operational policies.

## 16. YAML anchors and aliases

YAML supports anchors and aliases to reuse a node within the same document:

~~~yaml
defaults: &defaults
  retries: 3
  timeoutSeconds: 10

serviceA:
  <<: *defaults
  endpoint: https://a.example

serviceB:
  <<: *defaults
  endpoint: https://b.example
~~~

The merge key syntax and level of support can depend on the YAML version and parser implementation. Do not assume all YAML consumers support them identically.

When YAMLMapper reads a document containing anchors/aliases, the mapping result depends on the parser and how the module handles aliases. If an application relies on merge keys or aliases, create test fixtures with the exact Jackson YAML module version and parser dependency. Do not use anchors as a substitute for a schema or reference model if other consumers do not support them.

If you need to write YAML with anchors and aliases that carry formatting significance, verify that YAMLGenerator supports the exact requirement. Standard databind may write out the expanded data structure instead of reproducing the original anchors/aliases.

## 17. Block scalars and multiline strings

YAML can represent multiline strings using literal block scalars or folded block scalars.

~~~yaml
literalText: |
  First line
  Second line
  Third line

foldedText: >
  This is a long
  paragraph that can
  be folded into text.
~~~

These two forms have different semantics regarding newlines and folding. When binding to a String, the parser produces the string value according to YAML rules; when writing back, the generator may choose a different style.

If the content has exact meaning—such as a script, certificate, template, or command—test the String value after deserialization and avoid comparing only how it is displayed in the file.

Do not use block scalars for data that needs to preserve an exact byte sequence if the contract does not define encoding/line endings clearly.

## 18. Security when reading untrusted YAML

YAML is a richer format than JSON. Documents can have tags, aliases, deep nesting, and long scalars. When reading untrusted input, it is necessary to manage parser versions and resource limits.

Good practices:

- Use patched versions of the Jackson YAML module and parser dependency.
- Monitor advisories for both Jackson and the transitive YAML parser.
- Do not allow arbitrary type metadata to decide which Java class is instantiated.
- Avoid enabling broad default typing on external data.
- Limit request/file size.
- Limit nesting depth and token length if the version supports it.
- Verify alias/merge key behavior with the specific parser.
- Do not deserialize directly into arbitrary classes chosen by the payload.
- Use a DTO allowlist with explicit target types.
- Apply timeouts and resource limits for large imports.

Example of configuring parser constraints in supported versions:

~~~java
StreamReadConstraints constraints =
    StreamReadConstraints.builder()
        .maxNestingDepth(100)
        .maxStringLength(1_000_000)
        .maxNumberLength(1_000)
        .build();

YAMLFactory factory = YAMLFactory.builder()
    .streamReadConstraints(constraints)
    .build();

YAMLMapper mapper = new YAMLMapper(factory);
~~~

The builder API and constraint support depend on the Jackson version. If the project's version lacks the above API, use the limiting mechanisms supported by that version and enforce input size limits at the transport layer.

Do not treat the parser accepting YAML as proof that the document is safe. You must control target types, the parser implementation, and the input data.

## 19. YAMLMapper is not a tool for preserving source formatting

A common misconception is that parsing a YAML file into a POJO, changing one field, and writing it back will preserve the entire file.

Example source:

~~~yaml
# Public endpoint
endpoint: 'https://api.example/v1'

# Number of retries
retries: 3
~~~

After reading into a POJO and serializing back, comments may disappear, quote styles may change, indentation may differ, and field order may depend on the model/generator structure.

The reason is that YAMLMapper operates at the data model level. It converts syntax into values and then writes a new representation.

Choose the tool according to the goal:

| Goal | Suitable approach |
|---|---|
| Read YAML into Java configuration | YAMLMapper |
| Write YAML from a DTO | YAMLMapper |
| Inspect dynamic keys | YAMLMapper + JsonNode |
| Process tokens sequentially | YAMLFactory + JsonParser |
| Convert YAML to JSON data model | YAMLMapper reads tree, JSON mapper writes tree |
| Edit file and keep comments/formatting/anchors | Dedicated round-trip YAML editor/parser |
| Replace a simple text snippet with fixed format | Checked text edit, if it does not break syntax |

If a file is human-maintained configuration and comments matter, do not round-trip through a POJO and rewrite the entire file with YAMLMapper without confirming source formatting retention.

## 20. Converting YAML to JSON and vice versa

Because YAMLMapper and the JSON ObjectMapper share the JsonNode model, a YAML document can be converted to JSON without creating an intermediate DTO.

~~~java
YAMLMapper yamlMapper = new YAMLMapper();
ObjectMapper jsonMapper = new ObjectMapper();

JsonNode tree = yamlMapper.readTree(yamlText);

String json = jsonMapper
    .writerWithDefaultPrettyPrinter()
    .writeValueAsString(tree);
~~~

The reverse direction:

~~~java
JsonNode tree = jsonMapper.readTree(jsonText);

String yaml = yamlMapper.writeValueAsString(tree);
~~~

This process converts the data model. It does not preserve comments, quote styles, anchors, aliases, or original YAML syntax details. Scalars that are interpreted differently between YAML and JSON also need to be checked.

If the goal is configuration migration, test special values such as dates, strings with leading zeros, boolean-like strings, null, and multiline strings.

## 21. Reading and writing via Spring or a framework

Many frameworks auto-configure Jackson for JSON but do not automatically enable YAML for all endpoints. Having the jackson-dataformat-yaml dependency does not mean every HTTP request with a YAML Content-Type will be accepted.

If the application needs to accept YAML over HTTP:

- Configure an appropriate message converter/codec.
- Only allow Content-Types declared by the API.
- Confirm the YAML mapper uses the right modules and security settings.
- Verify response Content-Type and charset.
- Test actual request bodies through the framework adapter.
- Do not assume an existing JSON ObjectMapper will automatically read YAML.

With Spring MVC, adding a YAML converter depends on the Spring version and how HttpMessageConverter is configured. Register a converter using YAMLMapper/YAMLFactory according to the exact API of the framework in use. With WebFlux, configure the corresponding codec.

If YAML is only used to read internal configuration files, there is usually no need to expose an HTTP endpoint accepting YAML.

## 22. Testing YAMLMapper

Tests should verify both binding and actual representation.

### 22.1. Reading YAML into a POJO

~~~java
@Test
void readsYamlIntoConfig() throws Exception {
    String yaml = """
        server:
          host: localhost
          port: 8080
        features:
          - search
          - export
        """;

    AppConfig config = mapper.readValue(yaml, AppConfig.class);

    assertEquals("localhost", config.server().host());
    assertEquals(8080, config.server().port());
    assertEquals(List.of("search", "export"), config.features());
}
~~~

### 22.2. Writing a POJO to YAML and reading it back

~~~java
@Test
void writesAndReadsConfig() throws Exception {
    AppConfig source = sampleConfig();

    String yaml = mapper.writeValueAsString(source);

    AppConfig restored = mapper.readValue(yaml, AppConfig.class);

    assertEquals(source, restored);
}
~~~

Round-trip testing is useful, but not sufficient to test a contract. Fixed, independently reviewed YAML fixtures are needed.

### 22.3. Testing scalars that might be mis-inferred

~~~java
@Test
void keepsIdentifierAsString() throws Exception {
    String yaml = """
        accountCode: "00123"
        enabledText: "yes"
        """;

    IdentifierConfig config =
        mapper.readValue(yaml, IdentifierConfig.class);

    assertEquals("00123", config.accountCode());
    assertEquals("yes", config.enabledText());
}
~~~

This test protects identifiers and text from being interpreted as numbers or booleans.

### 22.4. Testing null, missing, and empty

~~~java
@Test
void distinguishesNullAndEmptyValues() throws Exception {
    JsonNode tree = mapper.readTree("""
        explicitNull: null
        emptyText: ""
        emptyList: []
        emptyMap: {}
        """);

    assertTrue(tree.path("explicitNull").isNull());
    assertEquals("", tree.path("emptyText").asText());
    assertTrue(tree.path("emptyList").isArray());
    assertEquals(0, tree.path("emptyList").size());
    assertTrue(tree.path("emptyMap").isObject());
}
~~~

Add a fixture with missing keys to confirm that missing differs from explicit null according to the contract.

### 22.5. Testing parser constraints and invalid input

If the application sets limits on nesting, strings, or numbers, include tests confirming that payloads exceeding the limits are rejected. Add tests for malformed YAML, incorrect indentation, unknown properties, wrong scalar types, and anchors/merge keys if the application uses them.

Do not assert overly specific internal error messages if they change across parser versions. Verify that errors are mapped to appropriate application errors.

## 23. Common mistakes when using YAMLMapper

| Mistake | Cause | Fix |
|---|---|---|
| JSON ObjectMapper cannot read YAML | Using default JsonFactory | Use YAMLMapper or ObjectMapper with YAMLFactory |
| YAML module missing at runtime | Dependency only declared in test or another module | Check runtimeClasspath and artifact |
| Jackson module version mismatch | Not using BOM/constraints | Align release line and check dependency tree |
| String yes/no bound as boolean | Implicit scalar resolution | Quote strings and test parser version |
| Code 00123 loses leading zeros | Identifier treated as number | Use String and quote the YAML scalar |
| Date-like text interpreted differently | Scalar resolution and timezone semantics | Quote or declare explicit format/type |
| Comments disappear after writing | Databind does not preserve source trivia | Use a round-trip YAML editor |
| Single readValue only reads one document | Confusing a multi-document YAML stream with a single root value | Use an appropriate sequence API or restrict to one document |
| HTTP endpoint does not accept YAML | Framework has not registered a YAML converter/codec | Configure adapter per framework |
| Alias or merge key behaves differently than expected | Differences across parsers/versions/specs | Test fixtures with the actual parser |
| Large YAML payload consumes excessive resources | Missing request/parser limits | Set size, nesting, token, and timeout limits |
| Unknown key silently ignored | Mapper unexpectedly tolerant | Choose strict/tolerant policy per contract |
| Rewriting YAML changes quotes/indentation | Generator creates a new representation | Do not use YAMLMapper when original formatting must be kept |

## 24. Workflow for choosing and using YAMLMapper

1. Determine whether the data actually needs YAML or if JSON is sufficient.
2. Add jackson-dataformat-yaml at runtime.
3. Align Jackson core, databind, and YAML module versions via BOM or constraints.
4. Choose YAMLMapper for databind or YAMLFactory for the Streaming API.
5. Register required modules such as JavaTimeModule.
6. Define DTOs and property naming according to the contract.
7. Explicitly quote identifiers and strings prone to implicit scalar resolution.
8. Specify rules for missing, null, empty, unknown properties, and multiple documents.
9. Read/write using readValue(), writeValue(), readTree(), or the appropriate Streaming API.
10. Verify YAML output by data semantics, without depending on whitespace unless required.
11. Set input limits and use a subtype allowlist when deserializing untrusted data.
12. If comments, anchors, or styles must be preserved, choose a syntax-aware round-trip tool.
13. Test with fixed YAML fixtures using the exact production mapper/parser.
14. Inspect runtime artifacts and security advisories for the YAML parser dependency as well.

## 25. Principles to maintain

- The YAML module is a format adapter for the Jackson ecosystem.
- YAMLMapper provides the familiar databind API for reading/writing YAML.
- YAMLFactory provides the parser/generator at the streaming layer.
- DTOs and many Jackson annotations can be reused between JSON and YAML.
- YAML mappings, sequences, and scalars map into Jackson's data model.
- Use the right mapper/factory; a default JSON ObjectMapper does not automatically become a YAMLMapper.
- Align the YAML module version with core/databind and monitor transitive parser dependencies.
- Quote identifiers and strings prone to different interpretation by YAML implicit scalar resolution.
- Distinguish missing, null, empty string, empty list, and empty mapping.
- Do not assume YAMLMapper preserves original comments, quote styles, anchors, aliases, or indentation.
- Explicitly define whether a stream contains one document or multiple documents.
- Configure framework converters/codecs if YAML needs to be accepted over HTTP.
- Limit resources and control polymorphic deserialization for untrusted input.
- Use fixtures and test with the exact parser version used in production.
- Choose a round-trip YAML editor if the requirement is to edit source while keeping the original layout.

The YAML module extends Jackson so applications can read and write YAML using the same databind model used for JSON. YAMLMapper is a convenient choice for POJOs, records, Maps, collections, and JsonNodes; YAMLFactory enables working at the parser/generator level. By understanding scalar resolution, dependency versioning, source formatting preservation limits, and security policies, applications can use YAML as an exchange or configuration format while maintaining consistent mapping rules.
