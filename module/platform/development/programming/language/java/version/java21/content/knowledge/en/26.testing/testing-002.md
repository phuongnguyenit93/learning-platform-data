# Testing Record Patterns with Nested, Generic, and Null Data

Record patterns in Java 21 allow checking a record type and deconstructing its components directly within an `instanceof` expression or a `switch` branch. When data contains multiple nested records or generic records, a pattern can validate the structure at each level and bind components to appropriately typed variables. Testing must verify full matches, type mismatches at nested levels, `null` values, and fallback behavior.

Within the scope of `JAVA_VERSION_JAVA21` (Java 21), Record Patterns have been a finalized feature since JEP 440, and Pattern Matching for `switch` has been finalized since JEP 441. The examples below use standard Java 21 syntax without preview features enabled. This lesson uses JUnit Jupiter to illustrate assertion organization; the testing principles still apply if your project uses another framework.

## Data Model Used in Tests

Suppose an API returns a generic envelope containing a payload. The payload can be a customer record, a page record, or another type:

```java
import java.util.List;

record Customer(String id, String name) {}

record Envelope<T>(T data, String requestId) {}

record Page<T>(List<T> items, int total) {}

record CustomerSummary(String id, String name, String requestId) {}
```

`Envelope<T>` and `Page<T>` are generic records. `Envelope<Customer>` contains a nested record; `Envelope<Integer>` has the same outer structure but a different payload type. This model allows testing patterns across the outer record, generic components, and nested records.

## Writing Logic to Test Using Record Patterns

The following method classifies an object. It handles an envelope containing a customer specifically, then handles all remaining envelopes:

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "null-input";
        case Envelope<?>(Customer(var id, var name), var requestId) ->
                "customer:" + id + ":" + name + ":" + requestId;
        case Envelope<?>(var data, var requestId) ->
                data == null ? "empty-payload:" + requestId : "other-payload:" + requestId;
        default -> "unsupported";
    };
}
```

The first branch checks two levels: the value must be an `Envelope<?>`, and the `data` component must be a `Customer`. The components of `Customer` are bound to `id` and `name`; `requestId` is extracted from the outer envelope.

The second branch handles all other envelopes, including envelopes with `data == null`, because a `var` pattern accepts null values. The `default` branch handles objects that are not envelopes. `case null` must appear separately because `default` does not match null.

Specific patterns must precede general patterns. Placing `case Envelope<?>(var data, var requestId)` first would cover every envelope, making the customer branch unreachable due to dominance.

## Testing Nested Record Patterns with instanceof

A record pattern in `instanceof` is suitable when you only need to check whether an object has the expected structure and extract components on the spot:

```java
import java.util.Optional;

static Optional<CustomerSummary> customerSummary(Object value) {
    if (value instanceof Envelope<?> (
            Customer(var id, var name),
            var requestId)) {
        return Optional.of(new CustomerSummary(id, name, requestId));
    }

    return Optional.empty();
}
```

If the outer object is not an `Envelope`, the payload is not a `Customer`, or the payload is null, the pattern does not match and the method returns `Optional.empty()`. No manual casting or repeated accessor calls are needed after checking the structure.

Tests can verify both matching and non-matching cases:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class NestedRecordPatternTest {
    @Test
    void deconstructsNestedCustomer() {
        Object input = new Envelope<>(
                new Customer("C-42", "An"), "REQ-7");

        assertEquals(
                Optional.of(new CustomerSummary("C-42", "An", "REQ-7")),
                customerSummary(input));
    }

    @Test
    void rejectsDifferentNestedType() {
        Object input = new Envelope<>(123, "REQ-8");

        assertEquals(Optional.empty(), customerSummary(input));
    }

    @Test
    void rejectsNullNestedRecord() {
        Object input = new Envelope<Customer>(null, "REQ-9");

        assertEquals(Optional.empty(), customerSummary(input));
    }
}
```

These tests confirm the pattern does not just check the outer type. `Envelope<Integer>` is still a valid envelope, but it does not match the nested `Customer(...)`. Likewise, a null nested record does not match the inner record pattern.

## Testing Generic Records with Wildcards

When the selector has a general type like `Object`, you cannot assume the runtime retains the generic record's type argument. Java uses type erasure; a pattern should check a type that can be safely tested at runtime, such as `Page<?>`, and then use patterns on components to verify concrete types if needed.

```java
static String pageSummary(Object value) {
    return switch (value) {
        case null -> "null-page";
        case Page<?> (var items, var total) -> items.size() + "/" + total;
        default -> "not-a-page";
    };
}
```

`Page<?>` represents a `Page` with an unknown element type. The `items` component has type `List<?>`, so you can call `size()`, but you cannot read elements as `String` or `Integer` without checking their respective types.

Tests can exercise the same pattern with multiple type arguments:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class GenericRecordPatternTest {
    @Test
    void matchesPageOfStrings() {
        Object input = new Page<>(List.of("a", "b"), 2);

        assertEquals("2/2", pageSummary(input));
    }

    @Test
    void matchesPageOfIntegers() {
        Object input = new Page<>(List.of(10, 20, 30), 3);

        assertEquals("3/3", pageSummary(input));
    }

    @Test
    void rejectsNonPageObject() {
        assertEquals("not-a-page", pageSummary("not a page"));
    }
}
```

Do not write a `Page<String>` pattern when the selector is `Object` expecting the JVM to verify the `String` type argument: generic type arguments are erased at runtime, and parameterized types like `Page<String>` are not reifiable. Use `Page<?>` to check the outer record, then check individual elements or components for concrete types when required.

If a method already has the static type `Page<T>`, take advantage of compile-time type information and let the compiler infer component types during deconstruction. Avoid raw types because they lose type safety and can generate unchecked warnings.

## Testing Null in the Selector and Nested Components

There are two null cases to distinguish:

1. **The selector is null:** there is no record to deconstruct. In a pattern switch, `case null` is required to handle it explicitly; `default` does not match null.
2. **A component inside the record is null:** the outer record exists, but a nested record pattern does not match a null component. A general branch can match that envelope and inspect the component using `var` or an appropriate condition.

Test example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class NullRecordPatternTest {
    @Test
    void handlesNullSelectorExplicitly() {
        assertEquals("null-input", describe(null));
    }

    @Test
    void fallsBackWhenNestedRecordIsNull() {
        Object input = new Envelope<Customer>(null, "REQ-10");

        assertEquals("empty-payload:REQ-10", describe(input));
    }

    @Test
    void defaultDoesNotHandleNull() {
        assertThrows(NullPointerException.class,
                () -> describeWithoutNullCase(null));
    }
}
```

`describeWithoutNullCase()` demonstrates a switch that has `default` but no `case null`:

```java
static String describeWithoutNullCase(Object value) {
    return switch (value) {
        case Envelope<?> (var data, var requestId) -> "envelope";
        default -> "other";
    };
}
```

When the selector is null, the switch throws `NullPointerException`. If null is a valid input, add `case null`; if null violates the contract, validate at the API boundary and test the error according to that contract.

## Testing Nested Mismatches and Pattern Ordering

A nested record pattern can fail at any level: wrong outer type, wrong component record type, or a further nested component that does not match. Tests should confirm that fallback branches receive those cases as expected.

```java
@Test
void fallsBackForWrongPayloadType() {
    Object input = new Envelope<>(42, "REQ-11");

    assertEquals("other-payload:REQ-11", describe(input));
}

@Test
void fallsBackForUnrelatedOuterType() {
    assertEquals("unsupported", describe(List.of("x")));
}
```

When refactoring branch ordering, keep narrower patterns before broader patterns. The compiler detects many dominated/unreachable cases, but tests still need to confirm the business intent of fallbacks, especially when adding a new payload type.

## Testing Components with Null Values

A `var` pattern can bind a null component. Therefore, do not assume a general record pattern eliminates null in every component:

```java
static String describeCustomer(Object value) {
    return switch (value) {
        case null -> "null-envelope";
        case Envelope<?> (Customer(var id, var name), var requestId)
                when name != null -> "customer:" + name;
        case Envelope<?> (Customer(var id, var name), var requestId) ->
                "customer-with-null-name:" + id;
        case Envelope<?> (var data, var requestId) -> "other:" + requestId;
        default -> "unsupported";
    };
}
```

Here, `Customer` exists, but `name` may be null. The `when name != null` guard separates valid cases according to business rules. The next branch still matches a customer with a null name and handles it explicitly. Without the guard or a check branch, string concatenation could produce the text `null`, or business logic could accept invalid data.

Tests must cover both states:

```java
@Test
void handlesNullRecordComponent() {
    Object input = new Envelope<>(new Customer("C-50", null), "REQ-12");

    assertEquals("customer-with-null-name:C-50", describeCustomer(input));
}
```

## Complete Test Suite with JUnit Jupiter

A test class can group the fixture records and handler methods so the example can run standalone. The example below demonstrates the helpers used in the preceding sections:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class RecordPatternTest {
    record Customer(String id, String name) {}
    record Envelope<T>(T data, String requestId) {}
    record Page<T>(List<T> items, int total) {}
    record CustomerSummary(String id, String name, String requestId) {}

    static String describe(Object value) {
        return switch (value) {
            case null -> "null-input";
            case Envelope<?> (Customer(var id, var name), var requestId) ->
                    "customer:" + id + ":" + name + ":" + requestId;
            case Envelope<?> (var data, var requestId) ->
                    data == null ? "empty-payload:" + requestId
                            : "other-payload:" + requestId;
            default -> "unsupported";
        };
    }

    static String pageSummary(Object value) {
        return switch (value) {
            case null -> "null-page";
            case Page<?> (var items, var total) -> items.size() + "/" + total;
            default -> "not-a-page";
        };
    }

    static Optional<CustomerSummary> customerSummary(Object value) {
        if (value instanceof Envelope<?> (
                Customer(var id, var name), var requestId)) {
            return Optional.of(new CustomerSummary(id, name, requestId));
        }
        return Optional.empty();
    }

    static String describeWithoutNullCase(Object value) {
        return switch (value) {
            case Envelope<?> (var data, var requestId) -> "envelope";
            default -> "other";
        };
    }

    static String describeCustomer(Object value) {
        return switch (value) {
            case null -> "null-envelope";
            case Envelope<?> (Customer(var id, var name), var requestId)
                    when name != null -> "customer:" + name;
            case Envelope<?> (Customer(var id, var name), var requestId) ->
                    "customer-with-null-name:" + id;
            case Envelope<?> (var data, var requestId) -> "other:" + requestId;
            default -> "unsupported";
        };
    }

    @Test
    void nestedRecordIsDeconstructed() {
        Object input = new Envelope<>(new Customer("C-1", "An"), "R-1");
        assertEquals("customer:C-1:An:R-1", describe(input));
    }

    @Test
    void genericEnvelopeWithOtherPayloadUsesFallback() {
        Object input = new Envelope<>(123, "R-2");
        assertEquals("other-payload:R-2", describe(input));
    }

    @Test
    void nullNestedPayloadUsesFallback() {
        Object input = new Envelope<Customer>(null, "R-3");
        assertEquals("empty-payload:R-3", describe(input));
    }

    @Test
    void nullSelectorUsesExplicitCase() {
        assertEquals("null-input", describe(null));
    }

    @Test
    void defaultDoesNotMatchNull() {
        assertThrows(NullPointerException.class,
                () -> describeWithoutNullCase(null));
    }

    @Test
    void genericPageAcceptsDifferentElementTypes() {
        assertEquals("2/2", pageSummary(new Page<>(List.of("a", "b"), 2)));
        assertEquals("3/3", pageSummary(new Page<>(List.of(1, 2, 3), 3)));
    }

    @Test
    void instanceofPatternReturnsTypedSummary() {
        Object input = new Envelope<>(new Customer("C-4", "Binh"), "R-4");
        assertEquals(Optional.of(new CustomerSummary("C-4", "Binh", "R-4")),
                customerSummary(input));
    }

    @Test
    void instanceofPatternRejectsNullAndWrongNestedType() {
        assertEquals(Optional.empty(), customerSummary(null));
        assertEquals(Optional.empty(), customerSummary(new Envelope<>(99, "R-5")));
    }

    @Test
    void handlesNullRecordComponent() {
        Object input = new Envelope<>(new Customer("C-50", null), "REQ-12");

        assertEquals("customer-with-null-name:C-50", describeCustomer(input));
    }
}
```

The fixtures are placed inside the test class so the example can be read as a self-contained unit. In real projects, domain records typically reside in production sources, while tests only import them and construct the required fixtures.

## Key Points When Writing Tests

- **Verify structure at every level:** a matching outer record type is not enough for a nested pattern to match; inner components must also match.
- **Use wildcards with runtime generics:** `Envelope<?>` and `Page<?>` check the outer record without pretending to check erased type arguments.
- **Test null cases separately:** a null selector and a null nested component are distinct cases; `default` does not handle a null selector.
- **Verify fallbacks:** tests should confirm that mistyped or unsupported data enters the expected branch.
- **Verify guards:** when using `when`, test both true and false guard conditions.
- **Watch pattern ordering:** specific branches must precede general branches to avoid dominance.
- **Do not assume accessors are always plain field reads:** records may declare explicit accessors; record patterns invoke accessors to retrieve components. Keep fixture accessors pure, and if production accessors can throw exceptions or contain custom logic, test that behavior separately.
- **Keep tests independent:** each test creates its own input and avoids sharing mutable objects that make test results depend on execution order.

## Workflow for Testing Record Patterns in Java 21 Projects

1. **Identify the shape of the data.** List outer records, nested records, generic components, and components that may be null.
2. **Write patterns matching the structure to verify.** Use nested record patterns for data to deconstruct; use `var` or wildcards on generic components when specific type constraints are not yet needed.
3. **Separate null and fallback branches.** Use `case null` for a null selector; provide a general branch to handle null components or other payload types.
4. **Write full-match tests.** Confirm each component is bound in the right position and the business result is correct.
5. **Write mismatch tests.** Cover wrong outer types, wrong nested types, generic payloads of different types, and null nested records.
6. **Write generic tests.** Verify multiple type arguments via `Record<?>`; do not rely on non-reifiable type arguments at runtime.
7. **Write null and guard tests.** Distinguish a null selector, a null component, and an unsatisfied `when` condition.
8. **Check dominance and exhaustiveness.** Place specific patterns before broad patterns; ensure switch expressions include the required branches.
9. **Compile targeting Java 21.** Use JDK 21 or `--release 21`; Record Patterns and Pattern Matching for switch in these examples are stable and do not require `--enable-preview`.

Testing record patterns requires verifying both the data structure and how the program responds when the structure does not match. For nested records, test each level; for generic records, use wildcards and check components according to verifiable types; for null, separate selector null from component null. A test suite covering these cases enables safe pattern refactoring and clarifies the data contract of a Java 21 application.
