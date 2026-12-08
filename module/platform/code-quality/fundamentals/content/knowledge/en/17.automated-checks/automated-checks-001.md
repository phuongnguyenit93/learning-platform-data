# The Compiler and Type System as the First Line of Defense

A Java program can contain errors even before it runs: calling a method with an argument of the wrong type, returning an incompatible value, referencing an undeclared variable name, or attempting to access an unauthorized member. These errors do not have to wait for tests or users to discover them. **Java's compiler and type system** can block many of these cases right at the software build step.

However, **compiling successfully does not mean the program is correct**. A price calculation using the wrong threshold can still be type-valid; a `String` reference can still be `null`; a SQL query built by string concatenation can still compile. Assessing code quality requires understanding precisely **what the first line of defense guarantees, what it warns about, and what it cannot prove**.

In the **Automated Checks** chapter of `CODE_QUALITY_FUNDAMENTALS`, this lesson introduces the compiler and type system as mechanisms that support the goal of making source code **reliable, understandable, and easy to change**. We will use Java 17 to examine errors rejected before runtime, design more meaningful data types, and combine compilation results with validation, testing, and static analysis.

After this lesson, you will be able to read and classify compiler errors; distinguish compile-time type checking from runtime checks; understand the benefits and limitations of generics, `record`, `enum`, `final`, and checked exceptions; and know how to turn common business mistakes into **compile-time errors instead of late-discovered bugs**.

## 1. What does the first line of defense mean?

In a Java development workflow, compilation usually happens before running tests or starting the application. When processing source code, the compiler performs several steps: parsing syntax, resolving names and scopes, checking type compatibility, checking access rules, analyzing certain control-flow properties, and generating bytecode when the program is valid.

```mermaid
flowchart LR
    SRC["Java source code"] --> COMP["javac / compiler"]
    COMP -->|"Compilation error"| FAIL["Stop build, fix code"]
    COMP -->|"Valid"| BYTE["Bytecode .class"]
    BYTE --> TEST["Testing and additional analysis"]
    TEST --> RUN["Application in runtime environment"]
    RUN --> OBS["Monitoring and real-world observability"]
```

**Direct benefit:** If a call does not match a method signature, the build can fail before the change is deployed. The developer receives feedback at a time when the root cause is still easy to identify, rather than investigating an error that only surfaces when a user executes a rare journey.

But there are two caveats:

1. **The compiler checks against the language rules and type information it knows**, and does not fully understand a store's business rules or the system's latency targets.
2. Code can **compile successfully yet throw an exception or return the wrong result at runtime**. Therefore, the compiler is the first of many defensive layers, not the last.

### 1.1. Errors commonly caught before runtime

| Situation | Error example | What the compiler typically does |
| --- | --- | --- |
| **Syntax error** | Missing closing parenthesis, invalid statement | Reports a syntax error, does not produce a valid build |
| **Invalid name or scope** | Referencing an undeclared variable, using a local variable out of scope | Cannot find symbol or determines it is not accessible |
| **Incompatible type** | Passing a `String` to a parameter requiring `int` | Reports a type compatibility error |
| **Wrong return type** | Method declared as `long` returns a `String` | Reports a compilation error |
| **Access rule violation** | Calling a `private` method from an unauthorized class | Reports an access error |
| **Missing contract implementation** | Concrete class implements an interface but omits a required method | Reports unimplemented method error |
| **Unhandled checked exception** | Calling an API declaring `IOException` without catching or declaring it | Reports obligation to handle or declare |
| **Certain language invariants** | Reassigning a `final` variable, switch expression branch missing cases | Reports an error according to the corresponding rule |

These are **compile-time errors**, not proof that the program's behavior has been tested. A compiler may also emit **warnings** for suspicious code while still generating bytecode; warnings and errors have different meanings.

### 1.2. Example: changing a signature reveals affected call sites

Suppose a method initially accepts `long`:

```java
static long calculateFee(long subtotalVnd) {
    return subtotalVnd >= 300_000L ? 0L : 30_000L;
}
```

Later, the team changes the API to a value type `SubtotalVnd` to express the rule more clearly. Call sites still passing a raw `long` directly will **fail to compile** unless they are updated to match the new contract. This is a benefit during refactoring: the type system helps locate usage sites that text search tools might miss.

However, if two parameters still share the same type `String`, the compiler **cannot tell** if they have been semantically swapped. That is why API type design matters just as much as simply turning on the compiler.

## 2. Syntax, types, and business meaning are three different layers

Consider a line-item total calculation method:

```java
static long lineTotal(long unitPriceVnd, int quantity) {
    return unitPriceVnd * quantity;
}
```

The following call **compiles cleanly**:

```java
long total = lineTotal(100_000L, -2);
```

The compiler knows `100_000L` is compatible with `long` and `-2` is compatible with `int`. But it does not automatically know that **order quantity must be positive**. The multiplication can also overflow at large values. These are two errors belonging to **value and execution rules**, not type compatibility errors in the current signature.

Comparison:

| Question | Does Java's type system answer directly? | Appropriate complementary mechanism |
| --- | --- | --- |
| Is `quantity` a value of type `int`? | Yes | — |
| Is `quantity` greater than 0? | No, with plain `int` | Constructor validation, tests |
| Are unit price and quantity passed in swapped order? | Possibly not, if types are automatically converted compatibly | Dedicated data types with clear contracts |
| Does the multiplication overflow `long`? | Not for runtime values | `Math.multiplyExact`, boundary tests |
| Is the unit price the current selling price? | No | Authoritative data source, integration tests |
| Is the user authorized to place an order? | No | Authentication/authorization |
| Does the algorithm meet latency targets? | No | Profiling, benchmarking, monitoring |

**The value of the type system depends on the information encoded into the types.** If everything is modeled with `String` and `long`, many semantic mistakes will slip through. If concepts that are easily confused are separated into distinct types, certain errors will be caught much earlier.

## 3. Don't let "every string be just a string"

Consider an order management API with two identifiers:

```java
static void cancelOrder(String orderId, String customerId) {
    // ...
}
```

Both of these calls are type-valid:

```java
cancelOrder("ORD-10", "CUS-20"); // Correct business order.
cancelOrder("CUS-20", "ORD-10"); // Semantically wrong, yet still compiles.
```

The compiler only sees that both parameters are `String`. To help it distinguish them, use two distinct business domain types:

```java
import java.util.Objects;

record OrderId(String value) {
    OrderId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("Order ID is blank");
        }
    }
}

record CustomerId(String value) {
    CustomerId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("Customer ID is blank");
        }
    }
}

final class OrderActions {
    static void cancelOrder(OrderId orderId, CustomerId customerId) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");

        // Check permissions and transition state in the corresponding business layer.
    }
}
```

Now, a valid call looks like:

```java
OrderActions.cancelOrder(
        new OrderId("ORD-10"),
        new CustomerId("CUS-20"));
```

Whereas the following snippet **intentionally fails to compile** (only an error illustration, not to be included in runnable source code):

```java
// DOES NOT COMPILE: the first parameter requires OrderId.
OrderActions.cancelOrder(
        new CustomerId("CUS-20"),
        new OrderId("ORD-10"));
```

This is a strategy often described as **making invalid states or misuse hard to represent**. A strongly typed API shifts mistakes from runtime to code-writing time.

Still, its limits must be understood: a developer can still construct `new OrderId("CUS-20")`. Both `record` types currently only check for non-blank strings; if identifier formats have specific rules, those exact rules must be validated. And having a valid `OrderId` **does not prove** the user is authorized to cancel the order.

### When should you create a dedicated type?

Consider creating one when:

- Two values share the same primitive/string type but have **different meanings and are easily swapped**.
- A piece of data has **important invariants**: positive quantity, percentage within an allowed range, valid identifier.
- A long-lived API contract needs to clearly distinguish business concepts.
- Mistakes carry high impact, recur frequently, or are hard to spot in manual review.

It is unnecessary to create a new class for every local variable. A dedicated type also carries costs: extra files, constructors, serialization, and mapping. Prioritize boundaries where the benefit of preventing errors outweighs the abstraction cost.

## 4. Complete Java 17 example: using types to protect pricing calculations

Let us build an order-line model with three separate concepts:

- `ProductId`: product identifier.
- `Quantity`: positive integer quantity.
- `UnitPriceVnd`: non-negative unit price in VND.

Each type clarifies meaning in signatures; constructors check the conditions that the basic type system cannot prove on its own.

```java
import java.util.List;
import java.util.Objects;

record ProductId(String value) {
    ProductId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("Product ID is blank");
        }
    }
}

record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}

record UnitPriceVnd(long value) {
    UnitPriceVnd {
        if (value < 0) {
            throw new IllegalArgumentException("Price must be nonnegative");
        }
    }
}

record PricedOrderLine(
        ProductId productId,
        Quantity quantity,
        UnitPriceVnd unitPrice) {

    PricedOrderLine {
        Objects.requireNonNull(productId, "productId");
        Objects.requireNonNull(quantity, "quantity");
        Objects.requireNonNull(unitPrice, "unitPrice");
    }

    long lineTotalVnd() {
        return Math.multiplyExact(
                unitPrice.value(), (long) quantity.value());
    }
}

final class OrderPricing {
    static long totalVnd(List<PricedOrderLine> lines) {
        Objects.requireNonNull(lines, "lines");

        long total = 0L;
        for (PricedOrderLine line : lines) {
            Objects.requireNonNull(line, "line");
            total = Math.addExact(total, line.lineTotalVnd());
        }
        return total;
    }
}
```

This snippet uses `record`, available since Java 16; the illustration is suitable for Java 17. These definitions can live in the same package while learning and be split into appropriate files in a real project.

### 4.1. What is checked at compile time?

The compiler helps protect **call structure and compatibility between concepts**:

- `PricedOrderLine` must receive `ProductId`, `Quantity`, and `UnitPriceVnd` in that order.
- `OrderPricing.totalVnd` requires `List<PricedOrderLine>`, not an arbitrary list of strings.
- The `lineTotalVnd` method returns `long` matching its signature.
- If an accessor or constructor parameter changes, mismatched call sites will be caught on recompilation.

Examples of **intentional type errors that cannot compile**:

```java
// DOES NOT COMPILE: Quantity cannot be used as ProductId.
PricedOrderLine invalid = new PricedOrderLine(
        new Quantity(2),
        new ProductId("SKU-A"),
        new UnitPriceVnd(100_000L));

// DOES NOT COMPILE: List<String> is not List<PricedOrderLine>.
long total = OrderPricing.totalVnd(List.of("SKU-A"));
```

These examples only illustrate compiler error messages; **do not include them in the same executable file**.

### 4.2. What is still only checked at runtime?

The compiler **does not prove** that a `Quantity` object is always constructed with a positive value by inferring all possible inputs. It is the constructor itself that performs the check **at runtime**.

```java
Quantity invalidQuantity = new Quantity(0);
// Compiles, but throws IllegalArgumentException at runtime.
```

Similarly, `Math.multiplyExact` and `Math.addExact` detect arithmetic overflow **when computing with actual data**, rather than being a compiler promise that multiplication is always safe.

A valid `UnitPriceVnd` only states that the unit price is non-negative. It **does not guarantee** that the price came from an authoritative catalog, is still valid, or that the caller is authorized to purchase the product. Those checks belong to data, business, and security contracts at the appropriate layer.

### 4.3. JUnit 5 tests protect runtime invariants

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class OrderPricingTest {
    @Test
    void totalsValidLines() {
        PricedOrderLine first = new PricedOrderLine(
                new ProductId("SKU-A"),
                new Quantity(2),
                new UnitPriceVnd(100_000L));

        PricedOrderLine second = new PricedOrderLine(
                new ProductId("SKU-B"),
                new Quantity(1),
                new UnitPriceVnd(50_000L));

        assertEquals(250_000L,
                OrderPricing.totalVnd(List.of(first, second)));
    }

    @Test
    void rejectsInvalidValues() {
        assertThrows(IllegalArgumentException.class,
                () -> new Quantity(0));

        assertThrows(IllegalArgumentException.class,
                () -> new UnitPriceVnd(-1L));

        assertThrows(IllegalArgumentException.class,
                () -> new ProductId(" "));
    }

    @Test
    void detectsArithmeticOverflow() {
        PricedOrderLine excessive = new PricedOrderLine(
                new ProductId("SKU-X"),
                new Quantity(2),
                new UnitPriceVnd(Long.MAX_VALUE));

        assertThrows(ArithmeticException.class,
                excessive::lineTotalVnd);
    }
}
```

This test suite verifies **arithmetic results, value constraints, and overflow handling**. It does not verify how JSON is deserialized into `record` types, price data connectivity, transactions, or HTTP flows. Corresponding integration/contract tests are needed at system boundaries.

**In summary:** The type system blocks *wrong kinds of values* at compile time; constructors and checked arithmetic operations block *invalid values* at runtime; tests verify *required behavior* in specific scenarios.

## 5. Generics help the compiler protect collection elements

Without generics, objects of different types can be placed into a collection and errors only surface when retrieving them.

```java
import java.util.ArrayList;
import java.util.List;

List<String> productIds = new ArrayList<>();
productIds.add("SKU-A");

// DOES NOT COMPILE: List<String>.add() does not accept Integer.
// productIds.add(123);
```

Declaring `List<String>` indicates that this list is expected to hold strings. The compiler blocks an `add` call with an `Integer` when the program uses **fully parameterized** types.

When using `List<PricedOrderLine>`, the compiler can also confirm that iterating yields `PricedOrderLine` and calling `lineTotalVnd()` is valid, reducing the need for manual casting.

### 5.1. Why do generics still have limitations?

Java implements generics primarily via **type erasure**. Type parameter information is normally used at compile time but does not create separate runtime classes such as `List<String>` versus `List<Integer>`.

Therefore, caution is needed with **raw types**, **unchecked conversions**, and **unchecked casts**.

```java
import java.util.ArrayList;
import java.util.List;

List raw = new ArrayList();
raw.add(123);                // Raw type: the compiler may warn.
List<String> skus = raw;     // Unchecked conversion: warning.
String first = skus.get(0);  // May throw ClassCastException at runtime.
```

The code can **compile with only warnings**, yet the actual element is an `Integer`. Assigning the result of `get(0)` to `String` can cause a `ClassCastException` at runtime. Using `@SuppressWarnings("unchecked")` only hides the warning at that location; **it does not turn the data into the right type**.

Not every generic usage is checkable at runtime: for instance, `instanceof List<String>` is invalid as a check because the type argument has been erased; you can check `instanceof List<?>`, but you cannot infer the concrete type of every element from that check alone.

### 5.2. Generic invariance

Many beginners are surprised by:

```java
List<String> names = List.of("A", "B");

// DOES NOT COMPILE: List<String> is not a List<Object>.
// List<Object> objects = names;
```

If such an assignment were allowed, a `List<Object>` variable could add an `Integer` into a list intended to contain only `String`, breaking the type contract. Thus `List<String>` is not a subtype of `List<Object>`.

When you only need to read elements of various types, a wildcard can be used:

```java
static int sizeOf(List<?> values) {
    return values.size();
}
```

However, `List<?>` does not allow adding an arbitrary object (except `null` under generic rules), because the compiler does not know the concrete element type. When designing complex generic APIs, consider wildcards based on **producer (read)** vs. **consumer (write)** roles while keeping signatures as clear as possible.

**Important limitation:** Generics increase type safety in ordinary source code, but do not verify that JSON, reflection, database records, or a legacy library actually supplied elements of the right type. Those boundaries require runtime conversion/validation and testing.

## 6. `null`, arrays, and mutable state: the type system does not protect everything

### 6.1. `String` can still be `null`

In standard Java:

```java
String customerName = null;
System.out.println(customerName.length()); // Throws NullPointerException.
```

This snippet **compiles cleanly**. The signature `String customerName` does not by itself guarantee a non-`null` value. Depending on context, you can use:

- `Objects.requireNonNull` at object construction boundaries or for critical parameters;
- Framework validation with clear contracts;
- `Optional<T>` to represent a result that **may be absent** when appropriate, typically for return values;
- Nullness analysis tools or annotations checked by an appropriate tool.

Example:

```java
import java.util.Objects;

record CustomerName(String value) {
    CustomerName {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
    }
}
```

The compiler knows `CustomerName` is a distinct type; the constructor protects the value at runtime. However, a reference variable of type `CustomerName` can still hold `null` if not checked at the usage site.

### 6.2. `final` does not make an object deeply immutable

```java
import java.util.ArrayList;
import java.util.List;

final List<String> names = new ArrayList<>();
names.add("A");  // Valid: mutates the list, does not reassign the variable.
```

`final` prevents reassigning the `names` variable, not mutating the `ArrayList`. Similarly, a `record` uses final fields, yet if a component is an array or a mutable object, its contents can still be modified through that reference. To build a safe snapshot, consider `List.copyOf`, defensive copies, and immutable element types.

### 6.3. Arrays show that runtime checks are still necessary

Java arrays are **covariant**: a `String[]` can be assigned to an `Object[]` variable. Attempting to write an incompatible element, however, is rejected at runtime.

```java
String[] words = {"A"};
Object[] objects = words;

objects[0] = 42; // Compiles; throws ArrayStoreException at runtime.
```

This example clarifies the boundary between the **static type** of the `objects` variable and the **actual runtime type** of the array. It also explains why Java's generic rules are designed differently from arrays.

## 7. `enum`, `switch`, and contracts on sets of valid values

When a state only has a fixed set of values, `enum` is usually clearer than `String`:

```java
enum OrderStatus {
    NEW, PAID, CANCELLED
}

final class ShippingRules {
    static boolean canShip(OrderStatus status) {
        return switch (status) {
            case PAID -> true;
            case NEW, CANCELLED -> false;
        };
    }
}
```

Advantages of this approach:

- Ordinary callers cannot pass an arbitrary string like `"PAYED"` to a parameter expecting `OrderStatus`.
- The compiler knows the constant set of the `enum` and can check **exhaustiveness of switch expressions**.
- When **recompiling source code** after adding a new constant such as `REFUNDED`, the switch expression is no longer exhaustive and must be updated.

Example that **intentionally does not compile** if `OrderStatus` has all three constants above:

```java
// DOES NOT COMPILE: switch expression is missing NEW and CANCELLED.
return switch (status) {
    case PAID -> true;
};
```

This aids refactoring: as the state model expands, the compiler helps locate places where the new behavior needs consideration. However, avoid overusing a `default` branch merely to "make it compile" if doing so masks the need to handle a new state deliberately.

**Limitation:** A variable of type `OrderStatus` can still be `null`; switching on it can cause a `NullPointerException` in Java 17. And the compiler does not know whether the business rule "cancelled orders cannot be shipped" is correct or has changed; developers must define and test the rule.

## 8. Interfaces, `@Override`, and structural contract checking

Java's type system helps ensure a class implements the **API shape** it promises:

```java
interface PriceCatalog {
    long unitPriceVnd(String sku);
}

final class InMemoryPriceCatalog implements PriceCatalog {
    @Override
    public long unitPriceVnd(String sku) {
        return 100_000L; // Fixed price for illustration.
    }
}
```

If a class misspells a method name or gets the signature wrong while using `@Override`, the compiler can report that the method does not override any contract method. If a concrete class fails to implement all required abstract members, the compiler will also report an error.

Yet **matching a signature does not prove semantic correctness**: `InMemoryPriceCatalog` above always returns 100,000 VND regardless of the SKU. It compiles and satisfies the type contract, but can be wrong if the business contract requires returning the actual price for each SKU.

Distinguish:

- **Type contract:** Is there a method named `unitPriceVnd` taking `String` and returning `long`?
- **Behavioral contract:** Does it only return prices for valid SKUs, handle missing SKUs, and fetch prices from a trusted source?
- **Operational contract:** Can it time out, use caching, or enforce call limits?

The compiler checks most of the **structural** contract. The latter two require clear design, validation, testing, static analysis, and operational observability depending on risk.

## 9. Checked exceptions: the compiler enforces declaring certain failure paths

Java distinguishes **checked exceptions** from exceptions not required to be declared. If a method calls an API that may throw `IOException`, the code must typically **catch** or **declare** that exception:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class ConfigLoader {
    static String readText(Path path) throws IOException {
        return Files.readString(path);
    }
}
```

If `throws IOException` is removed without catching the exception, the compiler reports an error. This reminds API consumers that **reading a file can fail** in a declared manner.

However:

- Checked exceptions do not guarantee callers **handle them properly**. A caller can still catch and ignore them, or rethrow without adding context.
- Many runtime errors such as `NullPointerException`, `IllegalArgumentException`, or `ArithmeticException` are not required to be declared.
- System failures can occur via exceptions not fully described by the signature, especially with libraries, callbacks, or asynchronous code.
- Closing resources and maintaining consistency after errors require dedicated mechanisms such as `try-with-resources`, transactions, or rollbacks.

**The compile-time obligation surfaces a failure path**, but does not replace designing failure behavior.

## 10. Compiler warnings: pre-runtime risk signals

Not every suspicious piece of code causes a build failure. The compiler can emit **warnings**, such as raw types, unchecked conversions, or other issues enabled via warning options.

With JDK 17's `javac`, warnings can be proactively enabled at compile time:

```text
javac -Xlint:all ...
```

The `...` represents the source file list and appropriate build options, **not a complete command to run verbatim**. In Maven/Gradle projects, configuration should be integrated into the main build rather than relying on one person running manual commands.

Commonly used options:

| Option | Purpose | Note |
| --- | --- | --- |
| `-Xlint:unchecked` | Warns on certain generic operations not fully checked | Suitable when addressing code with raw/unchecked conversions |
| `-Xlint:rawtypes` | Warns on raw type usage in suspicious places | May produce many warnings in legacy code |
| `-Xlint:all` | Enables many `javac` warning groups | Depends on JDK version and supported warning types |
| `-Werror` | Turns emitted warnings into build errors | Should have a warning-handling policy before wide adoption |

**Note:** `-Werror` does not increase the compiler's business understanding; it only makes CI stricter on warnings the tool already detects. If a project has many legacy warnings, enabling `-Werror` immediately can break the entire build without actually improving safety. Address warnings group by group, establish consistent rules, and limit unjustified suppressions.

### 10.1. `@SuppressWarnings` does not fix bugs

```java
@SuppressWarnings("unchecked")
static List<String> unsafeCast(List raw) {
    return raw;
}
```

This example assumes `java.util.List` is imported. The annotation only instructs the compiler **not to emit certain warnings** within the annotated scope. If `raw` contains an `Integer`, consumers of `List<String>` can still encounter `ClassCastException`.

Only use suppression when there is a verifiable reason, limit it to the smallest possible scope, and document a sound explanation if the risk is not obvious. Whenever possible, fix the API or add runtime checks before conversion.

### 10.2. Not all static analysis is a default `javac` feature

Tools such as **Checkstyle**, **SpotBugs**, **PMD**, **Error Prone**, or nullness checkers can detect suspicious code patterns beyond basic type checking. Some integrate into the compiler or annotation processing; others analyze source code or bytecode in a separate step.

Do not assume `javac` by default detects every style violation, null risk, SQL injection, sensitive data in logs, or deadlock. Those cases require **appropriate tools and configuration**, alongside review and testing to verify conclusions.

## 11. What can the compiler NOT prove?

Understanding limitations prevents a false sense of security when the build is green.

| Issue | Why can it still compile? | Mechanism needed |
| --- | --- | --- |
| **Wrong business rule** | Both `>= 300_000` and `> 300_000` are type-valid | Boundary unit tests, requirements review |
| **`null` and overflow** | Reference types can be `null`; runtime arithmetic can overflow | Validation, `requireNonNull`, `Math.*Exact`, tests |
| **Wrong access control** | Type `String` carries no proof the caller is authorized | Authentication, authorization, security tests |
| **SQL injection or XSS** | String concatenation or embedding text in HTML is syntactically valid | Prepared statements, context-appropriate output encoding |
| **Integration errors** | Compiler does not connect to databases or verify partner JSON | Integration/contract tests |
| **Race conditions** | Two threads can access the same mutable state even with valid types | Concurrent design, concurrency tests, analysis |
| **Resource leaks** | Compilation does not guarantee calling `close()` on every branch | `try-with-resources`, tests, and metrics |
| **Missed performance targets** | An O(n²) algorithm is still type-valid | Measurement, benchmarks, profiling |
| **Deployment misconfiguration** | Service addresses, account permissions, and env vars are supplied at runtime | Integration tests, smoke tests, monitoring |
| **Input data schema mismatch** | JSON/CSV/HTTP bodies sit outside Java's type system until parsed | Schema validation, conversion, and boundary tests |

One notable case: the compiler knows `List<PricedOrderLine>` is the Java data type a method expects; however, JSON arriving from a client might contain wrong field types or missing fields. **Deserialization, validation, and authorization must still happen at the data ingestion boundary**. Having a strongly typed DTO does not automatically make external input trustworthy.

### Successful compilation also does not guarantee cross-environment compatibility

The JDK version, library dependencies, and build options must be specified. Compiling against APIs from a newer JDK and running on an unsupported older runtime can cause compatibility issues. Similarly, separately compiled Java components can become binary-incompatible when API versions change. That is why CI needs to **test on the target environment**, not just confirm compilation on one developer's machine.

## 12. Combining the type system with testing, static analysis, and review

A sound automated checking pipeline has multiple layers, each addressing a different class of risk.

```mermaid
flowchart TD
    A["Code change"] --> B["Compiler + type checking"]
    B -->|"Error"| R["Fix code"]
    B -->|"PASS"| C["Compiler warnings / static analysis"]
    C -->|"Policy violation"| R
    C -->|"PASS"| D["Unit tests"]
    D -->|"PASS"| E["Integration + contract tests"]
    E -->|"PASS"| F["Appropriate system / operational tests"]
    F --> G["Review and release decision"]
```

This diagram is **an illustrative organization**, not a requirement that every company run steps strictly sequentially. Some steps can run in parallel to reduce CI time; the specific test suites depend on the architecture and risk level of the change.

### 12.1. Value of each layer

1. **Compiler:** Rapidly blocks syntax, type, and certain structural contract violations.
2. **Warnings and static analysis:** Finds suspicious patterns, style violations, and potential bugs per configured analyzers.
3. **Unit tests:** Verify behavior, invariants, error branches, and edge cases in a small scope.
4. **Integration/contract tests:** Verify real components work together and APIs honor commitments to consumers.
5. **System tests and operational observability:** Evaluate end-to-end flows, configuration, load, reliability, and real-world scenarios.
6. **Code review:** Examines intent, trade-offs, access permissions, responsibility boundaries, and assumptions unverified by tools.

**One strong defensive layer does not render others useless.** Type checking reduces the need to write tests merely to catch wrong-type parameter passing, allowing tests to focus more on behavior. Conversely, strong business tests do not replace the compiler, because you still need assurance that the entire codebase builds validly.

### 12.2. When refactoring, use the compiler as an "impact detector"

Suppose a team changes:

```java
void cancelOrder(String orderId);
```

to:

```java
void cancelOrder(OrderId orderId);
```

Java call sites still passing `String` directly will fail on recompilation. That helps surface places needing updates. However, **not every API consumer is visible to the compiler**: an HTTP client in another repository, a script sending JSON, or reflection-based configuration may continue using the old contract. When changing public APIs, consider versioning, consumer contract tests, and migration.

**Important warning:** Merely trying to "make it compile again" by wrapping every string in `new OrderId(...)` without checking the data source can defeat the purpose of the change. The compiler points out touchpoints; developers must still decide how to convert properly.

## 13. Checklist when designing and reviewing Java APIs

Before adding a type, changing a signature, or confirming a change is safe, ask:

1. **Do signatures express meaning?** Are there two `String`/`long` values easily swapped that should be split into distinct types?
2. **Which invalid states can be prevented by type structure?** Would an `enum`, value type, or specialized API make sense?
3. **Which invariants must be checked at runtime?** Positive values, non-`null`, valid format, size limits, authorized values?
4. **Are generics used properly?** Are there raw types, unchecked casts, or unexplained `@SuppressWarnings`?
5. **Are `record`, `final`, and collections understood correctly?** Is mutable state still being shared?
6. **Are errors modeled properly?** Which checked exceptions are part of the contract? Which runtime exceptions need tests and documentation?
7. **Is the compiler warning set appropriate?** Does CI record or block critical warnings per policy?
8. **Is behavior tested?** Is there evidence for logic, boundary conditions, overflow, invalid states, and external system boundaries?
9. **Are there security or concurrency risks?** Valid types do not prove authorization or atomicity.
10. **Does the API change affect consumers outside the Java build?** Do schemas, communication contracts, or documentation need updates?
11. **Is the runtime environment compatible?** Are JDK version, libraries, database, and configuration verified?
12. **Are we over-engineering a small problem with an overly complex type?** Eliminating bugs must go hand-in-hand with keeping code understandable and maintainable.

You do not need to apply every technique on every line. **Type design is most valuable at high-traffic boundaries and for data prone to confusion or high impact**.

## 14. Self-check exercises

**Question 1.** The method `sendReceipt(String customerId, String orderId)` still compiles when the two arguments are swapped. What can be improved?

*Hint:* Create `CustomerId` and `OrderId` as two separate types, use them in the signature, and check invariants upon creation. The compiler will block passing the two types in swapped order.

**Question 2.** Does the Java compiler automatically reject `new Quantity(-3)` if `Quantity` is a `record` with an `int` component?

*Hint:* No. `-3` is still a valid `int`. The constructor can validate and throw an exception at runtime; tests should protect the business condition.

**Question 3.** What risk can `List raw = new ArrayList(); List<String> skus = raw;` introduce even though the compiler still compiles it?

*Hint:* Unchecked conversion loses element type guarantees; an `Integer` value in the list can lead to a `ClassCastException` when read as a `String`. Address warnings rather than merely suppressing them.

**Question 4.** What is the benefit of using a `switch expression` on an `enum` when a new state is added later?

*Hint:* If the switch lacks a branch covering the new state, recompiling the source code can report missing cases, helping force developers to decide the behavior for that state.

**Question 5.** Why can `String text = null; text.length();` compile?

*Hint:* Standard Java reference types do not guarantee non-null. At runtime, invoking a method on `null` throws `NullPointerException`. Nullness contracts and validation must be designed.

**Question 6.** A program has `final List<String> items = new ArrayList<>();`. Can `items.add("A")` be called?

*Hint:* Yes. `final` only prevents reassigning the `items` variable, not mutating the `ArrayList` object.

**Question 7.** The compiler blocks calling `Files.readString(path)` if `IOException` is neither caught nor declared. Does that guarantee resources are released and user-friendly error messages are provided?

*Hint:* No. The checked exception obligation only requires code to acknowledge the failure path in the type system. Resource lifecycle management, handling, and context-appropriate error mapping are still required.

**Question 8.** An API receives a product price valid as type `UnitPriceVnd`, but the price was supplied by the client itself. Does the compiler help verify whether that price is trustworthy?

*Hint:* No. The type protects shape and programmed conditions; authoritative price sources and access permissions must be verified according to business/security rules.

**Question 9.** Does enabling `-Werror` make the compiler detect SQL injection and race conditions in all cases?

*Hint:* No. `-Werror` only turns existing warnings into errors. Those risks require safe API design, appropriate analysis tools, testing, and review.

**Question 10.** Why are contract tests still needed when changing an internal signature or an API's JSON?

*Hint:* The compiler only sees components compiled within the same scope. Consumers running separately or calling over HTTP are not directly protected by the provider's Java types.

## Key takeaways

**The compiler and type system form the first layer of automated checks because they can eliminate many syntax, type, and structural contract errors early before the program runs.** Designing types with business meaning helps turn certain forms of misuse into compile-time errors; `record`, `enum`, generics, and interfaces can make APIs clearer when used purposefully.

However, **right types do not mean right data, right permissions, or right behavior**. `null`, overflow, wrong formulas, resource leaks, integration errors, and concurrency still require runtime checks, testing, static analysis, and real-world observation. Combining evidence layers according to risk will make source code **more reliable, easier to understand, and safer to change**.
