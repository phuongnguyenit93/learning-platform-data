# Assessing API and Module Changes When Migrating Jackson Major Lines

Upgrading Jackson from one minor/patch release to a newer one within the same major line usually has far less impact than migrating from Jackson 2.x to Jackson 3.x. When changing major lines, an application must simultaneously handle dependency coordinates, Java packages, JDK baseline, modules, custom serializers/deserializers, and framework integration. Code compiling cleanly also does not prove that JSON wire contracts remain compatible.

A safe migration must evaluate three separate layers:

1. **Build/source compatibility:** does the project resolve dependencies cleanly and compile against the new APIs?
2. **Runtime behavior:** do mappers, modules, annotations, coercion, dates/times, and exceptions still behave as before?
3. **Wire compatibility:** does sent/received JSON preserve the field names, data types, null semantics, discriminators, and formats consumers expect?

This lesson focuses on the process of assessing and migrating from Jackson 2.x to Jackson 3.x, while also applying to other major upgrades. Maven/Gradle examples illustrate both release lines; always use the exact versions supported by Spring Boot or your project's dependency management.

## 1. Distinguishing In-Line Upgrades from Major Migrations

Not every version bump carries the same risk.

| Change | Typical Severity | Required Actions |
|---|---|---|
| Patch release in same major | Low to medium | Read release notes/security fixes, run regression tests |
| Minor release in same major | Medium | Check new/deprecated APIs, defaults, and module compatibility |
| Jackson 2.x to 3.x | High | Update dependencies/packages, check JDK, framework integration, and behavior |
| Changing a single module | Medium to high | Verify module aligns with release line and Databind compatibility |
| Spring Boot major upgrade | High | Evaluate Spring, Jackson, HTTP converters/codecs, and dependency graph together |

Do not treat swapping `jackson-databind` as the entire migration. Jackson spans multiple artifacts: Core, Databind, Annotations, datatype modules, dataformat modules, and language/framework integration modules.

If an application upgrades Spring Boot's major version at the same time as Jackson's major version, isolate whether errors stem from framework changes or Jackson changes. Split changes into steps or at least clear commits/branches to simplify triage.

## 2. Foundational Changes When Moving from Jackson 2 to Jackson 3

Jackson 3 is a major line introducing source/binary compatibility changes. Foundational differences to inventory:

- Primary Java packages move from `com.fasterxml.jackson.*` to `tools.jackson.*`.
- Maven group IDs for Jackson artifacts move to `tools.jackson...` groups.
- Jackson 3 requires Java 17 or higher; applications running on older JDKs cannot just swap dependencies and keep building.
- Modules and integrations must be Jackson 3-compatible releases; Jackson 2 modules cannot be registered directly on a Jackson 3 mapper.
- The Spring Boot/Spring Framework release line dictates which Jackson integration is supported and which converters/codecs are used.
- APIs, SPIs, and some defaults may change; check the migration guide and release notes for the exact target version.

Package examples:

| Jackson 2.x | Jackson 3.x |
|---|---|
| `com.fasterxml.jackson.core.JsonParser` | `tools.jackson.core.JsonParser` |
| `com.fasterxml.jackson.core.JsonFactory` | `tools.jackson.core.JsonFactory` |
| `com.fasterxml.jackson.databind.ObjectMapper` | `tools.jackson.databind.ObjectMapper` |
| `com.fasterxml.jackson.databind.JsonNode` | `tools.jackson.databind.JsonNode` |
| `com.fasterxml.jackson.annotation.JsonProperty` | `tools.jackson.annotation.JsonProperty` |
| `com.fasterxml.jackson.datatype.jsr310.JavaTimeModule` | `tools.jackson.datatype.jsr310.JavaTimeModule` |

This is a systematic package change. A single source file may require updating imports in many places, including tests, custom modules, mix-ins, helpers, and DTO annotations.

Do not run blind search-and-replace across the entire repository. Strings like `com.fasterxml.jackson` may appear in documentation, configuration keys, reflection strings, metadata, or third-party dependencies. Update source imports and build coordinates deliberately, then inspect the diff.

## 3. Java Baseline and Toolchain

Jackson 3 sets a Java 17 baseline. Before changing dependencies, check:

- The JDK used to run builds on developer machines.
- JDK toolchains in Gradle or Maven compiler configuration.
- CI JDKs.
- Container/production runtime JDKs.
- JDKs used by build plugins, annotation processors, and test runtimes.

Gradle toolchain example:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

Maven compiler example:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

Do not change only `sourceCompatibility` while overlooking runtime. Bytecode may compile to a target newer than the production environment.

If the application must still support Java runtimes older than 17, stay on Jackson 2.x or plan a runtime upgrade path prior to adopting Jackson 3.

## 4. Dependency Coordinates and BOMs

Jackson 2 and Jackson 3 use different group IDs. Update both the BOM and direct artifacts consistently.

Illustrative Maven overview:

~~~xml
<!-- Jackson 2.x -->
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

<!-- Jackson 3.x: use the 3.x release line BOM -->
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>tools.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>3.x.y</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Gradle example for Jackson 3:

~~~groovy
dependencies {
    implementation(platform("tools.jackson:jackson-bom:3.x.y"))
    implementation("tools.jackson.core:jackson-databind")
    implementation("tools.jackson.datatype:jackson-datatype-jsr310")
}
~~~

Module group/artifact names reflect their respective release lines. Verify the BOM and repository metadata for the target version before finalizing coordinates, especially for third-party modules.

If using Spring Boot, prefer the BOM provided by the selected Spring Boot release. Do not override `jackson-databind` or SnakeYAML/CBOR/YAML modules individually if Boot does not support that combination yet. If an override is unavoidable, document the reason and verify the dependency graph/runtime.

### 4.1. Artifacts to Audit in the Project

Do not search only for `jackson-databind`. Audit:

- `jackson-core`
- `jackson-annotations`
- `jackson-databind`
- `jackson-datatype-*`
- `jackson-module-*`
- `jackson-dataformat-*`
- Spring Boot/Spring Framework Jackson integrations
- Jackson modules provided by internal or third-party libraries
- Test fixtures, plugins, and code generators depending on Jackson

Dependencies can be pulled transitively by Spring Boot starters, HTTP clients, search clients, database libraries, message brokers, or SDKs. A leftover 2.x artifact can cause compile/runtime conflicts or introduce two different mapper generations into the same application.

## 5. Checking the Dependency Graph Before and After Migration

Maven:

~~~bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson,tools.jackson
~~~

Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Use `dependencyInsight` to locate who pulls in an older module:

~~~bash
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
~~~

After migration, verify:

- All Jackson artifacts at runtime belong to the intended release line.
- No `com.fasterxml.jackson.*` 2.x modules remain on the classpath of an app fully migrated to 3.x.
- External modules have Jackson 3-compatible releases.
- No forced versions or unexpected conflict resolution results exist.
- CI and production share the same lockfile/BOM.
- Test dependencies do not pull Jackson 2 back in.

Do not assume the dependency graph is clean just from reading build files. Dependency mediation can select versions different from direct declarations.

## 6. Source Migration: Updating Imports and APIs

Once the dependency set and JDK are selected, update imports to the new packages.

Jackson 2 example:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;

ObjectMapper mapper = JsonMapper.builder()
    .build();
~~~

Jackson 3 equivalent:

~~~java
import tools.jackson.core.JsonFactory;
import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.json.JsonMapper;

ObjectMapper mapper = JsonMapper.builder()
    .build();
~~~

This illustrates package updates for corresponding APIs; it does not imply every method or constructor on every class stays identical. For custom code, read the Javadoc and migration notes for the exact 3.x version.

Commonly overlooked locations:

- Imports in production sources.
- Test sources and test utilities.
- Annotations on DTOs/records.
- Custom serializers/deserializers.
- `SimpleModule` and module setup code.
- Mix-in classes.
- Exception handlers and error-classification code.
- Helpers taking `JsonParser`, `JsonGenerator`, `JsonNode`, or `ObjectMapper`.
- Reflection or class-name strings.
- Documentation examples and code snippets compiled in tests.

If an internal library exposes a public API accepting `com.fasterxml.jackson.databind.ObjectMapper`, switching to `tools.jackson.databind.ObjectMapper` is a breaking API change for that library itself. Release a new version with migration notes for consumers rather than changing imports internally and assuming binary compatibility.

## 7. Updating Annotations and Model Contracts

Annotations also belong to Jackson packages and must move to the matching release line:

~~~java
// Jackson 2
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.annotation.JsonIgnore;
~~~

~~~java
// Jackson 3
import tools.jackson.annotation.JsonProperty;
import tools.jackson.annotation.JsonIgnore;
~~~

Annotations may keep similar names and purposes, yet actual APIs and behavior in the target version must be verified.

Audit annotation groups:

- `JsonProperty`, `JsonAlias`, `JsonIgnore`
- `JsonInclude`, `JsonFormat`
- `JsonCreator`, `JsonValue`
- `JsonTypeInfo`, `JsonSubTypes`, `JsonTypeName`
- `JsonView`, `JsonFilter`
- `JsonIdentityInfo`
- `JsonSerialize`, `JsonDeserialize`
- Mix-in annotations

Test both serialization and deserialization. An annotation may affect only one direction, or its behavior when placed on fields/getters/constructor parameters may shift due to introspection or defaults.

In particular, never treat package migration as sufficient for polymorphic types. Type IDs, default typing, subtype allowlists, and unknown-subtype handling are part of the contract and security boundary.

## 8. Migrating Custom Serializers/Deserializers and Module SPIs

Jackson extension code often depends directly on Core/Databind classes. This is where compile errors commonly appear after a major change.

Jackson 2 module example:

~~~java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.SerializerProvider;

public class MoneySerializer extends JsonSerializer<Money> {
    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {
        generator.writeString(value.toPlainString());
    }
}
~~~

In Jackson 3, corresponding types move to `tools.jackson.*` packages. Verify the `serialize` signature, exception types, provider/context types, and generator methods in the exact version. Do not simply swap packages and assume the entire SPI is identical.

Audit:

- `JsonSerializer` and `JsonDeserializer`.
- `ContextualSerializer` / `ContextualDeserializer`.
- `ResolvableSerializer` / `ResolvableDeserializer`.
- `BeanSerializerModifier` and `BeanDeserializerModifier`.
- `Serializers` / `Deserializers`.
- `SimpleModule` and `Module.SetupContext`.
- `TypeSerializer` / `TypeDeserializer`.
- `KeySerializer` / `KeyDeserializer`.
- `ValueInstantiator`, `AnnotationIntrospector`, `TypeResolverBuilder`.
- `SerializerProvider`, `DeserializationContext`, `DatabindContext`.

Modules must be recompiled and re-released against Jackson 3. Never pass a Jackson 2 module into a Jackson 3 mapper just because its class shares a simple name.

### 8.1. Decouple Business Logic from Jackson Where Possible

If an internal library maintains many custom serializers, consider extracting business conversion logic into an independent class so both a Jackson 2 adapter and a Jackson 3 adapter call the same logic.

~~~text
                 Domain conversion rules
                         |
               +---------+---------+
               |                   |
        Jackson 2 adapter    Jackson 3 adapter
               |                   |
        Mapper 2.x           Mapper 3.x
~~~

This helps during transition periods or when a library must support two application branches. Each adapter still needs separate compilation against its corresponding dependency line.

Do not try to make one serializer class implement both SPIs across different packages. The two major lines have distinct type systems despite similar class names.

## 9. Module Auto-Discovery and Explicit Registration

Applications register modules in various ways:

- Calling `registerModule(...)`.
- Using `findAndRegisterModules()` or the release line's discovery mechanism.
- Registering modules via Spring beans/customizers.
- Using builders with pre-configured modules.

During migration, avoid changing both discovery mechanics and the module set at the same time unnecessarily. A module might stop being auto-discovered due to artifact, service metadata, or integration changes.

Prefer an observable registration approach. With Spring, use the official extension points of the Spring Boot release line. In standalone applications, builders/factories can register modules explicitly.

Principle example:

~~~java
JsonMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .addModule(new MoneyModule())
    .build();
~~~

Exact syntax must match the target version's API. What matters is an explicit module list paired with tests confirming the modules actually take effect.

## 10. Spring Boot and Spring Framework Are Part of the Migration

Do not upgrade Jackson independently of Spring without checking the compatibility matrix. Spring Boot manages dependency versions and provides auto-configuration, builders, HTTP converters/codecs, and test slices.

When changing Spring Boot major versions, verify:

- Whether that release line integrates Jackson 2 or Jackson 3 as its primary integration.
- Packages and classes of the `ObjectMapper` builder/customizer used.
- Which module beans are auto-registered.
- Which MVC converters and WebFlux codecs are created.
- Whether `JsonComponent` or serializer scanning changed.
- Whether `JsonTest` and test auto-configurations load the expected modules.
- Whether internal starter libraries have been upgraded compatibly.

In Spring MVC applications, Jackson participates via message converters. WebFlux uses encoder/decoder codecs. Class names and extension points can change across Spring Framework/Boot release lines; do not copy converter configuration from one major version to another without verifying the API.

### 10.1. Do Not Carry Old Customizers Over by Name

A Spring Boot 2/3 application may use `Jackson2ObjectMapperBuilderCustomizer`. When the framework moves to Jackson 3, adopt the customizer/builder published by the new release line. The `2` suffix signals an API tied to Jackson 2 integration, not a cross-version adapter.

If an application must support multiple Boot majors, split Spring configuration across source sets/modules or publish separate starters per release line instead of forcing one configuration to compile against two API sets.

### 10.2. Verify the Actual Mapper Used by the HTTP Layer

Injecting `ObjectMapper` in a service does not prove converters/codecs use that exact instance. Run HTTP integration tests to verify:

- Request bodies deserialize using the new modules.
- Responses apply the intended naming strategy and inclusion policy.
- Dates/times preserve a stable wire format.
- Unknown property and enum policies are enforced.
- Custom serializers/deserializers run through real endpoints.

## 11. Evaluating Default and Coercion Changes

A major upgrade can change defaults even after compile errors are resolved. Do not assume the new mapper shares identical semantics with the old one.

Behavior groups to compare:

| Group | Cases to Check |
|---|---|
| Unknown properties | Reject or ignore unfamiliar fields |
| Scalar coercion | `"12"` to integer, decimal to integer, boolean to string |
| Null/missing | Missing field, explicit `null`, default value |
| Enum | Case sensitivity, unknown enum, `JsonValue` |
| Duplicate properties | Duplicate JSON keys and detection behavior |
| Polymorphism | Type ID, unknown subtype, default typing |
| Visibility | Getter/field/record component discovery |
| Creators | Constructors, records, parameter names |
| Date/time | Timestamp/string, timezone, precision |
| Numbers | `BigDecimal`, `BigInteger`, exponents, and scale |
| Binary | Base64 variant, padding, whitespace |
| Exceptions | Exception type, path, location, and error message |

If a behavior is part of a contract, configure it explicitly instead of relying on defaults. Even when a behavior is not part of a formal contract, test it to catch unexpected operational impact.

Check coercion carefully. A wrongly typed JSON payload might previously have been coerced into a valid value yet now fail after upgrading—or vice versa. Both directions can impact clients.

## 12. Date/Time and JDK Modules

Applications using `Instant`, `LocalDate`, `OffsetDateTime`, `ZonedDateTime`, or `Optional` must confirm that the corresponding modules are present and registered.

Checkpoints:

- Module artifacts belong to the right major line.
- Auto-discovery or Spring registration still works.
- `WRITE_DATES_AS_TIMESTAMPS` and equivalent features behave properly.
- Timezones are not misapplied to `LocalDateTime`.
- Epoch seconds/milliseconds do not change units.
- Nano/micro/millisecond precision matches the contract.
- `null` and `Optional` keep consistent semantics.

Contract test example:

~~~java
@Test
void writesInstantAsExpectedWireValue() throws Exception {
    Instant instant = Instant.parse("2026-11-12T10:30:00Z");

    String json = mapper.writeValueAsString(instant);

    assertEquals("\"2026-11-12T10:30:00Z\"", json);
}
~~~

Do not test only round-trips with the same mapper. A serializer and deserializer shifting identically will still round-trip successfully while altering the wire value. Assert the exact JSON value seen by clients.

## 13. Numbers, Nulls, and Property Inclusion

Inspect fields where clients distinguish:

- Missing property.
- Property with `null` value.
- Empty string.
- Zero.
- `false`.
- Empty array/object.

For example, `NON_NULL` differs from `NON_EMPTY`; changing inclusion can omit fields that older clients depend on.

For `BigDecimal`, check both numeric value and scale if scale is contractual. For large integers, verify whether JavaScript or other consumers can preserve exact precision.

Do not flip numbers to strings or vice versa during migration just to make tests pass. If wire representation must change, handle it as an explicit API versioning decision.

## 14. Polymorphism, Default Typing, and Security

Applications using polymorphic deserialization require deeper review than package migration.

Audit:

- `JsonTypeInfo` and `JsonSubTypes`.
- `JsonTypeName`.
- `Id.CLASS` / `Id.MINIMAL_CLASS`.
- Default typing and `PolymorphicTypeValidator`.
- Custom `TypeResolverBuilder`.
- Unknown type IDs and fallback/default implementations.

Type metadata can be part of the JSON contract. If output uses class names, changing packages from `com.fasterxml` to `tools` can alter type IDs or class metadata depending on configuration. This can break long-lived persisted data or consumers expecting specific type strings.

Prefer stable logical type IDs like `kind: "card"` instead of class names. Allow only allowlisted subtypes. Never relax default typing merely to make legacy payloads deserialize without assessing security impact.

If legacy data must still be read, build a separate migration reader accepting only controlled type IDs/shapes, then rewrite under the new schema.

## 15. Dataformats and External Modules

Beyond JSON, applications may use YAML, CBOR, Smile, XML, CSV, or Avro. Each dataformat module has its own release line and compatibility constraints.

For each module:

1. Confirm a Jackson 3-compatible artifact exists.
2. Confirm new group IDs and packages.
3. Confirm parser/generator APIs.
4. Check format-specific behavior.
5. Check transitive dependencies (such as YAML parser libraries).
6. Run old and new test fixtures.
7. Check media types, framing, and transport encodings.

Never assume a Jackson 2 module can run with Core/Databind 3. Some third-party modules may not support Jackson 3 yet; in that case, maintain an isolated adapter, replace the library, or defer migration.

For modules with SPI plugins or custom factories, check `ServiceLoader` metadata and registration code too. Renaming Java packages while forgetting service-provider descriptor files can prevent modules from being discovered.

## 16. Testing Annotation Processing, Kotlin, and Records

Applications using Kotlin, Java records, constructor-based DTOs, or annotation processors should add dedicated tests:

- Kotlin modules must match Jackson 3 and the application's Kotlin compiler/runtime versions.
- Record/constructor creators must bind property names accurately.
- Kotlin nullability and default parameters must be preserved.
- Mix-ins must still match method/constructor signatures.
- Annotations on record components, fields, and accessors must be verified.
- Lombok-generated getters/constructors must not alter property visibility unintentionally.

Do not assume Kotlin or parameter-names modules are automatically compatible just because artifact names look similar. Use modules from the matching release line and test representative DTOs.

## 17. Designing a Regression Test Suite Before Changing Anything

Before migrating, build a baseline from the production mapper. Tests should focus on wire contracts and sanitized real payloads.

A useful fixture set includes:

- Representative JSON requests/responses per endpoint.
- Timestamps with `Z`, positive/negative offsets, and varying precisions.
- Decimals, large integers, exponents, and trailing zeros.
- `null`, missing, empty string, zero, and `false`.
- Valid and invalid enums.
- Unknown properties and duplicate keys.
- Polymorphic type IDs and disallowed subtypes.
- Unicode, newlines, escaped quotes/backslashes.
- Base64 binaries and large payloads.
- YAML/CBOR/Smile if used by the application.
- Legacy payloads persisted in databases, queues, or object storage.

Run semantic JSON comparisons when field ordering/whitespace is not contractual. If payloads are digitally signed, hashed, or cached by exact bytes, test canonicalization/byte output separately.

### 17.1. Using Fixtures to Compare Two Mappers

You can run the same DTOs/payloads through a 2.x mapper and a 3.x mapper in separate modules/builds or separate processes.

~~~text
              Shared JSON fixtures
                       |
             +---------+---------+
             |                   |
        Jackson 2 app       Jackson 3 app
             |                   |
        JSON outputs        JSON outputs
             |                   |
             +---------+---------+
                       |
                Contract comparison
~~~

Do not mix types from both major lines in the same method signature. Different packages might allow coexistence on some classpaths, yet modules/SPIs from the two lines cannot be mixed. Isolation by module, build, or process is much easier to control.

### 17.2. Semantic Comparison vs. Byte Comparison

Semantic comparison fits when object property ordering, whitespace, and escaping style do not matter. Parse both outputs into trees and compare structure and values.

Byte comparison is required when dealing with:

- Digital signatures over JSON bytes.
- Hash/cache keys computed on representations.
- Canonical JSON.
- Snapshots or protocols requiring exact bytes.
- Consumers sensitive to field order or formatting.

If byte-stable JSON is required, define explicit canonicalization. Never assume two Jackson versions emit identical byte sequences.

## 18. Step-by-Step Migration Workflow

A migration plan can be broken into the following phases.

### Phase 1: Inventory

- Record JDK, Spring Boot, Spring Framework, and Jackson versions.
- List direct and transitive Jackson artifacts.
- Locate all `com.fasterxml.jackson` imports.
- List custom modules, serializers, deserializers, mix-ins, and annotations.
- Identify data formats and long-term JSON storage locations.
- Collect sanitized realistic request/response fixtures.

### Phase 2: Lock Compatibility Set

- Choose minimum JDK.
- Choose a Spring Boot/Framework release line supporting the target Jackson version.
- Choose the Jackson BOM.
- Choose datatype/dataformat module versions.
- Confirm third-party modules have compatible releases.
- Identify internal libraries that need new releases.

### Phase 3: Dependencies and Source

- Update BOMs, group IDs, and artifact versions.
- Update package imports in sources and tests.
- Update custom modules and SPIs.
- Migrate builders/customizers to the new APIs.
- Update annotations and mix-ins.
- Fix compile errors following migration guides, avoiding arbitrary casts or reflection workarounds.

### Phase 4: Runtime Configuration

- Register modules explicitly.
- Verify which mapper Spring uses.
- Configure defaults that must be preserved.
- Check converters/codecs.
- Check exception handlers and logging.
- Check polymorphic deserialization security.

### Phase 5: Regression

- Run unit tests for serializers/deserializers.
- Run fixture tests.
- Run Spring context tests.
- Run MockMvc/WebTestClient tests.
- Compare JSON semantics and exact bytes as required.
- Run integration tests against databases, queues, and external APIs if applicable.

### Phase 6: Rollout

- Release to test/staging environments.
- Run a canary or small traffic cohort if architecture permits.
- Monitor deserialization failures, HTTP 4xx/5xx, consumer lag, and DLQ messages.
- Compare output payloads and sanitized error logs.
- Keep rollback artifacts/configurations clear.
- Remove compatibility adapters only after old data and old consumers have been handled.

## 19. Migrating Persisted Data and In-Flight Messages

Upgrading Jackson does not affect only new requests. JSON written to databases, caches, files, or message queues may persist for years.

Check:

- Do old payloads contain class-name type IDs?
- Were date/number fields written under legacy defaults?
- Does stored data use aliases or legacy property names?
- Are there duplicate keys or ambiguous YAML scalars?
- Do queues hold messages sent by old producers to be read by new consumers?
- Do caches hold keys/values requiring invalidation or migration?

A safe strategy is reading old schemas with a compatible reader, converting to domain objects, and rewriting using the canonical new schema. Do not configure an overly permissive mapper to accept every arbitrary payload shape.

For message queues, keep consumers able to read payloads from old producers during rollout. If wire contracts change, version events/schemas and deploy consumers before producers when needed.

## 20. Controlled Dual-Read and Dual-Write

During extended migrations, two adapters are sometimes needed:

- Legacy reader reads legacy payloads.
- New reader reads new payloads.
- New writer emits canonical schemas only once consumers are ready.
- An adapter converts legacy data into a neutral domain model.

~~~text
Legacy JSON --------> Legacy reader ----+
                                         |
                                         v
                                    Domain model
                                         |
New JSON ------------> New reader -------+
                                         |
                                         v
                                    New writer
                                         |
                                         v
                                  Canonical JSON
~~~

Avoid dual-writing both formats unless necessary. Dual-writing creates conflicting data sources, increases cost, and complicates rollback. Maintain two formats only when required by specific consumers with a clear retirement plan.

When distinguishing schemas, use an explicit version field or envelope. Do not guess versions by trying multiple DTO deserializations sequentially if schemas could parse ambiguously.

## 21. Observing Runtime After Upgrade

During rollout, monitor signals directly tied to serialization:

- JSON parse/mapping exception counts by endpoint/message type.
- HTTP 400/415/500 rates and response serialization errors.
- Messages entering dead-letter queues.
- Consumer retries and lag.
- Request/response payload sizes.
- Latency and allocation/GC on large-payload endpoints.
- Parse errors for dates/times, enums, numbers, and polymorphic types.
- Ratio of legacy payloads vs. new payloads.

Never log raw payloads to diagnose migrations. Use sanitized request IDs, schema versions, endpoint/message types, and exception categories.

If errors spike after rollout, determine whether the cause is compile/runtime integration, payload incompatibility, or downstream business errors. Keep the canary/rollback window long enough to observe batch jobs and queue backlogs.

## 22. Rollback and Backward Compatibility

Rollback is not just redeploying the old binary. If the new version wrote data in a representation the old version cannot read, rolling back the application can leave the system unable to process newly written data.

Before rolling out, answer:

- Does the new writer emit JSON that old readers cannot understand?
- Did type IDs, date/time formats, enum values, or numeric types change?
- Is new data written to databases, caches, or queues?
- Is dual-read required during the rollback window?
- Can messages be replayed or caches rebuilt?
- Is reverse data migration possible, or only forward migration?

During the rollback window, keep wire formats compatible if possible. If formats must change, version explicitly and ensure old readers are not forced to consume new payloads.

## 23. Readiness Checklist for Upgrading

| Group | Condition to Verify |
|---|---|
| JDK | Runtime and build toolchain meet target Jackson baseline |
| Spring | Spring Boot/Framework release line supports the corresponding integration |
| Dependencies | Core, Databind, Annotations, and modules share the same release line |
| Source | Imports, annotations, custom SPIs, and exception handlers updated |
| Modules | Third-party modules have compatible releases |
| Defaults | Coercion, nulls, enums, dates/times, and visibility compared |
| Security | Polymorphic typing and subtype allowlists verified |
| Wire contract | Old/new payload fixtures produce expected results |
| Persistence | Long-lived stored JSON remains readable or has a migration path |
| Tests | Unit, context, HTTP, and consumer contract tests executed |
| Operations | Metrics, canary, and rollback plans ready |

If any condition is unverified, document the concrete blocker. Do not equate a successful build with a completed migration.

## 24. Common Mistakes

**Updating only the `jackson-databind` version.** Core, annotations, and other modules may remain on the old major line.

**Changing packages without updating dependency coordinates.** Sources may import `tools.jackson.*` while the build still pulls 2.x artifacts.

**Overlooking the JDK baseline.** Build/production runtimes below Java 17 do not satisfy Jackson 3 requirements.

**Forcing third-party modules onto the new classpath.** Modules compiled against Jackson 2 are not automatically compatible with Jackson 3 because SPIs and packages differ.

**Assuming passing compilation proves wire compatibility.** Defaults, coercion, dates/times, and type metadata can change while code still compiles.

**Testing only round-trips with a single mapper.** Serializer and deserializer shifting together can mask changed JSON output.

**Upgrading Spring Boot and Jackson in one step without a baseline.** When failures occur, isolating the source of change becomes difficult.

**Using a new mapper to read all legacy payloads unrestricted.** Compatibility readers need clear schemas/allowlists, especially with polymorphic typing.

**Dual-writing indefinitely.** Two representations can diverge and complicate rollback.

**Logging raw payloads during investigation.** JSON can contain credentials, PII, or internal data; log sanitized metadata instead.

## 25. Key Takeaways

- Distinguish in-line upgrades from a Jackson 2.x to 3.x migration; they carry very different risk profiles.
- Jackson 3 changes packages from `com.fasterxml.jackson.*` to `tools.jackson.*`, updates artifact group IDs, and requires Java 17 or higher.
- Upgrade Core, Databind, Annotations, datatype/dataformat modules, and integrations together on the same release line.
- Use BOMs/Dependency Management aligned with Spring Boot; inspect the runtime dependency graph rather than reading build files alone.
- Migrate custom serializers/deserializers, module SPIs, mix-ins, annotations, and exception handling to the target APIs.
- Never mix Jackson 2 modules with a Jackson 3 mapper.
- Inspect Spring Boot/Framework converters, codecs, builders, and customizers; integration APIs depend on the release line.
- Compare default behaviors across coercion, nulls, enums, dates/times, numbers, polymorphism, and visibility.
- Use fixtures/contract tests to verify wire JSON; round-trip tests alone do not prove compatibility.
- Audit persisted JSON, message queues, and caches—not just new requests.
- Roll out in phases, monitor runtime errors, and plan rollbacks accounting for already-written data.
- Consider migration complete only when source, runtime behavior, wire contracts, and operations are all verified.
