# Reviewing Default Changes Before Upgrading Versions

Upgrading Jackson to a new version is often treated as a routine dependency change. Yet Jackson is not just a JSON parsing library: it governs how Java objects are represented as JSON, how JSON is converted into objects, how invalid or missing data is handled, and how the parser responds to large or unusual payloads. A single default change can alter the JSON an API emits, cause previously accepted requests to be rejected, or convert data differently even though application code did not change.

Therefore, before upgrading versions, compare the **actual behavior of the currently running configuration** against the behavior of the target version. Do not simply compare version numbers or skim a changelog and conclude the application is unaffected. The exact same Jackson version can yield different results depending on whether it is instantiated with `new ObjectMapper()`, via Spring Boot auto-configuration, via a customizer, or via an `ObjectReader` with per-call feature overrides.

This lesson covers establishing a baseline, identifying configuration layers, comparing default changes across versions, building compatibility tests, upgrading dependencies safely, and catching regressions before deploying the new version to production.

## 1. Why Can Default Behavior Break Compatibility?

A default is the behavior used when the application does not explicitly configure an option. When a default changes, code stays the same yet results can shift.

For example, suppose an application has a DTO:

~~~java
public class CustomerRequest {
    private String customerId;
    private Integer age;

    // Getters and setters.
}
~~~

A client sends:

~~~json
{
  "customerId": "CUS-100",
  "age": "25",
  "legacyFlag": true
}
~~~

The application may be affected by several policies:

- Is `"25"` coerced into an integer or not?
- Is `legacyFlag`, absent from the DTO, rejected or ignored?
- If `age` is missing, does the object receive `null`, zero, or an error?
- If `age` is `null`, does the result differ from a missing field?
- If a response has a `null` property, is that property written to JSON?
- If an enum receives an unknown value, does the parser throw an error or use a fallback?
- If an object has deep nesting, how deep will the parser allow?

Some behaviors are governed by Jackson features; others come from annotations, modules, frameworks, or application code. When upgrading, locate the exact source producing each behavior.

## 2. Distinguishing Library Defaults from Effective Configuration

There is no single "Jackson default" for an entire application. Distinguish at least four layers:

1. **Library defaults:** behavior of `jackson-core`, `jackson-databind`, and modules with no additional configuration.
2. **Framework defaults:** Spring Boot or another framework may create an `ObjectMapper` with features pre-enabled or pre-disabled.
3. **Application configuration:** `ObjectMapper` beans, builder customizers, modules, serializers, deserializers, and converter configurations.
4. **Per-use overrides:** annotations on classes/properties, `ObjectReader`, `ObjectWriter`, or call-site code that alter behavior at a specific boundary.

For example:

~~~java
ObjectMapper mapper = new ObjectMapper();
~~~

does not necessarily share the same configuration as:

~~~java
@Autowired
ObjectMapper objectMapper;
~~~

A mapper supplied by Spring Boot may already have modules, customizers, and application properties applied. A mapper constructed manually in a test may lack those settings.

Configuration layering diagram:

~~~text
Jackson library defaults
          |
          v
Framework / Spring Boot defaults
          |
          v
Application ObjectMapper configuration
          |
          v
Annotations, mix-ins, modules
          |
          v
ObjectReader / ObjectWriter overrides
          |
          v
Actual JSON behavior
~~~

When comparing before and after an upgrade, measure the final layer: the behavior of the mapper/converter actually used by the application.

## 3. Identifying the Exact Running Dependencies

Before reading release notes, know which version of each artifact the application is running. Jackson is a suite of modules, not a single JAR.

Common artifacts:

| Artifact | Role |
|---|---|
| `jackson-core` | Streaming API, parser, and generator |
| `jackson-annotations` | Annotation metadata |
| `jackson-databind` | Object mapping, `ObjectMapper`, `ObjectReader`, `ObjectWriter` |
| `jackson-datatype-jsr310` | Java Time types |
| `jackson-datatype-jdk8` | `Optional` and certain JDK 8 types |
| `jackson-module-parameter-names` | Constructor parameter names |
| `jackson-module-kotlin` | Kotlin data classes and constructors |
| `jackson-dataformat-xml` | XML data binding |
| `jackson-dataformat-csv` | CSV data binding |
| `jackson-dataformat-yaml` | YAML data binding |

Use Gradle to inspect resolved dependencies:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

You can filter Jackson dependencies:

~~~bash
./gradlew dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
~~~

Repeat for `jackson-core`, `jackson-annotations`, and any modules the application uses. With Maven:

~~~bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson
~~~

Do not look only at versions in `build.gradle` or `pom.xml`. BOMs, dependency constraints, Spring Boot dependency management, and transitive dependencies can determine the final versions.

## 4. Keeping Jackson Modules Synchronized

Jackson artifacts share version compatibility relationships. During upgrades, avoid ending up with `jackson-databind` on a new version while `jackson-core` or `jackson-annotations` remain on an older version unexpectedly.

With Gradle, you can use the Jackson BOM:

~~~gradle
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:<version>"))

    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
}
~~~

Replace `<version>` with the selected, verified version. If Spring Boot manages Jackson via dependency management, consider upgrading Spring Boot/BOM according to the compatibility matrix rather than overriding individual artifacts arbitrarily.

Do not try to force all modules onto the same version by editing a single line while ignoring Spring Boot. Check:

- Versions managed by the BOM.
- Versions pinned by dependency constraints.
- Modules no longer used.
- Modules with mismatched versions.
- Transitive dependencies pulling in another version.
- Duplicate artifacts or conflicts on the runtime classpath.

## 5. Reading Release Notes Across Every Step of the Upgrade

If the application is on an older version and jumping across multiple minor/patch releases, review changes across all intermediate versions. A change introduced in an intermediate minor version still affects your app even if you do not stop at that version.

Reading workflow:

1. Identify the currently resolved versions.
2. Identify the target version and all intermediate versions.
3. Read release notes for `jackson-core`, `jackson-databind`, and active modules.
4. Search for entries related to defaults, coercion, parsers, serializers, annotations, security, and deprecations.
5. Note changes likely to impact real input/output.
6. Check migration notes and linked issues when a release note describes conditional changes.
7. Turn each relevant change into a test or configuration decision.

Do not read only the `jackson-databind` changelog. Changes in Core can affect parsers/generators; changes in Java Time or Kotlin modules can affect specific DTO groups.

## 6. Building a Before-and-After Comparison Matrix

Create a migration table with clear columns:

| Item | Current Version | Target Version | Config Source | Risk | Test |
|---|---|---|---|---|---|
| Unknown properties | Actual value | Actual value | Boot / mapper | Old requests rejected | Unknown field |
| Scalar coercion | Actual value | Actual value | Databind / coercion config | Data type change | String-to-number |
| Null/missing | Actual value | Actual value | Feature / annotation | Semantic mismatch | Missing vs. null |
| Date/time | Current output | Target output | `JavaTimeModule` / format | JSON contract change | Date golden |
| Enum | Current read/write | Target read/write | Feature / annotation | Client incompatibility | Unknown enum |
| Parser limits | Current threshold | Target threshold | `JsonFactory` | Payloads rejected | Boundary |

Do not fill in "same" just because no error has been seen yet. Every row should have evidence from configuration or tests. If a config setting cannot be inspected directly, note that behavior was verified by tests.

## 7. Defaults Commonly Worth Comparing

The features below commonly belong in a migration matrix. The table describes behavior groups and common vanilla Jackson concepts; **do not use this table in place of measuring your application's actual configuration**. Spring Boot, customizers, modules, annotations, or reader/writer overrides can alter results.

| Group | Feature / Behavior | What to Verify |
|---|---|---|
| Unknown fields | `FAIL_ON_UNKNOWN_PROPERTIES` | Are unknown fields rejected or ignored? |
| Null primitive | `FAIL_ON_NULL_FOR_PRIMITIVES` | Is `null` for `int`/`boolean` rejected? |
| Number coercion | `ACCEPT_FLOAT_AS_INT` | Is `2.7` into integer rejected or converted? |
| Enum numeric | `FAIL_ON_NUMBERS_FOR_ENUMS` | Can numbers be used as enum ordinals? |
| Single value array | `ACCEPT_SINGLE_VALUE_AS_ARRAY` | Is a single object accepted in place of a one-element array? |
| Array unwrapping | `UNWRAP_SINGLE_VALUE_ARRAYS` | Is a one-element array unwrapped into a scalar? |
| Trailing tokens | `FAIL_ON_TRAILING_TOKENS` | Is content after the root value rejected? |
| Empty bean | `FAIL_ON_EMPTY_BEANS` | Does an object with no properties fail serialization? |
| Date/time | `WRITE_DATES_AS_TIMESTAMPS` | Are dates written as timestamps or text? |
| Property inclusion | `JsonInclude` | Are `null`/empty/default values written out? |
| Case-insensitive | `ACCEPT_CASE_INSENSITIVE_PROPERTIES` | Are field names case-sensitive? |
| Parser constraints | `StreamReadConstraints` | What thresholds apply to depth/string/number? |
| Duplicate keys | Strict duplicate detection | How are duplicate keys in objects handled? |

Features can vary by version and initialization path. In particular, never assume a vanilla mapper's values match a Spring Boot mapper's values.

## 8. Unknown Properties: Strict or Tolerant?

`DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` governs how Jackson handles JSON properties absent from the target type and not captured by an any-setter or other mechanism.

Input:

~~~json
{
  "id": "ORD-1001",
  "newPartnerFlag": true
}
~~~

If the mapper is strict, unrecognized fields can cause deserialization to fail. If the mapper is tolerant or the DTO has `@JsonIgnoreProperties(ignoreUnknown = true)`, the field can be ignored.

Test both policies:

~~~java
@Test
void unknownPropertyPolicyIsExplicit() {
    ObjectMapper strict = new ObjectMapper()
        .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

    ObjectMapper tolerant = new ObjectMapper()
        .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

    String json = """
        {"id":"ORD-1001","newPartnerFlag":true}
        """;

    assertThrows(
        UnrecognizedPropertyException.class,
        () -> strict.readValue(json, OrderRequest.class)
    );

    assertEquals(
        "ORD-1001",
        tolerant.readValue(json, OrderRequest.class).getId()
    );
}
~~~

When upgrading versions, inspect both mapper configuration and DTO annotations. A DTO with `ignoreUnknown = true` remains tolerant even when the mapper is strict. Conversely, a reader with its own override can alter the mapper's policy.

Choose policy by contract: internal APIs needing typo detection may prefer strictness; APIs needing forward compatibility with producers adding fields may choose tolerance or capturing extension fields. Never let policy drift unintentionally across versions.

## 9. Scalar Coercion and Wrong-Type Data

Jackson can convert certain scalars from one JSON type to another Java type according to coercion policies. For example, the string `"25"` can become an integer in some configurations; floating-point numbers can convert to integers depending on features and coercion rules.

Test these inputs separately:

~~~json
{"quantity": 25}
~~~

~~~json
{"quantity": "25"}
~~~

~~~json
{"quantity": 25.8}
~~~

~~~json
{"quantity": ""}
~~~

~~~json
{"quantity": null}
~~~

Do not test only a single valid payload. A coercion change can turn previously accepted data into errors, or conversely allow off-contract data to slip through.

You can set explicit coercion policies using `CoercionConfig` on `ObjectMapper`/`MutableCoercionConfig` in supported versions. Exact APIs vary by version; consult Javadoc before using. For critical fields, clear DTO types paired with validation remain essential.

## 10. Missing Fields, `null`, and Primitives

These three cases are not identical:

~~~json
{}
~~~

~~~json
{"quantity": null}
~~~

~~~json
{"quantity": 0}
~~~

With Java primitive `int`, the object cannot represent `null`. When the field is missing or `null`, behavior depends on features and coercion policies; it may receive a default value or fail. With `Integer`, the application can distinguish `null` from `0`, yet must still define semantics for missing fields.

When upgrading, test fields that are:

- Required and non-null.
- Ignorable when missing.
- Assigned default values.
- Primitive types.
- Wrapper types.
- Annotated with `@JsonSetter(nulls = ...)` or `@JsonProperty(required = ...)`.

Do not rely on Java defaults to replace business validation. If quantity must be greater than zero, validate explicitly after deserialization.

## 11. Dates and Times: Changes That Easily Break API Contracts

Date/time is a high-regression area because output depends on modules, features, and annotations.

For instance, `Instant` or `LocalDateTime` may be written as a timestamp or an ISO string depending on configuration and Java Time type. With `JavaTimeModule`, behavior also ties to `WRITE_DATES_AS_TIMESTAMPS`.

Common configuration:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
~~~

Test actual output:

~~~java
@Test
void instantUsesExpectedWireFormat() throws Exception {
    Instant instant = Instant.parse("2026-11-12T08:30:00Z");

    String json = mapper.writeValueAsString(instant);

    assertEquals("\"2026-11-12T08:30:00Z\"", json);
}
~~~

Also test:

- `Instant`, `OffsetDateTime`, `ZonedDateTime`, `LocalDate`, and `LocalDateTime`.
- Timezones and offsets.
- Millisecond/nanosecond precision.
- Dates before/after epoch if timestamps are used.
- Custom formats via `@JsonFormat`.
- `null` values and missing fields.
- Parsing timezone-less strings into timezone-aware types.

Do not test only object round-trips with the same mapper. If writer and reader shift in the same direction, round-trips pass even though the JSON wire contract changed. Compare wire formats against independent fixtures.

## 12. Enums and Unknown Values

Enums can be written by name, ordinal, or a custom representation. During deserialization, an unknown value can fail or fall back if configured via appropriate annotations/features.

Example:

~~~java
public enum OrderStatus {
    NEW,
    PAID,
    SHIPPED
}
~~~

Contract tests:

~~~java
@Test
void enumIsWrittenByName() throws Exception {
    assertEquals(
        "\"PAID\"",
        mapper.writeValueAsString(OrderStatus.PAID)
    );
}
~~~

~~~java
@Test
void unknownEnumValueFollowsDeclaredPolicy() throws Exception {
    assertThrows(
        InvalidFormatException.class,
        () -> mapper.readValue("\"REFUNDED\"", OrderStatus.class)
    );
}
~~~

If forward compatibility is required, consider `@JsonEnumDefaultValue` alongside the feature enabling unknown enum defaults, depending on version. Explicitly verify how the feature is enabled and whether the enum defines a fallback.

Do not use ordinals as a wire contract if enums may be reordered. Inserting an enum constant at the top shifts ordinals of existing values.

## 13. Nulls and Property Inclusion When Serializing

`JsonInclude` controls which properties are written to JSON. Common policies:

- `ALWAYS`: write properties including `null`.
- `NON_NULL`: omit `null` properties.
- `NON_EMPTY`: omit empty values according to the type's semantics.
- `NON_DEFAULT`: omit values considered default.

Example:

~~~java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class CustomerResponse {
    private String id;
    private String nickname;

    // Getters and setters.
}
~~~

Or mapper configuration:

~~~java
mapper.setSerializationInclusion(JsonInclude.Include.NON_NULL);
~~~

When upgrading, test individually:

- `null` properties.
- Empty strings.
- Empty collections.
- Empty maps.
- Primitive zero/`false`.
- `null` wrappers.
- Properties with dedicated annotations overriding global policy.

Do not treat `NON_EMPTY` and `NON_NULL` as equivalent. Changing inclusion affects clients that distinguish "field omitted" from "field sent as `null`".

## 14. Property Naming, Annotations, and Visibility

A DTO may use Java camelCase names while the wire contract uses `snake_case`:

~~~java
@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public class CustomerRequest {
    private String customerId;
}
~~~

Or the mapper may configure a global naming strategy. When upgrading, check:

- Whether `@JsonProperty` overrides the naming strategy.
- Whether `@JsonAlias` still accepts legacy names.
- Field/getter/setter visibility.
- Whether private fields are discovered.
- Whether boolean getters like `isActive()` yield the expected property name.
- `@JsonIgnore`, `@JsonIgnoreProperties`, and mix-ins.
- Constructor/creator parameter names.
- Java `record` and Kotlin constructor metadata if used.

Test both output names and input names. A serializer might write `customer_id` while the deserializer rejects that name if mix-in or visibility settings differ.

## 15. Constructors, Records, and Creator Discovery

Jackson can instantiate objects via no-arg constructors/setters, `@JsonCreator`, constructor parameter names, Java record canonical constructors, or module-specific mechanisms.

When upgrading, test DTOs using:

- Immutable classes.
- Java records.
- Lombok-generated constructors.
- `@JsonCreator` with `@JsonProperty`.
- Overloaded constructors.
- Parameter names dependent on compiler flags.
- Kotlin data classes and the Kotlin module.

Explicit creator example:

~~~java
public class Money {
    private final BigDecimal amount;
    private final String currency;

    @JsonCreator
    public Money(
            @JsonProperty("amount") BigDecimal amount,
            @JsonProperty("currency") String currency) {
        this.amount = amount;
        this.currency = currency;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getCurrency() {
        return currency;
    }
}
~~~

Explicit creator metadata reduces reliance on auto-detection. Still, test on the exact JDK/compiler/modules used in production; a unit test running on a different classpath can mask parameter-metadata issues.

## 16. Trailing Tokens and Duplicate Object Keys

Standard JSON text has a single root value. However, some parsers can be configured to read one root value and ignore trailing content, or to handle duplicate object keys under a specific policy.

Trailing content example:

~~~text
{"id":"ORD-1"} {"id":"ORD-2"}
~~~

Duplicate key example:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

When upgrading, verify:

- Whether `FAIL_ON_TRAILING_TOKENS` is enabled.
- Whether strict duplicate detection is enabled on `JsonFactory`.
- Whether the parser allows comments, single quotes, unquoted field names, or non-numeric numbers.
- Whether `readValue()` and sequence-reading APIs match input framing.

Duplicate keys deserve special attention because different systems keep the first value, keep the last value, or reject. If JSON drives authorization or sensitive configuration, enforce an explicit policy rather than relying on parser defaults.

## 17. Parser Constraints and Resource Limits

Jackson Core includes `StreamReadConstraints` in supported versions. Limits commonly needing comparison include:

- Maximum nesting depth.
- Maximum string token length.
- Maximum number token length.

When upgrading versions, do not check only for API changes; inspect library default constraints alongside values configured by your application. An application might inherit new library defaults unless Spring Boot or a custom `JsonFactory` applies its own policy.

Explicit configuration example:

~~~java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(32)
    .maxStringLength(65_536)
    .maxNumberLength(128)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

Token limits are not total request byte limits or record count limits. Continue enforcing upload size, decompressed size, record count, batch size, and concurrency at the appropriate layers.

If the application relies on specific default constraints, make them explicit in configuration and test boundaries so version upgrades do not silently change policies.

## 18. Polymorphic Deserialization and Security

Polymorphic deserialization allows a property or root value to instantiate a subtype based on type metadata. This area requires careful checks on upgrades because it involves both security and data compatibility.

Avoid enabling global default typing for untrusted JSON without a safe subtype policy. When polymorphism is required:

- Prefer explicit discriminators in the contract.
- Use subtype allowlists.
- Use `PolymorphicTypeValidator` in supported APIs.
- Never let arbitrary payloads select any class on the classpath.
- Test valid subtypes, disallowed subtypes, and unknown type IDs.
- Review `@JsonTypeInfo` and `@JsonSubTypes` annotations.
- Check legacy data whose type IDs may have been renamed or moved across packages.

An upgrade can prevent old type IDs from resolving or tighten validator checks on subtypes. Never fix this by loosening the allowlist excessively; define the valid subtype set by domain.

## 19. Modules and Registration Order

Modules add serializers, deserializers, type modifiers, or support for specific Java types. Common modules include Java Time, JDK 8 `Optional`, Kotlin, and parameter names.

When upgrading versions, check:

- Whether modules belong to the same version line as core/databind.
- Whether modules are registered automatically or manually.
- Whether any module is registered twice.
- Whether module registration order affects serializers/deserializers.
- Whether the framework auto-discovers modules on the classpath.
- Whether custom modules depend on deprecated APIs or changed signatures.

Example:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .addModule(new Jdk8Module())
    .build();
~~~

Do not combine manual module registration with auto-discovery without knowing whether duplicates occur. Inspect the actual registered module list and test the data types each module handles.

## 20. Deprecated APIs and Legacy Configuration

Jackson may deprecate APIs before removing them in a later major version. During upgrades, compiler warnings are signals to address, though not every deprecated API must be replaced immediately in the same patch release.

Categorize them:

- Deprecated APIs that still work with no urgent migration requirement.
- APIs with direct drop-in replacements.
- APIs with altered semantics or removed support.
- Legacy features superseded by a new config API.
- Internal extension points without compatibility guarantees.

For example, many settings previously called directly on the mapper may have corresponding builder or config-object APIs. Prefer the API recommended by the target version's docs, without mass-refactoring settings without semantic verification tests.

Do not ignore warnings in custom modules or custom converters. An overridden method whose signature no longer matches can cause an extension point to silently stop firing as expected.

## 21. Generating an Effective Mapper Configuration Report

You can log features of the Spring-injected mapper. For example, a diagnostic component active only under a migration profile:

~~~java
@Component
@Profile("jackson-migration-report")
public class JacksonConfigurationReporter implements ApplicationRunner {
    private final ObjectMapper mapper;

    public JacksonConfigurationReporter(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public void run(ApplicationArguments args) {
        for (SerializationFeature feature : SerializationFeature.values()) {
            log.info("jackson.serialization.{}={}",
                feature, mapper.isEnabled(feature));
        }

        for (DeserializationFeature feature : DeserializationFeature.values()) {
            log.info("jackson.deserialization.{}={}",
                feature, mapper.isEnabled(feature));
        }

        for (MapperFeature feature : MapperFeature.values()) {
            log.info("jackson.mapper.{}={}",
                feature, mapper.isEnabled(feature));
        }

        log.info("jackson.modules={}", mapper.getRegisteredModuleIds());
    }
}
~~~

This report is useful, though incomplete. It does not automatically capture per-type overrides, annotations, mix-ins, coercion rules, parser factory options, or separate `ObjectReader`/`ObjectWriter` settings.

Run the report on the actual mapper inside the Spring context. If the application has multiple mappers/converters, record each mapper's bean name and purpose; inspecting one arbitrary bean does not prove every endpoint uses the same policy.

Do not log sensitive configuration or leave the reporter enabled permanently if it produces log noise. Use a migration profile and save outputs as upgrade artifacts.

## 22. Building a Baseline JSON Fixture Suite

Create a small but representative fixture set for the real contract:

~~~text
src/test/resources/jackson-baseline/
  valid-minimal.json
  valid-full.json
  unknown-property.json
  missing-field.json
  explicit-null.json
  scalar-coercion.json
  enum-unknown.json
  date-time.json
  nested-boundary.json
  trailing-content.json
  duplicate-key.json
~~~

Each fixture should answer a concrete question. For example:

- Minimal payload: which required fields must be present?
- Unknown property: forward compatibility or strict validation?
- Missing/null: do legacy clients omit fields?
- Scalar coercion: are numeric strings accepted?
- Date/time: are timezone and precision stable?
- Trailing content: does the parser reject extra root values?
- Duplicate key: does the application detect ambiguous data?

Fixtures should be independent of code generating expected values. If expected JSON is generated by the very mapper under test, tests may repeat the same bug or default shift undetected.

## 23. Comparing Serialization Output Before and After Upgrade

There are two ways to compare JSON output:

1. **Semantic comparison:** parse both into JSON trees and compare structure/content.
2. **Exact byte/text comparison:** used when whitespace, property order, escaping, or lexical form is part of the contract.

Semantic comparison example:

~~~java
JsonNode expected = baselineMapper.readTree(expectedJson);
JsonNode actual = upgradedMapper.readTree(actualJson);

assertEquals(expected, actual);
~~~

This ignores object property order and fits cases where consumers care only about JSON structure. However, it can still overlook lexical differences like number formatting or escaping. If consumers depend on exact formatting, add separate text/byte tests.

Cases needing golden outputs:

- Date/time formatting.
- Enum representation.
- Null/empty inclusion.
- Decimal scale and numeric formatting.
- Property naming.
- Polymorphic type metadata.
- Escaping of Unicode or HTML-sensitive characters if required by contract.
- Array ordering.
- Root wrapping or unwrapping.

Do not automatically regenerate all golden files when tests fail. First determine whether the new output is an acceptable change or a regression.

## 24. Running the Same Contract Tests Across Both Versions

An effective approach is running the same test suite on the current version and target version in two separate build/test jobs. Do not attempt to load two `jackson-databind` versions with the same package into a regular classloader; classpath conflicts make results unreliable.

A pipeline can run two jobs:

~~~text
                Shared contract fixtures
                         |
               +---------+---------+
               |                   |
               v                   v
       Current Jackson       Target Jackson
          test suite            test suite
               |                   |
               v                   v
       Baseline results      Candidate results
               |                   |
               +---------+---------+
                         |
                         v
                 Compare behavior
~~~

Save outputs from each job:

- Resolved dependency tree.
- Mapper configuration report.
- Test results.
- Golden serialization output.
- Exception types for invalid fixtures.
- Performance measurements if relevant.

If the target version lives on a separate branch, keep shared fixtures and test sources identical so the two jobs do not accidentally run different test suites.

## 25. Checking Spring Boot Configuration and Converters

In Spring MVC applications, `MappingJackson2HttpMessageConverter` normally uses the mapper configured by Boot or the application. A mapper injected into a service may not match every converter if the application registers custom converters.

When upgrading Spring Boot alongside Jackson, review:

- Spring Boot version and dependency management.
- Jackson BOM version managed by Boot.
- `spring.jackson.*` properties.
- `Jackson2ObjectMapperBuilderCustomizer`.
- Application-declared `ObjectMapper` beans.
- `WebMvcConfigurer` and custom converters.
- Media types and converter ordering.
- Dedicated mappers for vendor media types or partner APIs.

Test with `@WebMvcTest`/MockMvc to verify actual requests are read under the intended policy. Testing `ObjectMapper` directly does not prove converters in the Spring context use the right bean or settings.

## 26. Do Not Let Baseline Tests Rely on Implicit Settings

A test can pass on a developer machine yet fail in CI if mappers come from different auto-configurations or module classpaths.

Guidelines:

- Use consistent dependency management.
- Do not construct mappers manually if the goal is to test Spring's mapper.
- When testing an isolated policy, create factories/mappers with explicitly configured features.
- Record registered modules.
- Test dates/times with explicit timezones.
- Do not rely on machine locale or default timezone.
- Use explicit UTF-8 fixtures.
- Do not assert property order unless required by contract.
- Do not use reflection into Jackson's internal fields to read config.
- Do not use global default overrides that leak into other tests.

Every test should describe expected behavior rather than checking only a feature flag. For example, testing `"quantity": "25"` is better than merely asserting `ACCEPT_FLOAT_AS_INT` is enabled.

## 27. Assessing Changes by Risk Level

Not every default change carries the same impact. Categorize them:

| Severity | Examples | Handling |
|---|---|---|
| High | Polymorphic subtype policy, parser security limits, unknown property handling on critical APIs | Must have explicit tests and decisions before release |
| High | Date/time or enum wire format changes | Golden contract tests and client compatibility plan |
| Medium | Scalar coercion, missing/null, empty collections | Boundary tests and production data checks |
| Medium | Module discovery, constructor detection, naming | DTO-focused regression tests |
| Lower | Pretty print, whitespace, or non-contract property order | Confirm consumers do not depend on lexical output |

Classification must reflect actual data and consumers. A seemingly minor change like omitting `null` properties can cause failures if clients distinguish absent fields from `null` fields.

## 28. Deciding Whether to Keep New Defaults or Pin Legacy Behavior

Once a change is detected, there are three choices:

1. **Accept the new default:** if it fits the contract and does not break consumers.
2. **Configure explicitly to preserve old behavior:** if APIs need compatibility during a transition period.
3. **Change the contract intentionally:** if fixing legacy behavior, apply versioning, documentation, and client notice.

Example explicitly enabling strict unknown-property handling:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
~~~

Or allowing a specific DTO to ignore unknown fields:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public class PartnerWebhook {
    private String eventId;
}
~~~

Do not flip a global feature just to fix a single endpoint. If two APIs have different contracts, consider separate mappers/converters or DTO-level policies rather than altering every endpoint.

Explicit configuration keeps behavior stable across subsequent upgrades, though it creates maintenance responsibility. Document the rationale and tests so future engineers know the choice was intentional.

## 29. Step-by-Step Rollout and Rollback

A safe deployment flow:

1. Select target version and verify JDK/Spring Boot compatibility.
2. Update the BOM or dependency management.
3. Inspect the dependency tree to confirm all Jackson modules resolve properly.
4. Run unit and contract tests on the new version.
5. Run integration tests through Spring MVC converters.
6. Run appropriate performance/security tests.
7. Compare mapper configuration logs and golden outputs.
8. Deploy to staging with representative data.
9. Monitor deserialization/serialization errors, 400/406/415 responses, latency, heap, and GC.
10. Roll out via canary or instance cohorts if supported.
11. Keep dependency/application artifact rollback available.
12. Once stable, update documentation and remove unnecessary compatibility overrides.

Rollback must account for data already written by the new version. If the new version serialized a format the old version cannot read, reverting to the old binary will not automatically restore data compatibility. Maintain compatible formats during rollout or prepare a separate data migration plan.

## 30. Checklist for a Jackson Upgrade

### Before Changing Dependencies

- [ ] Record current versions of core, databind, annotations, and modules.
- [ ] Identify which BOM manages Jackson.
- [ ] Identify actual mappers in the Spring context.
- [ ] List custom converters and dedicated mappers.
- [ ] Record mapper features and modules.
- [ ] Gather key request/response fixtures.
- [ ] Read release notes and security notes across all intermediate versions.

### During Version Upgrade

- [ ] Keep artifacts/modules mutually compatible.
- [ ] Run the same contract tests on the target version.
- [ ] Check unknown fields, coercion, null/missing, and enums.
- [ ] Check date/time, naming, constructors, and polymorphism.
- [ ] Check parser constraints and duplicate/trailing tokens.
- [ ] Check custom serializers/deserializers and deprecated APIs.
- [ ] Check Spring Boot properties and converter selection.

### Before Production

- [ ] Run integration tests and tests with representative payloads.
- [ ] Measure latency, throughput, heap, and GC.
- [ ] Check 400/406/415 responses and error payloads.
- [ ] Confirm logs do not expose sensitive payloads.
- [ ] Prepare a canary and rollback plan.
- [ ] Document every override preserving legacy behavior.
- [ ] Remove overrides only after tests prove they are no longer needed.

## 31. Common Mistakes

### Changing only the `jackson-databind` version

Core, annotations, and datatype modules may drift. Inspect the runtime dependency tree and BOM.

### Reading release notes only for the target version

Changes in intermediate versions still apply. Read the full upgrade range and relevant modules.

### Comparing a vanilla `ObjectMapper` instead of the application mapper

Spring Boot may apply customizers and properties. Test mappers/converters inside the Spring context.

### Assuming the new default is always better

New defaults may be safer yet incompatible with legacy contracts. Decide based on real consumers and data.

### Testing only round-trips

Writer and reader may shift together, keeping round-trips green while wire formats change. Compare against independent fixtures.

### Updating golden files to make tests pass

Golden outputs are contract evidence. Update them only after identifying and approving the change.

### Overriding global defaults to fix one endpoint

This can alter every mapper in the JVM. Prefer per-mapper, per-reader, or per-DTO policies.

### Ignoring custom modules and converters

Custom serializers or vendor converters may behave differently from the default mapper. Inventory all JSON/XML/CSV boundaries used by the application.

### Upgrading Jackson and Spring Boot simultaneously without isolating causes

If regressions appear, it is hard to tell whether Jackson or the framework caused them. When possible, separate changes into steps while keeping shared contract tests.

### Having no data-format rollback plan

Code rollback alone fails if new outputs were stored or sent to old consumers. Maintain data compatibility during rollout.

## 32. Workflow for Reviewing Default Changes

1. Identify current and target versions across all Jackson artifacts.
2. Check BOM, dependency constraints, and runtime classpath.
3. Read release notes for core, databind, and relevant modules across the entire upgrade range.
4. Identify which mapper is used by each converter and service.
5. Record feature flags, modules, naming, date/time, inclusion, and parser constraints.
6. Gather representative JSON fixtures for requests, responses, and stored data.
7. Run the same contract tests on current and target versions.
8. Compare JSON semantics, wire formats, exceptions, and resource behavior.
9. Turn each significant change into a decision: accept, pin old config, or version the contract.
10. Apply explicit configuration at the right scope.
11. Run MVC/integration, security, and performance tests.
12. Deploy to staging/canary, monitor metrics, and keep rollback ready.
13. Document overrides, rationale, and protective tests.

## 33. Summary Reference Table

| Item | What to Compare |
|---|---|
| Dependency versions | `jackson-core`, `jackson-databind`, `jackson-annotations`, modules |
| Dependency management | BOM, Spring Boot, and resolved versions |
| Effective mapper | Beans, customizers, converters, and reader/writer overrides |
| Unknown fields | `FAIL_ON_UNKNOWN_PROPERTIES` |
| Coercion | String/number, float-to-int, empty string, and `null` |
| Missing fields | Primitives, wrappers, creators, and required properties |
| Serialization | Null inclusion, date/time, enum, naming, and numeric output |
| Deserialization | Unknown enum, case sensitivity, aliases, and constructors |
| Parser behavior | Trailing tokens, duplicate keys, and non-standard JSON |
| Resource limits | `StreamReadConstraints`, request bytes, record counts |
| Security | Polymorphic typing, subtype allowlists, and payload logging |
| Module behavior | Java Time, JDK 8, Kotlin, and custom modules |
| Framework integration | Spring Boot auto-configuration and converter ordering |
| Compatibility evidence | Golden fixtures, contract tests, and MVC tests |
| Rollout | Staging, canary, metrics, and rollback |

## 34. Conclusion

Reviewing default changes before upgrading Jackson means comparing your application's actual behavior—not just the defaults of a fresh `ObjectMapper`. That behavior is shaped by Jackson core/databind, modules, Spring Boot, configuration beans, converters, annotations, and reader/writer overrides.

Record the dependency tree and mapper configuration, read release notes across the entire upgrade range, and use independent fixtures to compare serialization, deserialization, coercion, null/missing handling, date/time, enums, parser constraints, and security policies. For each change, decide explicitly whether to accept the new default, pin the old behavior via explicit configuration, or evolve the contract with versioning. Run the same contract tests on current and target versions, verify inside the Spring context, roll out with monitoring, and keep rollback compatible with persisted data. This turns a dependency bump into an evidence-backed, controlled change.
