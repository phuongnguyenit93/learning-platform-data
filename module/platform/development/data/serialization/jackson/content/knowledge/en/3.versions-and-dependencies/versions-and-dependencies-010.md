# Designing a Test Program with Explicit Mapper Configuration

## 1. Goal of a Jackson test program

When exploring a Jackson behavior, simply creating `new ObjectMapper()` and reading or writing JSON is often insufficient for reproducible results. Results also depend on library versions, modules present on the classpath, and features enabled or disabled on the mapper.

A good test program should make three factors explicit:

1. **Dependency environment:** Jackson version, Jackson modules used, and Java version.
2. **Mapper configuration:** modules and features that directly affect the test.
3. **Scenario and expected outcome:** input data, read/write operations, and criteria determining test success.

In this lesson, we build a small Java program to test serializing and deserializing an event containing an `Instant` timestamp field. The mapper will be created with explicit configuration, registering the Java Time support module, specifying how dates/times are written, and defining how JSON properties not declared by the Java model are handled.

## 2. Pinning versions and aligning Jackson dependencies

Jackson is split into multiple artifacts. An application using `ObjectMapper` typically needs `jackson-databind`; this artifact depends on foundational components such as `jackson-core` and `jackson-annotations`. If the application needs to map Java time types such as `Instant`, the `jackson-datatype-jsr310` module must be added.

Do not pick unrelated individual versions for each Jackson artifact. Modules within the same release line must have aligned versions to avoid API differences or runtime compatibility errors. With Maven, the Jackson BOM can be used for centralized version management.

The Maven configuration example below uses an explicitly pinned illustrative version. `2.17.2` is only a fixed baseline to demonstrate how the test is structured, not a claim that it is the latest version. When applying to a real project, replace the property with the patch version chosen and verified by the project; artifacts remain aligned via the BOM.

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <jackson.version>2.17.2</jackson.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>${jackson.version}</version>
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
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jsr310</artifactId>
    </dependency>
</dependencies>
```

With this declaration, Maven resolves versions for `jackson-databind` and `jackson-datatype-jsr310` from the BOM. There is no need to specify separate versions on individual dependencies already managed by the BOM. `jackson-core` and `jackson-annotations` are pulled in via Jackson Databind's dependencies; the BOM also aligns those components.

Some dependency management principles to maintain:

- Pin specific versions in experiments. Avoid dynamic versions such as `2.+`, `LATEST`, or open ranges because the same source code can resolve to different libraries across runs.
- Use a BOM or equivalent version management mechanism so Jackson artifacts belong to the same release line.
- Do not mix modules from different major versions. When upgrading major versions, check the migration guide and update imports, dependencies, and configuration together.
- Add only the modules needed for the test data. For example, `JavaTimeModule` requires the `jackson-datatype-jsr310` artifact; without the corresponding module, the mapper does not automatically understand all extended Java types.
- Record the JDK and library versions when saving test results. The JDK version is also part of the runtime environment.

## 3. Why configure the mapper explicitly?

`ObjectMapper` coordinates conversion between JSON and Java objects. The mapper determines which modules are used, how certain data types are interpreted, how unknown properties are handled, and how output is formatted.

If relying entirely on defaults, readers of the results may not know which configuration produced the behavior. For example:

- `Instant` needs the Java Time module to be processed as a Java time type.
- `SerializationFeature.WRITE_DATES_AS_TIMESTAMPS` affects whether dates/times are written as timestamps or strings.
- `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` determines whether the mapper raises an error when JSON contains properties not declared on the Java class.
- Modules auto-discovered on the classpath can cause two machines running the same source code to end up with different module sets.

Therefore, a test program should have a centralized factory method for creating the mapper. Every configuration flag relevant to the outcome should be set explicitly inside that method. This also lets readers see the exact conditions of the experiment without hunting for scattered configuration across multiple classes.

## 4. Creating the mapper with `JsonMapper.builder()`

With Jackson 2.x from versions supporting the `JsonMapper` builder, the mapper can be constructed as follows:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.MapperFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

public final class JacksonMapperFactory {
    private JacksonMapperFactory() {
    }

    public static ObjectMapper createExperimentMapper() {
        return JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
                .enable(MapperFeature.SORT_PROPERTIES_ALPHABETICALLY)
                .enable(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS)
                .build();
    }
}
```

Meaning of each setting:

| Setting | Effect in the experiment |
|---|---|
| `addModule(new JavaTimeModule())` | Registers support for Java Time types such as `Instant`, `LocalDate`, and `LocalDateTime`. |
| `FAIL_ON_UNKNOWN_PROPERTIES` | When deserializing POJOs, throws an error if JSON contains a property that cannot be mapped to the target class. |
| `WRITE_DATES_AS_TIMESTAMPS` disabled | Writes supported date/time types in text form rather than numeric timestamp form. |
| `SORT_PROPERTIES_ALPHABETICALLY` | Sorts POJO properties by name during serialization, making example output easier to compare. |
| `ORDER_MAP_ENTRIES_BY_KEYS` | Sorts Map entries by key when writing JSON. This setting takes effect when objects contain Maps. |

Not every program needs all the flags above enabled. They are chosen here so the behaviors relevant to the example are observable and explainable. If the goal of an experiment is to measure the effect of property ordering, change only the sorting flag between two runs while holding all other conditions constant.

`JsonMapper.builder()` consolidates configuration into the initialization phase. Another approach is creating `ObjectMapper` and calling `registerModule`, `enable`, or `disable`; that remains valid if configuration finishes before the mapper is used. The builder clarifies the boundary between setup phase and execution phase.

Do not call `findAndRegisterModules()` in an experiment requiring reproducibility when the goal is exact module control. That method scans the classpath for modules, so the registered module set can change whenever application dependencies change. Explicitly registering `JavaTimeModule` makes clear which modules participate in the experiment.

## 5. Building a standalone runnable test program

We use a simple `PaymentEvent` class with three fields: event reference, occurrence timestamp, and amount. `Instant` makes the role of `JavaTimeModule` and date/time formatting settings clear.

The following example can be placed in `JacksonExperiment.java`. The code uses Java 17 and Jackson 2.x APIs matching the dependencies illustrated above.

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.MapperFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.exc.UnrecognizedPropertyException;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

import java.math.BigDecimal;
import java.time.Instant;

public class JacksonExperiment {

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = createMapper();

        System.out.println("Jackson version: " + mapper.version());

        PaymentEvent original = new PaymentEvent(
                "payment-001",
                Instant.parse("2025-03-08T10:15:30Z"),
                new BigDecimal("125.50")
        );

        // Test 1: serialize the Java object to JSON.
        String json = mapper.writerWithDefaultPrettyPrinter()
                .writeValueAsString(original);

        System.out.println("JSON output:");
        System.out.println(json);

        // Test 2: deserialize JSON back into a Java object.
        PaymentEvent restored = mapper.readValue(json, PaymentEvent.class);
        assertSameEvent(original, restored);
        System.out.println("Round-trip: PASS");

        // Test 3: confirm policy on unknown JSON properties.
        String jsonWithUnknownProperty = """
                {
                  "reference": "payment-002",
                  "createdAt": "2025-03-08T10:15:30Z",
                  "amount": 125.50,
                  "unexpected": true
                }
                """;

        try {
            mapper.readValue(jsonWithUnknownProperty, PaymentEvent.class);
            throw new AssertionError(
                    "Expected an unknown-property exception"
            );
        } catch (UnrecognizedPropertyException expected) {
            System.out.println("Unknown property: REJECTED as configured");
        }
    }

    private static ObjectMapper createMapper() {
        return JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
                .enable(MapperFeature.SORT_PROPERTIES_ALPHABETICALLY)
                .enable(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS)
                .build();
    }

    private static void assertSameEvent(
            PaymentEvent expected,
            PaymentEvent actual
    ) {
        if (!expected.getReference().equals(actual.getReference())) {
            throw new AssertionError("reference does not match");
        }
        if (!expected.getCreatedAt().equals(actual.getCreatedAt())) {
            throw new AssertionError("createdAt does not match");
        }
        if (expected.getAmount().compareTo(actual.getAmount()) != 0) {
            throw new AssertionError("amount does not match");
        }
    }

    public static class PaymentEvent {
        private String reference;
        private Instant createdAt;
        private BigDecimal amount;

        public PaymentEvent() {
        }

        public PaymentEvent(
                String reference,
                Instant createdAt,
                BigDecimal amount
        ) {
            this.reference = reference;
            this.createdAt = createdAt;
            this.amount = amount;
        }

        public String getReference() {
            return reference;
        }

        public void setReference(String reference) {
            this.reference = reference;
        }

        public Instant getCreatedAt() {
            return createdAt;
        }

        public void setCreatedAt(Instant createdAt) {
            this.createdAt = createdAt;
        }

        public BigDecimal getAmount() {
            return amount;
        }

        public void setAmount(BigDecimal amount) {
            this.amount = amount;
        }
    }
}
```

In the example, `createMapper()` is the sole place defining configuration. The `main` method does not scatter feature toggles before each read/write. As a result, when changing a setting to investigate its impact, you know the exact point of change.

`assertSameEvent` compares the three fields after round-trip. For `BigDecimal`, the example uses `compareTo` to compare numeric value; `equals` also checks scale, so `125.5` and `125.50` can be treated as unequal by `equals` despite having the same numeric value.

## 6. Reading results and relating them to configuration

When running the program, the JSON output looks similar to the following (field order is sorted per configuration):

```json
{
  "amount" : 125.50,
  "createdAt" : "2025-03-08T10:15:30Z",
  "reference" : "payment-001"
}
```

Subsequent output lines are:

```text
Round-trip: PASS
Unknown property: REJECTED as configured
```

The Jackson version is printed from `mapper.version()`. The actual version number depends on the dependencies resolved by Maven. Do not rely solely on the version number written in a configuration file: transitive dependencies or dependency overrides can alter the final artifact on the runtime classpath.

The results can be interpreted observation by observation:

1. `createdAt` appears as an ISO-8601 string because `JavaTimeModule` was registered and `WRITE_DATES_AS_TIMESTAMPS` was disabled.
2. The deserialized object preserves the same `reference`, `createdAt`, and `amount` value, so the round-trip test within the checked fields succeeds.
3. JSON containing the `unexpected` property is rejected because `FAIL_ON_UNKNOWN_PROPERTIES` is enabled. The specific exception type is caught so the program can confirm this policy is active.
4. Fields are sorted by name in the POJO output so the illustrative output is easy to compare. This ordering provides deterministic output text without altering the semantics of the JSON object.

If `JavaTimeModule` registration is removed, reading/writing `Instant` can fail because the mapper lacks a suitable serializer/deserializer for this type. If `WRITE_DATES_AS_TIMESTAMPS` is re-enabled, time representation can switch to numeric form depending on the time type and configuration. If `FAIL_ON_UNKNOWN_PROPERTIES` is disabled, the `unexpected` field may be ignored rather than failing the read.

## 7. Designing a test matrix to compare configurations

A test program is more valuable when each run tests a clear hypothesis. Do not change multiple features at once and conclude a specific feature caused the observed output.

You can start with the following matrix:

| Test ID | Input condition | Relevant setting | Expected outcome |
|---|---|---|---|
| T01 — Round-trip | Valid JSON for `PaymentEvent` | Register `JavaTimeModule` | Reads `Instant`; fields preserve values after write and read-back |
| T02 — Time format | A known `Instant` | Disable `WRITE_DATES_AS_TIMESTAMPS` | Time is written as a date/time string |
| T03 — Unknown property | JSON containing extra `unexpected` | Enable `FAIL_ON_UNKNOWN_PROPERTIES` | Throws `UnrecognizedPropertyException` |
| T04 — Property order | A POJO with multiple properties | Toggle `SORT_PROPERTIES_ALPHABETICALLY` | Ordering difference is observable in JSON text |
| T05 — Missing module | Data with `Instant` field | Do not register `JavaTimeModule` | Reading/writing the time type is unsupported under current module configuration |

For T04, change only `SORT_PROPERTIES_ALPHABETICALLY`; keep data, Jackson version, and other features unchanged. For T05, create a separate mapper without registering the module so the test does not alter the mapper used in T01 and T02.

One way to organize results is recording each run in a table:

| Information to record | Example |
|---|---|
| Java runtime | Java 17 |
| Jackson | Version obtained from `mapper.version()` and dependency tree |
| Registered modules | `JavaTimeModule` |
| Serialization features | `WRITE_DATES_AS_TIMESTAMPS=false`, `SORT_PROPERTIES_ALPHABETICALLY=true` |
| Deserialization features | `FAIL_ON_UNKNOWN_PROPERTIES=true` |
| Input | Filename or fixed JSON string of the test case |
| Outcome | PASS, FAIL, or observed exception type |

When comparing two Jackson versions, run the same dataset and same configuration on each version, and explicitly record the JDK version. Changing both library and configuration simultaneously makes it hard to tell which factor changed the result.

## 8. Per-operation mapper configuration

Once a mapper is configured and put into use, do not continue mutating its global configuration. `ObjectMapper` is designed for concurrent use once configuration completes prior to the first read/write. Mutating configuration after use can lead to unpredictable behavior in multithreaded programs.

If two tests need different policies, create two separate mappers from distinct factories, or create `ObjectReader` and `ObjectWriter` for per-operation variations. For example:

```java
ObjectMapper mapper = createMapper();

ObjectWriter prettyWriter = mapper.writerWithDefaultPrettyPrinter();
ObjectReader strictReader = mapper.readerFor(PaymentEvent.class)
        .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

String json = prettyWriter.writeValueAsString(event);
PaymentEvent eventAgain = strictReader.readValue(json);
```

`ObjectReader` and `ObjectWriter` are configuration objects for read and write operations, suited when reusing a base mapper with specific options. They avoid toggling features on a shared mapper right before each operation.

In small test programs, creating one mapper per scenario can make independence easier to understand. In real applications, a complete mapper is usually built once and reused; there is no need to create a new mapper per request if configuration does not change.

## 9. Common pitfalls when designing tests

### Specifying a version on only one dependency

Declaring a version for `jackson-databind` while letting other modules choose versions independently can produce an out-of-sync library set. Use a BOM or centralized version management mechanism, then inspect the dependency tree when exact runtime artifacts must be verified.

### Relying on auto-discovered modules

`findAndRegisterModules()` is convenient for general applications, yet makes results depend on whatever modules happen to sit on the classpath. When the goal is testing a specific module, registering that module directly makes test conditions clearer.

### Configuring the mapper after it has been used

Changing features or registering modules after a mapper has already performed reads/writes makes experiments hard to reproduce and can cause issues in concurrent applications. Finish all configuration before sharing the mapper across processing threads.

### Checking only that JSON was produced

A JSON string generated without error does not prove data round-trips properly. Read the JSON back into the target type and compare key fields. When testing error policies, confirm the expected exception type is thrown.

### Testing only via string comparison

Two JSON strings may differ in whitespace or property order yet represent the same object. When the goal is verifying data, compare values after reading back or compare JSON trees. Only compare raw strings when formatting or textual ordering is specifically what is under test.

### Enabling too many features at once

If a single test run changes modules, date/time formatting, unknown-property policy, and field ordering simultaneously, results are hard to attribute to a cause. Maintain a baseline configuration and change one factor per run.

### Ignoring differences between major versions

Do not assume an example written for Jackson 2.x compiles verbatim against every other major version. When upgrading major versions, recheck artifact coordinates, packages, builder APIs, and the corresponding migration guide; clearly note the version used in results.

## 10. Pre-run design checklist

- [ ] Select a specific Jackson version and manage artifacts via a BOM or equivalent mechanism.
- [ ] Declare the right modules for the data types being tested, such as `jackson-datatype-jsr310` for Java Time.
- [ ] Create the mapper in one centralized place and register modules explicitly.
- [ ] Explicitly enable or disable features affecting the test hypothesis.
- [ ] Prepare fixed inputs and state expected outcomes for each test case.
- [ ] Verify both serialization and deserialization when the scenario requires round-trip testing.
- [ ] Record the Java version, Jackson version, modules, and features used.
- [ ] Do not mutate mapper configuration after the mapper has been put into use.

## 11. Conclusion

Designing a Jackson test program with explicit mapper configuration starts by pinning and aligning dependency versions, identifying needed modules, and centralizing settings in a single mapper factory. A small program can prove a configuration by serializing a POJO, reading the JSON back, checking key fields, and testing an intentional failure case. When each test case varies one factor at a time and records the execution environment, results become easy to explain, compare across configurations, and reproduce when upgrading library versions.
