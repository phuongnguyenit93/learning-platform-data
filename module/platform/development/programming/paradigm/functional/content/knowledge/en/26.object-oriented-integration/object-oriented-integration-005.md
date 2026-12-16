# Dependency Injection via Constructor, Interface, or Function Parameter

A Java class rarely solves an entire problem on its own. When creating an invoice, a program may need to fetch data from a repository, select a discount policy, check the current time, generate a transaction ID, and send a notification. The design question is: **who decides where those dependencies come from, and how are they supplied to the processing logic?**

If the billing logic directly invokes `new SqlOrderRepository()`, `LocalDate.now()`, `UUID.randomUUID()`, and `EmailClient.send(...)`, business behavior becomes tightly coupled to the database, clock, ID generator, and network protocol. It becomes hard to test, hard to swap data sources, and hard to reason about because actual inputs do not appear completely in the signature.

**Dependency injection (DI)** supplies the objects or behaviors a component needs **from the outside**, instead of letting the component look up or construct everything itself. In Java, common mechanisms are **passing via constructor**, **passing an implementation via an interface**, and **passing a function/callback as a parameter**. These approaches can work together: constructor injection typically receives objects **by interface type**, while a method on that object can still accept a **`Function`, `Predicate`, or `Supplier`** for per-call decisions.

In the **FUNCTIONAL_PROGRAMMING** module, this lesson belongs to the **Object-Oriented Integration** chapter: how to apply functional programming principles—**pure functions**, immutable data, higher-order functions, composition, and side-effect control—inside an object-oriented Java application. DI is a tool for creating **explicit dependency boundaries**; it does not by itself make every object or callback pure.

Primary examples use **Java 17** and the Java standard library; no Spring or DI library is required. Short snippets focusing on signatures are **illustrations in context**; multi-class examples need to be placed in the same package or organized into Java files per compiler rules.

## Learning Objectives

After this lesson, you can:

1. Distinguish **dependencies**, input data, **dependency injection**, **inversion of control**, and the **dependency inversion principle**.
2. Write **constructor injection** for required dependencies, holding references with `private final` and checking for `null`.
3. Define an **interface as a port** and pass an appropriate implementation from outside; distinguish this from the narrow **interface injection** pattern.
4. Pass business rules via `Function`, `BiFunction`, `Predicate`, or `Supplier`, and know when to define a custom named interface.
5. Choose the boundary between dependencies **living for the object's lifetime** and parameters/policies **varying per call**.
6. Inject a `Clock`, ID generator, or data-reading source for repeatable tests instead of relying on global state.
7. Design **functional core / imperative shell**, keeping calculation logic independent of I/O and representing errors clearly.
8. Build a sample application with a **composition root** and test using fakes/stubs without a framework.
9. Spot service locators, hidden field injection, circular dependencies, mutation inside callbacks, race conditions, and abstraction overuse.
10. Evaluate trade-offs regarding lifecycles, concurrency, checked exceptions, transactions, clarity, and maintenance cost.

## 1. What Is a Dependency? How Does DI Differ from Passing Data?

A **dependency** is an object, capability, or service that a component needs to fulfill its responsibility. For example:

- `OrderRepository` provides the capability to read/save orders.
- `DiscountPolicy` decides how to calculate a discount.
- `Clock` provides the reference point in time.
- `NotificationSender` dispatches external notifications.
- `Supplier<UUID>` supplies new IDs when a task needs one.

Meanwhile, `orderId` or `quantity` is usually **data for one specific call**, not a shared service. Both can be passed as Java parameters, yet distinguishing them helps design meaningful APIs.

```java
// orderId is per-call data.
// repository is a dependency providing a capability.
Order findOrder(String orderId, OrderRepository repository);
```

The snippet above is a signature sketch, not a standalone method with a body. In practice there are several choices:

```java
// Long-lived dependency: stored in the service's constructor.
OrderService(OrderRepository repository);

// Per-call dependency: passed in the method.
Order find(String orderId, OrderRepository repository);

// Per-call behavior: passing a function.
OrderView toView(Order order, Function<Order, String> labelRule);
```

The core idea is that **the component receives capabilities from outside**. It does not need to know `new JDBCRepository(...)`, query a global registry, or read environment variables everywhere.

### 1.1. Dependency Injection Differs from Dependency Inversion

Two related terms that are not synonymous:

| Concept | Question it answers | Example |
| --- | --- | --- |
| **Dependency injection (DI)** | **How** are dependencies supplied? | Passing `OrderRepository` into constructor |
| **Inversion of control (IoC)** | **Who coordinates** creating and invoking components? | Startup wiring assembles objects then invokes use case |
| **Dependency inversion principle (DIP)** | **What level of abstraction** do high-level modules depend on? | `OrderService` knows `OrderRepository`, not concrete JDBC |
| **Pure function** | Does the result depend only on inputs with no externally observable effects? | `calculateTotal(order, discount)` |

DI can support DIP when dependencies are expressed through suitable interfaces/abstractions. However, **passing a concrete class directly through a constructor is still DI**, even though type coupling may be higher. And **using an interface does not automatically create DI** if the class still calls `new` on an implementation internally.

### 1.2. Not Everything Needs Injection

```java
int total = Math.addExact(10, 20);
String normalized = raw.strip();
```

Deterministic, cheap operations unrelated to infrastructure normally **do not need** to be wrapped in an interface like `AdditionService` or `StringStripProvider` just for DI. Focus injection on **variation or effect points**: data access, time, randomness sources, network calls, genuinely varying policies, and capabilities hard to reproduce in tests.

## 2. Three Ways to Pass Dependencies: They Are Not Mutually Exclusive

Three groups of techniques are commonly discussed:

| Approach | Where received | Fits when | Risks to control |
| --- | --- | --- | --- |
| **Constructor injection** | Object constructor | Required dependencies stable over the object's lifetime | Too many constructor params, circular dependencies |
| **Interface/port abstraction** | Parameter/field has an **interface type** | Need to swap adapters, fakes, multiple implementations | Fake abstractions, too many single-method interfaces |
| **Function/method parameter injection** | Parameter of a single call | Short transformation/check policies, dependencies varying per task | Long signatures, unclear role names, callbacks with hidden effects |

**Terminology note:** “Injecting via an interface” in Java practice usually means **declaring a dependency with an interface type and supplying an implementation**, e.g. `new CheckoutService(paymentGateway)`. This is still **constructor injection**. There is also the **interface injection pattern in the narrow sense**: the target object implements an interface like `RequiresLogger` with an `injectLogger(...)` method that an assembler calls after instantiation. The latter pattern is less common because it can leave objects in an **incompletely initialized** state; it is analyzed separately in section 6.

### 2.1. Ownership and Lifecycles

A dependency stored in a field usually lives as long as the service object. A function passed to a method may only be needed for **one call**. This is an important distinction for stateful lifecycle resources like database transactions or file streams: **injection does not automatically manage opening/closing resources**.

```text
Composition root
    |
    +-- create repository
    +-- create clock
    +-- create service(repository, clock)    <-- Constructor injection
    |
    +-- call service.execute(command,
                            discountPolicy) <-- Function parameter
                          |
                          +-- service calls repository via interface
```

## 3. Constructor Injection: Required Dependencies Appear at Creation Time

Consider a service that needs to read a customer from a repository and check today's date. Instead of creating the repository and clock itself, it receives both dependencies in its constructor:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;
import java.util.Optional;

record Customer(String id, String name) {}

interface CustomerRepository {
    Optional<Customer> findById(String customerId);
}

record CustomerSummary(String id, String name, LocalDate generatedOn) {}

final class CustomerSummaryService {
    private final CustomerRepository repository;
    private final Clock clock;

    CustomerSummaryService(CustomerRepository repository, Clock clock) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    CustomerSummary requireSummary(String customerId) {
        Customer customer = repository.findById(customerId)
            .orElseThrow(() ->
                new IllegalArgumentException(
                    "Customer not found: " + customerId
                )
            );

        return new CustomerSummary(
            customer.id(),
            customer.name(),
            LocalDate.now(clock)
        );
    }
}
```

From the constructor signature, it is clear that:

1. `CustomerSummaryService` **cannot be validly constructed** without a repository or clock; `Objects.requireNonNull` fails immediately during wiring.
2. `CustomerRepository` is an **interface**, so the service does not need to know whether data comes from SQL, a file, an API, or an in-memory Map.
3. `Clock` makes time a dependency that **can be controlled in tests**.
4. `private final` fields keep **reference bindings** stable after construction. They do not themselves prove the repository is immutable or thread-safe.
5. Querying the repository is an effect orchestrated inside the service; constructing `CustomerSummary` is simple data conversion requiring no I/O.

### 3.1. Why Not Create Dependencies Inside the Service?

```java
// Anti-pattern with hidden dependencies:
final class HardwiredSummaryService {
    private final JdbcCustomerRepository repository =
        new JdbcCustomerRepository(/* real config */);

    CustomerSummary requireSummary(String id) {
        // Accesses real repository and system clock at runtime.
        throw new UnsupportedOperationException(
            "Anti-pattern sketch: not a complete implementation example"
        );
    }
}
```

This is an **anti-pattern sketch**, not complete code: `JdbcCustomerRepository` is not defined. The takeaway is that the service ties itself to a concrete implementation and its configuration assembly. Tests must spin up/mock that infrastructure or alter production code.

Constructor injection moves that decision to **application startup/wiring**, freeing business classes from knowing how adapters are constructed.

### 3.2. Using a Fake in Tests

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.LocalDate;
import java.util.Map;
import java.util.Optional;

final class InMemoryCustomerRepository implements CustomerRepository {
    private final Map<String, Customer> data;

    InMemoryCustomerRepository(Map<String, Customer> data) {
        this.data = Map.copyOf(data);
    }

    @Override
    public Optional<Customer> findById(String id) {
        return Optional.ofNullable(data.get(id));
    }
}

class CustomerSummaryTest {
    public static void main(String[] args) {
        var repo = new InMemoryCustomerRepository(
            Map.of("u-1", new Customer("u-1", "An"))
        );
        Clock fixed = Clock.fixed(
            Instant.parse("2027-01-15T10:00:00Z"),
            ZoneOffset.UTC
        );

        var service = new CustomerSummaryService(repo, fixed);
        CustomerSummary result = service.requireSummary("u-1");

        if (!result.generatedOn().equals(LocalDate.of(2027, 1, 15))) {
            throw new AssertionError("Wrong date");
        }
        if (!result.name().equals("An")) {
            throw new AssertionError("Wrong customer");
        }
    }
}
```

The test **needs no real database or system clock**. `Clock.fixed` keeps the report date deterministic regardless of when it runs; `Map.copyOf` prevents mutation through the source Map, provided `Customer` values are immutable as in the record used here.

**Limitation:** the example still performs a repository read effect inside the use case and depends on `Clock` for time. Injecting them makes dependencies **visible and testable**, without turning the entire `requireSummary` method into a pure function in the mathematical sense.

## 4. Interfaces (Ports): Where High-Level Modules Stop Knowing Infrastructure Details

In **ports and adapters** or *hexagonal architecture*, a business module declares **the capabilities it needs**, while adapters implement those capabilities.

```text
                 Application / Domain
               +----------------------+
               |  CustomerSummary     |
               |       Service        |
               |          |           |
               |          v           |
               |   CustomerRepository |  <-- Port (interface)
               +-----------+----------+
                           ^
                           |
               +-----------+-----------+
               |                       |
         SqlCustomerRepo         InMemoryRepo
          (production)              (test)
```

The business module **depends on the `CustomerRepository` abstraction**, not directly on the SQL adapter. In Java, the abstraction can be an `interface` or occasionally an appropriate abstract class.

### 4.1. Small Interfaces Expressed in Business Language

```java
import java.util.Optional;

interface OrderLookup {
    Optional<Order> findById(String id);
}

interface OrderWriter {
    void save(Order order);
}
```

Two separate ports can help if one use case only reads and another only writes. Yet you do not always have to split into two interfaces: if every use case needs the same group of methods, one cohesive `OrderRepository` may be simpler.

Guidelines:

- Interface names should describe **required capabilities**, not tie to concrete technology names (avoid `IJdbcRepository` if the domain does not care about JDBC).
- Returning `Optional<Order>` needs a contract: **empty means not found after a successful read**, not any arbitrary error.
- Infrastructure exceptions/transactions/errors should have clear rules in the port or adapter.
- A port with multiple methods makes sense if they belong to the **same responsibility**, rather than stuffing every operation into a `GodService`.

### 4.2. One Interface Does Not Mean One Fake Implementation

If there is only a short transformation `Order → OrderView` with no need to swap implementations, a `Function<Order,OrderView>` or named pure method may suffice. Conversely, for a notification port needing retries, timeouts, metrics, or multiple business methods, a named interface like `NotificationSender` usually expresses the contract better than `Consumer<Message>`.

**DIP does not force you to write an interface for every class.** The goal is managing dependency direction between software components that change for different reasons.

## 5. Constructor Injection via Interface: Two Collaborating Concepts

A more complete example of **constructor injection accepting an interface**:

```java
import java.util.Objects;
import java.util.Optional;

record Order(String id, long totalCents) {}

interface OrderReader {
    Optional<Order> find(String orderId);
}

final class OrderQueryService {
    private final OrderReader reader;

    OrderQueryService(OrderReader reader) {
        this.reader = Objects.requireNonNull(reader, "reader");
    }

    Order require(String orderId) {
        return reader.find(orderId).orElseThrow(
            () -> new IllegalArgumentException(
                "Order not found: " + orderId
            )
        );
    }
}
```

When implemented over an in-memory Map:

```java
import java.util.Map;
import java.util.Optional;

final class MapOrderReader implements OrderReader {
    private final Map<String, Order> data;

    MapOrderReader(Map<String, Order> data) {
        this.data = Map.copyOf(data);
    }

    @Override
    public Optional<Order> find(String orderId) {
        return Optional.ofNullable(data.get(orderId));
    }
}

class WireOrderQuery {
    public static void main(String[] args) {
        OrderReader reader = new MapOrderReader(
            Map.of("O-1", new Order("O-1", 5_000L))
        );
        var service = new OrderQueryService(reader);

        System.out.println(service.require("O-1").totalCents()); // 5000
    }
}
```

Analysis:

- **DI:** `MapOrderReader` is created **outside** `OrderQueryService` and passed to the constructor.
- **Abstraction:** the `reader` field knows only `OrderReader`.
- **Substitutability:** tests or production can supply different implementations without changing `OrderQueryService`.
- **Does not guarantee purity:** if the implementation reads a database, `require` still performs I/O. If it reads a fixed Map, behavior is easier to reproduce.

### 5.1. When to Use an Interface in a Constructor?

Helpful indicators:

1. The dependency describes a **long-lived capability** of the service, such as a repository, message publisher, or policy provider.
2. There are multiple real adapters or a need for fakes/stubs in tests.
3. The business module must stay independent of deployment technology and infrastructure.
4. The contract has multiple related operations and needs descriptive method names.

If only a small mathematical calculation is needed, a function parameter can be clearer. Evaluate both choices by the **meaning of the dependency**, not by a blanket rule that “interfaces are always better than classes.”

## 6. “Interface Injection” in the Narrow Sense: The Target Object Requests Injection

Some literature uses **interface injection** for a pattern where the injected target **implements an interface declaring a dependency-injection method**.

```java
interface AuditSink {
    void record(String event);
}

interface NeedsAuditSink {
    void injectAuditSink(AuditSink sink);
}

final class LegacyJob implements NeedsAuditSink {
    private AuditSink audit;

    @Override
    public void injectAuditSink(AuditSink sink) {
        this.audit = java.util.Objects.requireNonNull(sink);
    }

    void run() {
        if (audit == null) {
            throw new IllegalStateException("AuditSink not initialized");
        }
        audit.record("job-completed");
    }
}
```

An assembler might do:

```java
AuditSink sink = event -> System.out.println("AUDIT " + event);
LegacyJob job = new LegacyJob();
job.injectAuditSink(sink);
job.run();
```

**The problem with this pattern:** `LegacyJob` can exist between `new LegacyJob()` and `injectAuditSink(...)` in a state **missing required dependencies**. An early `run()` call fails. The injection method can also be called multiple times, creating unexpected mutable configuration, and injection becomes a time-ordered protocol (*temporal coupling*).

Therefore, for **required dependencies**, constructor injection is usually simpler and safer:

```java
final class Job {
    private final AuditSink audit;

    Job(AuditSink audit) {
        this.audit = java.util.Objects.requireNonNull(audit);
    }

    void run() {
        audit.record("job-completed");
    }
}
```

**Terminology conclusion:** “receiving an implementation via an interface in the constructor” is a combination of **constructor injection + programming to an interface**. “Interface injection” in the narrow sense is a mechanism where the target implements an **injection contract**. These names are not interchangeable without explanation.

## 7. Injecting Behavior via Function Parameters: A Dependency Can Be Just a Computation

Java allows passing behavior via lambdas or method references through standard functional interfaces:

| Interface | Input → output shape | Dependency example |
| --- | --- | --- |
| `Function<T,R>` | `T → R` | Convert `Order` to `OrderView` |
| `BiFunction<T,U,R>` | `(T,U) → R` | Compute fee from order and region |
| `Predicate<T>` | `T → boolean` | Check eligibility for a promotion |
| `Supplier<T>` | `() → T` | Supply request IDs or default values |
| `UnaryOperator<T>` | `T → T` | Normalize a value of the same type |
| `Consumer<T>` | `T → void` | Perform an action, e.g., logging |

This is **function parameter injection** when the caller selects the callback for the method to execute, rather than the method hardcoding an implementation.

### 7.1. Example: Transforming a List with Injected Functions

```java
import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;

final class Transformations {
    private Transformations() {}

    static <A, B> List<B> selectAndMap(
        List<A> source,
        Predicate<? super A> condition,
        Function<? super A, ? extends B> transform
    ) {
        return source.stream()
            .filter(condition)
            .map(transform)
            .toList();
    }
}
```

Calling the function:

```java
import java.util.List;

List<String> names = List.of("An", "", "Bình", "Chi");

List<Integer> lengths = Transformations.selectAndMap(
    names,
    name -> !name.isBlank(),
    String::length
);

System.out.println(lengths); // [2, 4, 3]
```

`Transformations` holds no state and does not know the **selection rule** or **transformation rule** ahead of time. It only coordinates the operation. Both callbacks are values passed as parameters, enabling higher-order functions and type-safe composition.

**Note:** `Predicate` and `Function` are functional interfaces, yet callbacks are **not forced to be pure**. A lambda can write files, mutate lists, or read static variables; that affects correctness under Stream optimization or parallel execution. For functional-style design, prefer **stateless, non-interfering callbacks deterministic in their inputs**.

### 7.2. Injecting a Per-Transaction Policy

Suppose a transaction's discount policy has the form `long → long` in **cents**. We can inject a `LongUnaryOperator` per call:

```java
import java.util.Objects;
import java.util.function.LongUnaryOperator;

final class Pricing {
    private Pricing() {}

    static long finalCents(
        long subtotalCents,
        LongUnaryOperator discountRule
    ) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(discountRule, "discountRule");

        long result = discountRule.applyAsLong(subtotalCents);
        if (result < 0 || result > subtotalCents) {
            throw new IllegalArgumentException(
                "Discount result is outside allowed range"
            );
        }
        return result;
    }
}
```

```java
import java.util.function.LongUnaryOperator;

LongUnaryOperator noDiscount = amount -> amount;
LongUnaryOperator tenPercentOff =
    amount -> amount - amount / 10;

System.out.println(Pricing.finalCents(5_000L, noDiscount)); // 5000
System.out.println(Pricing.finalCents(5_000L, tenPercentOff)); // 4500
```

The policy is **injected as a function parameter**; the calculation can be tested with concrete data without creating a service class per strategy. `Pricing.finalCents` validates the policy's **output**, so a misbehaving callback cannot return a negative amount or exceed the subtotal as a normal result.

This is a narrow example: computing a single discount, non-negative amounts, and the policy returns the post-discount price. Currency rules, taxes, refunds, stacked promotions, and overflow must be designed specifically in a real system.

### 7.3. When Should You Not Force Callbacks into `Function`?

If a dependency requires multiple operations or its own error contract, a specialized interface is clearer:

```java
interface ShipmentProvider {
    ShipmentQuote quote(Address destination, PackageInfo parcel);
    String createShipment(ShipmentQuote quote);
}
```

The snippet above is an **API sketch** (`ShipmentQuote`, `Address`, and `PackageInfo` are not defined). A `BiFunction<Address, PackageInfo, ShipmentQuote>` cannot express **both operations**, error details, transaction ownership, or the provider's retry policy.

Guideline: when role names and contracts across multiple methods **matter more than the shape of a single call**, use a domain-named interface instead of a hard-to-read chain of `Function<...>`.

## 8. Long-Lived Dependency or Per-Call Parameter?

No single injection style fits all cases. Examine the **stability of the dependency**:

| Question | Suggested choice |
| --- | --- |
| Every call on a service uses the same repository? | Constructor injection |
| System swaps SQL ↔ in-memory adapters? | Port interface + constructor injection |
| Each request needs a different discount policy? | Function parameter or per-call policy object |
| Callback only filters/maps inside one pipeline? | `Predicate` / `Function` parameter |
| Service clock needs control in tests? | `Clock` in constructor |
| One operation needs a fixed timestamp? | Pass `Instant now` as **data** |
| Multiple operations needed on a dependency with its own state/lifecycle? | Injected interface or service class |
| Optional dependency may be absent? | Explicit contract (Null Object, `Optional` at appropriate level, explicit policy), not silent `null` |

### 8.1. Do Not Turn a Stable Dependency into Repeated Parameters

```java
// Every call has to pass the repository:
Order requireOrder(String id, OrderReader reader);

// If an OrderQueryService always uses the same reader,
// constructor injection can be simpler:
new OrderQueryService(reader).require("O-1");
```

Conversely, **do not store in a field** a policy that changes per transaction and call `service.setDiscountPolicy(...)` before each calculation: that creates order-dependent mutable state and risks races when multiple requests share the service.

### 8.2. Function Parameter Injection Resembles Strategy, Only Lighter

In OOP, the *Strategy pattern* commonly models an interchangeable algorithm using an interface and concrete implementing classes. Java lambdas let us express its simple form concisely:

```java
import java.util.function.UnaryOperator;

UnaryOperator<String> trim = String::strip;
UnaryOperator<String> upper =
    text -> text.toUpperCase(java.util.Locale.ROOT);

String a = trim.apply("  java "); // java
String b = upper.apply("java");   // JAVA
```

If a strategy is just **a single call**, a lambda can be clean. If it needs metadata, validation, multiple methods, or resources, a class implementing an interface can be easier to manage. These approaches **do not oppose each other in design principles**; they are tools at different structural levels.

## 9. Injecting Time and Random Sources for Repeatable Testing

A program can look I/O-free yet still depend on the **environment**: `Instant.now()`, `LocalDate.now()`, `UUID.randomUUID()`, or `new Random()` inside calculation logic.

### 9.1. Time Is a Dependency When Results Depend on Call Timing

```java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Objects;

final class EligibilityService {
    private final Clock clock;

    EligibilityService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    boolean isExpired(LocalDate expiryDate) {
        Objects.requireNonNull(expiryDate);
        return expiryDate.isBefore(LocalDate.now(clock));
    }
}
```

In production:

```java
Clock productionClock = Clock.systemUTC();
EligibilityService service = new EligibilityService(productionClock);
```

In tests:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.LocalDate;

Clock testClock = Clock.fixed(
    Instant.parse("2027-05-20T10:00:00Z"),
    ZoneOffset.UTC
);

var service = new EligibilityService(testClock);
System.out.println(service.isExpired(LocalDate.of(2027, 5, 19))); // true
System.out.println(service.isExpired(LocalDate.of(2027, 5, 20))); // false
```

`Clock.fixed` supplies a fixed timestamp so tests do not depend on the run date. Applications must still define the **policy timezone** when interpreting calendar dates. `Clock.systemUTC()` uses UTC; if business rules define “expires by local date,” use the chosen timezone rather than accidentally relying on the host default.

**One step closer to pure:** if the decision only needs `LocalDate today`, separate it:

```java
import java.time.LocalDate;

static boolean isExpired(LocalDate expiry, LocalDate today) {
    return expiry.isBefore(today);
}
```

The outer layer reads `today = LocalDate.now(clock)` **once** and passes it to the pure function. This is the difference between **injecting a clock-reading capability** and **injecting finalized time data**.

### 9.2. Generating IDs via `Supplier<UUID>`

```java
import java.util.Objects;
import java.util.UUID;
import java.util.function.Supplier;

record Correlation(String requestId, String payload) {}

final class CorrelationFactory {
    private final Supplier<UUID> ids;

    CorrelationFactory(Supplier<UUID> ids) {
        this.ids = Objects.requireNonNull(ids);
    }

    Correlation create(String payload) {
        UUID id = Objects.requireNonNull(ids.get(), "id");
        return new Correlation(id.toString(), payload);
    }
}
```

Production can wire:

```java
CorrelationFactory prod =
    new CorrelationFactory(UUID::randomUUID);
```

Tests use a fixed source:

```java
import java.util.UUID;

UUID fixed = UUID.fromString(
    "00000000-0000-0000-0000-000000000123"
);
CorrelationFactory test = new CorrelationFactory(() -> fixed);

System.out.println(test.create("hello").requestId());
// 00000000-0000-0000-0000-000000000123
```

Here injection makes test behavior deterministic. **Never** use a fixed generator in production when unpredictable or unique IDs are required; depending on purpose, use a random/ID generator with appropriate security and collision-resistance guarantees.

### 9.3. Do Not Confuse an “Injected Supplier” with a Pure Function

`UUID::randomUUID` and `LocalDate.now(clock)` still read non-deterministic sources from the perspective of a call given only `payload`. Injection **decouples the non-deterministic source from processing**, but to obtain a pure function, pass the **already-generated ID and timestamp values** into a pure transformation:

```java
static Correlation buildCorrelation(UUID id, String payload) {
    return new Correlation(id.toString(), payload);
}
```

## 10. Common Anti-Patterns: Service Locator and Hidden Field Injection

### 10.1. Service Locator Hides Dependencies in a Global Registry

```java
// Anti-pattern illustrating the idea, not a standard Java API:
// final class ReportService {
//     Report create(String id) {
//         OrderRepository repo = GlobalServices.get(OrderRepository.class);
//         Clock clock = GlobalServices.get(Clock.class);
//         ...
//     }
// }
```

Drawbacks:

- The constructor does not reveal what `ReportService` needs.
- Tests must modify a **global registry**, risking interference with other tests.
- Usability of the object depends on registry initialization order.
- Actual dependencies surface only **when the method runs**, delaying configuration errors.

A DI container used at the **composition root** to wire objects is not necessarily the Service Locator anti-pattern. The difference is that **business modules receive dependencies explicitly**, rather than calling into the container everywhere to fetch them themselves.

### 10.2. Field Injection Can Leave Objects in an Incomplete State

Illustrative example in Spring/Jakarta syntax:

```java
// Annotations below illustrate framework usage,
// not automatic injection by the Java standard library.
//
// class OrderService {
//     @Inject OrderRepository repository;
// }
```

Field injection is used by frameworks in some projects, with trade-offs:

- Dependencies do not appear in the constructor signature.
- Calling `new OrderService()` outside the container can yield an incompletely wired object.
- Unit tests often need a container/reflection or indirect state setup.
- Hard to use `final` fields for required dependencies under post-construction injection.

Not every framework or field injection mechanism is wrong, yet for **required dependencies and immutable configuration**, constructor injection is usually easier to understand, easier to test, and avoids uninitialized states.

### 10.3. Mutable Static Dependencies

```java
// Anti-pattern:
// static OrderRepository CURRENT_REPOSITORY;
// static void setRepository(OrderRepository next) {
//     CURRENT_REPOSITORY = next;
// }
```

A mutable static field causes parallel tests or concurrent requests to interfere with one another. Injecting into an object with a clear lifecycle or passing parameters keeps dependencies **local and controllable**.

## 11. Functional Core / Imperative Shell: Combining DI and Pure Functions

DI is especially effective when paired with **functional core / imperative shell**:

- **Functional core:** receives existing values, computes new results; does not directly read databases, clocks, networks, or write shared state.
- **Imperative shell:** reads data, decides execution timing, controls errors, transactions, and outputs results via injected adapters.

```text
                    Composition root
                           |
         +-----------------+------------------+
         |                 |                  |
    CartRepository      Clock            ReceiptSink
         |                 |                  |
         +-----------------+------------------+
                           |
                           v
                    CheckoutService
                           |
      +--------------------+--------------------+
      |                    |                    |
   load cart         Pricing.quote(...)   publish receipt
     (I/O)             (pure core)             (I/O)
                           ^
                           |
                 LongUnaryOperator rule
                 (passed per call)
```

This pattern does not stop at “whether to inject or not,” but **distinguishes dependencies providing effectful capabilities** from **pure calculation policies**.

## 12. Standalone Java 17 Example: Checkout with Constructor DI and Policy Function

We build a small program:

- `CartReader` is the **port for reading carts**.
- `ReceiptSink` is the **port for publishing receipts**.
- `Clock` is the time source injected via constructor.
- `LongUnaryOperator discountRule` is the **discount rule** injected per call.
- `Pricing.quote` receives data and the rule, produces a new result, and **performs no I/O**.

The example uses `long` for the smallest currency unit, assuming **all amounts share the same currency** and quantities are positive integers. It does not handle multiple currencies, taxes, real payments, or transaction retries; the purpose is clarifying **responsibility boundaries**.

### 12.1. Complete Source Code

Create `CheckoutDemo.java` in a Java 17 project:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.function.LongUnaryOperator;

public class CheckoutDemo {
    record Line(String sku, long unitCents, int quantity) {
        Line {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank()) {
                throw new IllegalArgumentException("Blank SKU");
            }
            if (unitCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException(
                    "Invalid price or quantity"
                );
            }
        }
    }

    record Cart(String id, List<Line> lines) {
        Cart {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(lines, "lines");
            lines = List.copyOf(lines);
        }
    }

    record Quote(long subtotalCents, long finalCents) {
        Quote {
            if (subtotalCents < 0 ||
                finalCents < 0 ||
                finalCents > subtotalCents) {
                throw new IllegalArgumentException("Invalid quote");
            }
        }
    }

    record Receipt(String cartId, Quote quote, Instant generatedAt) {}

    interface CartReader {
        Optional<Cart> find(String cartId);
    }

    interface ReceiptSink {
        void publish(Receipt receipt);
    }

    static final class Pricing {
        static Quote quote(
            Cart cart,
            LongUnaryOperator discountRule
        ) {
            Objects.requireNonNull(cart, "cart");
            Objects.requireNonNull(discountRule, "discountRule");

            long subtotal = cart.lines().stream()
                .mapToLong(line -> Math.multiplyExact(
                    line.unitCents(), (long) line.quantity()
                ))
                .reduce(0L, Math::addExact);

            long finalCents = discountRule.applyAsLong(subtotal);
            return new Quote(subtotal, finalCents);
        }
    }

    static final class CheckoutService {
        private final CartReader carts;
        private final ReceiptSink receipts;
        private final Clock clock;

        CheckoutService(
            CartReader carts,
            ReceiptSink receipts,
            Clock clock
        ) {
            this.carts = Objects.requireNonNull(carts, "carts");
            this.receipts = Objects.requireNonNull(receipts, "receipts");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        Receipt execute(
            String cartId,
            LongUnaryOperator discountRule
        ) {
            Cart cart = carts.find(cartId).orElseThrow(
                () -> new IllegalArgumentException(
                    "Cart not found: " + cartId
                )
            );

            Quote quote = Pricing.quote(cart, discountRule);
            Receipt receipt = new Receipt(
                cart.id(), quote, clock.instant()
            );

            receipts.publish(receipt);
            return receipt;
        }
    }

    static final class MapCartReader implements CartReader {
        private final Map<String, Cart> data;

        MapCartReader(Map<String, Cart> data) {
            this.data = Map.copyOf(data);
        }

        @Override
        public Optional<Cart> find(String id) {
            return Optional.ofNullable(data.get(id));
        }
    }

    static final class RecordingReceiptSink implements ReceiptSink {
        private final List<Receipt> published = new ArrayList<>();

        @Override
        public void publish(Receipt receipt) {
            published.add(receipt);
        }

        List<Receipt> recorded() {
            return List.copyOf(published);
        }
    }

    public static void main(String[] args) {
        Cart cart = new Cart(
            "C-1",
            List.of(
                new Line("BOOK", 1_500L, 2),
                new Line("PEN", 250L, 4)
            )
        );

        CartReader reader = new MapCartReader(
            Map.of(cart.id(), cart)
        );
        var sink = new RecordingReceiptSink();
        Clock fixed = Clock.fixed(
            Instant.parse("2027-01-15T10:00:00Z"),
            ZoneOffset.UTC
        );

        CheckoutService checkout =
            new CheckoutService(reader, sink, fixed);

        LongUnaryOperator tenPercentOff =
            subtotal -> subtotal - subtotal / 10;

        Receipt result = checkout.execute(
            "C-1", tenPercentOff
        );

        System.out.println(result.quote());
        // Quote[subtotalCents=4000, finalCents=3600]
        System.out.println(result.generatedAt());
        // 2027-01-15T10:00:00Z
        System.out.println(sink.recorded().size()); // 1
    }
}
```

### 12.2. Dependency-by-Dependency Analysis

| Component | Receives what? | DI mechanism | Property |
| --- | --- | --- | --- |
| `CheckoutService` | `CartReader` | Constructor + interface | Reads data via port; may perform I/O |
| `CheckoutService` | `ReceiptSink` | Constructor + interface | Sends data out; has effects |
| `CheckoutService` | `Clock` | Constructor | Provides timestamps; controllable in tests |
| `CheckoutService.execute` | `LongUnaryOperator` | Function parameter | Per-call policy |
| `Pricing.quote` | `Cart` + policy | Data + function parameters | Pure in inputs, if policy is pure |
| `CheckoutDemo.main` | Concrete implementations | Composition root | Decides whole-system wiring |

**Not to be overlooked:** `Pricing.quote` is only a pure function **if `discountRule` is also pure** and `Cart` data is not modified during computation. An arbitrary callback reading a mutable static variable or calling an API breaks the assumption; the `LongUnaryOperator` signature does not enforce purity.

### 12.3. Data Invariants and Unswallowed Errors

`Line` validates non-negative prices and positive quantities; `Cart` copies the list using `List.copyOf`; `Quote` ensures the final amount lies within `[0, subtotal]`. `Math.multiplyExact` and `Math.addExact` throw `ArithmeticException` when operations exceed `long` range. No “negative from overflow” amount is returned as a valid quote.

In `CheckoutService.execute`:

1. Cart absent → throws request/not-found exception, **does not** publish a receipt.
2. Invalid policy or overflow → fails before `ReceiptSink.publish`.
3. Calculation succeeds → creates `Receipt` with timestamp from `Clock`, then asks sink to publish.
4. Sink fails → sink exception must be handled by application/infrastructure layers per business rules; **do not assume publishing succeeded**.

In real transactional systems, concerns also include **at-most-once vs. at-least-once delivery**, retries after network failures, the outbox pattern, and database transactions. DI **exposes the boundaries where those issues can be addressed**, rather than solving them automatically.

### 12.4. Testing Without Real Sources

`RecordingReceiptSink` is a **stateful spy/fake** for tests, not a thread-safe adapter for shared production use. `MapCartReader` is a fake reading known data. `Clock.fixed` is test-controlled time. Together they let tests verify **business outcomes**, **publication count**, and **event order** without network or database access.

To run concurrent production requests, replace `RecordingReceiptSink` with an implementation having an appropriate concurrency contract or manage per-request object lifecycles.

## 13. DI Does Not Eliminate Side Effects: Choosing I/O Ports and Error Boundaries

In functional programming, a pure function has no **observable side effects** and produces results derivable from its inputs. DI makes dependencies clearer, yet **does not alter the nature** of a network call or data write.

```java
// Passing a repository via interface can still perform I/O:
Order order = repository.findById(orderId)
    .orElseThrow(...);

// Calculation relies solely on the already-read data:
long cents = calculateTotal(order);
```

The snippet above is a **sketch in context**; dependency names are not declared in a standalone file.

With properly partitioned boundaries, you do not need to turn every use case into a pure function. Instead:

- Use cases **orchestrate** needed effects.
- The core handles **business rules** primarily as value transformations.
- Ports define **capabilities**; adapters know concrete infrastructure.
- Effect errors are represented and handled **at the responsible layer**.

### 13.1. Checked Exceptions and Specialized Interfaces

Java's `Function<T,R>`, `Supplier<T>`, and `Consumer<T>` **do not declare checked exceptions**. If a callback needs file access and can throw `IOException`, you cannot directly pass a checked-exception-throwing lambda through `Function.apply`.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

class FileExample {
    // Does not compile without handling IOException:
    // Function<Path, String> read = Files::readString;

    static String read(Path path) throws IOException {
        return Files.readString(path);
    }
}
```

For significant I/O, a **port with an error contract** is usually clearer:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.Optional;

interface TextFileReader {
    Optional<String> readIfPresent(Path path) throws IOException;
}
```

Here `Optional.empty()` must mean **file does not exist after a valid check/read per adapter policy**; permission errors, network failures, or other read errors must be classified via `IOException`, not broadly converted into `empty`.

### 13.2. Creating a Custom Functional Interface When Checked Exceptions Are Needed

If you genuinely need to pass a file-reading function as a parameter, declare the contract:

```java
@FunctionalInterface
interface IOFunction<A, B> {
    B apply(A value) throws java.io.IOException;
}

final class IOTransform {
    static <A, B> B execute(
        A input,
        IOFunction<A, B> function
    ) throws java.io.IOException {
        return function.apply(input);
    }
}
```

`IOFunction` makes the error channel **visible in the signature**. However, each custom interface has an API cost; if file reading has complex policies and lifecycles, a domain port `TextFileReader` may be more maintainable.

### 13.3. Do Not Collapse System Errors into Default Values

```java
// Anti-pattern:
// try {
//     return repository.findById(id);
// } catch (Exception error) {
//     return Optional.empty(); // I/O error disguised as "not found".
// }
```

If repository **succeeded and found nothing** means `empty`, while **could not read** is another failure, turning all errors into `Optional.empty()` corrupts fallback decisions. DI does not replace error-classification policy; it only helps select adapters and control where errors surface.

## 14. Function Parameter Injection and Callback Purity

A function passed via a parameter is a **value that can carry behavior and closures**. It can capture variables/objects from its surrounding environment:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger counter = new AtomicInteger();
Function<Integer, Integer> numbered = value -> {
    counter.incrementAndGet(); // Effect on external state!
    return value * 2;
};
```

Even though `counter` is an *effectively final* reference, its contents change. Passing `numbered` into `Stream.map` can make execution counts depend on the terminal operation, short-circuiting, or Stream optimizations; parallel execution can produce unpredictable counter sequences. `AtomicInteger` only guarantees atomicity of a single update, **not function purity**.

### 14.1. Prefer Injecting Fixed Configuration Over Changing State

```java
import java.util.function.LongUnaryOperator;

long fixedCap = 10_000L;

LongUnaryOperator clampToCap =
    value -> Math.min(value, fixedCap);
```

Here `fixedCap` is fixed data in the closure, not a mutable variable changing during calculation. For the same inputs and captured values, the callback returns consistent results. If policies depend on configuration **changing over time**, decide when to freeze a snapshot and pass that data to the function instead of letting every call read a global mutable configuration.

### 14.2. Do Not Hide I/O Inside a Function Named “calculate”

```java
// Function name looks pure, yet the callback calls an external service:
// Function<Order, Long> price =
//     order -> remotePricingApi.fetchPrice(order.id());
```

This can be valid for an I/O use case, yet passing it into `map` or `reduce` introduces issues with timeouts, retries, concurrent load, ordering, and error handling. When **purely computed values** are required, read external data into a snapshot first and pass the snapshot to the core.

## 15. Lifecycles, Thread Safety, and Dependency Scope

An object created via DI may serve **one request** or **many requests**. Constructor injection **does not promise** every injected implementation is safe for concurrent use.

### 15.1. Shared Service with a Mutable Adapter

```java
import java.util.ArrayList;
import java.util.List;

final class UnsafeEventSink implements ReceiptSink {
    private final List<Receipt> events = new ArrayList<>();

    @Override
    public void publish(Receipt receipt) {
        events.add(receipt);
    }
}
```

This is an **anti-pattern example if shared across threads**, referencing `ReceiptSink` and `Receipt` from section 12. `ArrayList.add` is not thread-safe under concurrent updates. If a singleton service holds a single `UnsafeEventSink` instance, race conditions can occur even though the service's field is `final`.

Choose solutions per requirements:

- Use an adapter with explicit concurrency handling (queue, thread-safe collection, transaction, database).
- Supply a per-request object when appropriate.
- Do not mutate shared state inside pure callbacks.
- For I/O, define policies for retries, timeouts, durability, ordering, and deduplication.

### 15.2. Short-Lived Dependencies Must Not Be Held Beyond Their Lifecycle

A transaction or file stream typically has **open/close** points; do not inject an already-open `InputStream` into a singleton and reuse it indefinitely if it is single-read. You can inject a **factory**/`Supplier` opening the resource when needed, yet **closing the resource remains the responsibility** of the opening/coordinating class:

```java
import java.io.InputStream;
import java.io.IOException;
import java.util.Objects;
import java.util.function.Supplier;

final class StreamProcessor {
    private final Supplier<InputStream> source;

    StreamProcessor(Supplier<InputStream> source) {
        this.source = Objects.requireNonNull(source);
    }

    int readFirstByte() throws IOException {
        try (InputStream stream =
                 Objects.requireNonNull(source.get(), "source result")) {
            return stream.read(); // -1 if end of stream.
        }
    }
}
```

This is a minimal example of **resource ownership**: `Supplier<InputStream>` does not declare checked `IOException`, so opening streams with checked exceptions requires an appropriate adapter. If the factory opens a file and can throw checked `IOException`, use a dedicated interface like `InputStreamFactory.open() throws IOException` instead of masking errors with an undocumented `UncheckedIOException`.

### 15.3. Constructor Injection Does Not Replace Transactions

If a use case needs saving an order and sending a notification in sync, DI does not make both effects atomic together. Design usually requires database transactions, an **outbox**, idempotent consumers, or a separate confirmation workflow. Injecting `OrderRepository` and `NotificationSender` merely makes those connections explicit so the orchestrator can structure them properly.

## 16. Composition Root: Assemble in One Place, Use Dependencies Elsewhere

The **composition root** is where the application chooses concrete implementations, configures lifecycles, and wires components. A framework-free example:

```java
import java.time.Clock;

public final class Application {
    public static void main(String[] args) {
        OrderReader repository = createOrderReaderFromConfig();
        Clock clock = Clock.systemUTC();

        OrderQueryService queryService =
            new OrderQueryService(repository);

        Order order = queryService.require("O-1");
        System.out.println(order.id());
    }

    private static OrderReader createOrderReaderFromConfig() {
        // Here we can select an SQL, in-memory, or mock adapter
        // from startup configuration. Return a contract-compliant implementation.
        throw new UnsupportedOperationException(
            "Composition root sketch"
        );
    }
}
```

This snippet is a **structural sketch**, not a fully runnable application: adapter creation is left unimplemented and `clock` is unused. The complete runnable example in section 12 shows how concrete implementations are wired.

In real applications, the composition root must handle:

1. Selecting adapters based on environment configuration.
2. Passing required dependencies to corresponding constructors.
3. Managing scopes/lifecycles: singleton, per-request, per-transaction, or factory.
4. Closing application-owned resources on shutdown.
5. Detecting configuration errors or circular dependencies **at wiring time**, rather than mid-way through critical business execution.

### 16.1. Are Spring, Guice, or CDI Required for DI?

**No.** DI is a design technique doable with `new` and parameter passing. Frameworks/containers automate implementation selection, scoping, and wiring, yet **the principles of contracts and lifecycles remain unchanged**.

Illustrative framework annotation idea:

```java
// Illustrative code, annotations are not in java.base:
// @Service
// final class CheckoutService {
//     private final CartReader reader;
//
//     CheckoutService(CartReader reader) {
//         this.reader = reader;
//     }
// }
```

Do not confuse a container invoking a constructor with business services needing to depend directly on the container. When testing the core, you should still be able to construct `new CheckoutService(fake)` without booting a framework if constructors and ports are designed cleanly.

### 16.2. A Constructor with Too Many Dependencies

```java
// Sign to revisit responsibilities:
// new GiantService(
//     repository, mailer, clock, gateway, cache, mapper,
//     metrics, logger, pricingApi, invoiceStore, scheduler, ...
// );
```

There is no magic rule saying “constructors with over N parameters are wrong.” Still, too many dependencies can indicate a class is accumulating multiple responsibilities. A good fix is **splitting use cases or grouping genuinely cohesive capabilities**, rather than papering over the issue with a giant `Dependencies` object or a disguised Service Locator.

## 17. Testing with Fakes, Stubs, Spies, and Contract Tests

DI lets tests supply **actively controlled dependencies** to real code. However, a fake only proves the service behaves properly **when dependencies honor the contract**; production adapters still need separate integration/contract tests.

### 17.1. Testing the Pure Core Independently of the Service

With `CheckoutDemo.java` from section 12, a test can call the core directly:

```java
import java.util.List;

// Place this inside main/test in the same package as CheckoutDemo.
var cart = new CheckoutDemo.Cart(
    "C-1",
    List.of(
        new CheckoutDemo.Line("A", 1_000L, 2),
        new CheckoutDemo.Line("B", 250L, 4)
    )
);

CheckoutDemo.Quote quote = CheckoutDemo.Pricing.quote(
    cart,
    subtotal -> subtotal - 500L
);

if (quote.subtotalCents() != 3_000L ||
    quote.finalCents() != 2_500L) {
    throw new AssertionError("Wrong total");
}
```

No `CheckoutService`, database, or clock is needed. Here dependency injection occurs via the **function parameter** `subtotal -> subtotal - 500L`.

### 17.2. Testing the Service When Data Is Missing

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Map;

var reader = new CheckoutDemo.MapCartReader(Map.of());
var sink = new CheckoutDemo.RecordingReceiptSink();
var service = new CheckoutDemo.CheckoutService(
    reader,
    sink,
    Clock.fixed(Instant.EPOCH, ZoneOffset.UTC)
);

try {
    service.execute("missing", amount -> amount);
    throw new AssertionError("Expected missing cart");
} catch (IllegalArgumentException expected) {
    if (!expected.getMessage().contains("Cart not found")) {
        throw new AssertionError("Wrong error", expected);
    }
}

if (!sink.recorded().isEmpty()) {
    throw new AssertionError("Receipt must not be published on failure");
}
```

The test verifies both the **thrown error** and that **no publication side effect occurred** when the cart does not exist. Asserting only the exception without checking the sink could miss an ordering bug with real consequences.

### 17.3. Fakes, Stubs, Spies, and Mocks Differ in Purpose

| Test double | Purpose | Example |
| --- | --- | --- |
| **Stub** | Returns predefined test inputs | `OrderReader` always returning a fixed `Order` |
| **Fake** | Lightweight working implementation | `MapCartReader` backed by a `Map` |
| **Spy** | Records interactions for assertions | `RecordingReceiptSink` collecting `Receipt`s |
| **Mock** | Object configured with interaction expectations | Framework asserting `publish` was called once |

These terms can be used flexibly across teams, but the practical principle is **choosing the tool based on what you want to prove**. Mocking libraries are not mandatory: a small fake class is often clearer in pure Java situations.

### 17.4. Adapter Contract Tests

Suppose the `CustomerRepository.findById` port has the contract:

- ID exists → returns `Optional.of(Customer)`.
- ID does not exist after successful query → returns `Optional.empty()`.
- Database connection lost → throws the declared infrastructure error, not `empty`.

Testing with `InMemoryCustomerRepository` cannot prove `JdbcCustomerRepository` obeys that contract. You need **real adapter tests** against a test database or controlled environment; if needed, use a shared suite of contract tests across multiple adapters.

### 17.5. Concurrency Tests and State Control

A service that mutates no fields yet receives a mutable `List` or a stateful callback can still be unsafe under concurrent requests. Inspect **injected dependencies too**, not just the class using constructor injection.

Passing a concurrent test once **does not strictly prove** absence of race conditions; data-structure/thread-ownership choices and adapter contracts form the primary basis of reasoning.

## 18. When Is an Interface Better Than `Function`, and Vice Versa?

The two approaches differ not just in syntax, but in how they **encode contracts**.

### 18.1. A Deterministic Transformation with Few Supporting Policies

```java
import java.util.function.Function;

record Person(String id, String fullName) {}
record PersonView(String displayName) {}

Function<Person, PersonView> toView =
    person -> new PersonView(person.fullName().strip());
```

`Function<Person,PersonView>` is quite sufficient. Defining a separate `PersonViewConverter` interface adds little value if it merely renames `apply` to `convert`.

### 18.2. A Domain-Meaningful Capability with Multiple Constraints

```java
interface PaymentGateway {
    Authorization authorize(PaymentRequest request);
    CaptureResult capture(String authorizationId);
}
```

This is an **API sketch**; `Authorization`, `PaymentRequest`, and `CaptureResult` must be defined according to the real system. Payment capability involves multiple steps and contracts for errors, retries, idempotency, and state conditions. A dedicated interface surfaces those clearly, unlike a single `Function<PaymentRequest,Authorization>`.

### 18.3. Distinguishing Policies and Ports

A **policy** can be computed completely from existing data:

```java
import java.util.function.Predicate;

record User(int age, boolean active) {}

Predicate<User> eligible =
    user -> user.active() && user.age() >= 18;
```

A **port** usually represents an operation requiring external capabilities:

```java
interface UserDirectory {
    boolean exists(String userId);
}
```

Although `UserDirectory.exists` returns `boolean` and matches `Predicate<String>` in signature, a dedicated named interface makes clear **this is a data query**, potentially needing caching, timeouts, infrastructure error handling, and authorization. Using `Predicate<String>` for a network query will not turn the query into a pure check.

### 18.4. Simple Decision Matrix

| Situation | Usually clearer choice |
| --- | --- |
| An `A → B` conversion inside a processing function | `Function<A,B>` |
| Filtering predicate on already-present data | `Predicate<T>` |
| Test ID generator without checked exceptions | `Supplier<UUID>` |
| Repository with queries, writes, dedicated transaction/errors | Port interface |
| Logger, publisher, HTTP client with dedicated lifecycle | Constructor-injected interface/class |
| Policy with multiple branches/metadata used widely | Named interface or immutable policy class |
| Policy differing per request | Per-call function parameter or policy value object |
| Rule fixed for service's lifetime | Constructor injection if truly needed to store |

**Principle:** optimize for **readers understanding dependencies and failures**, not for the fewest or most interfaces.

## 19. Functional DI and the Reader Pattern: Passing the Environment as Data

In functional programming, an **environment-dependent** computation can be expressed as a function:

\[
\mathrm{Environment} \rightarrow \mathrm{Result}.
\]

For example, a discount configuration as **immutable data**:

```java
record DiscountConfig(int percent) {
    DiscountConfig {
        if (percent < 0 || percent > 100) {
            throw new IllegalArgumentException(
                "Percent must be between 0 and 100"
            );
        }
    }
}
```

Instead of letting the pricing function read a global `DISCOUNT_PERCENT` variable, pass the configuration:

```java
import java.util.function.Function;
import java.util.function.LongUnaryOperator;

class DiscountFunctions {
    static LongUnaryOperator fromConfig(DiscountConfig config) {
        return subtotal -> subtotal
            - subtotal / 100 * config.percent()
            - (subtotal % 100) * config.percent() / 100;
    }

    static Function<DiscountConfig, LongUnaryOperator> policyFactory() {
        return DiscountFunctions::fromConfig;
    }
}
```

The formula computes an approximate integer discount in **cents**:

\[
\mathrm{discount}=
\left\lfloor\frac{\mathrm{subtotal}\times\mathrm{percent}}{100}\right\rfloor
\]

assuming `subtotal >= 0`, `0 <= percent <= 100`, and no overflow in the corresponding arithmetic. Splitting quotient and remainder avoids multiplying `subtotal * percent` directly (which could overflow even when the final quotient fits in range). Computing `(subtotal % 100) * percent` has a maximum of `99 * 100`, so it is safe in `long`; `subtotal / 100 * percent` never exceeds `subtotal` in the non-negative domain. Financial systems need explicit rounding rules, tax/coupon stacking rules, and currency unit policies.

```java
DiscountConfig tenPercent = new DiscountConfig(10);
LongUnaryOperator tenOff =
    DiscountFunctions.policyFactory().apply(tenPercent);

System.out.println(tenOff.applyAsLong(5_000L)); // 4500
```

In the example, `Function<DiscountConfig, LongUnaryOperator>` is a **policy-creating function** from an immutable environment. This is a form of functional dependency injection: the core does not know whether configuration came from a file, database, or command line.

### 19.1. Computations with an Environment and Reader-Like Pattern

We can generalize this to:

```java
import java.util.function.Function;

record PricingEnvironment(DiscountConfig discount) {}

Function<PricingEnvironment, LongUnaryOperator> makePolicy =
    env -> DiscountFunctions.fromConfig(env.discount());
```

In functional programming, `Environment → A` is often linked to the **Reader pattern**. Such functions can be composed using `andThen` or suitable combinators without reflection or a DI container. However, **you do not need to call every `Function<Env,A>` a Monad**; a full Reader structure also comes with combinators and laws, whereas here we are simply passing configuration through a function.

### 19.2. When Not to Use a Giant `Environment`?

```java
// Design anti-pattern if the environment bundles everything unrelated:
// record Everything(
//     Database db, Mailer mailer, Clock clock,
//     Logger logger, HttpClient http, ...
// ) {}
```

Passing an object holding “every system dependency” into every function can turn into a **disguised Service Locator**, even without global state. It gives functions access to **far more capabilities than they actually need**, hindering testing and effect control. Keep environments **small and meaningful to a single calculation or cohesive rule group**.

## 20. Migrating a Hardwired OOP Class to a DI Design

Suppose the initial code is:

```java
// Illustrative anti-pattern:
// class InvoiceService {
//     Invoice create(String orderId) {
//         var order = new SqlOrderRepository().find(orderId);
//         long amount = compute(order);
//         new SmtpMailer().send(order.customer(), amount);
//         return new Invoice(orderId, amount, LocalDate.now());
//     }
// }
```

Inside one class, the code simultaneously: creates an SQL adapter, reads data, computes totals, sends mail, reads the clock, and builds an invoice. An improvement roadmap can include:

1. **Measure/record existing behavior with tests**, especially not-found branches, calculation errors, and mail failures.
2. **Extract pure calculations:** `calculateInvoice(order, policy)` accepts data and returns the unissued amount/invoice.
3. **Define ports matching real needs:** `OrderReader`, `NotificationSender`, or a specialized billing interface.
4. **Move implementation creation outside:** constructor `InvoiceService(OrderReader, NotificationSender, Clock)`.
5. **Pass policies per call** if discount/tax rules vary per transaction; or store in constructor if policy is fixed for the service's lifecycle.
6. **Wire production at the composition root**; keep business classes independent of concrete JDBC/SMTP.
7. **Add tests using fakes/stubs** for the service, and contract/integration tests for real adapters.
8. **Evaluate I/O and transactions:** send email after commit? is retry safe? are outbox and idempotency needed?
9. **Check thread safety/lifetimes:** does a singleton hold mutable adapters, and are there resources requiring closing?
10. **Optimize only when needed:** avoid adding meaningless interfaces or wrapper layers.

You do not have to refactor everything at once. Start by **extracting pure calculations** or **injecting `Clock`**, verify tests remain stable, and only then replace larger adapters. Each step preserves current behavior and clarifies boundaries, avoiding unnoticed business-policy changes alongside structural edits.

## 21. Misconceptions and Anti-Patterns

| Misconception | Accurate understanding |
| --- | --- |
| “DI means you must use Spring.” | Manual DI works via `new` + constructors/parameters; frameworks only assist wiring/lifecycles. |
| “Using an interface means you already have DI.” | If a class still creates implementations internally, dependencies are not supplied from outside. |
| “Constructor injection and interface injection are the same pattern.” | Constructor injection specifies where to receive; interfaces specify abstraction types. Narrow interface injection uses dedicated setter/injector methods. |
| “Every class needs an interface.” | No; abstract only when contracts or dependency direction bring value. |
| “`final` makes a dependency thread-safe.” | It fixes the field reference, without making internal objects immutable. |
| “Injecting `Clock` makes every method pure.” | Methods reading Clock still depend on read outcomes; pure cores can take finalized `Instant`/`LocalDate`. |
| “Lambdas passed as parameters are always pure.” | Lambdas can capture mutable state, perform I/O, or throw exceptions. |
| “`Function<T,R>` suffices for every adapter.” | Standard interfaces do not express multiple operations, checked exceptions, or complex domain contracts. |
| “Injecting a `Supplier` means resources close automatically.” | Callers/adapters must manage ownership and close resources properly. |
| “Tests with fakes prove the SQL adapter works.” | Fakes test logic under assumed contracts; real adapters need integration/contract tests. |
| “A singleton service is always safe if fields are `final`.” | Injected implementations can be mutable or not thread-safe. |
| “DI automatically ensures transactional consistency.” | Transactions, outbox, idempotency, and error handling require dedicated design. |
| “Setting policy via setter before each request equals parameter injection.” | Mutable setters on shared services create temporal coupling and race risks; per-call parameters are clearer. |
| “Constructors accepting more dependencies are more flexible.” | Too many dependencies often indicate a class has too many responsibilities. |
| “Service Locator is good DI because it pulls anything from the container.” | Querying a registry inside business logic hides dependencies; the composition root should wire outside and pass explicitly. |
| “Dependency injection means dumping all data into one `Environment`.” | Pass only needed dependencies; avoid giant objects granting access to all infrastructure. |
| “Pricing callbacks returning negatives are fine since the caller chose them.” | Core should guard result invariants and calculation errors; injection does not waive validation. |
| “Extracting a core requires removing all loops, OOP, and mutation.” | Functional core primarily controls effects and data, not banning every language construct. |

## 22. Practice Exercises with Answers

### Exercise 1 — Identify Hidden Dependencies

```java
class PromotionService {
    boolean active() {
        return LocalDate.now().getMonthValue() == 12;
    }
}
```

**Task:** which dependency is hidden? Rewrite so any date can be tested.

**Answer:** depends on the **environment's clock and timezone**. Inject `Clock` into the constructor and use `LocalDate.now(clock)`, or better for pure business decisions, pass `LocalDate today` into a pure method:

```java
static boolean active(LocalDate today) {
    return today.getMonthValue() == 12;
}
```

### Exercise 2 — Constructor Injection via Interface

A `ReportService` needs to read reports through `ReportRepository`. Design the field, constructor, and `load(id)` method without instantiating the implementation internally.

**Suggested answer:**

```java
interface ReportRepository {
    java.util.Optional<Report> find(String id);
}

final class ReportService {
    private final ReportRepository repository;

    ReportService(ReportRepository repository) {
        this.repository = java.util.Objects.requireNonNull(repository);
    }

    Report load(String id) {
        return repository.find(id)
            .orElseThrow(() -> new IllegalArgumentException("Not found"));
    }
}
```

`Report` is a hypothetical domain type already defined in the project. Key point: **no `new SqlReportRepository()` inside `ReportService`**.

### Exercise 3 — Distinguish Interfaces and Narrow Interface Injection

Given `new OrderQueryService(reader)` where `reader` has type `OrderReader`. Is that constructor injection or interface injection?

**Answer:** **constructor injection**, where the dependency is **declared using an interface type**. The narrow interface injection pattern would require the target class to implement an interface with a method like `injectOrderReader(...)` called by an assembler after instantiation; that risks leaving uninitialized state.

### Exercise 4 — Injecting Transformations

Given `List<String> names`. Write a function accepting `Function<String,Integer>` to convert each name to its length.

**Suggested answer:**

```java
static List<Integer> transform(
    List<String> names,
    java.util.function.Function<String, Integer> rule
) {
    return names.stream().map(rule).toList();
}

List<Integer> lengths = transform(names, String::length);
```

This injects behavior via a parameter; when `rule` is pure and `names` holds valid data, results are easy to test.

### Exercise 5 — Placing Policy by Lifecycle

A `CheckoutService` is shared across many requests, each with a different discount policy. Would you call `setDiscountPolicy(...)` on the service or pass the policy into `execute(...)`?

**Answer:** prefer a **per-call policy parameter** to avoid mutating a shared field across concurrent requests. Only place the policy in the constructor if it truly stays fixed for the instance's lifetime or instances are scoped appropriately.

### Exercise 6 — Checking Purity

```java
AtomicInteger calls = new AtomicInteger();
Function<Integer, Integer> f = x -> {
    calls.incrementAndGet();
    return x * 2;
};
```

**Question:** why can `f` not be considered pure just because its type is `Function`?

**Answer:** `f` modifies external state via `calls.incrementAndGet()`, producing an observable side effect; capturing an *effectively final* variable does not make the referenced object immutable. Separate the calculation `x -> x * 2` and count invocations in a coordinating/test layer.

### Exercise 7 — Fake Repository

Given port `OrderReader.find(String) -> Optional<Order>`. Build a fake returning data from a Map.

**Answer:** implement `MapOrderReader` as in section 5, storing `Map.copyOf(data)` and returning `Optional.ofNullable(data.get(id))`. For missing keys, return `Optional.empty()`; for simulated errors, the fake can throw contract-compliant exceptions to test error branches.

### Exercise 8 — Testing Before and After Errors

For `CheckoutService.execute`, the cart does not exist and `ReceiptSink` records `publish` calls. What should be asserted?

**Answer:** the method throws a “not found” error; **the sink was never called**; no successful `Receipt` is produced. For a valid cart, assert the right total, timestamp from the fixed Clock, and that the sink received exactly one receipt.

### Exercise 9 — Checked Exceptions in Callbacks

`Files::readString` can throw `IOException`. Can it be passed directly into `Function<Path,String>` without error handling?

**Answer:** no; `Function.apply` does not declare checked `IOException`. Define a custom interface `IOFunction<Path,String>` with `throws IOException`, or `TextFileReader` with an explicit file-reading contract. Do not swallow all errors and return empty strings to force signature compatibility.

### Exercise 10 — Resource Lifecycles

Why can injecting an already-open `InputStream` into a singleton be wrong?

**Answer:** streams have their own lifecycles, may be single-read, must be closed, and are not necessarily thread-safe. Typically inject a factory/port that opens the resource per task and closes it via `try-with-resources`, or organize dependencies under an appropriate scope.

### Exercise 11 — Classifying Dependency Inversion

`OrderQueryService` knows `OrderReader`; `JdbcOrderReader` implements `OrderReader`; the composition root constructs `JdbcOrderReader` and passes it to the service. Which part is DI and which is DIP?

**Answer:** **DI** is passing `JdbcOrderReader` into the service's constructor. **DIP** is the high-level module `OrderQueryService` depending on the `OrderReader` port rather than JDBC details. Both support each other yet are distinct concepts.

### Exercise 12 — Refactoring a Hardwired Class

```java
class UserNotifier {
    void notify(String userId) {
        EmailGateway gateway = new EmailGateway();
        gateway.send(userId, "Hello");
    }
}
```

**Task:** assume `EmailGateway` needs to be replaceable by a recording adapter in tests; redesign with an interface and constructor.

**Suggested answer:**

```java
interface MessageSender {
    void send(String recipientId, String body);
}

final class UserNotifier {
    private final MessageSender sender;

    UserNotifier(MessageSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }

    void notify(String userId) {
        sender.send(userId, "Hello");
    }
}
```

Wire the real email implementation at the composition root, while tests can pass a spy recording `recipientId` and `body`. Do not confuse swapping adapters with making `notify` a pure function: it still orchestrates the effect of sending a notification.

### Exercise 13 — Functional Core with Configuration

Given `DiscountConfig(percent)` and `LongUnaryOperator`. Why build the policy from an **immutable** config rather than letting the callback read `GlobalConfig.percent` every time?

**Answer:** because a fixed snapshot makes results depend solely on inputs and locked-in config, keeping tests reproducible and preventing silent drift mid-calculation. If policies update dynamically over time, the orchestrator decides **when to take a snapshot** and passes it in.

### Exercise 14 — Choosing the Appropriate Injection Form

Classify:

1. `CustomerRepository` used on every call of `CustomerService`.
2. Function converting `Person` to `PersonView` chosen per report.
3. `Clock` used in a service needing fixed-date tests.
4. `PaymentGateway` comprising authorize/capture operations.
5. `Predicate<Order>` selecting orders belonging to a campaign.

**Answer:** (1) constructor injection, typically via an interface; (2) `Function<Person,PersonView>` parameter; (3) constructor injection of `Clock`, or passing a finalized date into a pure core; (4) dedicated interface port, injectable via constructor; (5) `Predicate<Order>` parameter.

### Exercise 15 — Why DI Alone Does Not Guarantee Transactional Correctness

Suppose a use case calls `repository.save(order)` then `email.send(receipt)`. If saving to DB succeeds yet sending email fails, does DI automatically roll back both?

**Answer:** no. DI only wires dependencies; a DB transaction does not automatically span an email service. You need a consistency policy: outbox, retries/idempotency, notification state tracking, or another workflow as required. Do not infer distributed atomicity from test results using fakes.

## 23. Checklist for Applying DI with Functional Programming in Java

1. **List external capabilities the component needs:** repository, clock, random IDs, gateway, logger, publisher, etc.
2. **Distinguish dependencies from data:** `orderId` differs from `OrderRepository`; `LocalDate today` differs from reading `Clock`.
3. **Choose injection sites by lifecycle:** required stable dependencies → constructor; per-request varying policies → parameters.
4. **Evaluate abstractions:** interfaces for ports/domain contracts, `Function`/`Predicate` for small strongly typed behaviors.
5. **Keep required dependencies `final` when sensible** and reject `null` in constructors; remember `final` does not make referenced objects thread-safe.
6. **Do not instantiate adapters inside business logic:** move wiring decisions to the composition root.
7. **Do not fetch dependencies from global registries in the core:** avoid service locators and hidden state.
8. **Separate pure logic from I/O:** read data in outer layers, compute with value functions, execute effects at boundaries.
9. **Pass `Clock`/ID generators when testable determinism is needed:** use `Clock.fixed` and stub `Supplier`; keep fixed sources out of security-sensitive production paths.
10. **Keep callbacks stateless when applying functional style:** never trust a lambda is pure merely because it implements `Function`.
11. **Validate data and policy results:** an injected dependency can still violate domain invariants or return `null` against contract.
12. **Define clear error channels:** missing, invalid input, checked exceptions, and infrastructure errors are not the same state.
13. **Control scopes and concurrency:** singleton services may run concurrently; mutable adapters need thread-safety contracts.
14. **Manage resource lifecycles:** files, transactions, HTTP clients, and cursors have open/close rules; do not leave DI guessing.
15. **Do not confuse DI with transaction guarantees:** design retries, outboxes, idempotency, and consistency at the proper layer.
16. **Test core and service separately:** core tests inputs–outputs; service tests call order, errors, and effects.
17. **Contract-test real adapters:** fakes do not replace SQL/HTTP integration tests.
18. **Avoid circular dependencies and “giant” constructors:** revisit responsibilities and dependency direction, do not hide behind an all-services object.
19. **Do not overuse interfaces/higher-order abstractions:** prioritize APIs humans can understand and maintain.
20. **Refactor incrementally:** preserve current behavior, surface hidden dependencies, then refine boundaries of functions needing purity.

**Conclusion:** Dependency injection via **constructor**, **interface/port**, or **function parameter** are three complementary techniques to expose **what a component needs** and **who chooses implementations or policies**. Constructor injection suits required capabilities living alongside a service; interfaces keep business modules depending on contracts rather than infrastructure details; function parameters fit short, composable rules varying per call. Combined with **functional core / imperative shell**, immutable data, error modeling, and lifecycle control, DI makes Java OOP easier to test and reason about—yet it neither turns I/O into pure functions nor replaces synchronization, transactions, or business invariants.
