# Verifying Official Record Support in Data-Mapping Libraries

## Goal

A Java `record` has a clean structure and standard **reflection** APIs, yet that **does not mean every data-mapping library** automatically knows how to construct a `record` object. When converting JSON, SQL rows, or DTOs into a `record`, the library must be able to read **record components**, locate the **canonical constructor**, bind field names/types to the right parameters, and build instances without relying on JavaBean setters.

After this lesson, you will:

- Distinguish **JDK ability to reflect on records** from **third-party libraries claiming official record support**.
- Verify the exact JDK version and library version **actually resolved in the build**, rather than merely looking at dependency names in source.
- Read vendor documentation, release notes, and library support scope (JSON, DTO mappers, JDBC, ORM).
- Write a **compatibility smoke test** proving serialization/deserialization, canonical constructor instantiation, list mapping, validation, and error cases.
- Spot pitfalls around component names, annotations, nulls, generic types, nested records, the Java Platform Module System (JPMS), and native images.
- Make a verified implementation decision: keep the library, upgrade, add a custom adapter, or change the target data type.

**Version context:** `record` appeared in preview in Java 14 and became an **official feature in Java 16** ([JEP 395](https://openjdk.org/jeps/395)). The examples in this lesson run on **Java 17+** using standard record syntax, without `--enable-preview` or outdated DIY reflection hacks. Specific library versions mentioned are versions with documented evidence of support; in real projects, always check the documentation of the exact installed version.

## 1. Why Identifying a `record` Is Not Enough for Data Mapping

Consider a record declared as follows:

~~~java
public record OrderDto(String orderId, int units) {
    public OrderDto {
        if (orderId == null || orderId.isBlank() || units <= 0) {
            throw new IllegalArgumentException("Invalid order data");
        }
    }
}
~~~

This is an **illustrative type definition**, placed in `OrderDto.java` if used as a top-level `public record`. It has two components: `orderId` and `units`; the canonical constructor accepts (`String`, `int`) in that exact order.

Java generates accessors `orderId()` and `units()`, and **does not require** `getOrderId()`, `getUnits()`, or setters like a regular JavaBean. Component fields are `private final`; a record **does not have an implicit no-argument constructor** merely because it is a data type.

Therefore:

- A library that only knows how to construct objects via **`new T()` + `setX(...)`** can fail when the target is a record.
- A library supporting records can **read component metadata**, pick the right constructor, and pass converted values in the right order/names.
- A library that instantiates an object yet **drops/nulls a field**, mishandles generic lists, or bypasses constructor validation still **fails the application's mapping requirements**.
- A library supporting records for **JSON input** does not necessarily support using records as **ORM entities with identity and lifecycle**.

Distinguish three capability layers:

| Verification layer | Question | Enough to conclude the library supports records? |
|---|---|---|
| JDK reflection | Do `Class.isRecord()`, `getRecordComponents()`, and canonical constructor lookup work? | **No.** Only proves the JVM/JDK sees record metadata. |
| Library commitment | Does official documentation state serialize/deserialize/map support for **Java records**? From which version, in which direction? | **Not sufficient alone.** Must verify exact artifact/configuration and use cases. |
| Practical testing | Using the resolved dependency in the build, do round-trip and negative cases behave properly? | **Most convincing** for the tested scope; does not prove untested cases. |

**Meaning of "official support":** The feature must be **documented by library maintainers in docs, release notes, or API guides**, rather than merely having a community snippet that happens to work by opening private fields/`Unsafe`. Successful testing is supporting evidence, **not a substitute** for vendor support/version commitments.

## 2. Standard JDK Reflection for Records

Modern Java provides official APIs:

~~~java
// Illustrative excerpt; assumes OrderDto is already declared.
Class<?> type = OrderDto.class;
boolean record = type.isRecord();

java.lang.reflect.RecordComponent[] components =
        type.getRecordComponents();

for (java.lang.reflect.RecordComponent component : components) {
    System.out.println(component.getName()
            + " : " + component.getType().getTypeName());
}
~~~

Key points to remember:

- `Class.isRecord()` tells whether a class is a `record` according to the JVM.
- `Class.getRecordComponents()` returns components in declaration order when the class is a record; for non-record types, it returns `null`.
- Each `RecordComponent` has `getName()`, `getType()`, `getGenericType()`, `getAccessor()`, and annotation-reading APIs.
- `Class.getDeclaredConstructor(...)` lets you find a constructor with parameter types matching the components (including the canonical constructor).
- `getDeclaredConstructor(...)` **only proves the constructor exists**; it does not prove a mapping framework uses that constructor or is permitted to invoke it across all access/JPMS contexts.

Constructor lookup example:

~~~java
// Illustrative excerpt; requires import java.lang.reflect.RecordComponent.
RecordComponent[] parts = OrderDto.class.getRecordComponents();
Class<?>[] types = java.util.Arrays.stream(parts)
        .map(RecordComponent::getType)
        .toArray(Class<?>[]::new);

var canonical = OrderDto.class.getDeclaredConstructor(types);
~~~

The code above **does not require `setAccessible(true)`**; it only fetches metadata. Trying to force access to private constructors/fields and mutate `final` state via reflection is not a sustainable record compatibility strategy.

**Check annotations in the right place:** Some annotations on a component can appear on the field, accessor, constructor parameter, and/or record component depending on `@Target` and propagation rules. Each library has its own metadata-reading strategy. If mapping relies on `@JsonProperty`, `@SerializedName`, or an ORM annotation, test **actual behavior**, not merely seeing an annotation present elsewhere via reflection.

## 3. Confirming Support Scope by Library Category

Do not make a blanket claim that "library X supports records" while ignoring **mapping direction/kind**, **version**, and **the record's role**.

| Library / approach | Official support evidence | Scope to verify in your project |
|---|---|---|
| **Gson** (JSON ↔ record) | [Gson 2.10 changelog](https://github.com/google/gson/blob/main/CHANGELOG.md) documents support for **serializing and deserializing Java records on Java 16+**. | Exact artifact `com.google.code.gson:gson`, resolved version, generic lists, naming policy, nulls, custom `TypeAdapter`. |
| **Jackson** (JSON ↔ record) | [Jackson 2.12 release notes](https://github.com/FasterXML/jackson/wiki/Jackson-Release-2.12) document `java.lang.Record` support; Jackson **2.x remains maintained**, **3.x is the new line**. | Verify **exact major**: Jackson 2.x uses group/package `com.fasterxml.jackson`; Jackson 3.x uses `tools.jackson` in many modules/APIs, so do not upgrade merely by changing a version number. Check annotations/modules and round-trip. |
| **MapStruct** (object ↔ DTO/record) | [MapStruct reference](https://mapstruct.org/documentation/reference-guide/) and [1.6.3 release notes](https://mapstruct.org/news/2024-11-09-mapstruct-1_6_3_bug-fix-released/) support mapping Java records. | This is a **compile-time code-generating mapper**. Test annotation processor, target creation via constructor, source/target names, null policy. Do not assume it handles JSON/SQL automatically. |
| **Spring JDBC `DataClassRowMapper`** (SQL row → record) | [`DataClassRowMapper` Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jdbc/core/DataClassRowMapper.html) explicitly documents Java records as "data classes" mapped via parameter-named constructors. | Verify target is top-level or static nested class; column names/aliases, JDBC types, nulls for primitives, constructor mapping, performance. |
| **Hibernate ORM** (database mapping) | [Hibernate ORM guide — Embeddable objects](https://docs.hibernate.org/stable/orm/introduction/html_single/#entities-embeddable-objects) describes `@Embeddable record` as a **value component**. | **Do not assume `@Entity` records are naturally supported.** Distinguish embeddable, DTO projection, mapped entity, lazy-loading/identifier; consult docs for the exact Hibernate/Jakarta Persistence version. |

**How to read the table properly:**

1. A library name is not proof; **exact module + version + use case** matter.
2. Evidence of "supporting JSON read/write" is not equivalent to "usable as a JPA entity."
3. Evidence of "able to map a simple record" does not prove every annotation, nested record, generic collection, or custom converter works.
4. When a project uses a dependency-management framework (e.g., Spring Boot BOM), the effective version is typically determined by the BOM/dependency management, not necessarily the version shown in standalone documentation.

**Modern ecosystem update:** At the time of writing (2026), Gson 2.15.0 is a public release on Maven Central; Jackson 3.x is presented by the Jackson project as the preferred line for new projects, while 2.x remains maintained. Do not pick "older just because it runs"; use a maintained branch compatible with your active stack.

## 4. Process for Evaluating a Library Before Use

### Step 1 — Define the Exact Mapping Problem

Specify:

- **Source:** JSON object, JSON array, a JDBC row, an entity, a CSV file, or an existing object?
- **Target:** record as API response **DTO**, record as **request body**, record as key, or record as **embeddable**?
- **Direction:** serialize only, deserialize only, or **bidirectional**?
- **Data:** primitives, `String`, `BigDecimal`, `LocalDate`, `enum`, generic lists, nested records, records with validation?
- **Requirements:** missing/null data must be rejected, unknown fields allowed, camelCase/snake_case column names, module boundaries, native-image?

Example of a good question:

> "Does Gson 2.15.0 on JDK 17 deserialize a JSON object into `OrderDto(String orderId, int units)` via the canonical constructor, serialize it back, and reject invalid quantities?"

This question is testable. Asking "Does Gson support Java 14?" is overly broad and conflates **JDK**, **preview records**, and **Gson versions**.

### Step 2 — Check the Java Target and Actual Build Dependencies

- `java -version`: runtime JDK.
- `javac --version`: compiler in use.
- `mvn dependency:tree`, or `./gradlew dependencies --configuration runtimeClasspath`: resolved libraries, including transitives.
- `mvn help:effective-pom` or framework dependency-management report: inspect versions controlled by parent/BOM.
- Appropriate JSON modules or annotation processors must be on the classpath/processor path during compilation and runtime.

Maven example:

~~~bash
java -version
mvn dependency:tree -Dincludes=com.google.code.gson:gson
~~~

For a project using Jackson, inspect the full set of accompanying modules. **Do not assume** you have Jackson 3 merely because a transitive dependency pulls in a 3.x `jackson-core`, or that Jackson 2 works seamlessly with dependencies using Jackson 3 packages.

### Step 3 — Consult Official Sources

Priority order:

1. Documentation/release notes/changelogs **from the library authors or maintainers**.
2. Javadoc/reference guides and project-maintained examples.
3. Test suites in the official repository, especially record-mapping cases.
4. Issue trackers for known limitations, regressions, and upgrade guidance.
5. Community blogs/Q&A are supplemental references only, **never a substitute** for official sources.

Extract concrete facts: **since which version**, **which mapping direction**, **which modules/plugins are required**, and **what limitations exist**. If documentation mentions only "POJO mapping" without mentioning records, **you may not assume** records will work just because they have accessors.

### Step 4 — Verify JDK Reflection Recognizes the Record

Before blaming the library, verify:

~~~java
System.out.println(OrderDto.class.isRecord());
System.out.println(
        java.util.Arrays.toString(OrderDto.class.getRecordComponents()));
~~~

This is only a **metadata sanity check**, not proof that framework mapping succeeds. Use `getRecordComponents()` and `getDeclaredConstructor(...)` if you need to explain why a library can instantiate records without setters.

### Step 5 — Write Bidirectional Smoke Tests and Negative Tests

Pick a small record with constructor validation, one valid input, one invalid input, and a generic list; run with the **actual resolved dependency**.

Minimum checks:

- **Read:** JSON/data row → record, exact values on every component.
- **Write:** record → JSON/DTO, expected content (without necessarily relying on JSON property order).
- **Round-trip:** record → data → record compared via `equals` when the format is designed to preserve data.
- **Invalid data:** does validation in the canonical constructor actually execute?
- **Generics:** is `List<RecordType>` or a container holding records mapped to the right element type?
- **Edge cases:** missing fields, nulls, wrong types, extra fields, renamed fields, nested records, dates/times.

### Step 6 — Classify Results and Record the Decision

| Outcome | Action |
|---|---|
| Official docs confirm support; smoke test and negative cases pass | Accept within the **tested scope**, pin version and tests in CI. |
| Supported, yet null/naming/date formatting behaves wrongly | Configure proper module/naming strategy, converter, or type adapter; retest. |
| Library supports only one direction | Use for that direction only; handle the other direction with another mapper or custom adapter. |
| Library lacks record target support and requires setter-based JavaBeans | Do not try mutating final fields via reflection/`Unsafe`; switch libraries, upgrade, or use an appropriate DTO class. |
| Docs are unclear, experiment passes without vendor commitment | Document as **officially unconfirmed**; assess upgrade risk and consider tested adapters. |
| Wanting to use a record as a JPA entity when docs only mention embeddable/DTO | Separate entities from immutable DTO/value records; do not assume JPA constraints disappeared. |

## 5. Real Verification Example: Gson and Java 17

The goal is to prove **both reflection metadata and real JSON mapping**. This example uses:

- **Java 17**: standard records.
- **Gson 2.15.0**: current public release when writing this example, with record support documented by Gson since 2.10.
- **Maven** to resolve the dependency and run; no separate test framework needed.

### 5.1. Project Structure

~~~text
record-mapping-check/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── RecordMappingSupportCheck.java
~~~

### 5.2. The `pom.xml` File

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>record-mapping-check</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.google.code.gson</groupId>
            <artifactId>gson</artifactId>
            <version>2.15.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.6.4</version>
                <configuration>
                    <mainClass>RecordMappingSupportCheck</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Why only one dependency?** `Gson` is the JSON library under test. Maven handles transitive dependencies and plugins automatically; do not configure `Unsafe` or reflection hacks to force records to work.

**In a real project:** if a framework provides a BOM/dependency management, align the version with the supported configuration rather than hardcoding a new dependency into an untested combination. The POM above is a **standalone verification project**, not an instruction to automatically upgrade an entire application to Gson 2.15.0.

### 5.3. The `src/main/java/RecordMappingSupportCheck.java` File

~~~java
import com.google.gson.Gson;
import com.google.gson.reflect.TypeToken;
import java.lang.reflect.RecordComponent;
import java.lang.reflect.Type;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

public class RecordMappingSupportCheck {

    public record OrderDto(String orderId, int units) {
        public OrderDto {
            Objects.requireNonNull(orderId, "orderId");
            if (orderId.isBlank() || units <= 0) {
                throw new IllegalArgumentException("Invalid order data");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Class<OrderDto> type = OrderDto.class;

        // (1) JDK reflection: record shape and canonical constructor.
        System.out.println("isRecord=" + type.isRecord());
        RecordComponent[] parts = type.getRecordComponents();

        String componentNames = Arrays.stream(parts)
                .map(c -> c.getName() + ":"
                        + c.getType().getSimpleName())
                .collect(Collectors.joining(","));
        System.out.println("components=" + componentNames);

        Class<?>[] types = Arrays.stream(parts)
                .map(RecordComponent::getType)
                .toArray(Class<?>[]::new);
        System.out.println("canonical="
                + (type.getDeclaredConstructor(types) != null));

        Gson gson = new Gson();

        // (2) JSON -> record: verify data reaches exact components.
        OrderDto order = gson.fromJson(
                "{\"orderId\":\"A-7\",\"units\":2}", OrderDto.class);
        System.out.println("read=" + order);

        // (3) record -> JSON -> record: compare using record equals.
        String json = gson.toJson(order);
        System.out.println("roundTrip=" +
                order.equals(gson.fromJson(json, OrderDto.class)));

        // (4) Generic list: preserve OrderDto type, not just raw List.
        Type listType = new TypeToken<List<OrderDto>>() {}.getType();
        List<OrderDto> rows = gson.fromJson(
                "[{\"orderId\":\"A-7\",\"units\":2}]", listType);
        System.out.println("listSize=" + rows.size());

        // (5) Negative test: canonical constructor must reject units=0.
        boolean invalidRejected;
        try {
            gson.fromJson(
                    "{\"orderId\":\"A-7\",\"units\":0}", OrderDto.class);
            invalidRejected = false;
        } catch (RuntimeException ex) {
            // Do not depend on wrapper exception class of a specific library version.
            invalidRejected = true;
        }
        System.out.println("invalidRejected=" + invalidRejected);
    }
}
~~~

**Important QA note:** `invalidRejected=true` only proves the call threw a `RuntimeException` on the invalid input case. In production test suites, inspect the deeper **cause** and exact exception type to distinguish intentional validation errors from unexpected mapping/visibility failures. In this short example, the happy paths and reflection checks run before the negative test, making the conclusion more reliable.

### 5.4. Running and Output

In the directory containing `pom.xml`:

~~~bash
mvn -q compile exec:java
~~~

**Actual output verified with Maven and Java compiler using `release 17`:**

~~~text
isRecord=true
components=orderId:String,units:int
canonical=true
read=OrderDto[orderId=A-7, units=2]
roundTrip=true
listSize=1
invalidRejected=true
~~~

**Exact interpretation:**

1. `isRecord=true` confirms this is a record according to the JDK.
2. `components=orderId:String,units:int` verifies component names, types, and order.
3. `canonical=true` confirms the constructor with matching component parameter types exists.
4. `read=OrderDto[...]` proves input JSON creates the object with the two expected values.
5. `roundTrip=true` uses record `equals`, independent of property order in JSON text.
6. `listSize=1` shows `TypeToken<List<OrderDto>>` preserves the generic element type during deserialization.
7. `invalidRejected=true` is the result when JSON supplies `units=0`, violating the `units > 0` invariant in the canonical constructor.

**Valid scope of conclusion:** This test confirms Gson 2.15.0 works with the example record along the tested paths. It **does not** mean every complex generic record, every annotation, every `null` value, every runtime configuration, or every other library is supported equally.

## 6. Expanding the Test Checklist to Verify "Official Support" in Your System

The test above is a starting point. When introducing records into a real API, create small, named tests with explicit expectations.

| Test | Input or operation | What to assert |
|---|---|---|
| Primitive record | `record Pair(String key, int value)` | Uses exact canonical constructor, no setters needed. |
| Single-component record | `record Code(String value)` from `{"value":"A"}` | JSON object vs. scalar handled correctly **per version contract and config**. |
| Renamed property | JSON `"order_id"`, component `orderId` | Naming strategy/annotation actually applies to records. |
| Nested record | `record Outer(Inner inner)` | Mapped to exact inner record, not replaced with untyped `Map`. |
| Generic collection | `List<OrderDto>` | Elements are `OrderDto`, not merely `LinkedTreeMap` or `Map`. |
| Missing data | Missing `units` or `orderId` | Default/null or error reported **per policy**; never silently treat "missing" as valid. |
| Explicit `null` | `{"orderId":null,"units":2}` | Rejected/handled according to validation and how the framework wraps errors. |
| Wrong type | `{"units":"not-number"}` | Numeric conversion fails clearly; never silently returns wrong values. |
| Unknown fields | JSON contains `"extra":...` | Ignored or rejected per configuration; never assume all libraries behave identically. |
| Date/time types | `LocalDate`, `Instant` | Proper module/adapter and timezone normalization per design. |
| Cross-field invariant | `start < end` in compact constructor | Mapping does not bypass constructor validation. |
| Access/nested type | Top-level, `public static` nested record | Mapped properly in real environment; distinguish from local or private records. |
| Module/native image | App has `module-info.java` or native build | Proper `opens`/reflection/metadata config for the library, no deploy-time errors. |
| Upgrade stability | Run same tests on current release + dependency tree | Catch regressions in naming, constructors, coercion, and annotation handling. |

**Do not rely solely on `assertNotNull(result)`:** a non-null record object can still have wrong `units` or `orderId`, especially when data arrives from changing schemas. Compare **each component** and include deliberate failure tests.

### A Good Counterexample Test

Using the Gson code from Section 5, swap only the JSON:

~~~json
{"orderId":"A-7","units":0}
~~~

If `units > 0` is an invariant, mapping must **not create a bogus valid `OrderDto`**. When a framework wraps constructor exceptions, tests should check the underlying cause (if API permits) and avoid concluding "support" solely because some exception was thrown.

If `units` is missing, **do not assume** the library will throw an error. For a primitive `int`, different libraries/configurations may use a default value or have distinct missing-property policies. This is why "missing" must be tested separately from "explicit null."

## 7. Deep Dive by Mapper Category

### 7.1. Gson and Jackson — JSON Mapping

Both Gson and Jackson are JSON libraries, yet their **APIs and default policies differ**.

- **Gson:** official changelog documents record support since 2.10 on Java 16+; use `Gson.toJson` and `Gson.fromJson`. For generics, pass `TypeToken` or a sufficiently detailed `Type`.
- **Jackson:** record support was added in Jackson 2.12, enabling reading/writing via record accessors/constructors. For **single-component records**, Jackson 2.12 changed the default to **property-based binding**; do not rely on scalar-like behavior from very old versions.
- **Jackson major 3:** the Jackson project changed the namespace of many modules/APIs to `tools.jackson` and requires Java 17+. If maintaining Spring or systems on Jackson 2.x, version upgrades must follow the **compatibility guide**, not just changing a digit in the POM. Choose the maintained branch fitting your ecosystem, and do not mix Java packages and annotation modules arbitrarily.

Example type declaration for JSON:

~~~java
record CustomerResponse(String customerId, int points) {}
~~~

This snippet **only illustrates the type**, not a full program. The JSON library must map JSON property names to `customerId`, `points` and pass exact values to the constructor; it cannot assume it will call a `setCustomerId` setter because records have no setters.

JSON-specific criteria also include: null handling, ignoring/rejecting unknown properties, `enum` support, date/time types, serialization formats, and naming-strategy configuration.

### 7.2. MapStruct — Compile-Time Object-to-Object Mapping

MapStruct generates mapping code at **compile time**. For a record target, the generated mapper typically uses **constructor-based mapping** rather than setter-based mapping.

What to check:

1. Versions of both `mapstruct` **and** `mapstruct-processor`.
2. Annotation processing is enabled and the generated class actually appears.
3. Source properties match by name; target components are passed properly to the constructor.
4. `null` conversion, numeric types, collections, nested DTOs, and custom mappings follow policy.
5. Generated code compiles and unit tests pass on the exact JDK used by the project.

**Do not infer** from "MapStruct supports Java records" that it also handles JSON or knows ORM policies. It maps between Java-defined objects; JSON parsing and persistence are responsibilities of other layers.

### 7.3. Spring JDBC — Mapping SQL Rows

Spring provides `DataClassRowMapper`, whose official documentation states support for Java records (alongside Kotlin data classes and classes with parameter-named constructors). Illustrative API snippet:

~~~java
// Excerpt, not standalone; requires Spring JDBC on the classpath.
record UserRow(long id, String displayName) {}

var rowMapper =
        new org.springframework.jdbc.core.DataClassRowMapper<>(UserRow.class);
~~~

**Important note on type scope:** Javadoc requires the target class to be **top-level or static nested**. `UserRow` above is a file-level record if declared outside a method; do not use a **local record inside a method** as the default target and assume it will work. When using SQL:

- `SELECT user_id AS id, display_name AS display_name` must follow name-matching rules compatible with `id` and `displayName` (verify actual behavior per library).
- Nulls from the database into primitive components require an explicit policy.
- JDBC types and Java types must be convertible, especially dates/times, `BigDecimal`, and UUIDs.
- `DataClassRowMapper` prioritizes convenience over maximum throughput; on critical hot paths, a custom `RowMapper` may be preferable.

This is **SQL-row-to-object mapping**, and does not turn a record into a JPA entity.

### 7.4. Hibernate ORM — Distinguishing Value Records from Entities

JPA/Hibernate manages **entity identity, lifecycle, dirty checking, and persistence relationships**. A record has final component fields and no generated no-arg constructor; it fits a **value object/DTO** far better than a traditional mutable entity.

Modern Hibernate documentation allows using records as **`@Embeddable`** in supported contexts:

~~~java
// Illustrative snippet; use only in projects configured with Jakarta Persistence/Hibernate.
@jakarta.persistence.Embeddable
public record Name(String firstName, String lastName) {}
~~~

For embeddable records, the no-args constructor requirement is handled according to the capabilities of the corresponding Hibernate version. **Do not infer** from this example that `@Entity public record User(...)` is a complete or portable entity mapping across all Jakarta Persistence specifications.

If you need to return records from queries, consider **DTO projections** using ORM-supported constructor/projection APIs; that is a different problem from persisting records as entities.

**Practical rule:** Before converting an entity class into a record, check carefully: does it need identity/proxies/no-arg constructors, how does lazy loading work, which Hibernate and Jakarta Persistence versions are in use, and is the type an entity or an immutable value/DTO? Do not mix roles.

## 8. Common Mistakes When Evaluating Record Compatibility

| Mistake | Consequence | How to check/fix |
|---|---|---|
| Seeing `clazz.isRecord() == true` and concluding the framework can map it | JDK reflection works, yet the mapper may still require setters/no-arg constructors | Run actual deserialization/mapping with the current dependency. |
| Testing serialization only without testing deserialization | Library may write JSON from accessors yet fail to instantiate records | Test both directions, especially canonical constructors and missing data. |
| Relying on community answers while ignoring versions | Works on one release yet fails on the release the project uses | Use only official docs/release notes for the exact version and test. |
| Using a BOM-managed dependency unknowingly | Coding against docs of a different version with different null/naming behavior | Inspect dependency tree and effective POM/Gradle graph. |
| Trying to call setters on a record | Records have no component setters | Use a mapper with constructor-based record support. |
| Assuming `@JsonProperty` or `@Column` is read identically by all libraries | Component names map wrongly; annotations apply at different targets | Check annotation docs, add rename tests, and run with the actual provider. |
| Mapping succeeds while bypassing invariants | Record holds invalid, negative, or null data | Add compact constructor validation and test negative cases. |
| Using `List.class` instead of a generic token | Element type is lost, becoming `Map` or intermediate types | Use `TypeToken<List<T>>` (Gson) or equivalent generic type API. |
| Assuming a single-field JSON object equals a JSON scalar | Different contract and may vary across versions | Test exact JSON shape and configure creators when supported. |
| Assuming SQL mappers and JSON mappers share naming conventions | Mismatched `snake_case` ↔ `camelCase`, nulls, or date types | Test each layer and specific aliases/converters. |
| Thinking `@Embeddable record` means `@Entity record` | ORM model failure around proxies/lifecycle/identity | Keep DTO/value records separate from entities; check exact version guide. |
| Relying on reflection to open final fields/`Unsafe` | Breaks invariants, violates module encapsulation, fragile on newer JDKs | Prefer canonical constructors and official adapters. |
| Failing to test JPMS/native-image | Works on local JVM yet fails on deployment | Test on real build/runtime targets, configuring required metadata and access rights. |
| Concluding "supports all records" after one smoke test | Misses generics, nested, recursive, null, and custom adapters | Maintain a compatibility matrix for structures actually used. |

## 9. Decision Checklist for Code Reviews

When a pull request proposes replacing JavaBean DTOs with records, you can include the following table in the description:

| Item | Required evidence |
|---|---|
| **JDK** | Java target/runtime 16+; project compiles/runs standard records, e.g. `--release 17`. |
| **Data role** | JSON request/response, DTO mapper, SQL row mapper, or ORM embeddable? Not conflated with entity. |
| **Library & modules** | Artifact name, resolved version, confirmed processors/add-on modules. |
| **Official evidence** | Release note/Javadoc URL explicitly stating record support and scope. |
| **Valid mapping** | Reads/writes exact components without data loss or relying on JSON object key order. |
| **Canonical constructor** | Invoked and checks invariants? Invalid data properly rejected? |
| **Data boundaries** | Missing/null, property names, numeric types, dates/times, generics, nesting, unknown properties tested. |
| **Runtime environment** | Unit + integration tests on actual target JVM/module/native setup. |
| **Upgrades** | CI keeps regression tests; plan exists for major version differences. |

**Conclusion rule:** Writing "*Gson 2.15.0 supports JSON ↔ `OrderDto` in this project, tested read/write/list/validation on JDK 17*" is verifiable. Never write "*any mapping library supports records because Java 14 has records*."

## 10. Practice Exercises

**Question 1 — Reflection or mapping?** `OrderDto.class.isRecord()` returns `true`, yet the mapper reports it cannot find setter `setUnits`. What can you conclude?

**Answer:** The JDK recognizes the record accurately, but the current mapper has not demonstrated record constructor mapping. Check official docs for the exact version and review configuration; you may need to upgrade or switch mappers. Do not add setters to "fix" the record.

**Question 2 — Different library responsibilities.** A project uses MapStruct 1.6.3 to convert entities into record DTOs, yet deserializing JSON into DTOs fails. Does MapStruct "not support records"?

**Answer:** No. MapStruct handles compile-time object-to-object mapping; JSON deserialization belongs to the HTTP/JSON library such as Gson or Jackson. Isolate the failing layer and inspect the right library.

**Question 3 — Using records with Hibernate.** A team sees Hibernate docs allowing `@Embeddable record Name(...)` and wants to convert every `@Entity` into a record. Is this a valid conclusion?

**Answer:** No. `@Embeddable` is a value component; entities have distinct identity and lifecycle requirements. Consult docs for the exact version and consider records for DTOs/value objects/projections first.

**Question 4 — Single-component record.** An old endpoint receives JSON scalar `"A-7"`, while a new endpoint uses `record Code(String value)` and JSON object `{"value":"A-7"}`. Why test before upgrading Jackson?

**Answer:** Jackson changed its default behavior for **single-component records** in 2.12 (property-based binding). JSON scalars and JSON objects are two different contracts; verify version, configuration, and client compatibility.

**Question 5 — Negative testing.** Is checking `gson.fromJson(validJson, OrderDto.class) != null` sufficient?

**Answer:** No. Verify every component value, round-trip, null/missing fields, generic lists, and that constructor validation rejects invalid data. A non-null object can still hold invalid data.

**Question 6 — Version conflict.** Direct dependency is Gson 2.15.0, yet runtime picks another Gson version via dependency management. Should you report "tested Gson 2.15.0 in production"?

**Answer:** No. Inspect the **resolved runtime dependency**, resolve the conflict, or test the exact dependency loaded at runtime. A version string in one build file is not enough proof.

## Official Documentation

- [OpenJDK — JEP 395: Records](https://openjdk.org/jeps/395): records standardized in Java 16.
- [Oracle Java 17 API — `Class.isRecord()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html#isRecord()): record identification API.
- [Oracle Java 17 API — `Class.getRecordComponents()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html#getRecordComponents()): component retrieval API.
- [Oracle Java 17 API — `RecordComponent`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/RecordComponent.html): name, type, generic type, accessor, and annotations.
- [Gson changelog](https://github.com/google/gson/blob/main/CHANGELOG.md): JSON serialization/deserialization support for Java records since 2.10 on Java 16+.
- [Gson releases](https://github.com/google/gson/releases): release info, including modern 2.15.x versions.
- [Gson User Guide](https://github.com/google/gson/blob/main/UserGuide.md): API usage, dependencies, and generic types.
- [Jackson Release 2.12](https://github.com/FasterXML/jackson/wiki/Jackson-Release-2.12): `java.lang.Record` support and single-component record handling.
- [Jackson Project Portal](https://github.com/FasterXML/jackson): 2.x/3.x branches, maintenance status, and major-version upgrade guidance.
- [MapStruct Reference Guide](https://mapstruct.org/documentation/reference-guide/): mapper generator and supported target/source types.
- [MapStruct 1.6.3 release notes](https://mapstruct.org/news/2024-11-09-mapstruct-1_6_3_bug-fix-released/): bug fixes related to record mapping.
- [Spring JDBC DataClassRowMapper Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jdbc/core/DataClassRowMapper.html): Java record support via constructor mapping and target type restrictions.
- [Hibernate ORM — A Short Guide](https://docs.hibernate.org/stable/orm/introduction/html_single/): `@Embeddable` model with records and entity/value component differences.
- [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/): using `--release` and verifying Java level.
- [Maven Exec Plugin](https://www.mojohaus.org/exec-maven-plugin/): running Java programs in a Maven project.

**Takeaway:** **Java reflection seeing a record does not mean a data mapper officially supports records.** Look for vendor evidence covering the **exact module/version/scope**, verify resolved runtime dependencies, and then run smoke tests covering **constructor + read/write + generics + invalid data**. Accept compatibility conclusions only for verified cases and keep those tests in CI.
