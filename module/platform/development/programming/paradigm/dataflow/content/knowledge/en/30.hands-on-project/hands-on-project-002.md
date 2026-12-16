# Building a Data-Cleaning Pipeline with Per-Transformation Testing

## Project Goal

In this project, you will build a customer data-cleaning pipeline in Java 17. The pipeline receives raw rows that a parser has already split into fields, normalizes values, validates contracts, routes invalid records, removes duplicates, and produces three testable result groups.

After completing it, you can:

- Design a dataflow graph from a source through multiple transformations to sinks.
- Clearly define input/output contracts for each transformation.
- Write pure transformations that can be tested independently.
- Separate validation errors from infrastructure or programming errors.
- Represent accepted/rejected branches and stateful deduplication.
- Keep results deterministic when the same input is re-run.
- Write unit tests for individual transformations and integration tests for the entire pipeline.
- Reconcile record counts to detect dropped data or unintended duplicates.
- Recognize the limits of in-memory deduplication when moving to large datasets or continuous streaming.

**Scope:** the project focuses on transformations after the source has read and parsed records. File/CSV reading, broker connections, databases, and production deployment are treated as boundaries that can be added later. Do not use String.split(",") to parse real CSV because it does not properly handle quoted fields, commas inside quotes, and escaped quotes.

## 1. Problem Statement

A system receives customer data from multiple sources. The data may contain extra whitespace, inconsistent email casing, phone numbers with spaces/hyphens, missing required fields, or repeated customer IDs.

Sample input data:

| Source line | Customer ID | Full name | Email | Phone |
| ---: | --- | --- | --- | --- |
| 1 | c-001 | Nguyen   An | AN@example.com | +84 (912) 345-678 |
| 2 | ?? | (empty) | invalid-email | 123 |
| 3 | C-001 | Nguyen An Duplicate | another@example.com | +84 911 222 333 |
| 4 | c-003 | Le Chi | chi@example.com | +84 934-567-890 |

The pipeline must produce three groups:

- **Accepted:** valid records after normalization without duplicate customer IDs.
- **Rejected:** records with one or more validation errors.
- **Duplicates:** valid records whose customer ID has already appeared earlier.

The project's deduplication policy is **keep the first valid record by source order**. Invalid records do not claim a customer ID; therefore a valid record on a later line can still be accepted.

## 2. Data Contract and Business Rules

### 2.1. RawCustomer

The source emits one RawCustomer per parsed line:

| Field | Type | Meaning |
| --- | --- | --- |
| sourceLine | int | Line number or source position for traceability |
| customerId | String | Raw customer identifier |
| fullName | String | Raw full name |
| email | String | Raw email |
| phone | String | Raw phone number |

String fields may be null or empty; the normalizer converts null to an empty string so validation produces structured errors. A null RawCustomer element violates the source contract and causes the pipeline to fail fast.

### 2.2. Normalization Rules

| Field | Rule |
| --- | --- |
| Customer ID | Trim, convert to uppercase using Locale.ROOT |
| Full name | Trim and collapse consecutive whitespace into a single space |
| Email | Trim and convert to lowercase using Locale.ROOT |
| Phone | Trim, remove spaces, parentheses, dots, and hyphens; keep + |

Examples:

- c-001 → C-001
- Nguyen   An → Nguyen An
- AN@example.com → an@example.com
- +84 (912) 345-678 → +84912345678

Normalization does not guess country codes, fix malformed emails, or prepend + to phone numbers missing a country code.

### 2.3. Validation Rules

- Customer ID must match [A-Z0-9][A-Z0-9-]{2,31}.
- Full name must not be blank and must be at most 100 characters after normalization.
- Email must have basic shape local@domain.tld and be at most 254 characters.
- Phone must be in E.164 format: a + sign, first digit after + from 1 to 9, and total digits from 8 to 15.

This is the exercise's application-level contract, not a complete validator for all email RFC rules or every national phone numbering plan.

### 2.4. Deduplication Rules

- The deduplication key is customerId after normalization.
- Only records that pass validation participate in deduplication.
- The first valid record is retained.
- Subsequent valid records with the same ID go to duplicates.
- Accepted order follows first appearance in the source.

### 2.5. Conservation Rule

Every non-null source record must appear exactly once across the output groups:

\[
inputCount = acceptedCount + rejectedCount + duplicateCount
\]

This identity is an important overall check. It does not replace checking by record ID, but helps catch cases where the pipeline accidentally drops records.

## 3. Dataflow Graph

Project graph:

```mermaid
flowchart TD
    SRC["Parsed source records"] --> NORM["Normalize fields"]
    NORM --> VALID["Validate contract"]
    VALID --> GATE{"Validation passed?"}
    GATE -->|No| REJECT["Rejected sink"]
    GATE -->|Yes| DEDUP["Deduplicate by customerId"]
    DEDUP -->|First valid ID| ACCEPT["Accepted sink"]
    DEDUP -->|ID already seen| DUP["Duplicate sink"]
```

Each node has one responsibility:

1. **Source:** emits raw records and preserves source position for traceability.
2. **Normalize:** produces a consistent representation without mutating the input object.
3. **Validate:** collects all errors for a record instead of stopping at the first error.
4. **Branch:** routes invalid records to the rejected sink; valid records continue.
5. **Deduplicate:** maintains state of seen customer IDs.
6. **Sinks:** outputs accepted, rejected, and duplicate records for downstream processing.

Normalization and validation are pure transformations: the same input must yield the same output, without writing to databases or mutating global state. Deduplication is a stateful stage and depends on source order under the first-wins policy.

## 4. Project Structure

Create a Maven project with the structure:

```text
dataflow-customer-cleaning/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── example/
    │           └── dataflow/
    │               └── CustomerCleaningPipeline.java
    └── test/
        └── java/
            └── example/
                └── dataflow/
                    └── CustomerCleaningPipelineTest.java
```

### 4.1. pom.xml

Use Java 17 and JUnit 5:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>example.dataflow</groupId>
    <artifactId>dataflow-customer-cleaning</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.10.2</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
        </plugins>
    </build>
</project>
```

## 5. Implementing the Pipeline

Create CustomerCleaningPipeline.java:

```java
package example.dataflow;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.regex.Pattern;

public final class CustomerCleaningPipeline {
    private static final Pattern CUSTOMER_ID =
        Pattern.compile("[A-Z0-9][A-Z0-9-]{2,31}");

    // Application-level email shape check, not a complete RFC validator.
    private static final Pattern EMAIL =
        Pattern.compile("[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}");

    private static final Pattern E164_PHONE =
        Pattern.compile("\\+[1-9]\\d{7,14}");

    private CustomerCleaningPipeline() {}

    public record RawCustomer(
        int sourceLine,
        String customerId,
        String fullName,
        String email,
        String phone
    ) {}

    public record NormalizedCustomer(
        int sourceLine,
        String customerId,
        String fullName,
        String email,
        String phone
    ) {}

    public record CleanCustomer(
        int sourceLine,
        String customerId,
        String fullName,
        String email,
        String phone
    ) {}

    public record ValidationError(
        String field,
        String code,
        String message
    ) {}

    public record RejectedRecord(
        RawCustomer raw,
        NormalizedCustomer normalized,
        List<ValidationError> errors
    ) {
        public RejectedRecord {
            errors = List.copyOf(errors);
        }
    }

    public record DuplicateRecord(
        String customerId,
        int firstSourceLine,
        int duplicateSourceLine
    ) {}

    public record Result(
        List<CleanCustomer> accepted,
        List<RejectedRecord> rejected,
        List<DuplicateRecord> duplicates
    ) {
        public Result {
            accepted = List.copyOf(accepted);
            rejected = List.copyOf(rejected);
            duplicates = List.copyOf(duplicates);
        }
    }

    // Stage 1: pure normalization. The input record is never mutated.
    static NormalizedCustomer normalize(RawCustomer raw) {
        Objects.requireNonNull(raw, "raw customer must not be null");

        return new NormalizedCustomer(
            raw.sourceLine(),
            trimToEmpty(raw.customerId()).toUpperCase(Locale.ROOT),
            collapseWhitespace(raw.fullName()),
            trimToEmpty(raw.email()).toLowerCase(Locale.ROOT),
            normalizePhone(raw.phone())
        );
    }

    static String trimToEmpty(String value) {
        return value == null ? "" : value.trim();
    }

    static String collapseWhitespace(String value) {
        return trimToEmpty(value).replaceAll("\\s+", " ");
    }

    static String normalizePhone(String value) {
        return trimToEmpty(value).replaceAll("[\\s().-]", "");
    }

    // Stage 2: return every validation error for this row.
    static List<ValidationError> validate(NormalizedCustomer customer) {
        Objects.requireNonNull(customer, "normalized customer must not be null");
        List<ValidationError> errors = new ArrayList<>();

        if (!CUSTOMER_ID.matcher(customer.customerId()).matches()) {
            errors.add(new ValidationError(
                "customerId",
                "INVALID_CUSTOMER_ID",
                "Customer ID must contain 3 to 32 uppercase letters, digits or hyphens."
            ));
        }

        if (customer.fullName().isBlank()) {
            errors.add(new ValidationError(
                "fullName",
                "REQUIRED",
                "Full name is required."
            ));
        } else if (customer.fullName().length() > 100) {
            errors.add(new ValidationError(
                "fullName",
                "TOO_LONG",
                "Full name must not exceed 100 characters."
            ));
        }

        if (customer.email().length() > 254
            || !EMAIL.matcher(customer.email()).matches()) {
            errors.add(new ValidationError(
                "email",
                "INVALID_EMAIL",
                "Email must have a valid application-level address shape."
            ));
        }

        if (!E164_PHONE.matcher(customer.phone()).matches()) {
            errors.add(new ValidationError(
                "phone",
                "INVALID_PHONE",
                "Phone must be normalized to E.164 format."
            ));
        }

        return List.copyOf(errors);
    }

    // Stage 3: convert only a validated row to the accepted domain type.
    static CleanCustomer toClean(NormalizedCustomer customer) {
        return new CleanCustomer(
            customer.sourceLine(),
            customer.customerId(),
            customer.fullName(),
            customer.email(),
            customer.phone()
        );
    }

    // Stage 4: route, deduplicate and collect the three output streams.
    public static Result clean(List<RawCustomer> source) {
        Objects.requireNonNull(source, "source must not be null");

        Map<String, CleanCustomer> firstByCustomerId = new LinkedHashMap<>();
        List<RejectedRecord> rejected = new ArrayList<>();
        List<DuplicateRecord> duplicates = new ArrayList<>();

        for (RawCustomer raw : source) {
            if (raw == null) {
                throw new IllegalArgumentException(
                    "Source must not emit null records."
                );
            }

            NormalizedCustomer normalized = normalize(raw);
            List<ValidationError> errors = validate(normalized);

            if (!errors.isEmpty()) {
                rejected.add(new RejectedRecord(raw, normalized, errors));
                continue;
            }

            CleanCustomer clean = toClean(normalized);
            CleanCustomer first = firstByCustomerId.putIfAbsent(
                clean.customerId(),
                clean
            );

            if (first != null) {
                duplicates.add(new DuplicateRecord(
                    clean.customerId(),
                    first.sourceLine(),
                    clean.sourceLine()
                ));
            }
        }

        return new Result(
            new ArrayList<>(firstByCustomerId.values()),
            rejected,
            duplicates
        );
    }
}
```

### 5.1. Why Doesn't the Normalizer Mutate the Input Record?

RawCustomer is an immutable record, yet it could still hold references to shared values. Creating a new NormalizedCustomer keeps the boundary between raw and normalized clear, facilitating auditing and testing. If allocation needs to be reduced under heavy workloads, the representation can be re-evaluated after profiling; traceability should not be sacrificed before knowing the actual cost.

### 5.2. Why Does Validation Return a List of Errors?

A record can fail multiple fields simultaneously. Collecting all errors helps the sender fix everything in one pass rather than receiving the first error and resubmitting multiple times. Validation errors are normal business outcomes; exceptions are reserved for infrastructure errors, internal invariant violations, or source input contract breaches.

### 5.3. Why Does Deduplication Run After Validation?

If a record with an invalid email/phone still claimed the customer ID, a valid record on a later line could be marked as a duplicate and lose its chance to be accepted. The pipeline only puts validated records into firstByCustomerId.

### 5.4. Why Use LinkedHashMap?

LinkedHashMap preserves the insertion order of the first customer IDs. This makes output deterministic and supports the first-wins policy. If ordering is not part of the contract, another data structure can be chosen for performance requirements.

## 6. Testing Individual Transformations

Create CustomerCleaningPipelineTest.java:

```java
package example.dataflow;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

import example.dataflow.CustomerCleaningPipeline.CleanCustomer;
import example.dataflow.CustomerCleaningPipeline.DuplicateRecord;
import example.dataflow.CustomerCleaningPipeline.NormalizedCustomer;
import example.dataflow.CustomerCleaningPipeline.RawCustomer;
import example.dataflow.CustomerCleaningPipeline.Result;
import example.dataflow.CustomerCleaningPipeline.ValidationError;

class CustomerCleaningPipelineTest {
    private static RawCustomer validRaw(
        int line,
        String customerId,
        String email
    ) {
        return new RawCustomer(
            line,
            customerId,
            "Nguyen An",
            email,
            "+84 912 345 678"
        );
    }

    @Test
    void normalizeTrimsAndCanonicalizesEveryField() {
        RawCustomer raw = new RawCustomer(
            1,
            " c-001 ",
            "  Nguyen   Van    An ",
            " AN@Example.COM ",
            "+84 (912) 345-678"
        );

        NormalizedCustomer normalized =
            CustomerCleaningPipeline.normalize(raw);

        assertEquals("C-001", normalized.customerId());
        assertEquals("Nguyen Van An", normalized.fullName());
        assertEquals("an@example.com", normalized.email());
        assertEquals("+84912345678", normalized.phone());
        assertEquals(1, normalized.sourceLine());
    }

    @Test
    void normalizeConvertsNullFieldsToEmptyStrings() {
        RawCustomer raw = new RawCustomer(2, null, null, null, null);

        NormalizedCustomer normalized =
            CustomerCleaningPipeline.normalize(raw);

        assertEquals("", normalized.customerId());
        assertEquals("", normalized.fullName());
        assertEquals("", normalized.email());
        assertEquals("", normalized.phone());
    }

    @Test
    void normalizationIsIdempotent() {
        RawCustomer raw = new RawCustomer(
            3,
            " c-003 ",
            " Le   Chi ",
            " CHI@EXAMPLE.COM ",
            "+84 (934)-567-890"
        );

        NormalizedCustomer once = CustomerCleaningPipeline.normalize(raw);
        RawCustomer normalizedAsRaw = new RawCustomer(
            once.sourceLine(),
            once.customerId(),
            once.fullName(),
            once.email(),
            once.phone()
        );
        NormalizedCustomer twice =
            CustomerCleaningPipeline.normalize(normalizedAsRaw);

        assertEquals(once, twice);
    }

    @Test
    void validationAcceptsAValidNormalizedCustomer() {
        NormalizedCustomer normalized = CustomerCleaningPipeline.normalize(
            validRaw(1, "C-001", "an@example.com")
        );

        assertTrue(CustomerCleaningPipeline.validate(normalized).isEmpty());
    }

    @Test
    void validationCollectsAllFieldErrors() {
        NormalizedCustomer invalid = CustomerCleaningPipeline.normalize(
            new RawCustomer(2, "??", "   ", "invalid-email", "123")
        );

        List<ValidationError> errors =
            CustomerCleaningPipeline.validate(invalid);

        Set<String> codes = errors.stream()
            .map(ValidationError::code)
            .collect(Collectors.toSet());

        assertEquals(
            Set.of(
                "INVALID_CUSTOMER_ID",
                "REQUIRED",
                "INVALID_EMAIL",
                "INVALID_PHONE"
            ),
            codes
        );
        assertEquals(4, errors.size());
    }

    @Test
    void conversionPreservesNormalizedValues() {
        NormalizedCustomer normalized = CustomerCleaningPipeline.normalize(
            validRaw(5, "c-005", "five@example.com")
        );

        CleanCustomer clean = CustomerCleaningPipeline.toClean(normalized);

        assertEquals(normalized.sourceLine(), clean.sourceLine());
        assertEquals(normalized.customerId(), clean.customerId());
        assertEquals(normalized.fullName(), clean.fullName());
        assertEquals(normalized.email(), clean.email());
        assertEquals(normalized.phone(), clean.phone());
    }

    @Test
    void pipelineSeparatesAcceptedRejectedAndDuplicateRecords() {
        List<RawCustomer> input = List.of(
            new RawCustomer(
                1,
                " c-001 ",
                " Nguyen   An ",
                " AN@example.com ",
                "+84 (912) 345-678"
            ),
            new RawCustomer(
                2,
                "??",
                " ",
                "invalid-email",
                "123"
            ),
            new RawCustomer(
                3,
                "C-001",
                "Nguyen An Duplicate",
                "another@example.com",
                "+84 911 222 333"
            ),
            new RawCustomer(
                4,
                "c-003",
                " Le Chi ",
                "chi@example.com",
                "+84 934-567-890"
            )
        );

        Result result = CustomerCleaningPipeline.clean(input);

        assertEquals(2, result.accepted().size());
        assertEquals(1, result.rejected().size());
        assertEquals(1, result.duplicates().size());

        assertEquals("C-001", result.accepted().get(0).customerId());
        assertEquals("Nguyen An", result.accepted().get(0).fullName());
        assertEquals("C-003", result.accepted().get(1).customerId());

        DuplicateRecord duplicate = result.duplicates().get(0);
        assertEquals("C-001", duplicate.customerId());
        assertEquals(1, duplicate.firstSourceLine());
        assertEquals(3, duplicate.duplicateSourceLine());

        assertEquals(
            4,
            result.accepted().size()
                + result.rejected().size()
                + result.duplicates().size()
        );
    }

    @Test
    void invalidFirstOccurrenceDoesNotBlockLaterValidRecord() {
        List<RawCustomer> input = List.of(
            new RawCustomer(1, "C-010", " ", "bad", "bad"),
            validRaw(2, "c-010", "ten@example.com")
        );

        Result result = CustomerCleaningPipeline.clean(input);

        assertEquals(1, result.rejected().size());
        assertEquals(1, result.accepted().size());
        assertEquals("C-010", result.accepted().get(0).customerId());
        assertTrue(result.duplicates().isEmpty());
    }

    @Test
    void emptySourceProducesThreeEmptyOutputs() {
        Result result = CustomerCleaningPipeline.clean(List.of());

        assertTrue(result.accepted().isEmpty());
        assertTrue(result.rejected().isEmpty());
        assertTrue(result.duplicates().isEmpty());
    }

    @Test
    void nullSourceRecordViolatesTheSourceContract() {
        List<RawCustomer> input = java.util.Arrays.asList(
            validRaw(1, "C-001", "one@example.com"),
            null
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> CustomerCleaningPipeline.clean(input)
        );
    }

    @Test
    void resultCollectionsAreImmutable() {
        Result result = CustomerCleaningPipeline.clean(
            List.of(validRaw(1, "C-001", "one@example.com"))
        );

        assertThrows(
            UnsupportedOperationException.class,
            () -> result.accepted().clear()
        );
    }
}
```

### 6.1. Test Map by Transformation

| Transformation/behavior | Test | What is verified |
| --- | --- | --- |
| Normalize | normalizeTrimsAndCanonicalizesEveryField | Trimming, whitespace, casing, and phone formatting |
| Null field | normalizeConvertsNullFieldsToEmptyStrings | Null fields are converted to empty representation |
| Idempotence | normalizationIsIdempotent | Second normalization does not alter the result |
| Validate valid | validationAcceptsAValidNormalizedCustomer | Valid record has no errors |
| Validate invalid | validationCollectsAllFieldErrors | Collects all field errors |
| Convert | conversionPreservesNormalizedValues | Mapping to clean model preserves data |
| Branch + dedup | pipelineSeparatesAcceptedRejectedAndDuplicateRecords | Three output streams and first-wins |
| Validation before dedup | invalidFirstOccurrenceDoesNotBlockLaterValidRecord | Invalid record does not claim key |
| Empty source | emptySourceProducesThreeEmptyOutputs | Empty input ends with three empty outputs |
| Source contract | nullSourceRecordViolatesTheSourceContract | Null record is explicitly rejected |
| Output contract | resultCollectionsAreImmutable | Caller cannot modify output collections |

## 7. Running the Project

From the dataflow-customer-cleaning directory, run:

```bash
mvn test
```

Run only the pipeline tests:

```bash
mvn -Dtest=CustomerCleaningPipelineTest test
```

Package the project:

```bash
mvn package
```

The expected result is that Maven compiles Java 17 sources and JUnit reports all tests passing. If Maven is not yet installed in the environment, install a compatible Maven version and configure JDK 17 before running.

## 8. Sample Pipeline Output

With the four input rows from Section 1, the logical output is:

### 8.1. Accepted

| Source line | Customer ID | Full name | Email | Phone |
| ---: | --- | --- | --- | --- |
| 1 | C-001 | Nguyen An | an@example.com | +84912345678 |
| 4 | C-003 | Le Chi | chi@example.com | +84934567890 |

### 8.2. Rejected

The record on line 2 has four errors:

| Field | Error code | Reason |
| --- | --- | --- |
| customerId | INVALID_CUSTOMER_ID | Does not match ID pattern |
| fullName | REQUIRED | Full name is empty after normalization |
| email | INVALID_EMAIL | Not a valid email shape |
| phone | INVALID_PHONE | Not E.164 |

### 8.3. Duplicates

| Customer ID | First source line | Duplicate source line |
| --- | ---: | ---: |
| C-001 | 1 | 3 |

### 8.4. Conservation Check

\[
4 = 2 + 1 + 1
\]

All four records were classified. Line 3 is not treated as a validation error because its fields are valid; it is classified as a duplicate by the normalized key.

## 9. Pipeline Quality Checks

In addition to testing individual methods, verify these end-to-end invariants:

### 9.1. Do Not Mutate Raw Input

Raw records must remain intact for source investigation. The normalizer creates a new object; tests can keep raw records before/after and verify equality is unchanged.

### 9.2. Normalization Is Deterministic

The same raw input must produce the same normalized output. Do not use the machine's default locale for upper/lowercasing; use Locale.ROOT so results do not depend on host locale settings.

### 9.3. Validation Does Not Hide Errors

A record with multiple invalid fields must return all errors. Error ordering can be defined deterministically if consumers need to display errors by field order.

### 9.4. Deduplication Is Deterministic

Given the same source order, the same first valid customer ID is kept. If source order changes, first-wins may pick a different record; this is the declared semantics, not randomness.

### 9.5. Do Not Silently Drop Duplicates

Duplicates are written to a separate output with first/duplicate source lines. Simply discarding duplicate records makes the system lose auditability and prevents knowing how many records were dropped.

### 9.6. Inspect Output Data

For each accepted record:

- Customer ID matches the pattern.
- Full name is non-blank and within the length limit.
- Email is canonicalized.
- Phone conforms to E.164 per the contract.
- No two accepted records share the same customer ID.

## 10. Scaling to a Streaming Pipeline

The current implementation takes List<RawCustomer> and holds accepted/rejected/duplicates in memory for ease of learning and testing. Deduplication needs to remember seen IDs, so memory grows with the number of unique customer IDs.

When moving to large streams or continuous execution:

1. Source reads records in batches or by demand.
2. Normalize and validate item by item.
3. Rejected sink writes errors in batches.
4. Deduplication uses a keyed state store or a database with a unique key.
5. Accepted sink writes via transactions/batches.
6. Checkpoint deduplication state together with source offsets at consistent cuts.
7. Backpressure limits the number of in-flight records and bytes.

### 10.1. Stateful Deduplication

A production state store can store:

| Key | Value |
| --- | --- |
| normalized customer ID | First source position / accepted record ID |

If the state has a TTL, you must define how long a customer ID is considered a duplicate. A short TTL can allow duplicates to reappear after state expires; a long TTL increases storage.

### 10.2. Exactly-Once and Sink

Checkpointing dedup state does not by itself guarantee the database sink writes only once. Depending on the boundary, you need transactions, unique constraints, idempotency keys, or an outbox. If a process crashes after sink commit but before checkpoint completion, records may be replayed.

### 10.3. Backpressure

If the rejected sink is slow, the pipeline should not keep accumulating rejected records unboundedly in a list. Use bounded buffers, batch writes, and a policy when the sink fails. Accepted and rejected sinks can have different capacities.

### 10.4. Schema Evolution

When adding new fields such as country or changing phone policy, version the contract and update normalization/validation tests. Keep the raw payload or source reference so cleaning decisions remain auditable.

## 11. Mistakes to Avoid

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Merging normalize and validate into one large function | Hard to test and pinpoint errors | Separate stages with distinct contracts |
| Mutating raw records directly | Loses original data for auditing | Create a new normalized model |
| Using default locale | Output differs across environments | Use Locale.ROOT |
| Using overly broad regex and calling it complete validation | Accepts invalid data | Document contract and validator limits |
| Returning only the first error | Sender must fix across multiple round-trips | Collect all field errors |
| Deduplicating before validation | Invalid records claim keys | Validate before deduplicating |
| Deduplicating by email while documenting customer ID | Result contradicts contract | Choose one business key and test explicitly |
| Using HashMap when output order is a contract | Order is not guaranteed | Use LinkedHashMap or explicit sorting |
| Dropping duplicate records without logging/recording | Loses audit trail | Produce a duplicate output |
| Keeping the whole stream in memory | OOM as data grows | Streaming and external state store |
| Unclear dedup TTL | Duplicates reappear | Define retention/dedup window |
| Not checking conservation | Records dropped while tests still pass | Reconcile accepted + rejected + duplicates |
| Using simple split to parse CSV | Corrupts data with commas/quotes | Use a standards-compliant CSV parser |
| Treating validation errors as infrastructure errors | Unnecessary retries | Separate row rejection from pipeline failure |

## 12. Extension Exercises

### Exercise 1: Add a Country Field

Add countryCode to the raw and clean models.

1. Should normalization trim or uppercase it?
2. What length and code table should validation enforce?
3. Which existing tests need to be updated?

### Exercise 2: Change the Dedup Key

Business rules require emails to also be unique.

1. Can a single map be used?
2. How should a record violating both customer ID and email be reported?
3. How should priority and first-wins semantics be defined?

### Exercise 3: Quarantine Sink

Rejected records need to be written to a separate file.

1. Should raw or normalized records be saved?
2. What metadata is needed to replay after fixing the data?
3. How do you avoid writing the same reject multiple times when the pipeline retries?

### Exercise 4: Move to Streaming

The source emits one million records and the sink only processes 5,000 records/second.

1. Why can the current List implementation consume large memory?
2. How should batches and in-flight limits be bounded?
3. Where should dedup state be stored?

### Exercise 5: Property Testing

Design properties for the normalizer and pipeline:

1. What does normalization idempotence mean?
2. What does the conservation property check?
3. How do you generate reproducible inputs containing duplicates and invalid records?

### Reference Answers

- **Exercise 1:** Typically trim and uppercase the country code per ISO alpha-2 if business rules choose that standard. Validation checks for exactly two letters and membership in a versioned catalog. Update RawCustomer, NormalizedCustomer, CleanCustomer, normalize, validate, fixtures, and round-trip tests.
- **Exercise 2:** Two indexes or a state store with unique constraints on both keys can be used. When a record violates multiple keys, return a list of duplicate reasons rather than just one. Transaction/priority rules must be defined so results do not depend on arbitrary check order.
- **Exercise 3:** Store the raw payload for investigation and the normalized representation to understand validation results; include source position, error codes, schema version, ingestion time, and correlation ID. Use an event ID or unique source position for idempotency on retry.
- **Exercise 4:** Lists hold input and outputs simultaneously, and the dedup map grows with unique IDs. Use bounded batches, demand/concurrency limits, and a checkpointed state store. Low sink throughput must propagate backpressure to the source.
- **Exercise 5:** Idempotent means normalize(normalize(x)) yields the same normalized result. Conservation checks that each input is classified exactly once. Use a fixed seed or fixtures with explicit sourceLine/IDs to reproduce failures.

## 13. Project Completion Criteria

- [ ] The project compiles with Java 17.
- [ ] Data contracts exist for raw, normalized, clean, and rejected records.
- [ ] The normalizer does not mutate raw input and has dedicated tests.
- [ ] Validation returns all errors for a record and has dedicated tests.
- [ ] Conversion to the clean model has dedicated tests.
- [ ] The pipeline separates accepted, rejected, and duplicate records.
- [ ] Deduplication keeps the first valid record by source order.
- [ ] Invalid records do not claim a dedup key.
- [ ] An empty source produces three empty outputs.
- [ ] A null source record makes the pipeline fail fast per contract.
- [ ] Output collections cannot be unintentionally modified by callers.
- [ ] The conservation equation holds on integration fixtures.
- [ ] Instructions for running mvn test are included.
- [ ] Memory limits of the List/in-memory version and streaming extension directions are documented.

## Summary

This project built a dataflow pipeline whose transformations can each be tested individually: normalize, validate, route, convert, and deduplicate. Each stage has a clear input/output contract; validation errors are separated from pipeline failures; accepted/rejected branches are explicitly modeled; and deduplication retains the first valid record by source order. Unit tests verify individual transformations, while integration tests verify output groups, first-wins, and the conservation equation. The List/in-memory implementation suits learning and moderate bounded batches; moving to large streams requires bounded processing, external keyed state, consistent checkpoints, idempotent sinks, and backpressure. Keep raw records along with source positions so every cleaning decision remains traceable and reproducible.
