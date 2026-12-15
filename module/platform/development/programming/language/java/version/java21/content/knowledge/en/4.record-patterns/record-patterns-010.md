# Accessor Invocations During Deconstruction and Impact of Custom Accessors

Record patterns let you extract the components of a record right inside a type-check expression or a `switch` branch. The syntax looks like reading fields directly, but according to the Java specification, deconstruction retrieves each value by invoking the record's corresponding accessor.

This point is especially important when a record declares an explicit accessor. An accessor might log, create a defensive copy, compute a value, or throw an exception. Those behaviors still occur when a record pattern is tested, even though the source code at the call site writes only a concise pattern.

Record Patterns have been a standard feature since Java 21, so the examples in this lesson do not require enabling preview features.

## Learning Objectives

After this lesson, you will be able to:

- Explain why record patterns call accessors instead of reading component fields directly.
- Identify cases where accessors are invoked in `instanceof`, `switch`, and nested record patterns.
- Analyze the effects of custom accessors, including logging, defensive copies, and exceptions.
- Preserve the record contract when declaring explicit accessors.
- Design predictable accessors so pattern matching does not cause unintended side effects.

## 1. Deconstruction Retrieves Values via Accessors

Declare the following record:

```java
record User(String id, String displayName) {}
```

For each component, Java provides a `private final` field and a `public` no-argument accessor. Because the record does not declare custom accessors, the compiler generates accessors that return the corresponding component field values. You can call them directly:

```java
User user = new User("u-101", "An");

String id = user.id();
String name = user.displayName();
```

A record pattern retrieves these values automatically:

```java
static void printUser(Object value) {
    if (value instanceof User(String id, String displayName)) {
        System.out.println(id + ": " + displayName);
    }
}
```

When `value` is a non-null `User`, matching calls `id()` and `displayName()` to obtain their corresponding values and then tests the component patterns. In the example above, `String id` and `String displayName` are pattern variables initialized from the accessor results.

Record patterns do not access component fields directly. Consequently, if an accessor is declared explicitly and behaves differently from the default accessor, that behavior directly affects the deconstruction result.

### 1.1. Conditions Before Invoking Accessors

Before extracting components, the value must be compatible with the pattern's record type:

- If the value is `null`, the record pattern does not match. No accessors of the record are invoked.
- If the value cannot be cast to the record type named in the pattern, the pattern does not match and accessors are not invoked.
- If the value is a compatible instance, matching retrieves each component via its corresponding accessor.

The component pattern list must have the same number of elements as the components in the record declaration. Nested patterns continue to be tested against the values returned by the outer record's accessors.

```mermaid
flowchart TD
    A[Value to test] --> B{Non-null and matching record type?}
    B -- No --> C[Record pattern does not match]
    B -- Yes --> D[Invoke accessors to retrieve components]
    D --> E[Test each component pattern]
    E --> F{All patterns match?}
    F -- Yes --> G[Initialize pattern variables]
    F -- No --> C
    D --> H{Accessor throws exception?}
    H -- Yes --> I[Matching throws MatchException]
```

Pattern variables in the component list are initialized only when all component patterns match. If a component does not match, the result of the record pattern is a normal non-match; this situation differs from an accessor throwing an exception.

## 2. Default Accessors and Custom Accessors

If a record does not declare an accessor for a component, the compiler-generated accessor simply returns the component field. Example:

```java
record Product(String code, int quantity) {}

Product product = new Product("P-01", 5);

if (product instanceof Product(var code, var quantity)) {
    System.out.println(code + " x " + quantity);
}
```

Here, both accessors are automatically generated. No extra business logic runs beyond retrieving the component values.

A record also allows explicit accessor declarations. Such an accessor must satisfy the language's rules:

- Must be a `public` instance method with no parameters.
- Return type must be identical to the component's declared type.
- Must not be declared generic.
- Must not have a `throws` clause.

For example, the `displayName()` accessor can log before returning the component field:

```java
record User(String id, String displayName) {
    public String displayName() {
        System.out.println("Reading displayName");
        return this.displayName;
    }
}

static void printUser(Object value) {
    if (value instanceof User(var id, var name)) {
        System.out.println(id + ": " + name);
    }
}
```

When the pattern matches a `User`, calling the `displayName()` accessor writes the log output. A reader looking at the `instanceof` site might not see this method call, yet it is still part of the matching process.

If the same object is tested with a record pattern at two different sites, the accessor executes during each respective match. Do not assume accessor results are cached or automatically reused across checks.

## 3. The Accessor's Return Value Is What the Pattern Receives

Because deconstruction calls accessors, pattern variables receive the return values of those methods. With a custom accessor, the result might be a copy or a normalized value, provided the accessor still adheres to the record contract.

### 3.1. Defensive copies

A valid use case is returning a copy so callers can manipulate it without mutating data stored inside the record:

```java
import java.util.ArrayList;
import java.util.List;

record Labels(List<String> values) {
    Labels {
        values = List.copyOf(values);
    }

    public List<String> values() {
        return new ArrayList<>(values);
    }
}
```

The constructor creates an unmodifiable copy to store in the component field. The accessor returns a new `ArrayList`. The record pattern therefore receives the mutable copy:

```java
Labels labels = new Labels(List.of("java", "records"));

if (labels instanceof Labels(var extracted)) {
    extracted.add("temporary");
}

System.out.println(labels.values());
```

Adding `"temporary"` only mutates the `extracted` list. The component stored inside `labels` remains unchanged. This example still satisfies the record copy invariant because the new list has the same contents and `List.equals` compares element-by-element equality.

A point to remember is that the type of the pattern variable is determined from the component type in the record declaration, while the actual runtime object received by the variable is the accessor's return value. With `Labels(var extracted)`, the variable has type `List<String>` and references the new list created by the accessor.

### 3.2. Accessors returning values inconsistent with the component

The following code still compiles:

```java
record Temperature(int celsius) {
    public int celsius() {
        return celsius + 1;
    }
}

Temperature temperature = new Temperature(20);

if (temperature instanceof Temperature(var value)) {
    System.out.println(value); // 21
}
```

The pattern variable receives `21` because the record pattern invokes `celsius()`. However, this accessor violates the record contract: creating a copy using the values returned by accessors produces `new Temperature(21)`, which is not equal to the original record whose component field is `20`.

Do not write accessors this way. A custom accessor should return a faithful representation of the component so that reading the record remains consistent with the constructor and the record's default methods.

## 4. Side Effects in Accessors Affect Pattern Matching

Accessors are ordinary Java methods. If a method body logs, increments counters, reads external data, mutates shared state, or performs expensive computations, those actions can happen during pattern matching.

Example:

```java
record Request(String requestId) {
    public String requestId() {
        System.out.println("requestId() called");
        return this.requestId;
    }
}

static boolean isKnownRequest(Object value) {
    return value instanceof Request(var requestId);
}
```

Even though `isKnownRequest` appears merely to check a type and structure, the record pattern still prints logs from `requestId()`. If the method is called multiple times on the same object, the log line can appear multiple times.

Effects to consider:

- **Logging and metrics:** each match can emit extra log lines or increment counters. This can make metrics reflect the number of component reads rather than unique objects.
- **External resource access:** reading files, calling services, or querying databases introduces latency and environmental dependencies into a pattern check.
- **State mutation:** modifying shared state in an accessor can make results depend on the order of other operations in the program.
- **Expensive computation:** an accessor that recomputes complex data may be called across multiple matches and introduce hidden costs at pattern usage sites.

Because record patterns are used in `instanceof` and `switch`, side effects can occur inside `if` conditions, branch selection expressions, or deeply nested patterns. A safe design keeps accessors short, deterministic, inexpensive, and free of observable side effects.

If logging or metrics are needed for a business flow, place them at intentional call sites rather than hiding them inside an accessor. If an expensive calculation is needed, put it in a method whose name clearly indicates the action so readers know when the computation runs.

## 5. Accessors Throwing Exceptions

An explicit accessor cannot declare a `throws` clause, but its method body can still throw unchecked exceptions. Example:

```java
record Token(String value) {
    public String value() {
        if (this.value == null) {
            throw new IllegalStateException("Token has no value yet");
        }
        return this.value;
    }
}

static void inspect(Object input) {
    if (input instanceof Token(var value)) {
        System.out.println(value);
    }
}
```

If the accessor throws `IllegalStateException`, matching does not treat the record pattern as a non-match. According to JLS 21 §14.30.2, if an accessor invocation completes abruptly for reason `S`, pattern matching completes abruptly by throwing `MatchException` with `S` as its cause.

You can handle this at an appropriate application boundary:

```java
try {
    inspect(input);
} catch (MatchException ex) {
    Throwable cause = ex.getCause();
    System.err.println("Cannot deconstruct Token: " + cause);
}
```

Distinguish between the two situations:

| Situation | Result |
|---|---|
| Accessor returns a value, but component pattern does not match | Record pattern fails to match normally |
| Accessor throws an exception when invoked | Pattern matching throws `MatchException` with the original exception as cause |

In a `switch`, a `MatchException` originating from an accessor also causes pattern evaluation to complete abruptly. A `default` branch is not a fallback mechanism for handling accessor errors.

## 6. Nested Record Patterns Also Invoke Accessors

Deconstruction can span multiple levels. Each nested record pattern retrieves components from its corresponding record's accessors:

```java
record Address(String city) {
    public String city() {
        System.out.println("Reading city");
        return this.city;
    }
}

record Customer(String id, Address address) {}

static void printCity(Object value) {
    if (value instanceof Customer(var id, Address(var city))) {
        System.out.println(id + " lives in " + city);
    }
}
```

To match this pattern, deconstruction retrieves `id` and `address` through `Customer`'s accessors. Then the pattern `Address(var city)` is checked against the received `address` value and retrieves `city` via `Address`'s accessor.

If the `Customer.address()` accessor returns `null`, the nested `Address(...)` record pattern does not match because `null` does not match a record pattern. If the `Address.city()` accessor throws an unchecked exception, matching completes abruptly with `MatchException` just like in other cases.

When analyzing a nested pattern, trace each record level to see which accessors are called and how the return value of an outer accessor is passed to the inner pattern.

## 7. The Record Contract When Declaring Custom Accessors

A record is designed as a transparent carrier for its declared components. In addition to accessor signature constraints, the Java API specifies an invariant for a record `R`: if a copy is constructed by passing the original record's accessor values into its canonical constructor, that copy must equal the original record.

For example, with `Labels` above:

```java
Labels copy = new Labels(labels.values());
assert labels.equals(copy);
```

This is an important contract when an accessor returns a defensive copy or a normalized value. The value returned by the accessor must be sufficient to reconstruct an equivalent record.

An easily overlooked detail is that the default implementations of `equals`, `hashCode`, and `toString` use the component fields directly. They do not call accessors. Therefore, a custom accessor can cause a record pattern to observe a different value than what those default methods use if the accessor violates the contract.

The `Temperature` example earlier illustrates that discrepancy: the pattern receives `celsius + 1`, whereas the default `equals` compares the actual component field. This can make code confusing when one part uses record patterns and another uses `equals` or `toString`.

When explicit accessors are needed, verify the following points:

1. The accessor returns the exact component type and preserves the component's meaning.
2. If the accessor returns a copy, the constructor and `equals` still preserve the copy invariant.
3. Do not allow accessor return values to vary by time, global state, or invocation count.
4. Do not use accessors to perform I/O, network calls, or business state mutations.
5. Write tests for both direct accessor calls and deconstruction via record patterns.

## 8. How to Inspect and Diagnose

When a pattern yields an unexpected value or produces untraced side effects, check in order:

1. Confirm that the object has the right record type and is non-null when the pattern is evaluated.
2. Open the record declaration and look for explicit accessors for every component in the pattern.
3. Call the accessor directly on the same object to compare its return value with the value received by the pattern variable.
4. Check whether the accessor performs logging, metrics, resource access, state mutation, or throws unchecked exceptions.
5. For nested patterns, continue checking the accessors of each child record.
6. If a `MatchException` is thrown, inspect `getCause()` to find the error thrown inside the accessor.

A small test can verify the deconstructed value:

```java
static String extractName(Object value) {
    if (value instanceof User(var id, var displayName)) {
        return displayName;
    }
    return "unknown";
}
```

Pass a `User` with a custom accessor into `extractName` and verify the result. If the accessor creates a defensive copy, also verify that modifying the pattern variable does not mutate the data stored inside the record. If an accessor can throw an unchecked exception, test `MatchException` and its cause in a separate test.

Do not treat the number of log messages inside an accessor as a business contract. Logs can aid observation during development, but tests should focus on accessor return values, record invariants, and matching outcomes.

## 9. Design Principles

| Principle | Reason |
|---|---|
| Prefer default accessors | Deconstructed values match component fields directly and are predictable |
| Declare custom accessors only when clearly needed | Every record pattern using that component executes the accessor logic |
| Keep accessors free of side effects | Pattern checks will not trigger unintended logging, I/O, or state mutations |
| Return stable values faithful to the component | Pattern variables, constructors, and record methods preserve consistent semantics |
| Honor the copy invariant | A record reconstructed from accessor values must equal the original record |
| Handle `MatchException` at appropriate boundaries | An accessor failure is an error during matching, not a normal non-matching result |

Record patterns keep source code concise, but they do not eliminate accessor costs or behavior. Treat every component pattern as a request to read data through the record's public API. When accessors are simple and stable, deconstruction is also simple and stable.

## References

- [Java Language Specification, Java SE 21 — §14.30.2 Pattern Matching](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30.2): record pattern matching rules, accessor invocations, and `MatchException`.
- [Java Language Specification, Java SE 21 — §8.10.3 Record Members](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10.3): component fields, default accessors, and constraints on explicitly declared accessors.
- [Java SE 21 API — `java.lang.Record`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Record.html): record copy invariant and the role of custom constructors/accessors.
- [Java SE 21 Language Guide — Record Patterns](https://docs.oracle.com/en/java/javase/21/language/record-patterns.html): record pattern syntax, implicit accessors, and nested patterns.
- [Java Language Changes for Java SE 21](https://docs.oracle.com/en/java/javase/21/language/java-language-changes-release.html): confirms Record Patterns as a standard feature in Java 21.
