# Checking Syntax Versions and Configuring the YAML Parser

Jackson processes YAML through a dedicated module, `jackson-dataformat-yaml`, which relies on SnakeYAML's parser to read YAML syntax and feed data into Jackson's token model. Therefore, actual behavior depends at least on the Jackson version, the resolved SnakeYAML version, and the configured parser/loader options.

A YAML file may parse successfully in one environment yet produce different results in another if the dependency tree, scalar resolution rules, or alias limits differ. To keep data consistent, lock compatible versions, declare the supported dialect, configure duplicate-key handling and resource limits, and test using the exact factory/mapper used by the application.

## 1. Which components does Jackson read YAML through?

In Jackson Databind, YAML typically flows through the following components:

- `jackson-dataformat-yaml`: integrates YAML with Jackson Core/Databind.
- `YAMLFactory`: creates parsers and generators for YAML.
- `YAMLParser`: reads events from SnakeYAML and translates them into tokens Jackson understands.
- SnakeYAML: performs low-level YAML syntax parsing.
- `ObjectMapper` or `YAMLMapper`: maps tokens to Java objects and vice versa.

Reading flow:

~~~text
YAML file / String / InputStream
              |
              v
        YAMLFactory
              |
              v
          YAMLParser
              |
              v
          SnakeYAML
              |
              v
     Jackson token stream
              |
              v
        ObjectMapper
              |
              v
          Java object
~~~

Jackson does not define the entire YAML grammar itself. SnakeYAML handles syntax, while Jackson Databind is responsible for mapping parsed data to Java types.

This means `ObjectMapper` configuration does not replace SnakeYAML's loader configuration. To control duplicate keys, aliases, or code point limits, `LoaderOptions` must be configured when building the YAML factory.

## 2. Aligning Jackson and SnakeYAML versions

Jackson modules should be used from the same release line/version. For example, `jackson-databind`, `jackson-core`, and `jackson-dataformat-yaml` need to be compatible with each other.

SnakeYAML is typically declared as a transitive dependency of `jackson-dataformat-yaml`. The resolved version depends on the Jackson YAML module's POM and the project's dependency management.

Do not upgrade SnakeYAML independently to a new major version simply by overriding the dependency without checking the Jackson YAML module in use. SnakeYAML 2.x has API changes and runtime requirements compared to some 1.x lines; an older Jackson module may not be compatible with a forced newer version.

### 2.1. Maven: using the Jackson BOM

Example BOM declaration to keep Jackson modules on the same version:

~~~xml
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

    <dependency>
        <groupId>com.fasterxml.jackson.dataformat</groupId>
        <artifactId>jackson-dataformat-yaml</artifactId>
    </dependency>
</dependencies>
~~~

Replace `2.x.y` with a Jackson 2.x release chosen and tested by the project. If the application uses Jackson 3.x, use the exact BOM and artifact coordinates of that release line; do not mix 2.x and 3.x modules.

### 2.2. Gradle: using platform

~~~groovy
dependencies {
    implementation platform("com.fasterxml.jackson:jackson-bom:2.x.y")
    implementation "com.fasterxml.jackson.core:jackson-databind"
    implementation "com.fasterxml.jackson.dataformat:jackson-dataformat-yaml"
}
~~~

With Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.x.y"))
    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-yaml")
}
~~~

If source code directly imports `org.yaml.snakeyaml.LoaderOptions`, SnakeYAML must be present on the compile classpath. A transitive dependency usually provides it, but identify the actual version via dependency insight and consider declaring it directly per the project's dependency management policy.

### 2.3. Checking the dependency tree

Maven:

~~~bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson.dataformat:jackson-dataformat-yaml,org.yaml:snakeyaml
~~~

Gradle:

~~~bash
./gradlew dependencyInsight --dependency snakeyaml --configuration runtimeClasspath
~~~

Confirm that:

- Only one version of SnakeYAML is selected on the runtime classpath.
- The Jackson YAML module version matches Jackson Core/Databind.
- No other dependency forces SnakeYAML to an older or incompatible version.
- CI and production resolve the same dependency lock/BOM as the development environment.

Do not look only at the version declared in the build file; dependency mediation may select a different version than the developer intended.

## 3. YAML 1.1 and YAML 1.2 differ on scalars

YAML has many implicit typing rules. An unquoted scalar can be interpreted by a parser as a boolean, null, or number based on syntax and the schema/resolver.

Classic SnakeYAML used by the Jackson YAML module applies YAML 1.1-compatible rules in many cases. Do not assume that merely writing `%YAML 1.2` in a document will cause all scalars to automatically resolve according to YAML 1.2.

A common difference:

~~~yaml
enabled: on
approved: yes
disabled: off
answer: true
~~~

Under YAML 1.1 rules, words like `on`, `off`, `yes`, and `no` can be recognized as booleans. In the YAML 1.2 core schema, booleans are restricted to `true` and `false`; words like `on`, `off`, `yes`, and `no` are typically strings.

If the application expects the value to be a string, enclose it in quotes:

~~~yaml
enabled: "on"
approvalWord: "yes"
mode: "off"
~~~

If a boolean is wanted, use unambiguous syntax:

~~~yaml
enabled: true
disabled: false
~~~

### 3.1. Controlling YAML 1.1-style boolean words

Some versions of Jackson YAML provide `YAMLParser.Feature.PARSE_BOOLEAN_LIKE_WORDS_AS_STRINGS`. When enabled, words like `yes`, `no`, `on`, and `off` are read as Strings instead of booleans, while `true` and `false` remain booleans:

~~~java
YAMLFactory factory = YAMLFactory.builder()
    .enable(YAMLParser.Feature.PARSE_BOOLEAN_LIKE_WORDS_AS_STRINGS)
    .build();
~~~

This feature is useful when compatibility is needed with configuration files containing values like `on` or `yes` that carry string semantics. It does not turn the parser into a full YAML 1.2 implementation and does not replace quoting in new documents. Only use it if the pinned version of `jackson-dataformat-yaml` provides this feature; check Javadoc and test with the production mapper.

### 3.2. Commonly confused scalars

| Unquoted YAML | Can be resolved as | Clear way to write |
|---|---|---|
| `true`, `false` | Boolean | `true`, `false` |
| `yes`, `no`, `on`, `off` | Boolean under YAML 1.1 resolver | Quote if a String is desired |
| `null`, `~` | Null | Quote if a String is desired |
| `0123` | May be interpreted under YAML 1.1 numeric rules | Quote if an identifier |
| `0xFF` | Hexadecimal integer | Quote if a string |
| `1.25e3` | Number | Quote if a code or text |
| `2026-11-12` | May be recognized by resolver as timestamp/date | Quote if plain text |

For configuration data, values such as version strings, account codes, postal codes, IDs with leading zeros, and status names should be quoted if you do not want the parser to interpret them as another type.

### 3.3. Do not rely on YAML directives to change the resolver

YAML can contain directives such as:

~~~yaml
%YAML 1.2
---
enabled: on
~~~

However, do not treat directives as a portable way to force every library, SnakeYAML version, and Jackson configuration to use the same scalar schema. Verify the actual parser's behavior. If a contract requires strict YAML 1.2, choose a parser/engine supporting that exact schema and test separately; the Jackson YAML module using classic SnakeYAML should not be assumed by default to be a full YAML 1.2 implementation.

## 4. Creating YAMLFactory and ObjectMapper

Basic configuration:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.dataformat.yaml.YAMLFactory;

YAMLFactory factory = YAMLFactory.builder().build();
ObjectMapper mapper = new ObjectMapper(factory);
~~~

`YAMLMapper` can be used if you prefer a mapper API dedicated to YAML:

~~~java
import com.fasterxml.jackson.dataformat.yaml.YAMLMapper;

YAMLMapper mapper = new YAMLMapper();
~~~

Configure the factory before creating parsers/mappers. The factory holds parser policies for parsers created from it; do not alter policies while multiple requests are using the same factory.

If an application has multiple input types, create separate factories for each contract rather than using one global configuration indiscriminately across data sources.

## 5. Configuring LoaderOptions for SnakeYAML

`LoaderOptions` controls the rules and limits of the SnakeYAML loader. Jackson's YAML factory can accept these options when built.

Example:

~~~java
import org.yaml.snakeyaml.LoaderOptions;

import com.fasterxml.jackson.dataformat.yaml.YAMLFactory;

LoaderOptions loaderOptions = new LoaderOptions();

loaderOptions.setAllowDuplicateKeys(false);
loaderOptions.setMaxAliasesForCollections(20);
loaderOptions.setCodePointLimit(2_000_000);

YAMLFactory factory = YAMLFactory.builder()
    .loaderOptions(loaderOptions)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

The three settings above address three groups of issues:

- `setAllowDuplicateKeys(false)`: rejects mappings with repeated keys.
- `setMaxAliasesForCollections(20)`: limits the number of aliases referencing collections.
- `setCodePointLimit(2_000_000)`: limits the number of code points processed for a document according to SnakeYAML's rules.

The numeric values are examples only. Choose limits based on the application's valid YAML sizes and structures.

API names and configurability depend on the SnakeYAML version used by the Jackson YAML module. If a method is not on the compile classpath, inspect the dependency tree and the documentation for that exact version rather than forcing an incompatible SnakeYAML version at runtime.

## 6. Rejecting duplicate keys

YAML mappings are expected to have unique keys. However, if the parser allows duplicate keys, a document like the following can yield ambiguous results:

~~~yaml
user:
  role: viewer
  role: admin
~~~

One consumer might keep the first value, another might keep the last value, or a parser might report an error depending on configuration. This discrepancy is especially dangerous for security configuration: one validation layer might see `viewer`, while the downstream handler uses `admin`.

Set:

~~~java
loaderOptions.setAllowDuplicateKeys(false);
~~~

to instruct the parser to reject duplicate mapping keys.

Example:

~~~java
String yaml = """
    user:
      role: viewer
      role: admin
    """;

mapper.readValue(yaml, UserConfig.class);
~~~

With duplicate keys, parsing should fail rather than silently picking one value. Test the behavior on the actual SnakeYAML version because exception types/messages can vary across versions.

Do not confuse this setting with Jackson Core's `StreamReadFeature.STRICT_DUPLICATE_DETECTION`. Strict duplicate detection is a token-parser-level mechanism for formats supported by Jackson; for YAML, SnakeYAML's duplicate mapping key rule is controlled via LoaderOptions.

## 7. Limiting anchors and aliases

YAML supports anchors and aliases to reuse a node:

~~~yaml
defaults: &defaults
  timeout: 30
  retries: 3

serviceA:
  <<: *defaults
  endpoint: https://a.example

serviceB:
  <<: *defaults
  endpoint: https://b.example
~~~

The anchor `&defaults` names a node; the alias `*defaults` references that node again. The YAML merge key `<<` is also commonly used to inherit mappings.

Aliases are useful for large configurations, but a document with many aliases or complex reference structures can force the parser to process many nodes and consume excessive resources. Nested alias structures can also produce significantly expanded data after processing.

Use:

~~~java
loaderOptions.setMaxAliasesForCollections(20);
~~~

to limit the number of collection aliases accepted under SnakeYAML's rules. A value too low may reject valid configurations; a value too high reduces protective effectiveness. Set it according to actual needs and maintain tests for the largest supported configuration.

Do not enable unlimited aliases just to make one complex config file parse successfully. If an application does not need anchors/aliases, set a low limit and normalize configs to reduce abuse potential.

## 8. Limiting document size

`setCodePointLimit` caps the number of code points SnakeYAML processes for a document. This is a safeguard for large inputs, but it does not replace request limits at the HTTP or file upload layer.

~~~java
loaderOptions.setCodePointLimit(2_000_000);
~~~

Additional application-layer limits are needed:

- File or HTTP body size in bytes.
- Read duration and timeouts.
- Number of documents in a single stream.
- Number of entries in a mapping and elements in a sequence.
- Nesting depth.
- Number of aliases and graph complexity.
- String/number sizes if the parser version supports corresponding limits.

Code points are not the same as bytes. A Unicode character can occupy multiple bytes in UTF-8 yet count as a single code point. Thus, SnakeYAML's code point limit and the HTTP server's byte limit protect two different layers.

## 9. Configuring YAMLParser.Feature

In addition to `LoaderOptions`, the Jackson YAML module has parser-specific features. A common feature is:

~~~java
YAMLFactory factory = YAMLFactory.builder()
    .enable(YAMLParser.Feature.EMPTY_STRING_AS_NULL)
    .build();
~~~

`EMPTY_STRING_AS_NULL` controls interpreting empty YAML strings/scalars as null in the parser. This behavior affects how data enters Databind, so only enable it when the configuration contract wants empty values to have null semantics.

Distinguish these cases:

~~~yaml
missingValue:
explicitNull: null
emptyString: ""
quotedText: "null"
~~~

- `explicitNull` is explicitly null.
- `emptyString` is a quoted empty string.
- `quotedText` is the four-character string "null".
- `missingValue` is an empty/plain scalar; how the parser represents it may depend on features and version.

Do not enable `EMPTY_STRING_AS_NULL` globally if the application needs to distinguish empty strings from null. Verify actual output tokens and objects via tests on the exact module version.

Other parser features may be added across different Jackson YAML releases. Before using one, check the Javadoc for your exact version of `jackson-dataformat-yaml`; do not copy a feature from an online example and assume every release has it.

## 10. Distinguishing parser features and generator features

YAMLFactory creates both parsers for reading and generators for writing. Features on the two sides have different effects.

| Group | Example | Effect |
|---|---|---|
| LoaderOptions | `setAllowDuplicateKeys(false)` | Syntax and limits when reading |
| YAMLParser.Feature | `EMPTY_STRING_AS_NULL` | How the parser converts events/scalars into tokens |
| YAMLGenerator.Feature | `WRITE_DOC_START_MARKER` | How the generator emits YAML |
| Jackson Databind feature | `FAIL_ON_UNKNOWN_PROPERTIES` | How tokens map to Java objects |

For example, the generator can write a document marker:

~~~java
YAMLFactory factory = YAMLFactory.builder()
    .enable(YAMLGenerator.Feature.WRITE_DOC_START_MARKER)
    .build();
~~~

This feature affects YAML output such as the `---` marker; it does not alter the syntax accepted by the parser when reading.

Similarly, `MINIMIZE_QUOTES` or quoting options in the generator only affect how scalars are written. Do not use generator features to try to fix implicit typing issues when reading input.

## 11. YAML document markers and multi-document streams

YAML can contain one or more documents in the same stream. Common markers:

- `---`: starts a document.
- `...`: explicitly ends a document.

Example:

~~~yaml
---
name: service-a
port: 8080
---
name: service-b
port: 8081
~~~

If the contract allows only one document, reject inputs with extra root documents or trailing content using appropriate parser/mapper settings. Trailing tokens can be checked via `DeserializationFeature.FAIL_ON_TRAILING_TOKENS` if the Jackson YAML version supports the required behavior.

If the contract allows multiple documents, read and process each document with a clear lifecycle. Do not assume a single `readValue(...)` call will automatically return a List containing all YAML documents.

Conceptual example:

~~~java
try (JsonParser parser = factory.createParser(input)) {
    while (parser.nextToken() != null) {
        ConfigDocument document =
            mapper.readValue(parser, ConfigDocument.class);

        process(document);
    }
}
~~~

How multiple root documents are handled depends on YAMLParser behavior and the Jackson version. Test with markers, empty documents, and a truncated final document. If the application does not require multi-document streams, a single-document contract is simpler and easier to control.

## 12. YAML tags and application schemas

YAML has explicit tag syntax, for example:

~~~yaml
createdAt: !!str 2026-11-12
amount: !!float 12.50
~~~

Tags provide type information for nodes under YAML rules. The Jackson YAML module translates data from SnakeYAML into Jackson's token model; do not assume every custom tag is converted into a Java type the way the application expects.

If configuration files contain custom tags:

- Verify whether the parser version supports that tag.
- Verify whether the Jackson YAML module preserves, ignores, or rejects the tag.
- Do not let external tags determine arbitrary Java classes.
- Test tags on the production parser.
- Prefer simple YAML schemas that are portable across tools.

If custom tags must map to domain types, use an allowlisted conversion/validation step. Do not rely on free-form tags to trigger reflection or instantiate disallowed classes.

## 13. Using the YAML parser with ObjectMapper and DTOs

Once the factory is configured, Databind behaves similarly to JSON:

~~~java
public class ServiceConfig {
    private String name;
    private int port;
    private boolean enabled;

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public int getPort() {
        return port;
    }

    public void setPort(int port) {
        this.port = port;
    }

    public boolean isEnabled() {
        return enabled;
    }

    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }
}
~~~

YAML:

~~~yaml
name: payments
port: 8080
enabled: true
~~~

Reading:

~~~java
ServiceConfig config = mapper.readValue(yamlText, ServiceConfig.class);
~~~

Databind rules such as naming strategies, unknown property handling, custom deserializers, and validation still apply. Separate YAML syntax errors from DTO mapping errors:

- Syntax errors originate in the YAML parser/SnakeYAML.
- Type/property errors originate in Jackson Databind.
- Business errors must be checked after the object is created.

## 14. Validating configuration after parsing

Successful parsing only means the document is syntactically valid to the parser and mappable to the target type. It does not mean the configuration is valid for the application.

Example:

~~~yaml
name: payments
port: -1
enabled: true
~~~

This YAML can parse and bind into an object, yet a negative port is invalid.

Bean Validation or configuration-layer checks can be used:

~~~java
if (config.getPort() < 1 || config.getPort() > 65535) {
    throw new IllegalArgumentException("port is outside valid range");
}
~~~

For security-sensitive configurations, also check:

- Whether URLs/hosts are on an allowlist.
- Whether timeouts are within range.
- Whether file paths are within allowed directories.
- Whether credentials are retrieved from a secret manager instead of hardcoded in YAML.
- Whether unknown properties are rejected or preserved per contract.
- Whether default values are applied explicitly.

Do not use parse success as the sole validation.

## 15. Complete parser configuration for an application

The example below creates a factory with duplicate-key detection and limits on aliases and document size:

~~~java
import org.yaml.snakeyaml.LoaderOptions;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.dataformat.yaml.YAMLFactory;

public final class YamlMappers {
    private YamlMappers() {
    }

    public static ObjectMapper createConfigMapper() {
        LoaderOptions options = new LoaderOptions();
        options.setAllowDuplicateKeys(false);
        options.setMaxAliasesForCollections(20);
        options.setCodePointLimit(2_000_000);

        YAMLFactory factory = YAMLFactory.builder()
            .loaderOptions(options)
            .build();

        return new ObjectMapper(factory);
    }
}
~~~

This is a starting policy. Before production use, clearly establish:

- The Jackson release and resolved SnakeYAML version.
- The YAML dialect/scalar resolution that configuration files must follow.
- Whether aliases, merge keys, and multi-document streams are permitted.
- Whether duplicate keys are rejected.
- Whether code point/alias limits fit real data.
- Whether unknown properties in DTOs fail or are ignored.
- Whether parser errors are logged without printing the entire configuration file.

Do not share a mapper whose configuration changes per request. Create mappers/factories per stable contract and reuse them once configuration is complete.

## 16. Testing parser behavior by version

Write small tests that pin critical behaviors rather than only testing whether one large YAML file parses.

### 16.1. Testing scalar resolution

~~~java
@Test
void documentsBooleanLikeScalarBehavior() throws Exception {
    JsonNode node = mapper.readTree("""
        enabled: on
        label: "on"
        explicitBoolean: true
        """);

    // Assertions must reflect the chosen dialect/resolver
    // of the SnakeYAML version pinned by the application.
}
~~~

If the parser emits a boolean type for `on`, the test should clarify whether that is accepted by the contract or should be avoided by requiring producers to quote it.

### 16.2. Testing duplicate keys

~~~java
@Test
void rejectsDuplicateMappingKeys() {
    String yaml = """
        user:
          role: viewer
          role: admin
        """;

    assertThrows(
        Exception.class,
        () -> mapper.readValue(yaml, UserConfig.class)
    );
}
~~~

In production tests, replace `Exception.class` with the specific exception thrown by the SnakeYAML/Jackson version in use if you need to verify the error type.

### 16.3. Testing alias limits

Create YAML with an alias count exceeding the configured limit and verify the parser rejects it. Also include a test with a valid alias count so overly tight limits do not break real files.

### 16.4. Testing multi-document and trailing content

If only one document is allowed, verify the parser/mapper rejects a second document. If multiple documents are allowed, verify each document is read independently and a truncated final document is flagged as an error.

### 16.5. Running tests against the production dependency tree

Tests must use the same BOM, dependency lock, and YAMLFactory builder as the application. A test running with a different SnakeYAML version does not prove production behavior.

## 17. Upgrading Jackson or SnakeYAML

When upgrading versions, inspect layer by layer:

1. Release notes for the Jackson YAML module.
2. Dependency tree to see the new SnakeYAML version.
3. API of `LoaderOptions` and YAMLFactory builder.
4. Changes in resolver/implicit scalar typing.
5. Duplicate key and alias behavior.
6. Multi-document, tag, anchor, and merge key behavior.
7. Exception types/messages and error locations.
8. Resource limits and performance on representative files.

Do not run only happy-path deserialization tests. YAML configurations can be long-lived production data; a resolver change can alter a scalar's type without causing the parser to throw an exception.

If SnakeYAML must be upgraded to pick up a security patch, upgrade as part of a compatible Jackson YAML module combination. Do not keep an outdated parser version simply because current config files parse; likewise, do not force a new major version without verifying compatibility.

## 18. Common mistakes

**Declaring only jackson-dataformat-yaml without checking the dependency tree.** Another dependency may force SnakeYAML to an unintended version.

**Assuming a YAML 1.2 directive guarantees the YAML 1.2 core schema.** Classic SnakeYAML's actual resolver may use YAML 1.1 rules for scalars.

**Leaving identifiers unquoted.** Values like `on`, `yes`, `00123`, `0xFF`, or date-like strings may be interpreted as other types.

**Allowing duplicate keys.** Consumers may read different values, or a security configuration field may be overwritten.

**Not limiting aliases.** YAML anchors/aliases can increase processing complexity and resource usage.

**Limiting only code points while forgetting body size and timeouts.** Parser limits do not replace transport limits.

**Using a parser feature to control the generator.** `EMPTY_STRING_AS_NULL` is read behavior; `WRITE_DOC_START_MARKER` is write behavior.

**Assuming ObjectMapper automatically validates business configuration.** Successful parsing and binding can still produce negative ports, disallowed URLs, or excessive timeouts.

**Upgrading SnakeYAML's major version independently.** The Jackson YAML module may depend on specific APIs; upgrade as a compatible combination and re-test.

**Logging the entire YAML when parsing fails.** Config files may contain passwords, tokens, or internal endpoints. Log the request ID, normalized source name, and error location; do not print the raw document.

## 19. Takeaways

- The Jackson YAML module uses `YAMLFactory`/`YAMLParser` and relies on SnakeYAML to read syntax.
- Keep `jackson-core`, `jackson-databind`, and `jackson-dataformat-yaml` on the same release line; verify the actual SnakeYAML version in the dependency tree.
- Classic SnakeYAML has YAML 1.1-compatible scalar rules in many cases; do not assume YAML 1.2 semantics from a directive alone.
- Quote identifiers/text prone to implicit typing such as `on`, `yes`, `00123`, `0xFF`, or date-like strings.
- Use `LoaderOptions` to reject duplicate keys and limit aliases/code points.
- `YAMLParser.Feature` controls reading; `YAMLGenerator.Feature` controls writing; Databind features control object mapping.
- Explicitly decide whether anchors, aliases, merge keys, and multi-document streams are supported.
- Parser limits must be paired with body byte limits, timeouts, and application-layer limits.
- Successful parsing does not replace business validation or unknown-property checks.
- When upgrading Jackson/SnakeYAML, test scalar resolution, duplicate keys, aliases, document boundaries, and error handling against the production dependency tree.
