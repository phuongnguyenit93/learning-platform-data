# Structuring Examples and Tests for Records, Pattern Matching, and Streams

> **Chapter:** Java 16 Overview  
> **Scope:** Build a small project-structured example using features finalized in Java 16 and verify its public contracts with JUnit. The examples require no preview or incubator APIs and can be compiled for Java 16 using a currently supported LTS JDK.

## Learning Objectives

After completing this lesson, you will be able to:

1. Separate production code and test code using standard Java project structure.
2. Write records with input validation, value semantics, and defensive copying for mutable components.
3. Test pattern matching for `instanceof`, including `null` and unrelated types.
4. Test Stream pipelines for results, order, empty inputs, and the unmodifiability of `toList()`.
5. Use `mapMulti()` to emit zero to many elements and verify that behavior.
6. Configure a build to validate finalized Java 16 features accurately.

## 1. Principles for Structuring Examples and Tests

A solid hands-on example should have:

- **Small, single-responsibility units:** each record models one data type; each class handles one focused group of behaviors.
- **Clear contracts:** define valid inputs, expected outputs, error cases, and collection mutability.
- **Public-behavior tests:** verify constructors, accessors, return values, and documented exceptions without coupling to internal implementation details.
- **Intentional test data:** cover valid inputs, boundary values, empty inputs, `null` where allowed by the API, and mismatched types.
- **Reproducible outcomes:** tests do not depend on system clock, locale, unspecified iteration order, network, or shared mutable state.

In Java 16, `record`, pattern matching for `instanceof`, `Stream.toList()`, and `Stream.mapMulti()` are all finalized features/APIs. You do not need `--enable-preview` to compile or test them.

## 2. Sample Project Structure

We will build an example managing order lines in purchase orders. Maven layout:

```text
java16-testing-lab/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── vn/example/orders/
    │           ├── OrderLine.java
    │           ├── OrderBatch.java
    │           ├── OrderFormatter.java
    │           └── OrderQueries.java
    └── test/
        └── java/
            └── vn/example/orders/
                ├── OrderLineTest.java
                ├── OrderBatchTest.java
                ├── OrderFormatterTest.java
                └── OrderQueriesTest.java
```

`src/main/java` holds application code; `src/test/java` holds tests in the same package to verify public APIs. Naming test classes with the `Test` suffix allows Maven Surefire to discover them by default convention. Do not place tests or mock data inside `src/main/java`.

### Relationship Diagram

```mermaid
flowchart TD
    A["OrderLine record"] --> B["OrderBatch record"]
    A --> C["OrderFormatter"]
    A --> D["OrderQueries"]
    B --> D
    E["OrderLineTest"] --> A
    F["OrderBatchTest"] --> B
    G["OrderFormatterTest"] --> C
    H["OrderQueriesTest"] --> D
```

## 3. Creating a Record with Clear Data Contracts

Create `OrderLine.java`:

```java
package vn.example.orders;

import java.math.BigDecimal;
import java.util.Objects;

public record OrderLine(String sku, int quantity, BigDecimal unitPrice) {
    public OrderLine {
        sku = Objects.requireNonNull(sku, "sku").strip();
        unitPrice = Objects.requireNonNull(unitPrice, "unitPrice");

        if (sku.isEmpty()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must not be negative");
        }
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must not be negative");
        }
    }

    public BigDecimal subtotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}
```

This record has three components. The compact constructor validates and normalizes inputs; the compiler generates the canonical constructor, accessors, `equals()`, `hashCode()`, and `toString()`.

Design choices in this example:

- Normalize `sku` with `strip()` so leading/trailing whitespace is removed.
- Reject `null` for `sku` or `unitPrice` with a clear `NullPointerException` message.
- Reject blank SKU, negative quantity, and negative unit price with `IllegalArgumentException`.
- Allow zero quantity in the model; query logic decides whether zero-quantity lines are kept in results.
- Use `BigDecimal` for money instead of `double`.

### Testing Invariants and Value Semantics

Create `OrderLineTest.java`:

```java
package vn.example.orders;

import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class OrderLineTest {
    @Test
    void normalizesSkuAndCalculatesSubtotal() {
        var line = new OrderLine("  BOOK-01  ", 2, new BigDecimal("19.50"));

        assertEquals("BOOK-01", line.sku());
        assertEquals(2, line.quantity());
        assertEquals(new BigDecimal("39.00"), line.subtotal());
    }

    @Test
    void rejectsInvalidValues() {
        assertAll(
                () -> assertThrows(
                        IllegalArgumentException.class,
                        () -> new OrderLine("  ", 1, BigDecimal.ONE)),
                () -> assertThrows(
                        IllegalArgumentException.class,
                        () -> new OrderLine("BOOK", -1, BigDecimal.ONE)),
                () -> assertThrows(
                        IllegalArgumentException.class,
                        () -> new OrderLine("BOOK", 1, new BigDecimal("-0.01"))),
                () -> assertThrows(
                        NullPointerException.class,
                        () -> new OrderLine(null, 1, BigDecimal.ONE))
        );
    }

    @Test
    void recordsCompareTheirComponentsByValue() {
        var first = new OrderLine("BOOK", 2, new BigDecimal("10.00"));
        var sameValue = new OrderLine("BOOK", 2, new BigDecimal("10.00"));
        var differentQuantity = new OrderLine("BOOK", 3, new BigDecimal("10.00"));

        assertEquals(first, sameValue);
        assertEquals(first.hashCode(), sameValue.hashCode());
        assertNotEquals(first, differentQuantity);
    }
}
```

The tests focus on the contract: normalized SKU, subtotal calculation, rejected inputs, and component-wise equality. Note that `BigDecimal.equals()` considers scale (`10.0` differs from `10.00`); if business logic treats them as numerically equal, normalize scale or compare with `compareTo()` per domain rules.

## 4. Testing Defensive Copying in Records Containing Collections

Records do not automatically provide deep immutability. If a component points to a mutable `List`, callers could still alter its contents through an external reference.

Create `OrderBatch.java`:

```java
package vn.example.orders;

import java.util.List;
import java.util.Objects;

public record OrderBatch(String id, List<OrderLine> lines) {
    public OrderBatch {
        id = Objects.requireNonNull(id, "id").strip();
        if (id.isEmpty()) {
            throw new IllegalArgumentException("id must not be blank");
        }
        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
    }
}
```

`List.copyOf()` creates an unmodifiable list and rejects `null` elements. It serves as a defensive copy for the list structure; if the elements themselves were mutable, element immutability would still require attention. In this example, `OrderLine` contains only `String`, `int`, and `BigDecimal`, fitting immutable data goals.

Create `OrderBatchTest.java`:

```java
package vn.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderBatchTest {
    @Test
    void copiesInputListAndExposesUnmodifiableContents() {
        var line = new OrderLine("BOOK", 1, new BigDecimal("5.00"));
        var source = new ArrayList<>(List.of(line));

        var batch = new OrderBatch(" B-01 ", source);
        source.clear();

        assertEquals("B-01", batch.id());
        assertEquals(List.of(line), batch.lines());
        assertThrows(
                UnsupportedOperationException.class,
                () -> batch.lines().add(line));
    }
}
```

This test proves two important guarantees: mutating the source list does not alter the constructed record, and callers cannot add elements to the returned list. Do not assert against concrete internal implementation classes such as `ImmutableCollections`, as that detail is not part of the API contract.

## 5. Using Pattern Matching for `instanceof` and Testing Every Branch

Create `OrderFormatter.java`:

```java
package vn.example.orders;

public final class OrderFormatter {
    private OrderFormatter() {}

    public static String describe(Object value) {
        if (value instanceof OrderLine line) {
            return line.sku() + " x " + line.quantity();
        }
        return "Unknown value";
    }
}
```

The `OrderLine line` pattern combines the type check with binding `line`. The variable is in scope only where control flow guarantees the check succeeded (*flow scoping*). When `value` is `null`, `instanceof` returns `false`; when it is another type, the record branch is likewise skipped.

Create `OrderFormatterTest.java`:

```java
package vn.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class OrderFormatterTest {
    @Test
    void formatsAnOrderLine() {
        var line = new OrderLine("BOOK", 2, new BigDecimal("8.50"));

        assertEquals("BOOK x 2", OrderFormatter.describe(line));
    }

    @Test
    void handlesAnUnrelatedType() {
        assertEquals("Unknown value", OrderFormatter.describe("BOOK"));
    }

    @Test
    void handlesNull() {
        assertEquals("Unknown value", OrderFormatter.describe(null));
    }
}
```

These three tests cover the matching type, an unrelated type, and `null`. You do not need to test pattern variables via reflection or inspect bytecode layout; what matters is upholding the method's contract.

## 6. Structuring Stream Pipelines for Testability

Create `OrderQueries.java`:

```java
package vn.example.orders;

import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

public final class OrderQueries {
    private OrderQueries() {}

    public static List<OrderLine> positiveLines(List<?> values) {
        Objects.requireNonNull(values, "values");

        return values.stream()
                .<OrderLine>mapMulti((value, downstream) -> {
                    if (value instanceof OrderLine line && line.quantity() > 0) {
                        downstream.accept(line);
                    }
                })
                .toList();
    }

    public static List<OrderLine> flatten(List<OrderBatch> batches) {
        Objects.requireNonNull(batches, "batches");

        return batches.stream()
                .<OrderLine>mapMulti((batch, downstream) ->
                        batch.lines().forEach(downstream::accept))
                .toList();
    }

    public static BigDecimal total(List<OrderLine> lines) {
        Objects.requireNonNull(lines, "lines");

        return lines.stream()
                .map(OrderLine::subtotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

The three methods demonstrate three distinct purposes:

- `positiveLines`: checks types with pattern matching and emits only order lines with positive quantities. Each input yields zero or one output.
- `flatten`: each batch can hold zero or more order lines; `mapMulti()` emits each line into the resulting stream.
- `total`: maps each line to its subtotal and sums them with `reduce`.

`mapMulti()` fits well when a callback emits zero, one, or many elements directly via `downstream.accept()`. `flatMap()` fits well when logic naturally returns a child `Stream`. Never assume `mapMulti()` is always faster; choose the clearer expression first, and optimize only after measuring on real data.

`Stream.toList()` returns an unmodifiable list. Because streams backed by `List` are ordered streams, the result preserves the encounter order of emitted elements. Do not depend on that order if the source or pipeline switches to an unordered source.

## 7. Testing Streams: Results, Order, Empty Cases, and Unmodifiability

Create `OrderQueriesTest.java`:

```java
package vn.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderQueriesTest {
    @Test
    void keepsOnlyPositiveOrderLinesInEncounterOrder() {
        var first = new OrderLine("BOOK", 2, new BigDecimal("10.00"));
        var zero = new OrderLine("PEN", 0, new BigDecimal("1.00"));
        var second = new OrderLine("BAG", 3, new BigDecimal("5.00"));
        List<?> input = Arrays.asList(first, "not an order line", zero, null, second);

        var result = OrderQueries.positiveLines(input);

        assertEquals(List.of(first, second), result);
        assertThrows(
                UnsupportedOperationException.class,
                () -> result.add(zero));
    }

    @Test
    void flattenEmitsZeroOrManyLinesAndKeepsBatchOrder() {
        var first = new OrderLine("BOOK", 1, new BigDecimal("10.00"));
        var second = new OrderLine("BAG", 2, new BigDecimal("5.00"));
        var batches = List.of(
                new OrderBatch("A", List.of(first, second)),
                new OrderBatch("EMPTY", List.of()),
                new OrderBatch("B", List.of(first))
        );

        assertEquals(
                List.of(first, second, first),
                OrderQueries.flatten(batches));
    }

    @Test
    void totalSumsSubtotals() {
        var lines = List.of(
                new OrderLine("BOOK", 2, new BigDecimal("10.00")),
                new OrderLine("BAG", 1, new BigDecimal("5.50"))
        );

        assertEquals(new BigDecimal("25.50"), OrderQueries.total(lines));
    }

    @Test
    void emptyStreamProducesEmptyListAndZeroTotal() {
        assertEquals(List.of(), OrderQueries.positiveLines(List.of()));
        assertEquals(List.of(), OrderQueries.flatten(List.of()));
        assertEquals(BigDecimal.ZERO, OrderQueries.total(List.of()));
    }
}
```

What these tests verify:

1. Heterogeneous input is filtered properly; unrelated types and `null` produce no output.
2. Zero-quantity lines are excluded per the query's business rule.
3. Element ordering is preserved for an ordered `List` source.
4. `flatten()` handles empty batches and multi-line batches.
5. `toList()` prevents mutating the returned list.
6. Empty streams produce an empty list and a `BigDecimal.ZERO` total.

Do not write tests asserting how many times a lambda was invoked or how the JVM optimizes streams. Those details may change; tests should verify outputs and published contracts.

## 8. Configuring Maven to Compile for Java 16

Sample `pom.xml` using compiler release 16 and JUnit Jupiter 5:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>java16-testing-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>16</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.13.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.3</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Dependency and plugin versions in this example are reproducible reference points; when starting a new project, check for currently maintained versions and JDK requirements and record them in your team's dependency management. JUnit Jupiter 5 is suitable if tests must run on Java 16; when adopting a newer major version of a test framework, verify its minimum required JDK.

The JDK running Maven can be a newer LTS JDK. `maven.compiler.release` sets the language/API/bytecode baseline for source code. If tests must run on a different runtime, configure a separate test toolchain and run tests on that runtime; do not infer the test runtime from `maven.compiler.release` alone.

## 9. Running Tests and Reading Results

From the directory containing `pom.xml`, check the JDK and run:

```bash
java --version
mvn -version
mvn clean test
```

Run a single test class:

```bash
mvn -Dtest=OrderLineTest test
mvn -Dtest=OrderQueriesTest test
```

Run the full verification lifecycle before packaging:

```bash
mvn clean verify
```

When a build completes, Maven reports test run counts, assertion errors, failures, and skipped tests. Do not check only the exit code; inspect reports in `target/surefire-reports` to see which tests failed and which assertions did not hold.

To confirm application class files were compiled for Java 16, run `javap -verbose` on a class in `target/classes` and check for `major version: 60`. To verify which runtime actually executed the tests, check Maven's JVM via `mvn -version` and diagnostics/logs inside the test process.

## 10. Designing Good Tests for Each Feature

| Feature | What to Test | What to Avoid Testing |
| --- | --- | --- |
| Record | Constructor validation, data normalization, accessors, component-wise equality/hashCode, defensive copies for collections | Internal collection implementation class names, bytecode field ordering |
| Pattern matching `instanceof` | Matching type, non-matching type, `null`, results when the pattern variable is used after the check | How the compiler allocates local variables in bytecode |
| `Stream.toList()` | Contents, encounter order on ordered sources, list unmodifiability | Concrete list implementation class, assuming it is `ArrayList` |
| `Stream.mapMulti()` | Emitting 0/1/many elements, order, empty groups, filtering predicates | Number of internal callback invocations or absolute performance assumptions |
| Stream reduction | Sum/aggregate value, empty input, correct operators and numeric types | Comparing monetary `double` values with `==` |

### Test Data to Cover

- **Normal values:** a valid order line, a batch with multiple lines.
- **Boundary values:** whitespace-only strings, zero quantity, zero total.
- **Invalid inputs:** `null` in required fields, negative quantity, negative price.
- **Empty inputs:** empty list, empty batch.
- **Mixed inputs:** matching types, mismatched types, and `null` when an API accepts heterogeneous lists.
- **Unmodifiability:** attempting mutations on lists returned by `toList()` or `List.copyOf()`.

You do not need tests for every combinatorial input permutation. Choose representative cases for each business rule and control branch while keeping tests concise so failures pinpoint causes immediately.

## 11. Common Mistakes When Writing Examples and Tests

| Mistake | Why It Is Problematic | Better Practice |
| --- | --- | --- |
| Putting a mutable `List` in a `record` without copying | Callers can mutate internal record state externally | Use `List.copyOf()` when the contract requires an unmodifiable collection |
| Testing a `record` only with `toString()` | Misses validation, equality, and immutability | Test constructor, accessors, equality, and defensive copies |
| Omitting `null` tests for `instanceof` | Misses real-world branch: `null instanceof Type` is `false` | Add explicit tests for `null` and mismatched types |
| Calling `add()` on `Stream.toList()` and treating the failure as a JDK bug | The returned list is guaranteed unmodifiable | Create `new ArrayList<>(result)` if business logic requires updates |
| Using side effects to collect Stream results | Hard to control and breaks under parallel execution | Use collectors or `mapMulti`/`map`/`filter` to return results cleanly |
| Writing order-dependent tests on unordered sources | Output order is not guaranteed | Use an ordered source or compare as a set/bag when order is irrelevant |
| Using `double` for money | Floating-point precision error destabilizes tests | Use `BigDecimal` with explicit scale and rounding rules |
| Running tests on an unexpected JDK unknowingly | Can hide or introduce compatibility failures | Print compiler/runtime versions and configure toolchains explicitly |
| Enabling preview for `record` / `instanceof` patterns | Both features were finalized in Java 16 | Use `--release 16` without preview flags |

## 12. Recommended Practice Workflow

```mermaid
flowchart TD
    A["Create project and packages"] --> B["Write record + validation"]
    B --> C["Write invariant and value-equality tests"]
    C --> D["Write formatter using instanceof pattern"]
    D --> E["Test matching type, mismatch, null"]
    E --> F["Write Stream queries"]
    F --> G["Test results, order, empty, immutability"]
    G --> H["Configure Maven release 16"]
    H --> I["Run mvn clean verify"]
    I --> J["Inspect reports and class major 60"]
```

Working layer by layer isolates defects quickly: data issues live in records, branching issues in formatters, transformation/aggregation issues in queries, and environment issues in build/runtime configuration.

## 13. Self-Practice Exercises

### Exercise 1 — Extend Record Validation Tests

Add a `discountRate` component of type `BigDecimal` to a new record. Define its valid range, implement a compact constructor, and write tests for boundary values. If the record holds a collection, test defensive copying.

### Exercise 2 — Expand Pattern Matching

Write `describe(Object value)` supporting `OrderLine`, `OrderBatch`, `String`, and unknown types. Write one test per branch plus a `null` case. Do not use manual casts after `instanceof`.

### Exercise 3 — Compare `mapMulti()` and `flatMap()`

Write two methods that flatten a list of batches into a list of order lines, one using `mapMulti()` and one using `flatMap()`. Write tests verifying both return identical results for empty batches, single-element batches, and multi-element batches. Do not claim either is faster without benchmarking.

### Exercise 4 — Test Result List Mutability

Create a stream returning a result list via `toList()`. Verify contents, order, and the exception thrown when adding or removing elements. Then build an `ArrayList` from the result and verify the mutable copy.

### Exercise 5 — Integrate into the Build

Place your classes and tests into a Maven project. Using a supported LTS JDK, set `maven.compiler.release` to 16, run `mvn clean verify`, and confirm major version 60. Record both the JDK running Maven and the test runtime JDK.

## Official Documentation

- [JEP 395 — Records](https://openjdk.org/jeps/395) — records became a finalized language feature in Java 16.
- [JEP 394 — Pattern Matching for instanceof](https://openjdk.org/jeps/394) — pattern matching for `instanceof` became finalized in Java 16.
- [Java SE 16 — Stream API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html) — contracts for `mapMulti()` and `toList()`.
- [Java SE 16 — Record Classes](https://docs.oracle.com/javase/specs/jls/se16/html/jls-8.html) — language rules for records.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — JUnit Jupiter, assertions, and test lifecycle.
- [Maven Compiler Plugin — Setting the `--release` of the Java Compiler](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html) — configuring Java release in Maven.
- [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/) — test discovery and execution in Maven.

**Rule of thumb:** Organize examples by responsibility, test public contracts, and cover valid, invalid, empty, and mutability boundaries. Use records to model value data, pattern matching for safe type handling, and Streams for clear transformation pipelines. Keep build configuration at a Java 16 baseline when required, while developing and testing on a currently supported JDK.
