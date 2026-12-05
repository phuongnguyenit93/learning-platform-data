# Symmetric Read–Write Testing and Legacy Data Compatibility

## 1. Why Must Converters Be Tested Like a Data Contract?

In the **Data Conversion** chapter of the **SPRING_DATA_COMMONS** module, converters connect the Java model with a representation understood by the storage layer. A small change such as altering how monetary amounts, enum names, or time zones are written can affect existing data, repository queries, and concurrently running application versions.

Spring Data Commons provides the `CustomConversions` infrastructure and directional read/write annotations. Converters must be registered explicitly into the corresponding module's conversion mechanism; merely placing annotations or having classes on the classpath is not enough. [Spring Data Commons: Custom Conversions](https://docs.spring.io/spring-data/commons/reference/custom-conversions.html)

Testing goals cover three distinct questions:

1. Does writing then reading preserve business meaning?
2. Does reading legacy data produce the right value according to the published policy?
3. Does the actual persistence path use the right converters and preserve the database contract?

This lesson uses a `Money` value for illustration. This choice is for demonstrating converter testing, not a recommendation to store every monetary amount as a string. The storage type must fit the calculation, search, and sorting needs of each data store.

## 2. Defining Exactly What "Symmetric" Means

Let:

- `D` be the set of valid domain values.
- `S` be the set of storage representations supported by the reader.
- `W: D → S` be the write function.
- `R: S → D` be the read function.
- `N` be the accepted domain normalization rule.
- `C(s) = W(R(s))` be the canonical storage form of a valid representation.

### 2.1. Symmetry from the Domain Side

```text
R(W(x)) = N(x)
```

If the domain already normalizes upon object creation, you can check `R(W(x)).equals(x)`. If the domain allows multiple representations of the same meaning, compare according to the business contract instead of object identity.

For example, `12.3` and `12.30` may be the same monetary amount with different scales. For `BigDecimal`, `equals()` considers both value and scale, while ordering comparison via `compareTo()` treats numerically equal values as equal. Tests must choose intentionally, not alter assertions just to make tests pass. [Java API: BigDecimal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html)

### 2.2. Symmetry from the Storage Representation Side

```text
W(R(s)) = C(s)
```

Requiring the result to equal the exact input string is not always necessary. If the reader accepts legacy data `USD 12.3` and the current writer outputs `v2|USD|12.30`, the string change can be an intentional normalization designed upfront.

The canonical form must be stable:

```text
C(C(s)) = C(s)
```

This property is called idempotence of normalization: running an additional read–write cycle does not continue transforming the data.

### 2.3. When Exact Equality Cannot Be Required

If storage only keeps milliseconds while the domain holds nanoseconds, the conversion loses precision. Choose one direction: increase storage capability, constrain the domain upfront, or explicitly define a lossy normalization accepted by the business.

If the writer encrypts with a random nonce, two writes of the same value can yield different bytes. In that case, test recoverability and data semantics; do not mechanically assert equality between ciphertexts from two writes.

An arbitrary epsilon is not a general solution. Any tolerance must have a specific unit, bound, and business rationale.

## 3. Current Round-Trip Does Not Prove Historical Compatibility

Let `R_old`, `W_old` be the old reader/writer and `R_new`, `W_new` be the new reader/writer.

| Contract | What must be proven |
| --- | --- |
| `R_new(W_new(x)) = N(x)` | Data newly written by the new version can be read properly. |
| `R_new(W_old(x)) = N(x)` | The new version can read data written by the old version within supported scope. |
| `R_old(W_new(x))` produces a valid result | Whether the old version can read new data when running concurrently or during rollback. |
| `W_new(R_new(s_old)) = C(s_old)` | Legacy data is converted to the canonical form as expected. |

Two directions of cross-version compatibility do not automatically imply each other. A new reader reading both formats does not make an old reader understand the new format.

In addition, the new writer and reader could both be wrong in compensating ways. For example, the writer multiplies amounts by `1000` and the reader divides by `1000`: round-trips still return the original value, yet the actual persisted data breaks the contract with other systems.

Therefore, you need round-trip tests, fixed-output tests, and historical fixtures independent of the current writer simultaneously.

## 4. Setting the Contract for the Money Example

The example defines business constraints as follows:

| Component | Illustrative policy |
| --- | --- |
| Currency | Only `USD` and `VND`; name is trimmed and uppercased using `Locale.ROOT`. |
| Scale for USD | Two decimal digits. |
| Scale for VND | Zero decimal digits. |
| Rounding | No automatic rounding; values requiring rounding are rejected. |
| Magnitude | Precision after normalization does not exceed 18. |
| Negative values | Allowed to represent adjustments or refunds. |
| Legacy format | `USD 12.3`, allowing separator whitespace and leading/trailing whitespace. |
| Current write format | `v2|USD|12.30`. |
| Readable number syntax | Plain decimal number, no thousands separators and no exponential notation. |
| Unknown version | Explicitly reject, do not guess using legacy format. |
| Oversized input | Reader rejects strings longer than 80 characters in the example. |

This is the contract of a hypothetical problem. Do not use this table as a comprehensive rule catalog for all currencies.

Choosing the `|` delimiter fits here because currency and amount are grammar-constrained. If data contains free-form text that could carry delimiters, design escaping or choose a more suitable serialization structure.

## 5. Illustrative Converter Pair

The code below uses a Java record, suitable for Java 17 and later, along with the conversion APIs of Spring Framework and Spring Data. All types are placed inside an outer class to show the complete example.

```java
package example.conversion;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Locale;
import java.util.Objects;
import java.util.regex.Pattern;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

public final class MoneyConversions {

    private MoneyConversions() {
    }

    public record Money(String currency, BigDecimal amount) {

        public Money {
            currency = Objects.requireNonNull(currency, "currency")
                    .trim()
                    .toUpperCase(Locale.ROOT);
            amount = Objects.requireNonNull(amount, "amount");

            int scale = switch (currency) {
                case "USD" -> 2;
                case "VND" -> 0;
                default -> throw new IllegalArgumentException(
                        "Unsupported currency");
            };

            try {
                amount = amount.setScale(scale, RoundingMode.UNNECESSARY);
            } catch (ArithmeticException ex) {
                throw new IllegalArgumentException(
                        "Amount requires rounding", ex);
            }

            if (amount.precision() > 18) {
                throw new IllegalArgumentException("Amount is too large");
            }
        }
    }

    @WritingConverter
    public static final class MoneyWriter implements Converter<Money, String> {

        @Override
        public String convert(Money source) {
            Objects.requireNonNull(source, "source");
            return "v2|" + source.currency()
                    + "|" + source.amount().toPlainString();
        }
    }

    @ReadingConverter
    public static final class MoneyReader implements Converter<String, Money> {

        private static final Pattern DECIMAL = Pattern.compile(
                "-?(?:0|[1-9][0-9]*)(?:\\.[0-9]+)?");

        @Override
        public Money convert(String source) {
            Objects.requireNonNull(source, "source");

            if (source.length() > 80) {
                throw new IllegalArgumentException("Money input is too long");
            }

            if (source.indexOf('|') >= 0) {
                String[] parts = source.split("\\|", -1);
                if (parts.length != 3) {
                    throw new IllegalArgumentException("Invalid money structure");
                }
                if (!"v2".equals(parts[0])) {
                    throw new IllegalArgumentException("Unsupported money version");
                }
                return parse(parts[1], parts[2]);
            }

            String[] legacy = source.trim().split("\\s+");
            if (legacy.length != 2) {
                throw new IllegalArgumentException("Invalid legacy money");
            }
            return parse(legacy[0], legacy[1]);
        }

        private Money parse(String currency, String amount) {
            if (!DECIMAL.matcher(amount).matches()) {
                throw new IllegalArgumentException("Invalid decimal syntax");
            }
            return new Money(currency, new BigDecimal(amount));
        }
    }
}
```

Intentional design points:

- The domain normalizes scale right in the constructor so record equality matches the chosen contract.
- The writer has only one current output format.
- The reader accepts the legacy format but does not use the legacy branch to mask errors in new versions.
- `split(..., -1)` preserves trailing empty parts so data missing an amount is not skipped during structural checks.
- Reader and writer hold no mutable state across calls.

The `Converter<S,T>` SPI requires thread-safe implementations; inputs passed by the framework to `convert()` are non-null by contract. Calling the method directly in unit tests is a different boundary; the example uses `requireNonNull` to fail fast. [Spring Framework: Converter SPI](https://docs.spring.io/spring-framework/reference/core/validation/convert.html)

## 6. Testing Converters with Independent Expectations

The test examples use JUnit Jupiter. Parameterized tests require the `junit-jupiter-params` module; use versions compatible with the project's JDK and dependency set. [JUnit: Parameterized Tests](https://docs.junit.org/current/writing-tests/parameterized-classes-and-tests.html)

### 6.1. Sample Test Suite

```java
package example.conversion;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import example.conversion.MoneyConversions.Money;
import example.conversion.MoneyConversions.MoneyReader;
import example.conversion.MoneyConversions.MoneyWriter;
import java.math.BigDecimal;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.junit.jupiter.params.provider.ValueSource;

class MoneyConversionsTest {

    private final MoneyReader reader = new MoneyReader();
    private final MoneyWriter writer = new MoneyWriter();

    static Stream<Arguments> storageFixtures() {
        return Stream.of(
                Arguments.of("USD 12.3", "USD", "12.30", "v2|USD|12.30"),
                Arguments.of(" usd   12.30 ", "USD", "12.30", "v2|USD|12.30"),
                Arguments.of("VND 120000.0", "VND", "120000", "v2|VND|120000"),
                Arguments.of("USD -4.5", "USD", "-4.50", "v2|USD|-4.50"),
                Arguments.of("USD -0.00", "USD", "0.00", "v2|USD|0.00"),
                Arguments.of("v2|USD|12.30", "USD", "12.30", "v2|USD|12.30"),
                Arguments.of("v2|VND|0", "VND", "0", "v2|VND|0")
        );
    }

    @ParameterizedTest
    @MethodSource("storageFixtures")
    void readsExpectedValueAndWritesCanonicalForm(
            String stored, String currency, String amount, String canonical) {
        Money value = reader.convert(stored);

        assertEquals(currency, value.currency());
        assertEquals(new BigDecimal(amount), value.amount());
        assertEquals(canonical, writer.convert(value));
    }

    @ParameterizedTest
    @MethodSource("storageFixtures")
    void normalizationIsIdempotent(
            String stored, String currency, String amount, String canonical) {
        String first = writer.convert(reader.convert(stored));
        String second = writer.convert(reader.convert(first));

        assertEquals(canonical, first);
        assertEquals(first, second);
    }

    @Test
    void writesThePublishedStorageFormat() {
        Money value = new Money("usd", new BigDecimal("12.3"));

        assertEquals("v2|USD|12.30", writer.convert(value));
    }

    @Test
    void roundTripsManyValidDomainValues() {
        for (long n = -1000; n <= 1000; n++) {
            Money usd = new Money("USD", BigDecimal.valueOf(n, 2));
            Money vnd = new Money("VND", BigDecimal.valueOf(n));

            assertEquals(usd, reader.convert(writer.convert(usd)));
            assertEquals(vnd, reader.convert(writer.convert(vnd)));
        }
    }

    @ParameterizedTest
    @ValueSource(strings = {
            "", "USD", "USD twelve", "USD 01.00", "USD 1E3",
            "v3|USD|12.30", "v2|USD|", "v2|USD|12.30|extra",
            "v2|XXX|12.30", "v2|USD|1.001", "v2|VND|1.5",
            "v2|USD|12,30", "v2|USD|10000000000000000.00"
    })
    void rejectsUnsupportedOrMalformedValues(String stored) {
        assertThrows(IllegalArgumentException.class,
                () -> reader.convert(stored));
    }

    @Test
    void rejectsOversizedInput() {
        String stored = "USD " + "1".repeat(81);

        assertThrows(IllegalArgumentException.class,
                () -> reader.convert(stored));
    }
}
```

`storageFixtures()` holds fixed data and explicit expected outputs. It does not invoke the current writer to generate old inputs; as a result, a writer change will not silently rewrite history in tests.

The domain loop covers many values deterministically. This is a systematic sample, not proof across the entire value space. Property-based testing can be added to generate more cases, with a recordable seed to reproduce failures.

### 6.2. Boundary Cases to Add

| Data group | Checks needed |
| --- | --- |
| Precision boundaries | Maximum supported value, out-of-bounds value, negative and positive. |
| Scale | Values needing padded zeros, trailing zeros stripped, and values requiring rounding. |
| Null at the mapping layer | Null property, SQL NULL column, missing document field; distinguish per store. |
| Structure | Missing components, extra components, unsupported versions. |
| Language and environment | Different locales, environment settings do not alter canonical form. |
| Historically invalid data | Previously written malformed data needs an explicit policy, not treated as valid automatically. |

For temporal converters, add instants around DST transitions, offsets, time zones, and storage precision limits. Default converters for some local temporal types can depend on the system time zone; that is why the environment should be pinned or the strategy explicitly configured. [Commons: default temporal converters](https://docs.spring.io/spring-data/commons/reference/custom-conversions.html)

## 7. Separating Three Testing Layers

### 7.1. Converter Function Layer

Call reader/writer directly to test grammar, normalization, data errors, and defined equalities. This layer is fast and pinpoints algorithmic bugs clearly.

Passing here does not prove the converters are used by Spring Data. Nor does it test column limits, BSON types, or how the driver returns values.

### 7.2. Mapping and Registration Layer

Initialize the actual module's mapping configuration and verify the `Money` property is read/written using the intended converter pair. At minimum, detect the following situations:

- Forgetting to register the writer or reader.
- Registering the wrong direction or wrong source/target pair.
- Another generic converter competing with the intended converter pair.
- The mapper treating `Money` as a nested object instead of a single value per design.

`CustomConversions` maintains conversion metadata and types considered simple types. Thus, registering a converter can affect how the mapper perceives a type, not just individual conversion calls. [CustomConversions API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/convert/CustomConversions.html)

### 7.3. Repository and Real Database Layer

Use the repository module, driver, and database type matching the target environment to confirm:

1. Does the actual persisted data have the right type and value?
2. Does reading from storage restore the right domain object?
3. Can directly inserted legacy data be read?
4. Does updating after reading legacy data produce the right canonical form?
5. Do relevant queries see both legacy and new data as required?

Do not take the object just returned by `save()` as the sole proof. Re-read through a sufficiently independent access path according to the module's characteristics; if the layer has a cache or persistence context, control it to avoid merely receiving in-memory state back.

## 8. Integration Testing with Legacy Storage Fixtures

### 8.1. Spring Data JDBC Context

For the JDBC example, select a `Money` property mapped to a string column. JDBC documentation describes custom converters for converting property values; do not assume an arbitrary `Converter` will split one object into multiple columns. Registration must go through the conversion configuration supported by the active module and version. [Spring Data JDBC: Custom Converters](https://docs.spring.io/spring-data/relational/reference/jdbc/mapping.html#jdbc.custom-converters)

Illustrative domain:

```java
package example.conversion;

import example.conversion.MoneyConversions.Money;
import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Column;
import org.springframework.data.relational.core.mapping.Table;

@Table("payment")
public record Payment(
        @Id @Column("id") Long id,
        @Column("amount") Money amount) {
}
```

Illustrative repository:

```java
package example.conversion;

import org.springframework.data.repository.CrudRepository;

public interface PaymentRepository extends CrudRepository<Payment, Long> {
}
```

Test configuration must register `MoneyReader` and `MoneyWriter`. Putting converters only into a `DefaultConversionService` dedicated to tests does not prove the application's `JdbcConverter` uses that configuration.

### 8.2. Inserting Legacy Data via an Independent Path

Suppose the test schema already has a table with exact quoted names `payment`, `id`, `amount`; `id` is a numeric primary key and `amount` is a sufficiently long string column. The snippet below sits inside a test method provided with `JdbcTemplate jdbc` and `PaymentRepository repository`, with the required static assertion imports:

```java
long id = 81010L;

jdbc.update("""
        INSERT INTO "payment" ("id", "amount") VALUES (?, ?)
        """, id, "USD 12.3");

Payment loaded = repository.findById(id).orElseThrow();

assertEquals("USD", loaded.amount().currency());
assertEquals(new BigDecimal("12.30"), loaded.amount().amount());

repository.save(loaded);

String raw = jdbc.queryForObject("""
        SELECT "amount" FROM "payment" WHERE "id" = ?
        """, String.class, id);

assertEquals("v2|USD|12.30", raw);
```

The key point is that the legacy string is inserted directly, bypassing the new writer. The post-save value is read raw to verify the storage contract, bypassing a reader that might compensate for writer bugs.

If the target schema uses different naming, quoting, or key types, adjust the fixture to match that schema. For document stores, you can use the driver or native collection API to insert legacy documents; keep the same principle of decoupling from the current converter.

Tests must manage data cleanup or rollback per the test environment's mechanism so they remain repeatable. Do not assume every store supports transactions or has test rollback mechanics like JDBC.

### 8.3. Distinguishing Null, Missing Fields, and Corrupt Data

For documents, a missing field can be a normal occurrence in data from an old schema; for SQL, adding a new column may leave NULLs. The policy must state clearly whether that case is an optional value, a valid default value, or an error to handle.

Do not use a `catch (Exception)` returning `Money("VND", ZERO)` for every error. That approach equates missing data with invalid data and can corrupt financial meaning when the object is saved back.

## 9. Historical Fixture Suites Must Be Independent and Sourced

A good fixture suite should capture at least:

| Information | Example |
| --- | --- |
| Format | Unversioned legacy string, v2 string, old-schema document. |
| Origin | Release version that produced that representation or confirmed old specification. |
| Expected meaning | `USD`, amount `12.30`. |
| Re-write result | `v2|USD|12.30` or chosen preservation policy. |
| Support scope | Data versions that still need to be read. |
| Error cases | Unknown version, unsupported currency code, truncated data. |

In a real project, fixtures can be stored in version-controlled test data files or literals. Only sample real data after sanitizing sensitive information appropriately for the project.

Do not regenerate the entire fixture suite with the new writer whenever a test fails. When expectations must change, explain clearly which contract changed and the impact on existing records.

If data was ever written by multiple writers, include fixtures from each source: primary API, batch imports, background jobs, admin tools, and old versions. A single application version may have had multiple write paths with different behaviors.

## 10. Query Compatibility Is a Separate Requirement

A reader may read two formats, yet equality queries may still only find one format.

For example, during a transition period, storage simultaneously contains:

```text
USD 12.3
v2|USD|12.30
```

If a `Money("USD", 12.30)` parameter is converted by the query path into the new string, an equality condition with that string does not automatically match the old string. Converter round-trips still pass while search results miss data.

Tests are needed for the actual query paths supported by the module:

- Derived queries with parameters on converted properties.
- Query by Example if supported by the module for the active types and structure.
- Declared queries or repository fragments with hand-written conditions.
- Projections reading whole values or partial data.
- Pagination and sorting on converted data.

Do not assume all paths above invoke converters identically. For example, custom SQL selecting a computed expression or returning scalars may have a different materialization path from reading full aggregates.

Currency strings do not have the desired numerical order either: lexicographical sorting can place `v2|USD|100.00` before `v2|USD|20.00`. If business logic requires sorting, range queries, or summing monetary amounts in the database, choose a representation and query design that meets those requirements.

While two formats coexist, solutions may include migrating before switching queries, query conditions supporting both representations, or redesigned storage fields. Choose based on store capabilities and re-verify index effectiveness, total counts, and page boundaries.

## 11. Multi-Version Deployments and Rollback Capability

A format-change roadmap may consist of:

1. **Widen the reader:** deploy a reader that understands both old and new formats, while the writer still writes the old format.
2. **Confirm consumers:** APIs, batch jobs, and still-active instances are capable of reading the new format.
3. **Switch the writer:** start writing the new format while retaining the ability to read legacy data.
4. **Migrate existing data:** controlled and repeatable migration.
5. **Narrow support:** only remove the legacy read branch after meeting the system's retention and recovery requirements.

`MoneyWriter` in this lesson illustrates the state after switching the writer. To execute the first phase, keep using the legacy writer or a separately designed config-driven format selector; the current converter pair does not create this deployment roadmap automatically.

Deployment test suites must clearly answer which rollback version can still read data after step 3. If the old reader only understands `USD 12.3`, rolling back code does not automatically turn `v2|...` strings back into the old format.

Do not consider only data sitting in the primary database. Backups, import files, pending messages, and delayed jobs can reintroduce old representations. When to remove legacy support must be based on the actual lifecycle of these sources.

## 12. Reading Legacy Data Differs from Safely Rewriting It

Converters do not solve every migration or entity update problem.

| Scenario | Additional testing |
| --- | --- |
| Reader applies default values for missing legacy fields | Re-saving does not accidentally alter record meaning. |
| Reader object does not know about fields added by a newer version | Re-save flow preserves or drops those fields per policy. |
| Migration reads then writes while a user updates concurrently | Versioning or conditional writes prevent overwriting newer updates. |
| Repository fragment writes directly | Necessary conversions, auditing, and metadata are still handled properly. |
| Normalization runs multiple times | Storage output is stable and produces no unintended side effects. |

With whole-document converters, knowing how to read certain fields does not guarantee rewriting preserves unknown fields. Verify the actual stored structure after updates or choose an appropriate partial update strategy. This is a write-path integrity issue, separate from `MoneyReader` parsing a string successfully.

When rerunning migrations, data idempotence does not necessarily mean zero side effects: auditing fields, events, and versions may change on each persistence operation. Migration design must distinguish content normalization from per-write side effects.

## 13. Signs of an Incomplete Test Suite

| Sign | Common gap |
| --- | --- |
| Only `read(write(value))` exists | Missing independent storage expectations and legacy fixtures. |
| All fixtures are generated by the new writer | Real historical data has never been tested. |
| Converter tests pass but repository saves fail | Missing registration, mapping, or driver checks. |
| Only checking the object returned by `save()` | Actual storage and independent read path unverified. |
| Legacy read passes but queries miss old rows | Missing query compatibility contract. |
| Rollback leaves part of data unreadable | Old-reader vs. new-writer direction untested. |
| Rewriting drops fields or alters defaults | Missing update integrity tests. |
| Assertions changed to ignore all numeric differences | Business normalization and precision left undefined. |

A valuable test suite must tie each assertion to a specific promise: preserving domain meaning, writing the right storage form, reading historical data within supported scope, and executing consistently through the active repository module. Only by combining those test layers can converter changes be properly evaluated before applying them to existing data.